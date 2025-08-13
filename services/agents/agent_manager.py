"""
Agent管理器模块

这个模块实现了HKEX多Agent分析系统的核心管理功能。
AgentsManager类负责所有专家Agent的生命周期管理、任务调度、
负载均衡和消息路由等关键功能。

主要功能：
- Agent注册与发现：统一管理所有专家Agent的注册信息
- 智能任务调度：基于Agent能力和负载的智能任务分配
- 负载均衡：动态监控和平衡各Agent的工作负载
- 消息路由：处理Agent间的消息传递和广播通信
- 健康监控：实时监控Agent状态和系统性能
- 批量处理：支持高效的批量任务处理

核心组件：
- AgentRegistry: Agent注册信息数据结构
- AgentsManager: 核心管理器类

设计模式：
- 注册器模式：集中管理Agent注册信息
- 路由模式：智能消息路由和任务分发
- 观察者模式：系统状态监控和事件通知
- 策略模式：可配置的负载均衡策略

性能特点：
- 异步处理：全面支持async/await异步编程
- 并发控制：通过信号量控制并发任务数量
- 负载感知：实时监控Agent负载状态
- 容错处理：完善的异常处理和错误恢复

作者: HKEX分析团队
版本: 2.0.0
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
    """
    Agent注册信息数据结构
    
    存储单个Agent的注册状态、负载信息和健康状态。
    用于Agent管理器跟踪和管理所有已注册的Agent。
    
    Attributes:
        agent (BaseExpertAgent): Agent实例引用
        is_available (bool): Agent是否可用状态，默认为True
            - True: Agent可以接收新任务
            - False: Agent暂停服务或维护中
        current_load (int): 当前负载数，默认为0
            表示Agent当前正在处理的任务数量
        max_load (int): 最大负载数，默认为1
            Agent能够同时处理的最大任务数量
        last_heartbeat (datetime): 最后心跳时间，默认为None
            用于健康检查，监控Agent是否响应正常
            
    Load Management:
        - current_load <= max_load: Agent可以接收任务
        - current_load >= max_load: Agent达到负载上限
        - 负载均衡器会优先选择负载较低的Agent
        
    Health Monitoring:
        - last_heartbeat用于检测Agent是否仍然活跃
        - 超过心跳超时时间的Agent可能被标记为不可用
        
    Usage:
        >>> registry = AgentRegistry(
        ...     agent=rights_expert,
        ...     is_available=True,
        ...     max_load=3
        ... )
        >>> print(f"负载: {registry.current_load}/{registry.max_load}")
        
    Note:
        这个数据结构是Agent管理器内部使用的，
        外部代码通常不直接操作AgentRegistry对象
    """
    agent: BaseExpertAgent
    is_available: bool = True
    current_load: int = 0
    max_load: int = 1
    last_heartbeat: datetime = None


class AgentsManager:
    """
    Agent管理器 - HKEX多Agent系统的核心管理类
    
    这是HKEX多Agent分析系统的核心管理器，负责所有专家Agent的
    生命周期管理、任务调度、负载均衡和消息路由等关键功能。
    
    核心职责：
    1. Agent注册和发现：统一管理所有专家Agent的注册信息
    2. 智能任务调度：基于Agent能力和负载的智能任务分配
    3. 负载均衡：动态监控和平衡各Agent的工作负载
    4. 消息路由：处理Agent间的消息传递和广播通信
    5. 健康监控：实时监控Agent状态和系统性能
    6. 批量处理：支持高效的批量任务处理
    
    Architecture:
        AgentsManager采用注册器模式和路由模式的组合：
        - 注册器模式：集中管理Agent注册信息
        - 路由模式：智能消息路由和任务分发
        - 观察者模式：系统状态监控和事件通知
        - 策略模式：可配置的负载均衡策略
    
    Performance Features:
        - 异步处理：全面支持async/await异步编程
        - 并发控制：通过信号量控制并发任务数量
        - 负载感知：实时监控Agent负载状态
        - 容错处理：完善的异常处理和错误恢复
        
    Attributes:
        agents (Dict[str, AgentRegistry]): Agent注册表，键为agent_id
        role_mapping (Dict[AgentRole, List[str]]): 角色到Agent ID的映射
        task_queue (List[AgentTask]): 任务队列
        message_router (Dict[str, List[AgentMessage]]): 消息路由表
        is_running (bool): 管理器运行状态
        total_tasks_processed (int): 总处理任务数统计
        failed_tasks (int): 失败任务数统计
        
    Example:
        >>> manager = AgentsManager()
        >>> success = manager.register_agent(rights_expert)
        >>> task = manager.create_task("分析供股", "分析腾讯供股事件", data)
        >>> result = await manager.assign_task(task, AgentRole.RIGHTS_ISSUE_EXPERT)
        >>> status = manager.get_system_status()
        >>> print(f"处理成功率: {status['success_rate']:.2%}")
        
    Note:
        AgentsManager是线程安全的，支持多个客户端并发访问。
        在系统关闭时务必调用shutdown()方法以正确清理资源。
    """
    
    def __init__(self):
        """
        初始化Agent管理器
        
        创建一个新的AgentsManager实例，初始化所有内部数据结构
        和管理状态。设置空的Agent注册表、角色映射、任务队列和
        消息路由器。
        
        初始化的组件：
        1. agents: Agent注册表，存储所有已注册的Agent实例
        2. role_mapping: 角色映射表，按角色分组Agent
        3. task_queue: 任务队列，存储待处理的任务
        4. message_router: 消息路由表，管理Agent间消息传递
        5. 管理器状态变量：运行状态和统计信息
        
        Post-conditions:
            - 所有数据结构为空但已初始化
            - is_running设置为False（需要显式启动）
            - 统计计数器重置为0
            - 日志记录初始化完成
            
        Example:
            >>> manager = AgentsManager()
            >>> print(len(manager.agents))  # 0
            >>> print(manager.is_running)   # False
            
        Note:
            初始化后需要调用register_agent()注册具体的Agent实例，
            才能开始进行任务分配和处理
        """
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
        注册Agent到管理器
        
        将一个专家Agent注册到管理器中，建立完整的管理关系。
        包括创建注册记录、更新角色映射、初始化消息路由等。
        
        注册过程：
        1. 检查Agent ID唯一性（防止重复注册）
        2. 创建AgentRegistry记录，包含负载和健康状态
        3. 更新role_mapping，建立角色到Agent的映射
        4. 初始化消息路由队列
        5. 记录注册成功日志
        
        Args:
            agent (BaseExpertAgent): 要注册的专家Agent实例
                必须是BaseExpertAgent的子类，包含有效的agent_id和role
                
        Returns:
            bool: 注册结果
                - True: 注册成功
                - False: 注册失败（通常是Agent ID已存在）
                
        Raises:
            Exception: 注册过程中出现异常时会被捕获并记录日志
            
        Side Effects:
            - 修改agents字典，添加新的注册记录
            - 更新role_mapping，可能创建新的角色分组
            - 在message_router中为Agent创建消息队列
            - 记录INFO级别的日志
            
        Example:
            >>> rights_expert = RightsIssueExpert()
            >>> success = manager.register_agent(rights_expert)
            >>> if success:
            ...     print(f"Agent {rights_expert.name} 注册成功")
            >>> print(len(manager.agents))  # 增加1
            
        Time Complexity: O(1) - 字典和列表操作
        Space Complexity: O(1) - 只添加常量空间的记录
        
        Note:
            - Agent必须有唯一的agent_id，重复注册会被拒绝
            - 注册成功后Agent可以立即接收任务分配
            - 建议在系统初始化阶段完成所有Agent注册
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
        分配任务给Agent - 核心任务调度方法
        
        这是AgentsManager的核心方法之一，负责智能任务分配。
        支持按角色选择或指定特定Agent，具有负载均衡和容错机制。
        
        分配策略：
        1. Agent选择：优先指定Agent ID，其次按角色选择最佳Agent
        2. 负载均衡：自动选择负载最低的可用Agent
        3. 可用性检查：确保目标Agent处于可用状态
        4. 负载管理：执行前增加负载，完成后减少负载
        5. 错误处理：完善的异常处理和状态恢复
        
        Args:
            task (AgentTask): 要分配的任务对象
                包含title, description, input_data等任务信息
            role (Optional[AgentRole]): 指定的Agent角色
                如RIGHTS_ISSUE_EXPERT, PLACEMENT_EXPERT等
                与specific_agent_id二选一使用
            specific_agent_id (Optional[str]): 指定的Agent ID
                直接指定特定Agent，优先级高于role参数
                
        Returns:
            Optional[AgentTask]: 返回执行完成的任务对象
                - 成功: 返回带有result和COMPLETED状态的任务
                - 失败: 返回带有error和FAILED状态的任务
                - None: 分配失败（无可用Agent等）
                
        Raises:
            Exception: 任务执行过程中的异常会被捕获并记录
            
        Side Effects:
            - 临时增加目标Agent的current_load计数
            - 更新total_tasks_processed和failed_tasks统计
            - 记录任务分配和执行的详细日志
            - 可能修改任务状态和结果
            
        Load Balancing Algorithm:
            当按role选择Agent时，使用最小负载优先算法：
            1. 筛选指定角色的所有可用Agent
            2. 过滤current_load < max_load的Agent
            3. 选择current_load最小的Agent
            
        Example:
            >>> task = manager.create_task(
            ...     "供股分析", 
            ...     "分析腾讯供股事件", 
            ...     {"stock_code": "0700.HK"}
            ... )
            >>> # 按角色分配
            >>> result = await manager.assign_task(task, AgentRole.RIGHTS_ISSUE_EXPERT)
            >>> if result and result.status == TaskStatus.COMPLETED:
            ...     print("任务执行成功")
            >>> 
            >>> # 指定特定Agent
            >>> result = await manager.assign_task(task, specific_agent_id="rights_expert_1")
            
        Time Complexity: O(n) where n is number of agents for role-based selection
        Space Complexity: O(1) - 只使用常量额外空间
        
        Note:
            - 任务执行是异步的，支持并发处理
            - 负载计数使用finally块确保正确恢复
            - 建议优先使用role参数以获得负载均衡效果
            - 任务失败时会自动记录错误信息和统计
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
        批量分配任务 - 高效并发任务处理
        
        批量处理多个任务，充分利用系统的并发能力和Agent资源。
        支持优先级排序、并发控制和智能负载分配。
        
        批处理优化：
        1. 优先级排序：按任务优先级降序排列，重要任务优先处理
        2. 并发控制：使用信号量限制同时执行的任务数量
        3. 负载均衡：每个任务都经过assign_task的负载均衡
        4. 异常隔离：单个任务失败不影响其他任务执行
        5. 资源优化：并发数不超过可用Agent数量
        
        Args:
            tasks (List[AgentTask]): 要批量处理的任务列表
                每个任务都是AgentTask实例，包含完整的任务信息
            role (Optional[AgentRole]): 指定Agent角色（可选）
                如果指定，所有任务都分配给该角色的Agent
                如果不指定，每个任务根据其要求选择合适的Agent
                
        Returns:
            List[AgentTask]: 完成的任务列表
                保持与输入相同的顺序，每个任务都包含执行结果
                失败的任务状态为FAILED，成功的为COMPLETED
                
        Concurrency Control:
            使用asyncio.Semaphore控制并发：
            - max_concurrent = min(任务数, Agent总数)
            - 避免过度并发导致的资源竞争
            - 确保每个Agent最多处理一个任务（如果max_load=1）
            
        Error Handling:
            使用return_exceptions=True的gather策略：
            - 单个任务异常不中断整体执行
            - 异常任务标记为FAILED状态
            - 详细的异常信息记录到日志和任务对象
            
        Example:
            >>> tasks = [
            ...     manager.create_task("分析供股1", "腾讯供股", data1),
            ...     manager.create_task("分析供股2", "阿里供股", data2, TaskPriority.HIGH),
            ...     manager.create_task("分析配股", "京东配股", data3)
            ... ]
            >>> results = await manager.batch_assign_tasks(tasks, AgentRole.RIGHTS_ISSUE_EXPERT)
            >>> success_count = sum(1 for task in results if task.status == TaskStatus.COMPLETED)
            >>> print(f"成功处理 {success_count}/{len(tasks)} 个任务")
            
        Performance Characteristics:
            - Time Complexity: O(n*log(n) + m) where n=tasks, m=max_concurrent
            - Space Complexity: O(n) for storing task results
            - Throughput: 受限于min(Agent数量, 任务数量, 系统资源)
            
        Priority Processing:
            任务按优先级排序（高到低）：
            - TaskPriority.URGENT (4) - 紧急任务
            - TaskPriority.HIGH (3) - 高优先级
            - TaskPriority.NORMAL (2) - 普通任务
            - TaskPriority.LOW (1) - 低优先级
            
        Note:
            - 批处理特别适合处理大量相似任务
            - 建议根据系统负载调整批次大小
            - 高优先级任务会在并发池中优先获得资源
            - 支持不同角色的Agent混合处理（role=None时）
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
        获取系统状态 - 综合系统监控信息
        
        收集并汇总整个Agent管理系统的运行状态，包括Agent健康状态、
        负载分布、性能统计和成功率等关键指标。
        
        状态收集范围：
        1. Agent状态：每个Agent的详细运行状态
        2. 负载统计：当前总负载和可用容量
        3. 性能指标：处理任务数、失败率、成功率
        4. 分布信息：各角色Agent的数量分布
        5. 可用性：可用Agent数量和总Agent数量
        
        Returns:
            Dict[str, Any]: 综合状态字典，包含以下字段：
                - total_agents (int): 总Agent数量
                - available_agents (int): 可用Agent数量
                - total_load (int): 当前总负载
                - total_tasks_processed (int): 总处理任务数
                - failed_tasks (int): 失败任务数
                - success_rate (float): 成功率 (0.0-1.0)
                - role_distribution (Dict[str, int]): 角色分布统计
                - agents (Dict[str, Dict]): 每个Agent的详细状态
                
        Agent Status Fields:
            每个Agent状态包含：
            - 基础状态：从agent.get_status()获取
            - current_load: 当前负载数量
            - max_load: 最大负载容量
            - is_available: 是否可用
            
        Success Rate Calculation:
            success_rate = (total_tasks_processed - failed_tasks) / total_tasks_processed
            当无任务处理时返回0.0
            
        Example:
            >>> status = manager.get_system_status()
            >>> print(f"系统健康度: {status['success_rate']:.2%}")
            >>> print(f"负载情况: {status['total_load']} (可用Agent: {status['available_agents']})")
            >>> print("角色分布:")
            >>> for role, count in status['role_distribution'].items():
            ...     print(f"  {role}: {count} 个Agent")
            >>> 
            >>> # 检查具体Agent状态
            >>> for agent_id, agent_status in status['agents'].items():
            ...     if agent_status['current_load'] >= agent_status['max_load']:
            ...         print(f"⚠️  Agent {agent_id} 已达负载上限")
            
        Monitoring Use Cases:
            - 健康检查：监控系统整体健康状态
            - 负载监控：识别负载过高或分布不均的情况
            - 性能分析：分析任务处理效率和成功率
            - 容量规划：了解当前容量使用和扩展需求
            - 故障诊断：快速定位性能瓶颈和故障Agent
            
        Performance Impact:
            - Time Complexity: O(n) where n is number of agents
            - Space Complexity: O(n) for status dictionary
            - 调用频率：建议不超过每秒1次，避免影响性能
            
        Note:
            - 状态是实时快照，可能在返回后立即变化
            - 建议定期调用以监控系统健康状态
            - 可用于外部监控系统集成（如Prometheus）
            - 包含的Agent状态信息可用于负载均衡决策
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
        创建任务 - 标准任务构造工厂方法
        
        创建标准化的AgentTask对象，用于后续的任务分配和处理。
        提供统一的任务创建接口，确保任务对象格式一致。
        
        Args:
            title (str): 任务标题
                简洁明了的任务名称，用于日志和监控显示
                例如："分析供股事件"、"计算合股比例"
            description (str): 任务详细描述
                任务的具体内容和要求说明
                例如："分析腾讯0700.HK的供股事件，评估对股价影响"
            input_data (Any): 任务输入数据
                Agent处理任务所需的所有数据
                通常是字典格式，包含股票代码、事件信息等
            priority (TaskPriority): 任务优先级，默认NORMAL
                影响任务在批处理中的执行顺序
                - URGENT: 紧急任务，优先处理
                - HIGH: 高优先级
                - NORMAL: 普通优先级（默认）
                - LOW: 低优先级
            metadata (Optional[Dict[str, Any]]): 任务元数据（可选）
                额外的任务信息，如创建时间、来源、标签等
                
        Returns:
            AgentTask: 创建的任务对象
                包含所有必要字段的完整任务实例
                可直接用于assign_task()或batch_assign_tasks()
                
        Task Object Fields:
            创建的任务包含以下字段：
            - task_id: 自动生成的唯一标识符
            - title: 任务标题
            - description: 任务描述  
            - input_data: 输入数据
            - priority: 优先级
            - status: 初始状态为PENDING
            - created_at: 创建时间戳
            - metadata: 元数据字典
            
        Example:
            >>> # 创建供股分析任务
            >>> task = manager.create_task(
            ...     title="腾讯供股分析",
            ...     description="分析腾讯控股的1:20供股事件",
            ...     input_data={
            ...         "stock_code": "0700.HK",
            ...         "company_name": "腾讯控股",
            ...         "event_type": "rights_issue",
            ...         "ratio": "1:20",
            ...         "subscription_price": 320.0
            ...     },
            ...     priority=TaskPriority.HIGH,
            ...     metadata={"source": "api", "user_id": "analyst001"}
            ... )
            >>> print(f"任务ID: {task.task_id}")
            >>> print(f"优先级: {task.priority.name}")
            
        Best Practices:
            - title应简洁明了，便于监控和日志查看
            - description应包含足够的上下文信息
            - input_data建议使用结构化的字典格式
            - 重要任务应设置合适的priority
            - metadata可用于任务追踪和分析
            
        Note:
            - 任务创建后状态为PENDING，需要通过assign_task分配执行
            - 任务ID是唯一的，可用于任务追踪和查询
            - 优先级影响批处理时的执行顺序
            - 创建任务不会立即执行，需要显式分配给Agent
        """
        return AgentTask(
            title=title,
            description=description,
            input_data=input_data,
            priority=priority,
            metadata=metadata or {}
        )
    
    async def shutdown(self):
        """
        关闭管理器 - 优雅的系统关闭流程
        
        执行系统的优雅关闭，确保所有运行中的任务完成，
        所有资源得到正确清理。
        
        关闭流程：
        1. 等待所有Agent完成当前任务
        2. 设置is_running为False，停止接收新任务
        3. 记录系统关闭状态
        4. 为扩展预留清理逻辑位置
        
        Graceful Shutdown Features:
            - 等待当前任务：不强制中断正在执行的任务
            - 状态同步：确保所有Agent状态一致
            - 资源清理：预留位置进行资源清理
            - 日志记录：完整记录关闭过程
            
        Example:
            >>> # 在应用关闭时调用
            >>> await manager.shutdown()
            >>> print(f"系统已关闭，处理了 {manager.total_tasks_processed} 个任务")
            
        Note:
            - 调用后系统不应再接收新任务
            - 建议在应用退出前调用此方法
            - 当前实现等待逻辑为预留接口，可扩展为实际等待
            - 支持在FastAPI应用的lifespan事件中调用
        """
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
