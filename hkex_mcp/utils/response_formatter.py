# -*- coding: utf-8 -*-
"""
MCP响应格式化工具

统一格式化MCP工具的响应结果。
"""

import json
import logging
from typing import Any, Dict, List, Optional, Union
from datetime import datetime

logger = logging.getLogger(__name__)


class MCPResponseFormatter:
    """MCP响应格式化器"""
    
    @staticmethod
    def format_success_response(
        result: Any,
        tool_name: str,
        execution_time: Optional[float] = None,
        metadata: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        格式化成功响应
        
        Args:
            result: 工具执行结果
            tool_name: 工具名称
            execution_time: 执行时间（秒）
            metadata: 附加元数据
            
        Returns:
            格式化的成功响应
        """
        response = {
            "success": True,
            "tool_name": tool_name,
            "timestamp": datetime.now().isoformat(),
            "result": result
        }
        
        if execution_time is not None:
            response["execution_time"] = f"{execution_time:.3f}s"
        
        if metadata:
            response["metadata"] = metadata
        
        return response
    
    @staticmethod
    def format_error_response(
        error: Exception,
        tool_name: str,
        arguments: Optional[Dict[str, Any]] = None,
        suggestions: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        """
        格式化错误响应
        
        Args:
            error: 异常对象
            tool_name: 工具名称
            arguments: 工具参数
            suggestions: 错误处理建议
            
        Returns:
            格式化的错误响应
        """
        response = {
            "success": False,
            "tool_name": tool_name,
            "timestamp": datetime.now().isoformat(),
            "error": {
                "type": type(error).__name__,
                "message": str(error)
            }
        }
        
        if arguments:
            response["arguments"] = arguments
        
        if suggestions:
            response["suggestions"] = suggestions
        
        return response
    
    @staticmethod
    def format_analysis_result(
        analysis_data: Dict[str, Any],
        tool_name: str = "analysis",
        include_summary: bool = True
    ) -> Dict[str, Any]:
        """
        格式化企业行动分析结果（支持所有agent类型的极简版字段数据）
        
        Args:
            analysis_data: 分析数据（支持新的极简格式）
            tool_name: 工具名称 (analyze_rights_issue, analyze_placement, etc.)
            include_summary: 是否包含摘要
            
        Returns:
            格式化的分析结果
        """
        # 兼容新的极简格式和旧的完整格式
        if "basic_info" in analysis_data and "professional_fields" in analysis_data:
            # 新的极简格式：直接包含basic_info和professional_fields
            basic_info = analysis_data.get("basic_info", {})
            professional_fields = analysis_data.get("professional_fields", {})
            analysis_report = {}  # 极简版无分析报告
            performance_metrics = {}  # 极简版无性能指标
        else:
            # 旧的完整格式：保持向后兼容
            basic_info = analysis_data.get("extraction_results", {}).get("basic_info", {})
            professional_fields = analysis_data.get("extraction_results", {}).get("professional_fields", {})
            analysis_report = analysis_data.get("analysis_report", {})
            performance_metrics = analysis_data.get("performance_metrics", {})
        
        # 根据工具名称确定分析类型
        analysis_type_map = {
            "analyze_rights_issue": "rights_issue_fields",
            "analyze_placement": "placement_fields", 
            "analyze_consolidation": "consolidation_fields",
            "analyze_stock_split": "stock_split_fields",
            "analyze_halfnew_stock": "halfnew_stock_fields"
        }
        analysis_type = analysis_type_map.get(tool_name, "corporate_action_fields")
        
        # 构建格式化结果
        formatted_result = {
            "analysis_type": analysis_type,
            "tool_name": tool_name,
            "timestamp": datetime.now().isoformat(),
            "data": {
                "basic_info": basic_info,
                "professional_fields": professional_fields
            }
        }
        
        # 添加摘要信息
        if include_summary:
            # 计算字段统计
            basic_fields_count = len(basic_info)
            professional_fields_count = sum(len(fields) for fields in professional_fields.values())
            total_fields = basic_fields_count + professional_fields_count
            
            summary = {
                "stock_code": basic_info.get("股票代码", "N/A"),
                "company_name": basic_info.get("公司名称", "N/A"),
                "announcement_date": basic_info.get("公告日期", "N/A"),
                "rights_ratio": basic_info.get("供股比例", "N/A"),
                "rights_price": basic_info.get("供股价（港币）", "N/A"),
                "status": basic_info.get("状态", "N/A"),
                "field_statistics": {
                    "basic_fields": basic_fields_count,
                    "professional_field_groups": len(professional_fields),
                    "total_professional_fields": professional_fields_count,
                    "total_fields": total_fields
                },
                "data_type": "fields_only"  # 标识这是纯字段数据
            }
            
            # 如果有旧格式的性能指标，也包含进来
            if performance_metrics:
                summary["completeness_rate"] = performance_metrics.get("completeness_rate", 0)
                summary["analysis_duration"] = performance_metrics.get("analysis_duration", 0)
            
            # 如果有投资建议（向后兼容），也包含进来
            if analysis_report.get("investment_recommendation"):
                summary["investment_advice"] = MCPResponseFormatter._extract_key_points(
                    analysis_report["investment_recommendation"]
                )
            
            formatted_result["summary"] = summary
        
        return formatted_result
    
    @staticmethod
    def format_tool_list_response(tools: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        格式化工具列表响应
        
        Args:
            tools: 工具列表
            
        Returns:
            格式化的工具列表响应
        """
        return {
            "success": True,
            "timestamp": datetime.now().isoformat(),
            "tools": tools,
            "count": len(tools),
            "categories": MCPResponseFormatter._group_tools_by_category(tools)
        }
    
    @staticmethod
    def format_server_status_response(status_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        格式化服务器状态响应
        
        Args:
            status_data: 状态数据
            
        Returns:
            格式化的状态响应
        """
        return {
            "success": True,
            "timestamp": datetime.now().isoformat(),
            "server": status_data,
            "health": "healthy" if status_data.get("status") == "running" else "unhealthy"
        }
    
    @staticmethod
    def _extract_key_points(text: str, max_points: int = 3) -> List[str]:
        """从文本中提取关键要点"""
        if not text:
            return []
        
        # 简单的要点提取逻辑
        lines = text.split('\n')
        key_points = []
        
        for line in lines:
            line = line.strip()
            if line and any(keyword in line for keyword in ['建议', '推荐', '应该', '需要', '重要']):
                # 清理格式符号
                clean_line = line.replace('- ', '').replace('* ', '').replace('• ', '')
                if len(clean_line) > 10 and len(clean_line) < 200:
                    key_points.append(clean_line)
                
                if len(key_points) >= max_points:
                    break
        
        return key_points
    
    @staticmethod
    def _group_tools_by_category(tools: List[Dict[str, Any]]) -> Dict[str, List[str]]:
        """按类别分组工具"""
        categories = {}
        
        for tool in tools:
            # 从工具名称推断类别
            tool_name = tool.get("name", "")
            
            if "rights_issue" in tool_name:
                category = "供股分析"
            elif "market" in tool_name:
                category = "市场分析"
            elif "financial" in tool_name:
                category = "财务分析"
            elif "system" in tool_name:
                category = "系统管理"
            else:
                category = "其他"
            
            if category not in categories:
                categories[category] = []
            
            categories[category].append(tool_name)
        
        return categories
    
    @staticmethod
    def to_json_string(data: Any, ensure_ascii: bool = False, indent: int = 2) -> str:
        """
        转换为JSON字符串
        
        Args:
            data: 要转换的数据
            ensure_ascii: 是否确保ASCII编码
            indent: 缩进空格数
            
        Returns:
            JSON字符串
        """
        try:
            return json.dumps(
                data,
                ensure_ascii=ensure_ascii,
                indent=indent,
                default=str,
                separators=(',', ': ')
            )
        except Exception as e:
            logger.error(f"JSON序列化失败: {e}")
            return json.dumps({"error": f"序列化失败: {str(e)}"})
    
    @staticmethod
    def validate_response_format(response: Dict[str, Any]) -> bool:
        """
        验证响应格式是否符合标准
        
        Args:
            response: 响应数据
            
        Returns:
            是否符合标准格式
        """
        required_fields = ["success", "timestamp"]
        
        for field in required_fields:
            if field not in response:
                logger.warning(f"响应缺少必需字段: {field}")
                return False
        
        # 检查success字段类型
        if not isinstance(response["success"], bool):
            logger.warning("success字段必须为布尔类型")
            return False
        
        # 检查timestamp格式
        try:
            datetime.fromisoformat(response["timestamp"])
        except ValueError:
            logger.warning("timestamp字段格式不正确")
            return False
        
        return True
