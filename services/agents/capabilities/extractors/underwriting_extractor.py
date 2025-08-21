# -*- coding: utf-8 -*-
"""
承销信息字段提取器（Milvus 纯文本版：去 ClickHouse）

更新要点（v1.3.2）：
1) 移除任何 ClickHouse 字段（如 rights_price）的读取；完全依赖 Milvus 召回文本/上下文片段抽取认购价。
2) _best_offer_price() 仅从上下文的“文本容器”解析价格（支持 raw_text/doc_text/pdf_text/ocr_text/full_text/llm_context
   以及常见 Milvus 命中结构：milvus_hits / milvus_snippets / hits[*].text）。
3) 其余逻辑保持：包销商名称鲁棒抽取、回填与文本挖掘、“三算一”推断、格式化规范、尽力基准包销的误判豁免。
"""

import logging
import re
import json
from typing import Optional, Dict, List, Any

from ..field_category_extractor import BaseFieldExtractor

logger = logging.getLogger(__name__)


class UnderwritingExtractor(BaseFieldExtractor):
    """
    承销信息字段提取器（Milvus 纯文本版）
    """

    def __init__(self):
        target_fields = [
            "包销商名称",
            "承销股份数（股）",
            "承销费率",
            "承销费金额（港元）",
        ]
        super().__init__("承销信息", target_fields)
        logger.info("承销信息字段提取器（v1.3.2, Milvus-only）初始化完成")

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

【三算一（仅在包销且上下文不矛盾时）】
- 承销费 = 承销股份数 × 认购价 × 承销费率
- 若缺一，且另两项与“认购价/发行价/供股价”能解析→推算缺失项，并在值后加“（推算）”
- 认购价仅从 Milvus 召回的文本上下文中解析（不读取 ClickHouse）

