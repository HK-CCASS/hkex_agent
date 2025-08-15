#!/usr/bin/env python3
"""
增强版向量检索工具
结合ClickHouse双表存储和Milvus向量搜索的混合检索引擎
"""

import asyncio
import logging
from typing import List, Dict, Any, Optional
from dataclasses import dataclass
from datetime import datetime, timedelta

from .vector_search_tool import VectorSearchTool, SearchResult
from services.storage.clickhouse_pdf_storage import ClickHousePDFStorage

logger = logging.getLogger(__name__)


@dataclass
class EnhancedSearchResult:
    """增强检索结果"""
    id: str
    score: float
    content: str
    metadata: Dict[str, Any]
    enhanced_metadata: Dict[str, Any]  # 来自ClickHouse的增强元数据
    distance: float
    relevance_score: float  # 综合相关性分数


class EnhancedVectorSearchTool:
    """
    增强版向量检索工具
    
    结合ClickHouse文档元数据过滤和Milvus向量相似度搜索，
    实现高精度、高召回率的混合检索能力。
    
    核心特性：
    1. 智能文档预过滤：基于业务逻辑筛选候选文档
    2. 时间维度控制：优先检索最新相关文档
    3. 质量控制：过滤低质量和不完整文档
    4. 多维度排序：综合相似度和业务相关性评分
    """
    
    def __init__(self):
        # 强制使用v3集合，确保配置正确
        self.vector_tool = VectorSearchTool(collection_name='pdf_embeddings_v3')
        self.ch_storage = ClickHousePDFStorage()
        logger.info("增强版向量检索工具初始化完成")
    
    async def enhanced_search(self,
                            query: str,
                            stock_code: str = None,
                            document_types: List[str] = None,
                            date_range_months: int = 6,
                            top_k: int = 10,
                            quality_filter: bool = True,
                            score_threshold: float = 0.3,
                            importance_threshold: float = 0.0) -> List[EnhancedSearchResult]:
        """
        增强版检索v3：ClickHouse预过滤 + Milvus智能搜索
        
        v3增强功能：
        - 时间感知：publish_date精确时间过滤
        - 质量优先：importance_score智能排序
        - 多维度过滤：结合ClickHouse元数据和Milvus向量相似度
        
        Args:
            query: 查询文本
            stock_code: 股票代码过滤
            document_types: 文档类型过滤（如：['供股', '配股']）
            date_range_months: 时间范围（月数，0表示不限制）
            top_k: 返回结果数量
            quality_filter: 是否启用质量过滤
            score_threshold: 向量相似度阈值
            importance_threshold: 重要性评分阈值（0-1）
            
        Returns:
            增强检索结果列表，按综合评分排序
        """
        try:
            logger.info(f"开始增强检索: '{query}' (股票={stock_code}, 类型={document_types})")
            
            # 1. ClickHouse预过滤获取候选文档
            candidate_docs = await self._get_candidate_documents(
                stock_code=stock_code,
                document_types=document_types,
                date_range_months=date_range_months,
                quality_filter=quality_filter
            )
            
            if not candidate_docs:
                logger.warning("未找到符合条件的候选文档")
                return []
            
            doc_ids = [doc['doc_id'] for doc in candidate_docs]
            logger.info(f"候选文档: {len(doc_ids)}个")
            
            # 2. 在候选文档中进行v3智能向量搜索
            milvus_filters = {"doc_id": doc_ids}
            
            # v3新增：重要性评分过滤
            if importance_threshold > 0:
                milvus_filters["importance_score"] = importance_threshold
            
            vector_results = await self.vector_tool.semantic_search(
                query=query,
                top_k=min(top_k * 3, 200),  # 大幅增加结果数量，最多200个
                score_threshold=score_threshold,
                filters=milvus_filters
            )
            
            if not vector_results:
                logger.warning("向量搜索无结果")
                return []
            
            # 3. 结合ClickHouse元数据进行增强
            enhanced_results = await self._enhance_search_results(
                vector_results, candidate_docs, query
            )
            
            # 4. v3综合评分排序并返回top_k结果
            for result in enhanced_results:
                result.relevance_score = self._calculate_v3_comprehensive_score(result)
            
            enhanced_results.sort(key=lambda x: x.relevance_score, reverse=True)
            final_results = enhanced_results[:top_k]
            
            logger.info(f"增强检索完成: {len(final_results)}个结果")
            return final_results
            
        except Exception as e:
            logger.error(f"增强检索失败: {e}")
            return []
    
    async def _get_candidate_documents(self,
                                     stock_code: str = None,
                                     document_types: List[str] = None,
                                     date_range_months: int = 6,
                                     quality_filter: bool = True) -> List[Dict[str, Any]]:
        """获取候选文档"""
        try:
            # 计算时间范围
            date_from = None
            if date_range_months > 0:
                date_from = datetime.now() - timedelta(days=date_range_months * 30)
            
            # 获取候选文档 - 大幅扩大候选范围
            candidates = await self.ch_storage.get_candidate_documents(
                stock_code=stock_code,
                document_types=document_types,
                date_from=date_from,
                limit=200  # 大幅增加候选文档数量到200
            )
            
            if quality_filter:
                # 放宽质量过滤：允许更多文档参与搜索
                candidates = [
                    doc for doc in candidates 
                    if doc.get('chunks_count', 0) >= 1 and doc.get('vectors_count', 0) >= 1  # 降低最低门槛
                ]
            
            return candidates
            
        except Exception as e:
            logger.error(f"获取候选文档失败: {e}")
            return []
    
    async def _enhance_search_results(self,
                                    vector_results: List[SearchResult],
                                    candidate_docs: List[Dict[str, Any]],
                                    query: str) -> List[EnhancedSearchResult]:
        """增强搜索结果"""
        enhanced_results = []
        
        # 创建文档元数据查找表
        doc_metadata_map = {doc['doc_id']: doc for doc in candidate_docs}
        
        for result in vector_results:
            doc_id = result.metadata.get('doc_id', '')
            enhanced_metadata = doc_metadata_map.get(doc_id, {})
            
            # 计算综合相关性分数
            relevance_score = self._calculate_relevance_score(
                result, enhanced_metadata, query
            )
            
            enhanced_result = EnhancedSearchResult(
                id=result.id,
                score=result.score,
                content=result.content,
                metadata=result.metadata,
                enhanced_metadata=enhanced_metadata,
                distance=result.distance,
                relevance_score=relevance_score
            )
            
            enhanced_results.append(enhanced_result)
        
        return enhanced_results
    
    def _calculate_relevance_score(self,
                                 vector_result: SearchResult,
                                 doc_metadata: Dict[str, Any],
                                 query: str) -> float:
        """计算综合相关性分数"""
        try:
            # 基础向量相似度分数 (0.6权重)
            base_score = vector_result.score * 0.6
            
            # 时间新鲜度分数 (0.2权重)
            time_score = self._calculate_time_score(doc_metadata.get('publish_date'))
            
            # 文档质量分数 (0.1权重)
            quality_score = self._calculate_quality_score(doc_metadata)
            
            # 查询匹配度分数 (0.1权重)
            match_score = self._calculate_match_score(doc_metadata, query)
            
            # 综合分数
            relevance_score = (base_score + 
                             time_score * 0.2 + 
                             quality_score * 0.1 + 
                             match_score * 0.1)
            
            return min(1.0, relevance_score)
            
        except Exception as e:
            logger.error(f"计算相关性分数失败: {e}")
            return vector_result.score
    
    def _calculate_time_score(self, publish_date) -> float:
        """计算时间新鲜度分数"""
        if not publish_date:
            return 0.5
        
        try:
            if isinstance(publish_date, str):
                pub_date = datetime.fromisoformat(publish_date).date()
            else:
                pub_date = publish_date
            
            # 计算距今天数
            days_ago = (datetime.now().date() - pub_date).days
            
            # 新鲜度评分：越新分数越高
            if days_ago <= 30:
                return 1.0
            elif days_ago <= 90:
                return 0.8
            elif days_ago <= 180:
                return 0.6
            elif days_ago <= 365:
                return 0.4
            else:
                return 0.2
                
        except Exception:
            return 0.5
    
    def _calculate_quality_score(self, doc_metadata: Dict[str, Any]) -> float:
        """计算文档质量分数"""
        try:
            chunks_count = doc_metadata.get('chunks_count', 0)
            vectors_count = doc_metadata.get('vectors_count', 0)
            
            # 文档完整性
            completeness = min(1.0, vectors_count / max(1, chunks_count))
            
            # 内容丰富度
            richness = min(1.0, chunks_count / 10)  # 10个chunk为满分
            
            return (completeness * 0.7 + richness * 0.3)
            
        except Exception:
            return 0.5
    
    def _calculate_match_score(self, doc_metadata: Dict[str, Any], query: str) -> float:
        """计算查询匹配度分数"""
        try:
            query_lower = query.lower()
            score = 0.0
            
            # 检查标题匹配
            title = doc_metadata.get('document_title', '').lower()
            if any(word in title for word in query_lower.split()):
                score += 0.5
            
            # 检查类型匹配
            doc_type = doc_metadata.get('document_type', '').lower()
            doc_category = doc_metadata.get('document_category', '').lower()
            
            if any(word in doc_type or word in doc_category for word in query_lower.split()):
                score += 0.3
            
            # 检查公司名匹配
            company = doc_metadata.get('company_name', '').lower()
            if any(word in company for word in query_lower.split()):
                score += 0.2
            
            return min(1.0, score)
            
        except Exception:
            return 0.0
    
    async def business_focused_search(self,
                                    business_query: str,
                                    stock_code: str,
                                    business_type: str = None,
                                    top_k: int = 5) -> List[EnhancedSearchResult]:
        """
        业务导向的专业检索
        
        针对特定企业行动类型的专业检索，提供更精确的结果过滤
        
        Args:
            business_query: 业务查询（如："供股价格和比例"）
            stock_code: 股票代码
            business_type: 业务类型（'rights_issue', 'placement', 'consolidation'）
            top_k: 返回结果数量
        """
        # 业务类型映射
        type_mapping = {
            'rights_issue': ['供股', '配股', '增发'],
            'placement': ['配股', '配售'],
            'consolidation': ['合股', '并股'],
            'dividend': ['分红', '股息', '派息'],
            'general_meeting': ['股东大会', '股东周年大会']
        }
        
        document_types = type_mapping.get(business_type, [])
        
        return await self.enhanced_search(
            query=business_query,
            stock_code=stock_code,
            document_types=document_types,
            date_range_months=12,  # 业务查询扩大时间范围
            top_k=top_k,
            quality_filter=True,
            score_threshold=0.4  # 提高阈值确保质量
        )
    
    async def compare_search_performance(self, test_queries: List[str], stock_code: str = None):
        """对比增强检索vs普通检索的性能"""
        comparison_results = []
        
        for query in test_queries:
            # 普通检索
            start_time = asyncio.get_event_loop().time()
            normal_results = await self.vector_tool.semantic_search(
                query=query, 
                top_k=10, 
                filters={"stock_code": stock_code} if stock_code else None
            )
            normal_time = asyncio.get_event_loop().time() - start_time
            
            # 增强检索
            start_time = asyncio.get_event_loop().time()
            enhanced_results = await self.enhanced_search(
                query=query,
                stock_code=stock_code,
                top_k=10
            )
            enhanced_time = asyncio.get_event_loop().time() - start_time
            
            comparison_results.append({
                'query': query,
                'normal_results': len(normal_results),
                'enhanced_results': len(enhanced_results),
                'normal_time': normal_time,
                'enhanced_time': enhanced_time,
                'time_overhead': enhanced_time - normal_time
            })
        
        return comparison_results
    
    def _calculate_v3_comprehensive_score(self, result: EnhancedSearchResult) -> float:
        """
        计算v3综合评分
        
        结合多个维度：
        - 向量相似度 (60%)：语义相关性
        - 重要性评分 (30%)：内容质量
        - 时间新鲜度 (10%)：时效性
        
        Args:
            result: 搜索结果对象
            
        Returns:
            float: 综合评分 (0-1)
        """
        try:
            # 1. 向量相似度分数 (60%权重)
            similarity_score = result.score * 0.6
            
            # 2. 重要性评分 (30%权重)
            importance_score = result.metadata.get('importance_score', 0.5) * 0.3
            
            # 3. 时间新鲜度分数 (10%权重)
            recency_score = self._calculate_recency_score(
                result.metadata.get('publish_date', 0)
            ) * 0.1
            
            # 综合评分
            comprehensive_score = similarity_score + importance_score + recency_score
            
            return min(comprehensive_score, 1.0)
            
        except Exception as e:
            logger.warning(f"计算综合评分失败: {e}")
            return result.score  # 回退到原始相似度分数
    
    def _calculate_recency_score(self, publish_timestamp: int) -> float:
        """
        计算时间新鲜度评分
        
        Args:
            publish_timestamp: 发布时间戳
            
        Returns:
            float: 新鲜度评分 (0-1)
        """
        if not publish_timestamp:
            return 0.3  # 未知时间给予中等分数
        
        from datetime import datetime
        import time
        
        try:
            current_time = time.time()
            days_ago = (current_time - publish_timestamp) / (24 * 3600)
            
            # 时间衰减函数
            if days_ago <= 30:        # 1个月内
                return 1.0
            elif days_ago <= 90:      # 3个月内
                return 0.8
            elif days_ago <= 180:     # 6个月内  
                return 0.6
            elif days_ago <= 365:     # 1年内
                return 0.4
            else:                     # 1年以上
                return 0.2
                
        except Exception as e:
            logger.warning(f"计算时间新鲜度失败: {e}")
            return 0.3
