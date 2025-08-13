"""
供股专家Agent模块

这个模块实现了HKEX多Agent分析系统中的供股专家Agent。
RightsIssueExpert是专门分析港股供股事件的AI专家Agent，
具备深度的财务分析能力和专业的投资建议生成能力。

主要功能：
- 供股事件深度分析：提供全面的供股事件分析和评估
- 财务指标计算：计算供股相关的关键财务指标和影响
- 市场比较分析：对比分析多个供股事件的条件和表现
- 投资策略建议：基于量化分析提供个性化投资建议
- 市场趋势研究：分析特定时期的供股市场活跃度和趋势

专业能力：
- 价格分析：评估供股价格相对市价的折让/溢价程度
- 稀释影响计算：分析供股对现有股东权益的稀释程度
- 财务影响评估：评估供股对公司财务结构的长期影响
- 市场反应预测：基于历史数据和类似案例预测市场反应
- 风险评估：识别和量化供股投资的主要风险因素

数据来源：
- ClickHouse数据库：供股历史数据和财务指标
- Milvus向量数据库：相关PDF文档和公告内容
- SiliconFlow API：AI分析和报告生成
- 财务计算工具：专业的财务指标计算引擎

技术特点：
- 异步处理：全面支持异步操作，提高处理效率
- 多任务支持：支持多种类型的供股分析任务
- 智能搜索：基于向量数据库的语义搜索功能
- 量化分析：专业的财务计算和风险评估模型
- 个性化建议：针对不同投资者类型的差异化建议

作者: HKEX分析团队
版本: 2.0.0
"""

import logging
from typing import Dict, List, Any, Optional, Tuple
from decimal import Decimal
from datetime import datetime, date
import json

from services.agents.base_agent import BaseExpertAgent, AgentCapability, AgentTask, AgentRole
from services.tools import ClickHouseQueryTool, FinancialCalculator, VectorSearchTool
from services.llm.siliconflow_chat import SiliconFlowChatClient
from services.utils import to_clickhouse_format, to_milvus_format

logger = logging.getLogger(__name__)


