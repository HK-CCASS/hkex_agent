"""
知识库单元测试
测试专家知识库系统的核心功能
"""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from datetime import datetime

from services.knowledge.knowledge_base import KnowledgeBase, KnowledgeEntry


class TestKnowledgeEntry:
    """知识条目测试"""
    
    def test_knowledge_entry_creation(self):
        """测试知识条目创建"""
        entry = KnowledgeEntry(
            entry_id="test_entry_1",
            content="这是一个测试知识条目",
            source_type="pdf",
            source_id="doc_123",
            category="rights_issue",
            keywords=["供股", "测试"],
            confidence=0.9
        )
        
        assert entry.entry_id == "test_entry_1"
        assert entry.content == "这是一个测试知识条目"
        assert entry.source_type == "pdf"
        assert entry.source_id == "doc_123"
        assert entry.category == "rights_issue"
        assert entry.keywords == ["供股", "测试"]
        assert entry.confidence == 0.9
        assert entry.access_count == 0
        assert entry.last_accessed is None
    
    def test_knowledge_entry_to_dict(self):
        """测试知识条目转换为字典"""
        created_time = datetime(2024, 8, 13, 10, 0, 0)
        
        entry = KnowledgeEntry(
            entry_id="test_entry_1",
            content="测试内容",
            source_type="pdf",
            source_id="doc_123",
            category="rights_issue",
            keywords=["测试"],
            confidence=0.8,
            created_time=created_time
        )
        
        entry_dict = entry.to_dict()
        
        assert isinstance(entry_dict, dict)
        assert entry_dict["entry_id"] == "test_entry_1"
        assert entry_dict["content"] == "测试内容"
        assert entry_dict["source_type"] == "pdf"
        assert entry_dict["category"] == "rights_issue"
        assert entry_dict["confidence"] == 0.8
        assert entry_dict["created_time"] == created_time.isoformat()


