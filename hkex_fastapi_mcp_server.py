#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
HKEX Agent MCP 服务器 - 完全基于 fastapi_mcp 库实现
完全模仿 ccass_mcp 的成功实现模式
"""

import asyncio
import logging
import sys
from pathlib import Path
from datetime import datetime, date
from typing import Dict, Any, Optional, List
from contextlib import asynccontextmanager

# 添加项目根目录到 Python 路径
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

from fastapi import FastAPI, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi_mcp import FastApiMCP
import uvicorn

# 导入工具
from hkex_mcp.tools.rights_issue_tools import RightsIssueTools
from hkex_mcp.tools.placement_expert_tools import PlacementExpertTools
from hkex_mcp.tools.consolidation_expert_tools import consolidation_tools
from hkex_mcp.tools.stock_split_expert_tools import stock_split_tools
from hkex_mcp.tools.halfnew_stock_expert_tools import HalfNewStockTools

# 设置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# 全局工具实例
rights_tools = None
placement_tools = None
halfnew_tools = None

async def get_rights_tools():
    """依赖注入：获取供股分析工具实例"""
    global rights_tools
    if rights_tools is None:
        rights_tools = RightsIssueTools()
        await rights_tools.initialize()
        logger.info("✅ 供股分析工具初始化完成")
    return rights_tools

async def get_placement_tools():
    """依赖注入：获取配售分析工具实例"""
    global placement_tools
    if placement_tools is None:
        placement_tools = PlacementExpertTools()
        await placement_tools.initialize()
        logger.info("✅ 配售分析工具初始化完成")
    return placement_tools

async def get_halfnew_tools():
    """依赖注入：获取半新股分析工具实例"""
    global halfnew_tools
    if halfnew_tools is None:
        halfnew_tools = HalfNewStockTools()
        await halfnew_tools.initialize()
        logger.info("✅ 半新股分析工具初始化完成")
    return halfnew_tools

@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理"""
    logger.info("🚀 启动 HKEX Agent MCP 服务器...")
    
    try:
        # 初始化工具
        await get_rights_tools()
        await get_placement_tools()
        await get_halfnew_tools()
        logger.info("🛠️ MCP 工具路由已准备就绪")
        
        yield
        
    except Exception as e:
        logger.error(f"❌ 服务器启动失败: {e}")
        raise
    finally:
        logger.info("🔚 HKEX Agent MCP 服务器已关闭")

# 创建 FastAPI 应用 - 完全模仿 ccass_mcp
app = FastAPI(
    title="HKEX Agent MCP Server",
    description="港交所供股和配售分析智能代理MCP服务器",
    version="1.0.0",
    lifespan=lifespan
)

# 添加 CORS 中间件 - 与 ccass_mcp 相同
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 创建 APIRouter - 模仿 ccass_mcp 的工具结构
from fastapi import APIRouter

router = APIRouter(prefix="/tools", tags=["HKEX MCP Tools"])

# 工具1: 供股分析 - 完全模仿 ccass_mcp 的端点风格
@router.post("/analyze-rights-issue", operation_id="analyze_rights_issue")
async def analyze_rights_issue(
    stock_code: str,
    company_name: Optional[str] = None,
    announcement_date: Optional[str] = None,
    tools: RightsIssueTools = Depends(get_rights_tools)
) -> Dict[str, Any]:
    """
    分析港股企业供股行动，提供全面的财务分析和投资建议

    Args:
        stock_code: 港股代码（例如：00200, 00821, 06928）
        company_name: 公司名称（可选，用于验证）
        announcement_date: 公告日期（可选，格式：YYYY-MM-DD）

    Returns:
        完整的供股分析报告，包含财务分析、投资建议、风险评估等
    """
    try:
        logger.info(f"开始分析股票 {stock_code} 的供股情况")

        # 调用分析工具
        result = await tools._analyze_rights_issue(
            stock_code=stock_code,
            company_name=company_name,
            announcement_date=announcement_date
        )

        logger.info(f"股票 {stock_code} 分析完成")

        return {
            "success": True,
            "data": {
                "stock_code": stock_code,
                "company_name": company_name,
                "analysis_result": result,
                "timestamp": datetime.now().isoformat(),
                "analysis_type": "rights_issue",
                "completeness_rate": result.get("data", {}).get("performance_metrics", {}).get("completeness_rate", 0),
                "analysis_duration": result.get("data", {}).get("performance_metrics", {}).get("analysis_duration", 0)
            },
            "message": f"✅ 股票 {stock_code} 供股分析完成"
        }

    except Exception as e:
        logger.error(f"分析股票 {stock_code} 失败: {e}")
        return {
            "success": False,
            "data": {
                "stock_code": stock_code,
                "company_name": company_name,
                "error": str(e),
                "timestamp": datetime.now().isoformat()
            },
            "message": f"❌ 股票 {stock_code} 分析失败: {str(e)}"
        }

