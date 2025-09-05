#!/usr/bin/env python3
"""
配股专家V1测试脚本

测试基于8个专门提取器的新一代配股分析引擎的功能和性能。

使用方法:
    python3 scripts/test_placement_expert_v1.py <stock_code>

示例:
    python3 scripts/test_placement_expert_v1.py 00339
    python3 scripts/test_placement_expert_v1.py 00339 00700 01398

作者: HKEX分析团队
版本: 1.0.0
"""

import asyncio
import logging
import sys
import time
from typing import Dict, Any

# 添加项目根目录到Python路径
sys.path.append('.')

from services.agents.placement_expert_v1 import PlacementExpertV1
from services.llm.siliconflow_chat import SiliconFlowChatClient

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class PlacementExpertV1Tester:
    """配股专家V1测试器"""

    def __init__(self):
        """初始化测试器"""
        self.llm_client = SiliconFlowChatClient()
        self.expert = PlacementExpertV1(llm_client=self.llm_client)

    async def test_single_analysis(self, stock_code: str) -> Dict[str, Any]:
        """测试单个股票的配股分析"""
        try:
            logger.info(f"开始测试配股专家V1分析: {stock_code}")
            start_time = time.time()

            # 执行分析
            result = await self.expert.placement_analysis_v1(stock_code=stock_code)

            end_time = time.time()
            duration = end_time - start_time

            # 输出测试结果
            self._display_test_results(stock_code, result, duration)

            return result

        except Exception as e:
            logger.error(f"测试分析失败: {stock_code}, 错误: {e}")
            return {"error": f"测试失败: {str(e)}"}

    def _display_test_results(self, stock_code: str, result: Dict[str, Any], duration: float):
        """显示测试结果"""
        print("\n" + "="*80)
        print(f"📊 配股专家V1测试结果 - {stock_code}")
        print("="*80)

        if "error" in result:
            print(f"❌ 分析失败: {result['error']}")
            return

        # 分析摘要
        analysis_summary = result.get('analysis_summary', {})
        print(f"\n🏢 公司信息:")
        print(f"  公司名称: {analysis_summary.get('company_name', 'N/A')}")
        print(f"  股票代码: {analysis_summary.get('stock_code', 'N/A')}")
        print(f"  分析时间: {analysis_summary.get('analysis_time', 'N/A')}")
        print(f"  分析用时: {analysis_summary.get('analysis_duration', 'N/A')}")
        print(f"  数据来源: {analysis_summary.get('data_source', 'N/A')}")
        print(f"  架构版本: {analysis_summary.get('architecture', 'N/A')}")

        # 性能指标
        performance_metrics = result.get('performance_metrics', {})
        print(f"\n📈 性能指标:")
        print(f"  总字段数: {performance_metrics.get('total_fields', 0)}")
        print(f"  成功字段: {performance_metrics.get('successful_fields', 0)}")
        print(f"  完整率: {performance_metrics.get('completeness_rate', 0):.1%}")
        print(f"  分析用时: {performance_metrics.get('analysis_duration', 0):.1f}秒")
        print(f"  提取器数: {performance_metrics.get('extractors_used', 0)}")

        # 提取结果
        extraction_results = result.get('extraction_results', {})

        # 基础信息
        basic_info = extraction_results.get('basic_info', {})
        print(f"\n🏗️ 基础信息 (ClickHouse直取):")
        for key, value in basic_info.items():
            if value and value != "字段未找到":
                print(f"  {key}: {value}")

        # 专业字段
        professional_fields = extraction_results.get('professional_fields', {})
        print(f"\n🔬 专业字段 (LLM并行提取):")
        for group_name, group_data in professional_fields.items():
            if group_data:
                print(f"\n  📋 {group_name}:")
                for field_name, field_value in group_data.items():
                    if field_value and field_value != "字段未找到":
                        print(f"    ✅ {field_name}: {field_value}")
                    else:
                        print(f"    ❌ {field_name}: 字段未找到")

        # 分析报告
        analysis_report = result.get('analysis_report', {})
        if analysis_report:
            print(f"\n📝 智能分析报告:")
            print(f"  分析质量: {analysis_report.get('analysis_quality', 'N/A')}")

            investment_rec = analysis_report.get('investment_recommendation', '')
            if investment_rec:
                print(f"\n  💡 投资建议:")
                print(f"    {investment_rec}")

            risk_assessment = analysis_report.get('risk_assessment', '')
            if risk_assessment:
                print(f"\n  ⚠️ 风险评估:")
                print(f"    {risk_assessment}")

            market_impact = analysis_report.get('market_impact', '')
            if market_impact:
                print(f"\n  📊 市场影响:")
                print(f"    {market_impact}")

            key_observations = analysis_report.get('key_observations', '')
            if key_observations:
                print(f"\n  🔍 关键观察:")
                print(f"    {key_observations}")

        print(f"\n⏱️ 总测试用时: {duration:.1f}秒")
        print("="*80)

    async def test_performance_comparison(self, stock_codes: list) -> Dict[str, Any]:
        """性能对比测试"""
        try:
            logger.info(f"开始性能对比测试，测试股票: {stock_codes}")

            results = {}
            total_start_time = time.time()

            for stock_code in stock_codes:
                logger.info(f"测试股票: {stock_code}")
                result = await self.test_single_analysis(stock_code)
                results[stock_code] = result

                # 短暂暂停避免API限制
                await asyncio.sleep(1)

            total_duration = time.time() - total_start_time

            # 统计结果
            self._display_performance_summary(results, total_duration)

            return results

        except Exception as e:
            logger.error(f"性能对比测试失败: {e}")
            return {"error": f"性能测试失败: {str(e)}"}

    def _display_performance_summary(self, results: Dict[str, Any], total_duration: float):
        """显示性能摘要"""
        print("\n" + "="*80)
        print("🚀 配股专家V1性能摘要")
        print("="*80)

        successful_tests = 0
        total_completeness = 0
        total_analysis_time = 0

        for stock_code, result in results.items():
            if "error" not in result:
                successful_tests += 1
                performance = result.get('performance_metrics', {})
                total_completeness += performance.get('completeness_rate', 0)
                total_analysis_time += performance.get('analysis_duration', 0)

        if successful_tests > 0:
            avg_completeness = total_completeness / successful_tests
            avg_analysis_time = total_analysis_time / successful_tests

            print(f"测试股票数: {len(results)}")
            print(f"成功测试: {successful_tests}")
            print(f"平均完整率: {avg_completeness:.1%}")
            print(f"平均分析时间: {avg_analysis_time:.1f}秒")
            print(f"总测试时间: {total_duration:.1f}秒")

            # 性能评级
            if avg_completeness >= 0.8 and avg_analysis_time <= 20:
                performance_rating = "优秀 🌟"
            elif avg_completeness >= 0.7 and avg_analysis_time <= 30:
                performance_rating = "良好 👍"
            elif avg_completeness >= 0.6 and avg_analysis_time <= 45:
                performance_rating = "一般 👌"
            else:
                performance_rating = "需改进 ⚡"

            print(f"性能评级: {performance_rating}")
        else:
            print("❌ 所有测试均失败")

        print("="*80)

    async def test_00339_real_case(self) -> Dict[str, Any]:
        """专门测试00339的真实案例"""
        print("\n" + "🎯"*40)
        print("🎯 00339配股真实案例深度测试")
        print("🎯"*40)

        stock_code = "00339"
        result = await self.test_single_analysis(stock_code)

        # 额外的00339专项验证
        if "error" not in result:
            self._validate_00339_specific_requirements(result)

        return result

    def _validate_00339_specific_requirements(self, result: Dict[str, Any]):
        """验证00339的特定需求"""
        print(f"\n🔍 00339专项验证:")

        extraction_results = result.get('extraction_results', {})
        basic_info = extraction_results.get('basic_info', {})

        # 验证关键字段
        key_fields = ['配股价（港币）', '新股比例', '配售方式', '状态']
        for field in key_fields:
            value = basic_info.get(field, 'N/A')
            status = "✅" if value != 'N/A' and value != '字段未找到' else "❌"
            print(f"  {status} {field}: {value}")

        # 验证分析质量
        analysis_report = result.get('analysis_report', {})
        if analysis_report:
            quality = analysis_report.get('analysis_quality', 'N/A')
            print(f"  📊 分析质量: {quality}")

            # 检查是否有完整的分析内容
            has_investment_rec = bool(analysis_report.get('investment_recommendation'))
            has_risk_assessment = bool(analysis_report.get('risk_assessment'))
            has_market_impact = bool(analysis_report.get('market_impact'))

            print(f"  💡 投资建议: {'✅' if has_investment_rec else '❌'}")
            print(f"  ⚠️ 风险评估: {'✅' if has_risk_assessment else '❌'}")
            print(f"  📊 市场影响: {'✅' if has_market_impact else '❌'}")


async def main():
    """主函数"""
    if len(sys.argv) < 2:
        print("使用方法: python3 scripts/test_placement_expert_v1.py <stock_code> [stock_code2] ...")
        print("示例: python3 scripts/test_placement_expert_v1.py 00339")
        print("      python3 scripts/test_placement_expert_v1.py 00339 00700 01398")
        print("\n00339专项测试:")
        print("      python3 scripts/test_placement_expert_v1.py --00339")
        sys.exit(1)

    # 检查是否是00339专项测试
    if len(sys.argv) == 2 and sys.argv[1] == "--00339":
        tester = PlacementExpertV1Tester()
        await tester.test_00339_real_case()
        return

    stock_codes = sys.argv[1:]
    tester = PlacementExpertV1Tester()

    if len(stock_codes) == 1:
        # 单个股票测试
        await tester.test_single_analysis(stock_codes[0])
    else:
        # 多个股票性能对比测试
        await tester.test_performance_comparison(stock_codes)


if __name__ == "__main__":
    asyncio.run(main())
