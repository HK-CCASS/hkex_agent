# -*- coding: utf-8 -*-
"""
拆股专家MCP工具集

为MCP服务器提供拆股分析相关的工具接口。
支持股份分拆（拆股）事件的全面分析和数据提取。

作者: HKEX分析团队
版本: 1.0.0
"""

import asyncio
import json
import logging
from datetime import datetime
from typing import Dict, Any, List, Optional

from services.agents.stock_split_expert_v1 import StockSplitExpertV1
from services.llm.siliconflow_chat import SiliconFlowChatClient

logger = logging.getLogger(__name__)


class StockSplitExpertTools:
    """
    拆股专家MCP工具类
    
    提供拆股分析的MCP工具接口，包括：
    - 单股票拆股分析
    - 拆股数据验证
    - 拆股报告生成
    """

    def __init__(self):
        """初始化拆股专家工具"""
        self.stock_split_expert = None
        self._initialize_expert()
        logger.info("拆股专家MCP工具初始化完成")

    def _initialize_expert(self):
        """初始化拆股专家实例"""
        try:
            # 创建LLM客户端
            llm_client = SiliconFlowChatClient()
            
            # 创建拆股专家实例
            self.stock_split_expert = StockSplitExpertV1(llm_client=llm_client)
            
            logger.info("拆股专家实例创建成功")
            
        except Exception as e:
            logger.error(f"拆股专家实例创建失败: {e}")
            self.stock_split_expert = None

    async def stock_split_analysis_v1(
        self,
        stock_code: str,
        company_name: Optional[str] = None,
        announcement_date: Optional[str] = None,
        include_raw_data: bool = False
    ) -> Dict[str, Any]:
        """
        拆股分析主工具 - V1版本
        
        对指定股票进行全面的拆股分析，包括股本结构、财务影响、
        时间进程和影响评估等多个维度。
        
        Args:
            stock_code (str): 股票代码，如"02324"
            company_name (Optional[str]): 公司名称（可选）
            announcement_date (Optional[str]): 公告日期（可选）
            include_raw_data (bool): 是否包含原始提取数据
            
        Returns:
            Dict[str, Any]: 拆股分析结果
            
        Example:
        """
        try:
            logger.info(f"开始提取拆股字段: {stock_code}")
            
            # 验证股票代码格式
            if not self._validate_stock_code(stock_code):
                return {
                    "error": True,
                    "error_message": f"无效的股票代码格式: {stock_code}",
                    "timestamp": datetime.now().isoformat()
                }
            
            # 检查专家实例
            if not self.stock_split_expert:
                self._initialize_expert()
                if not self.stock_split_expert:
                    return {
                        "error": True,
                        "error_message": "拆股专家初始化失败",
                        "timestamp": datetime.now().isoformat()
                    }
            
            # 执行拆股分析
            result = await self.stock_split_expert.stock_split_analysis_v1(
                stock_code=stock_code,
                company_name=company_name,
                announcement_date=announcement_date
            )
            
            # 处理结果
            if result.get("error"):
<<<<<<< HEAD
=======
                logger.error(f"拆股字段提取失败: {stock_code}, 错误: {e}")
>>>>>>> cc168f7955b67e35c57cfe5e575d240ff1296d13
                return result
            
            # 构建返回结果 - 适配新的报告格式
            response = {
                "success": True,
                "stock_code": stock_code,
                "analysis_type": "stock_split_v1",
                "timestamp": datetime.now().isoformat(),
                
                # 核心分析结果 - 使用新格式
                "analysis_summary": result.get("analysis_summary", {}),
                "extraction_results": result.get("extraction_results", {}),
                "analysis_report": result.get("analysis_report", {}),
                "performance_metrics": result.get("performance_metrics", {})
            }
            
            # 可选包含原始数据
            if include_raw_data:
                # 从新格式中提取字段数据
                extraction_results = result.get("extraction_results", {})
                basic_info = extraction_results.get("basic_info", {})
                professional_fields = extraction_results.get("professional_fields", {})
                
                # 合并所有字段
                all_fields = basic_info.copy()
                for group_name, group_fields in professional_fields.items():
                    all_fields.update(group_fields)
                
                response["raw_extracted_fields"] = all_fields
            else:
                # 只包含关键字段 - 从新格式中提取
                extraction_results = result.get("extraction_results", {})
                basic_info = extraction_results.get("basic_info", {})
                professional_fields = extraction_results.get("professional_fields", {})
                
                # 从各个字段组中提取关键字段
                all_fields = basic_info.copy()
                for group_fields in professional_fields.values():
                    all_fields.update(group_fields)
                
                response["key_fields"] = {
                    "拆股比例": all_fields.get("拆股比例", ""),
                    "生效日期": all_fields.get("生效日期", ""),
                    "拆股理由": all_fields.get("拆股理由", ""),
                    "对股东影响": all_fields.get("对股东影响", ""),
                    "潜在风险": all_fields.get("潜在风险", "")
                }
            
<<<<<<< HEAD
            logger.info(f"拆股字段提取完成: {stock_code}")
=======
            logger.info(f"拆股字段提取完成: {stock_code}, 用时: {execution_time:.2f}秒")
>>>>>>> cc168f7955b67e35c57cfe5e575d240ff1296d13
            return response
            
        except Exception as e:
            logger.error(f"拆股分析工具执行失败: {e}")
            return {
                "error": True,
                "error_message": f"分析执行失败: {str(e)}",
                "timestamp": datetime.now().isoformat()
            }

    def _validate_stock_code(self, stock_code: str) -> bool:
        """
        验证股票代码格式
        
        Args:
            stock_code (str): 股票代码
            
        Returns:
            bool: 是否有效
        """
        import re
        
        # 港股代码格式：5位数字
        if re.match(r'^\d{5}$', stock_code):
            return True
        
        # 兼容带.HK后缀的格式
        if re.match(r'^\d{4,5}\.HK$', stock_code.upper()):
            return True
        
        return False

    async def health_check(self) -> Dict[str, Any]:
        """
        健康检查工具
        
        Returns:
            Dict[str, Any]: 健康状态信息
        """
        try:
            health_status = {
                "service": "stock_split_expert_tools",
                "version": "1.0.0",
                "status": "healthy",
                "timestamp": datetime.now().isoformat(),
                "components": {}
            }
            
            # 检查拆股专家实例
            if self.stock_split_expert:
                health_status["components"]["stock_split_expert"] = "available"
            else:
                health_status["components"]["stock_split_expert"] = "unavailable"
                health_status["status"] = "degraded"
            
            # 检查LLM连接（可选）
            try:
                if hasattr(self.stock_split_expert, 'llm_client') and self.stock_split_expert.llm_client:
                    health_status["components"]["llm_client"] = "available"
                else:
                    health_status["components"]["llm_client"] = "unavailable"
            except Exception:
                health_status["components"]["llm_client"] = "error"
            
            return health_status
            
        except Exception as e:
            return {
                "service": "stock_split_expert_tools",
                "status": "error",
                "error": str(e),
                "timestamp": datetime.now().isoformat()
            }


# 导出工具实例
stock_split_tools = StockSplitExpertTools()
