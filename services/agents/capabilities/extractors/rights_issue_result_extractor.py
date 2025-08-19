"""
供股结果字段提取器

合并接纳结果和未认购处理相关字段，因为这两类数据密切相关，
都是描述供股认购结果的不同方面，应该统一处理。

处理字段：
1. 接纳结果相关 (4个字段):
   - 有效接纳份数
   - 有效接纳股份数（股）
   - 有效接纳占比
   - 超额认购倍数

2. 未认购处理相关 (3个字段):
   - 未获认购股份数（股）
   - 未认购占比
   - 未认购处理方式

作者: HKEX分析团队
版本: 1.0.0
"""

from typing import Dict, Any
from services.agents.capabilities.field_category_extractor import BaseFieldExtractor
import logging


class RightsIssueResultExtractor(BaseFieldExtractor):
    """供股结果字段专门提取器
    
    合并处理接纳结果和未认购处理，因为这些数据相互关联，
    共同描述了供股认购的完整结果。
    """
    
    def __init__(self):
        """初始化供股结果提取器"""
        # 定义目标字段 - 合并接纳结果和未认购处理
        target_fields = [
            # 接纳结果字段 (4个)
            "有效接纳份数",
            "有效接纳股份数（股）", 
            "有效接纳占比",
            "超额认购倍数",
            
            # 未认购处理字段 (3个)
            "未获认购股份数（股）",
            "未认购占比", 
            "未认购处理方式"
        ]
        
        super().__init__(extractor_name="供股结果字段提取器", target_fields=target_fields)
        
        # 初始化日志器
        self.logger = logging.getLogger(__name__)
    
    def _load_system_prompt(self) -> str:
        """加载供股结果提取的系统提示词"""
        return """你是供股结果分析专家。请从供股相关文档中提取以下供股认购结果字段：

        接纳结果字段：
        1. 有效接纳份数 - 有效认购的份数
        2. 有效接纳股份数（股）- 有效认购的股份数量
        3. 有效接纳占比 - 有效认购占总供股的比例
        4. 超额认购倍数 - 超额认购的倍数

        未认购处理字段：
        5. 未认购处理方式 - 对未认购股份的处理安排（如包销、取消等）
        
        注意：
        - 未获认购股份数和未认购占比将通过基础信息自动计算，无需从文档提取
        - 重点关注有效接纳的具体数据和未认购股份的处理方式
        - 如果某个字段在文档中未提及，请标注为"文档未提及"
        """

    def _load_recall_query(self) -> str:
        """加载供股结果召回查询关键词"""
        return "接纳 认购 超额 未认购 分配 结果 份数 股份数 占比 倍数 处理方式 包销 承销 有效 成功"
    
    async def extract(self, stock_code: str, context: dict = None) -> 'FieldExtractionResult':
        """
        执行供股结果字段提取，包括自动计算未认购数据
        
        Args:
            stock_code: 股票代码
            context: 上下文数据，包含基础信息
            
        Returns:
            字段提取结果
        """
        try:
            self.logger.info(f"开始供股结果字段提取：{stock_code}")
            
            # 调用基类的标准提取流程
            result = await super().extract(stock_code, context)
            
            # 如果提取成功，尝试计算未认购数据
            if result.success and context:
                basic_info = context.get('basic_info', {})
                stock_structure = context.get('stock_structure', {})
                result = self._calculate_unsubscribed_data(result, basic_info, stock_structure)
            
            return result
            
        except Exception as e:
            self.logger.error(f"供股结果字段提取失败，股票代码: {stock_code}, 错误: {e}")
            # 返回失败结果
            from services.agents.capabilities.field_category_extractor import FieldExtractionResult
            return FieldExtractionResult(
                success=False,
                extractor_name=self.extractor_name,
                extracted_fields={},
                error_message=str(e)
            )
    
    def _calculate_unsubscribed_data(self, result: 'FieldExtractionResult', basic_info: dict, stock_structure: dict) -> 'FieldExtractionResult':
        """
        基于基础信息、股本结构和接纳结果计算未认购数据
        
        Args:
            result: 原始提取结果
            basic_info: 基础信息字典
            stock_structure: 股本结构字典
            
        Returns:
            包含计算字段的更新结果
        """
        try:
            extracted_fields = result.extracted_fields.copy()
            
            # 优先从股本结构获取供股总股份数，其次从基础信息获取
            total_shares_str = stock_structure.get('供股股份数量（股）', '') or basic_info.get('供股股份数量（股）', '')
            if not total_shares_str or total_shares_str == '-':
                self.logger.warning("基础信息和股本结构中均未找到供股总股份数，无法计算未认购数据")
                return result
            
            # 解析总股份数（移除逗号和单位）
            total_shares = self._parse_share_number(total_shares_str)
            if total_shares is None:
                self.logger.warning(f"无法解析供股总股份数: {total_shares_str}")
                return result
            
            # 从提取结果获取有效接纳股份数
            accepted_shares_str = extracted_fields.get('有效接纳股份数（股）', '')
            if not accepted_shares_str or accepted_shares_str == '文档未提及':
                self.logger.warning("未找到有效接纳股份数，无法计算未认购数据")
                return result
            
            # 解析有效接纳股份数
            accepted_shares = self._parse_share_number(accepted_shares_str)
            if accepted_shares is None:
                self.logger.warning(f"无法解析有效接纳股份数: {accepted_shares_str}")
                return result
            
            # 计算未认购股份数和占比
            unsubscribed_shares = total_shares - accepted_shares
            unsubscribed_ratio = (unsubscribed_shares / total_shares * 100) if total_shares > 0 else 0
            
            # 更新提取结果
            extracted_fields['未获认购股份数（股）'] = f"{unsubscribed_shares:,}股"
            extracted_fields['未认购占比'] = f"{unsubscribed_ratio:.1f}%"
            
            self.logger.info(f"成功计算未认购数据 - 未认购股份数: {unsubscribed_shares:,}股, 未认购占比: {unsubscribed_ratio:.1f}%")
            
            # 创建新的结果对象
            from services.agents.capabilities.field_category_extractor import FieldExtractionResult
            return FieldExtractionResult(
                success=result.success,
                extractor_name=result.extractor_name,
                extracted_fields=extracted_fields,
                fields_count=len(extracted_fields),
                error_message=result.error_message,
                metadata=result.metadata
            )
            
        except Exception as e:
            self.logger.error(f"计算未认购数据时出错: {e}")
            return result
    
    def _parse_share_number(self, share_str: str) -> int:
        """
        解析股份数量字符串，返回数值
        
        Args:
            share_str: 股份数量字符串，如 "1,516,683,755股" 或 "715,893,206"
            
        Returns:
            解析后的数值，解析失败返回None
        """
        try:
            # 移除常见的单位和符号
            cleaned = share_str.replace('股', '').replace(',', '').replace('，', '').strip()
            
            # 尝试转换为整数
            return int(float(cleaned))
            
        except (ValueError, TypeError) as e:
            self.logger.warning(f"解析股份数量失败: {share_str} -> {e}")
            return None
    
