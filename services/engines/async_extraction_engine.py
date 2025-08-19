"""
异步字段提取引擎

集成Qwen3-30B字段提取服务进行专业的供股数据字段提取。
支持分类驱动提取、批量处理、验证和后处理优化。

作者: HKEX分析团队
版本: 1.0.0
"""

import asyncio
import logging
from typing import Dict, List, Any, Optional, Union, Tuple
from dataclasses import dataclass
from datetime import datetime, timedelta
import json

from services.ai_models.qwen3_30b_extractor import Qwen3FieldExtractor, FieldExtractionRequest, FieldExtractionResult
from config.field_categories.field_category_manager import get_field_manager, FieldCategoryManager, FieldValidationResult

logger = logging.getLogger(__name__)


@dataclass
class ExtractionRequest:
    """提取请求"""
    documents: List[Dict[str, Any]]  # 文档列表
    target_fields: List[str]  # 目标字段列表
    field_category: str  # 字段分类 ("financial_stock" 或 "process_result")
    stock_code: str = ""  # 股票代码（可选）
    extraction_context: Dict[str, Any] = None  # 提取上下文信息
    extraction_params: Dict[str, Any] = None  # 提取参数
    
    def __post_init__(self):
        if self.extraction_context is None:
            self.extraction_context = {}
        if self.extraction_params is None:
            self.extraction_params = {}


@dataclass
class ExtractionEngineResult:
    """提取引擎结果"""
    extracted_fields: Dict[str, str]  # 提取的字段值字典
    confidence_scores: Dict[str, float]  # 字段置信度分数
    validation_results: Dict[str, FieldValidationResult]  # 字段验证结果
    source_documents: Dict[str, List[str]]  # 字段来源文档映射
    processing_metadata: Dict[str, Any]  # 处理元数据
    processing_time: float  # 处理耗时（秒）
    cache_hit: bool = False  # 是否命中缓存
    
    def __post_init__(self):
        if not hasattr(self, 'cache_hit'):
            self.cache_hit = False


