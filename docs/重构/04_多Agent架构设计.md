# 04_多Agent架构设计.md

## 多Agent智能分析系统设计

基于LangChain/LangGraph框架的多Agent协作系统，构建港股事件专家分析平台。

### 设计理念

#### 1. 专业化分工
- **领域专精**：每个Agent专注特定业务领域
- **深度分析**：基于大模型的专业级分析能力
- **经验积累**：持续学习和优化分析策略

#### 2. 协作决策
- **多维视角**：不同专家提供不同分析角度
- **综合判断**：汇总Agent整合多方意见
- **一致性检查**：避免分析结果冲突

#### 3. 可扩展性
- **模块化设计**：新Agent可快速接入
- **标准接口**：统一的Agent通信协议
- **工具复用**：共享基础分析工具

### Agent专家系统架构

#### 1. 协调器Agent (Coordinator Agent)

```python
class CoordinatorAgent:
    """协调器Agent - 总控制中心"""
    
    role = "系统协调器"
    responsibilities = [
        "接收用户查询请求",
        "分析请求类型和复杂度", 
        "路由到相应专家Agent",
        "协调多Agent协作",
        "整合最终分析结果"
    ]
    
    capabilities = {
        "query_analysis": "查询意图识别",
        "task_routing": "任务路由分发", 
        "result_integration": "结果整合",
        "quality_control": "质量控制"
    }
```

**核心功能：**
- 🎯 **智能路由**：根据查询内容路由到合适的专家
- 🔄 **流程编排**：协调复杂的多步骤分析流程
- 📊 **结果汇总**：整合多个专家的分析结果
- ✅ **质量控制**：确保分析结果的一致性和准确性

#### 2. 供股专家Agent (Rights Issue Agent)

```python
class RightsIssueAgent:
    """供股专家Agent"""
    
    domain = "供股事件分析"
    expertise = [
        "供股价格合理性分析",
        "认购倍数预测",
        "股价影响评估",
        "市场反应分析"
    ]
    
    tools = [
        "financial_analyzer",      # 财务分析工具
        "valuation_calculator",    # 估值计算器
        "historical_comparator",   # 历史对比工具
        "market_sentiment_analyzer" # 市场情绪分析
    ]
    
    knowledge_base = {
        "rights_pricing_models": "供股定价模型",
        "dilution_calculations": "稀释效应计算",
        "subscription_patterns": "认购行为模式",
        "regulatory_requirements": "监管要求"
    }
```

**专业能力：**
- 💰 **定价分析**：评估供股价格的合理性和吸引力
- 📈 **影响预测**：预测对股价和市值的短期/长期影响
- 🎯 **认购预测**：基于历史数据预测认购倍数
- ⚖️ **风险评估**：识别供股相关的投资风险

#### 3. 配股专家Agent (Placement Agent)

```python
class PlacementAgent:
    """配股专家Agent"""
    
    domain = "配股事件分析"
    expertise = [
        "配股策略评估",
        "机构投资者反应",
        "资金用途分析", 
        "稀释效应计算"
    ]
    
    tools = [
        "placement_strategy_analyzer", # 配股策略分析
        "institutional_tracker",      # 机构追踪器
        "fund_usage_analyzer",        # 资金用途分析
        "dilution_calculator"         # 稀释计算器
    ]
```

**专业能力：**
- 🏦 **策略评估**：分析配股的战略目的和必要性
- 💼 **机构反应**：预测机构投资者的参与度
- 💵 **资金分析**：评估募集资金的使用计划
- 📉 **稀释影响**：精确计算对现有股东的稀释程度

#### 4. 回购专家Agent (Buyback Agent)

```python
class BuybackAgent:
    """回购专家Agent"""
    
    domain = "股份回购分析"
    expertise = [
        "回购动机分析",
        "回购规模评估",
        "市场信号解读",
        "价值创造评估"
    ]
    
    tools = [
        "buyback_motivation_analyzer", # 回购动机分析
        "scale_optimizer",            # 规模优化器
        "signal_interpreter",         # 信号解读器
        "value_calculator"            # 价值计算器
    ]
```

