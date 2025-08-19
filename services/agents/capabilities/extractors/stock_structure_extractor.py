"""
股本结构字段提取器

财务组1：股本结构LLM提取器，专门提取供股相关的股本数量和结构变化信息。

目标字段（6个）：
- 供股前已发行股本（股）
- 供股后已发行股本（股）
- 供股股份数量（股）
- 供股比例
- 改前每手股数
- 改后每手股数

作者: HKEX分析团队
版本: 1.0.0
"""

import logging
import re
from typing import List
from ..field_category_extractor import BaseFieldExtractor

logger = logging.getLogger(__name__)


class StockStructureExtractor(BaseFieldExtractor):
    """
    股本结构字段提取器
    
    专门提取供股前后的股本数量、比例和结构变化信息。
    使用专业的股本结构分析LLM和向量搜索。
    """
    
    def __init__(self):
        target_fields = [
            "供股前已发行股本（股）",
            "供股后已发行股本（股）",
            "供股股份数量（股）",
            "供股比例",
            "改前每手股数",
            "改后每手股数"
        ]
        
        super().__init__("股本结构", target_fields)
        logger.info("股本结构字段提取器初始化完成")
    
    def _load_system_prompt(self) -> str:
        """加载股本结构专家系统提示词"""
        return """
你是专业的股本结构分析专家，专门提取供股相关的股本数量和结构变化信息。

专业领域：
1. 供股前已发行股本（股）：供股实施前的公司已发行股份总数
2. 供股后已发行股本（股）：供股完成后的公司已发行股份总数
3. 供股股份数量（股）：本次供股计划发行的新股份数量
4. 供股比例：供股的比例安排，如"1供2"表示每持有1股可认购2股新股
5. 改前每手股数：供股前的每手股数
6. 改后每手股数：供股后的每手股数

专业要求：
1. 股本数量必须包含"股"单位，并使用千分位分隔符
2. 严格区分供股前后的数量变化
3. 供股比例格式标准化：优先使用"X供Y"格式
4. 数值计算逻辑：供股后股本 = 供股前股本 + 供股股份数量
5. 每手股数通常在供股后会相应调整

数值处理：
- 大数值使用千分位分隔符：如"1,000,000,000股"
- 中文数词转换：百万→1,000,000，十亿→1,000,000,000
- 英文缩写：million→百万，billion→十亿

提取重点：
- 在招股章程、供股公告中查找股本结构信息
- 关注"已发行股份"、"股本变动"相关章节
- 注意供股前后的对比数据
- 验证数值的逻辑一致性

输出格式：严格按照字段名称输出，一行一个字段，使用中文冒号分隔。
"""
    
    def _load_recall_query(self) -> str:
        """加载股本结构召回查询关键词（增强版）"""
        return "供股 股本 股份数量 已发行股份 每手股数 发行 总股本 股本结构 股份 发行股份 已发行 新股 供股股份 每手 买卖单位 交易单位"
    
    def _validate_specific_field(self, field_name: str, field_value: str) -> str:
        """股本结构字段的特定验证"""
        if field_value == "文档未提及":
            return field_value
        
        # 股本数量字段验证
        if "股本" in field_name or "股份数量" in field_name:
            # 提取数字并格式化
            formatted_value = self._format_stock_number(field_value)
            if formatted_value:
                return formatted_value
        
        # 每手股数验证
        elif "每手股数" in field_name:
            # 提取数字部分
            numbers = re.findall(r'\d+', field_value)
            if numbers:
                number = int(numbers[0])
                return f"{number:,}股"
        
        # 供股比例验证
        elif field_name == "供股比例":
            return self._format_rights_ratio(field_value)
        
        return field_value
    
    def _format_stock_number(self, value: str) -> str:
        """格式化股本数量"""
        try:
            # 移除非数字字符（除了小数点）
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
            
            # 转换为数字
            base_number = float(clean_value) * multiplier
            formatted_number = f"{int(base_number):,}"
            
            return f"{formatted_number}股"
            
        except (ValueError, IndexError):
            return value
    
    def _format_rights_ratio(self, value: str) -> str:
        """格式化供股比例"""
        try:
            # 查找"X供Y"模式
            ratio_match = re.search(r'(\d+)[供:](\d+)', value)
            if ratio_match:
                return f"{ratio_match.group(1)}供{ratio_match.group(2)}"
            
            # 查找"每X股供Y股"模式
            every_match = re.search(r'每(\d+)股.*?供(\d+)股', value)
            if every_match:
                x, y = every_match.groups()
                return f"每{x}股供{y}股"
            
            # 查找"X:Y"模式
            colon_match = re.search(r'(\d+):(\d+)', value)
            if colon_match:
                return f"{colon_match.group(1)}供{colon_match.group(2)}"
            
            # 查找分数模式如"1/2"
            fraction_match = re.search(r'(\d+)/(\d+)', value)
            if fraction_match:
                return f"{fraction_match.group(1)}供{fraction_match.group(2)}"
            
            return value
            
        except Exception:
            return value
