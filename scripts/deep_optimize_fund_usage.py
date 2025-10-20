#!/usr/bin/env python3
"""
深度优化资金用途字段组
专门针对6个资金用途字段的提取率优化
"""

import asyncio
import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from services.agents.capabilities.extractors.placement_fund_usage_extractor import PlacementFundUsageExtractor

async def optimize_fund_usage():
    """深度优化资金用途字段组"""
    print("🔬 深度优化资金用途字段组")
    print("=" * 70)
    
    # 测试股票列表
    test_stocks = ["02013", "01072", "01676"]
    
    # 目标字段详细分析
    target_fields = [
        "募集资金用途原文", "资金用途标题", "预计募资金额", 
        "预计净募资金额", "资金用途分类", "资金分配比例"
    ]
    
    print(f"📊 目标字段（共{len(target_fields)}个）:")
    for i, field in enumerate(target_fields, 1):
        print(f"   {i:2d}. {field}")
    
    # 初始化提取器
    extractor = PlacementFundUsageExtractor()
    
    print("\n" + "=" * 70)
    print("📊 当前提取器状态分析")
    print("-" * 50)
    
    print(f"当前recall_query: '{extractor._load_recall_query()}'")
    print(f"当前target_fields数量: {len(extractor.target_fields)}")
    print("当前target_fields:")
    for i, field in enumerate(extractor.target_fields, 1):
        print(f"   {i:2d}. {field}")
    
    # 验证字段一致性
    missing_fields = set(target_fields) - set(extractor.target_fields)
    extra_fields = set(extractor.target_fields) - set(target_fields)
    
    if missing_fields:
        print(f"\n⚠️ 缺失字段: {missing_fields}")
    if extra_fields:
        print(f"\n⚠️ 多余字段: {extra_fields}")
    
    if not missing_fields and not extra_fields:
        print("\n✅ 字段定义完全一致")
    
    print("\n" + "=" * 70)
    print("📊 逐股票字段提取测试")
    print("-" * 50)
    
    overall_results = {}
    
    for stock_code in test_stocks:
        print(f"\n🏢 股票 {stock_code}:")
        
        try:
            # 测试提取
            context = {"stock_code": stock_code}
            result = await extractor.extract(stock_code, context)
            
            if result.success:
                extracted_fields = result.extracted_fields
                success_count = 0
                
                print("   字段提取结果:")
                for i, field in enumerate(target_fields, 1):
                    value = extracted_fields.get(field, "未提取")
                    if value and value != "文档未提及":
                        success_count += 1
                        status = "✅"
                    else:
                        status = "❌"
                    print(f"      {i:2d}. {status} {field}: {value[:50]}{'...' if len(str(value)) > 50 else ''}")
                
                success_rate = success_count / len(target_fields) * 100
                overall_results[stock_code] = {
                    "success_count": success_count,
                    "total_fields": len(target_fields),
                    "success_rate": success_rate,
                    "extracted_fields": extracted_fields
                }
                
                print(f"   📊 提取率: {success_count}/{len(target_fields)} ({success_rate:.1f}%)")
                
            else:
                print(f"   ❌ 提取失败: {result.error_message}")
                overall_results[stock_code] = {
                    "success_count": 0,
                    "total_fields": len(target_fields),
                    "success_rate": 0,
                    "error": result.error_message
                }
                
        except Exception as e:
            print(f"   ❌ 异常: {e}")
            overall_results[stock_code] = {
                "success_count": 0,
                "total_fields": len(target_fields),
                "success_rate": 0,
                "error": str(e)
            }
    
    # 综合分析
    print("\n" + "=" * 70)
    print("📈 综合分析与优化建议")
    print("=" * 70)
    
    total_success = sum(r.get("success_count", 0) for r in overall_results.values())
    total_possible = len(test_stocks) * len(target_fields)
    overall_rate = total_success / total_possible * 100
    
    print(f"📊 总体提取率: {total_success}/{total_possible} ({overall_rate:.1f}%)")
    
    # 字段级别分析
    field_analysis = {}
    for field in target_fields:
        success_stocks = []
        for stock_code, result in overall_results.items():
            if "extracted_fields" in result:
                value = result["extracted_fields"].get(field, "")
                if value and value != "文档未提及":
                    success_stocks.append(stock_code)
        
        field_analysis[field] = {
            "success_count": len(success_stocks),
            "success_stocks": success_stocks,
            "success_rate": len(success_stocks) / len(test_stocks) * 100
        }
    
    # 按成功率排序字段
    sorted_fields = sorted(field_analysis.items(), key=lambda x: x[1]["success_rate"], reverse=True)
    
    print("\n📊 字段级别分析（按成功率排序）:")
    print("   排名 | 字段名 | 成功率 | 成功股票")
    print("   " + "-" * 60)
    
    for i, (field, analysis) in enumerate(sorted_fields, 1):
        rate = analysis["success_rate"]
        stocks = ",".join(analysis["success_stocks"]) if analysis["success_stocks"] else "无"
        print(f"   {i:2d}   | {field:15s} | {rate:5.1f}% | {stocks}")
    
    # 识别问题字段
    low_performing_fields = [field for field, analysis in field_analysis.items() if analysis["success_rate"] < 70]
    
    if low_performing_fields:
        print(f"\n⚠️ 低表现字段（<70%）: {len(low_performing_fields)}个")
        for field in low_performing_fields:
            rate = field_analysis[field]["success_rate"]
            print(f"   - {field} ({rate:.1f}%)")
        
        print("\n🔧 优化建议:")
        print("   1. 增强recall_query覆盖更多资金用途相关术语")
        print("   2. 优化LLM提示词，明确各字段的提取要求")
        print("   3. 增加资金用途章节的专门搜索策略")
        print("   4. 加强字段间的关联性提取逻辑")
        print("   5. 优化分类和比例计算的后处理逻辑")
    
    # 高表现字段分析
    high_performing_fields = [field for field, analysis in field_analysis.items() if analysis["success_rate"] >= 70]
    
    if high_performing_fields:
        print(f"\n✅ 高表现字段（≥70%）: {len(high_performing_fields)}个")
        for field in high_performing_fields:
            rate = field_analysis[field]["success_rate"]
            print(f"   - {field} ({rate:.1f}%)")

if __name__ == "__main__":
    asyncio.run(optimize_fund_usage())
