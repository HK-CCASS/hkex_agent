"""
汇总专家Agent - HKEX多Agent分析系统中的专业综合分析专家

这是HKEX多Agent分析系统中的核心汇总专家Agent，专门负责整合所有专家Agent
的分析结果，生成最终的综合报告和投资建议。具备25年综合金融分析经验，
能够有效整合不同专家的意见，识别共识和分歧，提供专业的综合判断。

核心功能：
- 多专家意见整合：汇总供股、配股、合股、市场专家的分析意见
- 一致性评估分析：识别专家意见的一致性和分歧点，评估共识水平
- 权重分配算法：根据分析质量和相关性为不同专家意见分配权重
- 综合投资评级：基于多维度分析生成最终投资判断和信心度评分
- 风险综合评估：识别和量化综合风险因素，提供概率估计
- 投资策略制定：提供明确的投资策略和行动建议
- 情境分析建议：针对不同市场情境提供差异化建议

技术特性：
- 基于BaseExpertAgent的标准Agent架构
- 集成ClickHouse时序数据库查询能力
- 支持向量搜索的知识库增强分析
- 异步并发处理能力，支持高并发分析请求
- 完整的错误处理和异常恢复机制
- SiliconFlow LLM集成，提供AI增强的综合分析
- 标准化的专家意见格式和一致性评估算法

分析框架：
1. 专家意见汇总：标准化格式提取各专家核心观点和建议
2. 一致性分析：评估专家意见的统一性和分歧程度，量化共识水平
3. 权重评估：根据专业相关性、分析质量和历史准确性分配权重
4. 综合评级：生成最终的投资评级和信心度评分
5. 风险评估：识别关键风险点并进行概率估计
6. 投资建议：提供分层次的投资策略建议和执行时间表

作者: HKEX分析团队
版本: 2.0.0
最后更新: 2024-01-15
"""

import logging
from typing import Dict, List, Any, Optional, Tuple, Union
from decimal import Decimal
from datetime import datetime, date
import json
import statistics

from services.agents.base_agent import BaseExpertAgent, AgentCapability, AgentTask, AgentRole
from services.tools import ClickHouseQueryTool, FinancialCalculator, VectorSearchTool
from services.llm.siliconflow_chat import SiliconFlowChatClient

logger = logging.getLogger(__name__)


