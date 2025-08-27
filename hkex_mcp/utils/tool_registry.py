# -*- coding: utf-8 -*-
"""
MCP工具注册表

管理所有MCP工具的注册、查找和配置。
"""

import logging
from typing import Dict, List, Any, Optional, Callable
from dataclasses import dataclass, field
from datetime import datetime

logger = logging.getLogger(__name__)


@dataclass
class ToolInfo:
    """工具信息类"""
    name: str
    description: str
    parameters: List[Dict[str, Any]]
    handler: Callable
    enabled: bool = True
    version: str = "1.0.0"
    category: str = "general"
    tags: List[str] = field(default_factory=list)
    created_at: datetime = field(default_factory=datetime.now)
    last_used: Optional[datetime] = None
    usage_count: int = 0
    stream_enabled: bool = False  # 新增：是否支持流式处理
    
    def to_mcp_tool_definition(self) -> Dict[str, Any]:
        """转换为MCP工具定义格式"""
        return {
            "name": self.name,
            "description": self.description,
            "inputSchema": {
                "type": "object",
                "properties": {
                    param["name"]: {
                        "type": param.get("type", "string"),
                        "description": param.get("description", ""),
                        **({"enum": param["enum"]} if "enum" in param else {}),
                        **({"default": param["default"]} if "default" in param else {}),
                    }
                    for param in self.parameters
                },
                "required": [
                    param["name"] for param in self.parameters 
                    if param.get("required", False)
                ]
            },
            "stream_enabled": self.stream_enabled,  # 新增：流式支持标识
            "version": self.version,
            "category": self.category,
            "tags": self.tags
        }


class ToolRegistry:
    """工具注册表类"""
    
    def __init__(self):
        self._tools: Dict[str, ToolInfo] = {}
        self._categories: Dict[str, List[str]] = {}
        logger.info("工具注册表已初始化")
    
    def register_tool(self, tool_info: ToolInfo) -> bool:
        """
        注册工具
        
        Args:
            tool_info: 工具信息
            
        Returns:
            bool: 注册是否成功
        """
        try:
            if tool_info.name in self._tools:
                logger.warning(f"工具 {tool_info.name} 已存在，将被覆盖")
            
            self._tools[tool_info.name] = tool_info
            
            # 更新分类索引
            if tool_info.category not in self._categories:
                self._categories[tool_info.category] = []
            
            if tool_info.name not in self._categories[tool_info.category]:
                self._categories[tool_info.category].append(tool_info.name)
            
            logger.info(f"工具 {tool_info.name} 注册成功，分类: {tool_info.category}")
            return True
            
        except Exception as e:
            logger.error(f"工具注册失败: {tool_info.name}, 错误: {e}")
            return False
    
    def get_tool(self, name: str) -> Optional[ToolInfo]:
        """获取工具信息"""
        return self._tools.get(name)
    
    def list_tools(self, category: Optional[str] = None, enabled_only: bool = True) -> List[ToolInfo]:
        """
        列出工具
        
        Args:
            category: 工具分类筛选
            enabled_only: 只返回启用的工具
            
        Returns:
            List[ToolInfo]: 工具列表
        """
        tools = list(self._tools.values())
        
        if enabled_only:
            tools = [tool for tool in tools if tool.enabled]
        
        if category:
            tools = [tool for tool in tools if tool.category == category]
        
        return sorted(tools, key=lambda x: x.name)
    
    def get_tool_names(self, category: Optional[str] = None, enabled_only: bool = True) -> List[str]:
        """获取工具名称列表"""
        tools = self.list_tools(category, enabled_only)
        return [tool.name for tool in tools]
    
    def get_categories(self) -> List[str]:
        """获取所有分类"""
        return list(self._categories.keys())
    
    def get_tools_by_category(self, category: str) -> List[ToolInfo]:
        """按分类获取工具"""
        if category not in self._categories:
            return []
        
        return [
            self._tools[name] for name in self._categories[category]
            if name in self._tools and self._tools[name].enabled
        ]
    
    def get_stream_tools(self) -> List[ToolInfo]:
        """获取支持流式处理的工具"""
        return [
            tool for tool in self._tools.values()
            if tool.enabled and tool.stream_enabled
        ]
    
    def is_stream_tool(self, name: str) -> bool:
        """检查工具是否支持流式处理"""
        tool = self.get_tool(name)
        return tool is not None and tool.stream_enabled
    
    def enable_tool(self, name: str) -> bool:
        """启用工具"""
        if name in self._tools:
            self._tools[name].enabled = True
            logger.info(f"工具 {name} 已启用")
            return True
        return False
    
    def disable_tool(self, name: str) -> bool:
        """禁用工具"""
        if name in self._tools:
            self._tools[name].enabled = False
            logger.info(f"工具 {name} 已禁用")
            return True
        return False
    
    def remove_tool(self, name: str) -> bool:
        """移除工具"""
        if name in self._tools:
            tool_info = self._tools[name]
            del self._tools[name]
            
            # 从分类索引中移除
            if tool_info.category in self._categories:
                if name in self._categories[tool_info.category]:
                    self._categories[tool_info.category].remove(name)
                
                # 如果分类为空，删除分类
                if not self._categories[tool_info.category]:
                    del self._categories[tool_info.category]
            
            logger.info(f"工具 {name} 已移除")
            return True
        return False
    
    def update_tool_usage(self, name: str) -> None:
        """更新工具使用统计"""
        if name in self._tools:
            self._tools[name].usage_count += 1
            self._tools[name].last_used = datetime.now()
    
    def get_usage_stats(self) -> Dict[str, Any]:
        """获取使用统计"""
        total_tools = len(self._tools)
        enabled_tools = len([t for t in self._tools.values() if t.enabled])
        total_usage = sum(t.usage_count for t in self._tools.values())
        
        most_used = None
        if self._tools:
            most_used = max(self._tools.values(), key=lambda x: x.usage_count)
        
        return {
            "total_tools": total_tools,
            "enabled_tools": enabled_tools,
            "disabled_tools": total_tools - enabled_tools,
            "total_usage": total_usage,
            "categories": len(self._categories),
            "most_used_tool": {
                "name": most_used.name,
                "usage_count": most_used.usage_count,
                "last_used": most_used.last_used
            } if most_used else None
        }
    
    def to_mcp_tools_list(self) -> List[Dict[str, Any]]:
        """转换为MCP工具列表格式"""
        enabled_tools = self.list_tools(enabled_only=True)
        return [tool.to_mcp_tool_definition() for tool in enabled_tools]
    
    def __len__(self) -> int:
        """返回工具数量"""
        return len([t for t in self._tools.values() if t.enabled])
    
    def __contains__(self, name: str) -> bool:
        """检查工具是否存在且启用"""
        return name in self._tools and self._tools[name].enabled
    
    def __iter__(self):
        """遍历启用的工具"""
        return iter(self.list_tools(enabled_only=True))
