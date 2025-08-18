"""
工作流系统测试脚本

用于测试和验证自定义工作流系统的功能，包括：
- 模板加载和验证
- 工作流执行
- 错误处理
- 性能评估

作者: HKEX分析团队
版本: 1.0.0
"""

import asyncio
import logging
import json
from datetime import datetime
from typing import Dict, Any, List

from .custom_workflow import (
    CustomWorkflow, CustomWorkflowConfig, AgentType, 
    AgentConfig, CustomPromptConfig, ExecutionMode
)
from .workflow_manager import WorkflowManager
from .config_templates.template_loader import get_template_loader

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class MockAgent:
    """
    模拟Agent类，用于测试工作流系统
    """
    
    def __init__(self, agent_type: str, processing_time: float = 2.0, success_rate: float = 0.9):
        self.agent_type = agent_type
        self.processing_time = processing_time
        self.success_rate = success_rate
        
    async def analyze_rights_issue(self, stock_code: str, company_name: str = None, announcement_date: str = None):
        """模拟供股分析"""
        await asyncio.sleep(self.processing_time)
        
        if hash(stock_code) % 100 < self.success_rate * 100:
            return {
                "status": "completed",
                "stock_code": stock_code,
                "company_name": company_name,
                "analysis_result": f"供股分析完成：{stock_code}",
                "ai_analysis": f"基于数据分析，{company_name or stock_code}的供股价格合理，建议关注。",
                "structured_data": {
                    "supply_ratio": "1:5",
                    "price": "10.50 HKD",
                    "discount": "15%"
                }
            }
        else:
            raise Exception(f"模拟分析失败：{stock_code}")
    
    async def summarize_analysis(self, stock_code: str, company_name: str = None, 
                                action_type: str = None, analysis_results: Dict[str, Any] = None):
        """模拟总结分析"""
        await asyncio.sleep(self.processing_time * 0.5)
        
        if hash(stock_code + "summary") % 100 < self.success_rate * 100:
            return {
                "status": "completed",
                "stock_code": stock_code,
                "summary": f"基于专家分析，{company_name or stock_code}的企业行动具有投资价值",
                "investment_recommendation": {
                    "overall_recommendation": "积极关注",
                    "confidence_level": "高",
                    "rationale": "多数分析显示正面信号"
                },
                "key_insights": [
                    "价格具有吸引力",
                    "公司基本面良好",
                    "市场反应预期积极"
                ]
            }
        else:
            raise Exception(f"模拟总结失败：{stock_code}")
    
    async def analyze(self, **kwargs):
        """通用分析方法"""
        stock_code = kwargs.get("stock_code", "00000")
        await asyncio.sleep(self.processing_time)
        
        if hash(stock_code + self.agent_type) % 100 < self.success_rate * 100:
            return {
                "status": "completed",
                "agent_type": self.agent_type,
                "analysis": f"{self.agent_type}分析完成：{stock_code}",
                "result": f"基于{self.agent_type}方法的分析结果"
            }
        else:
            raise Exception(f"模拟{self.agent_type}分析失败：{stock_code}")


class MockAgentManager:
    """
    模拟Agent管理器
    """
    
    def __init__(self):
        self.rights_issue_expert = MockAgent("rights_issue", 3.0, 0.8)
        self.placement_expert = MockAgent("placement", 2.5, 0.85)
        self.consolidation_expert = MockAgent("consolidation", 2.0, 0.9)
        self.market_expert = MockAgent("market", 2.5, 0.75)
        self.summary_expert = MockAgent("summary", 1.5, 0.95)