class AsyncExtractionEngine:
    """
    异步字段提取引擎
    
    整合字段提取、验证和后处理，提供统一的字段提取服务。
    支持多种提取策略、验证机制和性能优化。
    """
    
    def __init__(self, config: Dict[str, Any] = None):
        """
        初始化异步提取引擎
        
        Args:
            config: 引擎配置
        """
        self.config = config or {}
        
        # 核心组件
        self.extractor_service: Optional[Qwen3FieldExtractor] = None
        self.field_manager: FieldCategoryManager = get_field_manager()
        
        # 性能配置
        self.max_concurrent_extractions = self.config.get("max_concurrent_extractions", 2)
        self.max_documents_per_batch = self.config.get("max_documents_per_batch", 5)
        self.extraction_timeout = self.config.get("extraction_timeout", 60.0)
        
        # 缓存配置
        self.enable_cache = self.config.get("enable_cache", True)
        self.cache_ttl = self.config.get("cache_ttl", 3600)  # 1小时
        self._extraction_cache: Dict[str, Tuple[ExtractionEngineResult, datetime]] = {}
        
        # 提取策略配置
        self.extraction_strategies = self.config.get("extraction_strategies", {
            "grouped_extraction": True,  # 分组提取
            "validation_enabled": True,  # 启用验证
            "confidence_filtering": True,  # 置信度过滤
            "fallback_extraction": True   # 降级提取
        })
        
        # 质量控制配置
        self.min_confidence_threshold = self.config.get("min_confidence_threshold", 0.3)
        self.require_validation = self.config.get("require_validation", True)
        self.max_retries = self.config.get("max_retries", 2)
        
        logger.info("异步字段提取引擎初始化完成")
    
    async def initialize(self) -> bool:
        """
        初始化引擎组件
        
        Returns:
            初始化是否成功
        """
        try:
            # 初始化字段提取服务
            self.extractor_service = Qwen3FieldExtractor()
            await self.extractor_service.initialize()
            
            logger.info("异步提取引擎组件初始化完成")
            return True
            
        except Exception as e:
            logger.error(f"初始化异步提取引擎失败: {e}")
            return False
    
    async def extract_fields(self, request: ExtractionRequest) -> ExtractionEngineResult:
        """
        执行字段提取
        
        Args:
            request: 提取请求
            
        Returns:
            提取结果
        """
        start_time = datetime.now()
        
        try:
            # 检查缓存
            if self.enable_cache:
                cached_result = self._get_cached_result(request)
                if cached_result:
                    logger.info(f"命中提取缓存: {request.field_category} - {len(request.target_fields)}个字段")
                    cached_result.cache_hit = True
                    return cached_result
            
            logger.info(f"开始字段提取: 分类={request.field_category}, "
                       f"文档数={len(request.documents)}, 字段数={len(request.target_fields)}")
            
            if not request.documents or not request.target_fields:
                return ExtractionEngineResult(
                    extracted_fields={field: "文档未提及" for field in request.target_fields},
                    confidence_scores={field: 0.0 for field in request.target_fields},
                    validation_results={},
                    source_documents={},
                    processing_metadata={"empty_input": True},
                    processing_time=0.0
                )
            
            # 1. 预处理文档和字段
            processed_docs = self._preprocess_documents(request.documents)
            field_groups = self._group_fields_for_extraction(request.target_fields, request.field_category)
            
            # 2. 执行分组提取
            if self.extraction_strategies.get("grouped_extraction", True):
                extraction_result = await self._grouped_extraction(processed_docs, field_groups, request)
            else:
                extraction_result = await self._single_extraction(processed_docs, request.target_fields, request)
            
            # 3. 应用验证和后处理
            if self.extraction_strategies.get("validation_enabled", True):
                validated_result = self._apply_validation_and_postprocessing(extraction_result, request)
            else:
                validated_result = extraction_result
            
            # 4. 置信度过滤
            if self.extraction_strategies.get("confidence_filtering", True):
                filtered_result = self._apply_confidence_filtering(validated_result, request)
            else:
                filtered_result = validated_result
            
            # 5. 降级处理未提取的字段
            if self.extraction_strategies.get("fallback_extraction", True):
                final_result = await self._apply_fallback_extraction(filtered_result, request)
            else:
                final_result = filtered_result
            
            # 6. 构建最终结果
            processing_time = (datetime.now() - start_time).total_seconds()
            
            engine_result = ExtractionEngineResult(
                extracted_fields=final_result.extracted_fields,
                confidence_scores=final_result.confidence_scores,
                validation_results=self._validate_all_fields(final_result.extracted_fields),
                source_documents=self._map_source_documents(final_result, processed_docs),
                processing_metadata=self._build_processing_metadata(final_result, request),
                processing_time=processing_time
            )
            
            # 缓存结果
            if self.enable_cache:
                self._cache_result(request, engine_result)
            
            logger.info(f"字段提取完成: 耗时{processing_time:.2f}s, 提取{len(engine_result.extracted_fields)}个字段")
            return engine_result
            
        except Exception as e:
            logger.error(f"字段提取失败: {e}")
            # 返回降级结果
            processing_time = (datetime.now() - start_time).total_seconds()
            return self._create_fallback_result(request.target_fields, processing_time, str(e))
    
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
                if not content or len(content.strip()) < 20:
                    continue
                
                # 标准化文档格式
                processed_doc = {
                    'id': doc.get('id', f'doc_{i}'),
                    'content': content.strip(),
                    'rerank_score': doc.get('rerank_score', doc.get('score', 0.0)),
                    'metadata': doc.get('metadata', {})
                }
                
                # 保留其他有用字段
                for key in ['title', 'document_type', 'publish_date', 'field_relevance', 'source_references']:
                    if key in doc:
                        processed_doc[key] = doc[key]
                
                processed_docs.append(processed_doc)
                
            except Exception as e:
                logger.warning(f"预处理文档{i}失败: {e}")
                continue
        
        # 按相关性分数排序，确保最相关的文档优先处理
        processed_docs.sort(key=lambda x: x.get('rerank_score', 0.0), reverse=True)
        
        logger.info(f"文档预处理完成: {len(documents)} -> {len(processed_docs)}")
        return processed_docs
    
    def _group_fields_for_extraction(self, target_fields: List[str], field_category: str) -> Dict[str, List[str]]:
        """
        为提取任务分组字段
        
        Args:
            target_fields: 目标字段列表
            field_category: 字段分类
            
        Returns:
            字段分组字典
        """
        try:
            # 获取预定义的字段组
            predefined_groups = {}
            
            if field_category == "financial_stock":
                predefined_groups = {
                    "stock_structure": [],
                    "financial_data": [],
                    "fund_usage": [],
                    "ownership_structure": []
                }
            elif field_category == "process_result":
                predefined_groups = {
                    "timeline_process": [],
                    "acceptance_results": [],
                    "unsubscribed_handling": [],
                    "underwriting_info": []
                }
            
            # 将字段分配到相应的组
            for field in target_fields:
                assigned = False
                
                # 尝试分配到预定义组
                for group_name in predefined_groups.keys():
                    group_fields = self.field_manager.get_fields_by_group(field_category, group_name)
                    if field in group_fields:
                        predefined_groups[group_name].append(field)
                        assigned = True
                        break
                
                # 如果没有找到合适的组，创建单独的组
                if not assigned:
                    group_key = f"single_{field.replace(' ', '_')}"
                    predefined_groups[group_key] = [field]
            
            # 移除空组
            field_groups = {k: v for k, v in predefined_groups.items() if v}
            
            logger.info(f"字段分组完成: {len(field_groups)}个组，涵盖{sum(len(v) for v in field_groups.values())}个字段")
            return field_groups
            
        except Exception as e:
            logger.error(f"字段分组失败: {e}")
            # 降级：每个字段一个组
            return {f"field_{i}": [field] for i, field in enumerate(target_fields)}
    
    async def _grouped_extraction(self, documents: List[Dict[str, Any]], 
                                field_groups: Dict[str, List[str]], 
                                request: ExtractionRequest) -> FieldExtractionResult:
        """
        执行分组字段提取
        
        Args:
            documents: 文档列表
            field_groups: 字段分组
            request: 提取请求
            
        Returns:
            提取结果
        """
        try:
            # 创建并发提取任务
            extraction_tasks = []
            
            for group_name, group_fields in field_groups.items():
                if not group_fields:
                    continue
                
                # 为每个组创建提取任务
                task = self._create_group_extraction_task(
                    documents, group_fields, request.field_category, 
                    request.extraction_context, group_name
                )
                extraction_tasks.append((group_name, group_fields, task))
            
            # 执行并发提取
            if extraction_tasks:
                # 使用信号量控制并发
                semaphore = asyncio.Semaphore(self.max_concurrent_extractions)
                
                async def bounded_extraction(group_name, group_fields, task):
                    async with semaphore:
                        try:
                            return await asyncio.wait_for(task, timeout=self.extraction_timeout)
                        except asyncio.TimeoutError:
                            logger.warning(f"提取组超时: {group_name}")
                            return self._create_empty_extraction_result(group_fields)
                        except Exception as e:
                            logger.error(f"提取组失败: {group_name} - {e}")
                            return self._create_empty_extraction_result(group_fields)
                
                # 执行所有提取任务
                bounded_tasks = [bounded_extraction(gn, gf, task) for gn, gf, task in extraction_tasks]
                results = await asyncio.gather(*bounded_tasks, return_exceptions=True)
                
                # 合并结果
                return self._merge_extraction_results(results, field_groups)
            
            else:
                return self._create_empty_extraction_result(request.target_fields)
                
        except Exception as e:
            logger.error(f"分组字段提取失败: {e}")
            return self._create_empty_extraction_result(request.target_fields)
    
    async def _create_group_extraction_task(self, documents: List[Dict[str, Any]], 
                                          group_fields: List[str], field_category: str,
                                          extraction_context: Dict[str, Any], group_name: str):
        """
        创建组提取任务
        
        Args:
            documents: 文档列表
            group_fields: 组字段列表
            field_category: 字段分类
            extraction_context: 提取上下文
            group_name: 组名称
            
        Returns:
            提取结果
        """
        try:
            # 限制文档数量以避免prompt过长
            limited_docs = documents[:self.max_documents_per_batch]
            
            # 构建提取请求
            extraction_request = FieldExtractionRequest(
                documents=limited_docs,
                target_fields=group_fields,
                field_category=field_category,
                extraction_context=extraction_context
            )
            
            # 执行提取
            result = await self.extractor_service.process(extraction_request)
            
            if result.success and "extraction_result" in result.metadata:
                extraction_result = result.metadata["extraction_result"]
                logger.info(f"组提取完成: {group_name} - {len(group_fields)}个字段")
                return extraction_result
            else:
                logger.warning(f"组提取失败: {group_name} - {result.error_message}")
                return self._create_empty_extraction_result(group_fields)
                
        except Exception as e:
            logger.error(f"组提取任务失败: {group_name} - {e}")
            return self._create_empty_extraction_result(group_fields)
    
    async def _single_extraction(self, documents: List[Dict[str, Any]], 
                               target_fields: List[str], 
                               request: ExtractionRequest) -> FieldExtractionResult:
        """
        执行单次字段提取
        
        Args:
            documents: 文档列表
            target_fields: 目标字段列表
            request: 提取请求
            
        Returns:
            提取结果
        """
        try:
            # 限制文档数量
            limited_docs = documents[:self.max_documents_per_batch]
            
            # 构建提取请求
            extraction_request = FieldExtractionRequest(
                documents=limited_docs,
                target_fields=target_fields,
                field_category=request.field_category,
                extraction_context=request.extraction_context
            )
            
            # 执行提取
            result = await asyncio.wait_for(
                self.extractor_service.process(extraction_request),
                timeout=self.extraction_timeout
            )
            
            if result.success and "extraction_result" in result.metadata:
                return result.metadata["extraction_result"]
            else:
                logger.warning(f"单次提取失败: {result.error_message}")
                return self._create_empty_extraction_result(target_fields)
                
        except asyncio.TimeoutError:
            logger.warning("单次提取超时")
            return self._create_empty_extraction_result(target_fields)
        except Exception as e:
            logger.error(f"单次提取失败: {e}")
            return self._create_empty_extraction_result(target_fields)
    
    def _create_empty_extraction_result(self, fields: List[str]) -> FieldExtractionResult:
        """
        创建空提取结果
        
        Args:
            fields: 字段列表
            
        Returns:
            空提取结果
        """
        return FieldExtractionResult(
            extracted_fields={field: "文档未提及" for field in fields},
            confidence_scores={field: 0.0 for field in fields},
            source_references={},
            extraction_metadata={"empty_result": True}
        )
    
    def _merge_extraction_results(self, results: List[FieldExtractionResult], 
                                field_groups: Dict[str, List[str]]) -> FieldExtractionResult:
        """
        合并提取结果
        
        Args:
            results: 提取结果列表
            field_groups: 字段分组
            
        Returns:
            合并后的提取结果
        """
        try:
            merged_fields = {}
            merged_confidence = {}
            merged_references = {}
            merged_metadata = {"merged_groups": list(field_groups.keys())}
            
            for i, result in enumerate(results):
                if isinstance(result, Exception):
                    logger.error(f"提取结果{i}异常: {result}")
                    continue
                
                if not isinstance(result, FieldExtractionResult):
                    continue
                
                # 合并字段值
                merged_fields.update(result.extracted_fields)
                merged_confidence.update(result.confidence_scores)
                merged_references.update(result.source_references)
                
                # 合并元数据
                if result.extraction_metadata:
                    merged_metadata[f"group_{i}"] = result.extraction_metadata
            
            return FieldExtractionResult(
                extracted_fields=merged_fields,
                confidence_scores=merged_confidence,
                source_references=merged_references,
                extraction_metadata=merged_metadata
            )
            
        except Exception as e:
            logger.error(f"合并提取结果失败: {e}")
            # 返回空结果
            all_fields = [field for fields in field_groups.values() for field in fields]
            return self._create_empty_extraction_result(all_fields)
    
    def _apply_validation_and_postprocessing(self, result: FieldExtractionResult, 
                                           request: ExtractionRequest) -> FieldExtractionResult:
        """
        应用验证和后处理
        
        Args:
            result: 提取结果
            request: 提取请求
            
        Returns:
            验证后的结果
        """
        try:
            validated_fields = {}
            
            for field, value in result.extracted_fields.items():
                # 应用字段验证
                validation_result = self.field_manager.validate_field(field, value)
                
                if validation_result.is_valid:
                    validated_fields[field] = validation_result.validated_value
                    # 验证成功，适当提升置信度
                    if field in result.confidence_scores:
                        result.confidence_scores[field] = min(1.0, result.confidence_scores[field] * 1.1)
                else:
                    # 验证失败，保留原值但降低置信度
                    validated_fields[field] = value
                    if field in result.confidence_scores:
                        result.confidence_scores[field] *= 0.5
                    
                    logger.warning(f"字段验证失败: {field} = {value} - {validation_result.error_message}")
            
            result.extracted_fields = validated_fields
            result.extraction_metadata["validation_applied"] = True
            
            return result
            
        except Exception as e:
            logger.error(f"验证和后处理失败: {e}")
            return result
    
    def _apply_confidence_filtering(self, result: FieldExtractionResult, 
                                  request: ExtractionRequest) -> FieldExtractionResult:
        """
        应用置信度过滤
        
        Args:
            result: 提取结果
            request: 提取请求
            
        Returns:
            过滤后的结果
        """
        try:
            filtered_count = 0
            
            for field, confidence in result.confidence_scores.items():
                if confidence < self.min_confidence_threshold:
                    # 置信度过低，标记为未提及
                    if field in result.extracted_fields:
                        result.extracted_fields[field] = "文档未提及"
                        result.confidence_scores[field] = 0.0
                        filtered_count += 1
            
            result.extraction_metadata["confidence_filtered_count"] = filtered_count
            logger.info(f"置信度过滤完成: 过滤了{filtered_count}个低置信度字段")
            
            return result
            
        except Exception as e:
            logger.error(f"置信度过滤失败: {e}")
            return result
    
    async def _apply_fallback_extraction(self, result: FieldExtractionResult, 
                                       request: ExtractionRequest) -> FieldExtractionResult:
        """
        应用降级提取处理
        
        Args:
            result: 提取结果
            request: 提取请求
            
        Returns:
            降级处理后的结果
        """
        try:
            # 找出未成功提取的字段
            unextracted_fields = []
            for field in request.target_fields:
                value = result.extracted_fields.get(field, "文档未提及")
                confidence = result.confidence_scores.get(field, 0.0)
                
                if value == "文档未提及" or confidence < 0.1:
                    unextracted_fields.append(field)
            
            if not unextracted_fields:
                return result
            
            logger.info(f"开始降级提取: {len(unextracted_fields)}个未提取字段")
            
            # 使用简单关键词匹配作为降级策略
            all_content = " ".join([doc.get('content', '') for doc in request.documents])
            
            for field in unextracted_fields:
                fallback_value = self._simple_keyword_extraction(field, all_content)
                if fallback_value != "文档未提及":
                    result.extracted_fields[field] = fallback_value
                    result.confidence_scores[field] = 0.2  # 降级提取的置信度较低
            
            result.extraction_metadata["fallback_applied"] = True
            return result
            
        except Exception as e:
            logger.error(f"降级提取失败: {e}")
            return result
    
    def _simple_keyword_extraction(self, field: str, content: str) -> str:
        """
        简单关键词提取
        
        Args:
            field: 字段名
            content: 文档内容
            
        Returns:
            提取的值
        """
        try:
            # 基础关键词映射
            keyword_patterns = {
                "供股前每股净资产": [r"供股前每股净资产[：:]*\s*([0-9,.]+(港元|元)?)", r"每股净资产[：:]*\s*([0-9,.]+(港元|元)?)"],
                "供股后每股净资产": [r"供股后每股净资产[：:]*\s*([0-9,.]+(港元|元)?)"],
                "每股净资产摊薄额": [r"摊薄[：:]*\s*([0-9,.]+(港元|元)?)", r"摊薄额[：:]*\s*([0-9,.]+(港元|元)?)"],
                "董事会批准日期": [r"董事会批准[：:]*\s*(\d{4}[年-]\d{1,2}[月-]\d{1,2}日?)", r"董事会决议[：:]*\s*(\d{4}[年-]\d{1,2}[月-]\d{1,2}日?)"],
                "股东大会批准日期": [r"股东大会批准[：:]*\s*(\d{4}[年-]\d{1,2}[月-]\d{1,2}日?)", r"股东大会决议[：:]*\s*(\d{4}[年-]\d{1,2}[月-]\d{1,2}日?)"],
                "有效接纳份数": [r"有效接纳份数[：:]*\s*([0-9,.]+(份|股)?)", r"有效申請份數[：:]*\s*([0-9,.]+(份|股)?)"],
                "承销费率": [r"承销费率[：:]*\s*([0-9,.]+%?)", r"包销费率[：:]*\s*([0-9,.]+%?)"]
            }
            
            patterns = keyword_patterns.get(field, [f"{field}[：:]*\\s*([^\\n\\r，。；]+)"])
            
            import re
            for pattern in patterns:
                match = re.search(pattern, content)
                if match:
                    return match.group(1).strip()
            
            return "文档未提及"
            
        except Exception as e:
            logger.error(f"简单关键词提取失败: {field} - {e}")
            return "文档未提及"
    
    def _validate_all_fields(self, extracted_fields: Dict[str, str]) -> Dict[str, FieldValidationResult]:
        """
        验证所有字段
        
        Args:
            extracted_fields: 提取的字段值
            
        Returns:
            验证结果字典
        """
        try:
            return self.field_manager.validate_fields_batch(extracted_fields)
        except Exception as e:
            logger.error(f"批量验证失败: {e}")
            return {}
    
    def _map_source_documents(self, result: FieldExtractionResult, 
                            documents: List[Dict[str, Any]]) -> Dict[str, List[str]]:
        """
        映射字段来源文档
        
        Args:
            result: 提取结果
            documents: 文档列表
            
        Returns:
            字段来源文档映射
        """
        try:
            source_mapping = {}
            
            for field, value in result.extracted_fields.items():
                if value == "文档未提及":
                    source_mapping[field] = []
                    continue
                
                # 查找包含该字段值的文档
                source_docs = []
                for doc in documents:
                    content = doc.get('content', '').lower()
                    if value.lower() in content:
                        doc_id = doc.get('id', 'unknown')
                        source_docs.append(doc_id)
                
                source_mapping[field] = source_docs[:3]  # 最多记录3个来源文档
            
            return source_mapping
            
        except Exception as e:
            logger.error(f"映射来源文档失败: {e}")
            return {}
    
    def _build_processing_metadata(self, result: FieldExtractionResult, 
                                 request: ExtractionRequest) -> Dict[str, Any]:
        """
        构建处理元数据
        
        Args:
            result: 提取结果
            request: 提取请求
            
        Returns:
            处理元数据
        """
        try:
            # 统计提取情况
            extracted_count = sum(1 for v in result.extracted_fields.values() if v != "文档未提及")
            high_confidence_count = sum(1 for score in result.confidence_scores.values() if score > 0.7)
            low_confidence_count = sum(1 for score in result.confidence_scores.values() if score < 0.3)
            
            metadata = {
                "field_category": request.field_category,
                "total_fields": len(request.target_fields),
                "extracted_fields": extracted_count,
                "unextracted_fields": len(request.target_fields) - extracted_count,
                "high_confidence_fields": high_confidence_count,
                "low_confidence_fields": low_confidence_count,
                "document_count": len(request.documents),
                "strategies_applied": [],
                "extraction_stats": result.extraction_metadata.copy()
            }
            
            # 记录应用的策略
            if self.extraction_strategies.get("grouped_extraction", True):
                metadata["strategies_applied"].append("grouped_extraction")
            if self.extraction_strategies.get("validation_enabled", True):
                metadata["strategies_applied"].append("validation_enabled")
            if self.extraction_strategies.get("confidence_filtering", True):
                metadata["strategies_applied"].append("confidence_filtering")
            if self.extraction_strategies.get("fallback_extraction", True):
                metadata["strategies_applied"].append("fallback_extraction")
            
            return metadata
            
        except Exception as e:
            logger.error(f"构建处理元数据失败: {e}")
            return {"error": str(e)}
    
    def _create_fallback_result(self, target_fields: List[str], processing_time: float, 
                              error: str) -> ExtractionEngineResult:
        """
        创建降级结果
        
        Args:
            target_fields: 目标字段列表
            processing_time: 处理耗时
            error: 错误信息
            
        Returns:
            降级结果
        """
        logger.info("使用降级字段提取策略")
        
        return ExtractionEngineResult(
            extracted_fields={field: "文档未提及" for field in target_fields},
            confidence_scores={field: 0.0 for field in target_fields},
            validation_results={},
            source_documents={},
            processing_metadata={
                "fallback": True,
                "error": error,
                "total_fields": len(target_fields)
            },
            processing_time=processing_time
        )
    
    def _get_cached_result(self, request: ExtractionRequest) -> Optional[ExtractionEngineResult]:
        """获取缓存结果"""
        try:
            cache_key = self._generate_cache_key(request)
            if cache_key in self._extraction_cache:
                cached_result, cache_time = self._extraction_cache[cache_key]
                if datetime.now() - cache_time < timedelta(seconds=self.cache_ttl):
                    return cached_result
            return None
        except Exception:
            return None
    
    def _cache_result(self, request: ExtractionRequest, result: ExtractionEngineResult):
        """缓存结果"""
        try:
            cache_key = self._generate_cache_key(request)
            self._extraction_cache[cache_key] = (result, datetime.now())
            
            # 清理过期缓存
            self._cleanup_expired_cache()
        except Exception as e:
            logger.warning(f"缓存结果失败: {e}")
    
    def _generate_cache_key(self, request: ExtractionRequest) -> str:
        """生成缓存键"""
        key_components = [
            request.field_category,
            ",".join(sorted(request.target_fields)),
            str(len(request.documents)),
            str(hash(json.dumps(request.extraction_params, sort_keys=True)))
        ]
        return ":".join(key_components)
    
    def _cleanup_expired_cache(self):
        """清理过期缓存"""
        try:
            current_time = datetime.now()
            ttl_delta = timedelta(seconds=self.cache_ttl)
            
            expired_keys = [
                key for key, (_, cache_time) in self._extraction_cache.items()
                if current_time - cache_time > ttl_delta
            ]
            for key in expired_keys:
                del self._extraction_cache[key]
                
        except Exception as e:
            logger.warning(f"清理过期缓存失败: {e}")
    
    async def close(self):
        """清理资源"""
        try:
            if self.extractor_service:
                await self.extractor_service.close()
            
            # 清理缓存
            self._extraction_cache.clear()
            
            logger.info("异步提取引擎资源清理完成")
        except Exception as e:
            logger.error(f"清理异步提取引擎资源失败: {e}")


