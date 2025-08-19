"""
多引擎结果聚合器

整合异步召回、重排、字段提取三个引擎的输出结果，
生成统一的最终分析结果，提供完整的数据质量评估。

作者: HKEX分析团队
版本: 1.0.0
"""

import logging
from typing import Dict, List, Any, Optional, Tuple
from dataclasses import dataclass
from datetime import datetime
import json

from .async_retrieval_engine import RetrievalResult
from .async_rerank_engine import RerankEngineResult
from .async_extraction_engine import ExtractionEngineResult
from config.field_categories.field_category_manager import get_field_manager, FieldCategoryManager

logger = logging.getLogger(__name__)


@dataclass
class AggregationRequest:
    """聚合请求"""
    retrieval_result: RetrievalResult  # 召回结果
    rerank_result: RerankEngineResult  # 重排结果
    extraction_result: ExtractionEngineResult  # 提取结果
    target_fields: List[str]  # 目标字段列表
    field_category: str  # 字段分类
    stock_code: str = ""  # 股票代码（可选）
    aggregation_params: Dict[str, Any] = None  # 聚合参数
    
    def __post_init__(self):
        if self.aggregation_params is None:
            self.aggregation_params = {}


@dataclass
class QualityMetrics:
    """数据质量指标"""
    overall_score: float  # 综合质量分数 (0.0-1.0)
    field_completeness: float  # 字段完整性
    extraction_confidence: float  # 提取置信度
    document_relevance: float  # 文档相关性
    data_consistency: float  # 数据一致性
    quality_issues: List[str]  # 质量问题列表
    quality_recommendations: List[str]  # 质量改进建议


@dataclass
class AggregatedResult:
    """聚合结果"""
    extracted_fields: Dict[str, str]  # 最终提取的字段值
    field_metadata: Dict[str, Dict[str, Any]]  # 字段元数据（置信度、来源等）
    document_evidence: List[Dict[str, Any]]  # 支持文档证据
    quality_metrics: QualityMetrics  # 数据质量指标
    processing_statistics: Dict[str, Any]  # 处理统计信息
    aggregation_metadata: Dict[str, Any]  # 聚合元数据
    total_processing_time: float  # 总处理耗时（秒）


