"""
专门LLM字段提取器模块

包含9个专门的LLM字段提取器，实现统一的向量搜索+LLM提取架构：

基础信息组：
- BasicInfoExtractor: 基础信息字段提取器（21个字段，来自rights_issue表）

财务字段组：
- StockStructureExtractor: 股本结构字段提取器（6个字段）
- FinancialDataExtractor: 财务数据字段提取器（6个字段）
- FundUsageExtractor: 资金用途字段提取器（4个字段）
- OwnershipExtractor: 股权结构字段提取器（4个字段）

流程字段组：
- TimelineExtractor: 时间节点字段提取器（5个字段）
- AcceptanceExtractor: 接纳结果字段提取器（4个字段）
- UnsubscribedExtractor: 未认购处理字段提取器（3个字段）
- UnderwritingExtractor: 承销信息字段提取器（3个字段）

所有提取器都继承BaseFieldExtractor，确保统一的接口和处理流程。

作者: HKEX分析团队
版本: 1.0.0
"""

# 导入所有已实现的专门提取器
from .basic_info_extractor import BasicInfoExtractor
from .stock_structure_extractor import StockStructureExtractor
from .financial_data_extractor import FinancialDataExtractor
from .fund_usage_extractor import FundUsageExtractor
from .ownership_extractor import OwnershipExtractor
from .timeline_extractor import TimelineExtractor
from .acceptance_extractor import AcceptanceExtractor
from .unsubscribed_extractor import UnsubscribedExtractor
from .underwriting_extractor import UnderwritingExtractor

# 导出所有9个专门提取器
__all__ = [
    'BasicInfoExtractor',           # 基础信息组 (21个字段, rights_issue表)
    'StockStructureExtractor',      # 财务组1: 股本结构 (6个字段)
    'FinancialDataExtractor',       # 财务组2: 财务数据 (6个字段)
    'FundUsageExtractor',           # 财务组3: 资金用途 (4个字段)
    'OwnershipExtractor',           # 财务组4: 股权结构 (4个字段)
    'TimelineExtractor',            # 流程组1: 时间节点 (5个字段)
    'AcceptanceExtractor',          # 流程组2: 接纳结果 (4个字段)
    'UnsubscribedExtractor',        # 流程组3: 未认购处理 (3个字段)
    'UnderwritingExtractor'         # 流程组4: 承销信息 (3个字段)
]

# 提取器映射字典，便于动态实例化
EXTRACTOR_CLASSES = {
    'basic_info': BasicInfoExtractor,
    'stock_structure': StockStructureExtractor,
    'financial_data': FinancialDataExtractor,
    'fund_usage': FundUsageExtractor,
    'ownership': OwnershipExtractor,
    'timeline': TimelineExtractor,
    'acceptance': AcceptanceExtractor,
    'unsubscribed': UnsubscribedExtractor,
    'underwriting': UnderwritingExtractor
}
