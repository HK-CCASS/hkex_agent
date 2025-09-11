# -*- coding: utf-8 -*-
"""
半新股基础信息提取器

从ClickHouse halfnew_data表提取半新股的完整基础信息。
负责获取26个字段的半新股核心数据，为分析提供准确基础信息。

目标字段（26个）：
- 股票标识：股票代码、公司名称
- 上市信息：发行价、上市日期、上市形式、上市费用比率
- 市场表现：累计表现、阶段表现、市值、净资产、理论溢价
- 股权结构：内地持股、CCASS持股、配售比例等
- 认购数据：超额认购倍数、分配比例
- 机构信息：保荐人、承销商、行业
- 重要信息：禁售期、招股书、认购结果等

数据源: ClickHouse halfnew_data表
提取方式: 直接数据库查询（无LLM调用）

作者: HKEX分析团队  
版本: 1.0.0
"""

import logging
from typing import Dict, Any, Optional

from services.tools.clickhouse_query_tool import ClickHouseQueryTool

# 创建简化的基础类，不继承BaseFieldExtractor
class SimpleFieldExtractor:
    """简化的字段提取器基类"""
    def __init__(self, extractor_name: str, target_fields: list):
        self.extractor_name = extractor_name
        self.target_fields = target_fields

# 使用FieldExtractionResult数据类
from dataclasses import dataclass
from typing import Dict, Any, Optional

@dataclass
class FieldExtractionResult:
    """字段提取结果数据结构"""
    success: bool
    extractor_name: str
    extracted_fields: Dict[str, Any] = None
    fields_count: int = 0
    error_message: str = None
    metadata: Dict[str, Any] = None

logger = logging.getLogger(__name__)


