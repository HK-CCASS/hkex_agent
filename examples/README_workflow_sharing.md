# 三Agent工作流分享系统使用指南

## 🎯 概述

三Agent工作流分享系统是基于HKEX多Agent分析系统构建的高级功能，专门为供股、配股和总结分析提供标准化的工作流模板和分享机制。通过这个系统，您可以：

- 🔄 **标准化分析流程**: 使用预定义的三Agent模板进行一致性分析
- 📋 **灵活配置选项**: 支持基础、深度、并行等多种分析模式
- 🌐 **多种分享方式**: JSON配置、Python客户端、Web界面
- 🎯 **专业分析结果**: 获得机构级的供股和配股分析报告

## 📁 文件结构

```
examples/
├── shared_workflow_templates.json      # JSON配置模板库
├── shared_workflow_client.py           # Python API客户端
├── shared_workflow_web.html           # Web界面示例
└── README_workflow_sharing.md         # 本使用指南
```

## 🚀 快速开始

### 方式1: Python客户端（推荐）

```python
from shared_workflow_client import TripleAgentWorkflowClient

# 1. 创建客户端
client = TripleAgentWorkflowClient()

# 2. 执行基础分析
result = client.execute_template(
    template_name="basic_triple_agent",
    stock_code="00700",
    company_name="腾讯控股",
    action_type="rights_issue"
)

# 3. 分析结果
client.analyze_results(result)
```

### 方式2: Web界面

1. 打开 `shared_workflow_web.html`
2. 填入股票代码和公司名称
3. 选择分析模板（基础/深度/快速）
4. 点击"执行分析"
5. 查看实时分析结果

### 方式3: 直接API调用

```bash
curl -X POST "http://localhost:8168/api/v1/analyze/custom-workflow" \
  -H "Content-Type: application/json" \
  -d '{
    "action_type": "rights_issue",
    "stock_code": "00700",
    "company_name": "腾讯控股",
    "workflow_name": "基础三Agent分析",
    "enabled_agents": ["rights_issue", "placement", "summary"],
    "execution_mode": "sequential"
  }'
```

## 📋 模板详解

### 1. basic_triple_agent - 基础三Agent分析

**适用场景**: 日常分析、初步评估  
**执行模式**: 顺序执行  
**分析深度**: 标准

**Agent配置**:
- 🏦 **供股专家**: 核心要素和财务影响分析
- 📈 **配股专家**: 配售安排合理性评估
- 📋 **总结专家**: 综合投资建议

**使用示例**:
```python
result = client.execute_template(
    template_name="basic_triple_agent",
    stock_code="00939",
    company_name="建设银行",
    action_type="rights_issue"
)
```

### 2. advanced_triple_agent - 深度三Agent分析

**适用场景**: 机构研究、重要决策  
**执行模式**: 顺序执行  
**分析深度**: 专业级

**特色功能**:
- 📊 定量计算和定性评估
- 🔍 精确稀释效应计算
- 📈 与历史案例对比分析
- 💼 机构级投资建议

**使用示例**:
```python
result = client.execute_template(
    template_name="advanced_triple_agent",
    stock_code="00700",
    company_name="腾讯控股",
    action_type="rights_issue"
)
```

### 3. parallel_triple_agent - 并行三Agent分析

**适用场景**: 快速决策、批量分析  
**执行模式**: 并行执行  
**分析深度**: 高效精准

**优势**:
- ⚡ 执行速度快（约节省40%时间）
- 🎯 关键要点聚焦
- 📋 简洁明了的结论

**使用示例**:
```python
result = client.execute_template(
    template_name="parallel_triple_agent",
    stock_code="02318",
    company_name="中国平安",
    action_type="placement"
)
```

### 4. custom_triple_agent - 自定义模板

**适用场景**: 特殊需求、行业定制  
**执行模式**: 可配置  
**分析深度**: 完全自定义

