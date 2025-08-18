"""
HKEX 工作流系统包初始化模块

这个包提供了自定义工作流系统，支持多Agent协同分析。
工作流系统支持供股、配股、合股等企业行动的智能分析，
通过可配置的Agent组合提供全面的财务分析和市场洞察。

主要模块：
- custom_workflow: 自定义工作流核心实现
- workflow_manager: 工作流管理器
- config_templates: 预设配置模板

作者: HKEX分析团队
版本: 1.0.0
"""

__version__ = "1.0.0"

from .custom_workflow import (
    CustomWorkflow,
    CustomWorkflowConfig,
    AgentType,
    AgentConfig,
    CustomPromptConfig,
    ExecutionMode,
    WorkflowStatus
)

from .workflow_manager import WorkflowManager

__all__ = [
    "CustomWorkflow",
    "CustomWorkflowConfig", 
    "AgentType",
    "AgentConfig",
    "CustomPromptConfig",
    "ExecutionMode",
    "WorkflowStatus",
    "WorkflowManager"
]