# HKEX 工作流系统

这是港交所多Agent分析系统的自定义工作流模块，提供完全可配置的多专家Agent协同分析能力。

## 🚀 核心特性

### 📋 多Agent协同
- **供股专家Agent**: 专门分析供股事件的财务影响和投资价值
- **总结Agent**: 整合多个专家分析结果，提供综合投资建议
- **市场分析Agent**: 评估企业行动对股价和市场的影响
- **配股分析Agent**: 专门处理配股事件分析
- **合股分析Agent**: 专门处理合股事件分析

### ⚙️ 灵活配置
- **执行模式**: 支持并行（parallel）和顺序（sequential）执行
- **自定义提示词**: 为每个Agent定制系统提示词、用户问题和输出格式
- **依赖管理**: 灵活定义Agent之间的依赖关系
- **质量控制**: 内置质量评估和自动重试机制

### 📝 预设模板
- **供股专项分析**: 专门针对供股事件的深度分析
- **综合多专家分析**: 调用多个专家的全方位分析
- **快速分析**: 时间敏感的快速分析模式
- **顺序执行流程**: 按逻辑顺序的深度分析
- **自定义提示词模板**: 展示高度定制化的分析能力

## 📁 项目结构

```
services/workflows/
├── __init__.py                 # 包初始化
├── custom_workflow.py          # 自定义工作流核心实现
├── workflow_manager.py         # 工作流管理器
├── summary_agent.py           # 总结Agent实现
├── config_templates/          # 预设配置模板
│   ├── __init__.py
│   ├── template_loader.py     # 模板加载器
│   ├── rights_issue_focused.json    # 供股专项分析模板
│   ├── comprehensive.json           # 综合分析模板
│   ├── fast_analysis.json          # 快速分析模板
│   ├── sequential_flow.json        # 顺序执行模板
│   └── custom_prompts.json         # 自定义提示词模板
└── README.md                  # 本文档
```

## 🔧 快速开始

### 1. 基本用法

```python
from services.workflows import WorkflowManager, CustomWorkflowConfig
from services.agents.multi_agent_coordinator import MultiAgentCoordinator

# 初始化
coordinator = MultiAgentCoordinator()
await coordinator.initialize()

workflow_manager = WorkflowManager(coordinator.manager)

# 使用预设模板
result = await workflow_manager.execute_template(
    template_id="rights_issue_focused",
    action_type="rights_issue", 
    stock_code="00700",
    company_name="腾讯控股"
)
```

### 2. 自定义工作流

```python
from services.workflows import (
    CustomWorkflowConfig, AgentType, AgentConfig, 
    CustomPromptConfig, ExecutionMode
)

# 创建自定义配置
agents = [
    AgentConfig(
        agent_type=AgentType.RIGHTS_ISSUE,
        enabled=True,
        priority=1,
        custom_prompts=CustomPromptConfig(
            system_prompt="你是专业的供股分析师...",
            user_question="请分析这次供股的投资价值...",
            output_format="结构化的分析报告"
        )
    ),
    AgentConfig(
        agent_type=AgentType.SUMMARY,
        enabled=True,
        priority=2,
        depends_on=[AgentType.RIGHTS_ISSUE],
        custom_prompts=CustomPromptConfig(
            system_prompt="你是投资顾问...",
            user_question="基于分析结果提供投资建议..."
        )
    )
]

config = CustomWorkflowConfig(
    workflow_name="我的自定义分析",
    description="定制化的供股分析工作流",
    agents=agents,
    execution_mode=ExecutionMode.SEQUENTIAL.value,
    global_context="重点关注风险控制和投资价值",
    max_retries=2,
    timeout_seconds=600
)

# 执行自定义工作流
result = await workflow_manager.execute_custom_workflow(
    config=config,
    action_type="rights_issue",
    stock_code="00700"
)
```

## 📚 API参考

### WorkflowManager

主要的工作流管理类，提供模板执行和自定义工作流功能。

#### 方法

- `execute_template(template_id, action_type, stock_code, **kwargs)`: 执行预设模板
- `execute_custom_workflow(config, action_type, stock_code, **kwargs)`: 执行自定义工作流
- `list_templates()`: 列出所有可用模板
- `get_execution_history(limit)`: 获取执行历史
- `get_execution_statistics()`: 获取执行统计信息

### CustomWorkflowConfig

工作流配置类，定义工作流的行为和参数。

#### 主要属性

- `workflow_name`: 工作流名称
- `description`: 工作流描述  
- `agents`: Agent配置列表
- `execution_mode`: 执行模式（"parallel" 或 "sequential"）
- `global_context`: 全局上下文信息
- `quality_check_enabled`: 是否启用质量检查
- `max_retries`: 最大重试次数
- `timeout_seconds`: 超时时间（秒）

### AgentConfig

单个Agent的配置类。

#### 主要属性

- `agent_type`: Agent类型（AgentType枚举）
- `enabled`: 是否启用
- `priority`: 执行优先级
- `depends_on`: 依赖的其他Agent列表
- `timeout`: 执行超时时间
- `retry_count`: 重试次数
- `custom_prompts`: 自定义提示词配置

### CustomPromptConfig

自定义提示词配置类。

#### 主要属性

- `system_prompt`: 系统提示词（定义Agent角色）
- `user_question`: 用户问题（指定分析任务）
- `context_prompt`: 上下文提示词（提供背景信息）
- `output_format`: 输出格式要求

## 🎯 使用场景

### 1. 供股事件分析

```python
# 使用供股专项模板
result = await workflow_manager.execute_template(
    template_id="rights_issue_focused",
    action_type="rights_issue",
    stock_code="00700",
    company_name="腾讯控股",
    global_context="重点关注供股价格合理性和稀释影响"
)
```

