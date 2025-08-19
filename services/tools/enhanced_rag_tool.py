"""
HKEX多Agent系统增强RAG工具
=============================================

整合AsyncRetrievalEngine、AsyncRerankEngine和SiliconFlowChatClient，
提供完整的端到端RAG(检索增强生成)接口。

RAG流程：
用户提问 → 查询解析 → 意图扩充 → 多路径召回 → 去重聚合 → 智能重排 → 结果生成

核心特性：
- 基于DeepSeek-R1的智能查询生成
- 多路径Milvus向量召回（增强搜索+多路径搜索）
- Qwen3-Reranker-8B智能重排序
- 字段感知优化和多样性过滤
- 完整的缓存机制和错误处理
- 异步高性能处理

作者: HKEX分析团队
版本: 1.0.0
创建时间: 2025-08-19
"""

import asyncio
import logging
import re
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional, Tuple

try:
    from services.engines.async_retrieval_engine import AsyncRetrievalEngine, RetrievalRequest
except ImportError:
    AsyncRetrievalEngine = None
    RetrievalRequest = None

try:
    from services.engines.async_rerank_engine import AsyncRerankEngine, RerankRequest
except (ImportError, NameError):
    AsyncRerankEngine = None
    RerankRequest = None

from services.llm.siliconflow_chat import get_chat_client, ChatMessage
from services.tools.vector_search_tool import VectorSearchTool

logger = logging.getLogger(__name__)


@dataclass
class RAGQuery:
    """RAG查询请求"""
    question: str  # 用户问题
    stock_code: Optional[str] = None  # 股票代码（可选，从问题中解析）
    field_category: Optional[str] = None  # 字段分类（可选，自动推断）
    target_fields: Optional[List[str]] = None  # 目标字段（可选，自动推断）
    top_k: int = 5  # 返回结果数量
    score_threshold: float = 0.75  # 相似度阈值
    enable_rerank: bool = True  # 是否启用重排
    context_info: Dict[str, Any] = None  # 额外上下文信息

    def __post_init__(self):
        if self.context_info is None:
            self.context_info = {}


@dataclass
class RAGResult:
    """RAG查询结果"""
    question: str  # 原始问题
    answer: str  # 生成的答案
    retrieved_documents: List[Dict[str, Any]]  # 检索到的文档
    reranked_documents: List[Dict[str, Any]]  # 重排后的文档
    confidence_score: float  # 置信度分数
    processing_metadata: Dict[str, Any]  # 处理元数据
    processing_time: float  # 处理总耗时
    cache_hit: bool = False  # 是否命中缓存

    def __post_init__(self):
        if not hasattr(self, 'cache_hit'):
            self.cache_hit = False


