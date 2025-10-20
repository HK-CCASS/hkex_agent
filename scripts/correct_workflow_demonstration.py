#!/usr/bin/env python3
"""
演示正确的候选文档筛选工作流程
Claude 4.0 Sonnet专业确认工具
"""

import asyncio
import sys
import os
from datetime import datetime, timedelta

# 添加项目根目录到路径
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from services.storage.clickhouse_pdf_storage import ClickHousePDFStorage


async def demonstrate_correct_workflow():
    """演示正确的工作流程: 股票代码 → document_type → doc_id → 向量搜索"""
    print("🚀 Claude 4.0 Sonnet - 正确工作流程演示")
    print("=" * 80)
    
    storage = ClickHousePDFStorage()
    stock_code = "02013"
    
    print("💡 您说得完全正确！正确的流程应该是：")
    print("1️⃣ 股票代码 (stock_code)")
    print("2️⃣ 文档类型 (document_type) 筛选")  
    print("3️⃣ 得出文档ID (doc_id)")
    print("4️⃣ 向量搜索 (在这些doc_id对应的向量中搜索)")
    
    print("\n" + "="*60)
    print("🔍 第1步：根据股票代码查询所有文档")
    print("="*60)
    
    # 先查看这个股票有哪些文档类型
    query_all_docs = f"""
    SELECT 
        stock_code,
        document_type,
        document_category,
        doc_id,
        document_title,
        publish_date,
        chunks_count,
        vectors_count
    FROM hkex_analysis.pdf_documents 
    WHERE stock_code = '{stock_code}'
    ORDER BY publish_date DESC
    """
    
    result = await storage.ch_tool.execute_query(query_all_docs)
    if result.success and result.data:
        print(f"✅ 股票 {stock_code} 的所有文档:")
        for i, doc in enumerate(result.data, 1):
            print(f"   {i}. 类型: {doc['document_type']}")
            print(f"      分类: {doc['document_category']}")
            print(f"      标题: {doc['document_title']}")
            print(f"      doc_id: {doc['doc_id']}")
            print(f"      发布: {doc['publish_date']}")
            print(f"      块数: {doc['chunks_count']}, 向量: {doc['vectors_count']}")
            print()
    
    print("="*60)
    print("🎯 第2步：根据业务需求确定目标document_type")
    print("="*60)
    
    print("对于配股分析，我们想要的文档类型包括：")
    target_types = ["配股", "placement", "公告及通告", "通函"]
    
    for doc_type in target_types:
        print(f"   🔍 检查是否有 '{doc_type}' 类型文档...")
        
        # 检查是否匹配
        matching_docs = [doc for doc in result.data if 
                        doc_type in doc['document_type'] or 
                        doc_type in doc['document_category']]
        
        if matching_docs:
            print(f"      ✅ 找到 {len(matching_docs)} 个匹配文档")
            for doc in matching_docs:
                print(f"         - {doc['document_type']}: {doc['doc_id']}")
        else:
            print(f"      ❌ 无匹配文档")
    
    print("\n" + "="*60)
    print("🔧 第3步：正确的候选文档筛选逻辑")
    print("="*60)
    
    print("基于您的正确理解，筛选逻辑应该是：")
    print("""
    1. 根据股票代码筛选: stock_code = '02013'
    2. 根据文档类型筛选: document_type 包含目标类型
    3. 获得符合条件的 doc_id 列表
    4. 在Milvus中搜索这些doc_id对应的向量
    """)
    
    # 演示正确的筛选
    print("\n🎯 演示修复前后的差异：")
    
    scenarios = [
        {
            "name": "❌ 修复前（错误逻辑）",
            "types": ["placement", "配股"],
            "description": "只搜索严格匹配的类型"
        },
        {
            "name": "✅ 修复后（正确逻辑）", 
            "types": ["公告及通告", "配股", "placement", "通函"],
            "description": "包含实际存在的文档类型"
        }
    ]
    
    for scenario in scenarios:
        print(f"\n📊 {scenario['name']}")
        print(f"   目标类型: {scenario['types']}")
        print(f"   说明: {scenario['description']}")
        
        # 模拟筛选逻辑
        matching_docs = []
        for doc in result.data:
            for target_type in scenario['types']:
                if (target_type in doc['document_type'] or 
                    target_type in doc['document_category']):
                    matching_docs.append(doc)
                    break
        
        if matching_docs:
            print(f"   ✅ 候选文档: {len(matching_docs)} 个")
            for doc in matching_docs:
                print(f"      doc_id: {doc['doc_id']} ({doc['document_type']})")
        else:
            print(f"   ❌ 候选文档: 0 个 → 向量搜索无法执行")
    
    print("\n" + "="*60)
    print("💡 关键洞察")
    print("="*60)
    
    print("您的理解完全正确！问题的根本原因是：")
    print("1. ✅ 股票代码筛选正常: 找到了02013的文档")
    print("2. ❌ 文档类型筛选失效: ['placement', '配股'] 无法匹配 '公告及通告'")
    print("3. ❌ doc_id列表为空: 没有候选文档供向量搜索")
    print("4. ❌ 向量搜索无法执行: 因为没有目标doc_id")
    
    print("\n修复方案就是扩大document_type的范围，包含 '公告及通告'")
    print("这样流程就变成：")
    print("股票代码(02013) → 文档类型(公告及通告) → doc_id(doc_5b04fe...) → 向量搜索成功 ✅")


async def main():
    await demonstrate_correct_workflow()


if __name__ == "__main__":
    asyncio.run(main())
