#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
股票数据工具使用示例脚本

该脚本演示了如何使用重构后的StockDataTool进行：
1. 单只股票数据查询
2. 批量股票数据查询
3. 不同参数配置的查询
4. 错误处理和资源管理

功能特点：
- 整合CCASS数据库和腾讯股价API
- 支持异步并发处理
- 符合BaseCapability接口规范
- 已禁用双模型验证，使用简化

作者: HKEX分析团队
版本: 1.0.0
"""

import asyncio
import sys
from pathlib import Path
from typing import Dict

# 添加项目根目录到Python路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from services.tools.stock_data_tool import StockDataTool
from services.agents.capabilities.base_capability import CapabilityResult


async def demo_single_stock_query():
    """
    演示单只股票数据查询
    
    查询指定股票的完整信息，包括：
    - 当前股价（港币）
    - 市值（港币）
    - 自由流通比例
    - CCASS 5日变化
    """
    print("=" * 60)
    print("📊 单只股票数据查询演示")
    print("=" * 60)

    tool = StockDataTool()

    try:
        # 查询腾讯控股 (00700)
        stock_code = "00700"
        print(f"\n🔍 正在查询股票: {stock_code} (腾讯控股)")

        result: CapabilityResult = await tool.execute(stock_code=stock_code, include_ccass=True, include_price=True,
            include_market_cap=True)

        if result.success:
            print(f"✅ 查询成功!")
            data = result.data

            print(f"\n📈 股票代码: {data.get('stock_code')}")
            print(f"💰 当前股价: {data.get('current_price_hkd')} HKD")
            print(f"🏢 市值: {data.get('market_cap_hkd')} HKD")
            print(f"📊 自由流通比例: {data.get('free_float_ratio')}")
            print(f"📉 CCASS 5日变化: {data.get('ccass_change_5d')}")
            print(f"🔗 数据来源: {data.get('data_sources')}")

            if result.metadata:
                print(f"ℹ️  工具元数据: {result.metadata}")
        else:
            print(f"❌ 查询失败: {result.error_message}")

    except Exception as e:
        print(f"💥 异常错误: {str(e)}")
    finally:
        tool.cleanup()


async def demo_batch_stock_query():
    """
    演示批量股票数据查询
    
    同时查询多只港股，展示并发处理能力
    """
    print("\n" + "=" * 60)
    print("📊 批量股票数据查询演示")
    print("=" * 60)

    tool = StockDataTool()

    try:
        # 选择多只热门港股
        stock_codes = ["00700",  # 腾讯控股
            "03690",  # 美团-W
            "09988",  # 阿里巴巴-SW
            "00939",  # 建设银行
            "00005"  # 汇丰控股
        ]

        print(f"\n🔍 正在批量查询 {len(stock_codes)} 只股票...")
        print(f"股票代码: {', '.join(stock_codes)}")

        batch_results: Dict[str, CapabilityResult] = await tool.batch_execute(stock_codes=stock_codes,
            include_ccass=True, include_price=True)

        print(f"\n📋 批量查询结果:")
        print("-" * 80)
        print(f"{'股票代码':<10} {'股价(HKD)':<12} {'市值':<15} {'流通比例':<10} {'状态':<10}")
        print("-" * 80)

        for stock_code, result in batch_results.items():
            if result.success:
                data = result.data
                price = data.get('current_price_hkd', 'N/A')
                market_cap = data.get('market_cap_hkd', 'N/A')
                float_ratio = data.get('free_float_ratio', 'N/A')
                status = "✅ 成功"
            else:
                price = market_cap = float_ratio = 'N/A'
                status = "❌ 失败"

            print(f"{stock_code:<10} {str(price):<12} {str(market_cap):<15} {str(float_ratio):<10} {status:<10}")

        # 统计结果
        success_count = sum(1 for r in batch_results.values() if r.success)
        print(f"\n📊 查询统计: {success_count}/{len(stock_codes)} 成功")

    except Exception as e:
        print(f"💥 异常错误: {str(e)}")
    finally:
        tool.cleanup()


async def demo_custom_query_options():
    """
    演示自定义查询选项
    
    展示如何配置不同的数据获取选项
    """
    print("\n" + "=" * 60)
    print("⚙️  自定义查询选项演示")
    print("=" * 60)

    tool = StockDataTool()
    stock_code = "00339"  # 中国生物制药

    try:
        # 选项1: 仅获取股价数据
        print(f"\n🔍 选项1: 仅获取股价数据 ({stock_code})")
        result1 = await tool.execute(stock_code=stock_code, include_ccass=False, include_price=True,
            include_market_cap=False)

        if result1.success:
            print(f"  💰 当前股价: {result1.data.get('current_price_hkd')} HKD")
        else:
            print(f"  ❌ 查询失败: {result1.error_message}")

        # 选项2: 仅获取CCASS数据
        print(f"\n🔍 选项2: 仅获取CCASS数据 ({stock_code})")
        result2 = await tool.execute(stock_code=stock_code, include_ccass=True, include_price=False,
            include_market_cap=False)

        if result2.success:
            data = result2.data
            print(f"  📊 自由流通比例: {data.get('free_float_ratio')}")
            print(f"  📉 CCASS 5日变化: {data.get('ccass_change_5d')}")
        else:
            print(f"  ❌ 查询失败: {result2.error_message}")

        # 选项3: 完整数据获取
        print(f"\n🔍 选项3: 完整数据获取 ({stock_code})")
        result3 = await tool.execute(stock_code=stock_code, include_ccass=True, include_price=True,
            include_market_cap=True)

        if result3.success:
            data = result3.data
            print(f"  💰 当前股价: {data.get('current_price_hkd')} HKD")
            print(f"  🏢 市值: {data.get('market_cap_hkd')} HKD")
            print(f"  📊 自由流通比例: {data.get('free_float_ratio')}")
            print(f"  📉 CCASS 5日变化: {data.get('ccass_change_5d')}")
            print(f"  🔗 数据来源: {data.get('data_sources')}")
        else:
            print(f"  ❌ 查询失败: {result3.error_message}")

    except Exception as e:
        print(f"💥 异常错误: {str(e)}")
    finally:
        tool.cleanup()


async def demo_error_handling():
    """
    演示错误处理机制
    
    展示如何处理各种可能的错误情况
    """
    print("\n" + "=" * 60)
    print("⚠️  错误处理机制演示")
    print("=" * 60)

    tool = StockDataTool()

    try:
        # 测试无效股票代码
        print(f"\n🔍 测试1: 无效股票代码")
        invalid_codes = ["99999", "INVALID", ""]

        for code in invalid_codes:
            if not code:
                print(f"  🧪 测试空股票代码...")
                continue
            else:
                print(f"  🧪 测试无效代码: {code}")

            result = await tool.execute(stock_code=code)

            if result.success:
                print(f"    ✅ 意外成功: {result.data}")
            else:
                print(f"    ❌ 预期失败: {result.error_message}")

        # 测试网络连接问题模拟
        print(f"\n🔍 测试2: 资源清理验证")
        test_codes = ["00700", "00005"]

        for code in test_codes:
            result = await tool.execute(stock_code=code)
            print(f"  📊 {code}: {'✅ 成功' if result.success else '❌ 失败'}")

    except Exception as e:
        print(f"💥 捕获异常: {type(e).__name__}: {str(e)}")
    finally:
        print(f"\n🧹 执行资源清理...")
        tool.cleanup()
        print(f"✅ 清理完成")


async def main():
    """
    主函数 - 执行所有演示
    """
    print("🚀 股票数据工具使用演示脚本")
    print(f"📍 项目路径: {project_root}")
    print(f"⏰ 开始时间: {asyncio.get_event_loop().time():.2f}s")

    try:
        # 执行各种演示
        await demo_single_stock_query()
        await demo_batch_stock_query()
        await demo_custom_query_options()
        await demo_error_handling()

        print("\n" + "=" * 60)
        print("🎉 所有演示执行完成!")
        print("=" * 60)

    except KeyboardInterrupt:
        print(f"\n⏹️  用户中断执行")
    except Exception as e:
        print(f"\n💥 主函数异常: {type(e).__name__}: {str(e)}")
    finally:
        print(f"\n👋 感谢使用股票数据工具演示脚本!")


if __name__ == "__main__":
    # 运行演示脚本
    asyncio.run(main())
