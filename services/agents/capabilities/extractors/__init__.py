"""
专门LLM字段提取器模块

包含8个专门的LLM字段提取器，实现统一的向量搜索+LLM提取架构：

基础信息组：
- BasicInfoExtractor: 基础信息字段提取器（21个字段，来自rights_issue表）

财务字段组：
- StockStructureExtractor: 股本结构字段提取器（4个字段）
- FinancialDataExtractor: 财务数据字段提取器（6个字段）
- FundUsageExtractor: 资金用途字段提取器（4个字段）
- OwnershipExtractor: 股权结构字段提取器（4个字段）

流程字段组：
- TimelineExtractor: 时间节点字段提取器（4个字段）
- RightsIssueResultExtractor: 供股结果字段提取器（7个字段：接纳结果4个+未认购处理3个）
- UnderwritingExtractor: 承销信息字段提取器（5个字段）

所有提取器都继承BaseFieldExtractor，确保统一的接口和处理流程。

作者: HKEX分析团队
版本: 1.0.0
"""

# 导入所有已实现的专门提取器
from .basic_info_extractor import BasicInfoExtractor
from .financial_data_extractor import FinancialDataExtractor
from .fund_usage_extractor import FundUsageExtractor
from .ownership_extractor import OwnershipExtractor
from .rights_issue_result_extractor import RightsIssueResultExtractor
from .stock_structure_extractor import StockStructureExtractor
from .timeline_extractor import TimelineExtractor
from .underwriting_extractor import UnderwritingExtractor

# 导出所有8个专门提取器
__all__ = [
    'BasicInfoExtractor',           # 基础信息组 (21个字段, rights_issue表)
    'StockStructureExtractor',      # 财务组1: 股本结构 (4个字段)
    'FinancialDataExtractor',       # 财务组2: 财务数据 (6个字段)
    'FundUsageExtractor',           # 财务组3: 资金用途 (4个字段)
    'OwnershipExtractor',           # 财务组4: 股权结构 (4个字段)
    'TimelineExtractor',            # 流程组1: 时间节点 (4个字段)
    'RightsIssueResultExtractor',   # 流程组2: 供股结果 (7个字段: 接纳结果4个+未认购处理3个)
    'UnderwritingExtractor'         # 流程组3: 承销信息 (5个字段)
]

# 提取器映射字典，便于动态实例化
EXTRACTOR_CLASSES = {
    'basic_info': BasicInfoExtractor,
    'stock_structure': StockStructureExtractor,
    'financial_data': FinancialDataExtractor,
    'fund_usage': FundUsageExtractor,
    'ownership': OwnershipExtractor,
    'timeline': TimelineExtractor,
    'rights_issue_result': RightsIssueResultExtractor,
    'underwriting': UnderwritingExtractor
}
