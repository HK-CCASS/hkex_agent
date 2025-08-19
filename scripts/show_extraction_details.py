#!/usr/bin/env python3
"""
显示字段提取详细结果的脚本
用于查看具体的提取信息内容
"""

import asyncio
import json
import sys
import os
from pathlib import Path

# 添加项目根目录到Python路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from services.agents.capabilities.field_category_extractor import FieldCategoryExtractor

async def show_extraction_details(stock_code: str):
    """显示指定股票的详细提取结果"""
    
    print(f"\n🔍 股票 {stock_code} 详细提取结果")
    print("=" * 80)
    
    # 初始化提取器
    extractor = FieldCategoryExtractor()
    
    # 执行提取
    result = await extractor.extract_all_fields(stock_code)
    
    # 显示基础信息
    print("\n📋 基础信息 (从ClickHouse获取)")
    print("-" * 50)
    basic_info = result.get('basic_info', {})
    for field, value in basic_info.items():
        print(f"  {field}: {value}")
    
    # 显示专业字段
    print("\n🧠 专业字段 (LLM提取)")
    print("-" * 50)
    
    professional_fields = {
        'stock_structure': '股本结构',
        'financial_data': '财务数据', 
        'fund_usage': '资金用途',
        'ownership': '股权结构',
        'timeline': '时间节点',
        'acceptance': '接纳结果',
        'unsubscribed': '未认购处理',
        'underwriting': '承销信息'
    }
    
    for field_group, group_name in professional_fields.items():
        group_data = result.get(field_group, {})
        if group_data:
            print(f"\n  📊 {group_name}:")
            for field, value in group_data.items():
                print(f"    {field}: {value}")
    
    # 显示汇总信息
    print(f"\n📈 提取汇总")
    print("-" * 50)
    print(f"  提取状态: {result.get('extraction_status', 'N/A')}")
    print(f"  完整率: {result.get('completeness_rate', 'N/A')}")
    print(f"  提取时间: {result.get('extraction_time', 'N/A')}")
    print(f"  总字段数: {result.get('total_fields', 'N/A')}")
    print(f"  成功字段数: {result.get('successful_fields', 'N/A')}")
    
    # 显示质量评估
    quality_assessment = result.get('quality_assessment', {})
    if quality_assessment:
        print(f"\n🔍 质量评估")
        print("-" * 50)
        for key, value in quality_assessment.items():
            print(f"  {key}: {value}")
    
    # 保存到JSON文件
    output_file = f"extraction_details_{stock_code}.json"
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
    
    print(f"\n💾 详细结果已保存到: {output_file}")
    
    return result

async def main():
    """主函数"""
    
    if len(sys.argv) != 2:
        print("用法: python3 scripts/show_extraction_details.py <股票代码>")
        print("例如: python3 scripts/show_extraction_details.py 00200")
        sys.exit(1)
    
    stock_code = sys.argv[1]
    
    try:
        await show_extraction_details(stock_code)
        print("\n✅ 详细信息显示完成!")
    except Exception as e:
        print(f"\n❌ 错误: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

if __name__ == "__main__":
    asyncio.run(main())