class EnhancedRAGTool:
    """
    HKEX多Agent系统增强RAG工具
    
    整合完整的RAG流程，提供智能的检索增强生成服务。
    支持供股、配股、合股等企业行动的智能分析。
    """

    def __init__(self, config: Dict[str, Any] = None):
        """
        初始化增强RAG工具
        
        Args:
            config: 工具配置参数
        """
        self.config = config or {}

        # 核心引擎
        self.retrieval_engine: Optional[AsyncRetrievalEngine] = None
        self.rerank_engine: Optional[AsyncRerankEngine] = None
        self.vector_search_tool: Optional[VectorSearchTool] = None
        self.llm_client = None

        # 性能配置
        self.max_retrieval_docs = self.config.get("max_retrieval_docs", 50)
        self.max_rerank_docs = self.config.get("max_rerank_docs", 20)
        self.answer_max_tokens = self.config.get("answer_max_tokens", 2000)
        self.processing_timeout = self.config.get("processing_timeout", 60.0)

        # 缓存配置
        self.enable_cache = self.config.get("enable_cache", True)
        self.cache_ttl = self.config.get("cache_ttl", 1800)  # 30分钟
        self._rag_cache: Dict[str, Tuple[RAGResult, datetime]] = {}

        # 查询解析配置
        self.auto_parse_config = {"extract_stock_code": True, "infer_field_category": True,
            "generate_target_fields": True}

        logger.info("增强RAG工具初始化完成")

    async def initialize(self) -> bool:
        """
        初始化RAG工具组件
        
        Returns:
            bool: 初始化是否成功
        """
        try:
            # 初始化检索引擎（如果可用）
            if AsyncRetrievalEngine is not None:
                self.retrieval_engine = AsyncRetrievalEngine(self.config.get("retrieval_config", {}))
                await self.retrieval_engine.initialize()
            else:
                logger.warning("AsyncRetrievalEngine不可用，将使用降级策略")

            # 初始化重排引擎（如果可用）
            if AsyncRerankEngine is not None:
                self.rerank_engine = AsyncRerankEngine(self.config.get("rerank_config", {}))
                await self.rerank_engine.initialize()
            else:
                logger.warning("AsyncRerankEngine不可用，将禁用重排功能")

            # 初始化向量搜索工具（降级使用）
            self.vector_search_tool = VectorSearchTool()
            await self.vector_search_tool.connect()

            # 获取LLM客户端
            self.llm_client = await get_chat_client()

            logger.info("增强RAG工具组件初始化完成")
            return True

        except Exception as e:
            logger.error(f"初始化增强RAG工具失败: {e}")
            return False

    async def query(self, rag_query: RAGQuery) -> RAGResult:
        """
        执行RAG查询
        
        Args:
            rag_query: RAG查询请求
            
        Returns:
            RAGResult: RAG查询结果
        """
        start_time = datetime.now()

        try:
            # 检查缓存
            if self.enable_cache:
                cached_result = self._get_cached_result(rag_query)
                if cached_result:
                    logger.info(f"命中RAG缓存: {rag_query.question[:50]}...")
                    cached_result.cache_hit = True
                    return cached_result

            logger.info(f"开始RAG查询: {rag_query.question}")

            # 1. 查询解析和参数提取
            parsed_query = await self._parse_query(rag_query)

            # 2. 文档检索
            retrieval_result = await self._retrieve_documents(parsed_query)

            # 3. 智能重排（如果启用）
            if parsed_query.enable_rerank and retrieval_result.retrieved_documents:
                rerank_result = await self._rerank_documents(parsed_query, retrieval_result.retrieved_documents)
                if rerank_result is not None:
                    final_documents = rerank_result.reranked_documents
                else:
                    final_documents = retrieval_result.retrieved_documents[:parsed_query.top_k]
            else:
                final_documents = retrieval_result.retrieved_documents[:parsed_query.top_k]
                rerank_result = None

            # 4. 生成答案
            answer = await self._generate_answer(parsed_query, final_documents)

            # 5. 计算置信度
            confidence_score = self._calculate_confidence(final_documents, rerank_result)

            # 6. 构建结果
            processing_time = (datetime.now() - start_time).total_seconds()

            rag_result = RAGResult(question=rag_query.question, answer=answer,
                retrieved_documents=retrieval_result.retrieved_documents, reranked_documents=final_documents,
                confidence_score=confidence_score,
                processing_metadata=self._build_processing_metadata(parsed_query, retrieval_result, rerank_result,
                    processing_time), processing_time=processing_time)

            # 缓存结果
            if self.enable_cache:
                self._cache_result(rag_query, rag_result)

            logger.info(f"RAG查询完成: 耗时{processing_time:.2f}s, 置信度{confidence_score:.2f}")
            return rag_result

        except Exception as e:
            logger.error(f"RAG查询失败: {e}")
            processing_time = (datetime.now() - start_time).total_seconds()
            return self._create_fallback_result(rag_query, str(e), processing_time)

    async def _parse_query(self, rag_query: RAGQuery) -> RAGQuery:
        """
        解析查询并自动提取参数
        
        Args:
            rag_query: 原始查询
            
        Returns:
            RAGQuery: 解析后的查询
        """
        try:
            parsed_query = rag_query

            # 自动提取股票代码
            if not parsed_query.stock_code and self.auto_parse_config["extract_stock_code"]:
                stock_code = self._extract_stock_code(rag_query.question)
                if stock_code:
                    parsed_query.stock_code = stock_code

            # 自动推断字段分类
            if not parsed_query.field_category and self.auto_parse_config["infer_field_category"]:
                field_category = self._infer_field_category(rag_query.question)
                parsed_query.field_category = field_category

            # 自动生成目标字段
            if not parsed_query.target_fields and self.auto_parse_config["generate_target_fields"]:
                target_fields = await self._generate_target_fields(rag_query.question, parsed_query.field_category)
                parsed_query.target_fields = target_fields

            logger.info(f"查询解析完成: 股票代码={parsed_query.stock_code}, 字段分类={parsed_query.field_category}")
            return parsed_query

        except Exception as e:
            logger.error(f"查询解析失败: {e}")
            return rag_query

    def _extract_stock_code(self, question: str) -> Optional[str]:
        """
        从问题中提取股票代码
        
        Args:
            question: 用户问题
            
        Returns:
            Optional[str]: 提取的股票代码
        """
        try:
            # 匹配港股代码格式，支持前导零
            patterns = [
                r'(?<!\d)(00\d{3})(?!\d)',  # 5位数字且以00开头（如00339）
                r'(?<!\d)(\d{4})(?!\d)',  # 4位数字（如0339）
            ]
            
            for pattern in patterns:
                matches = re.findall(pattern, question)
                if matches:
                    code = matches[0]
                    # 如果是5位且前两位是00，去掉第一个0返回4位
                    if len(code) == 5 and code.startswith('00'):
                        return code[1:]  # 去掉第一个0，返回4位
                    # 如果是4位，直接返回补齐到4位
                    return code.zfill(4)

            # 匹配其他格式的股票代码
            other_patterns = [r'(?<!\w)([A-Z]{1,5})(?!\w)',  # 字母代码
                r'(?<!\d)(\d{6})(?!\d)'  # 6位数字代码
            ]

            for pattern in other_patterns:
                matches = re.findall(pattern, question)
                if matches:
                    return matches[0]

            return None

        except Exception as e:
            logger.error(f"提取股票代码失败: {e}")
            return None

    def _infer_field_category(self, question: str) -> str:
        """
        推断字段分类
        
        Args:
            question: 用户问题
            
        Returns:
            str: 推断的字段分类
        """
        try:
            question_lower = question.lower()

            # 财务相关关键词
            financial_keywords = ["股本", "募资", "净资产", "价格", "比例", "折让", "资金", "用途"]

            # 流程相关关键词
            process_keywords = ["日期", "时间", "批准", "寄发", "接纳", "认购", "结果", "流程"]

            financial_score = sum(1 for kw in financial_keywords if kw in question_lower)
            process_score = sum(1 for kw in process_keywords if kw in question_lower)

            if financial_score > process_score:
                return "financial_stock"
            else:
                return "process_result"

        except Exception as e:
            logger.error(f"推断字段分类失败: {e}")
            return "financial_stock"  # 默认返回财务分类

    async def _generate_target_fields(self, question: str, field_category: str) -> List[str]:
        """
        使用LLM生成目标字段
        
        Args:
            question: 用户问题
            field_category: 字段分类
            
        Returns:
            List[str]: 生成的目标字段列表
        """
        try:
            # 构建提示词
            if field_category == "financial_stock":
                field_examples = ["effective_subscription_shares", "total_subscription_shares", "subscription_ratio",
                    "rights_price", "discount_rate", "fund_usage", "net_proceeds"]
            else:
                field_examples = ["announcement_date", "rights_issue_date", "application_deadline", "acceptance_result",
                    "subscription_result", "acceptance_ratio"]

            system_prompt = f"""你是供股数据分析专家。根据用户问题，从以下字段中选择最相关的3-5个字段：

                    字段分类: {field_category}
                    可选字段: {', '.join(field_examples)}
                    
                    请只返回字段名称，用逗号分隔，不需要其他说明。"""

            user_prompt = f"用户问题: {question}"

            messages = [ChatMessage(role="system", content=system_prompt),
                ChatMessage(role="user", content=user_prompt)]

            response = await self.llm_client.chat(messages, temperature=0.1, max_tokens=200)

            # 解析响应
            field_text = response.content.strip()
            target_fields = [field.strip() for field in field_text.split(',') if field.strip()]

            # 过滤有效字段
            valid_fields = [field for field in target_fields if field in field_examples]

            if not valid_fields:
                # 降级到默认字段
                valid_fields = field_examples[:3]

            logger.info(f"生成目标字段: {valid_fields}")
            return valid_fields

        except Exception as e:
            logger.error(f"生成目标字段失败: {e}")
            # 返回默认字段
            if field_category == "financial_stock":
                return ["effective_subscription_shares", "subscription_ratio", "rights_price"]
            else:
                return ["announcement_date", "acceptance_result", "subscription_result"]

    async def _retrieve_documents(self, parsed_query: RAGQuery):
        """
        检索相关文档
        
        Args:
            parsed_query: 解析后的查询
            
        Returns:
            检索结果
        """
        try:
            # 检查是否可以使用高级检索引擎
            if (self.retrieval_engine is not None and RetrievalRequest is not None and parsed_query.stock_code):

                # 使用高级检索引擎
                retrieval_request = RetrievalRequest(stock_code=parsed_query.stock_code,
                    field_category=parsed_query.field_category or "financial_stock",
                    target_fields=parsed_query.target_fields or [], context_info=parsed_query.context_info,
                    retrieval_params={"top_k": self.max_retrieval_docs})

                result = await asyncio.wait_for(self.retrieval_engine.retrieve_documents(retrieval_request),
                    timeout=self.processing_timeout * 0.6  # 60%的时间用于检索
                )

                logger.info(f"文档检索完成: {len(result.retrieved_documents)}个文档")
                return result
            else:
                # 使用降级策略
                return await self._fallback_retrieval(parsed_query)

        except asyncio.TimeoutError:
            logger.warning("文档检索超时，使用降级策略")
            return await self._fallback_retrieval(parsed_query)
        except Exception as e:
            logger.error(f"文档检索失败: {e}")
            return await self._fallback_retrieval(parsed_query)

    async def _fallback_retrieval(self, parsed_query: RAGQuery):
        """
        降级检索策略
        
        Args:
            parsed_query: 解析后的查询
            
        Returns:
            降级检索结果
        """
        try:
            logger.info("使用降级检索策略")

            # 构建搜索过滤条件
            filters = {}
            if parsed_query.stock_code:
                filters["stock_code"] = parsed_query.stock_code

            # 执行语义搜索
            search_results = await self.vector_search_tool.semantic_search(query=parsed_query.question,
                top_k=self.max_retrieval_docs, score_threshold=0.6, filters=filters)

            # 转换为标准格式
            documents = []
            for result in search_results:
                doc = {"id": result.id, "content": result.content, "score": result.score, "metadata": result.metadata,
                    "retrieval_score": result.score, "search_source": "fallback_semantic"}
                documents.append(doc)

            # 创建模拟的检索结果
            class MockRetrievalResult:
                def __init__(self, retrieved_documents, field_groups, query_generation_metadata, retrieval_statistics,
                             processing_time):
                    self.retrieved_documents = retrieved_documents
                    self.field_groups = field_groups
                    self.query_generation_metadata = query_generation_metadata
                    self.retrieval_statistics = retrieval_statistics
                    self.processing_time = processing_time

            return MockRetrievalResult(retrieved_documents=documents, field_groups={"default": documents},
                query_generation_metadata={"fallback": True},
                retrieval_statistics={"fallback_search": True, "document_count": len(documents)}, processing_time=0.0)

        except Exception as e:
            logger.error(f"降级检索失败: {e}")

            # 返回空结果
            class MockRetrievalResult:
                def __init__(self, retrieved_documents, field_groups, query_generation_metadata, retrieval_statistics,
                             processing_time):
                    self.retrieved_documents = retrieved_documents
                    self.field_groups = field_groups
                    self.query_generation_metadata = query_generation_metadata
                    self.retrieval_statistics = retrieval_statistics
                    self.processing_time = processing_time

            return MockRetrievalResult(retrieved_documents=[], field_groups={},
                query_generation_metadata={"error": str(e)}, retrieval_statistics={"error": True}, processing_time=0.0)

    async def _rerank_documents(self, parsed_query: RAGQuery, documents: List[Dict[str, Any]]):
        """
        重排文档
        
        Args:
            parsed_query: 解析后的查询
            documents: 待重排文档
            
        Returns:
            重排结果
        """
        try:
            # 检查是否可以使用重排引擎
            if (self.rerank_engine is not None and RerankRequest is not None):
                rerank_request = RerankRequest(query=parsed_query.question, documents=documents,
                    field_category=parsed_query.field_category or "financial_stock",
                    target_fields=parsed_query.target_fields or [], top_k=min(self.max_rerank_docs, len(documents)),
                    score_threshold=parsed_query.score_threshold)

                result = await asyncio.wait_for(self.rerank_engine.rerank_documents(rerank_request),
                    timeout=self.processing_timeout * 0.3  # 30%的时间用于重排
                )

                logger.info(f"文档重排完成: {len(result.reranked_documents)}个文档")
                return result
            else:
                logger.warning("重排引擎不可用，跳过重排")
                return None

        except asyncio.TimeoutError:
            logger.warning("文档重排超时")
            return None
        except Exception as e:
            logger.error(f"文档重排失败: {e}")
            return None

    async def _generate_answer(self, parsed_query: RAGQuery, documents: List[Dict[str, Any]]) -> str:
        """
        生成答案
        
        Args:
            parsed_query: 解析后的查询
            documents: 参考文档
            
        Returns:
            str: 生成的答案
        """
        try:
            if not documents:
                return "很抱歉，未找到相关的文档信息来回答您的问题。"

            # 构建上下文
            context_pieces = []
            for i, doc in enumerate(documents[:5], 1):  # 最多使用前5个文档
                content = doc.get("content", "").strip()
                if content:
                    context_pieces.append(f"文档{i}: {content[:500]}...")  # 限制长度

            context = "\n\n".join(context_pieces)

            # 构建系统提示词
            system_prompt = """你是专业的港股供股分析专家。基于提供的文档内容，准确回答用户关于供股的问题。

                回答要求：
                1. 基于文档内容提供准确信息
                2. 如果文档中没有相关信息，明确说明
                3. 提供具体的数字和比例（如有）
                4. 回答要简洁清晰，重点突出
                5. 如涉及风险提示，请适当说明
                
                请确保回答客观、准确，避免推测和臆断。"""

            user_prompt = f"""基于以下文档内容，回答用户问题：
                
                用户问题: {parsed_query.question}
                
                参考文档:
                {context}
                
                请基于上述文档内容回答问题："""

            messages = [ChatMessage(role="system", content=system_prompt),
                ChatMessage(role="user", content=user_prompt)]

            response = await asyncio.wait_for(
                self.llm_client.chat(messages, temperature=0.1, max_tokens=self.answer_max_tokens),
                timeout=self.processing_timeout * 0.3  # 30%的时间用于生成
            )

            answer = response.content.strip()

            # 添加置信度说明
            confidence_note = f"\n\n(本回答基于{len(documents)}个相关文档生成)"

            return answer + confidence_note

        except asyncio.TimeoutError:
            logger.warning("答案生成超时")
            return "答案生成超时，请稍后重试。"
        except Exception as e:
            logger.error(f"答案生成失败: {e}")
            return f"答案生成失败: {str(e)}"

    def _calculate_confidence(self, documents: List[Dict[str, Any]], rerank_result) -> float:
        """
        计算置信度分数
        
        Args:
            documents: 最终文档列表
            rerank_result: 重排结果
            
        Returns:
            float: 置信度分数 (0.0-1.0)
        """
        try:
            if not documents:
                return 0.0

            # 基础置信度：基于文档数量
            doc_count_score = min(1.0, len(documents) / 5.0)

            # 相关性置信度：基于文档分数
            avg_score = sum(doc.get("retrieval_score", 0.0) for doc in documents) / len(documents)
            relevance_score = min(1.0, avg_score)

            # 重排置信度：如果有重排结果
            rerank_score = 0.8  # 默认值
            if rerank_result and rerank_result.rerank_scores:
                avg_rerank_score = sum(rerank_result.rerank_scores) / len(rerank_result.rerank_scores)
                rerank_score = min(1.0, avg_rerank_score)

            # 综合置信度
            confidence = (doc_count_score * 0.3 + relevance_score * 0.4 + rerank_score * 0.3)

            return round(confidence, 3)

        except Exception as e:
            logger.error(f"计算置信度失败: {e}")
            return 0.5

    def _build_processing_metadata(self, parsed_query, retrieval_result, rerank_result, processing_time) -> Dict[
        str, Any]:
        """
        构建处理元数据
        
        Args:
            parsed_query: 解析后的查询
            retrieval_result: 检索结果
            rerank_result: 重排结果
            processing_time: 处理耗时
            
        Returns:
            Dict[str, Any]: 处理元数据
        """
        try:
            metadata = {"query_parsing": {"extracted_stock_code": parsed_query.stock_code,
                "inferred_field_category": parsed_query.field_category,
                "generated_target_fields": parsed_query.target_fields},
                "retrieval_stats": {"documents_retrieved": len(retrieval_result.retrieved_documents),
                    "retrieval_time": retrieval_result.processing_time,
                    "cache_hit": getattr(retrieval_result, 'cache_hit', False)},
                "rerank_stats": {"enabled": rerank_result is not None,
                    "documents_reranked": len(rerank_result.reranked_documents) if rerank_result else 0,
                    "rerank_time": rerank_result.processing_time if rerank_result else 0.0,
                    "cache_hit": getattr(rerank_result, 'cache_hit', False) if rerank_result else False},
                "performance": {"total_processing_time": processing_time, "answer_generation_time": processing_time - (
                        retrieval_result.processing_time + (rerank_result.processing_time if rerank_result else 0.0))},
                "configuration": {"max_retrieval_docs": self.max_retrieval_docs,
                    "max_rerank_docs": self.max_rerank_docs, "score_threshold": parsed_query.score_threshold}}

            return metadata

        except Exception as e:
            logger.error(f"构建处理元数据失败: {e}")
            return {"error": str(e)}

    def _create_fallback_result(self, rag_query: RAGQuery, error: str, processing_time: float) -> RAGResult:
        """
        创建降级结果
        
        Args:
            rag_query: 原始查询
            error: 错误信息
            processing_time: 处理耗时
            
        Returns:
            RAGResult: 降级结果
        """
        logger.info("创建降级RAG结果")

        return RAGResult(question=rag_query.question,
            answer="很抱歉，处理您的问题时遇到了技术问题。请稍后重试或联系技术支持。", retrieved_documents=[],
            reranked_documents=[], confidence_score=0.0,
            processing_metadata={"error": error, "fallback": True, "processing_time": processing_time},
            processing_time=processing_time)

    def _get_cached_result(self, rag_query: RAGQuery) -> Optional[RAGResult]:
        """获取缓存结果"""
        try:
            cache_key = self._generate_cache_key(rag_query)
            if cache_key in self._rag_cache:
                cached_result, cache_time = self._rag_cache[cache_key]
                if datetime.now() - cache_time < timedelta(seconds=self.cache_ttl):
                    return cached_result
            return None
        except Exception:
            return None

    def _cache_result(self, rag_query: RAGQuery, result: RAGResult):
        """缓存结果"""
        try:
            cache_key = self._generate_cache_key(rag_query)
            self._rag_cache[cache_key] = (result, datetime.now())

            # 清理过期缓存
            self._cleanup_expired_cache()
        except Exception as e:
            logger.warning(f"缓存RAG结果失败: {e}")

    def _generate_cache_key(self, rag_query: RAGQuery) -> str:
        """生成缓存键"""
        key_components = [rag_query.question, str(rag_query.stock_code or ""), str(rag_query.field_category or ""),
            ",".join(sorted(rag_query.target_fields or [])), str(rag_query.top_k), str(rag_query.score_threshold),
            str(rag_query.enable_rerank)]
        return ":".join(key_components)

    def _cleanup_expired_cache(self):
        """清理过期缓存"""
        try:
            current_time = datetime.now()
            ttl_delta = timedelta(seconds=self.cache_ttl)

            expired_keys = [key for key, (_, cache_time) in self._rag_cache.items() if
                current_time - cache_time > ttl_delta]
            for key in expired_keys:
                del self._rag_cache[key]

        except Exception as e:
            logger.warning(f"清理过期缓存失败: {e}")

    async def close(self):
        """清理资源"""
        try:
            if self.retrieval_engine:
                await self.retrieval_engine.close()

            if self.rerank_engine:
                await self.rerank_engine.close()

            if self.vector_search_tool:
                await self.vector_search_tool.close()

            # 清理缓存
            self._rag_cache.clear()

            logger.info("增强RAG工具资源清理完成")
        except Exception as e:
            logger.error(f"清理增强RAG工具资源失败: {e}")


# 便捷函数
async def rag_query(question: str, **kwargs) -> RAGResult:
    """
    便捷函数：执行RAG查询
    
    Args:
        question: 用户问题
        **kwargs: 其他查询参数
        
    Returns:
        RAGResult: RAG查询结果
    """
    rag_tool = EnhancedRAGTool()
    try:
        await rag_tool.initialize()

        query = RAGQuery(question=question, **kwargs)
        return await rag_tool.query(query)
    finally:
        await rag_tool.close()


async def simple_rag_query(question: str, stock_code: str = None) -> str:
    """
    便捷函数：简单RAG查询，只返回答案
    
    Args:
        question: 用户问题
        stock_code: 股票代码（可选）
        
    Returns:
        str: 生成的答案
    """
    result = await rag_query(question, stock_code=stock_code)
    return result.answer
