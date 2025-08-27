"""
HKEX 多Agent分析系统 - FastAPI 主应用

这是港交所多代理分析系统的主应用入口点，基于FastAPI框架构建。
系统支持对港股企业行动（供股、配股、合股）进行智能化分析，
通过多专家代理协同工作，提供全面的财务分析和市场洞察。

主要功能：
- 企业行动分析（supply issue, placement, consolidation）
- 批量分析处理
- 工作流引擎驱动的智能分析
- 质量控制和自动重试机制
- 知识库增强分析
- 综合分析和比较分析
- 市场洞察获取
- 系统健康监控

技术栈：
- FastAPI: 高性能Web框架
- Multi-Agent系统: 协同分析架构
- ClickHouse: 时序数据存储
- Milvus: 向量数据库
- LangChain/LangGraph: 工作流引擎

作者: HKEX分析团队
版本: 1.0.0
"""

import logging
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Dict, Any, List, Optional

import uvicorn
from fastapi import FastAPI, HTTPException, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from config.settings import get_settings
from services.agents.multi_agent_coordinator import MultiAgentCoordinator
from hkex_mcp.server.hkex_mcp_server import HKEXMCPServer

# 配置日志 - 强制设置确保INFO级别输出
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

# 强制重新配置root logger以解决配置冲突问题
root_logger = logging.getLogger()
root_logger.setLevel(logging.INFO)
if not root_logger.handlers:
    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s'))
    root_logger.addHandler(handler)
logger = logging.getLogger(__name__)

