"""
LangGraph分析工作流引擎
实现多Agent协作的智能分析工作流
"""

import logging
from typing import Dict, List, Any, Optional, TypedDict, Annotated
from datetime import datetime
import asyncio
import json

from langgraph.graph import StateGraph, END, START
from langgraph.graph.message import add_messages
from langchain_core.messages import BaseMessage, HumanMessage, AIMessage

from services.agents.multi_agent_coordinator import MultiAgentCoordinator
from services.agents.base_agent import AgentRole, AgentTask, TaskPriority

logger = logging.getLogger(__name__)


class AnalysisState(TypedDict):
    """分析工作流状态"""
    # 基础信息
    stock_code: str
    company_name: Optional[str]
    action_type: str
    event_date: Optional[str]
    
    # 工作流控制
    current_step: str
    completed_steps: List[str]
    error_count: int
    max_retries: int
    
    # 专家分析结果
    rights_issue_analysis: Optional[Dict[str, Any]]
    placement_analysis: Optional[Dict[str, Any]]
    consolidation_analysis: Optional[Dict[str, Any]]
    market_analysis: Optional[Dict[str, Any]]
    summary_analysis: Optional[Dict[str, Any]]
    
    # 中间结果
    preliminary_insights: Optional[Dict[str, Any]]
    risk_analysis: Optional[Dict[str, Any]]
    confidence_scores: Optional[Dict[str, float]]
    
    # 最终结果
    final_recommendation: Optional[Dict[str, Any]]
    workflow_status: str
    
    # 消息历史
    messages: Annotated[List[BaseMessage], add_messages]


