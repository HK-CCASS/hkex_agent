"""
财务与股本数据获取能力模块

使用LLM语义生成 + Milvus向量搜索 + 重排序 + LLM字段提取
来获取供股相关的财务与股本数据。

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


class FinancialDataCapability(BaseCapability):
    """
    财务与股本数据获取能力
    
    通过向量搜索获取相关文档，然后使用LLM提取财务与股本相关信息：
    - 供股前/后已发行股本
    - 新发行股份占比
    - 募资总额、发行费用、募资净额
    - 每股净资产变化
    - 资金用途
    - CCASS持股比例等
    """
    
    def __init__(self):
        """初始化财务数据获取能力"""
        super().__init__("FinancialDataCapability")
        self.llm_service = LLMService()
        self.prompt_manager = PromptManager()
        self.search_tool = EnhancedVectorSearchTool()
        self.multipath_search_tool = MultipathVectorSearchTool()
        
    async def execute(self, 
                     stock_code: str, 
                     context_data: Dict[str, Any] = None, 
                     **kwargs) -> CapabilityResult:
        """
        执行财务数据获取
        
        Args:
            stock_code: 股票代码
            context_data: 上下文数据（可能包含company_name等）
            **kwargs: 其他参数
                - company_name: 公司名称（可选）
                - limit: 文档数量限制（默认20）
                
        Returns:
            包含财务数据的能力结果
        """
        try:
            # 验证输入
            if not self.validate_input(stock_code, **kwargs):
                return self.create_error_result("输入参数验证失败")
            
            # 获取参数
            company_name = kwargs.get('company_name') or (context_data and context_data.get('company_name'))
            limit = kwargs.get('limit', 200)
            
            self.logger.info(f"开始获取股票 {stock_code} 的财务与股本数据")
            
            # 第1步：向量搜索获取相关文档
            documents = await self._search_financial_documents(stock_code, company_name, limit)
            
            if not documents:
                return self.create_error_result("未找到相关财务文档")
            
            # 第2步：使用LLM提取财务数据
            financial_data = await self._extract_financial_data(documents)
            
            if not financial_data.success:
                return self.create_error_result(f"LLM财务数据提取失败: {financial_data.error_message}")
            
            # 第3步：解析和结构化LLM输出
            structured_data = self._parse_financial_output(financial_data.content)
            
            # 构建结果数据
            result_data = {
                "financial_fields": structured_data,
                "llm_raw_output": financial_data.content,
                "source_documents_count": len(documents)
            }
            
            # 构建元数据
            metadata = {
                "capability_type": "financial_data",
                "search_stock_code": stock_code,
                "search_company_name": company_name,
                "documents_processed": len(documents),
                "llm_token_usage": financial_data.token_usage
            }
            
            self.logger.info(f"成功提取财务数据: {stock_code}")
            return self.create_success_result(result_data, metadata)
            
        except Exception as e:
            error_msg = f"获取财务数据失败: {str(e)}"
            self.logger.error(error_msg)
            return self.create_error_result(error_msg)
    
    async def _search_financial_documents(self, stock_code: str, company_name: str = None, limit: int = 200) -> List[Dict[str, Any]]:
        """
        搜索财务相关文档
        
        Args:
            stock_code: 股票代码
            company_name: 公司名称
            limit: 文档数量限制
            
        Returns:
            相关文档列表
        """
        try:
            milvus_stock_code = to_milvus_format(stock_code)
            
            # 构建财务相关搜索查询
            financial_keywords = ["供股", "财务", "股本", "募资", "净资产", "资金用途", "发行费用","供股前后已发行股本","已发行股本数", "改变买卖单位","承诺","每股净资产"]
            base_query = f"{milvus_stock_code} {' '.join(financial_keywords)}"
            
            self.logger.info(f"开始搜索财务相关文档: {base_query}")
            
            # 优先使用多路径搜索
            try:
                documents = await self.multipath_search_tool.multipath_search(
                    query=base_query,
                    stock_code=milvus_stock_code,
                    # document_types=["供股", "公告"],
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
                    # document_types=["供股"],
                    top_k=200,
                    score_threshold=0.2,
                    enable_rerank=True,
                    candidate_limit=600
                )
                documents = [self._convert_search_result(result) for result in search_results]

            return documents
            
        except Exception as e:
            self.logger.error(f"搜索财务文档失败: {e}")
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
    
    async def _extract_financial_data(self, documents: List[Dict[str, Any]]) -> Any:
        """
        使用LLM从文档中提取财务数据
        
        Args:
            documents: 文档列表
            
        Returns:
            LLM提取结果
        """
        try:
            # 获取财务数据提取提示词
            system_prompt = self.prompt_manager.get_financial_prompt()
            
            # 使用LLM服务提取数据
            result = await self.llm_service.extract_data(
                system_prompt=system_prompt,
                documents=documents,
                temperature=0.1,
                max_tokens=16386
            )
            
            return result
            
        except Exception as e:
            self.logger.error(f"LLM财务数据提取失败: {e}")
            return type('obj', (object,), {
                'success': False, 
                'content': '', 
                'error_message': str(e)
            })()
    
    def _parse_financial_output(self, llm_output: str) -> Dict[str, str]:
        """
        解析LLM输出的财务数据
        
        Args:
            llm_output: LLM原始输出
            
        Returns:
            解析后的财务字段字典
        """
        try:
            financial_fields = {}
            
            # 定义需要解析的财务字段
            target_fields = [
                "供股前已发行股本（股）",
                "供股后已发行股本（股）",
                "新发行股份占供股后股本比例",
                "改前每手股数",
                "改后每手股数",
                "控股股东参与比例",
                "供股股份数量（股）",
                "募资总额（毛额，港元）",
                "发行费用（港元）",
                "募资净额（港元）",
                "供股前每股净资产（港元）",
                "供股后每股净资产（港元）",
                "每股净资产摊薄额（港元）",
                "每股净资产摊薄幅度",
                "资金用途",
                "用途一", "用途二", "用途三",
                "公告日CCASS前五大持股比例", "公告日CCASS前十大持股比例"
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
                        financial_fields[field_name] = field_value
            
            # 确保所有目标字段都有值（缺失的设为"文档未提及"）
            for field in target_fields:
                if field not in financial_fields:
                    financial_fields[field] = "文档未提及"
            
            self.logger.info(f"解析到 {len(financial_fields)} 个财务字段")
            return financial_fields
            
        except Exception as e:
            self.logger.error(f"解析财务数据失败: {e}")
            return {}
    
    def get_required_fields(self) -> List[str]:
        """
        获取该能力模块负责的字段列表
        
        Returns:
            财务数据字段列表
        """
        return [
            "供股前已发行股本（股）", "供股后已发行股本（股）", "新发行股份占供股后股本比例",
            "改前每手股数", "改后每手股数", "控股股东参与比例", "供股股份数量（股）",
            "募资总额（毛额，港元）", "发行费用（港元）", "募资净额（港元）",
            "供股前每股净资产（港元）", "供股后每股净资产（港元）", "每股净资产摊薄额（港元）",
            "每股净资产摊薄幅度", "资金用途", "用途一", "用途二", "用途三",
            "公告日CCASS前五大持股比例", "公告日CCASS前十大持股比例"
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
            self.logger.error(f"清理FinancialDataCapability资源失败: {e}")