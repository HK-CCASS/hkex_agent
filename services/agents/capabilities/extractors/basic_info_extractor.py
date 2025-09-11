"""
基础信息字段提取器

基础信息组ClickHouse提取器，负责从rights_data表提取供股的基础信息字段。
作为第1组提取器，为其他8个专业组提供准确的上下文信息。

目标字段（21个）：
- 股票代码、公司名称、公告日期、供股价（港币）、供股比例
- 现价（港币）、包销商、除权日、状态等完整基础信息
- 所有字段直接从rights_data表获取，确保100%准确性

数据源: ClickHouse rights_data表（完整无重复数据）
提取方式: 直接数据库查询 + 价格字段解析（无LLM调用）

作者: HKEX分析团队
版本: 3.0.0 - rights_data表迁移版本
"""

import logging
from typing import Dict, Any

from services.tools.clickhouse_query_tool import ClickHouseQueryTool
from ..field_category_extractor import BaseFieldExtractor, FieldExtractionResult

logger = logging.getLogger(__name__)


class BasicInfoExtractor(BaseFieldExtractor):
    """
    基础信息字段提取器
    
    负责从rights_data表提取供股的核心基础信息，为后续专业组提供准确上下文。
    使用纯ClickHouse查询模式 + 价格字段智能解析，确保数据准确性和响应速度。
    """

    def __init__(self):
        target_fields = ["股票代码", "公司名称", "公告日期", "供股价（港币）", "供股价溢价(折让)文本",
            "供股价溢价(折让)比例", "供股比例", "现价（港币）", "现价溢价(折让)文本", "现价溢价(折让)比例", "合/拆/红股",
            "包销商", "除权日", "供股权开始买卖", "供股权结束买卖", "最后付款", "公布结果", "派送日", "状态", ]

        super().__init__("基础信息", target_fields)

        # 初始化ClickHouse查询工具用于从rights_data表获取数据
        self.clickhouse = ClickHouseQueryTool()

        logger.info("基础信息字段提取器初始化完成（rights_data表模式）")

    def _parse_price_with_premium(self, price_str: str) -> Dict[str, str]:
        """
        解析价格字段，提取价格和溢价信息
        输入：'0.334 / (35.77%)' 或 '0.275 / (17.66%)' 或 '2.0 / 5614.29%'
        输出：{'price': '0.334', 'premium_text': '35.77%', 'premium_ratio': '35.77'}
        """
        if not price_str or price_str.strip() == '-':
            return {
                'price': '数据未录入',
                'premium_text': '数据未录入', 
                'premium_ratio': '数据未录入'
            }
        
        try:
            if '/' in price_str:
                parts = price_str.split('/')
                price = parts[0].strip()
                
                # 处理溢价部分 - 可能带括号也可能不带
                premium_part = parts[1].strip()
                if premium_part.startswith('(') and premium_part.endswith(')'):
                    premium_part = premium_part[1:-1]  # 去掉括号
                
                premium_text = premium_part
                # 提取数字部分作为比例
                premium_ratio = premium_part.replace('%', '').strip()
                
                return {
                    'price': price,
                    'premium_text': premium_text,
                    'premium_ratio': premium_ratio
                }
            else:
                # 只有价格，没有溢价信息
                return {
                    'price': price_str.strip(),
                    'premium_text': '数据未录入',
                    'premium_ratio': '数据未录入'
                }
        except Exception as e:
            logger.warning(f"价格字段解析失败: {price_str}, 错误: {e}")
            return {
                'price': price_str,
                'premium_text': '解析失败',
                'premium_ratio': '解析失败'
            }

    async def extract(self, stock_code: str, context: Dict[str, Any] = None) -> FieldExtractionResult:
        """
        纯ClickHouse提取策略：直接从rights_data表获取基础信息
        
        不使用LLM，完全依赖rights_data表中的准确供股数据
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
                metadata={'extraction_method': 'clickhouse_only', 'data_source': 'rights_data',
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
        """从 ClickHouse rights_data 表获取最新一条（按 announcement_date）的基础信息"""
        try:
            # 1) 生成候选代码形式（去重）
            raw = stock_code.strip()
            nozero = raw.lstrip('0') or '0'  # 防止全是0的极端情况
            candidates = list(dict.fromkeys([
                f"{raw}.hk", f"{raw}.HK", raw,
                f"{nozero}.hk", f"{nozero}.HK"
            ]))
            # 统一转小写用于匹配
            candidates_lower = [c.lower() for c in candidates]

            # 2) 构建 SQL：一次性 IN 查询 + 按日期降序取最新
            # - 使用 lowerUTF8(stock_code) 做大小写无关匹配
            # - 对 announcement_date/updated_at 做空值最后 (NULLS LAST) 处理
            # - 次级排序按 updated_at，确保同一天多公告时取较新记录
            in_list_literal = ", ".join([f"'{c}'" for c in candidates_lower])
            query = f"""
            SELECT 
                stock_code,
                company_name,
                announcement_date,
                rights_price,
                rights_ratio,
                current_price,
                consolidation_split,
                underwriter,
                ex_rights_date,
                rights_trading_start,
                rights_trading_end,
                final_payment,
                result_announcement,
                distribution_date,
                status,
                update_time,
                rn
            FROM rights_data
            WHERE lowerUTF8(stock_code) IN ({in_list_literal})
            ORDER BY 
                (announcement_date IS NULL) ASC,
                announcement_date DESC,
                (update_time IS NULL) ASC,
                update_time DESC
            LIMIT 1
            """

            result = await self.clickhouse.execute_query(query)
            logger.info(
                f"rights_data查询 candidates={candidates} success={getattr(result, 'success', None)} rows={getattr(result, 'total_rows', None)}")

            if not (result and getattr(result, "success", False) and getattr(result, "data", None)):
                logger.warning(f"未找到 {stock_code} 在 rights_data 表中的记录")
                return {}

            rights_info = result.data[0]

            # 解析价格字段
            rights_price_info = self._parse_price_with_premium(rights_info.get('rights_price'))
            current_price_info = self._parse_price_with_premium(rights_info.get('current_price'))

            # 字段映射
            basic_fields: Dict[str, str] = {}

            def put(key_cn: str, val):
                if val is None or val == "":
                    return
                basic_fields[key_cn] = str(val)

            # 直接映射字段
            put('股票代码', rights_info.get('stock_code'))
            put('公司名称', rights_info.get('company_name'))
            put('公告日期', rights_info.get('announcement_date'))
            put('供股比例', rights_info.get('rights_ratio'))
            put('合/拆/红股', rights_info.get('consolidation_split'))
            put('包销商', rights_info.get('underwriter'))
            put('除权日', rights_info.get('ex_rights_date'))
            put('供股权开始买卖', rights_info.get('rights_trading_start'))
            put('供股权结束买卖', rights_info.get('rights_trading_end'))
            put('最后付款', rights_info.get('final_payment'))
            put('公布结果', rights_info.get('result_announcement'))
            put('派送日', rights_info.get('distribution_date'))
            put('状态', rights_info.get('status'))
            put('更新时间', rights_info.get('update_time'))

            # 解析后的价格字段
            put('供股价（港币）', rights_price_info['price'])
            put('供股价溢价(折让)文本', rights_price_info['premium_text'])
            put('供股价溢价(折让)比例', rights_price_info['premium_ratio'])
            put('现价（港币）', current_price_info['price'])
            put('现价溢价(折让)文本', current_price_info['premium_text'])
            put('现价溢价(折让)比例', current_price_info['premium_ratio'])

            # 补齐期望字段
            basic_fields.setdefault('创建时间', '数据未录入')  # 新表无此字段

            # 5) 补齐所有期望字段（缺失标注“数据未录入”）
            all_expected_fields = [
                '股票代码', '公司名称', '公告日期',
                '供股价（港币）', '供股价溢价(折让)文本', '供股价溢价(折让)比例',
                '供股比例', '现价（港币）', '现价溢价(折让)文本', '现价溢价(折让)比例',
                '合/拆/红股', '包销商', '除权日',
                '供股权开始买卖', '供股权结束买卖', '最后付款', '公布结果', '派送日',
                '状态', '创建时间', '更新时间'
            ]
            for key in all_expected_fields:
                basic_fields.setdefault(key, '数据未录入')

            logger.info(f"从 rights_data 表构建基础信息（最新一条）：{len(basic_fields)} 个字段")
            return basic_fields

        except Exception as e:
            logger.error(f"ClickHouse rights_data 表查询失败: {e}")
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
    5. 供股价：以港币为单位，保留小数点，金额中允许千分位分隔符（如1,234.56）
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
    供股价：75.50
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
