"""
测试结果显示的脚本
"""

import requests
import json
from typing import Dict, Any


def test_simple_workflow():
    """测试简单工作流并显示结果"""
    print("🧪 测试简单工作流结果显示")
    print("=" * 50)
    
    config = {
        "action_type": "rights_issue",
        "stock_code": "00339",
        "company_name": "中国科创产业投资",
        "workflow_name": "结果显示测试",
        "description": "测试Agent结果是否正确显示",
        "enabled_agents": ["rights_issue"],
        "execution_mode": "parallel",
        "max_retries": 1
    }
    
    print("📋 发送请求配置:")
    print(json.dumps(config, ensure_ascii=False, indent=2))
    
    try:
        response = requests.post(
            "http://localhost:8168/api/v1/analyze/custom-workflow",
            json=config,
            timeout=60
        )
        
        print(f"\n📡 HTTP状态码: {response.status_code}")
        
        if response.status_code != 200:
            print(f"❌ HTTP错误: {response.text}")
            return
        
        result = response.json()
        
        print("✅ 请求成功，开始解析结果...")
        print(f"🔍 响应顶级键: {list(result.keys())}")
        
        # 检查响应结构
        if 'success' in result:
            print(f"📊 成功状态: {result['success']}")
        
        if 'result' in result:
            main_result = result['result']
            print(f"📋 主结果键: {list(main_result.keys())}")
            
            if 'workflow_result' in main_result:
                workflow_result = main_result['workflow_result']
                print(f"🔧 工作流结果键: {list(workflow_result.keys())}")
                print(f"🔄 工作流状态: {workflow_result.get('workflow_status', 'Unknown')}")
                
                # 检查Agent结果
                if 'agent_results' in workflow_result:
                    agent_results = workflow_result['agent_results']
                    print(f"\n👥 Agent结果总数: {len(agent_results)}")
                    
                    for agent_name, agent_result in agent_results.items():
                        print(f"\n🤖 Agent: {agent_name}")
                        print(f"   类型: {type(agent_result)}")
                        
                        if isinstance(agent_result, dict):
                            print(f"   键值: {list(agent_result.keys())}")
                            
                            # 逐一检查关键字段
                            for key in ['error', 'custom_analysis', 'analysis_result', 'agent_metadata']:
                                if key in agent_result:
                                    value = agent_result[key]
                                    if isinstance(value, str):
                                        print(f"   {key}: {len(value)} 字符")
                                        if len(value) > 0:
                                            print(f"      前100字符: {value[:100]}...")
                                    else:
                                        print(f"   {key}: {type(value)} - {value}")
                        else:
                            print(f"   内容: {agent_result}")
                
                # 检查质量指标
                if 'quality_metrics' in workflow_result:
                    quality_metrics = workflow_result['quality_metrics']
                    print(f"\n📈 质量指标:")
                    print(f"   类型: {type(quality_metrics)}")
                    if isinstance(quality_metrics, dict):
                        print(f"   键值: {list(quality_metrics.keys())}")
                        for key, value in quality_metrics.items():
                            print(f"   {key}: {value}")
            else:
                print("❌ workflow_result不存在")
        else:
            print("❌ result字段不存在")
        
        # 保存完整结果用于调试
        with open('debug_result.json', 'w', encoding='utf-8') as f:
            json.dump(result, f, ensure_ascii=False, indent=2)
        print(f"\n💾 完整结果已保存到 debug_result.json")
        
        return result
        
    except requests.exceptions.Timeout:
        print("❌ 请求超时")
    except requests.exceptions.RequestException as e:
        print(f"❌ 请求失败: {e}")
    except json.JSONDecodeError as e:
        print(f"❌ JSON解析失败: {e}")
    except Exception as e:
        print(f"❌ 未知错误: {e}")


if __name__ == "__main__":
    test_simple_workflow()
