# HKEX 多Agent智能分析系统架构图

## 系统总览架构

```mermaid
graph TB
    %% 外部接口层
    subgraph "🌐 外部接口层"
        A1[FastAPI REST API]
        A2[MCP Server]
        A3[Cursor IDE Integration]
    end

    %% 多Agent协调层
    subgraph "🤖 多Agent协调层"
        B1[MultiAgentCoordinator<br/>多Agent协调器]
        B2[AgentsManager<br/>Agent管理器]
        B3[LangGraph工作流引擎]
        B4[CustomWorkflow引擎]
    end

    %% 专家Agent层
    subgraph "🧠 专家Agent层"
        C1[RightsIssueExpertV2<br/>供股分析专家V2]
        C2[PlacementExpertV1<br/>配股分析专家V1]
        C3[ConsolidationExpertV1<br/>合股分析专家V1]
        C4[HalfNewStockExpertV1<br/>半新股分析专家V1]
        C5[StockSplitExpertV1<br/>拆股分析专家V1]
    end

    %% 能力提取层
    subgraph "🔧 能力提取层"
        D1[FieldCategoryExtractor<br/>字段分类提取器]
        D2[8个专门提取器<br/>并行LLM提取]
        D3[双提取器架构<br/>半新股专用]
        D4[5个专门提取器<br/>合股专用]
    end

    %% 数据源层
    subgraph "💾 数据源层"
        E1[ClickHouse<br/>结构化数据存储]
        E2[Milvus向量数据库<br/>文档向量搜索]
        E3[MinIO对象存储<br/>PDF文档存储]
        E4[ETNet API<br/>实时市场数据]
        E5[Redis缓存层]
    end

    %% LLM服务层
    subgraph "🤖 LLM服务层"
        F1[SiliconFlow LLM<br/>主要推理引擎]
        F2[嵌入向量服务<br/>文档向量化]
    end

    %% 质量控制层
    subgraph "✅ 质量控制层"
        G1[QualityController<br/>质量控制器]
        G2[CircuitBreaker<br/>熔断器]
        G3[MetricsMiddleware<br/>监控中间件]
        G4[CacheMiddleware<br/>缓存中间件]
    end

    %% 连接关系
    A1 --> B1
    A2 --> B1
    A3 --> A2
    
    B1 --> B2
    B1 --> B3
    B1 --> B4
    B2 --> C1
    B2 --> C2
    B2 --> C3
    B2 --> C4
    B2 --> C5
    
    C1 --> D1
    C2 --> D1
    C3 --> D4
    C4 --> D3
    C5 --> D1
    
    D1 --> D2
    D1 --> E1
    D1 --> E2
    D3 --> E1
    D3 --> E4
    D4 --> E1
    D4 --> E2
    
    D2 --> F1
    D3 --> F1
    D4 --> F1
    
    E2 --> F2
    
    B1 --> G1
    A2 --> G2
    A2 --> G3
    A2 --> G4
    
    G3 --> E5
    G4 --> E5

    %% 样式定义
    classDef interfaceLayer fill:#e1f5fe
    classDef coordinationLayer fill:#f3e5f5
    classDef agentLayer fill:#e8f5e8
    classDef capabilityLayer fill:#fff3e0
    classDef dataLayer fill:#fce4ec
    classDef llmLayer fill:#f1f8e9
    classDef qualityLayer fill:#fff8e1

    class A1,A2,A3 interfaceLayer
    class B1,B2,B3,B4 coordinationLayer
    class C1,C2,C3,C4,C5 agentLayer
    class D1,D2,D3,D4 capabilityLayer
    class E1,E2,E3,E4,E5 dataLayer
    class F1,F2 llmLayer
    class G1,G2,G3,G4 qualityLayer
```

## 核心组件详解

### 1. 🌐 外部接口层
- **FastAPI REST API**: HTTP API接口，支持外部系统调用
- **MCP Server**: Model Control Protocol服务器，支持标准化工具调用
- **Cursor IDE Integration**: 直接集成到Cursor IDE中，提供智能编程辅助

### 2. 🤖 多Agent协调层
- **MultiAgentCoordinator**: 核心协调器，管理所有专家Agent的生命周期和任务分发
- **AgentsManager**: Agent管理器，负责注册、负载均衡、消息路由
- **LangGraph工作流引擎**: 基于图的复杂工作流编排
- **CustomWorkflow引擎**: 自定义工作流引擎，支持灵活的分析流程

### 3. 🧠 专家Agent层
- **RightsIssueExpertV2**: 供股分析专家，基于8个专门提取器的V2架构
- **PlacementExpertV1**: 配股分析专家，采用8个专门提取器并行处理
- **ConsolidationExpertV1**: 合股分析专家，使用5个专门提取器
- **HalfNewStockExpertV1**: 半新股分析专家，双提取器架构
- **StockSplitExpertV1**: 拆股分析专家

### 4. 🔧 能力提取层
- **FieldCategoryExtractor**: 字段分类提取器，统一管理LLM提取流程
- **8个专门提取器**: 并行LLM提取，包括基础信息、财务数据、时间线等
- **双提取器架构**: 半新股专用，ClickHouse+ETNet API
- **5个专门提取器**: 合股专用，轻量化架构

### 5. 💾 数据源层
- **ClickHouse**: 结构化数据存储，毫秒级查询响应
- **Milvus**: 向量数据库，支持语义相似文档搜索
- **MinIO**: 对象存储，PDF文档管理
- **ETNet API**: 实时市场数据接口
- **Redis**: 缓存层，提升响应速度

### 6. 🤖 LLM服务层
- **SiliconFlow LLM**: 主要推理引擎，支持智能分析
- **嵌入向量服务**: 文档向量化服务

### 7. ✅ 质量控制层
- **QualityController**: 质量控制器，自动评估分析质量
- **CircuitBreaker**: 熔断器，防止系统过载
- **MetricsMiddleware**: 监控中间件，性能指标收集
- **CacheMiddleware**: 缓存中间件，智能缓存管理

## 技术特性

### 🔄 混合架构
- **ClickHouse直取**: 基础字段毫秒级获取
- **LLM并行提取**: 复杂字段智能解析
- **向量语义搜索**: 相关文档精准匹配

### ⚡ 高性能
- **并行处理**: 多个提取器同时工作
- **智能缓存**: Redis多级缓存策略
- **负载均衡**: 智能任务分配算法

### 🛡️ 高可靠
- **熔断保护**: 防止级联故障
- **质量控制**: 自动评估和重试
- **错误恢复**: 完善的异常处理

### 📊 可监控
- **性能指标**: 实时监控各组件状态
- **质量评估**: 分析结果质量量化
- **历史追踪**: 完整的执行历史记录

## 数据流向

1. **请求接入** → FastAPI/MCP Server接收分析请求
2. **任务分发** → MultiAgentCoordinator路由到相应专家
3. **并行提取** → 专家Agent调用多个提取器同时工作
4. **数据融合** → 整合ClickHouse、Milvus、ETNet等多源数据
5. **LLM分析** → SiliconFlow进行智能推理分析
6. **质量控制** → QualityController评估结果质量
7. **结果返回** → 标准化格式返回分析结果

## 扩展能力

- **新专家添加**: 基于BaseExpertAgent轻松扩展
- **新数据源**: 通过提取器架构简单集成
- **新工作流**: LangGraph/CustomWorkflow支持复杂流程
- **新质量标准**: QualityController可配置评估规则

这个架构实现了**高效、智能、可靠、可扩展**的多Agent企业行动分析系统！🎉

