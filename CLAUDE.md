# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## 系统概述

HKEX智能分析系统是一个基于多Agent架构的AI驱动金融分析平台，专门用于分析港交所的企业行动（供股、配股、合股、半新股）。系统采用FastAPI + LangGraph + Milvus + ClickHouse技术栈。

## 常用开发命令

### 环境管理
```bash
# 安装依赖
pip install -r requirements.txt

# 启动基础服务
docker-compose -f docker-compose.milvus.yml up -d
docker-compose -f docker-compose.clickhouse.yml up -d

# 初始化数据库
python scripts/init_clickhouse.py
python scripts/init_milvus.py
```

### 开发服务
```bash
# 启动开发服务器
uvicorn main:app --host 0.0.0.0 --port 8168 --reload

# 启动生产服务器
uvicorn main:app --host 0.0.0.0 --port 8168 --workers 4
```

### 测试命令
```bash
# 运行所有测试
python tests/run_tests.py --mode unit --coverage --verbose

# 运行特定测试
python tests/run_tests.py --mode specific --pattern "test_agents"

# 测试特定组件
python scripts/test_placement_expert_v1.py
python scripts/test_rights_issue_expert_v2.py
```

### 数据处理
```bash
# 处理PDF文档
python scripts/process_documents.py

# 加载CSV数据
python scripts/load_csv_data.py

# 上传特定类型文档
python scripts/upload_placement_only.py
python scripts/upload_consolidation_only.py
```

### 调试工具
```bash
# 向量搜索诊断
python scripts/diagnose_vector_search_issue.py
python scripts/simple_vector_diagnosis.py

# 数据库结构检查
python scripts/check_database_structure.py
python scripts/check_vectorization_completeness.py
```

## 核心架构

### 多Agent系统架构
```
FastAPI应用层 (main.py)
    ↓
MultiAgentCoordinator (services/agents/multi_agent_coordinator.py)
    ↓
AgentsManager (services/agents/agent_manager.py)
    ↓
6个专家Agent:
  - placement_expert_v1.py (配股专家)
  - rights_issue_expert_v2.py (供股专家)
  - consolidation_expert_v1.py (合股专家)
  - stock_split_expert_v1.py (拆股专家)
  - halfnew_stock_expert_v1.py (半新股专家)
  - market_expert_v1.py (市场专家)
```

### 核心服务组件

#### 1. Agent系统 (services/agents/)
- **BaseExpertAgent**: 所有专家的基类，定义统一接口
- **MultiAgentCoordinator**: 多Agent协调器，负责任务分发和结果聚合
- **AgentsManager**: Agent生命周期管理

#### 2. 数据提取器 (services/agents/capabilities/extractors/)
每个业务类型都有专门的提取器：
- `placement_*_extractor.py` - 配股相关数据提取
- `rights_issue_*_extractor.py` - 供股相关数据提取
- `consolidation_*_extractor.py` - 合股相关数据提取
- `stock_split_*_extractor.py` - 拆股相关数据提取
- `halfnew_*_extractor.py` - 半新股相关数据提取

#### 3. 工具系统 (services/tools/)
- `clickhouse_query_tool.py` - ClickHouse查询工具
- `vector_search_tool.py` - Milvus向量搜索工具
- `enhanced_vector_search_tool.py` - 增强向量搜索
- `financial_calculator.py` - 财务计算工具
- `stock_data_tool.py` - 股票数据工具

#### 4. 引擎系统 (services/engines/)
- `async_extraction_engine.py` - 异步提取引擎
- `async_retrieval_engine.py` - 异步检索引擎
- `async_rerank_engine.py` - 异步重排序引擎
- `result_aggregator.py` - 结果聚合器

#### 5. 数据存储
- **Milvus**: 向量数据库，存储文档embedding
- **ClickHouse**: 时序数据库，存储结构化数据
- **集合策略**: 每个业务Agent使用独立集合 (placement_expert, rights_expert等)

### 关键设计原则

1. **一个业务Agent对应一个专用集合** - 避免跨业务域数据耦合
2. **异步处理** - 所有Agent和工具都支持异步操作
3. **知识驱动分析** - 基于历史文档和案例的智能增强
4. **质量控制** - 5维度质量评估体系
5. **模块化设计** - 每个组件职责单一，易于扩展

## 环境配置

### 必需的环境变量
```env
# SiliconFlow API (必须)
SILICONFLOW_API_KEY=your_api_key_here
SILICONFLOW_API_BASE=https://api.siliconflow.cn/v1

# 数据库连接
CLICKHOUSE_HOST=localhost
CLICKHOUSE_PORT=9010
MILVUS_HOST=localhost
MILVUS_PORT=19530
```

### 模型配置
- **嵌入模型**: Qwen/Qwen3-Embedding-8B (4096维)
- **LLM模型**: Qwen/Qwen2.5-72B-Instruct
- **最大Token**: 8192
- **Temperature**: 0.7

## API接口

### 核心分析接口
- `POST /api/v1/analyze/corporate-action` - 基础企业行动分析
- `POST /api/v1/analyze/knowledge-enhanced` - 知识增强分析
- `POST /api/v1/analyze/comprehensive` - 综合多专家分析
- `POST /api/v1/analyze/batch` - 批量并发分析

### 系统监控接口
- `GET /health` - 系统健康检查
- `GET /api/v1/system/status` - 详细系统状态
- `GET /api/v1/system/agents` - Agent信息查询

## 开发注意事项

### 代码组织
- 新Agent必须继承`BaseExpertAgent`
- 新业务类型需要创建专用Milvus集合
- 遵循异步编程模式
- 所有公共方法需要类型注解

### 测试策略
- 单元测试覆盖所有Agent和工具
- 集成测试验证工作流
- 性能测试确保响应时间<5秒
- 使用`scripts/`下的调试脚本进行问题诊断

### 数据安全
- 禁止硬编码API密钥
- 使用环境变量管理敏感配置
- 遵循最小权限原则

### 性能优化
- 向量搜索使用异步批处理
- ClickHouse查询使用连接池
- LLM调用使用请求缓存
- 合理设置超时和重试机制

## 故障排查

### 常见问题诊断
1. **向量搜索返回空结果** → 运行 `python scripts/diagnose_vector_search_issue.py`
2. **数据提取失败** → 运行 `python scripts/check_database_structure.py`
3. **Agent响应异常** → 检查 `services/agents/` 下对应Agent日志
4. **Milvus连接问题** → 确认docker服务状态和网络连接

### 日志查看
```bash
# 应用日志
tail -f logs/app.log

# Docker服务日志
docker-compose logs -f milvus-standalone
docker-compose logs -f clickhouse-server
```

## 扩展开发

### 添加新Agent
1. 继承 `BaseExpertAgent` 类
2. 实现必需的抽象方法
3. 创建专用Milvus集合
4. 注册到 `MultiAgentCoordinator`
5. 添加相应测试用例

### 扩展API接口
1. 在 `main.py` 中添加新端点
2. 定义请求/响应模型
3. 集成到协调器调用
4. 添加API测试用例

### 新增数据提取器
1. 在 `services/agents/capabilities/extractors/` 下创建新提取器
2. 继承基础提取器类
3. 实现特定业务逻辑
4. 添加到对应Agent的能力列表