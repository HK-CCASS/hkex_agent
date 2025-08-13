"""
合股专家Agent - 专业的港股合股/拆股事件分析专家

这是HKEX多Agent分析系统中专门负责合股/拆股事件分析的专家Agent。
具备20年港股市场经验的专业知识，提供全面的合股分析服务。

主要功能：
- 合股比例分析：深度解析合股比例对股价和流动性的影响
- 价格调整计算：计算合股前后的理论价格调整和预期偏差
- 流动性影响评估：评估合股对交易量、买卖价差、市场深度的影响  
- 企业动机分析：分析公司实施合股的战略考量和市场信号
- 投资策略建议：为不同类型投资者提供合股前后的操作策略
- 历史案例比较：与历史合股案例进行对比分析

技术特性：
- 支持多种合股比例格式解析（如"10合1"、"每5股合为1股"等）
- 集成ClickHouse数据库进行历史数据查询
- 使用Milvus向量数据库进行相似案例匹配
- 基于SiliconFlow LLM提供专业分析报告
- 提供量化的财务计算和风险评估

数据来源：
- 合股.csv：港交所官方合股事件数据
- PDF公告：企业正式合股公告文档
- 历史交易数据：股价、成交量、流动性指标
- 向量知识库：历史案例和专业分析

作者：HKEX分析团队  
版本：2.0.0
更新：2024年优化了LLM集成和分析算法
"""

import logging
from typing import Dict, List, Any, Optional, Tuple
from decimal import Decimal
from datetime import datetime, date
import json
import re

from services.agents.base_agent import BaseExpertAgent, AgentCapability, AgentTask, AgentRole
from services.tools import ClickHouseQueryTool, FinancialCalculator, VectorSearchTool
from services.llm.siliconflow_chat import SiliconFlowChatClient
from services.utils import to_clickhouse_format, to_milvus_format

logger = logging.getLogger(__name__)


