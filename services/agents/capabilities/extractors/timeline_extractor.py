"""
时间节点字段提取器

流程组1：时间节点LLM提取器，专门提取供股流程中的关键时间节点和批准日期。

目标字段（5个）：
- 董事会批准日期
- 股东大会批准日期
- 招股章程寄发日期
- 权证/股证寄发日期
- 股权登记日

作者: HKEX分析团队
版本: 1.0.0
"""

import logging
import re
from datetime import datetime
from typing import List
from ..field_category_extractor import BaseFieldExtractor

logger = logging.getLogger(__name__)


class TimelineExtractor(BaseFieldExtractor):
    """
    时间节点字段提取器
    
    专门提取供股流程中的关键时间节点，包括批准日期、寄发日期、登记日等。
    使用专业的流程时间分析LLM和向量搜索。
    """
    
    def __init__(self):
        target_fields = [
            "董事会批准日期",
            "股东大会批准日期",
            "招股章程寄发日期",
            "权证/股证寄发日期",
            "股权登记日"
        ]
        
        super().__init__("时间节点", target_fields)
        logger.info("时间节点字段提取器初始化完成")
    
    def _load_system_prompt(self) -> str:
        """加载时间节点专家系统提示词"""
        return """
你是专业的供股流程时间分析专家，专门提取供股过程中的关键时间节点和批准日期。

专业领域：
1. 董事会批准日期：董事会决议批准供股方案的日期
2. 股东大会批准日期：股东大会决议批准供股方案的日期
3. 招股章程寄发日期：向股东寄发招股章程的日期
4. 权证/股证寄发日期：向股东寄发供股权证的日期
5. 股权登记日：确定有权参与供股的股东的登记截止日

专业要求：
1. 日期格式统一为YYYY-MM-DD标准格式
2. 中文日期自动转换：2024年1月15日 → 2024-01-15
3. 英文日期转换：15 January 2024 → 2024-01-15
4. 区分董事会和股东大会的不同批准日期
5. 注意寄发日期的准确性和时序逻辑

时间逻辑验证：
- 董事会批准通常在股东大会批准之前
- 股权登记日通常在权证寄发之前
- 招股章程寄发通常在权证寄发之前或同时

提取重点：
- 在会议决议、时间表、公告中查找准确日期
- 关注"预期时间表"、"重要日期"章节
- 注意"记录日期"、"登记日"的表述
- 验证时间序列的合理性

日期识别模式：
- 中文：XXXX年XX月XX日
- 数字：YYYY-MM-DD、DD/MM/YYYY
- 英文：DD Month YYYY
- 相对时间：公告后X个工作日

输出格式：严格按照字段名称输出日期，格式YYYY-MM-DD，一行一个字段。
"""
    
    def _load_recall_query(self) -> str:
        """加载时间节点召回查询关键词（增强版）"""
        return "董事会 股东大会 批准 决议 寄发 登记日 时间表 预期时间 重要日期 批准日期 决议日期 寄发日期 招股章程 权证 股证 时间安排 日程"
    
    def _validate_specific_field(self, field_name: str, field_value: str) -> str:
        """时间节点字段的特定验证"""
        if field_value == "文档未提及":
            return field_value
        
        # 尝试解析和标准化日期
        standardized_date = self._parse_and_format_date(field_value)
        if standardized_date:
            return standardized_date
        
        return field_value
    
    def _parse_and_format_date(self, date_string: str) -> str:
        """解析和格式化日期字符串"""
        try:
            # 清理输入字符串
            clean_date = date_string.strip()
            
            # 模式1：中文日期格式 - XXXX年XX月XX日
            chinese_pattern = r'(\d{4})年(\d{1,2})月(\d{1,2})日'
            chinese_match = re.search(chinese_pattern, clean_date)
            if chinese_match:
                year, month, day = chinese_match.groups()
                return f"{year}-{month.zfill(2)}-{day.zfill(2)}"
            
            # 模式2：标准日期格式 - YYYY-MM-DD
            standard_pattern = r'(\d{4})-(\d{1,2})-(\d{1,2})'
            standard_match = re.search(standard_pattern, clean_date)
            if standard_match:
                year, month, day = standard_match.groups()
                return f"{year}-{month.zfill(2)}-{day.zfill(2)}"
            
            # 模式3：斜杠分隔 - DD/MM/YYYY 或 MM/DD/YYYY
            slash_pattern = r'(\d{1,2})/(\d{1,2})/(\d{4})'
            slash_match = re.search(slash_pattern, clean_date)
            if slash_match:
                part1, part2, year = slash_match.groups()
                # 假设DD/MM/YYYY格式（欧洲风格）
                day, month = part1, part2
                if int(month) > 12:  # 如果月份>12，则应该是MM/DD/YYYY
                    day, month = part2, part1
                return f"{year}-{month.zfill(2)}-{day.zfill(2)}"
            
            # 模式4：点分隔 - DD.MM.YYYY
            dot_pattern = r'(\d{1,2})\.(\d{1,2})\.(\d{4})'
            dot_match = re.search(dot_pattern, clean_date)
            if dot_match:
                day, month, year = dot_match.groups()
                return f"{year}-{month.zfill(2)}-{day.zfill(2)}"
            
            # 模式5：英文月份格式
            english_months = {
                'january': '01', 'february': '02', 'march': '03', 'april': '04',
                'may': '05', 'june': '06', 'july': '07', 'august': '08',
                'september': '09', 'october': '10', 'november': '11', 'december': '12',
                'jan': '01', 'feb': '02', 'mar': '03', 'apr': '04',
                'jun': '06', 'jul': '07', 'aug': '08', 'sep': '09',
                'oct': '10', 'nov': '11', 'dec': '12'
            }
            
            english_pattern = r'(\d{1,2})\s+([a-zA-Z]+)\s+(\d{4})'
            english_match = re.search(english_pattern, clean_date.lower())
            if english_match:
                day, month_name, year = english_match.groups()
                month_num = english_months.get(month_name.lower())
                if month_num:
                    return f"{year}-{month_num}-{day.zfill(2)}"
            
            # 模式6：仅包含数字的日期（尝试YYYYMMDD格式）
            number_only = re.sub(r'[^\d]', '', clean_date)
            if len(number_only) == 8:
                year = number_only[:4]
                month = number_only[4:6]
                day = number_only[6:8]
                # 验证日期有效性
                if 1 <= int(month) <= 12 and 1 <= int(day) <= 31:
                    return f"{year}-{month}-{day}"
            
            # 如果都无法匹配，返回None
            return None
            
        except (ValueError, AttributeError) as e:
            logger.debug(f"日期解析失败: {date_string}, 错误: {e}")
            return None
    
    def _validate_date_logic(self, extracted_dates: dict) -> dict:
        """验证日期的逻辑合理性"""
        try:
            # 检查董事会批准是否在股东大会批准之前
            if (extracted_dates.get("董事会批准日期") != "文档未提及" and 
                extracted_dates.get("股东大会批准日期") != "文档未提及"):
                
                board_date = extracted_dates["董事会批准日期"]
                shareholder_date = extracted_dates["股东大会批准日期"]
                
                if board_date > shareholder_date:
                    logger.warning(f"时间逻辑异常：董事会批准日期({board_date})晚于股东大会批准日期({shareholder_date})")
            
            return extracted_dates
            
        except Exception as e:
            logger.debug(f"日期逻辑验证失败: {e}")
            return extracted_dates
