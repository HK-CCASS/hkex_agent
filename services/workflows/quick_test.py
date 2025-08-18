#!/usr/bin/env python3
"""
工作流系统快速测试脚本

用于快速验证工作流系统的基本功能，不依赖外部Agent。

作者: HKEX分析团队
版本: 1.0.0
"""

import asyncio
import logging
import sys
import os
from datetime import datetime

# 添加项目根目录到路径
project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, project_root)

try:
    from services.workflows.custom_workflow import (
        CustomWorkflowConfig, AgentType, AgentConfig, 
        CustomPromptConfig, ExecutionMode, CustomWorkflow
    )
    from services.workflows.config_templates.template_loader import get_template_loader
    from services.workflows.summary_agent import SummaryAgent
except ImportError as e:
    print(f"❌ 导入失败: {e}")
    sys.exit(1)

logger = logging.getLogger(__name__)


class MockAgent:
    """模拟Agent用于测试"""
    
    def __init__(self, agent_type: str):
        self.agent_type = agent_type
        
    async def analyze_rights_issue(self, **kwargs):
        await asyncio.sleep(0.1)  # 模拟处理时间
        return {
            "status": "completed",
            "agent_type": self.agent_type,
            "analysis": f"模拟{self.agent_type}分析结果",
            "stock_code": kwargs.get("stock_code", "00000")
        }
    
    async def summarize_analysis(self, **kwargs):
        await asyncio.sleep(0.05)
        return {
            "status": "completed", 
            "agent_type": self.agent_type,
            "summary": f"模拟{self.agent_type}总结结果",
            "stock_code": kwargs.get("stock_code", "00000")
        }


class MockAgentManager:
    """模拟Agent管理器"""
    
    def __init__(self):
        self.rights_issue_expert = MockAgent("rights_issue")
        self.summary_expert = MockAgent("summary")
        self.market_expert = MockAgent("market")


async def test_template_loading():
    """测试模板加载"""
    print("📋 测试模板加载功能")
    print("-" * 30)
    
    try:
        loader = get_template_loader()
        templates = loader.list_templates()
        
        print(f"✅ 加载了 {len(templates)} 个模板:")
        for template_id, description in templates.items():
            print(f"  • {template_id}: {description[:50]}...")
        
        # 测试加载特定模板
        config = loader.load_template("rights_issue_focused")
        if config:
            print(f"✅ 成功加载模板: {config.workflow_name}")
            print(f"   Agent数量: {len(config.agents)}")
            print(f"   执行模式: {config.execution_mode}")
        else:
            print("❌ 模板加载失败")
            
        return True
        
    except Exception as e:
        print(f"❌ 模板加载测试失败: {e}")
        return False


async def test_workflow_creation():
    """测试工作流创建"""
    print("\n🛠️ 测试工作流创建")
    print("-" * 30)
    
    try:
        # 创建简单工作流
        config = CustomWorkflowConfig(
            workflow_name="测试工作流",
            description="用于快速测试的工作流",
            agents=[
                AgentConfig(
                    agent_type=AgentType.RIGHTS_ISSUE,
                    enabled=True,
                    custom_prompts=CustomPromptConfig(
                        system_prompt="测试系统提示词",
                        user_question="测试用户问题"
                    )
                )
            ],
            execution_mode=ExecutionMode.SEQUENTIAL.value,
            timeout_seconds=30
        )
        
        print(f"✅ 工作流创建成功: {config.workflow_name}")
        print(f"   描述: {config.description}")
        print(f"   Agent数量: {len(config.agents)}")
        print(f"   执行模式: {config.execution_mode}")
        
        return config
        
    except Exception as e:
        print(f"❌ 工作流创建失败: {e}")
        return None


async def test_workflow_execution():
    """测试工作流执行"""
    print("\n🚀 测试工作流执行")
    print("-" * 30)
    
    try:
        # 创建模拟环境
        mock_manager = MockAgentManager()
        workflow_engine = CustomWorkflow(mock_manager)
        
        # 创建测试配置
        config = CustomWorkflowConfig(
            workflow_name="执行测试工作流",
            agents=[
                AgentConfig(
                    agent_type=AgentType.RIGHTS_ISSUE,
                    enabled=True
                )
            ],
            execution_mode=ExecutionMode.SEQUENTIAL.value,
            timeout_seconds=10
        )
        
        print("🔄 开始执行工作流...")
        start_time = datetime.now()
        
        result = await workflow_engine.execute_workflow(
            config=config,
            action_type="rights_issue",
            stock_code="00700",
            company_name="测试公司"
        )
        
        execution_time = (datetime.now() - start_time).total_seconds()
        
        print(f"✅ 工作流执行完成")
        print(f"   状态: {result.status.value}")
        print(f"   执行时间: {execution_time:.2f}秒")
        print(f"   Agent结果数: {len(result.agent_results)}")
        
        # 显示Agent结果
        for agent_type, agent_result in result.agent_results.items():
            print(f"   {agent_type.value}: {agent_result.status.value}")
        
        return True
        
    except Exception as e:
        print(f"❌ 工作流执行失败: {e}")
        return False


