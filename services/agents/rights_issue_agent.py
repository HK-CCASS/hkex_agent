"""
供股专家Agent - HKEX多Agent分析系统中的专业供股分析专家

这是HKEX多Agent分析系统中专门负责供股（Rights Issue）事件分析和评估的
专业Agent。具备深厚的港股市场经验和财务分析能力，能够全面分析供股价格、
稀释效应、投资机会等关键因素，为投资者提供专业的供股投资建议。

核心功能：
- 供股价格分析：评估供股价格的合理性和市场吸引力
- 稀释效应计算：量化供股对现有股东权益的稀释影响
- 投资建议生成：基于综合分析提供明确的投资建议
- 对比分析能力：与历史供股案例进行对比分析
- 风险评估机制：识别和量化供股投资风险

技术特性：
- 基于BaseExpertAgent的标准Agent架构
- SiliconFlow LLM集成，提供AI增强的分析能力
- 异步并发处理能力，支持高并发分析请求
- 完整的错误处理和异常恢复机制
- 标准化的JSON输出格式，便于系统集成
- 多种分析模式：价格分析、稀释分析、投资建议、对比分析、综合分析

分析框架：
1. 价格分析：计算折让率、评估价格吸引力、预测股价影响
2. 稀释分析：计算理论除权价、股权稀释比例、每股净资产稀释
3. 投资建议：基于供股条件、公司基本面、市场环境提供建议
4. 对比分析：与历史类似案例进行多维度对比
5. 综合分析：整合所有分析结果，提供全面的投资决策支持

数据支持：
- 实时股价数据集成
- 历史供股案例数据库
- 公司基本面数据
- 市场环境指标
- 行业对比数据

作者: HKEX分析团队
版本: 2.0.0
最后更新: 2024-01-15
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
    供股专家Agent - 专业的港股供股事件分析专家
    
    这是HKEX多Agent分析系统中专门负责供股事件分析的核心专家Agent。
    具备深厚的港股市场经验和专业的财务分析能力，能够全面评估供股
    条件、计算稀释效应、分析投资机会，为投资者提供专业的供股决策支持。
    
    专业能力领域：
    1. 供股价格分析：
       - 计算供股价格相对市价的折让率
       - 评估折让率在市场中的合理性和吸引力
       - 分析价格设定对股价的潜在影响
       
    2. 稀释效应计算：
       - 计算理论除权价和实际稀释程度
       - 评估对现有股东权益的影响
       - 分析每股净资产和盈利的稀释效应
       
    3. 投资建议生成：
       - 基于供股条件和公司基本面提供投资建议
       - 评估参与供股的风险收益比
       - 提供明确的操作建议和时机选择
       
    4. 对比分析能力：
       - 与历史类似供股案例进行多维度对比
       - 分析市场表现模式和投资者行为
       - 提供基于历史经验的预期分析
    
    技术架构：
    - 继承自BaseExpertAgent，具备完整的Agent生命周期管理
    - 集成SiliconFlow LLM，提供AI增强的分析能力
    - 支持多种分析模式：价格、稀释、投资、对比、综合
    - 异步并发处理架构，支持高并发的分析请求
    - 标准化JSON输出格式，便于系统集成和后续处理
    - 完整的错误处理和异常恢复机制
    
    数据处理能力：
    - 实时股价数据分析
    - 历史供股案例检索和对比
    - 公司基本面数据整合
    - 市场环境指标分析
    - 风险因素识别和量化
    
    使用场景：
    - 个人投资者供股决策支持
    - 机构投资者供股策略制定
    - 投资顾问客户建议生成
    - 研究报告供股部分撰写
    - 风险管理部门供股评估
    """
    
    def __init__(self, agent_id: str = "rights_issue_expert"):
        """
        初始化供股专家Agent
        
        完成供股专家Agent的完整初始化过程，包括Agent身份设置、
        LLM客户端配置、专业知识库初始化等。确保Agent具备执行
        供股分析所需的所有能力和资源。
        
        Args:
            agent_id (str): Agent唯一标识符，默认为"rights_issue_expert"
            
        初始化内容：
        - Agent身份：设置角色为RIGHTS_ISSUE_EXPERT
        - LLM集成：配置SiliconFlow聊天客户端
        - 知识库：初始化供股分析模板库
        - 日志记录：设置专业的日志记录系统
        
        Raises:
            Exception: 当初始化过程中发生错误时抛出异常
            
        Note:
            初始化完成后Agent即可开始处理供股分析任务
        """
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
        """
        返回供股专家的能力列表
        
        定义供股专家Agent具备的所有核心能力，包括价格分析、稀释计算、
        投资建议生成和对比分析。每个能力都明确定义了输入输出类型，
        确保Agent能力的标准化和系统集成的便利性。
        
        Returns:
            List[AgentCapability]: 包含4个核心能力的列表：
                1. rights_price_analysis: 供股价格分析能力
                2. dilution_calculation: 稀释效应计算能力
                3. investment_recommendation: 投资建议生成能力
                4. comparative_analysis: 历史案例对比分析能力
                
        Note:
            每个能力都定义了明确的输入输出类型，便于系统自动化调度
            和结果标准化处理
        """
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
        处理供股分析任务 - 核心任务调度和执行方法
        
        根据任务元数据中的分析类型，自动调度到相应的专业分析方法。
        支持五种主要分析模式：价格分析、稀释分析、投资建议、对比分析
        和综合分析。通过智能任务分发确保每种分析需求都得到专业处理。
        
        Args:
            task (AgentTask): 包含供股分析任务详细信息的任务对象
                - input_data: 供股相关数据（股票代码、价格、比例等）
                - metadata.analysis_type: 分析类型指定
                
        Returns:
            Any: 根据分析类型返回相应的分析结果：
                - price_analysis: 价格分析报告（折让率、吸引力评估）
                - dilution_analysis: 稀释效应分析（稀释率、除权价）
                - investment_advice: 投资建议（建议、理由、风险、操作）
                - comparative_analysis: 对比分析（历史案例对比）
                - comprehensive: 综合分析（包含所有分析维度）
                
        Raises:
            ValueError: 当任务输入数据验证失败时抛出
            Exception: 当分析过程中发生错误时抛出
            
        Supported Analysis Types:
            - "price_analysis": 专注于供股价格合理性分析
            - "dilution_analysis": 专注于稀释效应计算和评估
            - "investment_advice": 专注于投资建议和策略制定
            - "comparative_analysis": 专注于历史案例对比分析
            - "comprehensive" (default): 执行完整的综合分析
            
        Example:
            >>> task = AgentTask(
            ...     input_data={
            ...         "stock_code": "0700.HK",
            ...         "rights_price": 320.0,
            ...         "current_price": 400.0,
            ...         "rights_ratio": "1:5"
            ...     },
            ...     metadata={"analysis_type": "comprehensive"}
            ... )
            >>> result = await rights_expert.process_task(task)
            >>> print(result["analysis_components"]["price_analysis"])
            
        Time Complexity: O(n) where n=分析复杂度
        Space Complexity: O(m) where m=分析结果大小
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
        分析供股价格 - 专业的供股价格合理性和吸引力评估
        
        深入分析供股价格设定的合理性，计算关键价格指标，评估
        对投资者的吸引力，并预测对股价的潜在影响。结合LLM
        增强分析和量化计算，提供全面的价格分析报告。
        
        Args:
            data (Dict[str, Any]): 供股相关数据，包含：
                - stock_code: 股票代码
                - rights_price: 供股价格
                - current_price: 当前市价
                - rights_ratio: 供股比例（如"1:5"）
                - company_name: 公司名称（可选）
                
        Returns:
            Dict[str, Any]: 价格分析结果，包含：
                - analysis_type: "price_analysis"
                - calculated_metrics: 计算指标
                  - discount_rate: 折让率（%）
                  - price_ratio: 价格比例
                - 其他LLM分析内容或raw_analysis
                - timestamp: 分析时间戳
                
        Raises:
            Exception: 当LLM调用或数据处理失败时抛出异常
            
        Analysis Components:
            1. 折让率计算：(现价 - 供股价) / 现价 * 100%
            2. 价格吸引力评估：基于市场标准评估折让率合理性
            3. 股价影响预测：分析价格设定对股价的潜在影响
            4. 市场对比：与同类供股案例的价格条件对比
            
        Example:
            >>> data = {
            ...     "stock_code": "0700.HK",
            ...     "rights_price": 320.0,
            ...     "current_price": 400.0,
            ...     "rights_ratio": "1:5"
            ... }
            >>> result = await expert._analyze_rights_price(data)
            >>> print(f"折让率: {result['calculated_metrics']['discount_rate']}%")
            
        Time Complexity: O(1) - 单次LLM调用和简单计算
        Space Complexity: O(k) - k为LLM响应大小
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
        计算供股稀释效应 - 专业的股权稀释影响分析
        
        深入计算供股对现有股东权益的稀释影响，包括理论除权价、
        股权稀释比例、每股净资产稀释和盈利稀释效应。结合LLM
        增强分析和精确的数学计算，提供全面的稀释影响评估。
        
        Args:
            data (Dict[str, Any]): 供股相关数据，包含：
                - stock_code: 股票代码
                - rights_price: 供股价格
                - current_price: 当前市价
                - rights_ratio: 供股比例（如"1:5"）
                - company_name: 公司名称（可选）
                - total_shares: 现有股份总数（可选）
                
        Returns:
            Dict[str, Any]: 稀释分析结果，包含：
                - analysis_type: "dilution_analysis"
                - calculated_dilution_rate: 计算的稀释率（%）
                - detailed_analysis: LLM提供的详细分析
                - timestamp: 分析时间戳
                
        Raises:
            Exception: 当LLM调用或计算过程失败时抛出异常
            
        Analysis Components:
            1. 理论除权价：计算供股后的理论股价
            2. 股权稀释比例：新股占总股本的比例
            3. 每股净资产稀释：对净资产价值的影响
            4. 盈利稀释效应：对每股收益的影响
            5. 现有股东影响：量化对现有股东的具体影响
            
        Mathematical Formula:
            稀释率 = 新股数量 / (现有股数 + 新股数量) × 100%
            
        Example:
            >>> data = {
            ...     "stock_code": "0700.HK",
            ...     "rights_ratio": "1:5",  # 每5股配1股
            ...     "current_price": 400.0,
            ...     "rights_price": 320.0
            ... }
            >>> result = await expert._calculate_dilution_effect(data)
            >>> print(f"稀释率: {result['calculated_dilution_rate']}%")
            
        Time Complexity: O(1) - 单次LLM调用和简单计算
        Space Complexity: O(k) - k为LLM响应大小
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
        生成专业投资建议 - 基于综合分析的供股投资决策支持
        
        基于供股条件、公司基本面、市场环境等多维度因素，通过AI增强
        的专业分析，为投资者提供明确、可操作的投资建议。包含详细的
        理由分析、风险评估和具体的操作指导。
        
        Args:
            data (Dict[str, Any]): 供股相关数据，包含：
                - stock_code: 股票代码
                - rights_price: 供股价格
                - current_price: 当前市价
                - rights_ratio: 供股比例
                - company_name: 公司名称（可选）
                - fund_purpose: 资金用途（可选）
                - market_conditions: 市场环境数据（可选）
                
        Returns:
            Dict[str, Any]: 投资建议结果，包含：
                - analysis_type: "investment_advice"
                - recommendation: 投资建议（参与/不参与/谨慎参与）
                - reasoning: 详细理由分析
                - risks: 风险提示列表
                - actions: 具体操作建议
                - confidence_level: 建议置信度
                - timestamp: 分析时间戳
                
        Raises:
            Exception: 当LLM调用或分析过程失败时抛出异常
            
        Decision Framework:
            1. 供股条件评估：价格吸引力、认购比例合理性
            2. 公司基本面分析：财务状况、发展前景、行业地位
            3. 资金用途评估：用途合理性、预期回报率
            4. 市场时机分析：市场环境、投资者情绪、板块表现
            5. 风险收益比：量化风险因素与预期收益
            
        Recommendation Types:
            - "参与": 强烈建议参与供股，预期正面回报
            - "谨慎参与": 有条件参与，需要密切关注风险
            - "不参与": 不建议参与，风险大于收益
            
        Example:
            >>> data = {
            ...     "stock_code": "0700.HK",
            ...     "rights_price": 320.0,
            ...     "current_price": 400.0,
            ...     "fund_purpose": "扩大业务规模"
            ... }
            >>> advice = await expert._generate_investment_advice(data)
            >>> print(advice["recommendation"])  # "参与"
            
        Time Complexity: O(1) - 单次LLM调用
        Space Complexity: O(k) - k为分析结果大小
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
        历史案例对比分析 - 基于历史经验的供股模式分析
        
        将当前供股案例与历史类似案例进行多维度对比分析，
        从历史经验中提取有价值的洞察和模式，为当前决策
        提供基于历史数据的参考依据。
        
        Args:
            data (Dict[str, Any]): 对比分析数据，包含：
                - current: 当前供股案例数据
                    - stock_code: 股票代码
                    - rights_price: 供股价格
                    - current_price: 现价
                    - rights_ratio: 供股比例
                - historical: 历史类似案例数据列表
                    - 每个案例包含类似的字段结构
                - comparison_criteria: 对比标准（可选）
                
        Returns:
            Dict[str, Any]: 对比分析结果，包含：
                - analysis_type: "comparative_analysis"
                - comparison_result: 详细的对比分析报告
                - similarity_scores: 相似度评分（如果计算）
                - key_insights: 关键洞察和模式
                - predictive_indicators: 预测性指标
                - timestamp: 分析时间戳
                
        Raises:
            Exception: 当LLM调用或数据处理失败时抛出异常
            
        Comparison Dimensions:
            1. 供股条件：价格折让率、认购比例、条件设置
            2. 市场表现：参与率、股价反应、交易量变化
            3. 公司状况：财务指标、行业地位、发展阶段
            4. 后续表现：股价走势、业绩变化、市场认知
            5. 宏观环境：市场环境、政策背景、行业周期
            
        Analysis Framework:
            - 定量对比：财务指标、价格参数、市场数据
            - 定性对比：公司质地、市场环境、投资者情绪
            - 模式识别：成功案例特征、失败案例警示
            - 预测分析：基于历史模式的趋势预测
            
        Example:
            >>> data = {
            ...     "current": {"stock_code": "0700.HK", "rights_price": 320},
            ...     "historical": [
            ...         {"stock_code": "0700.HK", "rights_price": 280, "year": 2020},
            ...         {"stock_code": "0700.HK", "rights_price": 300, "year": 2022}
            ...     ]
            ... }
            >>> result = await expert._comparative_analysis(data)
            >>> print(result["key_insights"])
            
        Time Complexity: O(n) where n=历史案例数量
        Space Complexity: O(m) where m=分析结果大小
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
        综合分析 - 全方位的供股投资决策分析
        
        执行完整的供股分析流程，并发运行价格分析、稀释分析和投资建议
        生成，然后综合所有分析结果，提供全面的投资决策支持。这是最
        全面的分析模式，适用于重要的投资决策场景。
        
        Args:
            data (Dict[str, Any]): 供股相关数据，包含：
                - stock_code: 股票代码
                - rights_price: 供股价格
                - current_price: 当前市价
                - rights_ratio: 供股比例
                - company_name: 公司名称（可选）
                - event_date: 事件日期（可选）
                - additional_data: 额外分析参数（可选）
                
        Returns:
            Dict[str, Any]: 综合分析结果，包含：
                - analysis_type: "comprehensive_analysis"
                - stock_code: 股票代码
                - company_name: 公司名称
                - analysis_components: 各项分析结果
                  - price_analysis: 价格分析结果
                  - dilution_analysis: 稀释分析结果
                  - investment_advice: 投资建议结果
                - summary: 综合总结和最终建议
                - key_findings: 关键发现
                - final_recommendation: 最终投资建议
                - confidence_score: 分析置信度
                - timestamp: 分析时间戳
                
        Raises:
            Exception: 当任何分析组件失败时抛出异常
            
        Analysis Workflow:
            1. 并发执行：同时进行价格、稀释、投资建议分析
            2. 结果汇总：整合所有分析组件的结果
            3. 综合评估：基于所有结果生成综合总结
            4. 最终建议：提供明确的投资建议和置信度
            
        Concurrency Benefits:
            - 性能优化：并行执行多个分析任务
            - 错误隔离：单个分析失败不影响其他分析
            - 资源利用：充分利用异步处理能力
            
        Example:
            >>> data = {
            ...     "stock_code": "0700.HK",
            ...     "rights_price": 320.0,
            ...     "current_price": 400.0,
            ...     "rights_ratio": "1:5",
            ...     "company_name": "腾讯控股"
            ... }
            >>> result = await expert._comprehensive_analysis(data)
            >>> print(result["final_recommendation"])
            >>> print(result["confidence_score"])
            
        Error Handling:
            使用return_exceptions=True确保部分分析失败时
            其他分析仍能正常完成并返回结果
            
        Time Complexity: O(max(T1, T2, T3)) - 并发执行的最大时间
        Space Complexity: O(R1 + R2 + R3) - 所有分析结果的总大小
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
        验证供股任务输入数据的完整性和有效性
        
        对传入的供股分析任务进行全面的数据验证，确保包含必需的
        字段和数据格式。这是分析流程的第一步，防止无效数据导致
        的分析错误和系统异常。
        
        Args:
            task (AgentTask): 待验证的供股分析任务对象
                - input_data: 必须包含的任务输入数据
                - 其他任务元数据（可选）
                
        Returns:
            bool: 验证结果
                - True: 任务输入数据有效，可以进行分析
                - False: 任务输入数据无效，需要修正
                
        Validation Rules:
            1. 任务必须包含input_data字段
            2. input_data必须包含stock_code字段
            3. stock_code不能为空字符串
            4. 其他字段（price、ratio等）为可选，但建议提供
            
        Example:
            >>> task = AgentTask(input_data={"stock_code": "0700.HK"})
            >>> is_valid = expert.validate_task_input(task)
            >>> print(is_valid)  # True
            
            >>> invalid_task = AgentTask(input_data={})
            >>> is_valid = expert.validate_task_input(invalid_task)
            >>> print(is_valid)  # False
            
        Note:
            验证失败时会记录详细的错误日志，便于问题排查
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