**专业能力：**
- 🎯 **动机识别**：分析公司回购的真实动机
- 📊 **规模评估**：评估回购规模的合理性
- 📢 **信号解读**：解读回购向市场传递的信号
- 💎 **价值创造**：评估回购对股东价值的影响

#### 5. IPO专家Agent (IPO Agent)

```python
class IPOAgent:
    """IPO专家Agent"""
    
    domain = "首次公开发行分析"
    expertise = [
        "IPO估值分析",
        "发行时机评估",
        "市场接受度预测",
        "上市后表现预测"
    ]
    
    tools = [
        "ipo_valuation_model",        # IPO估值模型
        "timing_analyzer",            # 时机分析器
        "market_readiness_checker",   # 市场准备度检查
        "performance_predictor"       # 表现预测器
    ]
```

#### 6. 汇总专家Agent (Summary Agent)

```python
class SummaryAgent:
    """汇总专家Agent"""
    
    domain = "综合分析和决策支持"
    expertise = [
        "多维度信息整合",
        "投资建议生成",
        "风险综合评估",
        "决策支持报告"
    ]
    
    tools = [
        "multi_dimensional_integrator", # 多维整合器
        "recommendation_generator",      # 建议生成器
        "risk_aggregator",              # 风险聚合器
        "report_composer"               # 报告编写器
    ]
```

**核心能力：**
- 🔄 **信息整合**：综合多个专家Agent的分析结果
- 💡 **建议生成**：基于综合分析生成投资建议
- ⚠️ **风险评估**：全面评估投资风险
- 📝 **报告生成**：生成专业的分析报告

### Agent协作机制

#### 1. 工作流设计

```python
# LangGraph工作流定义
from langgraph import StateGraph, END

def create_analysis_workflow():
    """创建分析工作流"""
    
    workflow = StateGraph(AnalysisState)
    
    # 添加节点
    workflow.add_node("coordinator", coordinator_node)
    workflow.add_node("rights_expert", rights_agent_node)
    workflow.add_node("placement_expert", placement_agent_node)
    workflow.add_node("buyback_expert", buyback_agent_node)
    workflow.add_node("summary_expert", summary_agent_node)
    
    # 定义路由逻辑
    workflow.add_conditional_edges(
        "coordinator",
        route_to_experts,
        {
            "rights_issue": "rights_expert",
            "placement": "placement_expert", 
            "buyback": "buyback_expert",
            "comprehensive": ["rights_expert", "placement_expert", "buyback_expert"]
        }
    )
    
    # 汇总节点
    workflow.add_edge("rights_expert", "summary_expert")
    workflow.add_edge("placement_expert", "summary_expert")
    workflow.add_edge("buyback_expert", "summary_expert")
    workflow.add_edge("summary_expert", END)
    
    # 设置入口点
    workflow.set_entry_point("coordinator")
    
    return workflow.compile()
```

#### 2. 状态管理

```python
class AnalysisState:
    """分析状态管理"""
    
    def __init__(self):
        self.query = ""                    # 用户查询
        self.stock_code = ""               # 股票代码
        self.event_type = ""               # 事件类型
        self.expert_results = {}           # 专家分析结果
        self.final_recommendation = {}     # 最终建议
        self.confidence_scores = {}        # 置信度分数
        self.supporting_evidence = []      # 支持证据
        
    def add_expert_result(self, agent_name: str, result: dict):
        """添加专家分析结果"""
        self.expert_results[agent_name] = result
        
    def update_confidence(self, agent_name: str, score: float):
        """更新置信度分数"""
        self.confidence_scores[agent_name] = score
```

#### 3. 通信协议

```python
class AgentMessage:
    """Agent间通信消息格式"""
    
    def __init__(self, sender: str, receiver: str, content: dict, msg_type: str):
        self.sender = sender
        self.receiver = receiver
        self.content = content
        self.msg_type = msg_type  # "request", "response", "notification"
        self.timestamp = datetime.now()
        
class AgentCommunicator:
    """Agent通信管理器"""
    
    def __init__(self):
        self.message_queue = []
        self.subscribers = {}
        
    def send_message(self, message: AgentMessage):
        """发送消息"""
        self.message_queue.append(message)
        self._notify_receiver(message)
        
    def subscribe(self, agent_name: str, callback):
        """订阅消息"""
        self.subscribers[agent_name] = callback
```

