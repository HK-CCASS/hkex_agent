# -*- coding: utf-8 -*-
"""
时间节点字段提取器（增强修正版）

改进要点：
1) 术语同义：股权登记日≙记录日期/登记日/记录日；寄发≙发出/发送/派发/寄送/邮寄；权证/股证≙供股权证/供股申请表(PAL)/额外申请表(EAF)等。
2) 日期解析：支持中文、英文（全名+缩写）、斜杠/点分隔、纯数字(YYYYMMDD)、日期区间（取“起始日/指定口径”）、“或之前/或以后/on or before/after”。
3) 逻辑校验：董事会批准 ≤ 股东大会批准 ≤ 股权登记日 ≤ 章程/权证寄发（一般同日或稍后）；发现异常仅记录warning不改值。
4) 统一输出：YYYY-MM-DD；无法解析则返回“文档未提及”。

作者: HKEX分析团队
版本: 1.2.0
"""

import logging
import re
from typing import Optional, Dict

from ..field_category_extractor import BaseFieldExtractor

logger = logging.getLogger(__name__)


class TimelineExtractor(BaseFieldExtractor):
    """
    时间节点字段提取器（增强修正版）

    专门提取供股流程中的关键时间节点，包括批准日期、寄发日期、登记日等。
    """

    def __init__(self):
        target_fields = ["董事会批准日期", "股东大会批准日期", "招股章程寄发日期", "权证/股证寄发日期", "股权登记日", ]
        super().__init__("时间节点", target_fields)
        logger.info("时间节点字段提取器（增强修正版）初始化完成")

    # ---------------------------
    # 提示词与召回
    # ---------------------------
    def _load_system_prompt(self) -> str:
        """加载时间节点专家系统提示词（增强）"""
        return r"""
你是专业的供股流程时间分析专家，负责从港交所公告/通函的“预期时间表/重要日期/时间安排”中抽取关键日期，并统一到 YYYY-MM-DD 格式。

【目标字段（5个）】
- 董事会批准日期：董事会决议批准供股方案的日期
- 股东大会批准日期：股东大会决议批准供股方案的日期（如为特别股东大会/股东特别大会，亦归类于此）
- 招股章程寄发日期：招股章程/供股章程/通函及表格（如PAL/EAF）寄发或发出的日期（如“或之前/on or before”按该日输出）
- 权证/股证寄发日期：供股权证/供股申请表（PAL）及额外申请表（EAF）寄发/派发/寄送日期（若与招股章程同日，可重复该日期）
- 股权登记日：记录日期/登记日/记录日（Record Date/Books Close）

【术语与口径（必须识别同义）】
- “股权登记日”同义词：记录日期、登记日、Record Date、Books Close、截止登记日期
- “招股章程寄发日期”同义词：招股章程/供股章程/通函发出/寄发/寄送/派发/邮寄；如出现“或之前/on or before”，采用该日期
- “权证/股证寄发日期”同义词：供股权证、供股申请表（PAL）、额外申请表（EAF）的寄发/派发/寄送/邮寄日期
- “审批”同义词：批准/通过/决议/决议案获通过/审议通过

【日期格式与解析（统一输出 YYYY-MM-DD）】
- 中文：YYYY年M月D日，可带星期（忽略）、可带“或之前/或以后”
- 英文：DD Month YYYY / D Mon YYYY，支持 Jan/Feb/Mar/Apr/Jun/Jul/Aug/Sep/Oct/Nov/Dec
- 数字：YYYY-MM-DD、DD/MM/YYYY、MM/DD/YYYY、DD.MM.YYYY、YYYYMMDD
- 区间：如“2025-06-10 至 2025-06-12”、“on or before 2025-06-10”：
  - 记录日期/登记日：取明确那一天（通常是单日）
  - “或之前/on or before”：取该日（上限日）
  - “或以后/on or after”：取该日（下限日）
  - 出现“至/—/–”等区间符号：按字段语义通常取“区间起始日”（例如寄发期以开始日计）

【时序逻辑（仅校验，不强改）】
- 董事会批准 ≤ 股东大会批准
- 股东大会批准 ≤ 股权登记日
- 股权登记日 ≤ 招股章程寄发日期（通常同日或稍后）
- 招股章程寄发日期 ≤ 权证/股证寄发日期（常同日；若同日均可）
发现异常时仅记录 warning，不对数值做强制调整。

【输出规范】
- 每个字段输出一个日期，格式 YYYY-MM-DD；若无法从文档可靠识别，请输出“文档未提及”。
- 去掉中文数字、星期、标点修饰；统一为阿拉伯数字日期。
"""

    def _load_recall_query(self) -> str:
        """召回关键词（加强同义）"""
        return ("董事会 批准 通过 决议 决議 股东大会 特别股东大会 批准日期 决议日期 "
                "招股章程 供股章程 通函 发出 寄发 寄送 派发 邮寄 on or before on or after "
                "供股权证 PAL 额外申请表 EAF 派发 寄发 寄送 邮寄 "
                "股权登记 记录日期 登记日 Record Date Books Close 截止登记 日期 预期时间表 重要日期 时间安排")

    # ---------------------------
    # 字段级校验与标准化
    # ---------------------------
    def _validate_specific_field(self, field_name: str, field_value: str) -> str:
        """时间节点字段的特定验证（标准化到 YYYY-MM-DD）"""
        if not field_value or str(field_value).strip() in {"文档未提及", "未提及", "-"}:
            return "文档未提及"

        # 先做一次规范化（去空白/全角/星期等）
        value = self._preclean_date_text(str(field_value))

        # 解析单一日期或区间
        dt = self._parse_maybe_range_to_date(value, prefer="start", treat_on_or_before_as_date=True)
        if dt:
            return dt

        return "文档未提及"

    # ---------------------------
    # 解析工具
    # ---------------------------
    def _preclean_date_text(self, s: str) -> str:
        """预清洗：去除多余空白、星期、全角符等"""
        t = s.strip()
        # 去星期
        t = re.sub(r"[（(]?\s*星期[一二三四五六日天]\s*[)）]?", "", t)
        t = re.sub(r"[（(]?\s*周[一二三四五六日天]\s*[)）]?", "", t)
        # 标点统一
        t = t.replace("～", "-").replace("—", "-").replace("–", "-").replace("至", "-")
        # 去中文顿号、前后空白
        t = t.replace("、", " ").strip()
        return t

    def _parse_maybe_range_to_date(self, text: str, prefer: str = "start", treat_on_or_before_as_date: bool = True) -> \
    Optional[str]:
        """
        解析可能包含区间/修饰词的日期字符串，返回 YYYY-MM-DD。
        - prefer: "start" or "end"（区间取起始或结束）
        - treat_on_or_before_as_date: "on or before/或之前"按该日输出；"或以后"同理
        """
        t = text.strip()

        # 处理“on or before/或之前 / on or after/或以后”
        if re.search(r"(on\s+or\s+before|或之前)", t, flags=re.IGNORECASE):
            # 取该日期
            d = self._parse_and_format_date(t)
            if d:
                return d
        if re.search(r"(on\s+or\s+after|或以後|或以后)", t, flags=re.IGNORECASE):
            d = self._parse_and_format_date(t)
            if d:
                return d

        # 区间："YYYY-MM-DD - YYYY-MM-DD" 或 “DD Month YYYY - DD Month YYYY”
        # 先按连接符拆分
        parts = re.split(r"\s*-\s*|\s*至\s*|\s*to\s*|\s*~\s*", t, maxsplit=1, flags=re.IGNORECASE)
        if len(parts) == 2:
            # 取起始或结束
            candidate = parts[0] if prefer == "start" else parts[1]
            d = self._parse_and_format_date(candidate)
            if d:
                return d

        # 单一日期
        return self._parse_and_format_date(t)

    def _parse_and_format_date(self, date_string: str) -> Optional[str]:
        """解析并格式化日期字符串为 YYYY-MM-DD"""
        s = date_string.strip()

        # 1) 中文：YYYY年M月D日
        m = re.search(r"(\d{4})年\s*(\d{1,2})月\s*(\d{1,2})日", s)
        if m:
            y, mo, d = m.groups()
            return f"{y}-{mo.zfill(2)}-{d.zfill(2)}"

        # 2) 标准：YYYY-MM-DD
        m = re.search(r"(\d{4})-(\d{1,2})-(\d{1,2})", s)
        if m:
            y, mo, d = m.groups()
            return f"{y}-{mo.zfill(2)}-{d.zfill(2)}"

        # 3) 斜杠：DD/MM/YYYY 或 MM/DD/YYYY —— 默认优先 DD/MM/YYYY，若月份>12则切换
        m = re.search(r"\b(\d{1,2})/(\d{1,2})/(\d{4})\b", s)
        if m:
            a, b, y = m.groups()
            day, month = a, b
            if int(a) > 12 and int(b) <= 12:
                day, month = b, a  # MM/DD/YYYY
            return f"{y}-{str(month).zfill(2)}-{str(day).zfill(2)}"

        # 4) 点分隔：DD.MM.YYYY
        m = re.search(r"\b(\d{1,2})\.(\d{1,2})\.(\d{4})\b", s)
        if m:
            d, mo, y = m.groups()
            return f"{y}-{mo.zfill(2)}-{d.zfill(2)}"

        # 5) 英文：DD Month YYYY / D Mon YYYY
        months = {"january": "01", "february": "02", "march": "03", "april": "04", "may": "05", "june": "06",
            "july": "07", "august": "08", "september": "09", "october": "10", "november": "11", "december": "12",
            "jan": "01", "feb": "02", "mar": "03", "apr": "04", "may": "05", "jun": "06", "jul": "07", "aug": "08",
            "sep": "09", "sept": "09", "oct": "10", "nov": "11", "dec": "12"}
        m = re.search(r"\b(\d{1,2})\s+([A-Za-z]{3,9})\.?\s+(\d{4})\b", s)
        if m:
            d, mon, y = m.groups()
            mon_num = months.get(mon.lower())
            if mon_num:
                return f"{y}-{mon_num}-{str(d).zfill(2)}"

        # 6) 紧凑数字：YYYYMMDD
        pure = re.sub(r"[^\d]", "", s)
        if len(pure) == 8 and pure[:4].isdigit() and pure[4:6].isdigit() and pure[6:8].isdigit():
            y, mo, d = pure[:4], pure[4:6], pure[6:8]
            if 1 <= int(mo) <= 12 and 1 <= int(d) <= 31:
                return f"{y}-{mo}-{d}"

        return None

    # ---------------------------
    # 逻辑校验（可按需扩展）
    # ---------------------------
    def _validate_date_logic(self, extracted_dates: Dict[str, str]) -> Dict[str, str]:
        """验证日期的逻辑顺序，仅告警不强制更改"""
        try:
            d_board = extracted_dates.get("董事会批准日期")
            d_share = extracted_dates.get("股东大会批准日期")
            d_record = extracted_dates.get("股权登记日")
            d_prosp = extracted_dates.get("招股章程寄发日期")
            d_pal = extracted_dates.get("权证/股证寄发日期")

            def _ok(x):
                return x and x != "文档未提及"

            if _ok(d_board) and _ok(d_share) and d_board > d_share:
                logger.warning(f"[时间逻辑] 董事会批准({d_board}) 晚于 股东大会批准({d_share})")

            if _ok(d_share) and _ok(d_record) and d_share > d_record:
                logger.warning(f"[时间逻辑] 股东大会批准({d_share}) 晚于 股权登记日({d_record})")

            # 章程/权证寄发通常在记录日当日或之后（部分文档同日）
            if _ok(d_record) and _ok(d_prosp) and d_record > d_prosp:
                logger.warning(f"[时间逻辑] 记录日({d_record}) 晚于 招股章程寄发({d_prosp}) — 需复核")
            if _ok(d_prosp) and _ok(d_pal) and d_prosp > d_pal:
                # 一些公告两者同日，这里只在严格“大于”时报 warning
                logger.warning(f"[时间逻辑] 招股章程寄发({d_prosp}) 晚于 权证/股证寄发({d_pal}) — 需复核")

            return extracted_dates
        except Exception as e:
            logger.debug(f"[时间逻辑] 校验异常: {e}")
            return extracted_dates

    # ---------------------------
    # 生命周期钩子：抽取→标准化→校验
    # ---------------------------
    async def extract(self, stock_code: str, context: dict = None):
        """
        标准流程：
        1) 调用基类提取（基于LLM/RAG）
        2) 字段级标准化为 YYYY-MM-DD（无法解析 → 文档未提及）
        3) 进行时序逻辑校验（仅warning）
        """
        result = await super().extract(stock_code, context)
        try:
            if result and getattr(result, "success", False):
                ef = dict(result.extracted_fields or {})
                # 标准化每个字段
                for k in ["董事会批准日期", "股东大会批准日期", "招股章程寄发日期", "权证/股证寄发日期",
                    "股权登记日", ]:
                    ef[k] = self._validate_specific_field(k, ef.get(k, ""))

                ef = self._validate_date_logic(ef)
                result.extracted_fields = ef
                result.fields_count = len(ef)
            return result
        except Exception as e:
            logger.error(f"[Timeline] 后处理异常: {e}")
            return result