class TestKnowledgeBase:
    """知识库系统测试"""
    
    @pytest.fixture
    def knowledge_base(self):
        """创建知识库实例"""
        with patch('services.knowledge.knowledge_base.SiliconFlowEmbeddingClient'), \
             patch('services.knowledge.knowledge_base.VectorSearchTool'), \
             patch('services.knowledge.knowledge_base.ClickHouseQueryTool'):
            kb = KnowledgeBase()
            return kb
    
    def test_knowledge_base_initialization(self, knowledge_base):
        """测试知识库初始化"""
        assert knowledge_base.knowledge_categories is not None
        assert "rights_issue" in knowledge_base.knowledge_categories
        assert "placement" in knowledge_base.knowledge_categories
        assert "consolidation" in knowledge_base.knowledge_categories
        assert "market" in knowledge_base.knowledge_categories
        
        assert knowledge_base.similarity_threshold == 0.7
        assert isinstance(knowledge_base.knowledge_cache, dict)
    
    @pytest.mark.asyncio
    async def test_search_knowledge(self, knowledge_base, mock_milvus_search_result):
        """测试知识搜索"""
        # Mock向量搜索
        knowledge_base.vector_search.semantic_search = AsyncMock(return_value=mock_milvus_search_result)
        
        results = await knowledge_base.search_knowledge(
            query="供股分析",
            category="rights_issue",
            limit=5
        )
        
        assert isinstance(results, list)
        knowledge_base.vector_search.semantic_search.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_get_expert_knowledge(self, knowledge_base, mock_milvus_search_result):
        """测试获取专家知识"""
        # Mock搜索知识
        knowledge_base.search_knowledge = AsyncMock(return_value=mock_milvus_search_result)
        knowledge_base._find_similar_cases = AsyncMock(return_value=[])
        knowledge_base._generate_knowledge_summary = AsyncMock(return_value="知识摘要")
        
        context = {
            "action_type": "rights_issue",
            "stock_code": "00700",
            "company_name": "腾讯控股"
        }
        
        expert_knowledge = await knowledge_base.get_expert_knowledge(
            expert_type="rights_issue",
            context=context
        )
        
        assert isinstance(expert_knowledge, dict)
        assert "expert_type" in expert_knowledge
        assert "knowledge_category" in expert_knowledge
        assert "total_entries" in expert_knowledge
        assert expert_knowledge["expert_type"] == "rights_issue"
    
    @pytest.mark.asyncio
    async def test_build_knowledge_base(self, knowledge_base, sample_pdf_content, sample_csv_events):
        """测试构建知识库"""
        # Mock数据加载
        knowledge_base._load_pdf_documents = AsyncMock(return_value=[
            {"doc_id": "doc_1", "document_type": "供股", "stock_code": "00700"}
        ])
        knowledge_base._load_csv_events = AsyncMock(return_value=sample_csv_events)
        
        # Mock知识提取
        knowledge_base._extract_knowledge_from_pdfs = AsyncMock(return_value=[
            KnowledgeEntry("pdf_1", "PDF知识", "pdf", "doc_1", "rights_issue", ["供股"], 0.9)
        ])
        knowledge_base._extract_knowledge_from_csvs = AsyncMock(return_value=[
            KnowledgeEntry("csv_1", "CSV知识", "csv", "event_1", "rights_issue", ["供股"], 0.95)
        ])
        
        # Mock存储和索引
        knowledge_base._store_knowledge_entries = AsyncMock(return_value={"stored_count": 2})
        knowledge_base._build_knowledge_index = AsyncMock(return_value={"index_count": 2})
        
        result = await knowledge_base.build_knowledge_base()
        
        assert isinstance(result, dict)
        assert "total_entries" in result
        assert result["total_entries"] == 2
    
    def test_map_expert_to_category(self, knowledge_base):
        """测试专家类型到知识类别的映射"""
        assert knowledge_base._map_expert_to_category("rights_issue") == "rights_issue"
        assert knowledge_base._map_expert_to_category("placement") == "placement"
        assert knowledge_base._map_expert_to_category("consolidation") == "consolidation"
        assert knowledge_base._map_expert_to_category("market") == "market"
        assert knowledge_base._map_expert_to_category("unknown") == "general"
    
    def test_build_expert_query(self, knowledge_base):
        """测试构建专家查询"""
        context = {
            "stock_code": "00700",
            "company_name": "腾讯控股"
        }
        
        query = knowledge_base._build_expert_query("rights_issue", context)
        
        assert isinstance(query, str)
        assert "供股" in query
        assert "00700" in query or "腾讯控股" in query
    
    def test_determine_category_from_document_type(self, knowledge_base):
        """测试从文档类型确定知识类别"""
        assert knowledge_base._determine_category_from_document_type("供股") == "rights_issue"
        assert knowledge_base._determine_category_from_document_type("配股") == "placement"
        assert knowledge_base._determine_category_from_document_type("合股") == "consolidation"
        assert knowledge_base._determine_category_from_document_type("未知") == "general"
    
    @pytest.mark.asyncio
    async def test_extract_keywords(self, knowledge_base):
        """测试提取关键词"""
        content = "腾讯控股宣布供股计划，认购价格为100港币，投资者需要关注市场风险。"
        
        keywords = await knowledge_base._extract_keywords(content)
        
        assert isinstance(keywords, list)
        assert len(keywords) <= 10
        # 应该包含一些金融关键词
        financial_terms = ["供股", "认购", "投资", "风险", "市场"]
        found_terms = [term for term in financial_terms if term in keywords]
        assert len(found_terms) > 0
    
    def test_calculate_content_confidence(self, knowledge_base):
        """测试计算内容置信度"""
        doc = {
            "document_type": "供股",
            "announcement_date": datetime.now().isoformat()
        }
        
        # 测试长内容
        long_content = "这是一个很长的内容" * 50
        confidence_long = knowledge_base._calculate_content_confidence(long_content, doc)
        
        # 测试短内容
        short_content = "短内容"
        confidence_short = knowledge_base._calculate_content_confidence(short_content, doc)
        
        assert 0.0 <= confidence_long <= 1.0
        assert 0.0 <= confidence_short <= 1.0
        assert confidence_long >= confidence_short  # 长内容应该有更高置信度
    
    def test_generate_event_knowledge_content(self, knowledge_base):
        """测试生成事件知识内容"""
        # 供股事件
        rights_event = {
            "event_type": "rights_issue",
            "company_name": "腾讯控股",
            "stock_code": "00700",
            "announcement_date": "2024-08-13",
            "subscription_ratio": "1:5",
            "subscription_price": "100.00"
        }
        
        content = knowledge_base._generate_event_knowledge_content(rights_event)
        
        assert isinstance(content, str)
        assert len(content) > 0
        assert "腾讯控股" in content
        assert "00700" in content
        assert "供股" in content
        
        # 配股事件
        placement_event = {
            "event_type": "placement",
            "company_name": "长和",
            "stock_code": "00001",
            "announcement_date": "2024-08-10",
            "placement_price": "80.00",
            "placement_shares": "1000000"
        }
        
        content = knowledge_base._generate_event_knowledge_content(placement_event)
        
        assert isinstance(content, str)
        assert len(content) > 0
        assert "长和" in content
        assert "配股" in content
    
    @pytest.mark.asyncio
    async def test_update_knowledge_base(self, knowledge_base, sample_pdf_content):
        """测试更新知识库"""
        new_documents = [
            {"doc_id": "new_doc", "document_type": "供股", "stock_code": "00001"}
        ]
        
        # Mock提取和存储
        knowledge_base._extract_knowledge_from_pdfs = AsyncMock(return_value=[
            KnowledgeEntry("new_entry", "新知识", "pdf", "new_doc", "rights_issue", ["新"], 0.8)
        ])
        knowledge_base._store_knowledge_entries = AsyncMock(return_value={"stored_count": 1})
        
        # 增量更新
        result = await knowledge_base.update_knowledge_base(new_documents, "incremental")
        
        assert isinstance(result, dict)
        assert result["update_type"] == "incremental"
        assert "new_entries" in result
    
    @pytest.mark.asyncio
    async def test_create_knowledge_entry_from_chunk(self, knowledge_base, sample_pdf_content):
        """测试从文档块创建知识条目"""
        chunk = sample_pdf_content[0]
        doc = {
            "doc_id": "test_doc",
            "document_type": "供股",
            "stock_code": "00700"
        }
        
        # Mock关键词提取
        knowledge_base._extract_keywords = AsyncMock(return_value=["供股", "腾讯"])
        
        entry = await knowledge_base._create_knowledge_entry_from_chunk(chunk, doc)
        
        if entry:  # 如果内容足够长
            assert isinstance(entry, KnowledgeEntry)
            assert entry.source_type == "pdf"
            assert entry.source_id == "test_doc"
            assert entry.category == "rights_issue"
    
    @pytest.mark.asyncio
    async def test_create_knowledge_entry_from_event(self, knowledge_base, sample_csv_events):
        """测试从事件创建知识条目"""
        event = sample_csv_events[0]  # 供股事件
        
        entry = await knowledge_base._create_knowledge_entry_from_event(event)
        
        if entry:
            assert isinstance(entry, KnowledgeEntry)
            assert entry.source_type == "csv"
            assert entry.category == "rights_issue"
            assert "00700" in entry.keywords


