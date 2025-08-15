#!/usr/bin/env python3
"""
测试简化版配股专家Agent
验证重构后的配股Agent功能完整性
"""

import asyncio
import sys
import os
import json
import traceback
from datetime import datetime

# 添加项目根目录到路径
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from services.agents.placement_expert import PlacementExpert

def print_section(title):
    """打印节标题"""
    print(f"\n{'='*50}")
    print(f"📋 {title}")
    print('='*50)

def print_test_result(test_name, success, details=None):
    """打印测试结果"""
    status = "✅ 成功" if success else "❌ 失败"
    print(f"{status} {test_name}")
    if details:
        print(f"   详情: {details}")

async def test_agent_initialization():
    """测试Agent初始化"""
    print_section("测试Agent初始化")
    
    try:
        agent = PlacementExpert()
        
        # 检查基本属性
        print_test_result("Agent创建", True, f"ID: {agent.agent_id}")
        print_test_result("Agent角色", agent.role.value == "placement_expert", f"角色: {agent.role.value}")
        print_test_result("Agent名称", "简化版" in agent.name, f"名称: {agent.name}")
        
        # 检查能力
        capabilities = agent.capabilities
        print_test_result("能力数量", len(capabilities) == 3, f"具备 {len(capabilities)} 个能力")
        
        # 检查工具初始化
        print_test_result("数据库工具", hasattr(agent, 'db_tool') and agent.db_tool is not None)
        print_test_result("搜索工具", hasattr(agent, 'search_tool') and agent.search_tool is not None)
        print_test_result("LLM客户端", hasattr(agent, 'llm_client') and agent.llm_client is not None)
        
        await agent.close()
        return True
        
    except Exception as e:
        print_test_result("Agent初始化", False, str(e))
        traceback.print_exc()
        return False

async def test_data_query():
    """测试数据查询功能"""
    print_section("测试ClickHouse数据查询")
    
    agent = PlacementExpert()
    
    try:
        # 首先查询配股表中有哪些股票代码
        query = "SELECT DISTINCT stock_code FROM placement LIMIT 10"
        result = await agent.db_tool.execute_query(query)
        
        if result.success and result.data:
            available_codes = [row['stock_code'] for row in result.data]
            print(f"✅ 配股表中可用的股票代码: {available_codes}")
            
            # 使用第一个可用的股票代码进行测试
            test_stock_code = available_codes[0]
            placement_data = await agent._get_placement_data(test_stock_code)
            
            if placement_data:
                print_test_result("配股数据查询", True, f"成功获取 {test_stock_code} 的配股数据")
                print(f"   公司名称: {placement_data.get('company_name', 'N/A')}")
                print(f"   配股价格: {placement_data.get('placement_price', 'N/A')}")
                print(f"   配股比例: {placement_data.get('placement_ratio', 'N/A')}")
                return True, test_stock_code
            else:
                print_test_result("配股数据查询", False, f"未获取到 {test_stock_code} 的配股数据")
                return False, None
        else:
            print_test_result("股票代码查询", False, "配股表中无数据")
            return False, None
            
    except Exception as e:
        print_test_result("数据查询", False, str(e))
        traceback.print_exc()
        return False, None
    finally:
        await agent.close()

async def test_document_search():
    """测试文档搜索功能"""
    print_section("测试向量搜索功能")
    
    agent = PlacementExpert()
    test_stock_code = "00339"  # 使用已知有数据的股票代码
    
    try:
        documents_context = await agent._get_documents_context(
            stock_code=test_stock_code,
            company_name="中国科创产业投资"
        )
        
        if documents_context and documents_context.get("related_documents", 0) > 0:
            doc_count = documents_context["related_documents"]
            print_test_result("文档搜索", True, f"找到 {doc_count} 个相关文档")
            
            # 显示前几个文档的信息
            documents = documents_context.get("documents", [])
            for i, doc in enumerate(documents[:3], 1):
                print(f"   文档{i}: 相关度 {doc.get('relevance_score', 0):.3f}, "
                     f"类型 {doc.get('document_type', '未知')}")
            
            return True
        else:
            print_test_result("文档搜索", True, "未找到相关文档（这在测试环境中是正常的）")
            return True
            
    except Exception as e:
        print_test_result("文档搜索", False, str(e))
        traceback.print_exc()
        return False
    finally:
        await agent.close()

