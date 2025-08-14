# 自定义工作流使用指南

## 🎯 概述

自定义工作流系统是HKEX多Agent分析系统的高级功能，允许您完全控制Agent的调用方式、执行顺序、提示词和分析问题。这个系统基于LangGraph构建，提供了强大的工作流编排能力。

### 🌟 核心特性

- **🎛️ 完全可配置**: 自定义Agent选择、执行顺序和参数
- **💬 自定义提示词**: 为每个Agent设置专门的系统提示和用户问题
- **🔄 灵活执行模式**: 支持并行和顺序执行
- **🎯 Agent级配置**: 每个Agent独立的配置和上下文
- **📝 全局上下文**: 为整个工作流注入通用背景信息
- **🔍 质量控制**: 内置质量评估和自动重试机制

## 🚀 快速开始

### 基础使用示例

```bash
curl -X POST "http://localhost:8168/api/v1/analyze/custom-workflow" \
  -H "Content-Type: application/json" \
  -d '{
    "action_type": "rights_issue",
    "stock_code": "00700",
    "company_name": "腾讯控股",
    "workflow_name": "基础四Agent分析",
    "enabled_agents": ["rights_issue", "placement", "consolidation", "summary"],
    "execution_mode": "parallel"
  }'
```

### 高级自定义示例

```bash
curl -X POST "http://localhost:8168/api/v1/analyze/custom-workflow" \
  -H "Content-Type: application/json" \
  -d '{
    "action_type": "rights_issue",
    "stock_code": "00700",
    "company_name": "腾讯控股",
    "workflow_name": "深度供股影响分析",
    "description": "专注于供股稀释效应和市场反应的深度分析",
    "enabled_agents": ["rights_issue", "market", "summary"],
    "execution_mode": "sequential",
    "max_retries": 3,
    "global_context": "腾讯控股是港股科技龙头，近期受到监管政策影响，投资者对供股反应敏感",
    "agent_configs": {
      "rights_issue": {
        "system_prompt": "你是专业的供股分析专家，特别擅长计算稀释效应和评估供股条件的公平性。",
        "user_question": "请详细分析这次供股的稀释影响，包括理论除权价、股权稀释比例、对现有股东的具体影响",
        "context_prompt": "重点关注：1) 供股价相对市价的折让程度 2) 稀释对EPS的影响 3) 现金流改善程度",
        "output_format": "请用结构化格式输出，包含数值计算、风险评估和投资建议"
      },
      "market": {
        "system_prompt": "你是市场环境分析专家，专门分析供股发生时的市场背景和行业趋势。",
        "user_question": "请分析当前市场环境对这次供股的影响，包括行业估值水平、投资者情绪、类似案例表现",
        "context_prompt": "考虑港股科技股的整体表现、监管环境变化、机构投资者态度"
      },
      "summary": {
        "system_prompt": "你是投资决策顾问，能够综合多个专家意见，给出清晰的投资建议。",
        "user_question": "基于供股专家和市场专家的分析，请给出综合投资建议",
        "context_prompt": "请重点回答：1) 是否建议参与供股 2) 预期市场反应 3) 投资风险和机会"
      }
    }
  }'
```

## 📋 配置参数详解

### 基础参数

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `action_type` | string | ✅ | 企业行动类型：`rights_issue`、`placement`、`consolidation` |
| `stock_code` | string | ✅ | 港股代码，如"00700" |
| `company_name` | string | ❌ | 公司名称，提升分析准确性 |
| `event_date` | string | ❌ | 事件日期，ISO格式：YYYY-MM-DD |

### 工作流配置

| 参数 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `workflow_name` | string | "custom_analysis" | 工作流名称，用于标识和日志记录 |
| `description` | string | "自定义多Agent分析工作流" | 工作流描述 |
| `enabled_agents` | array | ["rights_issue", "placement", "consolidation", "summary"] | 启用的Agent列表 |
| `execution_mode` | string | "parallel" | 执行模式：`parallel`（并行）或`sequential`（顺序） |
| `max_retries` | int | 2 | 最大重试次数 |
| `global_context` | string | null | 全局上下文，适用于所有Agent |

### Agent特定配置

每个Agent可以配置以下参数：

| 参数 | 类型 | 说明 |
|------|------|------|
| `system_prompt` | string | 系统提示词，定义Agent的角色和专业特长 |
| `user_question` | string | 用户问题，指定Agent需要回答的具体问题 |
| `context_prompt` | string | 上下文提示，提供额外的分析背景和要求 |
| `output_format` | string | 输出格式要求，指定回复的结构和风格 |

## 🔧 支持的Agent类型

### 1. rights_issue - 供股专家
**专业领域**: 供股事件分析
**核心能力**:
- 供股价格公平性评估
- 股权稀释影响计算
- 理论除权价计算
- 认购权价值分析

**推荐问题示例**:
```json
{
  "user_question": "请分析这次供股的稀释影响和投资价值",
  "context_prompt": "重点关注供股价折让程度和对现有股东的影响"
}
```

