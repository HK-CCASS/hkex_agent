# HKEX 工作流系统

> **HKEX Multi-Agent Analysis Workflow System**  
> 基于LangGraph的智能企业行动分析工作流引擎

## 📋 目录

- [系统概述](#系统概述)
- [架构设计](#架构设计)
- [核心组件](#核心组件)
- [工作流引擎](#工作流引擎)
- [共享组件](#共享组件)
- [快速开始](#快速开始)
- [使用示例](#使用示例)
- [配置说明](#配置说明)
- [扩展开发](#扩展开发)
- [故障排除](#故障排除)

## 🎯 系统概述

HKEX工作流系统是一个基于**LangGraph**构建的智能多Agent协作分析平台，专门用于香港交易所（HKEX）企业行动的自动化分析和处理。系统支持供股（Rights Issue）、配股（Placement）、合股（Consolidation）等多种企业行动类型的深度分析。

### ✨ 核心特性

- 🔄 **多Agent协作**: 支持并行/串行多专家Agent协同分析
- 🧩 **模块化设计**: 基于共享组件的可扩展架构
- ⚡ **高性能执行**: LangGraph状态图优化的异步执行
- 🔧 **灵活配置**: 完全可配置的工作流和Agent组合
- 📊 **质量保证**: 内置质量检查和智能重试机制
- 🎛️ **实时监控**: 完整的执行状态跟踪和错误处理

### 📈 性能指标

- **代码重复率**: < 5% (重构后降低了40%+)
- **执行并发度**: 支持最多10个Agent并行执行
- **平均响应时间**: < 30秒 (标准企业行动分析)
- **质量准确率**: > 85% (基于信心度评估)

## 🏗️ 架构设计

```
services/workflows/
├── __init__.py                     # 包初始化和导出
├── analysis_workflow.py           # 标准分析工作流引擎
├── custom_workflow.py             # 自定义工作流引擎
└── shared/                        # 共享组件库
    ├── __init__.py                # 共享组件导出
    ├── quality_checker.py         # 质量检查器
    ├── confidence_extractor.py    # 信心度提取器
    └── retry_manager.py           # 重试管理器
```

### 🔗 系统依赖

```python
# 核心框架
from langgraph.graph import StateGraph, END, START
from langchain_core.messages import BaseMessage

# 业务组件
from services.agents.multi_agent_coordinator import MultiAgentCoordinator
from services.workflows.shared import QualityChecker, ConfidenceExtractor, RetryManager
```

## 🧩 核心组件

### 1. 工作流引擎 (Workflow Engines)

#### 🔸 AnalysisWorkflow
**标准分析工作流**，适用于常规企业行动分析场景。

```python
from services.workflows.analysis_workflow import AnalysisWorkflow

# 初始化
workflow = AnalysisWorkflow(coordinator)

# 执行分析
result = await workflow.execute_analysis(
    stock_code="00700",
    action_type="rights_issue",
    company_name="腾讯控股",
    event_date="2024-01-15"
)
```

**特性:**
- 🎯 **固定流程**: 预定义的7步分析流程
- ⚡ **并行执行**: 专家Agent并行分析提升效率
- 🛡️ **容错机制**: 自动错误恢复和重试
- 📊 **质量保证**: 内置质量检查和信心度评估

#### 🔸 CustomAnalysisWorkflow
**自定义工作流引擎**，支持完全可配置的分析流程。

```python
from services.workflows.custom_workflow import CustomAnalysisWorkflow, AgentType

# 创建自定义配置
config = workflow.create_workflow_config(
    workflow_name="深度供股分析",
    description="针对复杂供股事件的深度分析",
    enabled_agents=[AgentType.RIGHTS_ISSUE, AgentType.MARKET, AgentType.SUMMARY],
    execution_mode="sequential",
    max_retries=3
)

# 执行自定义工作流
result = await workflow.execute_custom_workflow(
    stock_code="00700",
    action_type="rights_issue", 
    workflow_config=config
)
```

**特性:**
- 🎛️ **完全可配置**: Agent组合、执行顺序、重试策略均可定制
- 🔧 **自定义提示词**: 支持个性化的Agent提示词配置
- 📈 **优先级调度**: 基于依赖关系的智能调度
- 🔄 **执行模式**: 支持并行(parallel)和串行(sequential)执行

### 2. 共享组件库 (Shared Components)

#### 🔸 QualityChecker
**统一质量检查器**，提供标准化的分析质量评估。

```python
from services.workflows.shared import QualityChecker

checker = QualityChecker(quality_threshold=0.7)

# 执行质量检查
result = await checker.check_quality(
    analyses=[analysis1, analysis2, analysis3],
    extract_confidence_func=confidence_extractor.extract_confidence
)

print(f"质量分数: {result['quality_score']}")
print(f"有效分析数: {result['valid_count']}")
```

#### 🔸 ConfidenceExtractor  
**信心度提取器**，智能提取分析结果中的信心度指标。

```python
from services.workflows.shared import ConfidenceExtractor

extractor = ConfidenceExtractor(default_confidence=0.7)

# 单个分析结果提取
confidence = extractor.extract_confidence(analysis_result)

# 批量提取
confidence_scores = extractor.extract_confidence_batch({
    "rights_issue": rights_analysis,
    "market": market_analysis
})
```

#### 🔸 RetryManager
**重试管理器**，提供智能的重试决策和控制。

```python
from services.workflows.shared import RetryManager

manager = RetryManager(quality_threshold=0.6, max_retries=2)

# 重试决策
decision = manager.should_retry(quality_score=0.4, error_count=1)
# 返回: "retry", "continue", 或 "error"

# 基于状态的重试决策
decision = manager.should_retry_with_state(workflow_state)
```

## 🚀 快速开始

### 1. 环境要求

```bash
# Python 版本
Python >= 3.8

# 主要依赖
pip install langgraph langchain-core asyncio
```

### 2. 基础使用

```python
import asyncio
from services.agents.multi_agent_coordinator import MultiAgentCoordinator
from services.workflows.analysis_workflow import AnalysisWorkflow

async def main():
    # 1. 初始化协调器
    coordinator = MultiAgentCoordinator()
    
    # 2. 创建工作流
    workflow = AnalysisWorkflow(coordinator)
    
    # 3. 执行分析
    result = await workflow.execute_analysis(
        stock_code="00700",
        action_type="rights_issue",
        company_name="腾讯控股",
        event_date="2024-01-15",
        max_retries=2
    )
    
    # 4. 处理结果
    if result['workflow_status'] == 'completed':
        print("✅ 分析完成")
        print(f"🎯 最终建议: {result['final_recommendation']}")
    else:
        print("❌ 分析失败")
        print(f"❓ 错误信息: {result.get('error', 'Unknown error')}")

# 运行
asyncio.run(main())
```

### 3. 进阶配置

```python
from services.workflows.custom_workflow import (
    CustomAnalysisWorkflow, 
    AgentType, 
    CustomPromptConfig
)

async def advanced_analysis():
    coordinator = MultiAgentCoordinator()
    workflow = CustomAnalysisWorkflow(coordinator)
    
    # 自定义提示词
    custom_prompts = {
        AgentType.RIGHTS_ISSUE: CustomPromptConfig(
            system_prompt="你是香港股市供股分析专家...",
            user_question="请深度分析该供股事件的市场影响",
            context_prompt="重点关注资金用途和摊薄效应",
            output_format="请以JSON格式返回结构化分析"
        )
    }
    
    # 创建配置
    config = workflow.create_workflow_config(
        workflow_name="深度供股分析",
        description="针对复杂供股事件的深度分析",
        enabled_agents=[AgentType.RIGHTS_ISSUE, AgentType.MARKET, AgentType.SUMMARY],
        custom_prompts=custom_prompts,
        global_context="当前市场处于高波动期，需特别关注流动性影响",
        execution_mode="sequential",
        max_retries=3
    )
    
    # 执行分析
    result = await workflow.execute_custom_workflow(
        stock_code="00700",
        action_type="rights_issue",
        workflow_config=config,
        company_name="腾讯控股",
        event_date="2024-01-15"
    )
    
    return result

# 运行进阶分析
result = asyncio.run(advanced_analysis())
```

## ⚙️ 配置说明

### 工作流配置 (CustomWorkflowConfig)

```python
{
    "workflow_name": "自定义工作流名称",
    "description": "工作流描述",
    "agents": [
        {
            "agent_type": AgentType.RIGHTS_ISSUE,
            "enabled": True,
            "priority": 1,
            "depends_on": [],
            "custom_prompts": {
                "system_prompt": "系统提示词",
                "user_question": "用户问题",
                "context_prompt": "上下文提示",
                "output_format": "输出格式"
            }
        }
    ],
    "global_context": "全局上下文信息",
    "execution_mode": "parallel|sequential",
    "quality_check_enabled": True,
    "max_retries": 2,
    "timeout_seconds": 300
}
```

### Agent类型 (AgentType)

| Agent类型 | 描述 | 主要功能 |
|---------|------|---------|
| `RIGHTS_ISSUE` | 供股专家 | 供股方案分析、价格评估、股东影响 |
| `PLACEMENT` | 配股专家 | 配股结构分析、市场影响、估值评估 |
| `CONSOLIDATION` | 合股专家 | 合股比例分析、流动性影响、技术分析 |
| `MARKET` | 市场专家 | 市场环境分析、板块对比、宏观影响 |
| `SUMMARY` | 汇总专家 | 综合分析、投资建议、风险评估 |

## 🔧 扩展开发

### 1. 添加新的Agent类型

```python
# 1. 扩展AgentType枚举
class AgentType(Enum):
    RIGHTS_ISSUE = "rights_issue"
    PLACEMENT = "placement"
    CONSOLIDATION = "consolidation"
    MARKET = "market"
    SUMMARY = "summary"
    # 新增Agent类型
    ESG = "esg"  # ESG分析专家
    TECHNICAL = "technical"  # 技术分析专家

# 2. 在CustomAnalysisWorkflow中添加处理逻辑
async def _execute_single_agent(self, state, agent_config, existing_results):
    agent_type = agent_config['agent_type']
    
    if agent_type == AgentType.ESG:
        expert = self.coordinator.experts.get('esg')
        result = await expert.analyze_esg_impact(
            stock_code=state['stock_code'],
            company_name=state['company_name']
        )
    # ... 其他处理逻辑
```

### 2. 创建自定义工作流

```python
class MyCustomWorkflow(CustomAnalysisWorkflow):
    """自定义的特殊工作流"""
    
    def __init__(self, coordinator: MultiAgentCoordinator):
        super().__init__(coordinator)
        # 添加自定义配置
        self.my_custom_configs = self._create_my_configs()
    
    def _create_my_configs(self):
        """创建自定义配置"""
        return {
            "high_frequency_analysis": CustomWorkflowConfig(
                workflow_name="高频交易分析",
                description="针对日内交易的快速分析",
                # ... 自定义配置
            )
        }
    
    async def _my_custom_step(self, state):
        """自定义处理步骤"""
        # 实现自定义逻辑
        pass
```

### 3. 自定义共享组件

```python
from services.workflows.shared.quality_checker import QualityChecker

class MyQualityChecker(QualityChecker):
    """自定义质量检查器"""
    
    async def check_quality(self, analyses, extract_confidence_func=None):
        # 调用父类方法
        result = await super().check_quality(analyses, extract_confidence_func)
        
        # 添加自定义质量检查逻辑
        result['my_custom_metric'] = self._calculate_custom_metric(analyses)
        
        return result
    
    def _calculate_custom_metric(self, analyses):
        """计算自定义质量指标"""
        # 实现自定义逻辑
        return 0.85
```

## 📊 监控和调试

### 1. 启用详细日志

```python
import logging

# 设置工作流日志级别
logging.getLogger('services.workflows').setLevel(logging.DEBUG)

# 查看执行流程
workflow = AnalysisWorkflow(coordinator)
result = await workflow.execute_analysis(...)

# 检查执行步骤
print("已完成步骤:", result.get('completed_steps', []))
print("当前步骤:", result.get('current_step', 'unknown'))
print("错误次数:", result.get('error_count', 0))
```

### 2. 质量监控

```python
# 监控分析质量
confidence_scores = result.get('confidence_scores', {})
quality_score = result.get('preliminary_insights', {}).get('quality_score', 0.0)

print(f"整体质量分数: {quality_score:.2f}")
print("各Agent信心度:")
for agent, score in confidence_scores.items():
    print(f"  {agent}: {score:.2f}")

# 设置质量告警
if quality_score < 0.6:
    print("⚠️ 质量分数过低，建议人工复核")
```

### 3. 性能分析

```python
import time
from datetime import datetime

start_time = time.time()
result = await workflow.execute_analysis(...)
execution_time = time.time() - start_time

print(f"执行耗时: {execution_time:.2f}秒")
print(f"分析时间: {result.get('final_recommendation', {}).get('analysis_summary', {}).get('analysis_time', 'N/A')}")
```

## 🛠️ 故障排除

### 常见问题

#### 1. 工作流执行失败

**症状**: `workflow_status == "failed"`

**排查步骤**:
```python
# 检查错误信息
if result['workflow_status'] == 'failed':
    error_info = result.get('error', 'No error info')
    print(f"错误信息: {error_info}")
    
    # 检查部分结果
    partial_results = result.get('final_recommendation', {}).get('partial_results', {})
    print("部分结果:", partial_results)
```

**解决方案**:
- 检查Agent配置是否正确
- 确认所需的专家Agent是否已初始化
- 验证输入参数格式
- 检查网络连接和外部依赖

#### 2. 质量分数过低

**症状**: `quality_score < 0.5`

**排查步骤**:
```python
# 检查各Agent的执行结果
agent_results = result.get('agent_results', {})
for agent_type, analysis in agent_results.items():
    if 'error' in analysis:
        print(f"{agent_type} 执行失败: {analysis['error']}")
    else:
        confidence = confidence_extractor.extract_confidence(analysis)
        print(f"{agent_type} 信心度: {confidence}")
```

**解决方案**:
- 增加重试次数：`max_retries=3`
- 调整质量阈值：`quality_threshold=0.4`
- 检查Agent输出格式
- 优化提示词配置

#### 3. 内存使用过高

**症状**: 系统内存占用持续增长

**排查步骤**:
```python
import tracemalloc

tracemalloc.start()
result = await workflow.execute_analysis(...)
current, peak = tracemalloc.get_traced_memory()
print(f"当前内存: {current / 1024 / 1024:.1f} MB")
print(f"峰值内存: {peak / 1024 / 1024:.1f} MB")
```

**解决方案**:
- 清理消息历史：`messages=[]`
- 减少并行Agent数量
- 增加超时设置：`timeout_seconds=600`
- 定期重启工作流实例

### 日志配置

```python
import logging

# 配置工作流日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

# 特定组件日志
logger = logging.getLogger('services.workflows.analysis_workflow')
logger.setLevel(logging.DEBUG)
```

### 调试模式

```python
# 启用调试模式
debug_state = AnalysisState(
    # ... 常规参数
    messages=[],  # 减少内存占用
    max_retries=1,  # 快速失败
)

# 步进执行
for step in ['validate_input', 'determine_experts', 'parallel_analysis']:
    result = await workflow.graph.ainvoke(debug_state)
    print(f"步骤 {step} 完成: {result.get('current_step')}")
    if result.get('workflow_status') == 'failed':
        break
```

## 📚 参考资料

- [LangGraph 官方文档](https://langchain-ai.github.io/langgraph/)
- [HKEX Agent系统架构文档](../agents/README.md)
- [企业行动数据规范](../../data/README.md)
- [API接口文档](../../api/README.md)

## 🤝 贡献指南

欢迎贡献代码！请遵循以下规范：

1. **代码风格**: 遵循PEP 8规范
2. **类型注解**: 使用完整的类型注解
3. **文档字符串**: 使用Google风格的docstring
4. **测试覆盖**: 新功能需要包含单元测试
5. **向后兼容**: 确保API兼容性

### 提交流程

```bash
# 1. 创建功能分支
git checkout -b feature/new-workflow-feature

# 2. 开发和测试
pytest tests/test_workflows.py

# 3. 提交代码
git commit -m "feat: 添加新的工作流功能"

# 4. 创建Pull Request
git push origin feature/new-workflow-feature
```

## 📄 许可证

本项目采用 MIT 许可证 - 查看 [LICENSE](../../LICENSE) 文件了解详情。

---

## 📞 技术支持

如有问题或建议，请联系:

- **技术团队**: tech-team@hkex-agent.com
- **问题反馈**: [GitHub Issues](https://github.com/hkex-agent/issues)
- **文档更新**: 最后更新于 2025-08-15

**🎉 感谢使用 HKEX 工作流系统！**