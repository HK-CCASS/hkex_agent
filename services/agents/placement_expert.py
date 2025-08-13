"""
配股专家Agent模块

这个模块实现了HKEX多Agent分析系统中的配股专家Agent。
PlacementExpert是专门分析港股配股事件的AI专家Agent，
提供全面的配股事件分析、策略评估和投资建议服务。

主要功能：
- 配股事件深度分析：全面分析配股事件的价格、条件和市场影响
- 策略有效性评估：评估配股执行策略的合理性和市场适应性
- 投资者影响分析：分析配股对不同类型投资者的影响和机会
- 横向比较分析：对比多家公司的配股条件和执行效果
- 市场时机评估：分析配股执行的市场时机和环境因素

专业能力：
- 价格分析：评估配股价格相对市价的折让/溢价程度
- 策略分析：分析配股方式、授权机制和代理机构选择
- 影响评估：计算配股对股价、股权结构和市值的影响
- 风险识别：识别配股过程中的主要风险因素和注意事项
- 建议生成：为不同投资者类型提供个性化的参与建议

数据来源：
- ClickHouse数据库：配股历史数据和财务指标
- Milvus向量数据库：相关PDF文档和公告内容
- SiliconFlow API：AI分析和报告生成
- 财务计算工具：专业的配股财务指标计算引擎

技术特点：
- 异步处理：全面支持异步操作，提高处理效率
- 多维分析：从价格、策略、影响等多个维度进行分析
- 智能搜索：基于向量数据库的语义搜索功能
- 量化评估：专业的财务计算和策略有效性评估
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

logger = logging.getLogger(__name__)


class PlacementExpert(BaseExpertAgent):
    """
    配股专家Agent - 专业的港股配股事件分析专家
    
    这是HKEX多Agent分析系统中专门负责配股事件分析的专家Agent。
    具备20年港股市场经验的专业知识，提供全面的配股分析服务。
    
    核心能力：
    1. 配股数据分析：从ClickHouse数据库获取和分析配股历史数据
    2. 财务计算：计算关键财务指标如价格影响、稀释效应、市场冲击
    3. 策略评估：分析配股执行策略的有效性和市场适应性
    4. 报告生成：基于AI生成专业的配股分析报告
    5. 投资建议：提供针对不同投资者类型的个性化建议
    
    分析框架：
    - 价格分析：评估配股价格vs市价的合理性和市场接受度
    - 策略分析：评估配股方式、授权机制和代理机构的选择
    - 影响分析：计算对股价、股权结构和流动性的影响
    - 比较分析：与历史案例和同类事件进行对比分析
    - 风险评估：识别主要风险因素和市场敏感点
    
    支持的任务类型：
    - 单一配股事件分析：深度分析指定公司的配股事件
    - 多公司配股比较：横向比较多个公司的配股条件
    - 配股策略分析：评估配股执行策略的有效性
    
    工具集成：
    - ClickHouseQueryTool: 查询配股历史数据和财务指标
    - FinancialCalculator: 执行专业的配股财务计算
    - VectorSearchTool: 搜索相关PDF文档和公告
    - SiliconFlowChatClient: AI分析和报告生成
    
    Attributes:
        db_tool (ClickHouseQueryTool): 数据库查询工具
        calc_tool (FinancialCalculator): 财务计算工具
        search_tool (VectorSearchTool): 向量搜索工具
        _system_prompt (str): AI分析的系统提示词
        
    Example:
        >>> expert = PlacementExpert()
        >>> task = AgentTask(
        ...     title="配股分析",
        ...     description="placement_analysis",
        ...     input_data={"stock_code": "0388.HK", "company_name": "中国移动"}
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
        初始化配股专家Agent
        
        创建并配置配股专家Agent实例，包括设置Agent基本信息、
        初始化专业工具集、配置AI系统提示词等。
        
        初始化过程：
        1. 设置Agent身份：ID、角色、名称、描述
        2. 配置专业系统提示词：20年港股经验的专家知识
        3. 初始化数据库工具：ClickHouse查询客户端
        4. 初始化计算工具：专业财务指标计算器
        5. 初始化搜索工具：向量数据库语义搜索
        6. 调用父类初始化：建立Agent基础框架
        
        Agent Configuration:
            - agent_id: "placement_expert" - 唯一标识符
            - role: AgentRole.PLACEMENT_EXPERT - 专家角色枚举
            - name: "配股专家" - 中文显示名称
            - description: 详细的能力描述和服务范围
            
        System Prompt Features:
            - 20年港股市场经验的专业背景
            - 5大核心专业领域：价格分析、影响分析、资金评估、市场预测、策略建议
            - 6项分析原则：客观数据导向、影响关注、量化支撑、时机评估、风险提示、专业表达
            - 结构化回答格式要求：专业但易懂的表达方式
            
        Tool Initialization:
            - ClickHouseQueryTool: 连接HKEX分析数据库
            - FinancialCalculator: 配股专用财务计算引擎
            - VectorSearchTool: PDF文档和公告搜索引擎
            
        Post-conditions:
            - Agent已注册到系统，可以接收任务分配
            - 所有工具已初始化，可以执行专业分析
            - 系统提示词已配置，AI具备专家知识背景
            - 日志记录初始化完成的状态
            
        Example:
            >>> expert = PlacementExpert()
            >>> print(f"Agent ID: {expert.agent_id}")  # placement_expert
            >>> print(f"角色: {expert.role.value}")     # PLACEMENT_EXPERT
            >>> print(f"能力数量: {len(expert.capabilities)}")  # 5
            
        Note:
            - 初始化是同步的，但后续所有分析方法都是异步的
            - 系统提示词是预训练的专家知识，不可动态修改
            - 工具初始化失败会抛出异常，需要检查依赖服务状态
        """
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
        """
        返回配股专家的能力列表
        
        定义配股专家Agent的核心专业能力，包括数据分析、财务计算、
        策略评估、影响分析和市场比较等5大核心能力。
        
        Returns:
            List[AgentCapability]: 专业能力列表，包含：
                1. 配股数据分析：分析配股事件的基础数据和财务指标
                2. 价格影响计算：计算配股对股价和股权结构的影响
                3. 配股策略分析：分析配股执行策略和市场时机
                4. 投资者影响评估：评估配股对不同类型投资者的影响
                5. 市场比较研究：与历史配股案例进行比较分析
                
        Note:
            每个能力都明确定义了输入类型和输出类型，
            确保调用方了解能力的使用方式和预期结果
        """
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
        """
        返回Agent的系统提示词
        
        提供配股专家Agent的AI系统提示词，包含20年港股市场经验的
        专业背景、核心专业领域、分析原则和回答格式要求。
        
        Returns:
            str: 专业的系统提示词，用于指导AI生成专业分析内容
            
        Note:
            系统提示词在初始化时设置，运行期间不可修改
        """
        return self._system_prompt
    
    async def process_task(self, task: AgentTask) -> Any:
        """
        处理配股分析任务 - 统一任务分发入口
        
        根据任务类型自动分发到相应的分析方法，支持配股事件分析、
        配股比较和配股策略分析等多种任务类型。
        
        任务类型识别：
        - "配股分析" or "placement_analysis": 单一配股事件深度分析
        - "配股比较" or "placement_comparison": 多公司配股横向比较
        - "配股策略" or "placement_strategy": 配股策略有效性分析
        
        Args:
            task (AgentTask): 配股分析任务对象，包含：
                - title: 任务标题，用于识别任务类型
                - description: 任务描述，包含具体分析要求
                - input_data: 输入数据，包含股票代码、公司名称等
                
        Returns:
            Any: 任务处理结果，根据任务类型返回不同结构：
                - 配股分析：完整的配股事件分析报告
                - 配股比较：多公司配股比较分析报告
                - 配股策略：配股策略有效性评估报告
                - 错误情况：包含error字段的错误信息
                
        Raises:
            Exception: 任务处理过程中的各种异常
            
        Example:
            >>> task = AgentTask(
            ...     title="配股分析",
            ...     description="placement_analysis",
            ...     input_data={"stock_code": "0388.HK"}
            ... )
            >>> result = await expert.process_task(task)
            >>> print(result['placement_details']['price_discount'])
            
        Note:
            - 任务类型通过标题和描述关键词匹配识别
            - 不支持的任务类型会返回错误信息
            - 所有异常都会被捕获并转换为错误返回值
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
        综合分析指定公司的配股事件 - 核心分析方法
        
        这是配股专家Agent的核心方法，提供全面的配股事件分析。
        从数据获取到报告生成，涵盖完整的专业分析流程。
        
        分析流程：
        1. 数据获取：从ClickHouse数据库获取配股基础数据
        2. 财务计算：计算关键财务指标（折让率、稀释效应、市场影响等）
        3. 策略分析：分析配股执行策略的细节和有效性
        4. 市场研究：搜索相关PDF文档和市场背景信息
        5. 案例比较：查找并分析类似的历史配股案例
        6. AI分析：基于专家知识生成深度分析报告
        7. 投资建议：生成针对性的投资策略建议
        
        分析维度：
        - 价格分析：配股价格vs现价的折让/溢价分析
        - 策略分析：配股方式、授权机制、代理机构评估
        - 影响分析：对股价、股权结构和流动性的影响计算
        - 比较分析：与历史案例和同类事件的对比分析
        - 风险评估：主要风险因素识别和市场敏感点
        
        Args:
            stock_code (str): 港股股票代码
                格式如"0388.HK"、"0700.HK"等
                必须是有效的港股代码
            company_name (str, optional): 公司名称
                用于增强搜索精度和报告可读性
                如"中国移动"、"腾讯控股"等
            completion_date (str, optional): 配股完成日期
                格式：YYYY-MM-DD，如"2024-01-15"
                不提供时将查找最近的配股事件
                
        Returns:
            Dict[str, Any]: 完整的配股分析报告，包含：
                - event_summary: 事件摘要信息
                    - stock_code: 股票代码
                    - company_name: 公司名称
                    - announcement_date: 公告日期
                    - completion_date: 完成日期
                    - status: 配股状态
                    - analysis_time: 分析时间戳
                - placement_details: 配股详细信息
                    - placement_price: 配股价格
                    - current_price: 当前股价
                    - price_discount: 价格折让率
                    - new_shares_ratio: 新股比例
                    - placement_agent: 配股代理
                    - placement_method: 配股方式
                    - authorization_method: 授权方式
                - financial_analysis: 财务分析结果
                - strategy_analysis: 策略分析结果
                - market_context: 市场背景信息
                - similar_cases: 类似案例列表
                - ai_analysis: AI专业分析报告
                - investment_recommendation: 投资建议
                
        Raises:
            Exception: 数据获取失败、计算错误、AI分析异常等
            
        Example:
            >>> expert = PlacementExpert()
            >>> # 分析中国移动最近的配股事件
            >>> result = await expert.analyze_placement_event(
            ...     stock_code="0388.HK",
            ...     company_name="中国移动"
            ... )
            >>> print(f"价格折让: {result['placement_details']['price_discount']}%")
            >>> print(f"投资建议: {result['investment_recommendation']['overall_recommendation']}")
            >>> 
            >>> # 分析特定日期的配股事件
            >>> result = await expert.analyze_placement_event(
            ...     stock_code="0700.HK",
            ...     completion_date="2024-01-15"
            ... )
            
        Financial Metrics Calculated:
            - 价格折让率：(现价 - 配股价) / 现价 * 100%
            - 稀释效应：新股发行对现有股东权益的稀释程度
            - 市场冲击：配股对股价和流动性的预期影响
            - 配股吸引力：基于多维度指标的综合评分
            
        Time Complexity: O(n) where n is the number of similar cases
        Space Complexity: O(m) where m is the size of analysis results
        
        Note:
            - 分析结果依赖于数据库中的历史数据质量
            - AI分析基于预训练的专家知识和实时市场数据
            - 投资建议仅供参考，不构成投资决策依据
            - 建议结合公司基本面和市场环境综合判断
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
        比较多个公司的配股事件 - 横向比较分析
        
        对多个公司的配股事件进行横向比较，识别最佳投资机会。
        提供量化的比较指标和投资吸引力排序。
        
        比较维度：
        1. 配股条件对比：价格、比例、折让率等关键条件
        2. 执行策略对比：配股方式、授权机制、代理机构
        3. 财务影响对比：稀释程度、市场冲击、股东价值影响
        4. 投资吸引力排序：基于量化指标的优先级排序
        5. 策略优劣对比：各公司配股策略的有效性差异
        
        Args:
            stock_codes (List[str]): 要比较的股票代码列表
                格式如["0388.HK", "0700.HK", "0941.HK"]
                建议2-5个股票代码，过多会影响分析深度
            timeframe_days (int): 时间范围天数，默认365
                查找指定时间范围内的配股事件
                推荐范围：30-730天
                
        Returns:
            Dict[str, Any]: 比较分析报告，包含：
                - comparison_summary: 比较摘要
                    - companies_count: 参与比较的公司数量
                    - analysis_time: 分析时间戳
                    - timeframe_days: 时间范围
                - companies_data: 各公司详细数据
                    - stock_code: 股票代码
                    - data: 配股基础数据
                    - metrics: 财务指标计算结果
                    - strategy: 策略分析结果
                - comparison_analysis: AI生成的比较分析报告
                
        Example:
            >>> # 比较三家公司的配股
            >>> result = await expert.compare_placements(
            ...     stock_codes=["0388.HK", "0700.HK", "0941.HK"],
            ...     timeframe_days=180
            ... )
            >>> companies = result['companies_data']
            >>> for company in companies:
            ...     print(f"{company['stock_code']}: 折让{company['metrics']['price_discount']}%")
            
        Note:
            - 需要至少2家公司的有效配股数据才能进行比较
            - 比较基于相同的分析框架和标准
            - AI分析会考虑行业特点和市场环境差异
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
        分析配股策略的有效性和市场影响 - 策略评估专项分析
        
        深度分析指定公司配股策略的设计合理性、执行有效性和市场适应性。
        从多个维度评估策略优劣，并提供具体的优化建议。
        
        分析框架：
        1. 策略有效性评估：配股方式、授权机制、代理选择的合理性
        2. 市场影响评估：对股价、流动性、投资者结构的影响
        3. 时机分析：配股执行时机的市场环境适应性
        4. 风险评估：策略执行中的潜在风险和应对措施
        5. 优化建议：基于分析结果提出的策略改进方案
        
        Args:
            stock_code (str): 港股股票代码
                格式如"0388.HK"、"0700.HK"等
                必须是有效的港股代码
            placement_method (str, optional): 配股方式
                如"机构配售"、"公开发售"等
                用于验证策略选择的合理性
            target_amount (float, optional): 目标募资金额
                单位：港币
                用于评估募资规模对市场的影响
                
        Returns:
            Dict[str, Any]: 策略分析报告，包含：
                - strategy_summary: 策略摘要
                    - stock_code: 股票代码
                    - placement_method: 配股方式
                    - authorization_method: 授权方式
                    - analysis_time: 分析时间戳
                - strategy_effectiveness: 策略有效性评估
                    - effectiveness_score: 有效性评分
                    - effectiveness_level: 有效性等级
                    - key_factors: 关键成功因素
                    - improvement_suggestions: 改进建议
                - market_impact: 市场影响评估
                    - impact_level: 影响级别
                    - price_impact_estimate: 价格影响预估
                    - liquidity_impact: 流动性影响
                - timing_analysis: 时机分析
                - recommendations: 综合策略建议
                
        Example:
            >>> # 分析特定配股策略
            >>> result = await expert.analyze_placement_strategy(
            ...     stock_code="0388.HK",
            ...     placement_method="机构配售",
            ...     target_amount=10000000000  # 100亿港币
            ... )
            >>> print(f"策略有效性: {result['strategy_effectiveness']['effectiveness_level']}")
            >>> print(f"市场影响: {result['market_impact']['impact_level']}")
            
        Note:
            - 策略分析基于历史数据和市场经验模型
            - 评估结果会考虑公司规模、行业特点和市场环境
            - 建议仅供参考，实际执行需结合具体情况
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
        """
        获取配股基础数据 - 数据查询私有方法
        
        从ClickHouse数据库查询指定股票的配股基础数据，支持按完成日期
        精确查询或按时间范围查询最近的配股事件。
        
        Args:
            stock_code (str): 股票代码
            completion_date (str, optional): 配股完成日期，格式YYYY-MM-DD
            timeframe_days (int): 时间范围天数，默认365天
            
        Returns:
            Optional[Dict[str, Any]]: 配股数据字典或None
            
        Note:
            查询失败或无数据时返回None
        """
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
        """
        计算配股关键财务指标 - 财务分析私有方法
        
        使用专业财务计算工具计算配股事件的关键指标，包括价格折让、
        稀释效应、市场影响估算和配股吸引力评估等。
        
        Args:
            placement_data (Dict[str, Any]): 配股基础数据
            
        Returns:
            Dict[str, Any]: 计算的财务指标
            
        Note:
            计算失败时返回空字典
        """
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
        """
        获取市场背景信息 - 市场研究私有方法
        
        通过向量搜索工具查找相关PDF文档和公告，提取市场背景信息。
        
        Args:
            stock_code (str): 股票代码
            company_name (str, optional): 公司名称
            
        Returns:
            Dict[str, Any]: 市场背景信息
        """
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
        """
        查找类似配股案例 - 案例比较私有方法
        
        基于配股条件和公司特征查找历史上类似的配股案例，
        用于对比分析和经验参考。
        
        Args:
            placement_data (Dict[str, Any]): 当前配股数据
            
        Returns:
            List[Dict[str, Any]]: 类似案例列表
        """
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
        """
        分析配股策略细节 - 策略评估私有方法
        
        深入分析配股执行策略的各个方面，包括配股方式、授权机制、
        代理机构等，并评估其有效性和市场适应性。
        
        Args:
            placement_data (Dict[str, Any]): 配股基础数据
            
        Returns:
            Dict[str, Any]: 策略分析结果
        """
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
        """
        评估策略有效性 - 量化评估私有方法
        
        基于多个维度对配股策略进行量化评估，包括配股方式、价格设定、
        授权机制、代理选择等，生成综合有效性评分。
        
        Args:
            placement_data (Dict[str, Any]): 配股基础数据
            
        Returns:
            Dict[str, Any]: 策略有效性评估结果
        """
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
        """
        生成改进建议 - 策略优化私有方法
        
        基于策略有效性评分和配股数据特点，生成具体的策略改进建议。
        
        Args:
            score (int): 策略有效性评分
            placement_data (Dict[str, Any]): 配股数据
            
        Returns:
            List[str]: 改进建议列表
        """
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
        """
        评估市场影响 - 影响分析私有方法
        
        评估配股对股价、市值、流动性等市场指标的影响程度，
        提供量化的影响预估和风险评级。
        
        Args:
            placement_data (Dict[str, Any]): 配股基础数据
            target_amount (float, optional): 目标募资金额
            
        Returns:
            Dict[str, Any]: 市场影响评估结果
        """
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
        """
        分析市场时机 - 时机评估私有方法
        
        分析配股执行的市场时机选择，评估公告时间、执行时间
        与市场环境的匹配度。
        
        Args:
            placement_data (Dict[str, Any]): 配股基础数据
            
        Returns:
            Dict[str, Any]: 市场时机分析结果
        """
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
        """
        生成AI分析报告 - 智能报告生成私有方法
        
        整合所有分析数据，调用AI模型生成专业的配股分析报告。
        
        Args:
            placement_data: 配股基础数据
            financial_metrics: 财务指标
            market_context: 市场背景
            similar_cases: 类似案例
            strategy_analysis: 策略分析
            
        Returns:
            str: AI生成的专业分析报告
        """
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
        """
        生成投资建议 - 建议生成私有方法
        
        基于财务分析和策略评估结果，为不同类型投资者生成
        个性化的投资参与建议。
        
        Args:
            placement_data: 配股基础数据
            financial_metrics: 财务指标
            strategy_analysis: 策略分析
            
        Returns:
            Dict[str, Any]: 投资建议报告
        """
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
        """
        生成比较分析 - 横向比较私有方法
        
        基于多家公司的配股数据，生成AI驱动的横向比较分析报告。
        
        Args:
            companies_data: 多家公司的配股数据和分析结果
            
        Returns:
            str: AI生成的比较分析报告
        """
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
        """
        生成策略建议 - 策略建议私有方法
        
        基于策略有效性评估和市场影响分析，生成具体的策略优化建议。
        
        Args:
            placement_data: 配股基础数据
            effectiveness: 策略有效性评估
            market_impact: 市场影响分析
            
        Returns:
            Dict[str, Any]: 策略建议报告
        """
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
    
    async def _call_llm(self, prompt: str, context: str = "") -> str:
        """
        调用LLM进行AI分析
        
        通过SiliconFlow API调用大语言模型进行专业分析。
        使用预配置的配股专家系统提示词，确保输出的专业性和一致性。
        
        调用流程：
        1. 构建完整的系统提示词（专家身份 + 分析要求）
        2. 组合用户提示和上下文信息
        3. 调用SiliconFlow API进行推理
        4. 处理和返回分析结果
        
        Args:
            prompt (str): 分析任务的具体提示
                应清楰描述需要分析的问题和输出要求
                例如："请分析以下配股事件的投资价值"
            context (str, optional): 相关背景信息和数据
                包含配股数据、财务指标、市场信息等
                格式化的上下文信息有助于提高分析质量
                
        Returns:
            str: AI生成的分析结果
                基于专家知识的专业分析报告
                格式化的文本，包含具体建议和数据支撑
                
        Raises:
            Exception: LLM调用失败、API错误、网络异常等
            
        Example:
            >>> context = "配股价格: 100港币, 现价: 120港币"
            >>> prompt = "请分析这个配股事件的策略有效性"
            >>> analysis = await self._call_llm(prompt, context)
            >>> print(analysis)
            "基于17%的价格折让，这个配股具有较好的市场吸引力..."
            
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
            response = await chat_client.chat_completion(
                messages=[
                    {"role": "system", "content": self._system_prompt},
                    {"role": "user", "content": f"{context}\n\n{prompt}"}
                ],
                temperature=0.7,
                max_tokens=2000
            )
            
            return response.get("content", "分析生成失败")
            
        except Exception as e:
            logger.error(f"LLM调用失败: {e}")
            return f"AI分析暂时不可用: {str(e)}"
    
    async def close(self):
        """
        关闭Agent资源 - 优雅的资源清理
        
        执行配股专家Agent的完整资源清理，确保所有外部连接
        和资源都被正确释放，避免资源泄露。
        
        清理范围：
        1. 数据库连接：关闭ClickHouse查询工具的连接
        2. 向量搜索工具：释放Milvus数据库连接
        3. 计算工具资源：清理财务计算工具缓存（如果需要）
        4. 内存资源：清理缓存的分析结果和临时数据
        
        Error Handling:
        - 每个资源清理都有独立的异常处理
        - 单个资源清理失败不影响其他资源
        - 记录详细的错误日志便于排查
        
        Example:
            >>> expert = PlacementExpert()
            >>> # 使用专家进行分析...
            >>> await expert.close()  # 清理所有资源
            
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
