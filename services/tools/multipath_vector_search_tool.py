#!/usr/bin/env python3
"""
多路径向量搜索工具

解决单一搜索路径导致的召回相关度低、信息覆盖不足的问题。
通过多策略查询生成、并行搜索路径、自适应参数调整和智能结果融合，
显著提升向量搜索的质量和覆盖率。

核心特性：
1. 多策略查询生成：同义词扩展、关键词拆分、业务场景映射
2. 并行搜索路径：语义搜索、关键词匹配、时间序列、宽松相关
3. 自适应调整：动态阈值、时间范围、候选数量
4. 智能融合：去重、加权、多样性保证、重排优化

作者: HKEX分析团队
版本: 1.0.0
"""

import asyncio
import logging
from dataclasses import dataclass
from datetime import datetime
from typing import Dict, List, Any

from .enhanced_vector_search_tool import EnhancedVectorSearchTool, EnhancedSearchResult

logger = logging.getLogger(__name__)


@dataclass
class MultipathSearchConfig:
    """多路径搜索配置"""
    # 查询扩展配置
    enable_synonym_expansion: bool = True
    enable_keyword_splitting: bool = True
    enable_business_context: bool = True

    # 搜索路径配置
    strict_semantic_weight: float = 0.4  # 严格语义搜索权重
    loose_semantic_weight: float = 0.3  # 宽松语义搜索权重
    keyword_match_weight: float = 0.2  # 关键词匹配权重
    temporal_search_weight: float = 0.1  # 时间序列搜索权重

    # 自适应调整配置
    min_results_threshold: int = 5  # 最小结果数量阈值
    adaptive_score_reduction: float = 0.1  # 自适应分数阈值降低
    adaptive_time_extension: int = 6  # 自适应时间范围扩展（月）

    # 融合配置
    diversity_factor: float = 0.2  # 多样性因子
    max_same_type_ratio: float = 0.6  # 同类型文档最大占比


