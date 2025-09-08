# -*- coding: utf-8 -*-
"""
拆股时间线字段提取器

专门提取拆股过程中的关键时间节点和期间信息。
支持多种日期格式解析和时间序列验证。

作者: HKEX分析团队
版本: 1.0.0
"""

import logging
from typing import Dict, Any

from ..field_category_extractor import BaseFieldExtractor

logger = logging.getLogger(__name__)


class StockSplitTimelineExtractor(BaseFieldExtractor):
    """
    拆股时间线字段提取器
    
    专门提取拆股过程中的关键时间节点和期间信息。
    """

    def __init__(self):
        target_fields = [
            "股东特别大会日期",
            "除权除息日",
            "拆股基准日",
            "新股可交易日",
            "记录日期"
        ]
        super().__init__("拆股时间线", target_fields)
        logger.info("拆股时间线字段提取器初始化完成")

    def _load_system_prompt(self) -> str:
        return r"""
你是港股公告中的「拆股时间线」抽取专家。你的任务是从拆股公告中精确提取时间节点和重要日期信息。

【目标字段（5）与格式要求】
1) 股东特别大会日期：YYYY-MM-DD格式，如"2024-03-15"
2) 除权除息日：YYYY-MM-DD格式，如"2024-04-01"
3) 拆股基准日：YYYY-MM-DD格式，如"2024-04-01"
4) 新股可交易日：YYYY-MM-DD格式，如"2024-04-02"
5) 记录日期：YYYY-MM-DD格式，如"2024-03-31"

【抽取规则】
1. 股东特别大会：审议拆股议案的会议日期
2. 除权除息日：股价调整生效日，通常与拆股生效日相同
3. 拆股基准日：确定拆股权利的基准日期
4. 新股可交易日：拆股后新股份开始交易的日期
5. 记录日期：登记持股人名册的截止日期

【时间逻辑】
- 股东大会 → 记录日期 → 拆股基准日 → 除权除息日 → 新股可交易日
- 拆股基准日通常等于除权除息日
- 新股可交易日通常在除权除息日后1-2个交易日

【常见术语】
- 股东特别大会/EGM
- 除权除息日/Ex-date
- 拆股基准日/Split date
- 记录日期/Record date
- 可交易日/Trading commencement

请从以下文档中提取相关信息：

---文档内容---
{document_content}
---文档结束---

【输出格式】
严格按照JSON格式返回，只包含5个目标字段：
{{
  "股东特别大会日期": "YYYY-MM-DD",
  "除权除息日": "YYYY-MM-DD",
  "拆股基准日": "YYYY-MM-DD", 
  "新股可交易日": "YYYY-MM-DD",
  "记录日期": "YYYY-MM-DD"
}}

如果某字段在文档中未提及，请填写"文档未提及"。日期必须严格按照YYYY-MM-DD格式。
"""

    def _load_recall_query(self) -> str:
        return """
拆股 时间安排 日期 股东大会 除权除息日 基准日
记录日期 可交易日 生效日期 时间表 重要日期
拆股生效 新股交易 股东会议
"""
