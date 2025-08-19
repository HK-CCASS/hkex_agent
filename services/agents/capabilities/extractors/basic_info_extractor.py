"""
基础信息字段提取器

基础信息组ClickHouse提取器，负责从rights_issue表提取供股的基础信息字段。
作为第1组提取器，为其他8个专业组提供准确的上下文信息。

目标字段（21个）：
- 股票代码、公司名称、公告日期、供股价（港币）、供股比例
- 现价（港币）、包销商、除权日、状态等完整基础信息
- 所有字段直接从rights_issue表获取，确保100%准确性

数据源: ClickHouse rights_issue表
提取方式: 直接数据库查询（无LLM调用）

作者: HKEX分析团队
版本: 2.0.0
"""

import logging
from typing import Dict, Any

from services.tools.clickhouse_query_tool import ClickHouseQueryTool
from ..field_category_extractor import BaseFieldExtractor, FieldExtractionResult

logger = logging.getLogger(__name__)


class BasicInfoExtractor(BaseFieldExtractor):
    """
    基础信息字段提取器
    
    负责从rights_issue表提取供股的核心基础信息，为后续专业组提供准确上下文。
    使用纯ClickHouse查询模式，确保数据准确性和响应速度。
    """

    def __init__(self):
        target_fields = ["股票代码", "公司名称", "公告日期", "供股价（港币）", "供股价溢价(折让)文本",
            "供股价溢价(折让)比例", "供股比例", "现价（港币）", "现价溢价(折让)文本", "现价溢价(折让)比例", "合/拆/红股",
            "包销商", "除权日", "供股权开始买卖", "供股权结束买卖", "最后付款", "公布结果", "派送日", "状态", ]

        super().__init__("基础信息", target_fields)

        # 初始化ClickHouse查询工具用于从rights_issue表获取数据
        self.clickhouse = ClickHouseQueryTool()

        logger.info("基础信息字段提取器初始化完成（rights_issue表模式）")

    async def extract(self, stock_code: str, context: Dict[str, Any] = None) -> FieldExtractionResult:
        """
        纯ClickHouse提取策略：直接从rights_issue表获取基础信息
        
        不使用LLM，完全依赖rights_issue表中的准确供股数据
        """
        try:
            logger.info(f"开始基础信息ClickHouse提取：{stock_code}")

            # 从ClickHouse获取所有基础信息
            basic_fields = await self._get_all_basic_info_from_clickhouse(stock_code)

            if not basic_fields:
                logger.error(f"ClickHouse中未找到{stock_code}的基础信息")
                return FieldExtractionResult(success=False, extractor_name=self.extractor_name, extracted_fields={},
                    fields_count=0, error_message=f"未找到股票代码{stock_code}的基础信息")

            logger.info(f"从ClickHouse成功获取{stock_code}的{len(basic_fields)}个基础信息字段")

            # 返回结果
            return FieldExtractionResult(success=True, extractor_name=self.extractor_name,
                extracted_fields=basic_fields, fields_count=len(basic_fields),
                metadata={'extraction_method': 'clickhouse_only', 'data_source': 'rights_issue',
                    'total_fields_count': len(basic_fields)})

        except Exception as e:
            logger.error(f"基础信息ClickHouse提取失败: {e}")
            return FieldExtractionResult(success=False, extractor_name=self.extractor_name, extracted_fields={},
                fields_count=0, error_message=f"基础信息提取异常: {str(e)}")

    async def _get_metadata_from_clickhouse(self, stock_code: str) -> Dict[str, str]:
        """从ClickHouse pdf_documents表获取元数据"""
        try:
            # 尝试多种股票代码格式
            search_codes = [stock_code,  # 原格式 "00200"
                f"{stock_code}.HK",  # 带.HK后缀 "00200.HK"
                stock_code.lstrip('0'),  # 去前导零 "200"
                f"{stock_code.lstrip('0')}.HK"  # 去前导零+.HK "200.HK"
            ]

            for search_code in search_codes:
                query = f"""
                SELECT DISTINCT 
                    stock_code,
                    company_name,
                    document_type,
                    publish_date,
                    created_at,
                    updated_at
                FROM pdf_documents 
                WHERE stock_code = '{search_code}'
                LIMIT 1
                """

                result = await self.clickhouse.execute_query(query)
                logger.info(f"尝试股票代码格式 {search_code}: success={result.success}, rows={result.total_rows}")

                if result.success and result.data:
                    logger.info(f"✅ 成功匹配股票代码格式: {search_code}")
                    break
            else:
                logger.warning(f"所有格式都未找到{stock_code}的元数据")
                return {}

            if result.success and result.data:
                doc_info = result.data[0]

                # 映射到目标字段
                metadata_fields = {}

                # 直接映射的字段
                if doc_info.get('stock_code'):
                    metadata_fields['股票代码'] = doc_info['stock_code']

                if doc_info.get('company_name'):
                    metadata_fields['公司名称'] = doc_info['company_name']

                if doc_info.get('publish_date'):
                    metadata_fields['公告日期'] = str(doc_info['publish_date'])

                if doc_info.get('created_at'):
                    metadata_fields['创建时间'] = str(doc_info['created_at'])

                if doc_info.get('updated_at'):
                    metadata_fields['更新时间'] = str(doc_info['updated_at'])

                logger.info(f"成功从ClickHouse获取{stock_code}的{len(metadata_fields)}个元数据字段")
                return metadata_fields

            else:
                logger.warning(f"ClickHouse中未找到{stock_code}的元数据")
                return {}

        except Exception as e:
            logger.error(f"ClickHouse元数据查询失败: {e}")
            return {}

    async def _get_all_basic_info_from_clickhouse(self, stock_code: str) -> Dict[str, str]:
        """从ClickHouse rights_issue表获取完整的基础信息"""
        try:
            # 尝试多种股票代码格式
            search_codes = [f"{stock_code}.hk",  # 小写.hk后缀 "00200.hk"
                f"{stock_code}.HK",  # 大写.HK后缀 "00200.HK"
                stock_code,  # 原格式 "00200"
                f"{stock_code.lstrip('0')}.hk",  # 去前导零+.hk "200.hk"
                f"{stock_code.lstrip('0')}.HK"  # 去前导零+.HK "200.HK"
            ]

            for search_code in search_codes:
                query = f"""
                SELECT 
                    stock_code,
                    company_name,
                    announcement_date,
                    rights_price,
                    rights_price_premium_text,
                    rights_price_premium,
                    rights_ratio,
                    current_price,
                    current_price_premium_text,
                    current_price_premium,
                    stock_adjustment,
                    underwriter,
                    ex_rights_date,
                    rights_trading_start,
                    rights_trading_end,
                    final_payment_date,
                    result_announcement_date,
                    allotment_date,
                    status,
                    created_at,
                    updated_at
                FROM rights_issue 
                WHERE stock_code = '{search_code}'
                LIMIT 1
                """

                result = await self.clickhouse.execute_query(query)
                logger.info(f"尝试股票代码格式 {search_code}: success={result.success}, rows={result.total_rows}")

                if result.success and result.data:
                    logger.info(f"✅ 成功匹配股票代码格式: {search_code}")
                    rights_info = result.data[0]
                    break
            else:
                logger.warning(f"所有格式都未找到{stock_code}在rights_issue表中的数据")
                return {}

            # 构建完整的基础信息字段 - 直接从rights_issue表映射
            basic_fields = {}

            # 从ClickHouse rights_issue表直接获取的准确字段
            if rights_info.get('stock_code'):
                basic_fields['股票代码'] = rights_info['stock_code']

            if rights_info.get('company_name'):
                basic_fields['公司名称'] = rights_info['company_name']

            if rights_info.get('announcement_date'):
                basic_fields['公告日期'] = str(rights_info['announcement_date'])

            if rights_info.get('rights_price'):
                basic_fields['供股价（港币）'] = str(rights_info['rights_price'])

            if rights_info.get('rights_price_premium_text'):
                basic_fields['供股价溢价(折让)文本'] = rights_info['rights_price_premium_text']

            if rights_info.get('rights_price_premium'):
                basic_fields['供股价溢价(折让)比例'] = str(rights_info['rights_price_premium'])

            if rights_info.get('rights_ratio'):
                basic_fields['供股比例'] = rights_info['rights_ratio']

            if rights_info.get('current_price'):
                basic_fields['现价（港币）'] = str(rights_info['current_price'])

            if rights_info.get('current_price_premium_text'):
                basic_fields['现价溢价(折让)文本'] = rights_info['current_price_premium_text']

            if rights_info.get('current_price_premium'):
                basic_fields['现价溢价(折让)比例'] = str(rights_info['current_price_premium'])

            if rights_info.get('stock_adjustment'):
                basic_fields['合/拆/红股'] = rights_info['stock_adjustment']

            if rights_info.get('underwriter'):
                basic_fields['包销商'] = rights_info['underwriter']

            if rights_info.get('ex_rights_date'):
                basic_fields['除权日'] = str(rights_info['ex_rights_date'])

            if rights_info.get('rights_trading_start'):
                basic_fields['供股权开始买卖'] = str(rights_info['rights_trading_start'])

            if rights_info.get('rights_trading_end'):
                basic_fields['供股权结束买卖'] = str(rights_info['rights_trading_end'])

            if rights_info.get('final_payment_date'):
                basic_fields['最后付款'] = str(rights_info['final_payment_date'])

            if rights_info.get('result_announcement_date'):
                basic_fields['公布结果'] = str(rights_info['result_announcement_date'])

            if rights_info.get('allotment_date'):
                basic_fields['派送日'] = str(rights_info['allotment_date'])

            if rights_info.get('status'):
                basic_fields['状态'] = rights_info['status']

            # 对于没有直接映射的字段，设置为默认值
            default_fields = {'创建时间': str(rights_info.get('created_at', '数据未录入')),
                '更新时间': str(rights_info.get('updated_at', '数据未录入'))}

            # 添加默认字段（只有在不存在时才添加）
            for field_name, default_value in default_fields.items():
                if field_name not in basic_fields:
                    basic_fields[field_name] = default_value

            # 对于仍然缺失的字段，标记为"数据未录入"
            all_expected_fields = ['股票代码', '公司名称', '公告日期', '供股价（港币）', '供股价溢价(折让)文本',
                '供股价溢价(折让)比例', '供股比例', '现价（港币）', '现价溢价(折让)文本', '现价溢价(折让)比例',
                '合/拆/红股', '包销商', '除权日', '供股权开始买卖', '供股权结束买卖', '最后付款', '公布结果', '派送日',
                '状态', '创建时间', '更新时间']

            for field_name in all_expected_fields:
                if field_name not in basic_fields:
                    basic_fields[field_name] = '数据未录入'

            logger.info(f"从rights_issue表构建完整基础信息：{len(basic_fields)}个字段")
            return basic_fields

        except Exception as e:
            logger.error(f"ClickHouse rights_issue表查询失败: {e}")
            return {}

    def _load_system_prompt(self) -> str:
        """加载基础信息专家系统提示词"""
        return """
    你是专业的港股供股基础信息分析专家，专门从供股公告和相关文档中提取核心基础信息。

    专业要求：
    1. 股票代码：提取4或5位数代码，格式如"0001"、"0700"、"12345"
    2. 公司名称：提取完整的中文公司名称
    3. 公告日期：统一格式为YYYY-MM-DD
    4. 除权日：供股除权的具体日期，格式YYYY-MM-DD
    5. 供股价格：以港元为单位，保留小数点，金额中允许千分位分隔符（如1,234.56）
    6. 供股价溢价(折让)文本：描述供股价相较现价的溢价或折让情况
    7. 供股价溢价(折让)比例：百分比形式，如"5%"或"-3%"
    8. 供股比例：格式如"1供2"、"每2股供1股"等
    9. 现价：当前股价，港元单位，保留小数点，金额中允许千分位分隔符
    10. 现价溢价(折让)文本：描述现价相较供股价的溢价或折让情况
    11. 现价溢价(折让)比例：百分比形式，如"5%"或"-3%"
    12. 合/拆/红股：如"合股"、"拆股"、"红股"等相关信息
    13. 包销商：承销机构名称，如为非包销则写"非包销"
    14. 供股权开始买卖：供股权开始交易日期，格式YYYY-MM-DD
    15. 供股权结束买卖：供股权结束交易日期，格式YYYY-MM-DD
    16. 最后付款：最后付款日期，格式YYYY-MM-DD
    17. 公布结果：供股结果公布日期，格式YYYY-MM-DD
    18. 派送日：供股股份派送日期，格式YYYY-MM-DD
    19. 状态：如"进行中"、"已完成"、"已取消"等
    20. 创建时间：数据创建时间，格式YYYY-MM-DD HH:MM:SS
    21. 更新时间：数据最后更新时间，格式YYYY-MM-DD HH:MM:SS

    注意事项：
    - 严格按照字段名称输出
    - 保持数据格式的准确性
    - 缺失信息输出"文档未提及"
    - 金额数值包含千分位分隔符（如1,234.56）
    - 日期和时间格式必须统一，确保无歧义
    - 每个字段单独一行，使用中文冒号分隔字段名和值

    输出格式示例：
    股票代码：00001
    公司名称：腾讯控股有限公司
    公告日期：2024-06-01
    供股价格：75.50
    供股比例：1供2
    状态：进行中
    ...
    """

    def _load_recall_query(self) -> str:
        """加载基础信息召回查询关键词"""
        return "股票代码，公司名称公佈日，供股价（港币），供股价溢价(折让)文本，供股价溢价(折让)比例，供股比例，现价（港币），现价溢价(折让)文本，现价溢价(折让)比例，合/拆/红股，包销商，除权日，供股权开始买卖，供股权结束买卖，最後付款，公佈结果，派送日，状态"

    def _validate_specific_field(self, field_name: str, field_value: str) -> str:
        """基础信息字段的特定验证"""
        if field_value == "文档未提及":
            return field_value

        # 股票代码验证
        if field_name == "股票代码":
            # 提取数字部分并格式化为4位
            import re
            numbers = re.findall(r'\d+', field_value)
            if numbers:
                code = numbers[0].zfill(4)  # 左补零到4位
                return code

        # 日期格式验证
        elif "日期" in field_name or field_name == "除权日":
            # 简单的日期格式检查和转换
            if "年" in field_value and "月" in field_value and "日" in field_value:
                import re
                # 提取年月日数字
                date_match = re.search(r'(\d{4})年(\d{1,2})月(\d{1,2})日', field_value)
                if date_match:
                    year, month, day = date_match.groups()
                    return f"{year}-{month.zfill(2)}-{day.zfill(2)}"

        # 价格格式验证
        elif "价格" in field_name or "现价" in field_name:
            # 确保包含数字和港元
            import re
            if re.search(r'\d+', field_value):
                if "港元" not in field_value and "HK$" not in field_value:
                    return f"{field_value}港元"

        # 供股比例验证
        elif field_name == "供股比例":
            # 标准化比例格式
            import re
            # 查找数字比例模式
            ratio_match = re.search(r'(\d+)[供:](\d+)', field_value)
            if ratio_match:
                return f"{ratio_match.group(1)}供{ratio_match.group(2)}"

            # 查找"每X股供Y股"模式
            every_match = re.search(r'每(\d+)股.*?供(\d+)股', field_value)
            if every_match:
                return f"每{every_match.group(1)}股供{every_match.group(2)}股"

        return field_value
