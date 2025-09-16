# -*- coding: utf-8 -*-
"""
Placement Expert V1 MCP工具包装

将配售专家V1的分析功能包装为MCP工具。
"""

import asyncio
import logging
from datetime import datetime
from typing import Dict, Any, List, Optional

from services.agents.placement_expert_v1 import PlacementExpertV1
from services.llm.siliconflow_chat import SiliconFlowChatClient
from ..utils.response_formatter import MCPResponseFormatter
from ..utils.tool_registry import ToolRegistry, ToolInfo

logger = logging.getLogger(__name__)


class PlacementExpertTools:
    """Placement Expert V1 MCP工具集合"""

    def __init__(self):
        """初始化Placement Expert工具"""
        self.expert: Optional[PlacementExpertV1] = None
        self.llm_client: Optional[SiliconFlowChatClient] = None
        self._initialized = False

        logger.info("Placement Expert MCP工具初始化")

    async def initialize(self) -> None:
        """异步初始化工具"""
        if self._initialized:
            return

        try:
            # 初始化LLM客户端
            self.llm_client = SiliconFlowChatClient()

            # 初始化配售专家V1
            self.expert = PlacementExpertV1(llm_client=self.llm_client)

            self._initialized = True
            logger.info("Placement Expert MCP工具初始化完成")

        except Exception as e:
            logger.error(f"Placement Expert MCP工具初始化失败: {e}")
            raise

    def register_tools(self, tool_registry: ToolRegistry) -> None:
        """注册所有Placement Expert工具到工具注册表"""

        # 完整配售分析工具
        analyze_placement_tool = ToolInfo(name="analyze_placement",
                                          description="提取配股企业行动的完整字段数据（基础信息+专业字段组，不生成投资建议）",
                                          parameters=[{"name": "stock_code", "type": "string",
                                                       "description": "港股代码（例如：00700, 01810）",
                                                       "required": True}, {"name": "company_name", "type": "string",
                                                                           "description": "公司名称（可选，用于验证）",
                                                                           "required": False},
                                                      {"name": "announcement_date", "type": "string",
                                                       "description": "公告日期（可选，格式：YYYY-MM-DD）", "required": False}],
                                          handler=self._analyze_placement, category="placement",
                                          tags=["配股字段", "数据提取", "字段抽取"], version="1.0.0")

        # 注册工具
        tools = [analyze_placement_tool]

        for tool in tools:
            success = tool_registry.register_tool(tool)
            if success:
                logger.info(f"工具注册成功: {tool.name}")
            else:
                logger.error(f"工具注册失败: {tool.name}")

        logger.info(f"Placement Expert工具注册完成，共注册 {len(tools)} 个工具")

    async def _analyze_placement(self, stock_code: str, company_name: Optional[str] = None,
                                announcement_date: Optional[str] = None) -> Dict[str, Any]:
        """配股字段数据提取"""
        await self._ensure_initialized()

        try:
            logger.info(f"开始提取配股字段: {stock_code}")
            start_time = datetime.now()

            # 调用配售专家V1进行分析
            result = await self.expert.placement_analysis_v1(stock_code=stock_code, company_name=company_name,
                                                             announcement_date=announcement_date)

            execution_time = (datetime.now() - start_time).total_seconds()

            # 检查是否有错误
            if "error" in result:
                return MCPResponseFormatter.format_error_response(Exception(result["error"]), "analyze_placement",
                                                                  {"stock_code": stock_code})

            # 格式化成功响应
            formatted_result = MCPResponseFormatter.format_analysis_result(result, "analyze_placement",
                                                                           include_summary=True)

            formatted_result["execution_time"] = f"{execution_time:.2f}s"

            logger.info(f"配股字段提取完成: {stock_code}, 用时: {execution_time:.2f}秒"))
            return formatted_result

        except Exception as e:
            logger.error(f"配股字段提取失败: {stock_code}, 错误: {e}"))
            return MCPResponseFormatter.format_error_response(e, "analyze_placement", {"stock_code": stock_code})

    async def _ensure_initialized(self) -> None:
        """确保工具已初始化"""
        if not self._initialized:
            await self.initialize()

    def get_tools_info(self) -> List[Dict[str, Any]]:
        """获取工具信息列表"""
        return [{"name": "analyze_placement", "description": "完整的配售分析，包含财务分析和投资建议",
                 "category": "placement", "complexity": "high", "stream_support": False}]
