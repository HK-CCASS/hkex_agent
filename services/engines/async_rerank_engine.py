"""
异步文档重排引擎

集成Qwen3-Reranker-8B模型进行智能文档重排序，提升检索结果的相关性。
支持批量处理、意图感知优化和多种重排策略。

作者: HKEX分析团队
版本: 1.0.0
"""

import asyncio
import logging
from typing import Dict, List, Any, Optional, Union, Tuple
from dataclasses import dataclass
from datetime import datetime, timedelta
import json

from config.field_categories.field_category_manager import get_field_manager, FieldCategoryManager

logger = logging.getLogger(__name__)


@dataclass
class RerankRequest:
    """重排请求"""
    query: str  # 查询文本
    documents: List[Dict[str, Any]]  # 候选文档列表
    field_category: str  # 字段分类 ("financial_stock" 或 "process_result")
    target_fields: List[str]  # 目标字段列表 (用于意图感知)
    top_k: int = 20  # 返回前K个结果
    score_threshold: float = 0.0  # 分数阈值过滤
    rerank_params: Dict[str, Any] = None  # 重排参数
    
    def __post_init__(self):
        if self.rerank_params is None:
            self.rerank_params = {}


@dataclass  
class RerankEngineResult:
    """重排引擎结果"""
    reranked_documents: List[Dict[str, Any]]  # 重排后的文档列表
    rerank_scores: List[float]  # 重排序分数列表
    field_relevance_scores: Dict[str, List[float]]  # 字段相关性分数
    processing_metadata: Dict[str, Any]  # 处理元数据
    processing_time: float  # 处理耗时（秒）
    cache_hit: bool = False  # 是否命中缓存
    
    def __post_init__(self):
        if not hasattr(self, 'cache_hit'):
            self.cache_hit = False


