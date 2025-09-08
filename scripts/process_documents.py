"""
文档处理脚本
用于批量处理PDF文档并向量化存储
"""

import argparse
import asyncio
import logging
import sys
from pathlib import Path

# 添加项目根目录到Python路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from services.document_processor import DocumentProcessingPipeline, create_progress_logger

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler('document_processing.log', encoding='utf-8')
    ]
)
logger = logging.getLogger(__name__)


async def main():
    """主函数"""
    parser = argparse.ArgumentParser(description='处理港交所PDF文档')
    parser.add_argument('--stock-codes', nargs='+', help='指定股票代码列表')
    parser.add_argument('--stock-codes-file', help='从文件读取股票代码列表（每行一个代码）')
    parser.add_argument('--exclude-stocks', nargs='+', help='排除的股票代码列表')
    parser.add_argument('--stock-pattern', help='股票代码模式匹配（如: 000*, 688*）')
    parser.add_argument('--stock-range', nargs=2, type=int, help='股票代码范围（起始代码 结束代码）')
    parser.add_argument('--max-files', type=int, help='最大处理文件数量（优先级最高）')
    parser.add_argument('--min-files', type=int, help='最小处理文件数量（用于确保至少处理指定数量）')
    parser.add_argument('--batch-files', type=int, help='分批处理，每批处理指定数量的文件')
    parser.add_argument('--random-sample', type=int, help='随机抽样指定数量的文件进行处理')
    parser.add_argument('--pdf-dir', default='/Users/ericp/PycharmProjects/ANNPDF/HKEX', help='PDF文档目录')
    parser.add_argument('--batch-size', type=int, default=15, help='向量化批次大小')
    parser.add_argument('--max-concurrent', type=int, default=10, help='最大并发数')
    parser.add_argument('--test-mode', action='store_true', help='测试模式（处理少量文件）')
    parser.add_argument('--rights-issue-only', action='store_true', help='只处理路径中包含"供股"的PDF文件')
    parser.add_argument('--placement-only', action='store_true', help='只处理路径中包含"配股"或"配售"的PDF文件')
    parser.add_argument('--consolidation-only', action='store_true', help='只处理路径中包含"合股"的PDF文件')
    parser.add_argument('--resume', action='store_true', help='启用断点续传模式，跳过已处理的文档')
    parser.add_argument('--retry-failed', action='store_true', help='重新处理失败的文档')
    
    args = parser.parse_args()

    # 处理股票代码列表
    stock_codes = []
    if args.stock_codes:
        stock_codes.extend(args.stock_codes)

    if args.stock_codes_file:
        try:
            with open(args.stock_codes_file, 'r', encoding='utf-8') as f:
                file_codes = [line.strip() for line in f if line.strip() and not line.startswith('#')]
                stock_codes.extend(file_codes)
                logger.info(f"📄 从文件加载了 {len(file_codes)} 个股票代码")
        except FileNotFoundError:
            logger.error(f"❌ 股票代码文件不存在: {args.stock_codes_file}")
            return 1
        except Exception as e:
            logger.error(f"❌ 读取股票代码文件失败: {e}")
            return 1

    if args.stock_pattern:
        # 简单模式匹配实现
        import fnmatch
        pdf_dir = Path(args.pdf_dir)
        if pdf_dir.exists():
            all_dirs = [d.name for d in pdf_dir.iterdir() if d.is_dir()]
            pattern_codes = [d for d in all_dirs if fnmatch.fnmatch(d, args.stock_pattern)]
            stock_codes.extend(pattern_codes)
            logger.info(f"🔍 模式 '{args.stock_pattern}' 匹配到 {len(pattern_codes)} 个股票代码")
        else:
            logger.warning(f"⚠️ PDF目录不存在，无法进行模式匹配: {args.pdf_dir}")

    if args.stock_range:
        start_code, end_code = args.stock_range
        range_codes = [f"{i:04d}" for i in range(start_code, end_code + 1)]
        stock_codes.extend(range_codes)
        logger.info(f"📊 范围 {start_code}-{end_code} 生成了 {len(range_codes)} 个股票代码")

    # 去重并排序
    stock_codes = list(set(stock_codes))
    stock_codes.sort()

    # 处理排除的股票代码
    if args.exclude_stocks:
        original_count = len(stock_codes)
        stock_codes = [code for code in stock_codes if code not in args.exclude_stocks]
        excluded_count = original_count - len(stock_codes)
        logger.info(f"🚫 排除了 {excluded_count} 个股票代码: {args.exclude_stocks}")

    # 更新args.stock_codes
    args.stock_codes = stock_codes if stock_codes else None

    # 测试模式设置
    if args.test_mode:
        args.max_files = args.max_files or 5
        args.max_concurrent = 1
        logger.info("🧪 运行在测试模式")
    
    logger.info("🚀 启动PDF文档处理脚本")
    logger.info(f"📁 PDF目录: {args.pdf_dir}")
    logger.info(f"📊 批次大小: {args.batch_size}")
    logger.info(f"⚡ 最大并发: {args.max_concurrent}")
    
    if args.stock_codes:
        logger.info(f"🎯 指定股票代码 ({len(args.stock_codes)} 个): {args.stock_codes[:10]}{'...' if len(args.stock_codes) > 10 else ''}")
    
    if args.max_files:
        logger.info(f"📝 最大文件数: {args.max_files}")

    if args.min_files:
        logger.info(f"📝 最小文件数: {args.min_files}")

    if args.batch_files:
        logger.info(f"📝 分批处理: {args.batch_files} 个/批")

    if args.random_sample:
        logger.info(f"📝 随机抽样: {args.random_sample} 个文件")
    
    if args.rights_issue_only:
        logger.info("🔍 只处理供股相关PDF文件")
    
    if args.placement_only:
        logger.info("🔍 只处理配股相关PDF文件（包含：配股、配售）")
    
    if args.consolidation_only:
        logger.info("🔍 只处理合股相关PDF文件")

    if args.resume:
        logger.info("🔄 启用断点续传模式，将跳过已处理的文档")

    if args.retry_failed:
        logger.info("🔄 将重新处理失败的文档")
    
    try:
        # 创建处理管道
        pipeline = DocumentProcessingPipeline(
            pdf_directory=args.pdf_dir,
            batch_size=args.batch_size,
            max_concurrent=args.max_concurrent
        )
        
        # 创建进度回调
        progress_callback = create_progress_logger()
        
        # 运行管道 - 确定过滤方式
        if args.rights_issue_only:
            path_filter = "供股"
        elif args.placement_only:
            path_filter = "配股"
        elif args.consolidation_only:
            path_filter = "合股"
        else:
            path_filter = None
        result = await pipeline.run_pipeline(
            stock_codes=args.stock_codes,
            max_files=args.max_files,
            min_files=args.min_files,
            batch_files=args.batch_files,
            random_sample=args.random_sample,
            path_filter=path_filter,
            progress_callback=progress_callback,
            resume_mode=args.resume,
            retry_failed=args.retry_failed
        )
        
        # 输出最终结果
        if result["success"]:
            logger.info("🎉 处理完成!")
            logger.info(f"📊 统计信息:")
            logger.info(f"  总文件: {result.get('total_files', 0)}")
            logger.info(f"  成功: {result.get('successful_files', 0)}")
            logger.info(f"  失败: {result.get('failed_files', 0)}")
            logger.info(f"  向量化chunks: {result.get('vectorized_chunks', 0)}")
            logger.info(f"  跳过chunks: {result.get('skipped_chunks', 0)}")
            logger.info(f"  总耗时: {result.get('pipeline_time', 0):.2f}秒")
            
            # 失败文件详情
            if result.get('failed_files', 0) > 0:
                logger.warning("⚠️ 失败文件列表:")
                for file_result in result.get('file_results', []):
                    if not file_result.get('success', True):
                        logger.warning(f"  {file_result.get('file_name', 'Unknown')}: {file_result.get('error', 'Unknown error')}")
            
            return 0
        else:
            logger.error(f"❌ 处理失败: {result.get('error', 'Unknown error')}")
            return 1
            
    except KeyboardInterrupt:
        logger.info("⏹️ 用户中断处理")
        return 1
    except Exception as e:
        logger.error(f"❌ 脚本执行失败: {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code)
