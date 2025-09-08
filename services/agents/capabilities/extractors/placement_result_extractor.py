"""
配股结果字段提取器

配股结果提取器，专门提取配股完成后的结果信息和状态。
这是配股分析中时间敏感度最高的信息，需要特别注意披露状态。

目标字段（4个）：
- approvals_obtained (必要批文是否获批)
- underwriter (承销商)
- underwriting_type (承销类型)
- other_fees (其他费用)

作者: HKEX分析团队
版本: 1.0.0
"""

import logging
from typing import Dict, Any

from ..field_category_extractor import BaseFieldExtractor

logger = logging.getLogger(__name__)


class PlacementResultExtractor(BaseFieldExtractor):
    """
    配股结果字段提取器

    专门提取配股完成后的结果信息和状态。
    使用专业的结果分析LLM和向量搜索。
    """

    def __init__(self):
        target_fields = [
            "必要批文是否获批", "承销商", "承销类型", "其他费用"
        ]

        super().__init__("结果字段提取器", target_fields)
        logger.info("配股结果字段提取器初始化完成")

    def _load_system_prompt(self) -> str:
        """加载配股结果专家系统提示词"""
        return """
你是专业的港股配股结果分析专家，专门提取配股完成后的结果信息和状态。

专业领域：
1. 必要批文是否获批：配股所需批准文件的获得情况
2. 承销商：实际负责配股的承销机构
3. 承销类型：包销方式的类型（全额包销/部分包销等）
4. 其他费用：除佣金外的其他相关费用

专业要求：
1. 时间感知判断：
   - 如果配股尚未完成：标注"尚未披露（时点未到）"
   - 如果配股已完成但未披露结果：标注"未披露（截止分析时）"
   - 只有在确认配股完成后才提取具体结果

2. 批文状态识别：
   - 明确标注是否获得所有必要批准
   - 注意批准的时间节点
   - 识别是否有条件性批准

3. 承销信息提取：
   - 识别实际的承销机构
   - 区分主要承销商和副承销商
   - 注意承销方式的变更

4. 费用信息：
   - 包括所有相关费用的明细
   - 识别费用的支付方式和时间
   - 计算费用的总金额

提取重点：
- 在配股结果公告、完成公告等后续披露中查找
- 关注"批文获批"、"承销协议"、"费用结算"等表述
- 注意配股完成后的披露时序
- 识别是否有异常情况或特殊安排

输出格式：根据披露状态给出相应标注或具体信息。
"""

    def _load_recall_query(self) -> str:
        """加载配股结果召回查询关键词"""
        return "批文获批，承销商，承销类型，其他费用，配股结果，完成情况，批准状态，费用明细，承销协议，结算信息"

    def _validate_specific_field(self, field_name: str, field_value: str, context: dict = None) -> str:
        """配股结果字段的特定验证"""
        if field_value == "文档未提及":
            # 对于结果类字段，需要考虑时间感知
            if context and context.get("basic_info", {}).get("状态") == "已完成":
                # 如果配股已完成但未找到结果，可能是披露延迟
                return "未披露（截止分析时）"
            else:
                # 如果配股尚未完成，不应有结果
                return "尚未披露（时点未到）"

        # 批文状态验证
        if field_name == "必要批文是否获批":
            formatted_approval = self._format_approval_status(field_value)
            if formatted_approval:
                return formatted_approval

        # 承销商验证
        elif field_name == "承销商":
            formatted_underwriter = self._format_underwriter(field_value)
            if formatted_underwriter:
                return formatted_underwriter

        # 承销类型验证
        elif field_name == "承销类型":
            formatted_type = self._format_underwriting_type(field_value)
            if formatted_type:
                return formatted_type

        # 费用验证
        elif field_name == "其他费用":
            formatted_fees = self._format_fees(field_value)
            if formatted_fees:
                return formatted_fees

        return field_value

    def _format_approval_status(self, value: str) -> str:
        """格式化批文获批状态"""
        if not value:
            return value

        value_lower = value.lower()

        # 标准化批准状态表述
        if any(word in value_lower for word in ['已获批', '已批准', '已获得', '已通过']):
            return "是"
        elif any(word in value_lower for word in ['未获批', '未批准', '未获得', '未通过']):
            return "否"
        elif any(word in value_lower for word in ['有条件', '条件性', '附条件']):
            return "有条件批准"
        elif any(word in value_lower for word in ['待批', '审核中', '审批中']):
            return "审批中"
        elif any(word in value_lower for word in ['无需', '不需', '豁免']):
            return "无需批准"

        return value

    def _format_underwriter(self, value: str) -> str:
        """格式化承销商信息"""
        if not value:
            return value

        # 清理机构名称
        cleaned = value.strip()

        # 如果包含多个机构，取主要机构
        if '、' in cleaned or '及' in cleaned or '和' in cleaned:
            # 取第一个机构作为主要承销商
            parts = cleaned.replace('及', '、').replace('和', '、').split('、')
            if parts:
                cleaned = parts[0].strip() + "（等机构）"

        return cleaned

    def _format_underwriting_type(self, value: str) -> str:
        """格式化承销类型"""
        if not value:
            return value

        value_lower = value.lower()

        # 标准化承销类型表述
        if any(word in value_lower for word in ['全额', '全部', '100%', '完全']):
            return "全额包销"
        elif any(word in value_lower for word in ['部分', '一半', '比例']):
            return "部分包销"
        elif any(word in value_lower for word in ['尽力', '尽力而为', 'best efforts']):
            return "尽力包销"
        elif any(word in value_lower for word in [' standby', '后备', '担保']):
            return "后备包销"
        elif any(word in value_lower for word in ['无', '不包销', '不承担']):
            return "无包销"

        return value

    def _format_fees(self, value: str) -> str:
        """格式化其他费用信息"""
        if not value:
            return value

        import re

        # 尝试提取金额信息
        amount_match = re.search(r'([\d,]+\.?\d*)\s*(港元|元|HK\$?)', value)
        if amount_match:
            amount = amount_match.group(1)
            currency = amount_match.group(2)
            return f"{amount}{currency}"

        # 如果没有具体金额，至少保留费用描述
        cleaned = ' '.join(value.split())
        if len(cleaned) > 100:  # 如果太长，进行截断
            cleaned = cleaned[:100] + "..."

        return cleaned
