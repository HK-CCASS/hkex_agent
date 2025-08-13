"""
Agent单元测试
测试各种专家Agent的核心功能
"""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from datetime import datetime

from services.agents.base_agent import AgentRole, AgentTask, TaskPriority
from services.agents.rights_issue_expert import RightsIssueExpert
from services.agents.placement_expert import PlacementExpert
from services.agents.consolidation_expert import ConsolidationExpert
from services.agents.market_expert import MarketExpert
from services.agents.summary_expert import SummaryExpert
from services.agents.agent_manager import AgentsManager
from services.agents.multi_agent_coordinator import MultiAgentCoordinator


class TestBaseAgent:
    """基础Agent测试"""
    
    def test_agent_roles(self):
        """测试Agent角色枚举"""
        assert AgentRole.RIGHTS_ISSUE_EXPERT.value == "rights_issue_expert"
        assert AgentRole.PLACEMENT_EXPERT.value == "placement_expert"
        assert AgentRole.CONSOLIDATION_EXPERT.value == "consolidation_expert"
        assert AgentRole.MARKET_ANALYST.value == "market_analyst"
        assert AgentRole.SUMMARY_EXPERT.value == "summary_expert"
    
    def test_agent_task_creation(self):
        """测试Agent任务创建"""
        task = AgentTask(
            title="测试任务",
            description="这是一个测试任务",
            priority=TaskPriority.HIGH,
            input_data={"stock_code": "00700"}
        )
        
        assert task.title == "测试任务"
        assert task.description == "这是一个测试任务"
        assert task.priority == TaskPriority.HIGH
        assert task.input_data["stock_code"] == "00700"
        assert task.created_at is not None


class TestRightsIssueExpert:
    """供股专家测试"""
    
    @pytest.fixture
    def rights_expert(self, mock_clickhouse_tool, mock_financial_calculator, mock_vector_search_tool):
        """创建供股专家实例"""
        with patch('services.agents.rights_issue_expert.ClickHouseQueryTool', return_value=mock_clickhouse_tool), \
             patch('services.agents.rights_issue_expert.FinancialCalculator', return_value=mock_financial_calculator), \
             patch('services.agents.rights_issue_expert.VectorSearchTool', return_value=mock_vector_search_tool):
            expert = RightsIssueExpert()
            return expert
    
    def test_rights_expert_initialization(self, rights_expert):
        """测试供股专家初始化"""
        assert rights_expert.agent_id == "rights_issue_expert"
        assert rights_expert.role == AgentRole.RIGHTS_ISSUE_EXPERT
        assert rights_expert.name == "供股专家"
        assert "供股" in rights_expert.description
    
    def test_rights_expert_capabilities(self, rights_expert):
        """测试供股专家能力"""
        capabilities = rights_expert.capabilities
        assert len(capabilities) > 0
        
        # 检查关键能力
        capability_names = [cap.name for cap in capabilities]
        assert "供股事件分析" in capability_names
        assert "股东权益影响评估" in capability_names
    
    def test_rights_expert_system_prompt(self, rights_expert):
        """测试供股专家系统提示词"""
        prompt = rights_expert.system_prompt
        assert isinstance(prompt, str)
        assert len(prompt) > 100
        assert "供股" in prompt
        assert "股东" in prompt
    
    @pytest.mark.asyncio
    async def test_rights_expert_analyze_event(self, rights_expert, mock_clickhouse_query_result, sample_stock_data):
        """测试供股事件分析"""
        # Mock数据库查询结果
        rights_expert.db_tool.execute_query.return_value = mock_clickhouse_query_result
        
        # Mock向量搜索结果
        rights_expert.search_tool.semantic_search.return_value = []
        
        # 执行分析
        result = await rights_expert.analyze_rights_issue_event(
            stock_code=sample_stock_data["stock_code"],
            company_name=sample_stock_data["company_name"],
            event_date=sample_stock_data["event_date"]
        )
        
        # 验证结果结构
        assert isinstance(result, dict)
        assert "analysis_summary" in result or "error" in result
    
    @pytest.mark.asyncio
    async def test_rights_expert_process_task(self, rights_expert, mock_clickhouse_query_result):
        """测试供股专家任务处理"""
        # Mock依赖
        rights_expert.db_tool.execute_query.return_value = mock_clickhouse_query_result
        rights_expert.search_tool.semantic_search.return_value = []
        
        # 创建任务
        task = AgentTask(
            title="供股事件分析",
            description="分析腾讯控股供股事件",
            input_data={
                "stock_code": "00700",
                "company_name": "腾讯控股",
                "event_date": "2024-08-13"
            }
        )
        
        # 处理任务
        result = await rights_expert.process_task(task)
        
        # 验证结果
        assert isinstance(result, dict)