### 2. placement - 配股专家
**专业领域**: 配股事件分析
**核心能力**:
- 配售价格合理性评估
- 投资者影响分析
- 资金用途评价
- 股权结构变化分析

**推荐问题示例**:
```json
{
  "user_question": "评估这次配股的价格和条件是否合理",
  "context_prompt": "分析配售价相对市价的折让和资金用途的合理性"
}
```

### 3. consolidation - 合股专家
**专业领域**: 合股事件分析
**核心能力**:
- 合股比例影响分析
- 股价调整预期
- 流动性影响评估
- 技术指标调整

**推荐问题示例**:
```json
{
  "user_question": "分析合股对股价和流动性的影响",
  "context_prompt": "重点评估合股后的交易活跃度变化和投资者接受度"
}
```

### 4. market - 市场专家
**专业领域**: 市场环境分析
**核心能力**:
- 行业背景分析
- 市场情绪评估
- 类似案例比较
- 宏观环境影响

**推荐问题示例**:
```json
{
  "user_question": "分析当前市场环境对这次企业行动的影响",
  "context_prompt": "考虑行业趋势、投资者情绪和监管环境"
}
```

### 5. summary - 汇总专家
**专业领域**: 综合分析汇总
**核心能力**:
- 多专家意见整合
- 投资建议生成
- 风险收益平衡
- 决策支持

**推荐问题示例**:
```json
{
  "user_question": "基于各专家分析，给出综合投资建议",
  "context_prompt": "请明确回答是否建议投资，预期收益和主要风险"
}
```

## 🔄 执行模式详解

### 并行模式 (parallel)
**适用场景**: 当Agent之间相对独立，可以同时进行分析时

**优势**:
- ⚡ 执行速度快
- 🔄 资源利用率高
- 💪 适合大规模分析

**示例配置**:
```json
{
  "execution_mode": "parallel",
  "enabled_agents": ["rights_issue", "placement", "consolidation", "market"]
}
```

**执行流程**:
```
开始 → [供股专家 | 配股专家 | 合股专家 | 市场专家] → 汇总专家 → 结束
```

### 顺序模式 (sequential)
**适用场景**: 当Agent之间有依赖关系，或需要基于前一个Agent的结果进行分析时

**优势**:
- 🎯 分析更深入
- 🔗 上下文传递更好
- 📊 结果更连贯

**示例配置**:
```json
{
  "execution_mode": "sequential",
  "enabled_agents": ["market", "rights_issue", "summary"]
}
```

**执行流程**:
```
开始 → 市场专家 → 供股专家 → 汇总专家 → 结束
```

## 📝 实际使用案例

### 案例1: 深度供股分析
**场景**: 对腾讯控股的供股进行全面深度分析

```json
{
  "action_type": "rights_issue",
  "stock_code": "00700",
  "company_name": "腾讯控股",
  "workflow_name": "腾讯供股深度分析",
  "description": "重点关注稀释影响、市场反应和投资价值",
  "enabled_agents": ["market", "rights_issue", "summary"],
  "execution_mode": "sequential",
  "global_context": "腾讯是港股科技龙头，近期受监管影响，投资者关注供股资金用途和业务恢复",
  "agent_configs": {
    "market": {
      "system_prompt": "你是港股科技行业专家，深度了解腾讯的业务模式和行业地位",
      "user_question": "分析当前港股科技股的投资环境，以及腾讯供股的市场背景",
      "context_prompt": "重点考虑：监管环境变化、行业估值水平、竞争对手表现、机构投资者态度"
    },
    "rights_issue": {
      "system_prompt": "你是供股分析专家，特别擅长大市值公司的供股分析",
      "user_question": "基于市场专家的分析，详细评估腾讯这次供股的稀释影响和投资价值",
      "context_prompt": "结合市场环境，重点分析：供股价公平性、资金用途合理性、对股价的预期影响"
    },
    "summary": {
      "system_prompt": "你是资深投资顾问，专门为机构投资者提供港股投资建议",
      "user_question": "综合市场和供股专家的分析，给出明确的投资建议和操作策略",
      "context_prompt": "请明确回答：1)是否建议参与供股 2)预期股价表现 3)投资风险等级 4)持有策略建议"
    }
  }
}
```

### 案例2: 快速配股评估
**场景**: 对中小市值公司配股进行快速评估

```json
{
  "action_type": "placement",
  "stock_code": "01234",
  "workflow_name": "快速配股评估",
  "enabled_agents": ["placement", "market"],
  "execution_mode": "parallel",
  "global_context": "中小市值公司，需要快速评估配股的合理性和市场反应",
  "agent_configs": {
    "placement": {
      "user_question": "这次配股的价格和条件是否公平？",
      "context_prompt": "重点关注配售价折让程度和资金用途"
    },
    "market": {
      "user_question": "市场对这类中小企业配股的一般反应如何？",
      "context_prompt": "分析类似规模公司的配股表现"
    }
  }
}
```

### 案例3: 比较分析工作流
**场景**: 比较多个企业的类似企业行动

