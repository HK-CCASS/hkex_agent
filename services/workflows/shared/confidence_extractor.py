"""
信心度提取器
提供统一的信心度分析和提取功能
"""

import logging
from typing import Dict, Any, Optional

logger = logging.getLogger(__name__)


class ConfidenceExtractor:
    """统一的信心度提取器"""
    
    def __init__(self, default_confidence: float = 0.7):
        """
        初始化信心度提取器
        
        Args:
            default_confidence: 默认信心度值
        """
        self.default_confidence = default_confidence
    
    def extract_confidence(self, analysis: Dict[str, Any]) -> float:
        """
        从分析结果中提取信心度
        
        Args:
            analysis: 分析结果字典
            
        Returns:
            信心度分数（0.0-1.0）
        """
        try:
            # 定义可能的信心度字段
            confidence_fields = [
                'confidence_score', 
                'confidence', 
                'certainty',
                'reliability_score'
            ]
            
            # 递归搜索信心度
            confidence = self._search_confidence(analysis, confidence_fields)
            
            if confidence is not None:
                # 确保信心度在有效范围内
                return max(0.0, min(1.0, float(confidence)))
            
            # 特殊处理：从analysis_summary中提取
            if "analysis_summary" in analysis:
                summary = analysis["analysis_summary"]
                if isinstance(summary, dict):
                    summary_confidence = self._search_confidence(summary, confidence_fields)
                    if summary_confidence is not None:
                        return max(0.0, min(1.0, float(summary_confidence)))
            
            # 返回默认信心度
            return self.default_confidence
            
        except Exception as e:
            logger.warning(f"提取信心度时出错: {e}")
            return self.default_confidence
    
    def _search_confidence(self, data: Any, fields: list) -> Optional[float]:
        """
        递归搜索信心度字段
        
        Args:
            data: 要搜索的数据
            fields: 信心度字段列表
            
        Returns:
            找到的信心度值，未找到返回None
        """
        if isinstance(data, dict):
            # 直接查找字段
            for field in fields:
                if field in data:
                    try:
                        return float(data[field])
                    except (ValueError, TypeError):
                        continue
            
            # 递归搜索嵌套字典
            for value in data.values():
                if isinstance(value, (dict, list)):
                    result = self._search_confidence(value, fields)
                    if result is not None:
                        return result
        
        elif isinstance(data, list):
            # 搜索列表中的每个元素
            for item in data:
                if isinstance(item, (dict, list)):
                    result = self._search_confidence(item, fields)
                    if result is not None:
                        return result
        
        return None
    
    def extract_confidence_batch(self, analyses: Dict[str, Any]) -> Dict[str, float]:
        """
        批量提取多个分析结果的信心度
        
        Args:
            analyses: 分析结果字典
            
        Returns:
            信心度分数字典
        """
        confidence_scores = {}
        
        for agent_type, result in analyses.items():
            if result and "error" not in result:
                confidence_scores[agent_type] = self.extract_confidence(result)
        
        return confidence_scores