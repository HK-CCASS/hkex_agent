"""
自定义工作流系统 - 核心实现模块

这个模块提供了完全可配置的多Agent工作流系统，支持：
- 灵活的Agent组合和执行顺序
- 自定义提示词和分析问题
- 并行和顺序执行模式
- Agent级别的个性化配置
- 质量控制和错误恢复

主要功能：
- 供股专家Agent工作流
- 总结Agent工作流
- 市场分析Agent工作流
- 配股分析Agent工作流
- 合股分析Agent工作流

作者: HKEX分析团队
版本: 1.0.0
"""

import asyncio
import logging
from datetime import datetime
from enum import Enum
from typing import Dict, List, Any, Optional, Union
from dataclasses import dataclass, field
from pydantic import BaseModel

logger = logging.getLogger(__name__)


class AgentType(Enum):
    """
    Agent类型枚举
    
    定义了工作流系统支持的所有Agent类型，
    每个类型对应一个专门的分析领域。
    """
    RIGHTS_ISSUE = "rights_issue"    # 供股专家Agent
    PLACEMENT = "placement"          # 配股专家Agent
    CONSOLIDATION = "consolidation"  # 合股专家Agent
    MARKET = "market"               # 市场分析Agent
    SUMMARY = "summary"             # 总结Agent


class ExecutionMode(Enum):
    """
    执行模式枚举
    
    定义了工作流的执行策略：
    - PARALLEL: 并行执行，提高效率
    - SEQUENTIAL: 顺序执行，确保依赖关系
    """
    PARALLEL = "parallel"
    SEQUENTIAL = "sequential"


class WorkflowStatus(Enum):
    """
    工作流状态枚举
    
    追踪工作流的执行状态：
    - PENDING: 等待执行
    - RUNNING: 正在执行
    - COMPLETED: 执行完成
    - FAILED: 执行失败
    - PARTIAL: 部分成功
    """
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    PARTIAL = "partial"


@dataclass
class CustomPromptConfig:
    """
    自定义提示词配置
    
    允许用户为每个Agent定制提示词，包括：
    - 系统提示词：定义Agent角色和行为
    - 用户问题：指定具体分析问题
    - 上下文提示：提供额外背景信息
    - 输出格式：指定期望的输出结构
    """
    system_prompt: Optional[str] = None
    user_question: Optional[str] = None
    context_prompt: Optional[str] = None
    output_format: Optional[str] = None


@dataclass
class AgentConfig:
    """
    Agent配置
    
    定义单个Agent在工作流中的行为配置：
    - agent_type: Agent类型
    - enabled: 是否启用
    - custom_prompts: 自定义提示词
    - priority: 执行优先级（数字越小优先级越高）
    - depends_on: 依赖的其他Agent
    - timeout: 执行超时时间
    - retry_count: 重试次数
    """
    agent_type: AgentType
    enabled: bool = True
    custom_prompts: CustomPromptConfig = field(default_factory=CustomPromptConfig)
    priority: int = 1
    depends_on: List[AgentType] = field(default_factory=list)
    timeout: int = 120
    retry_count: int = 2
    
    def __post_init__(self):
        """确保depends_on是列表"""
        if self.depends_on is None:
            self.depends_on = []


@dataclass
class CustomWorkflowConfig:
    """
    自定义工作流配置
    
    定义完整的工作流配置，包括：
    - 工作流元数据（名称、描述）
    - Agent配置列表
    - 全局配置（上下文、执行模式等）
    - 质量控制设置
    """
    workflow_name: str
    description: str = ""
    agents: List[AgentConfig] = field(default_factory=list)
    global_context: Optional[str] = None
    execution_mode: str = ExecutionMode.PARALLEL.value
    quality_check_enabled: bool = True
    max_retries: int = 2
    timeout_seconds: int = 600
    
    def get_enabled_agents(self) -> List[AgentConfig]:
        """获取启用的Agent配置"""
        return [agent for agent in self.agents if agent.enabled]
    
    def get_agent_by_type(self, agent_type: AgentType) -> Optional[AgentConfig]:
        """根据类型获取Agent配置"""
        for agent in self.agents:
            if agent.agent_type == agent_type:
                return agent
        return None


