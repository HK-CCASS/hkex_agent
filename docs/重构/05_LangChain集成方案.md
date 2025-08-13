# 05_LangChain集成方案.md

## LangChain/LangGraph集成架构

基于LangChain和LangGraph框架的智能Agent系统集成方案，实现专业化的港股事件分析能力。

### 技术栈选择

#### 1. 核心框架
- **LangChain**: Agent框架、工具链、提示管理
- **LangGraph**: 复杂工作流编排和状态管理
- **OpenAI GPT-4**: 主要推理引擎
- **Anthropic Claude**: 备用推理引擎
- **ChromaDB**: 本地向量知识库
- **Milvus**: 生产级向量搜索

#### 2. 支持工具
- **LangSmith**: 调试和监控
- **Weights & Biases**: 实验跟踪
- **Pydantic**: 数据验证和序列化
- **AsyncIO**: 异步处理支持

### LangChain架构集成

#### 1. 基础Agent框架

```python
# agents/base_agent.py
from langchain.agents import AgentExecutor
from langchain.agents.format_scratchpad import format_to_openai_function_messages
from langchain.agents.output_parsers import OpenAIFunctionsAgentOutputParser
from langchain.chat_models import ChatOpenAI
from langchain.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain.schema import AgentAction, AgentFinish
from langchain.tools import BaseTool
from typing import List, Dict, Any, Optional
import asyncio

class BaseExpertAgent:
    """专家Agent基类"""
    
    def __init__(self, 
                 agent_name: str,
                 domain: str,
                 tools: List[BaseTool],
                 llm_model: str = "gpt-4-turbo-preview"):
        
        self.agent_name = agent_name
        self.domain = domain
        self.tools = tools
        
        # 初始化LLM
        self.llm = ChatOpenAI(
            model=llm_model,
            temperature=0.1,
            timeout=30
        )
        
        # 创建提示模板
        self.prompt = self._create_prompt_template()
        
        # 创建Agent执行器
        self.agent_executor = self._create_agent_executor()
        
    def _create_prompt_template(self) -> ChatPromptTemplate:
        """创建提示模板"""
        
        system_message = f"""
        你是一位专业的{self.domain}专家，拥有丰富的港股市场经验。
        
        你的职责：
        1. 深度分析{self.domain}相关事件
        2. 提供专业的投资建议
        3. 识别关键风险和机会
        4. 基于历史数据进行对比分析
        
        分析原则：
        - 客观、理性、基于数据
        - 考虑市场环境和宏观因素
        - 提供可操作的投资建议
        - 明确标注分析的不确定性
        
        工具使用：
        你可以使用以下工具进行分析：
        {self._format_tools_description()}
        
        输出要求：
        - 结构化的分析报告
        - 明确的投资建议（强烈推荐/推荐/中性/不推荐/强烈不推荐）
        - 关键风险点和机会点
        - 置信度评分（1-10分）
        """
        
        return ChatPromptTemplate.from_messages([
            ("system", system_message),
            ("user", "{input}"),
            MessagesPlaceholder(variable_name="agent_scratchpad"),
        ])
    
    def _format_tools_description(self) -> str:
        """格式化工具描述"""
        descriptions = []
        for tool in self.tools:
            descriptions.append(f"- {tool.name}: {tool.description}")
        return "\n".join(descriptions)
    
    def _create_agent_executor(self) -> AgentExecutor:
        """创建Agent执行器"""
        
        # 将工具绑定到LLM
        llm_with_tools = self.llm.bind_functions(
            [tool.to_openai_function() for tool in self.tools]
        )
        
        # 创建Agent
        agent = (
            {
                "input": lambda x: x["input"],
                "agent_scratchpad": lambda x: format_to_openai_function_messages(
                    x["intermediate_steps"]
                ),
            }
            | self.prompt
            | llm_with_tools
            | OpenAIFunctionsAgentOutputParser()
        )
        
        return AgentExecutor(
            agent=agent,
            tools=self.tools,
            verbose=True,
            max_iterations=5,
            early_stopping_method="generate"
        )
    
    async def analyze(self, query: str, context: Dict[str, Any] = None) -> Dict[str, Any]:
        """执行分析"""
        try:
            # 准备输入
            agent_input = {
                "input": query,
                "context": context or {}
            }
            
            # 异步执行
            result = await self.agent_executor.ainvoke(agent_input)
            
            return {
                "agent_name": self.agent_name,
                "domain": self.domain,
                "result": result["output"],
                "intermediate_steps": result.get("intermediate_steps", []),
                "success": True
            }
            
        except Exception as e:
            return {
                "agent_name": self.agent_name,
                "domain": self.domain,
                "error": str(e),
                "success": False
            }
```