# 全局协调器实例和MCP服务器
coordinator: Optional[MultiAgentCoordinator] = None
mcp_server: Optional[HKEXMCPServer] = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    应用生命周期管理器，处理系统启动和关闭的完整流程
    
    这个异步上下文管理器负责：
    1. 系统启动时初始化多Agent协调器
    2. 建立数据库连接（ClickHouse, Milvus）
    3. 初始化各专家代理
    4. 系统关闭时清理所有资源
    
    Args:
        app (FastAPI): FastAPI应用实例
        
    Yields:
        None: 在系统运行期间yield控制权
        
    Raises:
        Exception: 当系统初始化失败时抛出异常
        
    Note:
        这是FastAPI推荐的应用生命周期管理方式，
        确保资源的正确初始化和清理
    """
    global coordinator, mcp_server
    
    logger.info("🚀 启动HKEX多Agent分析系统...")
    
    try:
        # 初始化多Agent协调器
        coordinator = MultiAgentCoordinator()
        await coordinator.initialize()
        
        # 初始化MCP服务器
        mcp_server = HKEXMCPServer(fastapi_app=app)
        await mcp_server.initialize()
        
        logger.info("✅ 多Agent系统和MCP服务初始化完成")
        yield
        
    except Exception as e:
        logger.error(f"❌ 系统初始化失败: {e}")
        raise
    
    finally:
        # 清理资源
        logger.info("🛑 正在关闭系统...")
        if mcp_server:
            await mcp_server.shutdown()
        if coordinator:
            await coordinator.shutdown()
        logger.info("✅ 系统已关闭")


# 创建FastAPI应用
app = FastAPI(
    title="HKEX 多Agent分析系统",
    description="基于多专家Agent的港股企业行动分析平台",
    version="1.0.0",
    lifespan=lifespan
)

# 添加CORS中间件
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # 生产环境应该限制具体域名
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def get_coordinator() -> MultiAgentCoordinator:
    """
    依赖注入函数：获取多Agent协调器实例
    
    这是一个FastAPI依赖注入函数，用于在API端点中获取
    已初始化的多Agent协调器实例。确保系统已正确启动
    并且协调器可用。
    
    Returns:
        MultiAgentCoordinator: 已初始化的协调器实例
        
    Raises:
        HTTPException: 当系统尚未初始化完成时抛出503错误
        
    Note:
        这个函数通过FastAPI的Depends机制注入到各个API端点中，
        提供统一的协调器访问方式
    """
    if coordinator is None:
        raise HTTPException(status_code=503, detail="系统尚未初始化完成")
    return coordinator


def get_mcp_server() -> HKEXMCPServer:
    """
    依赖注入函数：获取MCP服务器实例
    
    Returns:
        HKEXMCPServer: 已初始化的MCP服务器实例
        
    Raises:
        HTTPException: 当MCP服务器尚未初始化完成时抛出503错误
    """
    if mcp_server is None:
        raise HTTPException(status_code=503, detail="MCP服务器尚未初始化完成")
    return mcp_server


@app.get("/")
async def root():
    """
    根路径端点 - 返回系统基本信息
    
    提供系统的基本信息和状态，用于快速检查服务是否运行正常。
    包含服务名称、版本、当前状态、时间戳以及相关文档链接。
    
    Returns:
        Dict[str, str]: 包含以下信息的字典
            - service: 服务名称
            - version: 系统版本
            - status: 运行状态
            - timestamp: 当前时间戳（ISO格式）
            - documentation: API文档链接
            - health_check: 健康检查端点
            
    Example:
        GET /
        返回：{
            "service": "HKEX 多Agent分析系统",
            "version": "1.0.0",
            "status": "running",
            "timestamp": "2024-01-01T12:00:00",
            "documentation": "/docs",
            "health_check": "/health"
        }
    """
    return {
        "service": "HKEX 多Agent分析系统",
        "version": "1.0.0",
        "status": "running",
        "timestamp": datetime.now().isoformat(),
        "documentation": "/docs",
        "health_check": "/health"
    }


@app.get("/health")
async def health_check(coordinator: MultiAgentCoordinator = Depends(get_coordinator)):
    """
    系统健康检查端点
    
    执行全面的系统健康检查，包括：
    - 多Agent协调器状态
    - 数据库连接状态（ClickHouse、Milvus）
    - 各专家代理的可用性
    - 系统资源使用情况
    
    Args:
        coordinator (MultiAgentCoordinator): 通过依赖注入获得的协调器实例
        
    Returns:
        Dict[str, Any]: 健康检查结果，包含：
            - status: 整体健康状态 ("healthy" 或 "unhealthy")
            - timestamp: 检查时间戳
            - system_health: 详细的系统状态信息
            
    Raises:
        HTTPException: 当系统健康检查失败时抛出503错误
        
    Example:
        GET /health
        返回：{
            "status": "healthy",
            "timestamp": "2024-01-01T12:00:00",
            "system_health": {
                "coordinator_status": "active",
                "database_connections": {...},
                "agents_status": {...}
            }
        }
    """
    try:
        health_status = await coordinator.get_system_health()
        
        return {
            "status": "healthy",
            "timestamp": datetime.now().isoformat(),
            "system_health": health_status
        }
    except Exception as e:
        logger.error(f"健康检查失败: {e}")
        raise HTTPException(status_code=503, detail=f"系统健康检查失败: {str(e)}")


from pydantic import BaseModel

class CorporateActionRequest(BaseModel):
    """
    企业行动分析请求的数据模型
    
    定义了企业行动分析API的输入参数结构，包含必要的
    企业行动信息和可选的补充数据。
    
    Attributes:
        action_type (str): 企业行动类型，支持以下值：
            - "rights_issue": 供股
            - "placement": 配股  
            - "consolidation": 合股
        stock_code (str): 股票代码，格式如"0700.HK"
        company_name (Optional[str]): 公司名称，可选
        event_date (Optional[str]): 事件日期，ISO格式字符串
        additional_data (Optional[Dict[str, Any]]): 额外的分析参数
        
    Example:
        {
            "action_type": "rights_issue",
            "stock_code": "0700.HK", 
            "company_name": "腾讯控股",
            "event_date": "2024-01-15",
            "additional_data": {
                "ratio": "1:10",
                "subscription_price": 320.0
            }
        }
    """
    action_type: str
    stock_code: str
    company_name: Optional[str] = None
    event_date: Optional[str] = None
    additional_data: Optional[Dict[str, Any]] = None

@app.post("/api/v1/analyze/corporate-action")
async def analyze_corporate_action(
    request: CorporateActionRequest,
    coordinator: MultiAgentCoordinator = Depends(get_coordinator)
):
    """
    企业行动分析API端点 - 核心分析功能
    
    这是系统的主要分析入口，执行对指定企业行动的详细分析。
    通过多专家代理协同工作，提供全面的财务分析、市场影响评估
    和投资建议。
    
    支持的企业行动类型：
    - rights_issue: 供股分析，包括稀释影响、认购权价值等
    - placement: 配股分析，评估价格折让和股权稀释
    - consolidation: 合股分析，计算合股比例和影响
    
    Args:
        request (CorporateActionRequest): 分析请求，包含：
            - action_type: 企业行动类型
            - stock_code: 股票代码
            - company_name: 公司名称（可选）
            - event_date: 事件日期（可选）
            - additional_data: 额外分析参数（可选）
        coordinator: 多Agent协调器（依赖注入）
        
    Returns:
        Dict[str, Any]: 分析结果，包含：
            - success: 分析是否成功
            - timestamp: 分析时间戳
            - request: 原始请求信息
            - result: 详细分析结果
            
    Raises:
        HTTPException: 
            - 400: 输入参数错误（不支持的企业行动类型、股票代码格式错误）
            - 500: 分析过程中发生错误
            
    Example:
        POST /api/v1/analyze/corporate-action
        Body: {
            "action_type": "rights_issue",
            "stock_code": "0700.HK",
            "company_name": "腾讯控股"
        }
        
    Time Complexity: O(n) where n is the complexity of multi-agent analysis
    Space Complexity: O(m) where m is the size of analysis results
    """
    try:
        # 验证输入
        if request.action_type not in ['rights_issue', 'placement', 'consolidation']:
            raise HTTPException(
                status_code=400, 
                detail=f"不支持的企业行动类型: {request.action_type}. 支持的类型: rights_issue, placement, consolidation"
            )
        
        if not request.stock_code or len(request.stock_code) < 4:
            raise HTTPException(status_code=400, detail="股票代码格式不正确")
        
        logger.info(f"收到分析请求: {request.action_type} - {request.stock_code}")
        
        # 执行分析
        result = await coordinator.analyze_corporate_action(
            action_type=request.action_type,
            stock_code=request.stock_code,
            company_name=request.company_name,
            event_date=request.event_date,
            additional_data=request.additional_data
        )
        
        return {
            "success": True,
            "timestamp": datetime.now().isoformat(),
            "request": {
                "action_type": request.action_type,
                "stock_code": request.stock_code,
                "company_name": request.company_name,
                "event_date": request.event_date
            },
            "result": result
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"分析企业行动失败: {e}")
        raise HTTPException(status_code=500, detail=f"分析过程中发生错误: {str(e)}")


@app.post("/api/v1/analyze/batch")
async def batch_analyze_corporate_actions(
    requests: List[Dict[str, Any]],
    coordinator: MultiAgentCoordinator = Depends(get_coordinator)
):
    """
    批量分析企业行动
    
    Args:
        requests: 分析请求列表，每个请求包含 action_type, stock_code 等字段
    """
    try:
        if not requests:
            raise HTTPException(status_code=400, detail="请求列表不能为空")
        
        if len(requests) > 10:  # 限制批量请求数量
            raise HTTPException(status_code=400, detail="批量请求数量不能超过10个")
        
        # 验证每个请求
        for i, req in enumerate(requests):
            if 'action_type' not in req or 'stock_code' not in req:
                raise HTTPException(
                    status_code=400, 
                    detail=f"请求 {i+1} 缺少必要字段: action_type, stock_code"
                )
        
        logger.info(f"收到批量分析请求: {len(requests)} 个")
        
        # 执行批量分析
        results = await coordinator.batch_analyze(requests)
        
        return {
            "success": True,
            "timestamp": datetime.now().isoformat(),
            "total_requests": len(requests),
            "results": results
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"批量分析失败: {e}")
        raise HTTPException(status_code=500, detail=f"批量分析过程中发生错误: {str(e)}")


@app.post("/api/v1/analyze/workflow")
async def workflow_analysis(
    request: CorporateActionRequest,
    coordinator: MultiAgentCoordinator = Depends(get_coordinator)
):
    """
    使用LangGraph工作流引擎执行智能分析
    
    Args:
        request: 企业行动分析请求
    """
    try:
        # 验证输入
        if request.action_type not in ['rights_issue', 'placement', 'consolidation']:
            raise HTTPException(
                status_code=400, 
                detail=f"不支持的企业行动类型: {request.action_type}"
            )
        
        if not request.stock_code or len(request.stock_code) < 4:
            raise HTTPException(status_code=400, detail="股票代码格式不正确")
        
        logger.info(f"收到工作流分析请求: {request.action_type} - {request.stock_code}")
        
        # 执行工作流分析
        result = await coordinator.workflow_analysis(
            action_type=request.action_type,
            stock_code=request.stock_code,
            company_name=request.company_name,
            event_date=request.event_date
        )
        
        return {
            "success": True,
            "timestamp": datetime.now().isoformat(),
            "request": {
                "action_type": request.action_type,
                "stock_code": request.stock_code,
                "company_name": request.company_name,
                "event_date": request.event_date
            },
            "result": result
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"工作流分析失败: {e}")
        raise HTTPException(status_code=500, detail=f"工作流分析过程中发生错误: {str(e)}")


@app.post("/api/v1/analyze/quality-controlled")
async def quality_controlled_analysis(
    request: CorporateActionRequest,
    coordinator: MultiAgentCoordinator = Depends(get_coordinator)
):
    """
    执行质量控制的智能分析，包括质量评估和自动重试
    
    Args:
        request: 企业行动分析请求
    """
    try:
        # 验证输入
        if request.action_type not in ['rights_issue', 'placement', 'consolidation']:
            raise HTTPException(
                status_code=400, 
                detail=f"不支持的企业行动类型: {request.action_type}"
            )
        
        if not request.stock_code or len(request.stock_code) < 4:
            raise HTTPException(status_code=400, detail="股票代码格式不正确")
        
        logger.info(f"收到质量控制分析请求: {request.action_type} - {request.stock_code}")
        
        # 执行质量控制分析
        result = await coordinator.quality_controlled_analysis(
            action_type=request.action_type,
            stock_code=request.stock_code,
            company_name=request.company_name,
            event_date=request.event_date
        )
        
        return {
            "success": True,
            "timestamp": datetime.now().isoformat(),
            "request": {
                "action_type": request.action_type,
                "stock_code": request.stock_code,
                "company_name": request.company_name,
                "event_date": request.event_date
            },
            "result": result
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"质量控制分析失败: {e}")
        raise HTTPException(status_code=500, detail=f"质量控制分析过程中发生错误: {str(e)}")


@app.post("/api/v1/analyze/knowledge-enhanced")
async def knowledge_enhanced_analysis(
    request: CorporateActionRequest,
    coordinator: MultiAgentCoordinator = Depends(get_coordinator)
):
    """
    执行知识增强的智能分析，基于专家知识库提供历史背景和相似案例
    
    Args:
        request: 企业行动分析请求
    """
    try:
        # 验证输入
        if request.action_type not in ['rights_issue', 'placement', 'consolidation']:
            raise HTTPException(
                status_code=400, 
                detail=f"不支持的企业行动类型: {request.action_type}"
            )
        
        if not request.stock_code or len(request.stock_code) < 4:
            raise HTTPException(status_code=400, detail="股票代码格式不正确")
        
        logger.info(f"收到知识增强分析请求: {request.action_type} - {request.stock_code}")
        
        # 执行知识增强分析
        result = await coordinator.knowledge_enhanced_analysis(
            action_type=request.action_type,
            stock_code=request.stock_code,
            company_name=request.company_name,
            event_date=request.event_date
        )
        
        return {
            "success": True,
            "timestamp": datetime.now().isoformat(),
            "request": {
                "action_type": request.action_type,
                "stock_code": request.stock_code,
                "company_name": request.company_name,
                "event_date": request.event_date
            },
            "result": result
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"知识增强分析失败: {e}")
        raise HTTPException(status_code=500, detail=f"知识增强分析过程中发生错误: {str(e)}")


@app.post("/api/v1/analyze/comprehensive")
async def comprehensive_analysis(
    request: CorporateActionRequest,
    include_summary: bool = True,
    coordinator: MultiAgentCoordinator = Depends(get_coordinator)
):
    """
    执行完整的综合分析，包括所有相关专家和汇总分析
    
    Args:
        request: 企业行动分析请求
        include_summary: 是否包含汇总专家分析
    """
    try:
        # 验证输入
        if request.action_type not in ['rights_issue', 'placement', 'consolidation']:
            raise HTTPException(
                status_code=400, 
                detail=f"不支持的企业行动类型: {request.action_type}"
            )
        
        if not request.stock_code or len(request.stock_code) < 4:
            raise HTTPException(status_code=400, detail="股票代码格式不正确")
        
        logger.info(f"收到综合分析请求: {request.action_type} - {request.stock_code}")
        
        # 执行综合分析
        result = await coordinator.comprehensive_analysis(
            action_type=request.action_type,
            stock_code=request.stock_code,
            company_name=request.company_name,
            event_date=request.event_date,
            include_summary=include_summary
        )
        
        return {
            "success": True,
            "timestamp": datetime.now().isoformat(),
            "request": {
                "action_type": request.action_type,
                "stock_code": request.stock_code,
                "company_name": request.company_name,
                "event_date": request.event_date,
                "include_summary": include_summary
            },
            "result": result
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"综合分析失败: {e}")
        raise HTTPException(status_code=500, detail=f"综合分析过程中发生错误: {str(e)}")


@app.post("/api/v1/analyze/compare")
async def compare_similar_events(
    action_type: str,
    stock_codes: List[str],
    timeframe_days: int = 365,
    coordinator: MultiAgentCoordinator = Depends(get_coordinator)
):
    """
    比较相似企业行动事件
    
    Args:
        action_type: 企业行动类型
        stock_codes: 股票代码列表
        timeframe_days: 时间范围（天数）
    """
    try:
        # 验证输入
        if action_type not in ['rights_issue', 'placement', 'consolidation']:
            raise HTTPException(
                status_code=400, 
                detail=f"不支持的企业行动类型: {action_type}"
            )
        
        if not stock_codes or len(stock_codes) < 2:
            raise HTTPException(status_code=400, detail="需要至少2个股票代码进行比较")
        
        if len(stock_codes) > 5:  # 限制比较数量
            raise HTTPException(status_code=400, detail="比较的股票代码不能超过5个")
        
        logger.info(f"收到比较分析请求: {action_type} - {stock_codes}")
        
        # 执行比较分析
        result = await coordinator.compare_similar_events(
            action_type=action_type,
            stock_codes=stock_codes,
            timeframe_days=timeframe_days
        )
        
        return {
            "success": True,
            "timestamp": datetime.now().isoformat(),
            "request": {
                "action_type": action_type,
                "stock_codes": stock_codes,
                "timeframe_days": timeframe_days
            },
            "result": result
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"比较分析失败: {e}")
        raise HTTPException(status_code=500, detail=f"比较分析过程中发生错误: {str(e)}")


@app.get("/api/v1/insights/{stock_code}")
async def get_market_insights(
    stock_code: str,
    insight_types: Optional[List[str]] = None,
    coordinator: MultiAgentCoordinator = Depends(get_coordinator)
):
    """
    获取市场洞察
    
    Args:
        stock_code: 股票代码
        insight_types: 洞察类型列表（可选）
    """
    try:
        if not stock_code or len(stock_code) < 4:
            raise HTTPException(status_code=400, detail="股票代码格式不正确")
        
        logger.info(f"收到市场洞察请求: {stock_code}")
        
        # 获取市场洞察
        result = await coordinator.get_market_insights(
            stock_code=stock_code,
            insight_types=insight_types
        )
        
        return {
            "success": True,
            "timestamp": datetime.now().isoformat(),
            "stock_code": stock_code,
            "result": result
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"获取市场洞察失败: {e}")
        raise HTTPException(status_code=500, detail=f"获取洞察过程中发生错误: {str(e)}")


class CustomWorkflowRequest(BaseModel):
    """
    自定义工作流分析请求的数据模型
    
    定义了自定义工作流API的输入参数结构，包含完整的工作流配置选项
    """
    action_type: str
    stock_code: str
    company_name: Optional[str] = None
    event_date: Optional[str] = None
    
    # 工作流配置
    workflow_name: Optional[str] = "custom_analysis"
    description: Optional[str] = "自定义多Agent分析工作流"
    enabled_agents: List[str] = ["rights_issue", "placement", "consolidation", "summary"]
    execution_mode: str = "parallel"  # "parallel" 或 "sequential"
    max_retries: int = 2
    
    # 全局配置
    global_context: Optional[str] = None
    
    # Agent特定配置
    agent_configs: Optional[Dict[str, Dict[str, Any]]] = None


@app.post("/api/v1/analyze/custom-workflow")
async def custom_workflow_analysis(
    request: CustomWorkflowRequest,
    coordinator: MultiAgentCoordinator = Depends(get_coordinator)
):
    """
    自定义工作流分析API端点 - 完全可配置的多Agent工作流
    
    这是一个高度可定制的分析接口，允许用户完全控制Agent的调用顺序、
    提示词、分析问题等。支持并行和顺序执行模式，以及每个Agent的
    独立配置。
    
    主要特性：
    - 🎛️ 完全可配置的Agent选择和执行顺序
    - 💬 自定义提示词和分析问题
    - 🔄 支持并行和顺序执行模式
    - 🎯 Agent级别的个性化配置
    - 📝 全局上下文注入支持
    
    Args:
        request (CustomWorkflowRequest): 自定义工作流请求，包含：
            - action_type: 企业行动类型
            - stock_code: 股票代码
            - company_name: 公司名称（可选）
            - event_date: 事件日期（可选）
            - workflow_name: 工作流名称
            - enabled_agents: 启用的Agent列表
            - execution_mode: 执行模式（parallel/sequential）
            - global_context: 全局上下文
            - agent_configs: Agent特定配置
            
    Returns:
        Dict[str, Any]: 自定义工作流分析结果，包含：
            - success: 分析是否成功
            - timestamp: 分析时间戳
            - workflow_metadata: 工作流元数据
            - agent_results: 各Agent分析结果
            - quality_metrics: 质量评估指标
            
    Example:
        POST /api/v1/analyze/custom-workflow
        Body: {
            "action_type": "rights_issue",
            "stock_code": "00700",
            "workflow_name": "深度供股分析",
            "enabled_agents": ["rights_issue", "market", "summary"],
            "execution_mode": "sequential",
            "global_context": "关注稀释影响和市场反应",
            "agent_configs": {
                "rights_issue": {
                    "system_prompt": "你是供股分析专家，特别关注稀释效应",
                    "user_question": "这次供股的稀释影响有多大？",
                    "context_prompt": "请重点分析对现有股东的影响"
                }
            }
        }
    """
    try:
        # 验证输入
        if request.action_type not in ['rights_issue', 'placement', 'consolidation']:
            raise HTTPException(
                status_code=400, 
                detail=f"不支持的企业行动类型: {request.action_type}"
            )
        
        if not request.stock_code or len(request.stock_code) < 4:
            raise HTTPException(status_code=400, detail="股票代码格式不正确")
        
        # 验证Agent类型
        valid_agents = ["rights_issue", "placement", "consolidation", "market", "summary"]
        invalid_agents = [agent for agent in request.enabled_agents if agent not in valid_agents]
        if invalid_agents:
            raise HTTPException(
                status_code=400,
                detail=f"不支持的Agent类型: {invalid_agents}. 支持的类型: {valid_agents}"
            )
        
        logger.info(f"收到自定义工作流分析请求: {request.workflow_name} - {request.action_type} - {request.stock_code}")
        
        # 构建工作流配置
        from services.workflows.custom_workflow import CustomWorkflowConfig, AgentType, AgentConfig, CustomPromptConfig
        
        # 转换Agent类型
        agent_types = []
        for agent_str in request.enabled_agents:
            agent_types.append(AgentType(agent_str))
        
        # 构建Agent配置
        agents = []
        for agent_type in agent_types:
            # 获取Agent特定配置
            agent_config_data = request.agent_configs.get(agent_type.value, {}) if request.agent_configs else {}
            
            # 设置依赖关系
            depends_on = []
            priority = 1
            if agent_type == AgentType.SUMMARY:
                depends_on = [a for a in agent_types if a != AgentType.SUMMARY]
                priority = 2
            
            custom_prompts = CustomPromptConfig(
                system_prompt=agent_config_data.get("system_prompt"),
                user_question=agent_config_data.get("user_question"),
                context_prompt=agent_config_data.get("context_prompt"),
                output_format=agent_config_data.get("output_format")
            )
            
            agent_config = AgentConfig(
                agent_type=agent_type,
                enabled=True,
                custom_prompts=custom_prompts,
                priority=priority,
                depends_on=depends_on
            )
            agents.append(agent_config)
        
        workflow_config = CustomWorkflowConfig(
            workflow_name=request.workflow_name,
            description=request.description,
            agents=agents,
            global_context=request.global_context,
            execution_mode=request.execution_mode,
            quality_check_enabled=True,
            max_retries=request.max_retries,
            timeout_seconds=600
        )
        
        # 执行自定义工作流分析
        result = await coordinator.custom_workflow_analysis(
            action_type=request.action_type,
            stock_code=request.stock_code,
            workflow_config=workflow_config,
            company_name=request.company_name,
            event_date=request.event_date
        )
        
        # 清理结果以避免序列化问题
        clean_result = {
            "analysis_type": result.get("analysis_type"),
            "action_type": result.get("action_type"),
            "stock_code": result.get("stock_code"),
            "company_name": result.get("company_name"),
            "analysis_time": result.get("analysis_time"),
            "analysis_status": result.get("analysis_status")
        }
        
        # 添加工作流结果的简化版本
        if "workflow_result" in result:
            workflow_result = result["workflow_result"]
            clean_result["workflow_result"] = {
                "workflow_status": workflow_result.get("workflow_status"),
                "agent_results": workflow_result.get("agent_results", {}),
                "quality_metrics": workflow_result.get("quality_metrics"),
                "workflow_metadata": workflow_result.get("final_recommendation", {}).get("workflow_metadata")
            }
        
        return {
            "success": True,
            "timestamp": datetime.now().isoformat(),
            "request_summary": {
                "workflow_name": request.workflow_name,
                "action_type": request.action_type,
                "stock_code": request.stock_code,
                "enabled_agents": request.enabled_agents,
                "execution_mode": request.execution_mode
            },
            "result": clean_result
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"自定义工作流分析失败: {e}")
        raise HTTPException(status_code=500, detail=f"自定义工作流分析过程中发生错误: {str(e)}")


@app.get("/api/v1/system/status")
async def get_system_status(coordinator: MultiAgentCoordinator = Depends(get_coordinator)):
    """获取系统状态"""
    try:
        status = await coordinator.get_system_health()
        
        return {
            "success": True,
            "timestamp": datetime.now().isoformat(),
            "system_status": status
        }
        
    except Exception as e:
        logger.error(f"获取系统状态失败: {e}")
        raise HTTPException(status_code=500, detail=f"获取系统状态失败: {str(e)}")


@app.get("/api/v1/system/agents")
async def get_agents_info(coordinator: MultiAgentCoordinator = Depends(get_coordinator)):
    """获取Agent信息"""
    try:
        status = await coordinator.get_system_health()
        agents_info = status.get("manager_status", {}).get("agents", {})
        
        return {
            "success": True,
            "timestamp": datetime.now().isoformat(),
            "total_agents": len(agents_info),
            "agents": agents_info
        }
        
    except Exception as e:
        logger.error(f"获取Agent信息失败: {e}")
        raise HTTPException(status_code=500, detail=f"获取Agent信息失败: {str(e)}")


@app.exception_handler(Exception)
async def global_exception_handler(request, exc):
    """
    全局异常处理器 - 统一异常响应格式
    
    捕获所有未被其他异常处理器处理的异常，确保API返回
    一致的错误响应格式。记录异常详情以便调试，同时避免
    向客户端暴露敏感的内部错误信息。
    
    Args:
        request: FastAPI请求对象
        exc (Exception): 捕获到的异常实例
        
    Returns:
        JSONResponse: 标准化的错误响应，包含：
            - success: 固定为False
            - error: 用户友好的错误描述
            - detail: 异常详细信息
            - timestamp: 错误发生时间戳
            
    Note:
        在生产环境中应考虑过滤敏感信息，避免泄露系统内部细节
    """
    logger.error(f"未处理的异常: {exc}")
    return JSONResponse(
        status_code=500,
        content={
            "success": False,
            "error": "内部服务器错误",
            "detail": str(exc),
            "timestamp": datetime.now().isoformat()
        }
    )


if __name__ == "__main__":
    """
    应用启动入口点
    
    当直接执行此脚本时启动FastAPI应用服务器。
    使用uvicorn作为ASGI服务器，配置为开发模式。
    
    配置说明：
    - host="0.0.0.0": 允许外部访问
    - port=8168: 默认端口-
    - reload=True: 开发模式，文件变更时自动重载
    - log_level="info": 日志级别
    
    生产环境部署时应使用：
    - 生产级ASGI服务器（如gunicorn + uvicorn workers）
    - 环境变量配置
    - 关闭reload模式
    - 配置SSL证书
    """
    settings = get_settings()
    
    # 启动应用
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8168,
        reload=True,  # 开发模式
        reload_dirs=["./services", "./config", "./scripts", "./sql", "./main.py"],  # 排除volumes目录
        log_level="info"
    )