class ConsolidationExpert(BaseExpertAgent):
    """
    合股专家Agent - 专业的港股合股/拆股事件分析专家
    
    这是HKEX多Agent分析系统中专门负责合股/拆股事件分析的专家Agent。
    具备20年港股市场经验的专业知识，能够提供全面的合股分析服务，
    包括比例分析、价格影响评估、流动性分析、企业动机解读等。
    
    核心能力：
    - 合股比例解析：支持多种格式的合股比例字符串解析
    - 价格影响计算：基于合股比例计算理论价格调整
    - 流动性影响评估：分析对交易量、买卖价差、市场深度的影响
    - 企业动机分析：深度解析公司实施合股的战略考量
    - 投资策略建议：为不同投资者类型提供操作指引
    - 历史案例比较：基于向量搜索匹配相似历史案例
    
    技术架构：
    - 数据存储：ClickHouse时序数据库
    - 向量搜索：Milvus向量数据库  
    - LLM分析：SiliconFlow Chat服务
    - 财务计算：专业财务计算器工具
    
    Attributes:
        db_tool (ClickHouseQueryTool): 数据库查询工具
        calc_tool (FinancialCalculator): 财务计算工具
        search_tool (VectorSearchTool): 向量搜索工具
        _system_prompt (str): Agent系统提示词
        
    Example:
        >>> expert = ConsolidationExpert()
        >>> await expert.initialize()
        >>> result = await expert.analyze_consolidation_event("0700.HK")
        >>> print(result["analysis_summary"])
    """
    
    def __init__(self):
        """
        初始化合股专家Agent
        
        初始化合股专家Agent的所有组件，包括基础Agent配置、
        专业工具实例化和系统提示词设置。
        
        初始化流程：
        1. 设置Agent基础信息（ID、角色、名称、描述）
        2. 初始化数据库查询工具
        3. 初始化财务计算工具
        4. 初始化向量搜索工具
        5. 配置专业的合股分析系统提示词
        
        Raises:
            Exception: 当工具初始化失败时抛出异常
            
        Note:
            系统提示词包含20年港股市场经验的专业知识，
            涵盖合股比例分析、价格调整、流动性评估等核心能力
        """
        agent_id = "consolidation_expert"
        role = AgentRole.CONSOLIDATION_EXPERT
        name = "合股专家"
        description = "专门分析港股合股/拆股事件，提供比例分析、价格影响评估、交易策略建议等专业服务"
        
        # 合股专家的系统提示词
        system_prompt = """你是一位资深的港股合股/拆股事件分析专家，拥有20年的金融市场经验。

你的专业领域包括：
1. 合股比例分析 - 深度解析合股比例对股价和流动性的影响
2. 价格调整机制 - 分析合股前后的价格理论调整和实际市场表现
3. 流动性影响评估 - 评估合股对交易量、买卖价差、市场深度的影响
4. 投资者行为分析 - 分析散户和机构投资者的不同反应模式
5. 技术面影响 - 评估合股对图表形态、技术指标的影响
6. 企业动机分析 - 分析公司选择合股的战略考量和市场信号

分析时请遵循以下原则：
- 重点关注合股比例的合理性和市场适应性
- 深入分析价格调整的理论值与实际表现差异
- 评估合股对不同类型投资者的影响
- 关注合股时机选择和市场环境匹配度
- 提供量化的流动性影响预测
- 给出明确的投资策略建议和风险提示

特别注意事项：
- 合股通常是为了提升股价到合理交易区间
- 需要区分主动性合股和被动性合股
- 关注合股后是否有其他企业行动配套
- 评估合股对期权、权证等衍生品的影响

回答格式要求：
- 使用结构化的分析框架
- 包含具体的比例计算和价格预测
- 提供清晰的操作建议
- 标注重要的时间节点和风险"""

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
        返回合股专家的能力列表
        
        定义合股专家Agent的所有专业能力，每个能力包含：
        - 能力名称和详细描述
        - 输入数据类型要求
        - 输出结果类型说明
        
        Returns:
            List[AgentCapability]: 包含6个核心能力的列表：
                - 合股比例分析：分析合股比例的合理性和市场影响
                - 价格调整计算：计算理论价格调整和预期偏差
                - 流动性影响评估：评估对交易量和市场流动性的影响
                - 企业动机分析：分析实施合股的战略动机和市场信号
                - 投资策略建议：为不同投资者提供操作策略
                - 历史案例比较：与历史合股案例进行对比分析
                
        Example:
            >>> expert = ConsolidationExpert()
            >>> capabilities = expert.capabilities
            >>> print([cap.name for cap in capabilities])
            ['合股比例分析', '价格调整计算', '流动性影响评估', ...]
        """
        return [
            AgentCapability(
                name="合股比例分析",
                description="深度分析合股比例的合理性和市场影响",
                input_types=["stock_code", "consolidation_ratio"],
                output_types=["ratio_analysis", "price_impact_forecast"]
            ),
            AgentCapability(
                name="价格调整计算",
                description="计算合股前后的理论价格调整和预期偏差",
                input_types=["current_price", "consolidation_ratio"],
                output_types=["theoretical_price", "market_adjustment_prediction"]
            ),
            AgentCapability(
                name="流动性影响评估",
                description="评估合股对交易量和市场流动性的影响",
                input_types=["historical_volume", "consolidation_ratio"],
                output_types=["liquidity_impact", "trading_pattern_analysis"]
            ),
            AgentCapability(
                name="企业动机分析",
                description="分析公司实施合股的战略动机和市场信号",
                input_types=["company_context", "market_environment"],
                output_types=["strategic_analysis", "market_signal_interpretation"]
            ),
            AgentCapability(
                name="投资策略建议",
                description="为不同类型投资者提供合股前后的操作策略",
                input_types=["investor_profile", "holding_period"],
                output_types=["trading_strategy", "risk_management_advice"]
            ),
            AgentCapability(
                name="历史案例比较",
                description="与历史合股案例进行对比分析",
                input_types=["consolidation_context", "peer_companies"],
                output_types=["comparative_analysis", "success_probability"]
            )
        ]
    
    @property
    def system_prompt(self) -> str:
        """返回Agent的系统提示词"""
        return self._system_prompt
    
    async def process_task(self, task: AgentTask) -> Any:
        """
        处理合股分析任务 - Agent核心任务调度方法
        
        根据任务类型自动路由到相应的分析方法，支持多种类型的
        合股分析任务。这是Agent的主要入口点，负责任务分发和
        统一的错误处理。
        
        支持的任务类型：
        - 合股分析：comprehensive_analysis的单一合股事件分析
        - 合股比较：多个公司合股事件的对比分析
        - 流动性分析：专项流动性影响评估
        - 企业动机：企业实施合股的动机分析
        
        Args:
            task (AgentTask): 任务对象，包含：
                - title: 任务标题（用于判断任务类型）
                - description: 任务描述
                - input_data: 输入数据字典
                
        Returns:
            Any: 任务处理结果，根据任务类型返回不同格式的分析报告：
                - 合股分析：完整的合股事件分析报告
                - 合股比较：多公司比较分析报告
                - 流动性分析：流动性影响分析报告
                - 企业动机：动机分析报告
                
        Raises:
            Exception: 当任务处理过程中发生错误时抛出
            
        Example:
            >>> task = AgentTask(
            ...     title="合股分析",
            ...     input_data={"stock_code": "0700.HK"}
            ... )
            >>> result = await expert.process_task(task)
            >>> print(result["event_summary"])
            
        Time Complexity: O(n) where n is the complexity of the specific analysis
        Space Complexity: O(m) where m is the size of analysis results
        """
        try:
            logger.info(f"合股专家开始处理任务: {task.title}")
            
            # 根据任务标题或描述判断任务类型
            if "合股分析" in task.title or "consolidation_analysis" in task.description:
                # 合股事件分析
                input_data = task.input_data or {}
                return await self.analyze_consolidation_event(
                    stock_code=input_data.get("stock_code"),
                    company_name=input_data.get("company_name"),
                    effective_date=input_data.get("effective_date")
                )
            elif "合股比较" in task.title or "consolidation_comparison" in task.description:
                # 合股事件比较
                input_data = task.input_data or {}
                return await self.compare_consolidations(
                    stock_codes=input_data.get("stock_codes", []),
                    timeframe_days=input_data.get("timeframe_days", 365)
                )
            elif "流动性分析" in task.title or "liquidity_analysis" in task.description:
                # 流动性影响分析
                input_data = task.input_data or {}
                return await self.analyze_liquidity_impact(
                    stock_code=input_data.get("stock_code"),
                    consolidation_ratio=input_data.get("consolidation_ratio")
                )
            elif "企业动机" in task.title or "corporate_motivation" in task.description:
                # 企业动机分析
                input_data = task.input_data or {}
                return await self.analyze_corporate_motivation(
                    stock_code=input_data.get("stock_code"),
                    market_context=input_data.get("market_context")
                )
            else:
                return {"error": f"不支持的任务类型: {task.title}"}
                
        except Exception as e:
            logger.error(f"合股专家任务处理失败: {e}")
            return {"error": f"任务处理失败: {str(e)}"}
    
    async def analyze_consolidation_event(self, 
                                        stock_code: str, 
                                        company_name: str = None,
                                        effective_date: str = None) -> Dict[str, Any]:
        """
        综合分析指定公司的合股事件 - 核心分析方法
        
        这是合股专家Agent的核心方法，提供全面的合股事件分析。
        从数据获取到报告生成，涵盖完整的专业分析流程。
        
        分析流程：
        1. 获取合股基础数据（从ClickHouse数据库）
        2. 解析合股比例（支持多种格式）
        3. 计算价格影响（理论调整和预期偏差）
        4. 分析流动性影响（交易量、买卖价差等）
        5. 获取市场背景（相关PDF文档搜索）
        6. 分析企业动机（战略考量和市场信号）
        7. 查找类似案例（历史对比分析）
        8. 生成AI分析报告（专业深度分析）
        9. 制定投资策略（多类型投资者指引）
        
        Args:
            stock_code (str): 港股股票代码，格式如"0700.HK"
            company_name (str, optional): 公司名称，用于增强搜索精度
            effective_date (str, optional): 合股生效日期，格式YYYY-MM-DD
                如果不提供，则分析最近的合股事件
                
        Returns:
            Dict[str, Any]: 完整的合股事件分析报告，包含：
                - event_summary: 事件基本信息和分析时间
                - consolidation_details: 合股详细信息和比例分析
                - impact_analysis: 价格、流动性、交易影响分析
                - corporate_analysis: 企业动机和战略分析
                - market_context: 市场背景和相关文档
                - similar_cases: 历史相似案例对比
                - ai_analysis: AI生成的专业分析报告
                - investment_strategy: 投资策略建议
                
        Raises:
            ValueError: 当股票代码格式不正确时
            DataNotFoundError: 当找不到合股数据时
            Exception: 当分析过程中发生其他错误时
            
        Example:
            >>> expert = ConsolidationExpert()
            >>> result = await expert.analyze_consolidation_event(
            ...     stock_code="0700.HK",
            ...     company_name="腾讯控股",
            ...     effective_date="2024-01-15"
            ... )
            >>> print(f"合股比例: {result['consolidation_details']['consolidation_ratio']}")
            >>> print(f"AI分析: {result['ai_analysis']}")
            
        Time Complexity: O(log n + m) where n is database size, m is document corpus size
        Space Complexity: O(k) where k is the size of analysis results
        """
        try:
            logger.info(f"开始分析合股事件: {stock_code}")
            
            # 1. 获取合股基础数据
            consolidation_data = await self._get_consolidation_data(stock_code, effective_date)
            if not consolidation_data:
                return {"error": f"未找到股票代码 {stock_code} 的合股数据"}
            
            # 2. 解析合股比例
            ratio_analysis = await self._parse_consolidation_ratio(consolidation_data.get("consolidation_ratio", ""))
            
            # 3. 计算价格影响
            price_impact = await self._calculate_price_impact(consolidation_data, ratio_analysis)
            
            # 4. 分析流动性影响
            liquidity_impact = await self._analyze_liquidity_effect(consolidation_data, ratio_analysis)
            
            # 5. 搜索相关市场文档
            market_context = await self._get_market_context(stock_code, company_name)
            
            # 6. 分析企业动机
            corporate_motivation = await self._analyze_motivation(consolidation_data, market_context)
            
            # 7. 查找类似案例
            similar_cases = await self._find_similar_consolidations(consolidation_data, ratio_analysis)
            
            # 8. 生成AI分析报告
            ai_analysis = await self._generate_analysis_report(
                consolidation_data, ratio_analysis, price_impact, 
                liquidity_impact, corporate_motivation, similar_cases
            )
            
            # 9. 构建完整报告
            analysis_report = {
                "event_summary": {
                    "stock_code": stock_code,
                    "company_name": consolidation_data.get("company_name", company_name),
                    "announcement_date": consolidation_data.get("announcement_date"),
                    "effective_date": consolidation_data.get("effective_date"),
                    "status": consolidation_data.get("status"),
                    "analysis_time": datetime.now().isoformat()
                },
                "consolidation_details": {
                    "consolidation_ratio": consolidation_data.get("consolidation_ratio"),
                    "ratio_analysis": ratio_analysis,
                    "temporary_counter": consolidation_data.get("temporary_counter"),
                    "other_corporate_actions": consolidation_data.get("other_corporate_actions")
                },
                "impact_analysis": {
                    "price_impact": price_impact,
                    "liquidity_impact": liquidity_impact,
                    "trading_impact": await self._assess_trading_impact(ratio_analysis)
                },
                "corporate_analysis": corporate_motivation,
                "market_context": market_context,
                "similar_cases": similar_cases,
                "ai_analysis": ai_analysis,
                "investment_strategy": await self._generate_investment_strategy(
                    consolidation_data, ratio_analysis, price_impact, liquidity_impact
                )
            }
            
            logger.info(f"合股事件分析完成: {stock_code}")
            return analysis_report
            
        except Exception as e:
            logger.error(f"合股事件分析失败: {e}")
            return {"error": f"分析过程中发生错误: {str(e)}"}
    
    async def compare_consolidations(self, stock_codes: List[str], timeframe_days: int = 365) -> Dict[str, Any]:
        """
        比较多个公司的合股事件
        
        Args:
            stock_codes: 股票代码列表
            timeframe_days: 时间范围（天数）
            
        Returns:
            比较分析报告
        """
        try:
            logger.info(f"开始比较合股事件: {stock_codes}")
            
            # 获取各公司合股数据
            companies_data = []
            for stock_code in stock_codes:
                consolidation_data = await self._get_consolidation_data(stock_code, timeframe_days=timeframe_days)
                if consolidation_data:
                    ratio_analysis = await self._parse_consolidation_ratio(consolidation_data.get("consolidation_ratio", ""))
                    price_impact = await self._calculate_price_impact(consolidation_data, ratio_analysis)
                    companies_data.append({
                        "stock_code": stock_code,
                        "data": consolidation_data,
                        "ratio_analysis": ratio_analysis,
                        "price_impact": price_impact
                    })
            
            if len(companies_data) < 2:
                return {"error": "需要至少2家公司的合股数据进行比较"}
            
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
            logger.error(f"合股比较分析失败: {e}")
            return {"error": f"比较分析过程中发生错误: {str(e)}"}
    
    async def analyze_liquidity_impact(self, stock_code: str, consolidation_ratio: str) -> Dict[str, Any]:
        """
        分析合股对流动性的影响
        
        Args:
            stock_code: 股票代码
            consolidation_ratio: 合股比例
            
        Returns:
            流动性影响分析报告
        """
        try:
            logger.info(f"分析流动性影响: {stock_code}")
            
            # 解析比例
            ratio_analysis = await self._parse_consolidation_ratio(consolidation_ratio)
            
            # 获取历史交易数据
            historical_data = await self._get_historical_trading_data(stock_code)
            
            # 分析流动性变化
            liquidity_analysis = await self._analyze_liquidity_effect(
                {"stock_code": stock_code}, ratio_analysis, historical_data
            )
            
            return {
                "analysis_summary": {
                    "stock_code": stock_code,
                    "consolidation_ratio": consolidation_ratio,
                    "ratio_analysis": ratio_analysis,
                    "analysis_time": datetime.now().isoformat()
                },
                "liquidity_impact": liquidity_analysis,
                "recommendations": await self._generate_liquidity_recommendations(liquidity_analysis)
            }
            
        except Exception as e:
            logger.error(f"流动性影响分析失败: {e}")
            return {"error": f"分析过程中发生错误: {str(e)}"}
    
    async def analyze_corporate_motivation(self, stock_code: str, market_context: Dict[str, Any] = None) -> Dict[str, Any]:
        """
        分析企业实施合股的动机
        
        Args:
            stock_code: 股票代码
            market_context: 市场背景信息
            
        Returns:
            企业动机分析报告
        """
        try:
            logger.info(f"分析企业动机: {stock_code}")
            
            # 获取合股数据
            consolidation_data = await self._get_consolidation_data(stock_code)
            if not consolidation_data:
                return {"error": f"未找到股票代码 {stock_code} 的合股数据"}
            
            # 获取市场背景
            if not market_context:
                market_context = await self._get_market_context(stock_code)
            
            # 分析动机
            motivation_analysis = await self._analyze_motivation(consolidation_data, market_context)
            
            return {
                "analysis_summary": {
                    "stock_code": stock_code,
                    "analysis_time": datetime.now().isoformat()
                },
                "motivation_analysis": motivation_analysis,
                "strategic_implications": await self._assess_strategic_implications(
                    consolidation_data, motivation_analysis
                )
            }
            
        except Exception as e:
            logger.error(f"企业动机分析失败: {e}")
            return {"error": f"分析过程中发生错误: {str(e)}"}
    
    async def _get_consolidation_data(self, stock_code: str, 
                                      effective_date: str = None,
                                      timeframe_days: int = 3650) -> Optional[Dict[str, Any]]:
        """获取合股基础数据"""
        try:
            if effective_date:
                # 查询特定日期的合股数据
                query = f"""
                SELECT *
                FROM consolidation 
                WHERE stock_code = '{stock_code}' 
                AND effective_date = '{effective_date}'
                ORDER BY announcement_date DESC
                LIMIT 1
                FORMAT JSON
                """
            else:
                # 查询最近的合股数据
                query = f"""
                SELECT *
                FROM consolidation 
                WHERE stock_code = '{stock_code}' 
                AND announcement_date >= today() - {timeframe_days}
                ORDER BY announcement_date DESC
                LIMIT 1
                FORMAT JSON
                """
            
            result = await self.db_tool.execute_query(query)
            return result.data[0] if result.success and result.data else None
            
        except Exception as e:
            logger.error(f"获取合股数据失败: {e}")
            return None
    
    async def _parse_consolidation_ratio(self, ratio_string: str) -> Dict[str, Any]:
        """
        解析合股比例字符串 - 智能比例解析算法
        
        使用正则表达式模式匹配，智能解析多种格式的合股比例字符串，
        并计算相关的财务指标。支持港股市场常见的所有合股比例表述方式。
        
        支持的格式：
        - "10合1"：简洁的港股标准格式
        - "每5股合为1股"：详细的中文描述格式
        - "10股合并为1股"：正式的公告格式
        - "10:1"：国际通用的比例格式
        
        计算指标：
        - consolidation_ratio: 合股倍数（老股数/新股数）
        - reduction_factor: 股数减少系数（新股数/老股数）
        - percentage_reduction: 股数减少百分比
        
        Args:
            ratio_string (str): 合股比例字符串，来源于公告或数据库
                
        Returns:
            Dict[str, Any]: 解析后的比例信息，包含：
                - original_string: 原始字符串
                - old_shares: 合股前股数（分子）
                - new_shares: 合股后股数（分母）
                - consolidation_ratio: 合股倍数
                - reduction_factor: 股数减少系数
                - percentage_reduction: 股数减少百分比
                - interpretation: 人类可读的解释说明
                - error: 解析失败时的错误信息
                
        Raises:
            ValueError: 当比例字符串格式无法识别时
            
        Example:
            >>> result = await expert._parse_consolidation_ratio("10合1")
            >>> print(result)
            {
                "original_string": "10合1",
                "old_shares": 10,
                "new_shares": 1,
                "consolidation_ratio": 10.0,
                "reduction_factor": 0.1,
                "percentage_reduction": 90.0,
                "interpretation": "每10股合并为1股，股数减少90.0%"
            }
            
        Time Complexity: O(1) - 正则表达式匹配
        Space Complexity: O(1) - 固定大小的结果字典
        """
        try:
            if not ratio_string:
                return {"error": "合股比例信息缺失"}
            
            # 使用正则表达式解析不同格式的合股比例
            ratio_patterns = [
                r'(\d+)合(\d+)',  # "10合1"
                r'每(\d+)股合为(\d+)股',  # "每5股合为1股"
                r'(\d+)股合并为(\d+)股',  # "10股合并为1股"
                r'(\d+):(\d+)',  # "10:1"
            ]
            
            old_shares = None
            new_shares = None
            
            for pattern in ratio_patterns:
                match = re.search(pattern, ratio_string)
                if match:
                    old_shares = int(match.group(1))
                    new_shares = int(match.group(2))
                    break
            
            if old_shares is None or new_shares is None:
                return {"error": f"无法解析合股比例: {ratio_string}"}
            
            consolidation_ratio = old_shares / new_shares
            reduction_factor = new_shares / old_shares
            
            return {
                "original_string": ratio_string,
                "old_shares": old_shares,
                "new_shares": new_shares,
                "consolidation_ratio": consolidation_ratio,  # 合股倍数
                "reduction_factor": reduction_factor,  # 股数减少系数
                "percentage_reduction": (1 - reduction_factor) * 100,  # 股数减少百分比
                "interpretation": f"每{old_shares}股合并为{new_shares}股，股数减少{(1-reduction_factor)*100:.1f}%"
            }
            
        except Exception as e:
            logger.error(f"解析合股比例失败: {e}")
            return {"error": f"合股比例解析错误: {str(e)}"}
    
    async def _calculate_price_impact(self, consolidation_data: Dict[str, Any], 
                                    ratio_analysis: Dict[str, Any]) -> Dict[str, Any]:
        """计算价格影响"""
        try:
            if "error" in ratio_analysis:
                return {"error": "无法计算价格影响，合股比例解析失败"}
            
            stock_code = consolidation_data.get("stock_code")
            consolidation_ratio = ratio_analysis.get("consolidation_ratio", 1)
            
            # 使用财务计算器
            calc_result = self.calc_tool.calculate_consolidation_metrics(
                stock_code=stock_code,
                consolidation_ratio=consolidation_ratio
            )
            
            return {
                "theoretical_price_multiplier": consolidation_ratio,
                "expected_price_increase": f"{(consolidation_ratio - 1) * 100:.1f}%",
                "share_count_reduction": f"{ratio_analysis.get('percentage_reduction', 0):.1f}%",
                "market_cap_unchanged": "理论上市值保持不变",
                "liquidity_concentration": calc_result.liquidity_impact if hasattr(calc_result, 'liquidity_impact') else "待评估",
                "price_precision_improvement": "股价进入更合理交易区间" if consolidation_ratio > 5 else "价格精度适度改善"
            }
            
        except Exception as e:
            logger.error(f"价格影响计算失败: {e}")
            return {"error": f"价格影响计算错误: {str(e)}"}
    
    async def _analyze_liquidity_effect(self, consolidation_data: Dict[str, Any], 
                                      ratio_analysis: Dict[str, Any],
                                      historical_data: Dict[str, Any] = None) -> Dict[str, Any]:
        """分析流动性影响"""
        try:
            if "error" in ratio_analysis:
                return {"error": "无法分析流动性影响"}
            
            consolidation_ratio = ratio_analysis.get("consolidation_ratio", 1)
            reduction_factor = ratio_analysis.get("reduction_factor", 1)
            
            # 流动性影响分析
            liquidity_impact = {
                "share_count_effect": {
                    "reduction_percentage": f"{ratio_analysis.get('percentage_reduction', 0):.1f}%",
                    "new_share_count": "大幅减少",
                    "impact_level": "高" if consolidation_ratio > 10 else "中等" if consolidation_ratio > 3 else "低"
                },
                "trading_volume_effect": {
                    "expected_change": f"理论减少{(1-reduction_factor)*100:.1f}%",
                    "actual_impact": "通常小于理论值，因为单价提升",
                    "concentration_effect": "交易更加集中于机构投资者"
                },
                "bid_ask_spread": {
                    "absolute_spread": "可能增加（绝对金额）",
                    "percentage_spread": "通常改善（相对比例）",
                    "market_efficiency": "价格发现效率可能提升"
                },
                "market_depth": {
                    "order_book_changes": "买卖盘深度可能降低",
                    "price_volatility": "单笔交易对价格影响加大",
                    "institutional_participation": "机构投资者比例可能增加"
                }
            }
            
            return liquidity_impact
            
        except Exception as e:
            logger.error(f"流动性影响分析失败: {e}")
            return {"error": f"流动性分析错误: {str(e)}"}
    
    async def _get_historical_trading_data(self, stock_code: str) -> Dict[str, Any]:
        """获取历史交易数据"""
        try:
            # 这里可以查询历史交易数据
            # 暂时返回模拟数据结构
            return {
                "average_daily_volume": "待查询",
                "average_price": "待查询",
                "volatility": "待查询",
                "bid_ask_spread": "待查询"
            }
        except Exception as e:
            logger.error(f"获取历史交易数据失败: {e}")
            return {}
    
    async def _get_market_context(self, stock_code: str, company_name: str = None) -> Dict[str, Any]:
        """获取市场背景信息"""
        try:
            # 搜索相关PDF文档（使用Milvus格式的股票代码）
            milvus_stock_code = to_milvus_format(stock_code)
            search_query = f"{milvus_stock_code} 合股"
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
    
    async def _analyze_motivation(self, consolidation_data: Dict[str, Any], 
                                market_context: Dict[str, Any]) -> Dict[str, Any]:
        """分析企业合股动机"""
        try:
            consolidation_ratio = consolidation_data.get("consolidation_ratio", "")
            other_actions = consolidation_data.get("other_corporate_actions", "")
            
            # 动机分析逻辑
            motivations = []
            strategic_signals = []
            
            # 基于合股比例分析动机
            if "10合1" in consolidation_ratio or "合1" in consolidation_ratio:
                ratio_num = self._extract_ratio_number(consolidation_ratio)
                if ratio_num and ratio_num >= 10:
                    motivations.append("股价过低，提升到合理交易区间")
                    strategic_signals.append("管理层认为当前股价不能反映公司价值")
                elif ratio_num and 3 <= ratio_num < 10:
                    motivations.append("优化股权结构，提升交易效率")
                    strategic_signals.append("改善股票流动性和投资者结构")
            
            # 基于其他企业行动分析
            if other_actions and "分红" in other_actions:
                motivations.append("配合分红政策，优化股东回报")
                strategic_signals.append("注重股东价值回报")
            
            if other_actions and "重组" in other_actions:
                motivations.append("配合资产重组，简化股权结构")
                strategic_signals.append("业务重新定位或结构调整")
            
            # 默认动机
            if not motivations:
                motivations.append("提升股价到更合理的交易区间")
                strategic_signals.append("改善股票市场表现")
            
            return {
                "primary_motivations": motivations,
                "strategic_signals": strategic_signals,
                "market_positioning": {
                    "target_price_range": "提升到主流投资者偏好的价格区间",
                    "investor_base_optimization": "吸引更多机构投资者关注",
                    "trading_efficiency": "改善交易活跃度和流动性"
                },
                "timing_analysis": {
                    "market_timing": "需要结合市场环境评估",
                    "company_lifecycle": "可能处于价值重塑阶段",
                    "strategic_positioning": "为未来发展奠定基础"
                }
            }
            
        except Exception as e:
            logger.error(f"动机分析失败: {e}")
            return {}
    
    def _extract_ratio_number(self, ratio_string: str) -> Optional[int]:
        """从合股比例字符串中提取数字"""
        try:
            match = re.search(r'(\d+)合', ratio_string)
            return int(match.group(1)) if match else None
        except:
            return None
    
    async def _find_similar_consolidations(self, consolidation_data: Dict[str, Any], 
                                         ratio_analysis: Dict[str, Any]) -> List[Dict[str, Any]]:
        """查找类似合股案例"""
        try:
            similar_cases = await self.search_tool.find_similar_cases(
                target_case=consolidation_data,
                case_type="consolidation",
                top_k=5
            )
            
            return [
                {
                    "stock_code": case.stock_code,
                    "company_name": case.company_name,
                    "consolidation_ratio": "待补充",
                    "similarity_score": case.similarity_score,
                    "key_similarities": case.key_metrics,
                    "outcome_summary": case.summary
                }
                for case in similar_cases
            ]
            
        except Exception as e:
            logger.error(f"查找类似案例失败: {e}")
            return []
    
    async def _assess_trading_impact(self, ratio_analysis: Dict[str, Any]) -> Dict[str, Any]:
        """评估交易影响"""
        try:
            consolidation_ratio = ratio_analysis.get("consolidation_ratio", 1)
            
            if consolidation_ratio >= 10:
                impact_level = "高"
                trading_changes = {
                    "lot_size_impact": "每手股数大幅减少，入场门槛可能提高",
                    "price_sensitivity": "价格变动对投资组合影响放大",
                    "order_execution": "大额交易可能面临更多挑战"
                }
            elif consolidation_ratio >= 5:
                impact_level = "中等"
                trading_changes = {
                    "lot_size_impact": "每手股数适度减少",
                    "price_sensitivity": "价格敏感度适度提升",
                    "order_execution": "交易执行基本不受影响"
                }
            else:
                impact_level = "低"
                trading_changes = {
                    "lot_size_impact": "每手股数小幅减少",
                    "price_sensitivity": "价格敏感度轻微提升",
                    "order_execution": "交易执行不受明显影响"
                }
            
            return {
                "impact_level": impact_level,
                "trading_changes": trading_changes,
                "adaptation_period": "预期2-4周市场适应期",
                "investor_education": "需要投资者了解新的交易单位"
            }
            
        except Exception as e:
            logger.error(f"交易影响评估失败: {e}")
            return {}
    
    async def _generate_analysis_report(self, 
                                      consolidation_data: Dict[str, Any],
                                      ratio_analysis: Dict[str, Any],
                                      price_impact: Dict[str, Any],
                                      liquidity_impact: Dict[str, Any],
                                      corporate_motivation: Dict[str, Any],
                                      similar_cases: List[Dict[str, Any]]) -> str:
        """生成AI分析报告"""
        try:
            context = f"""
