"""
PDF文件上传脚本
用于将外部目录的PDF文件上传到项目中并进行处理
"""

import argparse
import asyncio
import logging
import shutil
import sys
from pathlib import Path
from typing import List, Dict, Any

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
        logging.FileHandler('pdf_upload.log', encoding='utf-8')
    ]
)
logger = logging.getLogger(__name__)


class PDFUploader:
    """PDF文件上传器"""

    # 配股相关的关键词
    PLACEMENT_KEYWORDS = [
        '配股', '配售', 'placement', 'PLACEMENT',
        '配發', '配發股份', '配發新股'
    ]

    def __init__(self, source_dir: str, target_dir: str, placement_only: bool = False):
        """
        初始化上传器

        Args:
            source_dir: 源PDF目录
            target_dir: 目标PDF目录
            placement_only: 是否只上传配股相关的PDF文件
        """
        self.source_dir = Path(source_dir)
        self.target_dir = Path(target_dir)
        self.placement_only = placement_only
        self.uploaded_files = []
        self.skipped_files = []
        self.failed_files = []

    def is_placement_pdf(self, pdf_path: Path) -> bool:
        """
        判断PDF文件是否为配股相关

        Args:
            pdf_path: PDF文件路径

        Returns:
            是否为配股相关PDF
        """
        if not self.placement_only:
            return True

        file_name = pdf_path.name.lower()
        file_path_str = str(pdf_path).lower()

        # 检查文件名和路径是否包含配股关键词
        for keyword in self.PLACEMENT_KEYWORDS:
            if keyword.lower() in file_name or keyword.lower() in file_path_str:
                return True

        return False

    def find_pdf_files(self, stock_codes: List[str] = None) -> List[Path]:
        """
        查找需要上传的PDF文件

        Args:
            stock_codes: 指定的股票代码列表，如果为空则上传所有

        Returns:
            PDF文件路径列表
        """
        pdf_files = []

        if not self.source_dir.exists():
            raise FileNotFoundError(f"源目录不存在: {self.source_dir}")

        # 检查源目录及其子目录是否包含PDF文件
        has_pdfs = any(self.source_dir.rglob("*.pdf"))

        if has_pdfs:
            logger.info(f"检测到单股票目录模式: {self.source_dir}")
            # 直接查找该目录下的所有PDF文件
            for pdf_file in self.source_dir.rglob("*.pdf"):
                # 在单股票模式下，如果指定了股票代码，需要验证文件名是否包含该股票代码
                if stock_codes:
                    stock_code_in_filename = any(code in pdf_file.name for code in stock_codes)
                    if not stock_code_in_filename:
                        continue

                # 检查是否为配股相关PDF
                if not self.is_placement_pdf(pdf_file):
                    logger.debug(f"跳过非配股PDF: {pdf_file.name}")
                    continue

                pdf_files.append(pdf_file)
        else:
            # 多股票目录模式：遍历源目录下的子目录
            for stock_dir in self.source_dir.iterdir():
                if stock_dir.is_dir():
                    stock_code = stock_dir.name

                    # 如果指定了股票代码列表，只处理指定的股票
                    if stock_codes and stock_code not in stock_codes:
                        continue

                    logger.info(f"处理股票代码: {stock_code}")

                    # 查找该股票的所有PDF文件
                    for pdf_file in stock_dir.rglob("*.pdf"):
                        # 检查是否为配股相关PDF
                        if not self.is_placement_pdf(pdf_file):
                            logger.debug(f"跳过非配股PDF: {pdf_file.name}")
                            continue

                        pdf_files.append(pdf_file)

        logger.info(f"找到 {len(pdf_files)} 个PDF文件待上传")
        return pdf_files

    def should_upload_file(self, source_file: Path, target_file: Path) -> bool:
        """
        判断是否需要上传文件

        Args:
            source_file: 源文件路径
            target_file: 目标文件路径

        Returns:
            是否需要上传
        """
        if not target_file.exists():
            return True

        # 比较文件大小和修改时间
        source_stat = source_file.stat()
        target_stat = target_file.stat()

        if source_stat.st_size != target_stat.st_size:
            return True

        if source_stat.st_mtime > target_stat.st_mtime:
            return True

        return False

    def upload_file(self, source_file: Path) -> bool:
        """
        上传单个PDF文件

        Args:
            source_file: 源文件路径

        Returns:
            上传是否成功
        """
        try:
            # 构建目标路径
            # 源文件路径格式: /source/stock_code/.../filename.pdf
            # 目标路径格式: /target/stock_code/.../filename.pdf

            # 获取相对路径
            relative_path = source_file.relative_to(self.source_dir)
            target_file = self.target_dir / relative_path

            # 创建目标目录
            target_file.parent.mkdir(parents=True, exist_ok=True)

            # 检查是否需要上传
            if not self.should_upload_file(source_file, target_file):
                logger.debug(f"跳过已存在的文件: {relative_path}")
                self.skipped_files.append(str(source_file))
                return True

            # 复制文件
            shutil.copy2(source_file, target_file)

            logger.info(f"✅ 上传成功: {relative_path}")
            self.uploaded_files.append(str(source_file))

            return True

        except Exception as e:
            logger.error(f"❌ 上传失败: {source_file} - {e}")
            self.failed_files.append(str(source_file))
            return False

    def upload_files(self, pdf_files: List[Path]) -> Dict[str, Any]:
        """
        批量上传PDF文件

        Args:
            pdf_files: PDF文件路径列表

        Returns:
            上传结果统计
        """
        logger.info(f"开始上传 {len(pdf_files)} 个PDF文件...")

        total_files = len(pdf_files)
        successful_uploads = 0

        for i, pdf_file in enumerate(pdf_files, 1):
            logger.info(f"[{i}/{total_files}] 处理: {pdf_file.name}")

            if self.upload_file(pdf_file):
                successful_uploads += 1

        result = {
            "total_files": total_files,
            "successful_uploads": successful_uploads,
            "skipped_files": len(self.skipped_files),
            "failed_files": len(self.failed_files),
            "uploaded_files": self.uploaded_files,
            "skipped_files_list": self.skipped_files,
            "failed_files_list": self.failed_files
        }

        logger.info("📊 上传统计:")
        logger.info(f"  总文件数: {result['total_files']}")
        logger.info(f"  成功上传: {result['successful_uploads']}")
        logger.info(f"  跳过文件: {result['skipped_files']}")
        logger.info(f"  上传失败: {result['failed_files']}")

        return result


