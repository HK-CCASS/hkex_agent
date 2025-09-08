"""
专门用于上传配股PDF文件的脚本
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

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler('placement_upload.log', encoding='utf-8')
    ]
)
logger = logging.getLogger(__name__)


class PlacementPDFUploader:
    """配股PDF文件专用上传器"""

    # 配股相关的关键词
    PLACEMENT_KEYWORDS = [
        '配股', '配售', 'placement', 'PLACEMENT',
        '配發', '配發股份', '配發新股',
        '供股', '供股股份', 'rights issue', 'RIGHTS ISSUE'
    ]

    def __init__(self, source_dir: str, target_dir: str):
        """
        初始化上传器

        Args:
            source_dir: 源PDF目录
            target_dir: 目标PDF目录
        """
        self.source_dir = Path(source_dir)
        self.target_dir = Path(target_dir)
        self.uploaded_files = []
        self.skipped_files = []
        self.failed_files = []

    def is_placement_pdf(self, pdf_path: Path) -> bool:
        """
        严格判断PDF文件是否为配股相关

        Args:
            pdf_path: PDF文件路径

        Returns:
            是否为配股相关PDF
        """
        file_name = pdf_path.name.lower()
        file_path_str = str(pdf_path).lower()

        # 检查文件名和路径是否包含配股关键词
        for keyword in self.PLACEMENT_KEYWORDS:
            if keyword.lower() in file_name or keyword.lower() in file_path_str:
                logger.debug(f"匹配配股关键词 '{keyword}': {pdf_path.name}")
                return True

        return False

    def find_placement_pdfs(self, stock_codes: List[str] = None) -> List[Path]:
        """
        查找配股相关的PDF文件

        Args:
            stock_codes: 指定的股票代码列表

        Returns:
            配股PDF文件路径列表
        """
        placement_pdfs = []

        if not self.source_dir.exists():
            raise FileNotFoundError(f"源目录不存在: {self.source_dir}")

        logger.info(f"开始查找配股PDF文件: {self.source_dir}")

        # 查找所有PDF文件
        for pdf_file in self.source_dir.rglob("*.pdf"):
            # 检查是否为配股相关
            if not self.is_placement_pdf(pdf_file):
                continue

            # 检查股票代码过滤
            if stock_codes:
                stock_code_in_filename = any(code in pdf_file.name for code in stock_codes)
                if not stock_code_in_filename:
                    continue

            placement_pdfs.append(pdf_file)
            logger.debug(f"找到配股PDF: {pdf_file.name}")

        logger.info(f"找到 {len(placement_pdfs)} 个配股PDF文件")
        return placement_pdfs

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
        上传单个配股PDF文件

        Args:
            source_file: 源文件路径

        Returns:
            上传是否成功
        """
        try:
            # 构建目标路径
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

            logger.info(f"✅ 上传配股PDF: {relative_path}")
            self.uploaded_files.append(str(source_file))

            return True

        except Exception as e:
            logger.error(f"❌ 上传失败: {source_file} - {e}")
            self.failed_files.append(str(source_file))
            return False

    def upload_placement_pdfs(self, stock_codes: List[str] = None) -> Dict[str, Any]:
        """
        上传配股PDF文件

        Args:
            stock_codes: 股票代码列表

        Returns:
            上传结果统计
        """
        # 查找配股PDF文件
        placement_pdfs = self.find_placement_pdfs(stock_codes)

        if not placement_pdfs:
            logger.warning("❌ 未找到配股PDF文件")
            return {"success": False, "message": "未找到配股PDF文件"}

        logger.info(f"开始上传 {len(placement_pdfs)} 个配股PDF文件...")

        # 上传文件
        successful_uploads = 0
        for pdf_file in placement_pdfs:
            if self.upload_file(pdf_file):
                successful_uploads += 1

        result = {
            "success": True,
            "total_files": len(placement_pdfs),
            "successful_uploads": successful_uploads,
            "skipped_files": len(self.skipped_files),
            "failed_files": len(self.failed_files),
            "uploaded_files": self.uploaded_files,
            "skipped_files_list": self.skipped_files,
            "failed_files_list": self.failed_files
        }

        logger.info("📊 配股PDF上传统计:")
        logger.info(f"  总文件数: {result['total_files']}")
        logger.info(f"  成功上传: {result['successful_uploads']}")
        logger.info(f"  跳过文件: {result['skipped_files']}")
        logger.info(f"  上传失败: {result['failed_files']}")

        return result