合股事件基础信息：
- 股票代码：{consolidation_data.get('stock_code')}
- 公司名称：{consolidation_data.get('company_name')}
- 合股比例：{consolidation_data.get('consolidation_ratio')}
- 生效日期：{consolidation_data.get('effective_date')}
- 其他企业行动：{consolidation_data.get('other_corporate_actions')}

比例分析：
- 合股倍数：{ratio_analysis.get('consolidation_ratio')}
- 股数减少：{ratio_analysis.get('percentage_reduction')}%
- 解释：{ratio_analysis.get('interpretation')}

价格影响：
- 理论价格倍数：{price_impact.get('theoretical_price_multiplier')}
- 预期价格增长：{price_impact.get('expected_price_increase')}

流动性影响：
- 影响程度：{liquidity_impact.get('share_count_effect', {}).get('impact_level')}
- 交易量变化：{liquidity_impact.get('trading_volume_effect', {}).get('expected_change')}

企业动机：
- 主要动机：{corporate_motivation.get('primary_motivations')}
- 战略信号：{corporate_motivation.get('strategic_signals')}

类似案例数量：{len(similar_cases)}
"""

            analysis_prompt = f"""
请基于以上合股事件信息，提供专业的分析报告。

分析要求：
1. 比例合理性：评估合股比例是否合适，对股价和流动性的影响
2. 动机分析：深入分析公司选择合股的战略考量
3. 市场影响：预测合股对股价、交易量、投资者结构的影响
4. 风险评估：识别合股可能带来的风险和挑战
5. 时机评估：分析当前市场环境下实施合股的时机
6. 投资建议：为不同类型投资者提供操作建议