```json
{
  "action_type": "rights_issue",
  "stock_code": "00700",
  "workflow_name": "供股比较分析",
  "enabled_agents": ["rights_issue", "market", "summary"],
  "execution_mode": "sequential",
  "global_context": "将腾讯的供股与同行业其他公司的供股进行比较分析",
  "agent_configs": {
    "market": {
      "user_question": "近期港股科技公司的供股案例有哪些？市场反应如何？",
      "context_prompt": "收集阿里巴巴、美团、小米等公司的类似案例"
    },
    "rights_issue": {
      "user_question": "相比同行业公司，腾讯这次供股的条件如何？",
      "context_prompt": "从供股价折让、认购比例、资金用途等维度进行比较"
    },
    "summary": {
      "user_question": "基于比较分析，腾讯供股的投资价值如何？",
      "context_prompt": "给出相对投资价值评估和选择建议"
    }
  }
}
```

## 📊 响应格式说明

### 成功响应结构

```json
{
  "success": true,
  "timestamp": "2024-08-13T14:30:00",
  "request_summary": {
    "workflow_name": "深度供股分析",
    "action_type": "rights_issue",
    "stock_code": "00700",
    "enabled_agents": ["rights_issue", "market", "summary"],
    "execution_mode": "sequential"
  },
  "result": {
    "analysis_type": "custom_workflow",
    "workflow_result": {
      "workflow_metadata": {
        "workflow_name": "深度供股分析",
        "execution_mode": "sequential",
        "completion_time": "2024-08-13T14:32:15",
        "completed_steps": ["initialize", "validate_config", "execute_agents", "quality_check", "generate_summary", "finalize_results"]
      },
      "agent_results": {
        "rights_issue": {
          "custom_analysis": "详细的供股分析结果...",
          "agent_type": "rights_issue"
        },
        "market": {
          "market_environment": "市场环境分析结果...",
          "industry_outlook": "行业前景评估..."
        },
        "summary": {
          "comprehensive_summary": "综合分析汇总...",
          "investment_recommendation": "投资建议..."
        }
      },
      "quality_metrics": {
        "preliminary_insights": {
          "quality_score": 0.95,
          "total_agents": 3,
          "successful_agents": 3,
          "failed_agents": 0
        },
        "confidence_scores": {
          "rights_issue": 0.92,
          "market": 0.88,
          "summary": 0.90
        }
      }
    }
  }
}
```

### 错误响应格式

```json
{
  "success": false,
  "error": "自定义工作流分析过程中发生错误",
  "detail": "具体错误信息",
  "timestamp": "2024-08-13T14:30:00"
}
```

## ⚡ 性能优化建议

### 1. Agent选择优化
- **精确选择**: 只启用与分析目标相关的Agent
- **避免冗余**: 不要同时启用功能重叠的Agent
- **依赖管理**: 合理设置Agent之间的依赖关系

### 2. 执行模式选择
- **并行优先**: 当Agent相对独立时，优先选择并行模式
- **顺序深度**: 需要深度分析时，选择顺序模式
- **混合策略**: 可以分阶段使用不同执行模式

### 3. 提示词优化
- **具体明确**: 提示词要具体明确，避免模糊表达
- **结构化**: 使用结构化的问题和要求
- **长度适中**: 避免过长的提示词影响处理效率

## 🔍 最佳实践

### 1. 工作流设计原则
- **目标导向**: 明确分析目标，设计相应的工作流
- **层次清晰**: 从宏观到微观，从通用到专业
- **结果可用**: 确保输出结果能够支持决策

### 2. 提示词编写技巧
- **角色定位**: 明确定义每个Agent的专业角色
- **任务具体**: 提出具体的分析任务和问题
- **上下文丰富**: 提供充分的背景信息和约束条件
- **格式要求**: 指定期望的输出格式和结构

### 3. 质量控制策略
- **多重验证**: 使用多个Agent交叉验证重要结论
- **置信度评估**: 关注各Agent的置信度评分
- **重试机制**: 合理设置重试次数和条件

## 🚨 注意事项

### 1. 资源消耗
- 自定义工作流会消耗更多计算资源
- 并行执行对系统并发能力要求较高
- 复杂工作流的执行时间较长

### 2. 配置复杂性
- 配置参数较多，需要仔细规划
- Agent之间的依赖关系需要合理设计
- 提示词的质量直接影响分析效果

### 3. 结果解读
- 自定义分析结果可能与标准分析有所不同
- 需要结合具体配置来理解分析结果
- 注意区分不同Agent的专业领域和局限性

## 🎯 总结

自定义工作流系统为您提供了强大的Agent编排能力，让您能够：

1. **完全控制分析流程** - 自定义Agent选择、执行顺序和参数
2. **个性化分析需求** - 为每个Agent设置专门的提示词和问题  
3. **灵活适应场景** - 支持不同复杂度和深度的分析需求
4. **质量保证** - 内置质量控制和重试机制

通过合理配置和使用，您可以获得比标准分析更精准、更符合特定需求的分析结果。建议从简单配置开始，逐步探索更复杂的工作流设计。
