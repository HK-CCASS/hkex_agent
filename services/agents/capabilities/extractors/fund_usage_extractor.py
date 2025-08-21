# -*- coding: utf-8 -*-
"""
资金用途字段提取器（增强修正版）

强化点：
1) 术语同义映射与召回加强：用途/运用/用途分配/净额/毛额/费用/抵销/优先顺序/12个月内使用等。
2) 用途拆解 → 汇总：自动提取多条用途（含金额/比例/优先级），再在300字内凝练为“资金用途”；
   “投资方向”输出为更高层级的方向性概括（研发/扩张/并购/营运/偿债/资本开支等）。
3) 金额解析更鲁棒：支持“万/百万/千万/亿/十亿”，支持 million/billion，支持千分位、带小数、带括号说明；统一加“港元”与千分位。
4) 偿债金额提取：优先从“用于偿还…金额/占比”语句抓数；多处出现时取“实际净额口径”或“最高净额口径”优先；若仅有占比+净额可推算，自动推算并标注“（推算）”。
5) 条件与优先序：识别“若认购不足/严重新认购不足→按（i）偿债，（ii）营运资金”等；将该优先逻辑纳入“资金用途”描述。
6) 输出规范：长度限制、统一单位、百分比格式化、一致性兜底。

作者: HKEX分析团队
版本: 1.2.0
"""

import logging
import re
from typing import Optional, List, Dict

from ..field_category_extractor import BaseFieldExtractor

logger = logging.getLogger(__name__)