class AgentResult:
    """
    Agent执行结果
    
    封装单个Agent的执行结果，包括：
    - 执行状态和时间信息
    - 分析结果和质量评估
    - 错误信息和重试记录
    """
    
    def __init__(self, agent_type: AgentType):
        self.agent_type = agent_type
        self.status = WorkflowStatus.PENDING
        self.start_time: Optional[datetime] = None
        self.end_time: Optional[datetime] = None
        self.result: Optional[Dict[str, Any]] = None
        self.error: Optional[str] = None
        self.retry_count: int = 0
        self.quality_score: Optional[float] = None
        self.execution_time: Optional[float] = None
        
    def start_execution(self):
        """开始执行"""
        self.status = WorkflowStatus.RUNNING
        self.start_time = datetime.now()
        
    def complete_execution(self, result: Dict[str, Any], quality_score: Optional[float] = None):
        """完成执行"""
        self.status = WorkflowStatus.COMPLETED
        self.end_time = datetime.now()
        self.result = result
        self.quality_score = quality_score
        if self.start_time:
            self.execution_time = (self.end_time - self.start_time).total_seconds()
            
    def fail_execution(self, error: str):
        """执行失败"""
        self.status = WorkflowStatus.FAILED
        self.end_time = datetime.now()
        self.error = error
        if self.start_time:
            self.execution_time = (self.end_time - self.start_time).total_seconds()
            
    def increment_retry(self):
        """增加重试次数"""
        self.retry_count += 1
        
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典格式"""
        return {
            "agent_type": self.agent_type.value,
            "status": self.status.value,
            "start_time": self.start_time.isoformat() if self.start_time else None,
            "end_time": self.end_time.isoformat() if self.end_time else None,
            "execution_time": self.execution_time,
            "result": self.result,
            "error": self.error,
            "retry_count": self.retry_count,
            "quality_score": self.quality_score
        }


class WorkflowResult:
    """
    工作流执行结果
    
    封装整个工作流的执行结果，包括：
    - 工作流级别的状态和时间信息
    - 所有Agent的执行结果
    - 质量评估和性能指标
    - 最终的综合分析结果
    """
    
    def __init__(self, workflow_config: CustomWorkflowConfig):
        self.workflow_config = workflow_config
        self.status = WorkflowStatus.PENDING
        self.start_time: Optional[datetime] = None
        self.end_time: Optional[datetime] = None
        self.agent_results: Dict[AgentType, AgentResult] = {}
        self.final_result: Optional[Dict[str, Any]] = None
        self.error: Optional[str] = None
        self.quality_metrics: Dict[str, Any] = {}
        
    def start_workflow(self):
        """开始工作流"""
        self.status = WorkflowStatus.RUNNING
        self.start_time = datetime.now()
        
    def complete_workflow(self, final_result: Dict[str, Any]):
        """完成工作流"""
        self.status = WorkflowStatus.COMPLETED
        self.end_time = datetime.now()
        self.final_result = final_result
        self._calculate_quality_metrics()
        
    def fail_workflow(self, error: str):
        """工作流失败"""
        self.status = WorkflowStatus.FAILED
        self.end_time = datetime.now()
        self.error = error
        
    def add_agent_result(self, agent_result: AgentResult):
        """添加Agent结果"""
        self.agent_results[agent_result.agent_type] = agent_result
        
    def get_successful_agents(self) -> List[AgentType]:
        """获取成功执行的Agent"""
        return [
            agent_type for agent_type, result in self.agent_results.items()
            if result.status == WorkflowStatus.COMPLETED
        ]
        
    def get_failed_agents(self) -> List[AgentType]:
        """获取失败的Agent"""
        return [
            agent_type for agent_type, result in self.agent_results.items()
            if result.status == WorkflowStatus.FAILED
        ]
        
    def _calculate_quality_metrics(self):
        """计算质量指标"""
        total_agents = len(self.agent_results)
        successful_agents = len(self.get_successful_agents())
        failed_agents = len(self.get_failed_agents())
        
        self.quality_metrics = {
            "total_agents": total_agents,
            "successful_agents": successful_agents,
            "failed_agents": failed_agents,
            "success_rate": successful_agents / total_agents if total_agents > 0 else 0,
            "average_quality_score": self._calculate_average_quality_score(),
            "total_execution_time": (self.end_time - self.start_time).total_seconds() if self.end_time and self.start_time else None
        }
        
    def _calculate_average_quality_score(self) -> Optional[float]:
        """计算平均质量分数"""
        scores = [
            result.quality_score for result in self.agent_results.values()
            if result.quality_score is not None
        ]
        return sum(scores) / len(scores) if scores else None
        
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典格式"""
        return {
            "workflow_name": self.workflow_config.workflow_name,
            "workflow_status": self.status.value,
            "start_time": self.start_time.isoformat() if self.start_time else None,
            "end_time": self.end_time.isoformat() if self.end_time else None,
            "agent_results": {
                agent_type.value: result.to_dict()
                for agent_type, result in self.agent_results.items()
            },
            "final_result": self.final_result,
            "error": self.error,
            "quality_metrics": self.quality_metrics
        }


