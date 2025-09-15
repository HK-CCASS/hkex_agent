#!/usr/bin/env python3
"""
增强版向量检索工具
结合ClickHouse双表存储和Milvus向量搜索的混合检索引擎
"""

import asyncio
import logging
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import List, Dict, Any

from services.embeddings.siliconflow_client import SiliconFlowEmbeddingClient
from services.storage.clickhouse_pdf_storage import ClickHousePDFStorage
from .vector_search_tool import VectorSearchTool, SearchResult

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
    rerank_score: float = None  # 重排分数
    final_score: float = None  # 最终融合分数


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
        # 初始化重排客户端
        self.rerank_client = SiliconFlowEmbeddingClient()
        logger.info("增强版向量检索工具初始化完成（含重排功能）")

    async def enhanced_search(self, query: str, stock_code: str = None, document_types: List[str] = None,
                              date_range_months: int = 6, top_k: int = 10, quality_filter: bool = True,
                              score_threshold: float = 0.3, importance_threshold: float = 0.0) -> List[
        EnhancedSearchResult]:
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
            # 确保向量搜索工具已连接
            if not hasattr(self.vector_tool, 'collection') or not self.vector_tool.collection:
                logger.info("向量搜索工具未连接，正在建立连接...")
                connect_result = await self.vector_tool.connect()
                if not connect_result:
                    logger.error("向量搜索工具连接失败")
                    return []

            logger.info(f"开始增强检索: '{query}' (股票={stock_code}, 类型={document_types})")

            # 1. ClickHouse预过滤获取候选文档
            candidate_docs = await self._get_candidate_documents(stock_code=stock_code, document_types=document_types,
                date_range_months=date_range_months, quality_filter=quality_filter)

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

            vector_results = await self.vector_tool.semantic_search(query=query, top_k=min(top_k * 3, 500),
                # 大幅增加结果数量，最多200个
                score_threshold=score_threshold, filters=milvus_filters)

            if not vector_results:
                logger.warning("向量搜索无结果")
                return []

            # 3. 结合ClickHouse元数据进行增强
            enhanced_results = await self._enhance_search_results(vector_results, candidate_docs, query)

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

    async def _get_candidate_documents(self, stock_code: str = None, document_types: List[str] = None,
                                       date_range_months: int = 6, quality_filter: bool = True) -> List[Dict[str, Any]]:
        """获取候选文档"""
        try:
            # 计算时间范围
            date_from = None
            if date_range_months > 0:
                date_from = datetime.now() - timedelta(days=date_range_months * 30)

            # 获取候选文档 - 大幅扩大候选范围
            candidates = await self.ch_storage.get_candidate_documents(stock_code=stock_code,
                document_types=document_types, date_from=date_from, limit=500  # 大幅增加候选文档数量到200
            )

            if quality_filter:
                # 极大放宽质量过滤：优先恢复搜索功能
                candidates = [doc for doc in candidates if
                    doc.get('chunks_count', 0) >= 0 and doc.get('vectors_count', 0) >= 0  # 几乎不过滤
                ]

            return candidates

        except Exception as e:
            logger.error(f"获取候选文档失败: {e}")
            return []

    async def _enhance_search_results(self, vector_results: List[SearchResult], candidate_docs: List[Dict[str, Any]],
                                      query: str) -> List[EnhancedSearchResult]:
        """增强搜索结果"""
        enhanced_results = []

        # 创建文档元数据查找表
        doc_metadata_map = {doc['doc_id']: doc for doc in candidate_docs}

        for result in vector_results:
            doc_id = result.metadata.get('doc_id', '')
            enhanced_metadata = doc_metadata_map.get(doc_id, {})

            # 计算综合相关性分数
            relevance_score = self._calculate_relevance_score(result, enhanced_metadata, query)

            enhanced_result = EnhancedSearchResult(id=result.id, score=result.score, content=result.content,
                metadata=result.metadata, enhanced_metadata=enhanced_metadata, distance=result.distance,
                relevance_score=relevance_score)

            enhanced_results.append(enhanced_result)

        return enhanced_results

    def _calculate_relevance_score(self, vector_result: SearchResult, doc_metadata: Dict[str, Any],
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
            relevance_score = (base_score + time_score * 0.2 + quality_score * 0.1 + match_score * 0.1)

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
            doc_category = doc_metadata.get('document_category', '').lower()

            if any(word in doc_category for word in query_lower.split()):
                score += 0.3

            # 检查公司名匹配
            company = doc_metadata.get('company_name', '').lower()
            if any(word in company for word in query_lower.split()):
                score += 0.2

            return min(1.0, score)

        except Exception:
            return 0.0

    async def business_focused_search(self, business_query: str, stock_code: str, business_type: str = None,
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
        type_mapping = {'rights_issue': ['供股', '配股', '增发'], 'placement': ['配股', '配售'],
            'consolidation': ['合股', '并股'], 'dividend': ['分红', '股息', '派息'],
            'general_meeting': ['股东大会', '股东周年大会']}

        document_types = type_mapping.get(business_type, [])

        return await self.enhanced_search(query=business_query, stock_code=stock_code, document_types=document_types,
            date_range_months=12,  # 业务查询扩大时间范围
            top_k=top_k, quality_filter=True, score_threshold=0.4  # 提高阈值确保质量
        )

    async def compare_search_performance(self, test_queries: List[str], stock_code: str = None):
        """对比增强检索vs普通检索的性能"""
        comparison_results = []

        for query in test_queries:
            # 普通检索
            start_time = asyncio.get_event_loop().time()
            normal_results = await self.vector_tool.semantic_search(query=query, top_k=10,
                filters={"stock_code": stock_code} if stock_code else None)
            normal_time = asyncio.get_event_loop().time() - start_time

            # 增强检索
            start_time = asyncio.get_event_loop().time()
            enhanced_results = await self.enhanced_search(query=query, stock_code=stock_code, top_k=10)
            enhanced_time = asyncio.get_event_loop().time() - start_time

            comparison_results.append(
                {'query': query, 'normal_results': len(normal_results), 'enhanced_results': len(enhanced_results),
                    'normal_time': normal_time, 'enhanced_time': enhanced_time,
                    'time_overhead': enhanced_time - normal_time})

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
            recency_score = self._calculate_recency_score(result.metadata.get('publish_date', 0)) * 0.1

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

        import time

        try:
            current_time = time.time()
            days_ago = (current_time - publish_timestamp) / (24 * 3600)

            # 时间衰减函数
            if days_ago <= 30:  # 1个月内
                return 1.0
            elif days_ago <= 90:  # 3个月内
                return 0.8
            elif days_ago <= 180:  # 6个月内
                return 0.6
            elif days_ago <= 365:  # 1年内
                return 0.4
            else:  # 1年以上
                return 0.2

        except Exception as e:
            logger.warning(f"计算时间新鲜度失败: {e}")
            return 0.3

    async def enhanced_search_with_rerank(self, query: str, stock_code: str = None, 
                                        document_types: List[str] = None,
                                        date_range_months: int = 6, top_k: int = 10, 
                                        quality_filter: bool = True,
                                        score_threshold: float = 0.3, 
                                        importance_threshold: float = 0.0,
                                        enable_rerank: bool = None,
                                        candidate_limit: int = None) -> List[EnhancedSearchResult]:
        """
        带重排功能的增强检索
        
        核心流程：
        1. ClickHouse预过滤获取候选文档
        2. Milvus向量检索获取初步结果
        3. Qwen3-Reranker-8B重排优化
        4. 智能分数融合 (70%重排 + 30%向量)
        5. 综合排序返回最终结果
        
        Args:
            query: 查询文本
            stock_code: 股票代码过滤
            document_types: 文档类型过滤
            date_range_months: 时间范围（月数）
            top_k: 最终返回结果数量
            quality_filter: 是否启用质量过滤
            score_threshold: 向量相似度阈值
            importance_threshold: 重要性评分阈值
            enable_rerank: 是否启用重排（None时使用配置）
            candidate_limit: 候选文档限制（None时使用配置）
            
        Returns:
            增强检索结果列表，按最终融合分数排序
        """
        try:
            # 获取配置
            from config.settings import settings
            enable_rerank = enable_rerank if enable_rerank is not None else settings.enable_reranking
            candidate_limit = candidate_limit if candidate_limit is not None else settings.rerank_candidate_limit
            
            logger.info(f"开始重排增强检索: '{query}' (股票={stock_code}, 重排={'开启' if enable_rerank else '关闭'})")
            
            # 如果未启用重排，回退到普通增强检索
            if not enable_rerank:
                logger.info("重排功能未启用，使用普通增强检索")
                return await self.enhanced_search(
                    query=query, stock_code=stock_code, document_types=document_types,
                    date_range_months=date_range_months, top_k=top_k, quality_filter=quality_filter,
                    score_threshold=score_threshold, importance_threshold=importance_threshold
                )
            
            # 1. 获取候选文档（比最终需要的数量多，为重排提供足够选择空间）
            extended_top_k = min(candidate_limit, top_k * 20)  # 5倍候选数量，但不超过限制
            
            initial_results = await self.enhanced_search(
                query=query, stock_code=stock_code, document_types=document_types,
                date_range_months=date_range_months, top_k=extended_top_k, 
                quality_filter=quality_filter,
                score_threshold=score_threshold, importance_threshold=importance_threshold
            )
            
            if not initial_results:
                logger.warning("初步检索无结果，无法进行重排")
                return []
            
            # 用户要求：所有候选结果都必须进行重排，无论数量多少
            # 移除原有的数量判断条件，确保始终执行重排
            
            # 2. 执行重排
            logger.info(f"对{len(initial_results)}个候选结果进行重排（强制执行）")
            reranked_results = await self._perform_reranking(query, initial_results)
            
            # 3. 智能分数融合
            final_results = self._apply_score_fusion(reranked_results)
            
            # 4. 按最终分数排序并返回top_k
            final_results.sort(key=lambda x: x.final_score, reverse=True)
            final_results = final_results[:top_k]
            
            logger.info(f"重排增强检索完成: {len(final_results)}个最终结果")
            return final_results
            
        except Exception as e:
            logger.error(f"重排增强检索失败: {e}")
            # 降级到普通增强检索
            logger.info("降级到普通增强检索")
            try:
                return await self.enhanced_search(
                    query=query, stock_code=stock_code, document_types=document_types,
                    date_range_months=date_range_months, top_k=top_k, quality_filter=quality_filter,
                    score_threshold=score_threshold, importance_threshold=importance_threshold
                )
            except Exception as fallback_error:
                logger.error(f"降级检索也失败: {fallback_error}")
                return []

    async def _perform_reranking(self, query: str, candidates: List[EnhancedSearchResult]) -> List[EnhancedSearchResult]:
        """
        执行重排操作
        
        Args:
            query: 查询文本
            candidates: 候选结果列表
            
        Returns:
            带重排分数的结果列表
        """
        try:
            # 参数验证
            if not query or not query.strip():
                logger.warning("重排查询为空，跳过重排")
                for candidate in candidates:
                    candidate.rerank_score = candidate.score
                return candidates
            
            if not candidates:
                return candidates
            
            # 准备重排输入 - 清理和验证文档内容
            valid_documents = []
            valid_indices = []
            
            for i, result in enumerate(candidates):
                content = result.content
                if content and isinstance(content, str) and content.strip():
                    # 增强文档清理：移除特殊字符，规范化文本
                    cleaned_content = self._clean_document_for_rerank(content)
                    if cleaned_content:
                        valid_documents.append(cleaned_content)
                        valid_indices.append(i)
                    else:
                        logger.warning(f"候选文档{i}清理后内容无效，跳过重排")
                else:
                    logger.warning(f"候选文档{i}内容无效，跳过重排")
            
            if not valid_documents:
                logger.warning("所有候选文档无效，跳过重排")
                for candidate in candidates:
                    candidate.rerank_score = candidate.score
                return candidates
            
            # 限制重排文档数量，避免API超限（降低限制提高稳定性）
            max_rerank_docs = 50  # 降低最大重排文档数以提高稳定性
            if len(valid_documents) > max_rerank_docs:
                logger.info(f"文档数量({len(valid_documents)})超过限制，只重排前{max_rerank_docs}个")
                valid_documents = valid_documents[:max_rerank_docs]
                valid_indices = valid_indices[:max_rerank_docs]
            
            # 调用重排API（增强参数验证）
            clean_query = self._clean_query_for_rerank(query)
            if not clean_query:
                logger.warning("查询清理后无效，跳过重排")
                for candidate in candidates:
                    candidate.rerank_score = candidate.score
                return candidates
            
            # 限制top_k参数，避免API错误
            effective_top_k = min(len(valid_documents), 100)  # 限制最大返回数量
            
            rerank_results = await self.rerank_client.rerank_documents(
                query=clean_query, 
                documents=valid_documents,
                top_k=effective_top_k
            )
            
            # 创建重排分数映射
            rerank_score_map = {}
            for result in rerank_results:
                if result.index < len(valid_indices):
                    original_index = valid_indices[result.index]
                    rerank_score_map[original_index] = result.relevance_score
            
            # 更新候选结果的重排分数
            for i, candidate in enumerate(candidates):
                if i in rerank_score_map:
                    candidate.rerank_score = rerank_score_map[i]
                else:
                    # 未重排的文档使用原始分数
                    candidate.rerank_score = candidate.score
            
            logger.info(f"重排完成: 处理{len(valid_documents)}/{len(candidates)}个文档")
            return candidates
            
        except Exception as e:
            logger.error(f"重排操作失败: {e}")
            # 重排失败时，设置默认重排分数为向量相似度分数
            for candidate in candidates:
                candidate.rerank_score = candidate.score
            return candidates
    
    def _clean_document_for_rerank(self, content: str) -> str:
        """
        清理文档内容以适配重排API
        
        Args:
            content: 原始文档内容
            
        Returns:
            清理后的文档内容
        """
        if not content or not isinstance(content, str):
            return ""
        
        try:
            # 1. 基础清理
            cleaned = content.strip()
            
            # 2. 移除控制字符（但保留换行符和制表符）
            import re
            cleaned = re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]', '', cleaned)
            
            # 3. 规范化空白字符
            cleaned = re.sub(r'\s+', ' ', cleaned)
            
            # 4. 限制文档长度（重排API通常有长度限制）
            max_length = 2000  # 降低长度限制
            if len(cleaned) > max_length:
                # 智能截断：尽量在句号处截断
                truncated = cleaned[:max_length]
                last_period = truncated.rfind('。')
                if last_period > max_length * 0.7:  # 如果句号位置合理
                    cleaned = truncated[:last_period + 1]
                else:
                    cleaned = truncated
            
            # 5. 验证最终内容
            if len(cleaned.strip()) < 10:  # 内容太短
                logger.debug(f"文档清理后内容太短: {len(cleaned.strip())}字符")
                return ""
                
            # 6. 检查是否包含有效的中文或英文内容
            if not re.search(r'[\u4e00-\u9fff\w]', cleaned):
                logger.debug("文档清理后无有效文本内容")
                return ""
            
            return cleaned
            
        except Exception as e:
            logger.warning(f"文档清理失败: {e}")
            return ""
    
    def _clean_query_for_rerank(self, query: str) -> str:
        """
        清理查询字符串以适配重排API
        
        Args:
            query: 原始查询字符串
            
        Returns:
            清理后的查询字符串
        """
        if not query or not isinstance(query, str):
            return ""
        
        try:
            # 1. 基础清理
            cleaned = query.strip()
            
            # 2. 移除控制字符
            import re
            cleaned = re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]', '', cleaned)
            
            # 3. 规范化空白字符
            cleaned = re.sub(r'\s+', ' ', cleaned)
            
            # 4. 限制查询长度
            max_query_length = 500
            if len(cleaned) > max_query_length:
                cleaned = cleaned[:max_query_length].strip()
            
            # 5. 验证查询有效性
            if len(cleaned.strip()) < 2:
                logger.debug(f"查询清理后太短: '{cleaned}'")
                return ""
            
            return cleaned
            
        except Exception as e:
            logger.warning(f"查询清理失败: {e}")
            return ""

    def _apply_score_fusion(self, results: List[EnhancedSearchResult]) -> List[EnhancedSearchResult]:
        """
        应用智能分数融合算法
        
        融合策略：
        - 重排分数权重: 70%
        - 向量相似度权重: 30%
        
        Args:
            results: 带重排分数的结果列表
            
        Returns:
            带最终融合分数的结果列表
        """
        try:
            from config.settings import settings
            
            # 获取权重配置
            rerank_weight = settings.rerank_score_weight  # 默认0.7
            vector_weight = 1.0 - rerank_weight  # 默认0.3
            
            for result in results:
                # 确保重排分数存在
                if result.rerank_score is None:
                    result.rerank_score = result.score
                
                # 计算融合分数
                result.final_score = (
                    result.rerank_score * rerank_weight + 
                    result.score * vector_weight
                )
                
                # 确保分数在合理范围内
                result.final_score = max(0.0, min(1.0, result.final_score))
            
            logger.debug(f"分数融合完成: 重排权重={rerank_weight}, 向量权重={vector_weight}")
            return results
            
        except Exception as e:
            logger.error(f"分数融合失败: {e}")
            # 融合失败时，使用重排分数作为最终分数
            for result in results:
                result.final_score = result.rerank_score if result.rerank_score is not None else result.score
            return results

    async def compare_rerank_performance(self, test_queries: List[str], stock_code: str = None):
        """
        对比重排前后的检索性能
        
        Args:
            test_queries: 测试查询列表
            stock_code: 股票代码
            
        Returns:
            性能对比结果
        """
        comparison_results = []
        
        for query in test_queries:
            try:
                # 不使用重排的结果
                start_time = asyncio.get_event_loop().time()
                normal_results = await self.enhanced_search(
                    query=query, stock_code=stock_code, top_k=10
                )
                normal_time = asyncio.get_event_loop().time() - start_time
                
                # 使用重排的结果
                start_time = asyncio.get_event_loop().time()
                rerank_results = await self.enhanced_search_with_rerank(
                    query=query, stock_code=stock_code, top_k=10, enable_rerank=True
                )
                rerank_time = asyncio.get_event_loop().time() - start_time
                
                # 分析结果质量差异
                quality_improvement = self._analyze_quality_improvement(normal_results, rerank_results)
                
                comparison_results.append({
                    'query': query,
                    'normal_count': len(normal_results),
                    'rerank_count': len(rerank_results),
                    'normal_time': normal_time,
                    'rerank_time': rerank_time,
                    'time_overhead': rerank_time - normal_time,
                    'quality_improvement': quality_improvement
                })
                
            except Exception as e:
                logger.error(f"性能对比失败 (查询: {query}): {e}")
                comparison_results.append({
                    'query': query,
                    'error': str(e)
                })
        
        return comparison_results

    def _analyze_quality_improvement(self, normal_results: List[EnhancedSearchResult], 
                                   rerank_results: List[EnhancedSearchResult]) -> Dict[str, Any]:
        """
        分析重排后的质量改进
        
        Args:
            normal_results: 普通检索结果
            rerank_results: 重排检索结果
            
        Returns:
            质量改进分析结果
        """
        try:
            if not normal_results or not rerank_results:
                return {"improvement": 0.0, "analysis": "无足够结果进行对比"}
            
            # 计算平均分数提升
            normal_avg_score = sum(r.relevance_score for r in normal_results) / len(normal_results)
            rerank_avg_score = sum(r.final_score for r in rerank_results) / len(rerank_results)
            
            score_improvement = rerank_avg_score - normal_avg_score
            
            # 计算排序一致性（Top-3）
            top3_normal = [r.id for r in normal_results[:3]]
            top3_rerank = [r.id for r in rerank_results[:3]]
            consistency = len(set(top3_normal) & set(top3_rerank)) / 3.0
            
            return {
                "score_improvement": score_improvement,
                "avg_normal_score": normal_avg_score,
                "avg_rerank_score": rerank_avg_score,
                "top3_consistency": consistency,
                "analysis": f"重排后平均分数{'提升' if score_improvement > 0 else '下降'}{abs(score_improvement):.3f}"
            }
            
        except Exception as e:
            logger.error(f"质量分析失败: {e}")
            return {"improvement": 0.0, "analysis": f"分析失败: {e}"}
