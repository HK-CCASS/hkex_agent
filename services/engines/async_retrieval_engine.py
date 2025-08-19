"""
异步文档召回引擎

集成DeepSeek-R1查询生成和多模型向量搜索，实现高性能异步文档召回。
支持字段分类驱动的查询优化、批量处理和智能缓存机制。

作者: HKEX分析团队
版本: 1.0.0
"""

import asyncio
import logging
from typing import Dict, List, Any, Optional, Union, Tuple
from dataclasses import dataclass
from datetime import datetime, timedelta
import json

from services.ai_models.deepseek_r1_query_generator import DeepSeekR1QueryGenerator, QueryGenerationRequest
from services.tools.enhanced_vector_search_tool import EnhancedVectorSearchTool
from services.tools.multipath_vector_search_tool import MultipathVectorSearchTool
from config.field_categories.field_category_manager import get_field_manager, FieldCategoryManager

logger = logging.getLogger(__name__)


@dataclass
class RetrievalRequest:
    """文档召回请求"""
    stock_code: str  # 股票代码
    field_category: str  # 字段分类 ("financial_stock" 或 "process_result")
    target_fields: List[str]  # 目标字段列表
    context_info: Dict[str, Any] = None  # 上下文信息
    retrieval_params: Dict[str, Any] = None  # 召回参数
    
    def __post_init__(self):
        if self.context_info is None:
            self.context_info = {}
        if self.retrieval_params is None:
            self.retrieval_params = {}


@dataclass
class RetrievalResult:
    """文档召回结果"""
    retrieved_documents: List[Dict[str, Any]]  # 召回的文档列表
    field_groups: Dict[str, List[Dict[str, Any]]]  # 按字段组分组的文档
    query_generation_metadata: Dict[str, Any]  # 查询生成元数据
    retrieval_statistics: Dict[str, Any]  # 召回统计信息
    processing_time: float  # 处理耗时（秒）
    cache_hit: bool = False  # 是否命中缓存
    
    def __post_init__(self):
        if not hasattr(self, 'cache_hit'):
            self.cache_hit = False