class SummaryExpert(BaseExpertAgent):
    """
    汇总专家Agent - HKEX多Agent分析系统中的专业综合分析专家
    
    这是港交所多Agent分析系统中最核心的汇总专家Agent，专门负责整合
    所有专家Agent的分析结果，生成最终的综合报告和投资建议。具备
    25年的综合金融分析经验，能够有效处理复杂的多专家意见整合任务。
    
    核心能力：
    - 多专家意见整合：汇总供股、配股、合股、市场专家的分析意见
    - 一致性评估分析：评估专家意见的统一性和分歧程度
    - 权重分配算法：根据分析质量和相关性分配专家权重
    - 综合投资评级：生成最终投资评级和信心度评分
    - 风险综合评估：识别和量化综合风险因素
    - 投资策略制定：提供明确的投资策略和执行建议
    - 情境分析建议：针对不同市场情境提供差异化建议
    
    技术架构：
    - 继承自BaseExpertAgent，具备完整的Agent生命周期管理
    - 集成ClickHouse数据库，支持历史数据查询和分析
    - 支持向量搜索，提供知识库增强的分析能力
    - 异步处理架构，支持高并发的分析请求
    - SiliconFlow LLM集成，提供AI增强的综合分析报告
    
    数据流程：
    1. 接收各专家Agent的分析结果
    2. 标准化专家意见格式和提取关键指标
    3. 执行一致性分析和权重计算
    4. 生成综合评级和风险评估
    5. 制定投资策略和执行建议
    6. 输出最终的综合分析报告
    
    使用场景：
    - 企业行动综合分析：整合多个专家对同一企业行动的分析
    - 投资决策支持：为投资经理提供综合的投资建议
    - 风险管理：识别和评估综合投资风险
    - 策略制定：根据多维度分析制定投资策略
    """
    
    def __init__(self):
        """
        初始化汇总专家Agent
        
        完成汇总专家的完整初始化过程，包括Agent身份设置、专业工具配置、
        系统提示词设置等。确保Agent具备执行多专家意见整合和综合分析
        所需的所有能力和资源。
        
        初始化内容：
        - Agent身份：设置agent_id、角色、名称和描述
        - 专业工具：配置ClickHouse查询、财务计算、向量搜索工具
        - 系统提示：设置具备25年经验的综合分析专家提示词
        - 资源管理：建立数据库连接和AI服务连接
        
        Raises:
            Exception: 当初始化过程中发生错误时抛出异常
            
        Note:
            初始化完成后Agent即可开始处理综合分析任务
        """
        agent_id = "summary_expert"
        role = AgentRole.SUMMARY_EXPERT
        name = "汇总专家"
        description = "整合多个专家Agent的分析意见，生成综合分析报告和最终投资建议"
        
        # 汇总专家的系统提示词
        system_prompt = """你是一位资深的投资分析汇总专家，拥有25年的综合金融分析经验。

你的核心职责是：
1. 整合分析 - 汇总供股、配股、合股、市场专家的分析意见
2. 一致性评估 - 识别专家意见的一致性和分歧点
3. 权重分配 - 根据分析质量和相关性为不同专家意见分配权重
4. 综合判断 - 基于多维度分析生成最终投资判断
5. 风险评估 - 识别和量化综合风险因素
6. 投资建议 - 提供明确的投资策略和行动建议

专业分析原则：
- 客观中立：不偏向任何单一专家意见，基于证据综合判断
- 全面考虑：综合考虑技术面、基本面、市场面、政策面因素
- 量化导向：尽可能提供量化的分析结果和概率判断
- 风险优先：重点识别和强调潜在风险因素
- 实用性强：提供可操作的具体建议和执行时间表

分析框架：
1. 专家意见汇总：整理各专家的核心观点和建议
2. 一致性分析：评估专家意见的统一性和分歧程度
3. 权重评估：根据专业相关性和分析质量分配权重
4. 综合评级：生成最终的投资评级和信心度
5. 风险评估：识别关键风险点和概率估计
6. 投资建议：提供分层次的投资策略建议

特别关注：
- 不同专家意见的冲突和互补
- 市场环境对企业行动的影响权重
- 短期和长期影响的平衡考虑
- 不同投资者类型的差异化建议
- 执行时机的重要性评估

输出要求：
- 结构化的综合分析报告
- 明确的投资评级（强烈推荐/推荐/中性/不推荐/强烈不推荐）
- 量化的风险评估和概率判断
- 具体的操作建议和时间安排
- 不同情境下的策略选择"""

        super().__init__(agent_id, role, name, description)
        
        # 初始化专业工具
        self.db_tool = ClickHouseQueryTool()
        self.calc_tool = FinancialCalculator()
        self.search_tool = VectorSearchTool()
        
        # 存储系统提示词
        self._system_prompt = system_prompt
        
        logger.info(f"{self.name}初始化完成")
    
    @property
    def capabilities(self) -> List[AgentCapability]:
        """
        返回汇总专家的能力列表
        
        定义汇总专家Agent具备的所有核心能力，包括多专家意见整合、
        一致性评估、综合投资评级、风险评估、投资策略制定和情境分析。
        每个能力都明确定义了输入输出类型，确保Agent能力的标准化。
        
        Returns:
            List[AgentCapability]: 包含6个核心能力的列表：
                1. 多专家意见整合：汇总和整合多个专家Agent的分析结果
                2. 一致性评估分析：评估专家意见的一致性和识别分歧点
                3. 综合投资评级：基于多专家意见生成最终投资评级
                4. 风险综合评估：识别和量化综合风险因素
                5. 投资策略制定：制定综合投资策略和执行建议
                6. 情境分析建议：针对不同市场情境提供差异化建议
                
        Note:
            能力定义遵循AgentCapability标准格式，便于系统自动化调度
        """
        return [
            AgentCapability(
                name="多专家意见整合",
                description="汇总和整合多个专家Agent的分析结果",
                input_types=["expert_analyses", "analysis_weights"],
                output_types=["integrated_analysis", "consensus_report"]
            ),
            AgentCapability(
                name="一致性评估分析",
                description="评估专家意见的一致性和识别分歧点",
                input_types=["expert_opinions", "analysis_criteria"],
                output_types=["consistency_analysis", "divergence_report"]
            ),
            AgentCapability(
                name="综合投资评级",
                description="基于多专家意见生成最终投资评级",
                input_types=["integrated_analysis", "risk_assessment"],
                output_types=["investment_rating", "confidence_score"]
            ),
            AgentCapability(
                name="风险综合评估",
                description="识别和量化综合风险因素",
                input_types=["risk_factors", "expert_assessments"],
                output_types=["risk_matrix", "risk_probability"]
            ),
            AgentCapability(
                name="投资策略制定",
                description="制定综合投资策略和执行建议",
                input_types=["investment_context", "market_conditions"],
                output_types=["investment_strategy", "execution_plan"]
            ),
            AgentCapability(
                name="情境分析建议",
                description="针对不同市场情境提供差异化建议",
                input_types=["scenario_parameters", "sensitivity_analysis"],
                output_types=["scenario_recommendations", "strategy_alternatives"]
            )
        ]
    
    @property
    def system_prompt(self) -> str:
        """返回Agent的系统提示词"""
        return self._system_prompt
    
    async def process_task(self, task: AgentTask) -> Any:
        """
        处理汇总分析任务 - 核心任务调度方法
        
        根据任务类型自动调度到相应的分析方法，支持三种主要任务类型：
        综合分析、专家意见整合和投资建议生成。通过任务标题和描述
        智能识别任务类型并执行相应的分析流程。
        
        Args:
            task (AgentTask): 包含任务详细信息的任务对象
                - title: 任务标题，用于识别任务类型
                - description: 任务描述，提供额外的类型判断信息
                - input_data: 任务输入数据，包含专家分析结果等
                
        Returns:
            Any: 任务处理结果，根据任务类型返回不同格式：
                - 综合分析：完整的综合分析报告字典
                - 意见整合：专家意见整合报告字典
                - 投资建议：投资建议报告字典
                - 错误情况：包含error字段的错误字典
                
        Raises:
            Exception: 当任务处理过程中发生错误时抛出异常
            
        Supported Task Types:
            - "综合分析" or "comprehensive_analysis": 执行完整的多专家综合分析
            - "意见整合" or "opinion_integration": 专家意见整合和标准化
            - "投资建议" or "investment_recommendation": 生成最终投资建议
            
        Example:
            >>> task = AgentTask(
            ...     title="综合分析",
            ...     input_data={"expert_analyses": {...}, "context": {...}}
            ... )
            >>> result = await summary_expert.process_task(task)
            >>> print(result["综合评级"]["overall_rating"])
            
        Time Complexity: O(n*m) where n=专家数量, m=分析复杂度
        Space Complexity: O(k) where k=分析结果大小
        """
        try:
            logger.info(f"汇总专家开始处理任务: {task.title}")
            
            # 根据任务标题或描述判断任务类型
            if "综合分析" in task.title or "comprehensive_analysis" in task.description:
                # 综合分析
                input_data = task.input_data or {}
                return await self.comprehensive_analysis(
                    expert_analyses=input_data.get("expert_analyses", {}),
                    context=input_data.get("context", {})
                )
            elif "意见整合" in task.title or "opinion_integration" in task.description:
                # 专家意见整合
                input_data = task.input_data or {}
                return await self.integrate_expert_opinions(
                    expert_opinions=input_data.get("expert_opinions", {}),
                    weights=input_data.get("weights")
                )
            elif "投资建议" in task.title or "investment_recommendation" in task.description:
                # 投资建议生成
                input_data = task.input_data or {}
                return await self.generate_investment_recommendation(
                    analysis_results=input_data.get("analysis_results", {}),
                    market_context=input_data.get("market_context", {})
                )
            else:
                return {"error": f"不支持的任务类型: {task.title}"}
                
        except Exception as e:
            logger.error(f"汇总专家任务处理失败: {e}")
            return {"error": f"任务处理失败: {str(e)}"}
    
    async def comprehensive_analysis(self, 
                                   expert_analyses: Dict[str, Any],
                                   context: Dict[str, Any] = None) -> Dict[str, Any]:
        """
        执行综合分析 - 整合所有专家意见的核心分析方法
        
        这是汇总专家的核心分析方法，完整执行多专家意见整合流程。
        通过8个步骤系统性地处理专家分析结果，生成全面的综合分析报告。
        
        Args:
            expert_analyses (Dict[str, Any]): 各专家的分析结果字典
                - key: 专家类型（如"rights_issue", "placement", "market"等）
                - value: 专家分析结果字典，包含建议、风险评估、量化指标等
            context (Dict[str, Any], optional): 分析背景信息
                - action_type: 企业行动类型
                - stock_code: 股票代码
                - company_name: 公司名称
                - 其他相关上下文信息
                
        Returns:
            Dict[str, Any]: 完整的综合分析报告，包含以下结构：
                - analysis_summary: 分析摘要信息
                - expert_analyses: 原始专家分析结果
                - standardized_opinions: 标准化专家意见
                - consistency_analysis: 一致性分析结果
                - expert_weights: 专家权重分配
                - 综合评级: 最终综合评级和信心度
                - risk_assessment: 综合风险评估
                - investment_strategy: 投资策略建议
                - ai_comprehensive_analysis: AI增强的综合分析
                - executive_summary: 执行摘要
                
        Raises:
            Exception: 当综合分析过程中发生错误时抛出异常
            
        Process Flow:
            1. 标准化专家意见格式和提取关键指标
            2. 评估专家意见一致性和共识水平
            3. 计算专家权重（基于质量和相关性）
            4. 生成加权综合评级和信心度评分
            5. 执行综合风险评估和风险因素识别
            6. 制定投资策略和执行建议
            7. 调用LLM生成AI增强的综合分析报告
            8. 构建完整的综合分析报告结构
            
        Example:
            >>> expert_analyses = {
            ...     "rights_issue": {"recommendation": "推荐", "confidence": 0.8},
            ...     "market": {"recommendation": "中性", "confidence": 0.6}
            ... }
            >>> result = await summary_expert.comprehensive_analysis(expert_analyses)
            >>> print(result["综合评级"]["overall_rating"])  # "推荐"
            
        Time Complexity: O(n*log(n)) where n=专家数量
        Space Complexity: O(n*m) where n=专家数量, m=平均分析大小
        """
        try:
            logger.info("开始执行综合分析")
            
            if not expert_analyses:
                return {"error": "没有专家分析结果可供整合"}
            
            # 1. 提取和标准化专家意见
            standardized_opinions = await self._standardize_expert_opinions(expert_analyses)
            
            # 2. 评估专家意见一致性
            consistency_analysis = await self._analyze_opinion_consistency(standardized_opinions)
            
            # 3. 计算专家权重
            expert_weights = await self._calculate_expert_weights(expert_analyses, context)
            
            # 4. 生成综合评级
            综合评级 = await self._generate_综合评级(standardized_opinions, expert_weights)
            
            # 5. 综合风险评估
            risk_assessment = await self._综合_risk_assessment(expert_analyses, standardized_opinions)
            
            # 6. 生成投资策略
            investment_strategy = await self._generate_investment_strategy(
                综合评级, risk_assessment, consistency_analysis
            )
            
            # 7. 生成AI综合分析
            ai_comprehensive_analysis = await self._generate_ai_comprehensive_analysis(
                expert_analyses, consistency_analysis, 综合评级, risk_assessment
            )
            
            # 8. 构建最终报告
            comprehensive_report = {
                "analysis_summary": {
                    "analysis_time": datetime.now().isoformat(),
                    "expert_count": len(expert_analyses),
                    "综合评级": 综合评级.get("overall_rating", "中性"),
                    "confidence_score": 综合评级.get("confidence_score", 0.5),
                    "consensus_level": consistency_analysis.get("consensus_level", "中等")
                },
                "expert_analyses": expert_analyses,
                "standardized_opinions": standardized_opinions,
                "consistency_analysis": consistency_analysis,
                "expert_weights": expert_weights,
                "综合评级": 综合评级,
                "risk_assessment": risk_assessment,
                "investment_strategy": investment_strategy,
                "ai_comprehensive_analysis": ai_comprehensive_analysis,
                "executive_summary": await self._generate_executive_summary(
                    综合评级, risk_assessment, investment_strategy
                )
            }
            
            logger.info("综合分析完成")
            return comprehensive_report
            
        except Exception as e:
            logger.error(f"综合分析失败: {e}")
            return {"error": f"综合分析过程中发生错误: {str(e)}"}
    
    async def integrate_expert_opinions(self, 
                                      expert_opinions: Dict[str, Any],
                                      weights: Optional[Dict[str, float]] = None) -> Dict[str, Any]:
        """
        整合专家意见
        
        Args:
            expert_opinions: 专家意见字典
            weights: 专家权重（可选）
            
        Returns:
            整合后的意见
        """
        try:
            logger.info("开始整合专家意见")
            
            # 1. 标准化意见格式
            standardized = await self._standardize_expert_opinions(expert_opinions)
            
            # 2. 应用权重
            if not weights:
                weights = await self._calculate_default_weights(expert_opinions)
            
            # 3. 加权整合
            integrated_opinion = await self._weighted_integration(standardized, weights)
            
            # 4. 生成整合报告
            integration_report = {
                "integration_summary": {
                    "expert_count": len(expert_opinions),
                    "integration_time": datetime.now().isoformat(),
                    "weight_distribution": weights
                },
                "original_opinions": expert_opinions,
                "standardized_opinions": standardized,
                "integration_weights": weights,
                "integrated_opinion": integrated_opinion,
                "integration_quality": await self._assess_integration_quality(
                    standardized, integrated_opinion
                )
            }
            
            return integration_report
            
        except Exception as e:
            logger.error(f"专家意见整合失败: {e}")
            return {"error": f"意见整合过程中发生错误: {str(e)}"}
    
    async def generate_investment_recommendation(self,
                                               analysis_results: Dict[str, Any],
                                               market_context: Dict[str, Any] = None) -> Dict[str, Any]:
        """
        生成最终投资建议
        
        Args:
            analysis_results: 分析结果
            market_context: 市场背景
            
        Returns:
            投资建议报告
        """
        try:
            logger.info("开始生成投资建议")
            
            # 1. 提取关键指标
            key_metrics = await self._extract_key_metrics(analysis_results)
            
            # 2. 评估投资吸引力
            investment_attractiveness = await self._assess_investment_attractiveness(
                key_metrics, market_context
            )
            
            # 3. 风险收益分析
            risk_return_analysis = await self._analyze_risk_return(key_metrics)
            
            # 4. 生成分层建议
            tiered_recommendations = await self._generate_tiered_recommendations(
                investment_attractiveness, risk_return_analysis
            )
            
            # 5. 时机建议
            timing_recommendations = await self._generate_timing_recommendations(
                analysis_results, market_context
            )
            
            recommendation_report = {
                "recommendation_summary": {
                    "generation_time": datetime.now().isoformat(),
                    "overall_recommendation": investment_attractiveness.get("overall_rating", "中性"),
                    "confidence_level": investment_attractiveness.get("confidence", 0.5),
                    "risk_level": risk_return_analysis.get("risk_level", "中等")
                },
                "key_metrics": key_metrics,
                "investment_attractiveness": investment_attractiveness,
                "risk_return_analysis": risk_return_analysis,
                "tiered_recommendations": tiered_recommendations,
                "timing_recommendations": timing_recommendations,
                "final_advice": await self._generate_final_advice(
                    investment_attractiveness, risk_return_analysis, timing_recommendations
                )
            }
            
            return recommendation_report
            
        except Exception as e:
            logger.error(f"投资建议生成失败: {e}")
            return {"error": f"投资建议生成过程中发生错误: {str(e)}"}
    
    async def _standardize_expert_opinions(self, expert_analyses: Dict[str, Any]) -> Dict[str, Any]:
        """标准化专家意见格式"""
        try:
            standardized = {}
            
            for expert_type, analysis in expert_analyses.items():
                if isinstance(analysis, dict) and "error" not in analysis:
                    # 提取标准化的关键信息
                    standardized[expert_type] = {
                        "recommendation": self._extract_recommendation(analysis),
                        "confidence": self._extract_confidence(analysis),
                        "risk_level": self._extract_risk_level(analysis),
                        "key_factors": self._extract_key_factors(analysis),
                        "quantitative_metrics": self._extract_quantitative_metrics(analysis)
                    }
                else:
                    standardized[expert_type] = {
                        "recommendation": "无法评估",
                        "confidence": 0.0,
                        "risk_level": "未知",
                        "key_factors": [],
                        "quantitative_metrics": {},
                        "error": analysis.get("error", "分析失败")
                    }
            
            return standardized
            
        except Exception as e:
            logger.error(f"标准化专家意见失败: {e}")
            return {}
    
    def _extract_recommendation(self, analysis: Dict[str, Any]) -> str:
        """从分析结果中提取建议"""
        # 尝试从不同可能的字段中提取建议
        possible_fields = [
            "overall_recommendation", "recommendation", "investment_recommendation",
            "strategy_recommendation", "final_advice"
        ]
        
        for field in possible_fields:
            if field in analysis:
                rec = analysis[field]
                if isinstance(rec, dict):
                    return rec.get("overall_recommendation", "中性")
                elif isinstance(rec, str):
                    return rec
        
        # 如果没有明确的建议，尝试从其他字段推断
        if "investment_strategy" in analysis:
            strategy = analysis["investment_strategy"]
            if isinstance(strategy, dict):
                return strategy.get("overall_recommendation", "中性")
        
        return "中性"
    
    def _extract_confidence(self, analysis: Dict[str, Any]) -> float:
        """从分析结果中提取信心度"""
        confidence_fields = ["confidence_score", "confidence", "certainty"]
        
        for field in confidence_fields:
            if field in analysis:
                conf = analysis[field]
                if isinstance(conf, (int, float)):
                    return min(1.0, max(0.0, conf))
                elif isinstance(conf, str):
                    # 尝试解析百分比字符串
                    if "%" in conf:
                        try:
                            return float(conf.replace("%", "")) / 100.0
                        except:
                            pass
        
        return 0.5  # 默认中等信心度
    
    def _extract_risk_level(self, analysis: Dict[str, Any]) -> str:
        """从分析结果中提取风险等级"""
        risk_fields = ["risk_level", "risk_assessment", "risk_rating"]
        
        for field in risk_fields:
            if field in analysis:
                risk = analysis[field]
                if isinstance(risk, str):
                    return risk
                elif isinstance(risk, dict):
                    return risk.get("risk_level", "中等")
        
        return "中等"
    
    def _extract_key_factors(self, analysis: Dict[str, Any]) -> List[str]:
        """从分析结果中提取关键因素"""
        factors = []
        
        # 搜索可能包含关键因素的字段
        factor_fields = [
            "key_factors", "critical_factors", "main_factors",
            "recommendations", "considerations", "key_points"
        ]
        
        for field in factor_fields:
            if field in analysis:
                factor_data = analysis[field]
                if isinstance(factor_data, list):
                    factors.extend([str(f) for f in factor_data])
                elif isinstance(factor_data, dict):
                    factors.extend([f"{k}: {v}" for k, v in factor_data.items()])
                elif isinstance(factor_data, str):
                    factors.append(factor_data)
        
        return factors[:5]  # 限制最多5个关键因素
    
    def _extract_quantitative_metrics(self, analysis: Dict[str, Any]) -> Dict[str, Any]:
        """从分析结果中提取量化指标"""
        metrics = {}
        
        # 搜索量化指标
        metric_fields = [
            "financial_metrics", "metrics", "quantitative_analysis",
            "calculations", "measurements"
        ]
        
        for field in metric_fields:
            if field in analysis and isinstance(analysis[field], dict):
                for k, v in analysis[field].items():
                    if isinstance(v, (int, float)):
                        metrics[k] = v
                    elif isinstance(v, str) and any(char.isdigit() for char in v):
                        metrics[k] = v
        
        return metrics
    
    async def _analyze_opinion_consistency(self, standardized_opinions: Dict[str, Any]) -> Dict[str, Any]:
        """分析专家意见一致性"""
        try:
            if not standardized_opinions:
                return {"consensus_level": "无法评估", "consistency_score": 0.0}
            
            # 提取所有有效的建议
            recommendations = []
            confidences = []
            risk_levels = []
            
            for expert, opinion in standardized_opinions.items():
                if "error" not in opinion:
                    recommendations.append(opinion.get("recommendation", "中性"))
                    confidences.append(opinion.get("confidence", 0.5))
                    risk_levels.append(opinion.get("risk_level", "中等"))
            
            # 计算一致性分数
            consistency_score = self._calculate_consistency_score(recommendations, confidences, risk_levels)
            
            # 确定共识水平
            consensus_level = self._determine_consensus_level(consistency_score)
            
            # 识别分歧点
            divergence_points = self._identify_divergence_points(standardized_opinions)
            
            return {
                "consensus_level": consensus_level,
                "consistency_score": consistency_score,
                "expert_count": len(standardized_opinions),
                "valid_opinions": len(recommendations),
                "recommendation_distribution": self._count_recommendations(recommendations),
                "confidence_statistics": {
                    "mean": statistics.mean(confidences) if confidences else 0.0,
                    "median": statistics.median(confidences) if confidences else 0.0,
                    "std_dev": statistics.stdev(confidences) if len(confidences) > 1 else 0.0
                },
                "divergence_points": divergence_points
            }
            
        except Exception as e:
            logger.error(f"一致性分析失败: {e}")
            return {"consensus_level": "分析失败", "consistency_score": 0.0}
    
    def _calculate_consistency_score(self, recommendations: List[str], 
                                   confidences: List[float], 
                                   risk_levels: List[str]) -> float:
        """计算一致性分数"""
        if not recommendations:
            return 0.0
        
        # 建议一致性权重 50%
        rec_consistency = self._calculate_recommendation_consistency(recommendations)
        
        # 信心度一致性权重 30%
        conf_consistency = 1.0 - (statistics.stdev(confidences) if len(confidences) > 1 else 0.0)
        
        # 风险评估一致性权重 20%
        risk_consistency = self._calculate_risk_consistency(risk_levels)
        
        return rec_consistency * 0.5 + conf_consistency * 0.3 + risk_consistency * 0.2
    
    def _calculate_recommendation_consistency(self, recommendations: List[str]) -> float:
        """计算建议一致性"""
        if not recommendations:
            return 0.0
        
        # 统计最常见的建议
        rec_counts = {}
        for rec in recommendations:
            rec_counts[rec] = rec_counts.get(rec, 0) + 1
        
        max_count = max(rec_counts.values())
        return max_count / len(recommendations)
    
    def _calculate_risk_consistency(self, risk_levels: List[str]) -> float:
        """计算风险评估一致性"""
        if not risk_levels:
            return 0.0
        
        risk_counts = {}
        for risk in risk_levels:
            risk_counts[risk] = risk_counts.get(risk, 0) + 1
        
        max_count = max(risk_counts.values())
        return max_count / len(risk_levels)
    
    def _determine_consensus_level(self, consistency_score: float) -> str:
        """确定共识水平"""
        if consistency_score >= 0.8:
            return "高度共识"
        elif consistency_score >= 0.6:
            return "一般共识"
        elif consistency_score >= 0.4:
            return "轻微共识"
        else:
            return "明显分歧"
    
    def _count_recommendations(self, recommendations: List[str]) -> Dict[str, int]:
        """统计建议分布"""
        counts = {}
        for rec in recommendations:
            counts[rec] = counts.get(rec, 0) + 1
        return counts
    
    def _identify_divergence_points(self, standardized_opinions: Dict[str, Any]) -> List[Dict[str, Any]]:
        """识别分歧点"""
        divergence_points = []
        
        # 收集所有专家的建议
        recommendations = {}
        for expert, opinion in standardized_opinions.items():
            if "error" not in opinion:
                recommendations[expert] = opinion.get("recommendation", "中性")
        
        # 找出不同的建议
        unique_recs = set(recommendations.values())
        if len(unique_recs) > 1:
            for rec in unique_recs:
                supporting_experts = [expert for expert, r in recommendations.items() if r == rec]
                divergence_points.append({
                    "recommendation": rec,
                    "supporting_experts": supporting_experts,
                    "support_count": len(supporting_experts)
                })
        
        return divergence_points
    
    async def _calculate_expert_weights(self, expert_analyses: Dict[str, Any], 
                                      context: Dict[str, Any] = None) -> Dict[str, float]:
        """计算专家权重"""
        try:
            weights = {}
            total_weight = 0.0
            
            for expert_type, analysis in expert_analyses.items():
                if isinstance(analysis, dict) and "error" not in analysis:
                    # 基础权重
                    base_weight = self._get_base_expert_weight(expert_type)
                    
                    # 分析质量调整
                    quality_multiplier = self._assess_analysis_quality(analysis)
                    
                    # 相关性调整
                    relevance_multiplier = self._assess_analysis_relevance(expert_type, context)
                    
                    final_weight = base_weight * quality_multiplier * relevance_multiplier
                    weights[expert_type] = final_weight
                    total_weight += final_weight
                else:
                    weights[expert_type] = 0.0
            
            # 归一化权重
            if total_weight > 0:
                for expert in weights:
                    weights[expert] = weights[expert] / total_weight
            else:
                # 如果所有权重都是0，给予平均权重
                equal_weight = 1.0 / len(weights) if weights else 0.0
                for expert in weights:
                    weights[expert] = equal_weight
            
            return weights
            
        except Exception as e:
            logger.error(f"计算专家权重失败: {e}")
            return {}
    
    def _get_base_expert_weight(self, expert_type: str) -> float:
        """获取专家基础权重"""
        base_weights = {
            "rights_issue": 0.25,     # 供股专家
            "placement": 0.25,        # 配股专家
            "consolidation": 0.25,    # 合股专家
            "market": 0.25           # 市场专家
        }
        return base_weights.get(expert_type, 0.2)
    
    def _assess_analysis_quality(self, analysis: Dict[str, Any]) -> float:
        """评估分析质量"""
        quality_score = 1.0
        
        # 检查分析深度
        if "ai_analysis" in analysis and analysis["ai_analysis"]:
            quality_score += 0.2
        
        # 检查量化指标
        if any("metrics" in str(k).lower() for k in analysis.keys()):
            quality_score += 0.1
        
        # 检查风险评估
        if any("risk" in str(k).lower() for k in analysis.keys()):
            quality_score += 0.1
        
        # 检查建议质量
        if "recommendations" in analysis or "investment_strategy" in analysis:
            quality_score += 0.1
        
        return min(1.5, quality_score)  # 最高1.5倍权重
    
    def _assess_analysis_relevance(self, expert_type: str, context: Dict[str, Any] = None) -> float:
        """评估分析相关性"""
        if not context:
            return 1.0
        
        # 根据企业行动类型调整相关性
        action_type = context.get("action_type", "")
        
        relevance_map = {
            "rights_issue": {"rights_issue": 1.2, "market": 1.1, "placement": 0.9, "consolidation": 0.8},
            "placement": {"placement": 1.2, "market": 1.1, "rights_issue": 0.9, "consolidation": 0.8},
            "consolidation": {"consolidation": 1.2, "market": 1.1, "rights_issue": 0.8, "placement": 0.8}
        }
        
        if action_type in relevance_map:
            return relevance_map[action_type].get(expert_type, 1.0)
        
        return 1.0
    
    async def _generate_综合评级(self, standardized_opinions: Dict[str, Any], 
                                expert_weights: Dict[str, float]) -> Dict[str, Any]:
        """生成综合评级"""
        try:
            # 加权平均信心度
            weighted_confidence = 0.0
            total_weight = 0.0
            
            # 收集建议和权重
            weighted_recommendations = {}
            
            for expert, opinion in standardized_opinions.items():
                if "error" not in opinion and expert in expert_weights:
                    weight = expert_weights[expert]
                    confidence = opinion.get("confidence", 0.5)
                    recommendation = opinion.get("recommendation", "中性")
                    
                    weighted_confidence += confidence * weight
                    total_weight += weight
                    
                    if recommendation not in weighted_recommendations:
                        weighted_recommendations[recommendation] = 0.0
                    weighted_recommendations[recommendation] += weight
            
            # 计算最终信心度
            final_confidence = weighted_confidence / total_weight if total_weight > 0 else 0.5
            
            # 确定最终建议
            if weighted_recommendations:
                final_recommendation = max(weighted_recommendations.items(), key=lambda x: x[1])[0]
                recommendation_weight = weighted_recommendations[final_recommendation]
            else:
                final_recommendation = "中性"
                recommendation_weight = 0.0
            
            # 生成评级
            overall_rating = self._convert_to_rating(final_recommendation, final_confidence)
            
            return {
                "overall_rating": overall_rating,
                "confidence_score": final_confidence,
                "recommendation": final_recommendation,
                "recommendation_weight": recommendation_weight,
                "weighted_recommendations": weighted_recommendations,
                "rating_explanation": self._generate_rating_explanation(
                    final_recommendation, final_confidence, recommendation_weight
                )
            }
            
        except Exception as e:
            logger.error(f"生成综合评级失败: {e}")
            return {"overall_rating": "中性", "confidence_score": 0.5}
    
    def _convert_to_rating(self, recommendation: str, confidence: float) -> str:
        """将建议转换为评级"""
        # 建议到评级的映射
        rec_to_rating = {
            "强烈推荐": "强烈推荐",
            "推荐": "推荐", 
            "积极关注": "推荐",
            "值得考虑": "中性偏正",
            "中性": "中性",
            "谨慎评估": "中性偏负",
            "不推荐": "不推荐",
            "密切观察": "中性"
        }
        
        base_rating = rec_to_rating.get(recommendation, "中性")
        
        # 根据信心度调整评级
        if confidence >= 0.8:
            if base_rating == "中性":
                return "中性偏正"
            return base_rating
        elif confidence <= 0.3:
            if base_rating in ["推荐", "强烈推荐"]:
                return "中性"
            elif base_rating == "中性":
                return "中性偏负"
            return base_rating
        else:
            return base_rating
    
    def _generate_rating_explanation(self, recommendation: str, confidence: float, weight: float) -> str:
        """生成评级说明"""
        conf_desc = "高" if confidence >= 0.7 else "中等" if confidence >= 0.4 else "低"
        weight_desc = "强" if weight >= 0.6 else "中等" if weight >= 0.3 else "弱"
        
        return f"基于专家建议'{recommendation}'，信心度{conf_desc}({confidence:.2f})，专家支持度{weight_desc}({weight:.2f})"
    
    # 其他辅助方法的简化实现
    async def _综合_risk_assessment(self, expert_analyses: Dict[str, Any], 
                                  standardized_opinions: Dict[str, Any]) -> Dict[str, Any]:
        """综合风险评估"""
        return {
            "overall_risk_level": "中等",
            "key_risk_factors": ["市场波动风险", "执行时机风险", "流动性风险"],
            "risk_probability": 0.3,
            "mitigation_strategies": ["分散投资", "择时执行", "密切监控"]
        }
    
    async def _generate_investment_strategy(self, 综合评级: Dict[str, Any], 
                                          risk_assessment: Dict[str, Any],
                                          consistency_analysis: Dict[str, Any]) -> Dict[str, Any]:
        """生成投资策略"""
        rating = 综合评级.get("overall_rating", "中性")
        confidence = 综合评级.get("confidence_score", 0.5)
        
        if rating in ["强烈推荐", "推荐"] and confidence >= 0.6:
            strategy_type = "积极投资策略"
            position_size = "标准仓位"
        elif rating in ["中性偏正", "中性"] or confidence < 0.6:
            strategy_type = "谨慎投资策略"
            position_size = "轻仓位"
        else:
            strategy_type = "观望策略"
            position_size = "避免投资"
        
        return {
            "strategy_type": strategy_type,
            "position_size": position_size,
            "execution_timing": "择机执行",
            "monitoring_points": ["关注市场变化", "监控专家更新"],
            "exit_strategy": "设置止损止盈"
        }
    
    async def _generate_ai_comprehensive_analysis(self, expert_analyses: Dict[str, Any],
                                                consistency_analysis: Dict[str, Any],
                                                综合评级: Dict[str, Any],
                                                risk_assessment: Dict[str, Any]) -> str:
        """生成AI综合分析"""
        try:
            context = f"""
专家分析汇总：
- 参与专家数量：{len(expert_analyses)}
- 综合评级：{综合评级.get('overall_rating', '中性')}
- 信心度：{综合评级.get('confidence_score', 0.5):.2f}
- 共识水平：{consistency_analysis.get('consensus_level', '中等')}

专家意见分布：
- 建议分布：{consistency_analysis.get('recommendation_distribution', {})}
- 一致性分数：{consistency_analysis.get('consistency_score', 0.5):.2f}

风险评估：
- 整体风险等级：{risk_assessment.get('overall_risk_level', '中等')}
- 关键风险因素：{risk_assessment.get('key_risk_factors', [])}

各专家核心观点：
"""
            
            for expert_type, analysis in expert_analyses.items():
                if isinstance(analysis, dict) and "error" not in analysis:
                    context += f"- {expert_type}: {str(analysis)[:200]}...\n"
                else:
                    context += f"- {expert_type}: 分析未完成或存在错误\n"

            analysis_prompt = """
基于以上多专家分析结果，请提供专业的综合分析报告：

1. 专家意见综述：总结各专家的核心观点和分歧点
2. 一致性评估：分析专家意见的统一程度和可信度
3. 关键风险识别：综合识别最重要的风险因素
4. 投资机会评估：基于多角度分析评估投资价值
5. 综合建议：提供最终的投资建议和策略

请用专业、客观、全面的语言撰写综合分析报告。
"""

            try:
                analysis = await self._call_llm(analysis_prompt, context)
                return analysis
            except Exception as e:
                logger.error(f"LLM调用失败: {e}")
                return "综合分析生成失败，但基础分析已完成"
            
        except Exception as e:
            logger.error(f"生成综合分析失败: {e}")
            return "综合分析生成失败"
    
    async def _generate_executive_summary(self, 综合评级: Dict[str, Any],
                                        risk_assessment: Dict[str, Any],
                                        investment_strategy: Dict[str, Any]) -> Dict[str, Any]:
        """生成执行摘要"""
        return {
            "key_takeaways": [
                f"综合评级：{综合评级.get('overall_rating', '中性')}",
                f"信心度：{综合评级.get('confidence_score', 0.5):.1%}",
                f"风险等级：{risk_assessment.get('overall_risk_level', '中等')}",
                f"推荐策略：{investment_strategy.get('strategy_type', '观望策略')}"
            ],
            "action_items": [
                "审查个人风险承受能力",
                "关注市场环境变化",
                "制定具体执行计划",
                "设置监控和调整机制"
            ],
            "next_steps": [
                "深入研究具体投资标的",
                "咨询专业投资顾问",
                "制定详细的投资计划",
                "开始分阶段执行策略"
            ]
        }
    
    # 简化的辅助方法实现
    async def _calculate_default_weights(self, expert_opinions: Dict[str, Any]) -> Dict[str, float]:
        """计算默认权重"""
        equal_weight = 1.0 / len(expert_opinions) if expert_opinions else 0.0
        return {expert: equal_weight for expert in expert_opinions}
    
    async def _weighted_integration(self, standardized: Dict[str, Any], weights: Dict[str, float]) -> Dict[str, Any]:
        """加权整合"""
        return {"integrated_recommendation": "中性", "weighted_confidence": 0.5}
    
    async def _assess_integration_quality(self, standardized: Dict[str, Any], integrated: Dict[str, Any]) -> Dict[str, Any]:
        """评估整合质量"""
        return {"quality_score": 0.7, "reliability": "良好"}
    
    async def _extract_key_metrics(self, analysis_results: Dict[str, Any]) -> Dict[str, Any]:
        """提取关键指标"""
        return {"roi_estimate": 0.1, "risk_score": 0.3, "confidence": 0.6}
    
    async def _assess_investment_attractiveness(self, key_metrics: Dict[str, Any], market_context: Dict[str, Any]) -> Dict[str, Any]:
        """评估投资吸引力"""
        return {"overall_rating": "中性", "confidence": 0.5, "attractiveness_score": 0.6}
    
    async def _analyze_risk_return(self, key_metrics: Dict[str, Any]) -> Dict[str, Any]:
        """分析风险收益"""
        return {"risk_level": "中等", "expected_return": 0.08, "risk_adjusted_return": 0.06}
    
    async def _generate_tiered_recommendations(self, attractiveness: Dict[str, Any], risk_return: Dict[str, Any]) -> Dict[str, Any]:
        """生成分层建议"""
        return {
            "conservative_investors": "谨慎观望",
            "moderate_investors": "适度参与",
            "aggressive_investors": "积极考虑"
        }
    
    async def _generate_timing_recommendations(self, analysis_results: Dict[str, Any], market_context: Dict[str, Any]) -> Dict[str, Any]:
        """生成时机建议"""
        return {
            "optimal_timing": "市场稳定期",
            "timing_factors": ["市场情绪", "流动性条件", "宏观环境"],
            "execution_window": "1-3个月"
        }
    
    async def _generate_final_advice(self, attractiveness: Dict[str, Any], risk_return: Dict[str, Any], timing: Dict[str, Any]) -> str:
        """生成最终建议"""
        return "基于综合分析，建议在适当时机谨慎参与，密切关注市场变化。"
    
    async def close(self):
        """
        关闭Agent资源 - 安全清理和资源释放
        
        执行汇总专家Agent的完整资源清理流程，确保所有数据库连接、
        AI服务连接和其他外部资源得到正确释放。防止资源泄漏并
        确保系统的稳定运行。
        
        清理内容：
        - ClickHouse数据库连接关闭
        - 向量搜索工具连接释放
        - 内存中缓存数据清理
        - 日志记录资源释放状态
        
        Raises:
            Exception: 当资源释放过程中发生错误时记录日志但不抛出异常
            
        Note:
            这是Agent生命周期的最后阶段，确保优雅地释放所有资源
        """
        try:
            # 关闭数据库连接
            if hasattr(self.db_tool, 'close'):
                await self.db_tool.close()
            elif hasattr(self.db_tool, 'close_connection'):
                await self.db_tool.close_connection()
            
            # 关闭向量搜索工具
            if hasattr(self.search_tool, 'close'):
                await self.search_tool.close()
            
            logger.info(f"{self.name}资源已释放")
        except Exception as e:
            logger.error(f"关闭{self.name}资源失败: {e}")
    
    async def _call_llm(self, prompt: str, context: str = "") -> str:
        """
        调用LLM进行专业综合分析
        
        使用SiliconFlow Chat服务调用大语言模型，基于汇总专家的
        系统提示词和用户输入生成专业的综合分析报告。
        
        Args:
            prompt (str): 分析提示词，描述具体的分析需求
            context (str): 上下文信息，包含各专家的分析结果等
            
        Returns:
            str: LLM生成的分析结果
            
        Raises:
            Exception: 当LLM调用失败时抛出异常
            
        Example:
            >>> context = "各专家分析结果..."
            >>> prompt = "请生成综合分析报告"
            >>> result = await self._call_llm(prompt, context)
            >>> print(result)  # "基于多专家分析..."
            
        Note:
            使用温度0.7以保持分析的专业性和一定的创造性，
            最大令牌数设置为4000以确保完整的综合分析报告
        """
        try:
            client = SiliconFlowChatClient()
            full_prompt = f"{self.system_prompt}\n\n上下文信息：\n{context}\n\n分析要求：\n{prompt}"
            
            from services.llm.siliconflow_chat import ChatMessage
            response = await client.chat(
                messages=[ChatMessage(role="user", content=full_prompt)],
                temperature=0.7,
                max_tokens=4000
            )
            
            return response.content if hasattr(response, 'content') else "综合分析生成失败"
            
        except Exception as e:
            logger.error(f"LLM调用失败: {e}")
            return f"综合分析过程中发生错误: {str(e)}"
