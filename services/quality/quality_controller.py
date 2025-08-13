"""
质量控制器
实现分析质量评估、一致性检查和质量保证机制
"""

import logging
from typing import Dict, List, Any, Optional, Tuple
from datetime import datetime
import statistics
from decimal import Decimal
import json

logger = logging.getLogger(__name__)


class QualityMetrics:
    """质量指标"""
    
    def __init__(self):
        self.completeness_score = 0.0       # 完整性分数
        self.consistency_score = 0.0        # 一致性分数
        self.confidence_score = 0.0         # 信心度分数
        self.reliability_score = 0.0        # 可靠性分数
        self.timeliness_score = 0.0         # 时效性分数
        self.overall_score = 0.0            # 总体质量分数
        self.quality_level = "未评估"        # 质量等级
        
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "completeness_score": self.completeness_score,
            "consistency_score": self.consistency_score,
            "confidence_score": self.confidence_score,
            "reliability_score": self.reliability_score,
            "timeliness_score": self.timeliness_score,
            "overall_score": self.overall_score,
            "quality_level": self.quality_level,
            "assessment_time": datetime.now().isoformat()
        }


class QualityController:
    """质量控制器 - 负责分析质量评估和一致性检查"""
    
    def __init__(self):
        """初始化质量控制器"""
        self.quality_thresholds = {
            "excellent": 0.9,      # 优秀
            "good": 0.75,          # 良好
            "acceptable": 0.6,     # 可接受
            "poor": 0.4,           # 较差
            "unacceptable": 0.0    # 不可接受
        }
        
        self.weight_config = {
            "completeness": 0.25,    # 完整性权重
            "consistency": 0.25,     # 一致性权重
            "confidence": 0.20,      # 信心度权重
            "reliability": 0.20,     # 可靠性权重
            "timeliness": 0.10       # 时效性权重
        }
        
        logger.info("质量控制器初始化完成")
    
    async def assess_analysis_quality(self, 
                                    analysis_results: Dict[str, Any],
                                    context: Dict[str, Any] = None) -> QualityMetrics:
        """
        评估分析质量
        
        Args:
            analysis_results: 分析结果
            context: 上下文信息
            
        Returns:
            质量指标
        """
        try:
            logger.info("开始评估分析质量")
            
            metrics = QualityMetrics()
            
            # 1. 评估完整性
            metrics.completeness_score = await self._assess_completeness(analysis_results)
            
            # 2. 评估一致性
            metrics.consistency_score = await self._assess_consistency(analysis_results)
            
            # 3. 评估信心度
            metrics.confidence_score = await self._assess_confidence(analysis_results)
            
            # 4. 评估可靠性
            metrics.reliability_score = await self._assess_reliability(analysis_results, context)
            
            # 5. 评估时效性
            metrics.timeliness_score = await self._assess_timeliness(analysis_results, context)
            
            # 6. 计算总体质量分数
            metrics.overall_score = self._calculate_overall_score(metrics)
            
            # 7. 确定质量等级
            metrics.quality_level = self._determine_quality_level(metrics.overall_score)
            
            logger.info(f"质量评估完成，总体分数: {metrics.overall_score:.3f}, 等级: {metrics.quality_level}")
            return metrics
            
        except Exception as e:
            logger.error(f"质量评估失败: {e}")
            return QualityMetrics()
    
    async def check_consistency(self, 
                              expert_analyses: Dict[str, Any],
                              tolerance: float = 0.2) -> Dict[str, Any]:
        """
        检查专家分析一致性
        
        Args:
            expert_analyses: 专家分析结果
            tolerance: 容忍度阈值
            
        Returns:
            一致性检查结果
        """
        try:
            logger.info("开始一致性检查")
            
            if not expert_analyses:
                return {"error": "没有专家分析结果可供检查"}
            
            # 提取分析意见
            opinions = self._extract_opinions(expert_analyses)
            
            # 计算一致性分数
            consistency_scores = {}
            
            # 1. 建议一致性
            recommendations = [op.get("recommendation", "中性") for op in opinions.values()]
            consistency_scores["recommendation"] = self._calculate_recommendation_consistency(recommendations)
            
            # 2. 信心度一致性
            confidences = [op.get("confidence", 0.5) for op in opinions.values()]
            consistency_scores["confidence"] = self._calculate_confidence_consistency(confidences)
            
            # 3. 风险评估一致性
            risk_levels = [op.get("risk_level", "中等") for op in opinions.values()]
            consistency_scores["risk_level"] = self._calculate_risk_consistency(risk_levels)
            
            # 4. 量化指标一致性
            metrics_consistency = self._calculate_metrics_consistency(opinions)
            consistency_scores["metrics"] = metrics_consistency
            
            # 计算总体一致性
            overall_consistency = statistics.mean(consistency_scores.values())
            
            # 识别分歧点
            divergences = self._identify_divergences(expert_analyses, tolerance)
            
            # 生成一致性报告
            consistency_report = {
                "overall_consistency": overall_consistency,
                "consistency_level": self._classify_consistency(overall_consistency),
                "detailed_scores": consistency_scores,
                "expert_count": len(expert_analyses),
                "valid_opinions": len(opinions),
                "divergences": divergences,
                "is_acceptable": overall_consistency >= (1 - tolerance),
                "assessment_time": datetime.now().isoformat()
            }
            
            logger.info(f"一致性检查完成，总体一致性: {overall_consistency:.3f}")
            return consistency_report
            
        except Exception as e:
            logger.error(f"一致性检查失败: {e}")
            return {"error": f"一致性检查过程中发生错误: {str(e)}"}
    
    async def validate_analysis_output(self, 
                                     analysis: Dict[str, Any],
                                     required_fields: List[str] = None) -> Dict[str, Any]:
        """
        验证分析输出
        
        Args:
            analysis: 分析结果
            required_fields: 必需字段列表
            
        Returns:
            验证结果
        """
        try:
            logger.info("开始验证分析输出")
            
            validation_result = {
                "is_valid": True,
                "errors": [],
                "warnings": [],
                "missing_fields": [],
                "invalid_values": [],
                "validation_score": 1.0
            }
            
            # 默认必需字段
            if not required_fields:
                required_fields = [
                    "analysis_summary",
                    "recommendations", 
                    "risk_assessment",
                    "confidence_score"
                ]
            
            # 1. 检查必需字段
            for field in required_fields:
                if field not in analysis or analysis[field] is None:
                    validation_result["missing_fields"].append(field)
                    validation_result["errors"].append(f"缺少必需字段: {field}")
            
            # 2. 验证数据类型和值
            type_checks = [
                ("confidence_score", (int, float), lambda x: 0 <= x <= 1),
                ("analysis_time", str, None),
                ("stock_code", str, lambda x: len(x) >= 4)
            ]
            
            for field, expected_type, validator in type_checks:
                if field in analysis:
                    value = analysis[field]
                    # 类型检查
                    if not isinstance(value, expected_type):
                        validation_result["invalid_values"].append(f"{field}: 期望类型 {expected_type.__name__}, 实际类型 {type(value).__name__}")
                    # 值验证
                    elif validator and not validator(value):
                        validation_result["invalid_values"].append(f"{field}: 值 {value} 不符合要求")
            
            # 3. 检查逻辑一致性
            logical_checks = await self._perform_logical_checks(analysis)
            validation_result["warnings"].extend(logical_checks)
            
            # 4. 计算验证分数
            error_count = len(validation_result["errors"]) + len(validation_result["missing_fields"]) + len(validation_result["invalid_values"])
            warning_count = len(validation_result["warnings"])
            
            if error_count > 0:
                validation_result["is_valid"] = False
                validation_result["validation_score"] = max(0.0, 1.0 - (error_count * 0.3 + warning_count * 0.1))
            elif warning_count > 0:
                validation_result["validation_score"] = max(0.7, 1.0 - warning_count * 0.1)
            
            validation_result["validation_time"] = datetime.now().isoformat()
            
            logger.info(f"输出验证完成，验证分数: {validation_result['validation_score']:.3f}")
            return validation_result
            
        except Exception as e:
            logger.error(f"输出验证失败: {e}")
            return {
                "is_valid": False,
                "errors": [f"验证过程中发生错误: {str(e)}"],
                "validation_score": 0.0
            }
    
    async def generate_quality_report(self, 
                                    analysis_results: Dict[str, Any],
                                    context: Dict[str, Any] = None) -> Dict[str, Any]:
        """
        生成质量报告
        
        Args:
            analysis_results: 分析结果
            context: 上下文信息
            
        Returns:
            质量报告
        """
        try:
            logger.info("开始生成质量报告")
            
            # 1. 质量评估
            quality_metrics = await self.assess_analysis_quality(analysis_results, context)
            
            # 2. 一致性检查（如果有多个专家分析）
            consistency_report = None
            if "expert_analyses" in analysis_results:
                consistency_report = await self.check_consistency(analysis_results["expert_analyses"])
            
            # 3. 输出验证
            validation_results = {}
            if "expert_analyses" in analysis_results:
                for expert_type, analysis in analysis_results["expert_analyses"].items():
                    if analysis and "error" not in analysis:
                        validation_results[expert_type] = await self.validate_analysis_output(analysis)
            
            # 4. 生成改进建议
            improvement_suggestions = self._generate_improvement_suggestions(
                quality_metrics, consistency_report, validation_results
            )
            
            # 5. 生成风险标识
            quality_risks = self._identify_quality_risks(
                quality_metrics, consistency_report, validation_results
            )
            
            # 6. 构建质量报告
            quality_report = {
                "report_summary": {
                    "overall_quality_score": quality_metrics.overall_score,
                    "quality_level": quality_metrics.quality_level,
                    "is_acceptable": quality_metrics.overall_score >= self.quality_thresholds["acceptable"],
                    "assessment_time": datetime.now().isoformat()
                },
                "quality_metrics": quality_metrics.to_dict(),
                "consistency_analysis": consistency_report,
                "validation_results": validation_results,
                "quality_risks": quality_risks,
                "improvement_suggestions": improvement_suggestions,
                "quality_trends": self._analyze_quality_trends(context),
                "compliance_status": self._check_compliance(quality_metrics)
            }
            
            logger.info(f"质量报告生成完成，总体质量: {quality_metrics.quality_level}")
            return quality_report
            
        except Exception as e:
            logger.error(f"质量报告生成失败: {e}")
            return {"error": f"质量报告生成过程中发生错误: {str(e)}"}
    
    # 私有方法 - 质量评估
    async def _assess_completeness(self, analysis_results: Dict[str, Any]) -> float:
        """评估完整性"""
        try:
            completeness_score = 1.0
            
            # 检查专家分析完整性
            if "expert_analyses" in analysis_results:
                expert_analyses = analysis_results["expert_analyses"]
                total_experts = len(expert_analyses)
                if total_experts > 0:
                    successful_analyses = len([a for a in expert_analyses.values() if a and "error" not in a])
                    completeness_score *= successful_analyses / total_experts
            
            # 检查汇总分析完整性
            if "summary_analysis" in analysis_results:
                summary = analysis_results["summary_analysis"]
                if not summary or "error" in summary:
                    completeness_score *= 0.8
            
            # 检查关键字段完整性
            required_sections = ["analysis_summary", "final_recommendation"]
            missing_sections = sum(1 for section in required_sections if section not in analysis_results)
            if missing_sections > 0:
                completeness_score *= (1 - missing_sections / len(required_sections) * 0.5)
            
            return max(0.0, min(1.0, completeness_score))
            
        except Exception as e:
            logger.error(f"完整性评估失败: {e}")
            return 0.0
    
    async def _assess_consistency(self, analysis_results: Dict[str, Any]) -> float:
        """评估一致性"""
        try:
            if "expert_analyses" not in analysis_results:
                return 1.0  # 单一分析认为是一致的
            
            expert_analyses = analysis_results["expert_analyses"]
            if len(expert_analyses) < 2:
                return 1.0
            
            consistency_report = await self.check_consistency(expert_analyses)
            return consistency_report.get("overall_consistency", 0.5)
            
        except Exception as e:
            logger.error(f"一致性评估失败: {e}")
            return 0.5
    
    async def _assess_confidence(self, analysis_results: Dict[str, Any]) -> float:
        """评估信心度"""
        try:
            confidences = []
            
            # 从专家分析中提取信心度
            if "expert_analyses" in analysis_results:
                for analysis in analysis_results["expert_analyses"].values():
                    if analysis and "error" not in analysis:
                        conf = self._extract_confidence_from_analysis(analysis)
                        if conf > 0:
                            confidences.append(conf)
            
            # 从汇总分析中提取信心度
            if "summary_analysis" in analysis_results:
                summary = analysis_results["summary_analysis"]
                if summary and "error" not in summary:
                    if "综合评级" in summary:
                        rating = summary["综合评级"]
                        conf = rating.get("confidence_score", 0.5)
                        confidences.append(conf)
            
            return statistics.mean(confidences) if confidences else 0.5
            
        except Exception as e:
            logger.error(f"信心度评估失败: {e}")
            return 0.5
    
    async def _assess_reliability(self, analysis_results: Dict[str, Any], context: Dict[str, Any] = None) -> float:
        """评估可靠性"""
        try:
            reliability_score = 1.0
            
            # 检查错误率
            if "expert_analyses" in analysis_results:
                expert_analyses = analysis_results["expert_analyses"]
                total_analyses = len(expert_analyses)
                error_analyses = len([a for a in expert_analyses.values() if not a or "error" in a])
                if total_analyses > 0:
                    error_rate = error_analyses / total_analyses
                    reliability_score *= (1 - error_rate)
            
            # 检查数据源可靠性
            if context and "data_sources" in context:
                data_quality = context["data_sources"].get("quality_score", 1.0)
                reliability_score *= data_quality
            
            # 检查分析方法可靠性
            methodology_score = self._assess_methodology_reliability(analysis_results)
            reliability_score *= methodology_score
            
            return max(0.0, min(1.0, reliability_score))
            
        except Exception as e:
            logger.error(f"可靠性评估失败: {e}")
            return 0.5
    
    async def _assess_timeliness(self, analysis_results: Dict[str, Any], context: Dict[str, Any] = None) -> float:
        """评估时效性"""
        try:
            # 简化实现：基于分析时间和事件时间的差异
            timeliness_score = 1.0
            
            current_time = datetime.now()
            
            # 检查分析时间
            if "analysis_summary" in analysis_results:
                summary = analysis_results["analysis_summary"]
                if "analysis_time" in summary:
                    try:
                        analysis_time = datetime.fromisoformat(summary["analysis_time"])
                        time_diff = (current_time - analysis_time).total_seconds() / 3600  # 小时
                        # 超过1小时开始减分
                        if time_diff > 1:
                            timeliness_score *= max(0.5, 1 - (time_diff - 1) * 0.1)
                    except:
                        pass
            
            return max(0.0, min(1.0, timeliness_score))
            
        except Exception as e:
            logger.error(f"时效性评估失败: {e}")
            return 0.8
    
    def _calculate_overall_score(self, metrics: QualityMetrics) -> float:
        """计算总体质量分数"""
        try:
            overall_score = (
                metrics.completeness_score * self.weight_config["completeness"] +
                metrics.consistency_score * self.weight_config["consistency"] +
                metrics.confidence_score * self.weight_config["confidence"] +
                metrics.reliability_score * self.weight_config["reliability"] +
                metrics.timeliness_score * self.weight_config["timeliness"]
            )
            return max(0.0, min(1.0, overall_score))
        except:
            return 0.0
    
    def _determine_quality_level(self, overall_score: float) -> str:
        """确定质量等级"""
        if overall_score >= self.quality_thresholds["excellent"]:
            return "优秀"
        elif overall_score >= self.quality_thresholds["good"]:
            return "良好"
        elif overall_score >= self.quality_thresholds["acceptable"]:
            return "可接受"
        elif overall_score >= self.quality_thresholds["poor"]:
            return "较差"
        else:
            return "不可接受"
    
    # 一致性检查辅助方法
    def _extract_opinions(self, expert_analyses: Dict[str, Any]) -> Dict[str, Dict[str, Any]]:
        """提取专家意见"""
        opinions = {}
        
        for expert_type, analysis in expert_analyses.items():
            if analysis and "error" not in analysis:
                opinion = {
                    "recommendation": self._extract_recommendation(analysis),
                    "confidence": self._extract_confidence_from_analysis(analysis),
                    "risk_level": self._extract_risk_level(analysis),
                    "key_metrics": self._extract_key_metrics(analysis)
                }
                opinions[expert_type] = opinion
        
        return opinions
    
    def _extract_recommendation(self, analysis: Dict[str, Any]) -> str:
        """提取建议"""
        recommendation_fields = [
            "investment_recommendation", "recommendation", "overall_recommendation",
            "strategy_recommendation", "final_advice"
        ]
        
        for field in recommendation_fields:
            if field in analysis:
                rec = analysis[field]
                if isinstance(rec, dict):
                    return rec.get("overall_recommendation", "中性")
                elif isinstance(rec, str):
                    return rec
        
        return "中性"
    
    def _extract_confidence_from_analysis(self, analysis: Dict[str, Any]) -> float:
        """从分析中提取信心度"""
        confidence_fields = ["confidence_score", "confidence", "certainty"]
        
        for field in confidence_fields:
            if field in analysis:
                conf = analysis[field]
                if isinstance(conf, (int, float)):
                    return min(1.0, max(0.0, conf))
        
        return 0.5
    
    def _extract_risk_level(self, analysis: Dict[str, Any]) -> str:
        """提取风险等级"""
        risk_fields = ["risk_level", "risk_assessment", "risk_rating"]
        
        for field in risk_fields:
            if field in analysis:
                risk = analysis[field]
                if isinstance(risk, str):
                    return risk
                elif isinstance(risk, dict):
                    return risk.get("risk_level", "中等")
        
        return "中等"
    
    def _extract_key_metrics(self, analysis: Dict[str, Any]) -> Dict[str, Any]:
        """提取关键指标"""
        metrics = {}
        
        metric_fields = ["financial_metrics", "metrics", "quantitative_analysis"]
        
        for field in metric_fields:
            if field in analysis and isinstance(analysis[field], dict):
                for k, v in analysis[field].items():
                    if isinstance(v, (int, float)):
                        metrics[k] = v
        
        return metrics
    
    def _calculate_recommendation_consistency(self, recommendations: List[str]) -> float:
        """计算建议一致性"""
        if not recommendations:
            return 0.0
        
        rec_counts = {}
        for rec in recommendations:
            rec_counts[rec] = rec_counts.get(rec, 0) + 1
        
        max_count = max(rec_counts.values())
        return max_count / len(recommendations)
    
    def _calculate_confidence_consistency(self, confidences: List[float]) -> float:
        """计算信心度一致性"""
        if len(confidences) < 2:
            return 1.0
        
        std_dev = statistics.stdev(confidences)
        return max(0.0, 1.0 - std_dev)
    
    def _calculate_risk_consistency(self, risk_levels: List[str]) -> float:
        """计算风险评估一致性"""
        if not risk_levels:
            return 0.0
        
        risk_counts = {}
        for risk in risk_levels:
            risk_counts[risk] = risk_counts.get(risk, 0) + 1
        
        max_count = max(risk_counts.values())
        return max_count / len(risk_levels)
    
    def _calculate_metrics_consistency(self, opinions: Dict[str, Dict[str, Any]]) -> float:
        """计算量化指标一致性"""
        try:
            all_metrics = {}
            
            for expert, opinion in opinions.items():
                metrics = opinion.get("key_metrics", {})
                for metric_name, value in metrics.items():
                    if metric_name not in all_metrics:
                        all_metrics[metric_name] = []
                    all_metrics[metric_name].append(value)
            
            if not all_metrics:
                return 1.0
            
            consistency_scores = []
            for metric_name, values in all_metrics.items():
                if len(values) > 1:
                    # 计算相对标准差
                    mean_val = statistics.mean(values)
                    if mean_val != 0:
                        std_dev = statistics.stdev(values)
                        cv = std_dev / abs(mean_val)  # 变异系数
                        consistency = max(0.0, 1.0 - cv)
                        consistency_scores.append(consistency)
            
            return statistics.mean(consistency_scores) if consistency_scores else 1.0
            
        except Exception as e:
            logger.error(f"指标一致性计算失败: {e}")
            return 0.5
    
    def _classify_consistency(self, consistency_score: float) -> str:
        """分类一致性水平"""
        if consistency_score >= 0.9:
            return "高度一致"
        elif consistency_score >= 0.7:
            return "一般一致"
        elif consistency_score >= 0.5:
            return "轻微一致"
        else:
            return "明显分歧"
    
    def _identify_divergences(self, expert_analyses: Dict[str, Any], tolerance: float) -> List[Dict[str, Any]]:
        """识别分歧点"""
        divergences = []
        
        try:
            opinions = self._extract_opinions(expert_analyses)
            
            # 检查建议分歧
            recommendations = {}
            for expert, opinion in opinions.items():
                rec = opinion.get("recommendation", "中性")
                if rec not in recommendations:
                    recommendations[rec] = []
                recommendations[rec].append(expert)
            
            if len(recommendations) > 1:
                for rec, supporting_experts in recommendations.items():
                    divergences.append({
                        "type": "recommendation",
                        "value": rec,
                        "supporting_experts": supporting_experts,
                        "support_ratio": len(supporting_experts) / len(opinions)
                    })
            
            # 检查信心度分歧
            confidences = [(expert, opinion.get("confidence", 0.5)) for expert, opinion in opinions.items()]
            if len(confidences) > 1:
                conf_values = [c[1] for c in confidences]
                if statistics.stdev(conf_values) > tolerance:
                    divergences.append({
                        "type": "confidence",
                        "values": confidences,
                        "std_deviation": statistics.stdev(conf_values)
                    })
            
        except Exception as e:
            logger.error(f"分歧识别失败: {e}")
        
        return divergences
    
    # 验证辅助方法
    async def _perform_logical_checks(self, analysis: Dict[str, Any]) -> List[str]:
        """执行逻辑检查"""
        warnings = []
        
        try:
            # 检查建议与风险等级的逻辑一致性
            recommendation = self._extract_recommendation(analysis)
            risk_level = self._extract_risk_level(analysis)
            
            if recommendation in ["强烈推荐", "推荐"] and risk_level == "高":
                warnings.append("建议为推荐但风险等级为高，可能存在逻辑不一致")
            
            if recommendation in ["不推荐", "强烈不推荐"] and risk_level == "低":
                warnings.append("建议为不推荐但风险等级为低，可能存在逻辑不一致")
            
            # 检查信心度与建议强度的一致性
            confidence = self._extract_confidence_from_analysis(analysis)
            if recommendation in ["强烈推荐", "强烈不推荐"] and confidence < 0.7:
                warnings.append("强烈建议但信心度较低，可能存在逻辑不一致")
            
        except Exception as e:
            logger.error(f"逻辑检查失败: {e}")
        
        return warnings
    
    def _assess_methodology_reliability(self, analysis_results: Dict[str, Any]) -> float:
        """评估分析方法可靠性"""
        try:
            reliability_score = 1.0
            
            # 检查是否使用了多种分析方法
            if "expert_analyses" in analysis_results:
                expert_count = len(analysis_results["expert_analyses"])
                if expert_count >= 3:
                    reliability_score *= 1.1  # 多专家分析加分
                elif expert_count == 1:
                    reliability_score *= 0.8  # 单一专家减分
            
            # 检查是否有汇总分析
            if "summary_analysis" in analysis_results:
                summary = analysis_results["summary_analysis"]
                if summary and "error" not in summary:
                    reliability_score *= 1.05  # 汇总分析加分
            
            return min(1.0, reliability_score)
            
        except Exception as e:
            logger.error(f"方法可靠性评估失败: {e}")
            return 0.8
    
    # 报告生成辅助方法
    def _generate_improvement_suggestions(self, quality_metrics: QualityMetrics, 
                                        consistency_report: Dict[str, Any],
                                        validation_results: Dict[str, Any]) -> List[str]:
        """生成改进建议"""
        suggestions = []
        
        try:
            # 基于质量指标的建议
            if quality_metrics.completeness_score < 0.8:
                suggestions.append("提高分析完整性：确保所有必要的分析步骤都已完成")
            
            if quality_metrics.consistency_score < 0.7:
                suggestions.append("改善分析一致性：审查专家意见分歧，寻求共识")
            
            if quality_metrics.confidence_score < 0.6:
                suggestions.append("增强分析信心度：补充更多数据支持或采用更可靠的分析方法")
            
            if quality_metrics.reliability_score < 0.7:
                suggestions.append("提升分析可靠性：检查数据源质量，改进分析方法")
            
            # 基于一致性报告的建议
            if consistency_report and not consistency_report.get("is_acceptable", True):
                suggestions.append("解决专家意见分歧：进行深入讨论或寻求额外专家意见")
            
            # 基于验证结果的建议
            for expert_type, validation in validation_results.items():
                if not validation.get("is_valid", True):
                    suggestions.append(f"修复{expert_type}分析的输出问题：{', '.join(validation.get('errors', []))}")
            
        except Exception as e:
            logger.error(f"改进建议生成失败: {e}")
        
        return suggestions[:5]  # 限制建议数量
    
    def _identify_quality_risks(self, quality_metrics: QualityMetrics,
                              consistency_report: Dict[str, Any],
                              validation_results: Dict[str, Any]) -> List[Dict[str, Any]]:
        """识别质量风险"""
        risks = []
        
        try:
            # 低质量风险
            if quality_metrics.overall_score < self.quality_thresholds["acceptable"]:
                risks.append({
                    "type": "low_quality",
                    "severity": "high",
                    "description": f"总体质量分数过低 ({quality_metrics.overall_score:.2f})",
                    "impact": "可能导致错误的投资决策"
                })
            
            # 一致性风险
            if consistency_report and not consistency_report.get("is_acceptable", True):
                risks.append({
                    "type": "inconsistency",
                    "severity": "medium",
                    "description": "专家意见存在显著分歧",
                    "impact": "增加决策不确定性"
                })
            
            # 可靠性风险
            if quality_metrics.reliability_score < 0.6:
                risks.append({
                    "type": "reliability",
                    "severity": "medium",
                    "description": "分析可靠性不足",
                    "impact": "分析结果可信度降低"
                })
            
        except Exception as e:
            logger.error(f"质量风险识别失败: {e}")
        
        return risks
    
    def _analyze_quality_trends(self, context: Dict[str, Any] = None) -> Dict[str, Any]:
        """分析质量趋势"""
        # 简化实现，实际应该基于历史数据
        return {
            "trend": "stable",
            "recent_average": 0.75,
            "improvement_rate": 0.05,
            "note": "质量趋势分析需要历史数据支持"
        }
    
    def _check_compliance(self, quality_metrics: QualityMetrics) -> Dict[str, Any]:
        """检查合规性"""
        return {
            "is_compliant": quality_metrics.overall_score >= self.quality_thresholds["acceptable"],
            "compliance_score": quality_metrics.overall_score,
            "required_threshold": self.quality_thresholds["acceptable"],
            "compliance_level": "符合要求" if quality_metrics.overall_score >= self.quality_thresholds["acceptable"] else "不符合要求"
        }