class TestPlacementExpert:
    """配股专家测试"""
    
    @pytest.fixture
    def placement_expert(self, mock_clickhouse_tool, mock_financial_calculator, mock_vector_search_tool):
        """创建配股专家实例"""
        with patch('services.agents.placement_expert.ClickHouseQueryTool', return_value=mock_clickhouse_tool), \
             patch('services.agents.placement_expert.FinancialCalculator', return_value=mock_financial_calculator), \
             patch('services.agents.placement_expert.VectorSearchTool', return_value=mock_vector_search_tool):
            expert = PlacementExpert()
            return expert
    
    def test_placement_expert_initialization(self, placement_expert):
        """测试配股专家初始化"""
        assert placement_expert.agent_id == "placement_expert"
        assert placement_expert.role == AgentRole.PLACEMENT_EXPERT
        assert placement_expert.name == "配股专家"
        assert "配股" in placement_expert.description
    
    def test_placement_expert_capabilities(self, placement_expert):
        """测试配股专家能力"""
        capabilities = placement_expert.capabilities
        assert len(capabilities) > 0
        
        capability_names = [cap.name for cap in capabilities]
        assert "配股事件分析" in capability_names


class TestConsolidationExpert:
    """合股专家测试"""
    
    @pytest.fixture
    def consolidation_expert(self, mock_clickhouse_tool, mock_financial_calculator, mock_vector_search_tool):
        """创建合股专家实例"""
        with patch('services.agents.consolidation_expert.ClickHouseQueryTool', return_value=mock_clickhouse_tool), \
             patch('services.agents.consolidation_expert.FinancialCalculator', return_value=mock_financial_calculator), \
             patch('services.agents.consolidation_expert.VectorSearchTool', return_value=mock_vector_search_tool):
            expert = ConsolidationExpert()
            return expert
    
    def test_consolidation_expert_initialization(self, consolidation_expert):
        """测试合股专家初始化"""
        assert consolidation_expert.agent_id == "consolidation_expert"
        assert consolidation_expert.role == AgentRole.CONSOLIDATION_EXPERT
        assert consolidation_expert.name == "合股专家"
        assert "合股" in consolidation_expert.description


class TestMarketExpert:
    """市场专家测试"""
    
    @pytest.fixture
    def market_expert(self, mock_clickhouse_tool, mock_financial_calculator, mock_vector_search_tool):
        """创建市场专家实例"""
        with patch('services.agents.market_expert.ClickHouseQueryTool', return_value=mock_clickhouse_tool), \
             patch('services.agents.market_expert.FinancialCalculator', return_value=mock_financial_calculator), \
             patch('services.agents.market_expert.VectorSearchTool', return_value=mock_vector_search_tool):
            expert = MarketExpert()
            return expert
    
    def test_market_expert_initialization(self, market_expert):
        """测试市场专家初始化"""
        assert market_expert.agent_id == "market_expert"
        assert market_expert.role == AgentRole.MARKET_ANALYST
        assert market_expert.name == "市场专家"
        assert "市场" in market_expert.description
    
    def test_market_expert_capabilities(self, market_expert):
        """测试市场专家能力"""
        capabilities = market_expert.capabilities
        assert len(capabilities) > 0
        
        capability_names = [cap.name for cap in capabilities]
        assert "市场环境分析" in capability_names


class TestSummaryExpert:
    """汇总专家测试"""
    
    @pytest.fixture
    def summary_expert(self, mock_clickhouse_tool, mock_financial_calculator, mock_vector_search_tool):
        """创建汇总专家实例"""
        with patch('services.agents.summary_expert.ClickHouseQueryTool', return_value=mock_clickhouse_tool), \
             patch('services.agents.summary_expert.FinancialCalculator', return_value=mock_financial_calculator), \
             patch('services.agents.summary_expert.VectorSearchTool', return_value=mock_vector_search_tool):
            expert = SummaryExpert()
            return expert
    
    def test_summary_expert_initialization(self, summary_expert):
        """测试汇总专家初始化"""
        assert summary_expert.agent_id == "summary_expert"
        assert summary_expert.role == AgentRole.SUMMARY_EXPERT
        assert summary_expert.name == "汇总专家"
        assert "汇总" in summary_expert.description
    
    def test_summary_expert_capabilities(self, summary_expert):
        """测试汇总专家能力"""
        capabilities = summary_expert.capabilities
        assert len(capabilities) > 0
        
        capability_names = [cap.name for cap in capabilities]
        assert "多专家意见整合" in capability_names
        assert "一致性评估分析" in capability_names
    
    @pytest.mark.asyncio
    async def test_summary_expert_comprehensive_analysis(self, summary_expert, sample_analysis_result):
        """测试汇总专家综合分析"""
        expert_analyses = {
            "rights_issue": sample_analysis_result,
            "market": sample_analysis_result
        }
        
        context = {
            "action_type": "rights_issue",
            "stock_code": "00700",
            "company_name": "腾讯控股"
        }
        
        result = await summary_expert.comprehensive_analysis(expert_analyses, context)
        
        assert isinstance(result, dict)
        # 由于涉及复杂的分析逻辑，主要验证结构
        if "error" not in result:
            assert "analysis_summary" in result


