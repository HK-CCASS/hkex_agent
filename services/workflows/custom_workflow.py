"""
自定义多Agent工作流引擎
支持完全可配置的Agent调用、自定义提示词和灵活的分析流程
"""

import logging
from typing import Dict, List, Any, Optional, TypedDict, Annotated, Union
from datetime import datetime
import asyncio
import json
from enum import Enum

from langgraph.graph import StateGraph, END, START
from langgraph.graph.message import add_messages
from langchain_core.messages import BaseMessage, HumanMessage, AIMessage, SystemMessage

from services.agents.multi_agent_coordinator import MultiAgentCoordinator
from services.agents.base_agent import AgentRole, AgentTask, TaskPriority

logger = logging.getLogger(__name__)


class AgentType(Enum):
    """Agent类型枚举"""
    RIGHTS_ISSUE = "rights_issue"
    PLACEMENT = "placement"
    CONSOLIDATION = "consolidation"
    MARKET = "market"
    SUMMARY = "summary"


class CustomPromptConfig(TypedDict):
    """自定义提示词配置"""
    system_prompt: Optional[str]
    user_question: Optional[str]
    context_prompt: Optional[str]
    output_format: Optional[str]


class AgentConfig(TypedDict):
    """单个Agent配置"""
    agent_type: AgentType
    enabled: bool
    custom_prompts: CustomPromptConfig
    priority: int
    depends_on: List[AgentType]  # 依赖的其他Agent


class CustomWorkflowConfig(TypedDict):
    """自定义工作流配置"""
    workflow_name: str
    description: str
    agents: List[AgentConfig]
    global_context: Optional[str]
    execution_mode: str  # "sequential" 或 "parallel"
    quality_check_enabled: bool
    max_retries: int
    timeout_seconds: int


class CustomWorkflowState(TypedDict):
    """自定义工作流状态"""
    # 基础信息
    stock_code: str
    company_name: Optional[str]
    action_type: str
    event_date: Optional[str]
    
    # 工作流配置
    workflow_config: CustomWorkflowConfig
    
    # 执行状态
    current_step: str
    completed_steps: List[str]
    error_count: int
    execution_mode: str
    
    # Agent分析结果
    agent_results: Dict[str, Any]
    
    # 中间结果
    preliminary_insights: Optional[Dict[str, Any]]
    risk_analysis: Optional[Dict[str, Any]]
    confidence_scores: Optional[Dict[str, float]]
    
    # 最终结果
    final_recommendation: Optional[Dict[str, Any]]
    workflow_status: str
    
    # 消息历史
    messages: Annotated[List[BaseMessage], add_messages]


