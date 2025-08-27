# -*- coding: utf-8 -*-
"""
MCP错误处理中间件

统一处理MCP服务中的各种错误和异常。
"""

import logging
import traceback
import json
from typing import Dict, Any, Optional
from datetime import datetime

logger = logging.getLogger(__name__)


class MCPErrorHandler:
    """MCP错误处理器"""
    
    def __init__(self):
        self.error_count = 0
        self.error_history = []
    
    def format_error(
        self,
        error: Exception,
        tool_name: Optional[str] = None,
        arguments: Optional[Dict[str, Any]] = None,
        include_traceback: bool = False
    ) -> str:
        """
        格式化错误信息
        
        Args:
            error: 异常对象
            tool_name: 工具名称
            arguments: 工具参数
            include_traceback: 是否包含堆栈跟踪
            
        Returns:
            格式化的错误信息
        """
        self.error_count += 1
        
        # 记录错误历史
        error_record = {
            "timestamp": datetime.now().isoformat(),
            "error_type": type(error).__name__,
            "error_message": str(error),
            "tool_name": tool_name,
            "arguments": arguments
        }
        
        if include_traceback:
            error_record["traceback"] = traceback.format_exc()
        
        self.error_history.append(error_record)
        
        # 只保留最近100个错误
        if len(self.error_history) > 100:
            self.error_history.pop(0)
        
        # 格式化错误消息
        error_msg = f"[{type(error).__name__}] {str(error)}"
        
        if tool_name:
            error_msg = f"工具 '{tool_name}' 执行失败: {error_msg}"
        
        if arguments and logger.isEnabledFor(logging.DEBUG):
            # 在调试模式下包含参数信息
            args_str = json.dumps(arguments, ensure_ascii=False, indent=2)
            error_msg += f"\n参数: {args_str}"
        
        if include_traceback:
            error_msg += f"\n堆栈跟踪:\n{traceback.format_exc()}"
        
        return error_msg
    
    def handle_tool_error(
        self,
        error: Exception,
        tool_name: str,
        arguments: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        处理工具执行错误
        
        Args:
            error: 异常对象
            tool_name: 工具名称
            arguments: 工具参数
            
        Returns:
            错误响应字典
        """
        error_msg = self.format_error(error, tool_name, arguments)
        
        # 根据错误类型提供不同的处理建议
        suggestions = self._get_error_suggestions(error, tool_name)
        
        return {
            "error": True,
            "error_type": type(error).__name__,
            "error_message": str(error),
            "tool_name": tool_name,
            "timestamp": datetime.now().isoformat(),
            "suggestions": suggestions,
            "retry_recommended": self._should_retry(error)
        }
    
    def _get_error_suggestions(self, error: Exception, tool_name: str) -> list:
        """根据错误类型提供处理建议"""
        suggestions = []
        
        error_type = type(error).__name__
        error_msg = str(error).lower()
        
        # 网络相关错误
        if "connection" in error_msg or "timeout" in error_msg:
            suggestions.extend([
                "检查网络连接",
                "稍后重试",
                "检查服务是否正常运行"
            ])
        
        # 权限相关错误
        elif "permission" in error_msg or "access" in error_msg or "forbidden" in error_msg:
            suggestions.extend([
                "检查访问权限",
                "验证认证信息",
                "联系管理员"
            ])
        
        # 参数相关错误
        elif "parameter" in error_msg or "argument" in error_msg or "validation" in error_msg:
            suggestions.extend([
                "检查输入参数格式",
                "确认必需参数是否完整",
                "参考工具文档"
            ])
        
        # 数据相关错误
        elif "data" in error_msg or "not found" in error_msg:
            suggestions.extend([
                "检查数据是否存在",
                "确认查询条件",
                "尝试不同的参数"
            ])
        
        # 系统资源错误
        elif "memory" in error_msg or "resource" in error_msg:
            suggestions.extend([
                "系统资源不足",
                "稍后重试",
                "联系系统管理员"
            ])
        
        # 通用建议
        if not suggestions:
            suggestions.extend([
                "检查输入参数",
                "查看日志获取详细信息",
                "如问题持续，请联系技术支持"
            ])
        
        return suggestions
    
    def _should_retry(self, error: Exception) -> bool:
        """判断是否建议重试"""
        error_msg = str(error).lower()
        error_type = type(error).__name__
        
        # 网络临时性错误建议重试
        if any(keyword in error_msg for keyword in [
            "timeout", "connection", "network", "temporary", "unavailable"
        ]):
            return True
        
        # 系统资源不足建议重试
        if any(keyword in error_msg for keyword in [
            "memory", "resource", "busy", "overload"
        ]):
            return True
        
        # 参数错误不建议重试
        if any(keyword in error_msg for keyword in [
            "parameter", "argument", "validation", "invalid", "missing"
        ]):
            return False
        
        # 权限错误不建议重试
        if any(keyword in error_msg for keyword in [
            "permission", "access", "forbidden", "unauthorized"
        ]):
            return False
        
        # 默认不建议重试
        return False
    
    def get_error_stats(self) -> Dict[str, Any]:
        """获取错误统计信息"""
        if not self.error_history:
            return {
                "total_errors": 0,
                "error_types": {},
                "tool_errors": {},
                "recent_errors": []
            }
        
        # 统计错误类型
        error_types = {}
        tool_errors = {}
        
        for error_record in self.error_history:
            error_type = error_record["error_type"]
            tool_name = error_record.get("tool_name", "unknown")
            
            error_types[error_type] = error_types.get(error_type, 0) + 1
            tool_errors[tool_name] = tool_errors.get(tool_name, 0) + 1
        
        return {
            "total_errors": len(self.error_history),
            "error_types": error_types,
            "tool_errors": tool_errors,
            "recent_errors": self.error_history[-5:],  # 最近5个错误
            "error_rate": {
                "last_hour": self._get_error_rate_last_hour(),
                "current_session": len(self.error_history)
            }
        }
    
    def _get_error_rate_last_hour(self) -> int:
        """获取最近一小时的错误数量"""
        now = datetime.now()
        one_hour_ago = now.replace(hour=now.hour-1) if now.hour > 0 else now.replace(hour=23)
        
        count = 0
        for error_record in self.error_history:
            error_time = datetime.fromisoformat(error_record["timestamp"])
            if error_time >= one_hour_ago:
                count += 1
        
        return count
    
    def reset_error_history(self) -> None:
        """重置错误历史"""
        self.error_history.clear()
        self.error_count = 0
        logger.info("错误历史已重置")
