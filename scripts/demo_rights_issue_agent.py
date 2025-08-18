#!/usr/bin/env python3
"""
重构后供股Agent使用示例脚本

此脚本展示如何使用模块化重构后的RightsIssueExpert Agent，
包括单个分析、批量处理、错误处理等功能。

作者: HKEX分析团队
版本: 1.0.0 (模块化版本)
"""

import asyncio
import sys
import logging
from datetime import datetime
from typing import List, Dict, Any
import json

# 添加项目根路径到Python路径
sys.path.append('.')

from services.agents.rights_issue_expert import RightsIssueExpert

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


async def single_analysis_demo(stock_code: str, company_name: str = None, announcement_date: str = None):
    """
    单个股票供股分析示例
    
    Args:
        stock_code: 股票代码 (如 "00001")
        company_name: 公司名称 (可选)
        announcement_date: 公告日期 (可选, 格式: YYYY-MM-DD)
    """
    print(f"\n{'='*60}")
    print(f"🔍 开始分析股票: {stock_code}")
    print(f"{'='*60}")
    
    agent = None
    try:
        # 初始化模块化Agent
        agent = RightsIssueExpert()
        print("✅ Agent初始化成功")
        
        # 显示Agent能力
        print(f"\n📋 Agent能力模块 ({len(agent.capabilities)}个):")
        for i, capability in enumerate(agent.capabilities, 1):
            print(f"  {i}. {capability.name}: {capability.description}")
        
        # 执行供股分析
        print(f"\n🚀 开始执行4阶段模块化分析...")
        result = await agent.analyze_rights_issue(
            stock_code=stock_code,
            company_name=company_name,
            announcement_date=announcement_date
        )
        
        # 检查分析结果
        if "error" in result:
            print(f"❌ 分析失败: {result['error']}")
            return
        
        # 展示分析结果
        print_analysis_results(result)
        
        # 保存结果到文件
        save_results_to_file(stock_code, result)
        
        print("\n✅ 分析完成!")
        
    except Exception as e:
        logger.error(f"分析过程出错: {e}")
        print(f"❌ 分析异常: {str(e)}")
    finally:
        # 清理Agent资源
        if agent:
            await agent.close()
            print("🧹 Agent资源清理完成")


def print_analysis_results(result: Dict[str, Any]):
    """打印分析结果摘要"""
    print(f"\n{'='*50}")
    print("📊 分析结果摘要")
    print(f"{'='*50}")
    
    # 基本信息
    analysis_summary = result.get('analysis_summary', {})
    print(f"📈 股票代码: {analysis_summary.get('stock_code', 'N/A')}")
    print(f"🏢 公司名称: {analysis_summary.get('company_name', 'N/A')}")
    print(f"⏰ 分析时间: {analysis_summary.get('analysis_time', 'N/A')}")
    print(f"🔧 数据源: {analysis_summary.get('data_source', 'N/A')}")
    
    # 各模块执行状态
    capability_results = result.get('capability_results', {})
    print(f"\n📋 模块执行状态:")
    print(f"  • 结构化数据: {'✅' if capability_results.get('structured_success') else '❌'}")
    print(f"  • 财务数据分析: {'✅' if capability_results.get('financial_success') else '❌'}")
    print(f"  • 流程结果分析: {'✅' if capability_results.get('process_success') else '❌'}")
    print(f"  • 综合汇总分析: {'✅' if capability_results.get('summary_success') else '❌'}")
    
    # 数据字段统计
    structured_data = result.get('structured_data', {})
    financial_data = result.get('financial_data', {})
    process_data = result.get('process_data', {})
    
    print(f"\n📊 数据字段统计:")
    print(f"  • 结构化字段: {len(structured_data)} 个")
    print(f"  • 财务字段: {len(financial_data)} 个")
    print(f"  • 流程字段: {len(process_data)} 个")
    
    # 关键财务数据示例（如果有的话）
    if financial_data:
        print(f"\n💰 关键财务数据示例:")
        key_financial_fields = [
            "供股价（港元）", "供股比例", "募资总额（毛额，港元）",
            "供股前已发行股本（股）", "供股后已发行股本（股）"
        ]
        for field in key_financial_fields:
            if field in financial_data:
                print(f"  • {field}: {financial_data[field]}")
    
    # 最终报告摘要（如果有的话）
    final_report = result.get('final_report', {})
    if final_report and not isinstance(final_report, dict) or "error" not in final_report:
        print(f"\n📋 最终报告:")
        if isinstance(final_report, str):
            # 如果是字符串，显示前200字符
            print(f"  {final_report[:200]}{'...' if len(final_report) > 200 else ''}")
        elif isinstance(final_report, dict):
            # 如果是字典，显示关键信息
            for key, value in list(final_report.items())[:5]:
                print(f"  • {key}: {value}")


def save_results_to_file(stock_code: str, result: Dict[str, Any]):
    """保存分析结果到文件"""
    try:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"analysis_results_{stock_code}_{timestamp}.json"
        
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(result, f, ensure_ascii=False, indent=2, default=str)
        
        print(f"💾 结果已保存到: {filename}")
        
    except Exception as e:
        logger.warning(f"保存结果文件失败: {e}")


