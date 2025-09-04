"""
配股财务数据字段提取器

配股财务数据提取器，专门处理配股相关的财务计算和验证。
主要为计算字段，依赖于配股结构提取器提供的基础数据。

目标字段（4个）：
- net_price_per_share (每股净配售价) = net_proceeds / placement_shares
- discount_vs_avg5d (相对5日均价折让) = placement_price/avg5d - 1
- public_float_before (公共持股比例-前)
- public_float_after (公共持股比例-后)

作者: HKEX分析团队
版本: 1.0.0
"""

import logging
import re
from typing import Dict, Any

from ..field_category_extractor import BaseFieldExtractor

logger = logging.getLogger(__name__)


class PlacementFinancialDataExtractor(BaseFieldExtractor):
    """
    配股财务数据字段提取器

    专门处理配股相关的财务计算和验证。
    主要为计算字段，依赖配股结构提取器的基础数据。
    """

    def __init__(self):
        target_fields = [
            "每股净配售价", "相对5日均价折让", "公共持股比例（前）", "公共持股比例（后）"
        ]

        super().__init__("配股财务数据", target_fields)
        logger.info("配股财务数据字段提取器初始化完成")

    def _load_system_prompt(self) -> str:
        """加载配股财务数据专家系统提示词"""
        return """
你是专业的港股配股财务数据分析专家，专门计算和验证配股相关的财务指标。

专业领域：
1. 每股净配售价：扣除发行费用后的每股实际配售价
2. 相对5日均价折让：配股价相对前5日均价的折让比例
3. 公共持股比例（前）：配股前公众持股占总股本的比例
4. 公共持股比例（后）：配股后公众持股占总股本的比例

专业要求：
1. 每股净配售价 = 募资净额 ÷ 配售股份数
2. 相对5日均价折让 = (配股价 ÷ 前5日均价) - 1
3. 公共持股比例计算需要考虑：
   - 总股本 = 已发行股本 + 未发行股本
   - 公众持股 = 总股本 - 主要股东持股 - 关联方持股
   - 比例 = 公众持股 ÷ 总股本

计算精度：
- 每股净配售价保留4位小数
- 折让比例保留2位小数
- 持股比例保留1位小数

数据来源优先级：
1. 公告直接披露的数据
2. 可从其他字段计算得出的数据
3. 基于行业惯例的合理推断

输出格式：严格按照字段名称输出，一行一个字段。
"""

    def _load_recall_query(self) -> str:
        """加载配股财务数据召回查询关键词"""
        return "每股净配售价，相对5日均价折让，公共持股比例，公众持股，折让比例，财务指标，计算数据"

    def _validate_specific_field(self, field_name: str, field_value: str, context: dict = None) -> str:
        """配股财务数据字段的特定验证，支持计算"""
        if field_value == "文档未提及":
            # 尝试从context中计算
            if context:
                calculated_value = self._calculate_financial_field(field_name, context)
                if calculated_value and calculated_value != "文档未提及":
                    return calculated_value
            return field_value

        # 价格字段验证
        if field_name == "每股净配售价":
            formatted_price = self._format_price(field_value)
            if formatted_price:
                return formatted_price

        # 比例字段验证
        elif "折让" in field_name or "比例" in field_name:
            formatted_percentage = self._format_percentage(field_value)
            if formatted_percentage:
                return formatted_percentage

        return field_value

    def _calculate_financial_field(self, field_name: str, context: dict) -> str:
        """计算配股财务数据字段"""
        try:
            # 从context中获取相关数据
            basic_info = context.get("basic_info", {})
            placement_structure = context.get("placement_structure", {})

            # 合并数据源
            all_data = {**basic_info, **placement_structure}

            # 计算每股净配售价 = 募资净额 / 配售股份数
            if field_name == "每股净配售价":
                net_proceeds = all_data.get("募资净额") or all_data.get("net_proceeds")
                placement_shares = all_data.get("配售股份数") or all_data.get("placement_shares")

                if net_proceeds and placement_shares and net_proceeds != "文档未提及" and placement_shares != "文档未提及":
                    try:
                        proceeds_num = self._extract_number(net_proceeds)
                        shares_num = self._extract_number(placement_shares)

                        if proceeds_num and shares_num and shares_num > 0:
                            price_per_share = proceeds_num / shares_num
                            return f"{price_per_share:.4f}港元（计算得出）"
                    except Exception as e:
                        logger.debug(f"计算每股净配售价失败: {e}")

            # 计算相对5日均价折让 = (配股价 / 前5日均价) - 1
            elif field_name == "相对5日均价折让":
                placement_price = all_data.get("配股价（港币）") or all_data.get("placement_price")
                avg5d_price = all_data.get("前5日均价") or all_data.get("avg5d_close_price")

                if placement_price and avg5d_price and placement_price != "文档未提及" and avg5d_price != "文档未提及":
                    try:
                        price_num = self._extract_number(placement_price)
                        avg_num = self._extract_number(avg5d_price)

                        if price_num and avg_num and avg_num > 0:
                            discount = ((price_num - avg_num) / avg_num) * 100
                            return f"{discount:.2f}%（计算得出）"
                    except Exception as e:
                        logger.debug(f"计算相对5日均价折让失败: {e}")

            # 计算公共持股比例（前）
            elif field_name == "公共持股比例（前）":
                # 这个通常需要从股东结构数据计算
                # 简化版：假设主要股东持股比例已知
                major_holder_ratio = all_data.get("主要股东持股比例")
                if major_holder_ratio and major_holder_ratio != "文档未提及":
                    try:
                        major_ratio = self._extract_number(major_holder_ratio)
                        if major_ratio is not None:
                            public_ratio = 100 - major_ratio
                            return f"{public_ratio:.1f}%（基于主要股东持股比例计算）"
                    except Exception as e:
                        logger.debug(f"计算公共持股比例（前）失败: {e}")

            # 计算公共持股比例（后）
            elif field_name == "公共持股比例（后）":
                # 配股后需要考虑稀释效应
                before_ratio = all_data.get("公共持股比例（前）")
                placement_ratio = all_data.get("占现有股本比例") or all_data.get("placement_shares_ratio_current")

                if before_ratio and placement_ratio and before_ratio != "文档未提及" and placement_ratio != "文档未提及":
                    try:
                        before_num = self._extract_number(before_ratio)
                        placement_num = self._extract_number(placement_ratio)

                        if before_num is not None and placement_num is not None:
                            # 配股后的稀释计算
                            after_ratio = before_num * (1 - placement_num / 100)
                            return f"{after_ratio:.1f}%（考虑配股稀释效应计算）"
                    except Exception as e:
                        logger.debug(f"计算公共持股比例（后）失败: {e}")

            return "文档未提及"

        except Exception as e:
            logger.error(f"配股财务数据字段计算失败: {field_name}, 错误: {e}")
            return "文档未提及"

    def _extract_number(self, value: str) -> float:
        """从字符串中提取数字"""
        if not value or value == "文档未提及":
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

    def _format_price(self, value: str) -> str:
        """格式化价格"""
        try:
            num = self._extract_number(value)
            if num is not None:
                return f"{num:.4f}港元"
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
                return f"{num:.2f}%"
        except:
            pass

        # 确保有百分号
        if "%" not in value and "％" not in value:
            return f"{value}%"
        return value
