"""
汇总分析能力模块

负责整合前面三个能力模块的数据，使用LLM生成最终的
综合分析报告，包括专业分析、缺失字段清单、证据摘录等。

作者: HKEX分析团队
版本: 1.0.0
"""

import logging
from typing import Dict, List, Any

from .base_capability import BaseCapability, CapabilityResult
from ..utils.llm_service import LLMService
from ..utils.prompt_manager import PromptManager

logger = logging.getLogger(__name__)


class SummaryCapability(BaseCapability):
    """
    汇总分析能力
    
    整合所有数据源的信息，生成最终的供股分析报告：
    - 综合基础事实、财务股本、流程结果数据
    - 生成专业投资建议
    - 提供缺失字段分析
    - 给出证据摘录和校验结论
    """

    def __init__(self):
        """初始化汇总分析能力"""
        super().__init__("SummaryCapability")
        self.llm_service = LLMService()
        self.prompt_manager = PromptManager()

    async def execute(self, stock_code: str, context_data: Dict[str, Any] = None, **kwargs) -> CapabilityResult:
        """
        执行汇总分析
        
        Args:
            stock_code: 股票代码
            context_data: 上下文数据，应包含：
                - structured_data: 结构化数据
                - financial_data: 财务数据
                - process_data: 流程结果数据
            **kwargs: 其他参数
                
        Returns:
            包含最终分析报告的能力结果
        """
        try:
            # 验证输入
            if not self.validate_input(stock_code, **kwargs):
                return self.create_error_result("输入参数验证失败")

            if not context_data:
                return self.create_error_result("缺少上下文数据，无法进行汇总分析")

            # 提取各模块数据
            structured_data = context_data.get('structured_data', {})
            financial_data = context_data.get('financial_data', {})
            process_data = context_data.get('process_data', {})


            self.logger.info(f"开始汇总分析股票 {stock_code} 的供股数据")

            # 第1步：格式化数据用于LLM分析
            formatted_financial = self._format_data_section(financial_data, "二、财务与股本")
            formatted_process = self._format_data_section(process_data, "三、流程与结果")

            # 第2步：生成缺失字段清单
            missing_fields = self._generate_missing_fields_summary(structured_data, financial_data, process_data)

            # 第3步：生成证据摘录
            evidence_summary = self._generate_evidence_summary(context_data)

            # 第4步：使用LLM生成综合分析报告
            analysis_result = await self._generate_summary_analysis(structured_data=structured_data,
                financial_data=formatted_financial, process_data=formatted_process, missing_fields=missing_fields,
                evidence_summary=evidence_summary)

            if not analysis_result.success:
                return self.create_error_result(f"LLM汇总分析失败: {analysis_result.error_message}")

            # 第5步：解析和整理最终报告
            final_report = self._parse_summary_output(analysis_result.content)

            # 构建结果数据
            result_data = {"final_report": final_report, "llm_raw_output": analysis_result.content,
                "data_summary": {"structured_fields_count": len(structured_data),
                    "financial_fields_count": len(financial_data), "process_fields_count": len(process_data)}}

            # 构建元数据
            metadata = {"capability_type": "summary", "analysis_stock_code": stock_code,
                "llm_token_usage": analysis_result.token_usage, "integration_success": True}

            self.logger.info(f"成功完成汇总分析: {stock_code}")
            return self.create_success_result(result_data, metadata)

        except Exception as e:
            error_msg = f"汇总分析失败: {str(e)}"
            self.logger.error(error_msg)
            return self.create_error_result(error_msg)

    def _format_data_section(self, data: Dict[str, Any], section_title: str) -> str:
        """
        格式化数据段落
        
        Args:
            data: 数据字典
            section_title: 段落标题
            
        Returns:
            格式化后的数据文本
        """
        if not data:
            return f"{section_title}\n数据为空"

        lines = [section_title]
        for field_name, field_value in data.items():
            lines.append(f"{field_name}：{field_value}")

        return "\n".join(lines)

    def _generate_missing_fields_summary(self, structured_data: Dict, financial_data: Dict, process_data: Dict) -> str:
        """
        生成缺失字段汇总
        
        Args:
            structured_data: 结构化数据
            financial_data: 财务数据
            process_data: 流程数据
            
        Returns:
            缺失字段汇总文本
        """
        missing_fields = []

        # 检查结构化数据缺失
        for field, value in structured_data.items():
            if value == "文档未提及":
                missing_fields.append(f"- {field}: 结构化数据缺失")

        # 检查财务数据缺失
        for field, value in financial_data.items():
            if value == "文档未提及":
                missing_fields.append(f"- {field}: 财务文档未提及")

        # 检查流程数据缺失
        for field, value in process_data.items():
            if value == "文档未提及":
                missing_fields.append(f"- {field}: 流程文档未提及")

        if not missing_fields:
            return "所有关键字段均已获取"

        return "\n".join(missing_fields)

    def _generate_evidence_summary(self, context_data: Dict[str, Any]) -> str:
        """
        生成证据摘录汇总
        
        Args:
            context_data: 完整的上下文数据
            
        Returns:
            证据摘录文本
        """
        evidence_lines = []

        # 从各个能力模块的元数据中提取证据信息
        if 'structured_metadata' in context_data:
            structured_meta = context_data['structured_metadata']
            evidence_lines.append(f"ClickHouse数据源: 查询返回 {structured_meta.get('fields_count', 0)} 个字段")

        if 'financial_metadata' in context_data:
            financial_meta = context_data['financial_metadata']
            evidence_lines.append(f"财务文档分析: 处理 {financial_meta.get('documents_processed', 0)} 个相关文档")

        if 'process_metadata' in context_data:
            process_meta = context_data['process_metadata']
            evidence_lines.append(f"流程文档分析: 处理 {process_meta.get('documents_processed', 0)} 个相关文档")

        if not evidence_lines:
            return "证据摘录信息不足"

        return "\n".join(evidence_lines)

    async def _generate_summary_analysis(self, structured_data: Dict[str, Any], financial_data: str, process_data: str,
                                         missing_fields: str, evidence_summary: str) -> Any:
        """
        使用LLM生成综合分析
        
        Args:
            structured_data: 结构化数据
            financial_data: 格式化的财务数据
            process_data: 格式化的流程数据
            missing_fields: 缺失字段汇总
            evidence_summary: 证据摘录
            
        Returns:
            LLM分析结果
        """
        try:
            # 获取汇总分析提示词
            system_prompt = self.prompt_manager.get_summary_prompt(financial_data=financial_data,
                process_result_data=process_data, missing_fields=missing_fields, evidence_summary=evidence_summary)

            # 使用LLM服务生成分析
            result = await self.llm_service.analyze_summary(system_prompt=system_prompt,
                structured_data=structured_data, financial_data=financial_data, process_data=process_data,
                temperature=0.1, max_tokens=16386)

            return result

        except Exception as e:
            self.logger.error(f"LLM汇总分析失败: {e}")
            return type('obj', (object,), {'success': False, 'content': '', 'error_message': str(e)})()

    def _parse_summary_output(self, llm_output: str) -> Dict[str, Any]:
        """
        解析LLM输出的综合分析报告
        
        Args:
            llm_output: LLM原始输出
            
        Returns:
            解析后的报告结构
        """
        try:
            # 将报告分解为各个部分
            sections = {"完整报告": llm_output, "基础事实": "", "财务与股本": "", "流程与结果": "", "专业分析": "",
                "缺失字段清单": "", "证据摘录": "", "校验结论": ""}

            # 简单的段落分割解析
            current_section = None
            current_content = []

            lines = llm_output.split('\n')

            for line in lines:
                line = line.strip()

                # 检查是否是新的段落标题
                if line.startswith(("一、基础事实", "二、财务与股本", "三、流程与结果", "四、专业分析", "五、缺失字段清单",
                                    "六、证据摘录", "七、校验结论")):
                    # 保存前一个段落的内容
                    if current_section and current_content:
                        sections[current_section] = "\n".join(current_content)

                    # 开始新段落
                    if line.startswith("一、"):
                        current_section = "基础事实"
                    elif line.startswith("二、"):
                        current_section = "财务与股本"
                    elif line.startswith("三、"):
                        current_section = "流程与结果"
                    elif line.startswith("四、"):
                        current_section = "专业分析"
                    elif line.startswith("五、"):
                        current_section = "缺失字段清单"
                    elif line.startswith("六、"):
                        current_section = "证据摘录"
                    elif line.startswith("七、"):
                        current_section = "校验结论"

                    current_content = [line]
                elif current_section:
                    current_content.append(line)

            # 保存最后一个段落
            if current_section and current_content:
                sections[current_section] = "\n".join(current_content)

            self.logger.info("成功解析综合分析报告")
            return sections

        except Exception as e:
            self.logger.error(f"解析综合分析报告失败: {e}")
            return {"完整报告": llm_output, "解析错误": str(e)}

    def get_required_fields(self) -> List[str]:
        """
        获取该能力模块负责的字段列表
        
        Returns:
            汇总分析字段列表
        """
        return ["完整分析报告", "专业投资建议", "风险评估", "数据完整性评估", "校验结论"]

    async def close(self):
        """清理资源"""
        try:
            await self.llm_service.close()
            await super().close()
        except Exception as e:
            self.logger.error(f"清理SummaryCapability资源失败: {e}")
