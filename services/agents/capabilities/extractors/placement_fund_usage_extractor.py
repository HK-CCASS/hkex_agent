# -*- coding: utf-8 -*-
"""
配股资金用途字段提取器（增强版）

特性：
- 保持原有6个目标字段不变：
  ["募集资金用途原文", "资金用途标题", "预计募资金额", "预计净募资金额", "资金用途分类", "资金分配比例"]
- 强化System Prompt：覆盖同义标题、金額/比例并行提取、条件性描述、合规性等
- 强化召回关键词
- 更健壮的字段校验与清洗（金额/比例/标题/原文）
- 尝试将“资金用途分类/资金分配比例”解析为结构化JSON（若失败则回退原文）

作者: HKEX分析团队
版本: 1.2.0 - 提升鲁棒性与结构化输出
"""

import json
import logging
import re
from typing import Dict, Any, List, Optional, Tuple

from ..field_category_extractor import BaseFieldExtractor

logger = logging.getLogger(__name__)

AMOUNT_PATTERNS = [# 11.7億港元 / 9.69百萬港元 / 4,000萬港元 / 1,234,567港元
    r'(?P<val>\d{1,3}(?:,\d{3})*(?:\.\d+)?|\d+(?:\.\d+)?)(?P<unit>億|百萬|萬)?\s*港元', ]
PERCENT_PATTERNS = [# 70% / 約70% / 最多80% / 不少於 30% / 介乎10%至20%
    r'(約|大約|最多|不多於|不少於|介乎)?\s*(?P<val>\d{1,3}(?:\.\d+)?)\s*%', ]
# 常见用途关键词（用于分类解析和校验）
USAGE_KEYWORDS = ['用途', '用於', '用于', '投資', '投资', '發展', '发展', '研發', '研发', '償還', '偿还', '營運',
    '营运', '資金', '资金', '系統', '系统', '升級', '升级', '擴張', '扩张', '收購', '收购', '合規', '合规', '監管',
    '监管', '資本', '资本']
# 常见分类标签（用于结构化解析时归一）
CATEGORY_ALIASES = {
    '一般營運資金': ['一般營運資金', '一般营运资金', '營運資金', '营运资金', '日常營運', '日常营运', '營運開支',
                     '营运开支'],
    '技術升級/系統建設': ['技術升級', '技术升级', '系統升級', '系统升级', '系統建設', '系统建设', 'IT系統', 'IT系统',
                          '平台開發', '平台开发'],
    '業務發展/拓展': ['業務發展', '业务发展', '業務拓展', '业务拓展', '未來業務', '未来业务', '擴張', '扩张'],
    '投資/收購': ['投資', '投资', '戰略投資', '战略投资', '收購', '收购', '併購', '并购'],
    '研發': ['研發', '研发', '技術研發', '技术研发', '產品研發', '产品研发'],
    '債務償還/財務優化': ['償還債務', '偿还债务', '償還貸款', '偿还贷款', '降低財務成本', '降低财务成本', '財務優化',
                          '财务优化'],
    '監管/合規/資本要求': ['監管', '监管', '合規', '合规', '資本充足率', '资本充足率', '保證金', '保证金', '資本要求',
                           '资本要求']}


