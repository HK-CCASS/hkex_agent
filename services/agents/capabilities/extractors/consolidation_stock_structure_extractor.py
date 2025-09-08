# -*- coding: utf-8 -*-
"""
合股股本结构字段提取器

专门提取合股前后的股本数量、每手股数和零碎股安排信息。
支持合股比例解析、股本数量计算验证和格式标准化。

作者: HKEX分析团队
版本: 1.0.0
"""

import logging
import re
from typing import Optional, Dict, Any

from ..field_category_extractor import BaseFieldExtractor

logger = logging.getLogger(__name__)


class ConsolidationStockStructureExtractor(BaseFieldExtractor):
    """
    合股股本结构字段提取器
    
    专门提取合股前后的股本数量、每手股数和零碎股安排信息。
    支持合股比例计算、数值验证和格式标准化。
    """

    def __init__(self):
        target_fields = [
            "合并前已发行股本",
            "合并后已发行股本", 
            "每手股数（前）",
            "每手股数（后）",
            "零碎股安排"
        ]
        super().__init__("合股股本结构", target_fields)
        logger.info("合股股本结构字段提取器初始化完成")

    def _load_system_prompt(self) -> str:
        return r"""
你是港股公告中的「合股股本结构」抽取专家。你的任务是从合股公告中精确提取股本数量、每手股数和零碎股安排等关键信息。

【目标字段（5）与格式要求】
1) 合并前已发行股本：阿拉伯数字 + 千分位 + "股"，如"1,827,632,134股"
2) 合并后已发行股本：阿拉伯数字 + 千分位 + "股"，如"182,763,213股"  
3) 每手股数（前）：纯数字，如"4000"（合股前的每手股数）
4) 每手股数（后）：纯数字，如"4000"（合股后的每手股数）
5) 零碎股安排：具体处理方式，如"不予处理，集中出售"

【抽取与计算策略】
1) 直接抽取：优先从正文表格、专节、basic_info中抓取明确的股本数据
2) 比例计算：根据合股比例验证或推算缺失的股本数量
   - 公式：合并后股本 = 合并前股本 ÷ 合股比例
   - 例：10合1，则合并后 = 合并前 ÷ 10
3) 格式统一：将"万/百万/千万/亿"等中文单位换算为阿拉伯数字
4) 数值验证：确保合并前后股本关系符合合股比例逻辑

【比例解析规则】
- "10合1" / "10:1" → 比例为10
- "5合1" / "5:1" → 比例为5  
- "每10股合并为1股" → 比例为10
- 支持各种表述方式的统一解析

【每手股数处理】
- 优先查找"每手股数"、"board lot size"相关信息
- 如果合股不涉及每手股数变更，前后应相同
- 常见值：2000、4000、10000等

【零碎股安排】
- 查找"fractional shares"、"零碎股"、"不足股"相关说明
- 常见安排："集中出售"、"现金支付"、"不予处理"等
- 如无明确说明，标注"文档未提及"

【数值净化与格式化】
- 去除货币符号、多余空格、不相关文字
- 统一使用千分位逗号格式
- 确保数字的准确性和一致性

【取值优先级】
- 结构化数据 > 正文表格 > 专节说明 > 一般叙述
- 最新公告 > 历史公告
- 明确数值 > 推算数值（推算值需标注"（推算）"）

【边界处理】
- 无法确定的数值 → "文档未提及"
- 推算得出的数值 → 末尾加"（推算）"
- 明显错误的数值 → "数据异常"

【输出格式严格要求】
- 股本数量：必须带"股"单位，使用千分位格式
- 每手股数：纯数字，不带单位
- 零碎股安排：完整描述处理方式
- 不得输出多余解释或非标准格式
"""

    def _load_recall_query(self) -> str:
        return """
合股 股本结构 已发行股本 每手股数 零碎股 fractional shares board lot
股份合并 股本合并 consolidation 合股比例 股数变化
10合1 5合1 股本削减 每手 集中出售 现金支付
"""

    def post_process_fields(self, extracted_fields: Dict[str, str], 
                          basic_info: Optional[Dict[str, Any]] = None) -> Dict[str, str]:
        """
        后处理提取的字段，进行格式标准化和计算验证
        
        Args:
            extracted_fields: 原始提取的字段
            basic_info: 基础信息（包含合股比例等）
            
        Returns:
            Dict[str, str]: 处理后的字段
        """
        try:
            processed = extracted_fields.copy()
            
            # 获取合股比例用于计算验证
            consolidation_ratio = None
            if basic_info and "合股比例" in basic_info:
                consolidation_ratio = self._parse_consolidation_ratio(basic_info["合股比例"])
            
            # 处理股本数量格式
            processed["合并前已发行股本"] = self._format_share_amount(
                extracted_fields.get("合并前已发行股本", "")
            )
            processed["合并后已发行股本"] = self._format_share_amount(
                extracted_fields.get("合并后已发行股本", "")
            )
            
            # 验证和推算股本关系
            if consolidation_ratio:
                processed = self._validate_and_calculate_shares(
                    processed, consolidation_ratio
                )
            
            # 处理每手股数格式
            processed["每手股数（前）"] = self._format_lot_size(
                extracted_fields.get("每手股数（前）", "")
            )
            processed["每手股数（后）"] = self._format_lot_size(
                extracted_fields.get("每手股数（后）", "")
            )
            
            # 处理零碎股安排
            processed["零碎股安排"] = self._clean_fractional_arrangement(
                extracted_fields.get("零碎股安排", "")
            )
            
            logger.info("股本结构字段后处理完成")
            return processed
            
        except Exception as e:
            logger.error(f"股本结构字段后处理失败: {e}")
            return extracted_fields

    def _parse_consolidation_ratio(self, ratio_text: str) -> Optional[float]:
        """
        解析合股比例
        
        Args:
            ratio_text: 合股比例文本，如"10合1"、"10:1"
            
        Returns:
            Optional[float]: 解析的比例值
        """
        try:
            if not ratio_text or ratio_text == "文档未提及":
                return None
            
            # 匹配"X合1"格式
            match = re.search(r'(\d+)合1', ratio_text)
            if match:
                return float(match.group(1))
            
            # 匹配"X:1"格式
            match = re.search(r'(\d+):1', ratio_text)
            if match:
                return float(match.group(1))
            
            # 匹配"每X股合并为1股"格式
            match = re.search(r'每(\d+)股合并为1股', ratio_text)
            if match:
                return float(match.group(1))
            
            return None
            
        except Exception:
            return None

    def _format_share_amount(self, amount_text: str) -> str:
        """
        格式化股本数量
        
        Args:
            amount_text: 原始股本数量文本
            
        Returns:
            str: 格式化的股本数量
        """
        try:
            if not amount_text or amount_text in ["文档未提及", "数据异常"]:
                return amount_text
            
            # 提取数字部分
            amount_text = amount_text.replace("股", "").replace(",", "")
            
            # 处理中文单位
            multipliers = {
                "万": 10000,
                "百万": 1000000, 
                "千万": 10000000,
                "亿": 100000000,
                "十亿": 1000000000
            }
            
            for unit, multiplier in multipliers.items():
                if unit in amount_text:
                    # 提取数字部分
                    num_match = re.search(r'([\d.]+)', amount_text.replace(unit, ""))
                    if num_match:
                        num = float(num_match.group(1)) * multiplier
                        return f"{int(num):,}股"
            
            # 直接数字处理
            num_match = re.search(r'([\d,]+)', amount_text)
            if num_match:
                num_str = num_match.group(1).replace(",", "")
                if num_str.isdigit():
                    return f"{int(num_str):,}股"
            
            return "文档未提及"
            
        except Exception:
            return "数据异常"

    def _format_lot_size(self, lot_text: str) -> str:
        """
        格式化每手股数
        
        Args:
            lot_text: 原始每手股数文本
            
        Returns:
            str: 格式化的每手股数
        """
        try:
            if not lot_text or lot_text in ["文档未提及", "数据异常"]:
                return lot_text
            
            # 提取数字
            num_match = re.search(r'([\d,]+)', lot_text)
            if num_match:
                num_str = num_match.group(1).replace(",", "")
                if num_str.isdigit():
                    return str(int(num_str))
            
            return "文档未提及"
            
        except Exception:
            return "数据异常"

    def _clean_fractional_arrangement(self, arrangement_text: str) -> str:
        """
        清理零碎股安排文本
        
        Args:
            arrangement_text: 原始零碎股安排文本
            
        Returns:
            str: 清理后的安排文本
        """
        if not arrangement_text or arrangement_text.strip() == "":
            return "文档未提及"
        
        # 简单清理多余空格和标点
        cleaned = arrangement_text.strip()
        if len(cleaned) > 100:  # 过长的文本截取
            cleaned = cleaned[:97] + "..."
        
        return cleaned

    def _validate_and_calculate_shares(self, fields: Dict[str, str], 
                                     ratio: float) -> Dict[str, str]:
        """
        验证和计算股本关系
        
        Args:
            fields: 字段字典
            ratio: 合股比例
            
        Returns:
            Dict[str, str]: 验证后的字段
        """
        try:
            before_text = fields.get("合并前已发行股本", "")
            after_text = fields.get("合并后已发行股本", "")
            
            # 提取数字
            before_num = self._extract_number_from_shares(before_text)
            after_num = self._extract_number_from_shares(after_text)
            
            # 如果有一个缺失，尝试推算
            if before_num and not after_num:
                calculated_after = int(before_num / ratio)
                fields["合并后已发行股本"] = f"{calculated_after:,}股（推算）"
            elif after_num and not before_num:
                calculated_before = int(after_num * ratio)
                fields["合并前已发行股本"] = f"{calculated_before:,}股（推算）"
            
            return fields
            
        except Exception as e:
            logger.warning(f"股本计算验证失败: {e}")
            return fields

    def _extract_number_from_shares(self, shares_text: str) -> Optional[int]:
        """
        从股本文本中提取数字
        
        Args:
            shares_text: 股本文本
            
        Returns:
            Optional[int]: 提取的数字
        """
        try:
            if not shares_text or shares_text == "文档未提及":
                return None
            
            # 移除"股"和"（推算）"
            cleaned = shares_text.replace("股", "").replace("（推算）", "").replace(",", "")
            
            if cleaned.isdigit():
                return int(cleaned)
            
            return None
            
        except Exception:
            return None
