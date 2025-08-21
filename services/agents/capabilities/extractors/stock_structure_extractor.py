# -*- coding: utf-8 -*-
"""
股本结构字段提取器（修正版：默认“是否涉及改手数”= 否）

改动要点：
1) “是否涉及改手数”口径调整为：
   - 默认：否
   - 命中“更改每手/每手将由X变为Y/改为/变更为”等 → 是
   - 命中“维持不变/不涉及/无需更改”等 → 否
   （不再输出“文档未提及”，避免歧义）
2) 其余逻辑沿用增强版：统一口径校验与推算、比例解析、数值清洗、防拼接超长数字等。
"""

import logging
import re
from typing import Optional

from ..field_category_extractor import BaseFieldExtractor

logger = logging.getLogger(__name__)


class StockStructureExtractor(BaseFieldExtractor):
    """
    股本结构字段提取器（修正版）

    专门提取供股前后的股本数量、比例和结构变化信息。
    支持「资本重组（合并/分拆/削减/经调整）→ 更改每手 → 供股」的复合公告。
    """

    def __init__(self):
        target_fields = [
            "供股前已发行股本（股）",
            "供股后已发行股本（股）",
            "供股股份数量（股）",
            "供股比例",
            "改前每手股数",
            "改后每手股数",
            "是否涉及改手数",  # 修正版的默认口径：否
        ]
        super().__init__("股本结构", target_fields)
        logger.info("股本结构字段提取器（修正版）初始化完成")

    def _load_system_prompt(self) -> str:
        """加载股本结构专家系统提示词（与增强版一致，仅强调同一口径与输出规范）"""
        return r"""
你是专业的股本结构分析专家，专门从港交所公告/通函中提取供股导致的股本数量与结构变化信息，并做一致性校验与歧义消解。

【术语与口径（务必统一）】
- 供股前已发行股本（股）：供股实施前的“已发行股份总数”。如公告存在“资本重组（合并/分拆/面值调整/经调整股份）”，请在同一口径下识别（优先使用“经调整股份”口径）。
- 供股后已发行股本（股）：仅因本次供股完成后的“已发行股份总数”（同一口径）。切勿把“合股/分拆后”的股本误当“供股后股本”。
- 供股股份数量（股）：本次供股实际/计划发行的新股数量（不含其他发行）。优先“实际完成值”，若仅有最大/假设值，需标注“（假设情形）”。
- 供股比例：标准化为“X供Y”或“每X股供Y股”；可来自“每持有X（阿拉伯+括号数字）股经调整股份获发Y（阿拉伯+括号数字）股供股股份”等表述。
- 改前/改后每手股数：仅指“买卖单位（Board lot）”，若明确“维持不变/不涉及”，则标注“不涉及”；并输出“是否涉及改手数”。

【一致性与推算（必须校验）】
- 校验式：供股后股本 ≈ 供股前股本 + 供股股份数量（同一口径）。
- 若三者中缺一项，且上下文无矛盾时，可推算并在值后标注“（推算）”。
- 合理范围：股本 1万～1万亿股；每手 50～2,000,000。超出范围请保留原文并标注“（待核）”。

【输出要求（严格遵守，一行一个字段，中文冒号“：”分隔）】
- 供股前已发行股本（股）：<千分位+“股” 或 “文档未提及”>
- 供股后已发行股本（股）：<同上>
- 供股股份数量（股）：<同上>
- 供股比例：<“每X股供Y股”或“X供Y”或“文档未提及”>
- 改前每手股数：<“不涉及”/“文档未提及”/数值+“股”>
- 改后每手股数：<“不涉及”/“文档未提及”/数值+“股”>
- 是否涉及改手数：<是/否>   # 修正版要求：默认“否”，仅有证据时为“是”

请按上述规范提取并输出结果。
"""

    def _load_recall_query(self) -> str:
        """加载股本结构召回关键词"""
        return (
            "供股 股本 已發行 已发行 經調整 经调整 合併 合并 分拆 面值 調整 變動 结构 "
            "每手 買賣 單位 交易 單位 board lot 更改 供股股份 比例 暫定配額 完成後 擴大後 發行後"
        )

    # ------------------------------
    # 抽取后标准化与校验
    # ------------------------------
    def _validate_specific_field(self, field_name: str, field_value: str) -> str:
        """字段级标准化与格式统一"""
        if field_value is None:
            return "文档未提及"

        norm = str(field_value).strip()

        # 通用“未提及/不涉及”快速判断
        if norm in {"文档未提及", "未提及"}:
            if field_name == "是否涉及改手数":
                # 修正版口径：默认“否”
                return "否"
            return "文档未提及"

        # 股本数量字段
        if field_name in {"供股前已发行股本（股）", "供股后已发行股本（股）", "供股股份数量（股）"}:
            formatted = self._format_stock_number(norm)
            return formatted if formatted else "文档未提及"

        # 供股比例
        if field_name == "供股比例":
            return self._format_rights_ratio(norm)

        # 每手股数
        if field_name in {"改前每手股数", "改后每手股数"}:
            if any(k in norm for k in ["不涉及", "維持不變", "维持不变", "不變", "不变", "無需更改", "无需更改"]):
                return "不涉及"
            n = self._first_int(norm)
            if n is not None and n > 0:
                return f"{n:,}股"
            return "文档未提及"

        # 是否涉及改手数 —— 修正版逻辑（默认否，只有证据才是）
        if field_name == "是否涉及改手数":
            # 明确否定语义 → 否
            if any(t in norm for t in ["不涉及", "維持不變", "维持不变", "不變", "不变", "無需更改", "无需更改"]):
                return "否"
            # 明确改手证据 → 是
            if any(t in norm for t in ["更改每手", "每手將由", "每手将由", "改為", "改为", "變更為", "变更为"]) \
               or re.search(r"每手\s*\d+.*?\d+", norm):
                return "是"
            # 没有提及 → 默认否
            return "否"

        return norm

    # ------------------------------
    # 抽取完成后的一致性校验与推算
    # ------------------------------
    def postprocess(self, extracted: dict) -> dict:
        """
        统一口径下进行“前/后/数量”的一致性校验与必要推算；
        并基于改前/改后每手数再次回填“是否涉及改手数”（以“是”为优先）。
        """
        ef = dict(extracted or {})

        # 标准化主要字段
        for k in [
            "供股前已发行股本（股）",
            "供股后已发行股本（股）",
            "供股股份数量（股）",
            "供股比例",
            "改前每手股数",
            "改后每手股数",
            "是否涉及改手数",
        ]:
            if k in ef:
                ef[k] = self._validate_specific_field(k, ef.get(k, ""))
            else:
                # 若“是否涉及改手数”未出现在抽取结果中，按修正版默认：否
                if k == "是否涉及改手数":
                    ef[k] = "否"

        # 一致性校验与推算
        pre = self._parse_int_from_formatted(ef.get("供股前已发行股本（股）"))
        post = self._parse_int_from_formatted(ef.get("供股后已发行股本（股）"))
        qty = self._parse_int_from_formatted(ef.get("供股股份数量（股）"))

        if pre and post and not qty and post >= pre:
            qty_calc = post - pre
            ef["供股股份数量（股）"] = f"{qty_calc:,}股（推算）"
        elif pre and qty and not post:
            post_calc = pre + qty
            ef["供股后已发行股本（股）"] = f"{post_calc:,}股（推算）"
        elif post and qty and not pre and post >= qty:
            pre_calc = post - qty
            ef["供股前已发行股本（股）"] = f"{pre_calc:,}股（推算）"

        # 再次基于改前/改后每手差异，提升为“是”
        pre_lot = self._parse_int_from_formatted(ef.get("改前每手股数"))
        post_lot = self._parse_int_from_formatted(ef.get("改后每手股数"))
        if pre_lot and post_lot and pre_lot != post_lot:
            ef["是否涉及改手数"] = "是"

        return ef

    # ------------------------------
    # 工具方法：解析与格式化
    # ------------------------------
    def _format_stock_number(self, value: str) -> Optional[str]:
        """
        格式化股本数量，返回“千分位+股”；数值异常则返回原文。
        支持：中文量词（万/百万/十亿/億）、英文量词（million/billion）。
        """
        n = self._to_number(value)
        if n is None:
            return None
        if not (1e4 <= n <= 1e12):  # 合理范围：1万～1万亿股
            logger.warning(f"[股本结构] 数值超常：{n:,.0f} ← {value}")
            return value
        return f"{int(round(n)):,}股"

    def _format_rights_ratio(self, text: str) -> str:
        """
        供股比例标准化优先输出“每X股供Y股”，兼容：
        - 每X股…供/获发Y股
        - 每持有X(数字)股…获发Y(数字)股…
        - X供Y
        - X:Y / X/Y
        """
        s = (text or "").strip()

        m = re.search(r"每\s*([0-9]+)\s*股.*?(?:供|獲發|获发)\s*([0-9]+)\s*股", s)
        if m:
            return f"每{int(m.group(1))}股供{int(m.group(2))}股"

        m = re.search(r"每持有\s*([0-9]+)\s*(?:\([0-9]+\))?\s*股.*?(?:獲發|获发)\s*([0-9]+)\s*(?:\([0-9]+\))?\s*股", s)
        if m:
            return f"每{int(m.group(1))}股供{int(m.group(2))}股"

        m = re.search(r"(\d+)\s*供\s*(\d+)", s)
        if m:
            return f"每{int(m.group(1))}股供{int(m.group(2))}股"

        m = re.search(r"(\d+)\s*[:/]\s*(\d+)", s)
        if m:
            return f"每{int(m.group(1))}股供{int(m.group(2))}股"

        nums = re.findall(r"([0-9]+)\s*股", s)
        if len(nums) >= 2:
            return f"每{int(nums[0])}股供{int(nums[1])}股"

        return "文档未提及"

    def _to_number(self, value: str) -> Optional[float]:
        """将文本解析为数值（支持千分位/中文量词/英文量词）"""
        if not value:
            return None
        s = str(value)
        s_norm = s.replace(",", "").replace("，", "").replace("股", "").strip().lower()

        mul = 1.0
        if any(w in s for w in ["十亿", "十億"]):
            mul = 1_000_000_000.0
        elif any(w in s for w in ["亿", "億"]):
            mul = 100_000_000.0
        elif any(w in s for w in ["百万", "百萬"]):
            mul = 1_000_000.0
        elif "万" in s or "萬" in s:
            mul = 10_000.0
        if "billion" in s_norm:
            mul = 1_000_000_000.0
        elif "million" in s_norm:
            mul = 1_000_000.0

        m = re.search(r"[-+]?\d+(?:\.\d+)?", s_norm)
        if not m:
            return None
        try:
            return float(m.group(0)) * mul
        except Exception:
            return None

    def _first_int(self, text: str) -> Optional[int]:
        """提取第一个正整数"""
        if not text:
            return None
        m = re.search(r"\d+", str(text))
        return int(m.group(0)) if m else None

    def _parse_int_from_formatted(self, text: Optional[str]) -> Optional[int]:
        """解析形如 '1,234股' 或 '1,234股（推算）' 或 '不涉及' 的整数部分"""
        if not text:
            return None
        t = str(text)
        if any(k in t for k in ["文档未提及", "不涉及"]):
            return None
        m = re.search(r"([0-9][0-9,]*)\s*股", t)
        if not m:
            return None
        try:
            return int(m.group(1).replace(",", ""))
        except Exception:
            return None

    # ------------------------------
    # 生命周期钩子：在上层标准流程后进行一致性处理
    # ------------------------------
    async def extract(self, stock_code: str, context: dict = None):
        """
        走基类抽取 → 字段标准化 → 一致性校验/推算 → 返回
        """
        result = await super().extract(stock_code, context)
        try:
            if result and getattr(result, "success", False):
                result.extracted_fields = self.postprocess(result.extracted_fields)
                result.fields_count = len(result.extracted_fields or {})
            return result
        except Exception as e:
            logger.error(f"[股本结构] 后处理异常: {e}")
            return result
