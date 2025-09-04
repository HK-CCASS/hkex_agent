"""
供股Agent能力模块

这个包含了供股专家Agent的各种专门能力模块，
实现了模块化的数据获取和分析功能。

能力模块：
- FieldCategoryExtractor: 统一字段分类提取器，整合8个专门提取器
- BaseCapability: 能力模块基类，定义统一接口
- BaseFieldExtractor: 字段提取器基类，支持向量搜索+LLM提取架构

作者: HKEX分析团队
版本: 1.0.0
"""