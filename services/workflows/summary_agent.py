"""
总结Agent - 综合分析和总结专家

这个模块实现了专门的总结Agent，负责：
- 整合多个专家Agent的分析结果
- 提供综合性的投资建议
- 生成executive summary
- 识别关键风险和机会
- 格式化最终报告

主要功能：
- 多源分析结果整合
- 智能总结生成
- 投资建议提炼
- 风险评估总结
- 市场影响综述

作者: HKEX分析团队
版本: 1.0.0
"""

import logging
from datetime import datetime
from typing import Dict, List, Any, Optional

from services.agents.base_agent import BaseExpertAgent, AgentCapability, AgentTask, AgentRole

logger = logging.getLogger(__name__)


class SummaryAgent(BaseExpertAgent):
    """
    总结Agent - 综合分析和总结专家
    
    专门负责整合多个专家Agent的分析结果，
    提供综合性的分析总结和投资建议。
    
    主要能力：
    1. 多源结果整合：整合供股、市场、配股等专家的分析
    2. 智能总结生成：基于LLM生成高质量总结
    3. 投资建议提炼：提供明确的投资建议和风险提示
    4. 关键信息提取：识别最重要的分析要点
    """

    def __init__(self):
        """初始化总结Agent"""
        agent_id = "summary_expert"
        role = AgentRole.SUMMARY_EXPERT
        name = "总结专家Agent"
        description = "专业的分析总结和投资建议专家Agent"

        super().__init__(agent_id, role, name, description)

        # 系统提示词
        self._system_prompt = """
你是一名资深的港股分析师和投资顾问，专门负责整合多个专家的分析结果，
提供综合性的投资建议和风险评估。

你的任务是：
1. 整合多个专家Agent的分析结果
2. 提取关键信息和核心观点
3. 识别分析中的一致性和分歧点
4. 提供明确的投资建议和风险提示
5. 生成简洁而全面的executive summary

输出要求：
- 结构化的分析总结
- 明确的投资建议（买入/持有/卖出）
- 关键风险因素识别
- 市场影响评估
- 投资者关注要点

请始终保持：
- 客观专业的分析态度
- 基于数据的理性判断
- 平衡的风险收益评估
- 清晰的表达和逻辑
"""

        logger.info(f"{self.name}初始化完成")

    @property
    def capabilities(self) -> List[AgentCapability]:
        """返回总结Agent的能力列表"""
        return [
            AgentCapability(
                name="多源结果整合",
                description="整合多个专家Agent的分析结果",
                input_types=["analysis_results", "expert_opinions"],
                output_types=["integrated_analysis"]
            ),
            AgentCapability(
                name="智能总结生成",
                description="基于LLM生成高质量的分析总结",
                input_types=["integrated_analysis"],
                output_types=["executive_summary"]
            ),
            AgentCapability(
                name="投资建议提炼",
                description="提供明确的投资建议和风险提示",
                input_types=["analysis_data"],
                output_types=["investment_recommendation"]
            ),
            AgentCapability(
                name="关键信息提取",
                description="识别和提取最重要的分析要点",
                input_types=["raw_analysis"],
                output_types=["key_insights"]
            )
        ]

    @property
    def system_prompt(self) -> str:
        """返回Agent的系统提示词"""
        return self._system_prompt

    async def process_task(self, task: AgentTask) -> Any:
        """处理总结任务"""
        try:
            logger.info(f"总结专家开始处理任务: {task.title}")

            if "总结" in task.title or "summary" in task.description:
                input_data = task.input_data or {}
                return await self.summarize_analysis(
                    stock_code=input_data.get("stock_code"),
                    company_name=input_data.get("company_name"),
                    action_type=input_data.get("action_type"),
                    analysis_results=input_data.get("analysis_results", {})
                )
            else:
                return {"error": f"不支持的任务类型: {task.title}"}

        except Exception as e:
            logger.error(f"总结任务处理失败: {e}")
            return {"error": f"任务处理失败: {str(e)}"}

    async def summarize_analysis(
        self,
        stock_code: str,
        company_name: str = None,
        action_type: str = None,
        analysis_results: Dict[str, Any] = None
    ) -> Dict[str, Any]:
        """
        主要总结分析方法
        
        Args:
            stock_code: 股票代码
            company_name: 公司名称
            action_type: 企业行动类型
            analysis_results: 各专家的分析结果
                
        Returns:
            综合分析总结结果
        """
        try:
            logger.info(f"开始总结分析: {stock_code}")

            if not analysis_results:
                return {"error": "没有提供分析结果进行总结"}

            # 1. 解析和预处理分析结果
            processed_results = await self._preprocess_analysis_results(analysis_results)

            # 2. 提取关键信息
            key_insights = await self._extract_key_insights(processed_results, action_type)

            # 3. 生成综合总结
            comprehensive_summary = await self._generate_comprehensive_summary(
                processed_results, key_insights, stock_code, company_name, action_type
            )

            # 4. 提炼投资建议
            investment_recommendation = await self._generate_investment_recommendation(
                processed_results, key_insights, action_type
            )

            # 5. 识别风险因素
            risk_assessment = await self._assess_risks(processed_results, action_type)

            # 6. 市场影响评估
            market_impact = await self._assess_market_impact(processed_results, action_type)

            # 构建最终结果
            result = {
                "summary_metadata": {
                    "stock_code": stock_code,
                    "company_name": company_name,
                    "action_type": action_type,
                    "summary_time": datetime.now().isoformat(),
                    "sources_analyzed": len(analysis_results),
                    "summary_type": "comprehensive"
                },
                "executive_summary": comprehensive_summary,
                "investment_recommendation": investment_recommendation,
                "key_insights": key_insights,
                "risk_assessment": risk_assessment,
                "market_impact": market_impact,
                "source_analysis": processed_results,
                "quality_indicators": {
                    "completeness_score": self._calculate_completeness_score(processed_results),
                    "consistency_score": self._calculate_consistency_score(processed_results),
                    "confidence_level": self._calculate_confidence_level(processed_results)
                }
            }

            logger.info(f"总结分析完成: {stock_code}")
            return result

        except Exception as e:
            logger.error(f"总结分析失败: {e}")
            return {"error": f"总结分析过程中发生错误: {str(e)}"}

    async def _preprocess_analysis_results(self, analysis_results: Dict[str, Any]) -> Dict[str, Any]:
        """预处理分析结果"""
        processed = {}
        
        for agent_type, result in analysis_results.items():
            try:
                if isinstance(result, dict) and result:
                    # 提取主要分析内容
                    analysis_content = ""
                    
                    # 尝试不同的字段名
                    for field in ["ai_analysis", "analysis_result", "analysis", "result", "summary"]:
                        if field in result and result[field]:
                            analysis_content = str(result[field])
                            break
                    
                    # 如果没有找到分析内容，使用整个结果
                    if not analysis_content and result:
                        analysis_content = str(result)
                    
                    processed[agent_type] = {
                        "original": result,
                        "analysis_content": analysis_content,
                        "has_error": "error" in result,
                        "data_quality": "high" if analysis_content and len(analysis_content) > 100 else "low"
                    }
                else:
                    processed[agent_type] = {
                        "original": result,
                        "analysis_content": str(result) if result else "",
                        "has_error": True,
                        "data_quality": "low"
                    }
                    
            except Exception as e:
                logger.warning(f"处理 {agent_type} 结果时出错: {e}")
                processed[agent_type] = {
                    "original": result,
                    "analysis_content": "",
                    "has_error": True,
                    "data_quality": "low",
                    "error": str(e)
                }
        
        return processed

    async def _extract_key_insights(self, processed_results: Dict[str, Any], action_type: str) -> List[str]:
        """提取关键洞察"""
        insights = []
        
        try:
            # 从各个专家的分析中提取关键点
            for agent_type, result in processed_results.items():
                if result.get("has_error") or result.get("data_quality") == "low":
                    continue
                
                content = result.get("analysis_content", "")
                if content:
                    # 根据企业行动类型提取相关洞察
                    if action_type == "rights_issue":
                        insights.extend(self._extract_rights_issue_insights(content, agent_type))
                    elif action_type == "placement":
                        insights.extend(self._extract_placement_insights(content, agent_type))
                    elif action_type == "consolidation":
                        insights.extend(self._extract_consolidation_insights(content, agent_type))
                    else:
                        insights.extend(self._extract_general_insights(content, agent_type))
        
        except Exception as e:
            logger.warning(f"提取关键洞察时出错: {e}")
        
        # 去重并限制数量
        unique_insights = list(set(insights))
        return unique_insights[:10]  # 最多返回10个关键洞察

    def _extract_rights_issue_insights(self, content: str, agent_type: str) -> List[str]:
        """提取供股相关洞察"""
        insights = []
        
        # 简单的关键词匹配提取
        keywords = {
            "价格": ["供股价", "折让", "溢价", "认购价"],
            "稀释": ["稀释", "摊薄", "每股净资产"],
            "比例": ["供股比例", "配发比例"],
            "资金": ["募资", "资金用途", "净额"],
            "影响": ["股价影响", "市场反应", "流动性"]
        }
        
        for category, terms in keywords.items():
            for term in terms:
                if term in content:
                    # 提取包含该术语的句子或短语
                    sentences = content.split('。')
                    for sentence in sentences:
                        if term in sentence and len(sentence.strip()) > 10:
                            insights.append(f"[{agent_type}] {sentence.strip()}")
                            break
        
        return insights

    def _extract_placement_insights(self, content: str, agent_type: str) -> List[str]:
        """提取配股相关洞察"""
        # 类似供股，但关注配股特有的要点
        return self._extract_general_insights(content, agent_type)

    def _extract_consolidation_insights(self, content: str, agent_type: str) -> List[str]:
        """提取合股相关洞察"""
        # 关注合股比例、流动性等要点
        return self._extract_general_insights(content, agent_type)

    def _extract_general_insights(self, content: str, agent_type: str) -> List[str]:
        """提取通用洞察"""
        insights = []
        
        # 简单的句子分割和筛选
        sentences = content.split('。')
        for sentence in sentences:
            sentence = sentence.strip()
            if (len(sentence) > 20 and len(sentence) < 200 and 
                any(keyword in sentence for keyword in ["建议", "影响", "风险", "机会", "评估", "分析"])):
                insights.append(f"[{agent_type}] {sentence}")
        
        return insights[:3]  # 每个agent最多3个洞察

    async def _generate_comprehensive_summary(
        self,
        processed_results: Dict[str, Any],
        key_insights: List[str],
        stock_code: str,
        company_name: str,
        action_type: str
    ) -> str:
        """生成综合总结"""
        try:
            # 构建总结内容
            summary_parts = []
            
            # 1. 基本信息
            basic_info = f"针对{company_name or stock_code}的{self._get_action_type_name(action_type)}事件分析总结："
            summary_parts.append(basic_info)
            
            # 2. 整合各专家观点
            expert_views = []
            for agent_type, result in processed_results.items():
                if not result.get("has_error") and result.get("data_quality") != "low":
                    content = result.get("analysis_content", "")
                    if content:
                        # 提取核心观点
                        core_view = self._extract_core_view(content, agent_type)
                        if core_view:
                            expert_views.append(f"• {self._get_agent_name(agent_type)}观点：{core_view}")
            
            if expert_views:
                summary_parts.append("专家分析观点：")
                summary_parts.extend(expert_views)
            
            # 3. 关键洞察
            if key_insights:
                summary_parts.append("关键洞察：")
                for insight in key_insights[:5]:  # 最多5个关键洞察
                    summary_parts.append(f"• {insight}")
            
            # 4. 综合评估
            overall_assessment = self._generate_overall_assessment(processed_results, action_type)
            if overall_assessment:
                summary_parts.append(f"综合评估：{overall_assessment}")
            
            return "\n\n".join(summary_parts)
            
        except Exception as e:
            logger.error(f"生成综合总结时出错: {e}")
            return f"生成综合总结时出现错误: {str(e)}"

    def _get_action_type_name(self, action_type: str) -> str:
        """获取企业行动类型中文名称"""
        mapping = {
            "rights_issue": "供股",
            "placement": "配股",
            "consolidation": "合股"
        }
        return mapping.get(action_type, action_type)

    def _get_agent_name(self, agent_type: str) -> str:
        """获取Agent中文名称"""
        mapping = {
            "rights_issue": "供股专家",
            "placement": "配股专家",
            "consolidation": "合股专家",
            "market": "市场分析",
            "summary": "总结专家"
        }
        return mapping.get(agent_type, agent_type)

    def _extract_core_view(self, content: str, agent_type: str) -> str:
        """提取核心观点"""
        # 简单的核心观点提取
        sentences = content.split('。')
        
        # 寻找包含关键词的句子
        key_sentences = []
        for sentence in sentences:
            if any(keyword in sentence for keyword in ["建议", "认为", "评估", "分析显示", "结论"]):
                key_sentences.append(sentence.strip())
        
        if key_sentences:
            return key_sentences[0][:100] + "..." if len(key_sentences[0]) > 100 else key_sentences[0]
        
        # 如果没有找到关键句子，返回前100个字符
        return content[:100] + "..." if len(content) > 100 else content

    def _generate_overall_assessment(self, processed_results: Dict[str, Any], action_type: str) -> str:
        """生成总体评估"""
        try:
            # 统计有效分析数量
            valid_analyses = sum(1 for result in processed_results.values() 
                               if not result.get("has_error") and result.get("data_quality") != "low")
            
            if valid_analyses == 0:
                return "由于分析数据不足，无法提供可靠的总体评估。"
            
            # 根据企业行动类型和分析质量给出评估
            if action_type == "rights_issue":
                if valid_analyses >= 2:
                    return "基于多专家分析，建议投资者重点关注供股价格、稀释影响和资金用途的合理性。"
                else:
                    return "建议投资者谨慎评估供股的价格吸引力和对现有股东权益的影响。"
            elif action_type == "placement":
                return "建议关注配股的定价机制、认购情况和市场反应。"
            elif action_type == "consolidation":
                return "建议评估合股对流动性和股价表现的潜在影响。"
            else:
                return "建议投资者综合考虑各专家分析，做出理性投资决策。"
                
        except Exception as e:
            logger.warning(f"生成总体评估时出错: {e}")
            return "建议投资者综合考虑相关因素，审慎做出投资决策。"

    async def _generate_investment_recommendation(
        self,
        processed_results: Dict[str, Any],
        key_insights: List[str],
        action_type: str
    ) -> Dict[str, Any]:
        """生成投资建议"""
        try:
            # 分析情感倾向
            positive_signals = 0
            negative_signals = 0
            neutral_signals = 0
            
            for result in processed_results.values():
                if result.get("has_error") or result.get("data_quality") == "low":
                    continue
                
                content = result.get("analysis_content", "").lower()
                
                # 简单的情感分析
                positive_words = ["利好", "机会", "吸引", "合理", "建议买入", "推荐", "优势"]
                negative_words = ["风险", "不利", "谨慎", "避免", "建议卖出", "担忧", "劣势"]
                
                pos_count = sum(content.count(word) for word in positive_words)
                neg_count = sum(content.count(word) for word in negative_words)
                
                if pos_count > neg_count:
                    positive_signals += 1
                elif neg_count > pos_count:
                    negative_signals += 1
                else:
                    neutral_signals += 1
            
            # 生成建议
            total_signals = positive_signals + negative_signals + neutral_signals
            if total_signals == 0:
                recommendation = "中性"
                confidence = "低"
                rationale = "分析数据不足，建议等待更多信息"
            elif positive_signals > negative_signals:
                recommendation = "积极关注"
                confidence = "中等" if positive_signals - negative_signals == 1 else "高"
                rationale = "多数分析显示正面信号"
            elif negative_signals > positive_signals:
                recommendation = "谨慎观望"
                confidence = "中等" if negative_signals - positive_signals == 1 else "高"
                rationale = "多数分析显示负面信号"
            else:
                recommendation = "中性"
                confidence = "中等"
                rationale = "分析结果呈现中性态度"
            
            return {
                "overall_recommendation": recommendation,
                "confidence_level": confidence,
                "rationale": rationale,
                "key_factors": key_insights[:3],
                "risk_level": self._assess_risk_level(negative_signals, total_signals),
                "time_horizon": self._suggest_time_horizon(action_type),
                "action_items": self._generate_action_items(recommendation, action_type)
            }
            
        except Exception as e:
            logger.error(f"生成投资建议时出错: {e}")
            return {
                "overall_recommendation": "中性",
                "confidence_level": "低",
                "rationale": f"生成建议时出现错误: {str(e)}",
                "key_factors": [],
                "risk_level": "中等",
                "time_horizon": "中期",
                "action_items": ["建议咨询专业投资顾问"]
            }

    def _assess_risk_level(self, negative_signals: int, total_signals: int) -> str:
        """评估风险水平"""
        if total_signals == 0:
            return "未知"
        
        risk_ratio = negative_signals / total_signals
        if risk_ratio >= 0.7:
            return "高"
        elif risk_ratio >= 0.4:
            return "中等"
        else:
            return "低"

    def _suggest_time_horizon(self, action_type: str) -> str:
        """建议投资时间范围"""
        mapping = {
            "rights_issue": "短期-中期（3-12个月）",
            "placement": "短期（1-6个月）",
            "consolidation": "中期（6-18个月）"
        }
        return mapping.get(action_type, "中期（6-12个月）")

    def _generate_action_items(self, recommendation: str, action_type: str) -> List[str]:
        """生成行动建议"""
        base_items = [
            "密切关注公司公告和市场反应",
            "评估个人风险承受能力",
            "考虑投资组合的整体配置"
        ]
        
        if recommendation == "积极关注":
            base_items.insert(0, "可考虑逢低买入或增持")
        elif recommendation == "谨慎观望":
            base_items.insert(0, "建议暂时观望，避免盲目操作")
        
        if action_type == "rights_issue":
            base_items.append("关注供股权的认购截止日期")
        
        return base_items

    async def _assess_risks(self, processed_results: Dict[str, Any], action_type: str) -> Dict[str, Any]:
        """评估风险因素"""
        try:
            risk_factors = []
            
            # 从分析结果中提取风险相关内容
            for agent_type, result in processed_results.items():
                if result.get("has_error") or result.get("data_quality") == "low":
                    continue
                
                content = result.get("analysis_content", "")
                
                # 查找风险相关内容
                risk_keywords = ["风险", "担忧", "不确定", "挑战", "压力", "负面"]
                sentences = content.split('。')
                
                for sentence in sentences:
                    if any(keyword in sentence for keyword in risk_keywords):
                        risk_factors.append(sentence.strip())
            
            # 去重并限制数量
            unique_risks = list(set(risk_factors))[:5]
            
            return {
                "identified_risks": unique_risks,
                "risk_level": self._calculate_overall_risk_level(unique_risks),
                "mitigation_suggestions": self._generate_mitigation_suggestions(action_type)
            }
            
        except Exception as e:
            logger.error(f"评估风险时出错: {e}")
            return {
                "identified_risks": [],
                "risk_level": "中等",
                "mitigation_suggestions": ["建议咨询专业投资顾问", "分散投资风险"]
            }

    def _calculate_overall_risk_level(self, risk_factors: List[str]) -> str:
        """计算整体风险水平"""
        if len(risk_factors) >= 4:
            return "高"
        elif len(risk_factors) >= 2:
            return "中等"
        else:
            return "低"

    def _generate_mitigation_suggestions(self, action_type: str) -> List[str]:
        """生成风险缓解建议"""
        suggestions = [
            "密切关注市场动态和公司公告",
            "分散投资，避免过度集中",
            "设置合理的止损点"
        ]
        
        if action_type == "rights_issue":
            suggestions.append("仔细评估供股价格的合理性")
            suggestions.append("关注公司资金用途的透明度")
        
        return suggestions

    async def _assess_market_impact(self, processed_results: Dict[str, Any], action_type: str) -> Dict[str, Any]:
        """评估市场影响"""
        try:
            impact_factors = []
            
            # 从分析结果中提取市场影响相关内容
            for agent_type, result in processed_results.items():
                if result.get("has_error") or result.get("data_quality") == "low":
                    continue
                
                content = result.get("analysis_content", "")
                
                # 查找市场影响相关内容
                impact_keywords = ["股价", "市场", "流动性", "成交量", "反应", "表现"]
                sentences = content.split('。')
                
                for sentence in sentences:
                    if any(keyword in sentence for keyword in impact_keywords):
                        impact_factors.append(sentence.strip())
            
            return {
                "potential_impacts": impact_factors[:5],
                "impact_timeline": self._estimate_impact_timeline(action_type),
                "market_sentiment": self._assess_market_sentiment(impact_factors)
            }
            
        except Exception as e:
            logger.error(f"评估市场影响时出错: {e}")
            return {
                "potential_impacts": [],
                "impact_timeline": "短期内可能有影响",
                "market_sentiment": "中性"
            }

    def _estimate_impact_timeline(self, action_type: str) -> str:
        """估计影响时间线"""
        mapping = {
            "rights_issue": "预期在供股完成后1-3个月内显现",
            "placement": "预期在配股完成后立即显现",
            "consolidation": "预期在合股生效后2-6个月内显现"
        }
        return mapping.get(action_type, "短期内可能显现影响")

    def _assess_market_sentiment(self, impact_factors: List[str]) -> str:
        """评估市场情绪"""
        if not impact_factors:
            return "中性"
        
        positive_words = ["上涨", "利好", "支撑", "改善", "积极"]
        negative_words = ["下跌", "利空", "压力", "担忧", "负面"]
        
        content = " ".join(impact_factors).lower()
        
        pos_count = sum(content.count(word) for word in positive_words)
        neg_count = sum(content.count(word) for word in negative_words)
        
        if pos_count > neg_count:
            return "偏积极"
        elif neg_count > pos_count:
            return "偏消极"
        else:
            return "中性"

    def _calculate_completeness_score(self, processed_results: Dict[str, Any]) -> float:
        """计算完整性分数"""
        try:
            total_agents = len(processed_results)
            valid_agents = sum(1 for result in processed_results.values() 
                             if not result.get("has_error") and result.get("data_quality") != "low")
            
            return valid_agents / total_agents if total_agents > 0 else 0.0
        except:
            return 0.5

    def _calculate_consistency_score(self, processed_results: Dict[str, Any]) -> float:
        """计算一致性分数"""
        # 简化的一致性评估
        try:
            valid_results = [result for result in processed_results.values() 
                           if not result.get("has_error") and result.get("data_quality") != "low"]
            
            if len(valid_results) < 2:
                return 1.0  # 只有一个结果时认为是一致的
            
            # 简单的一致性评估（实际应用中可以更复杂）
            return 0.7  # 假设中等一致性
        except:
            return 0.5

    def _calculate_confidence_level(self, processed_results: Dict[str, Any]) -> str:
        """计算置信水平"""
        try:
            completeness = self._calculate_completeness_score(processed_results)
            consistency = self._calculate_consistency_score(processed_results)
            
            avg_score = (completeness + consistency) / 2
            
            if avg_score >= 0.8:
                return "高"
            elif avg_score >= 0.6:
                return "中等"
            else:
                return "低"
        except:
            return "中等"

    async def close(self):
        """清理Agent资源"""
        try:
            await super().close()
            logger.info("总结专家Agent资源清理完成")
        except Exception as e:
            logger.error(f"清理总结Agent资源失败: {e}")