#### 2. 专业化Agent实现

```python
# agents/rights_issue_agent.py
from agents.base_agent import BaseExpertAgent
from tools.financial_tools import FinancialAnalyzer, ValuationCalculator
from tools.market_tools import MarketSentimentAnalyzer, HistoricalComparator
from tools.rights_tools import RightsIssueCalculator, DilutionAnalyzer

class RightsIssueAgent(BaseExpertAgent):
    """供股专家Agent"""
    
    def __init__(self, clickhouse_client, milvus_client):
        
        # 专业工具集
        tools = [
            FinancialAnalyzer(clickhouse_client),
            ValuationCalculator(clickhouse_client),
            MarketSentimentAnalyzer(milvus_client),
            HistoricalComparator(milvus_client),
            RightsIssueCalculator(),
            DilutionAnalyzer()
        ]
        
        super().__init__(
            agent_name="供股专家",
            domain="供股事件分析",
            tools=tools,
            llm_model="gpt-4-turbo-preview"
        )
    
    def _create_prompt_template(self):
        """重写提示模板，添加供股专业知识"""
        
        system_message = """
        你是一位资深的供股事件分析师，在港股市场有15年专业经验。

        专业领域：
        - 供股定价策略分析
        - 认购倍数和市场反应预测  
        - 稀释效应和股东权益影响评估
        - 公司财务状况和资金需求分析

        分析框架：
        1. 供股基本信息解析
           - 供股价格和折扣率
           - 供股比例和总量
           - 认购期限和重要日期

        2. 价格合理性评估
           - 相对市价折扣分析
           - 历史供股定价对比
           - 同行业供股案例比较

        3. 财务影响分析
           - 稀释效应精确计算
           - 理论除权价预测
           - 参与vs不参与收益对比

        4. 市场反应预测
           - 认购倍数预测模型
           - 短期股价波动预期
           - 机构投资者态度分析

        5. 投资建议生成
           - 参与认购建议
           - 风险收益评估
           - 最优操作策略

        输出格式要求：
        ```json
        {
            "analysis_summary": "分析摘要",
            "key_metrics": {
                "discount_rate": "折扣率",
                "dilution_effect": "稀释效应",
                "theoretical_ex_rights_price": "理论除权价"
            },
            "investment_recommendation": {
                "recommendation": "强烈推荐/推荐/中性/不推荐/强烈不推荐",
                "reasoning": "推荐理由",
                "confidence_score": "置信度(1-10)"
            },
            "risk_factors": ["风险因素列表"],
            "opportunities": ["机会点列表"]
        }
        ```
        """
        
        return ChatPromptTemplate.from_messages([
            ("system", system_message),
            ("user", "{input}"),
            MessagesPlaceholder(variable_name="agent_scratchpad"),
        ])

# agents/placement_agent.py
class PlacementAgent(BaseExpertAgent):
    """配股专家Agent"""
    
    def __init__(self, clickhouse_client, milvus_client):
        tools = [
            FinancialAnalyzer(clickhouse_client),
            InstitutionalTracker(clickhouse_client),
            FundUsageAnalyzer(),
            PlacementStrategyAnalyzer(milvus_client)
        ]
        
        super().__init__(
            agent_name="配股专家",
            domain="配股事件分析", 
            tools=tools
        )

# agents/buyback_agent.py
class BuybackAgent(BaseExpertAgent):
    """回购专家Agent"""
    
    def __init__(self, clickhouse_client, milvus_client):
        tools = [
            FinancialAnalyzer(clickhouse_client),
            BuybackMotivationAnalyzer(),
            MarketSignalInterpreter(milvus_client),
            ValueCreationCalculator()
        ]
        
        super().__init__(
            agent_name="回购专家",
            domain="股份回购分析",
            tools=tools
        )
```

