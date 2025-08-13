"""
API单元测试
测试FastAPI接口的功能和错误处理
"""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from fastapi.testclient import TestClient
from datetime import datetime

# 导入FastAPI应用
import sys
from pathlib import Path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from main import app


class TestAPIEndpoints:
    """API端点测试"""
    
    @pytest.fixture
    def client(self):
        """创建测试客户端"""
        return TestClient(app)
    
    @pytest.fixture
    def mock_coordinator(self):
        """Mock多Agent协调器"""
        coordinator = MagicMock()
        coordinator.comprehensive_analysis = AsyncMock()
        coordinator.workflow_analysis = AsyncMock()
        coordinator.quality_controlled_analysis = AsyncMock()
        coordinator.knowledge_enhanced_analysis = AsyncMock()
        coordinator.batch_analysis = AsyncMock()
        coordinator.compare_events = AsyncMock()
        coordinator.manager = MagicMock()
        coordinator.manager.get_system_status.return_value = {
            "total_agents": 5,
            "available_agents": 5
        }
        return coordinator
    
    def test_health_endpoint(self, client):
        """测试健康检查端点"""
        with patch('main.get_coordinator') as mock_get_coordinator:
            mock_coordinator = MagicMock()
            mock_coordinator.manager.get_system_status.return_value = {
                "total_agents": 5,
                "available_agents": 5,
                "total_loaded_workflows": 1
            }
            mock_get_coordinator.return_value = mock_coordinator
            
            response = client.get("/health")
            
            assert response.status_code == 200
            data = response.json()
            assert data["status"] == "healthy"
            assert "timestamp" in data
            assert "system_health" in data
    
    def test_system_status_endpoint(self, client):
        """测试系统状态端点"""
        with patch('main.get_coordinator') as mock_get_coordinator:
            mock_coordinator = MagicMock()
            mock_coordinator.manager.get_system_status.return_value = {
                "total_agents": 5,
                "available_agents": 5
            }
            mock_get_coordinator.return_value = mock_coordinator
            
            response = client.get("/api/v1/system/status")
            
            assert response.status_code == 200
            data = response.json()
            assert "agents" in data
            assert "timestamp" in data
    
    def test_agents_info_endpoint(self, client):
        """测试Agent信息端点"""
        with patch('main.get_coordinator') as mock_get_coordinator:
            mock_coordinator = MagicMock()
            mock_coordinator.manager.agents = {
                "agent_1": MagicMock(agent_id="agent_1", name="测试专家", role="test_expert")
            }
            mock_get_coordinator.return_value = mock_coordinator
            
            response = client.get("/api/v1/system/agents")
            
            assert response.status_code == 200
            data = response.json()
            assert "agents" in data
            assert isinstance(data["agents"], list)
    
    def test_corporate_action_analysis_endpoint(self, client, sample_analysis_result):
        """测试企业行动分析端点"""
        with patch('main.get_coordinator') as mock_get_coordinator:
            mock_coordinator = MagicMock()
            mock_coordinator.comprehensive_analysis = AsyncMock(return_value={
                "result": sample_analysis_result
            })
            mock_get_coordinator.return_value = mock_coordinator
            
            request_data = {
                "action_type": "rights_issue",
                "stock_code": "00700",
                "company_name": "腾讯控股",
                "event_date": "2024-08-13"
            }
            
            response = client.post("/api/v1/analyze/corporate-action", json=request_data)
            
            assert response.status_code == 200
            data = response.json()
            assert data["success"] is True
            assert "result" in data
            assert "timestamp" in data
    
    def test_corporate_action_analysis_invalid_input(self, client):
        """测试企业行动分析端点的无效输入"""
        request_data = {
            "action_type": "invalid_type",  # 无效的行动类型
            "stock_code": "00700"
        }
        
        response = client.post("/api/v1/analyze/corporate-action", json=request_data)
        
        assert response.status_code == 400
        data = response.json()
        assert "detail" in data
        assert "不支持的企业行动类型" in data["detail"]
    
    def test_corporate_action_analysis_missing_stock_code(self, client):
        """测试企业行动分析端点缺少股票代码"""
        request_data = {
            "action_type": "rights_issue"
            # 缺少stock_code
        }
        
        response = client.post("/api/v1/analyze/corporate-action", json=request_data)
        
        assert response.status_code == 422  # Validation error
    
    def test_comprehensive_analysis_endpoint(self, client, sample_analysis_result):
        """测试综合分析端点"""
        with patch('main.get_coordinator') as mock_get_coordinator:
            mock_coordinator = MagicMock()
            mock_coordinator.comprehensive_analysis = AsyncMock(return_value={
                "result": sample_analysis_result
            })
            mock_get_coordinator.return_value = mock_coordinator
            
            request_data = {
                "action_type": "rights_issue",
                "stock_code": "00700",
                "company_name": "腾讯控股"
            }
            
            response = client.post("/api/v1/analyze/comprehensive", json=request_data)
            
            assert response.status_code == 200
            data = response.json()
            assert data["success"] is True
            assert "result" in data
    
    def test_workflow_analysis_endpoint(self, client, sample_analysis_result):
        """测试工作流分析端点"""
        with patch('main.get_coordinator') as mock_get_coordinator:
            mock_coordinator = MagicMock()
            mock_coordinator.workflow_analysis = AsyncMock(return_value={
                "result": sample_analysis_result
            })
            mock_get_coordinator.return_value = mock_coordinator
            
            request_data = {
                "action_type": "rights_issue",
                "stock_code": "00700"
            }
            
            response = client.post("/api/v1/analyze/workflow", json=request_data)
            
            assert response.status_code == 200
            data = response.json()
            assert data["success"] is True
    
    def test_quality_controlled_analysis_endpoint(self, client, sample_analysis_result):
        """测试质量控制分析端点"""
        with patch('main.get_coordinator') as mock_get_coordinator:
            mock_coordinator = MagicMock()
            mock_coordinator.quality_controlled_analysis = AsyncMock(return_value={
                "analysis_type": "quality_controlled",
                "analysis_status": "completed"
            })
            mock_get_coordinator.return_value = mock_coordinator
            
            request_data = {
                "action_type": "rights_issue",
                "stock_code": "00700"
            }
            
            response = client.post("/api/v1/analyze/quality-controlled", json=request_data)
            
            assert response.status_code == 200
            data = response.json()
            assert data["success"] is True
    
    def test_knowledge_enhanced_analysis_endpoint(self, client):
        """测试知识增强分析端点"""
        with patch('main.get_coordinator') as mock_get_coordinator:
            mock_coordinator = MagicMock()
            mock_coordinator.knowledge_enhanced_analysis = AsyncMock(return_value={
                "analysis_type": "knowledge_enhanced",
                "analysis_status": "completed",
                "knowledge_insights": {
                    "historical_patterns": [],
                    "similar_cases": []
                }
            })
            mock_get_coordinator.return_value = mock_coordinator
            
            request_data = {
                "action_type": "rights_issue",
                "stock_code": "00700",
                "company_name": "腾讯控股"
            }
            
            response = client.post("/api/v1/analyze/knowledge-enhanced", json=request_data)
            
            assert response.status_code == 200
            data = response.json()
            assert data["success"] is True
            assert "result" in data
    
    def test_batch_analysis_endpoint(self, client):
        """测试批量分析端点"""
        with patch('main.get_coordinator') as mock_get_coordinator:
            mock_coordinator = MagicMock()
            mock_coordinator.batch_analysis = AsyncMock(return_value={
                "batch_id": "batch_123",
                "total_requests": 2,
                "completed": 2,
                "results": [{"stock_code": "00700"}, {"stock_code": "00001"}]
            })
            mock_get_coordinator.return_value = mock_coordinator
            
            request_data = {
                "requests": [
                    {"action_type": "rights_issue", "stock_code": "00700"},
                    {"action_type": "placement", "stock_code": "00001"}
                ]
            }
            
            response = client.post("/api/v1/analyze/batch", json=request_data)
            
            assert response.status_code == 200
            data = response.json()
            assert data["success"] is True
            assert "result" in data
    
    def test_compare_events_endpoint(self, client):
        """测试事件比较端点"""
        with patch('main.get_coordinator') as mock_get_coordinator:
            mock_coordinator = MagicMock()
            mock_coordinator.compare_events = AsyncMock(return_value={
                "comparison_type": "similar_events",
                "events_compared": 2,
                "similarity_score": 0.8
            })
            mock_get_coordinator.return_value = mock_coordinator
            
            request_data = {
                "events": [
                    {"action_type": "rights_issue", "stock_code": "00700"},
                    {"action_type": "rights_issue", "stock_code": "00001"}
                ]
            }
            
            response = client.post("/api/v1/analyze/compare", json=request_data)
            
            assert response.status_code == 200
            data = response.json()
            assert data["success"] is True
    
    def test_insights_endpoint(self, client):
        """测试洞察端点"""
        with patch('main.get_coordinator') as mock_get_coordinator:
            mock_coordinator = MagicMock()
            mock_coordinator._analyze_market_environment = AsyncMock(return_value={
                "market_analysis": "市场分析结果",
                "insights": ["洞察1", "洞察2"]
            })
            mock_get_coordinator.return_value = mock_coordinator
            
            response = client.get("/api/v1/insights/00700")
            
            assert response.status_code == 200
            data = response.json()
            assert data["success"] is True
            assert "result" in data