class CustomAnalysisWorkflow:
    """自定义多Agent分析工作流引擎"""
    
    def __init__(self, coordinator: MultiAgentCoordinator):
        """
        初始化自定义工作流引擎
        
        Args:
            coordinator: 多Agent协调器
        """
        self.coordinator = coordinator
        self.graph = None
        self.default_configs = self._create_default_configs()
        logger.info("自定义工作流引擎初始化完成")
    
    def _create_default_configs(self) -> Dict[str, CustomWorkflowConfig]:
        """创建默认工作流配置"""
        return {
            "comprehensive": CustomWorkflowConfig(
                workflow_name="comprehensive",
                description="全面四Agent分析工作流",
                agents=[
                    AgentConfig(
                        agent_type=AgentType.RIGHTS_ISSUE,
                        enabled=True,
                        custom_prompts=CustomPromptConfig(
                            system_prompt=None,
                            user_question=None,
                            context_prompt=None,
                            output_format=None
                        ),
                        priority=1,
                        depends_on=[]
                    ),
                    AgentConfig(
                        agent_type=AgentType.PLACEMENT,
                        enabled=True,
                        custom_prompts=CustomPromptConfig(
                            system_prompt=None,
                            user_question=None,
                            context_prompt=None,
                            output_format=None
                        ),
                        priority=1,
                        depends_on=[]
                    ),
                    AgentConfig(
                        agent_type=AgentType.CONSOLIDATION,
                        enabled=True,
                        custom_prompts=CustomPromptConfig(
                            system_prompt=None,
                            user_question=None,
                            context_prompt=None,
                            output_format=None
                        ),
                        priority=1,
                        depends_on=[]
                    ),
                    AgentConfig(
                        agent_type=AgentType.SUMMARY,
                        enabled=True,
                        custom_prompts=CustomPromptConfig(
                            system_prompt=None,
                            user_question=None,
                            context_prompt=None,
                            output_format=None
                        ),
                        priority=2,
                        depends_on=[AgentType.RIGHTS_ISSUE, AgentType.PLACEMENT, AgentType.CONSOLIDATION]
                    )
                ],
                global_context=None,
                execution_mode="parallel",
                quality_check_enabled=True,
                max_retries=2,
                timeout_seconds=300
            ),
            
            "custom_analysis": CustomWorkflowConfig(
                workflow_name="custom_analysis",
                description="自定义分析工作流",
                agents=[],  # 动态配置
                global_context=None,
                execution_mode="sequential",
                quality_check_enabled=True,
                max_retries=3,
                timeout_seconds=600
            )
        }
    
    def _build_workflow(self, config: CustomWorkflowConfig):
        """根据配置构建工作流图"""
        try:
            # 创建状态图
            workflow = StateGraph(CustomWorkflowState)
            
            # 添加基础节点
            workflow.add_node("initialize", self._initialize_workflow)
            workflow.add_node("validate_config", self._validate_config)
            workflow.add_node("execute_agents", self._execute_agents)
            workflow.add_node("quality_check", self._quality_check)
            workflow.add_node("generate_summary", self._generate_summary)
            workflow.add_node("finalize_results", self._finalize_results)
            workflow.add_node("error_handler", self._error_handler)
            
            # 定义基础流程
            workflow.add_edge(START, "initialize")
            workflow.add_edge("initialize", "validate_config")
            workflow.add_edge("validate_config", "execute_agents")
            
            # 条件分支：质量检查
            if config["quality_check_enabled"]:
                workflow.add_edge("execute_agents", "quality_check")
                workflow.add_conditional_edges(
                    "quality_check",
                    self._should_retry_execution,
                    {
                        "retry": "execute_agents",
                        "continue": "generate_summary",
                        "error": "error_handler"
                    }
                )
            else:
                workflow.add_edge("execute_agents", "generate_summary")
            
            workflow.add_edge("generate_summary", "finalize_results")
            workflow.add_edge("finalize_results", END)
            workflow.add_edge("error_handler", END)
            
            # 编译工作流
            self.graph = workflow.compile()
            logger.info(f"自定义工作流图构建完成: {config['workflow_name']}")
            
        except Exception as e:
            logger.error(f"构建自定义工作流失败: {e}")
            raise
    
    async def execute_custom_workflow(self,
                                    stock_code: str,
                                    action_type: str,
                                    workflow_config: Optional[CustomWorkflowConfig] = None,
                                    company_name: Optional[str] = None,
                                    event_date: Optional[str] = None) -> Dict[str, Any]:
        """
        执行自定义工作流
        
        Args:
            stock_code: 股票代码
            action_type: 企业行动类型  
            workflow_config: 自定义工作流配置
            company_name: 公司名称
            event_date: 事件日期
            
        Returns:
            工作流执行结果
        """
        try:
            # 使用默认配置或提供的配置
            if workflow_config is None:
                workflow_config = self.default_configs["comprehensive"]
            
            # 构建工作流
            self._build_workflow(workflow_config)
            
            logger.info(f"开始执行自定义工作流: {workflow_config['workflow_name']} - {action_type} - {stock_code}")
            
            # 初始化状态
            initial_state = CustomWorkflowState(
                stock_code=stock_code,
                company_name=company_name,
                action_type=action_type,
                event_date=event_date,
                workflow_config=workflow_config,
                current_step="start",
                completed_steps=[],
                error_count=0,
                execution_mode=workflow_config["execution_mode"],
                agent_results={},
                preliminary_insights=None,
                risk_analysis=None,
                confidence_scores=None,
                final_recommendation=None,
                workflow_status="running",
                messages=[]  # 清空消息以避免序列化问题
            )
            
            # 执行工作流
            result = await self.graph.ainvoke(initial_state)
            
            logger.info(f"自定义工作流执行完成: {result['workflow_status']}")
            return result
            
        except Exception as e:
            logger.error(f"自定义工作流执行失败: {e}")
            return {
                "workflow_status": "failed",
                "error": str(e),
                "stock_code": stock_code,
                "action_type": action_type,
                "workflow_config": workflow_config.get("workflow_name", "unknown") if workflow_config else "none"
            }
    
    async def _initialize_workflow(self, state: CustomWorkflowState) -> Dict[str, Any]:
        """初始化工作流"""
        try:
            logger.info(f"初始化自定义工作流: {state['workflow_config']['workflow_name']}")
            
            return {
                "current_step": "initialized",
                "completed_steps": state['completed_steps'] + ["initialize"]
            }
            
        except Exception as e:
            logger.error(f"工作流初始化失败: {e}")
            return {
                "error_count": state['error_count'] + 1
            }
    
    async def _validate_config(self, state: CustomWorkflowState) -> Dict[str, Any]:
        """验证工作流配置"""
        try:
            logger.info("验证工作流配置")
            
            config = state['workflow_config']
            
            # 验证Agent配置
            if not config['agents']:
                raise ValueError("至少需要配置一个Agent")
            
            # 验证依赖关系
            for agent_config in config['agents']:
                for dependency in agent_config['depends_on']:
                    if not any(a['agent_type'] == dependency for a in config['agents']):
                        raise ValueError(f"Agent {agent_config['agent_type']} 依赖的 {dependency} 未配置")
            
            return {
                "current_step": "config_validated",
                "completed_steps": state['completed_steps'] + ["validate_config"]
            }
            
        except Exception as e:
            logger.error(f"配置验证失败: {e}")
            return {
                "error_count": state['error_count'] + 1,
                "workflow_status": "failed"
            }
    
    async def _execute_agents(self, state: CustomWorkflowState) -> Dict[str, Any]:
        """执行Agent分析"""
        try:
            logger.info(f"开始执行Agent分析，模式: {state['execution_mode']}")
            
            config = state['workflow_config']
            
            if state['execution_mode'] == "parallel":
                # 并行执行
                results = await self._execute_agents_parallel(state)
            else:
                # 顺序执行
                results = await self._execute_agents_sequential(state)
            
            return {
                "current_step": "agents_executed",
                "completed_steps": state['completed_steps'] + ["execute_agents"],
                "agent_results": results
            }
            
        except Exception as e:
            logger.error(f"Agent执行失败: {e}")
            return {
                "error_count": state['error_count'] + 1
            }
    
    async def _execute_agents_parallel(self, state: CustomWorkflowState) -> Dict[str, Any]:
        """并行执行Agent"""
        config = state['workflow_config']
        results = {}
        
        # 按优先级分组
        priority_groups = {}
        for agent_config in config['agents']:
            if not agent_config['enabled']:
                continue
            priority = agent_config['priority']
            if priority not in priority_groups:
                priority_groups[priority] = []
            priority_groups[priority].append(agent_config)
        
        # 按优先级顺序执行
        for priority in sorted(priority_groups.keys()):
            agent_configs = priority_groups[priority]
            
            # 并行执行同优先级的Agent
            tasks = []
            for agent_config in agent_configs:
                task = self._execute_single_agent(state, agent_config, results)
                tasks.append(task)
            
            # 等待所有同优先级Agent完成
            group_results = await asyncio.gather(*tasks, return_exceptions=True)
            
            # 处理结果
            for i, result in enumerate(group_results):
                if isinstance(result, Exception):
                    logger.error(f"Agent执行失败: {result}")
                    agent_type = agent_configs[i]['agent_type'].value
                    results[agent_type] = {"error": str(result)}
                elif isinstance(result, dict):
                    results.update(result)
        
        return results
    
    async def _execute_agents_sequential(self, state: CustomWorkflowState) -> Dict[str, Any]:
        """顺序执行Agent"""
        config = state['workflow_config']
        results = {}
        
        # 根据依赖关系排序
        sorted_agents = self._topological_sort_agents(config['agents'])
        
        for agent_config in sorted_agents:
            if not agent_config['enabled']:
                continue
            
            try:
                result = await self._execute_single_agent(state, agent_config, results)
                results.update(result)
            except Exception as e:
                logger.error(f"Agent {agent_config['agent_type']} 执行失败: {e}")
                results[agent_config['agent_type'].value] = {"error": str(e)}
        
        return results
    
    async def _execute_single_agent(self, state: CustomWorkflowState, agent_config: AgentConfig, existing_results: Dict[str, Any]) -> Dict[str, Any]:
        """执行单个Agent"""
        agent_type = agent_config['agent_type']
        custom_prompts = agent_config['custom_prompts']
        
        try:
            # 获取Agent实例
            expert = None
            if agent_type == AgentType.RIGHTS_ISSUE:
                expert = self.coordinator.experts.get('rights_issue')
            elif agent_type == AgentType.PLACEMENT:
                expert = self.coordinator.experts.get('placement')
            elif agent_type == AgentType.CONSOLIDATION:
                expert = self.coordinator.experts.get('consolidation')
            elif agent_type == AgentType.MARKET:
                expert = self.coordinator.experts.get('market')
            elif agent_type == AgentType.SUMMARY:
                expert = self.coordinator.experts.get('summary')
            
            if not expert:
                raise ValueError(f"Agent {agent_type.value} 不可用")
            
            # 准备分析参数
            analysis_context = self._prepare_analysis_context(state, custom_prompts, existing_results)
            
            # 执行分析
            if agent_type == AgentType.SUMMARY:
                # 汇总Agent需要其他Agent的结果
                result = await expert.comprehensive_analysis(
                    expert_analyses=existing_results,
                    context=analysis_context
                )
            else:
                # 其他Agent执行特定分析
                if custom_prompts['user_question']:
                    # 使用自定义问题
                    result = await expert.chat_with_llm(
                        user_message=custom_prompts['user_question'],
                        context=analysis_context.get('context_text'),
                        system_prompt=custom_prompts['system_prompt']
                    )
                    result = {"custom_analysis": result, "agent_type": agent_type.value}
                else:
                    # 使用默认分析方法
                    if agent_type == AgentType.RIGHTS_ISSUE:
                        result = await expert.analyze_rights_issue_event(
                            stock_code=state['stock_code'],
                            company_name=state['company_name'],
                            announcement_date=state['event_date']
                        )
                    elif agent_type == AgentType.PLACEMENT:
                        result = await expert.analyze_placement_event(
                            stock_code=state['stock_code'],
                            company_name=state['company_name'],
                            completion_date=state['event_date']
                        )
                    elif agent_type == AgentType.CONSOLIDATION:
                        result = await expert.analyze_consolidation_event(
                            stock_code=state['stock_code'],
                            company_name=state['company_name'],
                            effective_date=state['event_date']
                        )
                    elif agent_type == AgentType.MARKET:
                        result = await expert.analyze_market_environment(
                            stock_code=state['stock_code'],
                            company_name=state['company_name']
                        )
            
            return {agent_type.value: result}
            
        except Exception as e:
            logger.error(f"执行Agent {agent_type.value} 失败: {e}")
            return {agent_type.value: {"error": str(e)}}
    
    def _prepare_analysis_context(self, state: CustomWorkflowState, custom_prompts: CustomPromptConfig, existing_results: Dict[str, Any]) -> Dict[str, Any]:
        """准备分析上下文"""
        context = {
            "stock_code": state['stock_code'],
            "company_name": state['company_name'],
            "action_type": state['action_type'],
            "event_date": state['event_date'],
            "global_context": state['workflow_config'].get('global_context'),
            "custom_context": custom_prompts.get('context_prompt'),
            "existing_results": existing_results
        }
        
        # 构建上下文文本
        context_parts = []
        if context['global_context']:
            context_parts.append(f"全局上下文: {context['global_context']}")
        if context['custom_context']:
            context_parts.append(f"自定义上下文: {context['custom_context']}")
        if existing_results:
            context_parts.append(f"现有分析结果: {json.dumps(existing_results, ensure_ascii=False, indent=2)}")
        
        context['context_text'] = "\n\n".join(context_parts)
        
        return context
    
    def _topological_sort_agents(self, agents: List[AgentConfig]) -> List[AgentConfig]:
        """根据依赖关系对Agent进行拓扑排序"""
        sorted_agents = []
        remaining_agents = agents.copy()
        
        while remaining_agents:
            # 找到没有未满足依赖的Agent
            ready_agents = []
            for agent in remaining_agents:
                if all(dep.value in [a['agent_type'].value for a in sorted_agents] 
                      for dep in agent['depends_on']):
                    ready_agents.append(agent)
            
            if not ready_agents:
                # 存在循环依赖，按原顺序处理
                ready_agents = remaining_agents
            
            # 添加就绪的Agent
            for agent in ready_agents:
                sorted_agents.append(agent)
                remaining_agents.remove(agent)
        
        return sorted_agents
    
    async def _quality_check(self, state: CustomWorkflowState) -> Dict[str, Any]:
        """质量检查"""
        try:
            logger.info("执行质量检查")
            
            agent_results = state['agent_results']
            
            # 计算质量分数
            total_agents = len(agent_results)
            successful_agents = len([r for r in agent_results.values() if "error" not in r])
            quality_score = successful_agents / total_agents if total_agents > 0 else 0.0
            
            # 计算信心度
            confidence_scores = {}
            for agent_type, result in agent_results.items():
                if "error" not in result:
                    # 尝试提取信心度
                    conf = self._extract_confidence(result)
                    confidence_scores[agent_type] = conf
            
            return {
                "current_step": "quality_checked",
                "completed_steps": state['completed_steps'] + ["quality_check"],
                "confidence_scores": confidence_scores,
                "preliminary_insights": {
                    "quality_score": quality_score,
                    "total_agents": total_agents,
                    "successful_agents": successful_agents,
                    "failed_agents": total_agents - successful_agents
                },

            }
            
        except Exception as e:
            logger.error(f"质量检查失败: {e}")
            return {
                "error_count": state['error_count'] + 1
            }
    
    def _extract_confidence(self, result: Dict[str, Any]) -> float:
        """从结果中提取信心度"""
        try:
            # 尝试多个可能的信心度字段
            confidence_fields = ['confidence_score', 'confidence', 'certainty']
            
            def search_dict(d, fields):
                if isinstance(d, dict):
                    for field in fields:
                        if field in d:
                            return float(d[field])
                    # 递归搜索嵌套字典
                    for value in d.values():
                        conf = search_dict(value, fields)
                        if conf is not None:
                            return conf
                return None
            
            confidence = search_dict(result, confidence_fields)
            return confidence if confidence is not None else 0.7  # 默认信心度
            
        except:
            return 0.7
    
    def _should_retry_execution(self, state: CustomWorkflowState) -> str:
        """决定是否重试执行"""
        try:
            quality_score = state.get('preliminary_insights', {}).get('quality_score', 0.0)
            error_count = state.get('error_count', 0)
            max_retries = state['workflow_config']['max_retries']
            
            # 如果质量分数过低且未超过重试限制，重试
            if error_count > 0 and error_count <= max_retries and quality_score < 0.5:
                logger.info(f"质量分数过低({quality_score:.2f})，重试执行")
                return "retry"
            
            # 如果错误超过限制，进入错误处理
            if error_count > max_retries:
                logger.error(f"错误次数超过限制({max_retries})，进入错误处理")
                return "error"
            
            # 否则继续
            return "continue"
            
        except Exception as e:
            logger.error(f"重试决策失败: {e}")
            return "error"
    
    async def _generate_summary(self, state: CustomWorkflowState) -> Dict[str, Any]:
        """生成汇总"""
        try:
            logger.info("生成工作流汇总")
            
            agent_results = state['agent_results']
            
            # 检查是否有汇总Agent的结果
            summary_result = agent_results.get('summary')
            
            if not summary_result:
                # 没有汇总Agent结果，生成简单汇总
                summary_result = {
                    "workflow_summary": f"执行了 {len(agent_results)} 个Agent",
                    "execution_mode": state['execution_mode'],
                    "quality_score": state.get('preliminary_insights', {}).get('quality_score', 0.0),
                    "timestamp": datetime.now().isoformat()
                }
            
            return {
                "current_step": "summary_generated",
                "completed_steps": state['completed_steps'] + ["generate_summary"],

            }
            
        except Exception as e:
            logger.error(f"生成汇总失败: {e}")
            return {
                "error_count": state['error_count'] + 1
            }
    
    def _clean_for_serialization(self, obj: Any) -> Any:
        """清理对象以便JSON序列化"""
        if isinstance(obj, dict):
            cleaned = {}
            for key, value in obj.items():
                try:
                    # 跳过不可序列化的键
                    if key in ['messages', 'depends_on']:
                        continue
                    cleaned[key] = self._clean_for_serialization(value)
                except (TypeError, ValueError):
                    # 跳过不可序列化的值
                    continue
            return cleaned
        elif isinstance(obj, list):
            cleaned = []
            for item in obj:
                try:
                    cleaned.append(self._clean_for_serialization(item))
                except (TypeError, ValueError):
                    continue
            return cleaned
        elif hasattr(obj, '__dict__'):
            # 对于有__dict__的对象，提取基本信息
            return {
                'type': obj.__class__.__name__,
                'value': str(obj) if len(str(obj)) < 100 else str(obj)[:100] + "..."
            }
        else:
            # 基本类型直接返回
            return obj

    async def _finalize_results(self, state: CustomWorkflowState) -> Dict[str, Any]:
        """最终化结果"""
        try:
            logger.info("最终化工作流结果")
            
            # 清理工作流配置以避免序列化问题
            workflow_config_clean = self._clean_for_serialization(state['workflow_config'])
            
            # 构建最终结果
            final_recommendation = {
                "workflow_metadata": {
                    "workflow_name": state['workflow_config']['workflow_name'],
                    "execution_mode": state['execution_mode'],
                    "stock_code": state['stock_code'],
                    "company_name": state['company_name'],
                    "action_type": state['action_type'],
                    "event_date": state['event_date'],
                    "completion_time": datetime.now().isoformat(),
                    "completed_steps": state['completed_steps'] + ["finalize_results"]
                },
                "agent_results": state['agent_results'],
                "quality_metrics": {
                    "preliminary_insights": state.get('preliminary_insights'),
                    "confidence_scores": state.get('confidence_scores'),
                    "error_count": state.get('error_count', 0)
                },
                "workflow_config_summary": {
                    "workflow_name": workflow_config_clean.get('workflow_name'),
                    "description": workflow_config_clean.get('description'),
                    "execution_mode": workflow_config_clean.get('execution_mode'),
                    "enabled_agents": [agent.get('agent_type', {}).get('value') if isinstance(agent.get('agent_type'), dict) else str(agent.get('agent_type')) for agent in workflow_config_clean.get('agents', [])],
                    "max_retries": workflow_config_clean.get('max_retries')
                }
            }
            
            return {
                "current_step": "finalized",
                "completed_steps": state['completed_steps'] + ["finalize_results"],
                "final_recommendation": final_recommendation,
                "workflow_status": "completed"
            }
            
        except Exception as e:
            logger.error(f"最终化结果失败: {e}")
            return {
                "workflow_status": "failed",
                "error_count": state['error_count'] + 1
            }
    
    async def _error_handler(self, state: CustomWorkflowState) -> Dict[str, Any]:
        """错误处理"""
        try:
            logger.error(f"自定义工作流进入错误处理，错误次数: {state.get('error_count', 0)}")
            
            error_summary = {
                "workflow_name": state['workflow_config']['workflow_name'],
                "error_count": state.get('error_count', 0),
                "max_retries": state['workflow_config']['max_retries'],
                "completed_steps": state.get('completed_steps', []),
                "current_step": state.get('current_step', 'unknown'),
                "error_time": datetime.now().isoformat()
            }
            
            return {
                "current_step": "error_handled",
                "workflow_status": "failed",
                "final_recommendation": {
                    "error_summary": error_summary,
                    "partial_results": state.get('agent_results', {}),
                    "quality_metrics": {
                        "preliminary_insights": state.get('preliminary_insights'),
                        "confidence_scores": state.get('confidence_scores')
                    }
                },

            }
            
        except Exception as e:
            logger.error(f"错误处理失败: {e}")
            return {
                "workflow_status": "critical_failure"
            }
    
    def create_workflow_config(self,
                             workflow_name: str,
                             description: str,
                             enabled_agents: List[AgentType],
                             custom_prompts: Optional[Dict[AgentType, CustomPromptConfig]] = None,
                             global_context: Optional[str] = None,
                             execution_mode: str = "parallel",
                             max_retries: int = 2) -> CustomWorkflowConfig:
        """
        创建自定义工作流配置
        
        Args:
            workflow_name: 工作流名称
            description: 工作流描述
            enabled_agents: 启用的Agent列表
            custom_prompts: 自定义提示词字典
            global_context: 全局上下文
            execution_mode: 执行模式 ("parallel" 或 "sequential")
            max_retries: 最大重试次数
            
        Returns:
            自定义工作流配置
        """
        if custom_prompts is None:
            custom_prompts = {}
        
        agents = []
        for agent_type in enabled_agents:
            # 设置依赖关系
            depends_on = []
            priority = 1
            if agent_type == AgentType.SUMMARY:
                # 汇总Agent依赖其他所有Agent
                depends_on = [a for a in enabled_agents if a != AgentType.SUMMARY]
                priority = 2
            
            agent_config = AgentConfig(
                agent_type=agent_type,
                enabled=True,
                custom_prompts=custom_prompts.get(agent_type, CustomPromptConfig(
                    system_prompt=None,
                    user_question=None,
                    context_prompt=None,
                    output_format=None
                )),
                priority=priority,
                depends_on=depends_on
            )
            agents.append(agent_config)
        
        return CustomWorkflowConfig(
            workflow_name=workflow_name,
            description=description,
            agents=agents,
            global_context=global_context,
            execution_mode=execution_mode,
            quality_check_enabled=True,
            max_retries=max_retries,
            timeout_seconds=600
        )
