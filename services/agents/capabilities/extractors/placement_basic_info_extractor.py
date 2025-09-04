"""
配股基础信息字段提取器

配股基础信息提取器，负责从placement表提取配股的基础信息字段。
作为第1组提取器，为其他7个专业组提供准确的上下文信息。

目标字段（15个业务字段）：
- stock_code, company_name, announcement_date
- placement_price, placement_price_premium_text, placement_price_premium
- new_shares_ratio, current_price, current_price_premium_text, current_price_premium
- placement_agent, authorization_method, placement_method, completion_date, status

数据源: ClickHouse placement表
提取方式: 直接数据库查询（无LLM调用）

作者: HKEX分析团队
版本: 1.0.0
"""

import logging
from typing import Dict, Any

from services.tools.clickhouse_query_tool import ClickHouseQueryTool
from ..field_category_extractor import BaseFieldExtractor, FieldExtractionResult

logger = logging.getLogger(__name__)


class PlacementBasicInfoExtractor(BaseFieldExtractor):
    """
    配股基础信息字段提取器

    负责从placement表提取配股的核心基础信息，为后续专业组提供准确上下文。
    使用纯ClickHouse查询模式，确保数据准确性和响应速度。
    """

    def __init__(self):
        target_fields = ["股票代码", "公司名称", "公告日期", "配股价（港币）", "配股价溢价(折让)文本",
            "配股价溢价(折让)比例", "新股比例", "现价（港币）", "现价溢价(折让)文本", "现价溢价(折让)比例", "配售代理",
            "授权方式", "配售方式", "完成配售日期", "状态"]

        super().__init__("配股基础信息", target_fields)

        # 初始化ClickHouse查询工具用于从placement表获取数据
        self.clickhouse = ClickHouseQueryTool()

        logger.info("配股基础信息字段提取器初始化完成（placement表模式）")

    async def extract(self, stock_code: str, context: Dict[str, Any] = None) -> FieldExtractionResult:
        """
        纯ClickHouse提取策略：直接从placement表获取基础信息

        不使用LLM，完全依赖placement表中的准确配股数据
        """
        try:
            logger.info(f"开始配股基础信息ClickHouse提取：{stock_code}")

            # 从ClickHouse获取所有基础信息
            basic_fields = await self._get_all_basic_info_from_placement(stock_code)

            if not basic_fields:
                logger.error(f"ClickHouse中未找到{stock_code}的配股基础信息")
                return FieldExtractionResult(success=False, extractor_name=self.extractor_name, extracted_fields={},
                                             fields_count=0, error_message=f"未找到股票代码{stock_code}的配股基础信息")

            logger.info(f"从ClickHouse成功获取{stock_code}的{len(basic_fields)}个配股基础信息字段")

            # 返回结果
            return FieldExtractionResult(success=True, extractor_name=self.extractor_name,
                                         extracted_fields=basic_fields, fields_count=len(basic_fields),
                                         metadata={'extraction_method': 'clickhouse_only', 'data_source': 'placement',
                                                   'total_fields_count': len(basic_fields)})

        except Exception as e:
            logger.error(f"配股基础信息ClickHouse提取失败: {e}")
            return FieldExtractionResult(success=False, extractor_name=self.extractor_name, extracted_fields={},
                                         fields_count=0, error_message=f"配股基础信息提取异常: {str(e)}")

    async def _get_metadata_from_placement(self, stock_code: str) -> Dict[str, str]:
        """从ClickHouse placement表获取元数据"""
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
                    announcement_date,
                    created_at,
                    updated_at
                FROM placement
                WHERE stock_code = '{search_code}'
                LIMIT 1
                """

                result = await self.clickhouse.execute_query(query)
                logger.info(f"尝试股票代码格式 {search_code}: success={result.success}, rows={result.total_rows}")

                if result.success and result.data:
                    logger.info(f"✅ 成功匹配股票代码格式: {search_code}")
                    break
            else:
                logger.warning(f"所有格式都未找到{stock_code}的配股元数据")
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

                if doc_info.get('announcement_date'):
                    metadata_fields['公告日期'] = str(doc_info['announcement_date'])

                if doc_info.get('created_at'):
                    metadata_fields['创建时间'] = str(doc_info['created_at'])

                if doc_info.get('updated_at'):
                    metadata_fields['更新时间'] = str(doc_info['updated_at'])

                logger.info(f"成功从placement表获取{stock_code}的{len(metadata_fields)}个元数据字段")
                return metadata_fields

            else:
                logger.warning(f"ClickHouse中未找到{stock_code}的配股元数据")
                return {}

        except Exception as e:
            logger.error(f"ClickHouse配股元数据查询失败: {e}")
            return {}

    async def _get_all_basic_info_from_placement(self, stock_code: str) -> Dict[str, str]:
        """从 ClickHouse placement 表获取最新一条（按 announcement_date）的基础信息"""
        try:
            # 1) 生成候选代码形式（去重）
            raw = stock_code.strip()
            nozero = raw.lstrip('0') or '0'  # 防止全是0的极端情况
            candidates = list(dict.fromkeys([f"{raw}.hk", f"{raw}.HK", raw, f"{nozero}.hk", f"{nozero}.HK"]))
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
                placement_price,
                placement_price_premium_text,
                placement_price_premium,
                new_shares_ratio,
                current_price,
                current_price_premium_text,
                current_price_premium,
                placement_agent,
                authorization_method,
                placement_method,
                completion_date,
                status,
                created_at,
                updated_at
            FROM placement
            WHERE lowerUTF8(stock_code) IN ({in_list_literal})
            ORDER BY
                (announcement_date IS NULL) ASC,  -- False(0) 在前，True(1) 在后 → NULLS LAST
                announcement_date DESC,
                (updated_at IS NULL) ASC,
                updated_at DESC
            LIMIT 1
            """

            result = await self.clickhouse.execute_query(query)
            logger.info(
                f"placement查询 candidates={candidates} success={getattr(result, 'success', None)} rows={getattr(result, 'total_rows', None)}")

            if not (result and getattr(result, "success", False) and getattr(result, "data", None)):
                logger.warning(f"未找到 {stock_code} 在 placement 表中的记录")
                return {}

            placement_info = result.data[0]

            # 3) 字段映射（保留目标字段名称）
            basic_fields: Dict[str, str] = {}

            def put(key_cn: str, val):
                if val is None or val == "":
                    return
                basic_fields[key_cn] = str(val)

            put('股票代码', placement_info.get('stock_code'))
            put('公司名称', placement_info.get('company_name'))
            put('公告日期', placement_info.get('announcement_date'))
            put('配股价（港币）', placement_info.get('placement_price'))
            put('配股价溢价(折让)文本', placement_info.get('placement_price_premium_text'))
            put('配股价溢价(折让)比例', placement_info.get('placement_price_premium'))
            put('新股比例', placement_info.get('new_shares_ratio'))
            put('现价（港币）', placement_info.get('current_price'))
            put('现价溢价(折让)文本', placement_info.get('current_price_premium_text'))
            put('现价溢价(折让)比例', placement_info.get('current_price_premium'))
            put('配售代理', placement_info.get('placement_agent'))
            put('授权方式', placement_info.get('authorization_method'))
            put('配售方式', placement_info.get('placement_method'))
            put('完成配售日期', placement_info.get('completion_date'))
            put('状态', placement_info.get('status'))

            # 4) 创建/更新元信息（若存在则覆盖）
            basic_fields.setdefault('创建时间', str(placement_info.get('created_at', '数据未录入')))
            basic_fields.setdefault('更新时间', str(placement_info.get('updated_at', '数据未录入')))

            # 5) 补齐所有期望字段（缺失标注"数据未录入"）
            all_expected_fields = ['股票代码', '公司名称', '公告日期', '配股价（港币）', '配股价溢价(折让)文本',
                '配股价溢价(折让)比例', '新股比例', '现价（港币）', '现价溢价(折让)文本', '现价溢价(折让)比例',
                '配售代理', '授权方式', '配售方式', '完成配售日期', '状态', '创建时间', '更新时间']
            for key in all_expected_fields:
                basic_fields.setdefault(key, '数据未录入')

            logger.info(f"从 placement 表构建配股基础信息（最新一条）：{len(basic_fields)} 个字段")
            return basic_fields

        except Exception as e:
            logger.error(f"ClickHouse placement 表查询失败: {e}")
            return {}

    def _load_system_prompt(self) -> str:
        """加载配股基础信息专家系统提示词"""
        return """
                    你是专业的港股配股基础信息分析专家，专门从配股公告和相关文档中提取核心基础信息。
                
                    专业要求：
                    1. 股票代码：提取4或5位数代码，格式如"0001"、"0700"、"12345"
                    2. 公司名称：提取完整的中文公司名称
                    3. 公告日期：统一格式为YYYY-MM-DD
                    4. 配股价：以港币为单位，保留小数点，金额中允许千分位分隔符（如1,234.56）
                    5. 配股价溢价(折让)文本：描述配股价相较现价的溢价或折让情况
                    6. 配股价溢价(折让)比例：百分比形式，如"5%"或"-3%"
                    7. 新股比例：格式如"10%"、"15.5%"等
                    8. 现价：当前股价，港元单位，保留小数点，金额中允许千分位分隔符
                    9. 现价溢价(折让)文本：描述现价相较配股价的溢价或折让情况
                    10. 现价溢价(折让)比例：百分比形式，如"5%"或"-3%"
                    11. 配售代理：负责配售的机构名称
                    12. 授权方式：一般授权/特别授权
                    13. 配售方式：尽力基准/包销等
                    14. 完成配售日期：配股完成的日期，格式YYYY-MM-DD
                    15. 状态：如"进行中"、"已完成"、"已取消"等
                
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
                    配股价：75.50
                    新股比例：10.0%
                    状态：进行中
    ...
    """

    def _load_recall_query(self) -> str:
        """加载配股基础信息召回查询关键词"""
        return "股票代码，公司名称，公告日期，配股价（港币），配股价溢价(折让)文本，配股价溢价(折让)比例，新股比例，现价（港币），现价溢价(折让)文本，现价溢价(折让)比例，配售代理，授权方式，配售方式，完成配售日期，状态"

    def _validate_specific_field(self, field_name: str, field_value: str) -> str:
        """配股基础信息字段的特定验证"""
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
        elif "日期" in field_name:
            # 简单的日期格式检查和转换
            if "年" in field_value and "月" in field_value and "日" in field_value:
                import re
                # 提取年月日数字
                date_match = re.search(r'(\d{4})年(\d{1,2})月(\d{1,2})日', field_value)
                if date_match:
                    year, month, day = date_match.groups()
                    return f"{year}-{month.zfill(2)}-{day.zfill(2)}"

        # 价格格式验证
        elif "价格" in field_name or "现价" in field_name or "配股价" in field_name:
            # 确保包含数字
            import re
            if re.search(r'\d+', field_value):
                if "港元" not in field_value and "HK$" not in field_value:
                    return f"{field_value}港元"

        # 比例验证
        elif field_name == "新股比例":
            # 确保包含百分号
            import re
            if re.search(r'\d+', field_value):
                if "%" not in field_value:
                    return f"{field_value}%"

        return field_value
