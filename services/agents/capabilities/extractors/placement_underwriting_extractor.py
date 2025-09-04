"""
配股承销信息字段提取器

配股承销信息提取器，专门补充配股的承销方式和风险提示信息。
这是对基础信息中承销字段的补充和验证。

目标字段（3个）：
- authorization_method (授权方式) - 补充验证
- placement_method (配售方式) - 补充验证
- risk_warnings (风险提示)

作者: HKEX分析团队
版本: 1.0.0
"""

import logging
from typing import Dict, Any

from ..field_category_extractor import BaseFieldExtractor

logger = logging.getLogger(__name__)


class PlacementUnderwritingExtractor(BaseFieldExtractor):
    """
    配股承销信息字段提取器

    专门补充配股的承销方式和风险提示信息。
    对基础信息中的承销字段进行补充和验证。
    """

    def __init__(self):
        target_fields = [
            "授权方式", "配售方式", "风险提示"
        ]

        super().__init__("配股承销信息", target_fields)
        logger.info("配股承销信息字段提取器初始化完成")

    def _load_system_prompt(self) -> str:
        """加载配股承销信息专家系统提示词"""
        return """
你是专业的港股配股承销信息分析专家，专门补充配股的承销方式和风险提示信息。

专业领域：
1. 授权方式：配股的授权类型（一般授权/特别授权）
2. 配售方式：配股的配售机制（尽力基准/包销）
3. 风险提示：配股相关的投资风险和注意事项

专业要求：
1. 授权方式识别：
   - 一般授权：常规业务，无需特别股东大会批准
   - 特别授权：涉及重大事项，需要特别股东大会批准
   - 注意授权的范围和期限

2. 配售方式识别：
   - 尽力基准：券商尽力配售，不承担包销责任
   - 包销：券商承诺包销剩余股份
   - 混合方式：结合两种方式的混合安排

3. 风险提示提取：
   - 股权稀释风险
   - 股价波动风险
   - 流动性风险
   - 配股失败风险
   - 资金使用风险

4. 补充验证：
   - 与基础信息中的授权和配售字段进行对比验证
   - 识别信息不一致的情况
   - 提供更详细的补充信息

提取重点：
- 在配股公告的授权条款、配售安排、风险因素等章节查找
- 关注"一般授权"、"特别授权"、"尽力基准"、"包销"等表述
- 注意风险提示的完整性和准确性
- 识别是否有特殊的承销安排

输出格式：提供详细准确的承销信息和风险提示。
"""

    def _load_recall_query(self) -> str:
        """加载配股承销信息召回查询关键词"""
        return "授权方式，配售方式，风险提示，一般授权，特别授权，尽力基准，包销，风险因素，投资风险，股权稀释，股价波动"

    def _validate_specific_field(self, field_name: str, field_value: str, context: dict = None) -> str:
        """配股承销信息字段的特定验证"""
        if field_value == "文档未提及":
            return field_value

        # 授权方式验证
        if field_name == "授权方式":
            formatted_auth = self._format_authorization_method(field_value)
            if formatted_auth:
                return formatted_auth

        # 配售方式验证
        elif field_name == "配售方式":
            formatted_method = self._format_placement_method(field_value)
            if formatted_method:
                return formatted_method

        # 风险提示验证
        elif field_name == "风险提示":
            formatted_risks = self._format_risk_warnings(field_value)
            if formatted_risks:
                return formatted_risks

        return field_value

    def _format_authorization_method(self, value: str) -> str:
        """格式化授权方式"""
        if not value:
            return value

        value_lower = value.lower()

        # 标准化授权方式表述
        if any(word in value_lower for word in ['一般', '普通', '常规', 'normal']):
            return "一般授权"
        elif any(word in value_lower for word in ['特别', '特殊', 'specific', 'extraordinary']):
            return "特别授权"
        elif any(word in value_lower for word in ['股东大会', '股东特别大会']):
            return "特别股东大会授权"
        elif any(word in value_lower for word in ['董事会', '董事局']):
            return "董事会授权"

        return value

    def _format_placement_method(self, value: str) -> str:
        """格式化配售方式"""
        if not value:
            return value

        value_lower = value.lower()

        # 标准化配售方式表述
        if any(word in value_lower for word in ['尽力', '尽力而为', 'best efforts']):
            return "尽力基准"
        elif any(word in value_lower for word in ['包销', 'underwriting', 'underwritten']):
            return "包销"
        elif any(word in value_lower for word in ['公开招股', '公开发售']):
            return "公开招股"
        elif any(word in value_lower for word in ['配售', 'placing', 'placement']):
            return "配售"
        elif any(word in value_lower for word in ['混合', '综合', 'combination']):
            return "混合方式"

        return value

    def _format_risk_warnings(self, value: str) -> str:
        """格式化风险提示"""
        if not value:
            return value

        # 清理和整理风险提示文本
        cleaned = ' '.join(value.split())

        # 如果包含多个风险，按要点整理
        if len(cleaned) > 200:
            # 尝试提取主要风险点
            risk_points = []
            lines = cleaned.split('。')

            for line in lines:
                line = line.strip()
                if line and any(keyword in line for keyword in ['风险', '可能', '影响', '注意', '谨慎']):
                    risk_points.append(line)

            if risk_points:
                cleaned = '；'.join(risk_points[:5])  # 最多保留5个主要风险点
                if len(cleaned) > 200:
                    cleaned = cleaned[:200] + "..."

        return cleaned
