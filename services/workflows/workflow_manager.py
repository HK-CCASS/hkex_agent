"""
工作流管理器 - 统一的工作流执行管理

这个模块提供了工作流系统的统一管理接口，负责：
- 工作流配置管理
- 工作流执行协调
- 模板系统集成
- 执行状态监控
- 结果缓存和检索

主要功能：
- 预设工作流模板管理
- 自定义工作流创建和执行
- 工作流结果存储和查询
- 性能监控和优化建议

作者: HKEX分析团队
版本: 1.0.0
"""

import asyncio
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional, Tuple
from pathlib import Path
import json

from .custom_workflow import (
    CustomWorkflow, 
    CustomWorkflowConfig, 
    AgentType, 
    AgentConfig, 
    CustomPromptConfig,
    ExecutionMode,
    WorkflowResult
)

logger = logging.getLogger(__name__)


class WorkflowTemplate:
    """
    工作流模板类
    
    封装预设的工作流配置，提供快速创建常用工作流的能力。
    """
    
    def __init__(self, name: str, description: str, config: CustomWorkflowConfig):
        self.name = name
        self.description = description
        self.config = config
        self.created_at = datetime.now()
        self.usage_count = 0
    
    def create_instance(self, **kwargs) -> CustomWorkflowConfig:
        """
        创建工作流实例
        
        Args:
            **kwargs: 可以覆盖的配置参数
            
        Returns:
            CustomWorkflowConfig: 工作流配置实例
        """
        # 复制基础配置
        instance_config = CustomWorkflowConfig(
            workflow_name=kwargs.get('workflow_name', self.config.workflow_name),
            description=kwargs.get('description', self.config.description),
            agents=self.config.agents.copy(),
            global_context=kwargs.get('global_context', self.config.global_context),
            execution_mode=kwargs.get('execution_mode', self.config.execution_mode),
            quality_check_enabled=kwargs.get('quality_check_enabled', self.config.quality_check_enabled),
            max_retries=kwargs.get('max_retries', self.config.max_retries),
            timeout_seconds=kwargs.get('timeout_seconds', self.config.timeout_seconds)
        )
        
        self.usage_count += 1
        return instance_config


