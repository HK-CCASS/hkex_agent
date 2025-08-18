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
import logging
import sys

# 配置日志 - 确保INFO级别消息能够输出
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')

# 强制重新配置root logger以解决配置冲突问题
root_logger = logging.getLogger()
root_logger.setLevel(logging.INFO)
if not root_logger.handlers:
    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s'))
    root_logger.addHandler(handler)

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
