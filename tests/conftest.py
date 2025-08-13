"""
pytest配置文件
定义测试共享的fixtures和配置
"""

import pytest
import asyncio
import os
import sys
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock
from typing import Dict, Any

# 添加项目根目录到 Python 路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

# 测试配置
TEST_CONFIG = {
    "clickhouse_host": "localhost",
    "clickhouse_port": 8124,
    "milvus_host": "localhost", 
    "milvus_port": 19530,
    "redis_host": "localhost",
    "redis_port": 6379,
    "siliconflow_api_key": "test_key",
    "siliconflow_api_base": "https://api.siliconflow.cn/v1"
}


@pytest.fixture(scope="session")
def event_loop():
    """创建事件循环用于异步测试"""
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


@pytest.fixture
def mock_config():
    """Mock配置对象"""
    config = MagicMock()
    config.clickhouse_host = TEST_CONFIG["clickhouse_host"]
    config.clickhouse_port = TEST_CONFIG["clickhouse_port"]
    config.milvus_host = TEST_CONFIG["milvus_host"]
    config.milvus_port = TEST_CONFIG["milvus_port"]
    config.redis_host = TEST_CONFIG["redis_host"]
    config.redis_port = TEST_CONFIG["redis_port"]
    config.siliconflow_api_key = TEST_CONFIG["siliconflow_api_key"]
    config.siliconflow_api_base = TEST_CONFIG["siliconflow_api_base"]
    return config


@pytest.fixture
def sample_stock_data():
    """样本股票数据"""
    return {
        "stock_code": "00700",
        "company_name": "腾讯控股",
        "action_type": "rights_issue",
        "event_date": "2024-08-13",
        "subscription_ratio": "1:5",
        "subscription_price": "100.00"
    }


@pytest.fixture
def sample_analysis_result():
    """样本分析结果"""
    return {
        "analysis_summary": {
            "stock_code": "00700",
            "company_name": "腾讯控股",
            "analysis_time": "2024-08-13T10:00:00",
            "confidence_score": 0.8
        },
        "investment_recommendation": {
            "overall_recommendation": "推荐",
            "confidence": 0.8,
            "risk_level": "中等"
        },
        "risk_assessment": {
            "risk_level": "中等",
            "risk_factors": ["市场波动", "流动性风险"]
        },
        "financial_metrics": {
            "expected_return": 0.15,
            "risk_score": 0.3
        }
    }


@pytest.fixture
def mock_clickhouse_query_result():
    """Mock ClickHouse查询结果"""
    from services.tools.clickhouse_query_tool import QueryResult
    return QueryResult(
        data=[
            {
                "stock_code": "00700",
                "company_name": "腾讯控股",
                "announcement_date": "2024-08-13",
                "subscription_ratio": "1:5"
            }
        ],
        columns=["stock_code", "company_name", "announcement_date", "subscription_ratio"],
        row_count=1
    )


@pytest.fixture
def mock_siliconflow_embedding_response():
    """Mock SiliconFlow嵌入响应"""
    from services.embeddings.siliconflow_client import EmbeddingResponse
    return EmbeddingResponse(
        embeddings=[[0.1, 0.2, 0.3] * 1365]  # 4096维向量
    )


@pytest.fixture
def mock_siliconflow_chat_response():
    """Mock SiliconFlow聊天响应"""
    from services.llm.siliconflow_chat import ChatResponse
    return ChatResponse(
        content="这是一个测试分析结果，建议投资者谨慎考虑。",
        usage={
            "prompt_tokens": 100,
            "completion_tokens": 50,
            "total_tokens": 150
        }
    )


@pytest.fixture
def mock_milvus_search_result():
    """Mock Milvus搜索结果"""
    return [
        {
            "id": "1",
            "score": 0.9,
            "text_content": "腾讯控股供股公告内容...",
            "metadata": {
                "stock_code": "00700",
                "document_type": "供股",
                "announcement_date": "2024-08-13"
            }
        },
        {
            "id": "2", 
            "score": 0.8,
            "text_content": "供股相关市场分析...",
            "metadata": {
                "stock_code": "00700",
                "document_type": "市场分析",
                "announcement_date": "2024-08-12"
            }
        }
    ]


