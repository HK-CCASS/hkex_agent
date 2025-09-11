# -*- coding: utf-8 -*-
"""
半新股分析专家Agent V1 - 基于双提取器的半新股分析引擎

使用双提取器架构实现高效、准确的半新股分析：
1. BasicInfoExtractor - ClickHouse halfnew_data表直取26个基础字段
2. AdditionalInfoExtractor - ETNet API获取7类实时信息

重构亮点：
1. 基础信息ClickHouse直取，毫秒级响应速度
2. 实时信息ETNet API补充，市场动态完整
3. 双提取器并行执行，数据获取高效
4. 投资分析专业化，风险评估全面
5. MCP工具统一接口，使用简便

作者: HKEX分析团队
版本: 1.0.0
"""

import json
import logging
from datetime import datetime, date
from typing import Dict, Any, Optional, List

from services.agents.base_agent import BaseExpertAgent, AgentRole, AgentCapability, AgentTask
from services.agents.capabilities.extractors.halfnew_basic_info_extractor import HalfNewBasicInfoExtractor
from services.agents.capabilities.extractors.halfnew_additional_info_extractor import HalfNewAdditionalInfoExtractor
from services.llm.siliconflow_chat import SiliconFlowChatClient, ChatMessage

logger = logging.getLogger(__name__)