class AsyncRerankEngine:
    """
    异步文档重排引擎
    
    整合重排序、字段感知和性能优化，提供统一的文档重排序服务。
    支持多种重排策略、缓存机制和意图感知优化。
    """
    
    def __init__(self, config: Dict[str, Any] = None):
        """
        初始化异步重排引擎
        
        Args:
            config: 引擎配置
        """
        self.config = config or {}
        
        # 核心组件
        self.reranker_service: Optional[Qwen3RerankerService] = None
        self.field_manager: FieldCategoryManager = get_field_manager()
        
        # 性能配置
        self.max_concurrent_reranks = self.config.get("max_concurrent_reranks", 3)
        self.max_batch_size = self.config.get("max_batch_size", 50)
        self.rerank_timeout = self.config.get("rerank_timeout", 30.0)
        
        # 缓存配置
        self.enable_cache = self.config.get("enable_cache", True)
        self.cache_ttl = self.config.get("cache_ttl", 1800)  # 30分钟
        self._rerank_cache: Dict[str, Tuple[RerankEngineResult, datetime]] = {}
        
        # 重排策略配置
        self.rerank_strategies = self.config.get("rerank_strategies", {
            "semantic_rerank": True,  # 语义重排序
            "field_aware_boost": True,  # 字段感知提升
            "diversity_optimization": True,  # 多样性优化
            "quality_filtering": True   # 质量过滤
        })
        
        # 字段感知配置
        self.field_boost_factor = self.config.get("field_boost_factor", 0.15)
        self.diversity_threshold = self.config.get("diversity_threshold", 0.8)
        
        logger.info("异步文档重排引擎初始化完成")
    
    async def initialize(self) -> bool:
        """
        初始化引擎组件
        
        Returns:
            初始化是否成功
        """
        try:
            # 初始化重排序服务
            self.reranker_service = Qwen3RerankerService()
            await self.reranker_service.initialize()
            
            logger.info("异步重排引擎组件初始化完成")
            return True
            
        except Exception as e:
            logger.error(f"初始化异步重排引擎失败: {e}")
            return False
    
    async def rerank_documents(self, request: RerankRequest) -> RerankEngineResult:
        """
        执行文档重排序
        
        Args:
            request: 重排请求
            
        Returns:
            重排结果
        """
        start_time = datetime.now()
        
        try:
            # 检查缓存
            if self.enable_cache:
                cached_result = self._get_cached_result(request)
                if cached_result:
                    logger.info(f"命中重排缓存: {request.query[:50]}...")
                    cached_result.cache_hit = True
                    return cached_result
            
            logger.info(f"开始文档重排: 查询={request.query[:50]}..., 文档数={len(request.documents)}")
            
            if not request.documents:
                return RerankEngineResult(
                    reranked_documents=[],
                    rerank_scores=[],
                    field_relevance_scores={},
                    processing_metadata={"empty_input": True},
                    processing_time=0.0
                )
            
            # 1. 预处理文档
            processed_docs = self._preprocess_documents(request.documents)
            
            # 2. 执行语义重排序
            if self.rerank_strategies.get("semantic_rerank", True):
                semantic_result = await self._semantic_rerank(request, processed_docs)
            else:
                semantic_result = self._create_identity_result(processed_docs)
            
            # 3. 应用字段感知提升
            if self.rerank_strategies.get("field_aware_boost", True):
                field_aware_result = self._apply_field_aware_boost(semantic_result, request)
            else:
                field_aware_result = semantic_result
            
            # 4. 多样性优化
            if self.rerank_strategies.get("diversity_optimization", True):
                diverse_result = self._apply_diversity_optimization(field_aware_result, request)
            else:
                diverse_result = field_aware_result
            
            # 5. 质量过滤和最终截断
            if self.rerank_strategies.get("quality_filtering", True):
                final_result = self._apply_quality_filtering(diverse_result, request)
            else:
                final_result = diverse_result
            
            # 6. 构建最终结果
            processing_time = (datetime.now() - start_time).total_seconds()
            
            engine_result = RerankEngineResult(
                reranked_documents=final_result.reranked_documents[:request.top_k],
                rerank_scores=final_result.scores[:request.top_k],
                field_relevance_scores=self._calculate_field_relevance_scores(
                    final_result.reranked_documents[:request.top_k], request.target_fields
                ),
                processing_metadata=self._build_processing_metadata(final_result, request),
                processing_time=processing_time
            )
            
            # 缓存结果
            if self.enable_cache:
                self._cache_result(request, engine_result)
            
            logger.info(f"文档重排完成: 耗时{processing_time:.2f}s, 重排{len(engine_result.reranked_documents)}个文档")
            return engine_result
            
        except Exception as e:
            logger.error(f"文档重排失败: {e}")
            # 返回原始顺序作为降级结果
            processing_time = (datetime.now() - start_time).total_seconds()
            return self._create_fallback_result(request.documents, processing_time, str(e))
    
    def _preprocess_documents(self, documents: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        预处理文档
        
        Args:
            documents: 原始文档列表
            
        Returns:
            预处理后的文档列表
        """
        processed_docs = []
        
        for i, doc in enumerate(documents):
            try:
                # 确保必需字段存在
                content = doc.get('content', '')
                if not content or len(content.strip()) < 10:
                    continue
                
                # 标准化文档格式
                processed_doc = {
                    'id': doc.get('id', f'doc_{i}'),
                    'content': content.strip(),
                    'original_score': doc.get('score', doc.get('retrieval_score', 0.0)),
                    'metadata': doc.get('metadata', {})
                }
                
                # 保留其他有用字段
                for key in ['title', 'document_type', 'publish_date', 'search_source', 'field_group_relevance']:
                    if key in doc:
                        processed_doc[key] = doc[key]
                
                processed_docs.append(processed_doc)
                
            except Exception as e:
                logger.warning(f"预处理文档{i}失败: {e}")
                continue
        
        logger.info(f"文档预处理完成: {len(documents)} -> {len(processed_docs)}")
        return processed_docs
    
    async def _semantic_rerank(self, request: RerankRequest, documents: List[Dict[str, Any]]) -> RerankerResult:
        """
        执行语义重排序
        
        Args:
            request: 重排请求
            documents: 文档列表
            
        Returns:
            重排序结果
        """
        try:
            # 生成意图关键词
            intent_keywords = self._generate_intent_keywords(request.target_fields, request.field_category)
            
            # 构建重排序请求
            rerank_request = RerankerRequest(
                query=request.query,
                documents=documents,
                top_k=len(documents),  # 先重排所有文档
                score_threshold=0.0,  # 不在此阶段过滤
                intent_keywords=intent_keywords,
                context_info={
                    "field_category": request.field_category,
                    "target_fields": request.target_fields
                }
            )
            
            # 执行重排序
            result = await asyncio.wait_for(
                self.reranker_service.process(rerank_request),
                timeout=self.rerank_timeout
            )
            
            if result.success and "rerank_result" in result.metadata:
                rerank_result = result.metadata["rerank_result"]
                logger.info(f"语义重排完成: {len(rerank_result.reranked_documents)}个文档")
                return rerank_result
            else:
                logger.warning(f"语义重排失败: {result.error_message}")
                return self._create_identity_result(documents)
                
        except asyncio.TimeoutError:
            logger.warning("语义重排超时，使用原始顺序")
            return self._create_identity_result(documents)
        except Exception as e:
            logger.error(f"语义重排失败: {e}")
            return self._create_identity_result(documents)
    
    def _create_identity_result(self, documents: List[Dict[str, Any]]) -> RerankerResult:
        """
        创建恒等重排结果（保持原始顺序）
        
        Args:
            documents: 文档列表
            
        Returns:
            恒等重排结果
        """
        scores = [doc.get('original_score', 0.5) for doc in documents]
        
        return RerankerResult(
            reranked_documents=documents.copy(),
            scores=scores,
            original_count=len(documents),
            filtered_count=len(documents),
            processing_stats={"identity_rerank": True}
        )
    
    def _apply_field_aware_boost(self, result: RerankerResult, request: RerankRequest) -> RerankerResult:
        """
        应用字段感知分数提升
        
        Args:
            result: 重排序结果
            request: 重排请求
            
        Returns:
            优化后的重排序结果
        """
        try:
            boosted_docs = []
            boosted_scores = []
            boost_count = 0
            
            for i, doc in enumerate(result.reranked_documents):
                content = doc.get('content', '').lower()
                original_score = result.scores[i]
                
                # 计算字段相关性
                field_relevance = self._calculate_field_relevance(content, request.target_fields)
                
                # 应用字段提升
                if field_relevance > 0.2:  # 相关性超过20%
                    boost = self.field_boost_factor * field_relevance
                    boosted_score = min(1.0, original_score + boost)
                    
                    doc['field_boosted'] = True
                    doc['field_relevance'] = field_relevance
                    doc['field_boost'] = boost
                    boost_count += 1
                else:
                    boosted_score = original_score
                
                doc['rerank_score'] = boosted_score
                boosted_docs.append(doc)
                boosted_scores.append(boosted_score)
            
            # 重新排序
            combined = list(zip(boosted_docs, boosted_scores))
            combined.sort(key=lambda x: x[1], reverse=True)
            
            result.reranked_documents = [item[0] for item in combined]
            result.scores = [item[1] for item in combined]
            result.processing_stats["field_boosted_count"] = boost_count
            
            logger.info(f"字段感知优化完成，提升了{boost_count}个文档")
            return result
            
        except Exception as e:
            logger.error(f"字段感知优化失败: {e}")
            return result
    
    def _calculate_field_relevance(self, content: str, target_fields: List[str]) -> float:
        """
        计算内容与目标字段的相关性
        
        Args:
            content: 文档内容
            target_fields: 目标字段列表
            
        Returns:
            相关性分数 (0.0-1.0)
        """
        try:
            total_relevance = 0.0
            
            for field in target_fields:
                # 获取字段关键词
                keywords = self.field_manager.get_field_keywords(field)
                if not keywords:
                    # 使用字段名本身作为关键词
                    keywords = [field]
                
                field_relevance = 0.0
                for keyword in keywords:
                    if keyword.lower() in content:
                        field_relevance += 1.0
                
                # 归一化字段相关性
                if keywords:
                    field_relevance /= len(keywords)
                
                total_relevance += field_relevance
            
            # 归一化总相关性
            if target_fields:
                total_relevance /= len(target_fields)
            
            return min(1.0, total_relevance)
            
        except Exception as e:
            logger.error(f"计算字段相关性失败: {e}")
            return 0.0
    
    def _apply_diversity_optimization(self, result: RerankerResult, request: RerankRequest) -> RerankerResult:
        """
        应用多样性优化
        
        Args:
            result: 重排序结果
            request: 重排请求
            
        Returns:
            多样性优化后的结果
        """
        try:
            if len(result.reranked_documents) <= 10:
                # 文档数量较少，不需要多样性优化
                return result
            
            optimized_docs = []
            optimized_scores = []
            selected_contents = []
            
            for i, doc in enumerate(result.reranked_documents):
                content = doc.get('content', '')
                score = result.scores[i]
                
                # 检查与已选择文档的相似性
                is_diverse = self._is_content_diverse(content, selected_contents)
                
                if is_diverse or len(optimized_docs) < 5:  # 前5个文档总是保留
                    optimized_docs.append(doc)
                    optimized_scores.append(score)
                    selected_contents.append(content)
                    
                    # 标记为多样性选择
                    doc['diversity_selected'] = True
                else:
                    # 标记为多样性过滤
                    doc['diversity_filtered'] = True
            
            result.reranked_documents = optimized_docs
            result.scores = optimized_scores
            result.processing_stats["diversity_filtered_count"] = len(result.reranked_documents) - len(optimized_docs)
            
            logger.info(f"多样性优化完成: {len(optimized_docs)} 个多样化文档")
            return result
            
        except Exception as e:
            logger.error(f"多样性优化失败: {e}")
            return result
    
    def _is_content_diverse(self, content: str, selected_contents: List[str]) -> bool:
        """
        检查内容是否具有多样性
        
        Args:
            content: 待检查内容
            selected_contents: 已选择的内容列表
            
        Returns:
            是否具有多样性
        """
        if not selected_contents:
            return True
        
        content_words = set(content.lower().split())
        
        for selected_content in selected_contents:
            selected_words = set(selected_content.lower().split())
            
            # 计算词汇重叠率
            if content_words and selected_words:
                overlap = len(content_words & selected_words)
                union = len(content_words | selected_words)
                similarity = overlap / union if union > 0 else 0
                
                if similarity > self.diversity_threshold:
                    return False
        
        return True
    
    def _apply_quality_filtering(self, result: RerankerResult, request: RerankRequest) -> RerankerResult:
        """
        应用质量过滤
        
        Args:
            result: 重排序结果
            request: 重排请求
            
        Returns:
            质量过滤后的结果
        """
        try:
            if request.score_threshold <= 0:
                return result
            
            filtered_docs = []
            filtered_scores = []
            
            for i, doc in enumerate(result.reranked_documents):
                score = result.scores[i]
                
                if score >= request.score_threshold:
                    filtered_docs.append(doc)
                    filtered_scores.append(score)
                else:
                    doc['quality_filtered'] = True
            
            result.reranked_documents = filtered_docs
            result.scores = filtered_scores
            result.filtered_count = len(filtered_docs)
            result.processing_stats["quality_filtered_count"] = result.original_count - len(filtered_docs)
            
            logger.info(f"质量过滤完成: 保留{len(filtered_docs)}个高质量文档")
            return result
            
        except Exception as e:
            logger.error(f"质量过滤失败: {e}")
            return result
    
    def _generate_intent_keywords(self, target_fields: List[str], field_category: str) -> List[str]:
        """
        生成意图关键词
        
        Args:
            target_fields: 目标字段列表
            field_category: 字段分类
            
        Returns:
            意图关键词列表
        """
        try:
            intent_keywords = []
            
            # 添加字段名作为关键词
            intent_keywords.extend(target_fields)
            
            # 添加字段相关的关键词
            for field in target_fields:
                keywords = self.field_manager.get_field_keywords(field)
                intent_keywords.extend(keywords)
            
            # 添加分类相关的关键词
            if field_category == "financial_stock":
                intent_keywords.extend(["股本", "募资", "净资产", "供股", "财务"])
            elif field_category == "process_result":
                intent_keywords.extend(["日期", "批准", "接纳", "认购", "流程"])
            
            # 去重并限制数量
            unique_keywords = list(set(intent_keywords))[:20]
            
            return unique_keywords
            
        except Exception as e:
            logger.error(f"生成意图关键词失败: {e}")
            return target_fields
    
    def _calculate_field_relevance_scores(self, documents: List[Dict[str, Any]], 
                                        target_fields: List[str]) -> Dict[str, List[float]]:
        """
        计算字段相关性分数
        
        Args:
            documents: 文档列表
            target_fields: 目标字段列表
            
        Returns:
            字段相关性分数字典
        """
        try:
            field_scores = {}
            
            for field in target_fields:
                scores = []
                for doc in documents:
                    content = doc.get('content', '').lower()
                    relevance = self._calculate_field_relevance(content, [field])
                    scores.append(relevance)
                field_scores[field] = scores
            
            return field_scores
            
        except Exception as e:
            logger.error(f"计算字段相关性分数失败: {e}")
            return {}
    
    def _build_processing_metadata(self, result: RerankerResult, request: RerankRequest) -> Dict[str, Any]:
        """
        构建处理元数据
        
        Args:
            result: 重排序结果
            request: 重排请求
            
        Returns:
            处理元数据
        """
        try:
            metadata = {
                "original_doc_count": result.original_count,
                "final_doc_count": len(result.reranked_documents),
                "field_category": request.field_category,
                "target_fields": request.target_fields,
                "strategies_applied": [],
                "performance_stats": result.processing_stats.copy()
            }
            
            # 记录应用的策略
            if self.rerank_strategies.get("semantic_rerank", True):
                metadata["strategies_applied"].append("semantic_rerank")
            if self.rerank_strategies.get("field_aware_boost", True):
                metadata["strategies_applied"].append("field_aware_boost")
            if self.rerank_strategies.get("diversity_optimization", True):
                metadata["strategies_applied"].append("diversity_optimization")
            if self.rerank_strategies.get("quality_filtering", True):
                metadata["strategies_applied"].append("quality_filtering")
            
            return metadata
            
        except Exception as e:
            logger.error(f"构建处理元数据失败: {e}")
            return {"error": str(e)}
    
    def _create_fallback_result(self, documents: List[Dict[str, Any]], 
                              processing_time: float, error: str) -> RerankEngineResult:
        """
        创建降级结果
        
        Args:
            documents: 原始文档列表
            processing_time: 处理耗时
            error: 错误信息
            
        Returns:
            降级结果
        """
        logger.info("使用降级重排策略")
        
        # 保持原始顺序和分数
        scores = [doc.get('original_score', doc.get('retrieval_score', 0.5)) for doc in documents]
        
        return RerankEngineResult(
            reranked_documents=documents.copy(),
            rerank_scores=scores,
            field_relevance_scores={},
            processing_metadata={
                "fallback": True,
                "error": error,
                "original_doc_count": len(documents)
            },
            processing_time=processing_time
        )
    
    def _get_cached_result(self, request: RerankRequest) -> Optional[RerankEngineResult]:
        """获取缓存结果"""
        try:
            cache_key = self._generate_cache_key(request)
            if cache_key in self._rerank_cache:
                cached_result, cache_time = self._rerank_cache[cache_key]
                if datetime.now() - cache_time < timedelta(seconds=self.cache_ttl):
                    return cached_result
            return None
        except Exception:
            return None
    
    def _cache_result(self, request: RerankRequest, result: RerankEngineResult):
        """缓存结果"""
        try:
            cache_key = self._generate_cache_key(request)
            self._rerank_cache[cache_key] = (result, datetime.now())
            
            # 清理过期缓存
            self._cleanup_expired_cache()
        except Exception as e:
            logger.warning(f"缓存结果失败: {e}")
    
    def _generate_cache_key(self, request: RerankRequest) -> str:
        """生成缓存键"""
        key_components = [
            request.query,
            request.field_category,
            ",".join(sorted(request.target_fields)),
            str(len(request.documents)),
            str(hash(json.dumps(request.rerank_params, sort_keys=True)))
        ]
        return ":".join(key_components)
    
    def _cleanup_expired_cache(self):
        """清理过期缓存"""
        try:
            current_time = datetime.now()
            ttl_delta = timedelta(seconds=self.cache_ttl)
            
            expired_keys = [
                key for key, (_, cache_time) in self._rerank_cache.items()
                if current_time - cache_time > ttl_delta
            ]
            for key in expired_keys:
                del self._rerank_cache[key]
                
        except Exception as e:
            logger.warning(f"清理过期缓存失败: {e}")
    
    async def close(self):
        """清理资源"""
        try:
            if self.reranker_service:
                await self.reranker_service.close()
            
            # 清理缓存
            self._rerank_cache.clear()
            
            logger.info("异步重排引擎资源清理完成")
        except Exception as e:
            logger.error(f"清理异步重排引擎资源失败: {e}")


# 便捷函数
async def rerank_documents_with_fields(query: str, documents: List[Dict[str, Any]], 
                                     field_category: str, target_fields: List[str],
                                     top_k: int = 20, score_threshold: float = 0.0) -> RerankEngineResult:
    """
    便捷函数：为指定字段重排文档
    
    Args:
        query: 查询文本
        documents: 文档列表
        field_category: 字段分类
        target_fields: 目标字段列表
        top_k: 返回前K个结果
        score_threshold: 分数阈值
        
    Returns:
        重排结果
    """
    engine = AsyncRerankEngine()
    try:
        await engine.initialize()
        
        request = RerankRequest(
            query=query,
            documents=documents,
            field_category=field_category,
            target_fields=target_fields,
            top_k=top_k,
            score_threshold=score_threshold
        )
        
        return await engine.rerank_documents(request)
    finally:
        await engine.close()


async def rerank_financial_documents(query: str, documents: List[Dict[str, Any]], 
                                   target_fields: List[str], top_k: int = 20) -> RerankEngineResult:
    """
    便捷函数：重排财务相关文档
    
    Args:
        query: 查询文本
        documents: 文档列表
        target_fields: 目标字段列表
        top_k: 返回前K个结果
        
    Returns:
        重排结果
    """
    return await rerank_documents_with_fields(query, documents, "financial_stock", target_fields, top_k)


async def rerank_process_documents(query: str, documents: List[Dict[str, Any]], 
                                 target_fields: List[str], top_k: int = 20) -> RerankEngineResult:
    """
    便捷函数：重排流程相关文档
    
    Args:
        query: 查询文本
        documents: 文档列表
        target_fields: 目标字段列表
        top_k: 返回前K个结果
        
    Returns:
        重排结果
    """
    return await rerank_documents_with_fields(query, documents, "process_result", target_fields, top_k)