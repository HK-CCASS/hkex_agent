"""
专门LLM字段提取器模块

包含配股和供股的8个专门的LLM字段提取器，实现统一的向量搜索+LLM提取架构：

基础信息组：
- PlacementBasicInfoExtractor: 配股基础信息字段提取器（15个字段，placement表）
- BasicInfoExtractor: 供股基础信息字段提取器（21个字段，rights_issue表）

配股专业字段组：
- PlacementStructureFinancialExtractor: 配股结构与财务数据合并提取器（15个字段）
- PlacementFundUsageExtractor: 配股资金用途字段提取器（1个字段）
- PlacementShareholderStructureExtractor: 配股股东结构字段提取器（2个字段）
- PlacementTimelineExtractor: 配股时间节点字段提取器（6个字段）
- PlacementResultExtractor: 配股结果字段提取器（4个字段）
- PlacementUnderwritingExtractor: 配股承销信息字段提取器（3个字段）

供股专业字段组：
- StockStructureExtractor: 股本结构字段提取器（4个字段）
- FinancialDataExtractor: 财务数据字段提取器（6个字段）
- FundUsageExtractor: 资金用途字段提取器（4个字段）
- OwnershipExtractor: 股权结构字段提取器（4个字段）
- TimelineExtractor: 时间节点字段提取器（4个字段）
- RightsIssueResultExtractor: 供股结果字段提取器（7个字段）
- UnderwritingExtractor: 承销信息字段提取器（5个字段）

所有提取器都继承BaseFieldExtractor，确保统一的接口和处理流程。

作者: HKEX分析团队
版本: 2.0.0
"""

# 导入配股专门提取器
from .placement_basic_info_extractor import PlacementBasicInfoExtractor
from .placement_structure_financial_extractor import PlacementStructureFinancialExtractor
from .placement_fund_usage_extractor import PlacementFundUsageExtractor
from .placement_shareholder_structure_extractor import PlacementShareholderStructureExtractor
from .placement_timeline_extractor import PlacementTimelineExtractor
from .placement_result_extractor import PlacementResultExtractor
from .placement_underwriting_extractor import PlacementUnderwritingExtractor

# 导入合股专门提取器
from .consolidation_basic_info_extractor import ConsolidationBasicInfoExtractor
from .consolidation_stock_structure_extractor import ConsolidationStockStructureExtractor
from .consolidation_financial_impact_extractor import ConsolidationFinancialImpactExtractor
from .consolidation_timeline_extractor import ConsolidationTimelineExtractor
from .consolidation_impact_extractor import ConsolidationImpactExtractor

# 导入供股专门提取器
from .basic_info_extractor import BasicInfoExtractor
from .financial_data_extractor import FinancialDataExtractor
from .fund_usage_extractor import FundUsageExtractor
from .ownership_extractor import OwnershipExtractor
from .rights_issue_result_extractor import RightsIssueResultExtractor
from .stock_structure_extractor import StockStructureExtractor
from .timeline_extractor import TimelineExtractor
from .underwriting_extractor import UnderwritingExtractor

# 导出所有提取器
__all__ = [
    # 配股提取器
    'PlacementBasicInfoExtractor',           # 配股基础信息 (15字段, placement表)
    'PlacementStructureFinancialExtractor',  # 配股结构与财务数据 (15字段)
    'PlacementFundUsageExtractor',           # 配股资金用途 (1字段)
    'PlacementShareholderStructureExtractor', # 配股股东结构 (2字段)
    'PlacementTimelineExtractor',            # 配股时间节点 (6字段)
    'PlacementResultExtractor',              # 配股结果 (4字段)
    'PlacementUnderwritingExtractor',        # 配股承销信息 (3字段)

    # 供股提取器
    'BasicInfoExtractor',                    # 供股基础信息 (21字段, rights_issue表)
    'StockStructureExtractor',               # 股本结构 (4字段)
    'FinancialDataExtractor',                # 财务数据 (6字段)
    'FundUsageExtractor',                    # 资金用途 (4字段)
    'OwnershipExtractor',                    # 股权结构 (4字段)
    'TimelineExtractor',                     # 时间节点 (4字段)
    'RightsIssueResultExtractor',            # 供股结果 (7字段)
    'UnderwritingExtractor'                  # 承销信息 (5字段)
]

# 提取器映射字典，便于动态实例化
EXTRACTOR_CLASSES = {
    # 配股提取器映射
    'placement_basic_info': PlacementBasicInfoExtractor,
    'placement_structure_financial': PlacementStructureFinancialExtractor,
    'placement_fund_usage': PlacementFundUsageExtractor,
    'placement_shareholder_structure': PlacementShareholderStructureExtractor,
    'placement_timeline': PlacementTimelineExtractor,
    'placement_result': PlacementResultExtractor,
    'placement_underwriting': PlacementUnderwritingExtractor,

    # 供股提取器映射
    'basic_info': BasicInfoExtractor,
    'stock_structure': StockStructureExtractor,
    'financial_data': FinancialDataExtractor,
    'fund_usage': FundUsageExtractor,
    'ownership': OwnershipExtractor,
    'timeline': TimelineExtractor,
    'rights_issue_result': RightsIssueResultExtractor,
    'underwriting': UnderwritingExtractor
}