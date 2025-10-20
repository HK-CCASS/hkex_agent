#!/usr/bin/env python3
"""
深度诊断向量搜索失败的根本原因
"""

import asyncio
import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from services.storage.clickhouse_pdf_storage import ClickHousePDFStorage
from services.tools.enhanced_vector_search_tool import EnhancedVectorSearchTool

async def deep_vector_search_diagnosis():
    """深度诊断向量搜索失败的根本原因"""
    print("🔬 深度向量搜索诊断")
    print("=" * 70)
    
    # 初始化组件
    storage = ClickHousePDFStorage()
    enhanced_search = EnhancedVectorSearchTool()
    
    test_stocks = ["02013", "01072", "01676"]
    
    # 所有提取器的关键词
    all_keywords = [
        "募資總額",
        "股東名稱", 
        "根據一般授權 配售協議",
        "配售代理 一般授權",
        "所得款項用途 募資用途"
    ]
    
    print("📊 第一步：检查ClickHouse候选文档数量")
    print("-" * 50)
    
    for stock_code in test_stocks:
        try:
            # 检查不同document_types的候选文档数量
            doc_types_combinations = [
                ["公告及通告"],
                ["配售"],
                ["配股"],
                ["公告及通告", "配售", "配股"],
                ["公告及通告", "配售", "配股", "供股", "通函", "上市文件", "上市公告", "上市通告", "其他"]
            ]
            
            print(f"\n🏢 股票 {stock_code}:")
            for doc_types in doc_types_combinations:
                candidates = await storage.get_candidate_documents(
                    stock_code=stock_code,
                    document_types=doc_types
                )
                print(f"   {str(doc_types)[:50]:50s} -> {len(candidates):2d} 候选文档")
                
                if len(candidates) > 0:
                    # 显示前3个文档的基本信息
                    for i, doc in enumerate(candidates[:3]):
                        print(f"      [{i+1}] ID:{doc.get('doc_id', 'N/A')[:8]} Type:{doc.get('document_type', 'N/A')} Date:{doc.get('date', 'N/A')}")
        
        except Exception as e:
            print(f"   ❌ 候选文档查询失败: {e}")
    
    print("\n" + "=" * 70)
    print("📊 第二步：测试向量搜索效果")
    print("-" * 50)
    
    # 使用最宽松的文档类型过滤
    doc_types = ["公告及通告", "配售", "配股", "供股", "通函", "上市文件", "上市公告", "上市通告", "其他"]
    
    for stock_code in test_stocks:
        print(f"\n🏢 股票 {stock_code}:")
        
        for keyword in all_keywords:
            try:
                # 使用最低阈值的向量搜索
                results = await enhanced_search.enhanced_search(
                    query=keyword,
                    stock_code=stock_code,
                    document_types=doc_types,
                    date_range_months=12,
                    top_k=5,
                    quality_filter=False,  # 关闭质量过滤
                    score_threshold=0.01,  # 极低阈值
                    importance_threshold=0.0
                )
                
                if results:
                    avg_score = sum(getattr(r, 'relevance_score', getattr(r, 'similarity_score', 0)) for r in results) / len(results)
                    print(f"   📝 {keyword[:20]:20s} -> {len(results):2d} 结果, 平均分: {avg_score:.3f}")
                    
                    # 显示最高分的结果
                    best_result = max(results, key=lambda x: getattr(x, 'relevance_score', getattr(x, 'similarity_score', 0)))
                    best_score = getattr(best_result, 'relevance_score', getattr(best_result, 'similarity_score', 0))
                    print(f"      最佳匹配: 分数{best_score:.3f}, 内容: {best_result.content[:100]}...")
                else:
                    print(f"   ❌ {keyword[:20]:20s} -> 无结果")
                    
            except Exception as e:
                print(f"   ❌ {keyword[:20]:20s} -> 异常: {e}")
    
    print("\n" + "=" * 70)
    print("📊 第三步：测试更广泛的查询词")
    print("-" * 50)
    
    # 测试更基础的查询词
    basic_keywords = [
        "配售",
        "股份",
        "認購",
        "公司",
        "協議",
        "所得",
        "用途",
        "股東",
        "日期",
        "授權"
    ]
    
    for stock_code in test_stocks:
        print(f"\n🏢 股票 {stock_code} (基础关键词测试):")
        working_keywords = []
        
        for keyword in basic_keywords:
            try:
                results = await enhanced_search.enhanced_search(
                    query=keyword,
                    stock_code=stock_code,
                    document_types=doc_types,
                    date_range_months=12,
                    top_k=3,
                    quality_filter=False,
                    score_threshold=0.01,
                    importance_threshold=0.0
                )
                
                if results:
                    avg_score = sum(getattr(r, 'relevance_score', getattr(r, 'similarity_score', 0)) for r in results) / len(results)
                    working_keywords.append((keyword, len(results), avg_score))
                    print(f"   ✅ {keyword:6s} -> {len(results):2d} 结果, 平均分: {avg_score:.3f}")
                else:
                    print(f"   ❌ {keyword:6s} -> 无结果")
                    
            except Exception as e:
                print(f"   ❌ {keyword:6s} -> 异常: {e}")
        
        # 汇总有效关键词
        if working_keywords:
            working_keywords.sort(key=lambda x: x[2], reverse=True)  # 按平均分排序
            print(f"   🎯 最佳关键词: {working_keywords[0][0]} (平均分: {working_keywords[0][2]:.3f})")
        else:
            print(f"   ⚠️ 该股票无任何有效关键词!")
    
    print("\n" + "=" * 70)
    print("🔧 深度诊断总结与建议")
    print("=" * 70)

if __name__ == "__main__":
    asyncio.run(deep_vector_search_diagnosis())
