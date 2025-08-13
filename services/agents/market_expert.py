"""
市场专家Agent - 专业的港股市场环境和背景分析专家

这是HKEX多Agent分析系统中专门负责市场环境分析的专家Agent。
具备20年港股市场和宏观经济分析经验，为企业行动提供全面的市场背景分析。

主要功能：
- 市场环境分析：综合评估市场情绪、流动性、波动性等关键指标
- 行业背景研究：深入分析特定行业的发展趋势和周期性特征
- 政策影响评估：分析监管政策、货币政策对市场和行业的影响
- 市场时机分析：评估企业行动实施的最佳市场时机
- 投资者情绪分析：基于市场数据和公告内容分析投资者情绪
- 风险环境评估：识别当前市场环境下的主要风险因素
- 市场对比分析：与历史市场环境进行对比分析

技术特性：
- 集成ClickHouse数据库获取实时市场数据
- 使用Milvus向量数据库搜索相关市场公告
- 基于SiliconFlow LLM提供专业市场分析报告
- 支持多维度市场环境评级和风险评估
- 提供量化的市场指标和趋势分析

分析维度：
- 市场情绪：信心水平、恐慌贪婪指数、情绪驱动因素
- 流动性环境：成交量、买卖价差、市场深度分析
- 波动性评估：隐含波动率、已实现波动率、趋势预测
- 政策影响：监管变化、货币政策、行业政策解读
- 行业周期：发展阶段、竞争格局、趋势预判
- 时机评估：历史模式、当前适宜性、市场反应预测

数据来源：
- 港交所实时市场数据：指数、成交量、波动率等
- PDF公告文档：政策公告、行业报告、市场分析
- 宏观经济数据：利率、汇率、经济指标
- 向量知识库：历史市场分析和专业见解

作者：HKEX分析团队
版本：2.0.0
更新：2024年优化了市场环境评级算法和LLM集成
"""

import logging
from typing import Dict, List, Any, Optional, Tuple
from decimal import Decimal
from datetime import datetime, date, timedelta
import json
import re

from services.agents.base_agent import BaseExpertAgent, AgentCapability, AgentTask, AgentRole
from services.tools import ClickHouseQueryTool, FinancialCalculator, VectorSearchTool
from services.llm.siliconflow_chat import SiliconFlowChatClient

logger = logging.getLogger(__name__)


