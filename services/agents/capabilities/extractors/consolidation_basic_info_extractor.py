# -*- coding: utf-8 -*-
"""
合股基础信息字段提取器

负责从ClickHouse consolidation表提取合股的核心基础信息，为后续专业组提供准确上下文。
使用纯ClickHouse查询模式，确保数据准确性和响应速度。

作者: HKEX分析团队
版本: 1.0.0
"""

import json
import logging
from datetime import datetime, date
from typing import Dict, Any, Optional, List

from ..field_category_extractor import BaseFieldExtractor, FieldExtractionResult
from services.tools.clickhouse_query_tool import ClickHouseQueryTool

logger = logging.getLogger(__name__)


class ConsolidationBasicInfoExtractor(BaseFieldExtractor):
    """
    合股基础信息字段提取器
    
    负责从consolidation表提取合股的核心基础信息，为后续专业组提供准确上下文。
    使用纯ClickHouse查询模式，确保数据准确性和响应速度。
    """

    def __init__(self):
        target_fields = [
            "股票代码", "公司名称", "公告日期", "合股比例", 
            "生效日期", "临时櫃位", "状态"
        ]
        
        super().__init__("合股基础信息", target_fields)
        
        # 初始化ClickHouse查询工具用于从consolidation表获取数据
        self.clickhouse = ClickHouseQueryTool()
        
        logger.info("合股基础信息字段提取器初始化完成（consolidation表模式）")

    async def extract(self, stock_code: str, context: Dict[str, Any] = None) -> FieldExtractionResult:
        """
        从ClickHouse consolidation表提取基础信息
        
        Args:
            stock_code: 股票代码
            context: 上下文信息（可选）
            
        Returns:
            FieldExtractionResult: 提取结果
        """
        try:
            logger.info(f"开始从consolidation表提取基础信息: {stock_code}")
            
            # 构建ClickHouse查询
            query = """
            SELECT 
                stock_code,
                company_name,
                announcement_date,
                consolidation_ratio,
                effective_date,
                temporary_counter,
                status,
                other_corporate_actions
            FROM hkex_analysis.consolidation
            WHERE stock_code = %s OR stock_code = %s
            ORDER BY announcement_date DESC
            LIMIT 1
            """
            
            # 执行查询 - 支持带.hk和不带.hk的格式
            formatted_query = query.replace('%s', f"'{stock_code}'").replace('%s', f"'{stock_code}.hk'")
            result = await self.clickhouse.execute_query(formatted_query)
            
            if not result.success or not result.data:
                logger.warning(f"未找到股票代码 {stock_code} 的合股记录")
                return self._create_empty_result("未找到合股记录")
            
            # 获取最新的合股记录
            record = result.data[0]
            
            # 提取字段信息
            extracted_fields = {
                "股票代码": record.get('stock_code', ''),
                "公司名称": record.get('company_name', ''),
                "公告日期": self._format_date(record.get('announcement_date')),
                "合股比例": record.get('consolidation_ratio', ''),
                "生效日期": self._format_date(record.get('effective_date')),
                "临时櫃位": record.get('temporary_counter', ''),
                "状态": record.get('status', '')
            }
            
            # 记录额外的上下文信息
            additional_context = {
                "other_corporate_actions": record.get('other_corporate_actions', ''),
                "data_source": "clickhouse_consolidation",
                "query_timestamp": datetime.now().isoformat()
            }
            
            logger.info(f"成功提取基础信息: {len(extracted_fields)}个字段")
            
            return FieldExtractionResult(
                success=True,
                extractor_name="合股基础信息",
                extracted_fields=extracted_fields,
                fields_count=len([v for v in extracted_fields.values() if v and v != '文档未提及']),
                metadata=additional_context
            )
            
        except Exception as e:
            logger.error(f"基础信息提取失败: {e}")
            return self._create_error_result(str(e))

    def _format_date(self, date_value: Any) -> str:
        """
        格式化日期值
        
        Args:
            date_value: 日期值（可能是datetime、date、字符串或None）
            
        Returns:
            str: 格式化的日期字符串
        """
        if date_value is None:
            return "文档未提及"
        
        if isinstance(date_value, (datetime, date)):
            return date_value.strftime("%Y-%m-%d")
        
        if isinstance(date_value, str) and date_value.strip():
            return date_value.strip()
        
        return "文档未提及"

    def _create_empty_result(self, reason: str) -> FieldExtractionResult:
        """
        创建空结果
        
        Args:
            reason: 空结果的原因
            
        Returns:
            FieldExtractionResult: 空的提取结果
        """
        empty_fields = {field: "文档未提及" for field in self.target_fields}
        
        return FieldExtractionResult(
            success=False,
            extractor_name="合股基础信息",
            extracted_fields=empty_fields,
            fields_count=0,
            error_message=reason,
            metadata={"reason": reason}
        )

    def _create_error_result(self, error_message: str) -> FieldExtractionResult:
        """
        创建错误结果
        
        Args:
            error_message: 错误信息
            
        Returns:
            FieldExtractionResult: 错误的提取结果
        """
        error_fields = {field: "提取失败" for field in self.target_fields}
        
        return FieldExtractionResult(
            success=False,
            extractor_name="合股基础信息",
            extracted_fields=error_fields,
            fields_count=0,
            error_message=error_message
        )

    def _load_system_prompt(self) -> str:
        """基础信息提取器不需要LLM提示词"""
        return ""

    def _load_recall_query(self) -> str:
        """基础信息提取器不需要召回查询"""
        return ""