async def process_uploaded_placement_pdfs(target_dir: str, stock_codes: List[str] = None):
    """
    处理上传的配股PDF文件

    Args:
        target_dir: 目标PDF目录
        stock_codes: 股票代码列表
    """
    logger.info("开始处理上传的配股PDF文件...")

    try:
        from services.document_processor import DocumentProcessingPipeline, create_progress_logger

        # 创建处理管道
        pipeline = DocumentProcessingPipeline(
            pdf_directory=target_dir,
            batch_size=15,
            max_concurrent=5  # 降低并发数
        )

        # 创建进度回调
        progress_callback = create_progress_logger()

        # 只处理配股相关的PDF
        path_filter = "配股"

        # 运行管道
        result = await pipeline.run_pipeline(
            stock_codes=stock_codes,
            max_files=None,
            path_filter=path_filter,
            progress_callback=progress_callback,
            resume_mode=False,
            retry_failed=False
        )

        if result["success"]:
            logger.info("🎉 配股PDF文件处理完成!")
            logger.info(f"📊 处理统计:")
            logger.info(f"  总文件: {result.get('total_files', 0)}")
            logger.info(f"  成功: {result.get('successful_files', 0)}")
            logger.info(f"  失败: {result.get('failed_files', 0)}")
            logger.info(f"  向量化chunks: {result.get('vectorized_chunks', 0)}")
        else:
            logger.error(f"❌ 配股PDF文件处理失败: {result.get('error', 'Unknown error')}")

    except Exception as e:
        logger.error(f"❌ 处理配股PDF文件时出错: {e}")
        import traceback
        traceback.print_exc()


async def main():
    """主函数"""
    parser = argparse.ArgumentParser(description='上传配股PDF文件到项目中')
    parser.add_argument('--source-dir', required=True, help='源PDF目录路径')
    parser.add_argument('--target-dir', default='/Users/ericp/PycharmProjects/hkex_agent/hekxannpdf',
                       help='目标PDF目录路径')
    parser.add_argument('--stock-codes', nargs='+', help='指定股票代码列表')
    parser.add_argument('--process-after-upload', action='store_true', default=True,
                       help='上传完成后是否立即处理PDF文件')
    parser.add_argument('--dry-run', action='store_true', help='只显示将要上传的文件，不实际上传')

    args = parser.parse_args()

    # 创建上传器
    uploader = PlacementPDFUploader(args.source_dir, args.target_dir)

    try:
        if args.dry_run:
            # 预览模式
            placement_pdfs = uploader.find_placement_pdfs(args.stock_codes)
            logger.info("🔍 预览模式 - 将要上传的配股PDF文件:")
            for pdf in placement_pdfs[:20]:  # 只显示前20个
                logger.info(f"  📄 {pdf.name}")
            if len(placement_pdfs) > 20:
                logger.info(f"  ... 还有 {len(placement_pdfs) - 20} 个配股PDF文件")
            return 0

        # 上传配股PDF文件
        upload_result = uploader.upload_placement_pdfs(args.stock_codes)

        if not upload_result["success"]:
            logger.error(upload_result.get("message", "上传失败"))
            return 1

        if upload_result['successful_uploads'] == 0 and upload_result['skipped_files'] == 0:
            logger.warning("⚠️ 没有配股PDF文件被上传")
            return 1

        # 处理上传的文件
        if args.process_after_upload and upload_result['successful_uploads'] > 0:
            await process_uploaded_placement_pdfs(args.target_dir, args.stock_codes)

        logger.info("🎉 配股PDF上传任务完成!")
        return 0

    except Exception as e:
        logger.error(f"❌ 上传过程中出错: {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code)