#### 3. 智能工具系统

```python
# tools/financial_tools.py
from langchain.tools import BaseTool
from pydantic import Field
from typing import Dict, Any

class FinancialAnalyzer(BaseTool):
    """财务分析工具"""
    
    name: str = "financial_analyzer"
    description: str = "分析公司财务指标，包括PE、PB、ROE、负债率等关键比率"
    
    clickhouse_client: Any = Field(exclude=True)
    
    def __init__(self, clickhouse_client):
        super().__init__(clickhouse_client=clickhouse_client)
    
    def _run(self, stock_code: str, analysis_type: str = "comprehensive") -> str:
        """执行财务分析"""
        try:
            # 从ClickHouse获取财务数据
            financial_data = self.clickhouse_client.execute(f"""
                SELECT 
                    stock_code,
                    market_cap,
                    pe_ratio,
                    pb_ratio,
                    debt_ratio,
                    roe,
                    revenue_growth,
                    profit_margin
                FROM stock_financial_metrics 
                WHERE stock_code = '{stock_code}'
                ORDER BY report_date DESC 
                LIMIT 1
            """)
            
            if not financial_data:
                return f"未找到股票{stock_code}的财务数据"
            
            data = financial_data[0]
            
            # 格式化分析结果
            analysis = f"""
            股票{stock_code}财务分析：
            
            估值指标：
            - 市盈率(PE): {data['pe_ratio']:.2f}
            - 市净率(PB): {data['pb_ratio']:.2f}
            - 市值: {data['market_cap']:,.0f} 港币
            
            财务健康度：
            - 净资产收益率(ROE): {data['roe']:.1f}%
            - 负债率: {data['debt_ratio']:.1f}%
            - 净利润率: {data['profit_margin']:.1f}%
            
            成长性：
            - 营收增长率: {data['revenue_growth']:.1f}%
            """
            
            return analysis
            
        except Exception as e:
            return f"财务分析出错: {str(e)}"
    
    async def _arun(self, stock_code: str, analysis_type: str = "comprehensive") -> str:
        """异步执行"""
        return self._run(stock_code, analysis_type)

class ValuationCalculator(BaseTool):
    """估值计算工具"""
    
    name: str = "valuation_calculator"
    description: str = "计算股票估值，包括DCF、PE估值、行业对比等方法"
    
    clickhouse_client: Any = Field(exclude=True)
    
    def _run(self, stock_code: str, method: str = "peer_comparison") -> str:
        """执行估值计算"""
        try:
            if method == "peer_comparison":
                return self._peer_comparison_valuation(stock_code)
            elif method == "dcf":
                return self._dcf_valuation(stock_code)
            else:
                return "不支持的估值方法"
                
        except Exception as e:
            return f"估值计算出错: {str(e)}"
    
    def _peer_comparison_valuation(self, stock_code: str) -> str:
        """同业对比估值"""
        # 实现同业对比逻辑
        peer_data = self.clickhouse_client.execute(f"""
            WITH target_stock AS (
                SELECT industry, market_cap, pe_ratio, pb_ratio
                FROM stock_financial_metrics 
                WHERE stock_code = '{stock_code}'
            ),
            industry_avg AS (
                SELECT 
                    AVG(pe_ratio) as avg_pe,
                    AVG(pb_ratio) as avg_pb,
                    COUNT(*) as peer_count
                FROM stock_financial_metrics s
                JOIN target_stock t ON s.industry = t.industry
                WHERE s.stock_code != '{stock_code}'
                AND s.market_cap BETWEEN t.market_cap * 0.5 AND t.market_cap * 2
            )
            SELECT 
                t.pe_ratio,
                t.pb_ratio,
                i.avg_pe,
                i.avg_pb,
                i.peer_count
            FROM target_stock t, industry_avg i
        """)
        
        if peer_data:
            data = peer_data[0]
            pe_premium = (data['pe_ratio'] - data['avg_pe']) / data['avg_pe'] * 100
            pb_premium = (data['pb_ratio'] - data['avg_pb']) / data['avg_pb'] * 100
            
            return f"""
            {stock_code} 同业估值对比：
            
            PE估值：
            - 当前PE: {data['pe_ratio']:.2f}
            - 行业平均PE: {data['avg_pe']:.2f}  
            - 溢价率: {pe_premium:+.1f}%
            
            PB估值：
            - 当前PB: {data['pb_ratio']:.2f}
            - 行业平均PB: {data['avg_pb']:.2f}
            - 溢价率: {pb_premium:+.1f}%
            
            对比样本: {data['peer_count']} 家同业公司
            """
        
        return "无法获取同业对比数据"

class RightsIssueCalculator(BaseTool):
    """供股计算工具"""
    
    name: str = "rights_calculator"
    description: str = "计算供股相关指标，包括理论除权价、稀释效应、认购收益等"
    
    def _run(self, 
            current_price: float,
            rights_price: float, 
            rights_ratio: str,
            shares_outstanding: int) -> str:
        """计算供股指标"""
        
        try:
            # 解析供股比例
            ratio_parts = rights_ratio.split(':')
            if len(ratio_parts) != 2:
                return "无效的供股比例格式，应为 '数字:数字'"
            
            rights_shares = int(ratio_parts[0])
            existing_shares = int(ratio_parts[1])
            
            # 计算理论除权价
            total_value = (existing_shares * current_price + rights_shares * rights_price)
            total_shares = existing_shares + rights_shares
            theoretical_ex_rights_price = total_value / total_shares
            
            # 计算折扣率
            discount_rate = (current_price - rights_price) / current_price * 100
            
            # 计算稀释效应
            new_shares_issued = shares_outstanding * rights_shares / existing_shares
            dilution_effect = new_shares_issued / (shares_outstanding + new_shares_issued) * 100
            
            # 计算参与供股的收益
            participation_gain = (theoretical_ex_rights_price - rights_price) / rights_price * 100
            
            return f"""
            供股计算结果：
            
            基本信息：
            - 当前股价: {current_price:.2f} 港币
            - 供股价: {rights_price:.2f} 港币  
            - 供股比例: {rights_ratio}
            - 折扣率: {discount_rate:.1f}%
            
            除权影响：
            - 理论除权价: {theoretical_ex_rights_price:.2f} 港币
            - 除权跌幅: {(current_price - theoretical_ex_rights_price) / current_price * 100:.1f}%
            
            稀释效应：
            - 新增股份: {new_shares_issued:,.0f} 股
            - 稀释比例: {dilution_effect:.1f}%
            
            参与收益：
            - 认购收益率: {participation_gain:.1f}%
            - 每股收益: {theoretical_ex_rights_price - rights_price:.2f} 港币
            """
            
        except Exception as e:
            return f"供股计算出错: {str(e)}"
```

