"""
PDF文档解析器
处理港交所公告PDF文档的解析、分块和内容提取
"""

import re
import hashlib
import logging
from typing import List, Dict, Any, Optional, Tuple
from pathlib import Path
from dataclasses import dataclass
from datetime import datetime
import fitz  # PyMuPDF
import jieba

logger = logging.getLogger(__name__)


@dataclass
class DocumentChunk:
    """文档块数据类"""
    chunk_id: str
    doc_id: str
    chunk_index: int
    page_number: int
    text: str
    text_length: int
    text_hash: str
    bbox: List[float]  # [x1, y1, x2, y2]
    chunk_type: str  # paragraph, table, title, list, other
    table_data: Optional[str] = None
    is_header: bool = False  # 是否为开头语


@dataclass
class DocumentMetadata:
    """文档元数据"""
    doc_id: str
    file_path: str
    file_name: str
    file_size: int
    file_hash: str
    stock_code: str
    company_name: str
    document_type: str
    document_category: str
    document_title: str
    publish_date: Optional[datetime]
    page_count: int


class HKEXPDFParser:
    """港交所PDF解析器"""
    
    # 港交所公告开头语模式（这些内容不进行向量化）
    HEADER_PATTERNS = [
        r"香港交易及結算所有限公司.*不對本公告的內容承擔任何責任",
        r"香港交易所.*概不對本公告全部或任何部份內容而產生或因依賴該等內容而引致的任何損失承擔任何責任",
        r"The Stock Exchange of Hong Kong Limited.*takes no responsibility",
        r"本公告乃根據香港聯合交易所有限公司.*而刊載",
        r"This announcement is made pursuant to.*of The Stock Exchange of Hong Kong Limited",
        r"除另有說明外，本公告所載金額均以.*為單位",
        r"Unless otherwise stated.*are expressed in.*",
        r"緊急停牌|EMERGENCY SUSPENSION",
        r"恢復買賣|RESUMPTION OF TRADING"
    ]
    
    # Token计算配置
    TOKEN_TARGET_MIN = 250  # 300-50
    TOKEN_TARGET_MAX = 550  # 500+50
    TOKEN_IDEAL_MIN = 300
    TOKEN_IDEAL_MAX = 500
    
    def __init__(self):
        """初始化PDF解析器"""
        self.header_regex = re.compile('|'.join(self.HEADER_PATTERNS), re.IGNORECASE | re.DOTALL)
        logger.info("港交所PDF解析器初始化完成")
    
    def extract_metadata_from_path(self, file_path: Path) -> Dict[str, str]:
        """从文件路径提取元数据"""
        try:
            # 路径格式: stock_code/category/subcategory/filename.pdf
            # 例如: 00768/公告及通告/持續關連交易/2025-01-22_00768_開明投資_持續關連交易.pdf
            
            parts = file_path.parts
            
            if len(parts) >= 4:
                stock_code = parts[-4]  # 股票代码
                category = parts[-3]    # 分类
                subcategory = parts[-2] # 子分类
                filename = parts[-1]    # 文件名
                
                # 从文件名提取信息
                filename_parts = filename.replace('.pdf', '').split('_')
                
                publish_date = None
                company_name = ""
                document_title = ""
                
                if len(filename_parts) >= 3:
                    # 尝试解析日期 (YYYY-MM-DD)
                    try:
                        date_str = filename_parts[0]
                        publish_date = datetime.strptime(date_str, '%Y-%m-%d').date()
                    except:
                        pass
                    
                    # 公司名称通常在第三个部分
                    if len(filename_parts) > 2:
                        company_name = filename_parts[2]
                    
                    # 文档标题通常是后面的部分
                    if len(filename_parts) > 3:
                        document_title = '_'.join(filename_parts[3:])
                
                return {
                    'stock_code': stock_code,
                    'company_name': company_name,
                    'document_type': category,
                    'document_category': subcategory,
                    'document_title': document_title or filename,
                    'publish_date': publish_date
                }
            
        except Exception as e:
            logger.warning(f"从路径提取元数据失败: {e}")
        
        # 默认返回
        return {
            'stock_code': 'UNKNOWN',
            'company_name': '',
            'document_type': 'announcement',
            'document_category': 'general',
            'document_title': file_path.stem,
            'publish_date': None
        }
    
    def calculate_tokens(self, text: str) -> int:
        """
        计算文本的token数量
        中文使用jieba分词，英文按单词分割
        """
        if not text:
            return 0
        
        # 简单的token计算：中文字符计为1个token，英文单词计为1个token
        chinese_chars = len(re.findall(r'[\u4e00-\u9fff]', text))
        english_words = len(re.findall(r'\b[a-zA-Z]+\b', text))
        other_chars = len(re.sub(r'[\u4e00-\u9fff\s\b[a-zA-Z]+\b]', '', text))
        
        # 估算token数量
        tokens = chinese_chars + english_words + other_chars // 4
        return max(1, tokens)
    
    def is_header_content(self, text: str) -> bool:
        """判断是否为港交所开头语"""
        if not text or len(text.strip()) < 10:
            return False
        
        # 检查是否匹配开头语模式
        return bool(self.header_regex.search(text))
    
    def extract_text_blocks(self, pdf_path: Path) -> List[Dict[str, Any]]:
        """提取PDF中的文本块"""
        text_blocks = []
        
        try:
            doc = fitz.open(str(pdf_path))
            
            for page_num in range(len(doc)):
                page = doc[page_num]
                
                # 获取页面中的所有文本块
                blocks = page.get_text("dict")["blocks"]
                
                for block_num, block in enumerate(blocks):
                    if "lines" in block:  # 文本块
                        block_text = ""
                        bbox = block["bbox"]  # [x0, y0, x1, y1]
                        
                        # 合并块中的所有行
                        for line in block["lines"]:
                            for span in line["spans"]:
                                block_text += span["text"]
                            block_text += "\n"
                        
                        block_text = block_text.strip()
                        
                        if block_text and len(block_text) > 5:  # 过滤太短的文本
                            text_blocks.append({
                                'page_number': page_num + 1,
                                'block_number': block_num,
                                'text': block_text,
                                'bbox': list(bbox),
                                'type': 'text'
                            })
                    
                    elif "image" in block:  # 图片块（暂时跳过）
                        continue
            
            doc.close()
            
        except Exception as e:
            logger.error(f"提取PDF文本块失败: {e}")
            
        return text_blocks
    
    def merge_blocks_to_chunks(self, text_blocks: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """将文本块合并为合适大小的chunks"""
        chunks = []
        current_chunk_text = ""
        current_chunk_blocks = []
        current_page = 1
        
        for block in text_blocks:
            block_text = block['text']
            block_tokens = self.calculate_tokens(block_text)
            current_tokens = self.calculate_tokens(current_chunk_text)
            
            # 判断是否应该开始新的chunk
            should_split = False
            
            if current_tokens == 0:
                # 第一个块，直接添加
                pass
            elif current_tokens + block_tokens > self.TOKEN_TARGET_MAX:
                # 超过最大长度，必须分割
                should_split = True
            elif (current_tokens >= self.TOKEN_IDEAL_MIN and 
                  current_tokens + block_tokens > self.TOKEN_IDEAL_MAX):
                # 在理想范围内且加上新块会超过理想最大值，可以分割
                should_split = True
            elif block['page_number'] != current_page and current_tokens >= self.TOKEN_IDEAL_MIN:
                # 跨页且当前chunk已达到最小理想长度
                should_split = True
            
            if should_split and current_chunk_text:
                # 创建当前chunk
                chunks.append({
                    'text': current_chunk_text.strip(),
                    'blocks': current_chunk_blocks.copy(),
                    'page_number': current_page,
                    'token_count': current_tokens
                })
                
                # 重置
                current_chunk_text = ""
                current_chunk_blocks = []
                current_page = block['page_number']
            
            # 添加当前块
            if current_chunk_text:
                current_chunk_text += "\n\n"
            current_chunk_text += block_text
            current_chunk_blocks.append(block)
            current_page = block['page_number']
        
        # 添加最后一个chunk
        if current_chunk_text.strip():
            chunks.append({
                'text': current_chunk_text.strip(),
                'blocks': current_chunk_blocks,
                'page_number': current_page,
                'token_count': self.calculate_tokens(current_chunk_text)
            })
        
        return chunks
    
    def create_chunk_objects(self, 
                           chunks: List[Dict[str, Any]], 
                           doc_metadata: DocumentMetadata) -> List[DocumentChunk]:
        """创建DocumentChunk对象"""
        chunk_objects = []
        
        for i, chunk_data in enumerate(chunks):
            text = chunk_data['text']
            
            # 计算文本哈希
            text_hash = hashlib.md5(text.encode('utf-8')).hexdigest()
            
            # 生成chunk_id
            chunk_id = f"{doc_metadata.doc_id}_chunk_{i:04d}"
            
            # 计算边界框（合并所有块的边界框）
            if chunk_data['blocks']:
                min_x = min(block['bbox'][0] for block in chunk_data['blocks'])
                min_y = min(block['bbox'][1] for block in chunk_data['blocks'])
                max_x = max(block['bbox'][2] for block in chunk_data['blocks'])
                max_y = max(block['bbox'][3] for block in chunk_data['blocks'])
                bbox = [min_x, min_y, max_x, max_y]
            else:
                bbox = [0, 0, 0, 0]
            
            # 判断chunk类型
            chunk_type = self.classify_chunk_type(text)
            
            # 判断是否为开头语
            is_header = self.is_header_content(text)
            
            chunk_obj = DocumentChunk(
                chunk_id=chunk_id,
                doc_id=doc_metadata.doc_id,
                chunk_index=i,
                page_number=chunk_data['page_number'],
                text=text,
                text_length=len(text),
                text_hash=text_hash,
                bbox=bbox,
                chunk_type=chunk_type,
                is_header=is_header
            )
            
            chunk_objects.append(chunk_obj)
        
        return chunk_objects
    
    def classify_chunk_type(self, text: str) -> str:
        """分类chunk类型"""
        text_lower = text.lower()
        
        # 表格标识
        if ('|' in text and text.count('|') >= 3) or \
           ('表' in text and ('：' in text or ':' in text)):
            return 'table'
        
        # 标题标识
        if len(text) < 100 and (
            text.isupper() or
            re.match(r'^[一二三四五六七八九十\d]+[、\.]\s*[^\n]{5,50}$', text) or
            re.match(r'^[A-Z][A-Z\s\d\.\-]{5,50}$', text)
        ):
            return 'title'
        
        # 列表标识
        if re.search(r'^[\s]*[(\[（【]?[一二三四五六七八九十\d]+[)\]）】、\.]\s', text, re.MULTILINE):
            return 'list'
        
        # 默认为段落
        return 'paragraph'
    
    def parse_pdf(self, pdf_path: Path) -> Tuple[DocumentMetadata, List[DocumentChunk]]:
        """
        解析PDF文档
        
        Args:
            pdf_path: PDF文件路径
            
        Returns:
            (文档元数据, 文档块列表)
        """
        try:
            logger.info(f"开始解析PDF: {pdf_path}")
            
            # 1. 计算文件基本信息
            file_stats = pdf_path.stat()
            file_size = file_stats.st_size
            
            with open(pdf_path, 'rb') as f:
                file_hash = hashlib.md5(f.read()).hexdigest()
            
            # 2. 从路径提取元数据
            path_metadata = self.extract_metadata_from_path(pdf_path)
            
            # 3. 获取PDF页数
            try:
                doc = fitz.open(str(pdf_path))
                page_count = len(doc)
                doc.close()
            except:
                page_count = 0
            
            # 4. 创建文档元数据
            doc_id = f"doc_{file_hash[:16]}"
            
            doc_metadata = DocumentMetadata(
                doc_id=doc_id,
                file_path=str(pdf_path),
                file_name=pdf_path.name,
                file_size=file_size,
                file_hash=file_hash,
                stock_code=path_metadata['stock_code'],
                company_name=path_metadata['company_name'],
                document_type=path_metadata['document_type'],
                document_category=path_metadata['document_category'],
                document_title=path_metadata['document_title'],
                publish_date=path_metadata['publish_date'],
                page_count=page_count
            )
            
            # 5. 提取文本块
            text_blocks = self.extract_text_blocks(pdf_path)
            
            if not text_blocks:
                logger.warning(f"PDF中未提取到文本内容: {pdf_path}")
                return doc_metadata, []
            
            # 6. 合并为chunks
            chunks = self.merge_blocks_to_chunks(text_blocks)
            
            # 7. 创建chunk对象
            chunk_objects = self.create_chunk_objects(chunks, doc_metadata)
            
            # 8. 统计信息
            total_chunks = len(chunk_objects)
            header_chunks = sum(1 for chunk in chunk_objects if chunk.is_header)
            content_chunks = total_chunks - header_chunks
            
            avg_tokens = sum(self.calculate_tokens(chunk.text) for chunk in chunk_objects) / total_chunks if total_chunks > 0 else 0
            
            logger.info(f"PDF解析完成: {pdf_path}")
            logger.info(f"  总chunks: {total_chunks}, 开头语chunks: {header_chunks}, 内容chunks: {content_chunks}")
            logger.info(f"  平均token数: {avg_tokens:.1f}")
            
            return doc_metadata, chunk_objects
            
        except Exception as e:
            logger.error(f"解析PDF失败 {pdf_path}: {e}")
            raise
