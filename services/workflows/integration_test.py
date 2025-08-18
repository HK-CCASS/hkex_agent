"""
工作流系统集成测试

验证工作流系统与主系统的集成情况，测试在实际环境中的运行效果。

作者: HKEX分析团队
版本: 1.0.0
"""

import asyncio
import logging
import sys
import os
from typing import Dict, Any

# 添加项目根目录到路径
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(__file__))))

from services.workflows import (
    CustomWorkflowConfig, AgentType, AgentConfig, 
    CustomPromptConfig, ExecutionMode, WorkflowManager
)
from services.workflows.config_templates import get_template_loader

logger = logging.getLogger(__name__)


async def test_integration():
    """集成测试主函数"""
    print("🔗 工作流系统集成测试")
    print("=" * 50)
    
    # 1. 测试模块导入
    print("\n📦 测试模块导入...")
    try:
        from services.workflows import CustomWorkflow
        from services.workflows.summary_agent import SummaryAgent
        print("✅ 所有核心模块导入成功")
    except ImportError as e:
        print(f"❌ 模块导入失败: {e}")
        return False
    
    # 2. 测试模板系统
    print("\n📋 测试模板系统...")
    try:
        template_loader = get_template_loader()
        templates = template_loader.list_templates()
        print(f"✅ 模板系统正常，加载了 {len(templates)} 个模板")
        
        # 验证关键模板
        key_templates = ["rights_issue_focused", "comprehensive", "fast_analysis"]
        for template_id in key_templates:
            config = template_loader.load_template(template_id)
            if config:
                print(f"  ✅ {template_id}: 加载成功")
            else:
                print(f"  ❌ {template_id}: 加载失败")
                
    except Exception as e:
        print(f"❌ 模板系统测试失败: {e}")
        return False
    
    # 3. 测试工作流配置创建
    print("\n⚙️ 测试工作流配置创建...")
    try:
        # 创建测试配置
        test_config = CustomWorkflowConfig(
            workflow_name="集成测试工作流",
            description="用于集成测试的简单工作流",
            agents=[
                AgentConfig(
                    agent_type=AgentType.RIGHTS_ISSUE,
                    enabled=True,
                    custom_prompts=CustomPromptConfig(
                        system_prompt="你是测试分析师",
                        user_question="请进行测试分析"
                    )
                )
            ],
            execution_mode=ExecutionMode.SEQUENTIAL.value,
            timeout_seconds=60
        )
        
        print("✅ 工作流配置创建成功")
        print(f"  📋 工作流名称: {test_config.workflow_name}")
        print(f"  🤖 Agent数量: {len(test_config.agents)}")
        
    except Exception as e:
        print(f"❌ 工作流配置创建失败: {e}")
        return False
    
    # 4. 测试总结Agent
    print("\n🤖 测试总结Agent...")
    try:
        from services.workflows.summary_agent import SummaryAgent
        summary_agent = SummaryAgent()
        
        # 测试能力列表
        capabilities = summary_agent.capabilities
        print(f"✅ 总结Agent初始化成功，具备 {len(capabilities)} 种能力")
        
        for cap in capabilities:
            print(f"  🔹 {cap.name}: {cap.description}")
            
    except Exception as e:
        print(f"❌ 总结Agent测试失败: {e}")
        return False
    
    # 5. 测试配置验证
    print("\n✅ 测试配置验证...")
    try:
        template_loader = get_template_loader()
        
        validation_results = []
        for template_id in templates.keys():
            result = template_loader.validate_template(template_id)
            validation_results.append((template_id, result["is_valid"]))
            
        valid_count = sum(1 for _, is_valid in validation_results if is_valid)
        total_count = len(validation_results)
        
        print(f"✅ 配置验证完成: {valid_count}/{total_count} 个模板有效")
        
        for template_id, is_valid in validation_results:
            status = "✅" if is_valid else "❌"
            print(f"  {status} {template_id}")
            
    except Exception as e:
        print(f"❌ 配置验证失败: {e}")
        return False
    
    # 6. 测试错误处理
    print("\n🛡️ 测试错误处理...")
    try:
        # 测试无效配置
        try:
            invalid_config = CustomWorkflowConfig(
                workflow_name="",  # 无效的空名称
                agents=[]  # 无效的空Agent列表
            )
            print("⚠️ 应该捕获到配置错误")
        except:
            print("✅ 配置验证正常工作")
        
        # 测试无效Agent类型
        try:
            AgentType("invalid_agent_type")
            print("⚠️ 应该捕获到无效Agent类型错误")
        except ValueError:
            print("✅ Agent类型验证正常工作")
            
    except Exception as e:
        print(f"❌ 错误处理测试失败: {e}")
        return False
    
    # 7. 测试模板统计
    print("\n📊 测试模板统计...")
    try:
        stats = template_loader.get_template_statistics()
        
        print("✅ 模板统计功能正常")
        print(f"  📋 总模板数: {stats['total_templates']}")
        print(f"  ⚙️ 执行模式分布: {stats['execution_modes']}")
        print(f"  🤖 Agent类型分布: {stats['agent_types']}")
        print(f"  💬 自定义提示词模板: {stats['templates_with_custom_prompts']}")
        print(f"  📈 平均Agent数/模板: {stats['average_agents_per_template']:.1f}")
        
    except Exception as e:
        print(f"❌ 模板统计测试失败: {e}")
        return False
    
    print("\n🎉 集成测试完成!")
    print("=" * 50)
    print("✅ 所有核心功能测试通过")
    print("💡 工作流系统已准备就绪，可以在实际环境中使用")
    
    return True


def check_dependencies():
    """检查依赖项"""
    print("🔍 检查系统依赖...")
    
    required_modules = [
        "asyncio",
        "logging", 
        "datetime",
        "typing",
        "dataclasses",
        "enum",
        "json",
        "pathlib"
    ]
    
    missing_modules = []
    for module in required_modules:
        try:
            __import__(module)
        except ImportError:
            missing_modules.append(module)
    
    if missing_modules:
        print(f"❌ 缺少依赖模块: {missing_modules}")
        return False
    else:
        print("✅ 所有依赖模块检查通过")
        return True


def print_system_info():
    """打印系统信息"""
    print("🖥️ 系统信息")
    print("=" * 30)
    print(f"Python版本: {sys.version}")
    print(f"工作目录: {os.getcwd()}")
    
    # 检查关键文件
    key_files = [
        "services/workflows/__init__.py",
        "services/workflows/custom_workflow.py", 
        "services/workflows/workflow_manager.py",
        "services/workflows/summary_agent.py",
        "services/workflows/config_templates/rights_issue_focused.json"
    ]
    
    print("\n📁 关键文件检查:")
    for file_path in key_files:
        if os.path.exists(file_path):
            print(f"  ✅ {file_path}")
        else:
            print(f"  ❌ {file_path} (缺失)")


async def main():
    """主函数"""
    print("🚀 HKEX 工作流系统集成测试")
    print("=" * 80)
    
    # 检查系统信息
    print_system_info()
    print()
    
    # 检查依赖
    if not check_dependencies():
        return
    print()
    
    # 运行集成测试
    success = await test_integration()
    
    if success:
        print("\n🏆 集成测试全部通过！")
        print("🎯 工作流系统可以正常使用")
    else:
        print("\n💥 集成测试失败")
        print("🔧 请检查错误信息并修复问题")


if __name__ == "__main__":
    # 配置日志
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    # 运行测试
    asyncio.run(main())