请用专业且深入的语言撰写分析报告，特别关注合股的技术面和基本面影响。
"""

            analysis = await self._call_llm(analysis_prompt, context)
            return analysis
            
        except Exception as e:
            logger.error(f"生成分析报告失败: {e}")
            return "分析报告生成失败"
    
    async def _generate_investment_strategy(self,
                                          consolidation_data: Dict[str, Any],
                                          ratio_analysis: Dict[str, Any],
                                          price_impact: Dict[str, Any],
                                          liquidity_impact: Dict[str, Any]) -> Dict[str, Any]:
        """生成投资策略建议"""
        try:
            consolidation_ratio = ratio_analysis.get("consolidation_ratio", 1)
            impact_level = liquidity_impact.get("share_count_effect", {}).get("impact_level", "中等")
            
            # 基于合股规模制定策略
            if consolidation_ratio >= 10:
                strategy_type = "高比例合股策略"
                pre_consolidation = "考虑在合股前适度减仓，避免流动性冲击"
                post_consolidation = "合股后关注价格稳定性，寻找重新建仓机会"
                risk_level = "高"
            elif consolidation_ratio >= 5:
                strategy_type = "中等比例合股策略"
                pre_consolidation = "保持观望，密切关注价格变化"
                post_consolidation = "合股后评估新的交易特性"
                risk_level = "中等"
            else:
                strategy_type = "低比例合股策略"
                pre_consolidation = "影响有限，正常交易"
                post_consolidation = "继续原有投资策略"
                risk_level = "低"
            
            return {
                "strategy_overview": {
                    "strategy_type": strategy_type,
                    "risk_level": risk_level,
                    "recommended_approach": "分阶段调整投资策略"
                },
                "pre_consolidation_strategy": {
                    "position_management": pre_consolidation,
                    "timing_considerations": "避免在合股公告后的波动期大幅调仓",
                    "risk_management": "设置止损位以防意外波动"
                },
                "post_consolidation_strategy": {
                    "adaptation_period": post_consolidation,
                    "new_trading_characteristics": "适应新的价格水平和交易单位",
                    "monitoring_focus": "关注成交量恢复和价格稳定"
                },
                "investor_specific_advice": {
                    "retail_investors": {
                        "recommendation": "谨慎参与，关注流动性变化",
                        "key_considerations": "每手股数变化，交易成本影响"
                    },
                    "institutional_investors": {
                        "recommendation": "评估对投资组合权重的影响",
                        "key_considerations": "大额交易的市场冲击成本"
                    },
                    "traders": {
                        "recommendation": "调整交易策略适应新的价格波动特性",
                        "key_considerations": "波动率和流动性的变化"
                    }
                },
                "timeline_guidance": {
                    "announcement_to_effective": "2-4周适应期，关注市场反应",
                    "effective_date": "合股生效日可能出现技术性波动",
                    "post_effective": "4-8周新交易特性稳定期"
                }
            }
            
        except Exception as e:
            logger.error(f"生成投资策略失败: {e}")
            return {"error": "投资策略生成失败"}
    
    async def _generate_comparison_analysis(self, companies_data: List[Dict[str, Any]]) -> str:
        """生成比较分析"""
        try:
            comparison_context = "合股事件比较分析：\n\n"
            
            for i, company in enumerate(companies_data, 1):
                data = company["data"]
                ratio_analysis = company["ratio_analysis"]
                price_impact = company["price_impact"]
                
                comparison_context += f"""
