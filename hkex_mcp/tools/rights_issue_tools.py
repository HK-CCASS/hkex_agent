# -*- coding: utf-8 -*-
"""
Rights Issue Expert V2 MCP工具包装

将供股专家V2的分析功能包装为MCP工具。
"""

import asyncio
import logging
from datetime import datetime
from typing import Dict, Any, List, Optional

from services.agents.rights_issue_expert_v2 import RightsIssueExpertV2
from services.llm.siliconflow_chat import SiliconFlowChatClient
from ..utils.response_formatter import MCPResponseFormatter
from ..utils.tool_registry import ToolRegistry, ToolInfo

logger = logging.getLogger(__name__)


class RightsIssueTools:
    """Rights Issue Expert V2 MCP工具集合"""

    def __init__(self):
        """初始化Rights Issue工具"""
        self.expert: Optional[RightsIssueExpertV2] = None
        self.llm_client: Optional[SiliconFlowChatClient] = None
        self._initialized = False

        logger.info("Rights Issue MCP工具初始化")

    async def initialize(self) -> None:
        """异步初始化工具"""
        if self._initialized:
            return

        try:
            # 初始化LLM客户端
            self.llm_client = SiliconFlowChatClient()

            # 初始化供股专家V2
            self.expert = RightsIssueExpertV2(llm_client=self.llm_client)

            self._initialized = True
            logger.info("Rights Issue MCP工具初始化完成")

        except Exception as e:
            logger.error(f"Rights Issue MCP工具初始化失败: {e}")
            raise

    def register_tools(self, tool_registry: ToolRegistry) -> None:
        """注册所有Rights Issue工具到工具注册表"""

        # 完整供股分析工具
        analyze_rights_issue_tool = ToolInfo(name="analyze_rights_issue",
                                             description="提取港股企业供股行动的完整字段数据（基础信息+专业字段组，不生成投资建议）",
                                             parameters=[{"name": "stock_code", "type": "string",
                                                          "description": "港股代码（例如：00700, 01810）",
                                                          "required": True}, {"name": "company_name", "type": "string",
                                                                              "description": "公司名称（可选，用于验证）",
                                                                              "required": False},
                                                 {"name": "announcement_date", "type": "string",
                                                  "description": "公告日期（可选，格式：YYYY-MM-DD）", "required": False}],
                                             handler=self._analyze_rights_issue, category="data_extraction",
                                             tags=["供股字段", "数据提取", "字段抽取"], version="2.0.0")

        # 注册工具
        tools = [analyze_rights_issue_tool]

        for tool in tools:
            success = tool_registry.register_tool(tool)
            if success:
                logger.info(f"工具注册成功: {tool.name}")
            else:
                logger.error(f"工具注册失败: {tool.name}")

        logger.info(f"Rights Issue工具注册完成，共注册 {len(tools)} 个工具")

    async def _analyze_rights_issue(self, stock_code: str, company_name: Optional[str] = None,
                                    announcement_date: Optional[str] = None) -> Dict[str, Any]:
        """供股字段数据提取"""
        await self._ensure_initialized()

        try:
            logger.info(f"开始提取供股字段: {stock_code}")
            start_time = datetime.now()

            # 调用供股专家V2进行字段提取
            result = await self.expert.analyze_rights_issue_v2(stock_code=stock_code, company_name=company_name,
                                                               announcement_date=announcement_date)

            execution_time = (datetime.now() - start_time).total_seconds()

            # 检查是否有错误
            if "error" in result:
                return MCPResponseFormatter.format_error_response(Exception(result["error"]), "analyze_rights_issue",
                                                                  {"stock_code": stock_code})

            # 格式化成功响应
            formatted_result = MCPResponseFormatter.format_analysis_result(result, "analyze_rights_issue",
                                                                           include_summary=True)

            formatted_result["execution_time"] = f"{execution_time:.2f}s"

            logger.info(f"供股字段提取完成: {stock_code}, 用时: {execution_time:.2f}秒")
            return formatted_result

        except Exception as e:
            logger.error(f"供股字段提取失败: {stock_code}, 错误: {e}")
            return MCPResponseFormatter.format_error_response(e, "analyze_rights_issue", {"stock_code": stock_code})

    async def _ensure_initialized(self) -> None:
        """确保工具已初始化"""
        if not self._initialized:
            await self.initialize()

    def get_tools_info(self) -> List[Dict[str, Any]]:
        """获取工具信息列表"""
        return [{"name": "analyze_rights_issue", "description": "完整的供股分析，包含财务分析和投资建议",
                 "category": "rights_issue", "complexity": "high", "stream_support": False}]