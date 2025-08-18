#!/usr/bin/env python3
"""
工作流系统独立使用示例

展示如何在实际项目中使用自定义工作流系统。
这个文件可以直接运行，不依赖相对导入。

作者: HKEX分析团队
版本: 1.0.0
"""

import asyncio
import logging
import sys
import os
from typing import Dict, Any

# 添加项目根目录到路径
project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, project_root)

try:
    from services.workflows.workflow_manager import WorkflowManager
    from services.workflows.custom_workflow import (
        CustomWorkflowConfig, AgentType, AgentConfig, 
        CustomPromptConfig, ExecutionMode
    )
    from services.workflows.config_templates.template_loader import get_template_loader
except ImportError as e:
    print(f"❌ 导入失败: {e}")
    print("💡 请确保在项目根目录运行，或者使用: python -m services.workflows.standalone_example")
    sys.exit(1)

logger = logging.getLogger(__name__)


def show_available_templates():
    """显示可用的工作流模板"""
    print("📋 可用的工作流模板")
    print("=" * 40)
    
    try:
        template_loader = get_template_loader()
        templates = template_loader.list_templates()
        
        if not templates:
            print("❌ 没有找到任何模板")
            return
        
        for template_id, description in templates.items():
            info = template_loader.get_template_info(template_id)
            if info:
                print(f"\n🔹 {template_id}")
                print(f"   名称: {info['name']}")
                print(f"   描述: {description}")
                print(f"   执行模式: {info['execution_mode']}")
                print(f"   Agent数量: {info['agents_count']}")
                print(f"   Agent类型: {', '.join(info['agent_types'])}")
                print(f"   超时时间: {info['timeout_seconds']}秒")
                
        print(f"\n✅ 共找到 {len(templates)} 个可用模板")
        
    except Exception as e:
        print(f"❌ 获取模板信息失败: {e}")


def demonstrate_workflow_creation():
    """演示工作流配置创建"""
    print("\n🛠️ 工作流配置创建示例")
    print("=" * 40)
    
    try:
        # 示例1: 简单的供股分析工作流
        print("\n📝 示例1: 简单供股分析工作流")
        simple_config = CustomWorkflowConfig(
            workflow_name="简单供股分析",
            description="针对供股事件的基础分析",
            agents=[
                AgentConfig(
                    agent_type=AgentType.RIGHTS_ISSUE,
                    enabled=True,
                    priority=1,
                    custom_prompts=CustomPromptConfig(
                        system_prompt="你是专业的供股分析师",
                        user_question="请分析这次供股的基本情况和影响"
                    )
                )
            ],
            execution_mode=ExecutionMode.SEQUENTIAL.value,
            timeout_seconds=180
        )
        
        print(f"  ✅ 工作流名称: {simple_config.workflow_name}")
        print(f"  📄 描述: {simple_config.description}")
        print(f"  🤖 Agent数量: {len(simple_config.agents)}")
        print(f"  ⚙️ 执行模式: {simple_config.execution_mode}")
        
        # 示例2: 复杂的多专家协同工作流
        print("\n📝 示例2: 多专家协同工作流")
        complex_config = CustomWorkflowConfig(
            workflow_name="多专家协同供股分析",
            description="技术分析+市场分析+投资策略的综合工作流",
            agents=[
                AgentConfig(
                    agent_type=AgentType.RIGHTS_ISSUE,
                    enabled=True,
                    priority=1,
                    custom_prompts=CustomPromptConfig(
                        system_prompt="你是供股技术分析专家",
                        user_question="请进行详细的供股技术分析"
                    )
                ),
                AgentConfig(
                    agent_type=AgentType.SUMMARY,
                    enabled=True,
                    priority=2,
                    depends_on=[AgentType.RIGHTS_ISSUE],
                    custom_prompts=CustomPromptConfig(
                        system_prompt="你是投资策略专家",
                        user_question="基于技术分析，提供投资建议"
                    )
                )
            ],
            global_context="本次分析采用多专家协同模式，确保分析的全面性和准确性",
            execution_mode=ExecutionMode.SEQUENTIAL.value,
            quality_check_enabled=True,
            max_retries=2,
            timeout_seconds=450
        )
        
        print(f"  ✅ 工作流名称: {complex_config.workflow_name}")
        print(f"  📄 描述: {complex_config.description}")
        print(f"  🤖 Agent数量: {len(complex_config.agents)}")
        print(f"  🌐 全局上下文: {complex_config.global_context[:50]}...")
        print(f"  ⚙️ 执行模式: {complex_config.execution_mode}")
        print(f"  ✅ 质量检查: {'启用' if complex_config.quality_check_enabled else '禁用'}")
        
        return simple_config, complex_config
        
    except Exception as e:
        print(f"❌ 工作流创建失败: {e}")
        return None, None


