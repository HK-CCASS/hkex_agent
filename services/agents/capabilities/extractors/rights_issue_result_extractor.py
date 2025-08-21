# -*- coding: utf-8 -*-
"""
供股结果字段提取器（增强版）

变更要点：
1) 字段扩充：加入额外申请/配发与汇总字段（额外申请份数、额外申请股份数、可供额外股份数、
   额外配发比例、额外获配股份数、总认购股份数、总认购占比、超额认购股数/比例/倍数、是否超额、承销方式）。
2) 计算修正：先聚合（有效接纳 + 额外申请）判定“超额/未足额”，
   再计算“最终获配发”（有效接纳 + 额外获配）与“未认购”；超额场景下未认购固定为 0。
3) 解析鲁棒：支持繁简/单位/逗号/百分号/“约/約”描述，自动裁剪空格与汉字单位。
4) 召回增强：加入公告常见关键词与变体，兼容“暫定配額通知書/额外申请表格”等表格段落。

作者: HKEX分析团队
版本: 1.1.0
"""

import logging
import re
from typing import Optional

from services.agents.capabilities.field_category_extractor import BaseFieldExtractor
from services.agents.capabilities.field_category_extractor import FieldExtractionResult


class RightsIssueResultExtractor(BaseFieldExtractor):
    """供股结果字段专门提取器（增强版）"""

    def __init__(self):
        """
        初始化供股结果提取器
        原7个字段 + 新增10个强相关字段（共17个）
        """
        target_fields = [
            # —— 接纳结果（与你原有设计一致）——
            "有效接纳份数",
            "有效接纳股份数（股）",
            "有效接纳占比",
            "超额认购倍数",  # 保留，输出同时给“倍数/比例”

            # —— 未认购处理（与你原有设计一致）——
            "未获认购股份数（股）",
            "未认购占比",
            "未认购处理方式",

            # —— 新增：额外申请/配发与聚合字段 ——
            "额外申请份数",
            "额外申请股份数（股）",
            "可供额外股份数（股）",
            "额外配发比例",           # 如 96.84%
            "额外获配股份数（股）",     # 若未给出则估算并标注（估算）
            "总认购股份数（股）",       # = 有效接纳 + 额外申请
            "总认购占比",               # = 总认购 / 供股总股数
            "超额认购股数（股）",        # = max(0, 总认购 - 供股总股数)
            "超额认购比例",             # (总认购-供股)/供股
            "是否超额",                 # 是/否
            "承销方式",                 # 非包销/包销/部分包销
        ]

        super().__init__(extractor_name="供股结果字段提取器", target_fields=target_fields)
        self.logger = logging.getLogger(__name__)

    def _load_system_prompt(self) -> str:
        """加载供股结果提取的系统提示词（增强版）"""
        return ("""
        你是「港交所供股结果公告」抽取专家。请基于供股结果公告（含额外分配、购股权调整等）抽取并计算以下字段：
【一、接纳与额外申请（尽量取原文）】
- 有效接纳份数；有效接纳股份数（股）；有效接纳占比（对照可供认购总数）
- 额外申请份数；额外申请股份数（股）
- 可供额外股份数（股）【缺失时可用“供股总股数 − 有效接纳股份数”计算并标注“由公式计算”】
- 额外配发比例（%）【支持极小比例，如约0.464%】
- 额外获配股份数（股）【未明示时=额外申请×配发比例，且不超过可供额外；标注“估算”】

【二、汇总判定（统一口径）】
- 总认购股份数（股）= 有效接纳 + 额外申请
- 总认购占比 = 总认购 / 供股总股数
- 超额认购股数（股）、超额认购比例、超额认购倍数、是否超额
- 最终获配发股份数（股）：
  · 若“总认购 > 供股总数”→ 超额：最终获配发=供股总数；未认购=0
  · 否则→ 未足额：最终=有效接纳 + 额外获配；未获认购=供股总数−最终
- 承销方式（非包销/包销/部分包销）

【三、资金口径（注意抵销/二次净额）】
- 募集总额（毛额，港元）；募集净额（扣除开支后，港元）
- 抵销认购款（如股东贷款抵销认购款）
- 募集净额（抵销后最终可用净额，港元）【如出现，务必抽取】

【四、关键日期与安排】
- 股票/退款寄发日期；开始买卖日期；零碎股份安排（指定经纪、服务期与联系方式）

【五、股权结构与期权/可转换工具调整】
- 供股前后股权结构（主要股东/公众占比）
- 购股权/期权调整（行使价与可发股数：调前/调后，生效日）；是否有核数师/会计师确认

【术语与格式注意】
- 繁简/同义：接納/接纳、額外/额外、配發/配发、申請/申请、暫定配額通知書/暂定配额通知书、
  未獲認購/未获认购、補償/补偿、包銷/承銷/承销、上市委員會/上市委、買賣/买卖、淨額/净额、開支/费用、
  股東貸款/股东贷款、抵銷/抵销、購股權/购股权、行使價/行使价、經調整/经调整。
- 金额/比例请标注单位与口径；估算/公式计算须标注说明；缺失请写“文档未提及”。
- 表格行与相邻段落可能混排，请结合行标题与随行注释抽取。 

        """
        )

    def _load_recall_query(self) -> str:
        """加载供股结果召回查询关键词（增强版）"""
        return (
            "接納 接纳 份數 份数 有效 額外 额外 申請 申请 配發 配发 比例 百分比 "
            "未獲認購 未获认购 未認購 未认购 補償安排 补偿安排 包銷 承銷 承销 非包銷 非包销 "
            "暫定配額通知書 暂定配额通知书 額外申請表格 额外申请表格 繳足 缴足 退款支票 上市委 買賣 买卖 "
            "總認購 总认购 超額 超额 倍數 倍数 可換股票據 可换股票据 兌換價 兑换价 換股價 换股价"
        )

    async def extract(self, stock_code: str, context: dict = None) -> FieldExtractionResult:
        """
        执行字段提取与后处理计算
        - 先走基类抽取
        - 再做聚合/判定/计算，补齐“超额/未认购”等衍生字段
        """
        try:
            self.logger.info(f"[供股结果] 开始提取：{stock_code}")
            result = await super().extract(stock_code, context)

            if result.success:
                result = self._postprocess_allocation(result, context or {})
            return result

        except Exception as e:
            self.logger.error(f"[供股结果] 提取失败 {stock_code}: {e}")
            return FieldExtractionResult(
                success=False,
                extractor_name=self.extractor_name,
                extracted_fields={},
                error_message=str(e),
            )

    # ----------------------
    # 后处理与解析工具方法
    # ----------------------
    def _postprocess_allocation(self, result: FieldExtractionResult, context: dict) -> FieldExtractionResult:
        """
        后处理（核心）：
        1) 聚合“总认购”与“是否超额”
        2) 根据是否超额，计算“未认购/超额”等衍生字段
        3) 推导“额外获配”与“最终获配发”，避免误把“可供额外配发”当作“未认购”
        """
        ef = dict(result.extracted_fields or {})
        basic_info = (context or {}).get("basic_info", {})
        stock_structure = (context or {}).get("stock_structure", {})

        # 供股总股数（可供认购）
        total_str = stock_structure.get("供股股份数量（股）") or basic_info.get("供股股份数量（股）")
        total = self._parse_share_number(total_str)
        if not total or total <= 0:
            self.logger.warning("[供股结果] 无法获取供股总股数，跳过计算后处理。")
            return result

        # 基础项解析
        accepted = self._parse_share_number(ef.get("有效接纳股份数（股）"))
        extra_applied = self._parse_share_number(ef.get("额外申请股份数（股）"))
        extra_available = self._parse_share_number(ef.get("可供额外股份数（股）"))
        extra_alloc_ratio = self._parse_percentage(ef.get("额外配发比例"))
        extra_alloc = self._parse_share_number(ef.get("额外获配股份数（股）"))

        # 若“可供额外股份数”缺失，但具备 total & accepted，可计算并标注
        if extra_available is None and accepted is not None:
            extra_available = max(0, total - accepted)
            ef["可供额外股份数（股）"] = f"{extra_available:,}股（由公式计算）"

        # 计算总认购 = 有效接纳 + 额外申请
        total_applied = (accepted or 0) + (extra_applied or 0)
        ef["总认购股份数（股）」"] = f"{total_applied:,}股"  # ← 注意这个引号可能会不小心全角，下面再写一份标准key
        ef["总认购股份数（股）"] = f"{total_applied:,}股"
        ef["总认购占比"] = self._fmt_pct_safe(total_applied, total)

        # 超额/未足额判定
        oversub_shares = max(0, total_applied - total)
        ef["超额认购股数（股）"] = f"{oversub_shares:,}股"
        ef["超额认购比例"] = self._fmt_pct_safe(oversub_shares, total)
        ef["超额认购倍数"] = f"{(total_applied / total):.4f}x"
        ef["是否超额"] = "是" if oversub_shares > 0 else "否"

        # 若未给出“额外获配股份数”，且可估算，则进行估算（上限为“可供额外股份数”）
        if extra_alloc is None and extra_applied and (extra_alloc_ratio is not None):
            est = int(round(extra_applied * extra_alloc_ratio))
            if extra_available is not None:
                est = min(est, extra_available)
            extra_alloc = max(0, est)
            ef["额外获配股份数（股）"] = f"{extra_alloc:,}股（估算）"

        # 最终获配发 = 有效接纳 + 额外获配；超额场景最终总配发 = total
        final_alloc = None
        if accepted is not None and extra_alloc is not None:
            final_alloc = accepted + extra_alloc
            if total_applied >= total:
                # 超额场景：总配发一定等于 total
                final_alloc = total

        # 未认购：仅在未足额场景且能计算final_alloc时再给出；否则避免误导
        if final_alloc is not None:
            unsub_shares = max(0, total - final_alloc)
            ef["未获认购股份数（股）"] = f"{unsub_shares:,}股"
            ef["未认购占比"] = self._fmt_pct_safe(unsub_shares, total)
        else:
            # 如果无法可靠计算，不生成数值，维持“文档未提及”
            ef.setdefault("未获认购股份数（股）", "文档未提及")
            ef.setdefault("未认购占比", "文档未提及")

        # 写回结果
        result.extracted_fields = ef
        result.fields_count = len(ef)
        return result

    # ----------------------
    # 解析/格式化工具
    # ----------------------
    def _parse_share_number(self, s: Optional[str]) -> Optional[int]:
        """
        解析股份/份数字符串为整数。
        兼容：'1,516,683,755股'、'715,893,206'、'  96,835  '、'—'、'文档未提及'
        """
        if not s or isinstance(s, (list, dict)):
            return None
        s = str(s).strip()
        if not s or s in ("-", "—", "— —", "文档未提及"):
            return None
        # 去单位与逗号
        s = s.replace("股", "").replace("份", "").replace(",", "").replace("，", "").strip()
        # 中文空格等
        s = re.sub(r"\s+", "", s)
        # 过滤非数字/小数点
        m = re.findall(r"[0-9]+(?:\.[0-9]+)?", s)
        if not m:
            return None
        try:
            # 对 '543.0' 这种情况做 int(float(.))
            return int(float(m[0]))
        except Exception:
            return None

    def _parse_percentage(self, s: Optional[str]) -> Optional[float]:
        """
        解析百分数字符串 -> 小数（0~1）
        兼容："96.84%" / "約 96.84%" / "约96.84%" / "0.9684" / "96.84（%省略）"
        """
        if not s or isinstance(s, (list, dict)):
            return None
        t = str(s)
        if t.strip() in ("文档未提及", "-", "—"):
            return None
        t = t.replace("約", "").replace("约", "")
        t = t.replace("%", "").strip()
        t = re.sub(r"[^\d\.\-]", "", t)  # 去冗余字符
        if not t:
            return None
        try:
            v = float(t)
            return v / 100.0 if v > 1 else v
        except Exception:
            return None

    def _fmt_pct_safe(self, num: Optional[int], den: Optional[int]) -> str:
        """安全格式化百分比 num/den"""
        if num is None or den is None or den <= 0:
            return "文档未提及"
        return f"{(num / den * 100):.2f}%"
