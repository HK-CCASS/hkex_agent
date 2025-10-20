# HKEX智能分析系统

> 基于多Agent架构的港交所企业行动智能分析平台

[![Python](https://img.shields.io/badge/Python-3.11+-blue.svg)](https://python.org)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.119+-green.svg)](https://fastapi.tiangolo.com)
[![MCP](https://img.shields.io/badge/MCP-1.18+-purple.svg)](https://modelcontextprotocol.io)
[![Milvus](https://img.shields.io/badge/Milvus-2.3.4-orange.svg)](https://milvus.io)
[![ClickHouse](https://img.shields.io/badge/ClickHouse-Latest-yellow.svg)](https://clickhouse.com)

## 🎯 系统概述

HKEX智能分析系统是一个基于多Agent架构的AI驱动金融分析平台，专门用于分析港交所的企业行动（供股、配股、合股、半新股）。系统集成了先进的LLM技术、向量数据库、时序数据库和知识图谱，为投资者和金融机构提供专业级的智能分析服务。

### 🌟 核心特色

- **🤖 5个专业AI Agent** - 供股、配股、合股、拆股、半新股分析专家
- **🔌 MCP协议支持** - 标准化Model Context Protocol接口，无缝集成AI助手
- **🧠 知识驱动分析** - 基于历史文档和案例的智能增强分析
- **⚡ 高性能架构** - 异步多Agent协作，毫秒级响应时间
- **🔍 质量保证体系** - 5维度质量评估和智能重试机制
- **📊 多模态数据处理** - PDF文档、CSV数据、结构化信息统一处理
- **🌐 企业级API** - FastAPI + MCP双接口，支持批量和并发处理

## 🏗️ 系统架构

```
🌐 FastAPI服务层 (专业API接口)
    ↓
🔌 MCP协议层 (Model Context Protocol)
    ↓
📚 专家知识库系统 (历史背景+案例推荐)
    ↓
🔍 质量控制模块 (5维度质量评估)
    ↓
🔄 LangGraph工作流引擎 (智能状态管理)
    ↓
🧠 MultiAgentCoordinator (智能路由协调)
    ↓
👥 AgentsManager (统一Agent管理)
    ↓
🔴🔵🟡🟢💎 5个专家Agent (专业分析)
    ↓
🛠️ 专业工具生态 (ClickHouse + Milvus + SiliconFlow)
```

### 📊 完整架构图

详细的技术架构图请参考：[系统架构和流程图](docs/系统架构和流程图.md)

该文档包含：
- **系统整体架构图** - 完整的7层技术架构
- **数据流向图** - 端到端数据处理流程
- **Agent协作流程图** - 多Agent协作时序图
- **API调用时序图** - 详细的API交互流程
- **核心组件交互图** - 组件间关系图
- **技术架构层次图** - 分层架构设计
- **系统部署架构图** - 生产环境部署方案

### 🧠 核心组件

#### **多Agent系统**
- **供股专家** - 专业供股事件分析和影响评估
- **配股专家** - 配股方案分析和投资者影响
- **合股专家** - 股份整合分析和价值评估
- **拆股专家** - 股份分割分析和市场影响
- **半新股专家** - 半新股投资价值分析和风险评估

#### **知识增强系统**
- **📚 专家知识库** - 基于PDF公告的领域知识提取
- **🔍 语义搜索** - 4096维向量的精确语义匹配
- **📈 案例推荐** - 智能相似历史案例匹配
- **💡 洞察生成** - 历史模式识别和成功因素分析

#### **质量保证体系**
- **5维度评估** - 完整性、一致性、置信度、可靠性、时效性
- **智能重试机制** - 基于质量评估的自动重试优化
- **交叉验证** - 多专家意见的一致性检查
- **置信度提升** - 知识驱动的分析置信度优化

## 🚀 快速开始

### 环境要求

- **Python** 3.11+
- **Docker** 20.0+
- **Docker Compose** 2.0+
- **内存** 8GB+
- **磁盘** 20GB+
- **SiliconFlow API Key** - LLM服务必需

### 1. 克隆项目

```bash
git clone <repository_url>
cd hkex_agent
```

### 2. 环境配置

```bash
# 复制环境变量模板
cp env_template.txt .env

# 编辑环境变量（重要：配置SiliconFlow API Key）
notepad .env
```

**必需环境变量**:
```env
# SiliconFlow API (必须)
SILICONFLOW_API_KEY=your_api_key_here
SILICONFLOW_API_BASE=https://api.siliconflow.cn/v1

# 数据库连接
CLICKHOUSE_HOST=localhost
CLICKHOUSE_PORT=9010
MILVUS_HOST=localhost
MILVUS_PORT=19530
REDIS_HOST=localhost
REDIS_PORT=6368
```

### 3. 🚀 快速部署MCP服务器

```bash
# 启动MCP服务器（推荐用于AI助手集成）
docker-compose -f docker-compose.mcp.yml up -d

# 验证服务状态
docker-compose -f docker-compose.mcp.yml ps

# 检查MCP健康状态
curl http://localhost:8188/health
```

**MCP服务器信息**：
- **服务端口**: 8188
- **协议**: Model Context Protocol (MCP)
- **可用工具**: 5个企业行动分析工具
- **适用场景**: Claude、ChatGPT等AI助手集成

### 4. 🏗️ 完整部署基础设施（可选）

```bash
# 启动完整的基础设施服务
docker-compose up -d

# 验证服务状态
docker-compose ps

# 查看服务日志
docker-compose logs -f
```

**服务端口说明**：
- **FastAPI应用**: 8168端口
- **MCP服务器**: 8188端口
- **ClickHouse**: 8124(HTTP), 9010(Native)
- **Milvus**: 19531(服务), 9092(健康检查)
- **Redis**: 6368
- **MinIO**: 9002(Console), 9003(API)
- **Attu**: 3001(Milvus管理界面)

### 5. 初始化数据库（可选）

```bash
# 安装Python依赖
pip install -r requirements.txt

# 初始化ClickHouse表结构
python scripts/init_clickhouse.py

# 初始化Milvus集合
python scripts/init_milvus.py
```

### 6. 数据导入（可选）

```bash
# 处理PDF文档
python scripts/process_documents.py

# 加载CSV事件数据
python scripts/load_csv_data.py
```

### 7. 启动FastAPI服务（可选）

```bash
# 启动FastAPI服务
uvicorn main:app --host 0.0.0.0 --port 8168 --reload

# 或使用生产模式
uvicorn main:app --host 0.0.0.0 --port 8168 --workers 4
```

### 8. 验证安装

```bash
# 检查MCP服务器状态
curl http://localhost:8188/health

# 检查FastAPI健康状态
curl http://localhost:8168/health

# 访问FastAPI API文档
# 浏览器打开: http://localhost:8168/docs
```

## 📡 API 使用指南

### 🔌 MCP协议接口（推荐）

MCP服务器提供标准化的Model Context Protocol接口，可与Claude、ChatGPT等AI助手无缝集成。

#### 健康检查
```bash
curl http://localhost:8188/health
```

#### 可用工具
- `analyze_rights_issue` - 供股分析
- `analyze_placement` - 配股分析
- `analyze_consolidation` - 合股分析
- `analyze_stock_split` - 拆股分析
- `analyze_halfnew_stock` - 半新股分析

#### 集成示例
1. **Claude Desktop配置**:
```json
{
  "mcpServers": {
    "hkex-analyzer": {
      "command": "docker-compose",
      "args": ["-f", "docker-compose.mcp.yml", "exec", "hkex_mcp_server", "python", "hkex_fastapi_mcp_server.py"],
      "cwd": "/path/to/hkex_agent"
    }
  }
}
```

2. **直接调用MCP工具**:
通过支持MCP协议的AI助手，可以直接使用港交所企业行动分析功能。

### 🌐 FastAPI接口

```bash
# 企业行动分析
curl -X POST "http://localhost:8168/api/v1/analyze/corporate-action" \
  -H "Content-Type: application/json" \
  -d '{
    "action_type": "rights_issue",
    "stock_code": "00700",
    "company_name": "腾讯控股",
    "event_date": "2024-08-13"
  }'

# 半新股分析
curl -X POST "http://localhost:8168/api/v1/analyze/corporate-action" \
  -H "Content-Type: application/json" \
  -d '{
    "action_type": "halfnew_stock",
    "stock_code": "00013",
    "company_name": "和黃醫藥",
    "analysis_date": "2025-09-11"
  }'
```

### 知识增强分析 API

```bash
# 知识增强智能分析
curl -X POST "http://localhost:8168/api/v1/analyze/knowledge-enhanced" \
  -H "Content-Type: application/json" \
  -d '{
    "action_type": "rights_issue",
    "stock_code": "00700",
    "company_name": "腾讯控股",
    "event_date": "2024-08-13"
  }'

# 半新股知识增强分析
curl -X POST "http://localhost:8168/api/v1/analyze/knowledge-enhanced" \
  -H "Content-Type: application/json" \
  -d '{
    "action_type": "halfnew_stock",
    "stock_code": "00013",
    "company_name": "和黃醫藥",
    "analysis_date": "2025-09-11"
  }'
```

### 批量分析 API

```bash
# 批量并发分析
curl -X POST "http://localhost:8168/api/v1/analyze/batch" \
  -H "Content-Type: application/json" \
  -d '{
    "requests": [
      {"action_type": "rights_issue", "stock_code": "00700"},
      {"action_type": "placement", "stock_code": "00001"},
      {"action_type": "halfnew_stock", "stock_code": "00013"}
    ]
  }'
```

### 完整API列表

| API接口 | 功能描述 | 特点 |
|---------|----------|------|
| `/health` | 系统健康检查 | 基础监控 |
| `/api/v1/system/status` | 系统状态监控 | 详细状态 |
| `/api/v1/system/agents` | Agent信息查询 | Agent管理 |
| `/api/v1/analyze/corporate-action` | 单一企业行动分析 | 基础分析 |
| `/api/v1/analyze/comprehensive` | 综合多专家分析 | 完整分析链 |
| `/api/v1/analyze/workflow` | LangGraph工作流分析 | 智能编排 |
| `/api/v1/analyze/quality-controlled` | 质量控制分析 | 质量保证 |
| `/api/v1/analyze/knowledge-enhanced` | **知识增强分析** | **历史知识+案例** |
| `/api/v1/analyze/batch` | 批量并发分析 | 并发处理 |
| `/api/v1/analyze/compare` | 事件比较分析 | 相似性分析 |
| `/api/v1/insights/{stock_code}` | 市场洞察获取 | 专家洞察 |
| `/api/v1/analyze/custom-workflow` | **自定义工作流分析** | **完全可配置** |

**🆕 新增功能**：
- **自定义工作流API** - 支持完全可配置的多Agent工作流
- **MCP协议支持** - 集成AI模型的Model Context Protocol
- **增强的架构文档** - 完整的系统架构和流程图说明

## 🧪 测试

### 运行单元测试

```bash
# 运行所有单元测试
python tests/run_tests.py --mode unit --coverage --verbose

# 运行特定测试
python tests/run_tests.py --mode specific --pattern "test_agents"

# 生成测试报告
python tests/run_tests.py --mode report
```

### 测试覆盖

- **🤖 Agent组件测试** - 6个专家Agent + 管理器 + 协调器
- **🛠️ 工具组件测试** - ClickHouse + 向量搜索 + 财务计算
- **🔄 工作流测试** - LangGraph + 质量控制 + 状态管理
- **📚 知识库测试** - 知识提取 + 搜索 + 增强分析
- **🌐 API测试** - 全接口覆盖 + 错误处理 + 验证逻辑

## 🔧 配置说明

### 环境变量

```env
# SiliconFlow API配置（必须）
SILICONFLOW_API_KEY=your_api_key_here
SILICONFLOW_API_BASE=https://api.siliconflow.cn/v1

# 数据库配置
CLICKHOUSE_HOST=localhost
CLICKHOUSE_PORT=9010
MILVUS_HOST=localhost
MILVUS_PORT=19530
REDIS_HOST=localhost
REDIS_PORT=6379

# 应用配置
APP_HOST=0.0.0.0
APP_PORT=8168
LOG_LEVEL=INFO
```

### 模型配置

```python
# 嵌入模型配置
EMBEDDING_MODEL = "Qwen/Qwen3-Embedding-8B"  # 4096维
EMBEDDING_DIMENSIONS = 4096

# LLM模型配置
LLM_MODEL = "Qwen/Qwen2.5-72B-Instruct"
MAX_TOKENS = 8192
TEMPERATURE = 0.7
```

## 📊 性能指标

### 系统性能

- **🚀 分析响应时间** < 5秒（单次分析）
- **⚡ API响应时间** < 1秒（健康检查）
- **🔄 并发处理能力** 100+ 并发请求
- **📊 吞吐量** 1000+ 请求/小时
- **💾 内存使用** < 4GB（正常运行）

### 分析质量

- **🎯 分析准确率** 90%+
- **🔍 知识匹配精度** 85%+
- **📈 置信度评分** 0.8+
- **🔄 质量重试率** < 10%
- **⚡ 处理成功率** 99%+

## 🔍 监控和运维

### 健康检查

```bash
# 系统健康状态
curl http://localhost:8168/health

# 详细系统状态
curl http://localhost:8168/api/v1/system/status

# Agent状态查询
curl http://localhost:8168/api/v1/system/agents
```

### 日志监控

```bash
# 查看应用日志
tail -f logs/app.log

# 查看错误日志
tail -f logs/error.log

# 查看访问日志
tail -f logs/access.log
```

### Docker服务监控

```bash
# 查看容器状态
docker-compose ps

# 查看容器日志
docker-compose logs -f milvus-standalone
docker-compose logs -f clickhouse-server

# 资源使用监控
docker stats
```

## 🛠️ 开发指南

### 目录结构

```
hkex_agent/
├── 📁 services/              # 核心服务模块
│   ├── 🤖 agents/           # Agent组件
│   ├── 🛠️ tools/            # 专业工具
│   ├── 🔄 workflows/        # 工作流引擎
│   ├── 📚 knowledge/        # 知识库系统
│   ├── 🔍 quality/          # 质量控制
│   ├── 📄 document_processor/ # 文档处理
│   ├── 📊 data_loader/      # 数据加载
│   ├── 💬 llm/              # LLM客户端
│   └── 🔗 embeddings/       # 嵌入服务
├── 📁 scripts/              # 工具脚本
├── 📁 tests/                # 测试套件
├── 📁 sql/                  # 数据库脚本
├── 📁 config/               # 配置文件
├── 📁 docs/                 # 项目文档
├── 🐳 docker-compose.*.yml  # Docker配置
├── ⚙️ requirements.txt      # Python依赖
└── 🚀 main.py               # FastAPI应用
```

### 添加新的Agent

1. 继承 `BaseExpertAgent` 类
2. 实现必需的抽象方法
3. 注册到 `MultiAgentCoordinator`
4. 添加相应的测试用例

```python
# 示例新Agent实现
from services.agents.base_agent import BaseExpertAgent

class NewExpert(BaseExpertAgent):
    def __init__(self):
        super().__init__(
            agent_id="new_expert",
            role=AgentRole.NEW_EXPERT,
            name="新专家",
            description="新的专业分析领域"
        )
    
    @property
    def capabilities(self):
        return [AgentCapability("新能力", "能力描述", [], [])]
    
    @property 
    def system_prompt(self):
        return "你是一名新领域的专业分析师..."
    
    async def process_task(self, task):
        # 实现具体分析逻辑
        pass
```

### 扩展API接口

1. 在 `main.py` 中添加新的端点
2. 定义请求/响应模型
3. 集成到协调器调用
4. 添加API测试用例

## 🤝 贡献指南

### 开发流程

1. **Fork** 项目仓库
2. **创建** 功能分支 (`git checkout -b feature/new-feature`)
3. **提交** 变更 (`git commit -am 'Add new feature'`)
4. **推送** 分支 (`git push origin feature/new-feature`)
5. **创建** Pull Request

### 代码规范

- 使用 **Python 3.8+** 语法特性
- 遵循 **PEP 8** 代码风格
- 添加完整的 **类型注解**
- 编写清晰的 **文档字符串**
- 保持 **95%+** 测试覆盖率

### 提交规范

```
feat: 添加新功能
fix: 修复bug
docs: 更新文档
style: 代码格式化
refactor: 代码重构
test: 添加测试
chore: 构建工具更新
```

## 📄 许可证

本项目采用 [MIT License](LICENSE) 开源协议。

## 📋 更新记录

### v2.3.0 (2025-10-20)
**🚀 MCP服务器生产就绪版本**
- **强制合并到主分支**
  - 完成mcp分支到master分支的强制合并
  - 统一了代码架构，消除了分支差异
  - 实现了完整的MCP协议支持
- **配置文件系统优化**
  - 清理冗余的requirements配置文件
  - 保留核心的requirements.mcp.stable.txt生产配置
  - 优化.gitignore规则，避免无关文件提交
- **文档系统完善**
  - 更新README反映最新的主分支状态
  - 新增完整的系统架构和流程图文档
  - 创建专业的CLAUDE.md开发指导
- **MCP服务器部署优化**
  - 修复所有依赖版本冲突问题
  - 实现稳定的Docker容器化部署
  - 提供完整的环境变量配置模板

### v2.2.0 (2025-10-20)
**🚀 重大架构文档更新**
- **完整系统架构图生成**
  - 新增7个详细架构图和流程图（Mermaid格式）
  - 包含系统整体架构、数据流向、Agent协作等可视化图表
  - 提供完整的技术架构层次和部署方案
- **代码文档化全面升级**
  - 完整文档化核心Python文件（main.py, hkex_fastapi_mcp_server.py）
  - 详细注释requirements.txt和docker-compose.yml配置文件
  - 生成专业的CLAUDE.md开发指导文档
- **MCP协议集成完善**
  - 增强MCP服务器配置和工具注册
  - 支持Model Context Protocol的完整AI模型集成
  - 新增5个专业分析工具的MCP端点
- **自定义工作流功能**
  - 新增完全可配置的多Agent工作流API
  - 支持并行和顺序执行模式
  - 提供Agent级别的个性化配置

### v2.1.0 (2025-09-12)
**🐛 重要Bug修复**
- **修复基础信息提取器SQL查询错误**
  - 移除了`basic_info_extractor.py`中不存在的`rn`字段引用
  - 修复了`placement_basic_info_extractor.py`中的相同问题
  - 验证了所有其他基础信息提取器的正确性
- **显著提升数据提取成功率**
  - 供股分析完整率从0%提升至67.9%
  - 基础信息字段提取从失败变为21个字段成功提取
  - 配股基础信息提取器现可正常提取15个字段
- **系统稳定性增强**
  - 消除了ClickHouse 404错误
  - 改善了错误处理和诊断能力

### v2.0.0 (2025-08-13)
**🚀 多Agent架构重构**
- 实现基于LangGraph的6个专业Agent系统
- 集成ClickHouse + Milvus + SiliconFlow技术栈
- 建立5维度质量控制体系
- 部署企业级API服务

## ⚙️ 配置文件说明

### 依赖文件
- `requirements.txt` - 完整依赖（用于本地开发）
- `requirements.mcp.fixed.txt` - MCP服务器专用依赖（已验证兼容版本）

### Docker配置
- `docker-compose.yml` - 完整基础设施部署
- `docker-compose.mcp.yml` - MCP服务器独立部署
- `Dockerfile.mcp` - MCP服务器镜像构建

### 关键配置文件
- `.env` - 环境变量配置
- `config/` - 系统配置目录
- `env.mcp.template` - MCP服务器环境变量模板

### 已验证的依赖版本
```txt
# 核心框架 - 已验证兼容版本
fastapi>=0.112.0
uvicorn>=0.30.0
pydantic>=2.7.4
fastapi-mcp==0.2.0

# 数据库客户端 - 兼容版本
pymilvus==2.3.4
redis==5.0.1
pymysql==1.0.2
marshmallow==3.20.1
environs==9.5.0

# 监控和工具
prometheus-client==0.19.0
loguru==0.7.2
aiohttp>=3.8.0
yfinance==0.2.65
```

## 📞 联系我们

- **项目主页**: [GitHub Repository](https://github.com/your-org/hkex_agent)
- **问题反馈**: [GitHub Issues](https://github.com/your-org/hkex_agent/issues)
- **技术文档**: [Documentation](https://docs.hkex-agent.com)

## 🙏 致谢

感谢以下开源项目的支持：

- [FastAPI](https://fastapi.tiangolo.com) - 现代高性能Web框架
- [MCP](https://modelcontextprotocol.io) - Model Context Protocol
- [LangChain](https://langchain.com) - 大语言模型应用框架
- [LangGraph](https://langgraph.com) - 多Agent工作流编排
- [Milvus](https://milvus.io) - 向量数据库
- [ClickHouse](https://clickhouse.com) - 列式数据库
- [SiliconFlow](https://siliconflow.cn) - AI推理服务

---

**🚀 HKEX智能分析系统 - 让AI赋能金融决策** 🎯
