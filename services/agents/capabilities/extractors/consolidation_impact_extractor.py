# -*- coding: utf-8 -*-
"""
合股影响字段提取器

专门提取合股理由、对股东影响、监管条件和风险分析信息。
支持语义理解、影响分析和风险评估。

作者: HKEX分析团队
版本: 1.0.0
"""

import logging
import re
from typing import Optional, Dict, Any

from ..field_category_extractor import BaseFieldExtractor

logger = logging.getLogger(__name__)


class ConsolidationImpactExtractor(BaseFieldExtractor):
    """
    合股影响字段提取器
    
    专门提取合股理由、对股东影响、监管条件和风险分析信息。
    支持深度语义理解和全面影响评估。
    """

    def __init__(self):
        target_fields = [
            "合股理由",
            "对股东影响",
            "是否伴随其他资本操作",
            "合股后是否有新融资",
            "控股股东持股变化",
            "合股条件",
            "潜在风险"
        ]
        super().__init__("合股影响分析", target_fields)
        logger.info("合股影响字段提取器初始化完成")

    def _load_system_prompt(self) -> str:
        return r"""
你是港股公告中的「合股影响分析」抽取专家。你的任务是从合股公告中深度分析合股的原因、影响、条件和风险等关键信息。

【目标字段（7）与格式要求】
1) 合股理由：简明扼要的合股主要原因，如"股价低于 0.1 港元，需提升每手市值"
2) 对股东影响：具体的股东权益影响，如"持股比例不变，零碎股损失"
3) 是否伴随其他资本操作：是/否 + 具体说明，如"是（债务资本化）"
4) 合股后是否有新融资：是/否 + 具体计划，如"有（发行 10,000,000 股资本化股份）"
5) 控股股东持股变化：控股股东持股的变化情况，如"比例不变，但后续融资稀释"
6) 合股条件：合股生效的前置条件，如"股东大会批准、联交所上市批准"
7) 潜在风险：可能的风险因素，如"股价被稀释/再集资压力"

【合股理由识别】
重点查找以下类型的合股理由：
- 股价因素：股价过低、低于最低交易价格要求
- 市值因素：提升每手市值、改善流动性
- 合规要求：满足交易所上市规则
- 财务重组：配合债务重组、资本重组
- 战略考虑：引入新投资者、业务转型等

关键词："合股理由"、"合股目的"、"purpose"、"rationale"

【股东影响分析】
全面分析合股对不同类型股东的影响：
- 持股比例：是否保持不变
- 投票权：投票权的变化
- 零碎股处理：零碎股东的利益损失
- 流动性影响：股票流动性的变化
- 交易成本：佣金、印花税等成本变化

关键词："股东影响"、"shareholders impact"、"权益影响"

【资本操作关联】
识别合股是否与其他资本操作同时进行：
- 债务重组：债务资本化、债权转股权
- 股本重组：红股、股本削减
- 融资活动：配股、供股、私募配售
- 收购兼并：与收购活动的关联
- 业务重组：分拆、出售资产等

【新融资计划】
查找合股后的融资安排：
- 配股计划：新股发行数量、价格、对象
- 供股计划：供股比例、供股价格
- 债务融资：银行贷款、债券发行
- 私募配售：向特定投资者发行新股
- 可转债：可转换债券发行计划

【控股股东分析】
分析控股股东在合股中的地位变化：
- 持股比例：合股前后的持股比例变化
- 控制权：是否维持控制地位
- 参与程度：是否参与后续融资
- 稀释风险：未来融资对控股权的稀释影响

【监管条件识别】
提取合股生效需要满足的条件：
- 股东大会：股东特别大会批准
- 监管批准：联交所、证监会等监管机构批准
- 债权人同意：如涉及债务重组
- 法院批准：如涉及法定程序
- 其他条件：特定的前置条件

【风险因素分析】
识别合股可能带来的各种风险：
- 市场风险：股价波动、流动性风险
- 稀释风险：后续融资对股东权益的稀释
- 执行风险：合股实施过程中的操作风险
- 合规风险：未能满足监管要求的风险
- 财务风险：对公司财务状况的不利影响

【信息提取策略】
1) 重点章节：合股理由、股东须知、风险因素、财务影响
2) 管理层讨论：董事会对合股的解释和分析
3) 专业意见：独立财务顾问的意见和建议
4) 历史对比：与历史类似操作的对比分析

【输出格式要求】
- 简明准确：避免冗长描述，突出关键信息
- 具体量化：尽量提供具体数字和比例
- 逻辑清晰：因果关系明确，逻辑链条完整
- 风险平衡：既要说明积极影响，也要指出潜在风险
- 无法确定的信息标注"文档未提及"
"""

    def _load_recall_query(self) -> str:
        return """
合股理由 合股目的 purpose rationale 股东影响 shareholders impact
资本操作 债务重组 融资计划 financing plan 控股股东 controlling shareholder
合股条件 approval condition 风险因素 risk factors 稀释 dilution
股价低 minimum price 流动性 liquidity 每手市值 board lot value
"""

    def post_process_fields(self, extracted_fields: Dict[str, str], 
                          basic_info: Optional[Dict[str, Any]] = None) -> Dict[str, str]:
        """
        后处理提取的字段，进行文本清理和格式标准化
        
        Args:
            extracted_fields: 原始提取的字段
            basic_info: 基础信息
            
        Returns:
            Dict[str, str]: 处理后的字段
        """
        try:
            processed = extracted_fields.copy()
            
            # 清理和标准化各个字段
            processed["合股理由"] = self._clean_reason_text(
                extracted_fields.get("合股理由", "")
            )
            
            processed["对股东影响"] = self._clean_impact_text(
                extracted_fields.get("对股东影响", "")
            )
            
            processed["是否伴随其他资本操作"] = self._standardize_yes_no_field(
                extracted_fields.get("是否伴随其他资本操作", ""),
                "资本操作"
            )
            
            processed["合股后是否有新融资"] = self._standardize_yes_no_field(
                extracted_fields.get("合股后是否有新融资", ""),
                "融资计划"
            )
            
            processed["控股股东持股变化"] = self._clean_shareholding_change(
                extracted_fields.get("控股股东持股变化", "")
            )
            
            processed["合股条件"] = self._clean_conditions_text(
                extracted_fields.get("合股条件", "")
            )
            
            processed["潜在风险"] = self._clean_risk_text(
                extracted_fields.get("潜在风险", "")
            )
            
            logger.info("合股影响字段后处理完成")
            return processed
            
        except Exception as e:
            logger.error(f"合股影响字段后处理失败: {e}")
            return extracted_fields

    def _clean_reason_text(self, reason_text: str) -> str:
        """清理合股理由文本"""
        if not reason_text or reason_text.strip() == "":
            return "文档未提及"
        
        # 移除多余空格和换行
        cleaned = re.sub(r'\s+', ' ', reason_text.strip())
        
        # 限制长度，保持关键信息
        if len(cleaned) > 150:
            cleaned = cleaned[:147] + "..."
        
        return cleaned

    def _clean_impact_text(self, impact_text: str) -> str:
        """清理股东影响文本"""
        if not impact_text or impact_text.strip() == "":
            return "文档未提及"
        
        # 移除多余空格和换行
        cleaned = re.sub(r'\s+', ' ', impact_text.strip())
        
        # 限制长度
        if len(cleaned) > 200:
            cleaned = cleaned[:197] + "..."
        
        return cleaned

    def _standardize_yes_no_field(self, field_text: str, field_type: str) -> str:
        """
        标准化是/否类型字段
        
        Args:
            field_text: 原始字段文本
            field_type: 字段类型（用于错误情况的标注）
            
        Returns:
            str: 标准化的字段值
        """
        if not field_text or field_text.strip() == "":
            return "文档未提及"
        
        text_lower = field_text.lower().strip()
        
        # 识别"是"的情况
        yes_indicators = ["是", "有", "yes", "true", "涉及", "包含", "伴随"]
        no_indicators = ["否", "无", "no", "false", "不涉及", "不包含", "不伴随"]
        
        for indicator in yes_indicators:
            if indicator in text_lower:
                # 提取具体说明
                if "（" in field_text and "）" in field_text:
                    detail = re.search(r'（([^）]+)）', field_text)
                    if detail:
                        return f"是（{detail.group(1)}）"
                elif ":" in field_text:
                    parts = field_text.split(":", 1)
                    if len(parts) > 1:
                        return f"是（{parts[1].strip()}）"
                return "是"
        
        for indicator in no_indicators:
            if indicator in text_lower:
                return "否"
        
        # 如果无法明确判断，返回原文（简化）
        if len(field_text) > 100:
            return field_text[:97] + "..."
        
        return field_text

    def _clean_shareholding_change(self, change_text: str) -> str:
        """清理控股股东持股变化文本"""
        if not change_text or change_text.strip() == "":
            return "文档未提及"
        
        # 移除多余空格
        cleaned = re.sub(r'\s+', ' ', change_text.strip())
        
        # 常见的标准化表述
        if "比例不变" in cleaned or "比例保持" in cleaned:
            if "稀释" in cleaned:
                return "比例不变，但后续融资稀释"
            return "比例不变"
        
        if "增加" in cleaned or "上升" in cleaned:
            return "持股比例增加"
        
        if "减少" in cleaned or "下降" in cleaned:
            return "持股比例减少"
        
        # 限制长度
        if len(cleaned) > 120:
            cleaned = cleaned[:117] + "..."
        
        return cleaned

    def _clean_conditions_text(self, conditions_text: str) -> str:
        """清理合股条件文本"""
        if not conditions_text or conditions_text.strip() == "":
            return "文档未提及"
        
        # 移除多余空格
        cleaned = re.sub(r'\s+', ' ', conditions_text.strip())
        
        # 标准化常见表述
        conditions = []
        if "股东大会" in cleaned or "股东特别大会" in cleaned:
            conditions.append("股东大会批准")
        
        if "联交所" in cleaned or "交易所" in cleaned:
            conditions.append("联交所批准")
        
        if "证监会" in cleaned or "监管" in cleaned:
            conditions.append("监管机构批准")
        
        if conditions:
            return "、".join(conditions)
        
        # 限制长度
        if len(cleaned) > 150:
            cleaned = cleaned[:147] + "..."
        
        return cleaned

    def _clean_risk_text(self, risk_text: str) -> str:
        """清理潜在风险文本"""
        if not risk_text or risk_text.strip() == "":
            return "文档未提及"
        
        # 移除多余空格
        cleaned = re.sub(r'\s+', ' ', risk_text.strip())
        
        # 识别常见风险类型
        risk_types = []
        if "稀释" in cleaned:
            risk_types.append("股权稀释风险")
        
        if "流动性" in cleaned:
            risk_types.append("流动性风险")
        
        if "股价" in cleaned and ("波动" in cleaned or "下跌" in cleaned):
            risk_types.append("股价波动风险")
        
        if "集资" in cleaned or "融资" in cleaned:
            risk_types.append("再融资压力")
        
        if risk_types:
            return "、".join(risk_types)
        
        # 限制长度
        if len(cleaned) > 180:
            cleaned = cleaned[:177] + "..."
        
        return cleaned
