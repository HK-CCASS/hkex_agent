"""
配股专家Agent模块 - 简化版

这个模块实现了HKEX多Agent分析系统中的配股专家Agent的简化版本。
专注于核心功能：ClickHouse数据查询、向量搜索和LLM分析。

主要功能：
- ClickHouse结构化配股数据查询
- 向量搜索相关文档
- LLM智能分析处理

核心简化：
- 移除复杂的财务计算工具
- 简化输出结构为核心字段
- 去除过度复杂的重试机制
- 保留基础的异步处理能力

作者: HKEX分析团队
版本: 4.0.0 (简化版)
"""

import logging
from datetime import datetime
from typing import Dict, List, Any, Optional

from services.agents.base_agent import BaseExpertAgent, AgentCapability, AgentTask, AgentRole
from services.tools import ClickHouseQueryTool
from services.tools.enhanced_vector_search_tool import EnhancedVectorSearchTool
from services.llm.siliconflow_chat import SiliconFlowChatClient, ChatMessage
from services.utils import to_clickhouse_format, to_milvus_format

logger = logging.getLogger(__name__)


class PlacementExpert(BaseExpertAgent):
    """
    配股专家Agent - 简化版
    
    专注于核心功能的简化版配股专家Agent：
    1. 从ClickHouse获取结构化配股数据
    2. 通过向量搜索获取相关文档
    3. 使用LLM进行智能分析
    
    简化特性：
    - 去除复杂的财务计算
    - 简化输出结构
    - 保留核心的数据查询和AI分析能力
    - 异步处理支持
    """

    def __init__(self):
        """初始化简化版配股专家Agent"""
        agent_id = "placement_expert"
        role = AgentRole.PLACEMENT_EXPERT
        name = "配股专家Agent(简化版)"
        description = "专门查询配股数据和进行AI分析的简化版专家Agent"

        super().__init__(agent_id, role, name, description)

        # 初始化核心工具
        self.db_tool = ClickHouseQueryTool()
        self.search_tool = EnhancedVectorSearchTool()
        self.llm_client = SiliconFlowChatClient()

        # 系统提示词
        self._system_prompt = """你是一位专业的港股配股分析专家。
        
你的任务是基于提供的ClickHouse结构化数据和相关文档，
对配股事件进行专业分析和解读。

请始终保持：
- 基于数据的客观分析
- 专业的金融术语使用
- 清晰的结构化输出
- 准确的信息提取
"""

        logger.info(f"{self.name}初始化完成")

    @property
    def capabilities(self) -> List[AgentCapability]:
        """返回简化版Agent的能力列表"""
        return [
            AgentCapability(
                name="数据查询",
                description="从ClickHouse查询配股结构化数据",
                input_types=["stock_code", "date_range"],
                output_types=["structured_data"]
            ),
            AgentCapability(
                name="文档搜索",
                description="搜索相关配股文档和公告",
                input_types=["stock_code", "company_name"],
                output_types=["relevant_documents"]
            ),
            AgentCapability(
                name="AI分析",
                description="基于数据和文档进行LLM分析",
                input_types=["structured_data", "documents"],
                output_types=["analysis_result"]
            )
        ]

    @property
    def system_prompt(self) -> str:
        """返回系统提示词"""
        return self._system_prompt

    async def process_task(self, task: AgentTask) -> Any:
        """
        处理Agent任务
        
        Args:
            task: Agent任务对象
            
        Returns:
            任务处理结果
        """
        try:
            logger.info(f"配股专家Agent(简化版)开始处理任务: {task.title}")
            input_data = task.input_data or {}
            
            return await self.analyze_placement(
                stock_code=input_data.get("stock_code"),
                company_name=input_data.get("company_name"),
                announcement_date=input_data.get("announcement_date")
            )
        except Exception as e:
            logger.error(f"任务处理失败: {e}")
            return {"error": f"任务处理失败: {str(e)}"}

    async def analyze_placement(self, 
                              stock_code: str, 
                              company_name: str = None, 
                              announcement_date: str = None) -> Dict[str, Any]:
        """
        分析配股事件 - 简化版主要分析方法
        
        Args:
            stock_code: 股票代码
            company_name: 公司名称
            announcement_date: 公告日期
            
        Returns:
            配股分析结果
        """
        logger.info(f"开始分析配股: {stock_code}")
        
        # 1. 获取ClickHouse结构化数据
        structured_data = await self._get_placement_data(stock_code, announcement_date)
        if not structured_data:
            logger.warning(f"ClickHouse查询无结果: {stock_code}")
            return {"error": f"未找到股票代码 {stock_code} 的配股数据"}

        # 2. 获取相关文档上下文
        documents_context = await self._get_documents_context(stock_code, company_name)
        
        # 3. LLM分析
        ai_analysis_result = await self.llm_analysis(structured_data, documents_context)

        return {
            "analysis_summary": {
                "stock_code": stock_code,
                "company_name": structured_data.get("company_name", company_name),
                "analysis_time": datetime.now().isoformat(),
                "data_source": "ClickHouse + VectorSearch",
                "documents_found": documents_context.get("related_documents", 0)
            },
            "structured_data": structured_data,
            "related_documents_count": documents_context.get("related_documents", 0),
            "ai_analysis": ai_analysis_result
        }

    async def _get_placement_data(self, stock_code: str, announcement_date: str = None) -> Optional[Dict[str, Any]]:
        """
        从ClickHouse获取配股数据
        
        Args:
            stock_code: 股票代码
            announcement_date: 公告日期
            
        Returns:
            配股结构化数据
        """
        try:
            # 格式化股票代码
            formatted_code = to_clickhouse_format(stock_code)
            
            # 构建查询条件
            base_query = """
            SELECT 
                stock_code,
                company_name,
                announcement_date,
                placement_price,
                placement_price_premium_text,
                placement_price_premium,
                new_shares_ratio,
                current_price,
                current_price_premium_text,
                current_price_premium,
                placement_agent,
                authorization_method,
                placement_method,
                completion_date,
                status,
                created_at,
                updated_at
            FROM placement
            WHERE stock_code = %(stock_code)s
            """
            
            params = {"stock_code": formatted_code}
            
            # 如果提供了公告日期，添加日期条件
            if announcement_date:
                base_query += " AND announcement_date = %(announcement_date)s"
                params["announcement_date"] = announcement_date
            
            base_query += " ORDER BY announcement_date DESC LIMIT 1"
            
            result = await self.db_tool.execute_query(base_query, params)
            
            if result.success and result.data:
                placement_data = result.data[0]
                logger.info(f"成功获取配股数据: {stock_code}")
                return placement_data
            else:
                logger.warning(f"ClickHouse中未找到配股数据: {stock_code}")
                return None
                
        except Exception as e:
            logger.error(f"查询配股数据失败: {e}")
            return None

    async def _get_documents_context(self, stock_code: str, company_name: str = None) -> Dict[str, Any]:
        """
        获取相关文档上下文
        
        Args:
            stock_code: 股票代码
            company_name: 公司名称
            
        Returns:
            文档搜索结果
        """
        try:
            # 格式化股票代码为Milvus格式
            milvus_stock_code = to_milvus_format(stock_code)
            
            # 构建搜索查询
            search_queries = [
                f"{milvus_stock_code} 配股",
                f"{stock_code} 配股",
                f"{milvus_stock_code} 配售股份"
            ]
            
            if company_name:
                search_queries.extend([
                    f"{company_name} 配股",
                    f"{company_name} 配售"
                ])
            
            all_documents = []
            unique_docs = {}
            
            # 执行多轮搜索
            for query in search_queries:
                try:
                    search_results = await self.search_tool.enhanced_search(
                        query=query,
                        stock_code=milvus_stock_code,
                        document_types=["配股", "配售", "股权发行", "公告及通告"],
                        top_k=50,
                        score_threshold=0.3
                    )
                    
                    if search_results:
                        all_documents.extend(search_results)
                        
                except Exception as e:
                    logger.warning(f"搜索查询失败: {query} - {e}")
                    continue
            
            # 去重并保留最相关的文档
            for doc in all_documents:
                doc_id = doc.metadata.get("id", f"{doc.metadata.get('source', 'unknown')}_{hash(doc.content[:100])}")
                if doc_id not in unique_docs:
                    unique_docs[doc_id] = {
                        "content": doc.content[:800],  # 限制内容长度
                        "relevance_score": doc.relevance_score,
                        "document_type": doc.metadata.get("document_type"),
                        "source": doc.metadata.get("source")
                    }
            
            final_documents = list(unique_docs.values())[:50]  # 最多保留50个文档
            
            logger.info(f"文档搜索完成，获得 {len(final_documents)} 个相关文档")
            
            return {
                "documents": final_documents,
                "related_documents": len(final_documents),
                "search_queries": search_queries
            }
            
        except Exception as e:
            logger.error(f"文档搜索失败: {e}")
            return {
                "documents": [],
                "related_documents": 0,
                "search_queries": [],
                "error": str(e)
            }

    async def llm_analysis(self, 
                          structured_data: Dict[str, Any], 
                          documents_context: Dict[str, Any]) -> str:
        """
        使用LLM进行配股分析
        
        Args:
            structured_data: ClickHouse结构化数据
            documents_context: 文档搜索上下文
            
        Returns:
            AI分析结果
        """
        try:
            # 格式化结构化数据
            data_summary = self._format_structured_data(structured_data)
            
            # 格式化文档上下文
            docs_summary = self._format_documents_context(documents_context)
            
            # 构建分析提示
            prompt = f"""
请基于以下配股信息进行专业分析，并在分析前先输出 ClickHouse 格式的结构化数据表格（表头使用中文名，字段顺序与下方一致）。

## 输入数据
### ClickHouse结构化数据
{data_summary}

### 相关文档信息
{docs_summary}

## 输出要求
1. **第一部分**：从获取到的ClickHouse结构化数据输出 Markdown 表格，表头使用中文名，字段顺序如下：
   股票代码, 公司名称, 公佈日, 配股价（港币）, 配股价溢价(折让)文本, 配股价溢价(折让)比例, 新股比例(%), 现价（港币）, 现价溢价(折让)文本, 现价溢价(折让)比例, 配售代理, 授权方式, 配售方式, 完成配售日期, 状态, 创建时间, 更新时间。
   - 表格内容对应上方数据
   - 数字保留原精度
   - 日期用 YYYY-MM-DD 格式
   - 如果值缺失，用 "文档未提及"

2. **第二部分**：在表格之后，写不超过500字的专业分析，包含：
   - 配股基本情况概述
   - 关键财务数据解读
   - 市场影响分析
   - 投资建议

## 额外要求
- 分析必须基于上方结构化数据及相关文档，禁止凭空编造
- 使用专业金融术语，结构清晰，重点突出
- 分析部分仅输出文字，不包含表格
"""

            messages = [
                ChatMessage(role="system", content=self._system_prompt),
                ChatMessage(role="user", content=prompt)
            ]
            
            response = await self.llm_client.chat(messages)
            
            if response and response.content:
                logger.info("LLM分析完成")
                return response.content.strip()
            else:
                logger.warning("LLM分析返回空结果")
                return "分析失败：LLM未返回有效结果"
                
        except Exception as e:
            logger.error(f"LLM分析失败: {e}")
            return f"分析失败：{str(e)}"

    def _format_structured_data(self, data: Dict[str, Any]) -> str:
        """格式化结构化数据为可读格式"""
        if not data:
            return "无结构化数据"
        
        key_fields = [
            "stock_code", "company_name", "announcement_date",
            "placement_price", "placement_price_premium_text", "placement_price_premium", 
            "new_shares_ratio", "current_price", "current_price_premium_text", "current_price_premium",
            "placement_agent", "authorization_method", "placement_method", "completion_date", "status"
        ]
        
        formatted = []
        for field in key_fields:
            value = data.get(field, "N/A")
            formatted.append(f"{field}: {value}")
        
        return "\n".join(formatted)

    def _format_documents_context(self, documents_context: Dict[str, Any]) -> str:
        """格式化文档上下文为可读格式"""
        documents = documents_context.get("documents", [])
        if not documents:
            return "无相关文档"
        
        doc_summaries = []
        for i, doc in enumerate(documents[:50], 1):  # 最多使用50个文档
            content = doc.get("content", "")[:1500]  # 限制长度
            score = doc.get("relevance_score", 0)
            doc_type = doc.get("document_type", "未知")
            doc_summaries.append(f"文档{i} (相关度: {score:.3f}, 类型: {doc_type}):\n{content}\n")
        
        return "\n".join(doc_summaries)

    async def close(self):
        """关闭资源"""
        try:
            if hasattr(self, 'db_tool') and self.db_tool:
                # ClickHouse工具如果有close方法就调用
                if hasattr(self.db_tool, 'close'):
                    await self.db_tool.close()
            
            # 向量搜索工具目前没有close方法，跳过
            # if hasattr(self, 'search_tool') and self.search_tool:
            #     await self.search_tool.close()
            
            logger.info(f"{self.name}资源清理完成")
        except Exception as e:
            logger.error(f"资源清理失败: {e}")