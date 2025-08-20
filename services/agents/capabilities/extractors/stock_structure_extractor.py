"""
股本结构字段提取器

财务组1：股本结构LLM提取器，专门提取供股相关的股本数量和结构变化信息。

目标字段（6个）：
- 供股前已发行股本（股）
- 供股后已发行股本（股）
- 供股股份数量（股）
- 供股比例
- 改前每手股数
- 改后每手股数

作者: HKEX分析团队
版本: 1.0.0
"""

import logging
import re

from ..field_category_extractor import BaseFieldExtractor

logger = logging.getLogger(__name__)


class StockStructureExtractor(BaseFieldExtractor):
    """
    股本结构字段提取器
    
    专门提取供股前后的股本数量、比例和结构变化信息。
    使用专业的股本结构分析LLM和向量搜索。
    """

    def __init__(self):
        target_fields = ["供股前已发行股本（股）", "供股后已发行股本（股）", "供股股份数量（股）", "供股比例", "改前每手股数",
            "改后每手股数"]

        super().__init__("股本结构", target_fields)
        logger.info("股本结构字段提取器初始化完成")

    def _load_system_prompt(self) -> str:
        """加载股本结构专家系统提示词"""
        return """
        你是专业的股本结构分析专家，专门从港交所公告/通函中提取供股导致的股本数量与结构变化信息，并进行一致性校验与歧义消解。
        
        【术语与口径（务必准确区分）】
        - 供股前已发行股本（股）：供股实施前的“已发行股份总数”（不包含本次供股新增）。
        - 供股后已发行股本（股）：仅因本次供股“扩大后的已发行股份总数”。若同时发生合股/拆股，须先按公告口径将供股口径统一至“经调整股份”后再计算。
        - 供股股份数量（股）：本次供股计划（或实际）发行的新股数量（不含承配人超额配售权等与供股无关的其他发行）。
        - 供股比例：标准化为“X供Y”或“每X股供Y股”；同义表述包括“每持有X股（现有/经调整/合并）股份可获配发Y股供股股份”等。
        - 改前/改后每手股数：仅指“买卖单位（Board lot）”的调整，若公告明确“不涉及改手数”，请标注为“不涉及”。
        
        【歧义消解（必须遵循）】
        - “经调整股份/合并股份/拆细股份/合股/拆股”→先识别调整基准，再在相同口径下提取“供股前后”与“比例”。切勿把“合股后股本”误当“供股后股本”。
        - “扩大后股本/总股本/已发行股份/发行后/完成后”需结合上下文判断是否仅因供股扩大，或包含其他企业行为（回购/配股/可转债转换等）。仅能归属于本次供股导致的变化方可计入。
        - 若公告给出“最大情形/假设无转换/无行权”与“实际结果”，优先输出“实际结果”；如仅有假设情形，请注明“（假设情形）”。
        
        【一致性与计算（必须校验）】
        - 校验式：供股后股本 ≈ 供股前股本 + 供股股份数量（在同一口径下）。
        - 若提供的三个字段中有两个，可推算第三个；但仅在上下文无矛盾时进行，并在值后加“（推算）”。
        - 合理范围：股本数值通常在 1万～1万亿股之间；每手股数常见范围为 50～2,000,000（极端值需结合公告原文确认）。
        - 数字格式：必须以“股”为单位，使用千分位分隔，如“1,234,567,890股”。
        
        【提取重点与触发词】
        - 关注章节：已发行股份、股本、股本变动、供股、认购、经调整股份、合股/拆股/买卖单位/每手股数/Board lot、交易单位。
        - 改手数触发词：改手/每手/买卖单位/交易单位/board lot/每手由X股改为Y股/每手将由X股变更为Y股/每手维持不变/不涉及改手数。
        
        【输出要求（严格遵守，一行一个字段，中文冒号“：”分隔）】
        - 供股前已发行股本（股）：<数值千分位+“股”或“文档未提及”>
        - 供股后已发行股本（股）：<同上>
        - 供股股份数量（股）：<同上>
        - 供股比例：<“X供Y”或“每X股供Y股”或“文档未提及”>
        - 改前每手股数：<“不涉及”/“文档未提及”/数值+“股”>
        - 改后每手股数：<“不涉及”/“文档未提及”/数值+“股”>
        - 是否涉及改手数：<是/否/文档未提及>
        
        【格式规范与清洗】
        - 必须输出单位“股”；中文数字需转换为阿拉伯数字并加千分位；英文 million/billion 要换算为 10^6/10^9。
        - 严禁将两个不相邻数字串联为超长数字；对于异常长或异常小的数字，保留原文并在末尾加“（待核）”。
        - 如遇多版本（预期/实际）或多场景（有/无其他企业行为）的数值，优先“实际完成值”，并避免跨场景拼接。
        
        【失败/缺失策略】
        - 若文档确未披露，使用“文档未提及”；改手数未提及且没有否定性表述，则“是否涉及改手数：文档未提及”。
        
        请严格按上述规范提取并输出结果。

"""

    def _load_recall_query(self) -> str:
        """加载股本结构召回查询关键词（增强版）"""
        return "供股 股本 股份数量 已发行股份 每手股数 发行 总股本 股本结构 股份 发行股份 已发行 新股 供股股份 每手 买卖单位 交易单位"

    def _validate_specific_field(self, field_name: str, field_value: str) -> str:
        """股本结构字段的特定验证"""
        if field_value == "不涉及”/“文档未提及”":
            return field_value

        # 股本数量字段验证
        if "股本" in field_name or "股份数量" in field_name:
            # 提取数字并格式化
            formatted_value = self._format_stock_number(field_value)
            if formatted_value:
                return formatted_value

        # 每手股数验证
        elif "每手股数" in field_name:
            # 提取数字部分
            numbers = re.findall(r'\d+', field_value)
            if numbers:
                number = int(numbers[0])
                return f"{number:,}股"

        # 供股比例验证
        elif field_name == "供股比例":
            return self._format_rights_ratio(field_value)

        return field_value

    def _format_stock_number(self, value: str) -> str:
        """格式化股本数量"""
        try:
            # 移除非数字字符（除了小数点）
            clean_value = re.sub(r'[^\d.]', '', value)

            if not clean_value:
                return value

            # 合理性检查：如果清理后的数字字符串过长，可能是错误连接的数字
            if len(clean_value.replace('.', '')) > 12:  # 超过12位数字(万亿级)认为异常
                logger.warning(f"检测到异常大数字，可能是LLM错误连接: {value}")
                return value  # 返回原值，不进行格式化

            # 处理中文数词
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

            # 二次合理性检查：股本数量合理范围(1万-1万亿股)
            if base_number > 1e12 or base_number < 1e4:
                logger.warning(f"股本数量超出合理范围({base_number:,.0f})，可能是错误数据: {value}")
                return value  # 返回原值

            formatted_number = f"{int(base_number):,}"

            return f"{formatted_number}股"

        except (ValueError, IndexError):
            return value

    def _format_rights_ratio(self, value: str) -> str:
        """格式化供股比例"""
        try:
            # 查找"X供Y"模式
            ratio_match = re.search(r'(\d+)[供:](\d+)', value)
            if ratio_match:
                return f"{ratio_match.group(1)}供{ratio_match.group(2)}"

            # 查找"每X股供Y股"模式
            every_match = re.search(r'每(\d+)股.*?供(\d+)股', value)
            if every_match:
                x, y = every_match.groups()
                return f"每{x}股供{y}股"

            # 查找"X:Y"模式
            colon_match = re.search(r'(\d+):(\d+)', value)
            if colon_match:
                return f"{colon_match.group(1)}供{colon_match.group(2)}"

            # 查找分数模式如"1/2"
            fraction_match = re.search(r'(\d+)/(\d+)', value)
            if fraction_match:
                return f"{fraction_match.group(1)}供{fraction_match.group(2)}"

            return value

        except Exception:
            return value
