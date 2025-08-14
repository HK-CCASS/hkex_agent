#!/usr/bin/env python3
"""
简单的Agent测试工具，用于验证结果显示
"""

import requests
import json
from typing import Dict, Any


def display_agent_result(agent_name: str, agent_result: Dict[str, Any]):
    """显示单个Agent结果"""
    print(f"\n🤖 {agent_name.upper()} Agent 分析结果")
    print("=" * 60)
    
    if 'error' in agent_result:
        print(f"❌ 错误: {agent_result['error']}")
        return
    
    # 显示AI分析（最重要）
    if 'ai_analysis' in agent_result:
        analysis = agent_result['ai_analysis']
        print(f"🧠 AI分析报告 ({len(analysis)} 字符):")
        print("-" * 40)
        print(analysis)
        print("-" * 40)
    
    # 显示投资建议
    if 'investment_recommendation' in agent_result:
        rec = agent_result['investment_recommendation']
        print(f"\n💰 投资建议:")
        if isinstance(rec, dict):
            for key, value in rec.items():
                print(f"  {key}: {value}")
    
    # 显示事件摘要
    if 'event_summary' in agent_result:
        summary = agent_result['event_summary']
        print(f"\n📋 事件摘要:")
        if isinstance(summary, dict):
            for key, value in summary.items():
                print(f"  {key}: {value}")
    
    # 显示详细信息
    if 'rights_details' in agent_result:
        details = agent_result['rights_details']
        print(f"\n📊 供股详情:")
        if isinstance(details, dict):
            for key, value in details.items():
                print(f"  {key}: {value}")


def test_simple_workflow():
    """测试简单工作流"""
    config = {
        "action_type": "rights_issue",
        "stock_code": "00339", 
        "company_name": "中国科创产业投资",
        "workflow_name": "简单测试",
        "enabled_agents": ["rights_issue"],
        "execution_mode": "parallel"
    }
    
    print("🚀 执行简单工作流测试...")
    print(f"📋 股票: {config['stock_code']} - {config['company_name']}")
    
    try:
        response = requests.post(
            "http://localhost:8168/api/v1/analyze/custom-workflow",
            json=config,
            timeout=60
        )
        
        if response.status_code != 200:
            print(f"❌ HTTP错误 {response.status_code}: {response.text}")
            return
        
        result = response.json()
        
        # 检查基本结构
        if not result.get('success'):
            print("❌ 请求未成功")
            return
        
        # 获取工作流结果
        workflow_result = result['result']['workflow_result']
        print(f"✅ 工作流状态: {workflow_result['workflow_status']}")
        
        # 显示Agent结果
        agent_results = workflow_result.get('agent_results', {})
        print(f"👥 返回的Agent数量: {len(agent_results)}")
        
        if not agent_results:
            print("❌ 没有Agent结果返回")
            print("🔍 完整响应结构:")
            print(json.dumps(result, ensure_ascii=False, indent=2))
            return
        
        # 显示每个Agent的结果
        for agent_name, agent_result in agent_results.items():
            display_agent_result(agent_name, agent_result)
        
        print(f"\n✅ 分析完成！共处理 {len(agent_results)} 个Agent")
        
    except Exception as e:
        print(f"❌ 执行失败: {e}")


if __name__ == "__main__":
    test_simple_workflow()