### LangGraph工作流编排

#### 1. 智能分析工作流

```python
# workflows/analysis_workflow.py
from langgraph import StateGraph, END
from langgraph.graph import Graph
from typing import Dict, List, Any, TypedDict
import asyncio

class AnalysisState(TypedDict):
    """分析状态定义"""
    query: str
    stock_code: str
    event_type: str
    market_data: Dict[str, Any]
    expert_results: Dict[str, Any]
    final_recommendation: Dict[str, Any]
    confidence_scores: Dict[str, float]
    analysis_complete: bool

class HKEXAnalysisWorkflow:
    """港股分析工作流"""
    
    def __init__(self, agents_manager):
        self.agents = agents_manager
        self.workflow = self._create_workflow()
    
    def _create_workflow(self) -> Graph:
        """创建分析工作流"""
        
        workflow = StateGraph(AnalysisState)
        
        # 添加节点
        workflow.add_node("coordinator", self.coordinator_node)
        workflow.add_node("data_collector", self.data_collection_node)
        workflow.add_node("rights_expert", self.rights_analysis_node)
        workflow.add_node("placement_expert", self.placement_analysis_node)
        workflow.add_node("buyback_expert", self.buyback_analysis_node)
        workflow.add_node("market_expert", self.market_analysis_node)
        workflow.add_node("summary_expert", self.summary_analysis_node)
        workflow.add_node("quality_control", self.quality_control_node)
        
        # 定义工作流路径
        workflow.set_entry_point("coordinator")
        
        # 协调器路由逻辑
        workflow.add_conditional_edges(
            "coordinator",
            self.route_to_experts,
            {
                "rights_issue": "data_collector",
                "placement": "data_collector", 
                "buyback": "data_collector",
                "comprehensive": "data_collector"
            }
        )
        
        # 数据收集后的专家分析
        workflow.add_edge("data_collector", "rights_expert")
        workflow.add_edge("data_collector", "placement_expert")
        workflow.add_edge("data_collector", "buyback_expert")
        workflow.add_edge("data_collector", "market_expert")
        
        # 专家分析汇总
        workflow.add_edge("rights_expert", "summary_expert")
        workflow.add_edge("placement_expert", "summary_expert") 
        workflow.add_edge("buyback_expert", "summary_expert")
        workflow.add_edge("market_expert", "summary_expert")
        
        # 质量控制
        workflow.add_edge("summary_expert", "quality_control")
        workflow.add_edge("quality_control", END)
        
        return workflow.compile()
    
    async def coordinator_node(self, state: AnalysisState) -> AnalysisState:
        """协调器节点"""
        
        # 解析用户查询
        query_analysis = await self._analyze_query(state["query"])
        
        # 提取股票代码和事件类型
        state["stock_code"] = query_analysis.get("stock_code", "")
        state["event_type"] = query_analysis.get("event_type", "comprehensive")
        
        return state
    
    async def data_collection_node(self, state: AnalysisState) -> AnalysisState:
        """数据收集节点"""
        
        stock_code = state["stock_code"]
        
        # 并行收集多源数据
        data_tasks = [
            self._collect_financial_data(stock_code),
            self._collect_market_data(stock_code),
            self._collect_event_data(stock_code, state["event_type"]),
            self._collect_historical_data(stock_code)
        ]
        
        results = await asyncio.gather(*data_tasks)
        
        state["market_data"] = {
            "financial": results[0],
            "market": results[1],
            "events": results[2],
            "historical": results[3]
        }
        
        return state
    
    async def rights_analysis_node(self, state: AnalysisState) -> AnalysisState:
        """供股专家分析节点"""
        
        if state["event_type"] in ["rights_issue", "comprehensive"]:
            
            # 构建分析查询
            analysis_query = f"""
            请分析股票{state['stock_code']}的供股事件。
            
            市场数据：
            {state['market_data']}
            
            重点分析：
            1. 供股价格合理性
            2. 对股东权益的影响
            3. 市场反应预测
            4. 投资建议
            """
            
            # 调用供股专家Agent
            result = await self.agents.rights_agent.analyze(
                query=analysis_query,
                context=state["market_data"]
            )
            
            state["expert_results"]["rights_expert"] = result
        
        return state
    
    async def placement_analysis_node(self, state: AnalysisState) -> AnalysisState:
        """配股专家分析节点"""
        
        if state["event_type"] in ["placement", "comprehensive"]:
            
            analysis_query = f"""
            请分析股票{state['stock_code']}的配股事件。
            
            重点分析：
            1. 配股策略评估
            2. 机构投资者反应
            3. 资金用途合理性
            4. 稀释效应计算
            """
            
            result = await self.agents.placement_agent.analyze(
                query=analysis_query,
                context=state["market_data"]
            )
            
            state["expert_results"]["placement_expert"] = result
        
        return state
    
    async def buyback_analysis_node(self, state: AnalysisState) -> AnalysisState:
        """回购专家分析节点"""
        
        if state["event_type"] in ["buyback", "comprehensive"]:
            
            analysis_query = f"""
            请分析股票{state['stock_code']}的回购事件。
            
            重点分析：
            1. 回购动机分析
            2. 回购规模合理性
            3. 市场信号解读
            4. 价值创造评估
            """
            
            result = await self.agents.buyback_agent.analyze(
                query=analysis_query,
                context=state["market_data"]
            )
            
            state["expert_results"]["buyback_expert"] = result
        
        return state
    
    async def market_analysis_node(self, state: AnalysisState) -> AnalysisState:
        """市场专家分析节点"""
        
        analysis_query = f"""
        请分析股票{state['stock_code']}的市场环境和趋势。
        
        重点分析：
        1. 行业趋势分析
        2. 市场情绪评估
        3. 技术面分析
        4. 宏观环境影响
        """
        
        result = await self.agents.market_agent.analyze(
            query=analysis_query,
            context=state["market_data"]
        )
        
        state["expert_results"]["market_expert"] = result
        
        return state
    
    async def summary_analysis_node(self, state: AnalysisState) -> AnalysisState:
        """汇总专家分析节点"""
        
        # 等待所有专家分析完成
        while len(state["expert_results"]) < self._get_expected_expert_count(state["event_type"]):
            await asyncio.sleep(0.1)
        
        # 汇总分析
        summary_query = f"""
        请基于以下专家分析结果，给出综合投资建议：
        
        专家分析结果：
        {state['expert_results']}
        
        请整合分析：
        1. 专家意见一致性和分歧点
        2. 综合风险评估
        3. 投资机会识别
        4. 最终投资建议
        5. 操作策略建议
        """
        
        result = await self.agents.summary_agent.analyze(
            query=summary_query,
            context={
                "expert_results": state["expert_results"],
                "market_data": state["market_data"]
            }
        )
        
        state["final_recommendation"] = result
        
        return state
    
    async def quality_control_node(self, state: AnalysisState) -> AnalysisState:
        """质量控制节点"""
        
        # 质量评估
        quality_scores = await self._evaluate_analysis_quality(state)
        
        # 如果质量不达标，标记需要重新分析
        if quality_scores["overall_quality"] < 0.7:
            state["analysis_complete"] = False
            # 可以触发重新分析流程
        else:
            state["analysis_complete"] = True
        
        state["confidence_scores"] = quality_scores
        
        return state
    
    def route_to_experts(self, state: AnalysisState) -> str:
        """路由到专家"""
        event_type = state.get("event_type", "comprehensive")
        
        if event_type in ["rights_issue", "placement", "buyback"]:
            return event_type
        else:
            return "comprehensive"
    
    async def _analyze_query(self, query: str) -> Dict[str, Any]:
        """分析用户查询"""
        # 使用NLP提取股票代码和事件类型
        # 这里简化处理
        
        import re
        
        # 提取股票代码
        stock_pattern = r'\b(\d{5})\b'
        stock_match = re.search(stock_pattern, query)
        stock_code = stock_match.group(1) if stock_match else ""
        
        # 识别事件类型
        if "供股" in query:
            event_type = "rights_issue"
        elif "配股" in query:
            event_type = "placement"
        elif "回购" in query:
            event_type = "buyback"
        else:
            event_type = "comprehensive"
        
        return {
            "stock_code": stock_code,
            "event_type": event_type
        }
    
    async def run_analysis(self, query: str) -> Dict[str, Any]:
        """运行分析工作流"""
        
        initial_state = AnalysisState(
            query=query,
            stock_code="",
            event_type="",
            market_data={},
            expert_results={},
            final_recommendation={},
            confidence_scores={},
            analysis_complete=False
        )
        
        # 执行工作流
        final_state = await self.workflow.ainvoke(initial_state)
        
        return {
            "analysis_id": f"analysis_{int(time.time())}",
            "query": query,
            "stock_code": final_state["stock_code"],
            "event_type": final_state["event_type"],
            "expert_results": final_state["expert_results"],
            "final_recommendation": final_state["final_recommendation"],
            "confidence_scores": final_state["confidence_scores"],
            "analysis_complete": final_state["analysis_complete"]
        }
```