class HalfNewBasicInfoExtractor(SimpleFieldExtractor):
    """
    半新股基础信息提取器
    
    负责从halfnew_data表提取半新股的完整基础信息，为分析提供准确数据基础。
    使用纯ClickHouse查询模式，确保数据准确性和响应速度。
    
    特点：
    - 无LLM调用，直接数据库查询
    - 26个字段完整覆盖
    - 毫秒级响应时间
    - 数据一致性保证
    """

    def __init__(self):
        # 定义halfnew_data表的26个目标字段
        target_fields = [
            # 股票标识信息
            "股票代码", "公司名称",
            
            # 上市与定价信息
            "发行价", "上市日期", "上市形式", "上市费用比率",
            
            # 市场表现数据  
            "累计表现", "六个月表现", "一年表现", "市值", "净资产价值", "理论溢价",
            
            # 股权结构信息
            "内地持股", "CCASS持股比例", "CCASS前5大非流通股", "配售比例",
            
            # 认购与分配数据
            "超额认购倍数", "分配比例",
            
            # 机构信息
            "保荐人", "承销商", "行业",
            
            # 其他重要信息
            "禁售期到期", "招股书", "认购结果"
        ]

        super().__init__("半新股基础信息", target_fields)

        # 初始化ClickHouse查询工具
        self.clickhouse = ClickHouseQueryTool()

        logger.info("半新股基础信息提取器初始化完成（halfnew_data表模式）")

    async def extract(self, stock_code: str, context: Dict[str, Any] = None) -> FieldExtractionResult:
        """
        纯ClickHouse提取策略：直接从halfnew_data表获取完整基础信息
        
        Args:
            stock_code: 股票代码（如：00013.hk）
            context: 上下文信息（可选）
            
        Returns:
            FieldExtractionResult: 包含26个字段的提取结果
        """
        try:
            logger.info(f"开始半新股基础信息ClickHouse提取：{stock_code}")

            # 从ClickHouse获取完整基础信息
            basic_fields = await self._get_halfnew_data_from_clickhouse(stock_code)

            if not basic_fields:
                logger.error(f"ClickHouse中未找到{stock_code}的半新股基础信息")
                return FieldExtractionResult(
                    success=False,
                    extractor_name=self.extractor_name,
                    extracted_fields={},
                    fields_count=0,
                    error_message=f"未找到股票代码{stock_code}的半新股基础信息"
                )

            logger.info(f"从ClickHouse成功获取{stock_code}的{len(basic_fields)}个半新股基础信息字段")

            # 返回结果
            return FieldExtractionResult(
                success=True,
                extractor_name=self.extractor_name,
                extracted_fields=basic_fields,
                fields_count=len(basic_fields),
                metadata={
                    'extraction_method': 'clickhouse_only',
                    'data_source': 'halfnew_data',
                    'total_fields_count': len(basic_fields),
                    'stock_code': stock_code
                }
            )

        except Exception as e:
            logger.error(f"半新股基础信息ClickHouse提取失败: {e}")
            return FieldExtractionResult(
                success=False,
                extractor_name=self.extractor_name,
                extracted_fields={},
                fields_count=0,
                error_message=f"半新股基础信息提取异常: {str(e)}"
            )

    async def _get_halfnew_data_from_clickhouse(self, stock_code: str) -> Dict[str, Any]:
        """
        从ClickHouse halfnew_data表获取完整半新股数据
        
        Args:
            stock_code: 股票代码
            
        Returns:
            Dict[str, Any]: 格式化的半新股基础信息字典
        """
        try:
            # 处理股票代码格式 - halfnew_data表中使用.hk后缀
            formatted_code = self._format_stock_code(stock_code)
            
            # 查询halfnew_data表获取最新记录
            query = f"""
            SELECT * FROM halfnew_data 
            WHERE stock_code = '{formatted_code}'
            ORDER BY update_time DESC 
            LIMIT 1
            """

            result = await self.clickhouse.execute_query(query)

            if not result.success or not result.data:
                logger.warning(f"halfnew_data表中未找到股票代码{formatted_code}的数据")
                return {}

            # 获取第一条记录
            raw_data = result.data[0]
            
            # 将原始字段映射为中文字段名
            mapped_fields = self._map_raw_fields_to_chinese(raw_data)
            
            logger.info(f"成功从halfnew_data表获取{formatted_code}的{len(mapped_fields)}个字段")
            return mapped_fields

        except Exception as e:
            logger.error(f"从halfnew_data表查询数据失败: {e}")
            return {}

    def _format_stock_code(self, stock_code: str) -> str:
        """
        格式化股票代码为halfnew_data表的格式
        
        Args:
            stock_code: 输入的股票代码
            
        Returns:
            str: 格式化后的股票代码（如：00013.hk）
        """
        # 去除空格和转换为小写
        code = stock_code.strip().lower()
        
        # 如果已经有.hk后缀，直接返回
        if code.endswith('.hk'):
            return code
            
        # 如果是纯数字，补齐为5位并添加.hk后缀
        if code.isdigit():
            return f"{code.zfill(5)}.hk"
            
        # 其他情况，直接添加.hk后缀
        return f"{code}.hk"

    def _map_raw_fields_to_chinese(self, raw_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        将halfnew_data表的原始字段映射为中文字段名
        
        Args:
            raw_data: 原始数据字典
            
        Returns:
            Dict[str, Any]: 映射后的中文字段字典
        """
        # 字段映射表：原始字段名 -> 中文字段名
        field_mapping = {
            'stock_code': '股票代码',
            'company_name': '公司名称',
            'offer_price': '发行价',
            'listing_date': '上市日期', 
            'cumulative_performance': '累计表现',
            'market_value': '市值',
            'net_asset_value': '净资产价值',
            'theoretical_premium': '理论溢价',
            'mainland_shareholding': '内地持股',
            'ccass_holding_ratio': 'CCASS持股比例',
            'ccass_top5_non_tradable': 'CCASS前5大非流通股',
            'listing_expense_ratio': '上市费用比率',
            'placing_ratio': '配售比例',
            'industry': '行业',
            'oversubscription_multiple': '超额认购倍数',
            'allotment_rate': '分配比例',
            'sponsor': '保荐人',
            'underwriter': '承销商',
            'six_month_performance': '六个月表现',
            'one_year_performance': '一年表现',
            'listing_form': '上市形式',
            'lock_up_expiry': '禁售期到期',
            'prospectus': '招股书',
            'subscription_result': '认购结果'
        }

        # 执行字段映射
        mapped_data = {}
        for raw_field, chinese_field in field_mapping.items():
            if raw_field in raw_data:
                value = raw_data[raw_field]
                # 处理None值和空字符串
                if value is None or value == '':
                    value = '未披露'
                mapped_data[chinese_field] = str(value)
            else:
                mapped_data[chinese_field] = '未披露'

        return mapped_data

    def get_field_descriptions(self) -> Dict[str, str]:
        """
        获取字段描述信息
        
        Returns:
            Dict[str, str]: 字段名到描述的映射
        """
        return {
            "股票代码": "港交所股票代码",
            "公司名称": "上市公司名称",
            "发行价": "IPO发行价格（港币）",
            "上市日期": "在港交所正式上市日期",
            "累计表现": "自上市以来的累计涨跌幅",
            "市值": "当前总市值", 
            "净资产价值": "公司净资产总值",
            "理论溢价": "理论价格溢价比例",
            "内地持股": "内地投资者持股比例",
            "CCASS持股比例": "CCASS系统持股比例",
            "CCASS前5大非流通股": "CCASS前5大非流通股比例",
            "上市费用比率": "上市相关费用占比",
            "配售比例": "配售股份占总发行比例",
            "行业": "所属行业分类",
            "超额认购倍数": "公开发售超额认购倍数",
            "分配比例": "实际分配比例",
            "保荐人": "IPO保荐机构",
            "承销商": "IPO承销商",
            "六个月表现": "上市后六个月表现评估日期",
            "一年表现": "上市后一年表现评估日期",
            "上市形式": "上市方式（IPO/转板等）",
            "禁售期到期": "股份禁售期到期日期",
            "招股书": "招股书文件链接或状态",
            "认购结果": "认购结果公告链接或状态"
        }