class MultipathVectorSearchTool:
    """
    多路径向量搜索工具
    
    通过多种搜索策略并行执行，智能融合结果，
    解决单一搜索路径导致的召回不足问题。
    """

    def __init__(self, config: MultipathSearchConfig = None):
        """
        初始化多路径搜索工具
        
        Args:
            config: 搜索配置，None时使用默认配置
        """
        self.config = config or MultipathSearchConfig()
        self.enhanced_tool = EnhancedVectorSearchTool()

        # 业务术语映射表
        self.business_synonyms = {"供股": ["有效接纳份数", "有效申請份數", "股份发行"],
                                  "配股": ["配售股份数", "配售前已发行股本", "募资总额"],
                                  "财务": ["资产负债表", "现金流状况", "盈利"],
                                  "公告": ["通告", "通知", "声明"],
                                  "权益": ["股东权益", "所有者权益", "净资产"],
                                  "盈利": ["利润", "收益", "净利"],
                                  "负债": ["债务", "欠款", "借款"],
                                  "现金流": ["现金流量", "经营活动现金流", "投资活动现金流"]}

        logger.info("多路径向量搜索工具初始化完成")

    async def multipath_search(self, query: str, stock_code: str = None, document_types: List[str] = None,
                               date_range_months: int = 6, target_results: int = 20, enable_rerank: bool = True) -> \
    List[EnhancedSearchResult]:
        """
        执行多路径搜索
        
        Args:
            query: 原始查询文本
            stock_code: 股票代码
            document_types: 文档类型过滤
            date_range_months: 初始时间范围（月）
            target_results: 目标结果数量
            enable_rerank: 是否启用重排
            
        Returns:
            融合后的搜索结果列表
        """
        try:
            logger.info(f"开始多路径搜索: '{query}' (股票={stock_code}, 目标结果={target_results})")

            # 1. 生成多策略查询
            expanded_queries = self._generate_expanded_queries(query, stock_code)
            logger.info(f"生成{len(expanded_queries)}个扩展查询")

            # 2. 并行执行多路径搜索
            search_results = await self._execute_parallel_searches(expanded_queries, stock_code, document_types,
                date_range_months)

            # 3. 自适应调整（如果结果不足）
            if len(search_results) < self.config.min_results_threshold:
                logger.info(f"结果数量不足({len(search_results)})，启用自适应调整")
                adaptive_results = await self._adaptive_search_adjustment(expanded_queries, stock_code, document_types,
                    date_range_months)
                search_results.extend(adaptive_results)

            # 4. 智能结果融合
            fused_results = self._intelligent_result_fusion(search_results, target_results)

            # 5. 最终重排（可选）
            if enable_rerank and len(fused_results) > 3:
                final_results = await self._final_reranking(query, fused_results)
            else:
                final_results = fused_results

            logger.info(f"多路径搜索完成: 最终{len(final_results)}个结果")
            return final_results[:target_results]

        except Exception as e:
            logger.error(f"多路径搜索失败: {e}")
            # 降级到普通增强搜索
            return await self._fallback_search(query, stock_code, document_types, target_results)

    def _generate_expanded_queries(self, query: str, stock_code: str = None) -> List[Dict[str, Any]]:
        """
        生成扩展查询列表
        
        Args:
            query: 原始查询
            stock_code: 股票代码
            
        Returns:
            扩展查询列表，每个包含query、type、weight等信息
        """
        expanded_queries = [
            {"query": query, "type": "original", "weight": 1.0, "search_params": {"score_threshold": 0.3}}]

        # 1. 原始查询（最高权重）

        # 2. 同义词扩展
        if self.config.enable_synonym_expansion:
            synonym_queries = self._generate_synonym_queries(query)
            expanded_queries.extend(synonym_queries)

        # 3. 关键词拆分
        if self.config.enable_keyword_splitting:
            keyword_queries = self._generate_keyword_queries(query, stock_code)
            expanded_queries.extend(keyword_queries)

        # 4. 业务场景查询
        if self.config.enable_business_context:
            business_queries = self._generate_business_context_queries(query, stock_code)
            expanded_queries.extend(business_queries)

        return expanded_queries

    def _generate_synonym_queries(self, query: str) -> List[Dict[str, Any]]:
        """生成同义词扩展查询"""
        synonym_queries = []

        for term, synonyms in self.business_synonyms.items():
            if term in query:
                for synonym in synonyms:
                    new_query = query.replace(term, synonym)
                    synonym_queries.append({"query": new_query, "type": "synonym", "weight": 0.8,
                        "search_params": {"score_threshold": 0.25}})

        return synonym_queries[:3]  # 限制同义词查询数量

    def _generate_keyword_queries(self, query: str, stock_code: str = None) -> List[Dict[str, Any]]:
        """生成关键词拆分查询"""
        keyword_queries = []

        # 提取关键概念
        concepts = {"供股": ["供股价格", "供股比例", "有效申請份數", "有效接納份數"], }

        for business_type, related_concepts in concepts.items():
            if business_type in query:
                for concept in related_concepts:
                    concept_query = f"{stock_code} {concept}" if stock_code else concept
                    keyword_queries.append({"query": concept_query, "type": "keyword", "weight": 0.6,
                        "search_params": {"score_threshold": 0.2}})

        return keyword_queries[:4]  # 限制关键词查询数量

    def _generate_business_context_queries(self, query: str, stock_code: str = None) -> List[Dict[str, Any]]:
        """生成业务场景查询"""
        business_queries = []

        # 业务场景模板
        context_templates = {
            "配股": ["配售股份数", "配售前已发行股本", "配售后已发行股本", "占现有股本比例", "占扩大后股本比例",
                "每股面值", "募资总额", "募资净额", "配售佣金率", "协议日收市价", "前5日均价", "相对5日均价折让",
                "配股结构", "配股比例", "募资金额", "配售协议日期", "完成最迟日期", "上市批准", "终止条款",
                "承配人数", "承配人性质", "配售方式", "配售结果", "完成情况"],
            "供股": ["供股前每股净资产", "供股后每股净资产", "每股净资产摊薄额", "控股股东参与比例", "改前每手股数",
                "改后每手股数", "董事会批准日期", "股东大会批准日期", "招股章程寄发日期", "权证/股证寄发日期",
                "股权登记日", "有效接纳份数", "有效接纳股份数（股）", "有效接纳占比", "未获认购股份数（股）", '未认购占比',
                "未认购处理方式"], "财务": ["资产负债表", "现金流状况", "盈利能力分析"]}

        for context_type, templates in context_templates.items():
            # 智能匹配业务场景
            should_use_context = False

            if context_type == "配股":
                # 配股相关的关键词
                if any(keyword in query for keyword in ["配股", "配售", "placement", "placing"]):
                    should_use_context = True
            elif context_type == "供股":
                # 供股相关的关键词
                if any(keyword in query for keyword in ["供股", "rights", "认购", "认股"]):
                    should_use_context = True
            elif context_type == "财务":
                # 财务相关的关键词
                if any(keyword in query for keyword in ["财务", "资产", "负债", "现金流", "盈利"]):
                    should_use_context = True

            if should_use_context:
                for template in templates:
                    context_query = f"{stock_code} {template}" if stock_code else template
                    business_queries.append({"query": context_query, "type": "business_context", "weight": 0.7,
                        "search_params": {"score_threshold": 0.15}})

        return business_queries[:3]  # 限制业务查询数量

    async def _execute_parallel_searches(self, expanded_queries: List[Dict[str, Any]], stock_code: str,
                                         document_types: List[str], date_range_months: int) -> List[
        EnhancedSearchResult]:
        """
        并行执行多路径搜索
        
        Args:
            expanded_queries: 扩展查询列表
            stock_code: 股票代码
            document_types: 文档类型
            date_range_months: 时间范围
            
        Returns:
            所有路径的搜索结果
        """
        # 创建搜索任务
        search_tasks = []

        for query_info in expanded_queries:
            task = self._execute_single_search_path(query_info, stock_code, document_types, date_range_months)
            search_tasks.append(task)

        # 并行执行搜索
        search_results_lists = await asyncio.gather(*search_tasks, return_exceptions=True)

        # 合并结果并添加路径信息
        all_results = []
        for i, results in enumerate(search_results_lists):
            if isinstance(results, Exception):
                logger.warning(f"搜索路径{i}失败: {results}")
                continue

            if isinstance(results, list):
                query_info = expanded_queries[i]
                for result in results:
                    # 添加路径信息到metadata
                    result.metadata["search_path"] = query_info["type"]
                    result.metadata["path_weight"] = query_info["weight"]
                    all_results.append(result)

        return all_results

    async def _execute_single_search_path(self, query_info: Dict[str, Any], stock_code: str, document_types: List[str],
                                          date_range_months: int) -> List[EnhancedSearchResult]:
        """
        执行单个搜索路径
        
        Args:
            query_info: 查询信息（包含query、type、weight、search_params）
            stock_code: 股票代码
            document_types: 文档类型
            date_range_months: 时间范围
            
        Returns:
            该路径的搜索结果
        """
        try:
            search_params = query_info.get("search_params", {})

            # 根据搜索类型调整参数
            if query_info["type"] == "original":
                # 原始查询：高精度
                top_k = 500
                score_threshold = search_params.get("score_threshold", 0.3)
            elif query_info["type"] == "synonym":
                # 同义词查询：中等精度
                top_k = 500
                score_threshold = search_params.get("score_threshold", 0.25)
            elif query_info["type"] == "keyword":
                # 关键词查询：较低阈值，更多结果
                top_k = 500
                score_threshold = search_params.get("score_threshold", 0.2)
            else:
                # 业务场景查询：宽松阈值
                top_k = 500
                score_threshold = search_params.get("score_threshold", 0.15)

            # 执行搜索
            results = await self.enhanced_tool.enhanced_search_with_rerank(query=query_info["query"],
                stock_code=stock_code, document_types=document_types, date_range_months=date_range_months, top_k=top_k,
                score_threshold=score_threshold, enable_rerank=True  # 每个路径都启用重排
            )

            logger.debug(f"搜索路径'{query_info['type']}'返回{len(results)}个结果")
            return results

        except Exception as e:
            logger.error(f"执行搜索路径失败: {e}")
            return []

    async def _adaptive_search_adjustment(self, expanded_queries: List[Dict[str, Any]], stock_code: str,
                                          document_types: List[str], initial_date_range: int) -> List[
        EnhancedSearchResult]:
        """
        自适应搜索调整
        
        当初始搜索结果不足时，自动调整参数重新搜索
        
        Args:
            expanded_queries: 扩展查询列表
            stock_code: 股票代码  
            document_types: 文档类型
            initial_date_range: 初始时间范围
            
        Returns:
            自适应调整后的补充结果
        """
        logger.info("执行自适应搜索调整")

        # 调整策略：降低分数阈值，扩大时间范围
        adjusted_queries = []

        for query_info in expanded_queries[:3]:  # 只对前3个重要查询进行调整
            adjusted_query = query_info.copy()

            # 降低分数阈值
            original_threshold = adjusted_query.get("search_params", {}).get("score_threshold", 0.3)
            new_threshold = max(0.1, original_threshold - self.config.adaptive_score_reduction)

            adjusted_query["search_params"] = {"score_threshold": new_threshold}
            adjusted_query["type"] = f"{query_info['type']}_adaptive"
            adjusted_query["weight"] = query_info["weight"] * 0.8  # 降低权重

            adjusted_queries.append(adjusted_query)

        # 扩大时间范围
        extended_date_range = initial_date_range + self.config.adaptive_time_extension

        # 执行调整后的搜索
        adaptive_results = await self._execute_parallel_searches(adjusted_queries, stock_code, document_types,
            extended_date_range)

        logger.info(f"自适应调整获得{len(adaptive_results)}个补充结果")
        return adaptive_results

    def _intelligent_result_fusion(self, search_results: List[EnhancedSearchResult], target_results: int) -> List[
        EnhancedSearchResult]:
        """
        智能结果融合
        
        Args:
            search_results: 所有路径的搜索结果
            target_results: 目标结果数量
            
        Returns:
            融合后的结果列表
        """
        if not search_results:
            return []

        logger.info(f"开始融合{len(search_results)}个搜索结果")

        # 1. 去重（基于doc_id + chunk_id）
        unique_results = self._deduplicate_results(search_results)
        logger.info(f"去重后剩余{len(unique_results)}个结果")

        # 2. 计算融合分数
        scored_results = self._calculate_fusion_scores(unique_results)

        # 3. 应用多样性过滤
        diverse_results = self._apply_diversity_filter(scored_results, target_results)

        # 4. 最终排序
        diverse_results.sort(key=lambda x: x.final_score, reverse=True)

        logger.info(f"融合完成，返回{len(diverse_results)}个结果")
        return diverse_results

    def _deduplicate_results(self, results: List[EnhancedSearchResult]) -> List[EnhancedSearchResult]:
        """基于文档ID和内容相似度去重"""
        unique_map = {}

        for result in results:
            # 生成唯一标识
            doc_id = result.metadata.get("doc_id", "unknown")
            chunk_id = result.id
            unique_key = f"{doc_id}_{chunk_id}"

            if unique_key not in unique_map:
                unique_map[unique_key] = result
            else:
                # 如果重复，保留分数更高的
                existing = unique_map[unique_key]
                if result.final_score and existing.final_score:
                    if result.final_score > existing.final_score:
                        unique_map[unique_key] = result
                elif result.score > existing.score:
                    unique_map[unique_key] = result

        return list(unique_map.values())

    def _calculate_fusion_scores(self, results: List[EnhancedSearchResult]) -> List[EnhancedSearchResult]:
        """计算融合分数"""
        for result in results:
            # 获取路径权重
            path_weight = result.metadata.get("path_weight", 1.0)

            # 基础分数（重排分数优于相似度分数）
            base_score = result.final_score if result.final_score else result.score

            # 路径加权
            weighted_score = base_score * path_weight

            # 时间新鲜度加权
            recency_bonus = self._calculate_recency_bonus(result.metadata)

            # 文档质量加权
            quality_bonus = self._calculate_quality_bonus(result.metadata)

            # 计算最终融合分数
            result.final_score = weighted_score + recency_bonus + quality_bonus

            # 确保分数在合理范围内
            result.final_score = max(0.0, min(1.0, result.final_score))

        return results

    def _calculate_recency_bonus(self, metadata: Dict[str, Any]) -> float:
        """计算时间新鲜度加分"""
        try:
            publish_date = metadata.get("publish_date")
            if not publish_date:
                return 0.0

            if isinstance(publish_date, str):
                pub_date = datetime.fromisoformat(publish_date).date()
            else:
                pub_date = publish_date

            days_ago = (datetime.now().date() - pub_date).days

            if days_ago <= 30:
                return 0.1
            elif days_ago <= 90:
                return 0.05
            else:
                return 0.0

        except Exception:
            return 0.0

    def _calculate_quality_bonus(self, metadata: Dict[str, Any]) -> float:
        """计算文档质量加分"""
        try:
            # 文档类型权重
            doc_type = metadata.get("document_type", "")
            type_bonus = 0.0

            if "供股" in doc_type or "rights" in doc_type.lower():
                type_bonus = 0.08
            elif "公告" in doc_type or "announcement" in doc_type.lower():
                type_bonus = 0.05

            # 重要性分数加分
            importance_score = metadata.get("importance_score", 0.5)
            importance_bonus = (importance_score - 0.5) * 0.1

            return type_bonus + importance_bonus

        except Exception:
            return 0.0

    def _apply_diversity_filter(self, results: List[EnhancedSearchResult], target_results: int) -> List[
        EnhancedSearchResult]:
        """应用多样性过滤，避免单一类型文档占主导"""
        if len(results) <= target_results:
            return results

        # 按文档类型分组
        type_groups = {}
        for result in results:
            doc_type = result.metadata.get("document_type", "未知")
            if doc_type not in type_groups:
                type_groups[doc_type] = []
            type_groups[doc_type].append(result)

        # 计算每个类型的最大允许数量
        max_per_type = int(target_results * self.config.max_same_type_ratio)

        # 多样性选择
        diverse_results = []
        remaining_slots = target_results

        # 首先从每个类型选择最佳结果
        for doc_type, group_results in type_groups.items():
            group_results.sort(key=lambda x: x.final_score, reverse=True)
            take_count = min(len(group_results), max_per_type, remaining_slots)
            diverse_results.extend(group_results[:take_count])
            remaining_slots -= take_count

            if remaining_slots <= 0:
                break

        # 如果还有剩余槽位，按分数填充
        if remaining_slots > 0:
            remaining_results = [r for r in results if r not in diverse_results]
            remaining_results.sort(key=lambda x: x.final_score, reverse=True)
            diverse_results.extend(remaining_results[:remaining_slots])

        return diverse_results

    async def _final_reranking(self, original_query: str, fused_results: List[EnhancedSearchResult]) -> List[
        EnhancedSearchResult]:
        """
        最终重排优化
        
        Args:
            original_query: 原始查询
            fused_results: 融合后的结果
            
        Returns:
            重排后的最终结果
        """
        try:
            # 使用增强工具的重排功能
            reranked = await self.enhanced_tool._perform_reranking(original_query, fused_results)

            # 重新计算最终分数（融合重排分数）
            for result in reranked:
                if result.rerank_score is not None:
                    # 融合重排分数和之前的融合分数
                    result.final_score = (result.rerank_score * 0.7 + result.final_score * 0.3)

            logger.info("最终重排完成")
            return reranked

        except Exception as e:
            logger.error(f"最终重排失败: {e}")
            return fused_results

    async def _fallback_search(self, query: str, stock_code: str, document_types: List[str], target_results: int) -> \
    List[EnhancedSearchResult]:
        """
        降级搜索（当多路径搜索失败时使用）
        
        Args:
            query: 查询文本
            stock_code: 股票代码
            document_types: 文档类型
            target_results: 目标结果数量
            
        Returns:
            降级搜索结果
        """
        try:
            logger.info("执行降级搜索")
            return await self.enhanced_tool.enhanced_search_with_rerank(query=query, stock_code=stock_code,
                document_types=document_types, top_k=target_results, score_threshold=0.2,  # 使用较低阈值确保有结果
                enable_rerank=True)
        except Exception as e:
            logger.error(f"降级搜索也失败: {e}")
            return []

    async def compare_search_methods(self, test_queries: List[str], stock_code: str = None) -> Dict[str, Any]:
        """
        对比多路径搜索与传统搜索的效果
        
        Args:
            test_queries: 测试查询列表
            stock_code: 股票代码
            
        Returns:
            对比分析结果
        """
        comparison_results = []

        for query in test_queries:
            try:
                # 传统单路径搜索
                traditional_results = await self.enhanced_tool.enhanced_search_with_rerank(query=query,
                    stock_code=stock_code, top_k=20)

                # 多路径搜索
                multipath_results = await self.multipath_search(query=query, stock_code=stock_code, target_results=20)

                # 分析差异
                analysis = self._analyze_search_differences(query, traditional_results, multipath_results)

                comparison_results.append(analysis)

            except Exception as e:
                logger.error(f"对比测试失败 (查询: {query}): {e}")
                comparison_results.append({"query": query, "error": str(e)})

        return {"individual_results": comparison_results,
            "summary": self._generate_comparison_summary(comparison_results)}

    def _analyze_search_differences(self, query: str, traditional: List[EnhancedSearchResult],
                                    multipath: List[EnhancedSearchResult]) -> Dict[str, Any]:
        """分析两种搜索方法的差异"""
        # 计算结果集合差异
        traditional_ids = {r.id for r in traditional}
        multipath_ids = {r.id for r in multipath}

        overlap = len(traditional_ids & multipath_ids)
        multipath_unique = len(multipath_ids - traditional_ids)
        traditional_unique = len(traditional_ids - multipath_ids)

        # 计算平均分数
        traditional_avg_score = sum(r.final_score or r.score for r in traditional) / max(len(traditional), 1)
        multipath_avg_score = sum(r.final_score or r.score for r in multipath) / max(len(multipath), 1)

        return {"query": query, "traditional_count": len(traditional), "multipath_count": len(multipath),
            "overlap_count": overlap, "multipath_unique": multipath_unique, "traditional_unique": traditional_unique,
            "traditional_avg_score": traditional_avg_score, "multipath_avg_score": multipath_avg_score,
            "score_improvement": multipath_avg_score - traditional_avg_score,
            "coverage_improvement": multipath_unique / max(len(traditional), 1)}

    def _generate_comparison_summary(self, comparison_results: List[Dict[str, Any]]) -> Dict[str, Any]:
        """生成对比分析汇总"""
        if not comparison_results:
            return {}

        valid_results = [r for r in comparison_results if "error" not in r]

        if not valid_results:
            return {"error": "所有对比测试都失败"}

        # 计算汇总统计
        avg_score_improvement = sum(r["score_improvement"] for r in valid_results) / len(valid_results)
        avg_coverage_improvement = sum(r["coverage_improvement"] for r in valid_results) / len(valid_results)
        total_unique_found = sum(r["multipath_unique"] for r in valid_results)

        return {"total_queries_tested": len(valid_results), "average_score_improvement": avg_score_improvement,
            "average_coverage_improvement": avg_coverage_improvement,
            "total_unique_documents_found": total_unique_found,
            "recommendation": self._generate_recommendation(avg_score_improvement, avg_coverage_improvement)}

    def _generate_recommendation(self, score_improvement: float, coverage_improvement: float) -> str:
        """基于对比结果生成建议"""
        if score_improvement > 0.05 and coverage_improvement > 0.2:
            return "多路径搜索显著优于传统搜索，建议全面启用"
        elif score_improvement > 0.02 or coverage_improvement > 0.1:
            return "多路径搜索有明显改进，建议在重要场景使用"
        elif score_improvement > -0.02 and coverage_improvement > 0.05:
            return "多路径搜索略有改进，可考虑选择性使用"
        else:
            return "多路径搜索改进有限，建议优化参数或保持传统方式"
