"""
专家知识库系统
基于PDF公告内容构建领域知识库，提供智能知识检索和推荐
"""

import logging
from typing import Dict, List, Any, Optional, Tuple
from datetime import datetime, timedelta
import json
import asyncio
from collections import defaultdict
import numpy as np

from services.embeddings.siliconflow_client import SiliconFlowEmbeddingClient
from services.tools.vector_search_tool import VectorSearchTool
from services.tools.clickhouse_query_tool import ClickHouseQueryTool

logger = logging.getLogger(__name__)


class KnowledgeEntry:
    """知识条目"""
    
    def __init__(self, 
                 entry_id: str,
                 content: str,
                 source_type: str,
                 source_id: str,
                 category: str,
                 keywords: List[str],
                 confidence: float = 1.0,
                 created_time: datetime = None):
        self.entry_id = entry_id
        self.content = content
        self.source_type = source_type  # pdf, csv, manual等
        self.source_id = source_id
        self.category = category  # rights_issue, placement, consolidation, market等
        self.keywords = keywords
        self.confidence = confidence
        self.created_time = created_time or datetime.now()
        self.access_count = 0
        self.last_accessed = None
        
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "entry_id": self.entry_id,
            "content": self.content,
            "source_type": self.source_type,
            "source_id": self.source_id,
            "category": self.category,
            "keywords": self.keywords,
            "confidence": self.confidence,
            "created_time": self.created_time.isoformat(),
            "access_count": self.access_count,
            "last_accessed": self.last_accessed.isoformat() if self.last_accessed else None
        }


