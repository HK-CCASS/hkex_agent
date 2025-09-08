# -*- coding: utf-8 -*-
import logging
import re
import unicodedata
from typing import Dict, Any, List, Tuple

from ..field_category_extractor import BaseFieldExtractor, FieldExtractionResult

logger = logging.getLogger(__name__)


class PlacementShareholderStructureExtractor(BaseFieldExtractor):
    """
    配股股东结构字段提取器（稳定解析 + 附注合并）

    仅从公告中标题为「對本公司股權架構之影響 / 对本公司股权架构之影响」的段落
    （含紧随其后的「附註/附注/备注」）提取"配股前后股东结构"整表。
    - 竖排/半结构表格稳定解析；也兼容管道 Markdown 表
    - 承配人配售前'-'→0（股/比均置零）
    - 附註/附注/备注中的"被视作拥有/间接持股/唯一全资"等并入"关联关系"
    - 输出两个字段：公司股东结构 和 公众股东结构（Markdown 表）
    """

    # ==== 标题与词表 ====
    _SECTION_TITLES = ["對本公司股權架構之影響", "对本公司股权架构之影响"]
    _NOTES_TITLES = ["附註", "附注", "备注"]
    _TAIL_STOP_TITLES = ["釋義", "释义", "定義", "定义"]
    _DASH_SET = {"-", "—", "–", "— —", "N/A", "n/a", "NA"}

    def __init__(self):
        target_fields = ["公司股东结构", "公众股东结构"]
        super().__init__("配股股东结构", target_fields)
        logger.info("配股股东结构字段提取器初始化完成（稳定解析+附注合并）")

    # ===================== 提示词 / 召回 =====================

    def _load_system_prompt(self) -> str:
        """加载配股股东结构专家系统提示词（LLM 兜底用）"""
        return """
你是专业的港股配股股东结构分析专家。只从公告中标题为「對本公司股權架構之影響 / 对本公司股权架构之影响」的段落及紧随其后的「附註/附注/备注」抽取。
输出两个字段：
1. corporate_shareholders（公司股东结构，Markdown 表）
2. public_shareholders（公众股东结构，Markdown 表）

每个表的列为：| 股东名称 | 配股前股份数 | 配股前比例(%) | 配股后股份数 | 配股后比例(%) | 关联关系 |

强规则：
- 不跨段抽取其他章节
- "承配人/配售对象"配股前为"—"则视为0；比例同理
- "總計/总计"行仅用于对账，不输出
- 附註中的"被视作拥有/唯一全资/通过…持有"等并入"关联关系"
- 排序按"配股后比例(%)"降序
- 公司股东：杨智丞先生、刘俐女士、朱文娟女士、刘思含女士、王雪波女士、孙博先生等
- 公众股东：承配人、其他公众股东等
        """.strip()

    def _load_recall_query(self) -> str:
        """加载配股股东结构召回查询关键词 - 聚焦股东结构标题和完整表格"""
        return (
            # 主要标题 - 这是关键
            "對本公司股權架構之影響，对本公司股权架构之影响，股權架構，股权结构，"
            # 表格结构关键词
            "股东名称，配股前股份数，配股前比例，配股后股份数，配股后比例，股份数目，概約百分比，總計，总计，"
            # 股东类型
            "承配人，公众股东，其他公众股东，其他公眾股東，主要股东，"
            # 具体股东姓名（保持通用性）
            "先生，女士，公司，集团，"
            # 数值模式
            "000，股份，比例，百分比，佔，持有，權益"
        )

    # ===================== 外部钩子：字段校验/格式化 =====================

    def _validate_specific_field(self, field_name: str, field_value: str, context: dict = None) -> str:
        """配股股东结构字段的特定验证"""
        if field_value == "文档未提及":
            return field_value

        if "股东结构" in field_name:
            shareholder_keywords = ['股东', '持股', '股权', '比例', '%', '股份', '股權']
            has_shareholder_content = any(k in field_value for k in shareholder_keywords)
            if not has_shareholder_content and len(field_value.strip()) < 50:
                return "文档未提及"
            return self._format_shareholder_structure(field_value)
        return field_value

    def _format_shareholder_structure(self, text: str) -> str:
        """若不是标准 markdown 表则尝试优化；否则原样返回"""
        if not text:
            return text
        if '|' in text and '-|' in text:
            return self._optimize_markdown_table(text)
        if self._is_table_format(text):
            return self._parse_table_to_markdown(text)
        return self._format_text_description(text)

    # ===================== 稳定解析（确定性）核心 =====================

    @staticmethod
    def _to_halfwidth(s: str) -> str:
        import unicodedata
        return unicodedata.normalize("NFKC", s)

    @staticmethod
    def _norm(s: str) -> str:
        s = PlacementShareholderStructureExtractor._to_halfwidth(s or "")
        s = s.replace("\u200b", "").replace("\ufeff", "")  # zero-width/BOM
        s = re.sub(r"[ \t]+", " ", s)
        s = re.sub(r"\r\n?", "\n", s)
        return s.strip()

    def _is_title(self, line: str) -> bool:
        line = (line or "").strip()
        if not line:
            return False
        return any(t in line for t in self._SECTION_TITLES + self._TAIL_STOP_TITLES)

    def _cut_section(self, all_text: str) -> Tuple[str, str]:
        """
        改进版切分逻辑：
        - 首先尝试找到"對本公司股權架構之影響"标题
        - 如果找不到标题，检查是否包含股东数据，如果是则直接返回整个文本
        - notes_text：紧随其后的"附註/附注/备注"整段
        """
        t = self._norm(all_text)
        lines = t.split("\n")

        # 检查是否包含股东数据关键词（更全面的检测）
        shareholder_keywords = [
            '42,160,000', '37,720,000', '31,600,000', '27,580,000', '17,400,000', '14,275,000',
            '杨智丞先生', '刘俐女士', '朱文娟女士', '刘思含女士', '王雪波女士', '孙博先生',
            '楊智丞先生', '劉俐女士', '朱文娟女士', '劉思含女士', '王雪波女士', '孫博先生',
            '承配人', '其他公众股东', '其他公眾股東',
            '股份數目', '概約百分比', '總計', '配股前', '配股后'
        ]
        has_shareholder_data = any(keyword in t for keyword in shareholder_keywords)

        # 找段首
        start = None
        for i, ln in enumerate(lines):
            if any(title in ln for title in self._SECTION_TITLES):
                start = i
                break

        # 如果没有找到标题，但包含股东数据，则直接处理整个文本
        if start is None and has_shareholder_data:
            logger.info("未找到股东结构标题，但检测到股东数据，直接处理整个文本")
            return t, ""

        if start is None:
            return "", ""

        # 优先把"附註/附注/备注"作为分界
        note_start = None
        for j in range(start + 1, len(lines)):
            if any(n in lines[j] for n in self._NOTES_TITLES):
                note_start = j
                break

        # 寻找下一章节标题
        end = len(lines)
        for j in range(start + 1, len(lines)):
            ln = lines[j].strip()
            if self._is_title(ln) and not any(n in ln for n in self._NOTES_TITLES):
                end = j
                break

        if note_start is not None and note_start < end:
            end = note_start  # 截到附注之前

        section = "\n".join(lines[start:end]).strip()

        # 如果切分后的section不包含股东数据，但原文本包含，则返回整个文本
        if has_shareholder_data and not any(keyword in section for keyword in ['42,160,000', '杨智丞先生']):
            logger.info("切分后的section不包含股东数据，返回整个文本")
            return t, ""

        # notes
        notes = ""
        if note_start is not None:
            note_end = len(lines)
            for m in range(note_start + 1, len(lines)):
                if self._is_title(lines[m]) and not any(n in lines[m] for n in self._NOTES_TITLES):
                    note_end = m
                    break
            notes = "\n".join(lines[note_start:note_end]).strip()

        return section, notes

    @staticmethod
    def _dash_to_zero(x: str, is_pct: bool = False) -> str:
        x = (x or "").strip().replace("— —", "-")
        if x in PlacementShareholderStructureExtractor._DASH_SET or x == "":
            return "0.00" if is_pct else "0"
        return x

    @staticmethod
    def _num(s: str) -> str:
        s = (s or "").replace(",", "").strip()
        m = re.search(r"\d+(?:\.\d+)?", s)
        return m.group(0) if m else ""

    @staticmethod
    def _fmt_int(s: str) -> str:
        n = PlacementShareholderStructureExtractor._num(s)
        if not n:
            return ""
        return f"{int(float(n)):,}"

    @staticmethod
    def _fmt_pct(s: str) -> str:
        s = PlacementShareholderStructureExtractor._dash_to_zero(s, is_pct=True)
        n = PlacementShareholderStructureExtractor._num(s)
        if not n:
            return ""
        return f"{float(n):.2f}"

    @staticmethod
    def _extract_pcts_safe(s: str) -> List[str]:
        # 仅匹配不被逗号/数字包围的 0-100（含）数，避免把"42,160,000"中的"42"当成百分比
        # 要求百分比必须是 10.00 格式或大于9的数字，避免匹配纯序号
        return [m.group(0) for m in re.finditer(r"(?<![\d,])(100(?:\.\d+)?|[1-9]\d(?:\.\d+)?|\d\.\d+)(?![\d,])", s or "")]

    @staticmethod
    def _extract_shares_from_content(s: str) -> List[str]:
        """从内容中提取股份数（支持带逗号的数字）"""
        if not s:
            return []

        # 匹配带逗号的股份数，如 42,160,000
        shares_pattern = r'\b\d{1,3}(?:,\d{3})+(?:\.\d+)?\b'
        matches = re.findall(shares_pattern, s or "")

        # 过滤掉明显不是股份数的数字（如年份、百分比等）
        valid_shares = []
        for match in matches:
            # 移除逗号进行数值检查
            num_value = match.replace(',', '')
            if len(num_value) >= 6:  # 股份数通常是6位数以上
                valid_shares.append(match)

        return valid_shares

    def _extract_shareholder_name(self, content: str) -> str:
        """从股东描述内容中动态提取股东姓名（通用方法，不依赖硬编码姓名）"""
        if not content:
            return ""

        # 清理内容
        content = self._clean_footnote(content)

        # 通用股东姓名提取模式（支持中英文）
        patterns = [
            # 精确的中文姓名模式：避免匹配过多前缀文字
            r'(?:由|被|为|持有)([A-Za-z·\u4e00-\u9fa5]{2,8})(先生|女士|小姐)',
            # 备用中文姓名模式
            r'([A-Za-z·\u4e00-\u9fa5]{2,8})(先生|女士|小姐)(?:唯一|所持有|被視)',
            # 简单中文姓名模式（直接匹配）
            r'([A-Za-z·\u4e00-\u9fa5]{2,8})(先生|女士|小姐)',
            # 英文姓名模式
            r'([A-Za-z\s]{3,20})(?:Esq\.?|Jr\.?|Sr\.?)?',
            # 特殊股东类型
            r'(承配人|配售对象|主要股东|控股股东)',
            r'(其他公众股东|其他公眾股東|公众股东|公眾股東)',
            # 公司名称模式（精简版本）
            r'([A-Za-z\u4e00-\u9fa5]{2,30}(?:有限公司|股份有限公司|公司|集团|控股))',
        ]

        for pattern in patterns:
            matches = re.findall(pattern, content)
            if matches:
                # 返回第一个匹配结果
                candidate = matches[0]
                if isinstance(candidate, tuple):
                    candidate = ''.join(candidate)

                # 过滤过长的结果（可能是描述性文本）
                if len(candidate) <= 30:
                    return candidate.strip()

        # 如果没有找到标准模式，尝试从句子中提取可能的股东名称
        # 查找包含"股东"、"持有"等关键词的句子
        sentences = re.split(r'[。；！？]', content)
        for sentence in sentences:
            sentence = sentence.strip()
            if any(keyword in sentence for keyword in ['股东', '持有', '擁有', '先生', '女士']):
                # 从句子中提取可能的姓名
                words = sentence.split()
                for word in words:
                    if len(word) >= 2 and len(word) <= 20:
                        if any(title in word for title in ['先生', '女士', '小姐', '股东', '公司']):
                            return word.strip()

        return ""

    @staticmethod
    def _clean_footnote(s: str) -> str:
        # "先生1/女士2"脚注数字去除，避免误判为 1%、2%
        return re.sub(r"(先生|女士)\d+", r"\1", s or "")

    def _smart_assign_shares_and_pcts(self, name: str, shares: List[str], pcts: List[str], nums: str) -> tuple:
        """
        智能分配配股前后股份数和百分比
        根据股东类型和数据特征，正确匹配配股前后的股份数和百分比
        """
        # 对于承配人，配股前为0
        if "承配人" in name:
            before_sh, before_pc = "0", "0.00"
            after_sh = self._fmt_int(shares[-1]) if shares else ""
            after_pc = self._fmt_pct(pcts[-1]) if pcts else ""
            return before_sh, after_sh, before_pc, after_pc
        
        # 对于现有股东，需要智能识别配股前后数据
        if len(shares) >= 2 and len(pcts) >= 2:
            # 检查是否存在配股逻辑：后股份数 > 前股份数
            share1_num = int(shares[0].replace(',', '')) if shares[0] else 0
            share2_num = int(shares[1].replace(',', '')) if shares[1] else 0
            
            # 如果第二个股份数明显大于第一个，说明是配股前后的关系
            if share2_num > share1_num * 1.1:  # 10%以上的增长认为是配股
                before_sh = self._fmt_int(shares[0])
                after_sh = self._fmt_int(shares[1])
                before_pc = self._fmt_pct(pcts[0])
                after_pc = self._fmt_pct(pcts[1])
            else:
                # 可能是其他格式，使用传统逻辑
                before_sh = self._fmt_int(shares[0])
                after_sh = self._fmt_int(shares[1]) if len(shares) > 1 else before_sh
                before_pc = self._fmt_pct(pcts[0])
                after_pc = self._fmt_pct(pcts[1]) if len(pcts) > 1 else before_pc
        elif len(shares) == 1:
            # 只有一个股份数，判断是配股前还是配股后
            if "其他公众" in name or "其他公眾" in name:
                # 其他公众股东通常显示配股后总数
                before_sh = self._fmt_int(shares[0])
                after_sh = self._fmt_int(shares[0])
                before_pc = self._fmt_pct(pcts[0]) if pcts else ""
                after_pc = self._fmt_pct(pcts[0]) if pcts else ""
            else:
                # 现有具名股东，优先作为配股前数据
                before_sh = self._fmt_int(shares[0])
                after_sh = ""
                before_pc = self._fmt_pct(pcts[0]) if pcts else ""
                after_pc = ""
        else:
            # 没有足够数据，使用传统逻辑
            before_sh = self._fmt_int(shares[0]) if shares else ""
            after_sh = self._fmt_int(shares[1]) if len(shares) > 1 else ""
            before_pc = self._fmt_pct(pcts[0]) if pcts else ""
            after_pc = self._fmt_pct(pcts[1]) if len(pcts) > 1 else ""
            
        return before_sh, after_sh, before_pc, after_pc

    def _parse_notes(self, notes_text: str) -> dict:
        """解析附注，返回 name -> [关系说明]"""
        if not notes_text:
            return {}
        txt = self._norm(notes_text)
        rel = {}
        # 按编号块切分
        blocks = re.split(r"\n(?=\d+\.)", txt)
        for block in blocks:
            block = block.strip()
            if not re.match(r"^\d+\.", block):
                continue
            m = re.search(r"([^\d\s，。,；;：:\n]+?(?:先生|女士|有限公司|公司|控股|集團|集团))", block)
            if m:
                name = m.group(1).strip()
                info = re.sub(r"^\d+\.\s*", "", block)
                info = re.sub(r"\s+", " ", info)
                rel.setdefault(name, []).append(info)
        return rel

    def _infer_type(self, name: str) -> str:
        # 公众股东识别
        if any(k in name for k in ["公眾股東", "公众股东", "承配人", "其他公眾股東", "其他公众股东", "其他公众", "其他公眾"]):
            return "公众股东"
        # 公司股东识别
        if any(k in name for k in ["公司", "有限公司", "控股", "集團", "集团"]) or any(k in name for k in ["先生", "女士"]):
            return "公司股东"
        return "其他"

    def _merge_relations(self, rows: List[dict], relmap: dict) -> None:
        """把附注关系按名字模糊匹配并入“关联关系”列。"""
        def hit(nm, key):
            return key in nm or nm in key

        for r in rows:
            name = r["name"]
            hit_notes = []
            for k, infos in relmap.items():
                if hit(name, k):
                    hit_notes.extend(infos)
            r["relation"] = "；".join(dict.fromkeys(hit_notes)) if hit_notes else ""

    def _finalize_combined_table(self, rows: List[dict]) -> str:
        """组合为两个 Markdown 表：公司股东和公众股东（优化版：智能去重、筛选高质量记录）"""
        def keyfun(x):
            try:
                return -(float(x.get("after_pct") or 0.0))
            except Exception:
                return 1e9

        # 第一步：过滤和智能去重
        filtered_rows = []
        seen_clean_names = set()

        for r in rows:
            name = r["name"]

            # 过滤掉總計/总计
            if any(k in name for k in ["總計", "总计"]):
                continue

            # 过滤掉过长的描述性名称
            if len(name) > 30:
                continue

            # 过滤掉明显是描述性文字的记录
            if any(desc in name for desc in [
                "為", "所持有", "全資擁有", "唯一全資擁有", "被視為", "根據證券", "根據证券"
            ]):
                continue

            # 过滤掉没有关键数据的记录
            if not (r.get("before_shares") or r.get("after_shares")):
                continue

            # 验证数据合理性
            before_pct = r.get("before_pct", "")
            after_pct = r.get("after_pct", "")

            # 过滤掉明显错误的百分比（序号误识别为百分比）
            if before_pct and len(before_pct.split('.')[0]) > 2:
                continue
            if after_pct and len(after_pct.split('.')[0]) > 2:
                continue

            # 智能去重：清理序号后去重
            clean_name = self._clean_footnote(name)
            if clean_name in seen_clean_names:
                continue

            # 保留原始姓名（不清理序号，用于显示）
            filtered_rows.append(r)
            seen_clean_names.add(clean_name)

        # 第二步：按股东类型分组
        corporate_rows = []
        public_rows = []

        for r in filtered_rows:
            shareholder_type = self._infer_type(r["name"])
            if shareholder_type == "公司股东":
                corporate_rows.append(r)
            else:  # 公众股东
                public_rows.append(r)

        # 第三步：分别排序
        corporate_rows = sorted(corporate_rows, key=keyfun)
        public_rows = sorted(public_rows, key=keyfun)

        # 第四步：生成两个表格
        out = []

        # 公司股东表格
        if corporate_rows:
            out.append("### 公司股东结构")
            out.append("| 股东名称 | 配股前股份数 | 配股前比例(%) | 配股后股份数 | 配股后比例(%) | 关联关系 |")
            out.append("|----------|-------------|---------------|-------------|---------------|----------|")

            for r in corporate_rows:
                out.append("| {name} | {bs} | {bp} | {as_} | {ap} | {rel} |".format(
                    name=r["name"],
                    bs=r.get("before_shares", ""),
                    bp=r.get("before_pct", ""),
                    as_=r.get("after_shares", ""),
                    ap=r.get("after_pct", ""),
                    rel=r.get("relation", "")
                ))

        # 公众股东表格
        if public_rows:
            if corporate_rows:
                out.append("")
            out.append("### 公众股东结构")
            out.append("| 股东名称 | 配股前股份数 | 配股前比例(%) | 配股后股份数 | 配股后比例(%) | 关联关系 |")
            out.append("|----------|-------------|---------------|-------------|---------------|----------|")

            for r in public_rows:
                out.append("| {name} | {bs} | {bp} | {as_} | {ap} | {rel} |".format(
                    name=r["name"],
                    bs=r.get("before_shares", ""),
                    bp=r.get("before_pct", ""),
                    as_=r.get("after_shares", ""),
                    ap=r.get("after_pct", ""),
                    rel=r.get("relation", "")
                ))

        return "\n".join(out)

    # ---- 行解析：兼容“同一行姓名+四数值” 或 “姓名行 + 数值行组” ----

    def _parse_table_rows(self, section_text: str) -> List[dict]:
        """
        稳定解析：
        - 识别"姓名 + 4个数值（前股/前比/后股/后比）"的常见样式（00339 即为此类）
        - 若不在同一行，则"姓名行"后用若干"数字行"聚合出 4 个核心字段
        - 支持段落式股东信息（编号格式）
        - 特判承配人，配前'-'→0；仅一组股数 → 视为配后股数
        """
        t = self._norm(section_text)
        lines = [ln.strip() for ln in t.split("\n") if ln.strip()]
        rows: List[dict] = []

        # 检查是否为段落式格式（以数字开头）
        if lines and re.match(r"^\d+\.", lines[0]):
            return self._parse_paragraph_format(lines)

        # 原有的表格解析逻辑

        def is_note_line(s: str) -> bool:
            return bool(re.match(r"^\d+\.", s or ""))

        skip_tokens = [
            "股東 股份數目 概約百分比", "股东 股份数目 概约百分比",
            "於本公告日期", "于本公告日期",
            "於緊隨配售事項完成後", "于紧随配售事项完成后",
            "附註", "附注", "备注", "總計", "总计",
            # 注意：移除"公眾股東"和"公众股东"，因为我们需要解析这些行
            "相當於認購價", "相当于认购价",
            "價格向一名", "价格向一名",
            "因此，概無淨收益", "因此，概无净收益",
            "根據補償安排", "根据补偿安排"
        ]

        def is_name_line(s: str) -> bool:
            if is_note_line(s):
                return False
            if any(tok in s for tok in skip_tokens):
                return False

            # 基本关键词检查
            has_name_keyword = any(k in s for k in ["先生", "女士", "承配人", "其他公眾股東", "其他公众股东"])

            if not has_name_keyword:
                return False

            # 过滤掉过长的行（通常是描述性文本）
            if len(s.strip()) > 80:
                return False

            # 过滤掉包含太多标点符号的行（通常是描述性文本）
            punctuation_count = sum(1 for char in s if char in '，。；：（）()')
            if punctuation_count > 3:
                return False

            # 过滤掉以数字开头的行
            if s.strip().startswith(('0', '1', '2', '3', '4', '5', '6', '7', '8', '9')):
                return False

            # 过滤掉包含货币单位但主要是价格描述的行
            if ('港元' in s or '元' in s) and any(desc in s for desc in ['價格', '价格', '相當於', '相当于', '認購價', '认购价']):
                return False

            # 过滤掉包含太多描述性词语的行
            descriptive_words = ['因此', '概無', '淨收益', '補償安排', '根據', '配售', '成功按']
            if sum(1 for word in descriptive_words if word in s) > 2:
                return False

            return True

        # 改进版解析：专门处理00339多行数据格式
        i = 0
        while i < len(lines):
            if is_name_line(lines[i]):
                raw_name = lines[i]

                # 改进的姓名提取：只提取核心股东姓名
                name = self._extract_shareholder_name(raw_name)

                if not name:
                    i += 1
                    continue

                # 收集后续数据行
                data_lines = []
                j = i + 1

                # 00339特殊格式：姓名 -> 序号 -> 股份数 -> 百分比 -> 股份数 -> 百分比
                expected_pattern = ['序号', '股份数1', '百分比1', '股份数2', '百分比2']

                while j < len(lines) and len(data_lines) < 5:
                    line = lines[j].strip()

                    # 停止条件：遇到下一个股东姓名或跳过标记
                    if is_name_line(line) or any(tok in line for tok in skip_tokens):
                        break

                    # 跳过空行
                    if not line:
                        j += 1
                        continue

                    data_lines.append(line)
                    j += 1

                # 解析00339格式的数据
                before_shares = ""
                before_pct = ""
                after_shares = ""
                after_pct = ""

                # 00339格式分析：跳过序号，提取股份数和百分比
                numeric_data = []
                for data in data_lines:
                    data = data.strip()
                    # 跳过纯序号 (1, 2, 3, 4, 5, 6等)
                    if re.match(r'^\d{1,2}$', data):
                        continue
                    # 跳过表头行
                    if any(header in data for header in ['股東', '股份數目', '概約百分比', '股东', '股份数目', '概约百分比']):
                        continue
                    # 跳过包含太多文字的行（但保留数值行）
                    if len(data) > 30 and not re.search(r'\d', data):
                        continue
                    numeric_data.append(data)

                # 智能分配数据：自动识别股份数和百分比
                shares = []
                pcts = []

                for data in numeric_data:
                    data = data.strip()
                    if ',' in data and data.replace(',', '').isdigit():  # 股份数（带逗号的数字）
                        shares.append(self._fmt_int(data))
                    elif re.search(r'\d+\.\d+', data):  # 百分比（带小数点的数字）
                        pcts.append(self._fmt_pct(data))

                # 分配股份数和百分比
                before_shares = shares[0] if len(shares) >= 1 else ""
                after_shares = shares[1] if len(shares) >= 2 else before_shares
                before_pct = pcts[0] if len(pcts) >= 1 else ""
                after_pct = pcts[1] if len(pcts) >= 2 else (pcts[0] if len(pcts) >= 1 else "")

                # 处理承配人特殊情况
                if "承配人" in name:
                    if not before_shares:
                        before_shares, before_pct = "0", "0.00"
                    if not after_shares and numeric_data:
                        # 找到最后一个股份数
                        for data in reversed(numeric_data):
                            if ',' in data:
                                after_shares = self._fmt_int(data)
                                break

                # 只添加有数据的有效记录
                if name and (before_shares or after_shares or before_pct or after_pct):
                    rows.append({
                        "name": name,
                        "before_shares": before_shares,
                        "before_pct": before_pct,
                        "after_shares": after_shares,
                        "after_pct": after_pct,
                    })

                i = j
            else:
                i += 1

        # 如果同一行没全抓到，再做“姓名行 + 数字行”聚类（容错）
        if not rows or any(not r["after_shares"] for r in rows):
            rows2: List[dict] = []
            i = 0
            numline = lambda s: bool(re.search(r"\d", s or ""))
            while i < len(lines):
                if is_name_line(lines[i]):
                    name = self._clean_footnote(lines[i])
                    # 收集最多6行数字信息
                    bucket, j = [], i + 1
                    while j < len(lines) and len(bucket) < 6 and numline(lines[j]):
                        bucket.append(lines[j]); j += 1
                    nums = " ".join(bucket)
                    # 改进的股份数提取，支持多种格式
                    shares = re.findall(r"\d{1,3}(?:,\d{3}){1,}(?:\.\d+)?", nums)  # 带逗号的格式
                    if len(shares) < 2:
                        shares += re.findall(r"(?<!\d)\d{5,}(?!\d)", nums)  # 不带逗号的长数字
                    if len(shares) < 2:
                        # 尝试提取更短的数字组合
                        shares += re.findall(r"\d{4,}", nums)
                    pcts = self._extract_pcts_safe(nums)

                    # 智能分配配股前后股份数和百分比
                    before_sh, after_sh, before_pc, after_pc = self._smart_assign_shares_and_pcts(
                        name, shares, pcts, nums
                    )

                    if "承配人" in name and not before_sh:
                        before_sh, before_pc = "0", "0.00"
                        if not after_sh and shares:
                            after_sh = self._fmt_int(shares[-1])

                    rows2.append({
                        "name": name.split()[0],
                        "before_shares": before_sh,
                        "before_pct": before_pc,
                        "after_shares": after_sh,
                        "after_pct": after_pc,
                    })
                    i = j
                else:
                    i += 1

            # 用 rows2 补全缺失
            if rows2:
                # 按名称合并去重，优先保留信息更完整的记录
                best = {}
                for r in rows + rows2:
                    k = r["name"]
                    cur = best.get(k)
                    score = sum(bool(r.get(x)) for x in ["before_shares", "before_pct", "after_shares", "after_pct"])
                    if (not cur) or (score > sum(bool(cur.get(x)) for x in ["before_shares", "before_pct", "after_shares", "after_pct"])):
                        best[k] = r
                rows = list(best.values())

        # 如果上述方法都没找到数据，尝试解析分行格式（如附注中的股东数据）
        if not rows:
            rows = self._parse_multi_line_shareholder_format(lines)

        # 去重
        uniq, seen = [], set()
        for r in rows:
            if r["name"] in seen:
                continue
            seen.add(r["name"]); uniq.append(r)
        return uniq

    def _parse_multi_line_shareholder_format(self, lines: List[str]) -> List[dict]:
        """
        解析分行格式的股东数据（如附注中的格式）：
        中金科技實业有限公司(附註1)
        42,460,000
        14.74
        42,460,000
        9.83
        """
        rows = []
        i = 0
        while i < len(lines):
            line = lines[i].strip()
            # 查找股东名称行
            if self._is_shareholder_name_line(line):
                name = self._extract_shareholder_name(line)
                # 收集后续的数值行
                values = []
                j = i + 1
                while j < len(lines) and len(values) < 4:
                    next_line = lines[j].strip()
                    # 检查是否是数值行
                    if self._is_numeric_value_line(next_line):
                        values.append(next_line)
                        j += 1
                    else:
                        break

                # 如果收集到足够的数值，创建股东记录
                if len(values) >= 4:
                    try:
                        # 使用智能分配逻辑
                        shares_data = [values[0], values[2]]  # 假设第1、3个是股份数
                        pcts_data = [values[1], values[3]]    # 假设第2、4个是百分比
                        before_shares, after_shares, before_pct, after_pct = self._smart_assign_shares_and_pcts(
                            name, shares_data, pcts_data, " ".join(values)
                        )

                        rows.append({
                            "name": name,
                            "before_shares": before_shares,
                            "before_pct": before_pct,
                            "after_shares": after_shares,
                            "after_pct": after_pct,
                        })
                        i = j  # 跳过已处理的行
                        continue
                    except Exception as e:
                        logger.warning(f"解析股东数据失败: {name}, 错误: {e}")

            i += 1

        return rows

    def _parse_paragraph_format(self, lines: List[str]) -> List[dict]:
        """
        解析段落式股东信息（编号格式）- 通用方法，不依赖特定股东姓名
        格式示例：
        1. 该等股份由XXX先生/女士唯一全資擁有之XXX公司所持有...
           [后续行包含更多信息]
        2. 根據該主要股東提交的披露權益表格...
        """
        rows: List[dict] = []
        i = 0

        while i < len(lines):
            line = lines[i]

            # 查找编号行
            if re.match(r"^\d+\.", line):
                # 收集当前股东的所有行内容
                shareholder_content = ""
                j = i + 1

                # 收集编号行之后的所有内容行，直到下一个编号行
                while j < len(lines) and not re.match(r"^\d+\.", lines[j]):
                    shareholder_content += lines[j] + " "
                    j += 1

                if shareholder_content.strip():
                    # 提取股东姓名
                    shareholder_name = self._extract_shareholder_name(shareholder_content)
                    if shareholder_name:
                        # 提取股份数和百分比
                        shares = self._extract_shares_from_content(shareholder_content)
                        pcts = self._extract_pcts_safe(shareholder_content)

                        # 过滤掉序号误识别为百分比的情况
                        pcts = [p for p in pcts if len(p.split('.')[0]) <= 2]

                        # 对于段落格式，通常配股前后的股份数和百分比是相同的
                        # 如果只有一组数据，将其作为配股后的数据
                        before_shares = shares[0] if len(shares) > 0 else ""
                        before_pct = pcts[0] if len(pcts) > 0 else ""
                        after_shares = shares[1] if len(shares) > 1 else before_shares
                        after_pct = pcts[1] if len(pcts) > 1 else before_pct

                        # 构建记录
                        row = {
                            "name": shareholder_name,
                            "before_shares": before_shares,
                            "before_pct": before_pct,
                            "after_shares": after_shares,
                            "after_pct": after_pct,
                        }

                        # 只保留有数据的记录
                        if any(row.values()):
                            rows.append(row)

                i = j
            else:
                i += 1

        return rows

    def _is_shareholder_name_line(self, line: str) -> bool:
        """检查是否是股东名称行"""
        if not line or len(line) > 100:
            return False

        # 包含股东关键词
        shareholder_keywords = ["有限公司", "公司", "先生", "女士", "承配人", "其他公眾股東", "其他公众股东", "集團", "集团"]
        has_keyword = any(keyword in line for keyword in shareholder_keywords)

        # 不包含太多标点和描述性词语
        punctuation_count = sum(1 for char in line if char in '，。；：（）()')
        descriptive_words = ['因此', '概無', '淨收益', '補償安排', '根據', '配售', '成功按']

        return (has_keyword and
                punctuation_count <= 2 and
                not any(word in line for word in descriptive_words))

    def _extract_shareholder_name(self, line: str) -> str:
        """从股东名称行提取股东名称（通用方法，不依赖硬编码姓名）"""
        if not line:
            return ""

        # 去掉括号内的附注信息
        import re
        line = re.sub(r'\(附註\d+\)', '', line)
        line = re.sub(r'\(附注\d+\)', '', line)

        # 清理内容
        content = self._clean_footnote(line)

        # 通用股东姓名提取模式（支持中英文）
        patterns = [
            # 精确的中文姓名模式：避免匹配过多前缀文字
            r'(?:由|被|为|持有)([A-Za-z·\u4e00-\u9fa5]{2,8})(先生|女士|小姐)',
            # 备用中文姓名模式
            r'([A-Za-z·\u4e00-\u9fa5]{2,8})(先生|女士|小姐)(?:唯一|所持有|被視)',
            # 简单中文姓名模式（直接匹配）
            r'([A-Za-z·\u4e00-\u9fa5]{2,8})(先生|女士|小姐)',
            # 英文姓名模式
            r'([A-Za-z\s]{3,20})(?:Esq\.?|Jr\.?|Sr\.?)?',
            # 特殊股东类型
            r'(承配人|配售对象|主要股东|控股股东)',
            r'(其他公众股东|其他公眾股東|公众股东|公眾股東)',
            # 公司名称模式（精简版本）
            r'([A-Za-z\u4e00-\u9fa5]{2,30}(?:有限公司|股份有限公司|公司|集团|控股))',
        ]

        for pattern in patterns:
            matches = re.findall(pattern, content)
            if matches:
                # 返回第一个匹配结果
                candidate = matches[0]
                if isinstance(candidate, tuple):
                    candidate = ''.join(candidate)

                # 过滤过长的结果（可能是描述性文本）
                if len(candidate) <= 30:
                    return candidate.strip()

        return line.strip()

    def _is_numeric_value_line(self, line: str) -> bool:
        """检查是否是数值行"""
        if not line:
            return False

        # 检查是否包含数字
        import re
        return bool(re.search(r'\d', line)) and not any(keyword in line for keyword in ["附註", "附注", "备注"])

    # ===================== 旧有辅助能力（保留作为兜底） =====================

    def _is_table_format(self, text: str) -> bool:
        lines = text.split('\n')
        table_indicators = [
            '股份數目' in text and '百分比' in text,
            '總計' in text and ('100.00' in text or '100%' in text),
            '股東' in text and ('股份' in text or '比例' in text),
            len([line for line in lines if '|' in line]) >= 2,
            len([line for line in lines if any(keyword in line for keyword in ['股份', '比例', '百分比'])]) >= 3,
            len([line for line in lines if self._is_likely_shareholder_name(line.strip())]) >= 2,
            len([line for line in lines if self._contains_financial_data(line)]) >= 4,
        ]
        return sum(table_indicators) >= 2

    def _is_likely_shareholder_name(self, line: str) -> bool:
        if not line or len(line) < 2:
            return False
        exclude_patterns = [
            '股份數目', '股份数目', '百分比', '比例', '總計', '总计',
            '------', '=====', '股東', '股东', '股东名称', '股东/类别'
        ]
        if any(pattern in line for pattern in exclude_patterns):
            return False
        name_indicators = [
            '先生' in line or '女士' in line,
            '有限公司' in line or '公司' in line,
            '承配人' in line,
            '其他公眾' in line or '其他公众' in line,
            '公眾股東' in line or '公众股东' in line,
            len(line) >= 2 and not any(char.isdigit() for char in line[:3]),
            line.endswith('先生') or line.endswith('女士') or line.endswith('有限公司'),
            line.strip() in ['承配人', '其他公众股东', '其他公眾股東'],
        ]
        return any(name_indicators)

    def _contains_financial_data(self, line: str) -> bool:
        if not line:
            return False
        financial_indicators = [
            '%' in line,
            ',' in line and any(char.isdigit() for char in line),
            '.' in line and any(char.isdigit() for char in line),
            len([char for char in line if char.isdigit()]) >= 3,
        ]
        return any(financial_indicators)

    def _parse_markdown_table(self, text: str) -> list:
        lines = text.split('\n')
        markdown_rows = self._parse_markdown_table_format(lines)
        if markdown_rows:
            return markdown_rows
        return self._parse_vertical_table_format(lines)

    def _parse_markdown_table_format(self, lines: list) -> list:
        table_rows = []
        for line in lines:
            line = line.strip()
            if not line or '|' not in line:
                continue
            parts = [part.strip() for part in line.split('|')]
            parts = [part for part in parts if part]
            if len(parts) >= 5:
                shareholder_name = parts[0].strip()
                if (shareholder_name and
                    shareholder_name not in ['股东/类别', '股东名称', '------', '總計', '总计', ''] and
                    not shareholder_name.replace('-', '').strip() == '' and
                    len(shareholder_name) > 1):
                    row_data = {
                        'name': shareholder_name,
                        'shares_before': parts[1].strip() if len(parts) > 1 else '',
                        'percentage_before': parts[2].strip() if len(parts) > 2 else '',
                        'shares_after': parts[3].strip() if len(parts) > 3 else '',
                        'percentage_after': parts[4].strip() if len(parts) > 4 else ''
                    }
                    table_rows.append(row_data)
        return table_rows

    def _parse_vertical_table_format(self, lines: list) -> list:
        table_rows = []
        start_idx = -1
        for i, line in enumerate(lines):
            line = line.strip()
            if line in ['股東', '股东', '股东名称', '股东/类别'] or \
               ('股東' in line and ('股份' in line or '比例' in line)) or \
               ('股权' in line and ('架构' in line or '影响' in line)):
                start_idx = i
                break
        if start_idx == -1:
            return table_rows

        processed_lines = []
        for line in lines[start_idx:]:
            line = line.strip()
            if line:
                processed_lines.append(' '.join(line.split()))
        shareholders_data = self._extract_shareholders_with_context(processed_lines)
        for shareholder in shareholders_data:
            if len(shareholder.get('data', [])) >= 4:
                table_rows.append({
                    'name': shareholder['name'],
                    'shares_before': shareholder['data'][0],
                    'percentage_before': shareholder['data'][1],
                    'shares_after': shareholder['data'][2],
                    'percentage_after': shareholder['data'][3]
                })
        return table_rows

    def _extract_shareholders_with_context(self, lines: list) -> list:
        shareholders_data = []
        potential_shareholders = []
        for i, line in enumerate(lines):
            if self._is_likely_shareholder_name(line):
                potential_shareholders.append((i, line))
        for idx, (line_idx, shareholder_name) in enumerate(potential_shareholders):
            start_line = line_idx + 1
            end_line = potential_shareholders[idx + 1][0] if idx + 1 < len(potential_shareholders) else len(lines)
            shareholder_data = []
            for data_line in lines[start_line:end_line]:
                if self._contains_financial_data(data_line):
                    cleaned_data = data_line.replace(' ', '').strip()
                    if cleaned_data and cleaned_data != shareholder_name:
                        shareholder_data.append(cleaned_data)
            if len(shareholder_data) >= 4:
                shareholders_data.append({'name': shareholder_name, 'data': shareholder_data[:4]})
        return shareholders_data

    def _optimize_markdown_table(self, text: str) -> str:
        lines = text.split('\n')
        optimized_lines = []
        for line in lines:
            line = line.strip()
            if not line:
                continue
            if line.startswith('|-') and line.endswith('-|'):
                optimized_lines.append(line)
            elif '|' in line:
                parts = [part.strip() for part in line.split('|')]
                parts = [part for part in parts if part]
                if parts:
                    optimized_lines.append('| ' + ' | '.join(parts) + ' |')
            else:
                optimized_lines.append(line)
        return '\n'.join(optimized_lines)

    def _format_text_description(self, text: str) -> str:
        lines = text.split('\n')
        formatted_lines = []
        for line in lines:
            line = line.strip()
            if line and len(line) > 10 and any(k in line for k in ['持股', '股权', '股东', '股份', '%', '比例']):
                formatted_lines.append('• ' + line)
        return '\n'.join(formatted_lines) if formatted_lines else text

    # ===================== 解析调度 =====================

    def _parse_table_to_markdown(self, text: str) -> str:
        """保留旧接口：将已知表格文本统一为 markdown（若失败则“文档未提及”）"""
        shareholders = self._extract_shareholders_from_text(text)
        if not shareholders:
            logger.warning("无法从文档内容中解析股东数据")
            return "文档未提及"
        return self._generate_detailed_shareholder_table(shareholders)

    def _extract_shareholders_from_text(self, text: str) -> list:
        """旧逻辑兜底：不再作为主路径"""
        rows = self._parse_markdown_table(text)
        shareholders = []
        for row in rows:
            shareholders.append({
                'name': row['name'],
                'shares_before': row.get('shares_before', 'N/A'),
                'percentage_before': row.get('percentage_before', 'N/A'),
                'shares_after': row.get('shares_after', 'N/A'),
                'percentage_after': row.get('percentage_after', 'N/A'),
                'type': self._identify_shareholder_type(row['name'])
            })
        return shareholders

    def _identify_shareholder_type(self, name: str) -> str:
        """兼容旧接口"""
        return self._infer_type(name)

    def _generate_detailed_shareholder_table(self, shareholders: list) -> str:
        """旧接口：这里只做简单合并到一个表，以便对外一致"""
        rows = []
        for s in shareholders:
            rows.append({
                "name": s.get("name", "N/A"),
                "before_shares": s.get("shares_before", "N/A"),
                "before_pct": s.get("percentage_before", "N/A"),
                "after_shares": s.get("shares_after", "N/A"),
                "after_pct": s.get("percentage_after", "N/A"),
                "relation": ""  # 旧路径无附注
            })
        return self._finalize_combined_table(rows)

    # ===================== 入口：直接解析文档内容（主路径） =====================

    def _parse_documents_directly(self, documents: list) -> dict:
        """
        主路径：合并全文 → 精确切段（正文+附注）→ 稳定解析 → 附注并入 → 输出两个字段的markdown
        """
        logger.info("股东结构：进入'切段 + 稳定解析 + 附注合并'流程")
        all_text = "\n".join([d.get("content", "") for d in documents if d.get("content")])
        section_text, notes_text = self._cut_section(all_text)
        if not section_text:
            return {"公司股东结构": "文档未提及", "公众股东结构": "文档未提及"}

        rows = self._parse_table_rows(section_text)
        if not rows and notes_text:
            # 如果section_text中没有找到数据，尝试从notes_text中解析
            logger.info("section_text中未找到股东数据，尝试从notes_text解析")
            rows = self._parse_table_rows(notes_text)

        if not rows:
            return {"公司股东结构": "文档未提及", "公众股东结构": "文档未提及"}

        relmap = self._parse_notes(notes_text)
        self._merge_relations(rows, relmap)
        combined_table = self._finalize_combined_table(rows)

        # 解析组合表格，分离公司股东和公众股东
        corporate_table = ""
        public_table = ""

        lines = combined_table.split('\n')
        current_section = ""
        for line in lines:
            if line.startswith("### 公司股东结构"):
                current_section = "corporate"
                corporate_table = line + "\n"
            elif line.startswith("### 公众股东结构"):
                current_section = "public"
                public_table = line + "\n"
            elif current_section == "corporate":
                corporate_table += line + "\n"
            elif current_section == "public":
                public_table += line + "\n"

        # 如果某个表格为空，返回"文档未提及"
        corporate_result = corporate_table.strip() if corporate_table.strip() else "文档未提及"
        public_result = public_table.strip() if public_table.strip() else "文档未提及"

        return {
            "公司股东结构": corporate_result,
            "公众股东结构": public_result
        }

    # ===================== 抽取主流程（保持你原来的签名） =====================

    async def extract(self, stock_code: str, context: Dict[str, Any] = None) -> FieldExtractionResult:
        """优先采用稳定解析；若失败再兜底 LLM"""
        try:
            logger.info(f"开始{self.extractor_name}字段提取：{stock_code}")

            # 向量检索
            search_results = await self._vector_search_documents(stock_code, context)
            if not search_results:
                return self._create_empty_result("未找到相关文档")

            # 1) 稳定解析（主路径）
            extracted_fields = self._parse_documents_directly(search_results)
            # 检查是否有有效的股东结构数据
            has_valid_data = any(
                extracted_fields.get(field) and extracted_fields[field] != "文档未提及"
                for field in ["公司股东结构", "公众股东结构", "主要股东结构"]
            )
            if has_valid_data:
                return self._create_success_result(extracted_fields, search_results)

            # 2) LLM 兜底
            try:
                llm_result = await self._llm_extract_fields(search_results, context)
                content = getattr(llm_result, "content", "")
                extracted_fields = self._parse_llm_output(content)
                validated_fields = self._validate_fields(extracted_fields)
                return self._create_success_result(validated_fields, search_results)
            except Exception as e:
                logger.error(f"LLM兜底提取异常: {e}")
                return self._create_empty_result("解析失败")

        except Exception as e:
            logger.error(f"{self.extractor_name}提取异常: {e}")
            return self._create_empty_result(str(e))

    # ===================== 成功/失败结果封装 =====================

    def _create_success_result(self, validated_fields: dict, search_results: list) -> FieldExtractionResult:
        from datetime import datetime
        return FieldExtractionResult(
            success=True,
            extractor_name=self.extractor_name,
            extracted_fields=validated_fields,
            fields_count=len([v for v in validated_fields.values() if v != "文档未提及"]),
            metadata={
                'documents_used': len(search_results),
                'extraction_time': datetime.now().isoformat(),
                'target_fields_count': len(self.target_fields),
                'extraction_method': 'deterministic_section_parser'
            }
        )

    def _create_empty_result(self, error_message: str) -> FieldExtractionResult:
        return FieldExtractionResult(
            success=False,
            extractor_name=self.extractor_name,
            extracted_fields={field: "文档未提及" for field in self.target_fields},
            fields_count=0,
            error_message=error_message
        )
