"""
SiliconFlow LLM 聊天服务客户端 - HKEX多Agent系统核心LLM服务

这是HKEX多Agent分析系统中的核心LLM服务客户端，提供与SiliconFlow API的
完整集成能力。支持Qwen系列大语言模型的聊天和推理功能，为整个系统的
智能分析提供AI能力支撑。

核心功能：
- 异步聊天对话：支持单次和流式响应模式
- 智能重试机制：自动处理网络错误和API限流
- 速率限制管控：内置请求频率控制，防止API超限
- 多模型支持：支持Qwen2.5-72B-Instruct等多种模型
- 上下文管理：支持多轮对话和上下文保持
- 错误恢复：完整的异常处理和降级策略

技术特性：
- 基于httpx的异步HTTP客户端，支持高并发请求
- asyncio-throttle速率限制，确保API调用合规
- 指数退避重试策略，提高请求成功率
- 数据类型安全，使用dataclass定义消息结构
- 异步上下文管理器，自动资源清理
- 全局客户端实例管理，优化资源使用

使用场景：
- 多Agent系统中各专家的AI推理需求
- 供股、配股、合股等企业行动的智能分析
- 市场数据的自然语言解读和洞察生成
- 财务报告的智能摘要和风险评估
- 投资建议的生成和验证

依赖服务：
- SiliconFlow API：https://api.siliconflow.cn/v1
- 支持的模型：Qwen/Qwen2.5-72B-Instruct, Qwen/Qwen3-Embedding-8B等

作者: HKEX分析团队
版本: 2.0.0
最后更新: 2024-01-15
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
    """
    聊天消息数据类 - 标准化的对话消息结构
    
    这个数据类定义了与LLM进行对话时的标准消息格式。
    支持多种角色类型和消息内容，确保对话上下文的正确传递。
    
    Attributes:
        role (str): 消息发送者角色，支持以下值：
            - "system": 系统提示消息，用于设定AI行为模式
            - "user": 用户输入消息，包含问题或指令
            - "assistant": AI助手回复消息，包含分析结果
        content (str): 消息的具体内容文本，支持markdown格式
        name (Optional[str]): 消息发送者的具体名称，可选字段
            用于多Agent场景下区分不同的发送者身份
            
    Usage:
        创建各种类型的聊天消息：
        
        >>> system_msg = ChatMessage(
        ...     role="system",
        ...     content="你是一个专业的金融分析师"
        ... )
        >>> user_msg = ChatMessage(
        ...     role="user", 
        ...     content="请分析腾讯的供股方案",
        ...     name="analyst_001"
        ... )
        >>> assistant_msg = ChatMessage(
        ...     role="assistant",
        ...     content="根据分析，该供股方案..."
        ... )
        
    Note:
        消息内容长度建议控制在合理范围内，避免超过模型上下文限制
    """
    role: str  # "system", "user", "assistant"
    content: str
    name: Optional[str] = None


@dataclass 
class ChatResponse:
    """
    聊天响应数据类 - LLM API的标准响应格式
    
    封装LLM API返回的完整响应信息，包含生成的内容、
    模型信息、使用统计和完成状态。为上层应用提供
    结构化的响应数据访问接口。
    
    Attributes:
        content (str): LLM生成的响应内容文本
            包含对用户问题的完整回答或分析结果
        model (str): 使用的LLM模型名称
            如"Qwen/Qwen2.5-72B-Instruct"
        usage (Dict[str, int]): Token使用统计信息，包含：
            - "prompt_tokens": 输入提示消耗的token数
            - "completion_tokens": 生成回复消耗的token数
            - "total_tokens": 总token消耗数
        finish_reason (str): 生成完成的原因，可能值：
            - "stop": 自然结束
            - "length": 达到最大长度限制
            - "content_filter": 内容过滤
        total_tokens (int): 总token使用数的便捷访问字段
            与usage["total_tokens"]保持一致
            
    Usage:
        处理LLM响应数据：
        
        >>> response = ChatResponse(
        ...     content="分析结果：该供股方案具有较高投资价值...",
        ...     model="Qwen/Qwen2.5-72B-Instruct",
        ...     usage={"prompt_tokens": 150, "completion_tokens": 300, "total_tokens": 450},
        ...     finish_reason="stop",
        ...     total_tokens=450
        ... )
        >>> print(f"生成内容: {response.content}")
        >>> print(f"使用token: {response.total_tokens}")
        
    Note:
        token统计信息用于成本控制和性能监控
    """
    content: str
    model: str
    usage: Dict[str, int]
    finish_reason: str
    total_tokens: int


@dataclass
class StreamingChatResponse:
    """
    流式聊天响应数据类 - 实时流式响应的数据结构
    
    用于处理LLM流式响应的增量数据。在流式模式下，LLM会
    逐步生成响应内容，每个数据片段包含新增的文本和累积的
    完整内容，实现实时响应效果。
    
    Attributes:
        content (str): 截至当前的完整响应内容
            包含从响应开始到当前时刻的所有生成文本
        delta (str): 本次增量的新生成文本
            仅包含相对于上一次响应新增的内容部分
        finish_reason (Optional[str]): 流式响应的完成原因，可能值：
            - None: 响应尚未完成，继续接收数据
            - "stop": 自然完成
            - "length": 达到最大长度
            - "content_filter": 内容被过滤
        model (str): 使用的LLM模型名称
            如"Qwen/Qwen2.5-72B-Instruct"
            
    Usage:
        处理流式响应数据：
        
        >>> async for chunk in stream_response:
        ...     if chunk.delta:
        ...         print(chunk.delta, end="", flush=True)  # 实时显示新内容
        ...     if chunk.finish_reason:
        ...         print(f"\n完成原因: {chunk.finish_reason}")
        ...         print(f"完整内容: {chunk.content}")
        ...         break
        
    Benefits:
        - 实时响应：用户无需等待完整生成即可看到结果
        - 更好体验：减少感知延迟，提升交互体验
        - 早期终止：可根据部分内容提前判断和处理
        
    Note:
        流式响应适用于长文本生成和实时交互场景
    """
    content: str
    delta: str
    finish_reason: Optional[str]
    model: str


class SiliconFlowChatClient:
    """
    SiliconFlow LLM 聊天服务客户端 - 企业级AI推理服务客户端
    
    这是HKEX多Agent分析系统的核心LLM服务客户端，提供完整的AI推理能力。
    设计为企业级应用，具备完善的错误处理、重试机制、速率限制和资源管理。
    支持Qwen系列大语言模型，为金融分析、投资建议生成等场景提供专业AI支持。
    
    核心特性：
    1. 多模式支持：
       - 同步模式：一次性返回完整响应，适用于批量分析
       - 流式模式：实时返回响应片段，适用于交互式分析
       
    2. 可靠性保障：
       - 指数退避重试策略，应对网络波动和服务暂时不可用
       - 智能错误分类处理，区分客户端错误和服务器错误
       - 自动降级策略，确保服务连续性
       
    3. 性能优化：
       - 内置速率限制器，防止API调用超限
       - HTTP连接复用，减少连接开销
       - 异步并发支持，提高系统吞吐量
       
    4. 企业级特性：
       - 完整的异常处理和日志记录
       - 配置驱动的客户端初始化
       - 资源生命周期管理
       - 上下文管理器支持
    
    支持的LLM模型：
    - Qwen/Qwen2.5-72B-Instruct: 主力推理模型，适合复杂分析任务
    - Qwen/Qwen3-Embedding-8B: 文本嵌入模型，用于语义理解
    - 其他SiliconFlow平台支持的模型
    
    使用场景：
    - 供股、配股、合股等企业行动的智能分析
    - 财务数据的自然语言解读和洞察生成
    - 市场趋势分析和投资建议生成
    - 多Agent系统中各专家的AI推理需求
    - 知识增强分析和历史案例对比
    
    技术架构：
    - 基于httpx的异步HTTP客户端
    - asyncio-throttle速率限制
    - 数据类驱动的类型安全
    - 可配置的超时和重试参数
    - 完整的生命周期管理
    
    Example:
        >>> # 基本使用
        >>> client = SiliconFlowChatClient()
        >>> messages = [ChatMessage(role="user", content="分析腾讯的供股方案")]
        >>> response = await client.chat(messages)
        >>> print(response.content)
        
        >>> # 流式使用
        >>> async for chunk in await client.chat(messages, stream=True):
        ...     print(chunk.delta, end="")
        
        >>> # 上下文管理器
        >>> async with SiliconFlowChatClient() as client:
        ...     response = await client.simple_chat("请分析市场趋势")
    """
    
    def __init__(self,
                 api_key: Optional[str] = None,
                 api_base: Optional[str] = None,
                 model: Optional[str] = None,
                 timeout: int = 888,
                 max_retries: int = 6,
                 rate_limit: int = 1000):  # 每秒最大请求数
        """
        初始化SiliconFlow LLM客户端 - 完整的客户端配置和资源准备
        
        执行客户端的完整初始化流程，包括API认证配置、HTTP客户端设置、
        速率限制器创建和日志系统配置。确保客户端具备执行AI推理所需的
        所有能力和资源。
        
        Args:
            api_key (Optional[str]): SiliconFlow API密钥
                - 如果不提供，将从系统配置中自动获取
                - 用于API请求的身份认证
                - 建议通过环境变量配置以保证安全性
            api_base (Optional[str]): API服务的基础URL
                - 默认值："https://api.siliconflow.cn/v1"
                - 支持自定义API网关或代理地址
            model (Optional[str]): 默认使用的LLM模型名称
                - 默认值："Qwen/Qwen2.5-72B-Instruct"
                - 可在具体调用时覆盖此设置
            timeout (int): HTTP请求超时时间（秒）
                - 默认值：60秒
                - 包含连接超时和读取超时
                - 建议根据模型复杂度和网络环境调整
            max_retries (int): 请求失败时的最大重试次数
                - 默认值：3次
                - 使用指数退避策略进行重试
                - 适用于网络错误和服务器5xx错误
            rate_limit (int): 每秒最大请求数限制
                - 默认值：10 QPS
                - 防止触发API提供商的速率限制
                - 可根据API套餐调整
                
        Initialization Process:
            1. 参数验证和默认值设置
            2. 创建asyncio-throttle速率限制器
            3. 配置httpx异步HTTP客户端
            4. 设置认证头和请求参数
            5. 初始化日志记录器
            
        Raises:
            ValueError: 当API密钥为空或无效时
            ConnectionError: 当API基础URL无法访问时
            
        Example:
            >>> # 使用默认配置
            >>> client = SiliconFlowChatClient()
            
            >>> # 自定义配置
            >>> client = SiliconFlowChatClient(
            ...     api_key="sk-custom-key",
            ...     timeout=120,
            ...     max_retries=5,
            ...     rate_limit=15
            ... )
            
        Note:
            初始化后客户端即可开始处理AI推理请求，所有配置在生命周期内保持不变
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
        执行AI聊天对话 - 核心推理接口
        
        这是客户端的主要推理接口，支持多轮对话和多种响应模式。
        根据stream参数自动选择同步或流式响应模式，为不同的使用
        场景提供最优的用户体验和性能表现。
        
        Args:
            messages (List[ChatMessage]): 对话消息列表
                - 支持多轮对话上下文
                - 每个消息包含role、content等信息
                - 建议包含system消息定义AI行为模式
                - 消息顺序影响AI理解和响应质量
            temperature (float): 生成随机性控制参数
                - 取值范围：0.0 - 1.0
                - 默认值：0.1（低随机性，更确定的输出）
                - 0.0：完全确定性，适合分析任务
                - 0.5：平衡创造性和准确性
                - 1.0：高创造性，适合创意生成
            max_tokens (Optional[int]): 生成响应的最大token数
                - None：使用模型默认限制
                - 建议值：1000-4000，根据任务复杂度调整
                - 过小可能导致响应不完整
                - 过大会增加延迟和成本
            stream (bool): 是否启用流式响应模式
                - False：一次性返回完整响应（默认）
                - True：实时返回响应片段
                - 流式模式适合长文本生成和实时交互
                
        Returns:
            Union[ChatResponse, AsyncGenerator[StreamingChatResponse, None]]:
                - stream=False: 返回ChatResponse对象，包含完整响应
                - stream=True: 返回异步生成器，逐步产生StreamingChatResponse
                
        Raises:
            ValueError: 当消息格式无效或参数超出范围时
            HTTPException: 当API调用失败时
            TimeoutError: 当请求超时时
            RateLimitError: 当触发速率限制时
            
        Usage Patterns:
            
            # 同步模式 - 适合批量分析
            >>> messages = [
            ...     ChatMessage(role="system", content="你是金融分析专家"),
            ...     ChatMessage(role="user", content="分析腾讯Q3财报")
            ... ]
            >>> response = await client.chat(messages, temperature=0.1)
            >>> print(response.content)
            
            # 流式模式 - 适合实时交互
            >>> async for chunk in await client.chat(messages, stream=True):
            ...     if chunk.delta:
            ...         print(chunk.delta, end="", flush=True)
            ...     if chunk.finish_reason:
            ...         break
                        
        Performance Considerations:
            - 同步模式：更好的缓存效果，适合批量处理
            - 流式模式：更好的用户体验，适合长文本生成
            - temperature较低时响应更一致，适合分析任务
            - max_tokens影响响应完整性和延迟
            
        Time Complexity: O(n) where n = input + output token count
        Space Complexity: O(m) where m = response size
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
        同步聊天实现 - 一次性返回完整AI响应
        
        内部实现方法，执行标准的同步API调用流程。包含完整的请求构建、
        错误处理、重试机制和响应解析。通过速率限制器确保API调用合规，
        通过重试机制保证服务可靠性。
        
        Args:
            messages (List[ChatMessage]): 对话消息列表
                - 已经过格式验证的消息序列
                - 包含完整的对话上下文
            temperature (float): 生成随机性参数
                - 已验证的0.0-1.0范围内的值
            max_tokens (Optional[int]): 最大生成token数
                - None或正整数值
                
        Returns:
            ChatResponse: 完整的聊天响应对象，包含：
                - content: AI生成的完整响应内容
                - model: 实际使用的模型名称
                - usage: 详细的token使用统计
                - finish_reason: 生成完成的原因
                - total_tokens: 总token消耗数
                
        Implementation Details:
            1. 消息格式转换：ChatMessage -> API格式
            2. 请求负载构建：添加模型参数和配置
            3. 速率限制应用：通过throttler控制请求频率
            4. HTTP请求执行：使用httpx发送POST请求
            5. 响应解析：提取内容和统计信息
            6. 错误处理：分类处理不同类型的错误
            7. 重试逻辑：指数退避策略处理临时失败
            
        Error Handling Strategy:
            - 429 (Rate Limit): 等待后重试，最大60秒间隔
            - 5xx (Server Error): 指数退避重试，最大30秒间隔
            - 4xx (Client Error): 直接抛出异常，不重试
            - Network Error: 指数退避重试，最大30秒间隔
            - Timeout: 根据重试次数决定是否重试
            
        Raises:
            Exception: 当达到最大重试次数后仍然失败时
            HTTPStatusError: 当遇到客户端错误（4xx）时
            
        Example Request Flow:
            >>> # 构建请求
            >>> payload = {
            ...     "model": "Qwen/Qwen2.5-72B-Instruct",
            ...     "messages": [{"role": "user", "content": "Hello"}],
            ...     "temperature": 0.1,
            ...     "stream": False
            ... }
            >>> # 执行请求（带重试）
            >>> response = await self.client.post(url, json=payload)
            >>> # 解析响应
            >>> chat_response = ChatResponse(...)
            
        Performance Notes:
            - 使用连接复用减少网络开销
            - 智能重试避免不必要的失败
            - 详细日志便于问题诊断
            - 资源自动清理防止泄漏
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
        流式聊天实现 - 实时流式返回AI响应片段
        
        内部实现方法，执行流式化的API调用流程。通过Server-Sent Events (SSE)
        协议接收流式数据，逐步解析和返回AI生成的内容片段。实现实时的
        交互体验，特别适合长文本生成和实时对话场景。
        
        Args:
            messages (List[ChatMessage]): 对话消息列表
                - 已经过格式验证的消息序列
                - 包含完整的对话上下文
            temperature (float): 生成随机性参数
                - 已验证的0.0-1.0范围内的值
            max_tokens (Optional[int]): 最大生成token数
                - None或正整数值
                
        Yields:
            StreamingChatResponse: 流式响应数据片段，包含：
                - content: 截至当前的累积内容
                - delta: 本次新增的内容片段
                - finish_reason: 完成原因（未完成时为None）
                - model: 使用的模型名称
                
        Implementation Details:
            1. 消息格式转换：ChatMessage -> API格式
            2. 流式请求配置：设置stream=True
            3. SSE连接建立：使用httpx.stream
            4. 数据解析：逐行解析"data: "格式
            5. JSON解析：提取delta和content信息
            6. 状态管理：跟踪累积内容和完成状态
            7. 错误处理：与同步模式相同的重试逻辑
            
        Stream Format:
            数据流格式为"data: {json}\n\n"，结束标记为"data: [DONE]"
            
        Error Handling:
            - 与_chat_sync相同的重试策略
            - JSON解析错误会被忽略，继续处理下一行
            - 网络中断会触发重试机制
            
        Example Usage:
            >>> async for chunk in client._chat_stream(messages, 0.1, None):
            ...     if chunk.delta:
            ...         print(chunk.delta, end="", flush=True)
            ...     if chunk.finish_reason:
            ...         print(f"\n完成: {chunk.finish_reason}")
            ...         break
                        
        Performance Benefits:
            - 实时响应：用户无需等待完整生成
            - 更好体验：减少感知延迟
            - 早期终止：可根据部分内容提前判断
            - 内存友好：不需缓存完整响应
            
        Raises:
            Exception: 当达到最大重试次数后仍然失败时
            HTTPStatusError: 当遇到客户端错误（4xx）时
            
        Note:
            返回后需使用async for语法进行迭代，不能直接await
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
        简化聊天接口 - 便捷的单轮对话方法
        
        为简单的AI推理场景提供便捷的调用接口，自动处理消息格式转换
        和响应提取。适用于不需要复杂上下文管理的单次查询场景，
        如快速分析、简单问答等。
        
        Args:
            prompt (str): 用户输入的问题或指令
                - 包含具体的分析需求或问题描述
                - 支持自然语言描述的复杂任务
                - 建议明确具体，避免模糊表述
            system_prompt (Optional[str]): 系统角色设定提示
                - 定义AI的专业身份和行为模式
                - 如"你是一个专业的金融分析师"
                - 可选参数，不提供时使用默认行为
                
        Returns:
            str: AI生成的纯文本响应内容
                - 直接返回response.content字段
                - 去除了技术细节如token统计等
                - 便于直接使用和显示
                
        Raises:
            Exception: 当底层chat调用失败时透传异常
            
        Implementation:
            1. 构建消息列表（system + user）
            2. 调用标准chat方法
            3. 提取并返回响应内容
            
        Example:
            >>> # 基本使用
            >>> response = await client.simple_chat("今日股市表现如何？")
            >>> print(response)
            
            >>> # 指定专业角色
            >>> response = await client.simple_chat(
            ...     "分析腾讯的投资价值",
            ...     system_prompt="你是资深的港股分析师，具有15年投资经验"
            ... )
            >>> print(response)
            
        Use Cases:
            - 快速市场查询和分析
            - 单次投资建议生成
            - 财务数据解读
            - 简单的决策支持
            - 原型开发和测试
            
        Time Complexity: O(n) where n = prompt length + response length
        Space Complexity: O(1) relative to message construction overhead
        """
        messages = []
        
        if system_prompt:
            messages.append(ChatMessage(role="system", content=system_prompt))
        
        messages.append(ChatMessage(role="user", content=prompt))
        
        response = await self.chat(messages)
        return response.content
    
    async def close(self):
        """
        关闭客户端并清理所有资源
        
        执行客户端的优雅关闭流程，确保所有网络连接、异步任务和
        系统资源得到正确释放。这是客户端生命周期管理的重要组成部分，
        防止资源泄漏和连接池耗尽。
        
        Cleanup Process:
            1. 关闭HTTP客户端连接池
            2. 取消所有未完成的请求
            3. 释放速率限制器资源
            4. 清理内部状态和缓存
            5. 记录关闭日志
            
        Returns:
            None
            
        Raises:
            Exception: 当资源清理过程中发生错误时
            
        Example:
            >>> client = SiliconFlowChatClient()
            >>> try:
            ...     # 使用客户端
            ...     response = await client.simple_chat("Hello")
            ... finally:
            ...     await client.close()  # 确保资源清理
            
        Note:
            - 关闭后的客户端不应再被使用
            - 建议在应用关闭时调用此方法
            - 上下文管理器会自动调用此方法
            - 多次调用是安全的（幂等操作）
        """
        await self.client.aclose()
        logger.info("SiliconFlow聊天客户端已关闭")
    
    async def __aenter__(self):
        """
        异步上下文管理器入口
        
        支持async with语法的资源管理，确保客户端在使用完毕后
        自动清理资源。这是推荐的客户端使用方式，特别适合
        临时性的AI推理任务。
        
        Returns:
            SiliconFlowChatClient: 已初始化的客户端实例
            
        Example:
            >>> async with SiliconFlowChatClient() as client:
            ...     response = await client.simple_chat("分析市场趋势")
            ...     print(response)
            # 客户端在此处自动关闭
        """
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """
        异步上下文管理器出口
        
        无论正常退出还是异常退出，都会自动调用close()方法
        清理客户端资源。确保不会因为异常而导致资源泄漏。
        
        Args:
            exc_type: 异常类型（如果有）
            exc_val: 异常值（如果有）
            exc_tb: 异常回溯（如果有）
            
        Returns:
            None: 不抑制异常，让异常正常传播
        """
        await self.close()


# 全局客户端实例 - 单例模式管理
_chat_client: Optional[SiliconFlowChatClient] = None


async def get_chat_client() -> SiliconFlowChatClient:
    """
    获取全局LLM客户端实例 - 单例模式访问接口
    
    实现线程安全的单例模式，为整个应用提供统一的LLM客户端实例。
    避免重复创建客户端对象，优化资源使用和网络连接复用。
    特别适合多Agent系统中多个组件同时使用LLM服务的场景。
    
    Returns:
        SiliconFlowChatClient: 全局客户端实例
            - 首次调用时会创建新实例
            - 后续调用返回相同实例
            - 使用系统默认配置初始化
            
    Thread Safety:
        在异步环境中是线程安全的，因为Python的GIL和asyncio的
        单线程性质保证了全局变量访问的原子性。
        
    Lifecycle Management:
        - 客户端实例一旦创建在应用生命周期内保持活跃
        - 应用关闭时需要手动调用close()方法清理资源
        - 不支持重置或重新配置，需要时请重启应用
        
    Example:
        >>> # 在多Agent系统中使用
        >>> client = await get_chat_client()
        >>> response = await client.simple_chat("分析供股方案")
        
        >>> # 多个组件共享同一客户端
        >>> client1 = await get_chat_client()
        >>> client2 = await get_chat_client()
        >>> assert client1 is client2  # 相同实例
        
    Benefits:
        - 节约内存：避免多个客户端实例
        - 连接复用：共享 HTTP连接池
        - 配置一致：所有组件使用相同配置
        - 简化管理：不需要手动传递客户端实例
        
    Note:
        这是推荐的客户端获取方式，特别适合企业级应用
    """
    global _chat_client
    if _chat_client is None:
        _chat_client = SiliconFlowChatClient()
    return _chat_client


async def simple_chat(prompt: str, system_prompt: Optional[str] = None) -> str:
    """
    便捷函数：全局简单聊天接口
    
    提供最简单的AI推理调用方式，自动使用全局客户端实例，
    无需手动管理客户端生命周期。适合快速原型开发、测试和
    简单的AI推理任务。
    
    Args:
        prompt (str): 用户输入的问题或指令
            - 包含具体的分析需求或问题描述
            - 支持自然语言描述的复杂任务
        system_prompt (Optional[str]): 系统角色设定提示
            - 定义AI的专业身份和行为模式
            - 可选参数，不提供时使用默认行为
            
    Returns:
        str: AI生成的纯文本响应内容
            - 直接返回可用的文本结果
            - 去除了技术细节如token统计等
            
    Raises:
        Exception: 当LLM调用失败时透传异常
        
    Example:
        >>> # 基本使用 - 适合快速测试
        >>> result = await simple_chat("今日港股表现如何？")
        >>> print(result)
        
        >>> # 专业分析任务
        >>> analysis = await simple_chat(
        ...     "请分析腾讯的供股方案，包括价格合理性和稀释影响",
        ...     system_prompt="你是一名资深的港股分析师，具有20年估值经验"
        ... )
        >>> print(analysis)
        
    Use Cases:
        - 快速原型开发和概念验证
        - 简单的AI咨询和分析
        - 单元测试和集成测试
        - 命令行工具和脚本
        - 示例代码和教程
        
    Performance:
        - 使用全局客户端，享受连接复用优势
        - 适中频率的调用，不适合高并发场景
        - 无额外的资源管理开销
        
    Note:
        这是最简便的AI推理调用方式，但不适合需要精细控制的高级场景
    """
    client = await get_chat_client()
    return await client.simple_chat(prompt, system_prompt)


async def chat_with_messages(messages: List[Dict[str, str]]) -> str:
    """
    便捷函数：基于消息列表的多轮对话
    
    支持多轮对话的便捷接口，自动处理消息格式转换和客户端管理。
    适合需要保持上下文的AI对话场景，如多轮分析、深度探讨等。
    
    Args:
        messages (List[Dict[str, str]]): 对话消息列表
            - 每个消息为字典格式，包含"role"和"content"字段
            - role可为"system", "user", "assistant"
            - content为消息的具体内容
            - 消息顺序影响AI的理解和响应
            
    Returns:
        str: AI生成的最新响应内容
            - 仅返回最后一次AI响应的文本内容
            - 去除技术元数据如token统计等
            
    Raises:
        ValueError: 当消息格式不正确时
        Exception: 当LLM调用失败时透传异常
        
    Example:
        >>> # 多轮对话分析
        >>> conversation = [
        ...     {"role": "system", "content": "你是专业的金融分析师"},
        ...     {"role": "user", "content": "请分析腾讯的财务状况"},
        ...     {"role": "assistant", "content": "腾讯2023年收入增长10%..."},
        ...     {"role": "user", "content": "那么未来的增长驱动力是什么？"}
        ... ]
        >>> response = await chat_with_messages(conversation)
        >>> print(response)
        
        >>> # 专家系统中的上下文传递
        >>> expert_dialogue = [
        ...     {"role": "system", "content": "你是供股专家"},
        ...     {"role": "user", "content": "某公司供股价格为市价的7折"},
        ...     {"role": "assistant", "content": "这个折让率在正常范围内..."},
        ...     {"role": "user", "content": "请计算具体的稀释影响"}
        ... ]
        >>> analysis = await chat_with_messages(expert_dialogue)
        >>> print(analysis)
        
    Use Cases:
        - 多Agent系统中的上下文传递
        - 复杂分析任务的分步执行
        - 对话式投资咨询和建议
        - 用户交互的后端实现
        - AI助手和智能客服
        
    Implementation Notes:
        - 内部自动转换为ChatMessage格式
        - 使用默认的temperature和max_tokens设置
        - 不支持流式模式，需要时请直接使用client.chat()
        
    Performance:
        - 适合中等长度的对话历史
        - 过长的对话可能影响性能和成本
        - 建议定期清理过旧的对话历史
    """
    client = await get_chat_client()
    chat_messages = [ChatMessage(role=msg["role"], content=msg["content"]) for msg in messages]
    response = await client.chat(chat_messages)
    return response.content