class CustomWorkflow:
    """
    自定义工作流执行引擎
    
    这是工作流系统的核心执行引擎，负责：
    - 解析和验证工作流配置
    - 管理Agent的执行顺序和依赖关系
    - 处理并行和顺序执行模式
    - 执行质量控制和错误恢复
    - 生成综合分析结果
    
    支持的Agent类型：
    - 供股专家Agent: 专门分析供股事件
    - 总结Agent: 提供综合分析和建议
    - 市场分析Agent: 评估市场影响
    - 配股分析Agent: 分析配股事件
    - 合股分析Agent: 分析合股事件
    """
    
    def __init__(self, agent_manager):
        """
        初始化自定义工作流
        
        Args:
            agent_manager: Agent管理器，提供各种专家Agent的访问
        """
        self.agent_manager = agent_manager
        self.logger = logging.getLogger(__name__)
        
    async def execute_workflow(
        self,
        config: CustomWorkflowConfig,
        action_type: str,
        stock_code: str,
        company_name: Optional[str] = None,
        event_date: Optional[str] = None
    ) -> WorkflowResult:
        """
        执行自定义工作流
        
        这是工作流执行的主入口点，根据配置执行完整的分析流程。
        
        Args:
            config: 工作流配置
            action_type: 企业行动类型（rights_issue, placement, consolidation）
            stock_code: 股票代码
            company_name: 公司名称（可选）
            event_date: 事件日期（可选）
            
        Returns:
            WorkflowResult: 完整的工作流执行结果
        """
        self.logger.info(f"开始执行自定义工作流: {config.workflow_name}")
        
        # 创建工作流结果对象
        workflow_result = WorkflowResult(config)
        workflow_result.start_workflow()
        
        try:
            # 验证配置
            self._validate_config(config)
            
            # 获取启用的Agent
            enabled_agents = config.get_enabled_agents()
            if not enabled_agents:
                raise ValueError("没有启用的Agent")
            
            # 根据执行模式执行工作流
            if config.execution_mode == ExecutionMode.SEQUENTIAL.value:
                await self._execute_sequential(workflow_result, enabled_agents, action_type, stock_code, company_name, event_date)
            else:
                await self._execute_parallel(workflow_result, enabled_agents, action_type, stock_code, company_name, event_date)
            
            # 生成最终结果
            final_result = await self._generate_final_result(workflow_result, config, action_type, stock_code, company_name)
            workflow_result.complete_workflow(final_result)
            
            self.logger.info(f"工作流执行完成: {config.workflow_name}")
            return workflow_result
            
        except Exception as e:
            self.logger.error(f"工作流执行失败: {e}")
            workflow_result.fail_workflow(str(e))
            return workflow_result
    
    def _validate_config(self, config: CustomWorkflowConfig):
        """验证工作流配置"""
        if not config.workflow_name:
            raise ValueError("工作流名称不能为空")
            
        if not config.agents:
            raise ValueError("必须至少配置一个Agent")
            
        # 验证依赖关系
        agent_types = {agent.agent_type for agent in config.agents}
        for agent in config.agents:
            for dep in agent.depends_on:
                if dep not in agent_types:
                    raise ValueError(f"Agent {agent.agent_type.value} 依赖的 {dep.value} 不存在")
    
    async def _execute_sequential(
        self,
        workflow_result: WorkflowResult,
        agents: List[AgentConfig],
        action_type: str,
        stock_code: str,
        company_name: Optional[str],
        event_date: Optional[str]
    ):
        """顺序执行模式"""
        self.logger.info("使用顺序执行模式")
        
        # 根据优先级和依赖关系排序
        sorted_agents = self._sort_agents_by_dependencies(agents)
        
        # 顺序执行每个Agent
        for agent_config in sorted_agents:
            if not agent_config.enabled:
                continue
                
            agent_result = AgentResult(agent_config.agent_type)
            workflow_result.add_agent_result(agent_result)
            
            # 检查依赖是否满足
            if not self._check_dependencies(agent_config, workflow_result):
                agent_result.fail_execution("依赖的Agent执行失败")
                continue
            
            # 执行Agent
            await self._execute_single_agent(agent_result, agent_config, action_type, stock_code, company_name, event_date, workflow_result)
    
    async def _execute_parallel(
        self,
        workflow_result: WorkflowResult,
        agents: List[AgentConfig],
        action_type: str,
        stock_code: str,
        company_name: Optional[str],
        event_date: Optional[str]
    ):
        """并行执行模式"""
        self.logger.info("使用并行执行模式")
        
        # 分离有依赖和无依赖的Agent
        independent_agents = [agent for agent in agents if not agent.depends_on]
        dependent_agents = [agent for agent in agents if agent.depends_on]
        
        # 并行执行无依赖的Agent
        if independent_agents:
            tasks = []
            for agent_config in independent_agents:
                if not agent_config.enabled:
                    continue
                    
                agent_result = AgentResult(agent_config.agent_type)
                workflow_result.add_agent_result(agent_result)
                
                task = self._execute_single_agent(agent_result, agent_config, action_type, stock_code, company_name, event_date, workflow_result)
                tasks.append(task)
            
            if tasks:
                await asyncio.gather(*tasks, return_exceptions=True)
        
        # 顺序执行有依赖的Agent
        if dependent_agents:
            sorted_dependent = self._sort_agents_by_dependencies(dependent_agents)
            for agent_config in sorted_dependent:
                if not agent_config.enabled:
                    continue
                    
                agent_result = AgentResult(agent_config.agent_type)
                workflow_result.add_agent_result(agent_result)
                
                # 检查依赖是否满足
                if not self._check_dependencies(agent_config, workflow_result):
                    agent_result.fail_execution("依赖的Agent执行失败")
                    continue
                
                # 执行Agent
                await self._execute_single_agent(agent_result, agent_config, action_type, stock_code, company_name, event_date, workflow_result)
    
    def _sort_agents_by_dependencies(self, agents: List[AgentConfig]) -> List[AgentConfig]:
        """根据依赖关系和优先级排序Agent"""
        # 简单的拓扑排序
        sorted_agents = []
        remaining_agents = agents.copy()
        
        while remaining_agents:
            # 找到没有未满足依赖的Agent
            ready_agents = []
            for agent in remaining_agents:
                if all(dep in [a.agent_type for a in sorted_agents] for dep in agent.depends_on):
                    ready_agents.append(agent)
            
            if not ready_agents:
                # 如果没有可执行的Agent，可能存在循环依赖
                self.logger.warning("可能存在循环依赖，按优先级执行剩余Agent")
                ready_agents = sorted(remaining_agents, key=lambda x: x.priority)[:1]
            
            # 按优先级排序就绪的Agent
            ready_agents.sort(key=lambda x: x.priority)
            
            # 添加到结果中
            for agent in ready_agents:
                sorted_agents.append(agent)
                remaining_agents.remove(agent)
        
        return sorted_agents
    
    def _check_dependencies(self, agent_config: AgentConfig, workflow_result: WorkflowResult) -> bool:
        """检查Agent依赖是否满足"""
        for dep_type in agent_config.depends_on:
            if dep_type not in workflow_result.agent_results:
                return False
            if workflow_result.agent_results[dep_type].status != WorkflowStatus.COMPLETED:
                return False
        return True
    
    async def _execute_single_agent(
        self,
        agent_result: AgentResult,
        agent_config: AgentConfig,
        action_type: str,
        stock_code: str,
        company_name: Optional[str],
        event_date: Optional[str],
        workflow_result: WorkflowResult
    ):
        """执行单个Agent"""
        agent_result.start_execution()
        
        try:
            # 获取Agent实例
            agent = await self._get_agent_instance(agent_config.agent_type)
            if not agent:
                raise ValueError(f"无法获取Agent实例: {agent_config.agent_type.value}")
            
            # 构建输入数据
            input_data = {
                "stock_code": stock_code,
                "company_name": company_name,
                "event_date": event_date,
                "action_type": action_type
            }
            
            # 添加依赖Agent的结果作为上下文
            if agent_config.depends_on:
                input_data["dependency_results"] = {
                    dep_type.value: workflow_result.agent_results[dep_type].result
                    for dep_type in agent_config.depends_on
                    if dep_type in workflow_result.agent_results and workflow_result.agent_results[dep_type].result
                }
            
            # 应用自定义提示词
            if agent_config.custom_prompts:
                input_data["custom_prompts"] = agent_config.custom_prompts
            
            # 执行Agent分析
            result = await self._execute_agent_with_retry(agent, agent_config, input_data, agent_result)
            
            # 质量评估
            quality_score = await self._evaluate_quality(result, agent_config.agent_type)
            
            agent_result.complete_execution(result, quality_score)
            
        except Exception as e:
            self.logger.error(f"Agent {agent_config.agent_type.value} 执行失败: {e}")
            agent_result.fail_execution(str(e))
    
    async def _get_agent_instance(self, agent_type: AgentType):
        """获取Agent实例"""
        try:
            if agent_type == AgentType.RIGHTS_ISSUE:
                return self.agent_manager.rights_issue_expert
            elif agent_type == AgentType.PLACEMENT:
                return self.agent_manager.placement_expert
            elif agent_type == AgentType.CONSOLIDATION:
                return self.agent_manager.consolidation_expert
            elif agent_type == AgentType.MARKET:
                return self.agent_manager.market_expert
            elif agent_type == AgentType.SUMMARY:
                return self.agent_manager.summary_expert
            else:
                return None
        except AttributeError:
            self.logger.warning(f"Agent {agent_type.value} 不存在，将尝试使用通用方法")
            return None
    
    async def _execute_agent_with_retry(
        self,
        agent,
        agent_config: AgentConfig,
        input_data: Dict[str, Any],
        agent_result: AgentResult
    ) -> Dict[str, Any]:
        """带重试的Agent执行"""
        last_error = None
        
        for attempt in range(agent_config.retry_count + 1):
            try:
                if attempt > 0:
                    agent_result.increment_retry()
                    self.logger.info(f"Agent {agent_config.agent_type.value} 重试第 {attempt} 次")
                
                # 根据Agent类型调用相应方法
                if agent_config.agent_type == AgentType.RIGHTS_ISSUE:
                    result = await agent.analyze_rights_issue(
                        stock_code=input_data["stock_code"],
                        company_name=input_data.get("company_name"),
                        announcement_date=input_data.get("event_date")
                    )
                elif agent_config.agent_type == AgentType.SUMMARY:
                    # 总结Agent需要其他Agent的结果
                    dependency_results = input_data.get("dependency_results", {})
                    result = await self._execute_summary_agent(agent, input_data, dependency_results)
                else:
                    # 其他Agent的通用执行方法
                    result = await self._execute_generic_agent(agent, input_data)
                
                return result
                
            except Exception as e:
                last_error = e
                self.logger.warning(f"Agent {agent_config.agent_type.value} 执行失败 (尝试 {attempt + 1}): {e}")
                
                if attempt < agent_config.retry_count:
                    await asyncio.sleep(2 ** attempt)  # 指数退避
        
        raise last_error
    
    async def _execute_summary_agent(self, agent, input_data: Dict[str, Any], dependency_results: Dict[str, Any]) -> Dict[str, Any]:
        """执行总结Agent"""
        # 构建总结输入
        summary_input = {
            "stock_code": input_data["stock_code"],
            "company_name": input_data.get("company_name"),
            "action_type": input_data["action_type"],
            "analysis_results": dependency_results
        }
        
        # 如果总结Agent有summarize_analysis方法，使用它
        if hasattr(agent, 'summarize_analysis'):
            return await agent.summarize_analysis(**summary_input)
        else:
            # 否则使用通用方法
            return await self._execute_generic_agent(agent, summary_input)
    
    async def _execute_generic_agent(self, agent, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """执行通用Agent"""
        # 尝试使用不同的方法名
        if hasattr(agent, 'analyze'):
            return await agent.analyze(**input_data)
        elif hasattr(agent, 'process'):
            return await agent.process(**input_data)
        elif hasattr(agent, 'execute'):
            return await agent.execute(**input_data)
        else:
            # 如果没有合适的方法，返回基本信息
            return {
                "status": "completed",
                "agent_type": str(type(agent).__name__),
                "input_data": input_data,
                "message": f"Agent执行完成，但没有找到标准的执行方法"
            }
    
    async def _evaluate_quality(self, result: Dict[str, Any], agent_type: AgentType) -> float:
        """评估结果质量"""
        # 简单的质量评估逻辑
        quality_score = 0.5  # 基础分数
        
        if result and isinstance(result, dict):
            # 检查是否有错误
            if "error" not in result:
                quality_score += 0.2
            
            # 检查结果完整性
            if "analysis" in result or "result" in result or "structured_data" in result:
                quality_score += 0.2
            
            # 检查是否有具体分析内容
            if any(key in result for key in ["ai_analysis", "analysis_result", "summary"]):
                quality_score += 0.1
        
        return min(quality_score, 1.0)
    
    async def _generate_final_result(
        self,
        workflow_result: WorkflowResult,
        config: CustomWorkflowConfig,
        action_type: str,
        stock_code: str,
        company_name: Optional[str]
    ) -> Dict[str, Any]:
        """生成最终结果"""
        successful_results = {
            agent_type.value: result.result
            for agent_type, result in workflow_result.agent_results.items()
            if result.status == WorkflowStatus.COMPLETED and result.result
        }
        
        # 构建最终综合结果
        final_result = {
            "workflow_metadata": {
                "workflow_name": config.workflow_name,
                "description": config.description,
                "execution_mode": config.execution_mode,
                "total_agents": len(config.agents),
                "successful_agents": len(workflow_result.get_successful_agents()),
                "failed_agents": len(workflow_result.get_failed_agents())
            },
            "analysis_summary": {
                "action_type": action_type,
                "stock_code": stock_code,
                "company_name": company_name,
                "analysis_timestamp": datetime.now().isoformat(),
                "overall_status": self._determine_overall_status(workflow_result)
            },
            "agent_results": successful_results,
            "quality_assessment": workflow_result.quality_metrics
        }
        
        # 如果有总结Agent的结果，将其作为主要结论
        if AgentType.SUMMARY in workflow_result.agent_results:
            summary_result = workflow_result.agent_results[AgentType.SUMMARY]
            if summary_result.status == WorkflowStatus.COMPLETED and summary_result.result:
                final_result["executive_summary"] = summary_result.result
        
        # 添加全局上下文（如果有）
        if config.global_context:
            final_result["global_context"] = config.global_context
        
        return final_result
    
    def _determine_overall_status(self, workflow_result: WorkflowResult) -> str:
        """确定整体状态"""
        successful = len(workflow_result.get_successful_agents())
        total = len(workflow_result.agent_results)
        
        if successful == total:
            return "完全成功"
        elif successful > 0:
            return "部分成功"
        else:
            return "失败"