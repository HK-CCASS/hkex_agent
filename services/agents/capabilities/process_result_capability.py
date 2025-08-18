"""
流程与结果数据获取能力模块

使用LLM语义生成 + Milvus向量搜索 + 重排序 + LLM字段提取
来获取供股相关的流程时间节点和结果数据。

作者: HKEX分析团队
版本: 1.0.0
"""

import logging
from typing import Dict, List, Any, Optional

from .base_capability import BaseCapability, CapabilityResult
from ..utils.llm_service import LLMService
from ..utils.prompt_manager import PromptManager, PromptType
from services.tools.enhanced_vector_search_tool import EnhancedVectorSearchTool
from services.tools.multipath_vector_search_tool import MultipathVectorSearchTool
from services.utils import to_milvus_format

logger = logging.getLogger(__name__)


class ProcessResultCapability(BaseCapability):
    """
    流程与结果数据获取能力
    
    通过向量搜索获取相关文档，然后使用LLM提取流程与结果信息：
    - 董事会批准日期、股东大会批准日期
    - 招股章程寄发、权证寄发日期
    - 股权登记日
    - 有效接纳份数、股份数、占比
    - 未获认购情况、处理方式
    - 承销相关信息等
    """
    
    def __init__(self):
        """初始化流程结果获取能力"""
        super().__init__("ProcessResultCapability")
        self.llm_service = LLMService()
        self.prompt_manager = PromptManager()
        self.search_tool = EnhancedVectorSearchTool()
        self.multipath_search_tool = MultipathVectorSearchTool()
        
    async def execute(self, 
                     stock_code: str, 
                     context_data: Dict[str, Any] = None, 
                     **kwargs) -> CapabilityResult:
        """
        执行流程结果数据获取
        
        Args:
            stock_code: 股票代码
            context_data: 上下文数据（可能包含company_name等）
            **kwargs: 其他参数
                - company_name: 公司名称（可选）
                - limit: 文档数量限制（默认20）
                
        Returns:
            包含流程结果数据的能力结果
        """
        try:
            # 验证输入
            if not self.validate_input(stock_code, **kwargs):
                return self.create_error_result("输入参数验证失败")
            
            # 获取参数
            company_name = kwargs.get('company_name') or (context_data and context_data.get('company_name'))
            limit = kwargs.get('limit', 20)
            
            self.logger.info(f"开始获取股票 {stock_code} 的流程与结果数据")
            
            # 第1步：向量搜索获取相关文档
            documents = await self._search_process_documents(stock_code, company_name, limit)
            
            if not documents:
                return self.create_error_result("未找到相关流程结果文档")
            
            # 第2步：使用LLM提取流程结果数据
            process_data = await self._extract_process_data(documents)
            
            if not process_data.success:
                return self.create_error_result(f"LLM流程数据提取失败: {process_data.error_message}")
            
            # 第3步：解析和结构化LLM输出
            structured_data = self._parse_process_output(process_data.content)
            
            # 构建结果数据
            result_data = {
                "process_fields": structured_data,
                "llm_raw_output": process_data.content,
                "source_documents_count": len(documents)
            }
            
            # 构建元数据
            metadata = {
                "capability_type": "process_result",
                "search_stock_code": stock_code,
                "search_company_name": company_name,
                "documents_processed": len(documents),
                "llm_token_usage": process_data.token_usage
            }
            
            self.logger.info(f"成功提取流程结果数据: {stock_code}")
            return self.create_success_result(result_data, metadata)
            
        except Exception as e:
            error_msg = f"获取流程结果数据失败: {str(e)}"
            self.logger.error(error_msg)
            return self.create_error_result(error_msg)
    
    async def _search_process_documents(self, stock_code: str, company_name: str = None, limit: int = 20) -> List[Dict[str, Any]]:
        """
        搜索流程结果相关文档
        
        Args:
            stock_code: 股票代码
            company_name: 公司名称
            limit: 文档数量限制
            
        Returns:
            相关文档列表
        """
        try:
            milvus_stock_code = to_milvus_format(stock_code)
            
            # 构建流程结果相关搜索查询
            process_keywords = ["供股", "时间表", "结果", "接纳", "认购", "股东大会", "董事会", "承销"]
            base_query = f"{milvus_stock_code} {' '.join(process_keywords)}"
            
            self.logger.info(f"开始搜索流程结果相关文档: {base_query}")
            
            # 优先使用多路径搜索
            try:
                documents = await self.multipath_search_tool.multipath_search(
                    query=base_query,
                    stock_code=milvus_stock_code,
                    document_types=["供股", "结果公告", "时间表"],
                    date_range_months=24,
                    target_results=150,
                    enable_rerank=True
                )
                # 转换multipath_search结果为LLM服务期望的字典格式
                documents = [self._convert_search_result(result) for result in documents]
            except Exception as multipath_error:
                self.logger.warning(f"多路径搜索失败，降级到传统搜索: {multipath_error}")
                # 降级到传统搜索
                search_results = await self.search_tool.enhanced_search_with_rerank(
                    query=base_query,
                    stock_code=milvus_stock_code,
                    document_types=["供股"],
                    top_k=200,
                    score_threshold=0.2,
                    enable_rerank=True,
                    candidate_limit=60
                )
                documents = [self._convert_search_result(result) for result in search_results]
            
            # # 限制文档数量并记录日志
            # limited_documents = documents[:limit]
            # self.logger.info(f"搜索到 {len(documents)} 个流程结果相关文档，取前 {len(limited_documents)} 个")
            
            return documents
            
        except Exception as e:
            self.logger.error(f"搜索流程结果文档失败: {e}")
            return []
    
    def _convert_search_result(self, search_result) -> Dict[str, Any]:
        """
        转换搜索结果为标准文档格式
        
        Args:
            search_result: 搜索结果对象
            
        Returns:
            标准化的文档字典
        """
        return {
            "content": getattr(search_result, 'content', ''),
            "relevance_score": getattr(search_result, 'final_score', 0.0),
            "document_type": getattr(search_result, 'metadata', {}).get('document_category', '未知'),
            "metadata": getattr(search_result, 'metadata', {})
        }
    
    async def _extract_process_data(self, documents: List[Dict[str, Any]]) -> Any:
        """
        使用LLM从文档中提取流程结果数据
        
        Args:
            documents: 文档列表
            
        Returns:
            LLM提取结果
        """
        try:
            # 获取流程结果提取提示词
            system_prompt = self.prompt_manager.get_process_prompt()
            
            # 使用LLM服务提取数据
            result = await self.llm_service.extract_data(
                system_prompt=system_prompt,
                documents=documents,
                temperature=0.1,
                max_tokens=16386
            )
            
            return result
            
        except Exception as e:
            self.logger.error(f"LLM流程数据提取失败: {e}")
            return type('obj', (object,), {
                'success': False, 
                'content': '', 
                'error_message': str(e)
            })()
    
    def _parse_process_output(self, llm_output: str) -> Dict[str, str]:
        """
        解析LLM输出的流程结果数据
        
        Args:
            llm_output: LLM原始输出
            
        Returns:
            解析后的流程字段字典
        """
        try:
            process_fields = {}
            
            # 定义需要解析的流程结果字段
            target_fields = [
                "董事会批准日期", "股东大会批准日期", "招股章程寄发日期", "权证/股证寄发日期",
                "股权登记日", "有效接纳份数", "有效接纳股份数（股）", "有效接纳占比",
                "未获认购股份数（股）", "未认购占比", "未认购处理方式", "是否存在不合资格股东",
                "承销股份数（股）", "承销费率", "承销费金额（港元）"
            ]
            
            lines = llm_output.split('\n')
            
            for line in lines:
                line = line.strip()
                if ':' in line or '：' in line:
                    # 分割字段名和值
                    if '：' in line:
                        field_name, field_value = line.split('：', 1)
                    else:
                        field_name, field_value = line.split(':', 1)
                    
                    field_name = field_name.strip()
                    field_value = field_value.strip()
                    
                    # 检查是否是目标字段
                    if field_name in target_fields:
                        process_fields[field_name] = field_value
            
            # 确保所有目标字段都有值（缺失的设为"文档未提及"）
            for field in target_fields:
                if field not in process_fields:
                    process_fields[field] = "文档未提及"
            
            self.logger.info(f"解析到 {len(process_fields)} 个流程结果字段")
            return process_fields
            
        except Exception as e:
            self.logger.error(f"解析流程结果数据失败: {e}")
            return {}
    
    def get_required_fields(self) -> List[str]:
        """
        获取该能力模块负责的字段列表
        
        Returns:
            流程结果字段列表
        """
        return [
            "董事会批准日期", "股东大会批准日期", "招股章程寄发日期", "权证/股证寄发日期",
            "股权登记日", "有效接纳份数", "有效接纳股份数（股）", "有效接纳占比",
            "未获认购股份数（股）", "未认购占比", "未认购处理方式", "是否存在不合资格股东",
            "承销股份数（股）", "承销费率", "承销费金额（港元）"
        ]
    
    async def close(self):
        """清理资源"""
        try:
            await self.llm_service.close()
            if hasattr(self.search_tool, 'close'):
                await self.search_tool.close()
            if hasattr(self.multipath_search_tool, 'close'):
                await self.multipath_search_tool.close()
            await super().close()
        except Exception as e:
            self.logger.error(f"清理ProcessResultCapability资源失败: {e}")