#### 2. 工作流监控和调试

```python
# monitoring/workflow_monitor.py
from langsmith import Client
import json
from datetime import datetime

class WorkflowMonitor:
    """工作流监控器"""
    
    def __init__(self):
        self.langsmith_client = Client()
        self.metrics = {
            "total_analyses": 0,
            "successful_analyses": 0,
            "average_duration": 0,
            "expert_performance": {}
        }
    
    def track_workflow_execution(self, workflow_run):
        """跟踪工作流执行"""
        
        # 记录到LangSmith
        self.langsmith_client.create_run(
            name="hkex_analysis_workflow",
            inputs={"query": workflow_run["query"]},
            outputs=workflow_run["final_recommendation"],
            run_type="chain"
        )
        
        # 更新本地指标
        self.metrics["total_analyses"] += 1
        if workflow_run["analysis_complete"]:
            self.metrics["successful_analyses"] += 1
        
        # 记录专家性能
        for expert, result in workflow_run["expert_results"].items():
            if expert not in self.metrics["expert_performance"]:
                self.metrics["expert_performance"][expert] = {
                    "total_calls": 0,
                    "successful_calls": 0,
                    "average_confidence": 0
                }
            
            expert_metrics = self.metrics["expert_performance"][expert]
            expert_metrics["total_calls"] += 1
            
            if result.get("success", False):
                expert_metrics["successful_calls"] += 1
    
    def get_performance_report(self) -> dict:
        """生成性能报告"""
        
        success_rate = (self.metrics["successful_analyses"] / 
                       self.metrics["total_analyses"] * 100 
                       if self.metrics["total_analyses"] > 0 else 0)
        
        return {
            "overall_metrics": {
                "total_analyses": self.metrics["total_analyses"],
                "success_rate": f"{success_rate:.1f}%",
                "average_duration": f"{self.metrics['average_duration']:.2f}s"
            },
            "expert_performance": self.metrics["expert_performance"],
            "generated_at": datetime.now().isoformat()
        }
```

