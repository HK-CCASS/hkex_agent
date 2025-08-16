"""
重试管理器
提供统一的重试决策和控制功能
"""

import logging
from typing import Dict, Any, Optional

logger = logging.getLogger(__name__)


class RetryDecision:
    """重试决策结果"""
    RETRY = "retry"
    CONTINUE = "continue"
    ERROR = "error"


class RetryManager:
    """统一的重试管理器"""
    
    def __init__(self, 
                 quality_threshold: float = 0.5,
                 max_retries: int = 2):
        """
        初始化重试管理器
        
        Args:
            quality_threshold: 质量分数阈值
            max_retries: 最大重试次数
        """
        self.quality_threshold = quality_threshold
        self.max_retries = max_retries
    
    def should_retry(self, 
                    quality_score: float,
                    error_count: int,
                    max_retries: Optional[int] = None) -> str:
        """
        决定是否重试执行
        
        Args:
            quality_score: 当前质量分数
            error_count: 当前错误次数
            max_retries: 最大重试次数（可选，使用实例默认值）
            
        Returns:
            重试决策: "retry", "continue", "error"
        """
        try:
            if max_retries is None:
                max_retries = self.max_retries
            
            # 如果错误次数超过限制，进入错误处理
            if error_count > max_retries:
                logger.error(f"错误次数超过限制({max_retries})，进入错误处理")
                return RetryDecision.ERROR
            
            # 如果有错误且质量分数过低，且未超过重试限制，重试
            if error_count > 0 and error_count <= max_retries and quality_score < self.quality_threshold:
                logger.info(f"质量分数过低({quality_score:.2f})，重试执行")
                return RetryDecision.RETRY
            
            # 否则继续执行
            return RetryDecision.CONTINUE
            
        except Exception as e:
            logger.error(f"重试决策失败: {e}")
            return RetryDecision.ERROR
    
    def should_retry_with_state(self, state: Dict[str, Any]) -> str:
        """
        基于状态字典决定是否重试
        
        Args:
            state: 工作流状态字典
            
        Returns:
            重试决策: "retry", "continue", "error"
        """
        try:
            # 从状态中提取参数
            preliminary_insights = state.get('preliminary_insights', {})
            quality_score = preliminary_insights.get('quality_score', 0.0)
            error_count = state.get('error_count', 0)
            
            # 尝试从workflow_config或默认值获取max_retries
            max_retries = None
            if 'workflow_config' in state:
                max_retries = state['workflow_config'].get('max_retries')
            if max_retries is None:
                max_retries = state.get('max_retries', self.max_retries)
            
            return self.should_retry(quality_score, error_count, max_retries)
            
        except Exception as e:
            logger.error(f"基于状态的重试决策失败: {e}")
            return RetryDecision.ERROR
    
    def increment_error_count(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """
        增加错误计数
        
        Args:
            state: 工作流状态
            
        Returns:
            更新后的状态
        """
        current_count = state.get('error_count', 0)
        return {"error_count": current_count + 1}
    
    def get_retry_info(self, error_count: int, max_retries: Optional[int] = None) -> Dict[str, Any]:
        """
        获取重试信息
        
        Args:
            error_count: 当前错误次数
            max_retries: 最大重试次数
            
        Returns:
            重试信息字典
        """
        if max_retries is None:
            max_retries = self.max_retries
            
        return {
            "current_error_count": error_count,
            "max_retries": max_retries,
            "remaining_retries": max(0, max_retries - error_count),
            "can_retry": error_count <= max_retries
        }