def show_usage_examples():
    """显示使用示例代码"""
    print("\n💻 实际使用示例代码")
    print("=" * 40)
    
    print("""
🔧 1. 基本设置和初始化
```python
from services.agents.multi_agent_coordinator import MultiAgentCoordinator
from services.workflows import WorkflowManager

# 初始化多Agent协调器
coordinator = MultiAgentCoordinator()
await coordinator.initialize()

# 创建工作流管理器
workflow_manager = WorkflowManager(coordinator.manager)
```

📋 2. 使用预设模板
```python
# 执行供股专项分析
result = await workflow_manager.execute_template(
    template_id="rights_issue_focused",
    action_type="rights_issue",
    stock_code="00700",
    company_name="腾讯控股"
)

print(f"分析状态: {result.status.value}")
print(f"成功Agent数: {len(result.get_successful_agents())}")
```

🛠️ 3. 创建自定义工作流
```python
from services.workflows.custom_workflow import (
    CustomWorkflowConfig, AgentType, AgentConfig, CustomPromptConfig
)

# 创建自定义配置
config = CustomWorkflowConfig(
    workflow_name="我的专用分析",
    agents=[
        AgentConfig(
            agent_type=AgentType.RIGHTS_ISSUE,
            custom_prompts=CustomPromptConfig(
                system_prompt="你是专业分析师...",
                user_question="请分析..."
            )
        )
    ]
)

# 执行自定义工作流
result = await workflow_manager.execute_custom_workflow(
    config=config,
    action_type="rights_issue",
    stock_code="00700"
)
```

📊 4. 监控和统计
```python
# 获取执行历史
history = workflow_manager.get_execution_history(limit=10)
for record in history:
    print(f"{record['template_id']}: {record['status']}")

# 获取统计信息
stats = workflow_manager.get_execution_statistics()
print(f"总执行次数: {stats['total_executions']}")
print(f"成功率: {stats['success_rate']:.2%}")
```
""")


def show_best_practices():
    """显示最佳实践建议"""
    print("\n💡 最佳实践和建议")
    print("=" * 40)
    
    print("""
🎯 配置建议:
  • 根据分析复杂度选择合适的超时时间
  • 启用质量检查和重试机制提高成功率
  • 为Agent提供清晰的上下文和指导
  • 合理设置Agent依赖关系避免循环依赖

⚡ 性能优化:
  • 无依赖的Agent使用并行执行模式
  • 批量分析时考虑资源限制
  • 监控执行历史优化配置参数
  • 使用快速分析模板处理紧急情况

🛡️ 错误处理:
  • 设置合理的重试次数和超时时间
  • 监控失败率及时调整配置
  • 验证输入数据的完整性
  • 记录详细的执行日志便于调试

📊 监控建议:
  • 定期检查执行历史和统计信息
  • 关注质量评分趋势
  • 监控不同模板的使用效果
  • 根据反馈优化提示词和配置
""")


def check_system_status():
    """检查系统状态"""
    print("\n🔍 系统状态检查")
    print("=" * 40)
    
    try:
        # 检查模板系统
        template_loader = get_template_loader()
        templates = template_loader.list_templates()
        print(f"✅ 模板系统正常 - 加载了 {len(templates)} 个模板")
        
        # 检查模板验证
        valid_count = 0
        for template_id in templates.keys():
            validation = template_loader.validate_template(template_id)
            if validation["is_valid"]:
                valid_count += 1
        
        print(f"✅ 模板验证通过 - {valid_count}/{len(templates)} 个模板有效")
        
        # 检查Agent类型
        agent_types = list(AgentType)
        print(f"✅ Agent类型支持 - 支持 {len(agent_types)} 种Agent类型:")
        for agent_type in agent_types:
            print(f"     • {agent_type.value}")
        
        # 检查执行模式
        execution_modes = list(ExecutionMode)
        print(f"✅ 执行模式支持 - 支持 {len(execution_modes)} 种执行模式:")
        for mode in execution_modes:
            print(f"     • {mode.value}")
        
        print("\n🎉 系统状态良好，可以正常使用！")
        
    except Exception as e:
        print(f"❌ 系统检查失败: {e}")


def main():
    """主函数"""
    print("🎯 HKEX 工作流系统使用示例")
    print("=" * 60)
    
    print(f"📍 当前工作目录: {os.getcwd()}")
    print(f"📍 项目根目录: {project_root}")
    
    # 1. 检查系统状态
    check_system_status()
    
    # 2. 显示可用模板
    show_available_templates()
    
    # 3. 演示工作流创建
    simple_config, complex_config = demonstrate_workflow_creation()
    
    # 4. 显示使用示例
    show_usage_examples()
    
    # 5. 显示最佳实践
    show_best_practices()
    
    print("\n🚀 开始使用工作流系统")
    print("=" * 40)
    print("""
接下来的步骤:

1️⃣ 启动HKEX多Agent系统:
   python main.py

2️⃣ 在代码中导入工作流模块:
   from services.workflows import WorkflowManager

3️⃣ 初始化并使用工作流:
   workflow_manager = WorkflowManager(agent_manager)
   result = await workflow_manager.execute_template(...)

4️⃣ 根据需要创建自定义工作流:
   config = CustomWorkflowConfig(...)
   result = await workflow_manager.execute_custom_workflow(...)

📚 更多信息请参考:
   • services/workflows/README.md - 详细文档
   • services/workflows/demo_workflow.py - 完整演示
   • services/workflows/test_workflow.py - 测试示例
""")


if __name__ == "__main__":
    # 配置日志
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    # 运行示例
    main()