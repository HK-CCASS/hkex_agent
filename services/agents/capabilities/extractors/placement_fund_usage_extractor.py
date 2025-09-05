"""
配股资金用途字段提取器

配股资金用途提取器，专门提取配股募集资金的使用计划和详细用途信息。
这是配股分析中重要的信息，关系到资金使用的合理性和投资价值。

目标字段（6个）：
- 募集资金用途原文：配股公告中关于募集资金具体使用方向的完整描述
- 资金用途标题：如"所得款項用途"、"配售理由及所得款項用途"等章节标题
- 预计募资金额：配股预计募集的总金额，如"9.69百萬港元"
- 预计净募资金额：扣除开支后的净额，如"9.54百萬港元"
- 资金用途分类：具体的资金使用项目分类
- 资金分配比例：各用途项目的金额分配比例

作者: HKEX分析团队
版本: 1.1.0 - 优化基于范文分析
"""

import logging

from ..field_category_extractor import BaseFieldExtractor

logger = logging.getLogger(__name__)


class PlacementFundUsageExtractor(BaseFieldExtractor):
    """
    配股资金用途字段提取器

    专门提取配股募集资金的使用计划和用途说明。
    使用专业的资金用途分析LLM和向量搜索。
    """

    def __init__(self):
        target_fields = ["募集资金用途原文", "资金用途标题", "预计募资金额", "预计净募资金额", "资金用途分类",
            "资金分配比例"]

        super().__init__("配股资金用途", target_fields)
        logger.info("配股资金用途字段提取器初始化完成")

    def _load_system_prompt(self) -> str:
        """加载配股资金用途专家系统提示词"""
        return """
                你是专业的港股配股资金用途分析专家，专门提取和分析配股募集资金的使用计划。
                
                专业领域：
                1. 募集资金用途原文：配股公告中关于募集资金具体使用方向的完整描述
                2. 资金用途标题：如"所得款項用途"、"配售理由及所得款項用途"等章节标题
                3. 预计募资金额：配股预计募集的总金额，如"9.69百萬港元"
                4. 预计净募资金额：扣除开支后的净额，如"9.54百萬港元"
                5. 资金用途分类：具体的资金使用项目分类
                6. 资金分配比例：各用途项目的金额分配比例
                
                专业要求：
                1. 提取完整的使用计划描述，包括：
                   - 资金用途的具体项目和金额分配
                   - 各项目的预计金额（支持"百萬港元"等单位）
                   - 资金使用的优先顺序和时序安排
                   - 资金用途的条件性和灵活性说明
                
                2. 识别常见的资金用途类型：
                   - 未来投资及业务发展
                   - 技术研发和创新（如AI Agent等）
                   - 国际化扩张及战略投资
                   - 一般营运资金用途
                   - 债务偿还和财务优化
                   - 资本支出和设备投资
                
                3. 金额识别规则：
                   - 识别中文金额表述：如"9.69百萬港元"、"600.01百萬港元"
                   - 区分总额和净额：总额vs扣除开支后的净额
                   - 识别分配比例：如"最多80%"、"約4.77百萬港元"
                
                4. 注意事项：
                   - 保留原文的完整性和准确性
                   - 包括所有披露的资金用途细节和条件
                   - 标注资金用途的确定性和灵活性（如"可能因應...進行調整"）
                   - 关注资金使用的合规性和合理性
                
                提取重点：
                - 在配股公告的"所得款項用途"、"配售理由及所得款項用途"等章节查找
                - 关注"擬將...用於"、"将用于"、"用於"等表述
                - 识别金额分配的表述："約4.77百萬港元用於..."
                - 注意资金用途的优先级和调整可能性
                - 识别是否有明确的资金使用承诺和披露要求
                
                输出格式：保留完整的原文描述，保持原有的格式和表述。
"""

    def _load_recall_query(self) -> str:
        """加载配股资金用途召回查询关键词"""
        return "所得款項用途，配售理由及所得款項用途，募资用途，资金使用计划，募集资金用途，资金运用，资金安排，资金分配，资金投向，用於，擬將用於，将用于，投资计划"

    def _validate_specific_field(self, field_name: str, field_value: str, context: dict = None) -> str:
        """配股资金用途字段的特定验证"""
        if field_value == "文档未提及":
            return field_value

        # 资金用途原文验证
        if field_name == "募集资金用途原文":
            # 检查是否包含资金用途相关关键词
            usage_keywords = ['用于', '用途', '用於', '投資', '發展', '研發', '償還', '營運', '資金']
            has_usage_content = any(keyword in field_value.lower() for keyword in usage_keywords)

            if not has_usage_content and len(field_value.strip()) < 20:
                # 如果内容太短且不包含用途关键词，可能不是有效的资金用途描述
                return "文档未提及"

            # 清理和格式化文本
            cleaned_text = self._clean_usage_text(field_value)
            return cleaned_text

        # 资金用途标题验证
        elif field_name == "资金用途标题":
            # 检查是否是标题格式
            title_keywords = ['用途', '所得款項', '配售理由', '資金', '募資']
            if any(keyword in field_value for keyword in title_keywords):
                return field_value.strip()
            return "文档未提及"

        # 金额字段验证
        elif field_name in ["预计募资金额", "预计净募资金额"]:
            # 检查是否包含金额关键词
            amount_keywords = ['港元', '百萬', '萬元', '億元', '元']
            if any(keyword in field_value for keyword in amount_keywords):
                return self._clean_amount_text(field_value)
            return "文档未提及"

        # 资金用途分类验证
        elif field_name == "资金用途分类":
            # 检查是否包含分类关键词
            category_keywords = ['投資', '發展', '研發', '營運', '資金', '技術', '擴張']
            if any(keyword in field_value for keyword in category_keywords):
                return field_value.strip()
            return "文档未提及"

        # 资金分配比例验证
        elif field_name == "资金分配比例":
            # 检查是否包含比例关键词
            ratio_keywords = ['%', '約', '最多', '最少', '比例', '分配']
            if any(keyword in field_value for keyword in ratio_keywords):
                return field_value.strip()
            return "文档未提及"

        return field_value

    def _clean_usage_text(self, text: str) -> str:
        """清理和格式化资金用途文本"""
        if not text:
            return text

        # 移除多余的空白字符
        cleaned = ' '.join(text.split())

        # 确保文本完整性
        if not cleaned.endswith('。') and not cleaned.endswith('；'):
            cleaned += '。'

        return cleaned

    def _clean_amount_text(self, text: str) -> str:
        """清理和格式化金额文本"""
        if not text:
            return text

        # 移除多余的空白字符
        cleaned = ' '.join(text.split())

        # 确保金额格式的完整性
        return cleaned
