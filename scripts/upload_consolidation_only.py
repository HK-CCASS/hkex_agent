"""
专门用于上传合股PDF文件的脚本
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
        logging.FileHandler('consolidation_upload.log', encoding='utf-8')
    ]
)
logger = logging.getLogger(__name__)


class ConsolidationPDFUploader:
    """合股PDF文件专用上传器"""

    # 合股相关的关键词
    CONSOLIDATION_KEYWORDS = [
        '合股', '股份合并', 'consolidation', 'CONSOLIDATION',
        '股本合并', '合併', '合并股份', 'share consolidation',
        '股份重组', 'reorganization', '股本重组',
        '合併股份', '股份縮減', 'capital reduction'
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

    def is_consolidation_pdf(self, pdf_path: Path) -> bool:
        """
        严格判断PDF文件是否为合股相关

        Args:
            pdf_path: PDF文件路径

        Returns:
            是否为合股相关PDF
        """
        file_name = pdf_path.name.lower()
        file_path_str = str(pdf_path).lower()

        # 检查文件名和路径是否包含合股关键词
        for keyword in self.CONSOLIDATION_KEYWORDS:
            if keyword.lower() in file_name or keyword.lower() in file_path_str:
                logger.debug(f"匹配合股关键词 '{keyword}': {pdf_path.name}")
                return True

        return False

    def find_consolidation_pdfs(self, stock_codes: List[str] = None) -> List[Path]:
        """
        查找合股相关的PDF文件

        Args:
            stock_codes: 指定的股票代码列表

        Returns:
            合股PDF文件路径列表
        """
        consolidation_pdfs = []

        if not self.source_dir.exists():
            raise FileNotFoundError(f"源目录不存在: {self.source_dir}")

        logger.info(f"开始查找合股PDF文件: {self.source_dir}")

        # 查找所有PDF文件
        for pdf_file in self.source_dir.rglob("*.pdf"):
            # 检查是否为合股相关
            if not self.is_consolidation_pdf(pdf_file):
                continue

            # 检查股票代码过滤
            if stock_codes:
                stock_code_in_filename = any(code in pdf_file.name for code in stock_codes)
                if not stock_code_in_filename:
                    continue

            consolidation_pdfs.append(pdf_file)

        logger.info(f"找到 {len(consolidation_pdfs)} 个合股PDF文件")
        return consolidation_pdfs

    def create_target_structure(self, pdf_path: Path) -> Path:
        """
        根据源文件路径创建目标目录结构

        Args:
            pdf_path: 源PDF文件路径

        Returns:
            目标文件路径
        """
        # 获取相对于源目录的路径
        relative_path = pdf_path.relative_to(self.source_dir)
        
        # 构建目标路径
        target_path = self.target_dir / relative_path
        
        # 确保目标目录存在
        target_path.parent.mkdir(parents=True, exist_ok=True)
        
        return target_path

    def upload_file(self, source_path: Path, target_path: Path) -> bool:
        """
        上传单个PDF文件

        Args:
            source_path: 源文件路径
            target_path: 目标文件路径

        Returns:
            是否上传成功
        """
        try:
            # 检查目标文件是否已存在
            if target_path.exists():
                # 比较文件大小，如果相同则跳过
                if source_path.stat().st_size == target_path.stat().st_size:
                    logger.debug(f"文件已存在且大小相同，跳过: {target_path.name}")
                    self.skipped_files.append(str(source_path))
                    return True

            # 复制文件
            shutil.copy2(source_path, target_path)
            
            # 验证复制结果
            if target_path.exists() and source_path.stat().st_size == target_path.stat().st_size:
                logger.info(f"✅ 上传成功: {source_path.name} -> {target_path}")
                self.uploaded_files.append(str(source_path))
                return True
            else:
                logger.error(f"❌ 上传失败: 文件大小不匹配 {source_path.name}")
                self.failed_files.append(str(source_path))
                return False

        except Exception as e:
            logger.error(f"❌ 上传失败: {source_path.name} - {e}")
            self.failed_files.append(str(source_path))
            return False

    async def upload_all(self, stock_codes: List[str] = None, max_files: int = None) -> Dict[str, Any]:
        """
        批量上传合股PDF文件

        Args:
            stock_codes: 指定的股票代码列表
            max_files: 最大上传文件数

        Returns:
            上传结果统计
        """
        try:
            # 查找合股PDF文件
            consolidation_pdfs = self.find_consolidation_pdfs(stock_codes)
            
            if not consolidation_pdfs:
                logger.warning("⚠️ 未找到任何合股PDF文件")
                return {
                    "success": True,
                    "total_found": 0,
                    "uploaded": 0,
                    "skipped": 0,
                    "failed": 0
                }

            # 限制文件数量
            if max_files and len(consolidation_pdfs) > max_files:
                logger.info(f"📝 限制上传文件数: {max_files}/{len(consolidation_pdfs)}")
                consolidation_pdfs = consolidation_pdfs[:max_files]

            logger.info(f"🚀 开始上传 {len(consolidation_pdfs)} 个合股PDF文件")

            # 逐个上传文件
            for i, pdf_path in enumerate(consolidation_pdfs, 1):
                logger.info(f"📄 处理文件 {i}/{len(consolidation_pdfs)}: {pdf_path.name}")
                
                # 创建目标路径
                target_path = self.create_target_structure(pdf_path)
                
                # 上传文件
                self.upload_file(pdf_path, target_path)

            # 统计结果
            total_found = len(consolidation_pdfs)
            uploaded = len(self.uploaded_files)
            skipped = len(self.skipped_files)
            failed = len(self.failed_files)

            logger.info("🎉 合股PDF上传完成!")
            logger.info(f"📊 统计结果:")
            logger.info(f"  找到文件: {total_found}")
            logger.info(f"  成功上传: {uploaded}")
            logger.info(f"  跳过文件: {skipped}")
            logger.info(f"  失败文件: {failed}")

            if failed > 0:
                logger.warning("⚠️ 失败文件列表:")
                for failed_file in self.failed_files:
                    logger.warning(f"  {Path(failed_file).name}")

            return {
                "success": True,
                "total_found": total_found,
                "uploaded": uploaded,
                "skipped": skipped,
                "failed": failed,
                "uploaded_files": self.uploaded_files,
                "skipped_files": self.skipped_files,
                "failed_files": self.failed_files
            }

        except Exception as e:
            logger.error(f"❌ 批量上传失败: {e}")
            return {
                "success": False,
                "error": str(e)
            }


async def main():
    """主函数"""
    parser = argparse.ArgumentParser(description='上传合股相关PDF文件')
    parser.add_argument('--source-dir', required=True, help='源PDF目录路径')
    parser.add_argument('--target-dir', required=True, help='目标PDF目录路径')
    parser.add_argument('--stock-codes', nargs='+', help='指定股票代码列表')
    parser.add_argument('--stock-codes-file', help='从文件读取股票代码列表')
    parser.add_argument('--max-files', type=int, help='最大上传文件数')
    parser.add_argument('--test-mode', action='store_true', help='测试模式（只处理5个文件）')
    
    args = parser.parse_args()

    # 处理股票代码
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

    # 去重
    stock_codes = list(set(stock_codes)) if stock_codes else None

    # 测试模式
    if args.test_mode:
        args.max_files = args.max_files or 5
        logger.info("🧪 运行在测试模式")

    logger.info("🚀 启动合股PDF上传脚本")
    logger.info(f"📁 源目录: {args.source_dir}")
    logger.info(f"📁 目标目录: {args.target_dir}")
    
    if stock_codes:
        logger.info(f"🎯 指定股票代码 ({len(stock_codes)} 个): {stock_codes[:10]}{'...' if len(stock_codes) > 10 else ''}")
    
    if args.max_files:
        logger.info(f"📝 最大文件数: {args.max_files}")

    try:
        # 创建上传器
        uploader = ConsolidationPDFUploader(args.source_dir, args.target_dir)
        
        # 执行上传
        result = await uploader.upload_all(
            stock_codes=stock_codes,
            max_files=args.max_files
        )
        
        if result["success"]:
            return 0
        else:
            logger.error(f"❌ 上传失败: {result.get('error', 'Unknown error')}")
            return 1
            
    except KeyboardInterrupt:
        logger.info("⏹️ 用户中断上传")
        return 1
    except Exception as e:
        logger.error(f"❌ 脚本执行失败: {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code)
