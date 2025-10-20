#!/usr/bin/env python3
"""
补充公告智能识别器
专门用于识别和分类港交所公告的类型和版本关系
"""

import re
import logging
from typing import Dict, List, Any, Optional
from datetime import datetime, timedelta
from dataclasses import dataclass

logger = logging.getLogger(__name__)


@dataclass
class AnnouncementAnalysis:
    """公告分析结果"""
    announcement_type: str  # 'original', 'supplementary', 'correction', 'update'
    keywords_found: List[str]
    confidence_score: float  # 0-1置信度
    related_pattern: Optional[str]
    version_info: Dict[str, Any]


class SupplementaryAnnouncementDetector:
    """
    补充公告智能识别器
    
    通过关键词匹配、内容分析和时间关系识别公告类型，
    特别针对港交所公告的补充、修正和更新版本。
    """
    
    # 补充公告关键词库（支持中英文和繁简体）
    SUPPLEMENTARY_KEYWORDS = {
        'supplementary': [
            '补充公告', '補充公告', 'supplementary announcement',
            '进一步公告', '進一步公告', 'further announcement', 
            '额外资料公告', '額外資料公告', 'additional information',
            '补充资料', '補充資料', 'supplemental information',
            '补充通知', '補充通知', 'supplemental notice',
            '进一步资料', '進一步資料', 'further information'
        ],
        'correction': [
            '更正公告', '更正', 'correction',
            '修正公告', '修正', 'amendment',
            '勘误公告', '勘誤公告', 'corrigendum',
            '错误更正', '錯誤更正', 'error correction',
            '纠正', '糾正', 'rectification'
        ],
        'clarification': [
            '澄清公告', '澄清', 'clarification',
            '说明公告', '說明公告', 'explanation',
            '明确说明', '明確說明', 'clear explanation',
            '进一步澄清', '進一步澄清', 'further clarification'
        ],
        'update': [
            '更新公告', '更新', 'update',
            '最新资料', '最新資料', 'latest information', 
            '修订公告', '修訂公告', 'revised announcement',
            '最新版本', 'latest version',
            '第二版', '第三版', 'second edition', 'third edition'
        ]
    }
    
    # 版本标识模式
    VERSION_PATTERNS = [
        r'第[二三四五六七八九十\d]+版',  # 第二版、第三版等
        r'版本\s*[二三四五六七八九十\d]+',  # 版本2、版本3等
        r'v[\d\.]+',  # v1.1, v2.0等
        r'revision\s*\d+',  # revision 1等
        r'\(修订\)',  # (修订)
        r'\(revised\)'  # (revised)
    ]
    
    # 时间敏感关键词（通常表示时效性更新）
    TIME_SENSITIVE_KEYWORDS = [
        '截止日期', '截止日', 'deadline', 'closing date',
        '延期', '延長', 'extension', 'postponement',
        '提前', 'advance', 'earlier',
        '变更时间', '變更時間', 'time change'
    ]
    
    def __init__(self):
        """初始化检测器"""
        # 编译正则表达式提高性能
        self.version_regex = re.compile('|'.join(self.VERSION_PATTERNS), re.IGNORECASE)
        self.time_sensitive_regex = re.compile('|'.join(self.TIME_SENSITIVE_KEYWORDS), re.IGNORECASE)
        
        logger.info("补充公告智能识别器初始化完成")
    
    def detect_announcement_type(self, document_title: str, 
                               document_content: str = None,
                               file_path: str = None) -> AnnouncementAnalysis:
        """
        检测公告类型和版本关系
        
        Args:
            document_title: 文档标题
            document_content: 文档内容（可选，用于深度分析）
            file_path: 文件路径（可选，用于路径分析）
            
        Returns:
            AnnouncementAnalysis: 分析结果
        """
        try:
            # 初始化结果
            keywords_found = []
            confidence_scores = {}
            version_info = {}
            
            # 1. 标题关键词分析
            title_analysis = self._analyze_title_keywords(document_title)
            keywords_found.extend(title_analysis['keywords'])
            confidence_scores.update(title_analysis['scores'])
            
            # 2. 版本标识分析
            version_analysis = self._analyze_version_patterns(document_title)
            if version_analysis['found']:
                keywords_found.extend(version_analysis['patterns'])
                confidence_scores['version_pattern'] = version_analysis['confidence']
                version_info.update(version_analysis['info'])
            
            # 3. 内容深度分析（如有）
            if document_content:
                content_analysis = self._analyze_content_patterns(document_content)
                confidence_scores['content_analysis'] = content_analysis['confidence']
                if content_analysis['pattern']:
                    version_info['content_pattern'] = content_analysis['pattern']
            
            # 4. 文件路径分析（如有）
            if file_path:
                path_analysis = self._analyze_file_path(file_path)
                if path_analysis['indicators']:
                    keywords_found.extend(path_analysis['indicators'])
                    confidence_scores['path_analysis'] = path_analysis['confidence']
            
            # 5. 确定最终类型和置信度
            final_type, final_confidence = self._determine_final_classification(confidence_scores)
            
            # 6. 识别关联模式
            related_pattern = self._identify_relationship_pattern(keywords_found, version_info)
            
            return AnnouncementAnalysis(
                announcement_type=final_type,
                keywords_found=keywords_found,
                confidence_score=final_confidence,
                related_pattern=related_pattern,
                version_info=version_info
            )
            
        except Exception as e:
            logger.error(f"公告类型检测失败: {e}")
            return AnnouncementAnalysis(
                announcement_type='original',
                keywords_found=[],
                confidence_score=0.0,
                related_pattern=None,
                version_info={}
            )
    
    def _analyze_title_keywords(self, title: str) -> Dict[str, Any]:
        """分析标题中的关键词"""
        title_lower = title.lower()
        found_keywords = []
        category_scores = {}
        
        for category, keywords in self.SUPPLEMENTARY_KEYWORDS.items():
            category_score = 0.0
            category_keywords = []
            
            for keyword in keywords:
                if keyword.lower() in title_lower:
                    category_keywords.append(keyword)
                    # 关键词权重计算
                    keyword_weight = self._calculate_keyword_weight(keyword, title_lower)
                    category_score = max(category_score, keyword_weight)
            
            if category_keywords:
                found_keywords.extend(category_keywords)
                category_scores[category] = category_score
        
        return {
            'keywords': found_keywords,
            'scores': category_scores
        }
    
    def _calculate_keyword_weight(self, keyword: str, text: str) -> float:
        """计算关键词权重"""
        # 基础权重
        base_weight = 0.6
        
        # 位置加权：出现在开头的权重更高
        position = text.find(keyword.lower())
        position_bonus = max(0.0, 0.3 - (position / len(text)) * 0.3)
        
        # 长度加权：更长的关键词权重更高
        length_bonus = min(0.2, len(keyword) / 50)
        
        # 专业性加权：特定专业术语权重更高
        specialty_bonus = 0.0
        if any(term in keyword for term in ['公告', 'announcement', '补充', 'supplementary']):
            specialty_bonus = 0.1
        
        return min(1.0, base_weight + position_bonus + length_bonus + specialty_bonus)
    
    def _analyze_version_patterns(self, title: str) -> Dict[str, Any]:
        """分析版本标识模式"""
        matches = self.version_regex.findall(title)
        
        if matches:
            confidence = 0.8 if len(matches) == 1 else 0.9  # 多个版本标识置信度更高
            
            version_info = {
                'version_indicators': matches,
                'likely_version_number': self._extract_version_number(matches[0]) if matches else None
            }
            
            return {
                'found': True,
                'patterns': matches,
                'confidence': confidence,
                'info': version_info
            }
        
        return {'found': False, 'patterns': [], 'confidence': 0.0, 'info': {}}
    
    def _extract_version_number(self, version_text: str) -> Optional[str]:
        """从版本文本中提取版本号"""
        # 提取数字或中文数字
        import re
        
        # 阿拉伯数字
        number_match = re.search(r'\d+', version_text)
        if number_match:
            return number_match.group()
        
        # 中文数字映射
        chinese_numbers = {
            '二': '2', '三': '3', '四': '4', '五': '5',
            '六': '6', '七': '7', '八': '8', '九': '9', '十': '10'
        }
        
        for chinese, arabic in chinese_numbers.items():
            if chinese in version_text:
                return arabic
        
        return None
    
    def _analyze_content_patterns(self, content: str) -> Dict[str, Any]:
        """分析内容模式"""
        confidence = 0.0
        pattern = None
        
        content_lower = content.lower()
        
        # 检查时间敏感内容
        if self.time_sensitive_regex.search(content):
            confidence += 0.2
            pattern = 'time_sensitive_update'
        
        # 检查引用先前公告的模式
        reference_patterns = [
            r'(本公司)?于\s*\d{4}年\d{1,2}月\d{1,2}日.*?公告',
            r'earlier announcement.*?dated',
            r'前述公告', r'上述公告', r'先前公告'
        ]
        
        for pattern_text in reference_patterns:
            if re.search(pattern_text, content_lower):
                confidence += 0.3
                pattern = 'references_previous_announcement'
                break
        
        # 检查更正/补充的明确声明
        correction_statements = [
            r'现更正如下', r'特此更正', r'hereby correct',
            r'补充说明', r'进一步说明', r'additional clarification'
        ]
        
        for statement in correction_statements:
            if re.search(statement, content_lower):
                confidence += 0.4
                pattern = 'explicit_correction_statement'
                break
        
        return {
            'confidence': min(1.0, confidence),
            'pattern': pattern
        }
    
    def _analyze_file_path(self, file_path: str) -> Dict[str, Any]:
        """分析文件路径中的指示信息"""
        path_lower = file_path.lower()
        indicators = []
        confidence = 0.0
        
        # 路径中的关键词
        path_keywords = ['supplement', 'correction', 'amendment', 'update', 'revised']
        
        for keyword in path_keywords:
            if keyword in path_lower:
                indicators.append(keyword)
                confidence += 0.1
        
        # 版本号在路径中
        if self.version_regex.search(file_path):
            indicators.append('version_in_path')
            confidence += 0.2
        
        return {
            'indicators': indicators,
            'confidence': min(1.0, confidence)
        }
    
    def _determine_final_classification(self, confidence_scores: Dict[str, float]) -> tuple:
        """确定最终分类和置信度"""
        
        # 如果没有任何指标，判定为原始公告
        if not confidence_scores:
            return 'original', 0.9
        
        # 计算每个类别的综合得分
        category_final_scores = {}
        
        # 关键词类别得分
        for category, score in confidence_scores.items():
            if category in self.SUPPLEMENTARY_KEYWORDS:
                category_final_scores[category] = score
        
        # 添加辅助指标的加分
        auxiliary_bonus = 0.0
        for key in ['version_pattern', 'content_analysis', 'path_analysis']:
            if key in confidence_scores:
                auxiliary_bonus += confidence_scores[key] * 0.2
        
        # 应用辅助加分到最高得分类别
        if category_final_scores:
            best_category = max(category_final_scores, key=category_final_scores.get)
            category_final_scores[best_category] += auxiliary_bonus
        
        # 确定最终类别
        if category_final_scores:
            final_category = max(category_final_scores, key=category_final_scores.get)
            final_confidence = min(1.0, category_final_scores[final_category])
            
            # 映射到标准类型
            type_mapping = {
                'supplementary': 'supplementary',
                'correction': 'correction', 
                'clarification': 'supplementary',  # 澄清归类为补充
                'update': 'update'
            }
            
            return type_mapping.get(final_category, 'supplementary'), final_confidence
        
        return 'original', 0.8
    
    def _identify_relationship_pattern(self, keywords: List[str], version_info: Dict) -> Optional[str]:
        """识别关联模式"""
        
        if not keywords and not version_info:
            return None
        
        # 版本序列模式
        if version_info.get('version_indicators'):
            return 'version_sequence'
        
        # 时间敏感更新模式
        time_keywords = ['deadline', 'extension', '截止', '延期']
        if any(keyword.lower() in ' '.join(keywords).lower() for keyword in time_keywords):
            return 'time_sensitive_update'
        
        # 错误更正模式
        correction_keywords = ['correction', 'error', '更正', '错误']
        if any(keyword.lower() in ' '.join(keywords).lower() for keyword in correction_keywords):
            return 'error_correction'
        
        # 信息补充模式
        supplement_keywords = ['supplementary', 'additional', '补充', '额外']
        if any(keyword.lower() in ' '.join(keywords).lower() for keyword in supplement_keywords):
            return 'information_supplement'
        
        return 'general_update'
    
    def get_announcement_priority(self, analysis: AnnouncementAnalysis) -> float:
        """
        根据公告类型和分析结果计算优先级权重
        
        Returns:
            float: 优先级权重 (0.0-1.0)，越高表示越应该优先展示
        """
        base_priority = {
            'correction': 1.0,      # 更正公告最高优先级
            'update': 0.9,          # 更新公告次高
            'supplementary': 0.8,   # 补充公告中等偏高
            'original': 0.6         # 原始公告基础优先级
        }
        
        priority = base_priority.get(analysis.announcement_type, 0.5)
        
        # 置信度调整
        confidence_bonus = analysis.confidence_score * 0.2
        
        # 版本信息调整
        if analysis.version_info.get('likely_version_number'):
            try:
                version_num = int(analysis.version_info['likely_version_number'])
                if version_num > 1:
                    priority += min(0.1, (version_num - 1) * 0.02)
            except:
                pass
        
        return min(1.0, priority + confidence_bonus)


# 便利函数
def detect_supplementary_announcement(title: str, content: str = None, file_path: str = None) -> AnnouncementAnalysis:
    """便利函数：检测补充公告"""
    detector = SupplementaryAnnouncementDetector()
    return detector.detect_announcement_type(title, content, file_path)


def is_supplementary_announcement(title: str, threshold: float = 0.5) -> bool:
    """便利函数：判断是否为补充公告"""
    analysis = detect_supplementary_announcement(title)
    return analysis.announcement_type != 'original' and analysis.confidence_score >= threshold
