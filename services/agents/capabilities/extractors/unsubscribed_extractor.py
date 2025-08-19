"""
未认购处理字段提取器

流程组3：未认购处理LLM提取器，专门提取未认购股份的数量和处理安排信息。

目标字段（3个）：
- 未获认购股份数（股）
- 未认购占比
- 未认购处理方式

作者: HKEX分析团队
版本: 1.0.0
"""

import logging
import re
from typing import List
from ..field_category_extractor import BaseFieldExtractor

logger = logging.getLogger(__name__)


class UnsubscribedExtractor(BaseFieldExtractor):
    """
    未认购处理字段提取器
    
    专门提取未认购股份的数量和处理安排信息。
    使用专业的未认购处理分析LLM和向量搜索。
    """
    
    def __init__(self):
        target_fields = [
            "未获认购股份数（股）",
            "未认购占比",
            "未认购处理方式"
        ]
        
        super().__init__("未认购处理", target_fields)
        logger.info("未认购处理字段提取器初始化完成")
    
    def _load_system_prompt(self) -> str:
        """加载未认购处理专家系统提示词"""
        return """
你是专业的供股处理专家，专门提取未认购股份的数量和处理安排信息。

专业领域：
1. 未获认购股份数（股）：股东未认购的供股股份数量
2. 未认购占比：未认购股份占供股总量的比例
3. 未认购处理方式：对未认购股份的具体处理安排

专业要求：
1. 股份数使用千分位分隔符并包含"股"单位
2. 占比使用百分比格式，保留1位小数
3. 处理方式提供详细的文字描述

常见处理方式：
- 由承销商包销
- 受补偿安排所规限配售
- 按尽办基准配售
- 尽力配售
- 取消发行
- 延期处理
- 由配售代理处理

关键识别模式：
- "余下 K 股未获认购"
- "未认购约 R%"
- "由包销商承购"
- "受补偿安排所规限"
- "按尽办基准配售"

提取重点：
- 在结果公告中定向查找
- 关注"未获认购"、"余下"等关键词
- 识别具体的处理安排描述
- 注意区分包销和配售安排

数值处理：
- 大数值使用千分位分隔符
- 百分比保留1位小数并加"%"
- 中文数词转换为阿拉伯数字

输出格式：严格按照字段名称输出，包含正确单位，一行一个字段。
"""
    
    def _load_recall_query(self) -> str:
        """加载未认购处理召回查询关键词"""
        return "未认购 弃购 处理方式 包销 配售 补偿安排 余下 未获认购"
    
    def _validate_specific_field(self, field_name: str, field_value: str) -> str:
        """未认购处理字段的特定验证"""
        if field_value == "文档未提及":
            return field_value
        
        # 未获认购股份数验证
        if "未获认购股份数" in field_name:
            formatted_shares = self._format_unsubscribed_shares(field_value)
            if formatted_shares:
                return formatted_shares
        
        # 未认购占比验证
        elif "未认购占比" in field_name:
            formatted_percentage = self._format_percentage(field_value)
            if formatted_percentage:
                return formatted_percentage
        
        # 未认购处理方式验证
        elif "未认购处理方式" in field_name:
            standardized_method = self._standardize_handling_method(field_value)
            return standardized_method
        
        return field_value
    
    def _format_unsubscribed_shares(self, value: str) -> str:
        """格式化未认购股份数"""
        try:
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
    
    def _format_percentage(self, value: str) -> str:
        """格式化未认购占比"""
        try:
            # 提取数字部分
            numbers = re.findall(r'[\d.]+', value)
            if not numbers:
                return value
            
            percentage = float(numbers[0])
            
            # 如果数字小于等于1，可能是小数形式
            if percentage <= 1 and "%" not in value:
                percentage *= 100
            
            return f"{percentage:.1f}%"
            
        except (ValueError, IndexError):
            # 确保有%符号
            if "%" not in value and any(char.isdigit() for char in value):
                return f"{value}%"
            return value
    
    def _standardize_handling_method(self, value: str) -> str:
        """标准化处理方式描述"""
        value_lower = value.lower()
        
        # 标准化常见的处理方式
        if any(word in value_lower for word in ['包销商', '包销', 'underwriter']):
            if any(word in value_lower for word in ['承购', '承销']):
                return "由包销商包销"
        
        if any(word in value_lower for word in ['补偿安排', '补偿']):
            return "受补偿安排所规限配售"
        
        if any(word in value_lower for word in ['尽办基准', '尽力配售', 'best effort']):
            return "按尽办基准配售"
        
        if any(word in value_lower for word in ['配售代理', '配售']):
            return "由配售代理配售"
        
        if any(word in value_lower for word in ['取消', '作废']):
            return "取消发行"
        
        if any(word in value_lower for word in ['延期', '推迟']):
            return "延期处理"
        
        # 如果无法标准化，返回原文
        return value
