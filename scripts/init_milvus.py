"""
初始化Milvus向量数据库集合
"""

import asyncio
import logging
import sys
from pathlib import Path

# 添加项目根目录到Python路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from services.milvus import MilvusCollectionManager

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


async def init_milvus_collections():
    """初始化Milvus集合"""
    
    logger.info("🚀 开始初始化Milvus向量集合...")
    
    try:
        # 创建集合管理器
        with MilvusCollectionManager() as manager:
            
            # 1. 列出现有集合
            initial_collections = manager.list_collections()
            logger.info(f"📋 现有集合数量: {len(initial_collections)}")
            
            # 2. 创建PDF嵌入向量集合
            logger.info("📊 创建PDF嵌入向量集合...")
            if manager.create_pdf_embeddings_collection():
                logger.info("✅ PDF嵌入向量集合创建成功")
            else:
                logger.error("❌ PDF嵌入向量集合创建失败")
                return False
            
            # 3. 创建知识库集合
            logger.info("📚 创建知识库集合...")
            if manager.create_knowledge_base_collections():
                logger.info("✅ 知识库集合创建成功")
            else:
                logger.error("❌ 知识库集合创建失败")
                return False
            
            # 4. 验证集合创建结果
            final_collections = manager.list_collections()
            logger.info(f"📋 最终集合数量: {len(final_collections)}")
            
            # 5. 显示详细信息
            logger.info("📊 集合详细信息:")
            for collection_name in final_collections:
                if collection_name not in initial_collections:
                    info = manager.get_collection_info(collection_name)
                    logger.info(f"  - {collection_name}:")
                    logger.info(f"    描述: {info.get('description', 'N/A')}")
                    logger.info(f"    字段数: {len(info.get('schema', {}).get('fields', []))}")
                    logger.info(f"    索引数: {len(info.get('indexes', []))}")
            
            logger.info("🎉 Milvus向量集合初始化完成!")
            return True
            
    except Exception as e:
        logger.error(f"❌ Milvus集合初始化失败: {e}")
        import traceback
        traceback.print_exc()
        return False


def main():
    """主函数"""
    success = asyncio.run(init_milvus_collections())
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
