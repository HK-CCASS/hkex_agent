# HKEX智能分析系统 API文档

## 📡 API概述

HKEX智能分析系统提供RESTful API接口，支持企业行动的智能分析和数据查询。所有API均支持JSON格式的请求和响应。

**基础URL**: `http://localhost:8168`  
**API版本**: v1  
**内容类型**: `application/json`

## 🌟 API功能矩阵

| API类别 | 接口数量 | 主要功能 | 技术特色 |
|---------|---------|----------|----------|
| **系统监控** | 3个 | 健康检查、状态监控、Agent管理 | 实时监控 |
| **基础分析** | 1个 | 单一企业行动分析 | 快速响应 |
| **高级分析** | 4个 | 综合、工作流、质量控制、知识增强 | AI驱动 |
| **批量处理** | 2个 | 批量分析、事件比较 | 并发处理 |
| **洞察服务** | 1个 | 市场洞察获取 | 专家洞察 |

## 🔍 系统监控API

### 1. 健康检查

**接口**: `GET /health`  
**描述**: 检查系统整体健康状态

**响应示例**:
```json
{
  "status": "healthy",
  "timestamp": "2024-08-13T10:30:00.000Z",
  "system_health": {
    "coordinator_status": "running",
    "analysis_history_count": 0,
    "manager_status": {
      "total_agents": 5,
      "available_agents": 5,
      "total_loaded_workflows": 1
    },
    "workflow_engine_status": "initialized",
    "quality_controller_status": "initialized",
    "knowledge_base_status": "initialized"
  }
}
```

### 2. 系统状态详情

**接口**: `GET /api/v1/system/status`  
**描述**: 获取详细的系统运行状态

**响应示例**:
```json
{
  "agents": {
    "total_agents": 5,
    "available_agents": 5,
    "agent_types": ["rights_issue", "placement", "consolidation", "market", "summary"]
  },
  "timestamp": "2024-08-13T10:30:00.000Z"
}
```

### 3. Agent信息查询

**接口**: `GET /api/v1/system/agents`  
**描述**: 获取所有Agent的详细信息

**响应示例**:
```json
{
  "agents": [
    {
      "agent_id": "rights_issue_expert",
      "name": "供股专家",
      "role": "rights_issue_expert",
      "description": "专门分析供股事件的影响和风险",
      "capabilities": ["供股事件分析", "股东权益影响评估"],
      "status": "active"
    }
  ],
  "total_count": 5,
  "timestamp": "2024-08-13T10:30:00.000Z"
}
```

## 🎯 基础分析API

### 企业行动分析

**接口**: `POST /api/v1/analyze/corporate-action`  
**描述**: 分析单一企业行动事件

**请求体**:
```json
{
  "action_type": "rights_issue",
  "stock_code": "00700",
  "company_name": "腾讯控股",
  "event_date": "2024-08-13"
}
```

**请求参数说明**:
- `action_type` (必需): 企业行动类型，可选值: `rights_issue`, `placement`, `consolidation`
- `stock_code` (必需): 股票代码，至少4位数字
- `company_name` (可选): 公司名称
- `event_date` (可选): 事件日期，格式: YYYY-MM-DD

**响应示例**:
```json
{
  "success": true,
  "timestamp": "2024-08-13T10:30:00.000Z",
  "request": {
    "action_type": "rights_issue",
    "stock_code": "00700",
    "company_name": "腾讯控股",
    "event_date": "2024-08-13"
  },
  "result": {
    "analysis_summary": {
      "stock_code": "00700",
      "company_name": "腾讯控股",
      "action_type": "rights_issue",
      "analysis_time": "2024-08-13T10:30:00.000Z",
      "confidence_score": 0.85
    },
    "expert_analysis": {
      "rights_issue_impact": "...",
      "market_environment": "...",
      "risk_assessment": "..."
    },
    "investment_recommendation": {
      "overall_recommendation": "推荐",
      "confidence": 0.8,
      "risk_level": "中等",
      "reasoning": "基于分析结果的推荐理由"
    }
  }
}
```

## 🧠 高级分析API

### 1. 综合多专家分析

**接口**: `POST /api/v1/analyze/comprehensive`  
**描述**: 调用多个专家Agent进行综合分析

**请求体**: 同基础分析API

**查询参数**:
- `include_summary` (可选): 是否包含汇总分析，默认 `true`