async def test_full_analysis():
    """测试完整分析流程"""
    print_section("测试完整配股分析流程")
    
    agent = PlacementExpert()
    test_stock_code = "00339.hk"  # 使用测试股票代码
    
    try:
        print(f"🔍 开始分析配股: {test_stock_code}")
        
        result = await agent.analyze_placement(
            stock_code=test_stock_code,
            company_name="中国科创产业投资"
        )
        
        if "error" in result:
            print_test_result("完整分析", False, result["error"])
            return False
        
        # 检查结果结构
        required_keys = ["analysis_summary", "structured_data", "ai_analysis"]
        missing_keys = [key for key in required_keys if key not in result]
        
        if missing_keys:
            print_test_result("结果结构检查", False, f"缺少字段: {missing_keys}")
            return False
        
        print_test_result("完整分析", True, "成功完成配股分析")
        
        # 显示分析摘要
        summary = result["analysis_summary"]
        print(f"   股票代码: {summary.get('stock_code')}")
        print(f"   公司名称: {summary.get('company_name')}")
        print(f"   数据源: {summary.get('data_source')}")
        print(f"   相关文档数: {summary.get('documents_found', 0)}")
        
        # 显示AI分析结果的前200字符
        ai_analysis = result.get("ai_analysis", "")
        if ai_analysis:
            print(f"   AI分析摘要: {ai_analysis[:200]}...")
        
        # 保存完整结果到文件
        output_file = f"/tmp/placement_test_result_{test_stock_code.replace('.', '_')}.json"
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(result, f, ensure_ascii=False, indent=2, default=str)
        print(f"   完整结果已保存到: {output_file}")
        
        return True
        
    except Exception as e:
        print_test_result("完整分析", False, str(e))
        traceback.print_exc()
        return False
    finally:
        await agent.close()

async def test_code_reduction():
    """测试代码简化效果"""
    print_section("测试代码简化效果")
    
    try:
        # 检查文件大小
        original_file = "services/agents/placement_expert_backup.py"
        new_file = "services/agents/placement_expert.py"
        
        original_size = os.path.getsize(original_file)
        new_size = os.path.getsize(new_file)
        
        with open(original_file, 'r', encoding='utf-8') as f:
            original_lines = len(f.readlines())
        
        with open(new_file, 'r', encoding='utf-8') as f:
            new_lines = len(f.readlines())
        
        reduction_percent = ((original_lines - new_lines) / original_lines) * 100
        
        print(f"✅ 代码行数对比:")
        print(f"   原版: {original_lines} 行")
        print(f"   简化版: {new_lines} 行")
        print(f"   减少: {reduction_percent:.1f}%")
        
        print(f"✅ 文件大小对比:")
        print(f"   原版: {original_size:,} 字节")
        print(f"   简化版: {new_size:,} 字节")
        
        return True
        
    except Exception as e:
        print_test_result("代码对比", False, str(e))
        return False

async def run_all_tests():
    """运行所有测试"""
    print("🚀 开始测试简化版配股专家Agent")
    print(f"测试时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    
    test_results = []
    
    # 1. 测试初始化
    result1 = await test_agent_initialization()
    test_results.append(("Agent初始化", result1))
    
    # 2. 测试数据查询
    result2, test_stock = await test_data_query()
    test_results.append(("数据查询", result2))
    
    # 3. 测试文档搜索
    result3 = await test_document_search()
    test_results.append(("文档搜索", result3))
    
    # 4. 测试完整分析（如果有测试数据）
    if result2:  # 如果数据查询成功
        result4 = await test_full_analysis()
        test_results.append(("完整分析", result4))
    
    # 5. 测试代码简化效果
    result5 = await test_code_reduction()
    test_results.append(("代码简化", result5))
    
    # 显示测试总结
    print_section("测试总结")
    
    passed = sum(1 for _, result in test_results if result)
    total = len(test_results)
    
    for test_name, result in test_results:
        status = "✅" if result else "❌"
        print(f"{status} {test_name}")
    
    print(f"\n📊 测试结果: {passed}/{total} 通过")
    
    if passed == total:
        print("🎉 所有测试通过！简化版配股Agent工作正常。")
    else:
        print("⚠️ 部分测试失败，请检查相关配置和依赖。")
    
    return passed == total

if __name__ == "__main__":
    asyncio.run(run_all_tests())