**自定义参数示例**:
```python
custom_params = {
    "execution_mode": "sequential",
    "global_context": "银行业供股需要特别关注监管要求",
    "rights_issue_system_prompt": "你是银行业供股分析专家...",
    "rights_issue_question": "请分析银行供股的监管背景...",
    # ... 更多自定义参数
}

result = client.execute_template(
    template_name="custom_triple_agent",
    stock_code="00939",
    company_name="建设银行",
    custom_params=custom_params
)
```

## 🔧 Python客户端详细使用

### 基础功能

```python
from shared_workflow_client import TripleAgentWorkflowClient

# 创建客户端
client = TripleAgentWorkflowClient("http://localhost:8168")

# 查看可用模板
templates = client.list_templates()
print("可用模板:", templates)

# 获取模板详情
template = client.get_template("basic_triple_agent")
print("模板配置:", template)
```

### 自定义配置

```python
# 自定义模板参数
config = client.customize_template(
    template_name="basic_triple_agent",
    stock_code="00700",
    company_name="腾讯控股",
    action_type="rights_issue"
)

# 直接执行自定义配置
result = client.execute_workflow(config)
```

### 批量分析

```python
# 定义股票列表
stocks = [
    {"code": "00700", "name": "腾讯控股", "type": "rights_issue"},
    {"code": "00939", "name": "建设银行", "type": "rights_issue"},
    {"code": "02318", "name": "中国平安", "type": "placement"}
]

# 批量执行
results = []
for stock in stocks:
    result = client.execute_template(
        template_name="basic_triple_agent",
        stock_code=stock["code"],
        company_name=stock["name"],
        action_type=stock["type"]
    )
    results.append(result)
    
    # 简单结果统计
    if "error" not in result:
        quality_score = result.get("result", {}).get("workflow_result", {}).get("quality_metrics", {}).get("preliminary_insights", {}).get("quality_score", 0)
        print(f"{stock['name']}: 质量评分 {quality_score:.2f}")
```

## 🌐 Web界面使用指南

### 界面功能

1. **配置面板**: 
   - 股票代码和公司名称输入
   - 行动类型选择（供股/配股/合股）
   - 模板选择（基础/深度/快速）
   - 工作流名称自定义

2. **模板预览**:
   - Agent配置预览
   - 执行模式显示
   - 全局上下文预览

3. **结果展示**:
   - 实时执行状态
   - 质量评估指标
   - 分Agent结果展示

### 操作步骤

1. **基础配置**:
   ```
   股票代码: 00700
   公司名称: 腾讯控股
   行动类型: 供股 (Rights Issue)
   ```

2. **选择模板**:
   - 点击模板卡片选择分析类型
   - 查看右侧预览更新

3. **执行分析**:
   - 点击"🚀 执行分析"按钮
   - 等待分析完成（通常1-3分钟）

4. **查看结果**:
   - 质量评分和执行时间
   - 各Agent详细分析结果
   - 可展开查看完整内容

### 高级功能

- **💾 保存配置**: 导出当前配置为JSON文件
- **📁 加载模板**: 从本地JSON文件加载配置
- **🔄 模板切换**: 快速切换不同分析模式

## 📊 结果解读指南

### 质量评估指标

```json
{
  "quality_metrics": {
    "preliminary_insights": {
      "quality_score": 0.95,        // 总体质量评分 (0-1)
      "successful_agents": 3,       // 成功执行的Agent数量
      "failed_agents": 0,           // 失败的Agent数量
      "total_agents": 3             // 总Agent数量
    },
    "confidence_scores": {
      "rights_issue": 0.92,         // 供股专家置信度
      "placement": 0.88,            // 配股专家置信度  
      "summary": 0.90               // 总结专家置信度
    }
  }
}
```

### Agent结果字段

#### 供股专家 (rights_issue)
```json
{
  "custom_analysis": "详细的供股分析...",
  "analysis_result": "标准格式分析结果...",
  "structured_data": {...},         // ClickHouse查询数据
  "related_documents_count": 25,    // 相关文档数量
  "execution_time": 45.2           // 执行时间(秒)
}
```

