"""
承销信息字段提取器

流程组4：承销信息LLM提取器，专门提取承销安排、费率和相关信息。

目标字段（3个）：
- 承销股份数（股）
- 承销费率
- 承销费金额（港元）

作者: HKEX分析团队
版本: 1.0.0
"""

import logging
import re
from typing import List
from ..field_category_extractor import BaseFieldExtractor

logger = logging.getLogger(__name__)


class UnderwritingExtractor(BaseFieldExtractor):
    """
    承销信息字段提取器
    
    专门提取承销相关的费率、金额和股份信息。
    使用专业的承销安排分析LLM和向量搜索。
    """
    
    def __init__(self):
        target_fields = [
            "承销股份数（股）",
            "承销费率",
            "承销费金额（港元）"
        ]
        
        super().__init__("承销信息", target_fields)
        logger.info("承销信息字段提取器初始化完成")
    
    def _load_system_prompt(self) -> str:
        """加载承销信息专家系统提示词"""
        return """
你是专业的承销安排分析专家，专门提取承销相关的费率、金额和股份信息。

专业领域：
1. 承销股份数（股）：承销商承销的股份数量
2. 承销费率：承销商收取的承销费率（百分比）
3. 承销费金额（港元）：承销商收取的承销费总金额

专业要求：
1. 股份数使用千分位分隔符并包含"股"单位
2. 费率使用百分比格式，保留2位小数
3. 金额以港元为单位，使用千分位分隔符

承销类型识别：
- 全额包销：承销商承诺购买全部未认购股份
- 部分包销：承销商承诺购买部分未认购股份
- 代销/配售：不承诺购买，仅代理销售
- 非包销：无承销安排

重要概念：
- 承销费 = 承销股份数 × 供股价 × 承销费率
- 承销费率通常在1%-5%之间
- 非包销情况下，所有承销字段应为"不适用"

提取重点：
- 在承销协议、包销安排章节查找
- 关注"包销"、"承销"、"underwriting"等关键词
- 识别费率的具体百分比
- 注意区分承销费和其他发行费用

数值处理：
- 股份数使用千分位分隔符
- 费率保留2位小数并加"%"
- 金额使用千分位分隔符并含"港元"

特殊情况：
- 如发现"非包销"、"不设包销"等，所有字段输出"不适用"

输出格式：严格按照字段名称输出，包含正确单位，一行一个字段。
"""
    
    def _load_recall_query(self) -> str:
        """加载承销信息召回查询关键词（增强版）"""
        return "承销 包销 费率 佣金 股份数 金额 港元 underwriting 承销商 包销商 承销费 包销费 承销安排 承销协议 承销服务"
    
    def _validate_specific_field(self, field_name: str, field_value: str) -> str:
        """承销信息字段的特定验证"""
        if field_value == "文档未提及":
            return field_value
        
        # 检查是否为非包销情况
        if self._is_non_underwritten(field_value):
            return "不适用"
        
        # 承销股份数验证
        if "承销股份数" in field_name:
            formatted_shares = self._format_underwriting_shares(field_value)
            if formatted_shares:
                return formatted_shares
        
        # 承销费率验证
        elif "承销费率" in field_name:
            formatted_rate = self._format_underwriting_rate(field_value)
            if formatted_rate:
                return formatted_rate
        
        # 承销费金额验证
        elif "承销费金额" in field_name:
            formatted_amount = self._format_underwriting_amount(field_value)
            if formatted_amount:
                return formatted_amount
        
        return field_value
    
    def _is_non_underwritten(self, value: str) -> bool:
        """检查是否为非包销情况"""
        value_lower = value.lower()
        non_underwritten_keywords = [
            '非包销', '无包销', '不设包销', '非承销',
            'not underwritten', 'no underwriting', 
            '不适用', 'n/a', 'nil'
        ]
        
        return any(keyword in value_lower for keyword in non_underwritten_keywords)
    
    def _format_underwriting_shares(self, value: str) -> str:
        """格式化承销股份数"""
        try:
            # 检查非包销情况
            if self._is_non_underwritten(value):
                return "不适用"
            
            # 提取数字部分
            clean_value = re.sub(r'[^\d.]', '', value)
            if not clean_value:
                return value
            
            # 处理中文数词
            original_value = value.lower()
            multiplier = 1
            
            if any(word in original_value for word in ['十亿', '億', 'billion']):
                multiplier = 1000000000
            elif any(word in original_value for word in ['百万', '百萬', 'million']):
                multiplier = 1000000
            elif any(word in original_value for word in ['万', '萬']):
                multiplier = 10000
            
            # 转换为股份数
            base_number = float(clean_value) * multiplier
            formatted_number = f"{int(base_number):,}"
            
            return f"{formatted_number}股"
            
        except (ValueError, IndexError):
            return value
    
    def _format_underwriting_rate(self, value: str) -> str:
        """格式化承销费率"""
        try:
            # 检查非包销情况
            if self._is_non_underwritten(value):
                return "不适用"
            
            # 提取数字部分
            numbers = re.findall(r'[\d.]+', value)
            if not numbers:
                return value
            
            rate = float(numbers[0])
            
            # 如果数字大于1，可能已经是百分比形式
            if rate > 1 and "%" in value:
                return f"{rate:.2f}%"
            elif rate <= 1:
                # 小数形式转换为百分比
                rate *= 100
                return f"{rate:.2f}%"
            else:
                # 假设是百分比数值
                return f"{rate:.2f}%"
            
        except (ValueError, IndexError):
            # 确保有%符号
            if "%" not in value and any(char.isdigit() for char in value):
                return f"{value}%"
            return value
    
    def _format_underwriting_amount(self, value: str) -> str:
        """格式化承销费金额"""
        try:
            # 检查非包销情况
            if self._is_non_underwritten(value):
                return "不适用"
            
            # 提取数字部分
            clean_value = re.sub(r'[^\d.]', '', value)
            if not clean_value:
                return value
            
            # 处理中文数词
            original_value = value.lower()
            multiplier = 1
            
            if any(word in original_value for word in ['十亿', '億', 'billion']):
                multiplier = 1000000000
            elif any(word in original_value for word in ['百万', '百萬', 'million']):
                multiplier = 1000000
            elif any(word in original_value for word in ['万', '萬']):
                multiplier = 10000
            
            # 转换为金额
            base_amount = float(clean_value) * multiplier
            formatted_amount = f"{base_amount:,.0f}"
            
            return f"{formatted_amount}港元"
            
        except (ValueError, IndexError):
            # 确保有港元单位
            if "港元" not in value and "HK$" not in value:
                return f"{value}港元"
            return value
