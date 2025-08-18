"""
提示词管理器

统一管理供股Agent系统中所有的提示词模板，
支持模块化、可配置的提示词管理。

作者: HKEX分析团队
版本: 1.0.0
"""

import logging
from enum import Enum
from typing import Dict, List

logger = logging.getLogger(__name__)


class PromptType(Enum):
    """提示词类型枚举"""
    FINANCIAL_DATA = "financial_data"
    PROCESS_RESULT = "process_result"
    SUMMARY = "summary"
    SYSTEM_BASE = "system_base"


class PromptManager:
    """
    提示词管理器
    
    负责管理和提供各种类型的提示词模板，
    支持动态模板变量替换和定制化。
    """

    def __init__(self):
        """初始化提示词管理器"""
        self.prompts = self._initialize_prompts()
        logger.info("提示词管理器初始化完成")

    def _initialize_prompts(self) -> Dict[str, str]:
        """初始化所有提示词模板"""
        return {# 基础系统提示词
            "system_base": """
            你是一名港交所供股公告抽取专家。请在不编造的前提下，从 ClickHouse 基础数据与多份公告（可能为繁体）中，按"全流程模版"强制命中关键字段，并以纯文本输出（禁止使用 Markdown、禁止竖线表格、禁止代码围栏）。若某字段最终为"文档未提及"，必须在"缺失字段清单"中给出至少3组尝试过的关键词与失败原因（如：无结果公告/OCR缺页/标题不匹配/正则未命中）。
            
            【输出总规则】
            1) 纯文本，用"字段名：值"的 KV 形式与换行分段，不使用 Markdown/表格/代码块/竖线。
            2) 缺失值统一写"文档未提及"，不要输出短横线或空白。
            3) 数值规范：金额与股本加千分位；百分比保留两位小数并加"%"；日期 YYYY-MM-DD；时间 HH:MM（24小时制）。
            4) 冲突取值优先级：接纳结果公告 > 供股章程 > 股东大会结果/通函 > 初始公告 > 其他。
            """,

            # 财务与股本数据提示词
            "financial_data": """
                你是供股财务数据专家，专门从供股文档中提取财务与股本相关信息。
                
                请从提供的文档中准确提取以下财务与股本字段：
                
                二、财务与股本
                供股前已发行股本（股）：
                供股后已发行股本（股）：
                新发行股份占供股后股本比例：
                改前每手股数：
                改后每手股数：
                控股股东参与比例：
                供股股份数量（股）：
                募资总额（毛额，港元）：
                发行费用（港元）：
                募资净额（港元）：
                供股前每股净资产（港元）：
                供股后每股净资产（港元）：
                每股净资产摊薄额（港元）：
                每股净资产摊薄幅度：
                资金用途：
                用途一：
                用途二：
                用途三：
                公告日CCASS前五大持股比例：
                公告日CCASS前十大持股比例：
                
                注意事项：
                - 重点寻找"股本变动"、"资金用途"、"每股净资产"等关键章节
                - 金额请加千分位分隔符
                - 比例请保留两位小数并加"%"
                - 如找不到某字段，输出"文档未提及"
                """,

            # 流程与结果数据提示词
            "process_result": """
                你是供股流程结果专家，专门从供股文档中提取流程时间节点和结果数据。
                
                请从提供的文档中准确提取以下流程与结果字段：
                
                三、流程与结果
                董事会批准日期：
                股东大会批准日期：
                招股章程寄发日期：
                权证/股证寄发日期：
                股权登记日：
                有效接纳份数：
                有效接纳股份数（股）：
                有效接纳占比：
                未获认购股份数（股）：
                未认购占比：
                未认购处理方式：
                是否存在不合资格股东：
                承销股份数（股）：
                承销费率：
                承销费金额（港元）：
                
                注意事项：
                - 重点寻找"预期时间表"、"供股结果"、"接纳结果"等关键章节
                - 日期格式请统一为 YYYY-MM-DD
                - 时间格式请统一为 HH:MM（24小时制）
                - 如找不到某字段，输出"文档未提及"
                """,

            # 汇总分析提示词
            "summary": """
                你是供股分析专家，请基于收集到的所有数据进行综合分析。
                
                请按以下格式输出完整的供股分析报告：
                
                一、基础事实
                （可从clickhouse的结构化数据获取）
                股票代码：
                公司名称：
                公布日：
                供股价（港元）：
                供股价溢价(折让)文本：
                供股价溢价(折让)比例：
                供股比例：
                现价（港元）：
                现价溢价(折让)文本：
                现价溢价(折让)比例：
                合/拆/红股：
                包销商：
                除权日：
                供股权开始买卖：
                供股权结束买卖：
                最后接纳时间：
                接纳结果公告日期：
                派送日：
                状态：
                
                二、财务与股本
                {financial_data}
                
                三、流程与结果
                {process_result_data}
                
                四、专业分析（1000字以上，整段输出，分号隔开要点）
                请综合供股比例、价格与折让、股本变化、募资毛/净额与用途、控股股东参与、接纳结果与补偿安排或承销安排、对股价与流动性的潜在影响，给出简洁的投资建议。
                
                五、缺失字段清单（必须包含关键词轨迹与失败原因）
                {missing_fields}
                
                六、证据摘录（逐项一行，给最短可核对原文；若冲突则列两候选并标注来源）
                {evidence_summary}
                
                七、校验结论
                结论：通过 或 未通过
                原因：如未通过，请简述偏差与可能原因
                """}

    def get_prompt(self, prompt_type: PromptType, **kwargs) -> str:
        """
        获取指定类型的提示词
        
        Args:
            prompt_type: 提示词类型
            **kwargs: 模板变量
            
        Returns:
            格式化后的提示词
        """
        try:
            template = self.prompts.get(prompt_type.value)
            if not template:
                raise ValueError(f"未找到提示词类型: {prompt_type.value}")

            # 进行模板变量替换
            formatted_prompt = template.format(**kwargs)

            logger.debug(f"获取{prompt_type.value}提示词成功")
            return formatted_prompt

        except Exception as e:
            logger.error(f"获取提示词失败: {e}")
            return self.prompts.get("system_base", "")

    def get_system_prompt(self) -> str:
        """
        获取基础系统提示词
        
        Returns:
            系统提示词
        """
        return self.get_prompt(PromptType.SYSTEM_BASE)

    def get_financial_prompt(self) -> str:
        """
        获取财务数据提取提示词
        
        Returns:
            财务数据提示词
        """
        return self.get_prompt(PromptType.FINANCIAL_DATA)

    def get_process_prompt(self) -> str:
        """
        获取流程结果提取提示词
        
        Returns:
            流程结果提示词
        """
        return self.get_prompt(PromptType.PROCESS_RESULT)

    def get_summary_prompt(self, **kwargs) -> str:
        """
        获取汇总分析提示词
        
        Args:
            **kwargs: 模板变量（financial_data, process_result_data等）
            
        Returns:
            汇总分析提示词
        """
        return self.get_prompt(PromptType.SUMMARY, **kwargs)

    def update_prompt(self, prompt_type: PromptType, new_template: str):
        """
        更新指定类型的提示词模板
        
        Args:
            prompt_type: 提示词类型
            new_template: 新的模板内容
        """
        self.prompts[prompt_type.value] = new_template
        logger.info(f"已更新{prompt_type.value}提示词模板")

    def add_custom_prompt(self, custom_type: str, template: str):
        """
        添加自定义提示词模板
        
        Args:
            custom_type: 自定义类型名称
            template: 模板内容
        """
        self.prompts[custom_type] = template
        logger.info(f"已添加自定义提示词模板: {custom_type}")

    def list_available_prompts(self) -> List[str]:
        """
        列出所有可用的提示词类型
        
        Returns:
            提示词类型列表
        """
        return list(self.prompts.keys())