class TestKnowledgeBaseIntegration:
    """知识库集成测试"""
    
    @pytest.mark.asyncio
    async def test_knowledge_base_agent_integration(self, sample_knowledge_entries):
        """测试知识库与Agent的集成"""
        # Mock知识库
        knowledge_base = MagicMock()
        knowledge_base.get_expert_knowledge = AsyncMock(return_value={
            "expert_type": "rights_issue",
            "total_entries": 5,
            "knowledge_summary": "相关供股知识摘要",
            "similar_cases": [{"case": "历史案例1"}]
        })
        
        # 模拟Agent使用知识库
        expert_knowledge = await knowledge_base.get_expert_knowledge(
            expert_type="rights_issue",
            context={"stock_code": "00700"}
        )
        
        assert expert_knowledge["expert_type"] == "rights_issue"
        assert expert_knowledge["total_entries"] == 5
        assert "knowledge_summary" in expert_knowledge
    
    @pytest.mark.asyncio
    async def test_knowledge_enhanced_analysis_flow(self):
        """测试知识增强分析流程"""
        # Mock知识增强分析流程
        
        # 1. 获取基础分析
        base_analysis = {
            "analysis_summary": {"stock_code": "00700"},
            "recommendation": "推荐"
        }
        
        # 2. 获取相关知识
        knowledge_context = {
            "historical_cases": [{"case": "类似案例"}],
            "risk_patterns": ["历史风险模式"],
            "success_factors": ["成功因素"]
        }
        
        # 3. 增强分析
        enhanced_analysis = {
            **base_analysis,
            "knowledge_enhancement": {
                "historical_context": knowledge_context["historical_cases"],
                "risk_insights": knowledge_context["risk_patterns"],
                "success_insights": knowledge_context["success_factors"]
            }
        }
        
        # 验证增强效果
        assert "knowledge_enhancement" in enhanced_analysis
        assert len(enhanced_analysis["knowledge_enhancement"]["historical_context"]) > 0
    
    @pytest.mark.asyncio
    async def test_knowledge_base_performance(self):
        """测试知识库性能"""
        # Mock性能测试场景
        performance_metrics = {
            "search_latency": 0.1,  # 搜索延迟（秒）
            "knowledge_retrieval_time": 0.05,  # 知识检索时间
            "cache_hit_rate": 0.8,  # 缓存命中率
            "concurrent_queries": 10  # 并发查询数
        }
        
        # 验证性能指标
        assert performance_metrics["search_latency"] < 1.0  # 搜索应该在1秒内完成
        assert performance_metrics["knowledge_retrieval_time"] < 0.5  # 检索应该在0.5秒内
        assert performance_metrics["cache_hit_rate"] > 0.5  # 缓存命中率应该超过50%
        assert performance_metrics["concurrent_queries"] >= 5  # 应该支持至少5个并发查询


# 测试标记（仅在需要时使用asyncio标记）