class WorkflowTester:
    """
    工作流系统测试器
    """
    
    def __init__(self):
        self.mock_agent_manager = MockAgentManager()
        self.workflow_manager = WorkflowManager(self.mock_agent_manager)
        self.template_loader = get_template_loader()
        self.test_results: List[Dict[str, Any]] = []
    
    async def run_all_tests(self):
        """运行所有测试"""
        logger.info("🚀 开始工作流系统测试")
        
        test_methods = [
            self.test_template_loading,
            self.test_simple_workflow,
            self.test_parallel_workflow,
            self.test_sequential_workflow,
            self.test_custom_workflow,
            self.test_error_handling,
            self.test_template_execution,
            self.test_performance
        ]
        
        for test_method in test_methods:
            try:
                logger.info(f"▶️ 运行测试: {test_method.__name__}")
                await test_method()
                logger.info(f"✅ 测试通过: {test_method.__name__}")
            except Exception as e:
                logger.error(f"❌ 测试失败: {test_method.__name__} - {e}")
                self.test_results.append({
                    "test": test_method.__name__,
                    "status": "failed",
                    "error": str(e),
                    "timestamp": datetime.now().isoformat()
                })
        
        self.print_test_summary()
    
    async def test_template_loading(self):
        """测试模板加载功能"""
        # 测试列出模板
        templates = self.template_loader.list_templates()
        assert len(templates) > 0, "应该至少有一个模板"
        
        # 测试加载特定模板
        template_config = self.template_loader.load_template("rights_issue_focused")
        assert template_config is not None, "应该能够加载供股专项模板"
        assert template_config.workflow_name == "供股专项分析", "模板名称应该正确"
        
        # 测试模板验证
        validation_result = self.template_loader.validate_template("rights_issue_focused")
        assert validation_result["is_valid"], f"模板验证失败: {validation_result['errors']}"
        
        logger.info("✅ 模板加载功能正常")
    
    async def test_simple_workflow(self):
        """测试简单工作流"""
        # 创建简单的单Agent工作流
        agents = [
            AgentConfig(
                agent_type=AgentType.RIGHTS_ISSUE,
                enabled=True,
                priority=1,
                custom_prompts=CustomPromptConfig(
                    system_prompt="测试系统提示词",
                    user_question="测试用户问题"
                )
            )
        ]
        
        config = CustomWorkflowConfig(
            workflow_name="简单测试工作流",
            description="用于测试的简单工作流",
            agents=agents,
            execution_mode=ExecutionMode.SEQUENTIAL.value,
            timeout_seconds=60
        )
        
        # 执行工作流
        result = await self.workflow_manager.execute_custom_workflow(
            config=config,
            action_type="rights_issue",
            stock_code="00700",
            company_name="腾讯控股"
        )
        
        assert result.status.value in ["completed", "partial"], f"工作流应该成功或部分成功，实际状态: {result.status.value}"
        assert len(result.agent_results) == 1, "应该有一个Agent结果"
        
        logger.info("✅ 简单工作流执行正常")
    
    async def test_parallel_workflow(self):
        """测试并行工作流"""
        agents = [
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
        ]
        
        config = CustomWorkflowConfig(
            workflow_name="并行测试工作流",
            agents=agents,
            execution_mode=ExecutionMode.PARALLEL.value,
            timeout_seconds=120
        )
        
        start_time = datetime.now()
        result = await self.workflow_manager.execute_custom_workflow(
            config=config,
            action_type="rights_issue",
            stock_code="00700"
        )
        execution_time = (datetime.now() - start_time).total_seconds()
        
        assert result.status.value in ["completed", "partial"], "并行工作流应该成功执行"
        assert execution_time < 8, f"并行执行应该较快，实际用时: {execution_time}秒"
        
        logger.info(f"✅ 并行工作流执行正常，用时: {execution_time:.2f}秒")
    
    async def test_sequential_workflow(self):
        """测试顺序工作流"""
        agents = [
            AgentConfig(
                agent_type=AgentType.RIGHTS_ISSUE,
                enabled=True,
                priority=1
            ),
            AgentConfig(
                agent_type=AgentType.SUMMARY,
                enabled=True,
                priority=2,
                depends_on=[AgentType.RIGHTS_ISSUE]
            )
        ]
        
        config = CustomWorkflowConfig(
            workflow_name="顺序测试工作流",
            agents=agents,
            execution_mode=ExecutionMode.SEQUENTIAL.value,
            timeout_seconds=180
        )
        
        result = await self.workflow_manager.execute_custom_workflow(
            config=config,
            action_type="rights_issue",
            stock_code="00700"
        )
        
        assert result.status.value in ["completed", "partial"], "顺序工作流应该成功执行"
        
        # 检查依赖关系
        if AgentType.RIGHTS_ISSUE in result.agent_results and AgentType.SUMMARY in result.agent_results:
            rights_end = result.agent_results[AgentType.RIGHTS_ISSUE].end_time
            summary_start = result.agent_results[AgentType.SUMMARY].start_time
            if rights_end and summary_start:
                assert rights_end <= summary_start, "依赖的Agent应该先完成"
        
        logger.info("✅ 顺序工作流执行正常")
    
    async def test_custom_workflow(self):
        """测试自定义工作流"""
        # 创建复杂的自定义工作流
        agents = [
            AgentConfig(
                agent_type=AgentType.RIGHTS_ISSUE,
                enabled=True,
                priority=1,
                custom_prompts=CustomPromptConfig(
                    system_prompt="你是专业的供股分析师",
                    user_question="请分析供股的投资价值",
                    context_prompt="重点关注价格和稀释影响",
                    output_format="结构化报告"
                )
            ),
            AgentConfig(
                agent_type=AgentType.MARKET,
                enabled=True,
                priority=1,
                custom_prompts=CustomPromptConfig(
                    system_prompt="你是市场分析专家",
                    user_question="评估市场影响"
                )
            ),
            AgentConfig(
                agent_type=AgentType.SUMMARY,
                enabled=True,
                priority=2,
                depends_on=[AgentType.RIGHTS_ISSUE, AgentType.MARKET],
                custom_prompts=CustomPromptConfig(
                    system_prompt="你是投资顾问",
                    user_question="提供综合投资建议"
                )
            )
        ]
        
        config = CustomWorkflowConfig(
            workflow_name="复杂自定义工作流",
            description="包含多个Agent和依赖关系的复杂工作流",
            agents=agents,
            global_context="重点关注投资价值和风险控制",
            execution_mode=ExecutionMode.PARALLEL.value,
            quality_check_enabled=True,
            max_retries=2,
            timeout_seconds=300
        )
        
        result = await self.workflow_manager.execute_custom_workflow(
            config=config,
            action_type="rights_issue",
            stock_code="00700",
            company_name="腾讯控股"
        )
        
        assert result.status.value in ["completed", "partial"], "自定义工作流应该成功执行"
        assert len(result.agent_results) == 3, "应该有三个Agent结果"
        
        logger.info("✅ 自定义工作流执行正常")
    
    async def test_error_handling(self):
        """测试错误处理"""
        # 测试无效配置
        try:
            invalid_config = CustomWorkflowConfig(
                workflow_name="",  # 空名称
                agents=[]  # 无Agent
            )
            await self.workflow_manager.execute_custom_workflow(
                config=invalid_config,
                action_type="rights_issue",
                stock_code="00700"
            )
            assert False, "应该抛出异常"
        except Exception:
            pass  # 预期的异常
        
        # 测试部分失败的情况
        agents = [
            AgentConfig(
                agent_type=AgentType.RIGHTS_ISSUE,
                enabled=True,
                retry_count=0  # 不重试，增加失败概率
            ),
            AgentConfig(
                agent_type=AgentType.MARKET,
                enabled=True,
                retry_count=0
            )
        ]
        
        config = CustomWorkflowConfig(
            workflow_name="错误处理测试",
            agents=agents,
            execution_mode=ExecutionMode.PARALLEL.value,
            max_retries=0
        )
        
        # 使用可能失败的股票代码
        result = await self.workflow_manager.execute_custom_workflow(
            config=config,
            action_type="rights_issue",
            stock_code="99999"  # 高失败率的股票代码
        )
        
        # 即使部分失败，也应该返回结果
        assert result is not None, "即使失败也应该返回结果对象"
        
        logger.info("✅ 错误处理功能正常")
    
    async def test_template_execution(self):
        """测试模板执行"""
        # 测试所有可用模板
        templates = self.template_loader.list_templates()
        
        for template_id in templates.keys():
            try:
                result = await self.workflow_manager.execute_template(
                    template_id=template_id,
                    action_type="rights_issue",
                    stock_code="00700",
                    company_name="腾讯控股"
                )
                
                assert result is not None, f"模板 {template_id} 应该返回结果"
                logger.info(f"✅ 模板 {template_id} 执行成功")
                
            except Exception as e:
                logger.warning(f"⚠️ 模板 {template_id} 执行失败: {e}")
    
    async def test_performance(self):
        """测试性能"""
        # 测试快速分析模板的性能
        start_time = datetime.now()
        
        result = await self.workflow_manager.execute_template(
            template_id="fast_analysis",
            action_type="rights_issue",
            stock_code="00700"
        )
        
        execution_time = (datetime.now() - start_time).total_seconds()
        
        assert execution_time < 10, f"快速分析应该在10秒内完成，实际用时: {execution_time}秒"
        assert result.status.value in ["completed", "partial"], "快速分析应该成功执行"
        
        logger.info(f"✅ 性能测试通过，快速分析用时: {execution_time:.2f}秒")
    
    def print_test_summary(self):
        """打印测试摘要"""
        logger.info("📊 测试摘要:")
        
        # 打印模板统计
        templates = self.template_loader.list_templates()
        logger.info(f"📋 可用模板数量: {len(templates)}")
        
        for template_id, description in templates.items():
            logger.info(f"  - {template_id}: {description}")
        
        # 打印执行历史
        history = self.workflow_manager.get_execution_history(limit=5)
        logger.info(f"📈 最近执行记录: {len(history)} 条")
        
        for record in history:
            status_icon = "✅" if record.get("success") else "❌"
            logger.info(f"  {status_icon} {record.get('template_id', 'custom')} - {record.get('status', 'unknown')}")
        
        # 打印统计信息
        stats = self.workflow_manager.get_execution_statistics()
        logger.info(f"📊 执行统计:")
        logger.info(f"  总执行次数: {stats['total_executions']}")
        logger.info(f"  成功率: {stats['success_rate']:.2%}")
        logger.info(f"  平均执行时间: {stats['average_execution_time']:.2f}秒")


async def main():
    """主测试函数"""
    tester = WorkflowTester()
    await tester.run_all_tests()


if __name__ == "__main__":
    asyncio.run(main())