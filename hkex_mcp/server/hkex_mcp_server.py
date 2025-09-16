# -*- coding: utf-8 -*-
"""
HKEX Agent MCP服务器核心实现

基于MCP协议的港交所智能分析代理服务器，
支持HTTP和Stdio传输模式。
"""

import asyncio
import json
import logging
from datetime import datetime
from typing import Dict, Any, List, Optional, Callable, AsyncGenerator

import mcp.server.session
import mcp.server.stdio
import mcp.types as types
from fastapi import FastAPI, HTTPException
from mcp.server import Server
from sse_starlette.sse import EventSourceResponse

from ..config.mcp_settings import get_mcp_settings
from ..middleware.cache_middleware import MCPCacheMiddleware
from ..middleware.circuit_breaker import CircuitBreaker
from ..middleware.error_handler import MCPErrorHandler
from ..middleware.metrics_middleware import MCPMetricsMiddleware
from ..utils.tool_registry import ToolRegistry

logger = logging.getLogger(__name__)


class HKEXMCPServer:
    """
    HKEX Agent MCP服务器

    提供港交所企业行动字段提取的MCP服务，支持：
    - Rights Issue Expert V2字段提取工具
    - Placement Expert V1字段提取工具
    - Consolidation Expert V1字段提取工具
    - Stock Split Expert V1字段提取工具
    - Half New Stock Expert V1字段提取工具
    - HTTP和Stdio传输模式
    - 缓存、监控、错误处理中间件
    - 工具动态注册和管理
    """

    def __init__(self, fastapi_app: Optional[FastAPI] = None):
        """
        初始化MCP服务器
        
        Args:
            fastapi_app: FastAPI应用实例（HTTP模式使用）
        """
        self.settings = get_mcp_settings()
        self.app = fastapi_app
        self._initialized = False

        # 核心组件
        self.tool_registry = ToolRegistry()
        self.mcp_server = Server(self.settings.mcp_server_name)

        # 中间件组件
        self.cache_middleware: Optional[MCPCacheMiddleware] = None
        self.metrics_middleware: Optional[MCPMetricsMiddleware] = None
        self.circuit_breaker: Optional[CircuitBreaker] = None
        self.error_handler = MCPErrorHandler()

        # 会话管理
        self._sessions: Dict[str, Any] = {}
        self._session_lock = asyncio.Lock()

        logger.info(f"HKEX MCP服务器初始化：{self.settings.mcp_server_name}")

    async def initialize(self) -> None:
        """异步初始化MCP服务器"""
        if self._initialized:
            return

        try:
            logger.info("开始初始化MCP服务器组件...")

            # 初始化中间件
            await self._initialize_middleware()

            # 注册MCP处理器
            self._register_mcp_handlers()

            # 注册工具
            await self._register_tools()

            # 初始化FastAPI路由（HTTP模式）
            if self.app:
                self._setup_fastapi_routes()

            self._initialized = True
            logger.info("MCP服务器初始化完成")

        except Exception as e:
            logger.error(f"MCP服务器初始化失败: {e}")
            raise

    async def _initialize_middleware(self) -> None:
        """初始化中间件组件"""
        try:
            # 缓存中间件
            if self.settings.mcp_enable_caching:
                self.cache_middleware = MCPCacheMiddleware()
                await self.cache_middleware.initialize()
                logger.info("缓存中间件已启用")

            # 监控中间件
            if self.settings.mcp_enable_metrics:
                self.metrics_middleware = MCPMetricsMiddleware()
                logger.info("监控中间件已启用")

            # 断路器 - 设置300秒超时以支持复杂的供股分析（股价API重试：3×30秒 + 分析缓冲）
            self.circuit_breaker = CircuitBreaker(failure_threshold=self.settings.circuit_breaker_failure_threshold,
                recovery_timeout=self.settings.circuit_breaker_recovery_timeout,
                timeout=300.0)  # 300秒超时，覆盖多次API调用
            logger.info("断路器已启用")

        except Exception as e:
            logger.error(f"中间件初始化失败: {e}")
            raise

    def _register_mcp_handlers(self) -> None:
        """注册MCP协议处理器"""

        @self.mcp_server.list_tools()
        async def handle_list_tools() -> List[types.Tool]:
            """处理工具列表请求"""
            try:
                tools = []
                for tool_info in self.tool_registry.list_tools():
                    tool_def = tool_info.to_mcp_tool_definition()
                    tools.append(types.Tool(name=tool_def["name"], description=tool_def["description"],
                        inputSchema=tool_def["inputSchema"]))

                logger.info(f"返回 {len(tools)} 个可用工具")
                return tools

            except Exception as e:
                logger.error(f"获取工具列表失败: {e}")
                return []

        @self.mcp_server.call_tool()
        async def handle_call_tool(name: str, arguments: Dict[str, Any]) -> List[types.TextContent]:
            """处理工具调用请求"""
            return await self._execute_tool(name, arguments)

        @self.mcp_server.list_resources()
        async def handle_list_resources() -> List[types.Resource]:
            """处理资源列表请求"""
            return [types.Resource(uri="hkex://server/status", name="服务器状态", description="HKEX MCP服务器运行状态",
                mimeType="application/json"),
                types.Resource(uri="hkex://tools/usage-stats", name="工具使用统计", description="工具使用情况统计信息",
                    mimeType="application/json")]

        @self.mcp_server.read_resource()
        async def handle_read_resource(uri: str) -> str:
            """处理资源读取请求"""
            if uri == "hkex://server/status":
                status = await self._get_server_status()
                return json.dumps(status, ensure_ascii=False, indent=2)
            elif uri == "hkex://tools/usage-stats":
                stats = self.tool_registry.get_usage_stats()
                return json.dumps(stats, ensure_ascii=False, indent=2, default=str)
            else:
                raise ValueError(f"未知资源URI: {uri}")

    async def _execute_tool(self, tool_name: str, arguments: Dict[str, Any]) -> List[types.TextContent]:
        """
        执行工具调用
        
        Args:
            tool_name: 工具名称
            arguments: 工具参数
            
        Returns:
            List[types.TextContent]: 执行结果
        """
        start_time = datetime.now()

        try:
            # 获取工具信息
            tool_info = self.tool_registry.get_tool(tool_name)
            if not tool_info or not tool_info.enabled:
                raise ValueError(f"工具 {tool_name} 不存在或已禁用")

            # 检查缓存
            cache_key = None
            if self.cache_middleware:
                cache_key = self.cache_middleware.generate_cache_key(tool_name, arguments)
                cached_result = await self.cache_middleware.get_cached_result(cache_key)
                if cached_result:
                    logger.info(f"工具 {tool_name} 使用缓存结果")
                    return [
                        types.TextContent(type="text", text=json.dumps(cached_result, ensure_ascii=False, indent=2))]

            # 使用断路器执行工具
            async def execute():
                return await tool_info.handler(**arguments)

            if self.circuit_breaker:
                result = await self.circuit_breaker.call(execute)
            else:
                result = await execute()

            # 更新使用统计
            self.tool_registry.update_tool_usage(tool_name)

            # 缓存结果
            if self.cache_middleware and cache_key:
                await self.cache_middleware.cache_result(cache_key, result, self.settings.mcp_cache_ttl)

            # 更新监控指标
            if self.metrics_middleware:
                execution_time = (datetime.now() - start_time).total_seconds()
                self.metrics_middleware.record_tool_execution(tool_name, execution_time, success=True)

            # 格式化返回结果
            if isinstance(result, dict):
                result_text = json.dumps(result, ensure_ascii=False, indent=2)
            elif isinstance(result, str):
                result_text = result
            else:
                result_text = str(result)

            logger.info(f"工具 {tool_name} 执行成功，用时: {(datetime.now() - start_time).total_seconds():.2f}秒")

            return [types.TextContent(type="text", text=result_text)]

        except Exception as e:
            # 更新监控指标
            if self.metrics_middleware:
                execution_time = (datetime.now() - start_time).total_seconds()
                self.metrics_middleware.record_tool_execution(tool_name, execution_time, success=False)

            error_msg = self.error_handler.format_error(e, tool_name, arguments)
            logger.error(f"工具 {tool_name} 执行失败: {error_msg}")

            return [types.TextContent(type="text", text=f"工具执行失败: {error_msg}")]

    async def _execute_stream_tool(self, tool_name: str, arguments: Dict[str, Any]) -> AsyncGenerator[Dict[str, Any], None]:
        """
        执行流式工具调用
        
        Args:
            tool_name: 工具名称
            arguments: 工具参数
            
        Yields:
            Dict[str, Any]: 流式执行结果
        """
        start_time = datetime.now()
        
        try:
            # 获取工具信息
            tool_info = self.tool_registry.get_tool(tool_name)
            if not tool_info or not tool_info.enabled:
                raise ValueError(f"工具 {tool_name} 不存在或已禁用")
            
            if not tool_info.stream_enabled:
                raise ValueError(f"工具 {tool_name} 不支持流式处理")
            
            # 更新使用统计
            self.tool_registry.update_tool_usage(tool_name)
            
            logger.info(f"开始执行流式工具: {tool_name}")
            
            # 发送开始事件
            yield {
                "event": "stream_started",
                "data": {
                    "tool_name": tool_name,
                    "arguments": arguments,
                    "timestamp": datetime.now().isoformat()
                }
            }
            
            # 使用断路器执行工具
            async def execute_stream():
                # 调用工具的handler，应该返回AsyncGenerator
                handler_result = tool_info.handler(**arguments)
                if hasattr(handler_result, '__aiter__'):
                    # 异步生成器
                    async for chunk in handler_result:
                        yield chunk
                else:
                    # 如果不是异步生成器，作为单次结果发送
                    result = await handler_result if asyncio.iscoroutine(handler_result) else handler_result
                    yield {
                        "event": "stream_result",
                        "data": {
                            "result": result,
                            "timestamp": datetime.now().isoformat()
                        }
                    }
            
            # 执行流式工具（断路器暂时不支持流式，直接执行）
            async for chunk in execute_stream():
                yield chunk
            
            # 计算执行时间
            execution_time = (datetime.now() - start_time).total_seconds()
            
            # 发送完成事件
            yield {
                "event": "stream_completed",
                "data": {
                    "tool_name": tool_name,
                    "execution_time": execution_time,
                    "timestamp": datetime.now().isoformat()
                }
            }
            
            # 更新监控指标
            if self.metrics_middleware:
                self.metrics_middleware.record_tool_execution(
                    tool_name, execution_time, success=True
                )
            
            logger.info(f"流式工具 {tool_name} 执行完成，用时: {execution_time:.2f}秒")
            
        except Exception as e:
            # 更新监控指标
            if self.metrics_middleware:
                execution_time = (datetime.now() - start_time).total_seconds()
                self.metrics_middleware.record_tool_execution(
                    tool_name, execution_time, success=False
                )
            
            error_msg = self.error_handler.format_error(e, tool_name, arguments)
            logger.error(f"流式工具 {tool_name} 执行失败: {error_msg}")
            
            yield {
                "event": "stream_error",
                "data": {
                    "tool_name": tool_name,
                    "error": error_msg,
                    "timestamp": datetime.now().isoformat()
                }
            }

    async def _register_tools(self) -> None:
        """注册所有可用工具"""
        try:
            from ..tools.rights_issue_tools import RightsIssueTools
            from ..tools.placement_expert_tools import PlacementExpertTools
            from ..tools.consolidation_expert_tools import consolidation_tools
            from ..tools.halfnew_stock_expert_tools import HalfNewStockTools

            # 初始化Rights Issue工具
            rights_issue_tools = RightsIssueTools()
            await rights_issue_tools.initialize()

            # 注册Rights Issue工具到注册表
            rights_issue_tools.register_tools(self.tool_registry)

            # 初始化Placement Expert工具
            placement_expert_tools = PlacementExpertTools()
            await placement_expert_tools.initialize()

            # 注册Placement Expert工具到注册表
            placement_expert_tools.register_tools(self.tool_registry)

            # 初始化HalfNew Stock工具
            halfnew_stock_tools = HalfNewStockTools()
            await halfnew_stock_tools.initialize()

            # 注册HalfNew Stock工具到注册表
            halfnew_stock_tools.register_tools(self.tool_registry)

            # 注册Consolidation Expert工具
            self._register_consolidation_tools()

            # 更新监控指标
            if self.metrics_middleware:
                self.metrics_middleware.update_registered_tools_count(len(self.tool_registry))

            logger.info(f"工具注册完成，共注册 {len(self.tool_registry)} 个工具")

        except Exception as e:
            logger.error(f"工具注册失败: {e}")
            raise

    def _register_consolidation_tools(self) -> None:
        """注册合股专家工具"""
        try:
            from ..tools.consolidation_expert_tools import consolidation_tools
            from ..utils.tool_registry import ToolInfo
            
            # 注册合股分析工具
            analysis_tool = ToolInfo(
                name="consolidation_analysis_v1",
                description="合股分析主工具 - 对指定股票进行全面的合股分析，包括股本结构、财务影响、时间进程和影响评估等多个维度",
                parameters=[
                    {"name": "stock_code", "type": "string", "description": "股票代码，如'00700'或'00036'", "required": True},
                    {"name": "company_name", "type": "string", "description": "公司名称（可选）", "required": False},
                    {"name": "announcement_date", "type": "string", "description": "公告日期（可选）", "required": False},
                    {"name": "include_raw_data", "type": "boolean", "description": "是否包含原始提取数据，默认false", "required": False}
                ],
                handler=consolidation_tools.consolidation_analysis_v1,
                category="合股分析",
                tags=["consolidation", "analysis", "expert"]
            )
            self.tool_registry.register_tool(analysis_tool)
            
            # 注册合股摘要工具
            summary_tool = ToolInfo(
                name="consolidation_summary",
                description="获取合股分析摘要 - 快速获取合股的关键信息摘要",
                parameters=[
                    {"name": "stock_code", "type": "string", "description": "股票代码", "required": True}
                ],
                handler=consolidation_tools.get_consolidation_summary,
                category="合股分析",
                tags=["consolidation", "summary"]
            )
            self.tool_registry.register_tool(summary_tool)
            
            # 注册批量合股分析工具
            batch_tool = ToolInfo(
                name="batch_consolidation_analysis", 
                description="批量合股分析 - 对多个股票进行并行的合股分析",
                parameters=[
                    {"name": "stock_codes", "type": "array", "description": "股票代码列表", "required": True},
                    {"name": "max_concurrent", "type": "integer", "description": "最大并发数量，默认3", "required": False}
                ],
                handler=consolidation_tools.batch_consolidation_analysis,
                category="合股分析",
                tags=["consolidation", "batch", "analysis"]
            )
            self.tool_registry.register_tool(batch_tool)
            
            # 注册健康检查工具
            health_tool = ToolInfo(
                name="consolidation_health_check",
                description="合股专家工具健康检查",
                parameters=[],
                handler=consolidation_tools.health_check,
                category="系统管理",
                tags=["health", "check", "consolidation"]
            )
            self.tool_registry.register_tool(health_tool)
            
            logger.info("合股专家工具注册完成：4个工具")
            
        except Exception as e:
            logger.error(f"合股专家工具注册失败: {e}")
            raise

    def _setup_fastapi_routes(self) -> None:
        """设置FastAPI路由（HTTP模式）"""
        if not self.app:
            return

        @self.app.get("/mcp/tools")
        async def list_mcp_tools():
            """获取MCP工具列表"""
            try:
                tools = self.tool_registry.to_mcp_tools_list()
                return {"tools": tools, "count": len(tools)}
            except Exception as e:
                raise HTTPException(status_code=500, detail=str(e))

        @self.app.post("/mcp/tools/{tool_name}/call")
        async def call_mcp_tool(tool_name: str, arguments: Dict[str, Any]):
            """调用MCP工具"""
            try:
                results = await self._execute_tool(tool_name, arguments)
                return {"results": [{"type": r.type, "text": r.text} for r in results]}
            except Exception as e:
                raise HTTPException(status_code=500, detail=str(e))

        @self.app.get("/mcp/status")
        async def get_mcp_status():
            """获取MCP服务器状态"""
            return await self._get_server_status()

        @self.app.get("/mcp/metrics")
        async def get_mcp_metrics():
            """获取MCP监控指标"""
            if self.metrics_middleware:
                return self.metrics_middleware.get_metrics()
            return {"message": "监控未启用"}

    async def _get_server_status(self) -> Dict[str, Any]:
        """获取服务器状态"""
        return {"server_name": self.settings.mcp_server_name, "version": self.settings.mcp_server_version,
            "status": "running" if self._initialized else "initializing", "transport": self.settings.mcp_transport,
            "tools_count": len(self.tool_registry), "uptime": (datetime.now() - datetime.now()).total_seconds(),  # 简化版
            "settings": {"caching_enabled": self.settings.mcp_enable_caching,
                "metrics_enabled": self.settings.mcp_enable_metrics, "max_tools": self.settings.mcp_max_tools}}

    async def run_stdio_server(self) -> None:
        """运行Stdio模式MCP服务器"""
        if not self._initialized:
            await self.initialize()

        logger.info("启动Stdio MCP服务器...")

        async with mcp.server.stdio.stdio_server() as (read_stream, write_stream):
            await self.mcp_server.run(read_stream, write_stream,
                mcp.server.session.ServerSession.create_server_params())

    async def run_http_server(self) -> None:
        """运行HTTP模式MCP服务器"""
        if not self._initialized:
            await self.initialize()

        if not self.app:
            raise RuntimeError("HTTP模式需要FastAPI应用实例")

        logger.info("HTTP MCP服务器集成到FastAPI应用")

    async def run_sse_server(self) -> None:
        """运行SSE模式MCP服务器"""
        if not self._initialized:
            await self.initialize()

        logger.info("启动SSE MCP服务器...")

        try:
            from fastapi import FastAPI
            from sse_starlette.sse import EventSourceResponse
            import uvicorn

            # 创建专门的SSE应用
            app = FastAPI(title="HKEX Agent MCP SSE Server", description="港交所供股分析智能代理MCP SSE服务",
                version="1.0.0")

            # 添加CORS支持
            from fastapi.middleware.cors import CORSMiddleware
            app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_credentials=True, allow_methods=["*"],
                allow_headers=["*"], )

            # 根路径端点
            @app.get("/")
            async def root():
                """根路径 - 返回服务器信息"""
                return {
                    "service": "HKEX Agent MCP SSE Server",
                    "version": self.settings.mcp_server_version,
                    "status": "running",
                    "timestamp": datetime.now().isoformat(),
                    "endpoints": {
                        "sse": "/sse",
                        "status": "/status", 
                        "tools": "/tools",
                        "tool_call": "/tools/{tool_name}/call",
                        "tool_stream": "/tools/{tool_name}/stream"
                    },
                    "tools_count": len(self.tool_registry)
                }

            # SSE端点 - 标准MCP协议流
            @app.get("/sse")
            async def sse_endpoint():
                """SSE端点用于MCP通信 - 符合MCP协议标准"""

                async def event_generator():
                    # 首先发送服务器信息，让客户端知道这是MCP服务器
                    server_info = {
                        "jsonrpc": "2.0",
                        "result": {
                            "protocolVersion": "2024-11-05",
                            "capabilities": {
                                "tools": {"listChanged": False}
                            },
                            "serverInfo": {
                                "name": "hkex-agent-mcp-server",
                                "version": "1.0.0"
                            }
                        }
                    }
                    
                    yield {
                        "event": "server_info",
                        "data": json.dumps(server_info, ensure_ascii=False)
                    }
                    
                    # 发送可用工具列表
                    tools_list = self.tool_registry.to_mcp_tools_list()
                    tools_response = {
                        "jsonrpc": "2.0",
                        "result": {
                            "tools": tools_list
                        }
                    }
                    
                    yield {
                        "event": "tools_list",
                        "data": json.dumps(tools_response, ensure_ascii=False)
                    }

                    # 根据MCP协议，发送endpoint事件告知客户端POST URI
                    endpoint_uri = f"http://{host}:{port}/mcp/messages"
                    yield {
                        "event": "endpoint", 
                        "data": endpoint_uri
                    }

                    # 保持连接活跃，发送心跳
                    while True:
                        await asyncio.sleep(30)  # 30秒心跳间隔
                        yield {
                            "event": "heartbeat",
                            "data": json.dumps({"timestamp": datetime.now().isoformat()}, ensure_ascii=False)
                        }
                        
                return EventSourceResponse(event_generator())

            # MCP SSE 端点 - 符合 Cursor 期望
            @app.get("/mcp/sse")
            async def mcp_sse_endpoint():
                """MCP SSE 端点 - 为 Cursor 客户端优化"""
                
                async def mcp_event_generator():
                    try:
                        # 发送初始化信息
                        init_response = {
                            "jsonrpc": "2.0",
                            "id": "init",
                            "result": {
                                "protocolVersion": "2024-11-05",
                                "capabilities": {
                                    "tools": {"listChanged": False}
                                },
                                "serverInfo": {
                                    "name": "hkex-rights-issue-analyzer-sse",
                                    "version": "1.0.0"
                                }
                            }
                        }
                        yield {
                            "event": "message",
                            "data": json.dumps(init_response, ensure_ascii=False)
                        }
                        
                        # 发送工具列表
                        tools_list = self.tool_registry.to_mcp_tools_list()
                        tools_response = {
                            "jsonrpc": "2.0", 
                            "id": "tools",
                            "result": {
                                "tools": tools_list
                            }
                        }
                        yield {
                            "event": "message",
                            "data": json.dumps(tools_response, ensure_ascii=False)
                        }
                        
                        # 保持连接
                        while True:
                            await asyncio.sleep(30)
                            heartbeat = {
                                "event": "heartbeat",
                                "timestamp": datetime.now().isoformat()
                            }
                            yield {
                                "event": "heartbeat",
                                "data": json.dumps(heartbeat, ensure_ascii=False)
                            }
                            
                    except Exception as e:
                        logger.error(f"MCP SSE 错误: {e}")
                        error_response = {
                            "jsonrpc": "2.0",
                            "error": {
                                "code": -32603,
                                "message": str(e)
                            }
                        }
                        yield {
                            "event": "error",
                            "data": json.dumps(error_response, ensure_ascii=False)
                        }
                
                return EventSourceResponse(mcp_event_generator())

            # 工具调用端点
            @app.post("/tools/{tool_name}/call")
            async def call_tool_sse(tool_name: str, arguments: dict):
                """SSE模式下的工具调用"""
                try:
                    results = await self._execute_tool(tool_name, arguments)
                    return {"success": True, "tool_name": tool_name,
                        "results": [{"type": r.type, "text": r.text} for r in results]}
                except Exception as e:
                    return {"success": False, "tool_name": tool_name, "error": str(e)}

            # 支持GET方法的工具调用端点（兼容性）
            @app.get("/tools/{tool_name}/call")
            async def get_tool_info(tool_name: str):
                """获取工具信息（GET方法支持）"""
                tool_info = self.tool_registry.get_tool(tool_name)
                if not tool_info:
                    return {"success": False, "error": f"工具 '{tool_name}' 未找到"}
                
                return {
                    "success": True,
                    "tool_name": tool_name,
                    "description": tool_info.description,
                    "input_schema": tool_info.input_schema,
                    "message": "请使用POST方法调用此工具"
                }

            # 流式工具调用端点
            @app.post("/tools/{tool_name}/stream")
            async def call_stream_tool_sse(tool_name: str, arguments: dict):
                """SSE模式下的流式工具调用"""
                try:
                    # 检查工具是否支持流式处理
                    if not self.tool_registry.is_stream_tool(tool_name):
                        return {"success": False, "tool_name": tool_name, 
                               "error": f"工具 {tool_name} 不支持流式处理"}
                    
                    async def stream_generator():
                        try:
                            async for chunk in self._execute_stream_tool(tool_name, arguments):
                                yield {
                                    "event": chunk.get("event", "data"),
                                    "data": json.dumps(chunk.get("data", chunk), ensure_ascii=False)
                                }
                        except Exception as e:
                            yield {
                                "event": "error",
                                "data": json.dumps({
                                    "error": str(e),
                                    "tool_name": tool_name,
                                    "timestamp": datetime.now().isoformat()
                                }, ensure_ascii=False)
                            }
                    
                    return EventSourceResponse(stream_generator())
                    
                except Exception as e:
                    return {"success": False, "tool_name": tool_name, "error": str(e)}

            # 批量工具调用端点
            @app.post("/tools/batch")
            async def call_batch_tools_sse(requests: List[Dict[str, Any]]):
                """批量工具调用"""
                try:
                    if not requests:
                        return {"success": False, "error": "请求列表不能为空"}
                    
                    if len(requests) > 5:  # 限制批量数量
                        return {"success": False, "error": "批量请求最多支持5个"}
                    
                    results = []
                    for req in requests:
                        tool_name = req.get("tool_name")
                        arguments = req.get("arguments", {})
                        
                        if not tool_name:
                            results.append({"success": False, "error": "缺少tool_name"})
                            continue
                        
                        try:
                            tool_results = await self._execute_tool(tool_name, arguments)
                            results.append({
                                "success": True,
                                "tool_name": tool_name,
                                "results": [{"type": r.type, "text": r.text} for r in tool_results]
                            })
                        except Exception as e:
                            results.append({
                                "success": False,
                                "tool_name": tool_name,
                                "error": str(e)
                            })
                    
                    return {
                        "success": True,
                        "batch_results": results,
                        "total_requests": len(requests),
                        "successful_count": len([r for r in results if r.get("success")])
                    }
                    
                except Exception as e:
                    return {"success": False, "error": str(e)}

            # 工具列表端点
            @app.get("/tools")
            async def list_tools_sse():
                """获取工具列表"""
                tools = self.tool_registry.to_mcp_tools_list()
                return {"tools": tools, "count": len(tools)}

            # 状态端点
            @app.get("/status")
            async def get_status_sse():
                """获取服务器状态"""
                return await self._get_server_status()

            # MCP消息处理端点 - 接收来自SSE客户端的POST消息
            @app.post("/mcp/messages")
            async def mcp_messages_endpoint(request: dict):
                """处理来自SSE客户端的MCP消息"""
                try:
                    method = request.get("method")
                    params = request.get("params", {})
                    message_id = request.get("id")
                    
                    # 检查协议版本
                    if method == "initialize":
                        protocol_version = params.get("protocolVersion")
                        if protocol_version != "2024-11-05":
                            return {
                                "jsonrpc": "2.0",
                                "id": message_id,
                                "error": {
                                    "code": -32600,
                                    "message": f"Unsupported protocol version: {protocol_version}"
                                }
                            }
                        
                        # 返回初始化响应
                        return {
                            "jsonrpc": "2.0",
                            "id": message_id,
                            "result": {
                                "protocolVersion": "2024-11-05",
                                "capabilities": {
                                    "tools": {"listChanged": False}
                                },
                                "serverInfo": {
                                    "name": self.settings.mcp_server_name,
                                    "version": self.settings.mcp_server_version
                                }
                            }
                        }
                    
                    elif method == "tools/list":
                        tools = []
                        for tool_info in self.tool_registry.list_tools():
                            tool_def = tool_info.to_mcp_tool_definition()
                            tools.append({
                                "name": tool_def["name"],
                                "description": tool_def["description"],
                                "inputSchema": tool_def["inputSchema"]
                            })
                        
                        return {
                            "jsonrpc": "2.0",
                            "id": message_id,
                            "result": {"tools": tools}
                        }
                    
                    elif method == "tools/call":
                        tool_name = params.get("name")
                        arguments = params.get("arguments", {})
                        
                        results = await self._execute_tool(tool_name, arguments)
                        return {
                            "jsonrpc": "2.0", 
                            "id": message_id,
                            "result": {
                                "content": [{"type": r.type, "text": r.text} for r in results]
                            }
                        }
                    
                    else:
                        return {
                            "jsonrpc": "2.0",
                            "id": message_id,
                            "error": {
                                "code": -32601,
                                "message": f"Method not found: {method}"
                            }
                        }
                        
                except Exception as e:
                    return {
                        "jsonrpc": "2.0",
                        "id": request.get("id", None),
                        "error": {
                            "code": -32603,
                            "message": f"Internal error: {str(e)}"
                        }
                    }

            # MCP消息处理端点 - GET方法支持（兼容性）
            @app.get("/mcp/messages")
            async def mcp_messages_get_endpoint():
                """GET方法的MCP消息端点 - 返回端点信息"""
                return {
                    "jsonrpc": "2.0",
                    "result": {
                        "serverInfo": {
                            "name": self.settings.mcp_server_name,
                            "version": self.settings.mcp_server_version,
                            "protocolVersion": "2024-11-05"
                        },
                        "message": "MCP Messages endpoint ready. Use POST method for JSON-RPC 2.0 requests.",
                        "supportedMethods": ["initialize", "tools/list", "tools/call"],
                        "endpoint": "http://0.0.0.0:8188/mcp/messages"
                    }
                }

            # MCP 协议端点 - 保留原有兼容性
            @app.post("/mcp")
            async def mcp_endpoint(request: dict):
                """MCP 协议端点"""
                try:
                    method = request.get("method")
                    params = request.get("params", {})
                    
                    if method == "tools/list":
                        tools = self.tool_registry.to_mcp_tools_list()
                        return {
                            "jsonrpc": "2.0",
                            "id": request.get("id"),
                            "result": {"tools": tools}
                        }
                    elif method == "tools/call":
                        tool_name = params.get("name")
                        arguments = params.get("arguments", {})
                        
                        results = await self._execute_tool(tool_name, arguments)
                        return {
                            "jsonrpc": "2.0", 
                            "id": request.get("id"),
                            "result": {
                                "content": [{"type": r.type, "text": r.text} for r in results]
                            }
                        }
                    else:
                        return {
                            "jsonrpc": "2.0",
                            "id": request.get("id"),
                            "error": {
                                "code": -32601,
                                "message": f"Method not found: {method}"
                            }
                        }
                except Exception as e:
                    return {
                        "jsonrpc": "2.0",
                        "id": request.get("id", None),
                        "error": {
                            "code": -32603,
                            "message": f"Internal error: {str(e)}"
                        }
                    }

            # 启动SSE服务器
            host = self.settings.mcp_http_host
            port = self.settings.mcp_http_port

            logger.info(f"SSE MCP服务器启动：{host}:{port}")

            config = uvicorn.Config(app, host=host, port=port, log_level=self.settings.mcp_log_level.lower())
            server = uvicorn.Server(config)
            await server.serve()

        except Exception as e:
            logger.error(f"SSE MCP服务器启动失败: {e}")
            raise

    async def shutdown(self) -> None:
        """关闭MCP服务器"""
        logger.info("正在关闭MCP服务器...")

        try:
            # 关闭中间件
            if self.cache_middleware:
                await self.cache_middleware.close()

            if self.metrics_middleware:
                await self.metrics_middleware.close()

            self._initialized = False
            logger.info("MCP服务器已关闭")

        except Exception as e:
            logger.error(f"MCP服务器关闭失败: {e}")

    def get_tool_registry(self) -> ToolRegistry:
        """获取工具注册表"""
        return self.tool_registry

    def is_initialized(self) -> bool:
        """检查是否已初始化"""
        return self._initialized