class PlacementFundUsageExtractor(BaseFieldExtractor):
    """
    配股资金用途字段提取器（增强版）

    目标字段：
    - 募集资金用途原文
    - 资金用途标题
    - 预计募资金额
    - 预计净募资金额
    - 资金用途分类（尽量输出结构化JSON数组字符串）
    - 资金分配比例（若可解析则输出合计校验与标准化比例文本）
    """

    def __init__(self):
        target_fields = ["募集资金用途原文", "资金用途标题", "预计募资金额", "预计净募资金额", "资金用途分类",
            "资金分配比例", ]
        super().__init__("配股资金用途", target_fields)
        logger.info("配股资金用途字段提取器初始化完成（v1.2.0）")

    # ========================= System Prompt & Recall Query =========================

    def _load_system_prompt(self) -> str:
        """加载配股资金用途专家系统提示词（增强版）"""
        return """
你是專業的港股配股/配售/認購資金用途分析專家，專門提取及分析公告中的募集資金使用計劃。

任務與字段：
1) 募集資金用途原文：保持公告原文的完整描述（不可刪減）
2) 資金用途標題：如「所得款項用途」「配售理由及所得款項用途」「認購事項所得款項用途」
3) 預計募資金額：總額（如「11.7億港元」）
4) 預計淨募資金額：扣除費用後的淨額（如「11.5億港元」）
5) 資金用途分類：列出各用途項目（可按條列），若公告同時披露金額與比例，二者都要保留
6) 資金分配比例：各用途的百分比或金額占比，若僅披露整體比例/區間也需保留

專業要求：
- 優先在「所得款項用途」「配售理由及所得款項用途」「認購事項所得款項用途」等章節查找
- 保留公告中的金額單位（百萬港元/億港元）與百分比（約/最多/不少於等）
- 對條件性描述（如「將視實際情況調整」）需如實記錄
- 若同時披露金額與比例，請分別列示
- 涉及技術升級/系統建設、虛擬資產/新業務拓展、債務償還、一般營運資金、監管/合規等，需清晰標註

輸出目標：
- 提供準確、完整、可結構化的提取內容
- 避免主觀推測，不得引入公告外的信息
"""

    def _load_recall_query(self) -> str:
        """加载配股资金用途召回查询关键词（增强版）"""
        return ("所得款項用途，配售理由及所得款項用途，認購事項所得款項用途，募資用途，"
                "資金使用計劃，募集資金用途，資金運用，資金安排，資金分配，資金投向，"
                "用於，擬將用於，將用於，配售所得款項，認購所得款項，配股資金投向")

    # ========================= Validation & Cleaning =========================

    def _validate_specific_field(self, field_name: str, field_value: str, context: Dict[str, Any] = None) -> str:
        """配股资金用途字段的特定验证与清洗"""
        if not field_value or isinstance(field_value, str) and field_value.strip() == "":
            return "文档未提及"

        # 统一空白
        if isinstance(field_value, str):
            field_value = self._squash_spaces(field_value)

        if field_name == "募集资金用途原文":
            if not self._looks_like_usage(field_value):
                return "文档未提及"
            return self._ensure_sentence_tail(field_value)

        elif field_name == "资金用途标题":
            if self._looks_like_title(field_value):
                return field_value.strip()
            return "文档未提及"

        elif field_name in ["预计募资金额", "预计净募资金额"]:
            if self._contains_amount(field_value):
                return self._clean_amount_text(field_value)
            return "文档未提及"

        elif field_name == "资金用途分类":
            # 优先尝试结构化解析（JSON数组）；失败则回退原文
            parsed = self._parse_usage_items(field_value)
            if parsed:
                try:
                    return json.dumps(parsed, ensure_ascii=False)
                except Exception:
                    pass
            # 若原文至少包含用途相关关键词，保留
            if any(k in field_value for k in USAGE_KEYWORDS):
                return field_value
            return "文档未提及"

        elif field_name == "资金分配比例":
            # 解析所有百分比并标准化；附带合计校验信息
            percent_items = self._extract_all_percents(field_value)
            if percent_items:
                total = sum(p[1] for p in percent_items if p[1] is not None)
                text = "; ".join([f"{p[0]}:{p[1]}%" if p[1] is not None else p[0] for p in percent_items])
                # 合计提示（非强制）：仅供参考，不进行硬性通过/失败
                text += f"；合计约={round(total, 2)}%"
                return text
            # 若没有%但含“約/最多/不少於/區間”等描述，保留原文
            if re.search(r'(約|大約|最多|不多於|不少於|介乎|區間|区间)', field_value):
                return field_value
            return "文档未提及"

        return field_value

    # ========================= Helpers =========================

    @staticmethod
    def _squash_spaces(text: str) -> str:
        return re.sub(r'\s+', ' ', text).strip()

    @staticmethod
    def _ensure_sentence_tail(text: str) -> str:
        if text.endswith(('。', '；', '.', ';', '：', ':')):
            return text
        return text + '。'

    @staticmethod
    def _looks_like_title(text: str) -> bool:
        title_keywords = ['用途', '所得款項', '配售理由', '資金', '募資', '認購事項', '配售事項']
        return any(k in text for k in title_keywords) and len(text) <= 30

    @staticmethod
    def _looks_like_usage(text: str) -> bool:
        lowered = text
        return any(k in lowered for k in USAGE_KEYWORDS) and len(text) >= 20

    @staticmethod
    def _contains_amount(text: str) -> bool:
        for pat in AMOUNT_PATTERNS:
            if re.search(pat, text):
                return True
        return False

    @staticmethod
    def _clean_amount_text(text: str) -> str:
        # 仅做轻量标准化：合并空白、保留单位
        return re.sub(r'\s+', ' ', text).strip()

    # -------- Percent / Amount Extraction --------

    @staticmethod
    def _extract_all_amounts(text: str) -> List[Tuple[str, Optional[float], Optional[str]]]:
        """
        提取文本中的金额表述，返回[(原始片段, 数值(换算为港元单位的倍数), 原始单位)]。
        不做具体换算，仅返回数值与单位，避免误判。
        """
        results = []
        for pat in AMOUNT_PATTERNS:
            for m in re.finditer(pat, text):
                raw = m.group(0)
                val = m.group('val')
                unit = m.group('unit') or ''
                try:
                    num = float(val.replace(',', ''))
                except Exception:
                    num = None
                results.append((raw, num, unit))
        return results

    @staticmethod
    def _extract_all_percents(text: str) -> List[Tuple[str, Optional[float]]]:
        """
        提取文本中的百分比，返回[(原始片段, 数值%)]。
        """
        results = []
        for pat in PERCENT_PATTERNS:
            for m in re.finditer(pat, text):
                raw = m.group(0)
                val = m.group('val')
                try:
                    num = float(val)
                except Exception:
                    num = None
                results.append((raw, num))
        return results

    # -------- Usage Items Parsing --------

    def _parse_usage_items(self, text: str) -> List[Dict[str, Any]]:
        """
        将用途条目解析为结构化列表：
        [{ "用途": str, "比例%": float|None, "金额": str|None, "备注": str|None, "分類": str|None }]
        解析策略：
        - 以分号/顿号/换行/项目符号进行切分
        - 每条目中查找百分比与金额表达
        - 用关键词进行分类归一
        """
        # 初步切分
        parts = self._smart_split_items(text)
        items = []
        for part in parts:
            seg = self._squash_spaces(part)
            if len(seg) == 0:
                continue
            # 尝试抽取百分比与金额
            perc = self._extract_all_percents(seg)
            amts = self._extract_all_amounts(seg)
            pct_val = perc[0][1] if perc else None
            amt_str = amts[0][0] if amts else None

            # 用途短语：去掉明显的“約/最多”等修饰，保留关键
            usage = self._strip_leading_modifiers(seg)
            usage_cat = self._categorize_usage(usage)

            items.append({"用途": usage, "比例%": pct_val, "金额": amt_str, "備註": None, "分類": usage_cat})
        return items

    @staticmethod
    def _smart_split_items(text: str) -> List[str]:
        """
        智能切分用途条目：支持换行、分号、顿号、项目符号等。
        """
        # 替换常见项目符号为分号
        t = re.sub(r'[•●▪■□\-–—·]', ';', text)
        # 使用分号/换行/頓號切分
        parts = re.split(r'[；;\n、]', t)
        # 进一步按 (i)(ii)/(1)(2)/①② 切分
        tmp = []
        for p in parts:
            p2 = re.split(r'\(?[（]?[ivxIVX]+[）)]|\(?\d+[）)]|[①-⑩]', p)
            for x in p2:
                s = x.strip()
                if s:
                    tmp.append(s)
        return tmp

    @staticmethod
    def _strip_leading_modifiers(text: str) -> str:
        # 去掉“約/最多/不少於”等开头修饰，以获取更干净的用途短语
        text = re.sub(r'^(約|大約|最多|不多於|不少於|介乎)\s*', '', text)
        # 去掉比例/金额尾巴的冗余断句
        text = re.sub(r'(\d{1,3}(?:\.\d+)?\s*%)+$', '', text).strip()
        return text

    @staticmethod
    def _categorize_usage(usage: str) -> Optional[str]:
        """
        根据关键词将用途归一到预设分类名之一；若无法识别则返回None
        """
        for cat, aliases in CATEGORY_ALIASES.items():
            for a in aliases:
                if a in usage:
                    return cat
        return None
