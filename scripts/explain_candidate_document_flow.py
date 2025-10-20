#!/usr/bin/env python3
"""
详细展示候选文档筛选流程
Claude 4.0 Sonnet专业解释工具
"""

import asyncio
import sys
import os
from datetime import datetime, timedelta

# 添加项目根目录到路径
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from services.storage.clickhouse_pdf_storage import ClickHousePDFStorage
from services.tools.enhanced_vector_search_tool import EnhancedVectorSearchTool


async def explain_candidate_document_flow():
    """详细解释候选文档筛选流程"""
    print("🚀 Claude 4.0 Sonnet - 候选文档筛选流程详解")
    print("=" * 80)
    
    stock_code = "02013"
    storage = ClickHousePDFStorage()
    search_tool = EnhancedVectorSearchTool()
    
    print("📋 向量搜索的完整流程包含以下步骤：")
    print("1️⃣ ClickHouse候选文档预筛选")
    print("2️⃣ Milvus向量搜索")
    print("3️⃣ 结果增强与重排")
    print("4️⃣ 最终结果返回")
    
    print("\n" + "="*60)
    print("🔍 第1步：ClickHouse候选文档预筛选")
    print("="*60)
    
    # 演示不同筛选条件的效果
    scenarios = [
        {
            "name": "❌ 错误的筛选条件（旧版本）",
            "document_types": ["placement", "配股"],
            "description": "这是导致问题的根本原因"
        },
        {
            "name": "✅ 正确的筛选条件（修复后）", 
            "document_types": ["公告及通告", "配售", "配股", "供股", "通函", "上市文件", "其他"],
            "description": "包含了02013实际的文档类型"
        },
        {
            "name": "🌐 无限制筛选",
            "document_types": None,
            "description": "不限制文档类型"
        }
    ]
    
    for scenario in scenarios:
        print(f"\n📊 {scenario['name']}")
        print(f"   说明: {scenario['description']}")
        print(f"   document_types: {scenario['document_types']}")
        
        # 计算时间范围（12个月前）
        date_from = datetime.now() - timedelta(days=12*30)
        
        # 调用候选文档筛选
        candidates = await storage.get_candidate_documents(
            stock_code=stock_code,
            document_types=scenario['document_types'],
            date_from=date_from,
            limit=10
        )
        
        print(f"   📄 候选文档数量: {len(candidates)}")
        
        if candidates:
            for i, doc in enumerate(candidates, 1):
                print(f"      {i}. 文档ID: {doc['doc_id']}")
                print(f"         类型: {doc['document_type']}")
                print(f"         标题: {doc['document_title']}")
                print(f"         状态: {doc.get('processing_status', 'unknown')}")
                print(f"         块数: {doc.get('chunks_count', 0)}")
                print(f"         向量数: {doc.get('vectors_count', 0)}")
        else:
            print("      📭 无候选文档")
        
        print()
    
    print("="*60)
    print("🧠 第2步：Milvus向量搜索")
    print("="*60)
    print("""
    流程说明：
    1. 将查询文本转换为4096维向量
    2. 在候选文档对应的向量中执行相似度搜索
    3. 应用score_threshold进行初步过滤
    4. 返回top_k个最相似的文档块
    
    ⚠️  关键点：如果第1步候选文档为空，这一步就无法执行！
    """)
    
    print("="*60)
    print("🔧 实际筛选SQL解析")
    print("="*60)
    
    # 展示实际的SQL查询逻辑
    print("ClickHouse候选文档筛选使用的SQL逻辑：")
    print("""
    SELECT doc_id, stock_code, document_type, document_title, ... 
    FROM hkex_analysis.pdf_documents 
    WHERE 
        processing_status IN ('processing', 'completed')  -- 只要已处理的文档
        AND stock_code = '02013'                         -- 指定股票
        AND (                                            -- 文档类型匹配
            document_type LIKE '%placement%' OR document_category LIKE '%placement%'
            OR document_type LIKE '%配股%' OR document_category LIKE '%配股%'
        )
        AND publish_date >= '2024-09-19'                -- 时间范围限制
    ORDER BY publish_date DESC
    LIMIT 500
    """)
    
    print("\n💡 问题分析：")
    print("• 02013的实际document_type是'公告及通告'")
    print("• 旧的筛选条件['placement', '配股']无法匹配'公告及通告'")
    print("• 所以candidates返回空数组，向量搜索无从进行")
    print("• 修复后包含'公告及通告'，筛选成功，向量搜索正常工作")
    
    print("\n" + "="*60)
    print("🎯 修复效果验证")
    print("="*60)
    
    # 演示修复后的实际搜索效果
    print("使用正确的document_types进行向量搜索：")
    
    try:
        results = await search_tool.enhanced_search_with_rerank(
            query="配股结构财务数据",
            stock_code=stock_code,
            document_types=["公告及通告", "配售", "配股", "供股", "通函", "上市文件", "其他"],
            top_k=3,
            score_threshold=0.1,
            enable_rerank=False
        )
        
        if results:
            print(f"✅ 成功找到 {len(results)} 个结果!")
            for i, result in enumerate(results, 1):
                score = getattr(result, 'similarity_score', getattr(result, 'relevance_score', 'unknown'))
                content = getattr(result, 'content', str(result))
                print(f"   {i}. 相似度: {score}")
                print(f"      内容: {content[:100]}...")
        else:
            print("❌ 仍无结果")
            
    except Exception as e:
        print(f"❌ 搜索失败: {e}")


async def main():
    await explain_candidate_document_flow()


if __name__ == "__main__":
    asyncio.run(main())
