"""
Agent管理器
统一管理所有专家Agent，协调任务分配和消息传递
"""

import logging
import asyncio
from typing import Dict, List, Optional, Any, Type
from dataclasses import dataclass
from datetime import datetime
import json

from .base_agent import BaseExpertAgent, AgentRole, AgentTask, AgentMessage, TaskStatus, TaskPriority

logger = logging.getLogger(__name__)


@dataclass
class AgentRegistry:
    """Agent注册信息"""
    agent: BaseExpertAgent
    is_available: bool = True
    current_load: int = 0
    max_load: int = 1
    last_heartbeat: datetime = None


class AgentsManager:
    """
    Agent管理器
    
    负责：
    1. Agent注册和发现
    2. 任务路由和分配
    3. 消息传递
    4. 负载均衡
    5. 健康监控
    """
    
    def __init__(self):
        """初始化Agent管理器"""
        self.agents: Dict[str, AgentRegistry] = {}
        self.role_mapping: Dict[AgentRole, List[str]] = {}
        self.task_queue: List[AgentTask] = []
        self.message_router: Dict[str, List[AgentMessage]] = {}
        
        # 管理器状态
        self.is_running = False
        self.total_tasks_processed = 0
        self.failed_tasks = 0
        
        logger.info("Agent管理器初始化完成")
    
    def register_agent(self, agent: BaseExpertAgent) -> bool:
        """
        注册Agent
        
        Args:
            agent: 要注册的Agent
            
        Returns:
            是否注册成功
        """
        try:
            if agent.agent_id in self.agents:
                logger.warning(f"Agent {agent.agent_id} 已存在，跳过注册")
                return False
            
            # 创建注册信息
            registry = AgentRegistry(
                agent=agent,
                is_available=True,
                current_load=0,
                max_load=agent.max_concurrent_tasks,
                last_heartbeat=datetime.now()
            )
            
            # 注册Agent
            self.agents[agent.agent_id] = registry
            
            # 更新角色映射
            if agent.role not in self.role_mapping:
                self.role_mapping[agent.role] = []
            self.role_mapping[agent.role].append(agent.agent_id)
            
            # 初始化消息路由
            self.message_router[agent.agent_id] = []
            
            logger.info(f"成功注册Agent: {agent.name} ({agent.agent_id})")
            return True
            
        except Exception as e:
            logger.error(f"注册Agent失败: {e}")
            return False
    
    def unregister_agent(self, agent_id: str) -> bool:
        """
        注销Agent
        
        Args:
            agent_id: Agent ID
            
        Returns:
            是否注销成功
        """
        try:
            if agent_id not in self.agents:
                logger.warning(f"Agent {agent_id} 不存在")
                return False
            
            registry = self.agents[agent_id]
            agent = registry.agent
            
            # 从角色映射中移除
            if agent.role in self.role_mapping:
                self.role_mapping[agent.role].remove(agent_id)
                if not self.role_mapping[agent.role]:
                    del self.role_mapping[agent.role]
            
            # 清理消息路由
            if agent_id in self.message_router:
                del self.message_router[agent_id]
            
            # 移除Agent
            del self.agents[agent_id]
            
            logger.info(f"成功注销Agent: {agent.name} ({agent_id})")
            return True
            
        except Exception as e:
            logger.error(f"注销Agent失败: {e}")
            return False
    
    def get_agent(self, agent_id: str) -> Optional[BaseExpertAgent]:
        """
        获取Agent实例
        
        Args:
            agent_id: Agent ID
            
        Returns:
            Agent实例或None
        """
        registry = self.agents.get(agent_id)
        return registry.agent if registry else None
    
    def get_agents_by_role(self, role: AgentRole) -> List[BaseExpertAgent]:
        """
        根据角色获取Agent列表
        
        Args:
            role: Agent角色
            
        Returns:
            Agent列表
        """
        agent_ids = self.role_mapping.get(role, [])
        return [self.agents[agent_id].agent for agent_id in agent_ids if agent_id in self.agents]
    
    def find_available_agent(self, role: AgentRole) -> Optional[BaseExpertAgent]:
        """
        查找可用的Agent
        
        Args:
            role: 需要的Agent角色
            
        Returns:
            可用的Agent或None
        """
        agents = self.get_agents_by_role(role)
        
        # 按负载排序，选择负载最低的可用Agent
        available_agents = [
            agent for agent in agents 
            if self.agents[agent.agent_id].is_available and 
               self.agents[agent.agent_id].current_load < self.agents[agent.agent_id].max_load
        ]
        
        if not available_agents:
            return None
        
        # 选择负载最低的Agent
        return min(available_agents, 
                  key=lambda a: self.agents[a.agent_id].current_load)
    
    async def assign_task(self, 
                         task: AgentTask,
                         role: Optional[AgentRole] = None,
                         specific_agent_id: Optional[str] = None) -> Optional[AgentTask]:
        """
        分配任务给Agent
        
        Args:
            task: 要分配的任务
            role: 指定Agent角色
            specific_agent_id: 指定特定Agent ID
            
        Returns:
            更新后的任务或None
        """
        try:
            target_agent = None
            
            # 选择目标Agent
            if specific_agent_id:
                target_agent = self.get_agent(specific_agent_id)
                if not target_agent:
                    logger.error(f"指定的Agent {specific_agent_id} 不存在")
                    return None
            elif role:
                target_agent = self.find_available_agent(role)
                if not target_agent:
                    logger.warning(f"没有可用的 {role.value} Agent")
                    return None
            else:
                logger.error("必须指定Agent角色或ID")
                return None
            
            # 检查Agent可用性
            registry = self.agents[target_agent.agent_id]
            if not registry.is_available:
                logger.warning(f"Agent {target_agent.agent_id} 不可用")
                return None
            
            # 更新负载
            registry.current_load += 1
            
            try:
                # 执行任务
                logger.info(f"分配任务 '{task.title}' 给 Agent {target_agent.name}")
                task_result = await target_agent.process_task(task)
                
                # 更新任务状态
                if isinstance(task_result, dict) and "error" in task_result:
                    task.status = TaskStatus.FAILED
                    task.error = task_result["error"]
                    task.result = task_result
                else:
                    task.status = TaskStatus.COMPLETED
                    task.result = task_result
                
                completed_task = task
                
                # 更新统计
                self.total_tasks_processed += 1
                if completed_task.status == TaskStatus.FAILED:
                    self.failed_tasks += 1
                
                return completed_task
                
            finally:
                # 减少负载
                registry.current_load = max(0, registry.current_load - 1)
                
        except Exception as e:
            logger.error(f"分配任务失败: {e}")
            if task:
                task.status = TaskStatus.FAILED
                task.error = str(e)
            return task
    
    async def batch_assign_tasks(self, 
                                tasks: List[AgentTask],
                                role: Optional[AgentRole] = None) -> List[AgentTask]:
        """
        批量分配任务
        
        Args:
            tasks: 任务列表
            role: 指定Agent角色
            
        Returns:
            完成的任务列表
        """
        # 按优先级排序
        sorted_tasks = sorted(tasks, key=lambda t: t.priority.value, reverse=True)
        
        # 并发执行
        async def process_task(task):
            return await self.assign_task(task, role)
        
        # 控制并发数量
        max_concurrent = min(len(sorted_tasks), len(self.agents))
        semaphore = asyncio.Semaphore(max_concurrent)
        
        async def bounded_process(task):
            async with semaphore:
                return await process_task(task)
        
        # 执行所有任务
        results = await asyncio.gather(
            *[bounded_process(task) for task in sorted_tasks],
            return_exceptions=True
        )
        
        # 处理结果
        completed_tasks = []
        for i, result in enumerate(results):
            if isinstance(result, Exception):
                logger.error(f"任务处理异常: {result}")
                sorted_tasks[i].status = TaskStatus.FAILED
                sorted_tasks[i].error = str(result)
                completed_tasks.append(sorted_tasks[i])
            else:
                completed_tasks.append(result)
        
        return completed_tasks
    
    def send_message(self, message: AgentMessage) -> bool:
        """
        发送消息
        
        Args:
            message: 要发送的消息
            
        Returns:
            是否发送成功
        """
        try:
            if message.receiver_id not in self.message_router:
                logger.error(f"接收者 {message.receiver_id} 不存在")
                return False
            
            # 添加到消息队列
            self.message_router[message.receiver_id].append(message)
            
            # 通知接收者 (可以添加消息通知逻辑)
            # receiver_agent = self.get_agent(message.receiver_id)
            # if receiver_agent:
            #     receiver_agent.receive_message(message)
            
            logger.info(f"消息发送成功: {message.sender_id} -> {message.receiver_id}")
            return True
            
        except Exception as e:
            logger.error(f"发送消息失败: {e}")
            return False
    
    def broadcast_message(self, 
                         sender_id: str,
                         content: Any,
                         message_type: str = "broadcast",
                         role_filter: Optional[AgentRole] = None) -> int:
        """
        广播消息
        
        Args:
            sender_id: 发送者ID
            content: 消息内容
            message_type: 消息类型
            role_filter: 角色过滤器
            
        Returns:
            成功发送的消息数量
        """
        sent_count = 0
        
        for agent_id, registry in self.agents.items():
            # 跳过发送者自己
            if agent_id == sender_id:
                continue
            
            # 角色过滤
            if role_filter and registry.agent.role != role_filter:
                continue
            
            message = AgentMessage(
                sender_id=sender_id,
                receiver_id=agent_id,
                message_type=message_type,
                content=content
            )
            
            if self.send_message(message):
                sent_count += 1
        
        logger.info(f"广播消息完成: {sent_count} 个接收者")
        return sent_count
    
    def get_system_status(self) -> Dict[str, Any]:
        """
        获取系统状态
        
        Returns:
            系统状态字典
        """
        agent_statuses = {}
        total_load = 0
        available_agents = 0
        
        for agent_id, registry in self.agents.items():
            agent_status = registry.agent.get_status()
            agent_status.update({
                "current_load": registry.current_load,
                "max_load": registry.max_load,
                "is_available": registry.is_available
            })
            agent_statuses[agent_id] = agent_status
            
            total_load += registry.current_load
            if registry.is_available:
                available_agents += 1
        
        return {
            "total_agents": len(self.agents),
            "available_agents": available_agents,
            "total_load": total_load,
            "total_tasks_processed": self.total_tasks_processed,
            "failed_tasks": self.failed_tasks,
            "success_rate": (
                (self.total_tasks_processed - self.failed_tasks) / self.total_tasks_processed 
                if self.total_tasks_processed > 0 else 0
            ),
            "role_distribution": {
                role.value: len(agent_ids) 
                for role, agent_ids in self.role_mapping.items()
            },
            "agents": agent_statuses
        }
    
    def create_task(self,
                   title: str,
                   description: str,
                   input_data: Any,
                   priority: TaskPriority = TaskPriority.NORMAL,
                   metadata: Optional[Dict[str, Any]] = None) -> AgentTask:
        """
        创建任务
        
        Args:
            title: 任务标题
            description: 任务描述
            input_data: 输入数据
            priority: 任务优先级
            metadata: 元数据
            
        Returns:
            任务对象
        """
        return AgentTask(
            title=title,
            description=description,
            input_data=input_data,
            priority=priority,
            metadata=metadata or {}
        )
    
    async def shutdown(self):
        """关闭管理器"""
        logger.info("正在关闭Agent管理器...")
        
        # 等待所有任务完成
        for registry in self.agents.values():
            if registry.current_load > 0:
                logger.info(f"等待Agent {registry.agent.name} 完成任务...")
                # 这里可以添加等待逻辑
        
        self.is_running = False
        logger.info("Agent管理器已关闭")
    
    def __str__(self) -> str:
        return f"AgentsManager(agents={len(self.agents)}, tasks_processed={self.total_tasks_processed})"