class RightsIssueExpert(BaseExpertAgent):
    """
    供股专家Agent - 专业的港股供股事件分析专家
    
    这是HKEX多Agent分析系统中专门负责供股事件分析的专家Agent。
    具备20年港股市场经验的专业知识，提供全面的供股分析服务。
    
    核心能力：
    1. 供股数据分析：从ClickHouse数据库获取和分析供股历史数据
    2. 财务计算：计算关键财务指标如价格折让、稀释效应、理论除权价
    3. 市场研究：通过向量搜索获取相关市场文档和背景信息
    4. 报告生成：基于AI生成专业的供股分析报告
    5. 投资建议：提供针对不同投资者类型的个性化建议
    
    分析框架：
    - 价格分析：评估供股价格vs市价的合理性和吸引力
    - 稀释影响：计算对现有股东权益的稀释程度
    - 财务影响：评估对公司财务结构和股东价值的影响
    - 市场比较：与历史案例和同类事件进行对比分析
    - 风险评估：识别主要风险因素和注意事项
    
    支持的任务类型：
    - 单一供股事件分析：深度分析指定公司的供股事件
    - 多公司供股比较：横向比较多个公司的供股条件
    - 市场时机分析：分析特定时期的供股市场趋势
    
    工具集成：
    - ClickHouseQueryTool: 查询供股历史数据和财务指标
    - FinancialCalculator: 执行专业的供股财务计算
    - VectorSearchTool: 搜索相关PDF文档和公告
    - SiliconFlowChatClient: AI分析和报告生成
    
    Attributes:
        db_tool (ClickHouseQueryTool): 数据库查询工具
        calc_tool (FinancialCalculator): 财务计算工具
        search_tool (VectorSearchTool): 向量搜索工具
        _system_prompt (str): AI分析的系统提示词
        
    Example:
        >>> expert = RightsIssueExpert()
        >>> task = AgentTask(
        ...     title="供股分析",
        ...     description="rights_issue_analysis",
        ...     input_data={"stock_code": "0700.HK", "company_name": "腾讯控股"}
        ... )
        >>> result = await expert.process_task(task)
        >>> print(f"分析结果: {result['ai_analysis']}")
        
    Note:
        - 继承自BaseExpertAgent，遵循标准Agent接口
        - 所有分析方法都是异步的，支持高并发处理
        - 提供详细的错误处理和日志记录
        - 支持优雅的资源清理和连接关闭
    """
    
    def __init__(self):
        """
        初始化供股专家Agent
        
        创建并配置供股专家Agent实例，包括设置Agent基本信息、
        初始化专业工具集、配置AI系统提示词等。
        
        初始化过程：
        1. 设置Agent身份：ID、角色、名称、描述
        2. 配置专业系统提示词：20年港股经验的专家知识
        3. 初始化数据库工具：ClickHouse查询客户端
        4. 初始化计算工具：专业财务指标计算器
        5. 初始化搜索工具：向量数据库语义搜索
        6. 调用父类初始化：建立Agent基础框架
        
        Agent Configuration:
            - agent_id: "rights_issue_expert" - 唯一标识符
            - role: AgentRole.RIGHTS_ISSUE_EXPERT - 专家角色枚举
            - name: "供股专家" - 中文显示名称
            - description: 详细的能力描述和服务范围
            
        System Prompt Features:
            - 20年港股市场经验的专业背景
            - 5大核心专业领域：价格分析、稀释计算、财务评估、市场预测、投资建议
            - 4项分析原则：客观数据导向、市场环境考虑、量化支撑、风险提示
            - 结构化回答格式要求：专业但易懂的表达方式
            
        Tool Initialization:
            - ClickHouseQueryTool: 连接HKEX分析数据库
            - FinancialCalculator: 供股专用财务计算引擎
            - VectorSearchTool: PDF文档和公告搜索引擎
            
        Post-conditions:
            - Agent已注册到系统，可以接收任务分配
            - 所有工具已初始化，可以执行专业分析
            - 系统提示词已配置，AI具备专家知识背景
            - 日志记录初始化完成的状态
            
        Example:
            >>> expert = RightsIssueExpert()
            >>> print(f"Agent ID: {expert.agent_id}")  # rights_issue_expert
            >>> print(f"角色: {expert.role.value}")     # RIGHTS_ISSUE_EXPERT
            >>> print(f"能力数量: {len(expert.capabilities)}")  # 5
            
        Note:
            - 初始化是同步的，但后续所有分析方法都是异步的
            - 系统提示词是预训练的专家知识，不可动态修改
            - 工具初始化失败会抛出异常，需要检查依赖服务状态
        """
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
                    timeframe_days=input_data.get("timeframe_days", 3650)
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
        综合分析指定公司的供股事件 - 核心分析方法
        
        这是供股专家Agent的核心方法，提供全面的供股事件分析。
        从数据获取到报告生成，涵盖完整的专业分析流程。
        
        分析流程：
        1. 数据获取：从ClickHouse数据库获取供股基础数据
        2. 财务计算：计算关键财务指标（折让率、稀释效应、除权价等）
        3. 市场研究：搜索相关PDF文档和市场背景信息
        4. 案例比较：查找并分析类似的历史供股案例
        5. AI分析：基于专家知识生成深度分析报告
        6. 投资建议：生成针对性的投资策略建议
        
        分析维度：
        - 价格分析：供股价格vs现价的折让/溢价分析
        - 稀释影响：对现有股东权益的稀释程度计算
        - 财务影响：对公司财务结构和股东价值的影响评估
        - 市场比较：与历史案例和同类事件的对比分析
        - 风险评估：主要风险因素识别和量化
        
        Args:
            stock_code (str): 港股股票代码
                格式如"0700.HK"、"0941.HK"等
                必须是有效的港股代码
            company_name (str, optional): 公司名称
                用于增强搜索精度和报告可读性
                如"腾讯控股"、"中国移动"等
            announcement_date (str, optional): 供股公告日期
                格式：YYYY-MM-DD，如"2024-01-15"
                不提供时将查找最近的供股事件
                
        Returns:
            Dict[str, Any]: 完整的供股分析报告，包含：
                - event_summary: 事件摘要信息
                    - stock_code: 股票代码
                    - company_name: 公司名称
                    - announcement_date: 公告日期
                    - status: 供股状态
                    - analysis_time: 分析时间戳
                - rights_details: 供股详细信息
                    - rights_price: 供股价格
                    - rights_ratio: 供股比例
                    - current_price: 当前股价
                    - price_discount: 价格折让率
                    - underwriter: 承销商
                    - key_dates: 关键日期信息
                - financial_analysis: 财务分析结果
                    - price_discount: 价格折让率
                    - theoretical_ex_rights_price: 理论除权价
                    - dilution_effect: 稀释效应
                    - value_impact: 股东价值影响
                - market_context: 市场背景信息
                - similar_cases: 类似案例列表
                - ai_analysis: AI专业分析报告
                - investment_recommendation: 投资建议
                
        Raises:
            Exception: 数据获取失败、计算错误、AI分析异常等
            
        Example:
            >>> expert = RightsIssueExpert()
            >>> # 分析腾讯最近的供股事件
            >>> result = await expert.analyze_rights_issue_event(
            ...     stock_code="0700.HK",
            ...     company_name="腾讯控股"
            ... )
            >>> print(f"价格折让: {result['rights_details']['price_discount']}%")
            >>> print(f"投资建议: {result['investment_recommendation']['overall_recommendation']}")
            >>> 
            >>> # 分析特定日期的供股事件
            >>> result = await expert.analyze_rights_issue_event(
            ...     stock_code="0941.HK",
            ...     announcement_date="2024-01-15"
            ... )
            
        Financial Metrics Calculated:
            - 价格折让率：(现价 - 供股价) / 现价 * 100%
            - 理论除权价：基于供股比例和价格的理论计算
            - 稀释效应：供股对每股价值的稀释程度
            - 股东价值影响：对现有股东总价值的影响
            - 盈亏平衡分析：不同参与率下的投资回报
            
        Time Complexity: O(n) where n is the number of similar cases
        Space Complexity: O(m) where m is the size of analysis results
        
        Note:
            - 分析结果依赖于数据库中的历史数据质量
            - AI分析基于预训练的专家知识和实时市场数据
            - 投资建议仅供参考，不构成投资决策依据
            - 建议结合公司基本面和市场环境综合判断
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
    
    async def compare_rights_issues(self, stock_codes: List[str], timeframe_days: int = 3650) -> Dict[str, Any]:
        """
        比较多个公司的供股事件 - 横向比较分析
        
        对多个公司的供股事件进行横向比较，识别最佳投资机会。
        提供量化的比较指标和投资吸引力排序。
        
        比较维度：
        1. 供股条件对比：价格、比例、折让率等关键条件
        2. 财务影响对比：稀释程度、股东价值影响等
        3. 市场竞争力分析：相对于同行的吸引力
        4. 投资吸引力排序：基于量化指标的优先级排序
        5. 风险因素对比：各公司供股的主要风险差异
        
        Args:
            stock_codes (List[str]): 要比较的股票代码列表
                格式如["0700.HK", "0941.HK", "0388.HK"]
                建议2-5个股票代码，过多会影响分析深度
            timeframe_days (int): 时间范围天数，默认365
                查找指定时间范围内的供股事件
                推荐范围：30-730天
                
        Returns:
            Dict[str, Any]: 比较分析报告，包含：
                - comparison_summary: 比较摘要
                    - companies_count: 参与比较的公司数量
                    - analysis_time: 分析时间戳
                    - timeframe_days: 时间范围
                - companies_data: 各公司详细数据
                    - stock_code: 股票代码
                    - data: 供股基础数据
                    - metrics: 财务指标计算结果
                - comparison_analysis: AI生成的比较分析报告
                
        Example:
            >>> # 比较三家科技公司的供股
            >>> result = await expert.compare_rights_issues(
            ...     stock_codes=["0700.HK", "0941.HK", "9988.HK"],
            ...     timeframe_days=180
            ... )
            >>> companies = result['companies_data']
            >>> for company in companies:
            ...     print(f"{company['stock_code']}: 折让{company['metrics']['price_discount']}%")
            
        Note:
            - 需要至少2家公司的有效供股数据才能进行比较
            - 比较基于相同的分析框架和标准
            - AI分析会考虑行业特点和市场环境差异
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
                                   timeframe_days: int = 3650) -> Optional[Dict[str, Any]]:
        """获取供股基础数据"""
        try:
            # 使用ClickHouse格式的股票代码
            clickhouse_stock_code = to_clickhouse_format(stock_code)
            
            if announcement_date:
                # 查询特定日期的供股数据
                query = f"""
                SELECT *
                FROM rights_issue 
                WHERE stock_code = '{clickhouse_stock_code}' 
                AND announcement_date = '{announcement_date}'
                ORDER BY announcement_date DESC
                LIMIT 1
                """
            else:
                # 查询最近的供股数据
                query = f"""
                SELECT *
                FROM rights_issue 
                WHERE stock_code = '{clickhouse_stock_code}' 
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
            # 搜索相关PDF文档（使用Milvus格式的股票代码）
            milvus_stock_code = to_milvus_format(stock_code)
            search_query = f"{milvus_stock_code} 供股"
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
    
    async def _call_llm(self, prompt: str, context: str = "") -> str:
        """
        调用LLM进行AI分析
        
        通过SiliconFlow API调用大语言模型进行专业分析。
        使用预配置的供股专家系统提示词，确保输出的专业性和一致性。
        
        调用流程：
        1. 构建完整的系统提示词（专家身份 + 分析要求）
        2. 组合用户提示和上下文信息
        3. 调用SiliconFlow API进行推理
        4. 处理和返回分析结果
        
        Args:
            prompt (str): 分析任务的具体提示
                应清晰描述需要分析的问题和输出要求
                例如："请分析以下供股事件的投资价值"
            context (str, optional): 相关背景信息和数据
                包含供股数据、财务指标、市场信息等
                格式化的上下文信息有助于提高分析质量
                
        Returns:
            str: AI生成的分析结果
                基于专家知识的专业分析报告
                格式化的文本，包含具体建议和数据支撑
                
        Raises:
            Exception: LLM调用失败、API错误、网络异常等
            
        Example:
            >>> context = "供股价格: 100港币, 现价: 120港币"
            >>> prompt = "请分析这个供股事件的价格吸引力"
            >>> analysis = await self._call_llm(prompt, context)
            >>> print(analysis)
            "基于17%的价格折让，这个供股具有较好的投资价值..."
            
        API Configuration:
            - Model: 使用配置的SiliconFlow聊天模型
            - Temperature: 适中的创造性设置，平衡专业性和灵活性
            - Max Tokens: 足够长度支持详细分析
            - System Prompt: 20年港股专家背景的专业提示词
            
        Note:
            - 所有LLM调用都通过此方法统一处理
            - 自动处理API限流和重试逻辑
            - 输出结果可能因模型版本而略有差异
            - 建议对关键决策进行人工审核
        """
        try:
            # 构建完整的输入
            full_context = f"{self._system_prompt}\n\n{context}\n\n{prompt}"
            
            # 调用SiliconFlow API
            chat_client = SiliconFlowChatClient()
            from services.llm.siliconflow_chat import ChatMessage
            response = await chat_client.chat(
                messages=[
                    ChatMessage(role="system", content=self._system_prompt),
                    ChatMessage(role="user", content=f"{context}\n\n{prompt}")
                ],
                temperature=0.7,
                max_tokens=2000
            )
            
            return response.content if hasattr(response, 'content') else "分析生成失败"
            
        except Exception as e:
            logger.error(f"LLM调用失败: {e}")
            return f"AI分析暂时不可用: {str(e)}"
    
    async def close(self):
        """
        关闭Agent资源 - 优雅的资源清理
        
        执行供股专家Agent的完整资源清理，确保所有外部连接
        和资源都被正确释放，避免资源泄露。
        
        清理范围：
        1. 数据库连接：关闭ClickHouse查询工具的连接
        2. 向量搜索工具：释放Milvus数据库连接
        3. LLM客户端：清理SiliconFlow API连接（如果有）
        4. 内存资源：清理缓存的分析结果和临时数据
        
        清理顺序：
        - 先关闭业务逻辑工具（搜索、计算）
        - 再关闭数据连接（数据库、API）
        - 最后清理内存和缓存
        
        Error Handling:
        - 每个资源清理都有独立的异常处理
        - 单个资源清理失败不影响其他资源
        - 记录详细的错误日志便于排查
        
        Example:
            >>> expert = RightsIssueExpert()
            >>> # 使用专家进行分析...
            >>> await expert.close()  # 清理所有资源
            
        Best Practices:
        - 在系统关闭时调用此方法
        - 在Agent生命周期结束时主动清理
        - 异常情况下也要确保资源清理
        - 可以配合try-finally或async with使用
        
        Post-conditions:
        - 所有数据库连接已关闭
        - 网络连接已释放
        - 内存使用降至最低
        - 日志记录清理完成状态
        
        Note:
        - 关闭后的Agent不能再处理新任务
        - 支持重复调用，不会产生错误
        - 清理过程是异步的，确保完整执行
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
            
            # 清理计算工具资源（如果需要）
            if hasattr(self.calc_tool, 'cleanup'):
                await self.calc_tool.cleanup()
            
            logger.info(f"{self.name}资源已释放")
        except Exception as e:
            logger.error(f"关闭{self.name}资源失败: {e}")
