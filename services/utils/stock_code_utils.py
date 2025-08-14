"""
股票代码格式处理工具

处理不同数据源之间的股票代码格式差异：
- ClickHouse: 使用 00339.hk 格式
- Milvus: 使用 00339 格式
"""

import re
from typing import Optional


def normalize_stock_code(stock_code: str) -> str:
    """
    标准化股票代码为不带后缀的格式
    
    Args:
        stock_code: 原始股票代码
        
    Returns:
        标准化后的股票代码 (不带.hk后缀)
        
    Examples:
        >>> normalize_stock_code("00339.hk")
        "00339"
        >>> normalize_stock_code("00339")
        "00339"
        >>> normalize_stock_code("1398.HK")
        "01398"
    """
    if not stock_code:
        return ""
    
    # 移除.hk或.HK后缀
    code = re.sub(r'\.hk$', '', stock_code, flags=re.IGNORECASE)
    
    # 确保代码为5位数格式
    if code.isdigit():
        code = code.zfill(5)
    
    return code


def to_clickhouse_format(stock_code: str) -> str:
    """
    转换股票代码为ClickHouse格式 (带.hk后缀)
    
    Args:
        stock_code: 股票代码
        
    Returns:
        ClickHouse格式的股票代码
        
    Examples:
        >>> to_clickhouse_format("00339")
        "00339.hk"
        >>> to_clickhouse_format("00339.hk")
        "00339.hk"
    """
    normalized = normalize_stock_code(stock_code)
    if normalized and not normalized.endswith('.hk'):
        return f"{normalized}.hk"
    return stock_code


def to_milvus_format(stock_code: str) -> str:
    """
    转换股票代码为Milvus格式 (不带.hk后缀)
    
    Args:
        stock_code: 股票代码
        
    Returns:
        Milvus格式的股票代码
        
    Examples:
        >>> to_milvus_format("00339.hk")
        "00339"
        >>> to_milvus_format("00339")
        "00339"
    """
    return normalize_stock_code(stock_code)


def is_valid_hk_stock_code(stock_code: str) -> bool:
    """
    验证是否为有效的港股代码
    
    Args:
        stock_code: 股票代码
        
    Returns:
        是否为有效代码
        
    Examples:
        >>> is_valid_hk_stock_code("00339")
        True
        >>> is_valid_hk_stock_code("00339.hk")
        True
        >>> is_valid_hk_stock_code("invalid")
        False
    """
    if not stock_code:
        return False
    
    normalized = normalize_stock_code(stock_code)
    
    # 港股代码应该是4-5位数字
    return bool(re.match(r'^\d{4,5}$', normalized))


# 测试函数
if __name__ == "__main__":
    test_codes = ["00339", "00339.hk", "1398.HK", "0700", "invalid"]
    
    print("股票代码格式转换测试:")
    for code in test_codes:
        print(f"原始: {code}")
        print(f"  标准化: {normalize_stock_code(code)}")
        print(f"  ClickHouse: {to_clickhouse_format(code)}")
        print(f"  Milvus: {to_milvus_format(code)}")
        print(f"  有效性: {is_valid_hk_stock_code(code)}")
        print()