class TestAPIErrorHandling:
    """API错误处理测试"""
    
    @pytest.fixture
    def client(self):
        """创建测试客户端"""
        return TestClient(app)
    
    def test_invalid_json_format(self, client):
        """测试无效JSON格式"""
        response = client.post(
            "/api/v1/analyze/corporate-action",
            data="invalid json",
            headers={"Content-Type": "application/json"}
        )
        
        assert response.status_code == 422
    
    def test_missing_required_fields(self, client):
        """测试缺少必需字段"""
        request_data = {
            # 缺少action_type和stock_code
            "company_name": "腾讯控股"
        }
        
        response = client.post("/api/v1/analyze/corporate-action", json=request_data)
        
        assert response.status_code == 422
    
    def test_server_error_handling(self, client):
        """测试服务器错误处理"""
        with patch('main.get_coordinator') as mock_get_coordinator:
            mock_coordinator = MagicMock()
            mock_coordinator.comprehensive_analysis = AsyncMock(side_effect=Exception("内部错误"))
            mock_get_coordinator.return_value = mock_coordinator
            
            request_data = {
                "action_type": "rights_issue",
                "stock_code": "00700"
            }
            
            response = client.post("/api/v1/analyze/corporate-action", json=request_data)
            
            assert response.status_code == 500
            data = response.json()
            assert "detail" in data
    
    def test_invalid_stock_code_format(self, client):
        """测试无效股票代码格式"""
        request_data = {
            "action_type": "rights_issue",
            "stock_code": "123"  # 太短的股票代码
        }
        
        response = client.post("/api/v1/analyze/corporate-action", json=request_data)
        
        assert response.status_code == 400
        data = response.json()
        assert "股票代码格式不正确" in data["detail"]
    
    def test_coordinator_unavailable(self, client):
        """测试协调器不可用"""
        with patch('main.get_coordinator', side_effect=Exception("协调器不可用")):
            response = client.get("/health")
            
            # 根据实际实现，这可能返回500或其他状态码
            assert response.status_code in [500, 503]