class AnalysisWorkflow:
    """LangGraph分析工作流引擎"""
    
    def __init__(self, coordinator: MultiAgentCoordinator):
        """
        初始化工作流引擎
        
        Args:
            coordinator: 多Agent协调器
        """
        self.coordinator = coordinator
        self.graph = None
        self._build_workflow()
        logger.info("LangGraph分析工作流引擎初始化完成")
    
    def _build_workflow(self):
        """构建工作流图"""
        try:
            # 创建状态图
            workflow = StateGraph(AnalysisState)
            
            # 添加节点
            workflow.add_node("validate_input", self._validate_input)
            workflow.add_node("determine_experts", self._determine_experts)
            workflow.add_node("parallel_analysis", self._parallel_analysis)
            workflow.add_node("quality_check", self._quality_check)
            workflow.add_node("risk_analysis", self._risk_analysis)
            workflow.add_node("generate_insights", self._generate_insights)
            workflow.add_node("summary_analysis", self._summary_analysis)
            workflow.add_node("final_recommendation", self._final_recommendation)
            workflow.add_node("error_handler", self._error_handler)
            
            # 定义工作流路径
            workflow.add_edge(START, "validate_input")
            workflow.add_edge("validate_input", "determine_experts")
            workflow.add_edge("determine_experts", "parallel_analysis")
            workflow.add_edge("parallel_analysis", "quality_check")
            
            # 条件分支：质量检查
            workflow.add_conditional_edges(
                "quality_check",
                self._should_retry_analysis,
                {
                    "retry": "parallel_analysis",
                    "continue": "risk_analysis",
                    "error": "error_handler"
                }
            )
            
            workflow.add_edge("risk_analysis", "generate_insights")
            workflow.add_edge("generate_insights", "summary_analysis")
            workflow.add_edge("summary_analysis", "final_recommendation")
            workflow.add_edge("final_recommendation", END)
            workflow.add_edge("error_handler", END)
            
            # 编译工作流
            self.graph = workflow.compile()
            logger.info("工作流图构建完成")
            
        except Exception as e:
            logger.error(f"构建工作流失败: {e}")
            raise
    
    async def execute_analysis(self, 
                             stock_code: str,
                             action_type: str,
                             company_name: Optional[str] = None,
                             event_date: Optional[str] = None,
                             max_retries: int = 2) -> Dict[str, Any]:
        """
        执行分析工作流
        
        Args:
            stock_code: 股票代码
            action_type: 企业行动类型
            company_name: 公司名称
            event_date: 事件日期
            max_retries: 最大重试次数
            
        Returns:
            工作流执行结果
        """
        try:
            logger.info(f"开始执行分析工作流: {action_type} - {stock_code}")
            
            # 初始化状态
            initial_state = AnalysisState(
                stock_code=stock_code,
                company_name=company_name,
                action_type=action_type,
                event_date=event_date,
                current_step="start",
                completed_steps=[],
                error_count=0,
                max_retries=max_retries,
                rights_issue_analysis=None,
                placement_analysis=None,
                consolidation_analysis=None,
                market_analysis=None,
                summary_analysis=None,
                preliminary_insights=None,
                risk_analysis=None,
                confidence_scores=None,
                final_recommendation=None,
                workflow_status="running",
                messages=[HumanMessage(content=f"开始分析 {action_type} - {stock_code}")]
            )
            
            # 执行工作流
            result = await self.graph.ainvoke(initial_state)
            
            logger.info(f"工作流执行完成: {result['workflow_status']}")
            return result
            
        except Exception as e:
            logger.error(f"工作流执行失败: {e}")
            return {
                "workflow_status": "failed",
                "error": str(e),
                "stock_code": stock_code,
                "action_type": action_type
            }
    
    async def _validate_input(self, state: AnalysisState) -> Dict[str, Any]:
        """验证输入参数"""
        try:
            logger.info(f"验证输入: {state['stock_code']} - {state['action_type']}")
            
            # 验证股票代码
            if not state['stock_code'] or len(state['stock_code']) < 4:
                raise ValueError("无效的股票代码")
            
            # 验证企业行动类型
            valid_actions = ['rights_issue', 'placement', 'consolidation']
            if state['action_type'] not in valid_actions:
                raise ValueError(f"不支持的企业行动类型: {state['action_type']}")
            
            return {
                "current_step": "input_validated",
                "completed_steps": state['completed_steps'] + ["validate_input"],
                "messages": state['messages'] + [AIMessage(content="输入验证通过")]
            }
            
        except Exception as e:
            logger.error(f"输入验证失败: {e}")
            return {
                "current_step": "validation_failed",
                "workflow_status": "failed",
                "error_count": state['error_count'] + 1,
                "messages": state['messages'] + [AIMessage(content=f"输入验证失败: {str(e)}")]
            }
    
    async def _determine_experts(self, state: AnalysisState) -> Dict[str, Any]:
        """确定需要的专家"""
        try:
            logger.info(f"确定专家: {state['action_type']}")
            
            # 根据企业行动类型确定需要的专家
            required_experts = ['market']  # 市场专家总是需要
            
            if state['action_type'] == 'rights_issue':
                required_experts.append('rights_issue')
            elif state['action_type'] == 'placement':
                required_experts.append('placement')
            elif state['action_type'] == 'consolidation':
                required_experts.append('consolidation')
            
            # 总是包含汇总专家
            required_experts.append('summary')
            
            return {
                "current_step": "experts_determined",
                "completed_steps": state['completed_steps'] + ["determine_experts"],
                "preliminary_insights": {"required_experts": required_experts},
                "messages": state['messages'] + [AIMessage(content=f"确定需要的专家: {required_experts}")]
            }
            
        except Exception as e:
            logger.error(f"确定专家失败: {e}")
            return {
                "error_count": state['error_count'] + 1,
                "messages": state['messages'] + [AIMessage(content=f"确定专家失败: {str(e)}")]
            }
    
    async def _parallel_analysis(self, state: AnalysisState) -> Dict[str, Any]:
        """并行执行专家分析"""
        try:
            logger.info("开始并行专家分析")
            
            required_experts = state['preliminary_insights']['required_experts']
            
            # 并行执行专家分析
            tasks = []
            
            # 主要专家分析
            if 'rights_issue' in required_experts:
                tasks.append(self._analyze_rights_issue(state))
            if 'placement' in required_experts:
                tasks.append(self._analyze_placement(state))
            if 'consolidation' in required_experts:
                tasks.append(self._analyze_consolidation(state))
            
            # 市场分析
            if 'market' in required_experts:
                tasks.append(self._analyze_market(state))
            
            # 等待所有分析完成
            results = await asyncio.gather(*tasks, return_exceptions=True)
            
            # 处理结果
            updates = {
                "current_step": "parallel_analysis_completed",
                "completed_steps": state['completed_steps'] + ["parallel_analysis"],
                "messages": state['messages'] + [AIMessage(content="并行专家分析完成")]
            }
            
            # 整合分析结果
            for i, result in enumerate(results):
                if isinstance(result, Exception):
                    logger.error(f"专家分析失败: {result}")
                    updates["error_count"] = state['error_count'] + 1
                elif isinstance(result, dict):
                    updates.update(result)
            
            return updates
            
        except Exception as e:
            logger.error(f"并行分析失败: {e}")
            return {
                "error_count": state['error_count'] + 1,
                "messages": state['messages'] + [AIMessage(content=f"并行分析失败: {str(e)}")]
            }
    
    async def _analyze_rights_issue(self, state: AnalysisState) -> Dict[str, Any]:
        """执行供股分析"""
        try:
            expert = self.coordinator.experts.get('rights_issue')
            if expert:
                result = await expert.extract_rights_issue_info(
                    stock_code=state['stock_code'],
                    company_name=state['company_name'],
                    announcement_date=state['event_date']
                )
                return {"rights_issue_analysis": result}
            return {}
        except Exception as e:
            logger.error(f"供股分析失败: {e}")
            return {"rights_issue_analysis": {"error": str(e)}}
    
    async def _analyze_placement(self, state: AnalysisState) -> Dict[str, Any]:
        """执行配股分析"""
        try:
            expert = self.coordinator.experts.get('placement')
            if expert:
                result = await expert.analyze_placement_event(
                    stock_code=state['stock_code'],
                    company_name=state['company_name'],
                    event_date=state['event_date']
                )
                return {"placement_analysis": result}
            return {}
        except Exception as e:
            logger.error(f"配股分析失败: {e}")
            return {"placement_analysis": {"error": str(e)}}
    
    async def _analyze_consolidation(self, state: AnalysisState) -> Dict[str, Any]:
        """执行合股分析"""
        try:
            expert = self.coordinator.experts.get('consolidation')
            if expert:
                result = await expert.analyze_consolidation_event(
                    stock_code=state['stock_code'],
                    company_name=state['company_name'],
                    event_date=state['event_date']
                )
                return {"consolidation_analysis": result}
            return {}
        except Exception as e:
            logger.error(f"合股分析失败: {e}")
            return {"consolidation_analysis": {"error": str(e)}}
    
    async def _analyze_market(self, state: AnalysisState) -> Dict[str, Any]:
        """执行市场分析"""
        try:
            expert = self.coordinator.experts.get('market')
            if expert:
                result = await expert.analyze_market_environment(
                    stock_code=state['stock_code'],
                    company_name=state['company_name']
                )
                return {"market_analysis": result}
            return {}
        except Exception as e:
            logger.error(f"市场分析失败: {e}")
            return {"market_analysis": {"error": str(e)}}
    
    async def _quality_check(self, state: AnalysisState) -> Dict[str, Any]:
        """质量检查"""
        try:
            logger.info("执行质量检查")
            
            # 检查分析结果质量
            analyses = [
                state.get('rights_issue_analysis'),
                state.get('placement_analysis'), 
                state.get('consolidation_analysis'),
                state.get('market_analysis')
            ]
            
            # 过滤None值
            valid_analyses = [a for a in analyses if a is not None]
            
            # 计算质量分数
            quality_score = 0.0
            total_analyses = len(valid_analyses)
            
            if total_analyses == 0:
                quality_score = 0.0
            else:
                successful_analyses = len([a for a in valid_analyses if "error" not in a])
                quality_score = successful_analyses / total_analyses
            
            # 计算信心度分数
            confidence_scores = {}
            for analysis in valid_analyses:
                if "error" not in analysis and isinstance(analysis, dict):
                    # 尝试提取信心度
                    conf = self._extract_confidence_from_analysis(analysis)
                    if conf > 0:
                        confidence_scores[analysis.get("analysis_summary", {}).get("stock_code", "unknown")] = conf
            
            return {
                "current_step": "quality_checked",
                "completed_steps": state['completed_steps'] + ["quality_check"],
                "confidence_scores": confidence_scores,
                "preliminary_insights": {
                    **state.get('preliminary_insights', {}),
                    "quality_score": quality_score,
                    "total_analyses": total_analyses,
                    "successful_analyses": len([a for a in valid_analyses if "error" not in a])
                },
                "messages": state['messages'] + [AIMessage(content=f"质量检查完成，质量分数: {quality_score:.2f}")]
            }
            
        except Exception as e:
            logger.error(f"质量检查失败: {e}")
            return {
                "error_count": state['error_count'] + 1,
                "messages": state['messages'] + [AIMessage(content=f"质量检查失败: {str(e)}")]
            }
    
    def _extract_confidence_from_analysis(self, analysis: Dict[str, Any]) -> float:
        """从分析结果中提取信心度"""
        try:
            # 尝试多个可能的信心度字段
            if "analysis_summary" in analysis:
                summary = analysis["analysis_summary"]
                if "confidence_score" in summary:
                    return float(summary["confidence_score"])
            
            if "confidence_score" in analysis:
                return float(analysis["confidence_score"])
            
            if "confidence" in analysis:
                return float(analysis["confidence"])
            
            return 0.5  # 默认中等信心度
        except:
            return 0.5
    
    def _should_retry_analysis(self, state: AnalysisState) -> str:
        """决定是否重试分析"""
        try:
            quality_score = state.get('preliminary_insights', {}).get('quality_score', 0.0)
            error_count = state.get('error_count', 0)
            max_retries = state.get('max_retries', 2)
            
            # 如果错误太多且未超过重试限制，重试
            if error_count > 0 and error_count <= max_retries and quality_score < 0.5:
                logger.info(f"质量分数过低({quality_score:.2f})，重试分析")
                return "retry"
            
            # 如果错误超过限制，进入错误处理
            if error_count > max_retries:
                logger.error(f"错误次数超过限制({max_retries})，进入错误处理")
                return "error"
            
            # 否则继续
            return "continue"
            
        except Exception as e:
            logger.error(f"重试决策失败: {e}")
            return "error"
    
    async def _risk_analysis(self, state: AnalysisState) -> Dict[str, Any]:
        """风险评估"""
        try:
            logger.info("执行风险评估")
            
            # 收集所有分析中的风险信息
            risk_factors = []
            risk_levels = []
            
            analyses = [
                state.get('rights_issue_analysis'),
                state.get('placement_analysis'),
                state.get('consolidation_analysis'),
                state.get('market_analysis')
            ]
            
            for analysis in analyses:
                if analysis and "error" not in analysis:
                    # 提取风险信息
                    risk_info = self._extract_risk_info(analysis)
                    if risk_info:
                        risk_factors.extend(risk_info.get('factors', []))
                        if 'level' in risk_info:
                            risk_levels.append(risk_info['level'])
            
            # 综合风险评估
            overall_risk_level = self._calculate_overall_risk(risk_levels)
            
            risk_assessment = {
                "overall_risk_level": overall_risk_level,
                "risk_factors": list(set(risk_factors)),  # 去重
                "risk_count": len(risk_factors),
                "assessment_time": datetime.now().isoformat()
            }
            
            return {
                "current_step": "risk_assessed", 
                "completed_steps": state['completed_steps'] + ["risk_analysis"],
                "risk_analysis": risk_assessment,
                "messages": state['messages'] + [AIMessage(content=f"风险评估完成，整体风险等级: {overall_risk_level}")]
            }
            
        except Exception as e:
            logger.error(f"风险评估失败: {e}")
            return {
                "error_count": state['error_count'] + 1,
                "messages": state['messages'] + [AIMessage(content=f"风险评估失败: {str(e)}")]
            }
    
    def _extract_risk_info(self, analysis: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """从分析中提取风险信息"""
        try:
            risk_info = {"factors": [], "level": "中等"}
            
            # 查找风险相关字段
            for key, value in analysis.items():
                if "risk" in key.lower():
                    if isinstance(value, dict):
                        if "risk_level" in value:
                            risk_info["level"] = value["risk_level"]
                        if "risk_factors" in value:
                            risk_info["factors"].extend(value["risk_factors"])
                    elif isinstance(value, str):
                        risk_info["level"] = value
                    elif isinstance(value, list):
                        risk_info["factors"].extend(value)
            
            return risk_info if risk_info["factors"] or risk_info["level"] != "中等" else None
        except:
            return None
    
    def _calculate_overall_risk(self, risk_levels: List[str]) -> str:
        """计算整体风险等级"""
        if not risk_levels:
            return "中等"
        
        risk_mapping = {"低": 1, "中等": 2, "高": 3}
        risk_scores = [risk_mapping.get(level, 2) for level in risk_levels]
        avg_score = sum(risk_scores) / len(risk_scores)
        
        if avg_score <= 1.3:
            return "低"
        elif avg_score <= 2.3:
            return "中等"
        else:
            return "高"
    
    async def _generate_insights(self, state: AnalysisState) -> Dict[str, Any]:
        """生成洞察"""
        try:
            logger.info("生成初步洞察")
            
            # 整合所有分析结果
            expert_analyses = {}
            
            if state.get('rights_issue_analysis'):
                expert_analyses['rights_issue'] = state['rights_issue_analysis']
            if state.get('placement_analysis'):
                expert_analyses['placement'] = state['placement_analysis']
            if state.get('consolidation_analysis'):
                expert_analyses['consolidation'] = state['consolidation_analysis']
            if state.get('market_analysis'):
                expert_analyses['market'] = state['market_analysis']
            
            # 生成洞察
            insights = {
                "expert_count": len(expert_analyses),
                "analysis_time": datetime.now().isoformat(),
                "key_findings": self._extract_key_findings(expert_analyses),
                "consensus_level": self._assess_consensus(expert_analyses),
                "confidence_distribution": state.get('confidence_scores', {}),
                "risk_summary": state.get('risk_analysis', {})
            }
            
            return {
                "current_step": "insights_generated",
                "completed_steps": state['completed_steps'] + ["generate_insights"],
                "preliminary_insights": {
                    **state.get('preliminary_insights', {}),
                    **insights
                },
                "messages": state['messages'] + [AIMessage(content="初步洞察生成完成")]
            }
            
        except Exception as e:
            logger.error(f"生成洞察失败: {e}")
            return {
                "error_count": state['error_count'] + 1,
                "messages": state['messages'] + [AIMessage(content=f"生成洞察失败: {str(e)}")]
            }
    
    def _extract_key_findings(self, expert_analyses: Dict[str, Any]) -> List[str]:
        """提取关键发现"""
        findings = []
        
        for expert_type, analysis in expert_analyses.items():
            if "error" not in analysis:
                # 尝试提取关键发现
                if "key_findings" in analysis:
                    findings.extend(analysis["key_findings"])
                elif "executive_summary" in analysis:
                    summary = analysis["executive_summary"]
                    if isinstance(summary, dict) and "key_takeaways" in summary:
                        findings.extend(summary["key_takeaways"])
                elif "analysis_summary" in analysis:
                    findings.append(f"{expert_type}: 分析完成")
        
        return findings[:10]  # 限制数量
    
    def _assess_consensus(self, expert_analyses: Dict[str, Any]) -> str:
        """评估共识水平"""
        if len(expert_analyses) < 2:
            return "单一专家"
        
        # 简化的共识评估
        successful_analyses = len([a for a in expert_analyses.values() if "error" not in a])
        total_analyses = len(expert_analyses)
        
        success_rate = successful_analyses / total_analyses
        
        if success_rate >= 0.8:
            return "高度共识"
        elif success_rate >= 0.6:
            return "一般共识"
        else:
            return "低共识"
    
    async def _summary_analysis(self, state: AnalysisState) -> Dict[str, Any]:
        """汇总分析"""
        try:
            logger.info("执行汇总分析")
            
            # 准备汇总专家的输入
            expert_analyses = {}
            
            if state.get('rights_issue_analysis'):
                expert_analyses['rights_issue'] = state['rights_issue_analysis']
            if state.get('placement_analysis'):
                expert_analyses['placement'] = state['placement_analysis']
            if state.get('consolidation_analysis'):
                expert_analyses['consolidation'] = state['consolidation_analysis']
            if state.get('market_analysis'):
                expert_analyses['market'] = state['market_analysis']
            
            # 执行汇总分析
            summary_expert = self.coordinator.experts.get('summary')
            if summary_expert and expert_analyses:
                summary_result = await summary_expert.comprehensive_analysis(
                    expert_analyses=expert_analyses,
                    context={
                        "action_type": state['action_type'],
                        "stock_code": state['stock_code'],
                        "company_name": state['company_name'],
                        "event_date": state['event_date']
                    }
                )
            else:
                summary_result = {"error": "汇总专家不可用或无有效分析结果"}
            
            return {
                "current_step": "summary_completed",
                "completed_steps": state['completed_steps'] + ["summary_analysis"],
                "summary_analysis": summary_result,
                "messages": state['messages'] + [AIMessage(content="汇总分析完成")]
            }
            
        except Exception as e:
            logger.error(f"汇总分析失败: {e}")
            return {
                "error_count": state['error_count'] + 1,
                "summary_analysis": {"error": str(e)},
                "messages": state['messages'] + [AIMessage(content=f"汇总分析失败: {str(e)}")]
            }
    
    async def _final_recommendation(self, state: AnalysisState) -> Dict[str, Any]:
        """生成最终建议"""
        try:
            logger.info("生成最终建议")
            
            # 整合所有结果
            final_recommendation = {
                "analysis_summary": {
                    "stock_code": state['stock_code'],
                    "company_name": state['company_name'],
                    "action_type": state['action_type'],
                    "event_date": state['event_date'],
                    "analysis_time": datetime.now().isoformat(),
                    "workflow_version": "langgraph_v1.0"
                },
                "expert_analyses": {
                    "rights_issue": state.get('rights_issue_analysis'),
                    "placement": state.get('placement_analysis'),
                    "consolidation": state.get('consolidation_analysis'),
                    "market": state.get('market_analysis')
                },
                "summary_analysis": state.get('summary_analysis'),
                "preliminary_insights": state.get('preliminary_insights'),
                "risk_analysis": state.get('risk_analysis'),
                "confidence_scores": state.get('confidence_scores'),
                "workflow_metadata": {
                    "completed_steps": state['completed_steps'] + ["final_recommendation"],
                    "error_count": state.get('error_count', 0),
                    "total_execution_time": "计算中"
                }
            }
            
            return {
                "current_step": "completed",
                "completed_steps": state['completed_steps'] + ["final_recommendation"],
                "final_recommendation": final_recommendation,
                "workflow_status": "completed",
                "messages": state['messages'] + [AIMessage(content="工作流执行完成")]
            }
            
        except Exception as e:
            logger.error(f"生成最终建议失败: {e}")
            return {
                "workflow_status": "failed",
                "error_count": state['error_count'] + 1,
                "messages": state['messages'] + [AIMessage(content=f"生成最终建议失败: {str(e)}")]
            }
    
    async def _error_handler(self, state: AnalysisState) -> Dict[str, Any]:
        """错误处理"""
        try:
            logger.error(f"工作流进入错误处理，错误次数: {state.get('error_count', 0)}")
            
            error_summary = {
                "error_count": state.get('error_count', 0),
                "max_retries": state.get('max_retries', 2),
                "completed_steps": state.get('completed_steps', []),
                "current_step": state.get('current_step', 'unknown'),
                "error_time": datetime.now().isoformat()
            }
            
            return {
                "current_step": "error_handled",
                "workflow_status": "failed",
                "final_recommendation": {
                    "error_summary": error_summary,
                    "partial_results": {
                        "rights_issue": state.get('rights_issue_analysis'),
                        "placement": state.get('placement_analysis'),
                        "consolidation": state.get('consolidation_analysis'),
                        "market": state.get('market_analysis')
                    },
                    "risk_analysis": state.get('risk_analysis')
                },
                "messages": state['messages'] + [AIMessage(content="工作流因错误终止")]
            }
            
        except Exception as e:
            logger.error(f"错误处理失败: {e}")
            return {
                "workflow_status": "critical_failure",
                "messages": state['messages'] + [AIMessage(content=f"错误处理失败: {str(e)}")]
            }