**响应特色**:
```json
{
  "result": {
    "expert_analyses": {
      "rights_issue": { "分析结果": "..." },
      "market": { "分析结果": "..." },
      "summary": { "汇总分析": "..." }
    },
    "comprehensive_insights": "...",
    "cross_expert_validation": "..."
  }
}
```

### 2. LangGraph工作流分析

**接口**: `POST /api/v1/analyze/workflow`  
**描述**: 使用LangGraph工作流引擎进行智能分析

**请求体**: 同基础分析API

**响应特色**:
```json
{
  "result": {
    "workflow_execution": {
      "workflow_id": "workflow_123",
      "execution_steps": ["validation", "analysis", "quality_check"],
      "total_execution_time": 4.2,
      "workflow_status": "completed"
    },
    "state_transitions": [...],
    "analysis_result": { "分析结果": "..." }
  }
}
```

### 3. 质量控制分析

**接口**: `POST /api/v1/analyze/quality-controlled`  
**描述**: 执行质量控制的智能分析，包括质量评估和自动重试

**请求体**: 同基础分析API

**响应特色**:
```json
{
  "result": {
    "analysis_type": "quality_controlled",
    "base_analysis": { "基础分析结果": "..." },
    "quality_report": {
      "report_summary": {
        "overall_quality_score": 0.85,
        "is_acceptable": true,
        "quality_level": "良好"
      },
      "detailed_scores": {
        "completeness": { "score": 0.9, "feedback": "..." },
        "consistency": { "score": 0.8, "feedback": "..." },
        "confidence": { "score": 0.85, "feedback": "..." }
      }
    },
    "quality_status": "acceptable"
  }
}
```

### 4. 知识增强分析 ⭐

**接口**: `POST /api/v1/analyze/knowledge-enhanced`  
**描述**: 基于专家知识库提供历史背景和相似案例的增强分析

**请求体**: 同基础分析API

**响应特色**:
```json
{
  "result": {
    "analysis_type": "knowledge_enhanced",
    "base_analysis": { "基础分析结果": "..." },
    "expert_knowledge": {
      "rights_issue": {
        "total_entries": 15,
        "knowledge_summary": "相关供股知识摘要",
        "similar_cases": [
          {
            "content": "腾讯控股历史供股案例...",
            "score": 0.92,
            "relevance": "high"
          }
        ]
      }
    },
    "enhanced_analysis": {
      "knowledge_enhancement": {
        "enabled": true,
        "knowledge_sources": ["rights_issue", "market"],
        "confidence_boost": 0.15
      }
    },
    "knowledge_insights": {
      "historical_patterns": [
        {
          "pattern_type": "rights_issue_historical",
          "sample_size": 15,
          "confidence": "medium"
        }
      ],
      "success_factors": [
        "合理的供股价格设定",
        "充分的市场沟通"
      ],
      "attention_points": [
        "密切关注市场反应",
        "历史案例丰富，建议深入对比分析"
      ]
    }
  }
}
```

## 📊 批量处理API

### 1. 批量分析

**接口**: `POST /api/v1/analyze/batch`  
**描述**: 批量并发处理多个企业行动分析请求

**请求体**:
```json
{
  "requests": [
    {
      "action_type": "rights_issue",
      "stock_code": "00700",
      "company_name": "腾讯控股"
    },
    {
      "action_type": "placement", 
      "stock_code": "00001",
      "company_name": "长和"
    }
  ]
}
```

**响应示例**:
```json
{
  "success": true,
  "result": {
    "batch_id": "batch_20240813_103000",
    "total_requests": 2,
    "completed": 2,
    "failed": 0,
    "execution_time": 6.5,
    "results": [
      {
        "request_index": 0,
        "stock_code": "00700",
        "status": "completed",
        "analysis_result": { "分析结果": "..." }
      }
    ]
  }
}
```

### 2. 事件比较分析

**接口**: `POST /api/v1/analyze/compare`  
**描述**: 比较分析多个相似的企业行动事件

**请求体**:
```json
{
  "events": [
    {
      "action_type": "rights_issue",
      "stock_code": "00700",
      "company_name": "腾讯控股",
      "event_date": "2024-08-13"
    },
    {
      "action_type": "rights_issue",
      "stock_code": "00001", 
      "company_name": "长和",
      "event_date": "2024-08-10"
    }
  ]
}
```

