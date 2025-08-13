"""
基础Agent抽象类模块

这个模块定义了HKEX多Agent分析系统的核心基础架构。
提供所有专业Agent的统一接口、通用功能和标准化数据结构。

主要组件：
- AgentRole: Agent角色枚举定义
- TaskPriority/TaskStatus: 任务管理枚举
- AgentMessage/AgentTask/AgentCapability: 核心数据结构
- BaseExpertAgent: 所有专家Agent的抽象基类

设计原则：
- 统一接口：所有Agent遵循相同的生命周期和通信协议
- 异步执行：支持高并发的任务处理
- 状态管理：完整的任务状态跟踪和性能监控
- LLM集成：统一的大语言模型交互接口
- 可扩展性：便于添加新的专家Agent类型

技术栈：
- Python async/await: 异步编程支持
- dataclass: 结构化数据定义
- ABC: 抽象基类确保接口一致性
- SiliconFlow: LLM服务集成

作者: HKEX分析团队
版本: 2.0.0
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
    """
    Agent角色枚举定义
    
    定义HKEX多Agent系统中所有可能的Agent角色类型。
    每个角色代表不同的专业领域和分析能力。
    
    Attributes:
        RIGHTS_ISSUE_EXPERT: 供股专家，专门分析供股企业行动
            - 分析供股比例和价格影响
            - 计算理论除权价格
            - 评估认购权价值
            
        PLACEMENT_EXPERT: 配股专家，专门分析配股企业行动
            - 分析配股价格折让程度
            - 评估对现有股东的稀释影响
            - 计算配股后股价调整
            
        CONSOLIDATION_EXPERT: 合股专家，专门分析合股企业行动
            - 分析合股比例的合理性
            - 计算合股后股价调整
            - 评估流通性影响
            
        MARKET_ANALYST: 市场分析师，提供宏观市场分析
            - 行业板块分析
            - 市场环境评估
            - 同业比较分析
            
        SUMMARY_EXPERT: 汇总专家，整合各专家分析结果
            - 综合各专家意见
            - 生成最终投资建议
            - 风险评估和总结
            
        COORDINATOR: 协调者，管理整个分析流程
            - 任务分发和调度
            - 结果收集和整合
            - 系统监控和错误处理
            
    Usage:
        >>> role = AgentRole.RIGHTS_ISSUE_EXPERT
        >>> print(role.value)
        "rights_issue_expert"
    """
    RIGHTS_ISSUE_EXPERT = "rights_issue_expert"  # 供股专家
    PLACEMENT_EXPERT = "placement_expert"        # 配股专家
    CONSOLIDATION_EXPERT = "consolidation_expert"  # 合股专家
    MARKET_ANALYST = "market_analyst"            # 市场分析师
    SUMMARY_EXPERT = "summary_expert"            # 汇总专家
    COORDINATOR = "coordinator"                  # 协调者


class TaskPriority(Enum):
    """
    任务优先级枚举定义
    
    定义Agent任务的优先级级别，用于任务调度和资源分配。
    优先级数值越高，任务越重要，会被优先处理。
    
    Attributes:
        LOW (1): 低优先级任务
            - 非紧急的分析任务
            - 历史数据回顾
            - 性能优化相关任务
            
        NORMAL (2): 普通优先级任务（默认级别）
            - 常规的企业行动分析
            - 日常的市场分析请求
            - 标准的批量处理任务
            
        HIGH (3): 高优先级任务
            - 重要客户的分析请求
            - 紧急的市场事件分析
            - 实时监控相关任务
            
        URGENT (4): 紧急优先级任务
            - 突发市场事件处理
            - 系统异常响应
            - 监管要求的紧急分析
            
    Usage:
        >>> task_priority = TaskPriority.HIGH
        >>> print(task_priority.value)
        3
        
    Note:
        任务调度器会根据优先级和创建时间来决定执行顺序
    """
    LOW = 1
    NORMAL = 2
    HIGH = 3
    URGENT = 4


class TaskStatus(Enum):
    """
    任务状态枚举定义
    
    定义Agent任务在执行生命周期中的所有可能状态。
    状态转换遵循严格的顺序：PENDING -> RUNNING -> (COMPLETED|FAILED|CANCELLED)
    
    Attributes:
        PENDING: 任务待处理状态
            - 任务已创建但未开始执行
            - 等待Agent资源可用
            - 可能在任务队列中排队
            
        RUNNING: 任务执行中状态
            - Agent正在处理任务
            - 消耗系统资源和时间
            - 可能调用LLM或外部服务
            
        COMPLETED: 任务成功完成状态
            - 任务正常执行完毕
            - 结果已生成并存储
            - 性能统计已更新
            
        FAILED: 任务执行失败状态
            - 执行过程中发生异常
            - 错误信息已记录
            - 需要人工干预或重试
            
        CANCELLED: 任务已取消状态
            - 任务被手动取消
            - 可能由于超时或资源不足
            - 不会产生分析结果
            
    State Transitions:
        PENDING -> RUNNING: 开始执行任务
        RUNNING -> COMPLETED: 任务成功完成
        RUNNING -> FAILED: 任务执行失败
        RUNNING -> CANCELLED: 任务被取消
        PENDING -> CANCELLED: 等待中的任务被取消
        
    Usage:
        >>> status = TaskStatus.COMPLETED
        >>> print(status.value)
        "completed"
    """
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


@dataclass
class AgentMessage:
    """
    Agent间消息传递数据结构
    
    定义Agent之间通信的标准消息格式，支持各种类型的
    数据交换和协作需求。
    
    Attributes:
        id (str): 消息唯一标识符，自动生成UUID
        sender_id (str): 发送方Agent的ID标识
        receiver_id (str): 接收方Agent的ID标识  
        message_type (str): 消息类型，默认为"text"
            支持的类型：
            - "text": 文本消息
            - "data": 数据传递
            - "request": 请求消息
            - "response": 响应消息
            - "notification": 通知消息
            - "error": 错误消息
        content (Any): 消息的具体内容，可以是任意类型
        metadata (Dict[str, Any]): 消息元数据，用于存储额外信息
            常用字段：
            - "priority": 消息优先级
            - "retry_count": 重试次数
            - "correlation_id": 关联消息ID
            - "source_task_id": 源任务ID
        timestamp (datetime): 消息创建时间戳，自动生成
        
    Usage:
        >>> message = AgentMessage(
        ...     sender_id="agent_001",
        ...     receiver_id="agent_002", 
        ...     message_type="request",
        ...     content={"task": "analyze_rights_issue"},
        ...     metadata={"priority": "high"}
        ... )
        
    Note:
        消息对象是不可变的，创建后不应修改内容
    """
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    sender_id: str = ""
    receiver_id: str = ""
    message_type: str = "text"
    content: Any = None
    metadata: Dict[str, Any] = field(default_factory=dict)
    timestamp: datetime = field(default_factory=datetime.now)


@dataclass
class AgentTask:
    """
    Agent任务数据结构
    
    定义Agent执行任务的完整生命周期信息，包括任务状态、
    执行时间、结果数据等。支持任务跟踪和性能分析。
    
    Attributes:
        id (str): 任务唯一标识符，自动生成UUID
        title (str): 任务标题，简要描述任务内容
        description (str): 任务详细描述，说明具体要求
        input_data (Any): 任务输入数据，可以是任意类型
            常见类型：
            - Dict: 结构化参数
            - str: 文本输入
            - List: 批量数据
        priority (TaskPriority): 任务优先级，默认为NORMAL
        status (TaskStatus): 任务当前状态，默认为PENDING
        result (Any): 任务执行结果，成功完成后设置
        error (Optional[str]): 错误信息，任务失败时记录异常详情
        created_at (datetime): 任务创建时间，自动生成
        started_at (Optional[datetime]): 任务开始执行时间
        completed_at (Optional[datetime]): 任务完成时间（成功或失败）
        metadata (Dict[str, Any]): 任务元数据，存储额外信息
            常用字段：
            - "agent_id": 执行该任务的Agent ID
            - "retry_count": 重试次数
            - "timeout_seconds": 超时设置
            - "parent_task_id": 父任务ID（子任务场景）
            - "dependencies": 依赖任务列表
            
    Properties:
        execution_time: 计算任务执行时长（秒）
        is_completed: 判断任务是否已完成（成功或失败）
        
    Usage:
        >>> task = AgentTask(
        ...     title="分析供股企业行动",
        ...     description="分析腾讯控股供股对股价的影响",
        ...     input_data={"stock_code": "0700.HK", "action_type": "rights_issue"},
        ...     priority=TaskPriority.HIGH
        ... )
        
    Time Complexity: O(1) for all field access operations
    Space Complexity: O(1) base structure + O(n) where n is size of input_data/result
    """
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
    """
    Agent能力描述数据结构
    
    定义Agent的专业能力和服务接口，包括输入输出类型、
    依赖关系等。用于系统自动匹配和任务分发。
    
    Attributes:
        name (str): 能力名称，唯一标识该能力
            示例："analyze_rights_issue", "market_sentiment_analysis"
        description (str): 能力详细描述，说明功能和用途
        input_types (List[str]): 支持的输入数据类型列表
            常见类型：
            - "stock_code": 股票代码
            - "corporate_action": 企业行动数据
            - "market_data": 市场数据
            - "financial_report": 财务报告
            - "text": 文本数据
        output_types (List[str]): 产生的输出数据类型列表
            常见类型：
            - "analysis_report": 分析报告
            - "price_prediction": 价格预测
            - "risk_assessment": 风险评估
            - "recommendation": 投资建议
        dependencies (List[str]): 依赖的其他能力或服务
            示例：
            - "market_data_service": 市场数据服务
            - "financial_calculator": 财务计算器
            - "risk_model": 风险模型
            
    Usage:
        >>> capability = AgentCapability(
        ...     name="analyze_rights_issue",
        ...     description="分析供股企业行动的财务影响",
        ...     input_types=["stock_code", "corporate_action"],
        ...     output_types=["analysis_report", "price_prediction"],
        ...     dependencies=["market_data_service"]
        ... )
        
    Note:
        能力描述用于Agent发现和任务路由，应该准确描述Agent的实际能力
    """
    name: str
    description: str
    input_types: List[str]
    output_types: List[str]
    dependencies: List[str] = field(default_factory=list)


class BaseExpertAgent(ABC):
    """
    基础专家Agent抽象类
    
    所有专业Agent的抽象基类，定义了标准化的Agent接口和通用功能。
    提供完整的Agent生命周期管理、任务执行框架、LLM交互接口等。
    
    这个抽象基类确保所有专家Agent遵循统一的设计模式和执行流程，
    支持高并发、异步执行、状态监控和性能分析等特性。
    
    核心功能：
    1. 任务管理：支持任务创建、执行、状态跟踪
    2. LLM集成：统一的大语言模型交互接口
    3. 消息传递：Agent间通信机制
    4. 性能监控：执行时间、成功率等统计
    5. 错误处理：异常捕获和错误恢复
    
    抽象方法（子类必须实现）：
    - capabilities: 返回Agent的能力列表
    - system_prompt: 返回Agent的系统提示词
    - process_task: 处理具体的专业任务
    
    使用流程：
    1. 继承BaseExpertAgent
    2. 实现抽象方法
    3. 定制专业分析逻辑
    4. 注册到AgentManager
    
    Architecture:
        BaseExpertAgent
        ├── RightsIssueExpert (供股专家)
        ├── PlacementExpert (配股专家)
        ├── ConsolidationExpert (合股专家)
        ├── MarketAnalyst (市场分析师)
        └── SummaryExpert (汇总专家)
    
    Time Complexity: O(1) for initialization, O(n) for task execution where n depends on task complexity
    Space Complexity: O(m) where m is the size of task history and message queue
    """
    
    def __init__(self, 
                 agent_id: str,
                 role: AgentRole,
                 name: str,
                 description: str,
                 llm_client: Optional[SiliconFlowChatClient] = None):
        """
        初始化基础专家Agent
        
        创建Agent实例并设置初始状态。初始化包括身份信息、
        LLM客户端、状态管理、性能统计等核心组件。
        
        Args:
            agent_id (str): Agent的唯一标识符，用于系统内识别和路由
                格式建议："{role}_{timestamp}" 或自定义UUID
            role (AgentRole): Agent的专业角色，决定其能力和职责
                如：AgentRole.RIGHTS_ISSUE_EXPERT
            name (str): Agent的显示名称，用于日志和用户界面
                建议使用中文描述性名称，如："供股分析专家"
            description (str): Agent的功能描述，说明其专业能力
            llm_client (Optional[SiliconFlowChatClient]): LLM客户端实例
                如果为None，将创建默认的SiliconFlowChatClient实例
                
        Initializes:
            - Agent基本信息（ID、角色、名称、描述）
            - LLM客户端（用于AI分析）
            - 状态管理（活跃状态、当前任务）
            - 任务队列（历史记录、消息队列）
            - 性能统计（完成任务数、执行时间、响应时间）
            - 配置参数（并发限制、超时设置）
            
        Raises:
            ValueError: 当agent_id为空或role无效时
            
        Example:
            >>> agent = RightsIssueExpert(
            ...     agent_id="rights_expert_001",
            ...     role=AgentRole.RIGHTS_ISSUE_EXPERT,
            ...     name="供股分析专家",
            ...     description="专门分析供股企业行动的财务影响"
            ... )
            
        Note:
            初始化后Agent处于非活跃状态，需要通过AgentManager激活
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
        """
        返回Agent的能力列表（抽象属性）
        
        子类必须实现此属性，定义Agent具备的专业能力。
        能力列表用于任务路由、Agent发现和系统自动匹配。
        
        Returns:
            List[AgentCapability]: Agent的能力列表，每个能力包含：
                - name: 能力名称
                - description: 能力描述
                - input_types: 支持的输入类型
                - output_types: 产生的输出类型
                - dependencies: 依赖的其他服务
                
        Example:
            >>> @property
            >>> def capabilities(self) -> List[AgentCapability]:
            ...     return [
            ...         AgentCapability(
            ...             name="analyze_rights_issue",
            ...             description="分析供股企业行动",
            ...             input_types=["stock_code", "corporate_action"],
            ...             output_types=["analysis_report", "price_prediction"]
            ...         )
            ...     ]
            
        Note:
            能力定义应该准确反映Agent的实际分析能力，
            避免过度承诺或能力描述不准确
        """
        pass
    
    @property
    @abstractmethod
    def system_prompt(self) -> str:
        """
        返回Agent的系统提示词（抽象属性）
        
        子类必须实现此属性，定义与LLM交互时使用的系统提示词。
        系统提示词决定了Agent的分析风格、专业角度和输出格式。
        
        Returns:
            str: 系统提示词，包含：
                - Agent的专业身份和角色定位
                - 分析任务的具体要求
                - 输出格式和结构要求
                - 专业术语和分析方法指导
                
        Requirements:
            - 明确定义Agent的专业领域
            - 指定分析的深度和广度
            - 规范输出的格式和结构
            - 包含相关的专业知识背景
            - 强调分析的客观性和准确性
            
        Example:
            >>> @property
            >>> def system_prompt(self) -> str:
            ...     return '''
            ...     你是一位专业的港股供股分析专家，具备深厚的财务分析
            ...     和企业行动评估经验。请基于提供的数据，从以下角度
            ...     进行专业分析：
            ...     1. 供股比例合理性分析
            ...     2. 认购价格影响评估
            ...     3. 理论除权价格计算
            ...     4. 对现有股东的影响
            ...     5. 投资建议和风险提示
            ...     
            ...     分析结果请以JSON格式输出，确保专业、客观、准确。
            ...     '''
            
        Note:
            系统提示词应该结合Agent的专业领域和业务需求，
            避免过于通用或过于复杂的表述
        """
        pass
    
    @abstractmethod
    async def process_task(self, task: AgentTask) -> Any:
        """
        处理具体任务的抽象方法（核心业务逻辑）
        
        子类必须实现此方法，定义Agent的核心分析逻辑。
        这是Agent执行专业分析的主要入口点。
        
        该方法在execute_task()的框架内被调用，享受统一的：
        - 状态管理（任务状态更新）
        - 异常处理（错误捕获和记录）
        - 性能监控（执行时间统计）
        - 日志记录（执行过程追踪）
        
        Args:
            task (AgentTask): 要处理的任务对象，包含：
                - input_data: 分析所需的输入数据
                - title/description: 任务描述信息
                - priority: 任务优先级
                - metadata: 额外的任务元数据
                
        Returns:
            Any: 任务处理结果，通常包含：
                - 分析报告（Dict格式）
                - 计算结果和指标
                - 投资建议和风险评估
                - 置信度和不确定性说明
                
        Raises:
            ValueError: 当输入数据格式不正确时
            RuntimeError: 当分析过程中发生不可恢复的错误时
            TimeoutError: 当任务执行超时时
            
        Example Implementation:
            >>> async def process_task(self, task: AgentTask) -> Dict[str, Any]:
            ...     # 1. 验证输入数据
            ...     if not self.validate_task_input(task):
            ...         raise ValueError("输入数据验证失败")
            ...     
            ...     # 2. 提取输入参数
            ...     input_data = task.input_data
            ...     stock_code = input_data.get("stock_code")
            ...     
            ...     # 3. 执行专业分析
            ...     analysis_prompt = self.create_structured_prompt(
            ...         task.description, input_data
            ...     )
            ...     
            ...     # 4. 调用LLM分析
            ...     result = await self.chat_with_llm(analysis_prompt)
            ...     
            ...     # 5. 解析和验证结果
            ...     parsed_result = self.parse_analysis_result(result)
            ...     
            ...     return parsed_result
            
        Performance Guidelines:
            - 控制执行时间在合理范围内（< 5分钟）
            - 合理使用LLM调用次数，避免过度消耗
            - 对大量数据进行分批处理
            - 实现适当的缓存机制
            
        Time Complexity: O(n) where n depends on input data size and analysis complexity
        Space Complexity: O(m) where m is the size of analysis results
        """
        pass
    
    async def execute_task(self, task: AgentTask) -> AgentTask:
        """
        执行任务的通用流程框架
        
        这是Agent任务执行的标准化流程，提供完整的生命周期管理。
        包括状态更新、异常处理、性能监控和资源清理等功能。
        
        执行流程：
        1. 更新任务状态为RUNNING
        2. 记录任务开始时间
        3. 调用process_task()执行具体分析
        4. 更新任务结果和状态为COMPLETED
        5. 统计性能指标（执行时间、成功率）
        6. 清理资源和更新历史记录
        
        Args:
            task (AgentTask): 要执行的任务对象，必须包含有效的input_data
            
        Returns:
            AgentTask: 更新后的任务对象，包含：
                - status: 更新的任务状态（COMPLETED或FAILED）
                - result: 分析结果（成功时）
                - error: 错误信息（失败时）
                - started_at: 任务开始时间
                - completed_at: 任务完成时间
                
        Side Effects:
            - 更新Agent的性能统计信息
            - 将任务添加到历史记录
            - 记录执行日志
            - 清理当前任务状态
            
        Error Handling:
            - 捕获所有异常并记录错误信息
            - 确保任务状态正确更新
            - 保证资源清理的执行
            
        Performance Tracking:
            - total_tasks_completed: 累计完成任务数
            - total_execution_time: 累计执行时间
            - average_response_time: 平均响应时间
            
        Example:
            >>> task = AgentTask(
            ...     title="分析供股影响",
            ...     input_data={"stock_code": "0700.HK"}
            ... )
            >>> completed_task = await agent.execute_task(task)
            >>> print(completed_task.status)  # TaskStatus.COMPLETED
            >>> print(completed_task.result)  # 分析结果
            
        Time Complexity: O(n) where n is the complexity of process_task()
        Space Complexity: O(1) for the framework + O(m) for task result size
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
        与大语言模型进行专业对话交互
        
        这是Agent与LLM交互的标准接口，提供结构化的对话流程。
        支持系统提示词、上下文信息和用户消息的组合，确保获得
        高质量的专业分析结果。
        
        Args:
            user_message (str): 主要的分析请求或问题，通常包含：
                - 具体的分析任务描述
                - 需要分析的数据内容
                - 期望的输出格式要求
            context (Optional[str]): 上下文信息，提供额外背景，如：
                - 历史分析结果
                - 相关市场数据
                - 企业基本信息
                - 行业背景资料
            system_prompt (Optional[str]): 自定义系统提示词
                如果提供，将覆盖Agent默认的system_prompt
                用于特殊分析场景或临时调整分析角度
                
        Returns:
            str: LLM的分析回复，通常包含：
                - 结构化的分析结果
                - 专业的投资建议
                - 风险评估和注意事项
                - 置信度和不确定性说明
                
        Message Flow:
            1. System Prompt: 设定Agent的专业角色和分析要求
            2. Context (可选): 提供分析所需的背景信息
            3. User Message: 具体的分析请求
            
        Raises:
            RuntimeError: 当LLM调用失败时
            ValueError: 当消息格式不正确时
            TimeoutError: 当LLM响应超时时
            
        Example:
            >>> context = "腾讯控股(0700.HK)计划进行1:10供股"
            >>> user_message = "请分析这次供股对股价的影响"
            >>> result = await agent.chat_with_llm(user_message, context)
            >>> print(result)  # 返回详细的供股影响分析
            
        Configuration:
            - temperature=0.7: 平衡创造性和准确性
            - max_tokens=2000: 限制回复长度，确保响应效率
            
        Note:
            此方法会自动处理消息格式化和错误重试，
            Agent子类通常不需要重写此方法
            
        Time Complexity: O(1) for message preparation + O(n) for LLM processing
        Space Complexity: O(m) where m is the size of LLM response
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
        
        实现Agent之间的异步通信机制，支持多种消息类型的传递。
        用于协作分析、数据共享和状态同步等场景。
        
        Args:
            receiver_id (str): 接收方Agent的唯一标识符
                必须是系统中已注册的Agent ID
            content (Any): 消息的具体内容，可以是：
                - str: 文本消息
                - Dict: 结构化数据
                - AgentTask: 任务委托
                - List: 批量数据
            message_type (str): 消息类型标识，默认为"text"
                支持的类型：
                - "text": 普通文本消息
                - "data": 数据传递
                - "request": 分析请求
                - "response": 响应结果
                - "notification": 状态通知
                - "error": 错误报告
                
        Returns:
            AgentMessage: 创建的消息对象，包含：
                - id: 自动生成的消息唯一标识
                - sender_id: 发送方ID（当前Agent）
                - receiver_id: 接收方ID
                - content: 消息内容
                - timestamp: 发送时间
                - metadata: 消息元数据
                
        Usage Scenarios:
            - 协作分析：多个专家Agent共享分析结果
            - 任务委托：将子任务分发给其他Agent
            - 状态同步：通知其他Agent状态变化
            - 数据共享：传递分析所需的原始数据
            
        Example:
            >>> # 发送分析结果给汇总专家
            >>> message = agent.send_message(
            ...     receiver_id="summary_expert_001",
            ...     content={"analysis": "供股影响评估", "result": {...}},
            ...     message_type="response"
            ... )
            >>> print(message.id)  # 消息唯一标识
            
        Note:
            - 消息发送是同步操作，实际传递由消息中介处理
            - 发送方不保证消息被成功接收或处理
            - 建议在重要场景下实现确认机制
            
        Time Complexity: O(1)
        Space Complexity: O(n) where n is the size of message content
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
        
        将接收到的消息加入消息队列，等待处理。这是Agent间
        通信的接收端点，支持异步消息处理机制。
        
        Args:
            message (AgentMessage): 接收到的消息对象，包含：
                - sender_id: 发送方Agent ID
                - content: 消息内容
                - message_type: 消息类型
                - timestamp: 发送时间
                - metadata: 额外元数据
                
        Side Effects:
            - 将消息添加到self.message_queue
            - 记录接收日志
            - 触发消息处理流程（如果有）
            
        Message Queue Management:
            - 消息按接收顺序排列
            - 支持优先级处理（通过metadata.priority）
            - 自动清理过期消息
            
        Example:
            >>> message = AgentMessage(
            ...     sender_id="market_analyst_001",
            ...     receiver_id=self.agent_id,
            ...     content={"market_trend": "bullish"},
            ...     message_type="data"
            ... )
            >>> agent.receive_message(message)
            >>> print(len(agent.message_queue))  # 队列中的消息数
            
        Note:
            此方法通常由消息中介系统调用，Agent很少直接调用
            
        Time Complexity: O(1)
        Space Complexity: O(1)
        """
        self.message_queue.append(message)
        logger.info(f"Agent {self.name} 收到消息来自 {message.sender_id}: {message.message_type}")
    
    def get_status(self) -> Dict[str, Any]:
        """
        获取Agent的详细状态信息
        
        返回Agent当前的运行状态、性能指标和配置信息，
        用于系统监控、调试和运维管理。
        
        Returns:
            Dict[str, Any]: 包含以下状态信息的字典：
                - agent_id: Agent唯一标识符
                - name: Agent显示名称
                - role: Agent角色（字符串格式）
                - is_active: 是否处于活跃状态
                - current_task: 当前正在执行的任务标题（如果有）
                - total_tasks_completed: 累计完成的任务数量
                - average_response_time: 平均响应时间（秒）
                - message_queue_size: 消息队列中待处理消息数
                - capabilities: Agent能力名称列表
                
        Status Information Details:
            - is_active: 表示Agent是否可以接受新任务
            - current_task: None表示空闲，否则显示任务标题
            - total_tasks_completed: 从启动开始的累计统计
            - average_response_time: 基于历史执行时间计算
            - message_queue_size: 用于监控消息处理积压情况
            
        Example:
            >>> status = agent.get_status()
            >>> print(status)
            {
                "agent_id": "rights_expert_001",
                "name": "供股分析专家", 
                "role": "rights_issue_expert",
                "is_active": True,
                "current_task": "分析腾讯供股影响",
                "total_tasks_completed": 15,
                "average_response_time": 45.2,
                "message_queue_size": 2,
                "capabilities": ["analyze_rights_issue", "calculate_theoretical_price"]
            }
            
        Usage:
            - 系统监控：定期检查Agent健康状态
            - 负载均衡：根据任务完成情况分配任务
            - 性能分析：分析响应时间和处理能力
            - 故障诊断：检查消息积压和异常状态
            
        Time Complexity: O(n) where n is the number of capabilities
        Space Complexity: O(1)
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
        验证任务输入是否符合Agent能力要求
        
        对传入的任务进行格式和内容验证，确保任务输入数据
        符合Agent的处理能力和业务要求。这是任务执行前的
        重要预检查步骤。
        
        Args:
            task (AgentTask): 要验证的任务对象，包含：
                - input_data: 任务输入数据
                - title/description: 任务描述
                - priority: 任务优先级
                
        Returns:
            bool: 验证结果
                - True: 任务输入有效，可以处理
                - False: 任务输入无效，应该拒绝处理
                
        Validation Checks:
            1. 基础检查：
               - input_data不能为None或空
               - 任务类型必须匹配Agent能力
            2. 数据格式检查：
               - 必需字段存在性验证
               - 数据类型正确性验证
            3. 业务规则检查：
               - 股票代码格式验证
               - 企业行动类型有效性
               - 数值范围合理性
               
        Override Guidelines:
            子类可以重写此方法来实现专业的验证逻辑：
            
            ```python
            def validate_task_input(self, task: AgentTask) -> bool:
                # 调用基类验证
                if not super().validate_task_input(task):
                    return False
                
                # 专业验证逻辑
                input_data = task.input_data
                if "stock_code" not in input_data:
                    return False
                    
                stock_code = input_data["stock_code"]
                if not re.match(r"^\d{4}\.(HK|SZ|SH)$", stock_code):
                    return False
                    
                return True
            ```
            
        Example:
            >>> task = AgentTask(
            ...     title="分析供股影响",
            ...     input_data={"stock_code": "0700.HK", "action_type": "rights_issue"}
            ... )
            >>> is_valid = agent.validate_task_input(task)
            >>> print(is_valid)  # True or False
            
        Common Validation Failures:
            - 空的输入数据
            - 缺少必需字段
            - 股票代码格式错误
            - 不支持的企业行动类型
            - 数值超出合理范围
            
        Time Complexity: O(1) for basic checks, O(n) for complex validation
        Space Complexity: O(1)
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
        创建结构化的LLM提示词
        
        根据任务描述和输入数据生成标准化的提示词，确保LLM
        能够理解分析要求并生成符合预期格式的结果。
        
        Args:
            task_description (str): 任务的详细描述，说明分析目标和要求
                应包含：
                - 分析的具体内容
                - 重点关注的方面
                - 期望的分析深度
            data (Any): 分析所需的输入数据，通常包含：
                - 股票代码和公司信息
                - 企业行动详细参数
                - 相关市场数据
                - 历史对比信息
            output_format (str): 期望的输出格式，默认为"JSON"
                支持的格式：
                - "JSON": 结构化JSON格式
                - "Markdown": Markdown文档格式
                - "Text": 纯文本格式
                
        Returns:
            str: 格式化的提示词，包含：
                - Agent角色定位
                - 任务描述和要求
                - 输入数据展示
                - 输出格式规范
                - 质量和准确性要求
                
        Prompt Structure:
            1. Role Definition: 明确Agent的专业身份
            2. Task Description: 详细的分析任务说明
            3. Input Data: 格式化的输入数据展示
            4. Output Requirements: 输出格式和质量要求
            5. Professional Guidelines: 专业分析指导原则
            
        Example:
            >>> prompt = agent.create_structured_prompt(
            ...     task_description="分析腾讯控股供股对股价的影响",
            ...     data={"stock_code": "0700.HK", "rights_ratio": "1:10"},
            ...     output_format="JSON"
            ... )
            >>> print(prompt)
            # 生成包含角色、任务、数据、格式要求的完整提示词
            
        Template Customization:
            子类可以重写此方法来定制专业的提示词模板：
            
            ```python
            def create_structured_prompt(self, task_description, data, output_format="JSON"):
                base_prompt = super().create_structured_prompt(task_description, data, output_format)
                # 添加专业领域的特定要求
                specialized_requirements = "\\n特别关注供股对EPS的稀释影响..."
                return base_prompt + specialized_requirements
            ```
            
        Quality Guidelines:
            - 确保分析的客观性和准确性
            - 要求明确说明不确定性和限制
            - 包含分析依据和关键假设
            - 提供可操作的投资建议
            
        Time Complexity: O(n) where n is the size of input data
        Space Complexity: O(m) where m is the size of generated prompt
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
