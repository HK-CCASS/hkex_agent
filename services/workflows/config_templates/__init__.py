"""
工作流配置模板包

提供预设的工作流配置模板，方便快速创建常用的分析工作流。

作者: HKEX分析团队
版本: 1.0.0
"""

__version__ = "1.0.0"

from .template_loader import get_template_loader

__all__ = ["get_template_loader"]