async def process_uploaded_files(target_dir: str, stock_codes: List[str] = None):
    """
    处理上传后的PDF文件（向量化等）

    Args:
        target_dir: 目标PDF目录
        stock_codes: 股票代码列表
    """
    logger.info("开始处理上传的PDF文件...")

    try:
        # 创建处理管道
        pipeline = DocumentProcessingPipeline(
            pdf_directory=target_dir,
            batch_size=15,
            max_concurrent=10
        )

        # 创建进度回调
        progress_callback = create_progress_logger()

        # 运行管道
        result = await pipeline.run_pipeline(
            stock_codes=stock_codes,
            max_files=None,
            path_filter=None,
            progress_callback=progress_callback,
            resume_mode=False,
            retry_failed=False
        )

        if result["success"]:
            logger.info("🎉 PDF文件处理完成!")
            logger.info(f"📊 处理统计:")
            logger.info(f"  总文件: {result.get('total_files', 0)}")
            logger.info(f"  成功: {result.get('successful_files', 0)}")
            logger.info(f"  失败: {result.get('failed_files', 0)}")
            logger.info(f"  向量化chunks: {result.get('vectorized_chunks', 0)}")
        else:
            logger.error(f"❌ PDF文件处理失败: {result.get('error', 'Unknown error')}")

    except Exception as e:
        logger.error(f"❌ 处理PDF文件时出错: {e}")
        import traceback
        traceback.print_exc()


async def main():
    """主函数"""
    parser = argparse.ArgumentParser(description='上传PDF文件到项目中')
    parser.add_argument('--source-dir', required=True, help='源PDF目录路径')
    parser.add_argument('--target-dir', default='/Users/ericp/PycharmProjects/hkex_agent/hekxannpdf',
                       help='目标PDF目录路径')
    parser.add_argument('--stock-codes', nargs='+', help='指定股票代码列表')
    parser.add_argument('--placement-only', action='store_true', help='只上传配股相关的PDF文件')
    parser.add_argument('--process-after-upload', action='store_true', default=True,
                       help='上传完成后是否立即处理PDF文件')
    parser.add_argument('--dry-run', action='store_true', help='只显示将要上传的文件，不实际上传')

    args = parser.parse_args()

    # 创建上传器
    uploader = PDFUploader(args.source_dir, args.target_dir, args.placement_only)

    try:
        # 查找PDF文件
        pdf_files = uploader.find_pdf_files(args.stock_codes)

        if not pdf_files:
            logger.warning("❌ 未找到需要上传的PDF文件")
            return 1

        if args.dry_run:
            logger.info("🔍 预览模式 - 将要上传的文件:")
            for pdf_file in pdf_files[:10]:  # 只显示前10个
                logger.info(f"  {pdf_file}")
            if len(pdf_files) > 10:
                logger.info(f"  ... 还有 {len(pdf_files) - 10} 个文件")
            return 0

        # 上传文件
        upload_result = uploader.upload_files(pdf_files)

        if upload_result['successful_uploads'] == 0 and upload_result['skipped_files'] == 0:
            logger.warning("⚠️ 没有文件被上传")
            return 1

        # 处理上传的文件
        if args.process_after_upload and upload_result['successful_uploads'] > 0:
            await process_uploaded_files(args.target_dir, args.stock_codes)

        logger.info("🎉 上传任务完成!")
        return 0

    except Exception as e:
        logger.error(f"❌ 上传过程中出错: {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code)