公司 {i} - {data.get('stock_code')}:
- 公司名称：{data.get('company_name')}
- 合股比例：{data.get('consolidation_ratio')}
- 合股倍数：{ratio_analysis.get('consolidation_ratio')}
- 股数减少：{ratio_analysis.get('percentage_reduction')}%
- 预期价格变化：{price_impact.get('expected_price_increase')}
- 生效日期：{data.get('effective_date')}
- 其他行动：{data.get('other_corporate_actions')}

"""

            comparison_prompt = """
请基于以上多个公司的合股数据进行比较分析：

1. 合股比例对比（合股倍数、股数减少程度等）
2. 实施策略对比（时机选择、配套措施等）
3. 预期影响对比（价格影响、流动性影响等）
4. 企业动机对比（战略目的、市场信号等）
5. 执行效果预测和风险评估

请提供详细的比较分析报告。
"""

            return await self._call_llm(comparison_prompt, comparison_context)
            
        except Exception as e:
            logger.error(f"比较分析失败: {e}")
            return "比较分析生成失败"
    
    async def _call_llm(self, prompt: str, context: str = "") -> str:
        """
        调用LLM进行专业分析
        
        使用SiliconFlow Chat服务调用大语言模型，基于合股专家的
        系统提示词和用户输入生成专业的分析报告。
        
        Args:
            prompt (str): 用户查询或分析要求
            context (str, optional): 上下文信息，包含相关数据和背景
            
        Returns:
            str: LLM生成的专业分析回答
            
        Raises:
            Exception: 当LLM调用失败时抛出异常
            
        Example:
            >>> context = "股票代码：0700.HK，合股比例：10合1"
            >>> prompt = "请分析这次合股的影响"
            >>> result = await expert._call_llm(prompt, context)
            
        Note:
            该方法会自动添加合股专家的系统提示词，
            确保生成的分析具有专业的港股市场视角
        """
        try:
            # 创建SiliconFlow客户端
            client = SiliconFlowChatClient()
            
            # 构建完整消息
            full_prompt = f"{self.system_prompt}\n\n上下文信息：\n{context}\n\n分析要求：\n{prompt}"
            
            # 调用LLM
            from services.llm.siliconflow_chat import ChatMessage
            response = await client.chat(
                messages=[ChatMessage(role="user", content=full_prompt)],
                temperature=0.7,
                max_tokens=4000
            )
            
            return response.content if hasattr(response, 'content') else "分析生成失败"
            
        except Exception as e:
            logger.error(f"LLM调用失败: {e}")
            return f"分析过程中发生错误: {str(e)}"
    
    async def _generate_liquidity_recommendations(self, liquidity_analysis: Dict[str, Any]) -> List[str]:
        """生成流动性建议"""
        try:
            recommendations = []
            
            impact_level = liquidity_analysis.get("share_count_effect", {}).get("impact_level")
            
            if impact_level == "高":
                recommendations.extend([
                    "建议在合股前后密切监控流动性变化",
                    "大额交易应分批执行以减少市场冲击",
                    "关注买卖价差的变化，调整交易策略"
                ])
            elif impact_level == "中等":
                recommendations.extend([
                    "适度关注流动性变化，保持灵活的交易策略",
                    "合股后评估新的交易特性"
                ])
            else:
                recommendations.extend([
                    "流动性影响有限，可维持正常交易策略",
                    "继续关注基本面变化"
                ])
            
            # 通用建议
            recommendations.extend([
                "关注合股后机构投资者参与度的变化",
                "评估合股对衍生品交易的影响"
            ])
            
            return recommendations
            
        except Exception as e:
            logger.error(f"生成流动性建议失败: {e}")
            return ["流动性建议生成失败"]
    
    async def _assess_strategic_implications(self, consolidation_data: Dict[str, Any], 
                                           motivation_analysis: Dict[str, Any]) -> Dict[str, Any]:
        """评估战略意义"""
        try:
            motivations = motivation_analysis.get("primary_motivations", [])
            signals = motivation_analysis.get("strategic_signals", [])
            
            strategic_implications = {
                "short_term_implications": [],
                "long_term_implications": [],
                "market_perception": [],
                "competitive_positioning": []
            }
            
            # 基于动机分析战略意义
            if "股价过低" in str(motivations):
                strategic_implications["short_term_implications"].append("提升股价到合理水平")
                strategic_implications["market_perception"].append("管理层对公司价值有信心")
            
            if "优化股权结构" in str(motivations):
                strategic_implications["long_term_implications"].append("改善公司治理结构")
                strategic_implications["competitive_positioning"].append("提升机构投资者吸引力")
            
            if "分红政策" in str(motivations):
                strategic_implications["long_term_implications"].append("建立可持续的股东回报机制")
                strategic_implications["market_perception"].append("注重股东价值回报")
            
            # 默认战略意义
            if not strategic_implications["short_term_implications"]:
                strategic_implications["short_term_implications"].append("改善股票交易特性")
            
            if not strategic_implications["long_term_implications"]:
                strategic_implications["long_term_implications"].append("为未来发展奠定基础")
            
            return strategic_implications
            
        except Exception as e:
            logger.error(f"战略意义评估失败: {e}")
            return {}
    
    async def close(self):
        """
        关闭Agent资源 - 清理和释放所有资源
        
        安全关闭合股专家Agent的所有资源连接，包括数据库连接、
        向量搜索工具连接等。确保资源的优雅释放，避免内存泄漏。
        
        关闭流程：
        1. 关闭ClickHouse数据库连接
        2. 关闭Milvus向量数据库连接
        3. 清理其他相关资源
        4. 记录关闭日志
        
        Raises:
            Exception: 当资源关闭过程中发生错误时（不会中断整体关闭流程）
            
        Note:
            该方法应在Agent生命周期结束时调用，
            通常在系统关闭或Agent重启时触发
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