# 工具2: 配售分析 - 新增的placement_expert_v1工具
@router.post("/analyze-placement", operation_id="analyze_placement")
async def analyze_placement(
    stock_code: str,
    company_name: Optional[str] = None,
    announcement_date: Optional[str] = None,
    tools: PlacementExpertTools = Depends(get_placement_tools)
) -> Dict[str, Any]:
    """
    分析港股企业配售行动，提供全面的财务分析和投资建议

    Args:
        stock_code: 港股代码（例如：00700, 01810）
        company_name: 公司名称（可选，用于验证）
        announcement_date: 公告日期（可选，格式：YYYY-MM-DD）

    Returns:
        完整的配售分析报告，包含财务分析、投资建议、风险评估等
    """
    try:
        logger.info(f"开始分析股票 {stock_code} 的配售情况")

        # 调用分析工具
        result = await tools._analyze_placement(
            stock_code=stock_code,
            company_name=company_name,
            announcement_date=announcement_date
        )

        logger.info(f"股票 {stock_code} 配售分析完成")

        return {
            "success": True,
            "data": {
                "stock_code": stock_code,
                "company_name": company_name,
                "analysis_result": result,
                "timestamp": datetime.now().isoformat(),
                "analysis_type": "placement",
                "completeness_rate": result.get("data", {}).get("performance_metrics", {}).get("completeness_rate", 0),
                "analysis_duration": result.get("data", {}).get("performance_metrics", {}).get("analysis_duration", 0)
            },
            "message": f"✅ 股票 {stock_code} 配售分析完成"
        }

    except Exception as e:
        logger.error(f"分析股票 {stock_code} 失败: {e}")
        return {
            "success": False,
            "data": {
                "stock_code": stock_code,
                "company_name": company_name,
                "error": str(e),
                "timestamp": datetime.now().isoformat()
            },
            "message": f"❌ 股票 {stock_code} 分析失败: {str(e)}"
        }

# 工具3: 合股分析工具
@router.post("/analyze-consolidation", operation_id="analyze_consolidation")
async def analyze_consolidation(
    stock_code: str,
    company_name: Optional[str] = None,
    announcement_date: Optional[str] = None,
    include_raw_data: bool = False
) -> Dict[str, Any]:
    """
    分析港股企业合股行动，提供全面的财务分析和投资建议

    Args:
        stock_code: 港股代码（例如：00328, 00700）
        company_name: 公司名称（可选，用于验证）
        announcement_date: 公告日期（可选，格式：YYYY-MM-DD）
        include_raw_data: 是否包含原始提取数据

    Returns:
        完整的合股分析报告，包含财务分析、投资建议、风险评估等
    """
    try:
        logger.info(f"开始分析股票 {stock_code} 的合股情况")

        # 调用分析工具
        result = await consolidation_tools.consolidation_analysis_v1(
            stock_code=stock_code,
            company_name=company_name,
            announcement_date=announcement_date,
            include_raw_data=include_raw_data
        )

        # 检查结果是否有错误
        if result.get("error"):
            logger.error(f"合股分析失败: {result.get('error_message')}")
            return {
                "success": False,
                "data": {
                    "stock_code": stock_code,
                    "company_name": company_name,
                    "error": result.get("error_message", "未知错误"),
                    "timestamp": datetime.now().isoformat()
                },
                "message": f"❌ 股票 {stock_code} 合股分析失败"
            }

        logger.info(f"股票 {stock_code} 合股分析完成")

        # 统一返回格式 - 与供股/配股保持一致
        return {
            "success": True,
            "data": {
                "stock_code": stock_code,
                "company_name": company_name,
                "analysis_result": result,
                "timestamp": datetime.now().isoformat(),
                "analysis_type": "consolidation",
                "completeness_rate": result.get("performance_metrics", {}).get("completeness_rate", 0),
                "analysis_duration": result.get("performance_metrics", {}).get("analysis_duration", 0)
            },
            "message": f"✅ 股票 {stock_code} 合股分析完成"
        }

    except Exception as e:
        logger.error(f"分析股票 {stock_code} 失败: {e}")
        return {
            "success": False,
            "data": {
                "stock_code": stock_code,
                "company_name": company_name,
                "error": str(e),
                "timestamp": datetime.now().isoformat()
            },
            "message": f"❌ 股票 {stock_code} 分析失败: {str(e)}"
        }