class KnowledgeBase:
    """专家知识库系统"""
    
    def __init__(self):
        """初始化知识库"""
        self.embedding_client = SiliconFlowEmbeddingClient()
        self.vector_search = VectorSearchTool()
        self.db_tool = ClickHouseQueryTool()
        
        # 知识库配置
        self.knowledge_categories = {
            "rights_issue": "供股相关知识",
            "placement": "配股相关知识", 
            "consolidation": "合股相关知识",
            "market": "市场环境知识",
            "regulatory": "监管政策知识",
            "financial": "财务分析知识",
            "risk": "风险评估知识",
            "general": "通用金融知识"
        }
        
        self.knowledge_cache = {}
        self.similarity_threshold = 0.7
        
        logger.info("专家知识库系统初始化完成")
    
    async def build_knowledge_base(self, 
                                 pdf_documents: List[Dict[str, Any]] = None,
                                 csv_events: List[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        构建知识库
        
        Args:
            pdf_documents: PDF文档列表
            csv_events: CSV事件列表
            
        Returns:
            构建结果
        """
        try:
            logger.info("开始构建专家知识库")
            
            build_stats = {
                "pdf_entries": 0,
                "csv_entries": 0,
                "total_entries": 0,
                "categories": defaultdict(int),
                "start_time": datetime.now().isoformat()
            }
            
            # 1. 从PDF文档中提取知识
            if pdf_documents is None:
                pdf_documents = await self._load_pdf_documents()
            
            pdf_entries = await self._extract_knowledge_from_pdfs(pdf_documents)
            build_stats["pdf_entries"] = len(pdf_entries)
            
            # 2. 从CSV事件中提取知识
            if csv_events is None:
                csv_events = await self._load_csv_events()
            
            csv_entries = await self._extract_knowledge_from_csvs(csv_events)
            build_stats["csv_entries"] = len(csv_entries)
            
            # 3. 合并所有知识条目
            all_entries = pdf_entries + csv_entries
            build_stats["total_entries"] = len(all_entries)
            
            # 4. 分类统计
            for entry in all_entries:
                build_stats["categories"][entry.category] += 1
            
            # 5. 向量化和存储
            storage_result = await self._store_knowledge_entries(all_entries)
            
            # 6. 构建索引
            index_result = await self._build_knowledge_index(all_entries)
            
            build_stats.update({
                "storage_result": storage_result,
                "index_result": index_result,
                "end_time": datetime.now().isoformat()
            })
            
            logger.info(f"知识库构建完成，共生成 {build_stats['total_entries']} 个知识条目")
            return build_stats
            
        except Exception as e:
            logger.error(f"知识库构建失败: {e}")
            return {"error": f"知识库构建过程中发生错误: {str(e)}"}
    
    async def search_knowledge(self, 
                             query: str,
                             category: str = None,
                             limit: int = 10,
                             include_context: bool = True) -> List[Dict[str, Any]]:
        """
        搜索知识库
        
        Args:
            query: 查询文本
            category: 知识类别
            limit: 返回结果数量
            include_context: 是否包含上下文
            
        Returns:
            知识搜索结果
        """
        try:
            logger.info(f"搜索知识库: {query[:50]}...")
            
            # 1. 语义搜索
            search_results = await self.vector_search.semantic_search(
                query_text=query,
                collection_name="pdf_embeddings_v2",
                limit=limit * 2,  # 获取更多候选
                metadata_filter={"document_type": category} if category else None
            )
            
            # 2. 过滤和排序
            filtered_results = []
            for result in search_results:
                if result.get("score", 0) >= self.similarity_threshold:
                    knowledge_entry = await self._create_knowledge_entry_from_result(result)
                    filtered_results.append(knowledge_entry)
            
            # 3. 限制返回数量
            final_results = filtered_results[:limit]
            
            # 4. 添加上下文信息
            if include_context:
                for result in final_results:
                    context = await self._get_knowledge_context(result)
                    result["context"] = context
            
            # 5. 更新访问统计
            await self._update_access_stats(final_results, query)
            
            logger.info(f"知识搜索完成，返回 {len(final_results)} 个相关条目")
            return final_results
            
        except Exception as e:
            logger.error(f"知识搜索失败: {e}")
            return []
    
    async def get_expert_knowledge(self, 
                                 expert_type: str,
                                 context: Dict[str, Any] = None) -> Dict[str, Any]:
        """
        获取专家相关知识
        
        Args:
            expert_type: 专家类型
            context: 上下文信息
            
        Returns:
            专家知识包
        """
        try:
            logger.info(f"获取专家知识: {expert_type}")
            
            # 1. 确定知识类别
            knowledge_category = self._map_expert_to_category(expert_type)
            
            # 2. 构建查询
            query = self._build_expert_query(expert_type, context)
            
            # 3. 搜索相关知识
            knowledge_results = await self.search_knowledge(
                query=query,
                category=knowledge_category,
                limit=20
            )
            
            # 4. 分类整理知识
            categorized_knowledge = self._categorize_knowledge(knowledge_results)
            
            # 5. 生成知识摘要
            knowledge_summary = await self._generate_knowledge_summary(
                knowledge_results, expert_type
            )
            
            # 6. 推荐相关案例
            similar_cases = await self._find_similar_cases(
                expert_type, context, limit=5
            )
            
            expert_knowledge = {
                "expert_type": expert_type,
                "knowledge_category": knowledge_category,
                "query": query,
                "total_entries": len(knowledge_results),
                "categorized_knowledge": categorized_knowledge,
                "knowledge_summary": knowledge_summary,
                "similar_cases": similar_cases,
                "retrieval_time": datetime.now().isoformat()
            }
            
            logger.info(f"专家知识获取完成: {len(knowledge_results)} 个相关条目")
            return expert_knowledge
            
        except Exception as e:
            logger.error(f"获取专家知识失败: {e}")
            return {"error": f"专家知识获取过程中发生错误: {str(e)}"}
    
    async def update_knowledge_base(self, 
                                  new_documents: List[Dict[str, Any]],
                                  update_type: str = "incremental") -> Dict[str, Any]:
        """
        更新知识库
        
        Args:
            new_documents: 新文档列表
            update_type: 更新类型 (incremental/full)
            
        Returns:
            更新结果
        """
        try:
            logger.info(f"更新知识库: {update_type} 模式")
            
            if update_type == "full":
                # 全量更新
                return await self.build_knowledge_base(new_documents)
            else:
                # 增量更新
                new_entries = await self._extract_knowledge_from_pdfs(new_documents)
                storage_result = await self._store_knowledge_entries(new_entries)
                
                return {
                    "update_type": "incremental",
                    "new_entries": len(new_entries),
                    "storage_result": storage_result,
                    "update_time": datetime.now().isoformat()
                }
                
        except Exception as e:
            logger.error(f"知识库更新失败: {e}")
            return {"error": f"知识库更新过程中发生错误: {str(e)}"}
    
    # 私有方法 - 数据加载
    async def _load_pdf_documents(self) -> List[Dict[str, Any]]:
        """加载PDF文档"""
        try:
            # 从ClickHouse加载PDF文档信息
            query = """
            SELECT 
                doc_id,
                stock_code,
                document_type,
                file_path,
                company_name,
                announcement_date,
                processed_time
            FROM hkex_analysis.pdf_documents
            WHERE processed_time IS NOT NULL
            ORDER BY announcement_date DESC
            LIMIT 1000
            """
            
            result = await self.db_tool.execute_query(query)
            return result.data if result and result.data else []
            
        except Exception as e:
            logger.error(f"加载PDF文档失败: {e}")
            return []
    
    async def _load_csv_events(self) -> List[Dict[str, Any]]:
        """加载CSV事件数据"""
        try:
            events = []
            
            # 加载供股事件
            rights_query = """
            SELECT 
                stock_code,
                company_name,
                announcement_date,
                subscription_ratio,
                subscription_price,
                'rights_issue' as event_type
            FROM hkex_analysis.rights_issue
            ORDER BY announcement_date DESC
            LIMIT 500
            """
            
            rights_result = await self.db_tool.execute_query(rights_query)
            if rights_result and rights_result.data:
                events.extend(rights_result.data)
            
            # 加载配股事件
            placement_query = """
            SELECT 
                stock_code,
                company_name,
                announcement_date,
                placement_price,
                placement_shares,
                'placement' as event_type
            FROM hkex_analysis.placement
            ORDER BY announcement_date DESC
            LIMIT 500
            """
            
            placement_result = await self.db_tool.execute_query(placement_query)
            if placement_result and placement_result.data:
                events.extend(placement_result.data)
            
            # 加载合股事件
            consolidation_query = """
            SELECT 
                stock_code,
                company_name,
                announcement_date,
                consolidation_ratio,
                'consolidation' as event_type
            FROM hkex_analysis.consolidation
            ORDER BY announcement_date DESC
            LIMIT 500
            """
            
            consolidation_result = await self.db_tool.execute_query(consolidation_query)
            if consolidation_result and consolidation_result.data:
                events.extend(consolidation_result.data)
            
            return events
            
        except Exception as e:
            logger.error(f"加载CSV事件失败: {e}")
            return []
    
    # 私有方法 - 知识提取
    async def _extract_knowledge_from_pdfs(self, pdf_documents: List[Dict[str, Any]]) -> List[KnowledgeEntry]:
        """从PDF文档中提取知识"""
        try:
            knowledge_entries = []
            
            for doc in pdf_documents:
                # 加载文档内容
                content_chunks = await self._load_document_content(doc["doc_id"])
                
                # 从每个chunk中提取知识
                for chunk in content_chunks:
                    entry = await self._create_knowledge_entry_from_chunk(chunk, doc)
                    if entry:
                        knowledge_entries.append(entry)
            
            logger.info(f"从PDF文档中提取了 {len(knowledge_entries)} 个知识条目")
            return knowledge_entries
            
        except Exception as e:
            logger.error(f"PDF知识提取失败: {e}")
            return []
    
    async def _extract_knowledge_from_csvs(self, csv_events: List[Dict[str, Any]]) -> List[KnowledgeEntry]:
        """从CSV事件中提取知识"""
        try:
            knowledge_entries = []
            
            for event in csv_events:
                entry = await self._create_knowledge_entry_from_event(event)
                if entry:
                    knowledge_entries.append(entry)
            
            logger.info(f"从CSV事件中提取了 {len(knowledge_entries)} 个知识条目")
            return knowledge_entries
            
        except Exception as e:
            logger.error(f"CSV知识提取失败: {e}")
            return []
    
    async def _load_document_content(self, doc_id: str) -> List[Dict[str, Any]]:
        """加载文档内容"""
        try:
            query = f"""
            SELECT 
                chunk_id,
                text_content,
                chunk_index,
                token_count
            FROM hkex_analysis.pdf_chunks
            WHERE doc_id = '{doc_id}'
            ORDER BY chunk_index
            """
            
            result = await self.db_tool.execute_query(query)
            return result.data if result and result.data else []
            
        except Exception as e:
            logger.error(f"加载文档内容失败: {e}")
            return []
    
    async def _create_knowledge_entry_from_chunk(self, chunk: Dict[str, Any], doc: Dict[str, Any]) -> Optional[KnowledgeEntry]:
        """从文档块创建知识条目"""
        try:
            # 过滤低质量内容
            if not chunk.get("text_content") or len(chunk["text_content"]) < 50:
                return None
            
            # 生成知识条目ID
            entry_id = f"pdf_{doc['doc_id']}_{chunk['chunk_id']}"
            
            # 确定类别
            category = self._determine_category_from_document_type(doc.get("document_type", "general"))
            
            # 提取关键词
            keywords = await self._extract_keywords(chunk["text_content"])
            
            # 计算信心度
            confidence = self._calculate_content_confidence(chunk["text_content"], doc)
            
            entry = KnowledgeEntry(
                entry_id=entry_id,
                content=chunk["text_content"],
                source_type="pdf",
                source_id=doc["doc_id"],
                category=category,
                keywords=keywords,
                confidence=confidence
            )
            
            return entry
            
        except Exception as e:
            logger.error(f"创建PDF知识条目失败: {e}")
            return None
    
    async def _create_knowledge_entry_from_event(self, event: Dict[str, Any]) -> Optional[KnowledgeEntry]:
        """从事件创建知识条目"""
        try:
            event_type = event.get("event_type", "general")
            
            # 生成知识描述
            content = self._generate_event_knowledge_content(event)
            
            if not content:
                return None
            
            # 生成知识条目ID
            entry_id = f"csv_{event_type}_{event.get('stock_code', 'unknown')}_{event.get('announcement_date', 'unknown')}"
            
            # 提取关键词
            keywords = [event_type, event.get("stock_code", ""), event.get("company_name", "")]
            keywords = [k for k in keywords if k]
            
            entry = KnowledgeEntry(
                entry_id=entry_id,
                content=content,
                source_type="csv",
                source_id=f"{event_type}_{event.get('stock_code', '')}",
                category=event_type,
                keywords=keywords,
                confidence=0.9  # CSV数据置信度较高
            )
            
            return entry
            
        except Exception as e:
            logger.error(f"创建CSV知识条目失败: {e}")
            return None
    
    def _generate_event_knowledge_content(self, event: Dict[str, Any]) -> str:
        """生成事件知识内容"""
        try:
            event_type = event.get("event_type")
            
            if event_type == "rights_issue":
                return f"""
{event.get('company_name', '')} ({event.get('stock_code', '')}) 供股事件：
- 公告日期：{event.get('announcement_date', '')}
- 供股比例：{event.get('subscription_ratio', '')}
- 供股价格：{event.get('subscription_price', '')}
- 这是一个供股案例，投资者可以按比例认购新股。
"""
            elif event_type == "placement":
                return f"""
{event.get('company_name', '')} ({event.get('stock_code', '')}) 配股事件：
- 公告日期：{event.get('announcement_date', '')}
- 配股价格：{event.get('placement_price', '')}
- 配股数量：{event.get('placement_shares', '')}
- 这是一个配股案例，通常向特定投资者发行新股。
"""
            elif event_type == "consolidation":
                return f"""
{event.get('company_name', '')} ({event.get('stock_code', '')}) 合股事件：
- 公告日期：{event.get('announcement_date', '')}
- 合股比例：{event.get('consolidation_ratio', '')}
- 这是一个股份合并案例，多股合并为少股。
"""
            
            return ""
            
        except Exception as e:
            logger.error(f"生成事件知识内容失败: {e}")
            return ""
    
    # 辅助方法
    def _determine_category_from_document_type(self, document_type: str) -> str:
        """从文档类型确定知识类别"""
        type_mapping = {
            "供股": "rights_issue",
            "配股": "placement", 
            "合股": "consolidation",
            "公告及通告": "general",
            "业绩": "financial"
        }
        return type_mapping.get(document_type, "general")
    
    async def _extract_keywords(self, content: str) -> List[str]:
        """提取关键词"""
        try:
            # 简化实现：基于常见金融术语
            financial_keywords = [
                "供股", "配股", "合股", "股价", "股份", "认购", "发行",
                "投资", "收益", "风险", "市场", "业绩", "财务", "资产",
                "负债", "现金流", "盈利", "亏损", "增长", "下跌"
            ]
            
            found_keywords = []
            content_lower = content.lower()
            
            for keyword in financial_keywords:
                if keyword in content or keyword.lower() in content_lower:
                    found_keywords.append(keyword)
            
            return found_keywords[:10]  # 限制数量
            
        except Exception as e:
            logger.error(f"关键词提取失败: {e}")
            return []
    
    def _calculate_content_confidence(self, content: str, doc: Dict[str, Any]) -> float:
        """计算内容置信度"""
        try:
            confidence = 0.5  # 基础置信度
            
            # 基于内容长度
            if len(content) > 200:
                confidence += 0.1
            if len(content) > 500:
                confidence += 0.1
            
            # 基于文档类型
            if doc.get("document_type") in ["供股", "配股", "合股"]:
                confidence += 0.2
            
            # 基于时间新近性
            if doc.get("announcement_date"):
                try:
                    announcement_date = datetime.fromisoformat(str(doc["announcement_date"]))
                    days_ago = (datetime.now() - announcement_date).days
                    if days_ago < 30:
                        confidence += 0.1
                    elif days_ago < 90:
                        confidence += 0.05
                except:
                    pass
            
            return min(1.0, confidence)
            
        except Exception as e:
            logger.error(f"置信度计算失败: {e}")
            return 0.5
    
    # 存储和索引方法
    async def _store_knowledge_entries(self, entries: List[KnowledgeEntry]) -> Dict[str, Any]:
        """存储知识条目"""
        try:
            # 这里应该将知识条目存储到专门的知识库表中
            # 暂时返回成功状态
            logger.info(f"存储 {len(entries)} 个知识条目")
            return {
                "stored_count": len(entries),
                "storage_time": datetime.now().isoformat()
            }
            
        except Exception as e:
            logger.error(f"知识条目存储失败: {e}")
            return {"error": str(e)}
    
    async def _build_knowledge_index(self, entries: List[KnowledgeEntry]) -> Dict[str, Any]:
        """构建知识索引"""
        try:
            # 构建类别索引
            category_index = defaultdict(list)
            keyword_index = defaultdict(list)
            
            for entry in entries:
                category_index[entry.category].append(entry.entry_id)
                for keyword in entry.keywords:
                    keyword_index[keyword].append(entry.entry_id)
            
            return {
                "category_count": len(category_index),
                "keyword_count": len(keyword_index),
                "index_time": datetime.now().isoformat()
            }
            
        except Exception as e:
            logger.error(f"知识索引构建失败: {e}")
            return {"error": str(e)}
    
    # 搜索和推荐方法
    async def _create_knowledge_entry_from_result(self, result: Dict[str, Any]) -> Dict[str, Any]:
        """从搜索结果创建知识条目"""
        return {
            "content": result.get("text_content", ""),
            "score": result.get("score", 0.0),
            "source": result.get("metadata", {}),
            "relevance": "high" if result.get("score", 0) > 0.8 else "medium"
        }
    
    async def _get_knowledge_context(self, result: Dict[str, Any]) -> Dict[str, Any]:
        """获取知识上下文"""
        return {
            "related_documents": [],
            "similar_cases": [],
            "usage_frequency": 0,
            "last_updated": datetime.now().isoformat()
        }
    
    async def _update_access_stats(self, results: List[Dict[str, Any]], query: str):
        """更新访问统计"""
        try:
            # 这里应该更新知识条目的访问统计
            logger.debug(f"更新访问统计: {len(results)} 个结果")
        except Exception as e:
            logger.error(f"访问统计更新失败: {e}")
    
    # 专家知识获取方法
    def _map_expert_to_category(self, expert_type: str) -> str:
        """映射专家类型到知识类别"""
        expert_mapping = {
            "rights_issue": "rights_issue",
            "placement": "placement",
            "consolidation": "consolidation", 
            "market": "market",
            "summary": "general"
        }
        return expert_mapping.get(expert_type, "general")
    
    def _build_expert_query(self, expert_type: str, context: Dict[str, Any] = None) -> str:
        """构建专家查询"""
        base_queries = {
            "rights_issue": "供股 认购 股东权益 稀释",
            "placement": "配股 发行 机构投资者",
            "consolidation": "合股 股份整合 比例",
            "market": "市场环境 行业背景 政策影响",
            "summary": "综合分析 投资建议"
        }
        
        base_query = base_queries.get(expert_type, "金融分析")
        
        if context:
            stock_code = context.get("stock_code", "")
            company_name = context.get("company_name", "")
            if stock_code or company_name:
                base_query += f" {stock_code} {company_name}"
        
        return base_query
    
    def _categorize_knowledge(self, knowledge_results: List[Dict[str, Any]]) -> Dict[str, List[Dict[str, Any]]]:
        """分类整理知识"""
        categorized = defaultdict(list)
        
        for result in knowledge_results:
            relevance = result.get("relevance", "medium")
            categorized[relevance].append(result)
        
        return dict(categorized)
    
    async def _generate_knowledge_summary(self, knowledge_results: List[Dict[str, Any]], expert_type: str) -> str:
        """生成知识摘要"""
        try:
            if not knowledge_results:
                return f"未找到与{expert_type}相关的知识内容"
            
            high_relevance_count = len([r for r in knowledge_results if r.get("relevance") == "high"])
            total_count = len(knowledge_results)
            
            summary = f"找到 {total_count} 个相关知识条目，其中 {high_relevance_count} 个高相关性条目。"
            
            if high_relevance_count > 0:
                summary += "这些知识可以为分析提供重要的背景信息和参考案例。"
            
            return summary
            
        except Exception as e:
            logger.error(f"知识摘要生成失败: {e}")
            return "知识摘要生成失败"
    
    async def _find_similar_cases(self, expert_type: str, context: Dict[str, Any], limit: int = 5) -> List[Dict[str, Any]]:
        """查找相似案例"""
        try:
            # 简化实现：基于专家类型和上下文查找相似案例
            if not context:
                return []
            
            stock_code = context.get("stock_code", "")
            action_type = context.get("action_type", expert_type)
            
            # 构建相似案例查询
            similar_query = f"{action_type} 案例 {stock_code}"
            
            similar_results = await self.search_knowledge(
                query=similar_query,
                category=expert_type,
                limit=limit,
                include_context=False
            )
            
            return similar_results
            
        except Exception as e:
            logger.error(f"相似案例查找失败: {e}")
            return []
    
    async def close(self):
        """关闭知识库资源"""
        try:
            if hasattr(self.vector_search, 'close'):
                await self.vector_search.close()
            if hasattr(self.db_tool, 'close_connection'):
                await self.db_tool.close_connection()
            
            logger.info("专家知识库资源已释放")
            
        except Exception as e:
            logger.error(f"关闭知识库资源失败: {e}")
