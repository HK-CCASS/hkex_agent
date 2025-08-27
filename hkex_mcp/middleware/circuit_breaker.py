# -*- coding: utf-8 -*-
"""
断路器中间件

实现断路器模式，防止MCP工具调用失败时的级联故障。
"""

import asyncio
import time
import logging
from enum import Enum
from typing import Callable, Any, Dict, Optional
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)


class CircuitState(Enum):
    """断路器状态"""
    CLOSED = "closed"       # 正常状态，允许请求通过
    OPEN = "open"          # 断路状态，阻止请求通过
    HALF_OPEN = "half_open" # 半开状态，允许部分请求通过以测试恢复


class CircuitBreaker:
    """断路器中间件"""
    
    def __init__(
        self,
        failure_threshold: int = 5,
        recovery_timeout: int = 60,
        expected_exception: Exception = Exception,
        success_threshold: int = 3,  # 半开状态需要的连续成功次数
        timeout: float = 30.0  # 调用超时时间
    ):
        """
        初始化断路器
        
        Args:
            failure_threshold: 触发断路的失败次数阈值
            recovery_timeout: 恢复尝试的超时时间（秒）
            expected_exception: 预期的异常类型
            success_threshold: 半开状态转为关闭状态需要的成功次数
            timeout: 单次调用超时时间
        """
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self.expected_exception = expected_exception
        self.success_threshold = success_threshold
        self.timeout = timeout
        
        # 状态管理
        self.state = CircuitState.CLOSED
        self.failure_count = 0
        self.success_count = 0
        self.last_failure_time: Optional[datetime] = None
        self.last_success_time: Optional[datetime] = None
        
        # 统计信息
        self.total_calls = 0
        self.total_failures = 0
        self.total_successes = 0
        self.state_changes: Dict[str, int] = {
            "closed_to_open": 0,
            "open_to_half_open": 0,
            "half_open_to_closed": 0,
            "half_open_to_open": 0
        }
        
        # 线程安全锁
        self._lock = asyncio.Lock()
        
        logger.info(f"断路器初始化：失败阈值={failure_threshold}, 恢复超时={recovery_timeout}秒")
    
    async def call(self, func: Callable, *args, **kwargs) -> Any:
        """
        执行函数调用（带断路器保护）
        
        Args:
            func: 要执行的函数
            *args, **kwargs: 函数参数
            
        Returns:
            函数执行结果
            
        Raises:
            CircuitBreakerOpenException: 断路器开启时
            TimeoutError: 调用超时
            Exception: 函数执行异常
        """
        async with self._lock:
            self.total_calls += 1
            
            # 检查断路器状态
            if self.state == CircuitState.OPEN:
                if self._should_attempt_reset():
                    self._transition_to_half_open()
                else:
                    raise CircuitBreakerOpenException(
                        f"断路器开启中，将在 {self._time_until_next_attempt():.1f} 秒后重试"
                    )
            
            # 在半开状态下限制并发
            if self.state == CircuitState.HALF_OPEN:
                logger.info("断路器处于半开状态，尝试测试调用")
        
        # 执行函数调用（释放锁后执行，避免长时间持锁）
        try:
            # 添加超时保护
            result = await asyncio.wait_for(
                self._execute_function(func, *args, **kwargs),
                timeout=self.timeout
            )
            
            # 成功处理
            await self._on_success()
            return result
            
        except asyncio.TimeoutError:
            await self._on_failure(TimeoutError(f"调用超时 ({self.timeout}秒)"))
            raise TimeoutError(f"调用超时 ({self.timeout}秒)")
        except self.expected_exception as e:
            await self._on_failure(e)
            raise e
        except Exception as e:
            # 非预期异常也算失败
            await self._on_failure(e)
            raise e
    
    async def _execute_function(self, func: Callable, *args, **kwargs) -> Any:
        """执行函数（支持同步和异步函数）"""
        if asyncio.iscoroutinefunction(func):
            return await func(*args, **kwargs)
        else:
            # 在线程池中执行同步函数
            loop = asyncio.get_event_loop()
            return await loop.run_in_executor(None, lambda: func(*args, **kwargs))
    
    async def _on_success(self) -> None:
        """处理成功调用"""
        async with self._lock:
            self.total_successes += 1
            self.last_success_time = datetime.now()
            
            if self.state == CircuitState.HALF_OPEN:
                self.success_count += 1
                logger.debug(f"半开状态成功调用: {self.success_count}/{self.success_threshold}")
                
                if self.success_count >= self.success_threshold:
                    self._transition_to_closed()
            
            elif self.state == CircuitState.CLOSED:
                # 重置失败计数
                self.failure_count = 0
    
    async def _on_failure(self, exception: Exception) -> None:
        """处理失败调用"""
        async with self._lock:
            self.total_failures += 1
            self.failure_count += 1
            self.last_failure_time = datetime.now()
            
            logger.warning(f"断路器记录失败 #{self.failure_count}: {exception}")
            
            if self.state == CircuitState.CLOSED:
                if self.failure_count >= self.failure_threshold:
                    self._transition_to_open()
            
            elif self.state == CircuitState.HALF_OPEN:
                # 半开状态的失败直接转为开启
                self._transition_to_open()
                # 重置成功计数
                self.success_count = 0
    
    def _should_attempt_reset(self) -> bool:
        """检查是否应该尝试重置断路器"""
        if not self.last_failure_time:
            return True
        
        elapsed = (datetime.now() - self.last_failure_time).total_seconds()
        return elapsed >= self.recovery_timeout
    
    def _time_until_next_attempt(self) -> float:
        """计算距离下次尝试的时间"""
        if not self.last_failure_time:
            return 0.0
        
        elapsed = (datetime.now() - self.last_failure_time).total_seconds()
        return max(0.0, self.recovery_timeout - elapsed)
    
    def _transition_to_open(self) -> None:
        """转换到开启状态"""
        old_state = self.state.value
        self.state = CircuitState.OPEN
        self.state_changes[f"{old_state}_to_open"] += 1
        
        logger.warning(
            f"断路器状态变更: {old_state} -> OPEN "
            f"(失败次数: {self.failure_count}/{self.failure_threshold})"
        )
    
    def _transition_to_half_open(self) -> None:
        """转换到半开状态"""
        self.state = CircuitState.HALF_OPEN
        self.success_count = 0
        self.state_changes["open_to_half_open"] += 1
        
        logger.info("断路器状态变更: OPEN -> HALF_OPEN (开始恢复测试)")
    
    def _transition_to_closed(self) -> None:
        """转换到关闭状态"""
        self.state = CircuitState.CLOSED
        self.failure_count = 0
        self.success_count = 0
        self.state_changes["half_open_to_closed"] += 1
        
        logger.info("断路器状态变更: HALF_OPEN -> CLOSED (恢复正常)")
    
    def get_stats(self) -> Dict[str, Any]:
        """获取断路器统计信息"""
        success_rate = 0.0
        if self.total_calls > 0:
            success_rate = self.total_successes / self.total_calls * 100
        
        return {
            "state": self.state.value,
            "failure_count": self.failure_count,
            "success_count": self.success_count,
            "total_calls": self.total_calls,
            "total_successes": self.total_successes,
            "total_failures": self.total_failures,
            "success_rate": f"{success_rate:.2f}%",
            "last_failure_time": self.last_failure_time.isoformat() if self.last_failure_time else None,
            "last_success_time": self.last_success_time.isoformat() if self.last_success_time else None,
            "state_changes": self.state_changes,
            "config": {
                "failure_threshold": self.failure_threshold,
                "recovery_timeout": self.recovery_timeout,
                "success_threshold": self.success_threshold,
                "timeout": self.timeout
            }
        }
    
    async def reset(self) -> None:
        """手动重置断路器"""
        async with self._lock:
            old_state = self.state.value
            self.state = CircuitState.CLOSED
            self.failure_count = 0
            self.success_count = 0
            
            logger.info(f"断路器已手动重置: {old_state} -> CLOSED")
    
    async def force_open(self) -> None:
        """强制打开断路器"""
        async with self._lock:
            old_state = self.state.value
            self.state = CircuitState.OPEN
            self.last_failure_time = datetime.now()
            
            logger.warning(f"断路器已强制打开: {old_state} -> OPEN")


class CircuitBreakerOpenException(Exception):
    """断路器开启异常"""
    pass
