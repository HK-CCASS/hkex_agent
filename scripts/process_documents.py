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
    parser.add_argument('--max-files', type=int, help='最大处理文件数量')
    parser.add_argument('--pdf-dir', default='/Users/ericp/PycharmProjects/ANNPDF/HKEX', help='PDF文档目录')
    parser.add_argument('--batch-size', type=int, default=15, help='向量化批次大小')
    parser.add_argument('--max-concurrent', type=int, default=10, help='最大并发数')
    parser.add_argument('--test-mode', action='store_true', help='测试模式（处理少量文件）')
    parser.add_argument('--rights-issue-only', action='store_true', help='只处理路径中包含"供股"的PDF文件')
    parser.add_argument('--placement-only', action='store_true', help='只处理路径中包含"配股"的PDF文件')
    
    args = parser.parse_args()
    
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
        logger.info(f"🎯 指定股票代码: {args.stock_codes}")
    
    if args.max_files:
        logger.info(f"📝 最大文件数: {args.max_files}")
    
    if args.rights_issue_only:
        logger.info("🔍 只处理供股相关PDF文件")
    
    if args.placement_only:
        logger.info("🔍 只处理配股相关PDF文件")
    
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
        else:
            path_filter = None
        result = await pipeline.run_pipeline(
            stock_codes=args.stock_codes,
            max_files=args.max_files,
            path_filter=path_filter,
            progress_callback=progress_callback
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
