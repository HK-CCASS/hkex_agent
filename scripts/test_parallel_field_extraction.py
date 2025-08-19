#!/usr/bin/env python3
"""
并行字段提取集成测试脚本

测试新的9组混合提取架构：
1. 基础信息组：ClickHouse直接查询（瞬时完成，21个字段）
2. 专业字段组：8组并行LLM智能提取（35个字段）
3. 验证85-90%完整率目标
4. 测试混合架构的性能优势

使用方法：
python scripts/test_parallel_field_extraction.py [股票代码]

作者: HKEX分析团队
版本: 2.0.0
"""

import asyncio
import logging
import os
import sys
import time
from datetime import datetime
from typing import Dict, Any

# 添加项目路径
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from services.agents.capabilities.field_category_extractor import FieldCategoryExtractor

# 配置日志
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[logging.StreamHandler(), logging.FileHandler('parallel_extraction_test.log')])
logger = logging.getLogger(__name__)


class ParallelExtractionTester:
    """并行字段提取测试器"""

    def __init__(self):
        # 初始化字段分类提取器（启用多路径搜索增强覆盖率）
        self.field_extractor = FieldCategoryExtractor(enable_multipath_search=True)
        self.test_results = []

    async def run_comprehensive_test(self, stock_code: str = "00200") -> Dict[str, Any]:
        """运行全面的并行提取测试"""

        logger.info(f"🚀 开始并行字段提取综合测试 - 股票代码: {stock_code}")
        logger.info("=" * 80)

        # # 测试1: 基础集成测试
        # logger.info("📋 测试1: 基础集成测试")
        # integration_result = await self._test_integration(stock_code)
        #
        # # 测试2: 并行性能测试
        # logger.info("⚡ 测试2: 并行性能测试")
        # performance_result = await self._test_parallel_performance(stock_code)

        # 测试3: 字段完整率测试
        logger.info("📊 测试3: 字段完整率测试")
        completeness_result = await self._test_field_completeness(stock_code)
        #
        # # 测试4: 错误处理测试
        # logger.info("🛡️ 测试4: 错误处理测试")
        # error_handling_result = await self._test_error_handling()

        # # 生成综合报告
        # comprehensive_result = self._generate_comprehensive_report(stock_code, integration_result, performance_result,
        #     completeness_result, error_handling_result)
        #
        # logger.info("✅ 并行字段提取综合测试完成")
        # logger.info("=" * 80)
        # comprehensive_result = []

        return completeness_result

    async def _test_integration(self, stock_code: str) -> Dict[str, Any]:
        """测试9个提取器的集成情况"""
        try:
            logger.info("  🔧 检查提取器初始化状态...")

            # 检查提取器初始化状态
            extractor_status = {}
            for name, info in self.field_extractor.extractors.items():
                instance = info.get('instance')
                extractor_status[name] = {'initialized': instance is not None, 'class_name': info.get('class_name'),
                    'field_count': info.get('field_count')}

                status = "✅ 已初始化" if instance else "❌ 未初始化"
                logger.info(f"    {info.get('class_name')}: {status} ({info.get('field_count')}个字段)")

            # 统计初始化情况
            total_extractors = len(extractor_status)
            initialized_count = sum(1 for status in extractor_status.values() if status['initialized'])

            logger.info(f"  📈 提取器初始化统计: {initialized_count}/{total_extractors} 个已初始化")

            return {'test_name': '基础集成测试', 'success': True, 'extractor_status': extractor_status,
                'initialization_rate': initialized_count / total_extractors, 'total_extractors': total_extractors,
                'initialized_extractors': initialized_count}

        except Exception as e:
            logger.error(f"  ❌ 集成测试失败: {e}")
            return {'test_name': '基础集成测试', 'success': False, 'error': str(e)}

    async def _test_parallel_performance(self, stock_code: str) -> Dict[str, Any]:
        """测试并行性能"""
        try:
            logger.info("  ⏱️ 开始并行性能测试...")

            # 记录开始时间
            start_time = time.time()

            # 执行完整的9组并行提取
            result = await self.field_extractor.extract_all_fields(stock_code)

            # 计算总耗时
            end_time = time.time()
            total_time = end_time - start_time

            # 分析性能数据
            extraction_stats = result.get('extraction_statistics', {})
            quality_report = result.get('quality_report', {})

            logger.info(f"  🎯 混合提取完成!")
            logger.info(f"    ⏰ 总耗时: {total_time:.2f}秒")
            logger.info(f"    🔢 LLM调用次数: {extraction_stats.get('llm_calls_count', 0)} (基础信息无LLM)")
            logger.info(f"    🔀 并行组数: {extraction_stats.get('parallel_groups', 0)} (8组专业+1组基础)")
            logger.info(f"    📊 完整率: {quality_report.get('completeness_rate', 0):.1%}")

            # 计算平均每组处理时间
            parallel_groups = extraction_stats.get('parallel_groups', 1)
            avg_time_per_group = total_time / parallel_groups if parallel_groups > 0 else total_time

            return {'test_name': '混合架构性能测试', 'success': True, 'total_time_seconds': total_time,
                'llm_calls_count': extraction_stats.get('llm_calls_count', 0), 'parallel_groups': parallel_groups,
                'avg_time_per_group': avg_time_per_group,
                'completeness_rate': quality_report.get('completeness_rate', 0),
                'performance_rating': self._rate_performance(total_time, quality_report.get('completeness_rate', 0)),
                'architecture_note': '基础信息组使用ClickHouse瞬时查询，8个专业组使用LLM并行提取'}

        except Exception as e:
            logger.error(f"  ❌ 性能测试失败: {e}")
            return {'test_name': '混合架构性能测试', 'success': False, 'error': str(e)}

    async def _test_field_completeness(self, stock_code: str) -> Dict[str, Any]:
        """测试字段完整率"""
        try:
            logger.info("  📋 开始字段完整率测试...")

            # 执行字段提取
            result = await self.field_extractor.extract_all_fields(stock_code)

            if result.get('extraction_status') != 'completed':
                raise Exception(f"提取失败: {result.get('error', 'Unknown error')}")

            # 分析字段完整率
            extracted_fields = result.get('extracted_fields', {})
            quality_report = result.get('quality_report', {})

            # 按组统计字段
            extractor_results = result.get('extraction_statistics', {}).get('extractor_results', {})

            group_analysis = {}
            for group_name, group_result in extractor_results.items():
                fields_count = group_result.get('fields_count', 0)
                success = group_result.get('success', False)

                group_analysis[group_name] = {'success': success, 'fields_extracted': fields_count,
                    'extraction_rate': 'N/A' if not success else f"{fields_count}个字段"}

                status = "✅ 成功" if success else "❌ 失败"
                logger.info(f"    {group_name}: {status} ({fields_count}个字段)")

            # 整体统计
            total_fields = quality_report.get('total_fields', 56)  # 21个基础信息 + 35个专业字段
            successful_fields = quality_report.get('extracted_fields_count', 0)
            completeness_rate = quality_report.get('completeness_rate', 0)

            logger.info(f"  📊 字段完整率统计:")
            logger.info(f"    📝 总字段数: {total_fields} (21个基础信息 + 35个专业字段)")
            logger.info(f"    ✅ 成功提取: {successful_fields}")
            logger.info(f"    📈 完整率: {completeness_rate:.1%}")
            logger.info(f"    🎯 目标达成: {'✅ 是' if completeness_rate >= 0.85 else '❌ 否'}")
            logger.info(f"    💡 架构优势: 基础信息100%准确，专业字段智能提取")
            
            # 显示详细字段信息
            self._display_detailed_fields(extracted_fields)

            return {'test_name': '字段完整率测试', 'success': True, 'total_fields': total_fields,
                'successful_fields': successful_fields, 'completeness_rate': completeness_rate,
                'target_achieved': completeness_rate >= 0.85, 'group_analysis': group_analysis,
                'missing_required_fields': quality_report.get('missing_required_fields', [])}

        except Exception as e:
            logger.error(f"  ❌ 完整率测试失败: {e}")
            return {'test_name': '字段完整率测试', 'success': False, 'error': str(e)}

    async def _test_error_handling(self) -> Dict[str, Any]:
        """测试错误处理机制"""
        try:
            logger.info("  🛡️ 开始错误处理测试...")

            # 测试无效股票代码
            logger.info("    测试无效股票代码...")
            invalid_result = await self.field_extractor.extract_all_fields("INVALID")

            # 测试空股票代码
            logger.info("    测试空股票代码...")
            empty_result = await self.field_extractor.extract_all_fields("")

            # 分析错误处理情况
            error_tests = [('invalid_stock_code', invalid_result), ('empty_stock_code', empty_result)]

            error_handling_results = {}
            for test_name, test_result in error_tests:
                has_error = 'error' in test_result or test_result.get('extraction_status') == 'failed'
                error_handling_results[test_name] = {'handled_gracefully': has_error, 'result': test_result}

                status = "✅ 正确处理" if has_error else "❌ 未正确处理"
                logger.info(f"    {test_name}: {status}")

            return {'test_name': '错误处理测试', 'success': True, 'error_handling_results': error_handling_results}

        except Exception as e:
            logger.error(f"  ❌ 错误处理测试失败: {e}")
            return {'test_name': '错误处理测试', 'success': False, 'error': str(e)}

    def _rate_performance(self, total_time: float, completeness_rate: float) -> str:
        """评级性能表现（考虑混合架构优势）"""
        if total_time <= 20 and completeness_rate >= 0.9:
            return "🏆 优秀 - 混合架构性能卓越"
        elif total_time <= 40 and completeness_rate >= 0.85:
            return "👍 良好 - 基础信息瞬时+专业字段高效"
        elif total_time <= 80 and completeness_rate >= 0.8:
            return "👌 及格 - 基本达标"
        else:
            return "👎 需改进 - 性能或准确性不足"

    def _generate_comprehensive_report(self, stock_code: str, *test_results) -> Dict[str, Any]:
        """生成综合测试报告"""

        logger.info("📋 生成综合测试报告...")

        # 汇总测试结果
        all_tests_passed = all(result.get('success', False) for result in test_results if isinstance(result, dict))

        # 提取关键指标
        performance_result = test_results[1] if len(test_results) > 1 else {}
        completeness_result = test_results[2] if len(test_results) > 2 else {}

        total_time = performance_result.get('total_time_seconds', 0)
        completeness_rate = completeness_result.get('completeness_rate', 0)
        target_achieved = completeness_result.get('target_achieved', False)

        # 生成总体评估
        overall_rating = self._generate_overall_rating(all_tests_passed, total_time, completeness_rate, target_achieved)

        comprehensive_report = {'test_summary': {'stock_code': stock_code, 'test_time': datetime.now().isoformat(),
            'all_tests_passed': all_tests_passed, 'overall_rating': overall_rating},
            'key_metrics': {'extraction_time_seconds': total_time, 'completeness_rate': completeness_rate,
                'target_achieved': target_achieved,
                'performance_rating': performance_result.get('performance_rating', 'N/A')},
            'detailed_results': test_results}

        # 打印总结
        logger.info(f"📊 综合测试报告总结:")
        logger.info(f"  🎯 股票代码: {stock_code}")
        logger.info(f"  ⏰ 提取耗时: {total_time:.2f}秒")
        logger.info(f"  📈 完整率: {completeness_rate:.1%}")
        logger.info(f"  🎯 目标达成: {'✅ 是' if target_achieved else '❌ 否'}")
        logger.info(f"  🏆 总体评级: {overall_rating}")

        return comprehensive_report

    def _generate_overall_rating(self, all_tests_passed: bool, total_time: float, completeness_rate: float,
                                 target_achieved: bool) -> str:
        """生成总体评级（混合架构标准）"""
        if all_tests_passed and target_achieved and total_time <= 30:
            return "🏆 优秀 - 混合架构性能卓越，所有指标超标"
        elif all_tests_passed and completeness_rate >= 0.8 and total_time <= 60:
            return "👍 良好 - 基础信息瞬时+专业字段高效"
        elif all_tests_passed:
            return "👌 及格 - 功能正常但性能需优化"
        else:
            return "👎 不及格 - 存在严重问题，需要修复"

    def _display_detailed_fields(self, extracted_fields: Dict[str, Any]) -> None:
        """显示详细的字段提取信息"""
        
        logger.info("  🔍 详细字段提取信息:")
        logger.info("  " + "="*60)
        
        # 定义字段分组
        field_groups = {
            '📋 基础信息 (ClickHouse)': [
                '股票代码', '公司名称', '公告日期', '供股价（港币）', '供股价溢价(折让)文本', 
                '供股价溢价(折让)比例', '供股比例', '现价（港币）', '现价溢价(折让)文本', 
                '现价溢价(折让)比例', '合/拆/红股', '包销商', '除权日', '供股权开始买卖', 
                '供股权结束买卖', '最后付款', '公布结果', '派送日', '状态', '创建时间', '更新时间'
            ],
            '📊 股本结构': [
                '供股前已发行股本（股）', '供股后已发行股本（股）', '供股股份数量（股）', 
                '改前每手股数', '改后每手股数'
            ],
            '💰 财务数据': [
                '供股前每股净资产（港元）', '供股后每股净资产（港元）', '每股净资产摊薄额（港元）',
                '募资总额（毛额，港元）', '发行费用（港元）', '募资净额（港元）'
            ],
            '🎯 资金用途': [
                '资金用途', '投资方向', '偿还债务金额（港元）', '营运资金比例'
            ],
            '👥 股权结构': [
                'CCASS持股占比', '控股股东参与比例', '公众持股量', '机构投资者占比'
            ],
            '📅 时间节点': [
                '董事会批准日期', '股东大会批准日期', '招股章程寄发日期', 
                '权证/股证寄发日期', '股权登记日'
            ],
            '📈 供股结果': [
                '有效接纳份数', '有效接纳股份数（股）', '有效接纳占比', '超额认购倍数',
                '未获认购股份数（股）', '未认购占比', '未认购处理方式'
            ],
            '🏦 承销信息': [
                '承销股份数（股）', '承销费率', '承销费金额（港元）'
            ]
        }
        
        # 显示每个分组的字段
        for group_name, group_fields in field_groups.items():
            logger.info(f"  {group_name}:")
            extracted_count = 0
            total_count = len(group_fields)
            
            for field in group_fields:
                value = extracted_fields.get(field, "字段未找到")
                if value and value != "文档未提及" and value != "字段未找到":
                    extracted_count += 1
                    # 截断长文本
                    display_value = str(value)
                    if len(display_value) > 50:
                        display_value = display_value[:47] + "..."
                    logger.info(f"    ✅ {field}: {display_value}")
                else:
                    logger.info(f"    ❌ {field}: {value}")
            
            success_rate = extracted_count / total_count if total_count > 0 else 0
            logger.info(f"    📈 组完整率: {success_rate:.1%} ({extracted_count}/{total_count})")
            logger.info("")
        
        # 显示缺失的重要字段
        missing_important = []
        important_fields = ['股票代码', '公司名称', '公告日期', '供股价（港币）', '供股比例']
        for field in important_fields:
            value = extracted_fields.get(field, "")
            if not value or value == "文档未提及":
                missing_important.append(field)
        
        if missing_important:
            logger.info(f"  ⚠️  重要字段缺失: {', '.join(missing_important)}")
        else:
            logger.info(f"  ✅ 所有重要字段已提取")


