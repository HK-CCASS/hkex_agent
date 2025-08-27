"""
HKEX Agent MCP服务模块

Model Context Protocol (MCP) 服务实现，将HKEX Agent的分析能力
通过标准MCP协议暴露给AI工具使用。

主要组件：
- server/: MCP服务器核心实现
- tools/: MCP工具定义和实现
- middleware/: 缓存、监控、错误处理中间件
- config/: 配置管理
- utils/: 工具辅助函数

版本: 1.0.0
作者: HKEX分析团队
"""

__version__ = "1.0.0"
__author__ = "HKEX分析团队"

# 导出主要组件
from .server.hkex_mcp_server import HKEXMCPServer

__all__ = ["HKEXMCPServer"]