class ResultAggregator:
    """
    多引擎结果聚合器
    
    整合召回、重排、提取三个引擎的结果，提供统一的数据输出。
    支持质量评估、一致性检查和智能降级处理。
    """
    
    def __init__(self, config: Dict[str, Any] = None):
        """
        初始化结果聚合器
        
        Args:
            config: 聚合器配置
        """
        self.config = config or {}
        
        # 质量控制配置
        self.quality_thresholds = self.config.get("quality_thresholds", {
            "min_overall_score": 0.6,
            "min_field_completeness": 0.7,
            "min_extraction_confidence": 0.5,
            "min_document_relevance": 0.4
        })
        
        # 聚合策略配置
        self.aggregation_strategies = self.config.get("aggregation_strategies", {
            "confidence_weighting": True,  # 置信度加权
            "source_diversification": True,  # 来源多样化
            "consistency_checking": True,  # 一致性检查
            "quality_filtering": True  # 质量过滤
        })
        
        # 字段管理器
        self.field_manager: FieldCategoryManager = get_field_manager()
        
        logger.info("多引擎结果聚合器初始化完成")
    
    async def aggregate_results(self, request: AggregationRequest) -> AggregatedResult:
        """
        聚合多引擎结果
        
        Args:
            request: 聚合请求
            
        Returns:
            聚合结果
        """
        start_time = datetime.now()
        
        try:
            logger.info(f"开始结果聚合: 字段分类={request.field_category}, "
                       f"目标字段数={len(request.target_fields)}")
            
            # 1. 预处理和验证输入数据
            validated_request = self._validate_and_preprocess(request)
            
            # 2. 字段值聚合和优化
            aggregated_fields = self._aggregate_field_values(validated_request)
            
            # 3. 构建字段元数据
            field_metadata = self._build_field_metadata(validated_request, aggregated_fields)
            
            # 4. 选择和排序支持文档
            document_evidence = self._select_supporting_documents(validated_request)
            
            # 5. 计算数据质量指标
            quality_metrics = self._calculate_quality_metrics(
                validated_request, aggregated_fields, field_metadata
            )
            
            # 6. 构建处理统计信息
            processing_stats = self._build_processing_statistics(validated_request)
            
            # 7. 构建聚合元数据
            aggregation_metadata = self._build_aggregation_metadata(validated_request, quality_metrics)
            
            # 8. 计算总耗时
            total_time = (datetime.now() - start_time).total_seconds()
            
            result = AggregatedResult(
                extracted_fields=aggregated_fields,
                field_metadata=field_metadata,
                document_evidence=document_evidence,
                quality_metrics=quality_metrics,
                processing_statistics=processing_stats,
                aggregation_metadata=aggregation_metadata,
                total_processing_time=total_time
            )
            
            logger.info(f"结果聚合完成: 耗时{total_time:.2f}s, "
                       f"质量分数{quality_metrics.overall_score:.2f}")
            
            return result
            
        except Exception as e:
            logger.error(f"结果聚合失败: {e}")
            # 返回降级结果
            total_time = (datetime.now() - start_time).total_seconds()
            return self._create_fallback_result(request, total_time, str(e))
    
    def _validate_and_preprocess(self, request: AggregationRequest) -> AggregationRequest:
        """
        验证和预处理聚合请求
        
        Args:
            request: 原始请求
            
        Returns:
            处理后的请求
        """
        try:
            # 验证必需的结果对象
            if not all([request.retrieval_result, request.rerank_result, request.extraction_result]):
                raise ValueError("缺少必需的引擎结果")
            
            # 验证目标字段
            if not request.target_fields:
                raise ValueError("目标字段列表为空")
            
            # 验证字段分类
            if request.field_category not in ["financial_stock", "process_result"]:
                raise ValueError(f"无效的字段分类: {request.field_category}")
            
            logger.info("聚合请求验证通过")
            return request
            
        except Exception as e:
            logger.error(f"聚合请求验证失败: {e}")
            raise
    
    def _aggregate_field_values(self, request: AggregationRequest) -> Dict[str, str]:
        """
        聚合字段值
        
        Args:
            request: 聚合请求
            
        Returns:
            聚合后的字段值字典
        """
        try:
            extraction_result = request.extraction_result
            aggregated_fields = {}
            
            # 基于提取结果进行聚合
            for field in request.target_fields:
                field_value = extraction_result.extracted_fields.get(field, "文档未提及")
                
                # 应用置信度加权策略
                if self.aggregation_strategies.get("confidence_weighting", True):
                    confidence = extraction_result.confidence_scores.get(field, 0.0)
                    if confidence < 0.3 and field_value != "文档未提及":
                        # 低置信度时尝试降级处理
                        fallback_value = self._get_fallback_field_value(field, request)
                        if fallback_value != "文档未提及":
                            field_value = fallback_value
                
                # 应用一致性检查
                if self.aggregation_strategies.get("consistency_checking", True):
                    validated_value = self._validate_field_consistency(field, field_value, request)
                    aggregated_fields[field] = validated_value
                else:
                    aggregated_fields[field] = field_value
            
            logger.info(f"字段值聚合完成: {len(aggregated_fields)}个字段")
            return aggregated_fields
            
        except Exception as e:
            logger.error(f"字段值聚合失败: {e}")
            # 降级：直接使用提取结果
            return {field: request.extraction_result.extracted_fields.get(field, "文档未提及") 
                   for field in request.target_fields}
    
    def _get_fallback_field_value(self, field: str, request: AggregationRequest) -> str:
        """
        获取字段降级值
        
        Args:
            field: 字段名
            request: 聚合请求
            
        Returns:
            降级字段值
        """
        try:
            # 从重排文档中查找
            reranked_docs = request.rerank_result.reranked_documents
            
            # 简单关键词匹配策略
            field_keywords = self.field_manager.get_field_keywords(field)
            if not field_keywords:
                field_keywords = [field]
            
            for doc in reranked_docs[:5]:  # 只检查前5个最相关文档
                content = doc.get('content', '').lower()
                
                for keyword in field_keywords:
                    if keyword.lower() in content:
                        # 尝试提取相关数值或文本
                        import re
                        pattern = f"{keyword}[：:]*\\s*([^\\n\\r，。；]+)"
                        match = re.search(pattern, content)
                        if match:
                            value = match.group(1).strip()
                            if len(value) > 0 and len(value) < 100:  # 合理长度
                                return value
            
            return "文档未提及"
            
        except Exception as e:
            logger.error(f"获取降级字段值失败: {field} - {e}")
            return "文档未提及"
    
    def _validate_field_consistency(self, field: str, value: str, request: AggregationRequest) -> str:
        """
        验证字段一致性
        
        Args:
            field: 字段名
            value: 字段值
            request: 聚合请求
            
        Returns:
            验证后的字段值
        """
        try:
            if value == "文档未提及":
                return value
            
            # 使用字段管理器进行验证
            validation_result = self.field_manager.validate_field(field, value)
            
            if validation_result.is_valid:
                return validation_result.validated_value
            else:
                logger.warning(f"字段一致性验证失败: {field} = {value} - {validation_result.error_message}")
                return value  # 保留原值但记录警告
                
        except Exception as e:
            logger.error(f"字段一致性验证失败: {field} - {e}")
            return value
    
    def _build_field_metadata(self, request: AggregationRequest, 
                            aggregated_fields: Dict[str, str]) -> Dict[str, Dict[str, Any]]:
        """
        构建字段元数据
        
        Args:
            request: 聚合请求
            aggregated_fields: 聚合字段值
            
        Returns:
            字段元数据字典
        """
        try:
            field_metadata = {}
            extraction_result = request.extraction_result
            
            for field, value in aggregated_fields.items():
                metadata = {
                    "extracted_value": value,
                    "confidence_score": extraction_result.confidence_scores.get(field, 0.0),
                    "is_extracted": value != "文档未提及",
                    "validation_status": "unknown",
                    "source_documents": extraction_result.source_documents.get(field, []),
                    "extraction_method": "ai_model"
                }
                
                # 添加验证信息
                if field in extraction_result.validation_results:
                    validation_result = extraction_result.validation_results[field]
                    metadata["validation_status"] = "valid" if validation_result.is_valid else "invalid"
                    metadata["validation_error"] = validation_result.error_message
                
                # 添加字段定义信息
                try:
                    field_definition = self.field_manager.get_field_definition(field)
                    metadata["field_type"] = field_definition.get("field_type", "text")
                    metadata["field_category"] = field_definition.get("category", request.field_category)
                except:
                    metadata["field_type"] = "text"
                    metadata["field_category"] = request.field_category
                
                field_metadata[field] = metadata
            
            return field_metadata
            
        except Exception as e:
            logger.error(f"构建字段元数据失败: {e}")
            return {}
    
    def _select_supporting_documents(self, request: AggregationRequest) -> List[Dict[str, Any]]:
        """
        选择支持文档
        
        Args:
            request: 聚合请求
            
        Returns:
            支持文档列表
        """
        try:
            # 选择质量最高的文档作为证据
            reranked_docs = request.rerank_result.reranked_documents
            evidence_docs = []
            
            # 选择前10个最相关的文档
            for doc in reranked_docs[:10]:
                evidence_doc = {
                    "document_id": doc.get("id", "unknown"),
                    "content_preview": doc.get("content", "")[:200] + "..." if len(doc.get("content", "")) > 200 else doc.get("content", ""),
                    "relevance_score": doc.get("rerank_score", 0.0),
                    "original_score": doc.get("retrieval_score", 0.0),
                    "field_relevance": doc.get("field_relevance", 0.0),
                    "metadata": doc.get("metadata", {})
                }
                
                # 添加字段相关性信息
                if hasattr(request.rerank_result, 'field_relevance_scores'):
                    for field in request.target_fields:
                        if field in request.rerank_result.field_relevance_scores:
                            evidence_doc[f"relevance_to_{field}"] = \
                                request.rerank_result.field_relevance_scores[field][len(evidence_docs)] \
                                if len(evidence_docs) < len(request.rerank_result.field_relevance_scores[field]) else 0.0
                
                evidence_docs.append(evidence_doc)
            
            logger.info(f"选择支持文档: {len(evidence_docs)}个文档")
            return evidence_docs
            
        except Exception as e:
            logger.error(f"选择支持文档失败: {e}")
            return []
    
    def _calculate_quality_metrics(self, request: AggregationRequest, 
                                 aggregated_fields: Dict[str, str],
                                 field_metadata: Dict[str, Dict[str, Any]]) -> QualityMetrics:
        """
        计算数据质量指标
        
        Args:
            request: 聚合请求
            aggregated_fields: 聚合字段值
            field_metadata: 字段元数据
            
        Returns:
            质量指标
        """
        try:
            # 1. 计算字段完整性
            extracted_count = sum(1 for v in aggregated_fields.values() if v != "文档未提及")
            field_completeness = extracted_count / len(request.target_fields) if request.target_fields else 0.0
            
            # 2. 计算提取置信度
            confidence_scores = [metadata.get("confidence_score", 0.0) 
                               for metadata in field_metadata.values()]
            extraction_confidence = sum(confidence_scores) / len(confidence_scores) if confidence_scores else 0.0
            
            # 3. 计算文档相关性
            rerank_scores = request.rerank_result.rerank_scores
            document_relevance = sum(rerank_scores[:5]) / min(5, len(rerank_scores)) if rerank_scores else 0.0
            
            # 4. 计算数据一致性
            valid_fields = sum(1 for metadata in field_metadata.values() 
                             if metadata.get("validation_status") == "valid")
            data_consistency = valid_fields / len(field_metadata) if field_metadata else 0.0
            
            # 5. 计算综合质量分数
            overall_score = (
                field_completeness * 0.3 +
                extraction_confidence * 0.3 +
                document_relevance * 0.2 +
                data_consistency * 0.2
            )
            
            # 6. 识别质量问题
            quality_issues = []
            quality_recommendations = []
            
            if field_completeness < self.quality_thresholds["min_field_completeness"]:
                quality_issues.append(f"字段完整性偏低: {field_completeness:.2f}")
                quality_recommendations.append("增加相关文档或优化字段提取策略")
            
            if extraction_confidence < self.quality_thresholds["min_extraction_confidence"]:
                quality_issues.append(f"提取置信度偏低: {extraction_confidence:.2f}")
                quality_recommendations.append("改进提取模型或增加训练数据")
            
            if document_relevance < self.quality_thresholds["min_document_relevance"]:
                quality_issues.append(f"文档相关性偏低: {document_relevance:.2f}")
                quality_recommendations.append("优化召回策略或重排算法")
            
            return QualityMetrics(
                overall_score=overall_score,
                field_completeness=field_completeness,
                extraction_confidence=extraction_confidence,
                document_relevance=document_relevance,
                data_consistency=data_consistency,
                quality_issues=quality_issues,
                quality_recommendations=quality_recommendations
            )
            
        except Exception as e:
            logger.error(f"计算质量指标失败: {e}")
            return QualityMetrics(
                overall_score=0.0,
                field_completeness=0.0,
                extraction_confidence=0.0,
                document_relevance=0.0,
                data_consistency=0.0,
                quality_issues=["质量计算失败"],
                quality_recommendations=["检查数据完整性"]
            )
    
    def _build_processing_statistics(self, request: AggregationRequest) -> Dict[str, Any]:
        """
        构建处理统计信息
        
        Args:
            request: 聚合请求
            
        Returns:
            统计信息字典
        """
        try:
            stats = {
                "retrieval_statistics": {
                    "total_documents_retrieved": len(request.retrieval_result.retrieved_documents),
                    "processing_time": request.retrieval_result.processing_time,
                    "cache_hit": request.retrieval_result.cache_hit
                },
                "rerank_statistics": {
                    "total_documents_reranked": len(request.rerank_result.reranked_documents),
                    "processing_time": request.rerank_result.processing_time,
                    "cache_hit": request.rerank_result.cache_hit
                },
                "extraction_statistics": {
                    "fields_requested": len(request.target_fields),
                    "fields_extracted": len([v for v in request.extraction_result.extracted_fields.values() 
                                           if v != "文档未提及"]),
                    "processing_time": request.extraction_result.processing_time,
                    "cache_hit": request.extraction_result.cache_hit
                },
                "performance_summary": {
                    "total_pipeline_time": (
                        request.retrieval_result.processing_time +
                        request.rerank_result.processing_time +
                        request.extraction_result.processing_time
                    ),
                    "cache_hit_ratio": sum([
                        request.retrieval_result.cache_hit,
                        request.rerank_result.cache_hit,
                        request.extraction_result.cache_hit
                    ]) / 3.0
                }
            }
            
            return stats
            
        except Exception as e:
            logger.error(f"构建处理统计失败: {e}")
            return {"error": str(e)}
    
    def _build_aggregation_metadata(self, request: AggregationRequest, 
                                  quality_metrics: QualityMetrics) -> Dict[str, Any]:
        """
        构建聚合元数据
        
        Args:
            request: 聚合请求
            quality_metrics: 质量指标
            
        Returns:
            聚合元数据
        """
        try:
            metadata = {
                "aggregation_timestamp": datetime.now().isoformat(),
                "field_category": request.field_category,
                "stock_code": request.stock_code,
                "target_fields_count": len(request.target_fields),
                "strategies_applied": [strategy for strategy, enabled 
                                     in self.aggregation_strategies.items() if enabled],
                "quality_assessment": {
                    "overall_score": quality_metrics.overall_score,
                    "quality_level": self._get_quality_level(quality_metrics.overall_score),
                    "major_issues_count": len(quality_metrics.quality_issues),
                    "recommendations_count": len(quality_metrics.quality_recommendations)
                },
                "configuration": {
                    "quality_thresholds": self.quality_thresholds,
                    "aggregation_strategies": self.aggregation_strategies
                }
            }
            
            return metadata
            
        except Exception as e:
            logger.error(f"构建聚合元数据失败: {e}")
            return {"error": str(e)}
    
    def _get_quality_level(self, overall_score: float) -> str:
        """获取质量等级"""
        if overall_score >= 0.8:
            return "excellent"
        elif overall_score >= 0.6:
            return "good"
        elif overall_score >= 0.4:
            return "fair"
        else:
            return "poor"
    
    def _create_fallback_result(self, request: AggregationRequest, 
                              processing_time: float, error: str) -> AggregatedResult:
        """
        创建降级结果
        
        Args:
            request: 聚合请求
            processing_time: 处理耗时
            error: 错误信息
            
        Returns:
            降级结果
        """
        logger.info("使用降级结果聚合策略")
        
        # 尝试从提取结果获取基本数据
        try:
            extracted_fields = {field: request.extraction_result.extracted_fields.get(field, "文档未提及") 
                              for field in request.target_fields}
        except:
            extracted_fields = {field: "文档未提及" for field in request.target_fields}
        
        return AggregatedResult(
            extracted_fields=extracted_fields,
            field_metadata={},
            document_evidence=[],
            quality_metrics=QualityMetrics(
                overall_score=0.0,
                field_completeness=0.0,
                extraction_confidence=0.0,
                document_relevance=0.0,
                data_consistency=0.0,
                quality_issues=["聚合处理失败"],
                quality_recommendations=["检查输入数据和配置"]
            ),
            processing_statistics={"error": error},
            aggregation_metadata={
                "fallback": True,
                "error": error,
                "field_category": request.field_category
            },
            total_processing_time=processing_time
        )


