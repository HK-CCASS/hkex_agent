"""
基础Agent抽象类
为所有专业Agent提供统一的接口和通用功能
"""

import logging
import time
import uuid
from abc import ABC, abstractmethod
from typing import Dict, List, Any, Optional, Union
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum

from services.llm.siliconflow_chat import SiliconFlowChatClient, ChatMessage

logger = logging.getLogger(__name__)


class AgentRole(Enum):
    """Agent角色枚举"""
    RIGHTS_ISSUE_EXPERT = "rights_issue_expert"  # 供股专家
    PLACEMENT_EXPERT = "placement_expert"        # 配股专家
    CONSOLIDATION_EXPERT = "consolidation_expert"  # 合股专家
    MARKET_ANALYST = "market_analyst"            # 市场分析师
    SUMMARY_EXPERT = "summary_expert"            # 汇总专家
    COORDINATOR = "coordinator"                  # 协调者


class TaskPriority(Enum):
    """任务优先级"""
    LOW = 1
    NORMAL = 2
    HIGH = 3
    URGENT = 4


class TaskStatus(Enum):
    """任务状态"""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


@dataclass
class AgentMessage:
    """Agent间消息结构"""
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    sender_id: str = ""
    receiver_id: str = ""
    message_type: str = "text"
    content: Any = None
    metadata: Dict[str, Any] = field(default_factory=dict)
    timestamp: datetime = field(default_factory=datetime.now)


@dataclass
class AgentTask:
    """Agent任务结构"""
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    title: str = ""
    description: str = ""
    input_data: Any = None
    priority: TaskPriority = TaskPriority.NORMAL
    status: TaskStatus = TaskStatus.PENDING
    result: Any = None
    error: Optional[str] = None
    created_at: datetime = field(default_factory=datetime.now)
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class AgentCapability:
    """Agent能力描述"""
    name: str
    description: str
    input_types: List[str]
    output_types: List[str]
    dependencies: List[str] = field(default_factory=list)