class FundUsageExtractor(BaseFieldExtractor):
    """
    资金用途字段提取器（增强修正版）

    目标字段（3个）：
    - 资金用途（≤300字的凝练描述，包含主要用途、金额/占比、条件与优先顺序）
    - 投资方向（抽象层级更高的方向性归纳）
    - 偿还债务金额（港元）（千分位+“港元”；若由净额×占比推得，标注“（推算）”）
    """

    def __init__(self):
        target_fields = ["资金用途", "投资方向", "偿还债务金额（港元）", ]
        super().__init__("资金用途", target_fields)
        logger.info("资金用途字段提取器（增强修正版）初始化完成")

    # ---------------------------
    # 提示词与召回
    # ---------------------------
    def _load_system_prompt(self) -> str:
        """
        加载资金用途专家系统提示词（升级版）
        """
        return r"""
你是“港交所募资用途”抽取专家。请从供股/配股/发债/公告的“进行…之理由及裨益以及所得款项用途/Use of Proceeds/Reasons for the… and Use of Proceeds”
及相关段落中提取并归纳以下字段（中文输出）：

【目标字段（3）】
1) 资金用途（≤300字）：
   - 凝练列出主要用途（例如：偿还未偿还负债××港元（××%）、一般营运资金××港元（××%）、项目/并购/研发/设备/基建等）。
   - 若出现“若认购不足/严重认购不足→优先用于偿债，其余用于营运资金”等条件或优先顺序，务必写入。
   - 若公告给出“净额/毛额、费用”，以“净额”为优先口径描述。
2) 投资方向（概括性）：
   - 将用途归纳为方向：如“偿债/营运资金/业务扩张/研发/并购/资本开支/市场拓展/财务稳健”等，多方向可用顿号分隔。
3) 偿还债务金额（港元）：
   - 若公告列明具体金额则直接输出（千分位+港元）。
   - 若仅有“净额×占比”，用净额与占比推算（四舍五入至元），并标注“（推算）”。
   - 若存在“抵销/以股东贷款抵销认购款”等非现金冲抵，仅在公告明确“属于偿债用途的净额”才计入；否则写“文档未提及”。

【术语与同义（务必识别）】
- 用途：用途/运用/资金用途/所得款项用途/净额用途/资金分配/用途分配/优先顺序/将于×个月内使用
- 金额口径：所得款项总额（毛额）/净额/费用/开支/专业费用/抵销/冲抵/非现金
- 偿债：偿还未偿还负债/银行贷款/信贷/票据/应付利息/债务
- 营运资金：一般营运资金/日常经营/行政开支/租金/薪金/专业费用
- 方向：扩张/研发/并购/资本开支（Capex）/市场拓展/补充流动性/财务稳健

【数值与格式】
- 金额统一为“千分位+港元”，如“9,500,000港元”；百分比统一为“X.X%”（若原文为0.329→32.9%）。
- 中文量词（万/百万/千万/亿/十亿）与英文（million/billion）都要正确换算。
- 如由“净额×占比”推算得到偿债金额，需在金额后标注“（推算）”。

【缺失策略】
- 无法从文档可靠识别时，输出“文档未提及”。

请严格按上述要求抽取“资金用途 / 投资方向 / 偿还债务金额（港元）”三项并输出。
"""

    def _load_recall_query(self) -> str:
        """召回关键词（加强同义与口径）"""
        return ("所得款項 用途 用途分配 净额 毛额 费用 開支 抵銷 抵销 償還 偿还 負債 負债 債務 债务 "
                "營運資金 营运资金 一般營運 一般营運 行政 租金 薪金 專業費用 专业费用 12個月 12个月 "
                "優先 次序 認購不足 嚴重認購不足 配售 供股 理由 裨益 Use of Proceeds Reasons net proceeds")

    # ---------------------------
    # 字段级校验与标准化
    # ---------------------------
    def _validate_specific_field(self, field_name: str, field_value: str) -> str:
        """
        字段特定验证与标准化
        """
        if not field_value or str(field_value).strip() in {"文档未提及", "未提及", "-"}:
            return "文档未提及"

        val = str(field_value).strip()

        if field_name == "偿还债务金额（港元）":
            # 直接规范化金额（若能解析数字则标准化；否则确保带“港元”）
            formatted = self._format_hkd_amount(val)
            return formatted if formatted else (
                val if ("港元" in val or "HK$" in val or "HKD" in val) else f"{val}港元")

        if field_name == "资金用途":
            # 控长：≤300字
            return (val[:300] + "…") if len(val) > 300 else val

        if field_name == "投资方向":
            # 方向用顿号分隔，不做长度强限制
            return val

        return val

    # ---------------------------
    # 工具：金额/百分比/文本抓取
    # ---------------------------
    _UNIT_MAP = {"万": 1e4, "萬": 1e4, "百万": 1e6, "百萬": 1e6, "千万": 1e7, "千萬": 1e7, "亿": 1e8, "億": 1e8,
        "十亿": 1e9, "十億": 1e9, "million": 1e6, "billion": 1e9, }

    def _format_hkd_amount(self, text: str) -> Optional[str]:
        """
        解析并格式化为“千分位+港元”；支持中文/英文量词、千分位、小数、括号说明
        例：9.5百萬港元 -> 9,500,000港元； 0.58百萬 -> 580,000港元
        """
        if not text:
            return None
        s = str(text)
        # 提取第一个数（含小数）
        m = re.search(r"([-+]?\d+(?:\.\d+)?)", s.replace(",", ""))
        if not m:
            return None
        num = float(m.group(1))
        mul = 1.0
        low = s.lower()
        for k, v in self._UNIT_MAP.items():
            if k in low:
                mul = v
                break
        amount = int(round(num * mul))
        if amount < 0:
            amount = 0
        return f"{amount:,}港元"

    def _format_percentage(self, text: str) -> Optional[float]:
        """
        返回百分比（0~1）的浮点；输入可能是 32.9% / 0.329 / 32.9
        """
        if not text:
            return None
        s = str(text)
        m = re.search(r"([-+]?\d+(?:\.\d+)?)\s*%?", s)
        if not m:
            return None
        v = float(m.group(1))
        if "%" in s and v <= 100:
            return v / 100.0
        # 不带%时：<=1 视为小数，>1 视为百分数
        return v if v <= 1 else v / 100.0

    def _find_money_after_keywords(self, text: str, keywords: List[str]) -> Optional[str]:
        """
        在包含关键词的句子附近寻找金额表达并格式化
        """
        if not text:
            return None
        # 切句
        segs = re.split(r"[。；;。\n]", text)
        for seg in segs:
            if any(kw in seg for kw in keywords):
                amt = self._format_hkd_amount(seg)
                if amt:
                    return amt
        return None

    # ---------------------------
    # （可选）从抽取的原始字段做进一步整合与推算
    # ---------------------------
    def postprocess(self, extracted: Dict[str, str]) -> Dict[str, str]:
        """
        - 若“偿还债务金额（港元）”缺失，但文本中出现“净额×占比”，尝试推算偿债金额；
        - 将用途条目（含金额/占比/时间窗/优先序）压缩成≤300字的“资金用途”；
        - “投资方向”抽象归纳；
        """
        ef = dict(extracted or {})

        # 统一规范化已有字段
        for k in ["资金用途", "投资方向", "偿还债务金额（港元）"]:
            if k in ef:
                ef[k] = self._validate_specific_field(k, ef.get(k, ""))

        # —— 若可由“净额×占比”推算偿债金额（当且仅当原字段缺失时）——
        # 从“资金用途”原文尝试抓净额与占比（常见口径：‘净额约9.5百万港元，其中约3.13百万港元（32.9%）用于偿还未偿还负债’）
        if (not ef.get("偿还债务金额（港元）")) or (ef.get("偿还债务金额（港元）") == "文档未提及"):
            src = extracted.get("资金用途", "") or ""
            # 抓“净额”
            net_amt = self._find_money_after_keywords(src, ["净额", "淨額", "所得款項淨額", "net proceeds"])
            # 抓“偿债占比”
            m_ratio = re.search(r"(?:償還|偿還|償債|偿债|還債|还债|還清|还清)[^%]{0,20}([0-9]+(?:\.[0-9]+)?)\s*%", src)
            ratio = None
            if m_ratio:
                try:
                    ratio = float(m_ratio.group(1)) / 100.0
                except Exception:
                    ratio = None

            # 若“用于偿债的具体金额”已直接出现，也尝试抓取
            direct_debt_amt = self._find_money_after_keywords(src,
                                                              ["償還", "偿還", "償債", "偿债", "銀行貸款", "银行贷款",
                                                               "負債", "负债", "信貸", "信贷", "債務", "债务"])

            if direct_debt_amt:
                ef["偿还债务金额（港元）"] = self._validate_specific_field("偿还债务金额（港元）", direct_debt_amt)
            elif net_amt and ratio is not None:
                # 用净额 × 占比推算
                amt_val = self._parse_int_amount(net_amt)
                if amt_val is not None:
                    est = int(round(amt_val * ratio))
                    ef["偿还债务金额（港元）"] = f"{est:,}港元（推算）"

        # —— 资金用途：将多条用途压缩为≤300字 ——
        # 简单基于关键片段抽取：偿债；营运资金；（如有）研发/扩张/并购/设备/基建/市场
        src = extracted.get("资金用途", "") or ""
        uses = self._collect_uses_short(src)
        if uses:
            summary = "；".join(uses)
            ef["资金用途"] = self._validate_specific_field("资金用途", summary)

        # —— 投资方向：抽象归纳 ——
        ef["投资方向"] = self._summarize_directions(src)

        # 兜底
        for k in ["资金用途", "投资方向", "偿还债务金额（港元）"]:
            if not ef.get(k):
                ef[k] = "文档未提及"

        return ef

    # ---------------------------
    # 帮助方法：用途/方向归纳
    # ---------------------------
    def _collect_uses_short(self, text: str) -> List[str]:
        """
        基于常见措辞收集简短用途条目（附金额/占比/优先序），用于“资金用途”≤300字输出
        """
        if not text:
            return []

        items: List[str] = []

        # 偿债
        debt_seg = self._match_sentence(text,
                                        r"(?:償還|偿還|償債|偿债|銀行貸款|银行贷款|信貸|信贷|負債|负债|債務|债务)[^。；\n]*")
        if debt_seg:
            amt = self._find_money_after_keywords(debt_seg, ["償還", "偿還", "負債", "负债", "債務", "债务", "銀行貸款",
                                                             "银行贷款", "信貸", "信贷"])
            pct = self._find_percentage(debt_seg)
            piece = "用于偿还负债"
            if amt: piece += f"{self._ensure_hkd(amt)}"
            if pct: piece += f"（{pct}）"
            items.append(piece)

        # 营运资金
        op_seg = self._match_sentence(text,
                                      r"(?:一般營運資金|一般营运资金|營運資金|营运资金|日常營運|日常营运|行政及其他開支|行政及其他开支|薪金|租金|專業費用|专业费用)[^。；\n]*")
        if op_seg:
            amt = self._find_money_after_keywords(op_seg, ["營運資金", "营运资金", "行政", "租金", "薪金", "專業費用",
                                                           "专业费用"])
            pct = self._find_percentage(op_seg)
            piece = "用于一般营运资金"
            if amt: piece += f"{self._ensure_hkd(amt)}"
            if pct: piece += f"（{pct}）"
            items.append(piece)

        # 其他方向（研发/扩张/并购/设备/基建/市场）
        other_keys = [("研发投入", r"(?:研發|研发)"),
            ("业务扩张/市场拓展", r"(?:擴張|扩张|市場拓展|市场拓展|擴大|扩大)"),
            ("资本开支/设备升级", r"(?:資本開支|资本开支|設備|设备|升級|升级|基建|基礎設施|基础设施)"),
            ("并购/投资", r"(?:併購|并购|收購|收购|投資|投资)"), ]
        for label, pat in other_keys:
            seg = self._match_sentence(text, pat + r"[^。；\n]*")
            if seg:
                amt = self._find_money_after_keywords(seg,
                                                      ["港元", "HK$", "million", "billion", "萬", "万", "百萬", "百万",
                                                       "億", "亿"])
                pct = self._find_percentage(seg)
                piece = f"用于{label}"
                if amt: piece += f"{self._ensure_hkd(amt)}"
                if pct: piece += f"（{pct}）"
                items.append(piece)

        # 条件/优先级
        cond_seg = self._match_sentence(text,
                                        r"(?:認購不足|认购不足|嚴重認購不足|严重认购不足|優先|优先|按以下列優先次序|優先次序|优先次序)[^。；\n]*")
        if cond_seg:
            # 直接附加条件语义，简化描述
            items.append(self._normalize_condition(cond_seg))

        # 压缩去重
        seen = set()
        result = []
        for it in items:
            it2 = it.strip("；; ，,。.")
            if it2 and it2 not in seen:
                seen.add(it2)
                result.append(it2)
        return result

    def _summarize_directions(self, text: str) -> str:
        """
        把原文用途抽象成方向标签（多方向用顿号分隔）
        """
        dirs = []

        def add(tag):
            if tag not in dirs:
                dirs.append(tag)

        if re.search(r"(?:償還|偿還|償債|偿债|負債|负债|債務|债务|銀行貸款|银行贷款|信貸|信贷)", text):
            add("偿债")
        if re.search(
                r"(?:一般營運資金|一般营运资金|營運資金|营运资金|行政及其他開支|行政及其他开支|薪金|租金|專業費用|专业费用)",
                text):
            add("营运资金")
        if re.search(r"(?:擴張|扩张|市場拓展|市场拓展|擴大|扩大)", text):
            add("业务扩张/市场拓展")
        if re.search(r"(?:研發|研发)", text):
            add("研发")
        if re.search(r"(?:資本開支|资本开支|設備|设备|升級|升级|基建|基礎設施|基础设施)", text):
            add("资本开支/设备升级")
        if re.search(r"(?:併購|并购|收購|收购|投資|投资)", text):
            add("并购/投资")

        return "、".join(dirs) if dirs else "文档未提及"

    # ---------------------------
    # 若要把“净额×占比”转“金额（推算）”，需要可解析整数值
    # ---------------------------
    def _parse_int_amount(self, amount_text: str) -> Optional[int]:
        """
        从“9,500,000港元/9.5百萬港元”等得到整数金额（单位：港元）
        """
        if not amount_text:
            return None
        m = re.search(r"([0-9][0-9,]*)\s*港元", amount_text)
        if m:
            try:
                return int(m.group(1).replace(",", ""))
            except Exception:
                return None
        # 若还不是规范化文本，再尝试直接解析
        formatted = self._format_hkd_amount(amount_text)
        if formatted:
            mm = re.search(r"([0-9][0-9,]*)\s*港元", formatted)
            if mm:
                try:
                    return int(mm.group(1).replace(",", ""))
                except Exception:
                    return None
        return None

    def _ensure_hkd(self, amt_text: str) -> str:
        """确保金额文本包含‘港元’与千分位"""
        if "港元" in amt_text:
            # 若不带千分位则补
            m = re.search(r"([0-9][0-9,]*)\s*港元", amt_text)
            if m:
                return f"{int(m.group(1).replace(',', '')):,}港元"
        formatted = self._format_hkd_amount(amt_text)
        return formatted if formatted else amt_text

    def _find_percentage(self, text: str) -> Optional[str]:
        """抓片段中的第一个百分比并标准化为 X.X%"""
        m = re.search(r"([0-9]+(?:\.[0-9]+)?)\s*%", text)
        if not m:
            # 兼容小数形式
            m2 = re.search(r"\b0\.\d+\b", text)
            if m2:
                p = float(m2.group(0)) * 100.0
                return f"{p:.1f}%"
            return None
        p = float(m.group(1))
        return f"{p:.1f}%"

    def _match_sentence(self, text: str, pattern: str) -> Optional[str]:
        """在文本中匹配第一个满足pattern的短句（按句号/分号/换行切割）"""
        for seg in re.split(r"[。；;。\n]", text):
            if re.search(pattern, seg):
                return seg
        return None

    def _normalize_condition(self, seg: str) -> str:
        """把‘认购不足→优先偿债，其余营运资金’之类口径做简化描述"""
        s = seg
        if "嚴重" in s or "严重" in s:
            return "若严重认购不足：优先用于偿债，其余用于营运资金"
        if "認購不足" in s or "认购不足" in s:
            return "若认购不足：优先用于偿债，其余用于营运资金"
        if "優先" in s or "优先" in s:
            return re.sub(r"\s+", "", s)  # 保留原语义
        return "用途按公告所列优先次序执行"

    # ---------------------------
    # 生命周期：抽取→标准化→后处理
    # ---------------------------
    async def extract(self, stock_code: str, context: dict = None):
        """
        标准流程：
        1) 调用基类抽取（LLM/RAG）
        2) 字段级标准化（金额、长度）
        3) 后处理：推算偿债金额；用途凝练；方向归纳
        """
        result = await super().extract(stock_code, context)
        try:
            if result and getattr(result, "success", False):
                ef = dict(result.extracted_fields or {})

                # 先字段级标准化
                for k in ["资金用途", "投资方向", "偿还债务金额（港元）"]:
                    ef[k] = self._validate_specific_field(k, ef.get(k, ""))

                # 再做综合后处理
                ef = self.postprocess(ef)
                result.extracted_fields = ef
                result.fields_count = len(ef)

            return result
        except Exception as e:
            logger.error(f"[资金用途] 后处理异常: {e}")
            return result