# 便捷函数
async def aggregate_pipeline_results(retrieval_result: RetrievalResult,
                                   rerank_result: RerankEngineResult,
                                   extraction_result: ExtractionEngineResult,
                                   target_fields: List[str], field_category: str,
                                   stock_code: str = "") -> AggregatedResult:
    """
    便捷函数：聚合管道结果
    
    Args:
        retrieval_result: 召回结果
        rerank_result: 重排结果
        extraction_result: 提取结果
        target_fields: 目标字段列表
        field_category: 字段分类
        stock_code: 股票代码
        
    Returns:
        聚合结果
    """
    aggregator = ResultAggregator()
    
    request = AggregationRequest(
        retrieval_result=retrieval_result,
        rerank_result=rerank_result,
        extraction_result=extraction_result,
        target_fields=target_fields,
        field_category=field_category,
        stock_code=stock_code
    )
    
    return await aggregator.aggregate_results(request)


def get_quality_summary(aggregated_result: AggregatedResult) -> Dict[str, Any]:
    """
    便捷函数：获取质量摘要
    
    Args:
        aggregated_result: 聚合结果
        
    Returns:
        质量摘要
    """
    quality = aggregated_result.quality_metrics
    
    return {
        "overall_score": quality.overall_score,
        "quality_level": "excellent" if quality.overall_score >= 0.8 else
                        "good" if quality.overall_score >= 0.6 else
                        "fair" if quality.overall_score >= 0.4 else "poor",
        "field_completeness": quality.field_completeness,
        "extraction_confidence": quality.extraction_confidence,
        "document_relevance": quality.document_relevance,
        "data_consistency": quality.data_consistency,
        "issues_count": len(quality.quality_issues),
        "recommendations_count": len(quality.quality_recommendations),
        "total_processing_time": aggregated_result.total_processing_time
    }