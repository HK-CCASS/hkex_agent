"""
股权结构字段提取器

财务组4：股权结构LLM提取器，专门提取股东持股和参与情况信息。

目标字段（4个）：
- CCASS持股占比
- 控股股东参与比例
- 公众持股量
- 机构投资者占比

作者: HKEX分析团队
版本: 1.0.0
"""

import logging
import re
from typing import List
from ..field_category_extractor import BaseFieldExtractor

logger = logging.getLogger(__name__)


class OwnershipExtractor(BaseFieldExtractor):
    """
    股权结构字段提取器
    
    专门提取股东持股结构、CCASS持股和参与情况信息。
    使用专业的股权结构分析LLM和向量搜索。
    """
    
    def __init__(self):
        target_fields = [
            "CCASS持股占比",
            "控股股东参与比例", 
            "公众持股量",
            "机构投资者占比"
        ]
        
        super().__init__("股权结构", target_fields)
        logger.info("股权结构字段提取器初始化完成")
    
    def _load_system_prompt(self) -> str:
        """加载股权结构专家系统提示词"""
        return """
你是专业的股权结构分析专家，专门提取股东持股和参与情况信息。

专业领域：
1. CCASS持股占比：CCASS系统内的持股比例
2. 控股股东参与比例：控股股东参与供股的比例
3. 公众持股量：公众股东持有的股份比例
4. 机构投资者占比：机构投资者持有的股份比例

专业要求：
1. 所有比例都使用百分比格式，保留1位小数
2. CCASS指香港中央结算系统
3. 控股股东通常指持股50%以上的股东
4. 公众持股量指非关联股东的持股
5. 机构投资者包括基金、保险、银行等

数据来源：
- CCASS持股统计报告
- 股东名册和持股分析
- 供股参与情况公告
- 机构投资者披露文件

提取重点：
- 在持股结构、CCASS统计章节查找
- 关注"前十大股东"、"主要股东"信息
- 注意供股前后的持股变化
- 识别关联方和非关联方持股

百分比处理：
- 保留1位小数：75.2%
- 小数形式转换：0.752 → 75.2%
- 分数形式转换：3/4 → 75.0%

输出格式：严格按照字段名称输出百分比，一行一个字段，使用中文冒号分隔。
"""
    
    def _load_recall_query(self) -> str:
        """加载股权结构召回查询关键词（增强版）"""
        return "CCASS 控股股东 公众持股 机构投资者 持股比例 股东结构 中央结算 股东 持股 公众股东 机构 投资者 大股东 控制权 股份持有"
    
    def _validate_specific_field(self, field_name: str, field_value: str) -> str:
        """股权结构字段的特定验证"""
        if field_value == "文档未提及":
            return field_value
        
        # 所有字段都是百分比格式
        formatted_percentage = self._format_ownership_percentage(field_value)
        if formatted_percentage:
            return formatted_percentage
        
        return field_value
    
    def _format_ownership_percentage(self, value: str) -> str:
        """格式化持股百分比"""
        try:
            # 提取数字部分
            numbers = re.findall(r'[\d.]+', value)
            if not numbers:
                return value
            
            percentage = float(numbers[0])
            
            # 处理不同的数值形式
            if percentage <= 1 and "%" not in value:
                # 小数形式：0.752 → 75.2%
                percentage *= 100
            elif percentage > 100:
                # 可能是错误的格式，保持原值
                return value
            
            # 格式化为1位小数的百分比
            return f"{percentage:.1f}%"
            
        except (ValueError, IndexError):
            # 处理分数形式
            if "/" in value:
                try:
                    fraction_parts = value.split("/")
                    if len(fraction_parts) == 2:
                        numerator = float(re.findall(r'[\d.]+', fraction_parts[0])[0])
                        denominator = float(re.findall(r'[\d.]+', fraction_parts[1])[0])
                        percentage = (numerator / denominator) * 100
                        return f"{percentage:.1f}%"
                except:
                    pass
            
            # 确保有%符号
            if "%" not in value and any(char.isdigit() for char in value):
                return f"{value}%"
            
            return value