### 专家工具系统

#### 1. 通用分析工具

```python
class FinancialAnalyzer:
    """财务分析工具"""
    
    def __init__(self, clickhouse_client):
        self.ch_client = clickhouse_client
        
    def calculate_financial_ratios(self, stock_code: str) -> dict:
        """计算财务比率"""
        # 从ClickHouse获取财务数据
        financial_data = self.ch_client.get_financial_data(stock_code)
        
        ratios = {
            "pe_ratio": self._calculate_pe_ratio(financial_data),
            "pb_ratio": self._calculate_pb_ratio(financial_data),
            "debt_ratio": self._calculate_debt_ratio(financial_data),
            "roe": self._calculate_roe(financial_data)
        }
        
        return ratios
    
    def compare_with_peers(self, stock_code: str, peer_codes: list) -> dict:
        """同业对比分析"""
        # 实现同业对比逻辑
        pass

class MarketDataAnalyzer:
    """市场数据分析工具"""
    
    def get_market_sentiment(self, stock_code: str) -> dict:
        """获取市场情绪"""
        # 分析市场情绪指标
        pass
        
    def analyze_trading_pattern(self, stock_code: str, days: int = 30) -> dict:
        """分析交易模式"""
        # 分析交易量和价格模式
        pass

class HistoricalComparator:
    """历史对比工具"""
    
    def find_similar_events(self, event_type: str, parameters: dict) -> list:
        """寻找相似历史事件"""
        # 从向量数据库搜索相似事件
        pass
        
    def compare_outcomes(self, current_event: dict, historical_events: list) -> dict:
        """对比历史结果"""
        # 对比分析历史事件结果
        pass
```

#### 2. 专业化工具

```python
class RightsIssueTools:
    """供股专业工具"""
    
    def calculate_theoretical_price(self, current_price: float, rights_price: float, 
                                  rights_ratio: str) -> float:
        """计算理论除权价"""
        # 实现除权价计算逻辑
        pass
    
    def predict_subscription_rate(self, discount_rate: float, market_conditions: dict) -> float:
        """预测认购倍数"""
        # 基于历史数据和市场条件预测
        pass

class PlacementTools:
    """配股专业工具"""
    
    def analyze_institutional_participation(self, stock_code: str) -> dict:
        """分析机构参与度"""
        # 分析机构投资者参与情况
        pass
    
    def calculate_dilution_effect(self, shares_outstanding: int, new_shares: int) -> float:
        """计算稀释效应"""
        return new_shares / (shares_outstanding + new_shares)

class BuybackTools:
    """回购专业工具"""
    
    def analyze_buyback_motivation(self, company_metrics: dict) -> dict:
        """分析回购动机"""
        # 基于公司指标分析回购动机
        pass
    
    def calculate_impact_on_eps(self, current_eps: float, buyback_ratio: float) -> float:
        """计算对每股收益的影响"""
        return current_eps / (1 - buyback_ratio)
```

### 提示工程和知识库

#### 1. 专家提示模板

```python
class ExpertPrompts:
    """专家提示模板"""
    
    RIGHTS_ISSUE_ANALYST = """
    你是一位专业的供股事件分析师，拥有15年港股市场经验。

    分析任务：分析{stock_code}的供股事件
    
    分析框架：
    1. 供股价格合理性评估
       - 相对于当前市价的折扣率
       - 历史供股定价对比
       - 市场接受度预测
    
    2. 对股东权益的影响
       - 稀释效应计算
       - 理论除权价预测
       - 参与vs不参与的影响对比
    
    3. 公司财务状况评估
       - 资金需求合理性
       - 资金用途分析
       - 对资产负债结构的影响
    
    4. 市场反应预测
       - 短期股价影响
       - 交易量变化预期
       - 机构投资者态度
    
    请基于以下数据进行专业分析：
    {analysis_data}
    
    输出格式：
    - 分析结论（投资建议：强烈推荐/推荐/中性/不推荐/强烈不推荐）
    - 关键风险点
    - 机会点分析
    - 置信度评分（1-10）
    """
    
    PLACEMENT_ANALYST = """
    你是一位专业的配股事件分析师，专精于股权融资分析。
    
    分析任务：分析{stock_code}的配股事件
    
    [类似的详细提示模板...]
    """
    
    SUMMARY_ANALYST = """
    你是一位资深的投资顾问，负责整合多位专家的分析意见。
    
    整合任务：基于以下专家分析，给出综合投资建议
    
    专家意见：
    {expert_opinions}
    
    整合要求：
    1. 识别专家意见的一致性和分歧点
    2. 权衡不同观点的重要性
    3. 综合风险和机会因素
    4. 给出明确的投资建议和理由
    
    [详细的整合逻辑...]
    """
```

