"""
财务数据字段提取器

财务组2：财务数据LLM提取器，专门提取供股相关的财务指标和净资产信息。

目标字段（6个）：
- 供股前每股净资产（港元）
- 供股后每股净资产（港元）
- 每股净资产摊薄额（港元）
- 募资总额（毛额，港元）
- 发行费用（港元）
- 募资净额（港元）

作者: HKEX分析团队
版本: 1.0.0
"""

import logging
import re

from ..field_category_extractor import BaseFieldExtractor

logger = logging.getLogger(__name__)


class FinancialDataExtractor(BaseFieldExtractor):
    """
    财务数据字段提取器
    
    专门提取供股相关的财务指标、净资产变化和募资信息。
    使用专业的财务数据分析LLM和向量搜索。
    """

    def __init__(self):
        target_fields = ["供股前每股净资产（港元）", "供股后每股净资产（港元）", "每股净资产摊薄额（港元）",
                         "募资总额（毛额，港元）", "发行费用（港元）", "募资净额（港元）"]

        super().__init__("财务数据", target_fields)
        logger.info("财务数据字段提取器初始化完成")

    def _load_system_prompt(self) -> str:
        """加载财务数据专家系统提示词"""
        return """
你是专业的财务数据分析专家，专门提取供股相关的财务指标和净资产信息。

专业领域：
1. 供股前每股净资产（港元）：供股实施前的每股净资产价值
2. 供股后每股净资产（港元）：供股完成后的每股净资产价值
3. 每股净资产摊薄额（港元）：供股导致的每股净资产摊薄金额
4. 募资总额（毛额，港元）：本次供股的募资总金额（未扣费用）
5. 发行费用（港元）：供股发行过程中的总费用
6. 募资净额（港元）：扣除发行费用后的净募资金额

专业要求：
1. 金额必须以港元为单位，保留小数点后2位
2. 大金额使用千分位分隔符：如"1,000,000,000港元"
3. 净资产摊薄额 = 供股前每股净资产 - 供股后每股净资产
4. 募资净额 = 募资总额 - 发行费用
5. 验证财务数据的逻辑一致性

数值处理：
- 中文数词转换：百万→1,000,000，十亿→1,000,000,000
- 英文缩写：million→百万，billion→十亿
- 货币单位标准化：HK$、港幣→港元

提取重点：
- 在财务报表、招股章程中查找净资产数据
- 关注"每股净资产"、"募集资金"相关章节
- 注意供股前后的对比数据
- 验证募资金额的计算逻辑

输出格式：严格按照字段名称输出，金额包含港元单位，一行一个字段。
"""

    def _load_recall_query(self) -> str:
        """加载财务数据召回查询关键词"""
        return "每股净资产 募资 发行费用 摊薄 净额 港元 财务数据 募集资金"

    def _validate_specific_field(self, field_name: str, field_value: str, context: dict = None) -> str:
        """财务数据字段的特定验证，支持context回填"""
        if field_value == "文档未提及":
            # 尝试从context中回填
            if context:
                backfilled_value = self._pick_basic_numeric(field_name, context)
                if backfilled_value and backfilled_value != "文档未提及":
                    return backfilled_value
            return field_value

        # 金额字段验证和格式化
        if "港元" in field_name or "金额" in field_name:
            formatted_amount = self._format_currency_amount(field_value)
            if formatted_amount:
                return formatted_amount

        return field_value

    def _pick_basic_numeric(self, field_name: str, context: dict) -> str:
        """从context中回填财务数据字段"""
        try:
            basic_info = context.get("basic_info", {})
            if not basic_info:
                return "文档未提及"

            # 定义字段别名映射
            field_aliases = {
                "供股前每股净资产（港元）": ["供股前每股净资产", "供股前每股资产净值", "每股净资产（供股前）"],
                "供股后每股净资产（港元）": ["供股后每股净资产", "供股后每股资产净值", "每股净资产（供股后）"],
                "每股净资产摊薄额（港元）": ["每股净资产摊薄", "净资产摊薄额", "摊薄额"],
                "募资总额（毛额，港元）": ["募资总额", "募集资金总额", "发行总收益", "毛收益"],
                "发行费用（港元）": ["发行费用", "发行成本", "承销费用", "发行开支"],
                "募资净额（港元）": ["募资净额", "募集资金净额", "净收益", "发行净收益"]
            }

            # 尝试用别名查找
            aliases = field_aliases.get(field_name, [field_name])
            for alias in aliases:
                value = basic_info.get(alias)
                if value and value != "文档未提及":
                    # 格式化金额
                    formatted_value = self._format_currency_amount(str(value))
                    logger.info(f"财务字段回填成功: {field_name} = {formatted_value} (别名: {alias})")
                    return formatted_value

            return "文档未提及"

        except Exception as e:
            logger.error(f"财务字段回填失败: {field_name}, 错误: {e}")
            return "文档未提及"

    def _format_currency_amount(self, value: str) -> str:
        """格式化货币金额"""
        try:
            # 移除非数字字符（保留小数点）
            clean_value = re.sub(r'[^\d.]', '', value)

            if not clean_value:
                return value

            # 处理中文数词和单位
            original_value = value.lower()
            multiplier = 1

            if any(word in original_value for word in ['十亿', '億', 'billion']):
                multiplier = 1000000000
            elif any(word in original_value for word in ['百万', '百萬', 'million']):
                multiplier = 1000000
            elif any(word in original_value for word in ['万', '萬']):
                multiplier = 10000

            # 转换为数字
            base_number = float(clean_value) * multiplier

            # 格式化为带千分位的金额
            if base_number >= 1:
                formatted_number = f"{base_number:,.2f}".rstrip('0').rstrip('.')
            else:
                formatted_number = f"{base_number:.2f}"

            return f"{formatted_number}港元"

        except (ValueError, IndexError):
            # 如果转换失败，至少确保有港元单位
            if "港元" not in value and "HK$" not in value:
                return f"{value}港元"
            return value