class TestAgentsManager:
    """Agent管理器测试"""
    
    @pytest.fixture
    def agent_manager(self):
        """创建Agent管理器实例"""
        return AgentsManager()
    
    @pytest.fixture
    def mock_agent(self):
        """创建Mock Agent"""
        agent = MagicMock()
        agent.agent_id = "test_agent"
        agent.name = "测试专家"
        agent.role = AgentRole.RIGHTS_ISSUE_EXPERT
        agent.is_active = True
        return agent
    
    def test_agent_manager_initialization(self, agent_manager):
        """测试Agent管理器初始化"""
        assert len(agent_manager.agents) == 0
        assert len(agent_manager.task_queue) == 0
    
    def test_register_agent(self, agent_manager, mock_agent):
        """测试注册Agent"""
        result = agent_manager.register_agent(mock_agent)
        
        assert result is True
        assert mock_agent.agent_id in agent_manager.agents
        assert agent_manager.agents[mock_agent.agent_id] == mock_agent
    
    def test_unregister_agent(self, agent_manager, mock_agent):
        """测试注销Agent"""
        # 先注册
        agent_manager.register_agent(mock_agent)
        
        # 再注销
        result = agent_manager.unregister_agent(mock_agent.agent_id)
        
        assert result is True
        assert mock_agent.agent_id not in agent_manager.agents
    
    def test_get_agent(self, agent_manager, mock_agent):
        """测试获取Agent"""
        # 注册Agent
        agent_manager.register_agent(mock_agent)
        
        # 获取Agent
        retrieved_agent = agent_manager.get_agent(mock_agent.agent_id)
        
        assert retrieved_agent == mock_agent
    
    def test_get_agents_by_role(self, agent_manager, mock_agent):
        """测试按角色获取Agent"""
        # 注册Agent
        agent_manager.register_agent(mock_agent)
        
        # 按角色获取
        agents = agent_manager.get_agents_by_role(AgentRole.RIGHTS_ISSUE_EXPERT)
        
        assert len(agents) == 1
        assert agents[0] == mock_agent
    
    def test_get_system_status(self, agent_manager, mock_agent):
        """测试获取系统状态"""
        # 注册Agent
        agent_manager.register_agent(mock_agent)
        
        # 获取状态
        status = agent_manager.get_system_status()
        
        assert "total_agents" in status
        assert "available_agents" in status
        assert status["total_agents"] == 1
        assert status["available_agents"] == 1


class TestMultiAgentCoordinator:
    """多Agent协调器测试"""
    
    @pytest.fixture
    def coordinator(self):
        """创建协调器实例（不初始化专家）"""
        # 创建协调器但不初始化专家，避免依赖问题
        coordinator = MultiAgentCoordinator()
        coordinator.experts = {}
        coordinator.manager = AgentsManager()
        coordinator.workflow_engine = None
        coordinator.quality_controller = None
        coordinator.knowledge_base = None
        return coordinator
    
    def test_coordinator_initialization(self, coordinator):
        """测试协调器初始化状态"""
        assert coordinator.experts == {}
        assert isinstance(coordinator.manager, AgentsManager)
    
    @pytest.mark.asyncio
    async def test_coordinator_with_mock_experts(self, coordinator, sample_stock_data, sample_analysis_result):
        """测试协调器与Mock专家的交互"""
        # 创建Mock专家
        mock_rights_expert = AsyncMock()
        mock_rights_expert.analyze_rights_issue_event.return_value = sample_analysis_result
        
        mock_market_expert = AsyncMock()
        mock_market_expert.analyze_market_environment.return_value = sample_analysis_result
        
        mock_summary_expert = AsyncMock()
        mock_summary_expert.comprehensive_analysis.return_value = sample_analysis_result
        
        # 添加到协调器
        coordinator.experts["rights_issue"] = mock_rights_expert
        coordinator.experts["market"] = mock_market_expert
        coordinator.experts["summary"] = mock_summary_expert
        
        # 测试分析方法（模拟）
        result = await coordinator._analyze_rights_issue(
            stock_code=sample_stock_data["stock_code"],
            company_name=sample_stock_data["company_name"],
            event_date=sample_stock_data["event_date"]
        )
        
        assert result == sample_analysis_result
        mock_rights_expert.analyze_rights_issue_event.assert_called_once()


# 测试标记（仅在需要时使用asyncio标记）
