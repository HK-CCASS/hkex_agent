#!/usr/bin/env python3
"""
简化版供股Agent演示脚本

展示重构后Agent的核心功能：
1. ClickHouse结构化数据查询
2. 向量搜索文档
3. LLM智能分析

作者: HKEX分析团队
版本: 1.0.0
"""

import asyncio
import json
import sys

# 添加项目路径
sys.path.append('/Users/ericp/PycharmProjects/hkex_agent')

from services.agents.rights_issue_expert import RightsIssueExpert


async def demo_simplified_agent():
    """演示简化版Agent的核心功能"""
    print("🏦 简化版供股Agent功能演示")
    print("=" * 50)
    
    agent = RightsIssueExpert()
    test_stock_code = "00339.hk"  # 使用真实数据
    
    try:
        print(f"📊 使用股票代码: {test_stock_code}")
        
        # 演示1: ClickHouse数据查询
        print("\n🗄️ 演示1: ClickHouse结构化数据查询")
        print("-" * 30)
        
        data = await agent.get_clickhouse_data(test_stock_code)
        if data:
            print("✅ 查询成功!")
            print(f"   公司名称: {data.get('company_name', 'N/A')}")
            print(f"   供股价格: {data.get('rights_price', 'N/A')} 港币")
            print(f"   供股比例: {data.get('rights_ratio', 'N/A')}")
            print(f"   公告日期: {data.get('announcement_date', 'N/A')}")
            print(f"   除权日期: {data.get('ex_rights_date', 'N/A')}")
            print(f"   当前状态: {data.get('status', 'N/A')}")
        else:
            print("❌ 未找到数据")
            return
        
        # 演示2: 向量搜索
        print("\n🔍 演示2: 向量搜索相关文档")
        print("-" * 30)
        
        docs = await agent.search_related_documents(test_stock_code, data.get('company_name'))
        print(f"📄 找到相关文档: {len(docs)} 个")
        
        # 演示3: LLM分析
        print("\n🤖 演示3: LLM智能分析")
        print("-" * 30)
        
        analysis = await agent.llm_analysis(data, docs)
        print("✅ LLM分析完成")
        print(f"📝 分析内容 ({len(analysis)} 字符):")
        print("=" * 40)
        print(analysis)
        print("=" * 40)
        
        # # 演示4: 完整分析流程
        # print("\n🔄 演示4: 完整分析流程")
        # print("-" * 30)
        #
        # result = await agent.analyze_rights_issue(test_stock_code, data.get('company_name'))
        #
        # if 'error' in result:
        #     print(f"❌ 完整分析失败: {result['error']}")
        # else:
        #     print("✅ 完整分析成功!")
        #
        #     # 显示分析摘要
        #     summary = result.get('analysis_summary', {})
        #     print(f"\n📊 分析摘要:")
        #     for key, value in summary.items():
        #         print(f"   {key}: {value}")
        #
        #     # 显示简化的输出结构
        #     print(f"\n📋 输出结构:")
        #     print(f"   - analysis_summary: 分析摘要信息")
        #     print(f"   - structured_data: ClickHouse结构化数据")
        #     print(f"   - related_documents_count: 相关文档数量 ({result.get('related_documents_count', 0)})")
        #     print(f"   - ai_analysis: LLM分析结果 ({len(result.get('ai_analysis', ''))} 字符)")
        #
        #     # 保存结果
        #     with open('/tmp/simplified_agent_demo.json', 'w', encoding='utf-8') as f:
        #         json.dump(result, f, ensure_ascii=False, indent=2, default=str)
        #     print(f"\n💾 完整结果已保存到: /tmp/simplified_agent_demo.json")
        #
        # print(f"\n🎉 演示完成!")
        # print(f"📈 重构成果: 从1941行代码简化到384行，保留核心功能")
        # print(f"⚡ 核心能力: 3个 (数据查询 + 文档搜索 + AI分析)")
        
    except Exception as e:
        print(f"❌ 演示失败: {e}")
        import traceback
        traceback.print_exc()
    finally:
        await agent.close()
        print("\n✅ 资源已清理")



if __name__ == "__main__":
    print("\n" + "=" * 50)
    asyncio.run(demo_simplified_agent())
