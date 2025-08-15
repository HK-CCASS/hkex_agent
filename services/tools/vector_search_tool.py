"""
Milvus向量搜索工具
为Agent提供语义搜索和相似案例检索功能
"""

import logging
import asyncio
from typing import Dict, List, Any, Optional, Tuple
from dataclasses import dataclass
import json
import warnings

# 抑制 protobuf 兼容性警告
warnings.filterwarnings('ignore', category=UserWarning, module='google.protobuf.runtime_version')

from pymilvus import connections, Collection, utility
from services.embeddings.siliconflow_client import SiliconFlowEmbeddingClient

logger = logging.getLogger(__name__)


@dataclass
class SearchResult:
    """搜索结果数据类"""
    id: str
    score: float
    metadata: Dict[str, Any]
    content: str
    distance: float


@dataclass
class SimilarCaseResult:
    """相似案例结果"""
    stock_code: str
    company_name: str
    announcement_type: str
    similarity_score: float
    key_metrics: Dict[str, Any]
    summary: str


class VectorSearchTool:
    """
    Milvus向量搜索工具
    
    提供功能：
    1. 语义搜索PDF文档内容
    2. 相似案例检索
    3. 知识库查询
    4. 上下文相关内容搜索
    """
    
    def __init__(self,
                 milvus_host: str = None,
                 milvus_port: int = None,
                 collection_name: str = None):
        """
        初始化向量搜索工具
        
        Args:
            milvus_host: Milvus主机
            milvus_port: Milvus端口
            collection_name: 集合名称
        """
        # 导入settings获取配置
        from config.settings import settings
        
        self.milvus_host = milvus_host or settings.milvus_host
        self.milvus_port = milvus_port or settings.milvus_port
        self.collection_name = collection_name
        
        # 初始化嵌入客户端
        self.embedding_client = SiliconFlowEmbeddingClient()
        
        # Milvus连接
        self.collection = None
        self._connected = False
        
        logger.info(f"向量搜索工具初始化: {self.milvus_host}:{self.milvus_port}")
    
    async def connect(self) -> bool:
        """连接到Milvus"""
        try:
            # 连接Milvus
            connections.connect(
                alias="default",
                host=self.milvus_host,
                port=self.milvus_port
            )
            
            # 检查集合是否存在
            if not utility.has_collection(self.collection_name):
                logger.error(f"集合 {self.collection_name} 不存在")
                return False
            
            # 加载集合
            self.collection = Collection(self.collection_name)
            self.collection.load()
            
            self._connected = True
            logger.info(f"成功连接到Milvus集合: {self.collection_name}")
            return True
            
        except Exception as e:
            logger.error(f"连接Milvus失败: {e}")
            return False
    
    async def ensure_connected(self):
        """确保已连接"""
        if not self._connected:
            await self.connect()
        
        if not self._connected:
            raise RuntimeError("无法连接到Milvus")
    
    async def semantic_search(self,
                            query: str,
                            top_k: int = 10,
                            score_threshold: float = 0.7,
                            filters: Optional[Dict[str, Any]] = None) -> List[SearchResult]:
        """
        语义搜索
        
        Args:
            query: 查询文本
            top_k: 返回结果数量
            score_threshold: 相似度阈值
            filters: 搜索过滤条件
            
        Returns:
            搜索结果列表
        """
        try:
            await self.ensure_connected()
            
            # 生成查询向量
            query_response = await self.embedding_client.embed_texts([query])
            if not query_response or not hasattr(query_response, 'embeddings') or not query_response.embeddings or not query_response.embeddings[0]:
                logger.error("查询向量生成失败")
                return []
            
            query_vector = query_response.embeddings[0]
            
            # 构建搜索参数
            search_params = {
                "metric_type": "COSINE",
                "params": {"ef": 64}  # HNSW搜索参数
            }
            
            # 构建过滤表达式
            filter_expr = None
            if filters:
                conditions = []
                for key, value in filters.items():
                    if isinstance(value, str):
                        conditions.append(f'{key} == "{value}"')
                    elif isinstance(value, (int, float)):
                        # 特殊处理重要性评分的范围查询
                        if key == "importance_score":
                            conditions.append(f'{key} >= {value}')
                        else:
                            conditions.append(f'{key} == {value}')
                    elif isinstance(value, list):
                        # 处理IN查询
                        if all(isinstance(v, str) for v in value):
                            value_str = '", "'.join(value)
                            conditions.append(f'{key} in ["{value_str}"]')
                        else:
                            value_str = ', '.join(map(str, value))
                            conditions.append(f'{key} in [{value_str}]')
                
                if conditions:
                    filter_expr = " && ".join(conditions)
            
            # 执行搜索
            search_results = self.collection.search(
                data=[query_vector],
                anns_field="embedding",
                param=search_params,
                limit=top_k,
                expr=filter_expr,
                output_fields=["chunk_id", "doc_id", "text_content", "stock_code", 
                             "company_name", "document_type", "chunk_type", "metadata",
                             "publish_date", "page_number", "file_path", "chunk_length", "importance_score"]
            )
            
            # 处理结果
            results = []
            for hits in search_results:
                for hit in hits:
                    # 计算相似度分数（1 - distance，因为COSINE距离越小越相似）
                    similarity_score = 1 - hit.distance
                    
                    # 过滤低分结果
                    if similarity_score < score_threshold:
                        continue
                    
                    # 构建v3增强元数据
                    metadata = {
                        "doc_id": hit.entity.get("doc_id", ""),
                        "stock_code": hit.entity.get("stock_code", ""),
                        "company_name": hit.entity.get("company_name", ""),
                        "document_type": hit.entity.get("document_type", ""),
                        "chunk_type": hit.entity.get("chunk_type", ""),
                        "metadata": hit.entity.get("metadata", {}),
                        
                        # v3新增字段
                        "publish_date": hit.entity.get("publish_date", 0),
                        "page_number": hit.entity.get("page_number", 0),
                        "file_path": hit.entity.get("file_path", ""),
                        "chunk_length": hit.entity.get("chunk_length", 0),
                        "importance_score": hit.entity.get("importance_score", 0.0)
                    }
                    
                    result = SearchResult(
                        id=hit.entity.get("chunk_id", ""),
                        score=similarity_score,
                        metadata=metadata,
                        content=hit.entity.get("text_content", ""),
                        distance=hit.distance
                    )
                    results.append(result)
            
            logger.info(f"语义搜索完成: 查询='{query}', 结果数={len(results)}")
            return results
            
        except Exception as e:
            logger.error(f"语义搜索失败: {e}")
            return []
    
    async def find_similar_cases(self,
                               target_case: Dict[str, Any],
                               case_type: str = "rights_issue",
                               top_k: int = 5) -> List[SimilarCaseResult]:
        """
        查找相似案例
        
        Args:
            target_case: 目标案例信息
            case_type: 案例类型
            top_k: 返回结果数量
            
        Returns:
            相似案例列表
        """
        try:
            # 构建查询文本
            query_parts = []
            
            # 基于案例类型构建查询
            if case_type == "rights_issue":
                query_parts.append("供股")
                if "rights_price" in target_case:
                    query_parts.append(f"供股价 {target_case['rights_price']}")
                if "rights_ratio" in target_case:
                    query_parts.append(f"比例 {target_case['rights_ratio']}")
            elif case_type == "placement":
                query_parts.append("配股")
                if "placement_price" in target_case:
                    query_parts.append(f"配股价 {target_case['placement_price']}")
            elif case_type == "consolidation":
                query_parts.append("合股")
                if "consolidation_ratio" in target_case:
                    query_parts.append(f"比例 {target_case['consolidation_ratio']}")
            
            # 添加公司相关信息
            if "company_name" in target_case:
                query_parts.append(target_case["company_name"])
            if "stock_code" in target_case:
                query_parts.append(target_case["stock_code"])
            
            query_text = " ".join(query_parts)
            
            # 设置过滤条件
            filters = {}
            if case_type == "rights_issue":
                filters["document_type"] = ["供股", "Rights Issue"]
            elif case_type == "placement":
                filters["document_type"] = ["配股", "Placement"]
            elif case_type == "consolidation":
                filters["document_type"] = ["合股", "Consolidation"]
            
            # 执行搜索
            search_results = await self.semantic_search(
                query=query_text,
                top_k=top_k * 2,  # 获取更多结果用于去重
                score_threshold=0.6,
                filters=filters
            )
            
            # 按公司聚合结果
            company_cases = {}
            for result in search_results:
                stock_code = result.metadata.get("stock_code", "")
                if not stock_code or stock_code == target_case.get("stock_code", ""):
                    continue  # 跳过无股票代码或同一公司的结果
                
                if stock_code not in company_cases:
                    company_cases[stock_code] = {
                        "stock_code": stock_code,
                                            "company_name": result.metadata.get("company_name", ""),
                    "document_type": result.metadata.get("document_type", ""),
                        "best_score": result.score,
                        "content_pieces": [result.content],
                        "announcement_date": result.metadata.get("announcement_date", "")
                    }
                else:
                    # 更新最高分数和内容
                    if result.score > company_cases[stock_code]["best_score"]:
                        company_cases[stock_code]["best_score"] = result.score
                    company_cases[stock_code]["content_pieces"].append(result.content)
            
            # 构建相似案例结果
            similar_cases = []
            for stock_code, case_data in company_cases.items():
                # 提取关键指标（简化版）
                key_metrics = self._extract_key_metrics(
                    case_data["content_pieces"], 
                    case_type
                )
                
                # 生成摘要
                summary = self._generate_case_summary(
                    case_data["content_pieces"][:2]  # 取前两段内容
                )
                
                similar_case = SimilarCaseResult(
                    stock_code=stock_code,
                    company_name=case_data["company_name"],
                    announcement_type=case_data["document_type"],
                    similarity_score=case_data["best_score"],
                    key_metrics=key_metrics,
                    summary=summary
                )
                similar_cases.append(similar_case)
            
            # 按相似度排序并限制结果数量
            similar_cases.sort(key=lambda x: x.similarity_score, reverse=True)
            similar_cases = similar_cases[:top_k]
            
            logger.info(f"相似案例搜索完成: 类型={case_type}, 结果数={len(similar_cases)}")
            return similar_cases
            
        except Exception as e:
            logger.error(f"相似案例搜索失败: {e}")
            return []
    
    def _extract_key_metrics(self, content_pieces: List[str], case_type: str) -> Dict[str, Any]:
        """从内容中提取关键指标"""
        metrics = {}
        
        try:
            # 合并内容
            full_content = " ".join(content_pieces)
            
            # 使用简单的关键词匹配提取指标
            import re
            
            if case_type == "rights_issue":
                # 提取供股价格
                price_pattern = r'供股价[^\d]*(\d+\.?\d*)'
                price_match = re.search(price_pattern, full_content)
                if price_match:
                    metrics["rights_price"] = float(price_match.group(1))
                
                # 提取供股比例
                ratio_pattern = r'比例[^\d]*(\d+:\d+)'
                ratio_match = re.search(ratio_pattern, full_content)
                if ratio_match:
                    metrics["rights_ratio"] = ratio_match.group(1)
                
                # 提取折让率
                discount_pattern = r'折让[^\d]*(\d+\.?\d*)%'
                discount_match = re.search(discount_pattern, full_content)
                if discount_match:
                    metrics["discount_rate"] = float(discount_match.group(1))
            
            elif case_type == "placement":
                # 提取配股价格
                price_pattern = r'配股价[^\d]*(\d+\.?\d*)'
                price_match = re.search(price_pattern, full_content)
                if price_match:
                    metrics["placement_price"] = float(price_match.group(1))
                
                # 提取新股比例
                ratio_pattern = r'新股[^\d]*(\d+\.?\d*)%'
                ratio_match = re.search(ratio_pattern, full_content)
                if ratio_match:
                    metrics["new_shares_ratio"] = float(ratio_match.group(1))
            
            elif case_type == "consolidation":
                # 提取合股比例
                ratio_pattern = r'(\d+)合(\d+)|(\d+):(\d+)'
                ratio_match = re.search(ratio_pattern, full_content)
                if ratio_match:
                    if ratio_match.group(1) and ratio_match.group(2):
                        metrics["consolidation_ratio"] = f"{ratio_match.group(1)}:{ratio_match.group(2)}"
                    elif ratio_match.group(3) and ratio_match.group(4):
                        metrics["consolidation_ratio"] = f"{ratio_match.group(3)}:{ratio_match.group(4)}"
            
        except Exception as e:
            logger.warning(f"指标提取失败: {e}")
        
        return metrics
    
    def _generate_case_summary(self, content_pieces: List[str]) -> str:
        """生成案例摘要"""
        try:
            if not content_pieces:
                return "无可用信息"
            
            # 简化摘要生成：取前100个字符
            full_content = " ".join(content_pieces)
            summary = full_content[:100].strip()
            
            if len(full_content) > 100:
                summary += "..."
            
            return summary
            
        except Exception as e:
            logger.warning(f"摘要生成失败: {e}")
            return "摘要生成失败"
    
    async def search_by_company(self,
                              stock_code: str,
                              announcement_types: Optional[List[str]] = None,
                              top_k: int = 10) -> List[SearchResult]:
        """
        按公司搜索相关文档
        
        Args:
            stock_code: 股票代码
            announcement_types: 公告类型过滤
            top_k: 返回结果数量
            
        Returns:
            搜索结果列表
        """
        try:
            await self.ensure_connected()
            
            # 构建过滤条件
            filters = {"stock_code": stock_code}
            if announcement_types:
                filters["document_type"] = announcement_types
            
            # 使用公司代码作为查询（获取相关度高的文档）
            query_text = f"{stock_code} 公司公告"
            
            results = await self.semantic_search(
                query=query_text,
                top_k=top_k,
                score_threshold=0.5,
                filters=filters
            )
            
            logger.info(f"公司文档搜索完成: {stock_code}, 结果数={len(results)}")
            return results
            
        except Exception as e:
            logger.error(f"公司文档搜索失败: {e}")
            return []
    
    async def search_market_context(self,
                                  keywords: List[str],
                                  date_range: Optional[Tuple[str, str]] = None,
                                  top_k: int = 15) -> List[SearchResult]:
        """
        搜索市场上下文信息
        
        Args:
            keywords: 关键词列表
            date_range: 日期范围 (start_date, end_date)
            top_k: 返回结果数量
            
        Returns:
            搜索结果列表
        """
        try:
            # 构建查询文本
            query_text = " ".join(keywords)
            
            # 构建过滤条件
            filters = {}
            if date_range:
                # 注意：这里需要根据实际的日期字段格式调整
                start_date, end_date = date_range
                # 简化版本，实际可能需要更复杂的日期过滤
                pass
            
            results = await self.semantic_search(
                query=query_text,
                top_k=top_k,
                score_threshold=0.6,
                filters=filters
            )
            
            logger.info(f"市场上下文搜索完成: 关键词={keywords}, 结果数={len(results)}")
            return results
            
        except Exception as e:
            logger.error(f"市场上下文搜索失败: {e}")
            return []
    
    async def get_collection_stats(self) -> Dict[str, Any]:
        """获取集合统计信息"""
        try:
            await self.ensure_connected()
            
            # 获取基本统计信息
            stats = {
                "collection_name": self.collection_name,
                "total_entities": self.collection.num_entities,
                "is_loaded": utility.load_state(self.collection_name).name,
                "schema": {
                    "fields": [field.name for field in self.collection.schema.fields],
                    "dimension": None
                }
            }
            
            # 获取向量维度
            for field in self.collection.schema.fields:
                if field.name == "embedding":
                    stats["schema"]["dimension"] = field.params.get("dim", "unknown")
                    break
            
            return stats
            
        except Exception as e:
            logger.error(f"获取集合统计失败: {e}")
            return {"error": str(e)}
    
    async def close(self):
        """关闭连接"""
        try:
            if self._connected:
                connections.disconnect("default")
                self._connected = False
                logger.info("Milvus连接已关闭")
        except Exception as e:
            logger.warning(f"关闭连接时出错: {e}")
    
    def __del__(self):
        """析构函数"""
        if hasattr(self, '_connected') and self._connected:
            try:
                connections.disconnect("default")
            except:
                pass
