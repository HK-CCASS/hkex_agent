# -*- coding: utf-8 -*-
"""
合股时间进程字段提取器

专门提取合股过程中的关键时间节点和期间信息。
支持时间序列解析、日期验证和事件进程跟踪。

作者: HKEX分析团队
版本: 1.0.0
"""

import logging
import re
from datetime import datetime, date
from typing import Optional, Dict, Any

from ..field_category_extractor import BaseFieldExtractor

logger = logging.getLogger(__name__)


class ConsolidationTimelineExtractor(BaseFieldExtractor):
    """
    合股时间进程字段提取器
    
    专门提取合股过程中的关键时间节点和期间信息。
    支持多种日期格式解析和时间逻辑验证。
    """

    def __init__(self):
        target_fields = [
            "股东特别大会日期",
            "并行买卖开始", 
            "并行买卖结束",
            "股票换领期",
            "指定经纪撮合期"
        ]
        super().__init__("合股时间进程", target_fields)
        logger.info("合股时间进程字段提取器初始化完成")

    def _load_system_prompt(self) -> str:
        return r"""
你是港股公告中的「合股时间进程」抽取专家。你的任务是从合股公告中精确提取所有关键时间节点和期间信息。

【目标字段（5）与格式要求】
1) 股东特别大会日期：YYYY-MM-DD格式，如"2025-10-03"
2) 并行买卖开始：YYYY-MM-DD格式，如"2025-10-22"
3) 并行买卖结束：YYYY-MM-DD格式，如"2025-11-12"
4) 股票换领期：期间格式，如"2025-10-08 至 2025-11-14"
5) 指定经纪撮合期：期间格式，如"2025-10-22 至 2025-11-12"

【关键时间节点识别】
1) 股东特别大会：
   - 关键词："股东特别大会"、"EGM"、"extraordinary general meeting"
   - 查找会议批准合股决议的具体日期

2) 并行买卖期：
   - 关键词："并行买卖"、"parallel trading"、"双柜台交易"
   - 合股前后股份同时在市场交易的期间
   - 通常包含明确的开始和结束日期

3) 股票换领期：
   - 关键词："股票换领"、"share exchange"、"股份换领"
   - 股东将旧股换取新股的期间
   - 可能与并行买卖期重叠

4) 指定经纪撮合期：
   - 关键词："指定经纪"、"designated broker"、"指定券商"
   - 通过指定经纪进行撮合交易的期间

【日期格式处理】
支持多种日期格式的识别和标准化：
- "2025年10月3日" → "2025-10-03"
- "3 October 2025" → "2025-10-03"
- "03/10/2025" → "2025-10-03"
- "2025-10-03" → 保持不变

【期间格式处理】
期间信息统一格式化为"开始日期 至 结束日期"：
- "2025年10月8日至2025年11月14日" → "2025-10-08 至 2025-11-14"
- "from 8 October 2025 to 14 November 2025" → "2025-10-08 至 2025-11-14"
- 支持各种分隔符："-"、"至"、"到"、"from...to"等

【时间逻辑验证】
验证时间节点的合理性：
- 股东大会通常在合股生效前召开
- 并行买卖开始应在合股生效后
- 各期间不应有明显的逻辑冲突
- 结束日期应晚于开始日期

【特殊情况处理】
1) 暂定日期：如"暂定2025年10月3日" → "2025-10-03（暂定）"
2) 待定日期：如"待股东大会批准后确定" → "待确定"
3) 已过期期间：仍按实际日期提取
4) 无明确期间：如只有开始无结束 → "2025-10-08 起"

【文档查找策略】
重点查找包含时间信息的章节：
- 重要日期摘要、时间表、日程安排
- 合股实施步骤、程序说明
- 股东须知、重要提醒
- 交易安排、市场公告

【输出格式严格要求】
- 单一日期：统一YYYY-MM-DD格式
- 期间：统一"开始日期 至 结束日期"格式
- 暂定信息：加"（暂定）"标注
- 无法确定：标注"文档未提及"
- 不输出相对时间或模糊描述
"""

    def _load_recall_query(self) -> str:
        return """
合股 时间 日期 股东特别大会 EGM extraordinary general meeting
并行买卖 parallel trading 双柜台 股票换领 share exchange
指定经纪 designated broker 撮合期 生效日期 effective date
2025年 2025 日程 时间表 timetable schedule 重要日期
"""

    def post_process_fields(self, extracted_fields: Dict[str, str], 
                          basic_info: Optional[Dict[str, Any]] = None) -> Dict[str, str]:
        """
        后处理提取的字段，进行日期格式标准化和时间逻辑验证
        
        Args:
            extracted_fields: 原始提取的字段
            basic_info: 基础信息（包含生效日期等）
            
        Returns:
            Dict[str, str]: 处理后的字段
        """
        try:
            processed = extracted_fields.copy()
            
            # 标准化各个时间字段
            processed["股东特别大会日期"] = self._normalize_date(
                extracted_fields.get("股东特别大会日期", "")
            )
            processed["并行买卖开始"] = self._normalize_date(
                extracted_fields.get("并行买卖开始", "")
            )
            processed["并行买卖结束"] = self._normalize_date(
                extracted_fields.get("并行买卖结束", "")
            )
            processed["股票换领期"] = self._normalize_period(
                extracted_fields.get("股票换领期", "")
            )
            processed["指定经纪撮合期"] = self._normalize_period(
                extracted_fields.get("指定经纪撮合期", "")
            )
            
            # 时间逻辑验证
            processed = self._validate_timeline_logic(processed, basic_info)
            
            logger.info("时间进程字段后处理完成")
            return processed
            
        except Exception as e:
            logger.error(f"时间进程字段后处理失败: {e}")
            return extracted_fields

    def _normalize_date(self, date_text: str) -> str:
        """
        标准化日期格式
        
        Args:
            date_text: 原始日期文本
            
        Returns:
            str: 标准化的日期格式 YYYY-MM-DD
        """
        try:
            if not date_text or date_text.strip() == "":
                return "文档未提及"
            
            # 如果已经是标准格式，检查并返回
            if re.match(r'^\d{4}-\d{2}-\d{2}', date_text):
                return date_text.split('（')[0]  # 去除可能的标注
            
            # 处理中文日期格式
            chinese_date = re.search(r'(\d{4})年(\d{1,2})月(\d{1,2})日', date_text)
            if chinese_date:
                year, month, day = chinese_date.groups()
                return f"{year}-{month.zfill(2)}-{day.zfill(2)}"
            
            # 处理英文日期格式
            english_patterns = [
                r'(\d{1,2})\s+(\w+)\s+(\d{4})',  # 3 October 2025
                r'(\w+)\s+(\d{1,2}),?\s+(\d{4})'  # October 3, 2025
            ]
            
            months = {
                'january': '01', 'february': '02', 'march': '03', 'april': '04',
                'may': '05', 'june': '06', 'july': '07', 'august': '08',
                'september': '09', 'october': '10', 'november': '11', 'december': '12'
            }
            
            for pattern in english_patterns:
                match = re.search(pattern, date_text.lower())
                if match:
                    groups = match.groups()
                    if groups[1].lower() in months:
                        if pattern.startswith(r'(\d'):  # Day Month Year
                            day, month_name, year = groups
                            month = months[month_name.lower()]
                            return f"{year}-{month}-{day.zfill(2)}"
                        else:  # Month Day, Year
                            month_name, day, year = groups
                            month = months[month_name.lower()]
                            return f"{year}-{month}-{day.zfill(2)}"
            
            # 处理数字分隔格式
            numeric_patterns = [
                r'(\d{1,2})/(\d{1,2})/(\d{4})',  # DD/MM/YYYY
                r'(\d{4})/(\d{1,2})/(\d{1,2})'   # YYYY/MM/DD
            ]
            
            for pattern in numeric_patterns:
                match = re.search(pattern, date_text)
                if match:
                    groups = match.groups()
                    if len(groups[0]) == 4:  # YYYY/MM/DD
                        year, month, day = groups
                    else:  # DD/MM/YYYY
                        day, month, year = groups
                    return f"{year}-{month.zfill(2)}-{day.zfill(2)}"
            
            # 检查是否包含待定、暂定等信息
            if any(keyword in date_text for keyword in ["待定", "暂定", "待确定", "pending", "tentative"]):
                return "待确定"
            
            return "文档未提及"
            
        except Exception as e:
            logger.warning(f"日期格式化失败: {e}")
            return "格式异常"

    def _normalize_period(self, period_text: str) -> str:
        """
        标准化期间格式
        
        Args:
            period_text: 原始期间文本
            
        Returns:
            str: 标准化的期间格式
        """
        try:
            if not period_text or period_text.strip() == "":
                return "文档未提及"
            
            # 如果已经是标准格式，返回
            if re.match(r'\d{4}-\d{2}-\d{2}\s+至\s+\d{4}-\d{2}-\d{2}', period_text):
                return period_text
            
            # 提取期间中的两个日期
            dates = []
            
            # 查找所有可能的日期
            date_patterns = [
                r'\d{4}年\d{1,2}月\d{1,2}日',
                r'\d{1,2}\s+\w+\s+\d{4}',
                r'\d{4}-\d{2}-\d{2}',
                r'\d{1,2}/\d{1,2}/\d{4}'
            ]
            
            for pattern in date_patterns:
                matches = re.findall(pattern, period_text)
                for match in matches:
                    normalized_date = self._normalize_date(match)
                    if normalized_date not in ["文档未提及", "格式异常", "待确定"]:
                        dates.append(normalized_date)
            
            # 如果找到两个日期，组成期间
            if len(dates) >= 2:
                # 排序确保开始日期在前
                dates.sort()
                return f"{dates[0]} 至 {dates[1]}"
            elif len(dates) == 1:
                # 只有一个日期，可能是开始日期
                if any(keyword in period_text for keyword in ["起", "开始", "from", "starting"]):
                    return f"{dates[0]} 起"
                else:
                    return dates[0]
            
            # 检查是否有特殊说明
            if any(keyword in period_text for keyword in ["待定", "暂定", "待确定"]):
                return "待确定"
            
            return "文档未提及"
            
        except Exception as e:
            logger.warning(f"期间格式化失败: {e}")
            return "格式异常"

    def _validate_timeline_logic(self, fields: Dict[str, str], 
                               basic_info: Optional[Dict[str, Any]] = None) -> Dict[str, str]:
        """
        验证时间线逻辑的合理性
        
        Args:
            fields: 时间字段字典
            basic_info: 基础信息
            
        Returns:
            Dict[str, str]: 验证后的字段
        """
        try:
            # 获取生效日期作为参考
            effective_date = None
            if basic_info and "生效日期" in basic_info:
                effective_date = self._parse_date_for_comparison(basic_info["生效日期"])
            
            # 验证并行买卖期间的逻辑
            parallel_start = self._parse_date_for_comparison(fields.get("并行买卖开始", ""))
            parallel_end = self._parse_date_for_comparison(fields.get("并行买卖结束", ""))
            
            if parallel_start and parallel_end and parallel_start > parallel_end:
                logger.warning("并行买卖期间逻辑异常：开始日期晚于结束日期")
            
            # 验证股票换领期的逻辑
            exchange_period = fields.get("股票换领期", "")
            if "至" in exchange_period:
                period_dates = exchange_period.split(" 至 ")
                if len(period_dates) == 2:
                    start_date = self._parse_date_for_comparison(period_dates[0])
                    end_date = self._parse_date_for_comparison(period_dates[1])
                    if start_date and end_date and start_date > end_date:
                        logger.warning("股票换领期逻辑异常：开始日期晚于结束日期")
            
            return fields
            
        except Exception as e:
            logger.warning(f"时间逻辑验证失败: {e}")
            return fields

    def _parse_date_for_comparison(self, date_str: str) -> Optional[date]:
        """
        解析日期字符串为date对象用于比较
        
        Args:
            date_str: 日期字符串
            
        Returns:
            Optional[date]: 解析的日期对象
        """
        try:
            if not date_str or date_str in ["文档未提及", "待确定", "格式异常"]:
                return None
            
            # 提取YYYY-MM-DD格式的日期
            match = re.search(r'(\d{4}-\d{2}-\d{2})', date_str)
            if match:
                date_str = match.group(1)
                return datetime.strptime(date_str, "%Y-%m-%d").date()
            
            return None
            
        except Exception:
            return None