class TestAPIValidation:
    """API验证测试"""
    
    @pytest.fixture
    def client(self):
        """创建测试客户端"""
        return TestClient(app)
    
    def test_action_type_validation(self, client):
        """测试行动类型验证"""
        valid_action_types = ["rights_issue", "placement", "consolidation"]
        invalid_action_types = ["invalid", "unknown", ""]
        
        for action_type in valid_action_types:
            with patch('main.get_coordinator') as mock_get_coordinator:
                mock_coordinator = MagicMock()
                mock_coordinator.comprehensive_analysis = AsyncMock(return_value={"result": {}})
                mock_get_coordinator.return_value = mock_coordinator
                
                request_data = {
                    "action_type": action_type,
                    "stock_code": "00700"
                }
                
                response = client.post("/api/v1/analyze/corporate-action", json=request_data)
                assert response.status_code == 200
        
        for action_type in invalid_action_types:
            request_data = {
                "action_type": action_type,
                "stock_code": "00700"
            }
            
            response = client.post("/api/v1/analyze/corporate-action", json=request_data)
            assert response.status_code in [400, 422]
    
    def test_stock_code_validation(self, client):
        """测试股票代码验证"""
        valid_stock_codes = ["00700", "01810", "09988"]
        invalid_stock_codes = ["123", "abc", ""]
        
        for stock_code in valid_stock_codes:
            with patch('main.get_coordinator') as mock_get_coordinator:
                mock_coordinator = MagicMock()
                mock_coordinator.comprehensive_analysis = AsyncMock(return_value={"result": {}})
                mock_get_coordinator.return_value = mock_coordinator
                
                request_data = {
                    "action_type": "rights_issue",
                    "stock_code": stock_code
                }
                
                response = client.post("/api/v1/analyze/corporate-action", json=request_data)
                assert response.status_code == 200
        
        for stock_code in invalid_stock_codes:
            request_data = {
                "action_type": "rights_issue",
                "stock_code": stock_code
            }
            
            response = client.post("/api/v1/analyze/corporate-action", json=request_data)
            assert response.status_code == 400
    
    def test_batch_request_validation(self, client):
        """测试批量请求验证"""
        # 有效的批量请求
        valid_batch = {
            "requests": [
                {"action_type": "rights_issue", "stock_code": "00700"},
                {"action_type": "placement", "stock_code": "00001"}
            ]
        }
        
        with patch('main.get_coordinator') as mock_get_coordinator:
            mock_coordinator = MagicMock()
            mock_coordinator.batch_analysis = AsyncMock(return_value={"batch_id": "test"})
            mock_get_coordinator.return_value = mock_coordinator
            
            response = client.post("/api/v1/analyze/batch", json=valid_batch)
            assert response.status_code == 200
        
        # 无效的批量请求（空列表）
        invalid_batch = {"requests": []}
        
        response = client.post("/api/v1/analyze/batch", json=invalid_batch)
        assert response.status_code == 400


