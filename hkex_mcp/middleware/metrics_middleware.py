# -*- coding: utf-8 -*-
"""
MCP监控指标中间件

使用Prometheus格式收集和暴露MCP服务的监控指标。
"""

import logging
import time
from typing import Dict, Any, List, Optional
from datetime import datetime, timedelta
from collections import defaultdict, deque

try:
    from prometheus_client import Counter, Histogram, Gauge, CollectorRegistry, generate_latest
    PROMETHEUS_AVAILABLE = True
except ImportError:
    PROMETHEUS_AVAILABLE = False
    logger = logging.getLogger(__name__)
    logger.warning("prometheus_client未安装，监控指标功能将被禁用")

logger = logging.getLogger(__name__)


class MCPMetricsMiddleware:
    """MCP监控指标中间件"""
    
    def __init__(self, enable_prometheus: bool = True):
        """
        初始化监控中间件
        
        Args:
            enable_prometheus: 是否启用Prometheus指标收集
        """
        self.enable_prometheus = enable_prometheus and PROMETHEUS_AVAILABLE
        self.start_time = datetime.now()
        
        # 内存指标存储
        self.tool_call_counts: Dict[str, int] = defaultdict(int)
        self.tool_error_counts: Dict[str, int] = defaultdict(int)
        self.tool_execution_times: Dict[str, deque] = defaultdict(lambda: deque(maxlen=1000))
        self.recent_errors: deque = deque(maxlen=100)
        
        # Prometheus指标
        if self.enable_prometheus:
            self.registry = CollectorRegistry()
            self._setup_prometheus_metrics()
        
        logger.info(f"监控中间件初始化完成，Prometheus支持: {self.enable_prometheus}")
    
    def _setup_prometheus_metrics(self) -> None:
        """设置Prometheus指标"""
        if not self.enable_prometheus:
            return
        
        # 工具调用计数器
        self.tool_calls_total = Counter(
            'mcp_tool_calls_total',
            'Total number of MCP tool calls',
            ['tool_name', 'status'],
            registry=self.registry
        )
        
        # 工具执行时间直方图
        self.tool_execution_duration = Histogram(
            'mcp_tool_execution_duration_seconds',
            'MCP tool execution duration in seconds',
            ['tool_name'],
            registry=self.registry,
            buckets=[0.1, 0.5, 1.0, 5.0, 10.0, 30.0, 60.0, 300.0]
        )
        
        # 活跃连接数
        self.active_connections = Gauge(
            'mcp_active_connections',
            'Number of active MCP connections',
            registry=self.registry
        )
        
        # 缓存命中率
        self.cache_hit_rate = Gauge(
            'mcp_cache_hit_rate',
            'MCP cache hit rate percentage',
            registry=self.registry
        )
        
        # 断路器状态
        self.circuit_breaker_state = Gauge(
            'mcp_circuit_breaker_open',
            'Circuit breaker state (1=open, 0=closed)',
            ['tool_name'],
            registry=self.registry
        )
        
        # 服务器正常运行时间
        self.server_uptime = Gauge(
            'mcp_server_uptime_seconds',
            'MCP server uptime in seconds',
            registry=self.registry
        )
        
        # 工具注册数量
        self.registered_tools = Gauge(
            'mcp_registered_tools_total',
            'Total number of registered MCP tools',
            registry=self.registry
        )
    
    def record_tool_execution(
        self,
        tool_name: str,
        execution_time: float,
        success: bool = True,
        error: Optional[Exception] = None
    ) -> None:
        """
        记录工具执行指标
        
        Args:
            tool_name: 工具名称
            execution_time: 执行时间（秒）
            success: 是否执行成功
            error: 错误信息（如果有）
        """
        # 更新内存指标
        self.tool_call_counts[tool_name] += 1
        self.tool_execution_times[tool_name].append(execution_time)
        
        if not success:
            self.tool_error_counts[tool_name] += 1
            if error:
                self.recent_errors.append({
                    "tool_name": tool_name,
                    "error": str(error),
                    "timestamp": datetime.now().isoformat(),
                    "execution_time": execution_time
                })
        
        # 更新Prometheus指标
        if self.enable_prometheus:
            status = "success" if success else "error"
            self.tool_calls_total.labels(tool_name=tool_name, status=status).inc()
            self.tool_execution_duration.labels(tool_name=tool_name).observe(execution_time)
            
            # 更新服务器正常运行时间
            uptime = (datetime.now() - self.start_time).total_seconds()
            self.server_uptime.set(uptime)
    
    def update_cache_metrics(self, hit_rate: float) -> None:
        """更新缓存指标"""
        if self.enable_prometheus:
            self.cache_hit_rate.set(hit_rate)
    
    def update_circuit_breaker_state(self, tool_name: str, is_open: bool) -> None:
        """更新断路器状态指标"""
        if self.enable_prometheus:
            self.circuit_breaker_state.labels(tool_name=tool_name).set(1 if is_open else 0)
    
    def update_connection_count(self, count: int) -> None:
        """更新活跃连接数"""
        if self.enable_prometheus:
            self.active_connections.set(count)
    
    def update_registered_tools_count(self, count: int) -> None:
        """更新注册工具数量"""
        if self.enable_prometheus:
            self.registered_tools.set(count)
    
    def get_metrics(self) -> Dict[str, Any]:
        """获取所有监控指标"""
        # 计算平均执行时间
        avg_execution_times = {}
        for tool_name, times in self.tool_execution_times.items():
            if times:
                avg_execution_times[tool_name] = sum(times) / len(times)
        
        # 计算错误率
        error_rates = {}
        for tool_name in self.tool_call_counts:
            total_calls = self.tool_call_counts[tool_name]
            error_count = self.tool_error_counts[tool_name]
            error_rates[tool_name] = (error_count / total_calls * 100) if total_calls > 0 else 0
        
        # 计算总体统计
        total_calls = sum(self.tool_call_counts.values())
        total_errors = sum(self.tool_error_counts.values())
        overall_error_rate = (total_errors / total_calls * 100) if total_calls > 0 else 0
        
        # 服务器正常运行时间
        uptime = (datetime.now() - self.start_time).total_seconds()
        
        return {
            "server": {
                "uptime_seconds": uptime,
                "uptime_formatted": str(timedelta(seconds=int(uptime))),
                "start_time": self.start_time.isoformat()
            },
            "tool_metrics": {
                "total_calls": total_calls,
                "total_errors": total_errors,
                "overall_error_rate": f"{overall_error_rate:.2f}%",
                "unique_tools_called": len(self.tool_call_counts),
                "call_counts": dict(self.tool_call_counts),
                "error_counts": dict(self.tool_error_counts),
                "error_rates": {k: f"{v:.2f}%" for k, v in error_rates.items()},
                "avg_execution_times": {k: f"{v:.3f}s" for k, v in avg_execution_times.items()}
            },
            "recent_errors": list(self.recent_errors)[-10:],  # 最近10个错误
            "top_tools": self._get_top_tools(),
            "performance": self._get_performance_stats()
        }
    
    def _get_top_tools(self) -> Dict[str, List[Dict[str, Any]]]:
        """获取使用最多的工具统计"""
        # 按调用次数排序
        top_by_calls = sorted(
            self.tool_call_counts.items(),
            key=lambda x: x[1],
            reverse=True
        )[:5]
        
        # 按错误次数排序
        top_by_errors = sorted(
            self.tool_error_counts.items(),
            key=lambda x: x[1],
            reverse=True
        )[:5]
        
        return {
            "most_called": [
                {"tool_name": name, "calls": count}
                for name, count in top_by_calls
            ],
            "most_errors": [
                {"tool_name": name, "errors": count}
                for name, count in top_by_errors if count > 0
            ]
        }
    
    def _get_performance_stats(self) -> Dict[str, Any]:
        """获取性能统计"""
        all_times = []
        for times in self.tool_execution_times.values():
            all_times.extend(times)
        
        if not all_times:
            return {"message": "无执行数据"}
        
        all_times.sort()
        n = len(all_times)
        
        return {
            "total_executions": n,
            "min_time": f"{min(all_times):.3f}s",
            "max_time": f"{max(all_times):.3f}s",
            "avg_time": f"{sum(all_times) / n:.3f}s",
            "median_time": f"{all_times[n // 2]:.3f}s",
            "p95_time": f"{all_times[int(n * 0.95)]:.3f}s",
            "p99_time": f"{all_times[int(n * 0.99)]:.3f}s"
        }
    
    def get_prometheus_metrics(self) -> str:
        """获取Prometheus格式的指标"""
        if not self.enable_prometheus:
            return "# Prometheus metrics not available\n"
        
        return generate_latest(self.registry).decode('utf-8')
    
    def reset_metrics(self) -> None:
        """重置所有指标"""
        self.tool_call_counts.clear()
        self.tool_error_counts.clear()
        self.tool_execution_times.clear()
        self.recent_errors.clear()
        self.start_time = datetime.now()
        
        logger.info("监控指标已重置")
    
    async def close(self) -> None:
        """关闭监控中间件"""
        logger.info("监控中间件已关闭")