#### 配股专家 (placement)
```json
{
  "custom_analysis": "配股评估分析...",
  "analysis_result": "配股影响评估...",
  "execution_time": 38.7
}
```

#### 总结专家 (summary)
```json
{
  "comprehensive_summary": "综合分析汇总...",
  "investment_recommendation": "投资建议...",
  "execution_time": 28.3
}
```

## ⚙️ 高级配置

### 自定义Agent提示词

```python
# 创建银行业专用配置
banking_config = {
    "action_type": "rights_issue",
    "stock_code": "00939",
    "company_name": "建设银行",
    "workflow_name": "银行业供股专项分析",
    "enabled_agents": ["rights_issue", "placement", "summary"],
    "execution_mode": "sequential",
    "global_context": "银行业供股需要特别关注监管要求和资本充足率影响",
    "agent_configs": {
        "rights_issue": {
            "system_prompt": "你是银行业供股分析专家，深度了解银行业监管和资本要求。",
            "user_question": "请分析银行供股的监管背景和资本充足率影响",
            "context_prompt": "重点关注：巴塞尔协议要求、核心一级资本比率、监管批准程序",
            "output_format": "银行业专业分析报告格式"
        }
    }
}

# 执行自定义配置
result = client.execute_workflow(banking_config)
```

### 模板定制化

您可以修改 `shared_workflow_templates.json` 来创建自己的模板：

```json
{
  "workflow_templates": {
    "my_custom_template": {
      "name": "我的自定义模板",
      "description": "针对特定需求的自定义分析流程",
      "config": {
        "enabled_agents": ["rights_issue", "market", "summary"],
        "execution_mode": "sequential",
        "global_context": "自定义全局背景...",
        "agent_configs": {
          // 自定义Agent配置
        }
      }
    }
  }
}
```

## 🔍 故障排除

### 常见问题

1. **连接失败**:
   ```python
   # 检查服务器状态
   import requests
   try:
       response = requests.get("http://localhost:8168/health")
       print("服务器状态:", response.status_code)
   except:
       print("服务器未启动或地址错误")
   ```

2. **模板加载失败**:
   ```python
   # 检查模板文件
   import os
   template_path = "shared_workflow_templates.json"
   if os.path.exists(template_path):
       print("模板文件存在")
   else:
       print("模板文件缺失")
   ```

3. **执行超时**:
   ```python
   # 增加超时时间
   client = TripleAgentWorkflowClient()
   client.session.timeout = 600  # 10分钟
   ```

### 错误代码对照

| 错误代码 | 说明 | 解决方案 |
|---------|------|----------|
| 400 | 请求参数错误 | 检查必填字段和数据格式 |
| 404 | 股票代码不存在 | 确认股票代码格式正确 |
| 500 | 服务器内部错误 | 查看服务器日志，稍后重试 |
| timeout | 请求超时 | 增加超时时间或选择快速模板 |

## 📈 性能优化建议

### 1. 模板选择策略
- **日常分析**: 使用 `basic_triple_agent`
- **重要决策**: 使用 `advanced_triple_agent`  
- **快速评估**: 使用 `parallel_triple_agent`
- **批量处理**: 使用 `parallel_triple_agent` + 适当延迟

### 2. 批量分析优化
```python
import time

# 批量分析时添加延迟
for stock in stocks:
    result = client.execute_template(...)
    time.sleep(2)  # 避免服务器过载
```

### 3. 结果缓存
```python
import json
from datetime import datetime

# 保存结果到本地
def save_result(stock_code, result):
    filename = f"result_{stock_code}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    with open(filename, 'w', encoding='utf-8') as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
```

## 🎯 最佳实践

### 1. 工作流设计原则
- **目标明确**: 根据分析目的选择合适的模板
- **参数适配**: 为不同行业和公司规模调整参数
- **结果验证**: 对比多个模板的分析结果

### 2. 模板复用策略
- **标准化**: 为常见场景建立标准模板
- **参数化**: 使用自定义参数适应特殊需求
- **版本管理**: 为模板建立版本控制