class TestAPIResponseFormat:
    """API响应格式测试"""
    
    @pytest.fixture
    def client(self):
        """创建测试客户端"""
        return TestClient(app)
    
    def test_successful_response_format(self, client, assert_api_response_structure):
        """测试成功响应格式"""
        with patch('main.get_coordinator') as mock_get_coordinator:
            mock_coordinator = MagicMock()
            mock_coordinator.comprehensive_analysis = AsyncMock(return_value={"result": {"test": "data"}})
            mock_get_coordinator.return_value = mock_coordinator
            
            request_data = {
                "action_type": "rights_issue",
                "stock_code": "00700"
            }
            
            response = client.post("/api/v1/analyze/corporate-action", json=request_data)
            
            assert response.status_code == 200
            data = response.json()
            
            # 使用pytest fixture中的验证函数
            assert_api_response_structure(data)
    
    def test_error_response_format(self, client):
        """测试错误响应格式"""
        request_data = {
            "action_type": "invalid_type",
            "stock_code": "00700"
        }
        
        response = client.post("/api/v1/analyze/corporate-action", json=request_data)
        
        assert response.status_code == 400
        data = response.json()
        assert "detail" in data
        assert isinstance(data["detail"], str)
    
    def test_health_response_format(self, client):
        """测试健康检查响应格式"""
        with patch('main.get_coordinator') as mock_get_coordinator:
            mock_coordinator = MagicMock()
            mock_coordinator.manager.get_system_status.return_value = {"total_agents": 5}
            mock_get_coordinator.return_value = mock_coordinator
            
            response = client.get("/health")
            
            assert response.status_code == 200
            data = response.json()
            
            required_fields = ["status", "timestamp", "system_health"]
            for field in required_fields:
                assert field in data


# 测试标记（仅在需要时使用asyncio标记）