# 工具4: 拆股分析工具
@router.post("/analyze-stock-split", operation_id="analyze_stock_split")
async def analyze_stock_split(
    stock_code: str,
    company_name: Optional[str] = None,
    announcement_date: Optional[str] = None,
    include_raw_data: bool = False
) -> Dict[str, Any]:
    """
    分析港股企业拆股行动，提供全面的财务分析和投资建议

    Args:
        stock_code: 港股代码（例如：02324, 01783）
        company_name: 公司名称（可选，用于验证）
        announcement_date: 公告日期（可选，格式：YYYY-MM-DD）
        include_raw_data: 是否包含原始提取数据

    Returns:
        完整的拆股分析报告，包含财务分析、投资建议、风险评估等
    """
    try:
        logger.info(f"开始分析股票 {stock_code} 的拆股情况")

        # 调用分析工具
        result = await stock_split_tools.stock_split_analysis_v1(
            stock_code=stock_code,
            company_name=company_name,
            announcement_date=announcement_date,
            include_raw_data=include_raw_data
        )

        # 检查结果是否有错误
        if result.get("error"):
            logger.error(f"拆股分析失败: {result.get('error_message')}")
            return {
                "success": False,
                "data": {
                    "stock_code": stock_code,
                    "company_name": company_name,
                    "error": result.get("error_message", "未知错误"),
                    "timestamp": datetime.now().isoformat()
                },
                "message": f"❌ 股票 {stock_code} 拆股分析失败"
            }

        logger.info(f"股票 {stock_code} 拆股分析完成")

        # 统一返回格式 - 与供股/配股/合股保持一致
        return {
            "success": True,
            "data": {
                "stock_code": stock_code,
                "company_name": company_name,
                "analysis_result": result,
                "timestamp": datetime.now().isoformat(),
                "analysis_type": "stock_split",
                "completeness_rate": result.get("performance_metrics", {}).get("completeness_rate", 0),
                "analysis_duration": result.get("performance_metrics", {}).get("analysis_duration", 0)
            },
            "message": f"✅ 股票 {stock_code} 拆股分析完成"
        }

    except Exception as e:
        logger.error(f"拆股分析处理异常: {str(e)}")
        return {
            "success": False,
            "data": {
                "stock_code": stock_code,
                "company_name": company_name,
                "error": f"系统错误: {str(e)}",
                "timestamp": datetime.now().isoformat()
            },
            "message": f"❌ 股票 {stock_code} 拆股分析发生系统错误"
        }

# 工具5: 半新股分析工具
@router.post("/analyze-halfnew-stock", operation_id="analyze_halfnew_stock")
async def analyze_halfnew_stock(
    stock_code: str,
    analysis_date: Optional[str] = None,
    tools: HalfNewStockTools = Depends(get_halfnew_tools)
) -> Dict[str, Any]:
    """
    分析港股半新股的投资价值和风险，提供全面的表现分析、估值评估和投资建议

    Args:
        stock_code: 港股代码（例如：00013, 00700.HK）
        analysis_date: 分析日期（可选，格式：YYYY-MM-DD），默认为最新数据

    Returns:
        完整的半新股分析报告，包含投资价值、风险评估、表现分析等
    """
    try:
        logger.info(f"开始分析半新股 {stock_code} 的投资价值")

        # 调用分析工具
        result = await tools._analyze_halfnew_stock(
            stock_code=stock_code,
            analysis_date=analysis_date
        )

        # 检查结果是否有错误
        if result.get("error"):
            logger.error(f"半新股分析失败: {result.get('error_message')}")
            return {
                "success": False,
                "data": {
                    "stock_code": stock_code,
                    "analysis_date": analysis_date,
                    "error": result.get("error_message", "未知错误"),
                    "timestamp": datetime.now().isoformat()
                },
                "message": f"❌ 半新股 {stock_code} 分析失败"
            }

        logger.info(f"半新股 {stock_code} 分析完成")

        # 统一返回格式 - 与其他工具保持一致
        return {
            "success": True,
            "data": {
                "stock_code": stock_code,
                "analysis_date": analysis_date,
                "analysis_result": result.get("result", {}),
                "data_context": result.get("data_context", {}),
                "extraction_summary": result.get("extraction_summary", {}),
                "timestamp": datetime.now().isoformat(),
                "analysis_type": "halfnew_stock",
                "completeness_rate": result.get("metadata", {}).get("extraction_summary", {}).get("total_fields_extracted", 0) / 31 if result.get("metadata", {}).get("extraction_summary", {}).get("total_fields_extracted") else 0,
                "analysis_duration": result.get("metadata", {}).get("execution_time", 0)
            },
            "message": f"✅ 半新股 {stock_code} 分析完成"
        }

    except Exception as e:
        logger.error(f"半新股分析处理异常: {str(e)}")
        return {
            "success": False,
            "data": {
                "stock_code": stock_code,
                "analysis_date": analysis_date,
                "error": f"系统错误: {str(e)}",
                "timestamp": datetime.now().isoformat()
            },
            "message": f"❌ 半新股 {stock_code} 分析发生系统错误"
        }

