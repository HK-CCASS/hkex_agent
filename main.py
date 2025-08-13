"""
HKEX 多Agent分析系统 - FastAPI 主应用
"""

import logging
import asyncio
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Dict, Any, List, Optional

from fastapi import FastAPI, HTTPException, BackgroundTasks, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
import uvicorn

from services.agents.multi_agent_coordinator import MultiAgentCoordinator
from config.settings import get_settings

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# 全局协调器实例
coordinator: Optional[MultiAgentCoordinator] = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理"""
    global coordinator
    
    logger.info("🚀 启动HKEX多Agent分析系统...")
    
    try:
        # 初始化多Agent协调器
        coordinator = MultiAgentCoordinator()
        await coordinator.initialize()
        
        logger.info("✅ 多Agent系统初始化完成")
        yield
        
    except Exception as e:
        logger.error(f"❌ 系统初始化失败: {e}")
        raise
    
    finally:
        # 清理资源
        logger.info("🛑 正在关闭系统...")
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
    """获取协调器实例"""
    if coordinator is None:
        raise HTTPException(status_code=503, detail="系统尚未初始化完成")
    return coordinator


@app.get("/")
async def root():
    """根路径 - 系统信息"""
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
    """健康检查"""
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
    分析企业行动
    
    Args:
        action_type: 企业行动类型 (rights_issue, placement, consolidation)
        stock_code: 股票代码
        company_name: 公司名称（可选）
        event_date: 事件日期（可选）
        additional_data: 额外数据（可选）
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
    """全局异常处理器"""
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
    settings = get_settings()
    
    # 启动应用
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,  # 开发模式
        log_level="info"
    )