### 3. 团队协作
```python
# 团队共享配置
team_templates = {
    "analyst_basic": "基础分析师模板",
    "senior_deep": "高级分析师模板", 
    "manager_summary": "投资经理模板"
}

# 权限控制
def get_available_templates(user_role):
    if user_role == "senior":
        return ["basic_triple_agent", "advanced_triple_agent"]
    elif user_role == "manager":
        return ["advanced_triple_agent", "parallel_triple_agent"]
    else:
        return ["basic_triple_agent"]
```

## 📝 示例库

### 完整示例: 港股科技股分析

```python
def analyze_tech_stock(stock_code, company_name):
    """分析港股科技股的供股事件"""
    
    client = TripleAgentWorkflowClient()
    
    # 使用深度分析模板
    result = client.execute_template(
        template_name="advanced_triple_agent",
        stock_code=stock_code,
        company_name=company_name,
        action_type="rights_issue"
    )
    
    # 分析结果
    if "error" not in result:
        workflow_result = result["result"]["workflow_result"]
        quality_score = workflow_result["quality_metrics"]["preliminary_insights"]["quality_score"]
        
        print(f"=== {company_name} ({stock_code}) 供股分析 ===")
        print(f"质量评分: {quality_score:.2f}")
        
        # 提取关键结论
        agent_results = workflow_result["agent_results"]
        
        if "summary" in agent_results:
            summary = agent_results["summary"].get("comprehensive_summary", "")
            print(f"投资建议: {summary[:200]}...")
            
        return True
    else:
        print(f"分析失败: {result['error']}")
        return False

# 执行分析
success = analyze_tech_stock("00700", "腾讯控股")
```

### 批量比较分析

```python
def compare_multiple_stocks(stocks):
    """比较多只股票的供股条件"""
    
    client = TripleAgentWorkflowClient()
    results = {}
    
    for stock in stocks:
        print(f"正在分析 {stock['name']}...")
        
        result = client.execute_template(
            template_name="basic_triple_agent",
            stock_code=stock['code'],
            company_name=stock['name'],
            action_type="rights_issue"
        )
        
        if "error" not in result:
            quality_score = result["result"]["workflow_result"]["quality_metrics"]["preliminary_insights"]["quality_score"]
            results[stock['code']] = {
                'name': stock['name'],
                'quality_score': quality_score,
                'result': result
            }
        
        time.sleep(2)  # 避免请求过快
    
    # 排序显示结果
    sorted_results = sorted(results.items(), key=lambda x: x[1]['quality_score'], reverse=True)
    
    print("\n=== 分析结果排序 ===")
    for code, data in sorted_results:
        print(f"{data['name']} ({code}): 质量评分 {data['quality_score']:.2f}")
    
    return results

# 使用示例
stocks = [
    {"code": "00700", "name": "腾讯控股"},
    {"code": "00939", "name": "建设银行"},
    {"code": "02318", "name": "中国平安"}
]

comparison_results = compare_multiple_stocks(stocks)
```

## 🎓 学习资源

### 相关文档
- [HKEX自定义工作流使用指南](../docs/custom_workflow_guide.md)
- [Agent能力说明文档](../docs/agent_capabilities.md)
- [API接口文档](../docs/api_reference.md)

### 技术支持
- 🐛 **问题反馈**: 在项目GitHub页面提交Issue
- 💬 **技术讨论**: 加入项目技术交流群
- 📧 **商务合作**: 联系项目维护团队

---

## 📄 更新日志

### v1.0.0 (2025-08-15)
- ✅ 初始版本发布
- ✅ 支持基础、深度、并行三种模板
- ✅ 完整的Python客户端
- ✅ Web界面示例
- ✅ 自定义配置支持

### 下个版本计划
- 🔄 增加更多行业特定模板
- 📊 增强结果可视化
- 🔍 添加结果对比功能
- 🎯 优化执行性能

---

**📞 技术支持**: 如有任何问题，请查看项目文档或联系技术团队  
**⭐ 项目地址**: [HKEX Agent 项目仓库]  
**📚 完整文档**: [在线文档中心]