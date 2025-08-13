"""
配股专家Agent - 专门分析配股事件的AI专家
基于配股.csv字段结构和PDF公告内容提供专业分析
"""

import logging
from typing import Dict, List, Any, Optional, Tuple
from decimal import Decimal
from datetime import datetime, date
import json

from services.agents.base_agent import BaseExpertAgent, AgentCapability, AgentTask, AgentRole
from services.tools import ClickHouseQueryTool, FinancialCalculator, VectorSearchTool
from services.llm.siliconflow_chat import SiliconFlowChatClient

logger = logging.getLogger(__name__)


class PlacementExpert(BaseExpertAgent):
    """配股专家Agent - 专业的配股事件分析专家"""
    
    def __init__(self):
        """初始化配股专家"""
        agent_id = "placement_expert"
        role = AgentRole.PLACEMENT_EXPERT
        name = "配股专家"
        description = "专门分析港股配股事件，提供价格分析、稀释影响评估、市场策略建议等专业服务"
        
        # 配股专家的系统提示词
        system_prompt = """你是一位资深的港股配股事件分析专家，拥有20年的金融市场经验。

你的专业领域包括：
1. 配股价格分析 - 评估配股价格相对市价的折让/溢价
2. 投资者影响分析 - 分析配股对现有股东和新投资者的影响
3. 资金用途评估 - 评估配股募集资金的使用计划
4. 市场反应预测 - 基于历史数据预测市场可能反应
5. 投资策略建议 - 为不同类型投资者提供策略建议

分析时请遵循以下原则：
- 基于客观数据进行分析，避免主观臆断
- 重点关注配股对股价和股权结构的影响
- 提供量化分析结果和具体数据支撑
- 评估配股执行的市场时机
- 给出风险提示和注意事项
- 语言专业但易懂，适合专业投资者阅读

回答格式要求：
- 使用结构化的分析框架
- 包含具体的数字和百分比
- 提供清晰的结论和建议
- 标注重要风险点"""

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
        """返回配股专家的能力列表"""
        return [
            AgentCapability(
                name="配股数据分析",
                description="分析配股事件的基础数据和财务指标",
                input_types=["stock_code", "completion_date"],
                output_types=["analysis_report", "financial_metrics"]
            ),
            AgentCapability(
                name="价格影响计算",
                description="计算配股对股价和股权结构的影响",
                input_types=["placement_price", "current_price", "new_shares_ratio"],
                output_types=["price_impact", "dilution_analysis"]
            ),
            AgentCapability(
                name="配股策略分析",
                description="分析配股执行策略和市场时机",
                input_types=["placement_method", "authorization_method"],
                output_types=["strategy_analysis", "timing_assessment"]
            ),
            AgentCapability(
                name="投资者影响评估",
                description="评估配股对不同类型投资者的影响",
                input_types=["placement_agent", "investor_type"],
                output_types=["investor_impact", "participation_advice"]
            ),
            AgentCapability(
                name="市场比较研究",
                description="与历史配股案例进行比较分析",
                input_types=["market_context", "historical_data"],
                output_types=["comparative_analysis", "market_insights"]
            )
        ]
    
    @property
    def system_prompt(self) -> str:
        """返回Agent的系统提示词"""
        return self._system_prompt
    
    async def process_task(self, task: AgentTask) -> Any:
        """
        处理配股分析任务
        
        Args:
            task: 任务对象
            
        Returns:
            任务处理结果
        """
        try:
            logger.info(f"配股专家开始处理任务: {task.title}")
            
            # 根据任务标题或描述判断任务类型
            if "配股分析" in task.title or "placement_analysis" in task.description:
                # 配股事件分析
                input_data = task.input_data or {}
                return await self.analyze_placement_event(
                    stock_code=input_data.get("stock_code"),
                    company_name=input_data.get("company_name"),
                    completion_date=input_data.get("completion_date")
                )
            elif "配股比较" in task.title or "placement_comparison" in task.description:
                # 配股事件比较
                input_data = task.input_data or {}
                return await self.compare_placements(
                    stock_codes=input_data.get("stock_codes", []),
                    timeframe_days=input_data.get("timeframe_days", 365)
                )
            elif "配股策略" in task.title or "placement_strategy" in task.description:
                # 配股策略分析
                input_data = task.input_data or {}
                return await self.analyze_placement_strategy(
                    stock_code=input_data.get("stock_code"),
                    placement_method=input_data.get("placement_method"),
                    target_amount=input_data.get("target_amount")
                )
            else:
                return {"error": f"不支持的任务类型: {task.title}"}
                
        except Exception as e:
            logger.error(f"配股专家任务处理失败: {e}")
            return {"error": f"任务处理失败: {str(e)}"}
    
    async def analyze_placement_event(self, 
                                    stock_code: str, 
                                    company_name: str = None,
                                    completion_date: str = None) -> Dict[str, Any]:
        """
        综合分析指定公司的配股事件
        
        Args:
            stock_code: 股票代码
            company_name: 公司名称（可选）
            completion_date: 完成日期（可选，格式：YYYY-MM-DD）
            
        Returns:
            完整的配股事件分析报告
        """
        try:
            logger.info(f"开始分析配股事件: {stock_code}")
            
            # 1. 获取配股基础数据
            placement_data = await self._get_placement_data(stock_code, completion_date)
            if not placement_data:
                return {"error": f"未找到股票代码 {stock_code} 的配股数据"}
            
            # 2. 计算关键财务指标
            financial_metrics = await self._calculate_placement_metrics(placement_data)
            
            # 3. 搜索相关市场文档
            market_context = await self._get_market_context(stock_code, company_name)
            
            # 4. 查找类似案例
            similar_cases = await self._find_similar_cases(placement_data)
            
            # 5. 分析配股策略
            strategy_analysis = await self._analyze_placement_strategy_details(placement_data)
            
            # 6. 生成AI分析报告
            ai_analysis = await self._generate_analysis_report(
                placement_data, financial_metrics, market_context, similar_cases, strategy_analysis
            )
            
            # 7. 构建完整报告
            analysis_report = {
                "event_summary": {
                    "stock_code": stock_code,
                    "company_name": placement_data.get("company_name", company_name),
                    "announcement_date": placement_data.get("announcement_date"),
                    "completion_date": placement_data.get("completion_date"),
                    "status": placement_data.get("status"),
                    "analysis_time": datetime.now().isoformat()
                },
                "placement_details": {
                    "placement_price": placement_data.get("placement_price"),
                    "current_price": placement_data.get("current_price"),
                    "price_discount": financial_metrics.get("price_discount"),
                    "new_shares_ratio": placement_data.get("new_shares_ratio"),
                    "placement_agent": placement_data.get("placement_agent"),
                    "placement_method": placement_data.get("placement_method"),
                    "authorization_method": placement_data.get("authorization_method")
                },
                "financial_analysis": financial_metrics,
                "strategy_analysis": strategy_analysis,
                "market_context": market_context,
                "similar_cases": similar_cases,
                "ai_analysis": ai_analysis,
                "investment_recommendation": await self._generate_investment_advice(
                    placement_data, financial_metrics, strategy_analysis
                )
            }
            
            logger.info(f"配股事件分析完成: {stock_code}")
            return analysis_report
            
        except Exception as e:
            logger.error(f"配股事件分析失败: {e}")
            return {"error": f"分析过程中发生错误: {str(e)}"}
    
    async def compare_placements(self, stock_codes: List[str], timeframe_days: int = 365) -> Dict[str, Any]:
        """
        比较多个公司的配股事件
        
        Args:
            stock_codes: 股票代码列表
            timeframe_days: 时间范围（天数）
            
        Returns:
            比较分析报告
        """
        try:
            logger.info(f"开始比较配股事件: {stock_codes}")
            
            # 获取各公司配股数据
            companies_data = []
            for stock_code in stock_codes:
                placement_data = await self._get_placement_data(stock_code, timeframe_days=timeframe_days)
                if placement_data:
                    financial_metrics = await self._calculate_placement_metrics(placement_data)
                    strategy_analysis = await self._analyze_placement_strategy_details(placement_data)
                    companies_data.append({
                        "stock_code": stock_code,
                        "data": placement_data,
                        "metrics": financial_metrics,
                        "strategy": strategy_analysis
                    })
            
            if len(companies_data) < 2:
                return {"error": "需要至少2家公司的配股数据进行比较"}
            
            # 生成比较分析
            comparison_analysis = await self._generate_comparison_analysis(companies_data)
            
            return {
                "comparison_summary": {
                    "companies_count": len(companies_data),
                    "analysis_time": datetime.now().isoformat(),
                    "timeframe_days": timeframe_days
                },
                "companies_data": companies_data,
                "comparison_analysis": comparison_analysis
            }
            
        except Exception as e:
            logger.error(f"配股比较分析失败: {e}")
            return {"error": f"比较分析过程中发生错误: {str(e)}"}
    
    async def analyze_placement_strategy(self, 
                                       stock_code: str,
                                       placement_method: str = None,
                                       target_amount: float = None) -> Dict[str, Any]:
        """
        分析配股策略的有效性和市场影响
        
        Args:
            stock_code: 股票代码
            placement_method: 配股方式
            target_amount: 目标募资金额
            
        Returns:
            策略分析报告
        """
        try:
            logger.info(f"分析配股策略: {stock_code}")
            
            # 获取配股数据
            placement_data = await self._get_placement_data(stock_code)
            if not placement_data:
                return {"error": f"未找到股票代码 {stock_code} 的配股数据"}
            
            # 策略分析
            strategy_effectiveness = await self._evaluate_strategy_effectiveness(placement_data)
            market_impact = await self._assess_market_impact(placement_data, target_amount)
            timing_analysis = await self._analyze_market_timing(placement_data)
            
            return {
                "strategy_summary": {
                    "stock_code": stock_code,
                    "placement_method": placement_data.get("placement_method"),
                    "authorization_method": placement_data.get("authorization_method"),
                    "analysis_time": datetime.now().isoformat()
                },
                "strategy_effectiveness": strategy_effectiveness,
                "market_impact": market_impact,
                "timing_analysis": timing_analysis,
                "recommendations": await self._generate_strategy_recommendations(
                    placement_data, strategy_effectiveness, market_impact
                )
            }
            
        except Exception as e:
            logger.error(f"配股策略分析失败: {e}")
            return {"error": f"策略分析过程中发生错误: {str(e)}"}
    
    async def _get_placement_data(self, stock_code: str, 
                                completion_date: str = None,
                                timeframe_days: int = 365) -> Optional[Dict[str, Any]]:
        """获取配股基础数据"""
        try:
            if completion_date:
                # 查询特定日期的配股数据
                query = f"""
                SELECT *
                FROM hkex_analysis.placement 
                WHERE stock_code = '{stock_code}' 
                AND completion_date = '{completion_date}'
                ORDER BY announcement_date DESC
                LIMIT 1
                FORMAT JSON
                """
            else:
                # 查询最近的配股数据
                query = f"""
                SELECT *
                FROM hkex_analysis.placement 
                WHERE stock_code = '{stock_code}' 
                AND announcement_date >= today() - {timeframe_days}
                ORDER BY announcement_date DESC
                LIMIT 1
                FORMAT JSON
                """
            
            result = await self.db_tool.execute_query(query)
            return result.data[0] if result.success and result.data else None
            
        except Exception as e:
            logger.error(f"获取配股数据失败: {e}")
            return None
    
    async def _calculate_placement_metrics(self, placement_data: Dict[str, Any]) -> Dict[str, Any]:
        """计算配股关键财务指标"""
        try:
            metrics = self.calc_tool.calculate_placement(
                stock_code=placement_data.get("stock_code"),
                current_price=placement_data.get("current_price"),
                placement_price=placement_data.get("placement_price"),
                new_shares_ratio=placement_data.get("new_shares_ratio", 0.0)
            )
            
            return {
                "price_discount": metrics.discount_rate,
                "dilution_effect": metrics.dilution_effect,
                "market_impact_estimate": metrics.market_impact_estimate,
                "placement_attractiveness": metrics.placement_attractiveness,
                "theoretical_impact": {
                    "price_adjustment": f"{metrics.discount_rate:.2f}%",
                    "shareholder_dilution": f"{metrics.dilution_effect:.2f}%"
                }
            }
            
        except Exception as e:
            logger.error(f"配股财务指标计算失败: {e}")
            return {}
    
    async def _get_market_context(self, stock_code: str, company_name: str = None) -> Dict[str, Any]:
        """获取市场背景信息"""
        try:
            # 搜索相关PDF文档
            search_query = f"{stock_code} 配股"
            if company_name:
                search_query += f" {company_name}"
            
            documents = await self.search_tool.semantic_search(
                query=search_query,
                top_k=3,
                score_threshold=0.2
            )
            
            # 提取关键信息
            context_info = {
                "related_documents": len(documents),
                "key_announcements": [],
                "market_sentiment": "neutral"
            }
            
            for doc in documents:
                context_info["key_announcements"].append({
                    "content_preview": doc.content[:200],
                    "relevance_score": doc.score,
                    "document_type": doc.metadata.get("document_type")
                })
            
            return context_info
            
        except Exception as e:
            logger.error(f"获取市场背景失败: {e}")
            return {}
    
    async def _find_similar_cases(self, placement_data: Dict[str, Any]) -> List[Dict[str, Any]]:
        """查找类似配股案例"""
        try:
            similar_cases = await self.search_tool.find_similar_cases(
                target_case=placement_data,
                case_type="placement",
                top_k=5
            )
            
            return [
                {
                    "stock_code": case.stock_code,
                    "company_name": case.company_name,
                    "announcement_type": case.announcement_type,
                    "similarity_score": case.similarity_score,
                    "key_metrics": case.key_metrics,
                    "summary": case.summary
                }
                for case in similar_cases
            ]
            
        except Exception as e:
            logger.error(f"查找类似案例失败: {e}")
            return []
    
    async def _analyze_placement_strategy_details(self, placement_data: Dict[str, Any]) -> Dict[str, Any]:
        """分析配股策略细节"""
        try:
            placement_method = placement_data.get("placement_method", "")
            authorization_method = placement_data.get("authorization_method", "")
            placement_agent = placement_data.get("placement_agent", "")
            
            strategy_analysis = {
                "method_analysis": {
                    "placement_method": placement_method,
                    "method_efficiency": "高" if "机构配售" in placement_method else "中等",
                    "market_impact": "低" if "定向" in placement_method else "中等"
                },
                "authorization_analysis": {
                    "authorization_method": authorization_method,
                    "approval_speed": "快" if "一般授权" in authorization_method else "慢",
                    "flexibility": "高" if "一般授权" in authorization_method else "低"
                },
                "agent_analysis": {
                    "placement_agent": placement_agent,
                    "agent_reputation": "优秀" if any(bank in placement_agent for bank in ["高盛", "摩根", "中金"]) else "良好"
                }
            }
            
            return strategy_analysis
            
        except Exception as e:
            logger.error(f"策略分析失败: {e}")
            return {}
    
    async def _evaluate_strategy_effectiveness(self, placement_data: Dict[str, Any]) -> Dict[str, Any]:
        """评估策略有效性"""
        try:
            placement_method = placement_data.get("placement_method", "")
            price_discount = placement_data.get("placement_price_premium", 0)
            
            effectiveness_score = 0
            factors = []
            
            # 配股方式评分
            if "机构配售" in placement_method:
                effectiveness_score += 30
                factors.append("机构配售方式有利于稳定股价")
            
            # 价格折让评分
            if abs(price_discount) < 10:
                effectiveness_score += 25
                factors.append("价格折让合理，对市场冲击较小")
            
            # 授权方式评分
            if "一般授权" in placement_data.get("authorization_method", ""):
                effectiveness_score += 20
                factors.append("一般授权提供执行灵活性")
            
            # 代理机构评分
            if placement_data.get("placement_agent"):
                effectiveness_score += 15
                factors.append("有专业代理机构执行")
            
            effectiveness_level = "优秀" if effectiveness_score >= 80 else "良好" if effectiveness_score >= 60 else "一般"
            
            return {
                "effectiveness_score": effectiveness_score,
                "effectiveness_level": effectiveness_level,
                "key_factors": factors,
                "improvement_suggestions": self._generate_improvement_suggestions(effectiveness_score, placement_data)
            }
            
        except Exception as e:
            logger.error(f"策略有效性评估失败: {e}")
            return {}
    
    def _generate_improvement_suggestions(self, score: int, placement_data: Dict[str, Any]) -> List[str]:
        """生成改进建议"""
        suggestions = []
        
        if score < 60:
            suggestions.append("考虑调整配股价格以减少市场冲击")
            suggestions.append("选择更合适的市场时机执行配股")
        
        if "公开发售" in placement_data.get("placement_method", ""):
            suggestions.append("考虑采用机构配售方式以减少零售投资者冲击")
        
        if not placement_data.get("placement_agent"):
            suggestions.append("聘请专业投行作为配股代理以提高执行效率")
        
        return suggestions or ["当前策略执行良好，建议继续维持"]
    
    async def _assess_market_impact(self, placement_data: Dict[str, Any], target_amount: float = None) -> Dict[str, Any]:
        """评估市场影响"""
        try:
            new_shares_ratio = placement_data.get("new_shares_ratio", 0)
            current_price = placement_data.get("current_price", 0)
            
            # 估算影响程度
            if new_shares_ratio > 0.3:  # 新股占比超过30%
                impact_level = "高"
                price_impact_estimate = -10  # 预期价格下跌10%
            elif new_shares_ratio > 0.15:  # 新股占比15-30%
                impact_level = "中等"
                price_impact_estimate = -5   # 预期价格下跌5%
            else:
                impact_level = "低"
                price_impact_estimate = -2   # 预期价格下跌2%
            
            market_cap_impact = current_price * new_shares_ratio if current_price else 0
            
            return {
                "impact_level": impact_level,
                "price_impact_estimate": f"{price_impact_estimate}%",
                "market_cap_impact": market_cap_impact,
                "liquidity_impact": "增加" if new_shares_ratio > 0.2 else "轻微增加",
                "trading_volume_impact": "短期增加" if impact_level != "低" else "影响有限"
            }
            
        except Exception as e:
            logger.error(f"市场影响评估失败: {e}")
            return {}
    
    async def _analyze_market_timing(self, placement_data: Dict[str, Any]) -> Dict[str, Any]:
        """分析市场时机"""
        try:
            announcement_date = placement_data.get("announcement_date")
            completion_date = placement_data.get("completion_date")
            
            # 这里可以加入更复杂的市场时机分析逻辑
            timing_analysis = {
                "announcement_timing": "合适" if announcement_date else "未知",
                "execution_timing": "合适" if completion_date else "未知",
                "market_conditions": "需要结合市场环境分析",
                "seasonal_factors": "需要考虑季节性因素"
            }
            
            return timing_analysis
            
        except Exception as e:
            logger.error(f"市场时机分析失败: {e}")
            return {}
    
    async def _generate_analysis_report(self, 
                                      placement_data: Dict[str, Any],
                                      financial_metrics: Dict[str, Any],
                                      market_context: Dict[str, Any],
                                      similar_cases: List[Dict[str, Any]],
                                      strategy_analysis: Dict[str, Any]) -> str:
        """生成AI分析报告"""
        try:
            context = f"""
配股事件基础信息：
- 股票代码：{placement_data.get('stock_code')}
- 公司名称：{placement_data.get('company_name')}
- 配股价格：{placement_data.get('placement_price')} 港币
- 现价：{placement_data.get('current_price')} 港币
- 新股比例：{placement_data.get('new_shares_ratio')}
- 配股代理：{placement_data.get('placement_agent')}
- 配股方式：{placement_data.get('placement_method')}

财务分析指标：
- 价格折让：{financial_metrics.get('price_discount', 'N/A')}%
- 稀释效应：{financial_metrics.get('dilution_effect', 'N/A')}%
- 配股吸引力：{financial_metrics.get('placement_attractiveness', 'N/A')}

策略分析：
- 配股方式效率：{strategy_analysis.get('method_analysis', {}).get('method_efficiency', 'N/A')}
- 授权方式：{strategy_analysis.get('authorization_analysis', {}).get('authorization_method', 'N/A')}

市场背景：
- 相关文档数量：{market_context.get('related_documents', 0)}

类似案例数量：{len(similar_cases)}
"""

            analysis_prompt = f"""
请基于以上配股事件信息，提供专业的分析报告。

分析要求：
1. 价格分析：评估配股价格的合理性和市场吸引力
2. 策略评估：分析配股执行策略的有效性
3. 投资者影响：分析对现有股东和新投资者的影响
4. 市场比较：结合类似案例进行对比分析
5. 风险评估：识别主要风险因素
6. 投资建议：针对不同类型投资者的建议

请用专业但易懂的语言撰写分析报告。
"""

            analysis = await self._call_llm(analysis_prompt, context)
            return analysis
            
        except Exception as e:
            logger.error(f"生成分析报告失败: {e}")
            return "分析报告生成失败"
    
    async def _generate_investment_advice(self,
                                        placement_data: Dict[str, Any],
                                        financial_metrics: Dict[str, Any],
                                        strategy_analysis: Dict[str, Any]) -> Dict[str, Any]:
        """生成投资建议"""
        try:
            price_discount = financial_metrics.get("price_discount", 0)
            dilution_effect = financial_metrics.get("dilution_effect", 0)
            placement_method = placement_data.get("placement_method", "")
            
            # 投资建议逻辑
            if "机构配售" in placement_method and price_discount > 10:
                recommendation = "积极关注"
                reasoning = "机构配售方式且价格有较好折让，适合机构投资者参与"
            elif price_discount > 15:
                recommendation = "值得考虑"
                reasoning = "配股价格折让较大，但需要评估稀释影响"
            elif price_discount > 5:
                recommendation = "谨慎评估"
                reasoning = "配股价格有一定折让，需要综合考虑公司基本面"
            else:
                recommendation = "密切观察"
                reasoning = "配股价格折让有限，重点关注配股后的业务发展"
            
            return {
                "overall_recommendation": recommendation,
                "reasoning": reasoning,
                "risk_level": "中等" if 5 < dilution_effect < 20 else "高",
                "target_investors": {
                    "institutional_investors": "适合参与" if "机构配售" in placement_method else "需要评估",
                    "retail_investors": "谨慎参与" if dilution_effect > 15 else "可以考虑",
                    "value_investors": "重点关注配股资金用途和长期价值"
                },
                "key_considerations": [
                    "关注配股资金的具体用途",
                    "评估公司业务发展前景",
                    "考虑配股对股权结构的影响",
                    "关注市场整体环境和时机"
                ]
            }
            
        except Exception as e:
            logger.error(f"生成投资建议失败: {e}")
            return {"error": "投资建议生成失败"}
    
    async def _generate_comparison_analysis(self, companies_data: List[Dict[str, Any]]) -> str:
        """生成比较分析"""
        try:
            comparison_context = "配股事件比较分析：\n\n"
            
            for i, company in enumerate(companies_data, 1):
                data = company["data"]
                metrics = company["metrics"]
                strategy = company["strategy"]
                
                comparison_context += f"""
公司 {i} - {data.get('stock_code')}:
- 公司名称：{data.get('company_name')}
- 配股价格：{data.get('placement_price')} 港币
- 现价：{data.get('current_price')} 港币
- 价格折让：{metrics.get('price_discount', 'N/A')}%
- 新股比例：{data.get('new_shares_ratio')}
- 稀释效应：{metrics.get('dilution_effect', 'N/A')}%
- 配股方式：{data.get('placement_method')}
- 配股代理：{data.get('placement_agent')}

"""

            comparison_prompt = """
请基于以上多个公司的配股数据进行比较分析：

1. 配股条件对比（价格、比例、折让率等）
2. 执行策略对比（配股方式、代理机构等）
3. 财务影响对比（稀释程度、市场影响等）
4. 投资吸引力排序
5. 策略优劣对比

请提供详细的比较分析报告。
"""

            return await self._call_llm(comparison_prompt, comparison_context)
            
        except Exception as e:
            logger.error(f"比较分析失败: {e}")
            return "比较分析生成失败"
    
    async def _generate_strategy_recommendations(self,
                                               placement_data: Dict[str, Any],
                                               effectiveness: Dict[str, Any],
                                               market_impact: Dict[str, Any]) -> Dict[str, Any]:
        """生成策略建议"""
        try:
            recommendations = {
                "execution_timing": [],
                "pricing_strategy": [],
                "method_optimization": [],
                "risk_mitigation": []
            }
            
            # 执行时机建议
            if market_impact.get("impact_level") == "高":
                recommendations["execution_timing"].append("建议选择市场情绪较好的时机执行")
                recommendations["execution_timing"].append("避免在财报发布前后执行配股")
            
            # 定价策略建议
            price_discount = placement_data.get("placement_price_premium", 0)
            if abs(price_discount) > 15:
                recommendations["pricing_strategy"].append("考虑适当调整配股价格以降低市场冲击")
            
            # 方式优化建议
            if "公开发售" in placement_data.get("placement_method", ""):
                recommendations["method_optimization"].append("建议采用机构配售以减少散户冲击")
            
            # 风险缓解建议
            recommendations["risk_mitigation"].append("加强与投资者的沟通和解释")
            recommendations["risk_mitigation"].append("明确配股资金的使用计划和预期收益")
            
            return recommendations
            
        except Exception as e:
            logger.error(f"生成策略建议失败: {e}")
            return {}
    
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