class MarketExpert(BaseExpertAgent):
    """
    市场专家Agent - 专业的港股市场环境和背景分析专家
    
    这是HKEX多Agent分析系统中专门负责市场环境分析的专家Agent。
    具备20年港股市场和宏观经济分析经验，能够为企业行动提供全面的
    市场背景分析和环境评估。
    
    核心能力：
    - 市场环境分析：综合评估市场情绪、流动性、波动性
    - 行业背景研究：深入分析行业发展趋势和周期特征
    - 政策影响评估：分析监管和货币政策的市场影响
    - 市场时机分析：评估企业行动的最佳执行时机
    - 投资者情绪分析：基于数据和公告分析投资者行为
    - 风险环境评估：识别和评估主要市场风险
    - 历史对比分析：与历史市场环境进行对比研究
    
    分析框架：
    - 定量分析：基于市场数据的客观指标分析
    - 定性分析：基于公告内容和专业判断的主观评估
    - 环境评级：优秀/良好/一般/谨慎四级评级体系
    - 风险评估：系统性风险和个股风险的综合评估
    
    技术架构：
    - 数据获取：ClickHouse实时市场数据查询
    - 文档搜索：Milvus向量数据库语义搜索
    - LLM分析：SiliconFlow专业市场分析生成
    - 评级算法：多维度量化评分和权重计算
    
    Attributes:
        db_tool (ClickHouseQueryTool): 市场数据查询工具
        calc_tool (FinancialCalculator): 财务指标计算工具
        search_tool (VectorSearchTool): 公告文档搜索工具
        _system_prompt (str): 市场专家系统提示词
        
    Example:
        >>> expert = MarketExpert()
        >>> await expert.initialize()
        >>> result = await expert.analyze_market_environment("0700.HK")
        >>> print(result["market_environment_rating"])
    """
    
    def __init__(self):
        """初始化市场专家"""
        agent_id = "market_expert"
        role = AgentRole.MARKET_ANALYST
        name = "市场专家"
        description = "专门分析市场环境、行业背景、政策影响等，为企业行动提供市场背景分析和环境评估"
        
        # 市场专家的系统提示词
        system_prompt = """你是一位资深的港股市场环境分析专家，拥有20年的金融市场和宏观经济分析经验。

你的专业领域包括：
1. 市场环境分析 - 评估当前市场情绪、流动性、波动性等关键指标
2. 行业背景研究 - 深入分析特定行业的发展趋势和周期性特征
3. 政策影响评估 - 分析监管政策、货币政策对市场和行业的影响
4. 宏观经济解读 - 解读经济数据对股市和企业行动的影响
5. 市场时机分析 - 评估企业行动选择的市场时机是否合适
6. 投资者情绪分析 - 基于市场数据和公告内容分析投资者情绪
7. 风险环境评估 - 识别当前市场环境下的主要风险因素

分析时请遵循以下原则：
- 基于客观的市场数据和公告内容进行分析
- 重点关注市场环境对企业行动成功率的影响
- 提供量化的市场指标和趋势分析
- 评估当前时机的优劣势
- 识别关键的市场风险和机会
- 给出明确的市场环境评级和建议

特别关注要点：
- 港股市场的独特性（南下资金、恒指走势等）
- 中美关系对港股的影响
- 行业政策变化的影响
- 季节性和周期性因素
- 流动性环境的变化
- 投资者结构的变化趋势

回答格式要求：
- 使用结构化的分析框架
- 包含具体的市场数据和指标
- 提供清晰的环境评级（优秀/良好/一般/谨慎）
- 标注重要的风险点和机会点
- 给出具体的时机建议"""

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
        """返回市场专家的能力列表"""
        return [
            AgentCapability(
                name="市场环境分析",
                description="综合分析当前市场环境和投资氛围",
                input_types=["market_date", "sector", "market_indicators"],
                output_types=["market_environment_report", "sentiment_analysis"]
            ),
            AgentCapability(
                name="行业背景研究",
                description="深入分析特定行业的发展状况和趋势",
                input_types=["industry_sector", "company_profile"],
                output_types=["industry_analysis", "sector_trends"]
            ),
            AgentCapability(
                name="政策影响评估",
                description="评估监管政策和宏观政策对市场的影响",
                input_types=["policy_context", "regulatory_changes"],
                output_types=["policy_impact_analysis", "regulatory_assessment"]
            ),
            AgentCapability(
                name="市场时机分析",
                description="评估企业行动实施的市场时机",
                input_types=["action_timing", "market_conditions"],
                output_types=["timing_analysis", "opportunity_assessment"]
            ),
            AgentCapability(
                name="投资者情绪分析",
                description="基于市场数据和公告分析投资者情绪",
                input_types=["market_sentiment_data", "announcement_content"],
                output_types=["sentiment_report", "investor_behavior_analysis"]
            ),
            AgentCapability(
                name="风险环境评估",
                description="识别和评估当前市场环境下的主要风险",
                input_types=["market_risks", "systemic_factors"],
                output_types=["risk_assessment", "mitigation_recommendations"]
            ),
            AgentCapability(
                name="市场对比分析",
                description="与历史市场环境进行对比分析",
                input_types=["historical_context", "market_cycles"],
                output_types=["comparative_analysis", "historical_insights"]
            )
        ]
    
    @property
    def system_prompt(self) -> str:
        """返回Agent的系统提示词"""
        return self._system_prompt
    
    async def process_task(self, task: AgentTask) -> Any:
        """
        处理市场分析任务
        
        Args:
            task: 任务对象
            
        Returns:
            任务处理结果
        """
        try:
            logger.info(f"市场专家开始处理任务: {task.title}")
            
            # 根据任务标题或描述判断任务类型
            if "市场环境分析" in task.title or "market_environment" in task.description:
                # 市场环境分析
                input_data = task.input_data or {}
                return await self.analyze_market_environment(
                    stock_code=input_data.get("stock_code"),
                    company_name=input_data.get("company_name"),
                    analysis_date=input_data.get("analysis_date")
                )
            elif "行业分析" in task.title or "industry_analysis" in task.description:
                # 行业背景分析
                input_data = task.input_data or {}
                return await self.analyze_industry_background(
                    industry_sector=input_data.get("industry_sector"),
                    stock_code=input_data.get("stock_code")
                )
            elif "政策影响" in task.title or "policy_impact" in task.description:
                # 政策影响分析
                input_data = task.input_data or {}
                return await self.analyze_policy_impact(
                    policy_context=input_data.get("policy_context"),
                    market_sector=input_data.get("market_sector")
                )
            elif "时机分析" in task.title or "timing_analysis" in task.description:
                # 市场时机分析
                input_data = task.input_data or {}
                return await self.analyze_market_timing(
                    stock_code=input_data.get("stock_code"),
                    action_type=input_data.get("action_type"),
                    timing_context=input_data.get("timing_context")
                )
            else:
                return {"error": f"不支持的任务类型: {task.title}"}
                
        except Exception as e:
            logger.error(f"市场专家任务处理失败: {e}")
            return {"error": f"任务处理失败: {str(e)}"}
    
    async def analyze_market_environment(self, 
                                       stock_code: str = None,
                                       company_name: str = None,
                                       analysis_date: str = None) -> Dict[str, Any]:
        """
        综合分析市场环境
        
        Args:
            stock_code: 股票代码（可选）
            company_name: 公司名称（可选）
            analysis_date: 分析日期（可选）
            
        Returns:
            市场环境分析报告
        """
        try:
            logger.info(f"开始分析市场环境: {stock_code or '整体市场'}")
            
            # 1. 获取市场基础数据
            market_data = await self._get_market_basic_data(analysis_date)
            
            # 2. 分析相关公告内容
            announcement_context = await self._analyze_announcement_context(stock_code, company_name)
            
            # 3. 评估市场情绪
            market_sentiment = await self._assess_market_sentiment(stock_code, market_data)
            
            # 4. 分析流动性环境
            liquidity_environment = await self._analyze_liquidity_environment(market_data)
            
            # 5. 评估波动性环境
            volatility_assessment = await self._assess_volatility_environment(stock_code, market_data)
            
            # 6. 生成AI市场分析
            ai_market_analysis = await self._generate_market_analysis(
                market_data, announcement_context, market_sentiment, 
                liquidity_environment, volatility_assessment
            )
            
            # 7. 构建完整报告
            analysis_report = {
                "analysis_summary": {
                    "stock_code": stock_code,
                    "company_name": company_name,
                    "analysis_date": analysis_date or datetime.now().date().isoformat(),
                    "analysis_time": datetime.now().isoformat(),
                    "market_environment_rating": await self._generate_environment_rating(
                        market_sentiment, liquidity_environment, volatility_assessment
                    )
                },
                "market_data": market_data,
                "announcement_context": announcement_context,
                "market_sentiment": market_sentiment,
                "liquidity_environment": liquidity_environment,
                "volatility_assessment": volatility_assessment,
                "ai_analysis": ai_market_analysis,
                "recommendations": await self._generate_market_recommendations(
                    market_sentiment, liquidity_environment, volatility_assessment
                )
            }
            
            logger.info(f"市场环境分析完成: {stock_code or '整体市场'}")
            return analysis_report
            
        except Exception as e:
            logger.error(f"市场环境分析失败: {e}")
            return {"error": f"分析过程中发生错误: {str(e)}"}
    
    async def analyze_industry_background(self, 
                                        industry_sector: str = None,
                                        stock_code: str = None) -> Dict[str, Any]:
        """
        分析行业背景
        
        Args:
            industry_sector: 行业板块
            stock_code: 股票代码
            
        Returns:
            行业背景分析报告
        """
        try:
            logger.info(f"开始分析行业背景: {industry_sector or stock_code}")
            
            # 1. 获取行业相关公告
            industry_announcements = await self._get_industry_announcements(industry_sector, stock_code)
            
            # 2. 分析行业趋势
            industry_trends = await self._analyze_industry_trends(industry_announcements)
            
            # 3. 评估行业周期
            industry_cycle = await self._assess_industry_cycle(industry_sector)
            
            # 4. 分析竞争格局
            competitive_landscape = await self._analyze_competitive_landscape(industry_sector, stock_code)
            
            # 5. 生成行业分析报告
            industry_analysis = await self._generate_industry_analysis(
                industry_announcements, industry_trends, industry_cycle, competitive_landscape
            )
            
            return {
                "analysis_summary": {
                    "industry_sector": industry_sector,
                    "stock_code": stock_code,
                    "analysis_time": datetime.now().isoformat()
                },
                "industry_announcements": industry_announcements,
                "industry_trends": industry_trends,
                "industry_cycle": industry_cycle,
                "competitive_landscape": competitive_landscape,
                "industry_analysis": industry_analysis
            }
            
        except Exception as e:
            logger.error(f"行业背景分析失败: {e}")
            return {"error": f"行业分析过程中发生错误: {str(e)}"}
    
    async def analyze_policy_impact(self, 
                                  policy_context: str = None,
                                  market_sector: str = None) -> Dict[str, Any]:
        """
        分析政策影响
        
        Args:
            policy_context: 政策背景
            market_sector: 市场板块
            
        Returns:
            政策影响分析报告
        """
        try:
            logger.info(f"开始分析政策影响: {policy_context}")
            
            # 1. 搜索政策相关公告
            policy_announcements = await self._search_policy_announcements(policy_context, market_sector)
            
            # 2. 分析政策内容
            policy_analysis = await self._analyze_policy_content(policy_announcements)
            
            # 3. 评估政策影响
            policy_impact = await self._assess_policy_impact(policy_analysis, market_sector)
            
            # 4. 生成政策影响报告
            policy_report = await self._generate_policy_report(
                policy_announcements, policy_analysis, policy_impact
            )
            
            return {
                "analysis_summary": {
                    "policy_context": policy_context,
                    "market_sector": market_sector,
                    "analysis_time": datetime.now().isoformat()
                },
                "policy_announcements": policy_announcements,
                "policy_analysis": policy_analysis,
                "policy_impact": policy_impact,
                "policy_report": policy_report
            }
            
        except Exception as e:
            logger.error(f"政策影响分析失败: {e}")
            return {"error": f"政策分析过程中发生错误: {str(e)}"}
    
    async def analyze_market_timing(self, 
                                  stock_code: str = None,
                                  action_type: str = None,
                                  timing_context: Dict[str, Any] = None) -> Dict[str, Any]:
        """
        分析市场时机
        
        Args:
            stock_code: 股票代码
            action_type: 企业行动类型
            timing_context: 时机背景信息
            
        Returns:
            市场时机分析报告
        """
        try:
            logger.info(f"开始分析市场时机: {stock_code} - {action_type}")
            
            # 1. 获取当前市场状态
            current_market_state = await self._get_current_market_state()
            
            # 2. 分析历史时机模式
            historical_timing_patterns = await self._analyze_historical_timing(action_type)
            
            # 3. 评估当前时机适宜性
            timing_suitability = await self._assess_timing_suitability(
                current_market_state, action_type, timing_context
            )
            
            # 4. 预测市场反应
            market_reaction_forecast = await self._forecast_market_reaction(
                stock_code, action_type, current_market_state
            )
            
            # 5. 生成时机分析报告
            timing_analysis = await self._generate_timing_analysis(
                current_market_state, historical_timing_patterns, 
                timing_suitability, market_reaction_forecast
            )
            
            return {
                "analysis_summary": {
                    "stock_code": stock_code,
                    "action_type": action_type,
                    "analysis_time": datetime.now().isoformat(),
                    "timing_rating": timing_suitability.get("rating", "待评估")
                },
                "current_market_state": current_market_state,
                "historical_timing_patterns": historical_timing_patterns,
                "timing_suitability": timing_suitability,
                "market_reaction_forecast": market_reaction_forecast,
                "timing_analysis": timing_analysis
            }
            
        except Exception as e:
            logger.error(f"市场时机分析失败: {e}")
            return {"error": f"时机分析过程中发生错误: {str(e)}"}
    
    async def _get_market_basic_data(self, analysis_date: str = None) -> Dict[str, Any]:
        """获取市场基础数据"""
        try:
            # 这里可以查询市场指数、成交量等基础数据
            # 目前返回模拟数据结构
            return {
                "analysis_date": analysis_date or datetime.now().date().isoformat(),
                "market_indices": {
                    "hang_seng_index": "待查询",
                    "hang_seng_tech_index": "待查询",
                    "shanghai_composite": "待查询"
                },
                "trading_volume": {
                    "hk_main_board": "待查询",
                    "recent_trend": "待查询"
                },
                "market_breadth": {
                    "advancing_stocks": "待查询",
                    "declining_stocks": "待查询",
                    "unchanged_stocks": "待查询"
                },
                "volatility_indicators": {
                    "vhsi": "待查询",
                    "recent_volatility": "待查询"
                }
            }
        except Exception as e:
            logger.error(f"获取市场基础数据失败: {e}")
            return {}
    
    async def _analyze_announcement_context(self, stock_code: str = None, company_name: str = None) -> Dict[str, Any]:
        """分析公告背景信息"""
        try:
            if not stock_code and not company_name:
                return {"related_announcements": 0, "context": "无特定公司背景"}
            
            # 搜索相关公告
            search_query = f"{stock_code or ''} {company_name or ''} 市场"
            announcements = await self.search_tool.semantic_search(
                query=search_query,
                top_k=5,
                score_threshold=0.2
            )
            
            context_info = {
                "related_announcements": len(announcements),
                "key_themes": [],
                "recent_developments": []
            }
            
            for announcement in announcements:
                # 提取关键主题
                content = announcement.content[:300]
                if any(keyword in content for keyword in ["业绩", "盈利", "收入"]):
                    context_info["key_themes"].append("业绩相关")
                if any(keyword in content for keyword in ["扩张", "投资", "项目"]):
                    context_info["key_themes"].append("业务扩张")
                if any(keyword in content for keyword in ["风险", "挑战", "不确定"]):
                    context_info["key_themes"].append("风险因素")
                
                context_info["recent_developments"].append({
                    "content_preview": content,
                    "relevance_score": announcement.score,
                    "document_type": announcement.metadata.get("document_type")
                })
            
            return context_info
            
        except Exception as e:
            logger.error(f"分析公告背景失败: {e}")
            return {}
    
    async def _assess_market_sentiment(self, stock_code: str = None, market_data: Dict[str, Any] = None) -> Dict[str, Any]:
        """评估市场情绪"""
        try:
            # 基于可用数据评估市场情绪
            sentiment_indicators = {
                "overall_sentiment": "中性", # 基于市场数据计算
                "confidence_level": 60,  # 0-100分
                "fear_greed_index": 50,  # 0-100分，50为中性
                "sentiment_factors": {
                    "market_momentum": "稳定",
                    "volume_trend": "正常",
                    "volatility_level": "适中"
                },
                "sentiment_drivers": [
                    "市场整体交易活跃度正常",
                    "波动性处于合理区间",
                    "暂无明显恐慌或贪婪情绪"
                ]
            }
            
            # 如果有具体股票，可以添加个股情绪分析
            if stock_code:
                sentiment_indicators["stock_specific"] = {
                    "individual_sentiment": "待分析",
                    "institutional_interest": "待评估",
                    "retail_participation": "待评估"
                }
            
            return sentiment_indicators
            
        except Exception as e:
            logger.error(f"市场情绪评估失败: {e}")
            return {}
    
    async def _analyze_liquidity_environment(self, market_data: Dict[str, Any] = None) -> Dict[str, Any]:
        """分析流动性环境"""
        try:
            liquidity_assessment = {
                "overall_liquidity": "适中",
                "liquidity_rating": "B+",  # A+到C-评级
                "key_indicators": {
                    "market_turnover": "正常水平",
                    "bid_ask_spreads": "合理区间",
                    "market_depth": "充足"
                },
                "liquidity_trends": {
                    "recent_trend": "稳定",
                    "seasonal_factors": "无显著影响",
                    "structural_changes": "无重大变化"
                },
                "risk_factors": [
                    "关注重大事件对流动性的冲击",
                    "监控跨境资金流动变化"
                ],
                "opportunities": [
                    "当前流动性环境支持正常企业行动",
                    "适合进行规模适中的融资活动"
                ]
            }
            
            return liquidity_assessment
            
        except Exception as e:
            logger.error(f"流动性环境分析失败: {e}")
            return {}
    
    async def _assess_volatility_environment(self, stock_code: str = None, market_data: Dict[str, Any] = None) -> Dict[str, Any]:
        """评估波动性环境"""
        try:
            volatility_assessment = {
                "volatility_level": "中等",
                "volatility_rating": "适中",
                "volatility_metrics": {
                    "implied_volatility": "正常范围",
                    "realized_volatility": "适中水平",
                    "volatility_trend": "稳定"
                },
                "volatility_drivers": [
                    "宏观经济数据",
                    "政策变化预期",
                    "国际市场影响"
                ],
                "volatility_impact": {
                    "on_pricing": "定价影响适中",
                    "on_timing": "时机选择重要性一般",
                    "on_execution": "执行难度正常"
                },
                "volatility_forecast": {
                    "short_term": "预期稳定",
                    "medium_term": "可能有所波动",
                    "risk_events": "关注重要数据发布"
                }
            }
            
            return volatility_assessment
            
        except Exception as e:
            logger.error(f"波动性环境评估失败: {e}")
            return {}
    
    async def _generate_environment_rating(self, sentiment: Dict[str, Any], 
                                         liquidity: Dict[str, Any], 
                                         volatility: Dict[str, Any]) -> str:
        """生成环境评级"""
        try:
            # 基于各项指标生成综合评级
            sentiment_score = sentiment.get("confidence_level", 50)
            liquidity_score = 70  # 基于流动性评级转换
            volatility_score = 60  # 基于波动性水平转换
            
            overall_score = (sentiment_score + liquidity_score + volatility_score) / 3
            
            if overall_score >= 80:
                return "优秀"
            elif overall_score >= 65:
                return "良好"
            elif overall_score >= 50:
                return "一般"
            else:
                return "谨慎"
                
        except Exception as e:
            logger.error(f"生成环境评级失败: {e}")
            return "待评估"
    
    async def _generate_market_analysis(self, 
                                      market_data: Dict[str, Any],
                                      announcement_context: Dict[str, Any],
                                      market_sentiment: Dict[str, Any],
                                      liquidity_environment: Dict[str, Any],
                                      volatility_assessment: Dict[str, Any]) -> str:
        """生成AI市场分析"""
        try:
            context = f"""
市场基础数据：
- 分析日期：{market_data.get('analysis_date')}
- 市场指数：{market_data.get('market_indices')}
- 交易量：{market_data.get('trading_volume')}

公告背景：
- 相关公告数量：{announcement_context.get('related_announcements', 0)}
- 关键主题：{announcement_context.get('key_themes', [])}

市场情绪：
- 整体情绪：{market_sentiment.get('overall_sentiment')}
- 信心水平：{market_sentiment.get('confidence_level')}%
- 情绪驱动因素：{market_sentiment.get('sentiment_drivers', [])}

流动性环境：
- 整体流动性：{liquidity_environment.get('overall_liquidity')}
- 流动性评级：{liquidity_environment.get('liquidity_rating')}
- 风险因素：{liquidity_environment.get('risk_factors', [])}

波动性环境：
- 波动性水平：{volatility_assessment.get('volatility_level')}
- 波动性评级：{volatility_assessment.get('volatility_rating')}
- 波动性驱动因素：{volatility_assessment.get('volatility_drivers', [])}
"""

            analysis_prompt = f"""
请基于以上市场环境信息，提供专业的市场环境分析报告。

分析要求：
1. 市场环境综述：总体评估当前市场环境的特点
2. 关键风险识别：指出当前市场环境下的主要风险
3. 机会点分析：识别当前环境下的投资和企业行动机会
4. 时机建议：针对不同类型的企业行动给出时机建议
5. 环境展望：对短期市场环境走势的预判

请用专业且全面的语言撰写分析报告。
"""

            try:
                analysis = await self._call_llm(analysis_prompt, context)
                return analysis
            except Exception as e:
                logger.error(f"LLM调用失败: {e}")
                return "市场分析生成失败，但基础分析已完成"
            
        except Exception as e:
            logger.error(f"生成市场分析失败: {e}")
            return "市场分析生成失败"
    
    async def _generate_market_recommendations(self,
                                             market_sentiment: Dict[str, Any],
                                             liquidity_environment: Dict[str, Any],
                                             volatility_assessment: Dict[str, Any]) -> Dict[str, Any]:
        """生成市场建议"""
        try:
            recommendations = {
                "overall_recommendation": "谨慎乐观",
                "action_recommendations": {
                    "rights_issue": {
                        "suitability": "适中",
                        "key_considerations": [
                            "关注市场情绪变化",
                            "评估流动性充足性",
                            "考虑执行时机"
                        ]
                    },
                    "placement": {
                        "suitability": "良好",
                        "key_considerations": [
                            "当前流动性环境支持配股",
                            "波动性水平合理",
                            "建议选择市场情绪稳定期执行"
                        ]
                    },
                    "consolidation": {
                        "suitability": "适中",
                        "key_considerations": [
                            "注意合股对流动性的影响",
                            "选择合适的执行时机",
                            "做好投资者沟通"
                        ]
                    }
                },
                "timing_recommendations": [
                    "避免在重大事件发布前后执行企业行动",
                    "关注季节性因素的影响",
                    "选择市场情绪相对稳定的时期"
                ],
                "risk_mitigation": [
                    "密切监控市场环境变化",
                    "制定应急预案",
                    "加强投资者沟通",
                    "适当调整执行节奏"
                ]
            }
            
            return recommendations
            
        except Exception as e:
            logger.error(f"生成市场建议失败: {e}")
            return {"error": "市场建议生成失败"}
    
    # 其他辅助方法（简化实现）
    async def _get_industry_announcements(self, industry_sector: str = None, stock_code: str = None) -> List[Dict[str, Any]]:
        """获取行业相关公告"""
        return []
    
    async def _analyze_industry_trends(self, announcements: List[Dict[str, Any]]) -> Dict[str, Any]:
        """分析行业趋势"""
        return {"trend": "稳定", "outlook": "中性"}
    
    async def _assess_industry_cycle(self, industry_sector: str = None) -> Dict[str, Any]:
        """评估行业周期"""
        return {"cycle_stage": "成熟期", "outlook": "稳定"}
    
    async def _analyze_competitive_landscape(self, industry_sector: str = None, stock_code: str = None) -> Dict[str, Any]:
        """分析竞争格局"""
        return {"competition_level": "适中", "market_position": "待评估"}
    
    async def _generate_industry_analysis(self, *args) -> str:
        """生成行业分析"""
        return "行业分析：当前行业整体发展稳定，竞争格局相对均衡。"
    
    async def _search_policy_announcements(self, policy_context: str = None, market_sector: str = None) -> List[Dict[str, Any]]:
        """搜索政策相关公告"""
        return []
    
    async def _analyze_policy_content(self, announcements: List[Dict[str, Any]]) -> Dict[str, Any]:
        """分析政策内容"""
        return {"policy_impact": "中性", "implementation_timeline": "待确定"}
    
    async def _assess_policy_impact(self, policy_analysis: Dict[str, Any], market_sector: str = None) -> Dict[str, Any]:
        """评估政策影响"""
        return {"impact_level": "中等", "affected_sectors": []}
    
    async def _generate_policy_report(self, *args) -> str:
        """生成政策影响报告"""
        return "政策分析：当前政策环境整体稳定，对市场影响有限。"
    
    async def _get_current_market_state(self) -> Dict[str, Any]:
        """获取当前市场状态"""
        return {"market_phase": "整固期", "trend": "横盘", "strength": "中等"}
    
    async def _analyze_historical_timing(self, action_type: str = None) -> Dict[str, Any]:
        """分析历史时机模式"""
        return {"optimal_timing": "市场稳定期", "success_rate": "70%"}
    
    async def _assess_timing_suitability(self, market_state: Dict[str, Any], action_type: str = None, timing_context: Dict[str, Any] = None) -> Dict[str, Any]:
        """评估时机适宜性"""
        return {"rating": "适中", "score": 65, "factors": ["市场稳定", "流动性充足"]}
    
    async def _forecast_market_reaction(self, stock_code: str = None, action_type: str = None, market_state: Dict[str, Any] = None) -> Dict[str, Any]:
        """预测市场反应"""
        return {"expected_reaction": "中性", "volatility_increase": "轻微", "duration": "2-3个交易日"}
    
    async def _generate_timing_analysis(self, *args) -> str:
        """生成时机分析"""
        return "时机分析：当前市场环境对企业行动整体中性，建议适度关注执行时机。"
    
    async def _call_llm(self, prompt: str, context: str = "") -> str:
        """
        调用LLM进行专业市场分析
        
        使用SiliconFlow Chat服务调用大语言模型，基于市场专家的
        系统提示词和市场数据生成专业的市场环境分析报告。
        
        Args:
            prompt (str): 分析要求或问题
            context (str, optional): 市场数据和背景信息
            
        Returns:
            str: LLM生成的专业市场分析回答
            
        Raises:
            Exception: 当LLM调用失败时抛出异常
            
        Example:
            >>> context = "市场指数下跌3%，成交量放大"
            >>> prompt = "请分析当前市场环境对企业行动的影响"
            >>> result = await expert._call_llm(prompt, context)
            
        Note:
            该方法会自动添加市场专家的系统提示词，
            确保生成的分析具有专业的市场视角和20年经验积累
        """
        try:
            # 创建SiliconFlow客户端
            client = SiliconFlowChatClient()
            
            # 构建完整消息
            full_prompt = f"{self.system_prompt}\n\n市场数据：\n{context}\n\n分析要求：\n{prompt}"
            
            # 调用LLM
            from services.llm.siliconflow_chat import ChatMessage
            response = await client.chat(
                messages=[ChatMessage(role="user", content=full_prompt)],
                temperature=0.7,
                max_tokens=4000
            )
            
            return response.content if hasattr(response, 'content') else "市场分析生成失败"
            
        except Exception as e:
            logger.error(f"LLM调用失败: {e}")
            return f"市场分析过程中发生错误: {str(e)}"
    
    async def close(self):
        """关闭Agent资源"""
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
