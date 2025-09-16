# -*- coding: utf-8 -*-
"""
合股专家MCP工具集

为MCP服务器提供合股分析相关的工具接口。
支持股份合并（合股）事件的全面分析和数据提取。

作者: HKEX分析团队
版本: 1.0.0
"""

import asyncio
import json
import logging
from datetime import datetime
from typing import Dict, Any, List, Optional

from services.agents.consolidation_expert_v1 import ConsolidationExpertV1
from services.llm.siliconflow_chat import SiliconFlowChatClient
from ..utils.response_formatter import MCPResponseFormatter

logger = logging.getLogger(__name__)


class ConsolidationExpertTools:
    """
    合股专家MCP工具类
    
    提供合股分析的MCP工具接口，包括：
    - 单股票合股分析
    - 批量合股分析  
    - 合股数据验证
    - 合股报告生成
    """

    def __init__(self):
        """初始化合股专家工具"""
        self.consolidation_expert = None
        self._initialize_expert()
        logger.info("合股专家MCP工具初始化完成")

    def _initialize_expert(self):
        """初始化合股专家实例"""
        try:
            # 创建LLM客户端
            llm_client = SiliconFlowChatClient()
            
            # 创建合股专家实例
            self.consolidation_expert = ConsolidationExpertV1(llm_client=llm_client)
            
            logger.info("合股专家实例创建成功")
            
        except Exception as e:
            logger.error(f"合股专家实例创建失败: {e}")
            self.consolidation_expert = None

    async def consolidation_analysis_v1(
        self,
        stock_code: str,
        company_name: Optional[str] = None,
        announcement_date: Optional[str] = None,
        include_raw_data: bool = False
    ) -> Dict[str, Any]:
        """
        合股分析主工具 - V1版本
        
        对指定股票进行全面的合股分析，包括股本结构、财务影响、
        时间进程和影响评估等多个维度。
        
        Args:
            stock_code (str): 股票代码，如"00700"
            company_name (Optional[str]): 公司名称（可选）
            announcement_date (Optional[str]): 公告日期（可选）
            include_raw_data (bool): 是否包含原始提取数据
            
        Returns:
            Dict[str, Any]: 合股分析结果
            
        Example:
            >>> result = await tools.consolidation_analysis_v1("00700")
            >>> print(result["analysis_report"]["investment_recommendation"])
        """
        try:
            logger.info(f"开始提取合股字段: {stock_code}")
            
            # 验证股票代码格式
            if not self._validate_stock_code(stock_code):
                return {
                    "error": True,
                    "error_message": f"无效的股票代码格式: {stock_code}",
                    "timestamp": datetime.now().isoformat()
                }
            
            # 检查专家实例
            if not self.consolidation_expert:
                self._initialize_expert()
                if not self.consolidation_expert:
                    return {
                        "error": True,
                        "error_message": "合股专家初始化失败",
                        "timestamp": datetime.now().isoformat()
                    }
            
            # 执行合股分析
            result = await self.consolidation_expert.consolidation_analysis_v1(
                stock_code=stock_code,
                company_name=company_name,
                announcement_date=announcement_date
            )
            
            # 处理结果
            if result.get("error"):
                logger.error(f"合股字段提取失败: {stock_code}, 错误: {result.get('error_message', '未知错误')}")
                return result
            
            # 构建返回结果 - 适配新的报告格式
            response = {
                "success": True,
                "stock_code": stock_code,
                "analysis_type": "consolidation_v1",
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
                    "合股比例": all_fields.get("合股比例", ""),
                    "生效日期": all_fields.get("生效日期", ""),
                    "合股理由": all_fields.get("合股理由", ""),
                    "对股东影响": all_fields.get("对股东影响", ""),
                    "潜在风险": all_fields.get("潜在风险", "")
                }
            
            logger.info(f"合股字段提取完成: {stock_code}, 用时: {execution_time:.2f}秒")
            return response
            
        except Exception as e:
            logger.error(f"合股分析工具执行失败: {e}")
            return {
                "error": True,
                "error_message": f"分析执行失败: {str(e)}",
                "timestamp": datetime.now().isoformat()
            }

    async def batch_consolidation_analysis(
        self,
        stock_codes: List[str],
        max_concurrent: int = 3
    ) -> Dict[str, Any]:
        """
        批量合股分析工具
        
        对多个股票进行并行的合股分析。
        
        Args:
            stock_codes (List[str]): 股票代码列表
            max_concurrent (int): 最大并发数量
            
        Returns:
            Dict[str, Any]: 批量分析结果
        """
        try:
            logger.info(f"开始批量合股分析: {len(stock_codes)}个股票")
            
            # 创建信号量控制并发
            semaphore = asyncio.Semaphore(max_concurrent)
            
            async def analyze_single(stock_code: str) -> Dict[str, Any]:
                async with semaphore:
                    return await self.consolidation_analysis_v1(
                        stock_code=stock_code,
                        include_raw_data=False
                    )
            
            # 并行执行所有分析
            tasks = [analyze_single(code) for code in stock_codes]
            results = await asyncio.gather(*tasks, return_exceptions=True)
            
            # 处理结果
            successful_analyses = []
            failed_analyses = []
            
            for i, result in enumerate(results):
                stock_code = stock_codes[i]
                if isinstance(result, Exception):
                    failed_analyses.append({
                        "stock_code": stock_code,
                        "error": str(result)
                    })
                elif result.get("error"):
                    failed_analyses.append({
                        "stock_code": stock_code,
                        "error": result.get("error_message", "未知错误")
                    })
                else:
                    successful_analyses.append(result)
            
            return {
                "success": True,
                "total_requested": len(stock_codes),
                "successful_count": len(successful_analyses),
                "failed_count": len(failed_analyses),
                "successful_analyses": successful_analyses,
                "failed_analyses": failed_analyses,
                "timestamp": datetime.now().isoformat()
            }
            
        except Exception as e:
            logger.error(f"批量合股分析失败: {e}")
            return MCPResponseFormatter.format_error_response(
                e,
                "batch_consolidation_analysis",
                {"stock_codes": stock_codes}
            )

    async def get_consolidation_summary(self, stock_code: str) -> Dict[str, Any]:
        """
        获取合股分析摘要
        
        Args:
            stock_code (str): 股票代码
            
        Returns:
            Dict[str, Any]: 合股摘要信息
        """
        try:
            # 执行完整分析
            full_result = await self.consolidation_analysis_v1(
                stock_code=stock_code,
                include_raw_data=False
            )
            
            if full_result.get("error"):
                return full_result
            
            # 提取摘要信息
            analysis_report = full_result.get("analysis_report", {})
            key_fields = full_result.get("key_fields", {})
            
            summary = {
                "success": True,
                "stock_code": stock_code,
                "consolidation_ratio": key_fields.get("合股比例", "未知"),
                "effective_date": key_fields.get("生效日期", "未知"),
                "main_reason": key_fields.get("合股理由", "原因未明"),
                "shareholder_impact": key_fields.get("对股东影响", "影响未明"),
                "risk_level": analysis_report.get("risk_assessment", {}).get("risk_level", "未评估"),
                "investment_recommendation": analysis_report.get("investment_recommendation", {}).get("recommendation", "无建议"),
                "timestamp": datetime.now().isoformat()
            }
            
            return summary
            
        except Exception as e:
            logger.error(f"获取合股摘要失败: {e}")
            return MCPResponseFormatter.format_error_response(
                e,
                "get_consolidation_summary",
                {"stock_code": stock_code}
            )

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
                "service": "consolidation_expert_tools",
                "version": "1.0.0",
                "status": "healthy",
                "timestamp": datetime.now().isoformat(),
                "components": {}
            }
            
            # 检查合股专家实例
            if self.consolidation_expert:
                health_status["components"]["consolidation_expert"] = "available"
            else:
                health_status["components"]["consolidation_expert"] = "unavailable"
                health_status["status"] = "degraded"
            
            # 检查LLM连接（可选）
            try:
                if hasattr(self.consolidation_expert, 'llm_client') and self.consolidation_expert.llm_client:
                    health_status["components"]["llm_client"] = "available"
                else:
                    health_status["components"]["llm_client"] = "unavailable"
            except Exception:
                health_status["components"]["llm_client"] = "error"
            
            return health_status
            
        except Exception as e:
            return {
                "service": "consolidation_expert_tools",
                "status": "error",
                "error": str(e),
                "timestamp": datetime.now().isoformat()
            }


# 导出工具实例
consolidation_tools = ConsolidationExpertTools()
