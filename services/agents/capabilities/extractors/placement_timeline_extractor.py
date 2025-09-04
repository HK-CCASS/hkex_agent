"""
配股时间节点字段提取器

配股时间节点提取器，专门提取配股的时间进程和关键节点信息。
这是配股分析中重要的时间信息，关系到投资决策的时序安排。

目标字段（6个）：
- placement_agreement_date (配售协议日期)
- completion_date_limit (完成最迟日期)
- listing_approval_required (是否需上市批准)
- termination_clauses_text (终止条款原文)
- placees_number (承配人数)
- placees_nature (承配人性质)

作者: HKEX分析团队
版本: 1.0.0
"""

import logging
from typing import Dict, Any

from ..field_category_extractor import BaseFieldExtractor

logger = logging.getLogger(__name__)


class PlacementTimelineExtractor(BaseFieldExtractor):
    """
    配股时间节点字段提取器

    专门提取配股的时间进程和关键节点信息。
    使用专业的时间节点分析LLM和向量搜索。
    """

    def __init__(self):
        target_fields = [
            "配售协议日期", "完成最迟日期", "是否需上市批准",
            "终止条款原文", "承配人数", "承配人性质"
        ]

        super().__init__("配股时间节点", target_fields)
        logger.info("配股时间节点字段提取器初始化完成")

    def _load_system_prompt(self) -> str:
        """加载配股时间节点专家系统提示词"""
        return """
你是专业的港股配股时间节点分析专家，专门提取配股的时间进程和关键节点信息。

专业领域：
1. 配售协议日期：配股协议签署的具体日期
2. 完成最迟日期：配股必须完成的最后期限
3. 是否需上市批准：配股是否需要获得上市委员会批准
4. 终止条款原文：配股协议的终止条件和条款
5. 承配人数：参与配股的承配人数量
6. 承配人性质：承配人的类型（独立第三方/专业投资者等）

专业要求：
1. 日期格式统一为YYYY-MM-DD
2. 时间节点状态判断：
   - 已过去的节点：标注具体日期
   - 未来的节点：标注"尚未到达"或具体计划日期
   - 进行中的节点：标注"进行中"

3. 批准条件识别：
   - 普通配股通常无需特别批准
   - 大比例配股可能需要股东大会批准
   - 涉及控制权变化的需要特别关注

4. 终止条款要点：
   - 提取关键终止条件
   - 保留原文的法律措辞
   - 注意条件触发的时间窗口

5. 承配人信息：
   - 人数通常有最低要求（如"不少于6名"）
   - 性质区分独立性和关联性
   - 注意是否有特殊条件限制

提取重点：
- 在配股公告的时间安排、重要日期等章节查找
- 关注"协议日期"、"完成日期"、"批准条件"等表述
- 注意终止条款的法律细节
- 识别承配人的资格条件

输出格式：日期使用标准格式，其他信息保持准确描述。
"""

    def _load_recall_query(self) -> str:
        """加载配股时间节点召回查询关键词"""
        return "配售协议日期，完成最迟日期，上市批准，终止条款，承配人数，承配人性质，时间安排，重要日期，截止日期，完成期限"

    def _validate_specific_field(self, field_name: str, field_value: str, context: dict = None) -> str:
        """配股时间节点字段的特定验证"""
        if field_value == "文档未提及":
            return field_value

        # 日期字段验证
        if "日期" in field_name:
            formatted_date = self._format_date_field(field_value)
            if formatted_date:
                return formatted_date

        # 批准条件验证
        elif field_name == "是否需上市批准":
            formatted_approval = self._format_approval_field(field_value)
            if formatted_approval:
                return formatted_approval

        # 条款文本验证
        elif field_name == "终止条款原文":
            formatted_clauses = self._format_clauses_field(field_value)
            if formatted_clauses:
                return formatted_clauses

        # 人数验证
        elif field_name == "承配人数":
            formatted_number = self._format_number_field(field_value)
            if formatted_number:
                return formatted_number

        # 性质验证
        elif field_name == "承配人性质":
            formatted_nature = self._format_nature_field(field_value)
            if formatted_nature:
                return formatted_nature

        return field_value

    def _format_date_field(self, value: str) -> str:
        """格式化日期字段"""
        if not value:
            return value

        # 如果已经是标准格式，保持不变
        if len(value) == 10 and value.count('-') == 2:
            return value

        # 尝试转换为标准格式
        import re
        from datetime import datetime

        # YYYY-MM-DD格式
        if re.match(r'\d{4}-\d{1,2}-\d{1,2}', value):
            return value

        # DD/MM/YYYY格式
        match = re.search(r'(\d{1,2})/(\d{1,2})/(\d{4})', value)
        if match:
            day, month, year = match.groups()
            try:
                return f"{year}-{month.zfill(2)}-{day.zfill(2)}"
            except:
                pass

        # 中文日期格式
        chinese_match = re.search(r'(\d{4})年(\d{1,2})月(\d{1,2})日', value)
        if chinese_match:
            year, month, day = chinese_match.groups()
            try:
                return f"{year}-{month.zfill(2)}-{day.zfill(2)}"
            except:
                pass

        return value

    def _format_approval_field(self, value: str) -> str:
        """格式化批准条件字段"""
        if not value:
            return value

        value_lower = value.lower()

        # 标准化表述
        if any(word in value_lower for word in ['需要', '要求', '必需', '必须']):
            return "是"
        elif any(word in value_lower for word in ['不需要', '无需', '不要求', '不必须']):
            return "否"
        elif any(word in value_lower for word in ['普通', '常规', '一般']):
            return "否（普通配股无需特别批准）"
        elif any(word in value_lower for word in ['特别', '特殊', '重大']):
            return "是（涉及重大事项需要批准）"

        return value

    def _format_clauses_field(self, value: str) -> str:
        """格式化终止条款字段"""
        if not value:
            return value

        # 清理和格式化条款文本
        cleaned = ' '.join(value.split())
        if len(cleaned) > 200:  # 如果太长，进行截断
            cleaned = cleaned[:200] + "..."

        return cleaned

    def _format_number_field(self, value: str) -> str:
        """格式化人数字段"""
        if not value:
            return value

        import re

        # 提取数字
        numbers = re.findall(r'\d+', value)
        if numbers:
            num = numbers[0]
            if "不少于" in value or "不低于" in value:
                return f"不少于{num}名"
            elif "不少" in value:
                return f"不少于{num}名"
            else:
                return f"{num}名"

        return value

    def _format_nature_field(self, value: str) -> str:
        """格式化承配人性质字段"""
        if not value:
            return value

        value_lower = value.lower()

        # 标准化性质表述
        if any(word in value_lower for word in ['独立', '第三方', '无关']):
            return "独立第三方"
        elif any(word in value_lower for word in ['专业', '投资者', '机构']):
            return "专业投资者"
        elif any(word in value_lower for word in ['关联', '控制', '内部']):
            return "关联方"
        elif any(word in value_lower for word in ['公众', '散户', '个人']):
            return "公众投资者"

        return value
