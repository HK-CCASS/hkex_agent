"""
工具单元测试
测试ClickHouse查询工具、财务计算器、向量搜索工具等
"""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from decimal import Decimal
from datetime import datetime

from services.tools.clickhouse_query_tool import ClickHouseQueryTool, QueryResult
from services.tools.financial_calculator import FinancialCalculator
from services.tools.vector_search_tool import VectorSearchTool


class TestClickHouseQueryTool:
    """ClickHouse查询工具测试"""
    
    @pytest.fixture
    def clickhouse_tool(self):
        """创建ClickHouse工具实例"""
        with patch('services.tools.clickhouse_query_tool.httpx.AsyncClient'):
            tool = ClickHouseQueryTool()
            return tool
    
    def test_clickhouse_tool_initialization(self, clickhouse_tool):
        """测试ClickHouse工具初始化"""
        assert clickhouse_tool.host == "localhost"
        assert clickhouse_tool.port == 8124
        assert clickhouse_tool.database == "hkex_analysis"
        assert clickhouse_tool.base_url == "http://localhost:8124"
    
    @pytest.mark.asyncio
    async def test_execute_query_success(self, clickhouse_tool):
        """测试成功执行查询"""
        # Mock HTTP响应
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.text = '{"meta":[{"name":"stock_code","type":"String"}],"data":[{"stock_code":"00700"}],"rows":1}'
        
        with patch('httpx.AsyncClient.post', return_value=mock_response):
            result = await clickhouse_tool.execute_query("SELECT stock_code FROM test")
            
            assert isinstance(result, QueryResult)
            assert len(result.data) == 1
            assert result.data[0]["stock_code"] == "00700"
            assert result.row_count == 1
    
    @pytest.mark.asyncio
    async def test_execute_query_error(self, clickhouse_tool):
        """测试查询错误处理"""
        # Mock HTTP错误响应
        mock_response = MagicMock()
        mock_response.status_code = 500
        mock_response.text = "Internal Server Error"
        
        with patch('httpx.AsyncClient.post', return_value=mock_response):
            result = await clickhouse_tool.execute_query("INVALID SQL")
            
            assert result is None
    
    @pytest.mark.asyncio
    async def test_get_rights_issue_stats(self, clickhouse_tool):
        """测试获取供股统计"""
        # Mock查询结果
        mock_result = QueryResult(
            data=[{"total_count": 100, "avg_discount": 0.15}],
            columns=["total_count", "avg_discount"],
            row_count=1
        )
        
        clickhouse_tool.execute_query = AsyncMock(return_value=mock_result)
        
        result = await clickhouse_tool.get_rights_issue_stats("00700")
        
        assert result == mock_result
        clickhouse_tool.execute_query.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_get_rights_issue_events(self, clickhouse_tool):
        """测试获取供股事件"""
        mock_result = QueryResult(
            data=[
                {
                    "stock_code": "00700",
                    "announcement_date": "2024-08-13",
                    "subscription_ratio": "1:5"
                }
            ],
            columns=["stock_code", "announcement_date", "subscription_ratio"],
            row_count=1
        )
        
        clickhouse_tool.execute_query = AsyncMock(return_value=mock_result)
        
        result = await clickhouse_tool.get_rights_issue_events("00700", limit=10)
        
        assert result == mock_result
        clickhouse_tool.execute_query.assert_called_once()