### 2. 快速市场反应分析

```python
# 使用快速分析模板
result = await workflow_manager.execute_template(
    template_id="fast_analysis", 
    action_type="rights_issue",
    stock_code="00700",
    max_retries=1,
    timeout_seconds=120
)
```

### 3. 多维度综合分析

```python
# 使用综合分析模板
result = await workflow_manager.execute_template(
    template_id="comprehensive",
    action_type="rights_issue", 
    stock_code="00700",
    global_context="多专家协同分析，关注技术面和基本面"
)
```

## 🔧 模板系统

### 预设模板

| 模板ID | 名称 | 描述 | 适用场景 |
|--------|------|------|----------|
| `rights_issue_focused` | 供股专项分析 | 专门针对供股的深度分析 | 供股事件的详细评估 |
| `comprehensive` | 综合多专家分析 | 多专家协同的全方位分析 | 复杂企业行动的综合评估 |
| `fast_analysis` | 快速分析 | 时间敏感的快速分析 | 紧急情况下的快速决策 |
| `sequential_flow` | 顺序执行流程 | 按逻辑顺序的深度分析 | 需要层层递进的分析场景 |
| `custom_prompts` | 自定义提示词模板 | 展示定制化能力的模板 | 特殊分析需求的定制化场景 |

### 创建自定义模板

```python
from services.workflows.config_templates import get_template_loader

loader = get_template_loader()

# 创建自定义模板
success = loader.create_custom_template(
    template_id="my_template",
    name="我的专用模板", 
    description="专门为特定需求设计的模板",
    config=my_workflow_config
)
```

## 📊 执行结果

工作流执行结果包含以下信息：

```python
{
    "workflow_name": "供股专项分析",
    "workflow_status": "completed",
    "start_time": "2024-01-01T10:00:00",
    "end_time": "2024-01-01T10:05:30", 
    "agent_results": {
        "rights_issue": {
            "status": "completed",
            "execution_time": 180.5,
            "result": {...},
            "quality_score": 0.85
        },
        "summary": {
            "status": "completed", 
            "execution_time": 90.2,
            "result": {...},
            "quality_score": 0.92
        }
    },
    "final_result": {
        "executive_summary": "...",
        "investment_recommendation": {...},
        "key_insights": [...],
        "risk_assessment": {...}
    },
    "quality_metrics": {
        "total_agents": 2,
        "successful_agents": 2,
        "success_rate": 1.0,
        "average_quality_score": 0.885
    }
}
```

## 🛠️ 高级特性

### 1. 错误恢复

系统支持自动重试和错误恢复机制：

- **自动重试**: Agent执行失败时自动重试
- **依赖检查**: 确保依赖的Agent成功执行后再继续
- **部分成功**: 即使部分Agent失败也能获得可用结果

### 2. 质量控制

内置多层质量控制机制：

- **输入验证**: 验证工作流配置的有效性
- **执行监控**: 实时监控Agent执行状态
- **结果评估**: 对分析结果进行质量评分
- **一致性检查**: 检查多个Agent结果的一致性

### 3. 性能监控

提供详细的性能监控和统计：

- **执行时间**: 记录每个Agent和整体工作流的执行时间
- **成功率**: 统计工作流和Agent的成功率
- **使用频率**: 跟踪模板的使用频率
- **质量趋势**: 分析分析质量的变化趋势

## 🔍 故障排除

### 常见问题

1. **Agent执行超时**
   - 检查网络连接和LLM服务状态
   - 增加timeout配置
   - 简化分析任务复杂度

2. **依赖关系错误**
   - 检查Agent依赖配置是否正确
   - 确保被依赖的Agent已启用
   - 避免循环依赖

3. **模板加载失败**
   - 检查JSON格式是否正确
   - 验证Agent类型是否有效
   - 确保模板文件路径正确

### 调试建议

1. **启用详细日志**
   ```python
   import logging
   logging.getLogger('services.workflows').setLevel(logging.DEBUG)
   ```

2. **使用快速模板测试**
   ```python
   # 先用快速模板测试基本功能
   result = await workflow_manager.execute_template(
       template_id="fast_analysis",
       action_type="rights_issue",
       stock_code="00700"
   )
   ```

3. **检查执行历史**
   ```python
   history = workflow_manager.get_execution_history(limit=10)
   for record in history:
       print(f"Status: {record['status']}, Error: {record.get('error')}")
   ```

## 📈 性能优化

### 1. 并行执行

对于无依赖的Agent，使用并行执行可以显著提高性能：

```python
config = CustomWorkflowConfig(
    execution_mode="parallel",  # 启用并行执行
    agents=[...]
)
```

### 2. 超时设置

合理设置超时时间以平衡性能和可靠性：

```python
# 全局超时
config.timeout_seconds = 300

# Agent级别超时
agent_config.timeout = 120
```

### 3. 重试策略

配置合适的重试策略：

```python
# 全局重试
config.max_retries = 2

# Agent级别重试
agent_config.retry_count = 1
```

## 🤝 贡献指南

### 1. 添加新的Agent类型

1. 在`AgentType`枚举中添加新类型
2. 在`CustomWorkflow._get_agent_instance`中添加支持
3. 实现对应的Agent类
4. 更新相关文档

### 2. 创建新模板

1. 在`config_templates`目录下创建JSON文件
2. 按照现有模板格式定义配置
3. 使用`template_loader`验证模板有效性
4. 更新README文档

### 3. 优化性能

1. 分析瓶颈点并提出改进方案
2. 添加缓存机制减少重复计算
3. 优化Agent执行逻辑
4. 改进错误处理和重试机制

## 📄 许可证

本项目采用MIT许可证，详情请见LICENSE文件。

---

**HKEX分析团队**  
版本: 1.0.0  
更新日期: 2024-08-18