class WorkflowManager:
    """
    工作流管理器
    
    提供完整的工作流管理功能，包括：
    - 预设模板管理
    - 自定义工作流执行
    - 结果存储和查询
    - 性能监控
    """
    
    def __init__(self, agent_manager):
        """
        初始化工作流管理器
        
        Args:
            agent_manager: Agent管理器实例
        """
        self.agent_manager = agent_manager
        self.workflow_engine = CustomWorkflow(agent_manager)
        self.templates: Dict[str, WorkflowTemplate] = {}
        self.execution_history: List[Dict[str, Any]] = []
        self.logger = logging.getLogger(__name__)
        
        # 初始化预设模板
        self._initialize_templates()
    
    def _initialize_templates(self):
        """初始化预设工作流模板"""
        
        # 1. 供股专家分析模板
        rights_issue_template = self._create_rights_issue_template()
        self.register_template("rights_issue_analysis", rights_issue_template)
        
        # 2. 综合分析模板（供股 + 总结）
        comprehensive_template = self._create_comprehensive_template()
        self.register_template("comprehensive_analysis", comprehensive_template)
        
        # 3. 快速分析模板
        fast_analysis_template = self._create_fast_analysis_template()
        self.register_template("fast_analysis", fast_analysis_template)
        
        # 4. 深度分析模板
        deep_analysis_template = self._create_deep_analysis_template()
        self.register_template("deep_analysis", deep_analysis_template)
        
        self.logger.info(f"已初始化 {len(self.templates)} 个工作流模板")
    
    def _create_rights_issue_template(self) -> WorkflowTemplate:
        """创建供股专家分析模板"""
        agents = [
            AgentConfig(
                agent_type=AgentType.RIGHTS_ISSUE,
                enabled=True,
                priority=1,
                custom_prompts=CustomPromptConfig(
                    system_prompt="你是专业的港股供股分析专家，专注于供股事件的深度分析",
                    user_question="请对这个供股事件进行全面分析，包括价格分析、稀释影响、市场反应等",
                    context_prompt="重点关注对现有股东的影响和投资价值评估"
                )
            )
        ]
        
        config = CustomWorkflowConfig(
            workflow_name="供股专家分析",
            description="专门针对供股事件的深度分析工作流",
            agents=agents,
            execution_mode=ExecutionMode.SEQUENTIAL.value,
            quality_check_enabled=True,
            max_retries=2,
            timeout_seconds=300
        )
        
        return WorkflowTemplate("供股专家分析", "专业的供股事件分析模板", config)
    
    def _create_comprehensive_template(self) -> WorkflowTemplate:
        """创建综合分析模板"""
        agents = [
            AgentConfig(
                agent_type=AgentType.RIGHTS_ISSUE,
                enabled=True,
                priority=1,
                custom_prompts=CustomPromptConfig(
                    system_prompt="你是供股分析专家，提供详细的技术分析",
                    user_question="请分析供股的技术细节和财务影响"
                )
            ),
            AgentConfig(
                agent_type=AgentType.MARKET,
                enabled=True,
                priority=1,
                custom_prompts=CustomPromptConfig(
                    system_prompt="你是市场分析专家，评估供股的市场影响",
                    user_question="请分析供股对股价和市场的潜在影响"
                )
            ),
            AgentConfig(
                agent_type=AgentType.SUMMARY,
                enabled=True,
                priority=2,
                depends_on=[AgentType.RIGHTS_ISSUE, AgentType.MARKET],
                custom_prompts=CustomPromptConfig(
                    system_prompt="你是总结分析专家，整合多个专家的分析结果",
                    user_question="请基于各专家分析，提供综合结论和投资建议",
                    context_prompt="整合技术分析和市场分析，给出平衡的投资建议"
                )
            )
        ]
        
        config = CustomWorkflowConfig(
            workflow_name="综合分析",
            description="多专家协同的综合分析工作流",
            agents=agents,
            execution_mode=ExecutionMode.PARALLEL.value,
            quality_check_enabled=True,
            max_retries=2,
            timeout_seconds=600
        )
        
        return WorkflowTemplate("综合分析", "多专家协同分析模板", config)
    
    def _create_fast_analysis_template(self) -> WorkflowTemplate:
        """创建快速分析模板"""
        agents = [
            AgentConfig(
                agent_type=AgentType.RIGHTS_ISSUE,
                enabled=True,
                priority=1,
                timeout=60,
                retry_count=1,
                custom_prompts=CustomPromptConfig(
                    system_prompt="你是供股快速分析专家，提供简洁高效的分析",
                    user_question="请快速分析这个供股事件的核心要点",
                    context_prompt="重点关注关键数据和主要影响",
                    output_format="简洁的要点式分析，不超过500字"
                )
            )
        ]
        
        config = CustomWorkflowConfig(
            workflow_name="快速分析",
            description="快速高效的供股分析工作流",
            agents=agents,
            execution_mode=ExecutionMode.SEQUENTIAL.value,
            quality_check_enabled=False,
            max_retries=1,
            timeout_seconds=120
        )
        
        return WorkflowTemplate("快速分析", "快速分析模板", config)
    
    def _create_deep_analysis_template(self) -> WorkflowTemplate:
        """创建深度分析模板"""
        agents = [
            AgentConfig(
                agent_type=AgentType.RIGHTS_ISSUE,
                enabled=True,
                priority=1,
                custom_prompts=CustomPromptConfig(
                    system_prompt="你是高级供股分析专家，进行深度专业分析",
                    user_question="请进行深度的供股分析，包括历史对比、行业背景、风险评估等",
                    context_prompt="提供专业级的深度分析，考虑多个维度"
                )
            ),
            AgentConfig(
                agent_type=AgentType.MARKET,
                enabled=True,
                priority=1,
                custom_prompts=CustomPromptConfig(
                    system_prompt="你是资深市场分析师，提供深度市场洞察",
                    user_question="请深度分析供股的市场背景、时机选择和预期影响"
                )
            ),
            AgentConfig(
                agent_type=AgentType.SUMMARY,
                enabled=True,
                priority=2,
                depends_on=[AgentType.RIGHTS_ISSUE, AgentType.MARKET],
                custom_prompts=CustomPromptConfig(
                    system_prompt="你是首席分析师，提供最高级别的综合分析",
                    user_question="请基于深度分析，提供专业的投资建议和风险提示",
                    context_prompt="整合所有分析维度，提供机构级别的专业建议",
                    output_format="详细的专业报告格式"
                )
            )
        ]
        
        config = CustomWorkflowConfig(
            workflow_name="深度分析",
            description="专业级深度分析工作流",
            agents=agents,
            execution_mode=ExecutionMode.SEQUENTIAL.value,
            quality_check_enabled=True,
            max_retries=3,
            timeout_seconds=900
        )
        
        return WorkflowTemplate("深度分析", "专业深度分析模板", config)
    
    def register_template(self, template_id: str, template: WorkflowTemplate):
        """注册工作流模板"""
        self.templates[template_id] = template
        self.logger.info(f"已注册工作流模板: {template_id}")
    
    def get_template(self, template_id: str) -> Optional[WorkflowTemplate]:
        """获取工作流模板"""
        return self.templates.get(template_id)
    
    def list_templates(self) -> Dict[str, Dict[str, Any]]:
        """列出所有工作流模板"""
        return {
            template_id: {
                "name": template.name,
                "description": template.description,
                "created_at": template.created_at.isoformat(),
                "usage_count": template.usage_count,
                "agents_count": len(template.config.agents),
                "execution_mode": template.config.execution_mode
            }
            for template_id, template in self.templates.items()
        }
    
    async def execute_template(
        self,
        template_id: str,
        action_type: str,
        stock_code: str,
        company_name: Optional[str] = None,
        event_date: Optional[str] = None,
        **kwargs
    ) -> WorkflowResult:
        """
        执行预设模板工作流
        
        Args:
            template_id: 模板ID
            action_type: 企业行动类型
            stock_code: 股票代码
            company_name: 公司名称
            event_date: 事件日期
            **kwargs: 其他配置参数
            
        Returns:
            WorkflowResult: 工作流执行结果
        """
        template = self.get_template(template_id)
        if not template:
            raise ValueError(f"模板不存在: {template_id}")
        
        # 创建工作流配置实例
        config = template.create_instance(**kwargs)
        
        # 记录执行开始
        execution_record = {
            "template_id": template_id,
            "action_type": action_type,
            "stock_code": stock_code,
            "company_name": company_name,
            "event_date": event_date,
            "start_time": datetime.now().isoformat(),
            "config": config.workflow_name
        }
        
        try:
            # 执行工作流
            result = await self.workflow_engine.execute_workflow(
                config=config,
                action_type=action_type,
                stock_code=stock_code,
                company_name=company_name,
                event_date=event_date
            )
            
            # 记录执行结果
            execution_record.update({
                "end_time": datetime.now().isoformat(),
                "status": result.status.value,
                "success": result.status.value == "completed"
            })
            
            self.execution_history.append(execution_record)
            return result
            
        except Exception as e:
            execution_record.update({
                "end_time": datetime.now().isoformat(),
                "status": "failed",
                "error": str(e),
                "success": False
            })
            self.execution_history.append(execution_record)
            raise
    
    async def execute_custom_workflow(
        self,
        config: CustomWorkflowConfig,
        action_type: str,
        stock_code: str,
        company_name: Optional[str] = None,
        event_date: Optional[str] = None
    ) -> WorkflowResult:
        """
        执行自定义工作流
        
        Args:
            config: 自定义工作流配置
            action_type: 企业行动类型
            stock_code: 股票代码
            company_name: 公司名称
            event_date: 事件日期
            
        Returns:
            WorkflowResult: 工作流执行结果
        """
        # 记录执行开始
        execution_record = {
            "template_id": "custom",
            "workflow_name": config.workflow_name,
            "action_type": action_type,
            "stock_code": stock_code,
            "company_name": company_name,
            "event_date": event_date,
            "start_time": datetime.now().isoformat()
        }
        
        try:
            # 执行工作流
            result = await self.workflow_engine.execute_workflow(
                config=config,
                action_type=action_type,
                stock_code=stock_code,
                company_name=company_name,
                event_date=event_date
            )
            
            # 记录执行结果
            execution_record.update({
                "end_time": datetime.now().isoformat(),
                "status": result.status.value,
                "success": result.status.value == "completed"
            })
            
            self.execution_history.append(execution_record)
            return result
            
        except Exception as e:
            execution_record.update({
                "end_time": datetime.now().isoformat(),
                "status": "failed",
                "error": str(e),
                "success": False
            })
            self.execution_history.append(execution_record)
            raise
    
    def get_execution_history(self, limit: int = 100) -> List[Dict[str, Any]]:
        """获取执行历史"""
        return self.execution_history[-limit:]
    
    def get_execution_statistics(self) -> Dict[str, Any]:
        """获取执行统计信息"""
        if not self.execution_history:
            return {
                "total_executions": 0,
                "success_rate": 0,
                "average_execution_time": 0,
                "most_used_templates": {},
                "recent_activity": []
            }
        
        total = len(self.execution_history)
        successful = sum(1 for record in self.execution_history if record.get("success", False))
        
        # 计算平均执行时间
        execution_times = []
        for record in self.execution_history:
            if record.get("start_time") and record.get("end_time"):
                start = datetime.fromisoformat(record["start_time"])
                end = datetime.fromisoformat(record["end_time"])
                execution_times.append((end - start).total_seconds())
        
        avg_time = sum(execution_times) / len(execution_times) if execution_times else 0
        
        # 统计模板使用频率
        template_usage = {}
        for record in self.execution_history:
            template_id = record.get("template_id", "unknown")
            template_usage[template_id] = template_usage.get(template_id, 0) + 1
        
        # 排序获取最常用的模板
        most_used = dict(sorted(template_usage.items(), key=lambda x: x[1], reverse=True)[:5])
        
        # 最近活动
        recent_activity = self.execution_history[-10:]
        
        return {
            "total_executions": total,
            "success_rate": successful / total if total > 0 else 0,
            "average_execution_time": avg_time,
            "most_used_templates": most_used,
            "recent_activity": recent_activity,
            "template_statistics": {
                template_id: {
                    "usage_count": template.usage_count,
                    "last_used": max([r["start_time"] for r in self.execution_history 
                                    if r.get("template_id") == template_id], default=None)
                }
                for template_id, template in self.templates.items()
            }
        }
    
    async def create_workflow_from_template(
        self,
        base_template_id: str,
        modifications: Dict[str, Any]
    ) -> CustomWorkflowConfig:
        """
        基于现有模板创建修改版工作流
        
        Args:
            base_template_id: 基础模板ID
            modifications: 要修改的配置
            
        Returns:
            CustomWorkflowConfig: 修改后的工作流配置
        """
        base_template = self.get_template(base_template_id)
        if not base_template:
            raise ValueError(f"基础模板不存在: {base_template_id}")
        
        # 创建配置副本
        config = base_template.create_instance()
        
        # 应用修改
        for key, value in modifications.items():
            if hasattr(config, key):
                setattr(config, key, value)
        
        return config
    
    def export_template(self, template_id: str) -> Dict[str, Any]:
        """导出模板配置"""
        template = self.get_template(template_id)
        if not template:
            raise ValueError(f"模板不存在: {template_id}")
        
        return {
            "name": template.name,
            "description": template.description,
            "config": {
                "workflow_name": template.config.workflow_name,
                "description": template.config.description,
                "execution_mode": template.config.execution_mode,
                "quality_check_enabled": template.config.quality_check_enabled,
                "max_retries": template.config.max_retries,
                "timeout_seconds": template.config.timeout_seconds,
                "global_context": template.config.global_context,
                "agents": [
                    {
                        "agent_type": agent.agent_type.value,
                        "enabled": agent.enabled,
                        "priority": agent.priority,
                        "depends_on": [dep.value for dep in agent.depends_on],
                        "timeout": agent.timeout,
                        "retry_count": agent.retry_count,
                        "custom_prompts": {
                            "system_prompt": agent.custom_prompts.system_prompt,
                            "user_question": agent.custom_prompts.user_question,
                            "context_prompt": agent.custom_prompts.context_prompt,
                            "output_format": agent.custom_prompts.output_format
                        }
                    }
                    for agent in template.config.agents
                ]
            }
        }
    
    def import_template(self, template_id: str, template_data: Dict[str, Any]):
        """导入模板配置"""
        config_data = template_data["config"]
        
        # 重建Agent配置
        agents = []
        for agent_data in config_data["agents"]:
            custom_prompts = CustomPromptConfig(**agent_data["custom_prompts"])
            
            agent_config = AgentConfig(
                agent_type=AgentType(agent_data["agent_type"]),
                enabled=agent_data["enabled"],
                priority=agent_data["priority"],
                depends_on=[AgentType(dep) for dep in agent_data["depends_on"]],
                timeout=agent_data["timeout"],
                retry_count=agent_data["retry_count"],
                custom_prompts=custom_prompts
            )
            agents.append(agent_config)
        
        # 创建工作流配置
        config = CustomWorkflowConfig(
            workflow_name=config_data["workflow_name"],
            description=config_data["description"],
            agents=agents,
            global_context=config_data.get("global_context"),
            execution_mode=config_data["execution_mode"],
            quality_check_enabled=config_data["quality_check_enabled"],
            max_retries=config_data["max_retries"],
            timeout_seconds=config_data["timeout_seconds"]
        )
        
        # 创建模板
        template = WorkflowTemplate(
            name=template_data["name"],
            description=template_data["description"],
            config=config
        )
        
        # 注册模板
        self.register_template(template_id, template)
        
        self.logger.info(f"已导入工作流模板: {template_id}")