#!/usr/bin/env python3
"""
ClickHouse PDF存储器
实现PDF文档元数据和chunks的双表存储机制
"""

import hashlib
import logging
from datetime import datetime
from typing import List, Dict, Any, Optional

from services.document_processor.pdf_parser import DocumentMetadata, DocumentChunk
from services.tools.clickhouse_query_tool import ClickHouseQueryTool

logger = logging.getLogger(__name__)


class ClickHousePDFStorage:
    """ClickHouse PDF双表存储器"""
    
    def __init__(self):
        self.ch_tool = ClickHouseQueryTool()
        logger.info("ClickHouse PDF存储器初始化完成")
    
    async def store_document_metadata(self, metadata: DocumentMetadata) -> bool:
        """存储文档元数据到pdf_documents表"""
        try:
            # 构建插入SQL
            insert_sql = """
            INSERT INTO hkex_analysis.pdf_documents (
                doc_id, file_path, file_name, file_size, file_hash,
                stock_code, company_name, document_type, document_category, 
                document_title, publish_date, page_count, processing_status,
                chunks_count, vectors_count, created_at, updated_at
            ) VALUES (
                %(doc_id)s, %(file_path)s, %(file_name)s, %(file_size)s, %(file_hash)s,
                %(stock_code)s, %(company_name)s, %(document_type)s, %(document_category)s,
                %(document_title)s, %(publish_date)s, %(page_count)s, %(processing_status)s,
                %(chunks_count)s, %(vectors_count)s, %(created_at)s, %(updated_at)s
            )
            """
            
            # 准备数据
            current_time = datetime.now()
            data = {
                'doc_id': metadata.doc_id,
                'file_path': metadata.file_path,
                'file_name': metadata.file_name,
                'file_size': metadata.file_size,
                'file_hash': metadata.file_hash,
                'stock_code': metadata.stock_code,
                'company_name': metadata.company_name,
                'document_type': metadata.document_type,
                'document_category': metadata.document_category,
                'document_title': metadata.document_title,
                'publish_date': metadata.publish_date,
                'page_count': metadata.page_count,
                'processing_status': 'pending',  # 初始状态
                'chunks_count': 0,  # 后续更新
                'vectors_count': 0,  # 后续更新
                'created_at': current_time,
                'updated_at': current_time
            }
            
            # 执行插入
            result = await self.ch_tool.execute_query(insert_sql, data)
            
            if result.success:
                logger.info(f"✅ 文档元数据已存储: {metadata.doc_id}")
                return True
            else:
                logger.error(f"❌ 存储文档元数据失败: {result.error}")
                return False
                
        except Exception as e:
            logger.error(f"❌ 存储文档元数据异常: {e}")
            return False
    
    async def store_document_chunks(self, doc_id: str, chunks: List[DocumentChunk]) -> int:
        """批量存储文档chunks到pdf_chunks表"""
        if not chunks:
            return 0
        
        try:
            # 构建批量插入SQL
            insert_sql = """
            INSERT INTO hkex_analysis.pdf_chunks (
                chunk_id, doc_id, chunk_index, page_number, text, text_length, 
                text_hash, bbox, chunk_type, vector_status, created_at, updated_at
            ) VALUES
            """
            
            # 准备批量数据
            values = []
            params = {}
            current_time = datetime.now()
            
            for i, chunk in enumerate(chunks):
                # 计算文本哈希
                text_hash = hashlib.md5(chunk.text.encode('utf-8')).hexdigest()
                
                # 转换chunk_type为数值
                chunk_type_map = {
                    'paragraph': 1,
                    'table': 2,
                    'title': 3,
                    'list': 4,
                    'other': 5
                }
                chunk_type_value = chunk_type_map.get(chunk.chunk_type, 5)
                
                # 添加值占位符
                param_prefix = f"p{i}_"
                values.append(f"""(
                    %({param_prefix}chunk_id)s, %({param_prefix}doc_id)s, 
                    %({param_prefix}chunk_index)s, %({param_prefix}page_number)s,
                    %({param_prefix}text)s, %({param_prefix}text_length)s,
                    %({param_prefix}text_hash)s, %({param_prefix}bbox)s,
                    %({param_prefix}chunk_type)s, %({param_prefix}vector_status)s,
                    %({param_prefix}created_at)s, %({param_prefix}updated_at)s
                )""")
                
                # 添加参数
                params.update({
                    f'{param_prefix}chunk_id': chunk.chunk_id,
                    f'{param_prefix}doc_id': doc_id,
                    f'{param_prefix}chunk_index': chunk.chunk_index,
                    f'{param_prefix}page_number': chunk.page_number,
                    f'{param_prefix}text': chunk.text[:65000],  # 限制长度
                    f'{param_prefix}text_length': len(chunk.text),
                    f'{param_prefix}text_hash': text_hash,
                    f'{param_prefix}bbox': chunk.bbox,
                    f'{param_prefix}chunk_type': chunk_type_value,
                    f'{param_prefix}vector_status': 1,  # pending
                    f'{param_prefix}created_at': current_time,
                    f'{param_prefix}updated_at': current_time
                })
            
            # 组装完整SQL
            full_sql = insert_sql + ",\n".join(values)
            
            # 执行批量插入
            result = await self.ch_tool.execute_query(full_sql, params)
            
            if result.success:
                logger.info(f"✅ 已存储 {len(chunks)} 个chunks: {doc_id}")
                
                # 更新文档的chunks统计
                await self._update_document_chunks_count(doc_id, len(chunks))
                return len(chunks)
            else:
                logger.error(f"❌ 存储chunks失败: {result.error}")
                return 0
                
        except Exception as e:
            logger.error(f"❌ 存储chunks异常: {e}")
            return 0
    
    async def _update_document_chunks_count(self, doc_id: str, chunks_count: int):
        """更新文档的chunks数量统计"""
        try:
            update_sql = """
            ALTER TABLE hkex_analysis.pdf_documents 
            UPDATE chunks_count = %(chunks_count)s, 
                   processing_status = 'processing',
                   updated_at = %(updated_at)s
            WHERE doc_id = %(doc_id)s
            """
            
            data = {
                'chunks_count': chunks_count,
                'updated_at': datetime.now(),
                'doc_id': doc_id
            }
            
            await self.ch_tool.execute_query(update_sql, data)
            
        except Exception as e:
            logger.error(f"更新chunks统计失败: {e}")
    
    async def get_processed_documents(self, stock_codes: Optional[List[str]] = None) -> set:
        """获取已处理的文档集合"""
        try:
            conditions = []
            params = {}

            if stock_codes:
                placeholders = ', '.join([f"'{code}'" for code in stock_codes])
                conditions.append(f"stock_code IN ({placeholders})")

            conditions.append("processing_status = 'completed'")

            where_clause = " AND ".join(conditions) if conditions else "1=1"

            query_sql = f"""
            SELECT file_path
            FROM hkex_analysis.pdf_documents
            WHERE {where_clause}
            """

            result = await self.ch_tool.execute_query(query_sql, params)

            if result.success and result.data:
                return {row['file_path'] for row in result.data}
            else:
                logger.warning(f"查询已处理文档失败: {result.error}")
                return set()

        except Exception as e:
            logger.error(f"获取已处理文档异常: {e}")
            return set()

    async def get_failed_documents(self, stock_codes: Optional[List[str]] = None) -> List[Dict[str, Any]]:
        """获取处理失败的文档"""
        try:
            conditions = []
            params = {}

            if stock_codes:
                placeholders = ', '.join([f"'{code}'" for code in stock_codes])
                conditions.append(f"stock_code IN ({placeholders})")

            conditions.append("processing_status = 'failed'")

            where_clause = " AND ".join(conditions) if conditions else "1=1"

            query_sql = f"""
            SELECT doc_id, file_path, file_name, stock_code, updated_at
            FROM hkex_analysis.pdf_documents
            WHERE {where_clause}
            ORDER BY updated_at DESC
            """

            result = await self.ch_tool.execute_query(query_sql, params)

            if result.success and result.data:
                return result.data
            else:
                logger.warning(f"查询失败文档失败: {result.error}")
                return []

        except Exception as e:
            logger.error(f"获取失败文档异常: {e}")
            return []

    async def update_vector_status(self, chunk_id: str, vector_id: str, status: str = 'completed'):
        """更新chunk的向量化状态"""
        try:
            # 更新chunk状态 - 使用ClickHouse的ALTER TABLE UPDATE语法
            update_chunk_sql = """
            ALTER TABLE hkex_analysis.pdf_chunks 
            UPDATE vector_status = %(status_value)s,
                   vector_id = %(vector_id)s,
                   updated_at = %(updated_at)s
            WHERE chunk_id = %(chunk_id)s
            """
            
            status_map = {'pending': 1, 'processing': 2, 'completed': 3, 'failed': 4}
            status_value = status_map.get(status, 1)
            
            chunk_data = {
                'status_value': status_value,
                'vector_id': vector_id,
                'updated_at': datetime.now(),
                'chunk_id': chunk_id
            }
            
            result = await self.ch_tool.execute_query(update_chunk_sql, chunk_data)
            
            if result.success and status == 'completed':
                # 获取doc_id并更新文档的向量统计
                doc_id = await self._get_doc_id_by_chunk(chunk_id)
                if doc_id:
                    await self._update_document_vectors_count(doc_id)
            
        except Exception as e:
            logger.error(f"更新向量状态失败: {e}")
    
    async def _get_doc_id_by_chunk(self, chunk_id: str) -> Optional[str]:
        """通过chunk_id获取doc_id"""
        try:
            query_sql = "SELECT doc_id FROM hkex_analysis.pdf_chunks WHERE chunk_id = %(chunk_id)s LIMIT 1"
            result = await self.ch_tool.execute_query(query_sql, {'chunk_id': chunk_id})
            
            if result.success and result.data:
                return result.data[0]['doc_id']
            return None
            
        except Exception as e:
            logger.error(f"查询doc_id失败: {e}")
            return None
    
    async def _update_document_vectors_count(self, doc_id: str):
        """更新文档的向量化统计"""
        try:
            # 计算已完成向量化的chunk数量
            count_sql = """
            SELECT count() as vectors_count 
            FROM hkex_analysis.pdf_chunks 
            WHERE doc_id = %(doc_id)s AND vector_status = 3
            """
            
            count_result = await self.ch_tool.execute_query(count_sql, {'doc_id': doc_id})
            
            if count_result.success and count_result.data:
                vectors_count = int(count_result.data[0]['vectors_count'])
                
                # 获取总chunks数量判断是否完成
                total_sql = """
                SELECT chunks_count 
                FROM hkex_analysis.pdf_documents 
                WHERE doc_id = %(doc_id)s
                """
                
                total_result = await self.ch_tool.execute_query(total_sql, {'doc_id': doc_id})
                
                if total_result.success and total_result.data:
                    total_chunks = int(total_result.data[0]['chunks_count'])
                    status = 'completed' if vectors_count >= total_chunks else 'processing'
                    
                    # 更新文档状态 - 使用ClickHouse的ALTER TABLE UPDATE语法
                    update_sql = """
                    ALTER TABLE hkex_analysis.pdf_documents 
                    UPDATE vectors_count = %(vectors_count)s,
                           processing_status = %(status_value)s,
                           processed_at = %(processed_at)s,
                           updated_at = %(updated_at)s
                    WHERE doc_id = %(doc_id)s
                    """
                    
                    status_map = {'pending': 1, 'processing': 2, 'completed': 3, 'failed': 4}
                    
                    update_data = {
                        'vectors_count': vectors_count,
                        'status_value': status_map.get(status, 2),
                        'processed_at': datetime.now() if status == 'completed' else None,
                        'updated_at': datetime.now(),
                        'doc_id': doc_id
                    }
                    
                    await self.ch_tool.execute_query(update_sql, update_data)
                    
                    if status == 'completed':
                        logger.info(f"✅ 文档处理完成: {doc_id} ({vectors_count}个向量)")
            
        except Exception as e:
            logger.error(f"更新向量统计失败: {e}")
    
    async def get_candidate_documents(self, 
                                   stock_code: str = None,
                                   document_types: List[str] = None,
                                   date_from: datetime = None,
                                   date_to: datetime = None,
                                   limit: int = 20) -> List[Dict[str, Any]]:
        """获取候选文档列表（用于增强检索）"""
        try:
            conditions = ["processing_status IN ('processing', 'completed')"]
            params = {}
            
            # 构建查询条件
            if stock_code:
                conditions.append("stock_code = %(stock_code)s")
                params['stock_code'] = stock_code
            
            if document_types:
                type_conditions = []
                for i, doc_type in enumerate(document_types):
                    param_name = f'doc_type_{i}'
                    type_conditions.append(f"document_type LIKE %({param_name})s OR document_category LIKE %({param_name})s")
                    params[param_name] = f'%{doc_type}%'
                
                if type_conditions:
                    conditions.append(f"({' OR '.join(type_conditions)})")
            
            if date_from:
                conditions.append("publish_date >= %(date_from)s")
                # 确保日期格式为YYYY-MM-DD字符串
                if hasattr(date_from, 'date'):
                    params['date_from'] = date_from.date().strftime('%Y-%m-%d')
                elif hasattr(date_from, 'strftime'):
                    params['date_from'] = date_from.strftime('%Y-%m-%d')
                else:
                    params['date_from'] = str(date_from)
            
            if date_to:
                conditions.append("publish_date <= %(date_to)s")
                # 确保日期格式为YYYY-MM-DD字符串
                if hasattr(date_to, 'date'):
                    params['date_to'] = date_to.date().strftime('%Y-%m-%d')
                elif hasattr(date_to, 'strftime'):
                    params['date_to'] = date_to.strftime('%Y-%m-%d')
                else:
                    params['date_to'] = str(date_to)
            
            # 构建查询SQL
            query_sql = f"""
            SELECT 
                doc_id, stock_code, company_name, document_type, 
                document_category, document_title, publish_date,
                chunks_count, vectors_count, processed_at
            FROM hkex_analysis.pdf_documents 
            WHERE {' AND '.join(conditions)}
            ORDER BY publish_date DESC, processed_at DESC
            LIMIT %(limit)s
            """
            
            params['limit'] = limit
            
            result = await self.ch_tool.execute_query(query_sql, params)
            
            if result.success:
                logger.debug(f"找到 {len(result.data)} 个候选文档")
                return result.data
            else:
                logger.error(f"查询候选文档失败: {result.error}")
                return []
                
        except Exception as e:
            logger.error(f"获取候选文档异常: {e}")
            return []
    
    async def get_document_chunks(self, doc_ids: List[str], 
                                chunk_types: List[str] = None,
                                min_length: int = 50) -> List[Dict[str, Any]]:
        """获取指定文档的高质量chunks"""
        if not doc_ids:
            return []
        
        try:
            conditions = ["vector_status = 'completed'"]
            params = {}
            
            # 文档ID条件
            doc_id_conditions = []
            for i, doc_id in enumerate(doc_ids):
                param_name = f'doc_id_{i}'
                doc_id_conditions.append(f"doc_id = %({param_name})s")
                params[param_name] = doc_id
            
            conditions.append(f"({' OR '.join(doc_id_conditions)})")
            
            # chunk类型过滤
            if chunk_types:
                type_values = []
                chunk_type_map = {'paragraph': 1, 'table': 2, 'title': 3, 'list': 4, 'other': 5}
                for chunk_type in chunk_types:
                    if chunk_type in chunk_type_map:
                        type_values.append(str(chunk_type_map[chunk_type]))
                
                if type_values:
                    conditions.append(f"chunk_type IN ({','.join(type_values)})")
            
            # 长度过滤
            if min_length > 0:
                conditions.append("text_length >= %(min_length)s")
                params['min_length'] = min_length
            
            query_sql = f"""
            SELECT 
                chunk_id, doc_id, chunk_index, text, chunk_type, 
                vector_id, text_length, page_number
            FROM hkex_analysis.pdf_chunks 
            WHERE {' AND '.join(conditions)}
            ORDER BY doc_id, chunk_index
            """
            
            result = await self.ch_tool.execute_query(query_sql, params)
            
            if result.success:
                logger.debug(f"获取到 {len(result.data)} 个高质量chunks")
                return result.data
            else:
                logger.error(f"查询chunks失败: {result.error}")
                return []
                
        except Exception as e:
            logger.error(f"获取chunks异常: {e}")
            return []
    
    async def get_storage_stats(self) -> Dict[str, Any]:
        """获取存储统计信息"""
        try:
            stats = {}
            
            # 文档统计
            doc_stats_sql = """
            SELECT 
                count() as total_documents,
                countIf(processing_status = 'completed') as completed_documents,
                countIf(processing_status = 'processing') as processing_documents,
                countIf(processing_status = 'failed') as failed_documents,
                sum(chunks_count) as total_chunks,
                sum(vectors_count) as total_vectors
            FROM hkex_analysis.pdf_documents
            """
            
            doc_result = await self.ch_tool.execute_query(doc_stats_sql)
            if doc_result.success and doc_result.data:
                stats['documents'] = doc_result.data[0]
            
            # 按股票代码统计
            stock_stats_sql = """
            SELECT 
                stock_code, 
                count() as document_count,
                sum(chunks_count) as chunk_count
            FROM hkex_analysis.pdf_documents 
            WHERE processing_status = 'completed'
            GROUP BY stock_code 
            ORDER BY document_count DESC
            LIMIT 10
            """
            
            stock_result = await self.ch_tool.execute_query(stock_stats_sql)
            if stock_result.success:
                stats['by_stock'] = stock_result.data
            
            # 按文档类型统计
            type_stats_sql = """
            SELECT 
                document_type, 
                count() as document_count
            FROM hkex_analysis.pdf_documents 
            WHERE processing_status = 'completed'
            GROUP BY document_type 
            ORDER BY document_count DESC
            """
            
            type_result = await self.ch_tool.execute_query(type_stats_sql)
            if type_result.success:
                stats['by_type'] = type_result.data
            
            return stats
            
        except Exception as e:
            logger.error(f"获取统计信息异常: {e}")
            return {}
