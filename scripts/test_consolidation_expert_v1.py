#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
合股专家V1测试脚本

用于测试合股专家Agent V1的各项功能，包括：
- 基础信息提取测试
- 专业字段提取测试
- 完整分析流程测试
- MCP工具接口测试

作者: HKEX分析团队
版本: 1.0.0
"""

import asyncio
import json
import logging
import sys
from datetime import datetime
from pathlib import Path

# 添加项目根目录到路径
sys.path.append(str(Path(__file__).parent.parent))

from services.agents.consolidation_expert_v1 import ConsolidationExpertV1
from hkex_mcp.tools.consolidation_expert_tools import ConsolidationExpertTools
from services.llm.siliconflow_chat import SiliconFlowChatClient

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class ConsolidationExpertV1Tester:
    """合股专家V1测试类"""

    def __init__(self):
        """初始化测试类"""
        self.consolidation_expert = None
        self.mcp_tools = None
        
    async def setup(self):
        """设置测试环境"""
        try:
            logger.info("正在设置测试环境...")
            
            # 创建LLM客户端
            llm_client = SiliconFlowChatClient()
            
            # 创建合股专家实例
            self.consolidation_expert = ConsolidationExpertV1(llm_client=llm_client)
            
            # 创建MCP工具实例
            self.mcp_tools = ConsolidationExpertTools()
            
            logger.info("测试环境设置完成")
            return True
            
        except Exception as e:
            logger.error(f"测试环境设置失败: {e}")
            return False

    async def test_basic_info_extractor(self, stock_code: str = "00700"):
        """测试基础信息提取器"""
        logger.info(f"=== 测试基础信息提取器: {stock_code} ===")
        
        try:
            from services.agents.capabilities.extractors.consolidation_basic_info_extractor import ConsolidationBasicInfoExtractor
            
            extractor = ConsolidationBasicInfoExtractor()
            result = await extractor.extract(stock_code)
            
            logger.info(f"提取结果: {result.success_count}/{result.total_count}")
            logger.info(f"提取字段: {json.dumps(result.extracted_fields, indent=2, ensure_ascii=False)}")
            
            if result.error_message:
                logger.warning(f"错误信息: {result.error_message}")
            
            return result.success_count > 0
            
        except Exception as e:
            logger.error(f"基础信息提取器测试失败: {e}")
            return False

    async def test_stock_structure_extractor(self, stock_code: str = "00700"):
        """测试股本结构提取器"""
        logger.info(f"=== 测试股本结构提取器: {stock_code} ===")
        
        try:
            from services.agents.capabilities.extractors.consolidation_stock_structure_extractor import ConsolidationStockStructureExtractor
            
            extractor = ConsolidationStockStructureExtractor()
            result = await extractor.extract(stock_code)
            
            logger.info(f"提取结果: {result.success_count}/{result.total_count}")
            logger.info(f"提取字段: {json.dumps(result.extracted_fields, indent=2, ensure_ascii=False)}")
            
            return True
            
        except Exception as e:
            logger.error(f"股本结构提取器测试失败: {e}")
            return False

    async def test_consolidation_expert_full_analysis(self, stock_code: str = "00700"):
        """测试合股专家完整分析"""
        logger.info(f"=== 测试合股专家完整分析: {stock_code} ===")
        
        try:
            if not self.consolidation_expert:
                logger.error("合股专家实例未初始化")
                return False
            
            # 执行完整分析
            result = await self.consolidation_expert.consolidation_analysis_v1(
                stock_code=stock_code,
                company_name="测试公司"
            )
            
            if result.get("error"):
                logger.error(f"分析失败: {result.get('error_message')}")
                return False
            
            # 输出关键结果 - 适配新报告格式
            logger.info("=== 分析结果概览 ===")
            
            # 从analysis_summary中获取基础信息
            analysis_summary = result.get('analysis_summary', {})
            logger.info(f"股票代码: {analysis_summary.get('stock_code', '未知')}")
            logger.info(f"公司名称: {analysis_summary.get('company_name', '未知')}")
            logger.info(f"分析时长: {analysis_summary.get('analysis_duration', '未知')}")
            
            # 从extraction_results获取质量指标
            extraction_results = result.get('extraction_results', {})
            quality_metrics = extraction_results.get('quality_metrics', {})
            performance_metrics = result.get('performance_metrics', {})
            
            logger.info(f"完整率: {quality_metrics.get('completion_rate', 0):.1%}")
            logger.info(f"处理时间: {performance_metrics.get('analysis_duration', 0):.2f}s")
            
            # 输出关键字段 - 从新格式中提取
            basic_info = extraction_results.get('basic_info', {})
            professional_fields = extraction_results.get('professional_fields', {})
            
            # 合并所有字段
            all_fields = basic_info.copy()
            for group_fields in professional_fields.values():
                all_fields.update(group_fields)
            
            key_fields = [
                "合股比例", "生效日期", "合股理由", "对股东影响", 
                "理论合并后股价", "潜在风险"
            ]
            
            logger.info("=== 关键字段 ===")
            for field in key_fields:
                value = all_fields.get(field, "未提取")
                logger.info(f"{field}: {value}")
            
            # 输出字段分组信息
            logger.info("=== 字段分组统计 ===")
            logger.info(f"基础信息字段: {len(basic_info)}个")
            for group_name, group_fields in professional_fields.items():
                logger.info(f"{group_name}: {len(group_fields)}个字段")
            
            # 输出分析报告
            analysis_report = result.get('analysis_report', {})
            if analysis_report:
                logger.info("=== 分析报告 ===")
                investment_rec = analysis_report.get('investment_recommendation', {})
                if investment_rec:
                    logger.info(f"投资建议: {investment_rec.get('recommendation', '无')}")
                
                risk_assessment = analysis_report.get('risk_assessment', {})
                if risk_assessment:
                    logger.info(f"风险等级: {risk_assessment.get('risk_level', '无')}")
            
            return True
            
        except Exception as e:
            logger.error(f"完整分析测试失败: {e}")
            return False

    async def test_mcp_tools(self, stock_code: str = "00700"):
        """测试MCP工具接口"""
        logger.info(f"=== 测试MCP工具接口: {stock_code} ===")
        
        try:
            if not self.mcp_tools:
                logger.error("MCP工具实例未初始化")
                return False
            
            # 测试健康检查
            health_result = await self.mcp_tools.health_check()
            logger.info(f"健康检查: {health_result.get('status')}")
            
            # 测试合股分析
            analysis_result = await self.mcp_tools.consolidation_analysis_v1(
                stock_code=stock_code,
                include_raw_data=False
            )
            
            if analysis_result.get("error"):
                logger.error(f"MCP分析失败: {analysis_result.get('error_message')}")
                return False
            
            logger.info("MCP分析成功")
            logger.info(f"分析类型: {analysis_result.get('analysis_type')}")
            
            # 测试摘要获取
            summary_result = await self.mcp_tools.get_consolidation_summary(stock_code)
            
            if not summary_result.get("error"):
                logger.info("=== 合股摘要 ===")
                logger.info(f"合股比例: {summary_result.get('consolidation_ratio')}")
                logger.info(f"生效日期: {summary_result.get('effective_date')}")
                logger.info(f"主要理由: {summary_result.get('main_reason')}")
                logger.info(f"投资建议: {summary_result.get('investment_recommendation')}")
            
            return True
            
        except Exception as e:
            logger.error(f"MCP工具测试失败: {e}")
            return False

    async def test_batch_analysis(self, stock_codes: list = None):
        """测试批量分析"""
        if stock_codes is None:
            stock_codes = ["00700", "00941", "01299"]  # 示例股票代码
        
        logger.info(f"=== 测试批量分析: {stock_codes} ===")
        
        try:
            if not self.mcp_tools:
                logger.error("MCP工具实例未初始化")
                return False
            
            result = await self.mcp_tools.batch_consolidation_analysis(
                stock_codes=stock_codes,
                max_concurrent=2
            )
            
            if result.get("error"):
                logger.error(f"批量分析失败: {result.get('error_message')}")
                return False
            
            logger.info(f"批量分析完成")
            logger.info(f"请求总数: {result.get('total_requested')}")
            logger.info(f"成功数量: {result.get('successful_count')}")
            logger.info(f"失败数量: {result.get('failed_count')}")
            
            # 输出失败的分析
            failed_analyses = result.get('failed_analyses', [])
            if failed_analyses:
                logger.warning("失败的分析:")
                for failed in failed_analyses:
                    logger.warning(f"  {failed.get('stock_code')}: {failed.get('error')}")
            
            return True
            
        except Exception as e:
            logger.error(f"批量分析测试失败: {e}")
            return False

    async def run_all_tests(self, stock_code: str = "00700"):
        """运行所有测试"""
        logger.info("开始合股专家V1全面测试")
        logger.info("=" * 60)
        
        # 设置测试环境
        if not await self.setup():
            logger.error("测试环境设置失败，终止测试")
            return False
        
        test_results = []
        
        # 1. 基础信息提取器测试
        result1 = await self.test_basic_info_extractor(stock_code)
        test_results.append(("基础信息提取器", result1))
        
        # 2. 股本结构提取器测试
        result2 = await self.test_stock_structure_extractor(stock_code)
        test_results.append(("股本结构提取器", result2))
        
        # 3. 完整分析测试
        result3 = await self.test_consolidation_expert_full_analysis(stock_code)
        test_results.append(("完整分析流程", result3))
        
        # 4. MCP工具测试
        result4 = await self.test_mcp_tools(stock_code)
        test_results.append(("MCP工具接口", result4))
        
        # 5. 批量分析测试
        result5 = await self.test_batch_analysis()
        test_results.append(("批量分析", result5))
        
        # 输出测试结果总结
        logger.info("=" * 60)
        logger.info("测试结果总结:")
        
        passed_count = 0
        for test_name, passed in test_results:
            status = "✅ 通过" if passed else "❌ 失败"
            logger.info(f"  {test_name}: {status}")
            if passed:
                passed_count += 1
        
        success_rate = passed_count / len(test_results)
        logger.info(f"\n总体通过率: {success_rate:.1%} ({passed_count}/{len(test_results)})")
        
        if success_rate >= 0.8:
            logger.info("🎉 合股专家V1测试基本通过！")
        else:
            logger.warning("⚠️  合股专家V1存在问题，需要进一步检查")
        
        return success_rate >= 0.8


async def main():
    """主函数"""
    # 解析命令行参数
    import argparse
    parser = argparse.ArgumentParser(description="合股专家V1测试脚本")
    parser.add_argument("--stock-code", default="00700", help="测试用股票代码")
    parser.add_argument("--test", choices=[
        "all", "basic", "structure", "full", "mcp", "batch"
    ], default="all", help="要运行的测试类型")
    
    args = parser.parse_args()
    
    # 创建测试实例
    tester = ConsolidationExpertV1Tester()
    
    # 运行指定测试
    if args.test == "all":
        success = await tester.run_all_tests(args.stock_code)
    elif args.test == "basic":
        await tester.setup()
        success = await tester.test_basic_info_extractor(args.stock_code)
    elif args.test == "structure":
        await tester.setup()
        success = await tester.test_stock_structure_extractor(args.stock_code)
    elif args.test == "full":
        await tester.setup()
        success = await tester.test_consolidation_expert_full_analysis(args.stock_code)
    elif args.test == "mcp":
        await tester.setup()
        success = await tester.test_mcp_tools(args.stock_code)
    elif args.test == "batch":
        await tester.setup()
        success = await tester.test_batch_analysis()
    else:
        logger.error(f"未知的测试类型: {args.test}")
        return 1
    
    return 0 if success else 1


if __name__ == "__main__":
    try:
        exit_code = asyncio.run(main())
        sys.exit(exit_code)
    except KeyboardInterrupt:
        logger.info("测试被用户中断")
        sys.exit(1)
    except Exception as e:
        logger.error(f"测试脚本执行失败: {e}")
        sys.exit(1)
