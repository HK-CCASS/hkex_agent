"""
工作流系统使用示例

展示如何在实际项目中使用自定义工作流系统。

作者: HKEX分析团队
版本: 1.0.0
"""

import asyncio
import logging

from .custom_workflow import (CustomWorkflowConfig, AgentType, AgentConfig, CustomPromptConfig, ExecutionMode)
from .workflow_manager import WorkflowManager

logger = logging.getLogger(__name__)


async def example_template_usage(agent_manager):
    """示例：使用预设模板进行分析"""
    print("📋 使用预设模板进行分析")
    print("-" * 30)

    # 初始化工作流管理器
    workflow_manager = WorkflowManager(agent_manager)

    # 使用供股专项分析模板
    result = await workflow_manager.execute_template(template_id="rights_issue_focused", action_type="rights_issue",
        stock_code="00200.hk", company_name="新濠國際發展", global_context="重点关注供股价格的合理性和对现有股东的影响")

    print(f"✅ 分析完成: {result.workflow_config.workflow_name}")
    print(f"   状态: {result.status.value}")
    print(f"   成功Agent数: {len(result.get_successful_agents())}")

    return result


async def example_custom_workflow(agent_manager):
    """示例：创建和执行自定义工作流"""
    print("\n🛠️ 创建和执行自定义工作流")
    print("-" * 30)

    # 创建自定义工作流配置
    agents = [AgentConfig(agent_type=AgentType.RIGHTS_ISSUE, enabled=True, priority=1,
        custom_prompts=CustomPromptConfig(system_prompt="你是专业的港股供股分析师，拥有丰富的分析经验",
            user_question="请详细分析这次供股事件，重点关注投资价值和风险",
            context_prompt="请结合公司基本面、行业背景和市场环境进行分析",
            output_format="结构化的分析报告，包含明确的投资建议")),
        AgentConfig(agent_type=AgentType.SUMMARY, enabled=True, priority=2, depends_on=[AgentType.RIGHTS_ISSUE],
            custom_prompts=CustomPromptConfig(system_prompt="你是资深投资顾问，为客户提供专业的投资建议",
                user_question="基于详细分析，为投资者提供明确的投资建议和风险提示",
                output_format="简洁明确的投资建议，包含操作建议和注意事项"))]

    config = CustomWorkflowConfig(workflow_name="定制化供股投资分析",
        description="为特定投资者需求定制的供股分析工作流", agents=agents,
        global_context="本次分析专为价值投资者设计，重点关注长期投资价值", execution_mode=ExecutionMode.SEQUENTIAL.value,
        quality_check_enabled=True, max_retries=2, timeout_seconds=300)

    # 执行自定义工作流
    workflow_manager = WorkflowManager(agent_manager)
    result = await workflow_manager.execute_custom_workflow(config=config, action_type="rights_issue",
        stock_code="00200.hk", company_name="新濠國際發展")

    print(f"✅ 自定义工作流完成: {result.workflow_config.workflow_name}")
    print(f"   状态: {result.status.value}")
    print(f"   执行时间: {result.quality_metrics.get('total_execution_time', 'N/A')}秒")

    return result


async def example_batch_analysis(agent_manager):
    """示例：批量分析多个股票"""
    print("\n📊 批量分析示例")
    print("-" * 30)

    workflow_manager = WorkflowManager(agent_manager)

    # 批量分析配置
    stocks = [{"stock_code": "00200.hk", "company_name": "新濠國際發展"}, {"stock_code": "00745", "company_name": "中國國家文化產業"},
        {"stock_code": "00339", "company_name": "中國科創產業投資"}]

    results = []
    for stock_info in stocks:
        try:
            result = await workflow_manager.execute_template(template_id="fast_analysis", action_type="rights_issue",
                stock_code=stock_info["stock_code"], company_name=stock_info["company_name"])
            results.append({"stock_code": stock_info["stock_code"], "company_name": stock_info["company_name"],
                "status": result.status.value, "success": result.status.value == "completed"})
            print(f"  ✅ {stock_info['company_name']} ({stock_info['stock_code']}): {result.status.value}")
        except Exception as e:
            results.append(
                {"stock_code": stock_info["stock_code"], "company_name": stock_info["company_name"], "status": "error",
                    "success": False, "error": str(e)})
            print(f"  ❌ {stock_info['company_name']} ({stock_info['stock_code']}): 失败")

    success_count = sum(1 for r in results if r["success"])
    print(f"\n📈 批量分析完成: {success_count}/{len(results)} 成功")

    return results


