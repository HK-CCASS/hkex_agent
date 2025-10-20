#!/usr/bin/env python3
"""
深度诊断配股结构与财务数据字段组失败原因
"""

import asyncio
import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from services.agents.capabilities.extractors.placement_structure_financial_extractor import PlacementStructureFinancialExtractor
from services.tools.multipath_vector_search_tool import MultipathVectorSearchTool

async def deep_diagnose_structure_financial():
    """深度诊断配股结构与财务数据字段组"""
    print("🔬 深度诊断配股结构与财务数据字段组失败原因")
    print("=" * 70)
    
    # 初始化
    extractor = PlacementStructureFinancialExtractor()
    multipath_search = MultipathVectorSearchTool()
    
    # 测试股票
    test_stocks = ["02013", "01676"]
    
    for stock_code in test_stocks:
        print(f"\n📊 分析股票 {stock_code}")
        print("-" * 50)
        
        # 1. 检查extractor的基本配置
        print("1️⃣ 检查extractor基本配置")
        print(f"   字段数量: {len(extractor.target_fields)}")
        print(f"   目标字段: {extractor.target_fields[:5]}... (显示前5个)")
        
        # 2. 测试recall_query
        print("\n2️⃣ 测试recall_query关键词")
        recall_query = extractor._load_recall_query()
        print(f"   召回查询: {recall_query[:100]}...")
        
        # 3. 测试向量搜索
        print("\n3️⃣ 测试向量搜索")
        try:
            # 使用extractor的recall_query进行搜索
            search_results = await multipath_search.multipath_search(
                query=recall_query,
                stock_code=stock_code,
                document_types=["公告及通告", "配售", "配股", "供股", "通函", "上市文件", "上市公告", "上市通告", "其他"],
                date_range_months=12,  # 扩大时间范围
                target_results=10,
                enable_rerank=False
            )
            
            if search_results:
                print(f"   ✅ 找到 {len(search_results)} 个结果")
                for i, result in enumerate(search_results[:3], 1):
                    score = getattr(result, 'relevance_score', getattr(result, 'similarity_score', 0))
                    print(f"      {i}. 相关度: {score:.3f}")
                    print(f"         内容: {result.content[:80]}...")
            else:
                print(f"   ❌ 向量搜索无结果 - 这是核心问题！")
                
        except Exception as e:
            print(f"   ❌ 向量搜索异常: {e}")
        
        # 4. 测试具体的关键词
        print("\n4️⃣ 测试具体关键词搜索")
        key_terms = [
            "發行新股份",     # 基于之前成功的搜索
            "根據一般授權",    # 基于文档标题
            "配售股份數",     # 目标字段
            "募資總額",       # 目标字段
            "已發行股本",     # 目标字段
            "配售價格"        # 目标字段
        ]
        
        successful_terms = []
        for term in key_terms:
            try:
                results = await multipath_search.multipath_search(
                    query=term,
                    stock_code=stock_code,
                    document_types=["公告及通告", "配售", "配股", "供股", "通函", "上市文件", "上市公告", "上市通告", "其他"],
                    date_range_months=12,
                    target_results=5,
                    enable_rerank=False
                )
                
                if results:
                    successful_terms.append(term)
                    score = getattr(results[0], 'relevance_score', getattr(results[0], 'similarity_score', 0))
                    print(f"   ✅ '{term}': {len(results)} 结果 (最佳: {score:.3f})")
                else:
                    print(f"   ❌ '{term}': 无结果")
                    
            except Exception as e:
                print(f"   ❌ '{term}': 异常 - {e}")
        
        print(f"\n   📊 成功关键词: {successful_terms}")
        
        # 5. 直接测试extractor
        print("\n5️⃣ 直接测试extractor提取")
        try:
            context = {"stock_code": stock_code}
            result = await extractor.extract(stock_code, context)
            
            if result:
                # result是FieldExtractionResult对象，需要访问其extracted_fields属性
                extracted_fields = getattr(result, 'extracted_fields', result)
                if hasattr(extracted_fields, 'values'):
                    extracted_count = sum(1 for v in extracted_fields.values() if v != "文档未提及")
                    total_count = len(extracted_fields)
                else:
                    extracted_count = 0
                    total_count = 0
                print(f"   📊 提取结果: {extracted_count}/{total_count} 字段")
                
                if extracted_count > 0:
                    print("   ✅ 成功提取的字段:")
                    for field, value in extracted_fields.items():
                        if value != "文档未提及":
                            print(f"      {field}: {value[:50]}...")
                else:
                    print("   ❌ 所有字段都是'文档未提及'")
                    
                    # 分析失败原因
                    print("\n   🔍 失败原因分析:")
                    if not successful_terms:
                        print("      ❌ 向量搜索完全无结果 - 查询策略问题")
                    else:
                        print("      ⚠️ 向量搜索有结果但提取失败 - LLM提取逻辑问题")
                    
            else:
                print(f"   ❌ extractor提取完全失败")
                
        except Exception as e:
            print(f"   ❌ extractor测试异常: {e}")
            import traceback
            traceback.print_exc()
    
    print("\n" + "=" * 70)
    print("🎯 诊断总结")
    print("根据上述测试，判断失败的主要原因：")
    print("1. 如果向量搜索无结果 → 查询策略和关键词问题")
    print("2. 如果向量搜索有结果但提取失败 → LLM提示词或提取逻辑问题")
    print("3. 如果特定关键词有效 → 需要优化recall_query")

if __name__ == "__main__":
    asyncio.run(deep_diagnose_structure_financial())
