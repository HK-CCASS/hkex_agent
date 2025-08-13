"""
文档向量化处理器
负责将PDF文档块转换为向量并存储到Milvus
"""

import asyncio
import logging
from typing import List, Dict, Any, Optional
from datetime import datetime
import time
import uuid

from services.embeddings import get_embedding_client
from services.milvus import get_collection_manager
from .pdf_parser import DocumentChunk, DocumentMetadata

logger = logging.getLogger(__name__)


class DocumentVectorizer:
    """文档向量化处理器"""
    
    def __init__(self, 
                 collection_name: str = None,
                 batch_size: int = 10,
                 max_retries: int = 3):
        """
        初始化向量化处理器
        
        Args:
            collection_name: Milvus集合名称
            batch_size: 批处理大小
            max_retries: 最大重试次数
        """
        self.collection_name = collection_name or "pdf_embeddings_v2"
        self.batch_size = batch_size
        self.max_retries = max_retries
        
        logger.info(f"初始化文档向量化处理器 - 集合: {self.collection_name}, 批大小: {batch_size}")
    
    async def vectorize_document(self, 
                               doc_metadata: DocumentMetadata,
                               chunks: List[DocumentChunk]) -> Dict[str, Any]:
        """
        向量化整个文档
        
        Args:
            doc_metadata: 文档元数据
            chunks: 文档块列表
            
        Returns:
            处理结果统计
        """
        start_time = time.time()
        
        try:
            logger.info(f"开始向量化文档: {doc_metadata.file_name}")
            
            # 1. 过滤掉开头语chunks（不进行向量化）
            content_chunks = [chunk for chunk in chunks if not chunk.is_header]
            header_chunks = [chunk for chunk in chunks if chunk.is_header]
            
            logger.info(f"文档分块统计: 总计{len(chunks)}, 内容块{len(content_chunks)}, 开头语{len(header_chunks)}")
            
            if not content_chunks:
                logger.warning(f"文档无内容块可向量化: {doc_metadata.file_name}")
                return {
                    "success": True,
                    "total_chunks": len(chunks),
                    "vectorized_chunks": 0,
                    "skipped_chunks": len(header_chunks),
                    "processing_time": time.time() - start_time
                }
            
            # 2. 批量向量化内容块
            vectorized_count = 0
            
            for i in range(0, len(content_chunks), self.batch_size):
                batch_chunks = content_chunks[i:i + self.batch_size]
                
                try:
                    batch_result = await self._vectorize_chunk_batch(
                        doc_metadata, batch_chunks, i // self.batch_size + 1
                    )
                    vectorized_count += batch_result
                    
                except Exception as e:
                    logger.error(f"批次向量化失败: {e}")
                    # 继续处理下一批次
                    continue
            
            processing_time = time.time() - start_time
            
            result = {
                "success": True,
                "total_chunks": len(chunks),
                "vectorized_chunks": vectorized_count,
                "skipped_chunks": len(header_chunks),
                "processing_time": processing_time
            }
            
            logger.info(f"文档向量化完成: {doc_metadata.file_name}")
            logger.info(f"  向量化: {vectorized_count}/{len(content_chunks)} 内容块")
            logger.info(f"  跳过: {len(header_chunks)} 开头语块")
            logger.info(f"  耗时: {processing_time:.2f}秒")
            
            return result
            
        except Exception as e:
            logger.error(f"文档向量化失败 {doc_metadata.file_name}: {e}")
            return {
                "success": False,
                "error": str(e),
                "total_chunks": len(chunks),
                "vectorized_chunks": 0,
                "skipped_chunks": 0,
                "processing_time": time.time() - start_time
            }
    
    async def _vectorize_chunk_batch(self, 
                                   doc_metadata: DocumentMetadata,
                                   chunks: List[DocumentChunk],
                                   batch_num: int) -> int:
        """
        向量化文档块批次
        
        Returns:
            成功向量化的数量
        """
        try:
            logger.debug(f"处理批次 {batch_num}: {len(chunks)} 个chunks")
            
            # 1. 提取文本用于嵌入
            texts = [chunk.text for chunk in chunks]
            
            # 2. 生成向量
            embedding_client = await get_embedding_client()
            embeddings_response = await embedding_client.embed_texts(texts)
            
            if not embeddings_response.embeddings:
                logger.error("向量生成失败")
                return 0
            
            # 3. 准备Milvus插入数据
            insert_data = []
            current_time = int(time.time() * 1000)  # 毫秒时间戳
            
            for chunk, embedding in zip(chunks, embeddings_response.embeddings):
                
                # 生成唯一的向量ID
                vector_id = str(uuid.uuid4())
                
                # 准备元数据
                metadata = {
                    "file_path": doc_metadata.file_path,
                    "file_name": doc_metadata.file_name,
                    "publish_date": doc_metadata.publish_date.isoformat() if doc_metadata.publish_date else None,
                    "page_count": doc_metadata.page_count,
                    "chunk_index": chunk.chunk_index,
                    "chunk_type": chunk.chunk_type,
                    "token_count": len(chunk.text.split()),  # 简单token计算
                    "bbox": chunk.bbox
                }
                
                record = {
                    "id": vector_id,
                    "embedding": embedding,
                    "doc_id": doc_metadata.doc_id,
                    "chunk_id": chunk.chunk_id,
                    "stock_code": doc_metadata.stock_code,
                    "company_name": doc_metadata.company_name,
                    "document_type": doc_metadata.document_type,
                    "chunk_type": chunk.chunk_type,
                    "text_content": chunk.text[:10000],  # 限制长度以符合varchar限制
                    "metadata": metadata,
                    "created_at": current_time
                }
                
                insert_data.append(record)
            
            # 4. 插入到Milvus
            collection_manager = get_collection_manager()
            
            if not collection_manager.connect():
                logger.error("Milvus连接失败")
                return 0
            
            try:
                success = collection_manager.insert_vectors(self.collection_name, insert_data)
                
                if success:
                    logger.debug(f"批次 {batch_num} 向量插入成功: {len(insert_data)} 条记录")
                    return len(insert_data)
                else:
                    logger.error(f"批次 {batch_num} 向量插入失败")
                    return 0
                    
            finally:
                collection_manager.disconnect()
            
        except Exception as e:
            logger.error(f"批次 {batch_num} 向量化失败: {e}")
            return 0
    
    async def vectorize_documents_batch(self, 
                                      documents: List[tuple]) -> Dict[str, Any]:
        """
        批量向量化多个文档
        
        Args:
            documents: [(doc_metadata, chunks), ...] 列表
            
        Returns:
            整体处理结果
        """
        start_time = time.time()
        
        results = {
            "total_documents": len(documents),
            "successful_documents": 0,
            "failed_documents": 0,
            "total_chunks_processed": 0,
            "total_chunks_vectorized": 0,
            "total_chunks_skipped": 0,
            "processing_time": 0,
            "document_results": []
        }
        
        logger.info(f"开始批量向量化 {len(documents)} 个文档")
        
        for i, (doc_metadata, chunks) in enumerate(documents):
            try:
                logger.info(f"处理文档 {i+1}/{len(documents)}: {doc_metadata.file_name}")
                
                doc_result = await self.vectorize_document(doc_metadata, chunks)
                
                results["document_results"].append({
                    "file_name": doc_metadata.file_name,
                    "result": doc_result
                })
                
                if doc_result["success"]:
                    results["successful_documents"] += 1
                else:
                    results["failed_documents"] += 1
                
                results["total_chunks_processed"] += doc_result["total_chunks"]
                results["total_chunks_vectorized"] += doc_result["vectorized_chunks"]
                results["total_chunks_skipped"] += doc_result["skipped_chunks"]
                
                # 添加延迟以避免API限流
                if i < len(documents) - 1:  # 最后一个文档不需要延迟
                    await asyncio.sleep(1)
                
            except Exception as e:
                logger.error(f"处理文档失败 {doc_metadata.file_name}: {e}")
                results["failed_documents"] += 1
                results["document_results"].append({
                    "file_name": doc_metadata.file_name,
                    "result": {"success": False, "error": str(e)}
                })
        
        results["processing_time"] = time.time() - start_time
        
        logger.info(f"批量向量化完成:")
        logger.info(f"  成功: {results['successful_documents']}/{results['total_documents']} 文档")
        logger.info(f"  向量化: {results['total_chunks_vectorized']} chunks")
        logger.info(f"  跳过: {results['total_chunks_skipped']} chunks")
        logger.info(f"  总耗时: {results['processing_time']:.2f}秒")
        
        return results
    
    async def test_vectorization(self, sample_text: str) -> bool:
        """测试向量化功能"""
        try:
            logger.info("测试向量化功能...")
            
            # 生成测试向量
            embedding_client = await get_embedding_client()
            result = await embedding_client.embed_text(sample_text)
            
            if result and len(result) == 4096:
                logger.info("✅ 向量化测试成功")
                return True
            else:
                logger.error("❌ 向量化测试失败：向量维度不正确")
                return False
                
        except Exception as e:
            logger.error(f"❌ 向量化测试失败: {e}")
            return False
