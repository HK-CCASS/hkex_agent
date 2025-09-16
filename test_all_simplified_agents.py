#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
测试所有极简版Agent的字段提取功能

验证所有Agent的极简化改造是否成功
"""

import asyncio
import json
import time
from typing import Dict, Any

from services.agents.rights_issue_expert_v2 import RightsIssueExpertV2
from services.agents.placement_expert_v1 import PlacementExpertV1
from services.agents.consolidation_expert_v1 import ConsolidationExpertV1
from services.agents.stock_split_expert_v1 import StockSplitExpertV1
from services.agents.halfnew_stock_expert_v1 import HalfNewStockExpertV1


async def test_agent_extraction(agent_class, agent_name: str, method_name: str, stock_code: str) -> Dict[str, Any]:
    """
    测试单个Agent的字段提取功能
    
    Args:
        agent_class: Agent类
        agent_name: Agent名称
        method_name: 调用的方法名
        stock_code: 测试股票代码
        
    Returns:
        测试结果
    """
    print(f"\n🧪 测试 {agent_name}...")
    
    try:
        # 初始化Agent
        agent = agent_class()
        print(f"✅ {agent_name} 初始化成功")
        
        # 开始计时
        start_time = time.time()
        
        # 调用字段提取方法
        method = getattr(agent, method_name)
        result = await method(stock_code=stock_code)
        
        # 结束计时
        execution_time = time.time() - start_time
        
        # 验证返回结果
        if isinstance(result, dict):
            has_basic_info = "basic_info" in result
            has_professional_fields = "professional_fields" in result
            is_simplified = has_basic_info and has_professional_fields and len(result) == 2
            
            if is_simplified:
                basic_count = len(result.get("basic_info", {}))
                prof_count = sum(len(fields) for fields in result.get("professional_fields", {}).values())
                
                print(f"✅ {agent_name} 字段提取成功!")
                print(f"   📊 基础字段: {basic_count}个")
                print(f"   🔧 专业字段: {prof_count}个 ({len(result.get('professional_fields', {}))}组)")
                print(f"   ⏱️ 执行时间: {execution_time:.1f}秒")
                
                return {
                    "agent_name": agent_name,
                    "success": True,
                    "is_simplified": True,
                    "basic_fields_count": basic_count,
                    "professional_fields_count": prof_count,
                    "professional_groups_count": len(result.get("professional_fields", {})),
                    "execution_time": execution_time,
                    "sample_basic_fields": list(result.get("basic_info", {}).keys())[:5],
                    "professional_groups": list(result.get("professional_fields", {}).keys())
                }
            else:
                print(f"⚠️ {agent_name} 返回格式不是极简版: {list(result.keys())}")
                return {
                    "agent_name": agent_name,
                    "success": True,
                    "is_simplified": False,
                    "execution_time": execution_time,
                    "result_keys": list(result.keys())
                }
        else:
            print(f"❌ {agent_name} 返回格式错误: {type(result)}")
            return {
                "agent_name": agent_name,
                "success": False,
                "error": f"返回格式错误: {type(result)}"
            }
            
    except Exception as e:
        print(f"❌ {agent_name} 测试失败: {e}")
        return {
            "agent_name": agent_name,
            "success": False,
            "error": str(e)
        }


async def main():
    """主测试函数"""
    print("🚀 开始测试所有极简版Agent...")
    print("=" * 60)
    
    # 定义要测试的Agent
    test_cases = [
        {
            "agent_class": RightsIssueExpertV2,
            "agent_name": "供股专家V2",
            "method_name": "analyze_rights_issue_v2",
            "stock_code": "00328"
        },
        {
            "agent_class": PlacementExpertV1,
            "agent_name": "配股专家V1", 
            "method_name": "placement_analysis_v1",
            "stock_code": "00700"
        },
        {
            "agent_class": ConsolidationExpertV1,
            "agent_name": "合股专家V1",
            "method_name": "consolidation_analysis_v1", 
            "stock_code": "01810"
        },
        {
            "agent_class": StockSplitExpertV1,
            "agent_name": "拆股专家V1",
            "method_name": "stock_split_analysis_v1",
            "stock_code": "09988"
        },
        {
            "agent_class": HalfNewStockExpertV1,
            "agent_name": "半新股专家V1",
            "method_name": "halfnew_analysis_v1",
            "stock_code": "09626"
        }
    ]
    
    # 执行所有测试
    results = []
    for test_case in test_cases:
        result = await test_agent_extraction(**test_case)
        results.append(result)
    
    # 生成测试报告
    print("\n" + "=" * 60)
    print("📊 测试结果汇总:")
    print("=" * 60)
    
    successful_agents = []
    simplified_agents = []
    failed_agents = []
    
    for result in results:
        agent_name = result["agent_name"]
        
        if result["success"]:
            successful_agents.append(agent_name)
            if result.get("is_simplified", False):
                simplified_agents.append(agent_name)
                
                # 显示详细信息
                print(f"\n✅ {agent_name}")
                print(f"   基础字段: {result['basic_fields_count']}个")
                print(f"   专业字段: {result['professional_fields_count']}个 ({result['professional_groups_count']}组)")
                print(f"   执行时间: {result['execution_time']:.1f}秒")
                print(f"   专业组: {', '.join(result['professional_groups'])}")
        else:
            failed_agents.append(agent_name)
            print(f"\n❌ {agent_name}: {result.get('error', '未知错误')}")
    
    # 统计信息
    total_agents = len(results)
    success_count = len(successful_agents)
    simplified_count = len(simplified_agents)
    
    print(f"\n📈 总体统计:")
    print(f"   总Agent数: {total_agents}")
    print(f"   成功执行: {success_count}/{total_agents} ({success_count/total_agents:.1%})")
    print(f"   极简化成功: {simplified_count}/{total_agents} ({simplified_count/total_agents:.1%})")
    
    if failed_agents:
        print(f"\n⚠️ 失败的Agent: {', '.join(failed_agents)}")
    
    # 保存详细结果
    with open("test_simplified_agents_results.json", "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2, default=str)
    
    print(f"\n📁 详细结果已保存到: test_simplified_agents_results.json")
    
    # 总结
    if simplified_count == total_agents:
        print("\n🎉 所有Agent极简化改造成功!")
    elif simplified_count > 0:
        print(f"\n✅ {simplified_count}个Agent极简化成功，{total_agents - simplified_count}个需要进一步调整")
    else:
        print("\n❌ 极简化改造需要重新检查")


if __name__ == "__main__":
    print("极简版Agent字段提取功能测试")
    asyncio.run(main())