**响应示例**:
```json
{
  "success": true,
  "result": {
    "comparison_type": "similar_events",
    "events_compared": 2,
    "similarity_analysis": {
      "overall_similarity": 0.75,
      "key_differences": [...],
      "common_patterns": [...]
    },
    "comparative_insights": "...",
    "individual_analyses": [...]
  }
}
```

## 💡 洞察服务API

### 市场洞察获取

**接口**: `GET /api/v1/insights/{stock_code}`  
**描述**: 获取指定股票的市场洞察和专家观点

**路径参数**:
- `stock_code`: 股票代码

**查询参数**:
- `include_history` (可选): 是否包含历史分析，默认 `false`
- `limit` (可选): 返回洞察数量限制，默认 `10`

**响应示例**:
```json
{
  "success": true,
  "result": {
    "stock_code": "00700",
    "company_name": "腾讯控股",
    "market_insights": {
      "current_sentiment": "积极",
      "key_trends": [...],
      "expert_opinions": [...],
      "risk_factors": [...]
    },
    "analysis_summary": "...",
    "last_updated": "2024-08-13T10:30:00.000Z"
  }
}
```

## ❌ 错误处理

### 标准错误响应格式

```json
{
  "detail": "错误描述信息"
}
```

### 常见HTTP状态码

| 状态码 | 说明 | 常见原因 |
|--------|------|----------|
| **200** | 成功 | 请求处理成功 |
| **400** | 请求错误 | 参数格式错误、业务规则验证失败 |
| **422** | 验证错误 | 请求体格式不正确、缺少必需字段 |
| **500** | 服务器错误 | 内部处理异常、外部服务不可用 |
| **503** | 服务不可用 | 系统维护、负载过高 |

### 错误示例

#### 1. 参数验证错误 (400)
```json
{
  "detail": "不支持的企业行动类型: invalid_type"
}
```

#### 2. 格式验证错误 (422)
```json
{
  "detail": [
    {
      "type": "missing",
      "loc": ["body", "stock_code"],
      "msg": "Field required",
      "input": null
    }
  ]
}
```

#### 3. 服务器错误 (500)
```json
{
  "detail": "分析过程中发生错误: 数据库连接失败"
}
```

## 🔧 请求/响应规范

### 请求头要求

```http
Content-Type: application/json
Accept: application/json
```

### 企业行动类型

支持的 `action_type` 值：
- `rights_issue` - 供股
- `placement` - 配股  
- `consolidation` - 合股

### 股票代码格式

- **格式**: 至少4位数字
- **示例**: `00700`, `01810`, `09988`
- **验证**: 系统会验证股票代码格式的正确性

### 日期格式

- **格式**: `YYYY-MM-DD`
- **示例**: `2024-08-13`
- **时区**: 所有时间均为UTC

### 响应字段说明

#### 分析结果通用字段

| 字段名 | 类型 | 说明 |
|--------|------|------|
| `success` | boolean | 请求是否成功 |
| `timestamp` | string | 响应时间戳 (ISO 8601) |
| `request` | object | 原始请求参数 |
| `result` | object | 分析结果详情 |

#### 分析摘要字段

| 字段名 | 类型 | 说明 |
|--------|------|------|
| `stock_code` | string | 股票代码 |
| `company_name` | string | 公司名称 |
| `action_type` | string | 企业行动类型 |
| `analysis_time` | string | 分析执行时间 |
| `confidence_score` | number | 分析置信度 (0-1) |

## 📈 性能指标

### API响应时间

| API类型 | 期望响应时间 | 最大响应时间 |
|---------|-------------|-------------|
| **健康检查** | < 100ms | < 500ms |
| **系统状态** | < 200ms | < 1s |
| **基础分析** | < 3s | < 10s |
| **综合分析** | < 5s | < 15s |
| **批量分析** | < 10s | < 30s |
| **知识增强分析** | < 8s | < 20s |

### 并发限制

- **单用户并发**: 10个请求/秒
- **系统总并发**: 100个请求/秒
- **批量分析**: 最大20个事件/请求

### 缓存策略

- **系统状态**: 缓存30秒
- **Agent信息**: 缓存5分钟
- **分析结果**: 缓存1小时（相同参数）

## 🔐 安全考虑

### API访问控制

- 当前版本为开发模式，无认证要求
- 生产环境建议添加API Key认证
- 支持IP白名单限制

### 数据安全

