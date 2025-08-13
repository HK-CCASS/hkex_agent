"""
供股专家Agent
专门处理供股事件的分析和评估
"""

import logging
import json
from typing import Dict, List, Any, Optional
from datetime import datetime, date

from .base_agent import BaseExpertAgent, AgentRole, AgentTask, AgentCapability
from services.llm.siliconflow_chat import SiliconFlowChatClient

logger = logging.getLogger(__name__)


class RightsIssueExpert(BaseExpertAgent):
    """
    供股专家Agent
    
    专业领域：
    1. 供股价格分析
    2. 供股比例评估  
    3. 稀释效应计算
    4. 投资建议生成
    """
    
    def __init__(self, agent_id: str = "rights_issue_expert"):
        """初始化供股专家"""
        super().__init__(
            agent_id=agent_id,
            role=AgentRole.RIGHTS_ISSUE_EXPERT,
            name="供股专家",
            description="专门分析供股事件，评估供股价格合理性、稀释效应和投资机会",
            llm_client=SiliconFlowChatClient()
        )
        
        # 专业知识库
        self.analysis_templates = {
            "price_analysis": "供股价格分析模板",
            "dilution_impact": "稀释效应评估模板", 
            "investment_advice": "投资建议模板"
        }
        
        logger.info(f"供股专家Agent初始化完成: {self.agent_id}")
    
    @property
    def capabilities(self) -> List[AgentCapability]:
        """返回供股专家的能力列表"""
        return [
            AgentCapability(
                name="rights_price_analysis",
                description="分析供股价格的合理性和吸引力",
                input_types=["rights_issue_data"],
                output_types=["price_analysis_report"]
            ),
            AgentCapability(
                name="dilution_calculation",
                description="计算供股对现有股东的稀释效应",
                input_types=["rights_issue_data", "market_data"],
                output_types=["dilution_analysis"]
            ),
            AgentCapability(
                name="investment_recommendation",
                description="基于供股条件提供投资建议",
                input_types=["rights_issue_data", "market_analysis"],
                output_types=["investment_advice"]
            ),
            AgentCapability(
                name="comparative_analysis",
                description="与历史供股案例进行对比分析",
                input_types=["rights_issue_data", "historical_data"],
                output_types=["comparative_report"]
            )
        ]
    
    @property
    def system_prompt(self) -> str:
        """返回供股专家的系统提示词"""
        return """
你是一位专业的供股分析专家，具有深厚的港股市场经验和财务分析能力。

你的专业职责包括：
1. 分析供股价格的合理性和市场吸引力
2. 计算供股对现有股东的稀释效应
3. 评估公司供股的必要性和资金用途
4. 提供基于风险收益的投资建议
5. 与历史类似案例进行对比分析

分析原则：
- 基于客观数据和市场指标
- 考虑公司基本面和行业环境
- 量化分析稀释影响和投资回报
- 提供清晰、可执行的建议
- 标注分析的不确定性和风险

请确保分析结果专业、准确、有实用价值。
"""
    
    async def process_task(self, task: AgentTask) -> Any:
        """
        处理供股分析任务
        
        Args:
            task: 供股分析任务
            
        Returns:
            分析结果
        """
        try:
            # 验证输入数据
            if not self.validate_task_input(task):
                raise ValueError("无效的任务输入数据")
            
            input_data = task.input_data
            analysis_type = task.metadata.get("analysis_type", "comprehensive")
            
            # 根据分析类型分发处理
            if analysis_type == "price_analysis":
                return await self._analyze_rights_price(input_data)
            elif analysis_type == "dilution_analysis":
                return await self._calculate_dilution_effect(input_data)
            elif analysis_type == "investment_advice":
                return await self._generate_investment_advice(input_data)
            elif analysis_type == "comparative_analysis":
                return await self._comparative_analysis(input_data)
            else:
                return await self._comprehensive_analysis(input_data)
                
        except Exception as e:
            logger.error(f"供股专家处理任务失败: {e}")
            raise
    
    async def _analyze_rights_price(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """
        分析供股价格
        
        Args:
            data: 供股数据
            
        Returns:
            价格分析结果
        """
        # 提取关键数据
        stock_code = data.get("stock_code", "")
        rights_price = data.get("rights_price", 0)
        current_price = data.get("current_price", 0)
        rights_ratio = data.get("rights_ratio", "")
        
        # 构建分析提示
        prompt = f"""
请分析以下供股价格数据：

股票代码：{stock_code}
供股价格：HK${rights_price}
现价：HK${current_price}
供股比例：{rights_ratio}

请从以下角度进行分析：
1. 供股价格相对现价的折让率
2. 折让率在市场中的合理性
3. 价格吸引力评估
4. 对股价的潜在影响

请提供结构化的JSON格式分析结果。
"""
        
        # 调用LLM分析
        response = await self.chat_with_llm(prompt)
        
        try:
            # 解析LLM回复
            analysis = json.loads(response)
            
            # 添加计算指标
            if rights_price and current_price:
                discount_rate = (current_price - rights_price) / current_price * 100
                analysis["calculated_metrics"] = {
                    "discount_rate": round(discount_rate, 2),
                    "price_ratio": round(rights_price / current_price, 4) if current_price > 0 else None
                }
            
            return analysis
            
        except json.JSONDecodeError:
            # 如果LLM回复不是有效JSON，包装为结构化结果
            return {
                "analysis_type": "price_analysis",
                "raw_analysis": response,
                "calculated_metrics": {
                    "discount_rate": (current_price - rights_price) / current_price * 100 if current_price > 0 else None
                },
                "timestamp": datetime.now().isoformat()
            }
    
    async def _calculate_dilution_effect(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """
        计算稀释效应
        
        Args:
            data: 供股数据
            
        Returns:
            稀释分析结果
        """
        prompt = f"""
请计算供股的稀释效应：

数据：{json.dumps(data, ensure_ascii=False, indent=2)}

请计算：
1. 理论除权价
2. 股权稀释比例
3. 每股净资产稀释
4. 盈利稀释效应
5. 对现有股东的影响

请提供详细的计算过程和结果分析。
"""
        
        response = await self.chat_with_llm(prompt)
        
        # 添加计算逻辑
        rights_ratio_parts = data.get("rights_ratio", "").split(":")
        if len(rights_ratio_parts) == 2:
            try:
                existing_shares = float(rights_ratio_parts[0])
                new_shares = float(rights_ratio_parts[1])
                dilution_rate = new_shares / (existing_shares + new_shares) * 100
                
                return {
                    "analysis_type": "dilution_analysis",
                    "calculated_dilution_rate": round(dilution_rate, 2),
                    "detailed_analysis": response,
                    "timestamp": datetime.now().isoformat()
                }
            except ValueError:
                pass
        
        return {
            "analysis_type": "dilution_analysis",
            "detailed_analysis": response,
            "timestamp": datetime.now().isoformat()
        }
    
    async def _generate_investment_advice(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """
        生成投资建议
        
        Args:
            data: 供股数据
            
        Returns:
            投资建议
        """
        prompt = f"""
基于以下供股信息，请提供专业的投资建议：

{json.dumps(data, ensure_ascii=False, indent=2)}

请考虑：
1. 供股条件的吸引力
2. 公司基本面状况
3. 资金用途的合理性
4. 市场环境和时机
5. 风险收益比

请提供：
- 明确的投资建议（参与/不参与/谨慎参与）
- 详细的理由分析
- 风险提示
- 操作建议

格式要求：JSON结构，包含recommendation、reasoning、risks、actions等字段。
"""
        
        response = await self.chat_with_llm(prompt)
        
        try:
            advice = json.loads(response)
            advice["analysis_type"] = "investment_advice"
            advice["timestamp"] = datetime.now().isoformat()
            return advice
        except json.JSONDecodeError:
            return {
                "analysis_type": "investment_advice",
                "recommendation": "需要进一步分析",
                "raw_advice": response,
                "timestamp": datetime.now().isoformat()
            }
    
    async def _comparative_analysis(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """
        对比分析
        
        Args:
            data: 包含当前供股数据和历史数据
            
        Returns:
            对比分析结果
        """
        prompt = f"""
请将当前供股案例与历史类似案例进行对比分析：

当前案例：{json.dumps(data.get("current", {}), ensure_ascii=False, indent=2)}
历史案例：{json.dumps(data.get("historical", []), ensure_ascii=False, indent=2)}

对比维度：
1. 供股条件（价格、比例、折让率）
2. 市场表现（参与率、股价反应）
3. 公司状况（财务指标、行业地位）
4. 后续表现（股价、业绩）

请提供有洞察力的对比分析和经验总结。
"""
        
        response = await self.chat_with_llm(prompt)
        
        return {
            "analysis_type": "comparative_analysis",
            "comparison_result": response,
            "timestamp": datetime.now().isoformat()
        }
    
    async def _comprehensive_analysis(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """
        综合分析
        
        Args:
            data: 供股数据
            
        Returns:
            综合分析结果
        """
        # 并发执行各项分析
        import asyncio
        
        price_analysis_task = self._analyze_rights_price(data)
        dilution_analysis_task = self._calculate_dilution_effect(data)
        investment_advice_task = self._generate_investment_advice(data)
        
        # 等待所有分析完成
        price_result, dilution_result, advice_result = await asyncio.gather(
            price_analysis_task,
            dilution_analysis_task, 
            investment_advice_task,
            return_exceptions=True
        )
        
        # 汇总结果
        comprehensive_result = {
            "analysis_type": "comprehensive_analysis",
            "stock_code": data.get("stock_code", ""),
            "company_name": data.get("company_name", ""),
            "analysis_components": {
                "price_analysis": price_result if not isinstance(price_result, Exception) else {"error": str(price_result)},
                "dilution_analysis": dilution_result if not isinstance(dilution_result, Exception) else {"error": str(dilution_result)},
                "investment_advice": advice_result if not isinstance(advice_result, Exception) else {"error": str(advice_result)}
            },
            "timestamp": datetime.now().isoformat()
        }
        
        # 生成综合总结
        summary_prompt = f"""
基于以下分析结果，请提供综合总结：

价格分析：{price_result}
稀释分析：{dilution_result}  
投资建议：{advice_result}

请提供：
1. 关键发现总结
2. 主要风险点
3. 最终建议
4. 置信度评估
"""
        
        try:
            summary = await self.chat_with_llm(summary_prompt)
            comprehensive_result["summary"] = summary
        except Exception as e:
            logger.error(f"生成综合总结失败: {e}")
            comprehensive_result["summary"] = "综合总结生成失败"
        
        return comprehensive_result
    
    def validate_task_input(self, task: AgentTask) -> bool:
        """
        验证供股任务输入
        
        Args:
            task: 任务对象
            
        Returns:
            是否有效
        """
        if not task.input_data:
            return False
        
        data = task.input_data
        
        # 检查必需字段
        required_fields = ["stock_code"]
        for field in required_fields:
            if field not in data:
                logger.error(f"缺少必需字段: {field}")
                return False
        
        return True
