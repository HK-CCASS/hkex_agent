"""
工作流质量检查器
提供统一的质量评估和信心度分析功能
"""

import logging
from typing import Dict, List, Any, Optional, Union
from datetime import datetime

logger = logging.getLogger(__name__)


class QualityChecker:
    """统一的工作流质量检查器"""
    
    def __init__(self, quality_threshold: float = 0.5):
        """
        初始化质量检查器
        
        Args:
            quality_threshold: 质量分数阈值，低于此值将触发重试
        """
        self.quality_threshold = quality_threshold
    
    async def check_quality(self, 
                          analyses: Union[List[Optional[Dict[str, Any]]], Dict[str, Any]],
                          extract_confidence_func: callable = None) -> Dict[str, Any]:
        """
        执行质量检查
        
        Args:
            analyses: 分析结果列表或字典
            extract_confidence_func: 信心度提取函数（可选）
            
        Returns:
            质量检查结果
        """
        try:
            logger.info("执行质量检查")
            
            # 统一处理输入格式
            if isinstance(analyses, dict):
                # 对于字典格式（custom_workflow），提取values
                valid_analyses = [a for a in analyses.values() if a is not None and "error" not in a]
            else:
                # 对于列表格式（analysis_workflow），过滤None值
                valid_analyses = [a for a in analyses if a is not None and "error" not in a]
            
            # 计算质量分数
            total_analyses = len(analyses) if isinstance(analyses, list) else len(analyses)
            successful_analyses = len(valid_analyses)
            quality_score = successful_analyses / total_analyses if total_analyses > 0 else 0.0
            
            # 计算信心度分数
            confidence_scores = {}
            if extract_confidence_func:
                for i, analysis in enumerate(valid_analyses):
                    if isinstance(analysis, dict):
                        conf = extract_confidence_func(analysis)
                        key = analysis.get("analysis_summary", {}).get("stock_code", f"analysis_{i}")
                        confidence_scores[key] = conf
            
            result = {
                "quality_score": quality_score,
                "total_analyses": total_analyses,
                "successful_analyses": successful_analyses,
                "failed_analyses": total_analyses - successful_analyses,
                "confidence_scores": confidence_scores,
                "check_time": datetime.now().isoformat()
            }
            
            logger.info(f"质量检查完成，质量分数: {quality_score:.2f}")
            return result
            
        except Exception as e:
            logger.error(f"质量检查失败: {e}")
            raise
    
    def should_pass_quality_check(self, quality_score: float) -> bool:
        """
        判断是否通过质量检查
        
        Args:
            quality_score: 质量分数
            
        Returns:
            是否通过质量检查
        """
        return quality_score >= self.quality_threshold