async def main():
    """主测试函数"""

    # 获取股票代码参数
    stock_code = sys.argv[1] if len(sys.argv) > 1 else "0700"

    logger.info("🚀 启动混合架构字段提取集成测试")
    logger.info(f"测试股票代码: {stock_code}")
    logger.info("架构说明: 基础信息(ClickHouse瞬时) + 专业字段(LLM并行)")
    logger.info("=" * 80)

    try:
        # 创建测试器并运行测试
        tester = ParallelExtractionTester()
        result = await tester.run_comprehensive_test(stock_code)

        # 保存测试结果
        import json
        with open(f'parallel_extraction_test_result_{stock_code}_{int(time.time())}.json', 'w', encoding='utf-8') as f:
            json.dump(result, f, ensure_ascii=False, indent=2)

        logger.info("💾 测试结果已保存到文件")

        # 检查整体测试结果
        overall_rating = result.get('test_summary', {}).get('overall_rating', '')
        if "优秀" in overall_rating or "良好" in overall_rating:
            logger.info("🎉 测试成功通过!")
            return 0
        else:
            logger.warning("⚠️ 测试存在问题，需要进一步优化")
            return 1

    except Exception as e:
        logger.error(f"❌ 测试过程中发生错误: {e}")
        return 1


if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code)