class BaseExpertAgent(ABC):
    """
    基础专家Agent抽象类
    
    所有专业Agent都应继承此类，实现具体的专业分析逻辑
    """
    
    def __init__(self, 
                 agent_id: str,
                 role: AgentRole,
                 name: str,
                 description: str,
                 llm_client: Optional[SiliconFlowChatClient] = None):
        """
        初始化基础Agent
        
        Args:
            agent_id: Agent唯一标识
            role: Agent角色
            name: Agent名称
            description: Agent描述
            llm_client: LLM客户端
        """
        self.agent_id = agent_id
        self.role = role
        self.name = name
        self.description = description
        self.llm_client = llm_client or SiliconFlowChatClient()
        
        # Agent状态
        self.is_active = False
        self.current_task: Optional[AgentTask] = None
        self.task_history: List[AgentTask] = []
        self.message_queue: List[AgentMessage] = []
        
        # 性能统计
        self.total_tasks_completed = 0
        self.total_execution_time = 0.0
        self.average_response_time = 0.0
        
        # Agent配置
        self.max_concurrent_tasks = 1
        self.timeout_seconds = 300  # 5分钟超时
        
        logger.info(f"Agent initialized: {self.name} ({self.agent_id})")
    
    @property
    @abstractmethod
    def capabilities(self) -> List[AgentCapability]:
        """返回Agent的能力列表"""
        pass
    
    @property
    @abstractmethod
    def system_prompt(self) -> str:
        """返回Agent的系统提示词"""
        pass
    
    @abstractmethod
    async def process_task(self, task: AgentTask) -> Any:
        """
        处理具体任务的抽象方法
        
        Args:
            task: 要处理的任务
            
        Returns:
            任务处理结果
        """
        pass
    
    async def execute_task(self, task: AgentTask) -> AgentTask:
        """
        执行任务的通用流程
        
        Args:
            task: 要执行的任务
            
        Returns:
            更新后的任务对象
        """
        start_time = time.time()
        
        try:
            logger.info(f"Agent {self.name} 开始执行任务: {task.title}")
            
            # 更新任务状态
            task.status = TaskStatus.RUNNING
            task.started_at = datetime.now()
            self.current_task = task
            
            # 执行具体任务
            result = await self.process_task(task)
            
            # 任务完成
            task.result = result
            task.status = TaskStatus.COMPLETED
            task.completed_at = datetime.now()
            
            # 更新统计信息
            execution_time = time.time() - start_time
            self.total_tasks_completed += 1
            self.total_execution_time += execution_time
            self.average_response_time = self.total_execution_time / self.total_tasks_completed
            
            logger.info(f"Agent {self.name} 任务完成: {task.title} (耗时: {execution_time:.2f}秒)")
            
        except Exception as e:
            # 任务失败
            task.error = str(e)
            task.status = TaskStatus.FAILED
            task.completed_at = datetime.now()
            
            logger.error(f"Agent {self.name} 任务失败: {task.title} - {e}")
        
        finally:
            # 清理当前任务
            self.current_task = None
            self.task_history.append(task)
            
            # 保持历史记录在合理范围内
            if len(self.task_history) > 100:
                self.task_history = self.task_history[-50:]
        
        return task
    
    async def chat_with_llm(self, 
                          user_message: str,
                          context: Optional[str] = None,
                          system_prompt: Optional[str] = None) -> str:
        """
        与LLM进行对话
        
        Args:
            user_message: 用户消息
            context: 上下文信息
            system_prompt: 自定义系统提示词
            
        Returns:
            LLM回复
        """
        try:
            # 构建消息
            messages = []
            
            # 系统提示词
            final_system_prompt = system_prompt or self.system_prompt
            if final_system_prompt:
                messages.append(ChatMessage(
                    role="system",
                    content=final_system_prompt
                ))
            
            # 上下文信息
            if context:
                messages.append(ChatMessage(
                    role="user", 
                    content=f"上下文信息：\n{context}"
                ))
            
            # 用户消息
            messages.append(ChatMessage(
                role="user",
                content=user_message
            ))
            
            # 调用LLM
            response = await self.llm_client.chat(
                messages=messages,
                temperature=0.7,
                max_tokens=2000
            )
            
            # 提取响应内容
            if hasattr(response, 'content'):
                return response.content
            else:
                return str(response)
            
        except Exception as e:
            logger.error(f"Agent {self.name} LLM调用失败: {e}")
            raise
    
    def send_message(self, 
                    receiver_id: str, 
                    content: Any,
                    message_type: str = "text") -> AgentMessage:
        """
        发送消息给其他Agent
        
        Args:
            receiver_id: 接收者Agent ID
            content: 消息内容
            message_type: 消息类型
            
        Returns:
            消息对象
        """
        message = AgentMessage(
            sender_id=self.agent_id,
            receiver_id=receiver_id,
            message_type=message_type,
            content=content
        )
        
        logger.info(f"Agent {self.name} 发送消息到 {receiver_id}: {message_type}")
        return message
    
    def receive_message(self, message: AgentMessage):
        """
        接收来自其他Agent的消息
        
        Args:
            message: 接收到的消息
        """
        self.message_queue.append(message)
        logger.info(f"Agent {self.name} 收到消息来自 {message.sender_id}: {message.message_type}")
    
    def get_status(self) -> Dict[str, Any]:
        """
        获取Agent状态信息
        
        Returns:
            状态字典
        """
        return {
            "agent_id": self.agent_id,
            "name": self.name,
            "role": self.role.value,
            "is_active": self.is_active,
            "current_task": self.current_task.title if self.current_task else None,
            "total_tasks_completed": self.total_tasks_completed,
            "average_response_time": self.average_response_time,
            "message_queue_size": len(self.message_queue),
            "capabilities": [cap.name for cap in self.capabilities]
        }
    
    def validate_task_input(self, task: AgentTask) -> bool:
        """
        验证任务输入是否符合Agent能力
        
        Args:
            task: 要验证的任务
            
        Returns:
            是否有效
        """
        # 基础验证逻辑，子类可以重写
        if not task.input_data:
            return False
        
        return True
    
    def create_structured_prompt(self, 
                                task_description: str,
                                data: Any,
                                output_format: str = "JSON") -> str:
        """
        创建结构化的提示词
        
        Args:
            task_description: 任务描述
            data: 输入数据
            output_format: 输出格式
            
        Returns:
            格式化的提示词
        """
        prompt = f"""
作为{self.name}，请按照以下要求完成任务：

任务描述：
{task_description}

输入数据：
{data}

输出要求：
- 格式：{output_format}
- 确保结果准确、专业
- 包含分析依据和关键指标
- 如有不确定性，请明确说明

请开始分析：
"""
        return prompt.strip()
    
    def __str__(self) -> str:
        return f"Agent({self.name}, {self.role.value}, active={self.is_active})"
    
    def __repr__(self) -> str:
        return self.__str__()