async def batch_analysis_demo(stock_codes: List[str]):
    """
    批量供股分析示例
    
    Args:
        stock_codes: 股票代码列表
    """
    print(f"\n{'='*60}")
    print(f"📊 批量分析模式 - 共 {len(stock_codes)} 只股票")
    print(f"{'='*60}")
    
    agent = None
    results = {}
    
    try:
        # 初始化Agent（复用同一个实例）
        agent = RightsIssueExpert()
        print("✅ Agent初始化成功")
        
        # 逐个分析
        for i, stock_code in enumerate(stock_codes, 1):
            print(f"\n🔍 [{i}/{len(stock_codes)}] 分析股票: {stock_code}")
            
            try:
                result = await agent.analyze_rights_issue(stock_code=stock_code)
                
                if "error" in result:
                    print(f"  ❌ 失败: {result['error']}")
                    results[stock_code] = {"status": "failed", "error": result["error"]}
                else:
                    print(f"  ✅ 成功")
                    # 提取关键指标
                    capability_results = result.get('capability_results', {})
                    success_count = sum(1 for success in capability_results.values() if success)
                    results[stock_code] = {
                        "status": "success",
                        "modules_success": f"{success_count}/{len(capability_results)}",
                        "data_fields": {
                            "structured": len(result.get('structured_data', {})),
                            "financial": len(result.get('financial_data', {})),
                            "process": len(result.get('process_data', {}))
                        }
                    }
                    
            except Exception as e:
                print(f"  ❌ 异常: {str(e)}")
                results[stock_code] = {"status": "exception", "error": str(e)}
                
        # 显示批量分析汇总
        print_batch_summary(results)
        
    except Exception as e:
        logger.error(f"批量分析出错: {e}")
        print(f"❌ 批量分析异常: {str(e)}")
    finally:
        if agent:
            await agent.close()
            print("🧹 Agent资源清理完成")


def print_batch_summary(results: Dict[str, Dict]):
    """打印批量分析汇总"""
    print(f"\n{'='*50}")
    print("📊 批量分析汇总")
    print(f"{'='*50}")
    
    total = len(results)
    success = sum(1 for r in results.values() if r["status"] == "success")
    failed = sum(1 for r in results.values() if r["status"] == "failed")
    exception = sum(1 for r in results.values() if r["status"] == "exception")
    
    print(f"📈 总体统计:")
    print(f"  • 总数: {total}")
    print(f"  • 成功: {success} ({success/total*100:.1f}%)")
    print(f"  • 失败: {failed} ({failed/total*100:.1f}%)")
    print(f"  • 异常: {exception} ({exception/total*100:.1f}%)")
    
    print(f"\n📋 详细结果:")
    for stock_code, result in results.items():
        status_icon = {"success": "✅", "failed": "❌", "exception": "⚠️"}[result["status"]]
        print(f"  {status_icon} {stock_code}: {result['status']}")
        if result["status"] == "success":
            modules = result.get("modules_success", "N/A")
            fields = result.get("data_fields", {})
            print(f"     模块成功: {modules}, 字段数: S{fields.get('structured',0)}/F{fields.get('financial',0)}/P{fields.get('process',0)}")


async def capability_test_demo():
    """
    能力模块独立测试示例
    """
    print(f"\n{'='*60}")
    print("🧪 能力模块独立测试")
    print(f"{'='*60}")
    
    agent = None
    try:
        agent = RightsIssueExpert()
        print("✅ Agent初始化成功")
        
        # 测试各个能力模块
        print(f"\n📋 能力模块列表:")
        for i, capability in enumerate(agent.capabilities, 1):
            print(f"  {i}. {capability.name}")
            print(f"     描述: {capability.description}")
            print(f"     输入: {', '.join(capability.input_types)}")
            print(f"     输出: {', '.join(capability.output_types)}")
            print()
        
        # 检查能力模块实例
        print(f"📦 能力模块实例检查:")
        modules = [
            ("structured_data_capability", "StructuredDataCapability"),
            ("financial_data_capability", "FinancialDataCapability"),
            ("process_result_capability", "ProcessResultCapability"),
            ("summary_capability", "SummaryCapability")
        ]
        
        for attr_name, expected_class in modules:
            if hasattr(agent, attr_name):
                module = getattr(agent, attr_name)
                actual_class = type(module).__name__
                status = "✅" if actual_class == expected_class else "❌"
                print(f"  {status} {attr_name}: {actual_class}")
            else:
                print(f"  ❌ {attr_name}: 不存在")
        
    except Exception as e:
        print(f"❌ 能力测试异常: {str(e)}")
    finally:
        if agent:
            await agent.close()


async def main():
    """主函数 - 演示各种使用场景"""
    print("🚀 重构后供股Agent使用示例")
    print("=" * 60)

    # 场景1: 单个分析
    print("\n📍 场景1: 单个股票分析")
    await single_analysis_demo(
        stock_code="01529",
        company_name="樂氏國際控股",
    )

    # # 场景2: 能力模块测试
    # print("\n📍 场景2: 能力模块测试")
    # await capability_test_demo()

    # # 场景3: 批量分析汇总
    # print("\n📍 场景3: 批量分析")
    # test_stock_codes = ["00339", "00200", "00745"]
    # await batch_analysis_demo(test_stock_codes)

    print(f"\n{'='*60}")
    print("🎉 所有示例执行完成!")
    print("=" * 60)


if __name__ == "__main__":
    # 运行示例
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n⚠️ 用户中断执行")
    except Exception as e:
        print(f"\n❌ 程序异常: {str(e)}")
        logger.error(f"程序执行失败: {e}")