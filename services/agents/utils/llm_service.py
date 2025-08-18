"""
统一LLM服务

提供统一的LLM调用接口，简化各能力模块的LLM交互，
支持不同的模型选择和参数配置。

作者: HKEX分析团队
版本: 1.0.0
"""

import logging
from dataclasses import dataclass
from typing import List, Dict, Any, Optional

from services.llm.siliconflow_chat import SiliconFlowChatClient, ChatMessage

logger = logging.getLogger(__name__)


@dataclass
class LLMRequest:
    """LLM请求数据结构"""
    system_prompt: str
    user_prompt: str
    temperature: float = 0.1
    max_tokens: int = 16386
    model: str = "deepseek-ai/DeepSeek-V3"


@dataclass
class LLMResponse:
    """LLM响应数据结构"""
    success: bool
    content: str
    error_message: Optional[str] = None
    token_usage: Optional[Dict[str, int]] = None


class LLMService:
    """
    统一LLM服务
    
    封装SiliconFlow客户端，提供简化的LLM调用接口，
    支持多种配置和错误处理。
    """

    def __init__(self):
        """初始化LLM服务"""
        self.client = SiliconFlowChatClient()
        self.default_config = {"temperature": 0.1, "max_tokens": 16386, "model": "deepseek-ai/DeepSeek-V3"}
        logger.info("LLM服务初始化完成")

    async def chat(self, request: LLMRequest) -> LLMResponse:
        """
        执行LLM对话
        
        Args:
            request: LLM请求
            
        Returns:
            LLM响应
        """
        try:
            # 构建消息列表
            messages = [ChatMessage(role="system", content=request.system_prompt),
                ChatMessage(role="user", content=request.user_prompt)]

            # 调用LLM
            response = await self.client.chat(messages=messages, temperature=request.temperature,
                max_tokens=request.max_tokens)

            logger.info(f"LLM调用成功，返回内容长度: {len(response.content)}")

            return LLMResponse(success=True, content=response.content, token_usage=getattr(response, 'usage', None))

        except Exception as e:
            logger.error(f"LLM调用失败: {e}")
            return LLMResponse(success=False, content="", error_message=str(e))

    async def extract_data(self, system_prompt: str, documents: List[Dict[str, Any]], **kwargs) -> LLMResponse:
        """
        使用LLM提取数据
        
        Args:
            system_prompt: 系统提示词
            documents: 文档列表
            **kwargs: 其他配置参数
            
        Returns:
            LLM响应
        """
        try:
            # 格式化文档内容
            docs_content = self._format_documents(documents)

            # 构建用户提示词
            user_prompt = f"""
请从以下文档中提取相关信息：

{docs_content}

请严格按照系统提示词的要求格式化输出。
"""

            # 创建请求
            request = LLMRequest(system_prompt=system_prompt, user_prompt=user_prompt,
                temperature=kwargs.get("temperature", self.default_config["temperature"]),
                max_tokens=kwargs.get("max_tokens", self.default_config["max_tokens"]))

            return await self.chat(request)

        except Exception as e:
            logger.error(f"数据提取失败: {e}")
            return LLMResponse(success=False, content="", error_message=str(e))

    async def analyze_summary(self, system_prompt: str, structured_data: Dict[str, Any], financial_data: str,
                              process_data: str, **kwargs) -> LLMResponse:
        """
        执行汇总分析
        
        Args:
            system_prompt: 系统提示词
            structured_data: 结构化数据
            financial_data: 财务数据
            process_data: 流程数据
            **kwargs: 其他配置参数
            
        Returns:
            LLM响应
        """
        try:
            # 构建用户提示词
            user_prompt = f"""
            请基于以下数据进行综合分析：
            
            【ClickHouse结构化数据】
            {structured_data}
            
            【财务与股本数据】
            {financial_data}
            
            【流程与结果数据】
            {process_data}
            
            请按照系统提示词的格式要求输出完整的分析报告。
            """

            # 创建请求
            request = LLMRequest(system_prompt=system_prompt, user_prompt=user_prompt,
                temperature=kwargs.get("temperature", self.default_config["temperature"]),
                max_tokens=kwargs.get("max_tokens", self.default_config["max_tokens"]))

            return await self.chat(request)

        except Exception as e:
            logger.error(f"汇总分析失败: {e}")
            return LLMResponse(success=False, content="", error_message=str(e))

    def _format_documents(self, documents: List[Dict[str, Any]]) -> str:
        """
        格式化文档内容用于LLM处理
        
        Args:
            documents: 文档列表
            
        Returns:
            格式化后的文档内容
        """
        if not documents:
            return "无相关文档"

        formatted_docs = []
        for i, doc in enumerate(documents[:20], 1):  # 限制文档数量
            content = doc.get("content", "")[:8000]  # 限制长度
            score = doc.get("relevance_score", 0)
            doc_type = doc.get("document_type", "未知")

            formatted_docs.append(f"文档{i} (相关度:{score:.3f}, 类型:{doc_type}):\n{content}")

        return "\n\n".join(formatted_docs)

    async def close(self):
        """关闭LLM服务资源"""
        try:
            if hasattr(self.client, 'close'):
                await self.client.close()
            logger.info("LLM服务资源已释放")
        except Exception as e:
            logger.error(f"关闭LLM服务失败: {e}")