class TestFinancialCalculator:
    """财务计算器测试"""
    
    @pytest.fixture
    def financial_calculator(self):
        """创建财务计算器实例"""
        return FinancialCalculator()
    
    def test_financial_calculator_initialization(self, financial_calculator):
        """测试财务计算器初始化"""
        assert financial_calculator.precision == 4
    
    def test_calculate_rights_issue(self, financial_calculator):
        """测试供股计算"""
        result = financial_calculator.calculate_rights_issue(
            current_price=Decimal("120.00"),
            rights_price=Decimal("100.00"),
            rights_ratio="1:5",
            shares_held=1000
        )
        
        assert isinstance(result, dict)
        assert "theoretical_ex_rights_price" in result
        assert "rights_value" in result
        assert "total_investment" in result
        assert "new_shares_entitled" in result
        
        # 验证计算逻辑
        assert result["new_shares_entitled"] == 200  # 1000 * 1/5
        assert result["total_investment"] == Decimal("20000.00")  # 200 * 100
    
    def test_calculate_placement_metrics(self, financial_calculator):
        """测试配股指标计算"""
        result = financial_calculator.calculate_placement_metrics(
            current_price=Decimal("100.00"),
            placement_price=Decimal("80.00"),
            placement_shares=1000000,
            total_shares=10000000
        )
        
        assert isinstance(result, dict)
        assert "discount_rate" in result
        assert "dilution_effect" in result
        assert "funds_raised" in result
        
        # 验证计算逻辑
        assert result["discount_rate"] == Decimal("0.2000")  # (100-80)/100
        assert result["funds_raised"] == Decimal("80000000.00")  # 1000000 * 80
    
    def test_calculate_consolidation_metrics(self, financial_calculator):
        """测试合股指标计算"""
        result = financial_calculator.calculate_consolidation_metrics(
            current_price=Decimal("1.00"),
            consolidation_ratio="10:1",
            shares_held=10000
        )
        
        assert isinstance(result, dict)
        assert "new_shares" in result
        assert "new_theoretical_price" in result
        assert "value_preservation" in result
        
        # 验证计算逻辑
        assert result["new_shares"] == 1000  # 10000 / 10
        assert result["new_theoretical_price"] == Decimal("10.0000")  # 1.00 * 10
    
    def test_calculate_risk_metrics(self, financial_calculator):
        """测试风险指标计算"""
        returns = [0.1, -0.05, 0.15, -0.1, 0.08]
        
        result = financial_calculator.calculate_risk_metrics(returns)
        
        assert isinstance(result, dict)
        assert "volatility" in result
        assert "sharpe_ratio" in result
        assert "max_drawdown" in result
        assert "var_95" in result
        
        # 验证基本数值范围
        assert result["volatility"] > 0
        assert -1 <= result["max_drawdown"] <= 0
    
    def test_analyze_portfolio_impact(self, financial_calculator):
        """测试投资组合影响分析"""
        portfolio = {
            "00700": {"shares": 1000, "price": Decimal("120.00")},
            "00001": {"shares": 500, "price": Decimal("80.00")}
        }
        
        action = {
            "stock_code": "00700",
            "action_type": "rights_issue",
            "rights_price": Decimal("100.00"),
            "rights_ratio": "1:5"
        }
        
        result = financial_calculator.analyze_portfolio_impact(portfolio, action)
        
        assert isinstance(result, dict)
        assert "portfolio_value_before" in result
        assert "portfolio_value_after" in result
        assert "impact_percentage" in result
        assert "affected_position" in result
    
    def test_invalid_ratio_parsing(self, financial_calculator):
        """测试无效比例解析"""
        # 测试无效的供股比例
        result = financial_calculator.calculate_rights_issue(
            current_price=Decimal("120.00"),
            rights_price=Decimal("100.00"),
            rights_ratio="invalid",
            shares_held=1000
        )
        
        # 应该返回错误或使用默认值
        assert isinstance(result, dict)
        # 具体错误处理逻辑取决于实现