class AsyncRetrievalEngine:
    """
    异步文档召回引擎
    
    整合查询生成、向量搜索和字段管理，提供统一的文档召回服务。
    支持多种搜索策略、缓存机制和性能优化。
    """
    
    def __init__(self, config: Dict[str, Any] = None):
        """
        初始化异步召回引擎
        
        Args:
            config: 引擎配置
        """
        self.config = config or {}
        
        # 核心组件
        self.query_generator: Optional[DeepSeekR1QueryGenerator] = None
        self.vector_search_tool: Optional[EnhancedVectorSearchTool] = None
        self.multipath_search_tool: Optional[MultipathVectorSearchTool] = None
        self.field_manager: FieldCategoryManager = get_field_manager()
        
        # 性能配置
        self.max_concurrent_searches = self.config.get("max_concurrent_searches", 5)
        self.default_top_k = self.config.get("default_top_k", 50)
        self.search_timeout = self.config.get("search_timeout", 30.0)
        
        # 缓存配置
        self.enable_cache = self.config.get("enable_cache", True)
        self.cache_ttl = self.config.get("cache_ttl", 3600)  # 1小时
        self._query_cache: Dict[str, Tuple[Any, datetime]] = {}
        self._result_cache: Dict[str, Tuple[RetrievalResult, datetime]] = {}
        
        # 搜索策略配置
        self.search_strategies = self.config.get("search_strategies", {
            "enhanced": True,  # 使用增强搜索
            "multipath": True,  # 使用多路径搜索
            "fallback": True   # 启用降级策略
        })
        
        logger.info("异步文档召回引擎初始化完成")
    
    async def initialize(self) -> bool:
        """
        初始化引擎组件
        
        Returns:
            初始化是否成功
        """
        try:
            # 初始化查询生成器
            self.query_generator = DeepSeekR1QueryGenerator()
            await self.query_generator.initialize()
            
            # 初始化向量搜索工具
            if self.search_strategies.get("enhanced", True):
                self.vector_search_tool = EnhancedVectorSearchTool()
                await self.vector_search_tool.initialize()
            
            if self.search_strategies.get("multipath", True):
                self.multipath_search_tool = MultipathVectorSearchTool()
                await self.multipath_search_tool.initialize()
            
            logger.info("异步召回引擎组件初始化完成")
            return True
            
        except Exception as e:
            logger.error(f"初始化异步召回引擎失败: {e}")
            return False
    
    async def retrieve_documents(self, request: RetrievalRequest) -> RetrievalResult:
        """
        执行文档召回
        
        Args:
            request: 召回请求
            
        Returns:
            召回结果
        """
        start_time = datetime.now()
        
        try:
            # 检查缓存
            if self.enable_cache:
                cached_result = self._get_cached_result(request)
                if cached_result:
                    logger.info(f"命中缓存: {request.stock_code} - {request.field_category}")
                    cached_result.cache_hit = True
                    return cached_result
            
            logger.info(f"开始文档召回: {request.stock_code} - {request.field_category} - {len(request.target_fields)}个字段")
            
            # 1. 生成查询策略
            query_result = await self._generate_queries(request)
            
            # 2. 执行并行搜索
            search_results = await self._execute_parallel_searches(query_result, request)
            
            # 3. 聚合和去重
            aggregated_documents = self._aggregate_search_results(search_results)
            
            # 4. 按字段组分组
            grouped_documents = self._group_documents_by_fields(aggregated_documents, query_result)
            
            # 5. 构建结果
            processing_time = (datetime.now() - start_time).total_seconds()
            
            result = RetrievalResult(
                retrieved_documents=aggregated_documents,
                field_groups=grouped_documents,
                query_generation_metadata=query_result.metadata,
                retrieval_statistics=self._calculate_statistics(search_results, aggregated_documents),
                processing_time=processing_time
            )
            
            # 缓存结果
            if self.enable_cache:
                self._cache_result(request, result)
            
            logger.info(f"文档召回完成: 耗时{processing_time:.2f}s, 召回{len(aggregated_documents)}个文档")
            return result
            
        except Exception as e:
            logger.error(f"文档召回失败: {e}")
            # 返回空结果
            processing_time = (datetime.now() - start_time).total_seconds()
            return RetrievalResult(
                retrieved_documents=[],
                field_groups={},
                query_generation_metadata={"error": str(e)},
                retrieval_statistics={"error": True},
                processing_time=processing_time
            )
    
    async def _generate_queries(self, request: RetrievalRequest):
        """生成查询策略"""
        try:
            # 检查查询缓存
            query_cache_key = f"{request.field_category}:{','.join(sorted(request.target_fields))}"
            if self.enable_cache and query_cache_key in self._query_cache:
                cached_query, cache_time = self._query_cache[query_cache_key]
                if datetime.now() - cache_time < timedelta(seconds=self.cache_ttl):
                    logger.info(f"命中查询生成缓存: {query_cache_key}")
                    return cached_query
            
            # 生成新查询
            query_request = QueryGenerationRequest(
                field_category=request.field_category,
                target_fields=request.target_fields,
                stock_code=request.stock_code,
                context_info=request.context_info
            )
            
            result = await self.query_generator.process(query_request)
            
            if not result.success:
                raise Exception(f"查询生成失败: {result.error_message}")
            
            query_result = result.metadata.get("query_result")
            
            # 缓存查询结果
            if self.enable_cache:
                self._query_cache[query_cache_key] = (query_result, datetime.now())
            
            return query_result
            
        except Exception as e:
            logger.error(f"查询生成失败: {e}")
            # 返回降级查询
            return self._create_fallback_queries(request)
    
    async def _execute_parallel_searches(self, query_result, request: RetrievalRequest) -> Dict[str, List[Dict[str, Any]]]:
        """执行并行搜索"""
        search_tasks = []
        search_results = {}
        
        # 为每个查询组创建搜索任务
        for group_name, query_text in query_result.recall_queries.items():
            # 增强搜索任务
            if self.search_strategies.get("enhanced", True) and self.vector_search_tool:
                task = self._create_enhanced_search_task(group_name, query_text, request)
                search_tasks.append(("enhanced", group_name, task))
            
            # 多路径搜索任务
            if self.search_strategies.get("multipath", True) and self.multipath_search_tool:
                task = self._create_multipath_search_task(group_name, query_text, request)
                search_tasks.append(("multipath", group_name, task))
        
        # 执行并行搜索
        if search_tasks:
            try:
                # 使用信号量控制并发
                semaphore = asyncio.Semaphore(self.max_concurrent_searches)
                
                async def bounded_search(search_type, group_name, task):
                    async with semaphore:
                        try:
                            return await asyncio.wait_for(task, timeout=self.search_timeout)
                        except asyncio.TimeoutError:
                            logger.warning(f"搜索超时: {search_type} - {group_name}")
                            return []
                        except Exception as e:
                            logger.error(f"搜索失败: {search_type} - {group_name} - {e}")
                            return []
                
                # 执行所有搜索任务
                bounded_tasks = [bounded_search(st, gn, task) for st, gn, task in search_tasks]
                results = await asyncio.gather(*bounded_tasks, return_exceptions=True)
                
                # 整理结果
                for i, (search_type, group_name, _) in enumerate(search_tasks):
                    result = results[i]
                    if isinstance(result, Exception):
                        logger.error(f"搜索异常: {search_type} - {group_name} - {result}")
                        result = []
                    
                    result_key = f"{search_type}_{group_name}"
                    search_results[result_key] = result if isinstance(result, list) else []
                
            except Exception as e:
                logger.error(f"并行搜索执行失败: {e}")
        
        return search_results
    
    async def _create_enhanced_search_task(self, group_name: str, query_text: str, request: RetrievalRequest):
        """创建增强搜索任务"""
        try:
            search_params = {
                "stock_code": request.stock_code,
                "query": query_text,
                "top_k": request.retrieval_params.get("top_k", self.default_top_k),
                "search_type": "hybrid",
                "include_metadata": True
            }
            
            # 调用增强搜索工具
            result = await self.vector_search_tool.search(search_params)
            
            if result and "documents" in result:
                return result["documents"]
            return []
            
        except Exception as e:
            logger.error(f"增强搜索任务失败: {group_name} - {e}")
            return []
    
    async def _create_multipath_search_task(self, group_name: str, query_text: str, request: RetrievalRequest):
        """创建多路径搜索任务"""
        try:
            search_params = {
                "stock_code": request.stock_code,
                "query": query_text,
                "paths": ["semantic", "keyword", "hybrid"],
                "top_k_per_path": request.retrieval_params.get("top_k_per_path", 20),
                "aggregate_method": "weighted_merge"
            }
            
            # 调用多路径搜索工具
            result = await self.multipath_search_tool.search(search_params)
            
            if result and "aggregated_results" in result:
                return result["aggregated_results"]
            return []
            
        except Exception as e:
            logger.error(f"多路径搜索任务失败: {group_name} - {e}")
            return []
    
    def _aggregate_search_results(self, search_results: Dict[str, List[Dict[str, Any]]]) -> List[Dict[str, Any]]:
        """聚合搜索结果"""
        try:
            # 合并所有搜索结果
            all_documents = []
            seen_ids = set()
            
            for result_key, documents in search_results.items():
                for doc in documents:
                    doc_id = doc.get("id") or doc.get("document_id") or str(hash(doc.get("content", "")))
                    
                    if doc_id not in seen_ids:
                        # 添加搜索来源信息
                        doc["search_source"] = result_key
                        doc["retrieval_score"] = doc.get("score", 0.0)
                        all_documents.append(doc)
                        seen_ids.add(doc_id)
            
            # 按相关性分数排序
            all_documents.sort(key=lambda x: x.get("retrieval_score", 0.0), reverse=True)
            
            logger.info(f"聚合搜索结果: {len(all_documents)} 个唯一文档")
            return all_documents
            
        except Exception as e:
            logger.error(f"搜索结果聚合失败: {e}")
            return []
    
    def _group_documents_by_fields(self, documents: List[Dict[str, Any]], query_result) -> Dict[str, List[Dict[str, Any]]]:
        """按字段组分组文档"""
        try:
            grouped = {}
            
            # 获取字段分组信息
            field_grouping = query_result.field_grouping
            
            for group_name, fields in field_grouping.items():
                group_docs = []
                
                # 为每个文档计算与该字段组的相关性
                for doc in documents:
                    relevance_score = self._calculate_field_group_relevance(doc, fields)
                    
                    if relevance_score > 0.1:  # 相关性阈值
                        doc_copy = doc.copy()
                        doc_copy["field_group_relevance"] = relevance_score
                        doc_copy["target_fields"] = fields
                        group_docs.append(doc_copy)
                
                # 按字段组相关性排序
                group_docs.sort(key=lambda x: x.get("field_group_relevance", 0.0), reverse=True)
                grouped[group_name] = group_docs
            
            return grouped
            
        except Exception as e:
            logger.error(f"文档分组失败: {e}")
            return {}
    
    def _calculate_field_group_relevance(self, document: Dict[str, Any], fields: List[str]) -> float:
        """计算文档与字段组的相关性"""
        try:
            content = document.get("content", "").lower()
            relevance_score = 0.0
            
            for field in fields:
                # 获取字段关键词
                keywords = self.field_manager.get_field_keywords(field)
                field_score = 0.0
                
                for keyword in keywords:
                    if keyword.lower() in content:
                        field_score += 1.0
                
                # 归一化字段分数
                if keywords:
                    field_score /= len(keywords)
                
                relevance_score += field_score
            
            # 归一化总分数
            if fields:
                relevance_score /= len(fields)
            
            return min(1.0, relevance_score)
            
        except Exception as e:
            logger.error(f"计算字段组相关性失败: {e}")
            return 0.0
    
    def _calculate_statistics(self, search_results: Dict[str, List[Dict[str, Any]]], 
                            aggregated_documents: List[Dict[str, Any]]) -> Dict[str, Any]:
        """计算召回统计信息"""
        try:
            stats = {
                "total_searches": len(search_results),
                "total_raw_documents": sum(len(docs) for docs in search_results.values()),
                "total_unique_documents": len(aggregated_documents),
                "deduplication_ratio": 0.0,
                "search_breakdown": {}
            }
            
            # 计算去重比例
            if stats["total_raw_documents"] > 0:
                stats["deduplication_ratio"] = 1.0 - (stats["total_unique_documents"] / stats["total_raw_documents"])
            
            # 详细搜索结果分解
            for result_key, documents in search_results.items():
                stats["search_breakdown"][result_key] = {
                    "document_count": len(documents),
                    "avg_score": sum(doc.get("score", 0.0) for doc in documents) / len(documents) if documents else 0.0
                }
            
            return stats
            
        except Exception as e:
            logger.error(f"统计信息计算失败: {e}")
            return {"error": str(e)}
    
    def _create_fallback_queries(self, request: RetrievalRequest):
        """创建降级查询"""
        logger.info("使用降级查询策略")
        
        from services.ai_models.deepseek_r1_query_generator import QueryGenerationResult
        
        if request.field_category == "financial_stock":
            return QueryGenerationResult(
                recall_queries={
                    "financial_data": f"{request.stock_code} 供股 募资 股本 净资产",
                    "fund_usage": f"{request.stock_code} 资金用途 投资 业务发展"
                },
                prompt_templates={
                    "financial_data": "提取财务和股本相关信息",
                    "fund_usage": "提取资金用途相关信息"
                },
                field_grouping={
                    "financial_data": [f for f in request.target_fields if any(kw in f for kw in ["股本", "募资", "净资产"])],
                    "fund_usage": [f for f in request.target_fields if "用途" in f]
                },
                metadata={"fallback": True}
            )
        else:
            return QueryGenerationResult(
                recall_queries={
                    "process_timeline": f"{request.stock_code} 供股 时间 批准 寄发",
                    "acceptance_result": f"{request.stock_code} 供股结果 接纳 认购"
                },
                prompt_templates={
                    "process_timeline": "提取流程时间节点信息",
                    "acceptance_result": "提取接纳结果信息"
                },
                field_grouping={
                    "process_timeline": [f for f in request.target_fields if "日期" in f],
                    "acceptance_result": [f for f in request.target_fields if any(kw in f for kw in ["接纳", "认购"])]
                },
                metadata={"fallback": True}
            )
    
    def _get_cached_result(self, request: RetrievalRequest) -> Optional[RetrievalResult]:
        """获取缓存结果"""
        try:
            cache_key = self._generate_cache_key(request)
            if cache_key in self._result_cache:
                cached_result, cache_time = self._result_cache[cache_key]
                if datetime.now() - cache_time < timedelta(seconds=self.cache_ttl):
                    return cached_result
            return None
        except Exception:
            return None
    
    def _cache_result(self, request: RetrievalRequest, result: RetrievalResult):
        """缓存结果"""
        try:
            cache_key = self._generate_cache_key(request)
            self._result_cache[cache_key] = (result, datetime.now())
            
            # 清理过期缓存
            self._cleanup_expired_cache()
        except Exception as e:
            logger.warning(f"缓存结果失败: {e}")
    
    def _generate_cache_key(self, request: RetrievalRequest) -> str:
        """生成缓存键"""
        key_components = [
            request.stock_code,
            request.field_category,
            ",".join(sorted(request.target_fields)),
            str(hash(json.dumps(request.retrieval_params, sort_keys=True)))
        ]
        return ":".join(key_components)
    
    def _cleanup_expired_cache(self):
        """清理过期缓存"""
        try:
            current_time = datetime.now()
            ttl_delta = timedelta(seconds=self.cache_ttl)
            
            # 清理结果缓存
            expired_keys = [
                key for key, (_, cache_time) in self._result_cache.items()
                if current_time - cache_time > ttl_delta
            ]
            for key in expired_keys:
                del self._result_cache[key]
            
            # 清理查询缓存
            expired_query_keys = [
                key for key, (_, cache_time) in self._query_cache.items()
                if current_time - cache_time > ttl_delta
            ]
            for key in expired_query_keys:
                del self._query_cache[key]
                
        except Exception as e:
            logger.warning(f"清理过期缓存失败: {e}")
    
    async def close(self):
        """清理资源"""
        try:
            if self.query_generator:
                await self.query_generator.close()
            
            if self.vector_search_tool:
                await self.vector_search_tool.close()
            
            if self.multipath_search_tool:
                await self.multipath_search_tool.close()
            
            # 清理缓存
            self._result_cache.clear()
            self._query_cache.clear()
            
            logger.info("异步召回引擎资源清理完成")
        except Exception as e:
            logger.error(f"清理异步召回引擎资源失败: {e}")


