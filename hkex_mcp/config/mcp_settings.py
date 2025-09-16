# -*- coding: utf-8 -*-
"""
MCP服务器配置设置

统一管理MCP服务器的各种配置参数。
"""

from typing import Dict, Any, List, Optional

from pydantic import validator
from pydantic_settings import BaseSettings


class MCPSettings(BaseSettings):
    """MCP服务器配置类"""

    # 服务器基础配置
    mcp_server_name: str = "hkex-agent-mcp-server"
    mcp_server_version: str = "1.0.0"
    mcp_server_description: str = "港交所企业行动字段提取智能代理MCP服务"

    # 传输配置
    mcp_transport: str = "http"  # http, stdio, sse
    mcp_http_host: str = "0.0.0.0"
    mcp_http_port: int = 8080
    
    # SSE特定配置
    mcp_sse_port: int = 8169  # SSE服务器默认端口
    mcp_sse_heartbeat_interval: int = 30  # SSE心跳间隔（秒）
    mcp_sse_max_connections: int = 100  # 最大SSE连接数
    mcp_sse_connection_timeout: int = 300  # SSE连接超时（秒）
    mcp_sse_enable_compression: bool = True  # 是否启用压缩
    mcp_sse_buffer_size: int = 1024  # SSE缓冲区大小

    # 工具配置
    mcp_max_tools: int = 50
    mcp_tool_timeout: int = 300  # 5分钟
    mcp_enable_caching: bool = True
    mcp_cache_ttl: int = 300  # 5分钟

    # Redis缓存配置
    redis_host: str = "localhost"
    redis_port: int = 6379
    redis_db: int = 0
    redis_password: Optional[str] = None
    redis_ssl: bool = False

    # 监控配置
    mcp_enable_metrics: bool = True
    mcp_metrics_port: int = 9090
    mcp_metrics_path: str = "/metrics"

    # 断路器配置
    circuit_breaker_failure_threshold: int = 5
    circuit_breaker_recovery_timeout: int = 60
    circuit_breaker_expected_exception: str = "Exception"

    # 日志配置
    mcp_log_level: str = "INFO"
    mcp_log_format: str = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    mcp_log_file: str = "logs/mcp_server.log"

    # 性能配置
    mcp_connection_pool_size: int = 10
    mcp_request_timeout: int = 30
    mcp_max_concurrent_requests: int = 100

    # 所有Agent的字段提取配置
    # Rights Issue Expert V2特定配置
    rights_issue_default_fields: List[str] = ["股票代码", "公司名称", "公告日期", "供股价（港币）", "供股比例",
        "现价（港币）", "状态"]
    rights_issue_max_extraction_time: int = 180  # 3分钟（比原来快）
    
    # Placement Expert V1特定配置
    placement_default_fields: List[str] = ["股票代码", "公司名称", "公告日期", "配股价（港币）", "新股比例",
        "现价（港币）", "状态"]
    placement_max_extraction_time: int = 150  # 2.5分钟
    
    # Consolidation Expert V1特定配置
    consolidation_default_fields: List[str] = ["股票代码", "公司名称", "公告日期", "合股比例", "状态"]
    consolidation_max_extraction_time: int = 120  # 2分钟
    
    # Stock Split Expert V1特定配置
    stock_split_default_fields: List[str] = ["股票代码", "公司名称", "公告日期", "拆股比例", "状态"]
    stock_split_max_extraction_time: int = 120  # 2分钟
    
    # Half New Stock Expert V1特定配置
    halfnew_stock_default_fields: List[str] = ["股票代码", "公司名称", "上市日期", "发行价", "现价", "表现"]
    halfnew_stock_max_extraction_time: int = 90   # 1.5分钟
    
    # 通用字段提取配置
    enable_field_extraction_only: bool = True  # 全局仅字段提取模式
    default_completeness_target: float = 0.85  # 默认完整率目标
    
    # 流式工具配置
    stream_tools_enabled: bool = True  # 是否启用流式工具
    stream_progress_interval: float = 0.3  # 进度更新间隔（秒）
    stream_chunk_size: int = 1024  # 流式数据块大小
    stream_max_duration: int = 600  # 最大流式执行时间（秒）
    stream_enable_progress: bool = True  # 是否默认启用进度推送
    stream_buffer_timeout: float = 1.0  # 流式缓冲超时（秒）

    class Config:
        env_file = ".env"
        env_prefix = "MCP_"
        case_sensitive = False
        extra = "ignore"  # 忽略额外的配置字段

    @validator('mcp_transport')
    def validate_transport(cls, v):
        if v not in ['http', 'stdio', 'sse']:
            raise ValueError('mcp_transport must be one of "http", "stdio", or "sse"')
        return v

    @validator('mcp_log_level')
    def validate_log_level(cls, v):
        valid_levels = ['DEBUG', 'INFO', 'WARNING', 'ERROR', 'CRITICAL']
        if v.upper() not in valid_levels:
            raise ValueError(f'mcp_log_level must be one of {valid_levels}')
        return v.upper()

    def get_redis_url(self) -> str:
        """获取Redis连接URL"""
        scheme = "rediss" if self.redis_ssl else "redis"
        auth = f":{self.redis_password}@" if self.redis_password else ""
        return f"{scheme}://{auth}{self.redis_host}:{self.redis_port}/{self.redis_db}"

    def get_tool_config(self) -> Dict[str, Any]:
        """获取工具配置"""
        return {
            "max_tools": self.mcp_max_tools, 
            "tool_timeout": self.mcp_tool_timeout,
            "enable_caching": self.mcp_enable_caching, 
            "cache_ttl": self.mcp_cache_ttl,
            "rights_issue_config": {
                "default_fields": self.rights_issue_default_fields,
                "max_analysis_time": self.rights_issue_max_analysis_time,
                "enable_detailed_analysis": self.rights_issue_enable_detailed_analysis
            },
            "stream_config": {
                "enabled": self.stream_tools_enabled,
                "progress_interval": self.stream_progress_interval,
                "chunk_size": self.stream_chunk_size,
                "max_duration": self.stream_max_duration,
                "enable_progress": self.stream_enable_progress,
                "buffer_timeout": self.stream_buffer_timeout
            }
        }

    def get_middleware_config(self) -> Dict[str, Any]:
        """获取中间件配置"""
        return {
            "cache": {"enabled": self.mcp_enable_caching, "redis_url": self.get_redis_url(), "ttl": self.mcp_cache_ttl},
            "metrics": {"enabled": self.mcp_enable_metrics, "port": self.mcp_metrics_port,
                "path": self.mcp_metrics_path},
            "circuit_breaker": {"failure_threshold": self.circuit_breaker_failure_threshold,
                "recovery_timeout": self.circuit_breaker_recovery_timeout,
                "expected_exception": self.circuit_breaker_expected_exception}}

    def get_sse_config(self) -> Dict[str, Any]:
        """获取SSE配置"""
        return {
            "port": self.mcp_sse_port,
            "heartbeat_interval": self.mcp_sse_heartbeat_interval,
            "max_connections": self.mcp_sse_max_connections,
            "connection_timeout": self.mcp_sse_connection_timeout,
            "enable_compression": self.mcp_sse_enable_compression,
            "buffer_size": self.mcp_sse_buffer_size,
            "host": self.mcp_http_host
        }


# 全局配置实例
_settings_instance = None


def get_mcp_settings() -> MCPSettings:
    """获取MCP设置的单例实例"""
    global _settings_instance
    if _settings_instance is None:
        _settings_instance = MCPSettings()
    return _settings_instance


def reload_mcp_settings() -> MCPSettings:
    """重新加载MCP设置"""
    global _settings_instance
    _settings_instance = None
    return get_mcp_settings()
