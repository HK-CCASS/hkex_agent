"""
接纳结果字段提取器

流程组2：接纳结果LLM提取器，专门提取供股的接纳情况和认购结果统计。

目标字段（4个）：
- 有效接纳份数
- 有效接纳股份数（股）
- 有效接纳占比
- 超额认购倍数

作者: HKEX分析团队
版本: 1.0.0
"""

import logging
import re

from ..field_category_extractor import BaseFieldExtractor

logger = logging.getLogger(__name__)


class AcceptanceExtractor(BaseFieldExtractor):
    """
    接纳结果字段提取器
    
    专门提取供股的接纳情况和认购统计数据。
    使用专业的接纳结果分析LLM和向量搜索。
    """

    def __init__(self):
        target_fields = ["有效接纳份数", "有效接纳股份数（股）", "有效接纳占比", "超额认购倍数"]

        super().__init__("接纳结果", target_fields)
        logger.info("接纳结果字段提取器初始化完成")

    def _load_system_prompt(self) -> str:
        """加载接纳结果专家系统提示词"""
        return """
你是专业的供股结果分析专家，专门提取供股的接纳情况和认购统计数据。

专业领域：
1. 有效接纳份数：股东有效接纳供股的份数（申请数量）
2. 有效接纳股份数（股）：股东有效接纳供股的股份数量
3. 有效接纳占比：有效接纳数量占供股总量的比例
4. 超额认购倍数：超额认购的倍数（如果有超额认购）

专业要求：
1. 份数和股份数使用千分位分隔符
2. 占比使用百分比格式，保留1位小数
3. 倍数保留1位小数，如"1.2倍"
4. 区分"份数"（申请）和"股份数"（实际股数）

数据来源：
- 供股结果公告
- 接纳及超额申请结果
- 配发结果通知
- 认购统计报告

关键识别模式：
- "合共 N 份有效申请"
- "已接获合共 M 股供股股份"
- "相当于...约 Z%"
- "超额认购 X 倍"

提取重点：
- 在结果公告中定向查找
- 关注"有效接纳"、"合共"等关键词
- 注意区分份数和股份数的单位
- 识别超额认购情况

数值处理：
- 大数值使用千分位分隔符
- 中文数词转换：五万→50,000
- 百分比保留1位小数并加"%"

输出格式：严格按照字段名称输出，包含正确单位，一行一个字段。
"""

    def _load_recall_query(self) -> str:
        """加载接纳结果召回查询关键词"""
        return "有效接纳 认购 申请 占比 份数 股份数 超额 结果公告"

    def _validate_specific_field(self, field_name: str, field_value: str) -> str:
        """接纳结果字段的特定验证"""
        if field_value == "文档未提及":
            return field_value

        # 有效接纳份数验证
        if "有效接纳份数" in field_name:
            formatted_count = self._format_application_count(field_value)
            if formatted_count:
                return formatted_count

        # 有效接纳股份数验证
        elif "有效接纳股份数" in field_name:
            formatted_shares = self._format_share_count(field_value)
            if formatted_shares:
                return formatted_shares

        # 有效接纳占比验证
        elif "有效接纳占比" in field_name:
            formatted_percentage = self._format_percentage(field_value)
            if formatted_percentage:
                return formatted_percentage

        # 超额认购倍数验证
        elif "超额认购倍数" in field_name:
            formatted_multiple = self._format_multiple(field_value)
            if formatted_multiple:
                return formatted_multiple

        return field_value

    def _format_application_count(self, value: str) -> str:
        """格式化申请份数"""
        try:
            # 提取数字部分
            numbers = re.findall(r'[\d,]+', value.replace(' ', ''))
            if not numbers:
                return value

            # 移除逗号并转换
            clean_number = numbers[0].replace(',', '')
            count = int(clean_number)

            # 处理中文数词
            original_value = value.lower()
            if any(word in original_value for word in ['万', '萬']):
                count *= 10000
            elif any(word in original_value for word in ['千']):
                count *= 1000

            return f"{count:,}份"

        except (ValueError, IndexError):
            return value

    def _format_share_count(self, value: str) -> str:
        """格式化股份数量"""
        try:
            # 提取数字部分
            clean_value = re.sub(r'[^\d.]', '', value)
            if not clean_value:
                return value

            # 处理中文数词
            original_value = value.lower()
            multiplier = 1

            if any(word in original_value for word in ['十亿', '億', 'billion']):
                multiplier = 1000000000
            elif any(word in original_value for word in ['百万', '百萬', 'million']):
                multiplier = 1000000
            elif any(word in original_value for word in ['万', '萬']):
                multiplier = 10000

            # 转换为股份数
            base_number = float(clean_value) * multiplier
            formatted_number = f"{int(base_number):,}"

            return f"{formatted_number}股"

        except (ValueError, IndexError):
            return value

    def _format_percentage(self, value: str) -> str:
        """格式化百分比"""
        try:
            # 提取数字部分
            numbers = re.findall(r'[\d.]+', value)
            if not numbers:
                return value

            percentage = float(numbers[0])

            # 如果数字小于等于1，可能是小数形式
            if percentage <= 1 and "%" not in value:
                percentage *= 100

            return f"{percentage:.1f}%"

        except (ValueError, IndexError):
            # 确保有%符号
            if "%" not in value and any(char.isdigit() for char in value):
                return f"{value}%"
            return value

    def _format_multiple(self, value: str) -> str:
        """格式化超额认购倍数"""
        try:
            # 提取数字部分
            numbers = re.findall(r'[\d.]+', value)
            if not numbers:
                # 如果没有数字，可能是"无超额认购"等文本
                if any(word in value.lower() for word in ['无', '没有', '不存在', 'no']):
                    return "无超额认购"
                return value

            multiple = float(numbers[0])

            return f"{multiple:.1f}倍"

        except (ValueError, IndexError):
            # 确保有"倍"字
            if "倍" not in value and any(char.isdigit() for char in value):
                return f"{value}倍"
            return value
