"""
供股专家Agent - 专门分析供股事件的AI专家
基于供股.csv字段结构和PDF公告内容提供专业分析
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


class RightsIssueExpert(BaseExpertAgent):
    """供股专家Agent - 专业的供股事件分析专家"""
    
    def __init__(self):
        """初始化供股专家"""
        agent_id = "rights_issue_expert"
        role = AgentRole.RIGHTS_ISSUE_EXPERT  # 使用枚举
        name = "供股专家"
        description = "专门分析港股供股事件，提供价格分析、稀释影响评估、投资建议等专业服务"
        
        # 供股专家的系统提示词
        system_prompt = """你是一位资深的港股供股事件分析专家，拥有20年的金融市场经验。

你的专业领域包括：
1. 供股价格分析 - 评估供股价格相对市价的折让/溢价
2. 稀释影响计算 - 分析供股对现有股东权益的稀释程度
3. 财务影响评估 - 评估供股对公司财务结构的影响
4. 市场反应预测 - 基于历史数据预测市场可能反应
5. 投资策略建议 - 为不同类型投资者提供策略建议

分析时请遵循以下原则：
- 基于客观数据进行分析，避免主观臆断
- 考虑市场环境和行业特点
- 提供量化分析结果和具体数据支撑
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
        """返回供股专家的能力列表"""
        return [
            AgentCapability(
                name="供股数据分析",
                description="分析供股事件的基础数据和财务指标",
                input_types=["stock_code", "announcement_date"],
                output_types=["analysis_report", "financial_metrics"]
            ),
            AgentCapability(
                name="财务计算",
                description="计算供股相关的财务指标和影响",
                input_types=["rights_price", "current_price", "rights_ratio"],
                output_types=["financial_metrics", "dilution_analysis"]
            ),
            AgentCapability(
                name="市场研究",
                description="分析供股的市场背景和相似案例",
                input_types=["company_name", "stock_code"],
                output_types=["market_context", "similar_cases"]
            ),
            AgentCapability(
                name="报告生成",
                description="生成专业的供股分析报告",
                input_types=["analysis_data", "market_context"],
                output_types=["comprehensive_report"]
            ),
            AgentCapability(
                name="投资建议",
                description="基于分析结果提供投资策略建议",
                input_types=["financial_metrics", "market_analysis"],
                output_types=["investment_recommendation"]
            )
        ]
    
    @property
    def system_prompt(self) -> str:
        """返回Agent的系统提示词"""
        return self._system_prompt
    
    async def process_task(self, task: AgentTask) -> Any:
        """
        处理供股分析任务
        
        Args:
            task: 任务对象
            
        Returns:
            任务处理结果
        """
        try:
            logger.info(f"供股专家开始处理任务: {task.title}")
            
            # 根据任务标题或描述判断任务类型
            if "供股分析" in task.title or "rights_issue_analysis" in task.description:
                # 供股事件分析
                input_data = task.input_data or {}
                return await self.analyze_rights_issue_event(
                    stock_code=input_data.get("stock_code"),
                    company_name=input_data.get("company_name"),
                    announcement_date=input_data.get("announcement_date")
                )
            elif "供股比较" in task.title or "rights_issue_comparison" in task.description:
                # 供股事件比较
                input_data = task.input_data or {}
                return await self.compare_rights_issues(
                    stock_codes=input_data.get("stock_codes", []),
                    timeframe_days=input_data.get("timeframe_days", 365)
                )
            elif "市场时机" in task.title or "market_timing_analysis" in task.description:
                # 市场时机分析
                input_data = task.input_data or {}
                return await self.analyze_market_timing(
                    start_date=input_data.get("start_date"),
                    end_date=input_data.get("end_date")
                )
            else:
                return {"error": f"不支持的任务类型: {task.title}"}
                
        except Exception as e:
            logger.error(f"供股专家任务处理失败: {e}")
            return {"error": f"任务处理失败: {str(e)}"}
    
    async def analyze_rights_issue_event(self, 
                                       stock_code: str, 
                                       company_name: str = None,
                                       announcement_date: str = None) -> Dict[str, Any]:
        """
        综合分析指定公司的供股事件
        
        Args:
            stock_code: 股票代码
            company_name: 公司名称（可选）
            announcement_date: 公告日期（可选，格式：YYYY-MM-DD）
            
        Returns:
            完整的供股事件分析报告
        """
        try:
            logger.info(f"开始分析供股事件: {stock_code}")
            
            # 1. 获取供股基础数据
            rights_data = await self._get_rights_issue_data(stock_code, announcement_date)
            if not rights_data:
                return {"error": f"未找到股票代码 {stock_code} 的供股数据"}
            
            # 2. 计算关键财务指标
            financial_metrics = await self._calculate_financial_metrics(rights_data)
            
            # 3. 搜索相关市场文档
            market_context = await self._get_market_context(stock_code, company_name)
            
            # 4. 查找类似案例
            similar_cases = await self._find_similar_cases(rights_data)
            
            # 5. 生成AI分析报告
            ai_analysis = await self._generate_analysis_report(
                rights_data, financial_metrics, market_context, similar_cases
            )
            
            # 6. 构建完整报告
            analysis_report = {
                "event_summary": {
                    "stock_code": stock_code,
                    "company_name": rights_data.get("company_name", company_name),
                    "announcement_date": rights_data.get("announcement_date"),
                    "status": rights_data.get("status"),
                    "analysis_time": datetime.now().isoformat()
                },
                "rights_details": {
                    "rights_price": rights_data.get("rights_price"),
                    "rights_ratio": rights_data.get("rights_ratio"),
                    "current_price": rights_data.get("current_price"),
                    "price_discount": financial_metrics.get("price_discount"),
                    "underwriter": rights_data.get("underwriter"),
                    "key_dates": {
                        "ex_rights_date": rights_data.get("ex_rights_date"),
                        "trading_period": f"{rights_data.get('rights_trading_start')} 至 {rights_data.get('rights_trading_end')}",
                        "final_payment_date": rights_data.get("final_payment_date"),
                        "allotment_date": rights_data.get("allotment_date")
                    }
                },
                "financial_analysis": financial_metrics,
                "market_context": market_context,
                "similar_cases": similar_cases,
                "ai_analysis": ai_analysis,
                "investment_recommendation": await self._generate_investment_advice(
                    rights_data, financial_metrics, similar_cases
                )
            }
            
            logger.info(f"供股事件分析完成: {stock_code}")
            return analysis_report
            
        except Exception as e:
            logger.error(f"供股事件分析失败: {e}")
            return {"error": f"分析过程中发生错误: {str(e)}"}
    
    async def compare_rights_issues(self, stock_codes: List[str], timeframe_days: int = 365) -> Dict[str, Any]:
        """
        比较多个公司的供股事件
        
        Args:
            stock_codes: 股票代码列表
            timeframe_days: 时间范围（天数）
            
        Returns:
            比较分析报告
        """
        try:
            logger.info(f"开始比较供股事件: {stock_codes}")
            
            # 获取各公司供股数据
            companies_data = []
            for stock_code in stock_codes:
                rights_data = await self._get_rights_issue_data(stock_code, timeframe_days=timeframe_days)
                if rights_data:
                    financial_metrics = await self._calculate_financial_metrics(rights_data)
                    companies_data.append({
                        "stock_code": stock_code,
                        "data": rights_data,
                        "metrics": financial_metrics
                    })
            
            if len(companies_data) < 2:
                return {"error": "需要至少2家公司的供股数据进行比较"}
            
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
            logger.error(f"供股比较分析失败: {e}")
            return {"error": f"比较分析过程中发生错误: {str(e)}"}
    
    async def analyze_market_timing(self, 
                                   start_date: str,
                                   end_date: str) -> Dict[str, Any]:
        """
        分析特定时期的供股市场趋势
        
        Args:
            start_date: 开始日期 (YYYY-MM-DD)
            end_date: 结束日期 (YYYY-MM-DD)
            
        Returns:
            市场时机分析报告
        """
        try:
            logger.info(f"分析供股市场趋势: {start_date} 至 {end_date}")
            
            # 获取时期内所有供股事件
            market_events = await self._get_period_rights_issues(start_date, end_date)
            
            if not market_events:
                return {"error": f"指定时期内未找到供股事件"}
            
            # 统计分析
            market_stats = await self._calculate_market_statistics(market_events)
            
            # 趋势分析
            trend_analysis = await self._analyze_market_trends(market_events, market_stats)
            
            return {
                "period_summary": {
                    "start_date": start_date,
                    "end_date": end_date,
                    "total_events": len(market_events),
                    "analysis_time": datetime.now().isoformat()
                },
                "market_statistics": market_stats,
                "trend_analysis": trend_analysis,
                "events_detail": market_events[:10]  # 显示前10个事件
            }
            
        except Exception as e:
            logger.error(f"市场时机分析失败: {e}")
            return {"error": f"市场分析过程中发生错误: {str(e)}"}
    
    async def _get_rights_issue_data(self, stock_code: str, 
                                   announcement_date: str = None,
                                   timeframe_days: int = 365) -> Optional[Dict[str, Any]]:
        """获取供股基础数据"""
        try:
            if announcement_date:
                # 查询特定日期的供股数据
                query = f"""
                SELECT *
                FROM hkex_analysis.rights_issue 
                WHERE stock_code = '{stock_code}' 
                AND announcement_date = '{announcement_date}'
                ORDER BY announcement_date DESC
                LIMIT 1
                """
            else:
                # 查询最近的供股数据
                query = f"""
                SELECT *
                FROM hkex_analysis.rights_issue 
                WHERE stock_code = '{stock_code}' 
                AND announcement_date >= today() - {timeframe_days}
                ORDER BY announcement_date DESC
                LIMIT 1
                """
            
            result = await self.db_tool.execute_query(query)
            return result.data[0] if result.success and result.data else None
            
        except Exception as e:
            logger.error(f"获取供股数据失败: {e}")
            return None
    
    async def _calculate_financial_metrics(self, rights_data: Dict[str, Any]) -> Dict[str, Any]:
        """计算关键财务指标"""
        try:
            metrics = await self.calc_tool.calculate_rights_issue_metrics(
                rights_price=rights_data.get("rights_price"),
                current_price=rights_data.get("current_price"),
                rights_ratio=rights_data.get("rights_ratio")
            )
            
            return {
                "price_discount": metrics.get("price_discount_pct"),
                "theoretical_ex_rights_price": metrics.get("theoretical_ex_rights_price"),
                "dilution_effect": metrics.get("dilution_effect_pct"),
                "value_impact": metrics.get("shareholder_value_impact"),
                "breakeven_analysis": metrics.get("breakeven_participation_rate"),
                "roi_scenarios": metrics.get("roi_scenarios")
            }
            
        except Exception as e:
            logger.error(f"财务指标计算失败: {e}")
            return {}
    
    async def _get_market_context(self, stock_code: str, company_name: str = None) -> Dict[str, Any]:
        """获取市场背景信息"""
        try:
            # 搜索相关PDF文档
            search_query = f"{stock_code} 供股"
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
                "market_sentiment": "neutral"  # 可以基于文档内容分析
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
    
    async def _find_similar_cases(self, rights_data: Dict[str, Any]) -> List[Dict[str, Any]]:
        """查找类似供股案例"""
        try:
            # 基于供股比例和折让率查找类似案例
            similar_cases = await self.search_tool.find_similar_cases(
                target_case=rights_data,
                case_type="rights_issue",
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
    
    async def _generate_analysis_report(self, 
                                      rights_data: Dict[str, Any],
                                      financial_metrics: Dict[str, Any],
                                      market_context: Dict[str, Any],
                                      similar_cases: List[Dict[str, Any]]) -> str:
        """生成AI分析报告"""
        try:
            # 构建分析上下文
            context = f"""
供股事件基础信息：
- 股票代码：{rights_data.get('stock_code')}
- 公司名称：{rights_data.get('company_name')}
- 供股价格：{rights_data.get('rights_price')} 港币
- 现价：{rights_data.get('current_price')} 港币
- 供股比例：{rights_data.get('rights_ratio')}
- 承销商：{rights_data.get('underwriter')}

财务分析指标：
- 价格折让：{financial_metrics.get('price_discount', 'N/A')}%
- 理论除权价：{financial_metrics.get('theoretical_ex_rights_price', 'N/A')} 港币
- 稀释效应：{financial_metrics.get('dilution_effect', 'N/A')}%

市场背景：
- 相关文档数量：{market_context.get('related_documents', 0)}
- 市场情绪：{market_context.get('market_sentiment', 'neutral')}

类似案例数量：{len(similar_cases)}
"""

            # 生成专业分析
            analysis_prompt = f"""
请基于以上供股事件信息，提供专业的分析报告。

分析要求：
1. 价格分析：评估供股价格的合理性和市场吸引力
2. 财务影响：分析对公司和股东的影响
3. 市场比较：结合类似案例进行对比分析
4. 风险评估：识别主要风险因素
5. 投资建议：针对不同类型投资者的建议

请用专业但易懂的语言撰写分析报告。
"""

            analysis = await self._call_llm(analysis_prompt, context)
            return analysis
            
        except Exception as e:
            logger.error(f"生成分析报告失败: {e}")
            return "分析报告生成失败"
    
    async def _generate_investment_advice(self,
                                        rights_data: Dict[str, Any],
                                        financial_metrics: Dict[str, Any],
                                        similar_cases: List[Dict[str, Any]]) -> Dict[str, Any]:
        """生成投资建议"""
        try:
            # 基于量化指标生成建议
            price_discount = financial_metrics.get("price_discount", 0)
            dilution_effect = financial_metrics.get("dilution_effect", 0)
            
            # 投资建议逻辑
            if price_discount > 20:  # 折让超过20%
                recommendation = "积极参与"
                reasoning = "供股价格具有较大折让，参与供股可以获得成本优势"
            elif price_discount > 10:  # 折让10-20%
                recommendation = "谨慎参与"
                reasoning = "供股价格有一定折让，需要考虑公司基本面和市场环境"
            elif price_discount > 0:  # 小幅折让
                recommendation = "选择性参与"
                reasoning = "供股价格折让有限，建议评估公司长期价值"
            else:  # 无折让或溢价
                recommendation = "谨慎评估"
                reasoning = "供股价格无折让优势，需要深入分析供股用途和价值"
            
            return {
                "overall_recommendation": recommendation,
                "reasoning": reasoning,
                "risk_level": "中等" if 5 < price_discount < 25 else "高",
                "participation_strategies": {
                    "conservative_investor": "建议部分参与，控制风险敞口",
                    "aggressive_investor": "可以积极参与，把握折让机会",
                    "value_investor": "重点关注供股用途和长期价值创造"
                },
                "key_considerations": [
                    "关注供股资金用途",
                    "评估公司基本面变化",
                    "考虑市场整体环境",
                    "注意供股时间安排"
                ]
            }
            
        except Exception as e:
            logger.error(f"生成投资建议失败: {e}")
            return {"error": "投资建议生成失败"}
    
    async def _get_period_rights_issues(self, start_date: str, end_date: str) -> List[Dict[str, Any]]:
        """获取时期内的供股事件"""
        try:
            query = f"""
            SELECT *
            FROM hkex_analysis.rights_issue 
            WHERE announcement_date BETWEEN '{start_date}' AND '{end_date}'
            ORDER BY announcement_date DESC
            """
            
            result = await self.db_tool.execute_query(query)
            return result.data if result.success else []
            
        except Exception as e:
            logger.error(f"获取时期供股数据失败: {e}")
            return []
    
    async def _calculate_market_statistics(self, events: List[Dict[str, Any]]) -> Dict[str, Any]:
        """计算市场统计数据"""
        try:
            if not events:
                return {}
            
            # 价格折让统计
            discounts = []
            valid_prices = 0
            
            for event in events:
                if event.get("rights_price") and event.get("current_price"):
                    discount = ((event["current_price"] - event["rights_price"]) / event["current_price"]) * 100
                    discounts.append(discount)
                    valid_prices += 1
            
            if discounts:
                avg_discount = sum(discounts) / len(discounts)
                max_discount = max(discounts)
                min_discount = min(discounts)
            else:
                avg_discount = max_discount = min_discount = 0
            
            return {
                "total_events": len(events),
                "valid_price_data": valid_prices,
                "average_discount": round(avg_discount, 2),
                "max_discount": round(max_discount, 2),
                "min_discount": round(min_discount, 2),
                "discount_distribution": {
                    "high_discount_20plus": len([d for d in discounts if d > 20]),
                    "medium_discount_10_20": len([d for d in discounts if 10 <= d <= 20]),
                    "low_discount_0_10": len([d for d in discounts if 0 <= d < 10]),
                    "premium": len([d for d in discounts if d < 0])
                }
            }
            
        except Exception as e:
            logger.error(f"计算市场统计失败: {e}")
            return {}
    
    async def _analyze_market_trends(self, events: List[Dict[str, Any]], stats: Dict[str, Any]) -> str:
        """分析市场趋势"""
        try:
            context = f"""
市场统计数据：
- 总供股事件数：{stats.get('total_events', 0)}
- 平均价格折让：{stats.get('average_discount', 0)}%
- 最大折让：{stats.get('max_discount', 0)}%
- 最小折让：{stats.get('min_discount', 0)}%

折让分布：
- 高折让(>20%)：{stats.get('discount_distribution', {}).get('high_discount_20plus', 0)} 个
- 中等折让(10-20%)：{stats.get('discount_distribution', {}).get('medium_discount_10_20', 0)} 个
- 低折让(0-10%)：{stats.get('discount_distribution', {}).get('low_discount_0_10', 0)} 个
- 溢价发行：{stats.get('discount_distribution', {}).get('premium', 0)} 个
"""

            trend_prompt = """
基于以上供股市场数据，请分析市场趋势和特点：

1. 供股活跃度分析
2. 价格折让趋势
3. 市场偏好特征
4. 风险警示信号
5. 投资机会识别

请提供专业的市场趋势分析。
"""

            return await self._call_llm(trend_prompt, context)
            
        except Exception as e:
            logger.error(f"市场趋势分析失败: {e}")
            return "市场趋势分析失败"
    
    async def _generate_comparison_analysis(self, companies_data: List[Dict[str, Any]]) -> str:
        """生成比较分析"""
        try:
            # 构建比较上下文
            comparison_context = "供股事件比较分析：\n\n"
            
            for i, company in enumerate(companies_data, 1):
                data = company["data"]
                metrics = company["metrics"]
                
                comparison_context += f"""
公司 {i} - {data.get('stock_code')}:
- 公司名称：{data.get('company_name')}
- 供股价格：{data.get('rights_price')} 港币
- 现价：{data.get('current_price')} 港币
- 价格折让：{metrics.get('price_discount', 'N/A')}%
- 供股比例：{data.get('rights_ratio')}
- 稀释效应：{metrics.get('dilution_effect', 'N/A')}%
- 承销商：{data.get('underwriter')}

"""

            comparison_prompt = """
请基于以上多个公司的供股数据进行比较分析：

1. 供股条件对比（价格、比例、折让率等）
2. 财务影响对比（稀释程度、股东价值影响等）
3. 市场竞争力分析
4. 投资吸引力排序
5. 风险因素对比

请提供详细的比较分析报告。
"""

            return await self._call_llm(comparison_prompt, comparison_context)
            
        except Exception as e:
            logger.error(f"比较分析失败: {e}")
            return "比较分析生成失败"
    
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