【数值与格式】
- 股份数：千分位+“股”；金额：千分位+“港元”；费率：两位小数百分比
- 中文量词（万/百万/亿/十亿）与英文（million/billion）要换算
- 无法可靠识别 → “文档未提及”（但若非包销 → “不适用”）
"""

    def _load_recall_query(self) -> str:
        return (
            "承銷 承销 包銷 包销 佣金 費率 费率 金額 金额 港元 underwriting underwriter "
            "承銷協議 包銷協議 包銷安排 承銷安排 承銷費 包銷費 commission placing 盡力基準 非包銷 不設包銷"
        )

    # ---------------------------
    # 字段校验与标准化
    # ---------------------------
    def _validate_specific_field(self, field_name: str, field_value: str, context: dict = None) -> str:
        # 非包销/尽力配售 → 一律不适用
        if self._is_non_underwritten_by_context(context) or self._looks_like_non_underwritten(field_value):
            return "不适用"

        if not field_value or str(field_value).strip() in {"文档未提及", "未提及", "-"}:
            if field_name == "包销商名称":
                name = self._underwriter_name_from_context(context)
                return name if name else "文档未提及"
            return "文档未提及"

        v = str(field_value).strip()

        if field_name == "包销商名称":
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
    # 生命周期：抽取→标准化→回填→推算
    # ---------------------------
    async def extract(self, stock_code: str, context: dict = None):
        result = await super().extract(stock_code, context)
        try:
            if not result or not getattr(result, "success", False):
                return result

            # 若由上下文已判定“非包销”，四字段直接“不适用”
            if self._is_non_underwritten_by_context(context):
                result.extracted_fields = {
                    "包销商名称": "不适用",
                    "承销股份数（股）": "不适用",
                    "承销费率": "不适用",
                    "承销费金额（港元）": "不适用",
                }
                result.fields_count = 4
                return result

            ef = dict(result.extracted_fields or {})

            # 单字段标准化（第一次）
            for k in ["包销商名称", "承销股份数（股）", "承销费率", "承销费金额（港元）"]:
                ef[k] = self._validate_specific_field(k, ef.get(k, ""), context=context)

            # 若任一字段为“不适用”，统一为“不适用”（避免混杂）
            if any(ef.get(k) == "不适用" for k in ef):
                ef = {k: "不适用" for k in ef}
                result.extracted_fields = ef
                result.fields_count = len(ef)
                return result

            # —— 回填：basic_info 多别名 + 全文挖掘 ——
            ef = self._backfill_fields(ef, context)

            # —— 包销情形下做“三算一”推算 ——
            shares = self._parse_int_from_shares(ef.get("承销股份数（股）"))
            rate = self._parse_rate(ef.get("承销费率"))
            fee = self._parse_int_from_amount(ef.get("承销费金额（港元）"))
            price = self._best_offer_price(context)  # 认购价/发行价/供股价（仅文本解析）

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

            # 再次标准化（保证格式）
            for k in ["承销股份数（股）", "承销费率", "承销费金额（港元）"]:
                ef[k] = self._validate_specific_field(k, ef.get(k, ""), context=context)

            # 包销商名称最终回填（若仍缺且判定为包销）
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
    # 判定：是否非包销（context 优先）
    # ---------------------------
    def _is_non_underwritten_by_context(self, context: dict) -> bool:
        """
        有效包销商名称 → 判定为“包销”；否则为“非包销/尽力配售”
        （将 "-" / 空白 / 无 / 不适用 / 非包销 / no underwriting 等都视为“无效”）
        """
        try:
            name = self._pick_underwriter(context)
            return (name == "")
        except Exception:
            return False

    def _looks_like_non_underwritten(self, text: str) -> bool:
        """
        文本侧非包销/尽力配售识别（兜底）
        修复：若文本包含“盡力基準包銷 / 尽力基准包销 / best efforts underwriting”，视为“包销”，不判为非包销。
        """
        if not text:
            return False
        low = str(text).lower()

        # 豁免：best efforts underwriting 仍属有包销商的包销形态
        best_efforts_signals = ["盡力基準包銷", "尽力基准包销", "best efforts underwriting"]
        if any(s in low for s in best_efforts_signals):
            return False

        keywords = [
            "非包銷", "非包销", "不設包銷", "不设包销",
            "not underwritten", "no underwriting",
            "盡力基準", "尽力基准",  # 注意：纯“尽力基准”保留，但 best efforts underwriting 已豁免
            "placing", "配售代理"
        ]
        return any(k in low for k in keywords)

    # ---------------------------
    # 包销商名称（context 优先，鲁棒取值）
    # ---------------------------
    def _underwriter_name_from_context(self, context: dict) -> Optional[str]:
        """返回有效包销商名称；若没有或命中无效值（含“-”），返回 None"""
        try:
            name = self._pick_underwriter(context)
            return name if name else None
        except Exception:
            return None

    # ---------------------------
    # 鲁棒：从 context 取值（支持别名/嵌套/JSON字符串）
    # ---------------------------
    def _ctx_pick(self, context: dict, aliases: List[str]) -> str:
        """
        从 context（含 basic_info）里鲁棒地取一个字符串字段：
        - 支持多别名（繁简/大小写/下划线/空格/驼峰）
        - 支持在第一层/ basic_info 层查找
        - 支持在 dict/list/JSON-string 中抽取
        - 自动清洗空白/全角/破折号/无效值
        """
        if not context:
            return ""

        def _normalize_key(k: str) -> str:
            return re.sub(r"[\s_]+", "", str(k).strip().lower())

        def _normalize_val(v: Any) -> str:
            if v is None:
                return ""
            s = str(v).strip()
            # 统一破折号/全角空白
            s = s.replace("—", "-").replace("－", "-").replace("\u3000", " ").strip()
            # 去掉多空格
            s = re.sub(r"\s+", " ", s)
            return s

        def _value_ok(s: str) -> bool:
            low = s.lower().strip()
            invalid = {"", "-", "na", "n/a", "nil", "null", "none", "不適用", "不适用", "無", "无",
                       "not underwritten", "no underwriting", "非包銷", "非包销", "不設包銷", "不设包销"}
            return low not in invalid

        # 候选容器：context 顶层 + basic_info
        pools: List[Any] = [context]
        if isinstance(context, dict) and isinstance(context.get("basic_info"), dict):
            pools.append(context["basic_info"])

        # 展开可能的 JSON 字符串字段
        expanded: List[Any] = []
        for obj in list(pools):
            if isinstance(obj, dict):
                for _, v in obj.items():
                    if isinstance(v, str):
                        vv = v.strip()
                        if (vv.startswith("{") and vv.endswith("}")) or (vv.startswith("[") and vv.endswith("]")):
                            try:
                                parsed = json.loads(vv)
                                expanded.append(parsed)
                            except Exception:
                                pass
        pools += expanded

        # 搜索函数：支持第一层、字典嵌套、列表内字典
        def _search_in_obj(obj: Any, norm_aliases: List[str]) -> str:
            if isinstance(obj, dict):
                norm_map = { _normalize_key(k): k for k in obj.keys() }
                for a in norm_aliases:
                    if a in norm_map:
                        raw = obj[norm_map[a]]
                        if isinstance(raw, (dict, list)):
                            # dict：尝试 name/value
                            if isinstance(raw, dict):
                                for kk in ["name", "值", "value", "公司", "機構", "机构"]:
                                    if kk in raw:
                                        val = _normalize_val(raw[kk])
                                        if _value_ok(val):
                                            return val
                            # list：取第一个可用字符串或对象的 name/value
                            if isinstance(raw, list):
                                for it in raw:
                                    if isinstance(it, str):
                                        val = _normalize_val(it)
                                        if _value_ok(val):
                                            return val
                                    if isinstance(it, dict):
                                        for kk in ["name", "值", "value"]:
                                            if kk in it:
                                                val = _normalize_val(it[kk])
                                                if _value_ok(val):
                                                    return val
                            continue
                        val = _normalize_val(raw)
                        if _value_ok(val):
                            return val
            elif isinstance(obj, list):
                for it in obj:
                    got = _search_in_obj(it, norm_aliases)
                    if got:
                        return got
            return ""

        norm_aliases = [re.sub(r"[\s_]+", "", a.strip().lower()) for a in aliases]
        for pool in pools:
            got = _search_in_obj(pool, norm_aliases)
            if got:
                return got
        return ""

    def _pick_underwriter(self, context: dict) -> str:
        """
        统一从 context 中抽取“包销商名称”（有效值返回字符串；无则返回空串）
        - 包含常见别名/繁简/英文
        - 自动清洗 & 过滤无效值（含 "-"）
        """
        aliases = [
            "包销商", "包銷商", "包销商名称", "包銷商名稱",
            "承销商", "承銷商", "承销商名称", "承銷商名稱",
            "underwriter", "underwriters", "underwritingagent", "leadunderwriter",
        ]
        return self._ctx_pick(context or {}, aliases)

    # ---------------------------
    # “回填+挖掘”：basic_info 别名直取 + 全文正则抓取
    # ---------------------------
    def _pick_basic_numeric(self, context: dict, aliases: List[str]) -> str:
        """
        从 context/basic_info 直取一个数值字符串（支持多别名）。
        返回原始字符串（不做单位），失败返回空串。
        """
        if not context:
            return ""
        pools = [context]
        basic = context.get("basic_info") or {}
        if isinstance(basic, dict):
            pools.append(basic)

        def norm(s):
            return re.sub(r"[\s_]+", "", str(s).strip().lower())

        alias_set = {norm(a) for a in aliases}
        for pool in pools:
            if not isinstance(pool, dict):
                continue
            for k, v in pool.items():
                if norm(k) in alias_set and v:
                    return str(v).strip()
        return ""

    def _mine_from_text(self, context: dict) -> dict:
        """
        从 context 里可能的全文串，挖掘：承销股数 / 承销费率 / 承销费金额
        返回 dict: {"shares": "...股", "rate": "...%", "fee": "...港元"}（若抓到）
        """
        text_candidates = []
        for key in ["raw_text", "doc_text", "pdf_text", "ocr_text", "llm_context", "full_text"]:
            t = (context or {}).get(key)
            if isinstance(t, str) and len(t) > 0:
                text_candidates.append(t)
        basic = (context or {}).get("basic_info") or {}
        for key in ["raw_text", "全文", "原文", "公告正文"]:
            t = basic.get(key)
            if isinstance(t, str) and len(t) > 0:
                text_candidates.append(t)

        mined = {}

        def fmt_shares(nstr):
            n = self._to_number(nstr)
            return f"{int(round(n)):,}股" if n and n > 0 else None

        def fmt_rate(rstr):
            m = re.search(r"([-+]?\d+(?:\.\d+)?)\s*%?", rstr)
            if not m:
                return None
            v = float(m.group(1))
            pct = v if "%" in rstr or v > 1 else v * 100
            if pct < 0 or pct > 100:
                return None
            return f"{pct:.2f}%"

        def fmt_amount(astr):
            n = self._to_number(astr)
            return f"{int(round(n)):,}港元" if n is not None and n >= 0 else None

        # 常见措辞/正则（尽量宽松）
        pat_rate = re.compile(
            r"(?:包[銷销]佣金|承[銷销]費率|承[銷销]佣金(?:率)?|underwriting\s+commission(?:\s+rate)?)"
            r".{0,20}?([0-9]+(?:\.[0-9]+)?)\s*%?", re.IGNORECASE)
        pat_rate2 = re.compile(
            r"(?:按|為|为)?\s*(?:認購價|认购价|供股價|供股价|總額|总额|amount|consideration|gross|net).{0,10}?"
            r"([0-9]+(?:\.[0-9]+)?)\s*%(?:\s*計算|計算|收取|支付|charge|pay)?", re.IGNORECASE)

        pat_shares = re.compile(
            r"(?:承[銷销](?:股|股份)數|保證包[銷销](?:股|股份)數|underwritten\s+shares)"
            r".{0,10}?([0-9][0-9,\.]*\s*(?:萬|万|百萬|百万|千萬|千万|億|亿|十億|十亿|million|billion)?)(?:\s*股)?",
            re.IGNORECASE)
        pat_shares2 = re.compile(
            r"(?:最[多高]|上限|不多於|不超过)[^\n，,。；;]{0,10}"
            r"([0-9][0-9,\.]*\s*(?:萬|万|百萬|百万|千萬|千万|億|亿|十億|十亿|million|billion)?)\s*股",
            re.IGNORECASE)

        pat_fee = re.compile(
            r"(?:承[銷销]費|包[銷销]費|承[銷销]佣金|underwriting\s+commission)"
            r".{0,10}?([0-9][0-9,\.]*\s*(?:萬|万|百萬|百万|千萬|千万|億|亿|十億|十亿|million|billion)?)\s*(?:港元|HK\$|HKD)",
            re.IGNORECASE)

        for txt in text_candidates:
            if not isinstance(txt, str):
                continue
            if "包" not in txt and "承" not in txt and "underwrit" not in txt.lower():
                continue

            if "rate" not in mined:
                m = pat_rate.search(txt) or pat_rate2.search(txt)
                if m:
                    rr = fmt_rate(m.group(1))
                    if rr:
                        mined["rate"] = rr

            if "shares" not in mined:
                m = pat_shares.search(txt) or pat_shares2.search(txt)
                if m:
                    ss = fmt_shares(m.group(1))
                    if ss:
                        mined["shares"] = ss

            if "fee" not in mined:
                m = pat_fee.search(txt)
                if m:
                    ff = fmt_amount(m.group(1))
                    if ff:
                        mined["fee"] = ff

        return mined

    def _backfill_fields(self, ef: dict, context: dict) -> dict:
        """
        将“缺失字段”用 basic_info 别名 + 全文挖掘回填
        """
        ef = dict(ef or {})

        # 1) basic_info 映射别名直取
        if ef.get("承销费率") in (None, "", "文档未提及"):
            rate_raw = self._pick_basic_numeric(context, [
                "承销费率","承銷費率","包销佣金率","包銷佣金率",
                "underwriting_commission_rate","underwriting_rate","commission_rate"
            ])
            if rate_raw:
                fmt = self._format_rate(rate_raw)
                if fmt:
                    ef["承销费率"] = fmt

        if ef.get("承销股份数（股）") in (None, "", "文档未提及"):
            shares_raw = self._pick_basic_numeric(context, [
                "承销股份数","承銷股份數","承销股数","承銷股數",
                "underwritten_shares","guaranteed_underwriting_shares"
            ])
            if shares_raw:
                fmt = self._format_shares(shares_raw)
                if fmt:
                    ef["承销股份数（股）"] = fmt

        if ef.get("承销费金额（港元）") in (None, "", "文档未提及"):
            fee_raw = self._pick_basic_numeric(context, [
                "承销费","承銷費","包销费","包銷費",
                "承销佣金","承銷佣金",
                "underwriting_commission_amount","underwriting_fee"
            ])
            if fee_raw:
                fmt = self._format_amount(fee_raw)
                if fmt:
                    ef["承销费金额（港元）"] = fmt

        # 2) 文本挖掘
        mined = self._mine_from_text(context)
        if ef.get("承销费率") in (None, "", "文档未提及") and mined.get("rate"):
            ef["承销费率"] = mined["rate"]
        if ef.get("承销股份数（股）") in (None, "", "文档未提及") and mined.get("shares"):
            ef["承销股份数（股）"] = mined["shares"]
        if ef.get("承销费金额（港元）") in (None, "", "文档未提及") and mined.get("fee"):
            ef["承销费金额（港元）"] = mined["fee"]

        return ef

    # ---------------------------
    # 解析/格式化：股数、费率、金额、认购价
    # ---------------------------
    _UNIT_MAP = {
        "万": 1e4, "萬": 1e4,
        "百万": 1e6, "百萬": 1e6,
        "千万": 1e7, "千萬": 1e7,
        "亿": 1e8, "億": 1e8,
        "十亿": 1e9, "十億": 1e9,
        "million": 1e6, "billion": 1e9,
    }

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
        """
        仅基于 Milvus 召回的文本上下文解析“认购价/发行价/供股价”，不读取任何 ClickHouse/结构化价格字段。
        支持的文本容器：
          - 顶层：raw_text / doc_text / pdf_text / ocr_text / llm_context / full_text
          - basic_info 中的全文字段：raw_text / 全文 / 原文 / 公告正文（如果 pipeline 会把正文塞这里）
          - Milvus 命中集合（常见形态）：
              - context["milvus_hits"] 或 context["hits"] 为 list[dict]，取每项的 "text" / "chunk" / "content"
              - context["milvus_snippets"] 为 list[str]
        抽取规则（示例匹配）：
          - “認購價/认购价/供股價/供股价/發行價/发行价/每股...港元/HK$.../HKD ...”
          - 取首个 >0 的数值作为价格（单位默认为港元）。
        """
        try:
            if not context:
                return None

            texts: List[str] = []

            # 1) 顶层文本字段
            for key in ["raw_text", "doc_text", "pdf_text", "ocr_text", "llm_context", "full_text"]:
                v = context.get(key)
                if isinstance(v, str) and v:
                    texts.append(v)

            # 2) basic_info 内的可能全文字段
            basic = context.get("basic_info") or {}
            if isinstance(basic, dict):
                for key in ["raw_text", "全文", "原文", "公告正文"]:
                    v = basic.get(key)
                    if isinstance(v, str) and v:
                        texts.append(v)

            # 3) Milvus 命中集合（宽松支持多种 schema）
            def _collect_from_hits(container):
                if isinstance(container, list):
                    for it in container:
                        if isinstance(it, str):
                            texts.append(it)
                        elif isinstance(it, dict):
                            for k in ["text", "chunk", "content", "snippet"]:
                                if isinstance(it.get(k), str) and it.get(k):
                                    texts.append(it[k])

            _collect_from_hits(context.get("milvus_hits"))
            _collect_from_hits(context.get("hits"))
            _collect_from_hits(context.get("milvus_snippets"))

            if not texts:
                return None

            # 匹配价格的正则集合：尽量贴近“每股/認購價/供股價/發行價/HK$ ... HKD ...”
            price_patterns = [
                r"(?:認購價|认购价|供股價|供股价|發行價|发行价)\D{0,8}?([0-9]+(?:\.[0-9]+)?)\s*(?:港元|hk\$?|hkd)?",
                r"(?:每股)\D{0,8}?([0-9]+(?:\.[0-9]+)?)\s*(?:港元|hk\$?|hkd)",
                r"(?:hk\$?|hkd)\s*([0-9]+(?:\.[0-9]+)?)",
            ]
            price_res = None

            for txt in texts:
                s = str(txt)
                for pat in price_patterns:
                    m = re.search(pat, s, flags=re.IGNORECASE)
                    if m:
                        try:
                            v = float(m.group(1))
                            if v > 0:
                                price_res = v
                                break
                        except Exception:
                            continue
                if price_res is not None:
                    break

            return price_res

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
