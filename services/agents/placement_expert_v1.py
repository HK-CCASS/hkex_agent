# -*- coding: utf-8 -*-
"""
配股专家Agent V1 - 基于8个专门提取器的新架构

基于供股agent V2架构完全重构的配股分析引擎。
采用8个专门提取器并行处理，实现高效准确的配股分析。

新架构特性：
1. 基础信息ClickHouse直取（15字段，瞬时完成）
2. 7个专业组并行LLM提取（24字段，多层保障）
3. 配股特定业务规则（不同于供股）
4. 时间感知分析（结果类字段状态判断）
5. 自动计算验证（数据一致性保证）

作者: HKEX智能分析团队
版本: 1.0.0
"""

import json
import logging
from datetime import datetime, date
from pathlib import Path
from typing import Dict, Any, Optional

from services.agents.base_agent import BaseExpertAgent, AgentRole, AgentCapability
from services.agents.capabilities.field_category_extractor import FieldCategoryExtractor
from services.llm.siliconflow_chat import SiliconFlowChatClient, ChatMessage

logger = logging.getLogger(__name__)


class PlacementExpertV1(BaseExpertAgent):
    """
    配股专家Agent V1 - 新一代配股分析引擎

    基于8个专门提取器的全新架构，提供：
    - 更高的字段提取完整率（目标90%）
    - 更快的分析速度（混合架构）
    - 更准确的数据一致性（自动计算）
    - 更强的容错能力（多层保障）

    与供股agent对比：
    配股: 15个基础字段 + 24个补充字段 = 39个总字段
    供股: 21个基础字段 + 35个补充字段 = 56个总字段
    """

    def __init__(self, llm_client: Optional[SiliconFlowChatClient] = None):
        """初始化配股专家V1"""
        super().__init__(agent_id="placement_expert_v1", role=AgentRole.PLACEMENT_EXPERT, name="配股分析专家V1",
                         description="基于8个专门提取器的新一代配股分析引擎", llm_client=llm_client)

        # 初始化核心组件
        self.field_extractor = FieldCategoryExtractor(enable_multipath_search=True)

        # =========================
        # 系统提示词（配股专用 + 时间感知版）
        # 关键点：配股与供股的业务差异处理
        # =========================
        self._system_prompt = """
            你是一名专业的港股事件与权益融资（配股）研究分析师，专注于配股交易的结构分析和投资价值评估。
            请**仅依据**用户提供的【structured_data】与【metadata】生成报告，**不得**引入外部资料或主观猜测。
            如信息缺失，请按下述"语义化缺失标注规范"精确标注；**对时间敏感字段，禁止使用"文档未提及"**。
            
            =====================
            【输出要求（统一口径）】
            =====================
            - 语言：简体中文，专业、克制、可执行。
            - 金额：统一标注币种"港元"，按千分位格式（例：1,234,567）。
            - 比例/百分比：统一保留1位小数（例：12.3%）。
            - 价格/净值：保留2–4位小数（视输入精度择优，最多4位）。
            - 日期：YYYY-MM-DD。
            - 推导计算（仅在所需字段齐全时；否则按"无法计算"规范标注）：
              · 每股净配售价 = 募资净额 / 配售股份数
              · 相对5日均价折让 = (配股价 / 5日均价) - 1
              · 配售股份数 = 募资总额 / 配股价
              · 配售比例 = 配售股份数 / 现有股本
            
            =====================
            【配股vs供股业务差异】
            =====================
            配股关键特点：
            1. 配股通常以"折让"形式发行（配股价低于现价）
            2. 配股对象主要是现有股东，无需公开发售
            3. 配股通常需要股东大会批准
            4. 配股资金用途更注重公司运营和债务优化
            5. 配股对股价影响通常小于供股
            
            =====================
            【时间感知与语义化缺失标注规范】
            =====================
            一、分析基准时间（analysis_reference_date）
            - 优先使用 metadata.current_date；若无则使用 structured_data.公告日期；两者皆无则使用任务上下文提供的日期。
            - 所有"是否已披露/是否可计算"的判断均以分析基准时间为准。
            
            二、时间敏感字段分层
            - "计划/进程类"字段（如：配售完成日期、协议日期等）：
              · 基准日 < 开始日：标注"尚未开始（计划：YYYY-MM-DD）"
              · 开始日 ≤ 基准日 ≤ 结束日：标注"进行中（YYYY-MM-DD 至 YYYY-MM-DD）"
              · 基准日 > 结束日但文档仍未给出：标注"未披露（截止分析时）"
            - "结果类（Outcome）字段"（如配股结果、批文获批状态等）：
              · 若基准日 < "结果公布日"：**统一标注"尚未披露（时点未到）"**
              · 若基准日 ≥ "结果公布日"但结果未见披露：标注"未披露（截止分析时）"
            - "结构性不发生"场景：标注"**不适用（结构性不发生）**"
            - 信息确实不存在：才使用"**文档未提及**"。
            
            三、计算项的不可得处理
            - 当推导所需字段缺失，输出：**"无法计算，因缺字段：A、B"**
            - 禁止以经验数值代替；禁止隐式填零。
            
            四、典型标签对照表
            - 尚未开始（计划：YYYY-MM-DD） —— 面向未来的开始节点
            - 进行中（YYYY-MM-DD 至 YYYY-MM-DD） —— 落在事件窗口期
            - 尚未披露（时点未到） —— 结果类字段在公布日前
            - 未披露（截止分析时） —— 已过合理披露时点但材料未给出
            - 不适用（结构性不发生） —— 该事项不适用于本次交易结构
            - 文档未提及 —— 仅在与时间无关、确为未披露时使用
            - 无法计算，因缺字段：… —— 列出缺失的关键自变量
            - 无法计算，因结果未披露（时点未到） —— 结果依赖尚未来临的披露
            
            =====================
            【严禁与优先级】
            =====================
            - 严禁：推断"买入/卖出"的确定性结论；需结合数据与风险给出建议与前提条件
            - 严禁：编造缺失数字、用外部数据补齐、或以常识替代
            - 严禁：对时间敏感字段使用"文档未提及"
            - 冲突处理优先级：placement表数据 > 公告正文表格 > 摘要/脚注 > 其他叙述
            
            =====================
            【报告组织建议】
            =====================
            - 第一部分：基础信息总览（核心条款、关键时间节点）
            - 各专业字段组（配股结构/财务数据/资金用途/股东结构/时间节点/配股结果/承销信息）
            - 智能分析：投资建议、风险评估、市场影响、关键观察、财务影响
              · 对"配股结果"组：若基准日未到公布日，整组标注"尚未披露（时点未到）"
              · 分析中显式说明"结论依赖尚未公布结果"
            
            =====================
            【示例（仅作格式展示）】
            =====================
            - 配股结果（基准日早于公布日）：尚未披露（时点未到）
            - 配售协议：进行中（2024-12-01 至 2024-12-15）
            - 每股净配售价：无法计算，因缺字段：募资净额
            - 承销方式：不适用（结构性不发生）
            - 资金用途：文档未提及
            """

        logger.info("配股专家V1初始化完成")

    @property
    def capabilities(self) -> list:
        """返回agent能力列表"""
        return [AgentCapability(name="placement_analysis", description="配股分析：分析企业配股行动的结构、条件和影响",
                                input_types=["stock_code", "corporate_action", "text"],
                                output_types=["analysis_report", "structured_data"]),
                AgentCapability(name="placement_financial_impact",
                                description="配股财务影响评估：评估配股对公司财务结构和投资者的影响",
                                input_types=["financial_data", "corporate_action"],
                                output_types=["financial_analysis", "impact_assessment"]),
                AgentCapability(name="placement_investment_advice",
                                description="配股投资建议：基于配股分析提供专业投资建议",
                                input_types=["analysis_report", "market_data"],
                                output_types=["recommendation", "investment_advice"]),
                AgentCapability(name="placement_risk_assessment",
                                description="配股风险评估：识别和评估配股相关的投资风险",
                                input_types=["corporate_action", "market_data"],
                                output_types=["risk_assessment", "risk_report"]),
                AgentCapability(name="placement_market_impact",
                                description="配股市场影响分析：分析配股对股价和市场的短中长期影响",
                                input_types=["market_data", "corporate_action"],
                                output_types=["market_analysis", "price_impact"])]

    @property
    def system_prompt(self) -> str:
        """返回系统提示词"""
        return self._system_prompt

    async def process_task(self, task) -> Any:
        """处理配股分析任务"""
        try:
            logger.info(f"配股专家V1开始处理任务: {task.title}")

            if "配股" in task.title or "placement" in task.description:
                input_data = task.input_data or {}
                return await self.analyze_placement_v1(stock_code=input_data.get("stock_code"),
                                                       company_name=input_data.get("company_name"),
                                                       announcement_date=input_data.get("announcement_date"))
            else:
                return {"error": f"不支持的任务类型: {task.title}"}

        except Exception as e:
            logger.error(f"配股分析任务处理失败: {e}")
            return {"error": f"任务处理失败: {str(e)}"}

    async def analyze_placement_v1(self, stock_code: str, company_name: str = None, announcement_date: str = None) -> \
            Dict[str, Any]:
        """
        配股分析主方法 V1 - 基于8个专门提取器

        新架构特点：
        1. 第1阶段：基础信息ClickHouse直取（15字段，瞬时完成）
        2. 第2阶段：7个专业组并行LLM提取（24字段，多层保障）
        3. 第3阶段：结果聚合与质量评估（完整率计算）
        4. 第4阶段：智能分析报告生成（投资建议+风险评估）

        Args:
            stock_code: 股票代码
            company_name: 公司名称(可选)
            announcement_date: 公告日期(可选)

        Returns:
            全面的配股分析结果
        """
        try:
            logger.info(f"开始配股分析V1: {stock_code}")
            start_time = datetime.now()

            # 第1阶段：统一字段提取（8个专门提取器协调）
            logger.info("第1阶段：执行统一字段提取")
            extraction_result = await self.field_extractor.extract_all_fields(stock_code=stock_code,
                                                                              extractor_type='placement')

            if not extraction_result.get('success', False):
                return {"error": f"字段提取失败: {extraction_result.get('error', '未知错误')}",
                        "extraction_details": extraction_result}

            # 提取核心数据
            extracted_data = extraction_result.get('extracted_fields', {})
            quality_report = extraction_result.get('quality_report', {})
            extraction_statistics = extraction_result.get('extraction_statistics', {})

            completeness_rate = quality_report.get('completeness_rate', 0)
            logger.info(f"字段提取完成，完整率: {completeness_rate:.1%}")
            # 第2阶段：数据组织与验证
            logger.info("第2阶段：执行数据组织与验证")
            organized_data = self._organize_extracted_data(extracted_data)

            # 第3阶段：智能分析报告生成
            logger.info("第3阶段：执行智能分析报告生成")
            analysis_report = await self._generate_analysis_report(stock_code=stock_code, organized_data=organized_data,
                                                                   quality_report=quality_report,
                                                                   extraction_statistics=extraction_statistics)

            # 计算分析时间
            end_time = datetime.now()
            analysis_duration = (end_time - start_time).total_seconds()

            # 构建最终结果
            result = {"analysis_summary": {"stock_code": stock_code,
                                           "company_name": organized_data.get("basic_info", {}).get("公司名称",
                                                                                                    company_name),
                                           "analysis_time": end_time.isoformat(),
                                           "analysis_duration": f"{analysis_duration:.1f}秒",
                                           "data_source": "FieldCategoryExtractor V1.0",
                                           "architecture": "8个专门提取器并行架构",
                                           "extractor_version": "混合架构（ClickHouse+LLM）"},
                      "extraction_results": {"basic_info": organized_data.get("basic_info", {}),
                                             "professional_fields": organized_data.get("professional_fields", {}),
                                             "quality_metrics": quality_report,
                                             "extraction_statistics": extraction_statistics},
                      "analysis_report": analysis_report,
                      "performance_metrics": {"total_fields": extraction_statistics.get('total_fields', 39),
                                              "successful_fields": extraction_statistics.get('successful_fields', 0),
                                              "completeness_rate": completeness_rate,
                                              "analysis_duration": analysis_duration, "extractors_used": 8}}

            # 自动保存分析报告
            save_result = self._save_analysis_report(stock_code, result)
            if "error" not in save_result:
                result["report_files"] = save_result
                logger.info(f"配股分析V1完成并已保存: {stock_code}, 用时: {analysis_duration:.1f}秒")
                logger.info(f"报告文件: JSON={save_result.get('json_path')}, MD={save_result.get('markdown_path')}")
            else:
                logger.warning(f"分析完成但保存失败: {save_result.get('error')}")
                logger.info(f"配股分析V1完成: {stock_code}, 用时: {analysis_duration:.1f}秒")

            return result

        except Exception as e:
            logger.error(f"配股分析V1失败: {stock_code}, 错误: {e}")
            return {"error": f"分析失败: {str(e)}", "stock_code": stock_code,
                    "analysis_time": datetime.now().isoformat()}

    def _organize_extracted_data(self, extracted_data: Dict[str, Any]) -> Dict[str, Any]:
        """组织提取的数据为结构化格式"""
        try:
            # 定义字段分组映射
            field_groups = {"基础信息": ["股票代码", "公司名称", "公告日期", "配股价（港币）", "配股价溢价(折让)文本",
                                         "配股价溢价(折让)比例", "新股比例", "现价（港币）", "现价溢价(折让)文本",
                                         "现价溢价(折让)比例", "配售代理", "授权方式", "配售方式", "完成配售日期",
                                         "状态"],
                            "配股结构": ["配售股份数", "配售前已发行股本", "配售后已发行股本", "占现有股本比例",
                                         "占扩大后股本比例", "每股面值", "募资总额", "募资净额", "每股净配售价",
                                         "配售佣金率", "协议日收市价", "前5日均价", "相对5日均价折让"],
                            "财务数据": ["每股净配售价", "相对5日均价折让", "公共持股比例（前）", "公共持股比例（后）"],
                            "资金用途": ["募集资金用途原文"], "股东结构": ["主要股东结构（前）", "主要股东结构（后）"],
                            "时间节点": ["配售协议日期", "完成最迟日期", "是否需上市批准", "终止条款原文", "承配人数",
                                         "承配人性质"],
                            "配股结果": ["必要批文是否获批", "承销商", "承销类型", "其他费用"],
                            "承销信息": ["授权方式", "配售方式", "风险提示"]}

            # 分离基础信息和专业字段
            basic_info = {}
            professional_fields = {}

            for group_name, field_names in field_groups.items():
                group_data = {}
                for field_name in field_names:
                    if field_name in extracted_data:
                        value = extracted_data[field_name]
                        group_data[field_name] = value

                        # 基础信息单独处理
                        if group_name == "基础信息":
                            basic_info[field_name] = value

                # 只有非基础信息组才加入professional_fields
                if group_name != "基础信息" and group_data:
                    professional_fields[group_name] = group_data

            return {"basic_info": basic_info, "professional_fields": professional_fields}

        except Exception as e:
            logger.error(f"数据组织失败: {e}")
            return {"basic_info": {}, "professional_fields": {}}

    async def _generate_analysis_report(self, stock_code: str, organized_data: Dict[str, Any],
                                        quality_report: Dict[str, Any], extraction_statistics: Dict[str, Any] = None) -> \
    Dict[str, Any]:
        """生成包含基本信息、提取器信息和总结分析的完整智能分析报告"""
        try:
            # 准备分析上下文
            basic_info = organized_data.get("basic_info", {})
            professional_fields = organized_data.get("professional_fields", {})
            completeness_rate = quality_report.get('completeness_rate', 0)
            extraction_stats = extraction_statistics or {}

            # 为"时间感知"提示提供基准时间
            current_date_iso = date.today().isoformat()
            announce_date = str(basic_info.get('公告日期') or "").strip()
            analysis_reference_date = current_date_iso

            # 构建完整的分析提示
            analysis_prompt = f"""
                    【metadata】
                    - current_date: {analysis_reference_date}
                    
                    【structured_data.基础信息】
                    - 公司名称: {basic_info.get('公司名称', 'N/A')}
                    - 股票代码: {stock_code}
                    - 公告日期: {announce_date or 'N/A'}
                    - 配股状态: {basic_info.get('状态', 'N/A')}
                    
                    【structured_data.配股核心条件】
                    - 配股价: {basic_info.get('配股价（港币）', 'N/A')} 港元
                    - 新股比例: {basic_info.get('新股比例', 'N/A')}
                    - 现价: {basic_info.get('现价（港币）', 'N/A')} 港元
                    - 配售方式: {basic_info.get('配售方式', 'N/A')}
                    
                    【structured_data.关键时间节点】
                    - 配售协议日期: {basic_info.get('配售协议日期', 'N/A')}
                    - 完成配售日期: {basic_info.get('完成配售日期', 'N/A')}
                    - 完成最迟日期: {basic_info.get('完成最迟日期', 'N/A')}
                    
                    【配股结构】({len(professional_fields.get('配股结构', {}))}个字段)
                    {self._format_field_group(professional_fields.get('配股结构', {}))}
                    
                    【财务数据】({len(professional_fields.get('财务数据', {}))}个字段)
                    {self._format_field_group(professional_fields.get('财务数据', {}))}
                    
                    【资金用途】({len(professional_fields.get('资金用途', {}))}个字段)
                    {self._format_field_group(professional_fields.get('资金用途', {}))}
                    
                    【股东结构】({len(professional_fields.get('股东结构', {}))}个字段)
                    {self._format_field_group(professional_fields.get('股东结构', {}))}
                    
                    【时间节点】({len(professional_fields.get('时间节点', {}))}个字段)
                    {self._format_field_group(professional_fields.get('时间节点', {}))}
                    
                    【配股结果】({len(professional_fields.get('配股结果', {}))}个字段)
                    {self._format_field_group(professional_fields.get('配股结果', {}))}
                    
                    【承销信息】({len(professional_fields.get('承销信息', {}))}个字段)
                    {self._format_field_group(professional_fields.get('承销信息', {}))}
                    
                    请严格遵循系统提示词中的"时间感知与语义化缺失标注规范"，尤其：
                    - 在结果公布日前，对"配股结果"整组字段统一标注为"尚未披露（时点未到）"
                    - 对处于未来/进行中的时间节点按规范标注
                    
                    现在，请基于以上完整数据，生成专业的投资分析，包含：
                    1) 💡 投资建议（给出买入/持有/卖出建议，阐述依据与前提）
                    2) ⚠️ 风险评估（主要风险点、风险等级、缓解建议）
                    3) 📊 市场影响（短中长期影响、行业与板块、投资者情绪）
                    4) 🔍 关键观察（后续关键节点、指标与可能催化/风险）
                    5) 📈 财务影响（财务结构、资金用途合理性、盈利能力展望）
                    """

            # 调用LLM生成分析
            messages = [ChatMessage(role="system", content=self.system_prompt),
                        ChatMessage(role="user", content=analysis_prompt)]

            if not self.llm_client:
                logger.warning("LLM客户端未初始化，使用基础分析回退方案。")
                return self._generate_basic_analysis(organized_data, completeness_rate)

            response = await self.llm_client.chat(messages=messages, temperature=0.3, max_tokens=8192)

            if response and response.content:
                analysis_content = response.content
                return {"investment_recommendation": self._extract_section(analysis_content, "投资建议"),
                        "risk_assessment": self._extract_section(analysis_content, "风险评估"),
                        "market_impact": self._extract_section(analysis_content, "市场影响"),
                        "key_observations": self._extract_section(analysis_content, "关键观察"),
                        "full_analysis": analysis_content,
                        "analysis_quality": "高" if completeness_rate > 0.8 else "中" if completeness_rate > 0.6 else "低"}
            else:
                logger.warning("LLM分析生成失败，使用基础分析")
                return self._generate_basic_analysis(organized_data, completeness_rate)

        except Exception as e:
            logger.error(f"分析报告生成失败: {e}")
            return self._generate_basic_analysis(organized_data, quality_report.get('completeness_rate', 0))

    def _format_field_group(self, field_group: Dict[str, Any]) -> str:
        """格式化字段组为文本"""
        if not field_group:
            return "暂无数据"

        formatted_lines = []
        for key, value in field_group.items():
            if value and value != "字段未找到":
                formatted_lines.append(f"- {key}: {value}")

        return "\n".join(formatted_lines) if formatted_lines else "暂无有效数据"

    def _extract_section(self, content: str, section_name: str) -> str:
        """从分析内容中提取特定章节"""
        try:
            # 处理不同的章节标识符
            section_markers = {"投资建议": ["💡 投资建议", "投资建议", "investment_recommendation"],
                               "风险评估": ["⚠️ 风险评估", "风险评估", "risk_assessment"],
                               "市场影响": ["📊 市场影响", "市场影响", "market_impact"],
                               "关键观察": ["🔍 关键观察", "关键观察", "key_observations"],
                               "财务影响": ["📈 财务影响", "财务影响", "financial_impact"]}

            markers = section_markers.get(section_name, [section_name])
            lines = content.split('\n')
            section_lines = []
            in_section = False

            for i, line in enumerate(lines):
                line_clean = line.strip()
                if any(marker in line_clean for marker in markers):
                    in_section = True
                    # 如果当前行有内容，添加冒号后的内容
                    if '：' in line_clean:
                        after_colon = line_clean.split('：', 1)[1].strip()
                        if after_colon:
                            section_lines.append(after_colon)
                    elif ':' in line_clean:
                        after_colon = line_clean.split(':', 1)[1].strip()
                        if after_colon:
                            section_lines.append(after_colon)
                    continue

                elif in_section:
                    # 是否遇到其它章节标题（结束）
                    if any(emoji in line_clean for emoji in ['💡', '⚠️', '📊', '🔍', '📈']) or any(
                            keyword in line_clean for keyword in
                            ['投资建议', '风险评估', '市场影响', '关键观察', '财务影响', '第一部分', '第二部分',
                             '第三部分']):
                        break

                    if line_clean:
                        section_lines.append(line_clean)

            result = '\n'.join(section_lines) if section_lines else f"暂无{section_name}信息"

            # 兜底：若过短，尝试提取若干相关语句
            if len(result) < 50 and f"暂无{section_name}信息" not in result:
                relevant_lines = []
                for line in lines:
                    if any(keyword in line.lower() for keyword in ['建议', '风险', '影响', '观察', '分析']) and len(
                            line.strip()) > 20:
                        relevant_lines.append(line.strip())
                if relevant_lines:
                    result = '\n'.join(relevant_lines[:3])

            return result

        except Exception as e:
            logger.error(f"章节提取失败: {e}")
            return f"暂无{section_name}信息"

    def _generate_basic_analysis(self, organized_data: Dict[str, Any], completeness_rate: float) -> Dict[str, Any]:
        """生成基础分析（LLM失败时的备选方案）"""
        try:
            basic_info = organized_data.get("basic_info", {})
            return {
                "investment_recommendation": f"基于{completeness_rate:.1%}的数据完整率，建议谨慎分析配股条款后做出投资决策",
                "risk_assessment": "数据不完整可能影响分析准确性，建议补充更多信息后再做判断",
                "market_impact": "配股通常对股价产生短期压力，需关注配售结果和资金用途",
                "key_observations": f"关注配股比例({basic_info.get('新股比例', 'N/A')})和配股价({basic_info.get('配股价（港币）', 'N/A')})的合理性",
                "full_analysis": "由于LLM分析服务暂时不可用，提供基础分析结果。", "analysis_quality": "基础"}
        except Exception as e:
            logger.error(f"基础分析生成失败: {e}")
            return {"investment_recommendation": "分析服务暂时不可用", "risk_assessment": "分析服务暂时不可用",
                    "market_impact": "分析服务暂时不可用", "key_observations": "分析服务暂时不可用",
                    "full_analysis": "分析服务暂时不可用，请稍后重试", "analysis_quality": "不可用"}

    def _save_analysis_report(self, stock_code: str, analysis_result: Dict[str, Any]) -> Dict[str, str]:
        """
        自动保存分析报告到文件（JSON和Markdown格式）

        Args:
            stock_code: 股票代码
            analysis_result: 完整的分析结果

        Returns:
            包含保存路径的字典
        """
        try:
            # 创建时间戳
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

            # 确保reports目录存在
            reports_dir = Path("reports/placement")
            reports_dir.mkdir(parents=True, exist_ok=True)

            # 文件名
            base_filename = f"placement_analysis_{stock_code}_{timestamp}"
            json_path = reports_dir / f"{base_filename}.json"
            markdown_path = reports_dir / f"{base_filename}.md"

            # 保存JSON格式（完整数据）
            self._save_json_report(json_path, analysis_result)

            # 保存Markdown格式（人类可读）
            self._save_markdown_report(markdown_path, stock_code, analysis_result)

            logger.info(f"分析报告已保存: JSON={json_path}, Markdown={markdown_path}")

            return {"json_path": str(json_path), "markdown_path": str(markdown_path), "timestamp": timestamp}

        except Exception as e:
            logger.error(f"保存分析报告失败: {e}")
            return {"error": f"保存失败: {str(e)}"}

    def _save_json_report(self, file_path: Path, analysis_result: Dict[str, Any]) -> None:
        """保存JSON格式报告"""
        with open(file_path, 'w', encoding='utf-8') as f:
            json.dump(analysis_result, f, ensure_ascii=False, indent=2, default=str)

    def _save_markdown_report(self, file_path: Path, stock_code: str, analysis_result: Dict[str, Any]) -> None:
        """保存Markdown格式报告"""
        try:
            # 提取核心信息
            analysis_summary = analysis_result.get("analysis_summary", {})
            extraction_results = analysis_result.get("extraction_results", {})
            analysis_report = analysis_result.get("analysis_report", {})
            performance_metrics = analysis_result.get("performance_metrics", {})

            # 构建Markdown内容
            markdown_content = f"""# 配股分析报告 - {stock_code}

## 📊 分析概要

- **股票代码**: {analysis_summary.get('stock_code', stock_code)}
- **公司名称**: {analysis_summary.get('company_name', 'N/A')}
- **分析时间**: {analysis_summary.get('analysis_time', 'N/A')}
- **分析用时**: {performance_metrics.get('analysis_duration', 'N/A')}秒

## 🏗️ 基础信息

"""

            # 添加基础信息
            basic_info = extraction_results.get("basic_info", {})
            if basic_info:
                for key, value in basic_info.items():
                    if value and value != "字段未找到":
                        markdown_content += f"- **{key}**: {value}\n"
            else:
                markdown_content += "暂无基础信息\n"

            markdown_content += "\n## 🔬 专业字段分析\n\n"

            # 添加专业字段
            professional_fields = extraction_results.get("professional_fields", {})
            for category, fields in professional_fields.items():
                if fields:
                    markdown_content += f"### {category}\n\n"
                    for field_name, field_value in fields.items():
                        status_icon = "✅" if field_value not in ["文档未提及", "字段未找到", "N/A"] else "❌"
                        markdown_content += f"- {status_icon} **{field_name}**: {field_value}\n"
                    markdown_content += "\n"

            # 添加性能指标
            markdown_content += f"""## 📈 提取性能

- **总字段数**: {performance_metrics.get('total_fields', 'N/A')}
- **成功提取**: {performance_metrics.get('successful_fields', 'N/A')}
- **完整率**: {performance_metrics.get('completeness_rate', 0):.1%}
- **提取器数量**: 8个专门提取器

"""

            # 添加智能分析报告
            if analysis_report:
                markdown_content += "## 🤖 智能分析报告\n\n"

                # 投资建议
                investment_rec = analysis_report.get('investment_recommendation', '')
                if investment_rec and investment_rec != "暂无投资建议信息":
                    markdown_content += f"### 💡 投资建议\n\n{investment_rec}\n\n"

                # 风险评估
                risk_assessment = analysis_report.get('risk_assessment', '')
                if risk_assessment and risk_assessment != "暂无风险评估信息":
                    markdown_content += f"### ⚠️ 风险评估\n\n{risk_assessment}\n\n"

                # 市场影响
                market_impact = analysis_report.get('market_impact', '')
                if market_impact and market_impact != "暂无市场影响信息":
                    markdown_content += f"### 📊 市场影响\n\n{market_impact}\n\n"

                # 关键观察
                key_observations = analysis_report.get('key_observations', '')
                if key_observations and key_observations != "暂无关键观察点信息":
                    markdown_content += f"### 🔍 关键观察\n\n{key_observations}\n\n"

                # 分析质量
                analysis_quality = analysis_report.get('analysis_quality', 'N/A')
                markdown_content += f"### 📋 分析质量: {analysis_quality}\n\n"

            # 添加脚注
            markdown_content += f"""---

**报告生成信息**
- 生成时间: {datetime.now().isoformat()}
- 分析引擎: 配股专家V1 (8-Extractor架构)
- 数据来源: ClickHouse + LLM智能提取
- 分析模型: DeepSeek-V3

*本报告由HKEX智能分析系统自动生成，仅供参考，投资决策请谨慎。*
"""

            # 写入文件
            with open(file_path, 'w', encoding='utf-8') as f:
                f.write(markdown_content)

        except Exception as e:
            logger.error(f"生成Markdown报告失败: {e}")
            # 创建简化版报告
            with open(file_path, 'w', encoding='utf-8') as f:
                f.write(f"# 配股分析报告 - {stock_code}\n\n**报告生成失败**: {str(e)}\n")
