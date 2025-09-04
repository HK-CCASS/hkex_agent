"""
配股股东结构字段提取器

配股股东结构提取器，专门提取配股前后的股东结构变化信息。
这是配股分析中重要的治理信息，反映股权结构的稳定性和变化。

目标字段（2个）：
- major_holders_table_before (主要股东结构-前)
- major_holders_table_after (主要股东结构-后)

作者: HKEX分析团队
版本: 1.0.0
"""

import logging
from typing import Dict, Any

from ..field_category_extractor import BaseFieldExtractor

logger = logging.getLogger(__name__)


class PlacementShareholderStructureExtractor(BaseFieldExtractor):
    """
    配股股东结构字段提取器

    专门提取配股前后的股东结构变化信息。
    使用专业的股东结构分析LLM和向量搜索。
    """

    def __init__(self):
        target_fields = [
            "主要股东结构（前）", "主要股东结构（后）"
        ]

        super().__init__("配股股东结构", target_fields)
        logger.info("配股股东结构字段提取器初始化完成")

    def _load_system_prompt(self) -> str:
        """加载配股股东结构专家系统提示词"""
        return """
你是专业的港股配股股东结构分析专家，专门提取配股前后的股东结构信息和变化。

专业领域：
1. 主要股东结构（前）：配股实施前的股东持股结构
2. 主要股东结构（后）：配股完成后的股东持股结构

专业要求：
1. 提取股东结构信息包括：
   - 主要股东名称
   - 持股数量和比例
   - 股东性质（个人/机构/关联方）
   - 持股变化情况

2. 表格化呈现：
   - 使用markdown表格格式
   - 包含股东名称、持股数量、持股比例、股东性质等列
   - 按持股比例降序排列

3. 结构变化分析：
   - 对比配股前后的持股变化
   - 识别新老股东的变化
   - 注意股权稀释效应
   - 关注控制权变化

4. 关键股东识别：
   - 控股股东及关联方
   - 机构投资者
   - 战略投资者
   - 公众股东占比

提取重点：
- 在配股公告的股东结构、股权分布等章节查找
- 关注"主要股东"、"股权结构"等表述
- 注意配股对股权结构的稀释影响
- 识别是否有新的战略投资者参与

输出格式：使用结构化的表格格式呈现股东结构信息。
"""

    def _load_recall_query(self) -> str:
        """加载配股股东结构召回查询关键词"""
        return "主要股东，股东结构，股权分布，持股比例，股东名单，股权结构，股东持股，主要股东及董事，股权控制，主要股东权益"

    def _validate_specific_field(self, field_name: str, field_value: str, context: dict = None) -> str:
        """配股股东结构字段的特定验证"""
        if field_value == "文档未提及":
            return field_value

        # 股东结构文本验证
        if "股东结构" in field_name:
            # 检查是否包含股东相关关键词
            shareholder_keywords = ['股东', '持股', '股权', '比例', '%', '股']
            has_shareholder_content = any(keyword in field_value.lower() for keyword in shareholder_keywords)

            if not has_shareholder_content and len(field_value.strip()) < 50:
                # 如果内容太短且不包含股东关键词，可能不是有效的股东结构描述
                return "文档未提及"

            # 格式化股东结构文本
            formatted_text = self._format_shareholder_structure(field_value)
            return formatted_text

        return field_value

    def _format_shareholder_structure(self, text: str) -> str:
        """格式化股东结构文本"""
        if not text:
            return text

        # 尝试转换为表格格式（如果内容适合）
        if '|' in text or '\t' in text:
            # 如果已经是表格格式，保持原样
            return text

        # 如果是纯文本描述，尝试结构化
        lines = text.split('\n')
        formatted_lines = []

        for line in lines:
            line = line.strip()
            if line and len(line) > 10:  # 过滤太短的行
                # 检查是否包含持股信息
                if any(keyword in line for keyword in ['持股', '股权', '股东', '%']):
                    formatted_lines.append(line)

        if formatted_lines:
            return '\n'.join(formatted_lines)
        else:
            return text