# 便捷函数
async def extract_fields_from_documents(documents: List[Dict[str, Any]], 
                                      target_fields: List[str], field_category: str,
                                      stock_code: str = "", 
                                      extraction_context: Dict[str, Any] = None) -> ExtractionEngineResult:
    """
    便捷函数：从文档中提取指定字段
    
    Args:
        documents: 文档列表
        target_fields: 目标字段列表
        field_category: 字段分类
        stock_code: 股票代码
        extraction_context: 提取上下文
        
    Returns:
        提取结果
    """
    engine = AsyncExtractionEngine()
    try:
        await engine.initialize()
        
        request = ExtractionRequest(
            documents=documents,
            target_fields=target_fields,
            field_category=field_category,
            stock_code=stock_code,
            extraction_context=extraction_context or {}
        )
        
        return await engine.extract_fields(request)
    finally:
        await engine.close()


async def extract_financial_fields(documents: List[Dict[str, Any]], 
                                  target_fields: List[str]) -> ExtractionEngineResult:
    """
    便捷函数：提取财务相关字段
    
    Args:
        documents: 文档列表
        target_fields: 目标字段列表
        
    Returns:
        提取结果
    """
    return await extract_fields_from_documents(documents, target_fields, "financial_stock")


async def extract_process_fields(documents: List[Dict[str, Any]], 
                                target_fields: List[str]) -> ExtractionEngineResult:
    """
    便捷函数：提取流程相关字段
    
    Args:
        documents: 文档列表
        target_fields: 目标字段列表
        
    Returns:
        提取结果
    """
    return await extract_fields_from_documents(documents, target_fields, "process_result")