"""
结构化数据获取能力模块

负责从ClickHouse数据库获取供股相关的结构化数据，
包括股票代码、公司名称、公告日期、价格、比例等基础信息。

作者: HKEX分析团队
版本: 1.0.0
"""

import logging
from typing import Dict, List, Any, Optional

from services.tools.clickhouse_query_tool import ClickHouseQueryTool
from services.utils import to_clickhouse_format
from .base_capability import BaseCapability, CapabilityResult

logger = logging.getLogger(__name__)


class StructuredDataCapability(BaseCapability):
    """
    结构化数据获取能力
    
    从ClickHouse数据库获取供股基础数据，包括：
    - 股票代码、公司名称
    - 公告日期、除权日期
    - 供股价格、供股比例
    - 包销商、状态等
    """

    def __init__(self):
        """初始化结构化数据获取能力"""
        super().__init__("StructuredDataCapability")
        self.db_tool = ClickHouseQueryTool()

    async def execute(self, stock_code: str, context_data: Dict[str, Any] = None, **kwargs) -> CapabilityResult:
        """
        执行结构化数据获取
        
        Args:
            stock_code: 股票代码
            context_data: 上下文数据
            **kwargs: 其他参数
                - announcement_date: 可选的公告日期
                
        Returns:
            包含ClickHouse查询结果的能力结果
        """
        try:
            # 验证输入
            if not self.validate_input(stock_code, **kwargs):
                return self.create_error_result("输入参数验证失败")

            # 获取可选的公告日期
            announcement_date = kwargs.get('announcement_date')

            self.logger.info(f"开始获取股票 {stock_code} 的ClickHouse结构化数据")

            # 执行ClickHouse查询
            clickhouse_data = await self._query_clickhouse_data(stock_code, announcement_date)

            if clickhouse_data:
                self.logger.info(f"成功获取ClickHouse数据: {stock_code}")

                # 构建结果数据
                result_data = {"clickhouse_raw_data": clickhouse_data,
                    "processed_fields": self._process_clickhouse_fields(clickhouse_data)}

                # 构建元数据
                metadata = {"data_source": "ClickHouse", "query_stock_code": stock_code,
                    "query_announcement_date": announcement_date,
                    "fields_count": len(clickhouse_data.keys()) if clickhouse_data else 0}

                return self.create_success_result(result_data, metadata)
            else:
                error_msg = f"未找到股票 {stock_code} 的ClickHouse数据"
                self.logger.warning(error_msg)
                return self.create_error_result(error_msg)

        except Exception as e:
            error_msg = f"获取结构化数据失败: {str(e)}"
            self.logger.error(error_msg)
            return self.create_error_result(error_msg)

    async def _query_clickhouse_data(self, stock_code: str, announcement_date: str = None) -> Optional[Dict[str, Any]]:
        """
        从ClickHouse查询供股数据
        
        Args:
            stock_code: 股票代码
            announcement_date: 公告日期(可选)
            
        Returns:
            ClickHouse查询结果
        """
        try:
            clickhouse_stock_code = to_clickhouse_format(stock_code)

            if announcement_date:
                query = f"""
                SELECT *
                FROM rights_issue
                WHERE stock_code = '{clickhouse_stock_code}'
                AND announcement_date = '{announcement_date}'
                ORDER BY announcement_date DESC
                LIMIT 1
                """
            else:
                query = f"""
                SELECT *
                FROM rights_issue
                WHERE stock_code = '{clickhouse_stock_code}'
                AND announcement_date >= today() - 365
                ORDER BY announcement_date DESC
                LIMIT 1
                """

            result = await self.db_tool.execute_query(query)

            if result.success and result.data:
                self.logger.info(f"ClickHouse查询成功，返回 {len(result.data)} 条记录")
                return result.data[0]
            else:
                self.logger.warning(f"ClickHouse查询无结果: {stock_code}")
            return None

        except Exception as e:
            self.logger.error(f"ClickHouse查询失败: {e}")
            return None

    def _process_clickhouse_fields(self, raw_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        处理ClickHouse原始数据字段
        
        Args:
            raw_data: ClickHouse原始数据
            
        Returns:
            处理后的字段数据
        """
        if not raw_data:
            return {}

        # 定义关键字段映射
        key_fields = {
            'stock_code': '股票代码',
            'company_name': '公司名称',
            'announcement_date': '公布日',
            'rights_price': '供股价（港元）',
            'rights_price_premium_text': '供股价溢价(折让)',
            'rights_price_premium': '供股价溢价(折让)比例',
            'rights_ratio': '供股比例',
            'current_price': '现价（港元）',
            'current_price_premium_text': '现价溢价(折让)',
            'current_price_premium': '现价溢价(折让)比例',
            'stock_adjustment': '合/拆/红股',
            'underwriter': '包销商',
            'ex_rights_date': '除权日',
            'rights_trading_start': '供股权开始买卖日期',
            'rights_trading_end': '供股权结束买卖日期',
            'final_payment_date': '最后付款日期',
            'result_announcement_date': '公布结果日期',
            'allotment_date': '派送日',
            'status': '状态',
            'created_at': '创建时间',
            'updated_at': '更新时间'
        }

        processed_fields = {}

        for db_field, display_name in key_fields.items():
            value = raw_data.get(db_field)
            if value is not None:
                processed_fields[display_name] = str(value)
            else:
                processed_fields[display_name] = "文档未提及"

        return processed_fields

    def get_required_fields(self) -> List[str]:
        """
        获取该能力模块负责的字段列表
        
        Returns:
            结构化数据字段列表
        """
        return ["股票代码", "公司名称", "公布日", "供股价（港元）", "供股比例", "现价（港元）", "除权日", "最后接纳时间",
            "包销商", "状态"]

    async def close(self):
        """清理资源"""
        try:
            if hasattr(self.db_tool, 'close'):
                await self.db_tool.close()
            await super().close()
        except Exception as e:
            self.logger.error(f"清理StructuredDataCapability资源失败: {e}")
