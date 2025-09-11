# -*- coding: utf-8 -*-
"""
合股基础信息字段提取器

负责从ClickHouse consolidation_data表提取合股的核心基础信息，为后续专业组提供准确上下文。
使用纯ClickHouse查询模式，确保数据准确性和响应速度。

作者: HKEX分析团队
版本: 2.0.0 - consolidation_data表迁移版本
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
    
    负责从consolidation_data表提取合股的核心基础信息，为后续专业组提供准确上下文。
    使用纯ClickHouse查询模式，确保数据准确性和响应速度。
    """

    def __init__(self):
        target_fields = [
            "股票代码", "公司名称", "公告日期", "股东大会日期", "合股比例", 
            "生效日期", "其他资本活动", "状态"
        ]
        
        super().__init__("合股基础信息", target_fields)
        
        # 初始化ClickHouse查询工具用于从consolidation_data表获取数据
        self.clickhouse = ClickHouseQueryTool()
        
        logger.info("合股基础信息字段提取器初始化完成（consolidation_data表模式）")

    async def extract(self, stock_code: str, context: Dict[str, Any] = None) -> FieldExtractionResult:
        """
        从ClickHouse consolidation_data表提取基础信息
        
        Args:
            stock_code: 股票代码
            context: 上下文信息（可选）
            
        Returns:
            FieldExtractionResult: 提取结果
        """
        try:
            logger.info(f"开始从consolidation_data表提取基础信息: {stock_code}")
            
            # 构建ClickHouse查询 - 支持多种股票代码格式
            search_codes = [
                stock_code,  # 原格式 "00328"
                f"{stock_code}.hk",  # 小写后缀 "00328.hk"
                f"{stock_code}.HK",  # 大写后缀 "00328.HK"
                stock_code.lstrip('0'),  # 去前导零 "328"
                f"{stock_code.lstrip('0')}.hk",  # 去前导零+小写 "328.hk"
                f"{stock_code.lstrip('0')}.HK"   # 去前导零+大写 "328.HK"
            ]
            
            result = None
            for search_code in search_codes:
                query = f"""
                SELECT 
                    stock_code,
                    company_name,
                    announcement_date,
                    agm_date,
                    consolidation_ratio,
                    effective_date,
                    other_capital_activities,
                    status,
                    update_time
                FROM hkex_analysis.consolidation_data
                WHERE stock_code = '{search_code}'
                ORDER BY announcement_date DESC
                LIMIT 1
                """
                
                result = await self.clickhouse.execute_query(query)
                logger.info(f"尝试股票代码格式 {search_code}: success={result.success}, rows={getattr(result, 'total_rows', 0) if result else 0}")
                
                if result and result.success and result.data:
                    logger.info(f"✅ 成功匹配股票代码格式: {search_code}")
                    break
            else:
                logger.warning(f"所有格式都未找到{stock_code}的合股记录")
            
            if not result or not result.success or not result.data:
                logger.warning(f"未找到股票代码 {stock_code} 的合股记录")
                return self._create_empty_result("未找到合股记录")
            
            # 获取最新的合股记录
            record = result.data[0]
            
            # 提取字段信息
            extracted_fields = {
                "股票代码": self._format_field(record.get('stock_code')),
                "公司名称": self._format_field(record.get('company_name')),
                "公告日期": self._format_date(record.get('announcement_date')),
                "股东大会日期": self._format_date(record.get('agm_date')),
                "合股比例": self._format_field(record.get('consolidation_ratio')),
                "生效日期": self._format_date(record.get('effective_date')),
                "其他资本活动": self._format_field(record.get('other_capital_activities')),
                "状态": self._format_field(record.get('status'))
            }
            
            # 记录额外的上下文信息
            additional_context = {
                "update_time": record.get('update_time', ''),
                "data_source": "clickhouse_consolidation_data",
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
            return "待公布"
        
        if isinstance(date_value, (datetime, date)):
            return date_value.strftime("%Y-%m-%d")
        
        if isinstance(date_value, str):
            stripped = date_value.strip()
            # 检查是否是ClickHouse的NULL标记或空值标记
            if stripped in ['\\N', 'NULL', '', '-']:
                return "待公布"
            return stripped
        
        return "待公布"
    
    def _format_field(self, field_value: Any) -> str:
        """
        格式化字段值，处理空值和特殊标记
        
        Args:
            field_value: 字段值
            
        Returns:
            str: 格式化的字段值
        """
        if field_value is None:
            return "数据未录入"
        
        if isinstance(field_value, str):
            stripped = field_value.strip()
            # 检查是否是空值标记
            if stripped in ['\\N', 'NULL', '', '-', 'N/A']:
                return "数据未录入"
            return stripped
        
        return str(field_value)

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