class HalfNewStockExpertV1(BaseExpertAgent):
    """
    半新股分析专家Agent V1 - 新一代半新股投资分析引擎

    基于双提取器架构，提供：
    - 完整的基础数据覆盖（26个字段）
    - 实时的市场信息补充（7类信息）
    - 专业的投资价值分析
    - 全面的风险评估报告
    - 简洁的MCP工具接口

    与传统分析对比：
    - 数据源：ClickHouse + ETNet API双重保障
    - 响应速度：毫秒级基础查询 + 秒级实时补充
    - 分析深度：估值、表现、风险、机会四维分析
    """

    def __init__(self, llm_client: Optional[SiliconFlowChatClient] = None):
        """初始化半新股分析专家V1"""
        super().__init__(
            agent_id="halfnew_stock_expert_v1",
            role=AgentRole.HALFNEW_STOCK_EXPERT,
            name="半新股分析专家V1",
            description="基于双提取器的半新股投资分析引擎",
            llm_client=llm_client
        )

        # 初始化双提取器
        self.basic_info_extractor = HalfNewBasicInfoExtractor()
        self.additional_info_extractor = HalfNewAdditionalInfoExtractor()

        # =========================
        # 系统提示词（半新股专业分析版）
        # =========================
        self._system_prompt = """
你是一名专业的港股半新股投资分析师，具备深厚的新股投资和风险评估经验。
请基于提供的【基础数据】和【实时信息】，进行全面的半新股投资分析。

=====================
【分析框架】
=====================
1. **基本情况概述**
   - 公司基本信息（名称、行业、上市日期等）
   - 发行情况（发行价、认购倍数、分配比例等）
   - 上市表现（累计涨跌、阶段表现等）

2. **投资价值分析**
   - 估值分析（市值vs净资产、理论溢价等）
   - 表现评估（相对发行价、同期大盘比较）
   - 基本面评估（业务前景、财务状况）

3. **风险评估分析**
   - 流动性风险（CCASS持股、配售比例）
   - 解锁风险（禁售期到期时间和规模）
   - 股权集中度风险（大股东持股情况）
   - 市场风险（行业景气度、市场环境）

4. **投资建议**
   - 投资评级（推荐/中性/回避）
   - 关键风险点提示
   - 操作建议和注意事项
   - 目标价位区间（如适用）

=====================
【输出要求】
=====================
- 语言：简体中文，专业、客观、实用
- 金额：港币单位，千分位格式
- 比例：保留1位小数
- 日期：YYYY-MM-DD格式
- 结构：JSON格式输出，包含以上4个主要部分
- 风格：基于事实分析，避免过度乐观或悲观

=====================
【数据处理规范】
=====================
- 如某项数据缺失，标注"数据未披露"
- 计算指标时如字段不全，标注"无法计算"
- 对时间敏感信息，结合当前时点判断状态
- 引用数据时说明来源（基础数据/实时信息）

请按照上述框架进行专业分析，为投资者提供有价值的决策参考。
"""

        logger.info("半新股分析专家V1初始化完成")

    @property
    def capabilities(self) -> List[AgentCapability]:
        """返回半新股专家的能力列表"""
        return [
            AgentCapability(
                name="analyze_halfnew_stock_performance",
                description="分析半新股的市场表现和投资价值，包括估值分析、表现评估等",
                input_types=["stock_code", "analysis_date"],
                output_types=["performance_analysis", "valuation_analysis", "investment_recommendation"],
                dependencies=["clickhouse_database", "etnet_api"]
            ),
            AgentCapability(
                name="assess_halfnew_stock_risk",
                description="评估半新股的投资风险，包括流动性风险、解锁风险、股权集中度等",
                input_types=["stock_code", "market_context"],
                output_types=["risk_assessment", "risk_rating", "risk_mitigation_advice"],
                dependencies=["clickhouse_database", "etnet_api"]
            ),
            AgentCapability(
                name="comprehensive_halfnew_analysis",
                description="提供半新股的综合投资分析，整合表现分析和风险评估",
                input_types=["stock_code", "analysis_date"],
                output_types=["comprehensive_analysis", "investment_recommendation", "risk_assessment"],
                dependencies=["clickhouse_database", "etnet_api"]
            )
        ]

    @property
    def system_prompt(self) -> str:
        """返回半新股分析的系统提示词"""
        return self._system_prompt

    async def process_task(self, task: AgentTask) -> Any:
        """
        处理半新股分析任务的核心方法
        
        Args:
            task: 包含股票代码和分析要求的任务
            
        Returns:
            Dict[str, Any]: 结构化的分析结果
        """
        try:
            # 提取任务参数
            input_data = task.input_data
            stock_code = input_data.get("stock_code")
            analysis_date = input_data.get("analysis_date")
            
            if not stock_code:
                raise ValueError("缺少必要参数：stock_code")

            logger.info(f"开始处理半新股分析任务：{stock_code}")

            # 执行双提取器数据获取
            basic_result, additional_result = await self._execute_dual_extractors(stock_code)
            
            # 构建分析上下文
            analysis_context = {
                "stock_code": stock_code,
                "analysis_date": analysis_date or datetime.now().strftime("%Y-%m-%d"),
                "basic_data": basic_result.extracted_fields if basic_result.success else {},
                "additional_data": additional_result.extracted_fields if additional_result.success else {},
                "data_sources": {
                    "basic_info_source": "ClickHouse halfnew_data表",
                    "additional_info_source": "ETNet股票查询API",
                    "basic_fields_count": basic_result.fields_count if basic_result.success else 0,
                    "additional_fields_count": additional_result.fields_count if additional_result.success else 0
                }
            }

            # 生成LLM分析
            analysis_result = await self._generate_comprehensive_analysis(analysis_context)
            
            # 返回完整结果
            return {
                "analysis_result": analysis_result,
                "data_context": analysis_context,
                "extraction_summary": {
                    "basic_extraction_success": basic_result.success,
                    "additional_extraction_success": additional_result.success,
                    "total_fields_extracted": basic_result.fields_count + additional_result.fields_count,
                    "extraction_time": datetime.now().isoformat()
                }
            }

        except Exception as e:
            logger.error(f"半新股分析任务处理失败: {e}")
            raise

    async def _execute_dual_extractors(self, stock_code: str):
        """
        执行双提取器并行数据获取
        
        Args:
            stock_code: 股票代码
            
        Returns:
            Tuple: (基础信息结果, 额外信息结果)
        """
        import asyncio
        
        # 并行执行两个提取器
        basic_task = self.basic_info_extractor.extract(stock_code)
        additional_task = self.additional_info_extractor.extract(stock_code)
        
        basic_result, additional_result = await asyncio.gather(
            basic_task, additional_task, return_exceptions=True
        )
        
        # 处理异常情况
        if isinstance(basic_result, Exception):
            logger.error(f"基础信息提取异常: {basic_result}")
            from services.agents.capabilities.field_category_extractor import FieldExtractionResult
            basic_result = FieldExtractionResult(
                success=False, extractor_name="基础信息", extracted_fields={}, 
                fields_count=0, error_message=str(basic_result)
            )
            
        if isinstance(additional_result, Exception):
            logger.error(f"额外信息提取异常: {additional_result}")
            from services.agents.capabilities.field_category_extractor import FieldExtractionResult
            additional_result = FieldExtractionResult(
                success=False, extractor_name="额外信息", extracted_fields={}, 
                fields_count=0, error_message=str(additional_result)
            )

        return basic_result, additional_result

    async def _generate_comprehensive_analysis(self, context: Dict[str, Any]) -> Dict[str, Any]:
        """
        生成综合分析报告
        
        Args:
            context: 分析上下文数据
            
        Returns:
            Dict[str, Any]: 结构化的分析报告
        """
        try:
            # 构建分析提示词
            analysis_prompt = self._create_analysis_prompt(context)
            
            # 调用LLM生成分析
            response = await self.chat_with_llm(analysis_prompt)
            
            # 解析LLM响应
            try:
                analysis_result = json.loads(response)
            except json.JSONDecodeError:
                # 如果不是JSON格式，包装为文本结果
                analysis_result = {
                    "analysis_text": response,
                    "format": "text",
                    "note": "LLM返回非JSON格式，已包装为文本结果"
                }
            
            return analysis_result
            
        except Exception as e:
            logger.error(f"生成综合分析失败: {e}")
            return {
                "error": f"分析生成失败: {str(e)}",
                "context_available": bool(context.get("basic_data") or context.get("additional_data"))
            }

    def _create_analysis_prompt(self, context: Dict[str, Any]) -> str:
        """
        创建分析提示词
        
        Args:
            context: 分析上下文
            
        Returns:
            str: 格式化的提示词
        """
        stock_code = context.get("stock_code", "未知")
        analysis_date = context.get("analysis_date", "未知")
        basic_data = context.get("basic_data", {})
        additional_data = context.get("additional_data", {})
        
        prompt = f"""
请对股票代码 {stock_code} 进行全面的半新股投资分析。

分析基准日期：{analysis_date}

【基础数据】（来源：ClickHouse halfnew_data表）
{json.dumps(basic_data, ensure_ascii=False, indent=2)}

【实时信息】（来源：ETNet股票查询API）
{json.dumps(additional_data, ensure_ascii=False, indent=2)}

请按照系统提示词中的分析框架，生成结构化的JSON格式分析报告，包含：
1. 基本情况概述
2. 投资价值分析  
3. 风险评估分析
4. 投资建议

确保分析客观、专业，基于提供的数据进行合理推断。
"""
        return prompt

    # 兼容方法 - 提供与MCP工具对接的便捷入口
    async def analyze_halfnew_stock(self, stock_code: str, analysis_date: str = None) -> Dict[str, Any]:
        """
        半新股综合分析的便捷入口方法
        
        Args:
            stock_code: 股票代码
            analysis_date: 分析日期（可选）
            
        Returns:
            Dict[str, Any]: 分析结果
        """
        # 创建分析任务
        task = AgentTask(
            title=f"分析半新股 {stock_code}",
            description=f"对半新股 {stock_code} 进行投资价值和风险评估分析",
            input_data={
                "stock_code": stock_code,
                "analysis_date": analysis_date
            }
        )
        
        # 执行任务
        return await self.process_task(task)

    async def cleanup(self):
        """清理资源"""
        try:
            # 关闭额外信息提取器的HTTP客户端
            await self.additional_info_extractor.close()
            logger.info("半新股专家资源清理完成")
        except Exception as e:
            logger.error(f"资源清理失败: {e}")

    async def close(self):
        """关闭Agent（兼容MultiAgentCoordinator）"""
        await self.cleanup()

    def __del__(self):
        """析构函数"""
        try:
            import asyncio
            # 尝试清理资源
            loop = asyncio.get_event_loop()
            if loop.is_running():
                loop.create_task(self.cleanup())
        except:
            pass  # 忽略析构时的异常
