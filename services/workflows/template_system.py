"""
工作流模板系统
基于JSON配置的动态工作流模板管理系统
"""

import json
import logging
from pathlib import Path
from typing import Dict, Any, List, Optional
from copy import deepcopy

from services.workflows.custom_workflow import (
    CustomWorkflowConfig, AgentConfig, AgentType, CustomPromptConfig
)

logger = logging.getLogger(__name__)


class WorkflowTemplateManager:
    """工作流模板管理器"""
    
    def __init__(self, config_dir: Optional[str] = None):
        """
        初始化模板管理器
        
        Args:
            config_dir: 配置文件目录路径
        """
        if config_dir is None:
            config_dir = Path(__file__).parent / "config_templates"
        
        self.config_dir = Path(config_dir)
        self.templates = {}
        self._ensure_config_dir()
        self._create_default_templates()
        self._load_templates()
        logger.info(f"工作流模板管理器初始化完成，配置目录: {self.config_dir}")
    
    def _ensure_config_dir(self):
        """确保配置目录存在"""
        self.config_dir.mkdir(parents=True, exist_ok=True)
    
    def _create_default_templates(self):
        """创建默认模板文件"""
        default_templates = {
            "comprehensive.json": self._get_comprehensive_template(),
            "fast_analysis.json": self._get_fast_analysis_template(),
            "custom_prompts.json": self._get_custom_prompts_template(),
            "sequential_flow.json": self._get_sequential_flow_template(),
            "rights_issue_focused.json": self._get_rights_issue_focused_template()
        }
        
        for filename, template_data in default_templates.items():
            template_path = self.config_dir / filename
            if not template_path.exists():
                with open(template_path, 'w', encoding='utf-8') as f:
                    json.dump(template_data, f, ensure_ascii=False, indent=2)
                logger.info(f"创建默认模板: {filename}")
    
    def _get_comprehensive_template(self) -> Dict[str, Any]:
        """获取全面分析模板"""
        return {
            "workflow_name": "comprehensive",
            "description": "全面四Agent分析工作流",
            "execution_mode": "parallel",
            "quality_check_enabled": True,
            "max_retries": 2,
            "timeout_seconds": 300,
            "global_context": "请进行全面的股票分析，包括供股、配售、合股和市场环境等多个维度",
            "agents": [
                {
                    "agent_type": "rights_issue",
                    "enabled": True,
                    "priority": 1,
                    "depends_on": [],
                    "custom_prompts": {
                        "system_prompt": None,
                        "user_question": None,
                        "context_prompt": "重点关注供股相关的财务影响和股东权益变化",
                        "output_format": "提供结构化的供股分析报告"
                    }
                },
                {
                    "agent_type": "placement",
                    "enabled": True,
                    "priority": 1,
                    "depends_on": [],
                    "custom_prompts": {
                        "system_prompt": None,
                        "user_question": None,
                        "context_prompt": "分析配售对股价和流动性的影响",
                        "output_format": "提供详细的配售分析结果"
                    }
                },
                {
                    "agent_type": "consolidation",
                    "enabled": True,
                    "priority": 1,
                    "depends_on": [],
                    "custom_prompts": {
                        "system_prompt": None,
                        "user_question": None,
                        "context_prompt": "评估合股对投资者的影响",
                        "output_format": "提供合股分析报告"
                    }
                },
                {
                    "agent_type": "market",
                    "enabled": True,
                    "priority": 1,
                    "depends_on": [],
                    "custom_prompts": {
                        "system_prompt": None,
                        "user_question": None,
                        "context_prompt": "从市场角度分析股票的投资价值",
                        "output_format": "提供市场环境分析报告"
                    }
                },
                {
                    "agent_type": "summary",
                    "enabled": True,
                    "priority": 2,
                    "depends_on": ["rights_issue", "placement", "consolidation", "market"],
                    "custom_prompts": {
                        "system_prompt": "你是一个专业的金融分析师，请基于各专家的分析结果提供综合建议",
                        "user_question": None,
                        "context_prompt": "整合所有专家意见，提供最终投资建议",
                        "output_format": "提供执行摘要和明确的投资建议"
                    }
                }
            ]
        }
    
    def _get_fast_analysis_template(self) -> Dict[str, Any]:
        """获取快速分析模板"""
        return {
            "workflow_name": "fast_analysis",
            "description": "快速分析工作流，仅使用核心Agent",
            "execution_mode": "parallel",
            "quality_check_enabled": False,
            "max_retries": 1,
            "timeout_seconds": 120,
            "global_context": "进行快速的股票分析，重点关注关键指标",
            "agents": [
                {
                    "agent_type": "market",
                    "enabled": True,
                    "priority": 1,
                    "depends_on": [],
                    "custom_prompts": {
                        "system_prompt": "你是一个高效的市场分析师，请快速评估股票状况",
                        "user_question": "请快速分析这只股票的市场表现和投资价值",
                        "context_prompt": "重点关注价格趋势、成交量和技术指标",
                        "output_format": "简洁的市场分析报告"
                    }
                },
                {
                    "agent_type": "summary",
                    "enabled": True,
                    "priority": 2,
                    "depends_on": ["market"],
                    "custom_prompts": {
                        "system_prompt": "基于市场分析提供快速投资建议",
                        "user_question": None,
                        "context_prompt": "提供简明的投资建议",
                        "output_format": "一页式分析摘要"
                    }
                }
            ]
        }
    
    def _get_custom_prompts_template(self) -> Dict[str, Any]:
        """获取自定义提示词模板"""
        return {
            "workflow_name": "custom_prompts",
            "description": "自定义提示词工作流示例",
            "execution_mode": "sequential",
            "quality_check_enabled": True,
            "max_retries": 3,
            "timeout_seconds": 600,
            "global_context": "使用自定义提示词进行深度分析",
            "agents": [
                {
                    "agent_type": "rights_issue",
                    "enabled": True,
                    "priority": 1,
                    "depends_on": [],
                    "custom_prompts": {
                        "system_prompt": "你是一个供股专家，拥有20年的香港股市经验",
                        "user_question": "请详细分析这次供股对投资者的影响，包括稀释效应和财务影响",
                        "context_prompt": "考虑香港市场的特殊性和监管环境",
                        "output_format": "详细的供股影响分析报告，包括量化计算"
                    }
                },
                {
                    "agent_type": "market",
                    "enabled": True,
                    "priority": 2,
                    "depends_on": ["rights_issue"],
                    "custom_prompts": {
                        "system_prompt": "你是一个资深的港股市场分析师",
                        "user_question": "基于供股分析，评估股票的市场前景和投资价值",
                        "context_prompt": "结合供股影响和当前市场环境进行分析",
                        "output_format": "市场前景分析和投资评级"
                    }
                }
            ]
        }
    
    def _get_sequential_flow_template(self) -> Dict[str, Any]:
        """获取顺序执行流程模板"""
        return {
            "workflow_name": "sequential_flow",
            "description": "顺序执行的依赖链工作流",
            "execution_mode": "sequential",
            "quality_check_enabled": True,
            "max_retries": 2,
            "timeout_seconds": 400,
            "global_context": "按照严格的顺序执行分析，确保数据的一致性",
            "agents": [
                {
                    "agent_type": "market",
                    "enabled": True,
                    "priority": 1,
                    "depends_on": [],
                    "custom_prompts": {
                        "system_prompt": None,
                        "user_question": None,
                        "context_prompt": "首先建立市场环境基准",
                        "output_format": None
                    }
                },
                {
                    "agent_type": "rights_issue",
                    "enabled": True,
                    "priority": 2,
                    "depends_on": ["market"],
                    "custom_prompts": {
                        "system_prompt": None,
                        "user_question": None,
                        "context_prompt": "基于市场环境分析供股情况",
                        "output_format": None
                    }
                },
                {
                    "agent_type": "placement",
                    "enabled": True,
                    "priority": 3,
                    "depends_on": ["rights_issue"],
                    "custom_prompts": {
                        "system_prompt": None,
                        "user_question": None,
                        "context_prompt": "结合供股分析评估配售影响",
                        "output_format": None
                    }
                },
                {
                    "agent_type": "summary",
                    "enabled": True,
                    "priority": 4,
                    "depends_on": ["placement"],
                    "custom_prompts": {
                        "system_prompt": None,
                        "user_question": None,
                        "context_prompt": "基于前序分析提供最终建议",
                        "output_format": None
                    }
                }
            ]
        }
    
    def _get_rights_issue_focused_template(self) -> Dict[str, Any]:
        """获取供股专项分析模板"""
        return {
            "workflow_name": "rights_issue_focused",
            "description": "供股专项深度分析工作流",
            "execution_mode": "parallel",
            "quality_check_enabled": True,
            "max_retries": 3,
            "timeout_seconds": 500,
            "global_context": "专注于供股事件的深度分析，提供全面的投资建议",
            "agents": [
                {
                    "agent_type": "rights_issue",
                    "enabled": True,
                    "priority": 1,
                    "depends_on": [],
                    "custom_prompts": {
                        "system_prompt": "你是供股分析的顶级专家，请进行最详细的分析",
                        "user_question": "请从多个角度深度分析这次供股，包括财务影响、股权稀释、资金用途等",
                        "context_prompt": "提供最全面的供股分析",
                        "output_format": "详尽的供股分析报告"
                    }
                },
                {
                    "agent_type": "market",
                    "enabled": True,
                    "priority": 1,
                    "depends_on": [],
                    "custom_prompts": {
                        "system_prompt": "从市场角度深度分析供股的影响",
                        "user_question": "供股对股价、流动性和市场情绪的影响如何？",
                        "context_prompt": "重点分析供股的市场影响",
                        "output_format": "市场影响分析报告"
                    }
                },
                {
                    "agent_type": "summary",
                    "enabled": True,
                    "priority": 2,
                    "depends_on": ["rights_issue", "market"],
                    "custom_prompts": {
                        "system_prompt": "你是供股投资决策专家，请提供明确的投资建议",
                        "user_question": "基于详细分析，投资者应该如何应对这次供股？",
                        "context_prompt": "提供具体的操作建议",
                        "output_format": "供股投资决策报告"
                    }
                }
            ]
        }
    
    def _load_templates(self):
        """加载所有模板文件"""
        try:
            for template_file in self.config_dir.glob("*.json"):
                template_name = template_file.stem
                with open(template_file, 'r', encoding='utf-8') as f:
                    template_data = json.load(f)
                    self.templates[template_name] = self._convert_to_workflow_config(template_data)
                logger.info(f"加载模板: {template_name}")
        except Exception as e:
            logger.error(f"加载模板失败: {e}")
            raise
    
    def _convert_to_workflow_config(self, template_data: Dict[str, Any]) -> CustomWorkflowConfig:
        """将JSON模板数据转换为工作流配置对象"""
        try:
            # 转换Agent配置
            agents = []
            for agent_data in template_data.get('agents', []):
                agent_type = AgentType(agent_data['agent_type'])
                
                # 转换自定义提示词配置
                custom_prompts = CustomPromptConfig(
                    system_prompt=agent_data['custom_prompts'].get('system_prompt'),
                    user_question=agent_data['custom_prompts'].get('user_question'),
                    context_prompt=agent_data['custom_prompts'].get('context_prompt'),
                    output_format=agent_data['custom_prompts'].get('output_format')
                )
                
                # 转换依赖关系
                depends_on = [AgentType(dep) for dep in agent_data.get('depends_on', [])]
                
                agent_config = AgentConfig(
                    agent_type=agent_type,
                    enabled=agent_data.get('enabled', True),
                    custom_prompts=custom_prompts,
                    priority=agent_data.get('priority', 1),
                    depends_on=depends_on
                )
                agents.append(agent_config)
            
            # 创建工作流配置
            workflow_config = CustomWorkflowConfig(
                workflow_name=template_data['workflow_name'],
                description=template_data['description'],
                agents=agents,
                global_context=template_data.get('global_context'),
                execution_mode=template_data.get('execution_mode', 'parallel'),
                quality_check_enabled=template_data.get('quality_check_enabled', True),
                max_retries=template_data.get('max_retries', 2),
                timeout_seconds=template_data.get('timeout_seconds', 300)
            )
            
            return workflow_config
            
        except Exception as e:
            logger.error(f"转换工作流配置失败: {e}")
            raise
    
    def get_template(self, template_name: str) -> CustomWorkflowConfig:
        """
        获取指定的模板配置
        
        Args:
            template_name: 模板名称
            
        Returns:
            工作流配置对象
        """
        if template_name not in self.templates:
            raise ValueError(f"模板不存在: {template_name}")
        
        # 返回深拷贝以避免意外修改
        return deepcopy(self.templates[template_name])
    
    def list_templates(self) -> List[str]:
        """获取所有可用的模板名称"""
        return list(self.templates.keys())
    
    def get_template_info(self, template_name: str) -> Dict[str, Any]:
        """
        获取模板信息
        
        Args:
            template_name: 模板名称
            
        Returns:
            模板信息字典
        """
        if template_name not in self.templates:
            raise ValueError(f"模板不存在: {template_name}")
        
        config = self.templates[template_name]
        return {
            'name': config['workflow_name'],
            'description': config['description'],
            'execution_mode': config['execution_mode'],
            'agent_count': len(config['agents']),
            'enabled_agents': [agent['agent_type'].value for agent in config['agents'] if agent['enabled']],
            'quality_check_enabled': config['quality_check_enabled'],
            'max_retries': config['max_retries'],
            'timeout_seconds': config['timeout_seconds']
        }
    
    def save_template(self, template_name: str, config: CustomWorkflowConfig):
        """
        保存模板配置到文件
        
        Args:
            template_name: 模板名称
            config: 工作流配置对象
        """
        try:
            # 转换为JSON格式
            template_data = self._convert_from_workflow_config(config)
            
            # 保存到文件
            template_path = self.config_dir / f"{template_name}.json"
            with open(template_path, 'w', encoding='utf-8') as f:
                json.dump(template_data, f, ensure_ascii=False, indent=2)
            
            # 更新内存中的模板
            self.templates[template_name] = config
            
            logger.info(f"模板保存成功: {template_name}")
            
        except Exception as e:
            logger.error(f"保存模板失败: {e}")
            raise
    
    def _convert_from_workflow_config(self, config: CustomWorkflowConfig) -> Dict[str, Any]:
        """将工作流配置对象转换为JSON格式"""
        agents = []
        for agent in config['agents']:
            agent_data = {
                'agent_type': agent['agent_type'].value,
                'enabled': agent['enabled'],
                'priority': agent['priority'],
                'depends_on': [dep.value for dep in agent['depends_on']],
                'custom_prompts': {
                    'system_prompt': agent['custom_prompts']['system_prompt'],
                    'user_question': agent['custom_prompts']['user_question'],
                    'context_prompt': agent['custom_prompts']['context_prompt'],
                    'output_format': agent['custom_prompts']['output_format']
                }
            }
            agents.append(agent_data)
        
        return {
            'workflow_name': config['workflow_name'],
            'description': config['description'],
            'execution_mode': config['execution_mode'],
            'quality_check_enabled': config['quality_check_enabled'],
            'max_retries': config['max_retries'],
            'timeout_seconds': config['timeout_seconds'],
            'global_context': config['global_context'],
            'agents': agents
        }
    
    def merge_config(self, base_config: CustomWorkflowConfig, 
                    override_config: Dict[str, Any]) -> CustomWorkflowConfig:
        """
        合并配置，用覆盖配置更新基础配置
        
        Args:
            base_config: 基础配置
            override_config: 覆盖配置
            
        Returns:
            合并后的配置
        """
        merged = deepcopy(base_config)
        
        # 更新基础字段
        for key in ['execution_mode', 'quality_check_enabled', 'max_retries', 
                   'timeout_seconds', 'global_context']:
            if key in override_config:
                merged[key] = override_config[key]
        
        # 更新Agent配置
        if 'agents' in override_config:
            agent_overrides = {agent['agent_type']: agent for agent in override_config['agents']}
            
            for i, agent in enumerate(merged['agents']):
                agent_type = agent['agent_type'].value
                if agent_type in agent_overrides:
                    override_agent = agent_overrides[agent_type]
                    
                    # 更新Agent字段
                    if 'enabled' in override_agent:
                        merged['agents'][i]['enabled'] = override_agent['enabled']
                    if 'priority' in override_agent:
                        merged['agents'][i]['priority'] = override_agent['priority']
                    
                    # 更新自定义提示词
                    if 'custom_prompts' in override_agent:
                        prompts = override_agent['custom_prompts']
                        for prompt_key in ['system_prompt', 'user_question', 
                                         'context_prompt', 'output_format']:
                            if prompt_key in prompts:
                                merged['agents'][i]['custom_prompts'][prompt_key] = prompts[prompt_key]
        
        return merged
    
    def create_custom_template(self, name: str, description: str, 
                             enabled_agents: List[str],
                             execution_mode: str = "parallel",
                             custom_prompts: Optional[Dict[str, Dict[str, str]]] = None) -> CustomWorkflowConfig:
        """
        创建自定义模板
        
        Args:
            name: 模板名称
            description: 模板描述
            enabled_agents: 启用的Agent列表
            execution_mode: 执行模式
            custom_prompts: 自定义提示词字典
            
        Returns:
            工作流配置对象
        """
        if custom_prompts is None:
            custom_prompts = {}
        
        agents = []
        for agent_type_str in enabled_agents:
            agent_type = AgentType(agent_type_str)
            
            # 设置依赖关系
            depends_on = []
            priority = 1
            if agent_type == AgentType.SUMMARY:
                depends_on = [AgentType(a) for a in enabled_agents if a != agent_type_str]
                priority = 2
            
            # 获取自定义提示词
            prompts = custom_prompts.get(agent_type_str, {})
            custom_prompt_config = CustomPromptConfig(
                system_prompt=prompts.get('system_prompt'),
                user_question=prompts.get('user_question'),
                context_prompt=prompts.get('context_prompt'),
                output_format=prompts.get('output_format')
            )
            
            agent_config = AgentConfig(
                agent_type=agent_type,
                enabled=True,
                custom_prompts=custom_prompt_config,
                priority=priority,
                depends_on=depends_on
            )
            agents.append(agent_config)
        
        workflow_config = CustomWorkflowConfig(
            workflow_name=name,
            description=description,
            agents=agents,
            global_context=None,
            execution_mode=execution_mode,
            quality_check_enabled=True,
            max_retries=2,
            timeout_seconds=300
        )
        
        # 保存模板
        self.save_template(name, workflow_config)
        
        return workflow_config