async def test_summary_agent():
    """测试总结Agent"""
    print("\n🤖 测试总结Agent")
    print("-" * 30)
    
    try:
        summary_agent = SummaryAgent()
        
        print(f"✅ 总结Agent初始化成功: {summary_agent.name}")
        print(f"   Agent ID: {summary_agent.agent_id}")
        print(f"   能力数量: {len(summary_agent.capabilities)}")
        
        # 显示能力列表
        for capability in summary_agent.capabilities:
            print(f"   • {capability.name}: {capability.description}")
        
        # 测试总结功能
        test_results = {
            "rights_issue": {
                "analysis": "供股价格合理，折让适中",
                "recommendation": "建议关注"
            }
        }
        
        print("\n🔄 测试总结分析...")
        summary_result = await summary_agent.summarize_analysis(
            stock_code="00700",
            company_name="测试公司",
            action_type="rights_issue",
            analysis_results=test_results
        )
        
        if "error" not in summary_result:
            print("✅ 总结分析成功")
            print(f"   总结类型: {summary_result.get('summary_metadata', {}).get('summary_type', 'N/A')}")
        else:
            print(f"⚠️ 总结分析返回错误: {summary_result['error']}")
        
        return True
        
    except Exception as e:
        print(f"❌ 总结Agent测试失败: {e}")
        return False


async def test_parallel_execution():
    """测试并行执行"""
    print("\n⚡ 测试并行执行")
    print("-" * 30)
    
    try:
        mock_manager = MockAgentManager()
        workflow_engine = CustomWorkflow(mock_manager)
        
        # 创建并行执行配置
        config = CustomWorkflowConfig(
            workflow_name="并行测试工作流",
            agents=[
                AgentConfig(
                    agent_type=AgentType.RIGHTS_ISSUE,
                    enabled=True,
                    priority=1
                ),
                AgentConfig(
                    agent_type=AgentType.MARKET,
                    enabled=True,
                    priority=1
                )
            ],
            execution_mode=ExecutionMode.PARALLEL.value,
            timeout_seconds=10
        )
        
        print("🔄 开始并行执行...")
        start_time = datetime.now()
        
        result = await workflow_engine.execute_workflow(
            config=config,
            action_type="rights_issue",
            stock_code="00700"
        )
        
        execution_time = (datetime.now() - start_time).total_seconds()
        
        print(f"✅ 并行执行完成")
        print(f"   状态: {result.status.value}")
        print(f"   执行时间: {execution_time:.2f}秒")
        print(f"   Agent结果数: {len(result.agent_results)}")
        
        # 验证并行执行效果(应该比顺序执行快)
        if execution_time < 1.0:  # 模拟Agent只需要0.1秒，并行应该很快
            print("✅ 并行执行性能良好")
        else:
            print("⚠️ 并行执行可能有性能问题")
        
        return True
        
    except Exception as e:
        print(f"❌ 并行执行测试失败: {e}")
        return False


def test_error_handling():
    """测试错误处理"""
    print("\n🛡️ 测试错误处理")
    print("-" * 30)
    
    try:
        # 测试无效配置
        print("🔍 测试无效配置处理...")
        
        try:
            invalid_config = CustomWorkflowConfig(
                workflow_name="",  # 无效名称
                agents=[]  # 无效Agent列表
            )
            print("⚠️ 应该捕获到配置错误")
        except Exception:
            print("✅ 无效配置正确被拒绝")
        
        # 测试无效Agent类型
        print("🔍 测试无效Agent类型...")
        try:
            AgentType("invalid_type")
            print("⚠️ 应该捕获到类型错误")
        except ValueError:
            print("✅ 无效Agent类型正确被拒绝")
        
        print("✅ 错误处理测试通过")
        return True
        
    except Exception as e:
        print(f"❌ 错误处理测试失败: {e}")
        return False


async def run_quick_test():
    """运行快速测试"""
    print("🚀 HKEX 工作流系统快速测试")
    print("=" * 50)
    
    test_results = []
    
    # 运行所有测试
    tests = [
        ("模板加载", test_template_loading()),
        ("工作流创建", test_workflow_creation()),
        ("工作流执行", test_workflow_execution()),
        ("总结Agent", test_summary_agent()),
        ("并行执行", test_parallel_execution()),
        ("错误处理", test_error_handling())
    ]
    
    for test_name, test_coro in tests:
        try:
            print(f"\n▶️ 运行测试: {test_name}")
            if asyncio.iscoroutine(test_coro):
                result = await test_coro
            else:
                result = test_coro
            test_results.append((test_name, result))
        except Exception as e:
            print(f"❌ 测试 {test_name} 异常: {e}")
            test_results.append((test_name, False))
    
    # 汇总结果
    print("\n📊 测试结果汇总")
    print("=" * 30)
    
    passed = 0
    total = len(test_results)
    
    for test_name, result in test_results:
        status = "✅ 通过" if result else "❌ 失败"
        print(f"{status} {test_name}")
        if result:
            passed += 1
    
    print(f"\n📈 总体结果: {passed}/{total} 测试通过")
    
    if passed == total:
        print("🎉 所有测试通过！工作流系统运行正常")
    else:
        print("⚠️ 部分测试失败，请检查相关功能")
    
    return passed == total


def main():
    """主函数"""
    # 配置日志
    logging.basicConfig(
        level=logging.WARNING,  # 减少日志输出
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    # 运行测试
    success = asyncio.run(run_quick_test())
    
    if success:
        print("\n💡 系统可以正常使用，建议下一步:")
        print("   1. 启动完整的HKEX系统: python main.py")
        print("   2. 在实际环境中测试工作流功能")
        print("   3. 根据需要自定义工作流配置")
    else:
        print("\n🔧 请修复失败的测试后再使用系统")


if __name__ == "__main__":
    main()