### 知识库和向量搜索集成

#### 3. 智能知识库

```python
# knowledge/expert_kb.py
from langchain.vectorstores import Milvus
from langchain.embeddings import OpenAIEmbeddings
from langchain.document_loaders import DirectoryLoader
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain.schema import Document

class ExpertKnowledgeBase:
    """专家知识库"""
    
    def __init__(self, milvus_client):
        self.milvus_client = milvus_client
        self.embeddings = OpenAIEmbeddings(model="text-embedding-3-large")
        
        # 创建不同领域的向量存储
        self.knowledge_stores = {
            "rights_issue": self._create_vector_store("rights_issue_kb"),
            "placement": self._create_vector_store("placement_kb"),
            "buyback": self._create_vector_store("buyback_kb"),
            "market_analysis": self._create_vector_store("market_analysis_kb")
        }
    
    def _create_vector_store(self, collection_name: str):
        """创建向量存储"""
        return Milvus(
            embedding_function=self.embeddings,
            collection_name=collection_name,
            connection_args={
                "host": "localhost",
                "port": "19530"
            }
        )
    
    async def retrieve_expert_knowledge(self, domain: str, query: str, k: int = 5) -> List[Document]:
        """检索专家知识"""
        
        if domain not in self.knowledge_stores:
            return []
        
        vector_store = self.knowledge_stores[domain]
        
        # 相似性搜索
        results = await vector_store.asimilarity_search(
            query=query,
            k=k
        )
        
        return results
    
    async def add_case_study(self, domain: str, case_data: dict):
        """添加案例研究"""
        
        # 构建案例文档
        case_text = f"""
        案例：{case_data['title']}
        股票代码：{case_data['stock_code']}
        事件类型：{case_data['event_type']}
        时间：{case_data['date']}
        
        事件详情：
        {case_data['details']}
        
        市场反应：
        {case_data['market_reaction']}
        
        分析总结：
        {case_data['analysis']}
        
        经验教训：
        {case_data['lessons_learned']}
        """
        
        document = Document(
            page_content=case_text,
            metadata={
                "stock_code": case_data['stock_code'],
                "event_type": case_data['event_type'],
                "date": case_data['date'],
                "outcome": case_data.get('outcome', 'unknown')
            }
        )
        
        # 添加到知识库
        if domain in self.knowledge_stores:
            await self.knowledge_stores[domain].aadd_documents([document])
    
    def build_knowledge_base_from_files(self, domain: str, docs_directory: str):
        """从文件构建知识库"""
        
        # 加载文档
        loader = DirectoryLoader(docs_directory, glob="**/*.md")
        documents = loader.load()
        
        # 文本分割
        text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=1000,
            chunk_overlap=200
        )
        
        splits = text_splitter.split_documents(documents)
        
        # 添加到向量存储
        if domain in self.knowledge_stores:
            self.knowledge_stores[domain].add_documents(splits)
```

这个LangChain/LangGraph集成方案提供了完整的多Agent智能分析框架，包括专业化Agent实现、智能工作流编排、知识库集成和监控系统，能够构建专业级的港股事件分析平台。 