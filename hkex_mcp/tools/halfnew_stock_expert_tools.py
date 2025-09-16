# -*- coding: utf-8 -*-
"""
半新股专家MCP工具包装

将半新股专家V1的分析功能包装为MCP工具，提供统一的投资分析接口。
"""

import asyncio
import logging
from datetime import datetime
from typing import Dict, Any, Optional

from services.agents.halfnew_stock_expert_v1 import HalfNewStockExpertV1
from services.llm.siliconflow_chat import SiliconFlowChatClient
from ..utils.response_formatter import MCPResponseFormatter
from ..utils.tool_registry import ToolRegistry, ToolInfo

logger = logging.getLogger(__name__)


class HalfNewStockTools:
    """半新股专家MCP工具集合"""

    def __init__(self):
        """初始化半新股工具"""
        self.expert: Optional[HalfNewStockExpertV1] = None
        self.llm_client: Optional[SiliconFlowChatClient] = None
        self._initialized = False

        logger.info("半新股MCP工具初始化")

    async def initialize(self) -> None:
        """异步初始化工具"""
        if self._initialized:
            return

        try:
            # 初始化LLM客户端
            self.llm_client = SiliconFlowChatClient()

            # 初始化半新股专家V1
            self.expert = HalfNewStockExpertV1(llm_client=self.llm_client)

            self._initialized = True
            logger.info("半新股MCP工具初始化完成")

        except Exception as e:
            logger.error(f"半新股MCP工具初始化失败: {e}")
            raise

    async def _ensure_initialized(self) -> None:
        """确保工具已初始化"""
        if not self._initialized:
            await self.initialize()

    def register_tools(self, tool_registry: ToolRegistry) -> None:
        """注册所有半新股工具到工具注册表"""

        # 半新股综合分析工具
        analyze_halfnew_tool = ToolInfo(
            name="analyze_halfnew_stock",
            description="提取半新股企业行动的完整字段数据（基础信息+专业字段组，不生成投资建议）",
            parameters=[
                {
                    "name": "stock_code", 
                    "type": "string",
                    "description": "港股代码（例如：00013, 00020, 00300）",
                    "required": True
                },
                {
                    "name": "analysis_date",
                    "type": "string", 
                    "description": "分析基准日期（可选，格式：YYYY-MM-DD）",
                    "required": False
                }
            ],
            handler=self._analyze_halfnew_stock,
            category="halfnew_stock",
            tags=["半新股分析", "投资价值", "风险评估", "表现分析"],
            version="1.0.0"
        )

        # 注册工具
        tools = [analyze_halfnew_tool]

        for tool in tools:
            success = tool_registry.register_tool(tool)
            if success:
                logger.info(f"工具注册成功: {tool.name}")
            else:
                logger.error(f"工具注册失败: {tool.name}")

        logger.info(f"半新股工具注册完成，共注册 {len(tools)} 个工具")

    async def _analyze_halfnew_stock(
        self, stock_code: str, analysis_date: Optional[str] = None
    ) -> Dict[str, Any]:
        """半新股综合分析"""
        await self._ensure_initialized()

        try:
            logger.info(f"开始提取半新股字段: {stock_code}")
            start_time = datetime.now()

            # 调用半新股专家V1进行分析
            result = await self.expert.analyze_halfnew_stock(
                stock_code=stock_code,
                analysis_date=analysis_date
            )

            execution_time = (datetime.now() - start_time).total_seconds()

            # 检查是否有错误
            if "error" in result:
                return MCPResponseFormatter.format_error_response(
                    Exception(result["error"]), 
                    "analyze_halfnew_stock",
                    {"stock_code": stock_code}
                )

            # 格式化成功响应
            return MCPResponseFormatter.format_success_response(
                result={
                    "stock_code": stock_code,
                    "analysis_result": result.get("analysis_result", {}),
                    "data_context": result.get("data_context", {}),
                    "extraction_summary": result.get("extraction_summary", {})
                },
                tool_name="analyze_halfnew_stock",
                execution_time=execution_time,
                metadata={
                    "analysis_date": analysis_date or datetime.now().strftime("%Y-%m-%d"),
                    "data_sources": result.get("data_context", {}).get("data_sources", {}),
                    "extraction_summary": result.get("extraction_summary", {}),
                    "expert_version": "HalfNewStockExpertV1"
                }
            )

        except Exception as e:
            logger.error(f"半新股字段提取失败: {stock_code}, 错误: {e}"))
            return MCPResponseFormatter.format_error_response(
                e, "analyze_halfnew_stock", {"stock_code": stock_code}
            )

    async def cleanup(self) -> None:
        """清理资源"""
        try:
            if self.expert:
                await self.expert.cleanup()
            logger.info("半新股工具资源清理完成")
        except Exception as e:
            logger.error(f"半新股工具资源清理失败: {e}")

    def get_tool_info(self) -> Dict[str, Any]:
        """获取工具信息"""
        return {
            "tool_name": "半新股分析工具",
            "version": "1.0.0",
            "expert_backend": "HalfNewStockExpertV1",
            "data_sources": ["ClickHouse halfnew_data表", "ETNet股票查询API"],
            "capabilities": [
                "基础信息提取（26个字段）",
                "实时信息补充（7类数据）",
                "投资价值分析",
                "风险评估报告",
                "综合投资建议"
            ],
            "supported_analysis": [
                "估值分析",
                "表现评估", 
                "流动性风险评估",
                "股权集中度分析",
                "禁售期解锁风险",
                "投资建议生成"
            ]
        }
