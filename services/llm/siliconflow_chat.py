"""
SiliconFlow LLM 聊天服务客户端
支持 Qwen 系列模型的聊天和推理功能
"""

import asyncio
import httpx
import time
from typing import List, Optional, Dict, Any, Union, AsyncGenerator
from dataclasses import dataclass
import logging
from asyncio_throttle import Throttler
import json

from config.settings import settings

logger = logging.getLogger(__name__)


@dataclass
class ChatMessage:
    """聊天消息数据类"""
    role: str  # "system", "user", "assistant"
    content: str
    name: Optional[str] = None


@dataclass 
class ChatResponse:
    """聊天响应数据类"""
    content: str
    model: str
    usage: Dict[str, int]
    finish_reason: str
    total_tokens: int


@dataclass
class StreamingChatResponse:
    """流式聊天响应数据类"""
    content: str
    delta: str
    finish_reason: Optional[str]
    model: str


class SiliconFlowChatClient:
    """SiliconFlow LLM 聊天服务客户端"""
    
    def __init__(self,
                 api_key: Optional[str] = None,
                 api_base: Optional[str] = None,
                 model: Optional[str] = None,
                 timeout: int = 60,
                 max_retries: int = 3,
                 rate_limit: int = 10):  # 每秒最大请求数
        """
        初始化客户端
        
        Args:
            api_key: API密钥，默认从配置获取
            api_base: API基础URL，默认从配置获取
            model: 模型名称，默认从配置获取
            timeout: 请求超时时间（秒）
            max_retries: 最大重试次数
            rate_limit: 速率限制（每秒请求数）
        """
        self.api_key = api_key or settings.siliconflow_api_key
        self.api_base = api_base or settings.siliconflow_api_base
        self.model = model or settings.siliconflow_chat_model
        self.timeout = timeout
        self.max_retries = max_retries
        
        # 速率限制器
        self.throttler = Throttler(rate_limit=rate_limit, period=1.0)
        
        # HTTP客户端配置
        self.client = httpx.AsyncClient(
            timeout=self.timeout,
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json"
            }
        )
        
        logger.info(f"初始化SiliconFlow聊天客户端 - 模型: {self.model}, 速率限制: {rate_limit}/s")
    
    async def chat(self,
                  messages: List[ChatMessage],
                  temperature: float = 0.1,
                  max_tokens: Optional[int] = None,
                  stream: bool = False) -> Union[ChatResponse, AsyncGenerator[StreamingChatResponse, None]]:
        """
        进行聊天对话
        
        Args:
            messages: 消息列表
            temperature: 温度参数，控制随机性
            max_tokens: 最大token数
            stream: 是否流式返回
            
        Returns:
            聊天响应或流式响应生成器
        """
        if stream:
            return self._chat_stream(messages, temperature, max_tokens)
        else:
            return await self._chat_sync(messages, temperature, max_tokens)
    
    async def _chat_sync(self,
                        messages: List[ChatMessage],
                        temperature: float,
                        max_tokens: Optional[int]) -> ChatResponse:
        """
        同步聊天（一次性返回完整响应）
        
        Args:
            messages: 消息列表
            temperature: 温度参数
            max_tokens: 最大token数
            
        Returns:
            聊天响应
        """
        url = f"{self.api_base.rstrip('/')}/chat/completions"
        
        # 转换消息格式
        formatted_messages = []
        for msg in messages:
            formatted_msg = {"role": msg.role, "content": msg.content}
            if msg.name:
                formatted_msg["name"] = msg.name
            formatted_messages.append(formatted_msg)
        
        payload = {
            "model": self.model,
            "messages": formatted_messages,
            "temperature": temperature,
            "stream": False
        }
        
        if max_tokens:
            payload["max_tokens"] = max_tokens
        
        for attempt in range(self.max_retries + 1):
            try:
                # 应用速率限制
                async with self.throttler:
                    response = await self.client.post(url, json=payload)
                    response.raise_for_status()
                    
                    data = response.json()
                    
                    # 解析响应
                    choice = data["choices"][0]
                    content = choice["message"]["content"]
                    finish_reason = choice["finish_reason"]
                    usage = data.get("usage", {})
                    
                    logger.debug(f"聊天完成，使用 {usage.get('total_tokens', 0)} tokens")
                    
                    return ChatResponse(
                        content=content,
                        model=data.get("model", self.model),
                        usage=usage,
                        finish_reason=finish_reason,
                        total_tokens=usage.get("total_tokens", 0)
                    )
                    
            except httpx.HTTPStatusError as e:
                if e.response.status_code == 429:  # 速率限制
                    wait_time = min(2 ** attempt, 60)
                    logger.warning(f"遇到速率限制，等待 {wait_time} 秒后重试...")
                    await asyncio.sleep(wait_time)
                elif e.response.status_code >= 500:  # 服务器错误
                    wait_time = min(2 ** attempt, 30)
                    logger.warning(f"服务器错误 {e.response.status_code}，等待 {wait_time} 秒后重试...")
                    await asyncio.sleep(wait_time)
                else:
                    logger.error(f"HTTP错误 {e.response.status_code}: {e.response.text}")
                    raise
                    
            except (httpx.RequestError, asyncio.TimeoutError) as e:
                wait_time = min(2 ** attempt, 30)
                logger.warning(f"网络错误: {e}，等待 {wait_time} 秒后重试...")
                await asyncio.sleep(wait_time)
                
            except Exception as e:
                logger.error(f"聊天请求失败: {e}")
                raise
        
        raise Exception(f"聊天请求失败，已重试 {self.max_retries} 次")
    
    async def _chat_stream(self,
                          messages: List[ChatMessage],
                          temperature: float,
                          max_tokens: Optional[int]) -> AsyncGenerator[StreamingChatResponse, None]:
        """
        流式聊天（逐步返回响应）
        
        Args:
            messages: 消息列表
            temperature: 温度参数
            max_tokens: 最大token数
            
        Yields:
            流式聊天响应
        """
        url = f"{self.api_base.rstrip('/')}/chat/completions"
        
        # 转换消息格式
        formatted_messages = []
        for msg in messages:
            formatted_msg = {"role": msg.role, "content": msg.content}
            if msg.name:
                formatted_msg["name"] = msg.name
            formatted_messages.append(formatted_msg)
        
        payload = {
            "model": self.model,
            "messages": formatted_messages,
            "temperature": temperature,
            "stream": True
        }
        
        if max_tokens:
            payload["max_tokens"] = max_tokens
        
        for attempt in range(self.max_retries + 1):
            try:
                # 应用速率限制
                async with self.throttler:
                    async with self.client.stream("POST", url, json=payload) as response:
                        response.raise_for_status()
                        
                        full_content = ""
                        
                        async for line in response.aiter_lines():
                            if line.startswith("data: "):
                                data_str = line[6:]  # 去掉 "data: " 前缀
                                
                                if data_str.strip() == "[DONE]":
                                    break
                                
                                try:
                                    data = json.loads(data_str)
                                    choice = data["choices"][0]
                                    
                                    if "delta" in choice and "content" in choice["delta"]:
                                        delta = choice["delta"]["content"]
                                        full_content += delta
                                        
                                        yield StreamingChatResponse(
                                            content=full_content,
                                            delta=delta,
                                            finish_reason=choice.get("finish_reason"),
                                            model=data.get("model", self.model)
                                        )
                                
                                except json.JSONDecodeError:
                                    # 跳过无法解析的行
                                    continue
                
                return  # 成功完成，退出重试循环
                
            except httpx.HTTPStatusError as e:
                if e.response.status_code == 429:  # 速率限制
                    wait_time = min(2 ** attempt, 60)
                    logger.warning(f"遇到速率限制，等待 {wait_time} 秒后重试...")
                    await asyncio.sleep(wait_time)
                elif e.response.status_code >= 500:  # 服务器错误
                    wait_time = min(2 ** attempt, 30)
                    logger.warning(f"服务器错误 {e.response.status_code}，等待 {wait_time} 秒后重试...")
                    await asyncio.sleep(wait_time)
                else:
                    logger.error(f"HTTP错误 {e.response.status_code}: {e.response.text}")
                    raise
                    
            except (httpx.RequestError, asyncio.TimeoutError) as e:
                wait_time = min(2 ** attempt, 30)
                logger.warning(f"网络错误: {e}，等待 {wait_time} 秒后重试...")
                await asyncio.sleep(wait_time)
                
            except Exception as e:
                logger.error(f"流式聊天请求失败: {e}")
                raise
        
        raise Exception(f"流式聊天请求失败，已重试 {self.max_retries} 次")
    
    async def simple_chat(self, prompt: str, system_prompt: Optional[str] = None) -> str:
        """
        简单聊天接口
        
        Args:
            prompt: 用户提示
            system_prompt: 系统提示（可选）
            
        Returns:
            AI回复内容
        """
        messages = []
        
        if system_prompt:
            messages.append(ChatMessage(role="system", content=system_prompt))
        
        messages.append(ChatMessage(role="user", content=prompt))
        
        response = await self.chat(messages)
        return response.content
    
    async def close(self):
        """关闭客户端"""
        await self.client.aclose()
        logger.info("SiliconFlow聊天客户端已关闭")
    
    async def __aenter__(self):
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self.close()


# 全局客户端实例
_chat_client: Optional[SiliconFlowChatClient] = None


async def get_chat_client() -> SiliconFlowChatClient:
    """获取全局聊天客户端实例"""
    global _chat_client
    if _chat_client is None:
        _chat_client = SiliconFlowChatClient()
    return _chat_client


async def simple_chat(prompt: str, system_prompt: Optional[str] = None) -> str:
    """便捷函数：简单聊天"""
    client = await get_chat_client()
    return await client.simple_chat(prompt, system_prompt)


async def chat_with_messages(messages: List[Dict[str, str]]) -> str:
    """便捷函数：基于消息列表聊天"""
    client = await get_chat_client()
    chat_messages = [ChatMessage(role=msg["role"], content=msg["content"]) for msg in messages]
    response = await client.chat(chat_messages)
    return response.content