# 便捷函数
async def retrieve_documents_for_fields(stock_code: str, field_category: str, 
                                       target_fields: List[str],
                                       retrieval_params: Dict[str, Any] = None) -> RetrievalResult:
    """
    便捷函数：为指定字段执行文档召回
    
    Args:
        stock_code: 股票代码
        field_category: 字段分类
        target_fields: 目标字段列表
        retrieval_params: 召回参数
        
    Returns:
        召回结果
    """
    engine = AsyncRetrievalEngine()
    try:
        await engine.initialize()
        
        request = RetrievalRequest(
            stock_code=stock_code,
            field_category=field_category,
            target_fields=target_fields,
            retrieval_params=retrieval_params or {}
        )
        
        return await engine.retrieve_documents(request)
    finally:
        await engine.close()


async def retrieve_financial_documents(stock_code: str, target_fields: List[str]) -> RetrievalResult:
    """
    便捷函数：召回财务相关文档
    
    Args:
        stock_code: 股票代码
        target_fields: 目标字段列表
        
    Returns:
        召回结果
    """
    return await retrieve_documents_for_fields(stock_code, "financial_stock", target_fields)


async def retrieve_process_documents(stock_code: str, target_fields: List[str]) -> RetrievalResult:
    """
    便捷函数：召回流程相关文档
    
    Args:
        stock_code: 股票代码
        target_fields: 目标字段列表
        
    Returns:
        召回结果
    """
    return await retrieve_documents_for_fields(stock_code, "process_result", target_fields)