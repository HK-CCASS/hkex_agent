#!/usr/bin/env python3
"""
脚本工具模块

提供脚本公共功能，避免代码重复：
- 项目路径管理
- 日志配置
- 常用常量
- 错误处理装饰器

作者: HKEX分析团队
版本: 1.0.0
"""

import sys
import logging
from pathlib import Path
from functools import wraps
from typing import Callable, Any
from datetime import datetime


def setup_project_path():
    """
    设置项目路径到sys.path
    
    Returns:
        Path: 项目根目录路径
    """
    project_root = Path(__file__).parent.parent
    if str(project_root) not in sys.path:
        sys.path.insert(0, str(project_root))
    return project_root


def setup_logging(
    level: int = logging.INFO,
    include_file: bool = False,
    file_prefix: str = "script"
) -> logging.Logger:
    """
    设置统一的日志配置
    
    Args:
        level: 日志级别
        include_file: 是否输出到文件
        file_prefix: 日志文件前缀
    
    Returns:
        logging.Logger: 配置好的logger
    """
    # 创建格式化器
    formatter = logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    # 配置根logger
    root_logger = logging.getLogger()
    root_logger.setLevel(level)
    
    # 清除现有handlers
    for handler in root_logger.handlers[:]:
        root_logger.removeHandler(handler)
    
    # 添加控制台handler
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(formatter)
    root_logger.addHandler(console_handler)
    
    # 可选：添加文件handler
    if include_file:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        log_file = f"{file_prefix}_{timestamp}.log"
        file_handler = logging.FileHandler(log_file)
        file_handler.setFormatter(formatter)
        root_logger.addHandler(file_handler)
    
    return logging.getLogger(__name__)


def error_handler(default_return: Any = None, log_error: bool = True):
    """
    通用错误处理装饰器
    
    Args:
        default_return: 发生错误时的默认返回值
        log_error: 是否记录错误日志
    
    Returns:
        装饰器函数
    """
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        async def async_wrapper(*args, **kwargs):
            try:
                return await func(*args, **kwargs)
            except Exception as e:
                if log_error:
                    logger = logging.getLogger(func.__module__)
                    logger.error(f"{func.__name__}执行失败: {e}")
                return default_return
        
        @wraps(func)
        def sync_wrapper(*args, **kwargs):
            try:
                return func(*args, **kwargs)
            except Exception as e:
                if log_error:
                    logger = logging.getLogger(func.__module__)
                    logger.error(f"{func.__name__}执行失败: {e}")
                return default_return
        
        # 根据函数类型返回相应的wrapper
        import asyncio
        if asyncio.iscoroutinefunction(func):
            return async_wrapper
        else:
            return sync_wrapper
    
    return decorator


def format_duration(seconds: float) -> str:
    """
    格式化时间长度
    
    Args:
        seconds: 秒数
    
    Returns:
        str: 格式化的时间字符串
    """
    if seconds < 1:
        return f"{seconds*1000:.0f}ms"
    elif seconds < 60:
        return f"{seconds:.2f}s"
    else:
        minutes = int(seconds // 60)
        secs = seconds % 60
        return f"{minutes}m{secs:.1f}s"


def truncate_text(text: str, max_length: int = 100, suffix: str = "...") -> str:
    """
    截断文本
    
    Args:
        text: 原始文本
        max_length: 最大长度
        suffix: 截断后缀
    
    Returns:
        str: 截断后的文本
    """
    if len(text) <= max_length:
        return text
    return text[:max_length - len(suffix)] + suffix


# 常用常量
class Constants:
    """脚本常量"""
    
    # 默认股票代码列表
    DEFAULT_STOCK_CODES = ["00745", "02328", "01800"]
    
    # 默认分析意图
    DEFAULT_INTENTS = [
        "分析供股详细信息",
        "重点关注供股价格和折让情况", 
        "分析供股后股本变化影响",
        "查看包销商和认购结果"
    ]
    
    # 结果文件配置
    RESULT_FILE_PREFIX = "llm_enhanced_result"
    LOG_FILE_PREFIX = "llm_enhanced_log"
    
    # 显示配置
    MAX_PREVIEW_LENGTH = 1000
    MAX_KEYWORDS_DISPLAY = 10
    MAX_DOCUMENTS_DISPLAY = 20


# 预配置的logger（简化脚本中的使用）
def get_logger(name: str = None, level: int = logging.INFO) -> logging.Logger:
    """
    获取预配置的logger
    
    Args:
        name: logger名称
        level: 日志级别
    
    Returns:
        logging.Logger: 配置好的logger
    """
    logger_name = name or __name__
    logger = logging.getLogger(logger_name)
    
    if not logger.handlers:
        # 如果没有配置过，使用默认配置
        setup_logging(level)
    
    return logger
