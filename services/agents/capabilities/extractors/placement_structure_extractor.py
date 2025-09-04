"""
配股结构字段提取器

配股结构提取器，专门提取配股股份结构和募资计算的核心数据。
这是配股分析中最重要的一组字段，包含股份数量、比例、募资额等关键信息。

目标字段（12个）：
- placement_shares (配售股份数)
- shares_outstanding_before (配售前已发行股本)
- shares_outstanding_after (配售后已发行股本)
- placement_shares_ratio_current (占现有股本比例)
- placement_shares_ratio_enlarged (占扩大后股本比例)
- par_value_per_share (每股面值)
- gross_proceeds (募资总额)
- net_proceeds (募资净额)
- placement_commission_rate (配售佣金率)
- last_close_price (协议日收市价)
- avg5d_close_price (前5日均价)
- discount_vs_avg5d (相对5日均价折让)

作者: HKEX分析团队
版本: 1.0.0
"""

import logging
import re
from typing import Dict, Any

from ..field_category_extractor import BaseFieldExtractor

logger = logging.getLogger(__name__)


class PlacementStructureExtractor(BaseFieldExtractor):
    """
    配股结构字段提取器

    专门提取配股股份结构和募资计算的核心数据。
    使用专业的配股结构分析LLM和向量搜索。
    """

    def __init__(self):
        target_fields = [
            "配售股份数", "配售前已发行股本", "配售后已发行股本", "占现有股本比例",
            "占扩大后股本比例", "每股面值", "募资总额", "募资净额",
            "配售佣金率", "协议日收市价", "前5日均价", "相对5日均价折让"
        ]

        super().__init__("配股结构", target_fields)
        logger.info("配股结构字段提取器初始化完成")

    def _load_system_prompt(self) -> str:
        """加载配股结构专家系统提示词"""
        return """
你是专业的港股配股结构分析专家，专门提取配股相关的股份结构和募资计算信息。

专业领域：
1. 配售股份数：本次配股发行的股份数量
2. 配售前已发行股本：配股实施前的已发行股份总数
3. 配售后已发行股本：配股完成后的已发行股份总数
4. 占现有股本比例：配售股份数占配售前股本的比例
5. 占扩大后股本比例：配售股份数占配售后股本的比例
6. 每股面值：公司股份的面值，通常为0.02港元或0.10港元
7. 募资总额：配股的毛募资金额（扣除费用前）
8. 募资净额：扣除发行费用后的净募资金额
9. 配售佣金率：配售代理的佣金比例
10. 协议日收市价：配股协议签署当日的收盘价
11. 前5日均价：协议日前5个交易日的平均收盘价
12. 相对5日均价折让：配股价相对前5日均价的折让比例

专业要求：
1. 股份数量使用千分位分隔符：如"500,000,000股"
2. 金额以港元为单位，保留2位小数：如"1,250,000,000.00港元"
3. 比例保留1位小数：如"19.8%"
4. 佣金率通常为0.5%-2.0%：如"1.5%"
5. 计算关系验证：
   · 配售后股本 = 配售前股本 + 配售股份数
   · 占现有股本比例 = 配售股份数 / 配售前股本
   · 占扩大后股本比例 = 配售股份数 / 配售后股本
   · 募资总额 = 配售股份数 × 配股价
   · 相对5日均价折让 = (配股价 - 前5日均价) / 前5日均价

数值处理：
- 中文数词转换：五亿→500,000,000，十亿→1,000,000,000
- 英文缩写：million→百万，billion→十亿
- 货币单位标准化：HK$、港幣→港元
- 股份单位：股、股份→股

提取重点：
- 在配股公告的核心条款部分查找股份结构信息
- 关注"配股详情"、"股份结构变化"等章节
- 注意配股比例的计算和披露
- 验证募资总额与股份数量的逻辑一致性
- 关注折让比例的计算基准（通常为前5日均价）

输出格式：严格按照字段名称输出，一行一个字段。
"""

    def _load_recall_query(self) -> str:
        """加载配股结构召回查询关键词"""
        return "配售股份数，配售前已发行股本，配售后已发行股本，占现有股本比例，占扩大后股本比例，每股面值，募资总额，募资净额，配售佣金率，协议日收市价，前5日均价，相对5日均价折让，股份结构，配股比例，募资金额"

    def _validate_specific_field(self, field_name: str, field_value: str, context: dict = None) -> str:
        """配股结构字段的特定验证，支持context回填和计算"""
        if field_value == "文档未提及":
            # 尝试从context中回填或计算
            if context:
                calculated_value = self._calculate_from_context(field_name, context)
                if calculated_value and calculated_value != "文档未提及":
                    return calculated_value
            return field_value

        # 股份数量验证和格式化
        if "股份数" in field_name or "股本" in field_name:
            formatted_shares = self._format_share_amount(field_value)
            if formatted_shares:
                return formatted_shares

        # 金额字段验证和格式化
        elif "总额" in field_name or "净额" in field_name:
            formatted_amount = self._format_currency_amount(field_value)
            if formatted_amount:
                return formatted_amount

        # 比例字段验证
        elif "比例" in field_name or "折让" in field_name or "佣金率" in field_name:
            formatted_percentage = self._format_percentage(field_value)
            if formatted_percentage:
                return formatted_percentage

        return field_value

    def _calculate_from_context(self, field_name: str, context: dict) -> str:
        """从context中计算配股结构字段"""
        try:
            basic_info = context.get("basic_info", {})
            if not basic_info:
                return "文档未提及"

            # 计算配售股份数 = 募资总额 / 配股价
            if field_name == "配售股份数":
                gross_proceeds = basic_info.get("募资总额")
                placement_price = basic_info.get("配股价（港币）")

                if gross_proceeds and placement_price and gross_proceeds != "文档未提及" and placement_price != "文档未提及":
                    try:
                        # 提取数字
                        proceeds_num = self._extract_number(gross_proceeds)
                        price_num = self._extract_number(placement_price)

                        if proceeds_num and price_num and price_num > 0:
                            shares = proceeds_num / price_num
                            return f"{shares:,.0f}股（计算得出）"
                    except:
                        pass

            # 计算募资总额 = 配售股份数 × 配股价
            elif field_name == "募资总额":
                placement_shares = basic_info.get("配售股份数")
                placement_price = basic_info.get("配股价（港币）")

                if placement_shares and placement_price and placement_shares != "文档未提及" and placement_price != "文档未提及":
                    try:
                        shares_num = self._extract_number(placement_shares)
                        price_num = self._extract_number(placement_price)

                        if shares_num and price_num:
                            proceeds = shares_num * price_num
                            return f"{proceeds:,.2f}港元（计算得出）"
                    except:
                        pass

            # 计算占现有股本比例
            elif field_name == "占现有股本比例":
                placement_shares = basic_info.get("配售股份数")
                shares_before = basic_info.get("配售前已发行股本")

                if placement_shares and shares_before and placement_shares != "文档未提及" and shares_before != "文档未提及":
                    try:
                        shares_num = self._extract_number(placement_shares)
                        before_num = self._extract_number(shares_before)

                        if shares_num and before_num and before_num > 0:
                            ratio = (shares_num / before_num) * 100
                            return f"{ratio:.1f}%（计算得出）"
                    except:
                        pass

            # 计算配售后已发行股本 = 配售前股本 + 配售股份数
            elif field_name == "配售后已发行股本":
                placement_shares = basic_info.get("配售股份数")
                shares_before = basic_info.get("配售前已发行股本")

                if placement_shares and shares_before and placement_shares != "文档未提及" and shares_before != "文档未提及":
                    try:
                        shares_num = self._extract_number(placement_shares)
                        before_num = self._extract_number(shares_before)

                        if shares_num and before_num:
                            after_num = before_num + shares_num
                            return f"{after_num:,.0f}股（计算得出）"
                    except:
                        pass

            # 计算相对5日均价折让 = (配股价 - 5日均价) / 5日均价
            elif field_name == "相对5日均价折让":
                placement_price = basic_info.get("配股价（港币）")
                avg5d_price = basic_info.get("前5日均价")

                if placement_price and avg5d_price and placement_price != "文档未提及" and avg5d_price != "文档未提及":
                    try:
                        price_num = self._extract_number(placement_price)
                        avg_num = self._extract_number(avg5d_price)

                        if price_num and avg_num and avg_num > 0:
                            discount = ((price_num - avg_num) / avg_num) * 100
                            return f"{discount:.1f}%（计算得出）"
                    except:
                        pass

            return "文档未提及"

        except Exception as e:
            logger.error(f"配股结构字段计算失败: {field_name}, 错误: {e}")
            return "文档未提及"

    def _extract_number(self, value: str) -> float:
        """从字符串中提取数字"""
        if not value:
            return None

        # 移除单位和分隔符
        clean_value = re.sub(r'[港元,，股%％\s]', '', str(value))

        # 处理中文数词
        clean_value = clean_value.replace('亿', '00000000').replace('万', '0000')
        clean_value = clean_value.replace('十亿', '1000000000').replace('五亿', '500000000')
        clean_value = clean_value.replace('一亿', '100000000').replace('二亿', '200000000')
        clean_value = clean_value.replace('三亿', '300000000').replace('四亿', '400000000')
        clean_value = clean_value.replace('六亿', '600000000').replace('七亿', '700000000')
        clean_value = clean_value.replace('八亿', '800000000').replace('九亿', '900000000')

        try:
            return float(clean_value)
        except:
            return None

    def _format_share_amount(self, value: str) -> str:
        """格式化股份数量"""
        try:
            num = self._extract_number(value)
            if num:
                if num >= 100000000:  # 亿为单位
                    formatted = f"{num/100000000:.1f}亿股"
                elif num >= 10000:  # 万为单位
                    formatted = f"{num/10000:.1f}万股"
                else:  # 个位数
                    formatted = f"{num:,.0f}股"
                return formatted
        except:
            pass
        return value

    def _format_currency_amount(self, value: str) -> str:
        """格式化货币金额"""
        try:
            num = self._extract_number(value)
            if num:
                if num >= 100000000:  # 亿为单位
                    formatted = f"{num/100000000:.2f}亿港元"
                elif num >= 10000:  # 万为单位
                    formatted = f"{num/10000:.2f}万港元"
                else:  # 个位数
                    formatted = f"{num:,.2f}港元"
                return formatted
        except:
            pass

        # 确保有港元单位
        if "港元" not in value and "HK$" not in value:
            return f"{value}港元"
        return value

    def _format_percentage(self, value: str) -> str:
        """格式化百分比"""
        try:
            num = self._extract_number(value)
            if num is not None:
                return f"{num:.1f}%"
        except:
            pass

        # 确保有百分号
        if "%" not in value and "％" not in value:
            return f"{value}%"
        return value