@pytest.fixture
async def mock_clickhouse_tool():
    """Mock ClickHouse工具"""
    from services.tools.clickhouse_query_tool import ClickHouseQueryTool
    tool = ClickHouseQueryTool()
    tool.execute_query = AsyncMock()
    return tool


@pytest.fixture
async def mock_vector_search_tool():
    """Mock向量搜索工具"""
    from services.tools.vector_search_tool import VectorSearchTool
    tool = VectorSearchTool()
    tool.semantic_search = AsyncMock()
    tool.ensure_connected = AsyncMock()
    return tool


@pytest.fixture
def mock_financial_calculator():
    """Mock财务计算器"""
    from services.tools.financial_calculator import FinancialCalculator
    tool = FinancialCalculator()
    return tool


@pytest.fixture
async def mock_siliconflow_llm_client():
    """Mock SiliconFlow LLM客户端"""
    from services.llm.siliconflow_chat import SiliconFlowChatClient
    client = SiliconFlowChatClient()
    client.chat = AsyncMock()
    return client


@pytest.fixture
async def mock_siliconflow_embedding_client():
    """Mock SiliconFlow嵌入客户端"""
    from services.embeddings.siliconflow_client import SiliconFlowEmbeddingClient
    client = SiliconFlowEmbeddingClient()
    client.embed_texts = AsyncMock()
    return client


@pytest.fixture
def sample_pdf_content():
    """样本PDF内容"""
    return [
        {
            "chunk_id": "chunk_1",
            "text_content": "腾讯控股有限公司（「本公司」）董事会（「董事会」）宣布，本公司建议按每持有五(5)股现有股份获发一(1)股供股股份的基准进行供股。",
            "chunk_index": 1,
            "token_count": 50
        },
        {
            "chunk_id": "chunk_2", 
            "text_content": "供股价为每股供股股份港币100.00元，较本公司股份于最后交易日的收市价港币120.00元折让约16.7%。",
            "chunk_index": 2,
            "token_count": 45
        }
    ]


@pytest.fixture
def sample_csv_events():
    """样本CSV事件数据"""
    return [
        {
            "stock_code": "00700",
            "company_name": "腾讯控股",
            "announcement_date": "2024-08-13",
            "subscription_ratio": "1:5",
            "subscription_price": "100.00",
            "event_type": "rights_issue"
        },
        {
            "stock_code": "00001",
            "company_name": "长和",
            "announcement_date": "2024-08-10", 
            "placement_price": "80.00",
            "placement_shares": "1000000",
            "event_type": "placement"
        }
    ]


@pytest.fixture
def sample_knowledge_entries():
    """样本知识条目"""
    from services.knowledge.knowledge_base import KnowledgeEntry
    from datetime import datetime
    
    return [
        KnowledgeEntry(
            entry_id="pdf_test_chunk1",
            content="供股是上市公司向现有股东按比例发行新股的融资方式",
            source_type="pdf",
            source_id="test_doc_1",
            category="rights_issue",
            keywords=["供股", "融资", "股东"],
            confidence=0.9,
            created_time=datetime(2024, 8, 13, 10, 0, 0)
        ),
        KnowledgeEntry(
            entry_id="csv_test_event1",
            content="腾讯控股供股案例：1:5比例，价格100元",
            source_type="csv",
            source_id="rights_issue_00700",
            category="rights_issue",
            keywords=["腾讯", "供股", "00700"],
            confidence=0.95,
            created_time=datetime(2024, 8, 13, 9, 0, 0)
        )
    ]


# 测试辅助函数
def assert_analysis_structure(analysis_result: Dict[str, Any]):
    """验证分析结果结构"""
    assert "analysis_summary" in analysis_result
    assert "stock_code" in analysis_result["analysis_summary"]
    assert "analysis_time" in analysis_result["analysis_summary"]


def assert_api_response_structure(response: Dict[str, Any]):
    """验证API响应结构"""
    assert "success" in response
    assert "timestamp" in response
    assert "result" in response


# 测试标记
pytestmark = [
    pytest.mark.asyncio,
    pytest.mark.filterwarnings("ignore::DeprecationWarning")
]