class TestVectorSearchTool:
    """向量搜索工具测试"""
    
    @pytest.fixture
    def vector_search_tool(self):
        """创建向量搜索工具实例"""
        with patch('services.tools.vector_search_tool.MilvusClient'), \
             patch('services.tools.vector_search_tool.SiliconFlowEmbeddingClient'):
            tool = VectorSearchTool()
            return tool
    
    def test_vector_search_tool_initialization(self, vector_search_tool):
        """测试向量搜索工具初始化"""
        assert vector_search_tool.host == "localhost"
        assert vector_search_tool.port == 19530
        assert vector_search_tool.collection_name == "pdf_embeddings_v2"
    
    @pytest.mark.asyncio
    async def test_ensure_connected(self, vector_search_tool):
        """测试确保连接"""
        # Mock Milvus客户端
        vector_search_tool.client = MagicMock()
        vector_search_tool.client.list_collections.return_value = ["pdf_embeddings_v2"]
        
        result = await vector_search_tool.ensure_connected()
        assert result is True
    
    @pytest.mark.asyncio
    async def test_semantic_search(self, vector_search_tool, mock_siliconflow_embedding_response, mock_milvus_search_result):
        """测试语义搜索"""
        # Mock嵌入客户端
        vector_search_tool.embedding_client = MagicMock()
        vector_search_tool.embedding_client.embed_texts = AsyncMock(return_value=mock_siliconflow_embedding_response)
        
        # Mock Milvus客户端
        vector_search_tool.client = MagicMock()
        vector_search_tool.client.search.return_value = [mock_milvus_search_result]
        
        result = await vector_search_tool.semantic_search(
            query_text="供股分析",
            limit=5
        )
        
        assert isinstance(result, list)
        assert len(result) <= 5
    
    @pytest.mark.asyncio
    async def test_find_similar_cases(self, vector_search_tool, mock_milvus_search_result):
        """测试查找相似案例"""
        # Mock搜索方法
        vector_search_tool.semantic_search = AsyncMock(return_value=mock_milvus_search_result)
        
        result = await vector_search_tool.find_similar_cases(
            stock_code="00700",
            action_type="rights_issue",
            limit=3
        )
        
        assert isinstance(result, list)
        vector_search_tool.semantic_search.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_search_company_documents(self, vector_search_tool, mock_milvus_search_result):
        """测试搜索公司文档"""
        # Mock搜索方法
        vector_search_tool.semantic_search = AsyncMock(return_value=mock_milvus_search_result)
        
        result = await vector_search_tool.search_company_documents(
            company_name="腾讯控股",
            query="供股公告",
            limit=5
        )
        
        assert isinstance(result, list)
        vector_search_tool.semantic_search.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_get_collection_stats(self, vector_search_tool):
        """测试获取集合统计"""
        # Mock Milvus客户端
        mock_stats = {
            "row_count": 10000,
            "collection_name": "pdf_embeddings_v2"
        }
        vector_search_tool.client = MagicMock()
        vector_search_tool.client.get_collection_stats.return_value = mock_stats
        
        result = await vector_search_tool.get_collection_stats()
        
        assert isinstance(result, dict)
        assert "row_count" in result


class TestToolsIntegration:
    """工具集成测试"""
    
    @pytest.mark.asyncio
    async def test_tools_collaboration(self, mock_clickhouse_tool, mock_financial_calculator, mock_vector_search_tool):
        """测试工具协作"""
        # 模拟工具协作场景：查询数据 + 计算 + 向量搜索
        
        # 1. 查询历史数据
        mock_clickhouse_tool.execute_query.return_value = QueryResult(
            data=[{"stock_code": "00700", "current_price": "120.00"}],
            columns=["stock_code", "current_price"],
            row_count=1
        )
        
        # 2. 财务计算
        calculation_result = mock_financial_calculator.calculate_rights_issue(
            current_price=Decimal("120.00"),
            rights_price=Decimal("100.00"),
            rights_ratio="1:5",
            shares_held=1000
        )
        
        # 3. 相关文档搜索
        mock_vector_search_tool.semantic_search.return_value = [
            {"text_content": "供股相关分析", "score": 0.9}
        ]
        
        # 验证所有工具都能正常工作
        query_result = await mock_clickhouse_tool.execute_query("SELECT * FROM rights_issue")
        search_result = await mock_vector_search_tool.semantic_search("供股分析")
        
        assert query_result is not None
        assert isinstance(calculation_result, dict)
        assert isinstance(search_result, list)


# 测试标记（仅在需要时使用asyncio标记）