async def example_monitoring_and_statistics(agent_manager):
    """示例：监控和统计功能"""
    print("\n📊 监控和统计示例")
    print("-" * 30)

    workflow_manager = WorkflowManager(agent_manager)

    # 获取执行历史
    history = workflow_manager.get_execution_history(limit=10)
    print(f"📈 最近执行记录: {len(history)} 条")

    for record in history[-3:]:  # 显示最近3条
        status_icon = "✅" if record.get("success") else "❌"
        print(f"  {status_icon} {record.get('template_id', 'custom')} - {record.get('stock_code', 'N/A')}")

    # 获取统计信息
    stats = workflow_manager.get_execution_statistics()
    print(f"\n📊 执行统计:")
    print(f"  总执行次数: {stats['total_executions']}")
    print(f"  成功率: {stats['success_rate']:.1%}")
    print(f"  平均执行时间: {stats['average_execution_time']:.2f}秒")

    if stats['most_used_templates']:
        print(f"  最常用模板: {list(stats['most_used_templates'].keys())[:3]}")


def example_error_handling():
    """示例：错误处理和最佳实践"""
    print("\n🛡️ 错误处理和最佳实践")
    print("-" * 30)

    print("💡 最佳实践建议:")
    print("  1. 使用合适的超时设置")
    print("  2. 启用质量检查和重试机制")
    print("  3. 为自定义提示词提供清晰的上下文")
    print("  4. 监控执行历史和性能指标")
    print("  5. 合理设置Agent依赖关系")

    print("\n🔧 常见问题和解决方案:")
    print("  • Agent执行超时 → 增加timeout配置或简化任务")
    print("  • 依赖关系错误 → 检查Agent依赖配置")
    print("  • 模板加载失败 → 验证JSON格式和Agent类型")
    print("  • 质量分数低 → 优化提示词和输入数据")


async def main():
    """主示例函数"""
    print("🎯 HKEX 工作流系统使用示例")
    print("=" * 50)

    # 注意：这里需要真实的agent_manager实例
    # 在实际使用中，应该从MultiAgentCoordinator获取
    print("⚠️ 注意：本示例需要真实的agent_manager实例")
    print("   请参考main.py中的MultiAgentCoordinator使用方式")

    # 示例代码结构
    print("\n📝 示例代码结构:")
    print("""
# 1. 初始化系统
from services.agents.multi_agent_coordinator import MultiAgentCoordinator
coordinator = MultiAgentCoordinator()
await coordinator.initialize()

# 2. 使用工作流
from services.workflows import WorkflowManager
workflow_manager = WorkflowManager(coordinator.manager)

# 3. 执行预设模板
result = await workflow_manager.execute_template(
    template_id="rights_issue_focused",
    action_type="rights_issue",
    stock_code="00200.hk"
)

# 4. 创建自定义工作流
config = CustomWorkflowConfig(...)
result = await workflow_manager.execute_custom_workflow(config, ...)
""")

    # 显示错误处理示例
    example_error_handling()

    print("\n🔗 相关文件:")
    print("  📋 模板文件: services/workflows/config_templates/*.json")
    print("  📖 详细文档: services/workflows/README.md")
    print("  🧪 测试示例: services/workflows/test_workflow.py")
    print("  🎭 完整演示: services/workflows/demo_workflow.py")


if __name__ == "__main__":
    # 配置日志
    logging.basicConfig(level=logging.INFO)

    # 运行示例
    asyncio.run(main())
