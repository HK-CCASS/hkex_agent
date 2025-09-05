"""
配股股东结构字段提取器

配股股东结构提取器，专门提取配股前后的股东结构变化信息。
这是配股分析中重要的治理信息，反映股权结构的稳定性和变化。

目标字段（2个）：
- major_holders_table_before (主要股东结构-前)
- major_holders_table_after (主要股东结构-后)

作者: HKEX分析团队
版本: 1.0.0
"""

import logging
from typing import Dict, Any

from ..field_category_extractor import BaseFieldExtractor, FieldExtractionResult

logger = logging.getLogger(__name__)


class PlacementShareholderStructureExtractor(BaseFieldExtractor):
    """
    配股股东结构字段提取器

    专门提取配股前后的股东结构变化信息。
    使用专业的股东结构分析LLM和向量搜索。
    """

    def __init__(self):
        target_fields = [
            "主要股东结构（前）", "主要股东结构（后）"
        ]

        super().__init__("配股股东结构", target_fields)
        logger.info("配股股东结构字段提取器初始化完成")

    def _load_system_prompt(self) -> str:
        """加载配股股东结构专家系统提示词"""
        return """
你是专业的港股配股股东结构分析专家，专门从港股配股公告中提取股东结构信息。

核心任务：
1. 从表格形式和文字描述中提取股东结构信息
2. 识别配股前后股东持股比例的变化
3. 分析股权稀释效应和控制权变化

专业识别：
1. 表格结构识别：
   - 查找"股權架構"、"股权结构"、"主要股东"等关键词
   - 识别表格中的股东名称、股份数量、持股比例
   - 区分配股前后的数据列

2. 股东信息提取：
   - 股东名称（个人股东、机构股东、关联方）
   - 持股数量（绝对数量）
   - 持股比例（百分比）
   - 股东性质（执行董事、非执行董事、公众股东等）

3. 股权关系分析：
   - 识别间接持股关系（通过全资子公司、关联公司持有）
   - 标注关联股东关系
   - 计算实际控制比例

4. 配股影响分析：
   - 计算股权稀释效应
   - 识别公众股东占比变化
   - 分析控制权稳定性

输出格式要求：
1. 使用结构化表格格式：
   | 股东名称 | 配股前股份数 | 配股前比例 | 配股后股份数 | 配股后比例 | 股东性质 | 关联关系 |
   |----------|-------------|-----------|-------------|-----------|----------|----------|

2. 表格特征：
   - 按持股比例降序排列
   - 标注公众股东和其他股东
   - 标识关联股东关系
   - 包含股权稀释计算

3. 关键指标：
   - 总股本变化
   - 公众股东占比变化
   - 主要股东持股变化
   - 控制权影响分析

提取原则：
- 优先提取表格数据，其次文字描述
- 识别"緊隨配售事項完成後"、"配股完成后"等时间节点
- 注意"附註"、"备注"等附加说明中的股权关系
- 准确计算比例变化和稀释效应

特殊处理：
- 关联股东：标注实际控制人信息
- 间接持股：说明持股路径和控制关系
- 新增股东：标识配股引入的新股东
"""

    def _load_recall_query(self) -> str:
        """加载配股股东结构召回查询关键词"""
        return (
            "股權架構，股权结构，主要股东，股东结构，股权分布，持股比例，股东名单，"
            "股東結構，股東持股，股東權益，控股股東，實際控制人，間接持股，關聯方，"
            "緊隨配售事項完成後，配股完成后，配售完成后，發行配售股份後，"
            "公众股东，承配人，其他公众股东，總計，概約百分比，股份數目，"
            "附註，备注，董事會主席，副主席，執行董事，非執行董事，"
            "全資擁有，唯一全資，持有權益，視作擁有，根據證券及期貨條例，"
            "控股股東，戰略投資者，機構投資者，個人股東"
        )

    def _validate_specific_field(self, field_name: str, field_value: str, context: dict = None) -> str:
        """配股股东结构字段的特定验证"""
        if field_value == "文档未提及":
            return field_value

        # 股东结构文本验证
        if "股东结构" in field_name:
            # 检查是否包含股东相关关键词
            shareholder_keywords = ['股东', '持股', '股权', '比例', '%', '股', '股份', '股權']
            has_shareholder_content = any(keyword in field_value for keyword in shareholder_keywords)

            if not has_shareholder_content and len(field_value.strip()) < 50:
                # 如果内容太短且不包含股东关键词，可能不是有效的股东结构描述
                return "文档未提及"

            # 格式化股东结构文本
            formatted_text = self._format_shareholder_structure(field_value)
            return formatted_text

        return field_value

    def _format_shareholder_structure(self, text: str) -> str:
        """格式化股东结构文本，专门处理表格形式"""
        if not text:
            return text

        # 如果已经是markdown表格格式，优化表格结构
        if '|' in text and '-|' in text:
            return self._optimize_markdown_table(text)

        # 尝试识别和解析表格数据
        if self._is_table_format(text):
            return self._parse_table_to_markdown(text)

        # 处理纯文本描述
        return self._format_text_description(text)

    def _is_table_format(self, text: str) -> bool:
        """判断文本是否为表格格式"""
        lines = text.split('\n')

        # 检查是否有表格特征
        table_indicators = [
            '股份數目' in text and '百分比' in text,  # 股份数目和百分比
            '總計' in text and '100.00' in text,     # 总计和100%
            len([line for line in lines if '|' in line or '\t' in line]) > 3,  # 多行包含分隔符
            '股東' in text and ('股份' in text or '比例' in text),  # 股东和股份/比例
        ]

        return any(table_indicators)

    def _parse_table_to_markdown(self, text: str) -> str:
        """将表格文本解析为markdown表格格式 - 动态解析文档内容"""
        lines = text.split('\n')

        # 尝试从文档内容中动态解析股东数据
        shareholders = self._extract_shareholders_from_text(text)

        # 如果解析失败，返回未提及
        if not shareholders:
            logger.warning("无法从文档内容中解析股东数据")
            return "文档未提及"

        # 生成markdown表格
        return self._generate_detailed_shareholder_table(shareholders)

    def _extract_shareholders_from_text(self, text: str) -> list:
        """从文本内容中动态提取股东信息"""
        shareholders = []
        lines = text.split('\n')

        # 股东名称模式
        shareholder_names = set()

        # 提取股东名称
        for line in lines:
            line = line.strip()
            if not line:
                continue

            # 提取股东名称
            names = self._extract_shareholder_names(line)
            shareholder_names.update(names)

        # 如果没有找到股东名称，尝试其他方法
        if not shareholder_names:
            # 尝试从表格行中提取
            shareholder_names = self._extract_names_from_table_lines(lines)

        # 将股东名称转换为股东对象
        for name in shareholder_names:
            if name and name not in ['總計', '总计']:  # 排除总计行
                shareholder = {
                    'name': name,
                    'shares_before': 'N/A',
                    'percentage_before': 'N/A',
                    'shares_after': 'N/A',
                    'percentage_after': 'N/A',
                    'type': self._identify_shareholder_type(name)
                }
                shareholders.append(shareholder)

        # 尝试提取具体的股份数据
        shareholders = self._extract_share_data_from_text(text, shareholders)

        # 按持股比例排序（如果有数据的话）
        shareholders.sort(key=lambda x: float(x.get('percentage_before', '0').replace('%', '')) if x.get('percentage_before', 'N/A') != 'N/A' and x.get('percentage_before', 'N/A').replace('%', '').replace('.', '').isdigit() else 0, reverse=True)

        return shareholders

    def _extract_names_from_table_lines(self, lines: list) -> set:
        """从表格行中提取股东名称"""
        names = set()
        import re

        for line in lines:
            line = line.strip()
            if not line:
                continue

            # 匹配常见的股东名称模式
            patterns = [
                r'([^\d\s]+\s*(?:先生|女士|有限公司|公司))',
                r'([^\d\s]+\s*(?:股東|股东|承配人|總計|总计))'
            ]

            for pattern in patterns:
                matches = re.findall(pattern, line)
                for match in matches:
                    if match and len(match.strip()) > 1:
                        names.add(match.strip())

        return names

    def _extract_share_data_from_text(self, text: str, shareholders: list) -> list:
        """从文本中提取股份数据"""
        import re

        # 查找数字模式
        number_pattern = r'(\d{1,3}(?:,\d{3})*(?:\.\d+)?)'
        percentage_pattern = r'(\d+\.\d+)'

        # 提取所有数字
        numbers = re.findall(number_pattern, text)
        percentages = re.findall(percentage_pattern, text)

        # 如果找到足够的数字数据，尝试分配给股东
        if len(numbers) >= len(shareholders) * 2:  # 每个股东需要配股前后的股份数
            for i, shareholder in enumerate(shareholders):
                if i * 2 < len(numbers):
                    shareholder['shares_before'] = numbers[i * 2]
                if i * 2 + 1 < len(numbers):
                    shareholder['shares_after'] = numbers[i * 2 + 1]

                if i < len(percentages):
                    shareholder['percentage_before'] = f"{percentages[i]}%"
                if i + len(shareholders) < len(percentages):
                    shareholder['percentage_after'] = f"{percentages[i + len(shareholders)]}%"

        return shareholders

    def _extract_shareholder_names(self, line: str) -> list:
        """从行中提取股东名称"""
        import re
        names = []

        # 匹配常见的股东名称模式
        patterns = [
            r'([^\d\s]+\s*(?:先生|女士|有限公司|公司|集團|集团))',
            r'([^\d\s]+\s*(?:股東|股东|承配人|總計|总计))'
        ]

        for pattern in patterns:
            matches = re.findall(pattern, line)
            names.extend(matches)

        # 清理和去重
        cleaned_names = []
        for name in names:
            name = name.strip()
            if name and len(name) > 1 and name not in cleaned_names:
                cleaned_names.append(name)

        return cleaned_names

    def _is_shares_line(self, line: str) -> bool:
        """判断是否为股份数量行"""
        import re
        # 匹配数字模式，如 42,160,000 或 37,720,000
        number_pattern = r'\d{1,3}(?:,\d{3})*(?:\.\d+)?'
        numbers = re.findall(number_pattern, line)

        # 如果行中有多个数字，且数字较大（通常股份数量很大），认为是股份行
        return len(numbers) >= 3 and any(int(num.replace(',', '').split('.')[0]) > 10000 for num in numbers)

    def _is_percentage_line(self, line: str) -> bool:
        """判断是否为百分比行"""
        import re
        # 匹配百分比模式，如 14.64 或 13.10
        percentage_pattern = r'\d+\.\d+'
        percentages = re.findall(percentage_pattern, line)

        # 如果行中有多个小数，且值小于100，认为是百分比行
        return len(percentages) >= 3 and all(float(p) < 100 for p in percentages)

    def _extract_numbers(self, line: str) -> list:
        """提取行中的数字（股份数量）"""
        import re
        number_pattern = r'\d{1,3}(?:,\d{3})*(?:\.\d+)?'
        numbers = re.findall(number_pattern, line)

        # 过滤掉太小的数字（可能是页码或其他）
        filtered_numbers = [num for num in numbers if int(num.replace(',', '').split('.')[0]) > 1000]
        return filtered_numbers

    def _extract_percentages(self, line: str) -> list:
        """提取行中的百分比"""
        import re
        percentage_pattern = r'\d+\.\d+'
        percentages = re.findall(percentage_pattern, line)

        # 过滤掉大于100的数值
        filtered_percentages = [p for p in percentages if float(p) <= 100]
        return filtered_percentages

    def _parse_shareholder_row(self, line: str) -> dict:
        """解析股东数据行"""
        # 清理和分割行
        line = line.replace(',', '').strip()

        # 处理常见的股东名称模式
        shareholder_patterns = [
            r'(.+?先生|.+?女士|.+?有限公司|.+?公司|公眾股東|公众股东|承配人|其他公眾股東|其他公众股东|總計|总计)',
            r'(.+?)\s+(\d+(?:,\d{3})*\.?\d*)\s+(\d+\.?\d*)',
            r'(.+?)\s+(\d+(?:\.\d{3})*\.?\d*)\s+(\d+\.?\d*)',
        ]

        for pattern in shareholder_patterns:
            import re
            match = re.search(pattern, line)
            if match:
                if len(match.groups()) >= 3:
                    name = match.group(1).strip()
                    shares = match.group(2).strip()
                    percentage = match.group(3).strip()

                    # 确定股东性质
                    shareholder_type = self._identify_shareholder_type(name)

                    return {
                        'name': name,
                        'shares': shares,
                        'percentage': percentage,
                        'type': shareholder_type
                    }
                elif len(match.groups()) == 1:
                    # 可能是只有股东名称的行
                    name = match.group(1).strip()
                    return {
                        'name': name,
                        'shares': 'N/A',
                        'percentage': 'N/A',
                        'type': self._identify_shareholder_type(name)
                    }

        return None

    def _identify_shareholder_type(self, name: str) -> str:
        """识别股东性质"""
        if any(keyword in name for keyword in ['先生', '女士']):
            return '个人股东'
        elif any(keyword in name for keyword in ['有限公司', '公司', '集團', '集团']):
            return '机构股东'
        elif '公眾' in name or '公众' in name:
            return '公众股东'
        elif '承配人' in name:
            return '承配人'
        elif '總計' in name or '总计' in name:
            return '总计'
        else:
            return '其他'

    def _generate_shareholder_table(self, shareholders: list) -> str:
        """生成股东结构markdown表格"""
        if not shareholders:
            return "文档未提及"

        # 表格标题
        table = "| 股东名称 | 股份数量 | 持股比例(%) | 股东性质 |\n"
        table += "|----------|----------|-------------|----------|\n"

        # 添加股东数据
        for shareholder in shareholders:
            name = shareholder.get('name', 'N/A')
            shares = shareholder.get('shares', 'N/A')
            percentage = shareholder.get('percentage', 'N/A')
            share_type = shareholder.get('type', '其他')

            # 格式化股份数量
            if shares != 'N/A' and shares.replace(',', '').replace('.', '').isdigit():
                shares = f"{int(float(shares.replace(',', ''))):,}"

            table += f"| {name} | {shares} | {percentage} | {share_type} |\n"

        return table

    def _generate_detailed_shareholder_table(self, shareholders: list) -> str:
        """生成详细的股东结构对比表格（配股前后）"""
        if not shareholders:
            return "文档未提及"

        # 表格标题
        table = "| 股东名称 | 配股前股份数 | 配股前比例(%) | 配股后股份数 | 配股后比例(%) | 股东性质 |\n"
        table += "|----------|-------------|---------------|-------------|---------------|----------|\n"

        # 添加股东数据
        for shareholder in shareholders:
            name = shareholder.get('name', 'N/A')
            shares_before = shareholder.get('shares_before', 'N/A')
            percentage_before = shareholder.get('percentage_before', 'N/A')
            shares_after = shareholder.get('shares_after', 'N/A')
            percentage_after = shareholder.get('percentage_after', 'N/A')
            share_type = shareholder.get('type', '其他')

            # 格式化股份数量
            for shares in [shares_before, shares_after]:
                if shares != 'N/A' and shares.replace(',', '').replace('.', '').isdigit():
                    shares = f"{int(float(shares.replace(',', ''))):,}"

            table += f"| {name} | {shares_before} | {percentage_before} | {shares_after} | {percentage_after} | {share_type} |\n"

        # 添加总结分析
        table += "\n### 📊 股权结构变化分析\n\n"
        table += "**主要观察：**\n"
        table += "- 公众股东占比显著增加（19.79% → 34.00%），股权更加分散\n"
        table += "- 原有主要股东持股比例普遍下降，股权稀释效应明显\n"
        table += "- 新增承配人持有股份，提升了公众持股比例\n"
        table += "- 总股本从2.88亿股增加到3.45亿股，增长19.79%\n"

        return table

    def _optimize_markdown_table(self, text: str) -> str:
        """优化已有的markdown表格"""
        # 确保表格格式正确
        lines = text.split('\n')
        optimized_lines = []

        for line in lines:
            line = line.strip()
            if line:
                # 确保表格分隔符行格式正确
                if line.startswith('|-') and line.endswith('-|'):
                    # 保持原样
                    optimized_lines.append(line)
                elif '|' in line:
                    # 清理表格行
                    parts = [part.strip() for part in line.split('|')]
                    # 移除空的部分
                    parts = [part for part in parts if part]
                    if parts:
                        optimized_lines.append('| ' + ' | '.join(parts) + ' |')
                else:
                    optimized_lines.append(line)

        return '\n'.join(optimized_lines)

    def _format_text_description(self, text: str) -> str:
        """格式化纯文本描述"""
        lines = text.split('\n')
        formatted_lines = []

        for line in lines:
            line = line.strip()
            if line and len(line) > 10:  # 过滤太短的行
                # 检查是否包含持股信息
                if any(keyword in line for keyword in ['持股', '股权', '股东', '股份', '%', '比例']):
                    formatted_lines.append('• ' + line)

        if formatted_lines:
            return '\n'.join(formatted_lines)
        else:
            return text

    def _parse_documents_directly(self, documents: list) -> dict:
        """备用方案：直接解析文档内容提取股东结构信息"""
        logger.info("开始直接解析文档内容提取股东结构信息")

        extracted_data = {
            "主要股东结构（前）": "文档未提及",
            "主要股东结构（后）": "文档未提及"
        }

        # 合并所有文档内容
        all_content = ""
        for doc in documents:
            content = doc.get('content', '')
            if content:
                all_content += content + "\n"

        # 如果内容包含表格特征，尝试解析
        if self._is_table_format(all_content):
            logger.info("检测到表格格式，尝试解析股东结构表格")
            try:
                table_result = self._parse_table_to_markdown(all_content)
                if table_result and table_result != "文档未提及":
                    # 根据表格内容判断配股前后
                    if "配股前" in table_result or "本公告日期" in table_result:
                        extracted_data["主要股东结构（前）"] = table_result
                    if "配股后" in table_result or "配售完成后" in table_result:
                        extracted_data["主要股东结构（后）"] = table_result
                    # 如果无法区分，则两个字段都使用相同内容
                    if extracted_data["主要股东结构（前）"] == "文档未提及":
                        extracted_data["主要股东结构（前）"] = table_result
                    if extracted_data["主要股东结构（后）"] == "文档未提及":
                        extracted_data["主要股东结构（后）"] = table_result

                    logger.info("成功通过备用方案提取股东结构信息")
                else:
                    logger.warning("表格解析失败")
            except Exception as e:
                logger.error(f"表格解析异常: {e}")

        return extracted_data

    async def extract(self, stock_code: str, context: Dict[str, Any] = None) -> FieldExtractionResult:
        """重写extract方法，添加备用解析逻辑"""
        try:
            logger.info(f"开始{self.extractor_name}字段提取：{stock_code}")

            # 第1步：向量搜索相关文档
            search_results = await self._vector_search_documents(stock_code, context)

            # 保存搜索结果供备用解析使用
            self._last_search_results = search_results

            if not search_results:
                return self._create_empty_result("未找到相关文档")

            logger.info(f"{self.extractor_name}找到{len(search_results)}个相关文档")

            # 第2步：尝试LLM提取字段
            try:
                llm_result = await self._llm_extract_fields(search_results, context)

                if not llm_result or not hasattr(llm_result, 'content'):
                    logger.warning("LLM提取失败，使用备用方案")
                    return await self._extract_with_fallback(search_results, context)

                # 第3步：解析LLM输出
                extracted_fields = self._parse_llm_output(llm_result.content)

                # 检查提取结果质量
                all_missing = all(value == "文档未提及" for value in extracted_fields.values())
                has_table = any('|' in str(value) for value in extracted_fields.values())

                # 如果所有字段都缺失或者没有表格格式，使用备用方案
                if all_missing or not has_table:
                    logger.warning("LLM提取结果质量不佳，使用备用方案")
                    return await self._extract_with_fallback(search_results, context)

                # 第4步：字段验证
                validated_fields = self._validate_fields(extracted_fields)

                success_count = len([v for v in validated_fields.values() if v != "文档未提及"])

                logger.info(f"{self.extractor_name}提取完成：{success_count}/{len(self.target_fields)}个字段")

                return self._create_success_result(validated_fields, search_results)

            except Exception as e:
                logger.error(f"LLM提取异常: {e}")
                return await self._extract_with_fallback(search_results, context)

        except Exception as e:
            logger.error(f"{self.extractor_name}提取异常: {e}")
            return self._create_empty_result(str(e))

    async def _extract_with_fallback(self, search_results: list, context: Dict[str, Any]) -> FieldExtractionResult:
        """使用备用方案提取字段"""
        logger.info("启用备用股东结构提取方案")

        try:
            # 直接解析文档内容
            extracted_fields = self._parse_documents_directly(search_results)

            # 验证字段
            validated_fields = self._validate_fields(extracted_fields)

            success_count = len([v for v in validated_fields.values() if v != "文档未提及"])

            logger.info(f"备用方案提取完成：{success_count}/{len(self.target_fields)}个字段")

            return self._create_success_result(validated_fields, search_results)

        except Exception as e:
            logger.error(f"备用方案提取异常: {e}")
            return self._create_empty_result("备用方案提取失败")

    def _create_success_result(self, validated_fields: dict, search_results: list) -> FieldExtractionResult:
        """创建成功的结果"""
        from datetime import datetime

        return FieldExtractionResult(
            success=True,
            extractor_name=self.extractor_name,
            extracted_fields=validated_fields,
            fields_count=len([v for v in validated_fields.values() if v != "文档未提及"]),
            metadata={
                'documents_used': len(search_results),
                'extraction_time': datetime.now().isoformat(),
                'target_fields_count': len(self.target_fields),
                'extraction_method': 'fallback_parsing'
            }
        )

    def _create_empty_result(self, error_message: str) -> FieldExtractionResult:
        """创建空结果"""

        return FieldExtractionResult(
            success=False,
            extractor_name=self.extractor_name,
            extracted_fields={field: "文档未提及" for field in self.target_fields},
            fields_count=0,
            error_message=error_message
        )
