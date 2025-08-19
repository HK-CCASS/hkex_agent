"""
资金用途字段提取器

财务组3：资金用途LLM提取器，专门提取募集资金的具体用途和投资方向信息。

目标字段（4个）：
- 资金用途
- 投资方向
- 偿还债务金额（港元）
- 营运资金比例

作者: HKEX分析团队
版本: 1.0.0
"""

import logging
import re
from typing import List
from ..field_category_extractor import BaseFieldExtractor

logger = logging.getLogger(__name__)


class FundUsageExtractor(BaseFieldExtractor):
    """
    资金用途字段提取器
    
    专门提取募集资金的具体用途、投资方向和资金分配信息。
    使用专业的资金用途分析LLM和向量搜索。
    """
    
    def __init__(self):
        target_fields = [
            "资金用途",
            "投资方向",
            "偿还债务金额（港元）",
            "营运资金比例"
        ]
        
        super().__init__("资金用途", target_fields)
        logger.info("资金用途字段提取器初始化完成")
    
    def _load_system_prompt(self) -> str:
        """加载资金用途专家系统提示词"""
        return """
你是专业的资金用途分析专家，专门提取募集资金的用途和投资方向信息。

专业领域：
1. 资金用途：募集资金的具体用途说明（详细描述）
2. 投资方向：募集资金的主要投资方向（概括性描述）
3. 偿还债务金额（港元）：用于偿还债务的资金金额
4. 营运资金比例：用作营运资金的资金比例

专业要求：
1. 资金用途：提供详细的文字描述，不超过300字
2. 投资方向：概括性描述主要投资领域
3. 偿还债务金额：具体金额，港元单位，使用千分位分隔符
4. 营运资金比例：百分比格式，保留1位小数

常见用途类型：
- 业务扩展和发展
- 技术研发投入
- 市场拓展
- 设备采购和升级
- 偿还银行贷款
- 营运资金补充
- 收购兼并
- 基础设施建设

提取重点：
- 在"募集资金用途"、"资金运用"章节查找
- 关注具体的金额分配和比例
- 注意用途的优先级排序
- 识别主要和次要用途

数值处理：
- 金额使用千分位分隔符
- 百分比保留1位小数并加"%"符号
- 中文数词转换为阿拉伯数字

输出格式：严格按照字段名称输出，一行一个字段，使用中文冒号分隔。
"""
    
    def _load_recall_query(self) -> str:
        """加载资金用途召回查询关键词"""
        return "资金用途 投资方向 偿还债务 营运资金 募集资金 业务发展 用途分配"
    
    def _validate_specific_field(self, field_name: str, field_value: str) -> str:
        """资金用途字段的特定验证"""
        if field_value == "文档未提及":
            return field_value
        
        # 偿还债务金额验证
        if "偿还债务金额" in field_name:
            formatted_amount = self._format_debt_amount(field_value)
            if formatted_amount:
                return formatted_amount
        
        # 营运资金比例验证
        elif "营运资金比例" in field_name:
            formatted_percentage = self._format_percentage(field_value)
            if formatted_percentage:
                return formatted_percentage
        
        # 资金用途文本长度控制
        elif field_name == "资金用途":
            if len(field_value) > 300:
                return field_value[:300] + "..."
        
        return field_value
    
    def _format_debt_amount(self, value: str) -> str:
        """格式化偿还债务金额"""
        try:
            # 提取数字部分
            numbers = re.findall(r'[\d.]+', value)
            if not numbers:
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
            base_amount = float(numbers[0]) * multiplier
            formatted_amount = f"{base_amount:,.0f}"
            
            return f"{formatted_amount}港元"
            
        except (ValueError, IndexError):
            # 确保有港元单位
            if "港元" not in value and "HK$" not in value:
                return f"{value}港元"
            return value
    
    def _format_percentage(self, value: str) -> str:
        """格式化百分比"""
        try:
            # 提取数字部分
            numbers = re.findall(r'[\d.]+', value)
            if not numbers:
                return value
            
            percentage = float(numbers[0])
            
            # 如果数字大于100，可能是小数形式（如0.3表示30%）
            if percentage <= 1 and "%" not in value:
                percentage *= 100
            
            return f"{percentage:.1f}%"
            
        except (ValueError, IndexError):
            # 确保有%符号
            if "%" not in value:
                return f"{value}%"
            return value
