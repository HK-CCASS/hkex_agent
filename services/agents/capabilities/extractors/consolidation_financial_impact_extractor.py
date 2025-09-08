# -*- coding: utf-8 -*-
"""
合股财务影响字段提取器

专门提取合股的理论价格、每手市值和财务影响分析信息。
支持价格推算、市值计算和财务影响评估。

作者: HKEX分析团队
版本: 1.0.0
"""

import logging
import re
from typing import Optional, Dict, Any

from ..field_category_extractor import BaseFieldExtractor

logger = logging.getLogger(__name__)


class ConsolidationFinancialImpactExtractor(BaseFieldExtractor):
    """
    合股财务影响字段提取器
    
    专门提取合股的理论价格、每手市值和财务影响分析信息。
    支持价格推算、市值计算验证和影响评估。
    """

    def __init__(self):
        target_fields = [
            "理论合并后股价",
            "每手市值（前）",
            "每手市值（后）", 
            "财务影响"
        ]
        super().__init__("合股财务影响", target_fields)
        logger.info("合股财务影响字段提取器初始化完成")

    def _load_system_prompt(self) -> str:
        return r"""
你是港股公告中的「合股财务影响」抽取专家。你的任务是从合股公告中精确提取理论价格、每手市值和财务影响等关键信息。

【目标字段（4）与格式要求】
1) 理论合并后股价：保留两位小数 + " 港元"，如"0.88 港元"
2) 每手市值（前）：整数 + " 港元"，如"352 港元" 
3) 每手市值（后）：整数 + " 港元"，如"3,520 港元"
4) 财务影响：完整描述合股对公司财务的影响，如"减少交易成本，扩大股东基础"

【抽取与计算策略】
1) 理论价格计算：理论合并后股价 = 合股前股价 × 合股比例
   - 例：合股前0.088港元，10合1 → 理论价格 = 0.088 × 10 = 0.88港元
   - 优先查找文档中的明确价格，其次使用计算推导

2) 每手市值计算：每手市值 = 每手股数 × 股价
   - 合股前市值 = 每手股数（前） × 合股前股价
   - 合股后市值 = 每手股数（后） × 理论合并后股价

3) 财务影响识别：查找合股对公司财务状况的具体影响描述
   - 交易成本变化、流动性影响、股东基础变化等
   - 避免一般性描述，重点抓取具体的财务影响

【价格信息查找】
- 查找关键词："理论价格"、"合股后价格"、"adjusted price"、"theoretical price"
- 参考最新市价、收市价、成交价等作为合股前价格基准
- 注意区分合股前后的价格信息

【市值计算验证】
- 确保市值计算逻辑正确：股数 × 价格 = 市值
- 验证合股前后市值的一致性（理论上应相等）
- 注意千分位格式和单位统一

【财务影响分析】
重点查找以下类型的财务影响：
- 交易成本：佣金、印花税等交易费用的变化
- 流动性：股票流动性的改善或恶化
- 股东基础：机构投资者参与度的变化
- 市场表现：股价表现和市值变化
- 融资能力：未来融资能力的影响
- 合规要求：满足交易所最低股价要求等

【数值处理规则】
- 价格：保留两位小数，统一港元单位
- 市值：整数表示，使用千分位格式
- 计算推导的数值需标注"（推算）"
- 无法确定的数值标注"文档未提及"

【边界处理】
- 缺少关键参数时，不进行推算，标注"无法计算"
- 明显不合理的数值标注"数据异常"
- 财务影响如无具体描述，可标注"文档未明确说明"

【输出格式要求】
- 严格按照指定格式输出，不得随意变更单位或格式
- 推算值必须在末尾标注"（推算）"
- 不输出多余的解释或计算过程
"""

    def _load_recall_query(self) -> str:
        return """
合股 理论价格 股价 market price 每手市值 board lot value
财务影响 financial impact 交易成本 流动性 liquidity
股东基础 shareholder base 合股后 调整价格 theoretical price
市值 market value 成交价 收市价 closing price
"""

    def post_process_fields(self, extracted_fields: Dict[str, str], 
                          basic_info: Optional[Dict[str, Any]] = None,
                          stock_structure: Optional[Dict[str, Any]] = None) -> Dict[str, str]:
        """
        后处理提取的字段，进行价格计算和市值验证
        
        Args:
            extracted_fields: 原始提取的字段
            basic_info: 基础信息（包含合股比例等）
            stock_structure: 股本结构信息（包含每手股数等）
            
        Returns:
            Dict[str, str]: 处理后的字段
        """
        try:
            processed = extracted_fields.copy()
            
            # 获取必要的计算参数
            consolidation_ratio = self._extract_consolidation_ratio(basic_info)
            pre_price = self._extract_pre_consolidation_price(extracted_fields, basic_info)
            lot_size_before = self._extract_lot_size(stock_structure, "before")
            lot_size_after = self._extract_lot_size(stock_structure, "after")
            
            # 计算和验证理论合并后股价
            processed["理论合并后股价"] = self._calculate_theoretical_price(
                processed.get("理论合并后股价", ""), pre_price, consolidation_ratio
            )
            
            # 计算每手市值
            theoretical_price = self._extract_price_value(processed["理论合并后股价"])
            
            if pre_price and lot_size_before:
                processed["每手市值（前）"] = self._calculate_lot_value(
                    processed.get("每手市值（前）", ""), pre_price, lot_size_before
                )
            
            if theoretical_price and lot_size_after:
                processed["每手市值（后）"] = self._calculate_lot_value(
                    processed.get("每手市值（后）", ""), theoretical_price, lot_size_after
                )
            
            # 清理财务影响描述
            processed["财务影响"] = self._clean_financial_impact(
                processed.get("财务影响", "")
            )
            
            logger.info("财务影响字段后处理完成")
            return processed
            
        except Exception as e:
            logger.error(f"财务影响字段后处理失败: {e}")
            return extracted_fields

    def _extract_consolidation_ratio(self, basic_info: Optional[Dict[str, Any]]) -> Optional[float]:
        """提取合股比例"""
        if not basic_info or "合股比例" not in basic_info:
            return None
        
        ratio_text = basic_info["合股比例"]
        try:
            # 匹配"X合1"格式
            match = re.search(r'(\d+)合1', ratio_text)
            if match:
                return float(match.group(1))
            
            # 匹配"X:1"格式
            match = re.search(r'(\d+):1', ratio_text)
            if match:
                return float(match.group(1))
            
            return None
        except Exception:
            return None

    def _extract_pre_consolidation_price(self, extracted_fields: Dict[str, str], 
                                       basic_info: Optional[Dict[str, Any]]) -> Optional[float]:
        """提取合股前股价"""
        # 从已提取字段中查找价格信息
        for field_value in extracted_fields.values():
            price = self._extract_price_value(field_value)
            if price:
                return price
        
        # TODO: 可以从basic_info或其他数据源获取当前股价
        return None

    def _extract_price_value(self, price_text: str) -> Optional[float]:
        """从价格文本中提取数值"""
        try:
            if not price_text or price_text in ["文档未提及", "数据异常"]:
                return None
            
            # 提取数字部分
            match = re.search(r'([\d.]+)', price_text)
            if match:
                return float(match.group(1))
            
            return None
        except Exception:
            return None

    def _extract_lot_size(self, stock_structure: Optional[Dict[str, Any]], 
                         period: str) -> Optional[int]:
        """提取每手股数"""
        if not stock_structure:
            return None
        
        field_name = f"每手股数（{'前' if period == 'before' else '后'}）"
        lot_text = stock_structure.get(field_name, "")
        
        try:
            if lot_text and lot_text != "文档未提及":
                # 提取数字
                match = re.search(r'(\d+)', lot_text)
                if match:
                    return int(match.group(1))
            return None
        except Exception:
            return None

    def _calculate_theoretical_price(self, extracted_price: str, pre_price: Optional[float], 
                                   ratio: Optional[float]) -> str:
        """计算理论合并后股价"""
        try:
            # 如果已经提取到价格，直接格式化
            if extracted_price and extracted_price != "文档未提及":
                price_value = self._extract_price_value(extracted_price)
                if price_value:
                    return f"{price_value:.2f} 港元"
            
            # 如果没有提取到，尝试计算
            if pre_price and ratio:
                theoretical_price = pre_price * ratio
                return f"{theoretical_price:.2f} 港元（推算）"
            
            return "文档未提及"
            
        except Exception:
            return "数据异常"

    def _calculate_lot_value(self, extracted_value: str, price: float, 
                           lot_size: int) -> str:
        """计算每手市值"""
        try:
            # 如果已经提取到市值，直接格式化
            if extracted_value and extracted_value != "文档未提及":
                # 提取数值并格式化
                match = re.search(r'([\d,]+)', extracted_value)
                if match:
                    value_str = match.group(1).replace(",", "")
                    if value_str.isdigit():
                        return f"{int(value_str):,} 港元"
            
            # 如果没有提取到，尝试计算
            if price and lot_size:
                lot_value = int(price * lot_size)
                return f"{lot_value:,} 港元（推算）"
            
            return "文档未提及"
            
        except Exception:
            return "数据异常"

    def _clean_financial_impact(self, impact_text: str) -> str:
        """清理财务影响描述"""
        if not impact_text or impact_text.strip() == "":
            return "文档未提及"
        
        # 移除多余空格和换行
        cleaned = re.sub(r'\s+', ' ', impact_text.strip())
        
        # 如果太长，适当截取
        if len(cleaned) > 200:
            cleaned = cleaned[:197] + "..."
        
        return cleaned
