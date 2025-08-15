#!/usr/bin/env python3
"""
检查配股表结构和数据
"""

import asyncio
import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from services.tools import ClickHouseQueryTool

async def check_placement_table():
    tool = ClickHouseQueryTool()
    
    # 查看表结构
    print("🔍 查看配股表结构...")
    result = await tool.execute_query('DESCRIBE placement')
    if result.success:
        print('配股表结构:')
        for row in result.data:
            print(f'  {row}')
    else:
        print(f'查看表结构失败: {result.error}')
    
    # 查看一些样本数据
    print("\n📊 查看样本数据...")
    result = await tool.execute_query('SELECT * FROM placement LIMIT 2')
    if result.success and result.data:
        print(f'样本数据:')
        for row in result.data:
            print(f'  {row}')
    else:
        print('配股表中无数据或查询失败')
        if result.error:
            print(f'错误: {result.error}')

if __name__ == "__main__":
    asyncio.run(check_placement_table())
