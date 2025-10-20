#!/usr/bin/env python3
"""
简化向量搜索诊断
检查关键组件状态
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from services.milvus.collection_manager import MilvusCollectionManager
from services.storage.clickhouse_pdf_storage import ClickHousePDFStorage
import asyncio


def test_milvus_connection():
    """测试Milvus连接"""
    print("🔗 测试Milvus连接...")
    try:
        manager = MilvusCollectionManager()
        connected = manager.connect()
        if connected:
            print("✅ Milvus连接成功")
            collections = manager.list_collections()
            print(f"📁 发现集合: {collections}")
            
            # 检查默认集合
            if "pdf_embeddings_v3" in collections:
                info = manager.get_collection_info("pdf_embeddings_v3")
                print(f"📊 pdf_embeddings_v3集合信息: {info}")
            else:
                print("⚠️  pdf_embeddings_v3集合不存在")
        else:
            print("❌ Milvus连接失败")
        manager.disconnect()
        return connected
    except Exception as e:
        print(f"❌ Milvus测试异常: {e}")
        return False


async def test_clickhouse_documents():
    """测试ClickHouse文档状态"""
    print("\n📄 测试ClickHouse文档...")
    try:
        storage = ClickHousePDFStorage()
        
        # 检查02013文档
        docs = await storage.get_processed_documents(["02013"])
        print(f"✅ 股票02013处理完成的文档: {len(docs)}")
        
        # 获取统计信息
        stats = await storage.get_storage_stats()
        print(f"📊 存储统计: {stats}")
        
        return len(docs) > 0
    except Exception as e:
        print(f"❌ ClickHouse测试异常: {e}")
        return False


async def main():
    print("🚀 Claude 4.0 Sonnet - 简化向量搜索诊断")
    print("=" * 50)
    
    milvus_ok = test_milvus_connection()
    clickhouse_ok = await test_clickhouse_documents()
    
    print("\n" + "=" * 50)
    print("诊断结果:")
    print(f"{'✅' if milvus_ok else '❌'} Milvus: {'正常' if milvus_ok else '异常'}")
    print(f"{'✅' if clickhouse_ok else '❌'} ClickHouse: {'正常' if clickhouse_ok else '异常'}")
    
    if not milvus_ok:
        print("\n🔧 Milvus问题修复建议:")
        print("1. 检查docker-compose服务状态")
        print("2. 确认Milvus端口19531可访问")
        
    if not clickhouse_ok:
        print("\n🔧 ClickHouse问题修复建议:")
        print("1. 检查02013股票文档是否已上传")
        print("2. 运行upload_pdfs.py重新上传文档")


if __name__ == "__main__":
    asyncio.run(main())