- 所有敏感数据采用HTTPS传输
- 分析结果不包含个人隐私信息
- 系统日志脱敏处理

### 限流保护

- 基于IP的请求频率限制
- 大批量请求的排队处理
- 异常流量的自动熔断

## 📝 使用最佳实践

### 1. 合理选择API接口

```python
# 快速分析 - 使用基础分析
requests.post("/api/v1/analyze/corporate-action", json=data)

# 深度分析 - 使用知识增强分析  
requests.post("/api/v1/analyze/knowledge-enhanced", json=data)

# 批量处理 - 使用批量分析
requests.post("/api/v1/analyze/batch", json={"requests": [...]})
```

### 2. 错误处理和重试

```python
import requests
import time

def analyze_with_retry(data, max_retries=3):
    for attempt in range(max_retries):
        try:
            response = requests.post("/api/v1/analyze/corporate-action", 
                                   json=data, timeout=30)
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            if attempt == max_retries - 1:
                raise
            time.sleep(2 ** attempt)  # 指数退避
```

### 3. 异步并发处理

```python
import asyncio
import aiohttp

async def batch_analyze(requests_list):
    async with aiohttp.ClientSession() as session:
        tasks = []
        for req_data in requests_list:
            task = session.post("/api/v1/analyze/corporate-action", 
                              json=req_data)
            tasks.append(task)
        
        responses = await asyncio.gather(*tasks, return_exceptions=True)
        return responses
```

### 4. 结果缓存

```python
import json
import hashlib
from functools import lru_cache

@lru_cache(maxsize=100)
def cached_analyze(action_type, stock_code, company_name=None):
    data = {
        "action_type": action_type,
        "stock_code": stock_code,
        "company_name": company_name
    }
    response = requests.post("/api/v1/analyze/corporate-action", json=data)
    return response.json()
```

## 🎯 SDK和代码示例

### Python SDK示例

```python
class HKEXAnalyzer:
    def __init__(self, base_url="http://localhost:8168"):
        self.base_url = base_url
        
    def analyze(self, action_type, stock_code, **kwargs):
        """基础分析"""
        data = {"action_type": action_type, "stock_code": stock_code, **kwargs}
        response = requests.post(f"{self.base_url}/api/v1/analyze/corporate-action", 
                               json=data)
        return response.json()
    
    def knowledge_enhanced_analyze(self, action_type, stock_code, **kwargs):
        """知识增强分析"""
        data = {"action_type": action_type, "stock_code": stock_code, **kwargs}
        response = requests.post(f"{self.base_url}/api/v1/analyze/knowledge-enhanced", 
                               json=data)
        return response.json()
    
    def batch_analyze(self, requests_list):
        """批量分析"""
        data = {"requests": requests_list}
        response = requests.post(f"{self.base_url}/api/v1/analyze/batch", json=data)
        return response.json()

# 使用示例
analyzer = HKEXAnalyzer()

# 基础分析
result = analyzer.analyze("rights_issue", "00700", company_name="腾讯控股")

# 知识增强分析
enhanced_result = analyzer.knowledge_enhanced_analyze("rights_issue", "00700")

# 批量分析
batch_result = analyzer.batch_analyze([
    {"action_type": "rights_issue", "stock_code": "00700"},
    {"action_type": "placement", "stock_code": "00001"}
])
```

### JavaScript/Node.js示例

```javascript
class HKEXAnalyzer {
    constructor(baseURL = 'http://localhost:8168') {
        this.baseURL = baseURL;
    }
    
    async analyze(actionType, stockCode, options = {}) {
        const data = { action_type: actionType, stock_code: stockCode, ...options };
        const response = await fetch(`${this.baseURL}/api/v1/analyze/corporate-action`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(data)
        });
        return response.json();
    }
    
    async knowledgeEnhancedAnalyze(actionType, stockCode, options = {}) {
        const data = { action_type: actionType, stock_code: stockCode, ...options };
        const response = await fetch(`${this.baseURL}/api/v1/analyze/knowledge-enhanced`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(data)
        });
        return response.json();
    }
}

// 使用示例
const analyzer = new HKEXAnalyzer();

// 异步分析
analyzer.analyze('rights_issue', '00700', { company_name: '腾讯控股' })
    .then(result => console.log(result))
    .catch(error => console.error(error));
```

---

**📡 HKEX智能分析系统API - 让AI赋能金融分析** 🎯
