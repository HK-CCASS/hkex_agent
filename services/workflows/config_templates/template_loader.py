"""
工作流模板加载器

负责加载、解析和管理预设的工作流配置模板。
支持从JSON文件加载模板配置，并转换为工作流配置对象。

作者: HKEX分析团队
版本: 1.0.0
"""

import json
import logging
from pathlib import Path
from typing import Dict, List, Any, Optional

from ..custom_workflow import (
    CustomWorkflowConfig,
    AgentType,
    AgentConfig,
    CustomPromptConfig
)

logger = logging.getLogger(__name__)


class TemplateLoader:
    """
    工作流模板加载器
    
    负责加载和管理预设的工作流配置模板，
    提供从JSON文件到工作流配置对象的转换功能。
    """
    
    def __init__(self, templates_dir: Optional[Path] = None):
        """
        初始化模板加载器
        
        Args:
            templates_dir: 模板文件目录，默认为当前包的config_templates目录
        """
        if templates_dir is None:
            templates_dir = Path(__file__).parent
        
        self.templates_dir = templates_dir
        self.loaded_templates: Dict[str, Dict[str, Any]] = {}
        self.logger = logging.getLogger(__name__)
        
        # 自动加载所有模板
        self._load_all_templates()
    
    def _load_all_templates(self):
        """加载所有JSON模板文件"""
        try:
            json_files = list(self.templates_dir.glob("*.json"))
            
            for json_file in json_files:
                try:
                    template_id = json_file.stem
                    with open(json_file, 'r', encoding='utf-8') as f:
                        template_data = json.load(f)
                    
                    self.loaded_templates[template_id] = template_data
                    self.logger.info(f"已加载模板: {template_id}")
                    
                except Exception as e:
                    self.logger.error(f"加载模板文件 {json_file} 失败: {e}")
            
            self.logger.info(f"共加载了 {len(self.loaded_templates)} 个工作流模板")
            
        except Exception as e:
            self.logger.error(f"加载模板目录失败: {e}")
    
    def list_templates(self) -> Dict[str, str]:
        """
        列出所有可用的模板
        
        Returns:
            Dict[str, str]: 模板ID到描述的映射
        """
        return {
            template_id: template_data.get("description", "无描述")
            for template_id, template_data in self.loaded_templates.items()
        }
    
    def get_template_info(self, template_id: str) -> Optional[Dict[str, Any]]:
        """
        获取模板详细信息
        
        Args:
            template_id: 模板ID
            
        Returns:
            模板信息字典，如果模板不存在则返回None
        """
        template_data = self.loaded_templates.get(template_id)
        if not template_data:
            return None
        
        config = template_data.get("config", {})
        agents = config.get("agents", [])
        
        return {
            "template_id": template_id,
            "name": template_data.get("name", template_id),
            "description": template_data.get("description", ""),
            "execution_mode": config.get("execution_mode", "sequential"),
            "agents_count": len(agents),
            "agent_types": [agent.get("agent_type") for agent in agents],
            "timeout_seconds": config.get("timeout_seconds", 300),
            "has_custom_prompts": any(
                agent.get("custom_prompts") for agent in agents
            )
        }
    
    def load_template(self, template_id: str) -> Optional[CustomWorkflowConfig]:
        """
        加载指定的工作流模板
        
        Args:
            template_id: 模板ID
            
        Returns:
            CustomWorkflowConfig: 工作流配置对象，如果模板不存在或加载失败则返回None
        """
        template_data = self.loaded_templates.get(template_id)
        if not template_data:
            self.logger.warning(f"模板不存在: {template_id}")
            return None
        
        try:
            return self._convert_to_workflow_config(template_data["config"])
        except Exception as e:
            self.logger.error(f"转换模板 {template_id} 失败: {e}")
            return None
    
    def _convert_to_workflow_config(self, config_data: Dict[str, Any]) -> CustomWorkflowConfig:
        """
        将JSON配置转换为工作流配置对象
        
        Args:
            config_data: JSON配置数据
            
        Returns:
            CustomWorkflowConfig: 工作流配置对象
        """
        # 转换Agent配置
        agents = []
        for agent_data in config_data.get("agents", []):
            agent_config = self._convert_to_agent_config(agent_data)
            agents.append(agent_config)
        
        # 创建工作流配置
        workflow_config = CustomWorkflowConfig(
            workflow_name=config_data.get("workflow_name", "未命名工作流"),
            description=config_data.get("description", ""),
            agents=agents,
            global_context=config_data.get("global_context"),
            execution_mode=config_data.get("execution_mode", "sequential"),
            quality_check_enabled=config_data.get("quality_check_enabled", True),
            max_retries=config_data.get("max_retries", 2),
            timeout_seconds=config_data.get("timeout_seconds", 300)
        )
        
        return workflow_config
    
    def _convert_to_agent_config(self, agent_data: Dict[str, Any]) -> AgentConfig:
        """
        将JSON Agent数据转换为Agent配置对象
        
        Args:
            agent_data: JSON Agent数据
            
        Returns:
            AgentConfig: Agent配置对象
        """
        # 转换Agent类型
        agent_type = AgentType(agent_data["agent_type"])
        
        # 转换依赖关系
        depends_on = [
            AgentType(dep) for dep in agent_data.get("depends_on", [])
        ]
        
        # 转换自定义提示词
        custom_prompts_data = agent_data.get("custom_prompts", {})
        custom_prompts = CustomPromptConfig(
            system_prompt=custom_prompts_data.get("system_prompt"),
            user_question=custom_prompts_data.get("user_question"),
            context_prompt=custom_prompts_data.get("context_prompt"),
            output_format=custom_prompts_data.get("output_format")
        )
        
        # 创建Agent配置
        agent_config = AgentConfig(
            agent_type=agent_type,
            enabled=agent_data.get("enabled", True),
            custom_prompts=custom_prompts,
            priority=agent_data.get("priority", 1),
            depends_on=depends_on,
            timeout=agent_data.get("timeout", 120),
            retry_count=agent_data.get("retry_count", 2)
        )
        
        return agent_config
    
    def create_custom_template(
        self,
        template_id: str,
        name: str,
        description: str,
        config: CustomWorkflowConfig
    ) -> bool:
        """
        创建自定义模板
        
        Args:
            template_id: 模板ID
            name: 模板名称
            description: 模板描述
            config: 工作流配置
            
        Returns:
            bool: 创建成功返回True，失败返回False
        """
        try:
            # 转换配置为JSON格式
            template_data = {
                "name": name,
                "description": description,
                "config": self._convert_config_to_dict(config)
            }
            
            # 保存到内存
            self.loaded_templates[template_id] = template_data
            
            # 保存到文件
            template_file = self.templates_dir / f"{template_id}.json"
            with open(template_file, 'w', encoding='utf-8') as f:
                json.dump(template_data, f, ensure_ascii=False, indent=2)
            
            self.logger.info(f"已创建自定义模板: {template_id}")
            return True
            
        except Exception as e:
            self.logger.error(f"创建自定义模板失败: {e}")
            return False
    
    def _convert_config_to_dict(self, config: CustomWorkflowConfig) -> Dict[str, Any]:
        """
        将工作流配置转换为字典格式
        
        Args:
            config: 工作流配置对象
            
        Returns:
            Dict[str, Any]: 字典格式的配置
        """
        return {
            "workflow_name": config.workflow_name,
            "description": config.description,
            "execution_mode": config.execution_mode,
            "quality_check_enabled": config.quality_check_enabled,
            "max_retries": config.max_retries,
            "timeout_seconds": config.timeout_seconds,
            "global_context": config.global_context,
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
                for agent in config.agents
            ]
        }
    
    def validate_template(self, template_id: str) -> Dict[str, Any]:
        """
        验证模板配置的有效性
        
        Args:
            template_id: 模板ID
            
        Returns:
            Dict[str, Any]: 验证结果，包含is_valid和errors字段
        """
        template_data = self.loaded_templates.get(template_id)
        if not template_data:
            return {
                "is_valid": False,
                "errors": [f"模板不存在: {template_id}"]
            }
        
        errors = []
        
        try:
            config_data = template_data.get("config", {})
            
            # 验证基本字段
            if not config_data.get("workflow_name"):
                errors.append("缺少workflow_name字段")
            
            # 验证agents配置
            agents = config_data.get("agents", [])
            if not agents:
                errors.append("至少需要配置一个Agent")
            
            # 验证每个Agent配置
            for i, agent in enumerate(agents):
                if "agent_type" not in agent:
                    errors.append(f"Agent {i} 缺少agent_type字段")
                else:
                    try:
                        AgentType(agent["agent_type"])
                    except ValueError:
                        errors.append(f"Agent {i} 的agent_type无效: {agent['agent_type']}")
                
                # 验证依赖关系
                depends_on = agent.get("depends_on", [])
                agent_types = {a.get("agent_type") for a in agents}
                for dep in depends_on:
                    if dep not in agent_types:
                        errors.append(f"Agent {i} 依赖的Agent类型不存在: {dep}")
            
            # 验证执行模式
            execution_mode = config_data.get("execution_mode", "sequential")
            if execution_mode not in ["sequential", "parallel"]:
                errors.append(f"无效的执行模式: {execution_mode}")
            
        except Exception as e:
            errors.append(f"验证过程中发生错误: {str(e)}")
        
        return {
            "is_valid": len(errors) == 0,
            "errors": errors
        }
    
    def get_template_statistics(self) -> Dict[str, Any]:
        """
        获取模板统计信息
        
        Returns:
            Dict[str, Any]: 统计信息
        """
        stats = {
            "total_templates": len(self.loaded_templates),
            "execution_modes": {},
            "agent_types": {},
            "templates_with_custom_prompts": 0,
            "average_agents_per_template": 0
        }
        
        total_agents = 0
        
        for template_data in self.loaded_templates.values():
            config = template_data.get("config", {})
            
            # 统计执行模式
            mode = config.get("execution_mode", "sequential")
            stats["execution_modes"][mode] = stats["execution_modes"].get(mode, 0) + 1
            
            # 统计Agent类型
            agents = config.get("agents", [])
            total_agents += len(agents)
            
            has_custom_prompts = False
            for agent in agents:
                agent_type = agent.get("agent_type")
                if agent_type:
                    stats["agent_types"][agent_type] = stats["agent_types"].get(agent_type, 0) + 1
                
                if agent.get("custom_prompts"):
                    has_custom_prompts = True
            
            if has_custom_prompts:
                stats["templates_with_custom_prompts"] += 1
        
        # 计算平均值
        if stats["total_templates"] > 0:
            stats["average_agents_per_template"] = total_agents / stats["total_templates"]
        
        return stats


# 全局模板加载器实例
template_loader = TemplateLoader()


def get_template_loader() -> TemplateLoader:
    """
    获取全局模板加载器实例
    
    Returns:
        TemplateLoader: 模板加载器实例
    """
    return template_loader