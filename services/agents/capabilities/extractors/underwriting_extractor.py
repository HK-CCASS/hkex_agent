# -*- coding: utf-8 -*-
"""
承销信息字段提取器（增强修正版 + 包销商名称）

在现有增强修正版基础上新增：
1) 目标字段新增「包销商名称」。
2) ClickHouse basic_info["包销商"/"underwriter"] 判定中，值为 "-" 也视为无包销商。
3) 非包销/尽力配售：四字段一律输出「不适用」；包销时优先使用 context 的包销商名称。

其余保持原版能力：
- 包销/非包销判定
- 三算一（fee = shares × price × rate）
- 数值鲁棒解析与标准化（股数/费率/金额）
"""

import logging
import re
from typing import Optional

from ..field_category_extractor import BaseFieldExtractor

logger = logging.getLogger(__name__)


class UnderwritingExtractor(BaseFieldExtractor):
    """
    承销信息字段提取器（增强修正版 + 包销商名称）
    """

    def __init__(self):
        target_fields = ["包销商名称",  # ✅ 新增字段
            "承销股份数（股）", "承销费率", "承销费金额（港元）", ]
        super().__init__("承销信息", target_fields)
        logger.info("承销信息字段提取器（增强修正版+包销商名称）初始化完成")

    # ---------------------------
    # 提示词与召回
    # ---------------------------
    def _load_system_prompt(self) -> str:
        return r"""
你是“承销/包销安排”抽取专家。请从公告/通函中识别是否为【包销】还是【非包销/尽力配售】；
仅在【包销】情形下填写以下字段；若为【非包销/尽力配售】则四项一律输出“ 不适用 ”。

【目标字段（4）】
- 包销商名称：承销（包销）机构名称（如为联合包销，尽量列首名或主承销）
- 承销股份数（股）：承销商承诺承销的股份数量（千分位+“股”）
- 承销费率：承销/包销佣金率（两位小数百分比，如“1.50%”）
- 承销费金额（港元）：承销商收取的承销费（千分位+“港元”）

【判定规则】
- 文本出现“非包销/不设包销/not underwritten/no underwriting/按尽力基准/placing/配售代理”
  → 归类为【非包销/尽力配售】，四字段全部“ 不适用 ”
- 文本出现“包销/承销/underwriting/underwriter/包销协议”且无前述非包销表述 → 归类为【包销】
- 优先以外部结构化信息（如 basic_info.包销商/underwriter）为准：为空/无/“-”/非包销 → 直接判【非包销】

【三算一（仅在包销时，且上下文不矛盾时）】
- 承销费 = 承销股份数 × 认购价 × 承销费率
- 若缺一，且另两项与“认购价/发行价/供股价”能解析→推算缺失项，并在值后加“（推算）”
- 认购价优先来自结构化 basic_info；文本可用时也可解析（如“认购价每股0.07港元”）

【数值与格式】
- 股份数：千分位+“股”；金额：千分位+“港元”；费率：两位小数百分比
- 中文量词（万/百万/亿/十亿）与英文（million/billion）要换算
- 无法可靠识别 → “文档未提及”（但若非包销 → “不适用”）

请按上述规范抽取并输出。
"""

    def _load_recall_query(self) -> str:
        return ("承銷 承销 包銷 包销 佣金 費率 费率 金額 金额 港元 underwriting underwriter "
                "承銷協議 包銷協議 包銷安排 承銷安排 承銷費 包銷費 commission placing 盡力基準 非包銷 不設包銷")

    # ---------------------------
    # 字段校验与标准化
    # ---------------------------
    def _validate_specific_field(self, field_name: str, field_value: str, context: dict = None) -> str:
        # 非包销/尽力配售 → 一律不适用
        if self._is_non_underwritten_by_context(context) or self._looks_like_non_underwritten(field_value):
            return "不适用"

        if not field_value or str(field_value).strip() in {"文档未提及", "未提及", "-"}:
            # 包销商名称若缺失，尝试用 context.basic_info 回填；否则“文档未提及”
            if field_name == "包销商名称":
                name = self._underwriter_name_from_context(context)
                return name if name else "文档未提及"
            return "文档未提及"

        v = str(field_value).strip()

        if field_name == "包销商名称":
            # 以 context 优先（若存在）
            name = self._underwriter_name_from_context(context)
            return name if name else v

        if field_name == "承销股份数（股）":
            fmt = self._format_shares(v)
            return fmt if fmt else "文档未提及"

        if field_name == "承销费率":
            fmt = self._format_rate(v)
            return fmt if fmt else "文档未提及"

        if field_name == "承销费金额（港元）":
            fmt = self._format_amount(v)
            return fmt if fmt else "文档未提及"

        return v

    # ---------------------------
    # 生命周期：抽取→标准化→后处理（推算/一致性）
    # ---------------------------
    async def extract(self, stock_code: str, context: dict = None):
        result = await super().extract(stock_code, context)
        try:
            if not result or not getattr(result, "success", False):
                return result

            # 若由上下文已判定“非包销”，四字段直接“不适用”
            if self._is_non_underwritten_by_context(context):
                result.extracted_fields = {"包销商名称": "不适用", "承销股份数（股）": "不适用", "承销费率": "不适用",
                    "承销费金额（港元）": "不适用", }
                result.fields_count = 4
                return result

            ef = dict(result.extracted_fields or {})

            # 单字段标准化
            for k in ["包销商名称", "承销股份数（股）", "承销费率", "承销费金额（港元）"]:
                ef[k] = self._validate_specific_field(k, ef.get(k, ""), context=context)

            # 若任一字段标为“不适用”，说明整体非包销，统一为不适用（避免混杂）
            if any(ef.get(k) == "不适用" for k in ef):
                ef = {k: "不适用" for k in ef}
            else:
                # —— 包销情形下做“三算一”推算 ——
                shares = self._parse_int_from_shares(ef.get("承销股份数（股）"))
                rate = self._parse_rate(ef.get("承销费率"))
                fee = self._parse_int_from_amount(ef.get("承销费金额（港元）"))
                price = self._best_offer_price(context)  # 认购价/发行价/供股价

                # 1) 推算金额
                if fee is None and shares is not None and rate is not None and price is not None:
                    est = int(round(shares * price * rate))
                    ef["承销费金额（港元）"] = f"{est:,}港元（推算）"

                # 2) 推算费率
                if rate is None and fee is not None and shares is not None and price is not None and shares * price > 0:
                    est = fee / (shares * price)
                    ef["承销费率"] = f"{est * 100:.2f}%（推算）"

                # 3) 推算承销股份数
                if shares is None and fee is not None and rate is not None and price is not None and rate * price > 0:
                    est = int(round(fee / (rate * price)))
                    ef["承销股份数（股）"] = f"{est:,}股（推算）"

                # 最终再次标准化（保证格式）
                for k in ["承销股份数（股）", "承销费率", "承销费金额（港元）"]:
                    ef[k] = self._validate_specific_field(k, ef.get(k, ""), context=context)

                # 包销商名称最终回填（若仍缺）
                if not ef.get("包销商名称") or ef["包销商名称"] == "文档未提及":
                    name = self._underwriter_name_from_context(context)
                    if name:
                        ef["包销商名称"] = name

            result.extracted_fields = ef
            result.fields_count = len(ef)
            return result

        except Exception as e:
            logger.error(f"[承销信息] 后处理异常: {e}")
            return result

    # ---------------------------
    # 判定：是否非包销
    # ---------------------------
    def _is_non_underwritten_by_context(self, context: dict) -> bool:
        """ClickHouse/基础信息优先：空/无/不适用/非包销/'-' → 非包销"""
        try:
            if not context:
                return False
            basic = (context.get("basic_info") or {})
            uv = (basic.get("包销商") or basic.get("underwriter") or "").strip()
            if not uv:
                return True
            uv_low = uv.lower()
            invalid = {"无", "不適用", "不适用", "非包銷", "非包销", "不設包銷", "不设包销", "not underwritten",
                "no underwriting", "n/a", "na", "nil", "-",  # ✅ 包含“-”
            }
            return uv_low in invalid
        except Exception:
            return False

    def _looks_like_non_underwritten(self, text: str) -> bool:
        if not text:
            return False
        low = str(text).lower()
        keywords = ["非包銷", "非包销", "不設包銷", "不设包销", "not underwritten", "no underwriting", "盡力基準",
            "尽力基准", "placing", "配售代理"]
        return any(k in low for k in keywords)

    # ---------------------------
    # 包销商名称（context 优先）
    # ---------------------------
    def _underwriter_name_from_context(self, context: dict) -> Optional[str]:
        try:
            if not context:
                return None
            basic = context.get("basic_info") or {}
            uv = (basic.get("包销商") or basic.get("underwriter") or "").strip()
            if not uv:
                return None
            uv_low = uv.lower()
            invalid = {"无", "不適用", "不适用", "非包銷", "非包销", "不設包銷", "不设包销", "not underwritten",
                "no underwriting", "n/a", "na", "nil", "-",  # ✅ “-”视为无
            }
            return None if uv_low in invalid else uv
        except Exception:
            return None

    # ---------------------------
    # 解析/格式化：股数、费率、金额、认购价
    # ---------------------------
    _UNIT_MAP = {"万": 1e4, "萬": 1e4, "百万": 1e6, "百萬": 1e6, "千万": 1e7, "千萬": 1e7, "亿": 1e8, "億": 1e8,
        "十亿": 1e9, "十億": 1e9, "million": 1e6, "billion": 1e9, }

    def _format_shares(self, text: str) -> Optional[str]:
        n = self._to_number(text)
        if n is None or n <= 0:
            return None
        if not (1 <= n <= 1e12):  # 合理范围：1～1万亿
            return None
        return f"{int(round(n)):,}股"

    def _format_amount(self, text: str) -> Optional[str]:
        n = self._to_number(text)
        if n is None or n < 0:
            return None
        return f"{int(round(n)):,}港元"

    def _format_rate(self, text: str) -> Optional[str]:
        if not text:
            return None
        s = str(text)
        m = re.search(r"([-+]?\d+(?:\.\d+)?)\s*%?", s)
        if not m:
            return None
        v = float(m.group(1))
        pct = (v if "%" in s or v > 1 else (v * 100.0))  # 含%或>1按百分比；≤1按小数
        if pct < 0 or pct > 100:
            return None
        return f"{pct:.2f}%"

    def _parse_int_from_shares(self, text: Optional[str]) -> Optional[int]:
        if not text or "文档未提及" in text or "不适用" in text:
            return None
        m = re.search(r"([0-9][0-9,]*)\s*股", str(text))
        if not m:
            return None
        try:
            return int(m.group(1).replace(",", ""))
        except Exception:
            return None

    def _parse_int_from_amount(self, text: Optional[str]) -> Optional[int]:
        if not text or "文档未提及" in text or "不适用" in text:
            return None
        m = re.search(r"([0-9][0-9,]*)\s*港元", str(text))
        if not m:
            return None
        try:
            return int(m.group(1).replace(",", ""))
        except Exception:
            return None

    def _parse_rate(self, text: Optional[str]) -> Optional[float]:
        """返回费率的小数（如 1.50% → 0.015）"""
        if not text or "文档未提及" in text or "不适用" in text:
            return None
        m = re.search(r"([-+]?\d+(?:\.\d+)?)\s*%?", str(text))
        if not m:
            return None
        v = float(m.group(1))
        pct = v / 100.0 if "%" in str(text) or v > 1 else v
        if pct < 0 or pct > 1:
            return None
        return pct

    def _best_offer_price(self, context: dict) -> Optional[float]:
        """从 context.basic_info 提取“认购价/发行价/供股价”，如：0.07港元/股"""
        try:
            if not context:
                return None
            basic = context.get("basic_info") or {}
            candidates = [basic.get("认购价"), basic.get("供股价"), basic.get("发行价"),
                basic.get("每股供股股份認購價"), basic.get("每股认购价"), ]
            for val in candidates:
                if not val:
                    continue
                m = re.search(r"([-+]?\d+(?:\.\d+)?)", str(val).replace(",", ""))
                if not m:
                    continue
                price = float(m.group(1))
                if price > 0:
                    return price
            return None
        except Exception:
            return None

    def _to_number(self, text: str) -> Optional[float]:
        if not text:
            return None
        s = str(text)
        m = re.search(r"([-+]?\d+(?:\.\d+)?)", s.replace(",", "").lower())
        if not m:
            return None
        num = float(m.group(1))
        mul = 1.0
        low = s.lower()
        for k, v in self._UNIT_MAP.items():
            if k in low:
                mul = v
                break
        return num * mul
