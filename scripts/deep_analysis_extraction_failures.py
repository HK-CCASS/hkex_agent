#!/usr/bin/env python3
"""
深度分析配股字段提取失败原因
Claude 4.0 Sonnet专业诊断工具
"""

import asyncio
import sys
import os
from datetime import datetime

# 添加项目根目录到路径
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from services.agents.capabilities.extractors.placement_structure_financial_extractor import PlacementStructureFinancialExtractor
from services.agents.capabilities.extractors.placement_fund_usage_extractor import PlacementFundUsageExtractor
from services.storage.clickhouse_pdf_storage import ClickHousePDFStorage


async def analyze_extraction_failures():
    """深度分析关键字段提取失败的原因"""
    print("🚀 Claude 4.0 Sonnet - 深度诊断配股字段提取失败")
    print("=" * 80)
    
    # 重点分析的股票（表现好的和差的）
    focus_stocks = [
        ("02013", "中等表现"),
        ("08367", "最佳表现"), 
        ("08029", "最差表现"),
        ("01341", "良好表现")
    ]
    
    # 初始化提取器
    structure_extractor = PlacementStructureFinancialExtractor()
    fund_extractor = PlacementFundUsageExtractor()
    storage = ClickHousePDFStorage()
    
    for stock_code, description in focus_stocks:
        print(f"\n{'='*60}")
        print(f"🔍 深度分析: {stock_code} ({description})")
        print(f"{'='*60}")
        
        # 1. 检查文档状态
        print("📄 1. 文档状态检查")
        query_sql = f"""
        SELECT 
            stock_code, document_type, document_title, 
            chunks_count, vectors_count, processing_status
        FROM hkex_analysis.pdf_documents 
        WHERE stock_code = '{stock_code}'
        """
        
        result = await storage.ch_tool.execute_query(query_sql)
        if result.success and result.data:
            for doc in result.data:
                print(f"   📊 类型: {doc['document_type']}")
                print(f"   📝 标题: {doc['document_title']}")
                print(f"   📈 块数: {doc['chunks_count']}, 向量: {doc['vectors_count']}")
                print(f"   ✅ 状态: {doc['processing_status']}")
        else:
            print("   ❌ 无文档记录")
            continue
        
        # 2. 测试配股结构与财务数据提取
        print("\n💰 2. 配股结构与财务数据提取测试")
        try:
            structure_result = await structure_extractor.extract(stock_code)
            print(f"   提取成功: {structure_result.success}")
            if structure_result.success:
                extracted = sum(1 for v in structure_result.extracted_fields.values() 
                              if v != "文档未提及")
                total = len(structure_result.extracted_fields)
                print(f"   提取率: {extracted}/{total} ({extracted/total*100:.1f}%)")
                
                # 显示具体提取结果
                print("   🔍 详细结果:")
                for field, value in structure_result.extracted_fields.items():
                    status = "✅" if value != "文档未提及" else "❌"
                    print(f"      {status} {field}: {value}")
            else:
                print(f"   ❌ 错误: {structure_result.error_message}")
        except Exception as e:
            print(f"   ❌ 异常: {e}")
        
        # 3. 测试资金用途提取
        print("\n💼 3. 资金用途提取测试")
        try:
            fund_result = await fund_extractor.extract(stock_code)
            print(f"   提取成功: {fund_result.success}")
            if fund_result.success:
                extracted = sum(1 for v in fund_result.extracted_fields.values() 
                              if v != "文档未提及")
                total = len(fund_result.extracted_fields)
                print(f"   提取率: {extracted}/{total} ({extracted/total*100:.1f}%)")
                
                # 显示具体提取结果
                print("   🔍 详细结果:")
                for field, value in fund_result.extracted_fields.items():
                    status = "✅" if value != "文档未提及" else "❌"
                    print(f"      {status} {field}: {value}")
            else:
                print(f"   ❌ 错误: {fund_result.error_message}")
        except Exception as e:
            print(f"   ❌ 异常: {e}")
        
        # 4. 分析向量搜索情况
        print("\n🔍 4. 向量搜索状况")
        if hasattr(structure_result, 'search_results') and structure_result.search_results:
            print(f"   向量搜索结果: {len(structure_result.search_results)} 个文档")
        else:
            print("   ❌ 向量搜索无结果或无记录")
        
        print("\n" + "-"*40)
    
    # 5. 总结分析
    print(f"\n{'='*60}")
    print("🎯 失败原因分析总结")
    print(f"{'='*60}")
    
    print("基于深度分析，可能的失败原因：")
    print("1. 🔍 向量搜索问题:")
    print("   - document_types匹配仍有遗漏")
    print("   - 搜索查询词不够精准")
    print("   - 相似度阈值过严")
    
    print("\n2. 🤖 LLM提取问题:")
    print("   - 提示词不够具体")
    print("   - 字段定义不够清晰")
    print("   - 上下文长度限制")
    
    print("\n3. 📊 置信度问题:")
    print("   - 0.2阈值可能仍过严")
    print("   - 应该针对关键字段降到0.1或更低")
    
    print("\n4. 📄 文档处理问题:")
    print("   - 文档分块可能丢失关键信息")
    print("   - 重要段落未被正确识别")


async def main():
    await analyze_extraction_failures()


if __name__ == "__main__":
    asyncio.run(main())