#### 2. 知识库管理

```python
class ExpertKnowledgeBase:
    """专家知识库"""
    
    def __init__(self, milvus_client):
        self.milvus_client = milvus_client
        self.knowledge_collections = {
            "rights_issue_cases": "supply_rights_kb",
            "placement_cases": "placement_kb", 
            "buyback_cases": "buyback_kb",
            "market_patterns": "market_patterns_kb"
        }
    
    def retrieve_similar_cases(self, event_type: str, query_vector: list, top_k: int = 5) -> list:
        """检索相似案例"""
        collection_name = self.knowledge_collections[event_type]
        
        results = self.milvus_client.search(
            collection_name=collection_name,
            query_vector=query_vector,
            top_k=top_k
        )
        
        return self._process_kb_results(results)
    
    def add_new_case(self, event_type: str, case_data: dict, embedding: list):
        """添加新案例到知识库"""
        collection_name = self.knowledge_collections[event_type]
        
        self.milvus_client.insert(
            collection_name=collection_name,
            data={
                "case_id": case_data["case_id"],
                "embedding": embedding,
                "case_details": case_data,
                "outcome": case_data["outcome"],
                "lessons_learned": case_data["lessons"]
            }
        )
```

### 性能和质量控制

#### 1. 分析质量评估

```python
class QualityController:
    """分析质量控制器"""
    
    def __init__(self):
        self.quality_metrics = {
            "consistency_score": 0.0,    # 一致性评分
            "confidence_score": 0.0,     # 置信度评分
            "completeness_score": 0.0,   # 完整性评分
            "reliability_score": 0.0     # 可靠性评分
        }
    
    def evaluate_analysis_quality(self, expert_results: dict) -> dict:
        """评估分析质量"""
        
        # 一致性检查
        consistency = self._check_consistency(expert_results)
        
        # 置信度评估
        confidence = self._calculate_confidence(expert_results)
        
        # 完整性检查
        completeness = self._check_completeness(expert_results)
        
        # 可靠性评估
        reliability = self._assess_reliability(expert_results)
        
        return {
            "overall_quality": (consistency + confidence + completeness + reliability) / 4,
            "consistency_score": consistency,
            "confidence_score": confidence,
            "completeness_score": completeness,
            "reliability_score": reliability
        }
    
    def _check_consistency(self, results: dict) -> float:
        """检查专家意见一致性"""
        recommendations = [r.get("recommendation") for r in results.values()]
        # 计算推荐意见的一致性
        # 实现一致性检查算法
        pass
```

#### 2. 性能监控

```python
class PerformanceMonitor:
    """性能监控器"""
    
    def __init__(self):
        self.metrics = {
            "response_time": [],
            "accuracy_scores": [],
            "user_satisfaction": []
        }
    
    def track_analysis_performance(self, analysis_id: str, start_time: float, 
                                 end_time: float, accuracy: float):
        """跟踪分析性能"""
        
        response_time = end_time - start_time
        self.metrics["response_time"].append(response_time)
        self.metrics["accuracy_scores"].append(accuracy)
        
        # 存储到监控数据库
        self._store_metrics(analysis_id, response_time, accuracy)
    
    def generate_performance_report(self) -> dict:
        """生成性能报告"""
        return {
            "avg_response_time": np.mean(self.metrics["response_time"]),
            "avg_accuracy": np.mean(self.metrics["accuracy_scores"]),
            "total_analyses": len(self.metrics["response_time"])
        }
```

这个多Agent架构设计提供了一个完整的专家系统框架，每个Agent都有明确的职责和专业能力，通过LangGraph工作流进行协调，实现了专业化、协作化的智能分析能力。 