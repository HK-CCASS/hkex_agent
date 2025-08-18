"""
工作流系统演示脚本

展示如何使用自定义工作流系统进行企业行动分析，
包括预设模板使用和自定义工作流创建。

作者: HKEX分析团队
版本: 1.0.0
"""

import asyncio
import logging
import json
from datetime import datetime
from typing import Dict, Any

from .custom_workflow import (
    CustomWorkflowConfig, AgentType, AgentConfig, 
    CustomPromptConfig, ExecutionMode
)
from .workflow_manager import WorkflowManager
from .config_templates.template_loader import get_template_loader

# 配置日志
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


class WorkflowDemo:
    """
    工作流系统演示类
    """
    
    def __init__(self, agent_manager=None):
        """
        初始化演示类
        
        Args:
            agent_manager: Agent管理器，如果为None则需要在实际环境中初始化
        """
        self.agent_manager = agent_manager
        if agent_manager:
            self.workflow_manager = WorkflowManager(agent_manager)
        else:
            self.workflow_manager = None
        self.template_loader = get_template_loader()
    
    def demonstrate_template_features(self):
        """演示模板功能"""
        print("\n🎯 工作流模板系统演示")
        print("=" * 50)
        
        # 1. 列出所有模板
        print("\n📋 可用模板列表:")
        templates = self.template_loader.list_templates()
        for template_id, description in templates.items():
            print(f"  🔹 {template_id}: {description}")
        
        # 2. 展示模板详细信息
        print("\n📊 模板详细信息:")
        for template_id in ["rights_issue_focused", "comprehensive", "fast_analysis"]:
            info = self.template_loader.get_template_info(template_id)
            if info:
                print(f"\n  📝 {info['name']}:")
                print(f"     执行模式: {info['execution_mode']}")
                print(f"     Agent数量: {info['agents_count']}")
                print(f"     Agent类型: {', '.join(info['agent_types'])}")
                print(f"     超时时间: {info['timeout_seconds']}秒")
                print(f"     自定义提示词: {'是' if info['has_custom_prompts'] else '否'}")
        
        # 3. 模板验证
        print("\n✅ 模板验证结果:")
        for template_id in templates.keys():
            validation = self.template_loader.validate_template(template_id)
            status = "✅ 有效" if validation["is_valid"] else "❌ 无效"
            print(f"  {template_id}: {status}")
            if not validation["is_valid"]:
                for error in validation["errors"]:
                    print(f"    - {error}")
        
        # 4. 模板统计
        print("\n📈 模板统计信息:")
        stats = self.template_loader.get_template_statistics()
        print(f"  总模板数: {stats['total_templates']}")
        print(f"  执行模式分布: {stats['execution_modes']}")
        print(f"  Agent类型分布: {stats['agent_types']}")
        print(f"  自定义提示词模板数: {stats['templates_with_custom_prompts']}")
        print(f"  平均Agent数/模板: {stats['average_agents_per_template']:.1f}")
    
    def demonstrate_custom_workflow_creation(self):
        """演示自定义工作流创建"""
        print("\n🛠️ 自定义工作流创建演示")
        print("=" * 50)
        
        # 示例1: 简单的供股分析工作流
        print("\n📝 示例1: 简单供股分析工作流")
        simple_config = self._create_simple_workflow()
        self._print_workflow_config(simple_config)
        
        # 示例2: 复杂的多专家协同工作流
        print("\n📝 示例2: 复杂多专家协同工作流")
        complex_config = self._create_complex_workflow()
        self._print_workflow_config(complex_config)
        
        # 示例3: 自定义提示词工作流
        print("\n📝 示例3: 自定义提示词工作流")
        custom_prompt_config = self._create_custom_prompt_workflow()
        self._print_workflow_config(custom_prompt_config)
    
    def _create_simple_workflow(self) -> CustomWorkflowConfig:
        """创建简单工作流配置"""
        agents = [
            AgentConfig(
                agent_type=AgentType.RIGHTS_ISSUE,
                enabled=True,
                priority=1,
                custom_prompts=CustomPromptConfig(
                    system_prompt="你是专业的供股分析师",
                    user_question="请分析这次供股的基本情况和影响"
                )
            )
        ]
        
        return CustomWorkflowConfig(
            workflow_name="简单供股分析",
            description="针对供股事件的基础分析",
            agents=agents,
            execution_mode=ExecutionMode.SEQUENTIAL.value,
            timeout_seconds=180
        )
    
    def _create_complex_workflow(self) -> CustomWorkflowConfig:
        """创建复杂工作流配置"""
        agents = [
            AgentConfig(
                agent_type=AgentType.RIGHTS_ISSUE,
                enabled=True,
                priority=1,
                custom_prompts=CustomPromptConfig(
                    system_prompt="你是供股技术分析专家",
                    user_question="请进行详细的供股技术分析",
                    context_prompt="重点关注财务模型和定价机制"
                )
            ),
            AgentConfig(
                agent_type=AgentType.MARKET,
                enabled=True,
                priority=1,
                custom_prompts=CustomPromptConfig(
                    system_prompt="你是市场影响评估专家",
                    user_question="评估供股对股价和市场的影响",
                    context_prompt="结合历史案例和当前市场环境"
                )
            ),
            AgentConfig(
                agent_type=AgentType.SUMMARY,
                enabled=True,
                priority=2,
                depends_on=[AgentType.RIGHTS_ISSUE, AgentType.MARKET],
                custom_prompts=CustomPromptConfig(
                    system_prompt="你是投资策略专家",
                    user_question="基于技术和市场分析，提供投资建议",
                    context_prompt="整合多维度分析，给出明确的投资策略"
                )
            )
        ]
        
        return CustomWorkflowConfig(
            workflow_name="多专家协同供股分析",
            description="技术分析+市场分析+投资策略的综合工作流",
            agents=agents,
            global_context="本次分析采用多专家协同模式，确保分析的全面性和准确性",
            execution_mode=ExecutionMode.PARALLEL.value,
            quality_check_enabled=True,
            max_retries=2,
            timeout_seconds=450
        )
    
    def _create_custom_prompt_workflow(self) -> CustomWorkflowConfig:
        """创建自定义提示词工作流"""
        agents = [
            AgentConfig(
                agent_type=AgentType.RIGHTS_ISSUE,
                enabled=True,
                priority=1,
                custom_prompts=CustomPromptConfig(
                    system_prompt="""你是一位拥有15年港股经验的资深供股分析师。
你的分析以数据为基础，逻辑严密，特别擅长发现供股中的投资机会和风险点。
你的客户主要是机构投资者，因此需要提供专业级的分析深度。""",
                    user_question="""请从以下维度深入分析这次供股事件：
1. 定价合理性：供股价相对于市价的折让是否合理？
2. 稀释影响：对现有股东权益的具体影响程度？
3. 战略价值：募资用途是否符合公司长期战略？
4. 市场时机：当前市场环境下进行供股是否合适？
5. 风险评估：主要风险因素和缓解措施？""",
                    context_prompt="""请结合以下背景信息进行分析：
- 公司历史上的融资记录和表现
- 同行业类似供股案例的市场反应
- 当前宏观经济环境和市场流动性
- 公司基本面变化趋势""",
                    output_format="""请按以下结构输出专业分析报告：
【核心观点】(100字以内的关键结论)
【定价分析】(供股价格分析和合理性评估)
【稀释影响】(量化分析对股东权益的影响)
【战略评估】(募资用途和战略价值分析)
【风险评估】(主要风险因素识别和评估)
【投资建议】(明确的买入/持有/卖出建议及理由)"""
                )
            ),
            AgentConfig(
                agent_type=AgentType.SUMMARY,
                enabled=True,
                priority=2,
                depends_on=[AgentType.RIGHTS_ISSUE],
                custom_prompts=CustomPromptConfig(
                    system_prompt="""你是投资委员会的首席分析师，负责为机构投资者提供最终的投资决策建议。
你的建议必须清晰、可执行，并充分考虑风险管理要求。""",
                    user_question="""基于详细的供股分析，请为机构投资者提供投资决策建议：
1. 这次供股是否值得参与？
2. 最佳的参与策略是什么？
3. 需要重点关注哪些风险？
4. 退出时机如何把握？""",
                    context_prompt="""假设你正在向投资委员会汇报，需要考虑：
- 投资组合的整体配置要求
- 风险控制和合规要求
- 不同市场情况下的应对策略
- 流动性管理需求""",
                    output_format="""请提供以下格式的投资决策报告：
【投资建议】：明确的建议等级
【核心理由】：支持建议的3个主要理由
【参与策略】：具体的参与方式和仓位建议
【关键风险】：必须关注的主要风险点
【时间节点】：重要的决策和行动时机
【退出策略】：获利了结和止损的策略建议"""
                )
            )
        ]
        
        return CustomWorkflowConfig(
            workflow_name="机构级定制化供股分析",
            description="为机构投资者定制的高度专业化供股分析工作流",
            agents=agents,
            global_context="本分析专为机构投资者设计，重点关注投资决策的专业性、可操作性和风险控制",
            execution_mode=ExecutionMode.SEQUENTIAL.value,
            quality_check_enabled=True,
            max_retries=3,
            timeout_seconds=600
        )
    
    def _print_workflow_config(self, config: CustomWorkflowConfig):
        """打印工作流配置"""
        print(f"  📋 工作流名称: {config.workflow_name}")
        print(f"  📄 描述: {config.description}")
        print(f"  ⚙️ 执行模式: {config.execution_mode}")
        print(f"  ⏱️ 超时时间: {config.timeout_seconds}秒")
        print(f"  🔄 最大重试: {config.max_retries}")
        print(f"  ✅ 质量检查: {'启用' if config.quality_check_enabled else '禁用'}")
        
        if config.global_context:
            print(f"  🌐 全局上下文: {config.global_context[:100]}...")
        
        print(f"  🤖 配置的Agent ({len(config.agents)}个):")
        for i, agent in enumerate(config.agents, 1):
            deps = f" (依赖: {[dep.value for dep in agent.depends_on]})" if agent.depends_on else ""
            prompts = "有自定义提示词" if agent.custom_prompts.system_prompt else "无自定义提示词"
            print(f"    {i}. {agent.agent_type.value} - 优先级{agent.priority}{deps} - {prompts}")
    
    async def demonstrate_execution(self):
        """演示工作流执行"""
        if not self.workflow_manager:
            print("⚠️ 需要Agent管理器才能演示执行功能")
            return
        
        print("\n🚀 工作流执行演示")
        print("=" * 50)
        
        # 演示模板执行
        print("\n📋 使用预设模板执行分析:")
        try:
            result = await self.workflow_manager.execute_template(
                template_id="rights_issue_focused",
                action_type="rights_issue",
                stock_code="00700",
                company_name="腾讯控股"
            )
            
            print(f"✅ 执行成功: {result.workflow_config.workflow_name}")
            print(f"   状态: {result.status.value}")
            print(f"   Agent结果数: {len(result.agent_results)}")
            
        except Exception as e:
            print(f"❌ 执行失败: {e}")
        
        # 演示自定义工作流执行
        print("\n🛠️ 使用自定义工作流执行分析:")
        try:
            custom_config = self._create_simple_workflow()
            result = await self.workflow_manager.execute_custom_workflow(
                config=custom_config,
                action_type="rights_issue",
                stock_code="00700",
                company_name="腾讯控股"
            )
            
            print(f"✅ 执行成功: {result.workflow_config.workflow_name}")
            print(f"   状态: {result.status.value}")
            print(f"   执行时间: {result.quality_metrics.get('total_execution_time', 'N/A')}秒")
            
        except Exception as e:
            print(f"❌ 执行失败: {e}")
    
    def demonstrate_management_features(self):
        """演示管理功能"""
        if not self.workflow_manager:
            print("⚠️ 需要Agent管理器才能演示管理功能")
            return
        
        print("\n📊 工作流管理功能演示")
        print("=" * 50)
        
        # 执行历史
        print("\n📈 执行历史:")
        history = self.workflow_manager.get_execution_history(limit=5)
        if history:
            for record in history:
                status_icon = "✅" if record.get("success") else "❌"
                print(f"  {status_icon} {record.get('template_id', 'custom')} - {record.get('action_type')} - {record.get('stock_code')}")
        else:
            print("  暂无执行历史")
        
        # 统计信息
        print("\n📊 执行统计:")
        stats = self.workflow_manager.get_execution_statistics()
        print(f"  总执行次数: {stats['total_executions']}")
        print(f"  成功率: {stats['success_rate']:.2%}")
        print(f"  平均执行时间: {stats['average_execution_time']:.2f}秒")
        print(f"  最常用模板: {stats['most_used_templates']}")
    
    def demonstrate_advanced_features(self):
        """演示高级功能"""
        print("\n🔧 高级功能演示")
        print("=" * 50)
        
        # 错误处理和重试
        print("\n🔄 错误处理和重试机制:")
        print("  - 自动重试: Agent执行失败时自动重试")
        print("  - 依赖检查: 确保依赖Agent成功后再执行")
        print("  - 部分成功: 即使部分Agent失败也能获得结果")
        print("  - 超时保护: 防止Agent执行时间过长")
        
        # 质量控制
        print("\n✅ 质量控制机制:")
        print("  - 输入验证: 验证工作流配置的有效性")
        print("  - 执行监控: 实时监控Agent执行状态")
        print("  - 结果评估: 对分析结果进行质量评分")
        print("  - 一致性检查: 检查多Agent结果的一致性")
        
        # 性能优化
        print("\n⚡ 性能优化特性:")
        print("  - 并行执行: 无依赖Agent可并行执行")
        print("  - 智能调度: 根据优先级和依赖关系调度")
        print("  - 资源管理: 合理管理内存和计算资源")
        print("  - 缓存机制: 避免重复计算")
    
    def save_demo_configs(self):
        """保存演示配置"""
        print("\n💾 保存演示配置")
        print("=" * 50)
        
        # 保存示例配置到JSON文件
        configs = {
            "simple_workflow": self._create_simple_workflow(),
            "complex_workflow": self._create_complex_workflow(),
            "custom_prompt_workflow": self._create_custom_prompt_workflow()
        }
        
        for name, config in configs.items():
            try:
                # 转换为JSON可序列化的格式
                config_dict = {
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
                
                filename = f"demo_{name}.json"
                with open(filename, 'w', encoding='utf-8') as f:
                    json.dump(config_dict, f, ensure_ascii=False, indent=2)
                
                print(f"✅ 已保存: {filename}")
                
            except Exception as e:
                print(f"❌ 保存失败 {name}: {e}")
    
    def run_full_demo(self):
        """运行完整演示"""
        print("🎭 HKEX 工作流系统完整演示")
        print("=" * 80)
        print(f"演示时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        
        # 1. 模板功能演示
        self.demonstrate_template_features()
        
        # 2. 自定义工作流创建演示
        self.demonstrate_custom_workflow_creation()
        
        # 3. 高级功能演示
        self.demonstrate_advanced_features()
        
        # 4. 保存演示配置
        self.save_demo_configs()
        
        print("\n🎉 演示完成!")
        print("=" * 80)
        print("💡 使用提示:")
        print("  1. 查看生成的JSON文件了解配置格式")
        print("  2. 根据实际需求修改和扩展配置")
        print("  3. 在真实环境中测试工作流执行")
        print("  4. 监控执行历史和性能统计")


async def main():
    """主演示函数"""
    # 创建演示实例(不提供agent_manager，仅演示配置功能)
    demo = WorkflowDemo()
    
    # 运行演示
    demo.run_full_demo()
    
    # 如果有agent_manager，可以演示执行功能
    # demo.agent_manager = your_agent_manager
    # await demo.demonstrate_execution()
    # demo.demonstrate_management_features()


if __name__ == "__main__":
    asyncio.run(main())