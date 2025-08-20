"""
能力模块基类

定义了所有供股Agent能力模块的统一接口和基础功能。
确保各能力模块的一致性和可扩展性。

作者: HKEX分析团队
版本: 1.0.0
"""

import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Dict, List, Any, Optional

logger = logging.getLogger(__name__)


@dataclass
class CapabilityResult:
    """能力执行结果数据结构"""
    success: bool
    data: Dict[str, Any]
    error_message: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None


class BaseCapability(ABC):
    """
    能力模块基类
    
    定义了所有供股Agent能力模块的统一接口。
    每个能力模块都应该继承这个基类并实现抽象方法。
    """
    
    def __init__(self, capability_name: str):
        """
        初始化能力模块
        
        Args:
            capability_name: 能力名称
        """
        self.capability_name = capability_name
        self.logger = logging.getLogger(f"{__name__}.{capability_name}")
        self.logger.info(f"初始化{capability_name}能力模块")
    
    @abstractmethod
    async def execute(self, 
                     stock_code: str, 
                     context_data: Dict[str, Any] = None, 
                     **kwargs) -> CapabilityResult:
        """
        执行能力功能
        
        Args:
            stock_code: 股票代码
            context_data: 上下文数据
            **kwargs: 其他参数
            
        Returns:
            能力执行结果
        """
        pass
    
    @abstractmethod
    def get_required_fields(self) -> List[str]:
        """
        获取该能力模块负责提取的字段列表
        
        Returns:
            字段名称列表
        """
        pass
    
    def validate_input(self, stock_code: str, **kwargs) -> bool:
        """
        验证输入参数
        
        Args:
            stock_code: 股票代码
            **kwargs: 其他参数
            
        Returns:
            验证是否通过
        """
        if not stock_code or not isinstance(stock_code, str):
            self.logger.error("股票代码无效")
            return False
        return True
    
    def create_success_result(self, data: Dict[str, Any], 
                            metadata: Dict[str, Any] = None) -> CapabilityResult:
        """
        创建成功结果
        
        Args:
            data: 结果数据
            metadata: 元数据
            
        Returns:
            成功的能力结果
        """
        return CapabilityResult(
            success=True,
            data=data,
            metadata=metadata or {}
        )
    
    def create_error_result(self, error_message: str, 
                          partial_data: Dict[str, Any] = None) -> CapabilityResult:
        """
        创建错误结果
        
        Args:
            error_message: 错误消息
            partial_data: 部分数据（如果有）
            
        Returns:
            错误的能力结果
        """
        return CapabilityResult(
            success=False,
            data=partial_data or {},
            error_message=error_message
        )
    
    async def close(self):
        """
        清理资源
        """
        self.logger.info(f"{self.capability_name}能力模块资源已清理")