# 包含工具路由 - 模仿 ccass_mcp
app.include_router(router)

# 创建并配置 MCP 服务器 - 完全模仿 ccass_mcp
mcp = FastApiMCP(
    app,
    name="hkex-rights-issue-analyzer"
)

logger.info("🎯 MCP 服务器已配置，工具将从 FastAPI 路由自动生成")

# MCP 服务器挂载 - 兼容不同版本
try:
    # 尝试使用新版本的 mount_sse 方法
    if hasattr(mcp, 'mount_sse'):
        mcp.mount_sse()
        logger.info("✅ MCP 服务器已挂载，SSE 端点已生成 (使用 mount_sse)")
    elif hasattr(mcp, 'mount'):
        # 兼容旧版本，使用 mount 方法
        mcp.mount()
        logger.info("✅ MCP 服务器已挂载 (使用 mount 方法)")
    else:
        logger.warning("⚠️ 未找到可用的挂载方法，MCP 服务器可能未正确挂载")
except Exception as e:
    logger.error(f"❌ MCP 服务器挂载失败: {e}")
    logger.warning("⚠️ 继续启动 FastAPI 服务器，但 MCP 功能可能不可用")

@app.get("/")
async def root():
    """根路径 - 服务器状态信息 - 模仿 ccass_mcp"""
    return {
        "service": "HKEX Agent MCP Server",
        "version": "1.0.0",
        "status": "运行中",
        "description": "港交所企业行动分析智能代理MCP服务器",
        "tools_count": 5,
        "available_tools": [
            "analyze_rights_issue",
            "analyze_placement", 
            "analyze_consolidation",
            "analyze_stock_split",
            "analyze_halfnew_stock"
        ],
        "framework": "FastAPI + fastapi_mcp",
        "protocol": "MCP (Model Context Protocol)"
    }

@app.get("/health")
async def health_check():
    """健康检查端点 - 模仿 ccass_mcp"""
    try:
        # 检查工具是否可用
        rights_tools = await get_rights_tools()
        placement_tools = await get_placement_tools()
        halfnew_tools = await get_halfnew_tools()

        return {
            "status": "healthy",
            "tools": "available",
            "tools_count": 5,
            "available_tools": ["analyze_rights_issue", "analyze_placement", "analyze_consolidation", "analyze_stock_split", "analyze_halfnew_stock"],
            "timestamp": datetime.now().isoformat()
        }
        
    except Exception as e:
        logger.error(f"健康检查失败: {e}")
        from fastapi import HTTPException
        raise HTTPException(status_code=503, detail=f"服务不健康: {str(e)}")

@app.get("/tools")
async def list_tools():
    """列出所有可用的 MCP 工具 - 模仿 ccass_mcp"""
    tools_info = [
        {
            "name": "analyze_rights_issue",
            "description": "分析港股企业供股行动，提供全面的财务分析和投资建议",
            "endpoint": "/tools/analyze-rights-issue"
        },
        {
            "name": "analyze_placement",
            "description": "分析港股企业配售行动，提供全面的财务分析和投资建议",
            "endpoint": "/tools/analyze-placement"
        },
        {
            "name": "analyze_consolidation",
            "description": "分析港股企业合股行动，提供全面的财务分析和投资建议",
            "endpoint": "/tools/analyze-consolidation"
        },
        {
            "name": "analyze_stock_split",
            "description": "分析港股企业拆股行动，提供全面的财务分析和投资建议",
            "endpoint": "/tools/analyze-stock-split"
        },
        {
            "name": "analyze_halfnew_stock",
            "description": "分析港股半新股的投资价值和风险，提供全面的表现分析、估值评估和投资建议",
            "endpoint": "/tools/analyze-halfnew-stock"
        }
    ]

    return {
        "tools": tools_info,
        "tools_count": len(tools_info)
    }

def main():
    """主函数 - 模仿 ccass_mcp"""
    logger.info("🎬 启动 HKEX Agent MCP 服务器...")
    
    uvicorn.run(
        "hkex_fastapi_mcp_server:app",  # 使用模块名:app 格式
        host="0.0.0.0",  # 监听所有网络接口，支持局域网访问
        port=8188,
        reload=False,
        log_level="info",
        access_log=True
    )

if __name__ == "__main__":
    main()
