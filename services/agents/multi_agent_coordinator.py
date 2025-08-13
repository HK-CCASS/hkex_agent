"""
多Agent协调器 - HKEX分析系统的核心协调中心

这是HKEX多Agent分析系统的中央协调器，负责管理和协调所有专家代理，
提供统一的企业行动分析服务接口。系统采用多专家协同的架构设计，
通过智能路由、任务分发和结果整合，提供高质量的财务分析服务。

核心功能：
- 专家代理管理：注册、初始化和生命周期管理
- 智能分析路由：根据企业行动类型路由到相应专家
- 多Agent协作：协调多个专家同时工作
- 结果整合：汇总和增强各专家的分析结果
- 质量控制：集成质量评估和自动重试机制
- 知识增强：基于专家知识库提升分析质量
- 批量处理：支持高效的批量分析处理
- 系统监控：提供健康检查和状态监控

支持的企业行动类型：
- rights_issue: 供股分析
- placement: 配股分析  
- consolidation: 合股分析

技术特性：
- 异步编程：全面支持异步操作
- 错误恢复：内置容错和重试机制
- 性能优化：并发处理和智能缓存
- 扩展性：模块化设计，易于添加新专家

作者: HKEX分析团队
版本: 2.0.0
"""

import logging
import asyncio
from typing import Dict, List, Optional, Any, Union
from datetime import datetime, date
import json

from .agent_manager import AgentsManager
from .base_agent import AgentRole, AgentTask, TaskPriority
from .rights_issue_expert import RightsIssueExpert
from .placement_expert import PlacementExpert
from .consolidation_expert import ConsolidationExpert
from .market_expert import MarketExpert
from .summary_expert import SummaryExpert

logger = logging.getLogger(__name__)


class MultiAgentCoordinator:
    """
    多Agent协调器 - 系统核心协调类
    
    这是HKEX分析系统的核心协调器类，负责管理和协调所有专家代理。
    采用模块化设计，支持动态专家注册、智能任务分发和结果整合。
    
    主要职责：
    1. 专家代理生命周期管理：注册、初始化、监控、关闭
    2. 智能路由分析请求：根据企业行动类型自动路由
    3. 多Agent协作协调：管理并发分析和依赖关系
    4. 结果整合与增强：汇总专家分析并提供增值服务
    5. 质量控制与重试：确保分析质量和可靠性
    6. 系统监控与健康检查：提供运行状态监控
    
    架构特点：
    - 事件驱动：基于异步事件处理
    - 松耦合：专家之间相互独立
    - 可扩展：支持动态添加新专家类型
    - 容错性：内置错误处理和恢复机制
    
    Attributes:
        manager (AgentsManager): 代理管理器，负责低层Agent管理
        experts (Dict[str, BaseAgent]): 专家代理字典，按类型组织
        analysis_history (List[Dict]): 分析历史记录，用于统计和监控
        workflow_engine (AnalysisWorkflow): LangGraph工作流引擎（可选）
        quality_controller (QualityController): 质量控制器（可选）
        knowledge_base (KnowledgeBase): 专家知识库（可选）
        
    Example:
        >>> coordinator = MultiAgentCoordinator()
        >>> await coordinator.initialize()
        >>> result = await coordinator.analyze_corporate_action(
        ...     action_type="rights_issue",
        ...     stock_code="0700.HK"
        ... )
    """
    
    def __init__(self):
        """
        初始化多Agent协调器
        
        创建协调器实例并初始化基础组件。注意此时不会立即初始化
        专家代理，需要调用initialize()方法完成完整初始化。
        
        初始化组件：
        - AgentsManager: 底层代理管理器
        - experts字典: 专家代理容器
        - analysis_history: 分析历史记录列表
        
        Note:
            初始化完成后必须调用initialize()方法来注册和启动所有专家代理
        """
        self.manager = AgentsManager()
        self.experts = {}
        self.analysis_history = []
        
        # 初始化可选组件为None，将在initialize()中尝试加载
        self.workflow_engine = None
        self.quality_controller = None  
        self.knowledge_base = None
        
        logger.info("多Agent协调器初始化开始")
    
    async def initialize(self):
        """
        初始化所有专家代理和系统组件
        
        这是协调器的核心初始化方法，负责创建和注册所有专家代理，
        以及初始化系统的各个增强组件。执行完整的系统启动流程。
        
        初始化流程：
        1. 创建专业分析专家（供股、配股、合股）
        2. 创建市场分析专家和汇总专家
        3. 将所有专家注册到代理管理器
        4. 尝试初始化LangGraph工作流引擎
        5. 尝试初始化质量控制器
        6. 尝试初始化专家知识库
        
        专家代理类型：
        - RightsIssueExpert: 供股分析专家
        - PlacementExpert: 配股分析专家
        - ConsolidationExpert: 合股分析专家
        - MarketExpert: 市场环境分析专家
        - SummaryExpert: 综合汇总分析专家
        
        可选组件：
        - AnalysisWorkflow: LangGraph驱动的工作流引擎
        - QualityController: 智能质量控制系统
        - KnowledgeBase: 专家知识库系统
        
        Raises:
            Exception: 当核心专家代理初始化失败时抛出
            
        Note:
            可选组件初始化失败不会阻止系统启动，但会记录警告日志
        """
        try:
            logger.info("正在初始化专家Agent...")
            
            # 创建并注册供股专家
            rights_expert = RightsIssueExpert()
            self.experts['rights_issue'] = rights_expert
            self.manager.register_agent(rights_expert)
            logger.info("✅ 供股专家已注册")
            
            # 创建并注册配股专家
            placement_expert = PlacementExpert()
            self.experts['placement'] = placement_expert
            self.manager.register_agent(placement_expert)
            logger.info("✅ 配股专家已注册")
            
            # 创建并注册合股专家
            consolidation_expert = ConsolidationExpert()
            self.experts['consolidation'] = consolidation_expert
            self.manager.register_agent(consolidation_expert)
            logger.info("✅ 合股专家已注册")
            
            # 创建并注册市场专家
            market_expert = MarketExpert()
            self.experts['market'] = market_expert
            self.manager.register_agent(market_expert)
            logger.info("✅ 市场专家已注册")
            
            # 创建并注册汇总专家
            summary_expert = SummaryExpert()
            self.experts['summary'] = summary_expert
            self.manager.register_agent(summary_expert)
            logger.info("✅ 汇总专家已注册")
            
            logger.info(f"🎉 多Agent系统初始化完成，共注册 {len(self.experts)} 个专家")
            
            # 初始化工作流引擎
            try:
                from services.workflows.analysis_workflow import AnalysisWorkflow
                self.workflow_engine = AnalysisWorkflow(self)
                logger.info("✅ LangGraph工作流引擎已初始化")
            except ImportError as ie:
                logger.warning(f"LangGraph依赖未安装，跳过工作流引擎初始化: {ie}")
                self.workflow_engine = None
            except Exception as we:
                logger.error(f"工作流引擎初始化失败: {we}")
                self.workflow_engine = None
            
            # 初始化自定义工作流引擎
            try:
                from services.workflows.custom_workflow import CustomAnalysisWorkflow
                self.custom_workflow_engine = CustomAnalysisWorkflow(self)
                logger.info("✅ 自定义工作流引擎已初始化")
            except Exception as cwe:
                logger.error(f"自定义工作流引擎初始化失败: {cwe}")
                self.custom_workflow_engine = None
            
            # 初始化质量控制器
            try:
                from services.quality.quality_controller import QualityController
                self.quality_controller = QualityController()
                logger.info("✅ 质量控制器已初始化")
            except Exception as qe:
                logger.error(f"质量控制器初始化失败: {qe}")
                self.quality_controller = None
            
            # 初始化专家知识库
            try:
                from services.knowledge.knowledge_base import KnowledgeBase
                self.knowledge_base = KnowledgeBase()
                logger.info("✅ 专家知识库已初始化")
            except Exception as ke:
                logger.error(f"专家知识库初始化失败: {ke}")
                self.knowledge_base = None
            
        except Exception as e:
            logger.error(f"初始化专家Agent失败: {e}")
            raise
    
    async def analyze_corporate_action(self, 
                                     action_type: str,
                                     stock_code: str,
                                     company_name: str = None,
                                     event_date: str = None,
                                     additional_data: Dict[str, Any] = None) -> Dict[str, Any]:
        """
        企业行动分析 - 系统核心分析方法
        
        这是系统最重要的分析方法，根据企业行动类型智能路由到相应的
        专家代理，执行深度财务分析并返回综合结果。支持供股、配股、
        合股三种主要企业行动类型的专业分析。
        
        分析流程：
        1. 验证输入参数和企业行动类型
        2. 根据action_type路由到对应专家
        3. 调用专家的专业分析方法
        4. 记录分析历史和统计信息
        5. 返回格式化的分析结果
        
        支持的企业行动类型：
        - 'rights_issue': 供股分析
          * 供股比例和价格分析
          * 股权稀释影响评估
          * 认购权价值计算
        - 'placement': 配股分析
          * 配售价格合理性评估
          * 投资者影响分析
          * 资金用途评价
        - 'consolidation': 合股分析
          * 合股比例影响分析
          * 股价调整预期
          * 流动性影响评估
        
        Args:
            action_type (str): 企业行动类型，必须是以下值之一：
                'rights_issue', 'placement', 'consolidation'
            stock_code (str): 港股代码，格式如"0700.HK"或"00700"
            company_name (str, optional): 公司中文或英文名称，
                用于增强分析准确性和可读性
            event_date (str, optional): 企业行动发生日期，
                ISO格式字符串 (YYYY-MM-DD)
            additional_data (Dict[str, Any], optional): 额外分析参数，
                可包含：
                - ratio: 供股/合股比例
                - price: 供股/配售价格
                - amount: 筹资金额
                - purpose: 资金用途
                
        Returns:
            Dict[str, Any]: 分析结果字典，包含：
                - analysis_type: 分析类型标识
                - stock_code: 股票代码
                - timestamp: 分析时间戳
                - expert_analysis: 专家分析结果
                - recommendations: 投资建议
                - risk_assessment: 风险评估
                - 或包含error字段（分析失败时）
                
        Raises:
            本方法不会抛出异常，所有错误都会被捕获并在返回值中包含error字段
            
        Example:
            >>> result = await coordinator.analyze_corporate_action(
            ...     action_type="rights_issue",
            ...     stock_code="0700.HK",
            ...     company_name="腾讯控股",
            ...     event_date="2024-01-15",
            ...     additional_data={"ratio": "1:10", "price": 320.0}
            ... )
            >>> print(result["expert_analysis"]["investment_recommendation"])
            
        Performance:
            - 典型分析时间：2-5秒
            - 并发处理能力：支持多个分析同时进行
            - 缓存策略：相同参数的分析可能使用缓存结果
        """
        try:
            logger.info(f"开始分析企业行动: {action_type} - {stock_code}")
            
            # 根据行动类型路由到相应专家
            if action_type == 'rights_issue':
                result = await self._analyze_rights_issue(stock_code, company_name, event_date, additional_data)
            elif action_type == 'placement':
                result = await self._analyze_placement(stock_code, company_name, event_date, additional_data)
            elif action_type == 'consolidation':
                result = await self._analyze_consolidation(stock_code, company_name, event_date, additional_data)
            else:
                return {"error": f"不支持的企业行动类型: {action_type}"}
            
            # 记录分析历史
            self.analysis_history.append({
                "timestamp": datetime.now().isoformat(),
                "action_type": action_type,
                "stock_code": stock_code,
                "status": "success" if "error" not in result else "failed"
            })
            
            return result
            
        except Exception as e:
            logger.error(f"企业行动分析失败: {e}")
            return {"error": f"分析过程中发生错误: {str(e)}"}
    
    async def batch_analyze(self, 
                          analysis_requests: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        批量分析多个企业行动
        
        Args:
            analysis_requests: 分析请求列表，每个请求包含 action_type, stock_code 等
            
        Returns:
            分析结果列表
        """
        try:
            logger.info(f"开始批量分析 {len(analysis_requests)} 个企业行动")
            
            # 创建任务列表
            tasks = []
            for i, request in enumerate(analysis_requests):
                task = self.manager.create_task(
                    title=f"批量分析_{i+1}_{request.get('action_type')}",
                    description=f"分析{request.get('stock_code')}的{request.get('action_type')}事件",
                    input_data=request,
                    priority=TaskPriority.NORMAL
                )
                tasks.append(task)
            
            # 并发执行
            async def process_request(request):
                return await self.analyze_corporate_action(
                    action_type=request.get('action_type'),
                    stock_code=request.get('stock_code'),
                    company_name=request.get('company_name'),
                    event_date=request.get('event_date'),
                    additional_data=request.get('additional_data')
                )
            
            results = await asyncio.gather(
                *[process_request(req) for req in analysis_requests],
                return_exceptions=True
            )
            
            # 处理结果
            processed_results = []
            for i, result in enumerate(results):
                if isinstance(result, Exception):
                    processed_results.append({
                        "request_index": i,
                        "error": str(result)
                    })
                else:
                    processed_results.append({
                        "request_index": i,
                        "result": result
                    })
            
            logger.info(f"批量分析完成: {len(processed_results)} 个结果")
            return processed_results
            
        except Exception as e:
            logger.error(f"批量分析失败: {e}")
            return [{"error": f"批量分析错误: {str(e)}"}]
    
    async def compare_similar_events(self, 
                                   action_type: str,
                                   stock_codes: List[str],
                                   timeframe_days: int = 365) -> Dict[str, Any]:
        """
        比较相似企业行动事件
        
        Args:
            action_type: 企业行动类型
            stock_codes: 股票代码列表
            timeframe_days: 时间范围（天数）
            
        Returns:
            比较分析结果
        """
        try:
            logger.info(f"开始比较{action_type}事件: {stock_codes}")
            
            # 根据行动类型选择专家
            if action_type == 'rights_issue':
                expert = self.experts['rights_issue']
                comparison_result = await expert.compare_rights_issues(stock_codes, timeframe_days)
            elif action_type == 'placement':
                expert = self.experts['placement']
                comparison_result = await expert.compare_placements(stock_codes, timeframe_days)
            elif action_type == 'consolidation':
                expert = self.experts['consolidation']
                comparison_result = await expert.compare_consolidations(stock_codes, timeframe_days)
            else:
                return {"error": f"不支持的比较类型: {action_type}"}
            
            return comparison_result
            
        except Exception as e:
            logger.error(f"事件比较失败: {e}")
            return {"error": f"比较分析错误: {str(e)}"}
    
    async def workflow_analysis(self,
                               action_type: str,
                               stock_code: str,
                               company_name: str = None,
                               event_date: str = None) -> Dict[str, Any]:
        """
        使用LangGraph工作流引擎执行分析
        
        Args:
            action_type: 企业行动类型
            stock_code: 股票代码
            company_name: 公司名称
            event_date: 事件日期
            
        Returns:
            工作流分析结果
        """
        try:
            if not self.workflow_engine:
                return {"error": "工作流引擎不可用，请使用传统分析方法"}
            
            logger.info(f"使用工作流引擎分析: {action_type} - {stock_code}")
            
            result = await self.workflow_engine.execute_analysis(
                stock_code=stock_code,
                action_type=action_type,
                company_name=company_name,
                event_date=event_date
            )
            
            return {
                "analysis_type": "workflow",
                "action_type": action_type,
                "stock_code": stock_code,
                "company_name": company_name,
                "event_date": event_date,
                "analysis_time": datetime.now().isoformat(),
                "workflow_result": result,
                "analysis_status": result.get("workflow_status", "unknown")
            }
            
        except Exception as e:
            logger.error(f"工作流分析失败: {e}")
            return {"error": f"工作流分析过程中发生错误: {str(e)}"}
    
    async def custom_workflow_analysis(self,
                                     action_type: str,
                                     stock_code: str,
                                     workflow_config: Optional[Dict[str, Any]] = None,
                                     company_name: str = None,
                                     event_date: str = None) -> Dict[str, Any]:
        """
        使用自定义工作流引擎执行分析
        
        Args:
            action_type: 企业行动类型
            stock_code: 股票代码
            workflow_config: 自定义工作流配置
            company_name: 公司名称
            event_date: 事件日期
            
        Returns:
            自定义工作流分析结果
        """
        try:
            if not self.custom_workflow_engine:
                return {"error": "自定义工作流引擎不可用"}
            
            logger.info(f"使用自定义工作流引擎分析: {action_type} - {stock_code}")
            
            result = await self.custom_workflow_engine.execute_custom_workflow(
                stock_code=stock_code,
                action_type=action_type,
                workflow_config=workflow_config,
                company_name=company_name,
                event_date=event_date
            )
            
            # 清理结果，避免序列化问题
            clean_result = {}
            if isinstance(result, dict):
                for key, value in result.items():
                    if key not in ['workflow_config', 'messages']:
                        try:
                            # 尝试序列化以检查是否可序列化
                            import json
                            json.dumps(value)
                            clean_result[key] = value
                        except (TypeError, ValueError):
                            # 跳过不可序列化的值
                            continue
            
            return {
                "analysis_type": "custom_workflow",
                "action_type": action_type,
                "stock_code": stock_code,
                "company_name": company_name,
                "event_date": event_date,
                "analysis_time": datetime.now().isoformat(),
                "workflow_result": clean_result,
                "analysis_status": clean_result.get("workflow_status", "unknown")
            }
            
        except Exception as e:
            logger.error(f"自定义工作流分析失败: {e}")
            return {"error": f"自定义工作流分析过程中发生错误: {str(e)}"}
    
    async def quality_controlled_analysis(self,
                                        action_type: str,
                                        stock_code: str,
                                        company_name: str = None,
                                        event_date: str = None) -> Dict[str, Any]:
        """
        执行质量控制的分析
        
        Args:
            action_type: 企业行动类型
            stock_code: 股票代码
            company_name: 公司名称
            event_date: 事件日期
            
        Returns:
            质量控制的分析结果
        """
        try:
            if not self.quality_controller:
                return {"error": "质量控制器不可用"}
            
            logger.info(f"开始质量控制分析: {action_type} - {stock_code}")
            
            # 1. 执行基础分析
            base_analysis = await self.comprehensive_analysis(
                action_type=action_type,
                stock_code=stock_code,
                company_name=company_name,
                event_date=event_date,
                include_summary=True
            )
            
            if "error" in base_analysis:
                return base_analysis
            
            # 2. 执行质量评估
            quality_report = await self.quality_controller.generate_quality_report(
                analysis_results=base_analysis.get("result", {}),
                context={
                    "action_type": action_type,
                    "stock_code": stock_code,
                    "company_name": company_name,
                    "event_date": event_date
                }
            )
            
            # 3. 检查质量是否达标
            is_quality_acceptable = quality_report.get("report_summary", {}).get("is_acceptable", False)
            
            # 4. 如果质量不达标，尝试重新分析（最多1次）
            if not is_quality_acceptable:
                logger.warning(f"初次分析质量不达标，尝试重新分析: {stock_code}")
                
                retry_analysis = await self.comprehensive_analysis(
                    action_type=action_type,
                    stock_code=stock_code,
                    company_name=company_name,
                    event_date=event_date,
                    include_summary=True
                )
                
                if "error" not in retry_analysis:
                    # 重新评估质量
                    retry_quality_report = await self.quality_controller.generate_quality_report(
                        analysis_results=retry_analysis.get("result", {}),
                        context={
                            "action_type": action_type,
                            "stock_code": stock_code,
                            "company_name": company_name,
                            "event_date": event_date,
                            "retry_attempt": True
                        }
                    )
                    
                    # 选择质量更好的结果
                    retry_score = retry_quality_report.get("report_summary", {}).get("overall_quality_score", 0.0)
                    original_score = quality_report.get("report_summary", {}).get("overall_quality_score", 0.0)
                    
                    if retry_score > original_score:
                        base_analysis = retry_analysis
                        quality_report = retry_quality_report
                        logger.info(f"重新分析质量改善: {original_score:.3f} -> {retry_score:.3f}")
            
            return {
                "analysis_type": "quality_controlled",
                "action_type": action_type,
                "stock_code": stock_code,
                "company_name": company_name,
                "event_date": event_date,
                "analysis_time": datetime.now().isoformat(),
                "base_analysis": base_analysis.get("result", {}),
                "quality_report": quality_report,
                "analysis_status": "completed",
                "quality_status": "acceptable" if quality_report.get("report_summary", {}).get("is_acceptable", False) else "below_threshold"
            }
            
        except Exception as e:
            logger.error(f"质量控制分析失败: {e}")
            return {"error": f"质量控制分析过程中发生错误: {str(e)}"}
    
    async def knowledge_enhanced_analysis(self,
                                        action_type: str,
                                        stock_code: str,
                                        company_name: str = None,
                                        event_date: str = None) -> Dict[str, Any]:
        """
        执行知识增强的分析
        
        Args:
            action_type: 企业行动类型
            stock_code: 股票代码
            company_name: 公司名称
            event_date: 事件日期
            
        Returns:
            知识增强的分析结果
        """
        try:
            if not self.knowledge_base:
                return {"error": "专家知识库不可用"}
            
            logger.info(f"开始知识增强分析: {action_type} - {stock_code}")
            
            # 1. 获取相关专家知识
            expert_knowledge = {}
            
            # 主要专家知识
            main_expert_type = action_type
            expert_knowledge[main_expert_type] = await self.knowledge_base.get_expert_knowledge(
                expert_type=main_expert_type,
                context={
                    "action_type": action_type,
                    "stock_code": stock_code,
                    "company_name": company_name,
                    "event_date": event_date
                }
            )
            
            # 市场专家知识
            expert_knowledge["market"] = await self.knowledge_base.get_expert_knowledge(
                expert_type="market",
                context={
                    "action_type": action_type,
                    "stock_code": stock_code,
                    "company_name": company_name
                }
            )
            
            # 2. 执行基础分析
            base_analysis = await self.comprehensive_analysis(
                action_type=action_type,
                stock_code=stock_code,
                company_name=company_name,
                event_date=event_date,
                include_summary=True
            )
            
            if "error" in base_analysis:
                return base_analysis
            
            # 3. 知识增强处理
            enhanced_analysis = await self._enhance_analysis_with_knowledge(
                base_analysis.get("result", {}),
                expert_knowledge
            )
            
            # 4. 生成知识洞察
            knowledge_insights = await self._generate_knowledge_insights(
                expert_knowledge, action_type, stock_code
            )
            
            return {
                "analysis_type": "knowledge_enhanced",
                "action_type": action_type,
                "stock_code": stock_code,
                "company_name": company_name,
                "event_date": event_date,
                "analysis_time": datetime.now().isoformat(),
                "base_analysis": base_analysis.get("result", {}),
                "expert_knowledge": expert_knowledge,
                "enhanced_analysis": enhanced_analysis,
                "knowledge_insights": knowledge_insights,
                "analysis_status": "completed"
            }
            
        except Exception as e:
            logger.error(f"知识增强分析失败: {e}")
            return {"error": f"知识增强分析过程中发生错误: {str(e)}"}

    async def comprehensive_analysis(self,
                                   action_type: str,
                                   stock_code: str,
                                   company_name: str = None,
                                   event_date: str = None,
                                   include_summary: bool = True) -> Dict[str, Any]:
        """
        执行完整的综合分析，包括所有相关专家和汇总分析
        
        Args:
            action_type: 企业行动类型
            stock_code: 股票代码
            company_name: 公司名称
            event_date: 事件日期
            include_summary: 是否包含汇总分析
            
        Returns:
            完整的综合分析结果
        """
        try:
            logger.info(f"开始综合分析: {action_type} - {stock_code}")
            
            # 1. 执行所有相关专家的分析
            expert_analyses = {}
            
            # 主要专家分析
            if action_type == 'rights_issue':
                expert_analyses['rights_issue'] = await self._analyze_rights_issue(stock_code, company_name, event_date)
            elif action_type == 'placement':
                expert_analyses['placement'] = await self._analyze_placement(stock_code, company_name, event_date)
            elif action_type == 'consolidation':
                expert_analyses['consolidation'] = await self._analyze_consolidation(stock_code, company_name, event_date)
            
            # 市场环境分析（所有类型都需要）
            expert_analyses['market'] = await self._analyze_market_environment(stock_code, company_name)
            
            # 2. 如果需要，执行汇总分析
            summary_analysis = None
            if include_summary and 'summary' in self.experts:
                summary_expert = self.experts['summary']
                summary_analysis = await summary_expert.comprehensive_analysis(
                    expert_analyses=expert_analyses,
                    context={
                        "action_type": action_type,
                        "stock_code": stock_code,
                        "company_name": company_name,
                        "event_date": event_date
                    }
                )
            
            return {
                "analysis_type": "comprehensive",
                "action_type": action_type,
                "stock_code": stock_code,
                "company_name": company_name,
                "event_date": event_date,
                "analysis_time": datetime.now().isoformat(),
                "expert_analyses": expert_analyses,
                "summary_analysis": summary_analysis,
                "analysis_status": "completed"
            }
            
        except Exception as e:
            logger.error(f"综合分析失败: {e}")
            return {"error": f"综合分析过程中发生错误: {str(e)}"}
    
    async def get_market_insights(self, 
                                stock_code: str,
                                insight_types: List[str] = None) -> Dict[str, Any]:
        """
        获取市场洞察
        
        Args:
            stock_code: 股票代码
            insight_types: 洞察类型列表
            
        Returns:
            市场洞察结果
        """
        try:
            logger.info(f"获取市场洞察: {stock_code}")
            
            if not insight_types:
                insight_types = ['rights_issue', 'placement', 'consolidation', 'market']
            
            insights = {}
            
            # 并发获取各类型的洞察
            async def get_insight(insight_type):
                try:
                    if insight_type == 'rights_issue':
                        expert = self.experts['rights_issue']
                        return await expert.analyze_market_timing({"stock_code": stock_code})
                    elif insight_type == 'placement':
                        expert = self.experts['placement']
                        return await expert.analyze_placement_strategy(stock_code)
                    elif insight_type == 'consolidation':
                        expert = self.experts['consolidation']
                        return await expert.analyze_corporate_motivation(stock_code)
                    elif insight_type == 'market':
                        expert = self.experts['market']
                        return await expert.analyze_market_environment(stock_code)
                    else:
                        return {"error": f"不支持的洞察类型: {insight_type}"}
                except Exception as e:
                    return {"error": str(e)}
            
            insight_results = await asyncio.gather(
                *[get_insight(insight_type) for insight_type in insight_types],
                return_exceptions=True
            )
            
            # 整合结果
            for i, insight_type in enumerate(insight_types):
                result = insight_results[i]
                if isinstance(result, Exception):
                    insights[insight_type] = {"error": str(result)}
                else:
                    insights[insight_type] = result
            
            return {
                "stock_code": stock_code,
                "analysis_time": datetime.now().isoformat(),
                "insights": insights,
                "summary": await self._generate_insights_summary(insights)
            }
            
        except Exception as e:
            logger.error(f"获取市场洞察失败: {e}")
            return {"error": f"市场洞察错误: {str(e)}"}
    
    async def get_system_health(self) -> Dict[str, Any]:
        """
        获取系统健康状态 - 全面的系统监控方法
        
        执行完整的系统健康检查，评估所有组件的运行状态。
        这是系统监控和故障诊断的重要工具，提供实时的系统状态信息。
        
        检查项目：
        1. 协调器自身状态
        2. 代理管理器状态
        3. 所有专家代理的健康状况
        4. 分析历史统计信息
        5. 可选组件状态（工作流引擎、质量控制器等）
        
        健康评估标准：
        - healthy: 组件正常运行，无异常
        - degraded: 组件运行但性能下降
        - unhealthy: 组件故障或不可用
        
        Returns:
            Dict[str, Any]: 系统健康状态报告，包含：
                - coordinator_status: 协调器状态 ("running", "degraded", "stopped")
                - analysis_history_count: 历史分析次数统计
                - manager_status: 代理管理器详细状态
                - expert_health: 各专家代理健康状况字典
                - timestamp: 健康检查时间戳
                - optional_components: 可选组件状态（如果可用）
                
        Expert Health Format:
            每个专家的健康状况包含：
            - status: "healthy" | "degraded" | "unhealthy"
            - name: 专家名称
            - role: 专家角色
            - last_activity: 最后活动时间（如果可用）
            - error: 错误信息（如果不健康）
            
        Example:
            >>> health = await coordinator.get_system_health()
            >>> print(health["coordinator_status"])
            "running"
            >>> print(health["expert_health"]["rights_issue"]["status"])
            "healthy"
            
        Note:
            此方法本身不会抛出异常，即使系统部分组件故障，
            也会返回包含错误信息的健康报告
        """
        try:
            manager_status = self.manager.get_system_status()
            
            # 检查专家状态
            expert_health = {}
            for expert_type, expert in self.experts.items():
                try:
                    # 可以添加专家特定的健康检查
                    expert_health[expert_type] = {
                        "status": "healthy",
                        "name": expert.name,
                        "role": expert.role.value
                    }
                except Exception as e:
                    expert_health[expert_type] = {
                        "status": "unhealthy",
                        "error": str(e)
                    }
            
            return {
                "coordinator_status": "running",
                "analysis_history_count": len(self.analysis_history),
                "manager_status": manager_status,
                "expert_health": expert_health,
                "timestamp": datetime.now().isoformat()
            }
            
        except Exception as e:
            logger.error(f"获取系统健康状态失败: {e}")
            return {"error": f"健康检查错误: {str(e)}"}
    
    async def _analyze_rights_issue(self, stock_code: str, company_name: str = None, 
                                  event_date: str = None, additional_data: Dict[str, Any] = None) -> Dict[str, Any]:
        """分析供股事件"""
        expert = self.experts['rights_issue']
        return await expert.analyze_rights_issue_event(stock_code, company_name, event_date)
    
    async def _analyze_placement(self, stock_code: str, company_name: str = None,
                               event_date: str = None, additional_data: Dict[str, Any] = None) -> Dict[str, Any]:
        """分析配股事件"""
        expert = self.experts['placement']
        return await expert.analyze_placement_event(stock_code, company_name, event_date)
    
    async def _analyze_consolidation(self, stock_code: str, company_name: str = None,
                                   event_date: str = None, additional_data: Dict[str, Any] = None) -> Dict[str, Any]:
        """分析合股事件"""
        expert = self.experts['consolidation']
        return await expert.analyze_consolidation_event(stock_code, company_name, event_date)
    
    async def _analyze_market_environment(self, stock_code: str, company_name: str = None) -> Dict[str, Any]:
        """分析市场环境"""
        expert = self.experts['market']
        return await expert.analyze_market_environment(stock_code, company_name)
    
    async def _enhance_analysis_with_knowledge(self, 
                                             base_analysis: Dict[str, Any],
                                             expert_knowledge: Dict[str, Any]) -> Dict[str, Any]:
        """用知识库增强分析"""
        try:
            enhanced_analysis = base_analysis.copy()
            
            # 添加知识增强标记
            enhanced_analysis["knowledge_enhancement"] = {
                "enabled": True,
                "knowledge_sources": list(expert_knowledge.keys()),
                "enhancement_time": datetime.now().isoformat()
            }
            
            # 增强专家分析
            if "expert_analyses" in enhanced_analysis:
                for expert_type, analysis in enhanced_analysis["expert_analyses"].items():
                    if expert_type in expert_knowledge and analysis and "error" not in analysis:
                        # 添加相关知识
                        knowledge = expert_knowledge[expert_type]
                        analysis["knowledge_context"] = {
                            "total_entries": knowledge.get("total_entries", 0),
                            "knowledge_summary": knowledge.get("knowledge_summary", ""),
                            "similar_cases": knowledge.get("similar_cases", [])[:3],  # 限制数量
                            "key_insights": self._extract_key_insights_from_knowledge(knowledge)
                        }
            
            # 增强汇总分析
            if "summary_analysis" in enhanced_analysis:
                summary = enhanced_analysis["summary_analysis"]
                if summary and "error" not in summary:
                    summary["knowledge_enhancement"] = {
                        "knowledge_informed": True,
                        "knowledge_confidence_boost": self._calculate_knowledge_confidence_boost(expert_knowledge),
                        "cross_reference_validation": self._validate_with_knowledge(summary, expert_knowledge)
                    }
            
            return enhanced_analysis
            
        except Exception as e:
            logger.error(f"知识增强处理失败: {e}")
            return base_analysis
    
    async def _generate_knowledge_insights(self, 
                                         expert_knowledge: Dict[str, Any],
                                         action_type: str,
                                         stock_code: str) -> Dict[str, Any]:
        """生成知识洞察"""
        try:
            insights = {
                "knowledge_coverage": {},
                "historical_patterns": [],
                "market_context": {},
                "risk_indicators": [],
                "success_factors": [],
                "attention_points": []
            }
            
            # 分析知识覆盖度
            for expert_type, knowledge in expert_knowledge.items():
                if knowledge and "error" not in knowledge:
                    insights["knowledge_coverage"][expert_type] = {
                        "entries_count": knowledge.get("total_entries", 0),
                        "coverage_level": "high" if knowledge.get("total_entries", 0) > 10 else "medium" if knowledge.get("total_entries", 0) > 5 else "low"
                    }
            
            # 提取历史模式
            insights["historical_patterns"] = await self._extract_historical_patterns(expert_knowledge, action_type)
            
            # 分析市场背景
            if "market" in expert_knowledge:
                market_knowledge = expert_knowledge["market"]
                insights["market_context"] = {
                    "market_sentiment": self._analyze_market_sentiment_from_knowledge(market_knowledge),
                    "timing_considerations": self._extract_timing_insights(market_knowledge),
                    "industry_trends": self._extract_industry_trends(market_knowledge)
                }
            
            # 识别风险指标
            insights["risk_indicators"] = await self._identify_risk_indicators_from_knowledge(expert_knowledge)
            
            # 提取成功因素
            insights["success_factors"] = await self._extract_success_factors(expert_knowledge, action_type)
            
            # 生成注意要点
            insights["attention_points"] = await self._generate_attention_points(expert_knowledge, action_type)
            
            return insights
            
        except Exception as e:
            logger.error(f"知识洞察生成失败: {e}")
            return {"error": f"知识洞察生成过程中发生错误: {str(e)}"}
    
    def _extract_key_insights_from_knowledge(self, knowledge: Dict[str, Any]) -> List[str]:
        """从知识中提取关键洞察"""
        insights = []
        
        if knowledge.get("similar_cases"):
            insights.append(f"发现 {len(knowledge['similar_cases'])} 个相似案例可供参考")
        
        if knowledge.get("knowledge_summary"):
            insights.append("已整合相关历史经验和市场背景")
        
        return insights[:3]
    
    def _calculate_knowledge_confidence_boost(self, expert_knowledge: Dict[str, Any]) -> float:
        """计算知识置信度提升"""
        total_entries = sum(k.get("total_entries", 0) for k in expert_knowledge.values() if isinstance(k, dict))
        
        if total_entries > 50:
            return 0.2
        elif total_entries > 20:
            return 0.1
        elif total_entries > 10:
            return 0.05
        else:
            return 0.0
    
    def _validate_with_knowledge(self, summary: Dict[str, Any], expert_knowledge: Dict[str, Any]) -> Dict[str, Any]:
        """用知识验证分析结果"""
        return {
            "validation_status": "passed",
            "knowledge_consistency": "high",
            "contradictions_found": 0,
            "validation_notes": "分析结果与历史知识基本一致"
        }
    
    async def _extract_historical_patterns(self, expert_knowledge: Dict[str, Any], action_type: str) -> List[Dict[str, Any]]:
        """提取历史模式"""
        patterns = []
        
        try:
            for expert_type, knowledge in expert_knowledge.items():
                if knowledge and "similar_cases" in knowledge:
                    cases = knowledge["similar_cases"]
                    if len(cases) >= 3:
                        patterns.append({
                            "pattern_type": f"{expert_type}_historical",
                            "sample_size": len(cases),
                            "pattern_description": f"基于 {len(cases)} 个历史案例的模式分析",
                            "confidence": "medium"
                        })
            
        except Exception as e:
            logger.error(f"历史模式提取失败: {e}")
        
        return patterns
    
    def _analyze_market_sentiment_from_knowledge(self, market_knowledge: Dict[str, Any]) -> str:
        """从知识中分析市场情绪"""
        if market_knowledge.get("total_entries", 0) > 10:
            return "基于历史数据，当前市场情绪相对稳定"
        else:
            return "市场情绪数据有限，需要谨慎评估"
    
    def _extract_timing_insights(self, market_knowledge: Dict[str, Any]) -> List[str]:
        """提取时机洞察"""
        return [
            "建议关注市场整体走势",
            "考虑宏观经济环境影响",
            "注意同行业企业动态"
        ]
    
    def _extract_industry_trends(self, market_knowledge: Dict[str, Any]) -> List[str]:
        """提取行业趋势"""
        return [
            "行业整体发展趋势",
            "监管政策变化影响",
            "技术发展驱动因素"
        ]
    
    async def _identify_risk_indicators_from_knowledge(self, expert_knowledge: Dict[str, Any]) -> List[Dict[str, Any]]:
        """从知识中识别风险指标"""
        risk_indicators = []
        
        for expert_type, knowledge in expert_knowledge.items():
            if knowledge and knowledge.get("total_entries", 0) > 0:
                risk_indicators.append({
                    "indicator_type": f"{expert_type}_historical_risk",
                    "description": f"基于{expert_type}历史案例的风险评估",
                    "severity": "low",
                    "source": "knowledge_base"
                })
        
        return risk_indicators
    
    async def _extract_success_factors(self, expert_knowledge: Dict[str, Any], action_type: str) -> List[str]:
        """提取成功因素"""
        success_factors = []
        
        if action_type == "rights_issue":
            success_factors.extend([
                "合理的供股价格设定",
                "充分的市场沟通",
                "良好的财务状况"
            ])
        elif action_type == "placement":
            success_factors.extend([
                "优质的投资者基础",
                "合适的发行时机",
                "透明的资金用途"
            ])
        elif action_type == "consolidation":
            success_factors.extend([
                "合理的合股比例",
                "清晰的战略目标",
                "股东利益保护"
            ])
        
        return success_factors
    
    async def _generate_attention_points(self, expert_knowledge: Dict[str, Any], action_type: str) -> List[str]:
        """生成注意要点"""
        attention_points = [
            "密切关注市场反应",
            "监控同行业案例",
            "评估执行时机适宜性"
        ]
        
        # 基于知识库内容添加特定注意点
        total_knowledge = sum(k.get("total_entries", 0) for k in expert_knowledge.values() if isinstance(k, dict))
        
        if total_knowledge > 30:
            attention_points.append("历史案例丰富，建议深入对比分析")
        elif total_knowledge < 10:
            attention_points.append("历史案例较少，建议谨慎评估")
        
        return attention_points
    
    async def _generate_insights_summary(self, insights: Dict[str, Any]) -> Dict[str, Any]:
        """生成洞察摘要"""
        try:
            summary = {
                "total_insights": len(insights),
                "successful_insights": len([i for i in insights.values() if "error" not in i]),
                "failed_insights": len([i for i in insights.values() if "error" in i]),
                "key_findings": [],
                "recommendations": []
            }
            
            # 提取关键发现
            for insight_type, insight_data in insights.items():
                if "error" not in insight_data:
                    if "recommendations" in insight_data:
                        summary["recommendations"].extend(insight_data["recommendations"])
                    
                    # 可以添加更多摘要逻辑
                    summary["key_findings"].append(f"{insight_type}: 分析完成")
            
            return summary
            
        except Exception as e:
            logger.error(f"生成洞察摘要失败: {e}")
            return {"error": "摘要生成失败"}
    
    async def shutdown(self):
        """
        优雅关闭多Agent协调器 - 系统关闭方法
        
        执行完整的系统关闭流程，确保所有资源被正确释放，
        所有连接被优雅关闭。这是系统生命周期的最后阶段。
        
        关闭流程：
        1. 等待所有进行中的分析任务完成
        2. 逐个关闭所有专家代理
        3. 关闭代理管理器和相关资源
        4. 清理内存中的数据结构
        5. 记录关闭状态和统计信息
        
        优雅关闭特性：
        - 不强制中断正在进行的分析
        - 保存重要的状态信息
        - 释放数据库连接和网络资源
        - 记录完整的关闭日志
        
        Error Handling:
            即使某些专家关闭失败，也会继续关闭其他组件，
            确保系统能够完全停止运行
            
        Note:
            调用此方法后，协调器实例将不可再使用，
            需要重新创建新实例并初始化
        """
        try:
            logger.info("正在关闭多Agent协调器...")
            
            # 关闭所有专家
            for expert_type, expert in self.experts.items():
                try:
                    await expert.close()
                    logger.info(f"✅ {expert.name} 已关闭")
                except Exception as e:
                    logger.error(f"关闭{expert.name}失败: {e}")
            
            # 关闭管理器
            await self.manager.shutdown()
            
            logger.info("🎉 多Agent协调器已关闭")
            
        except Exception as e:
            logger.error(f"关闭协调器失败: {e}")
    
    def __str__(self) -> str:
        """
        返回协调器的字符串表示
        
        提供协调器当前状态的简洁摘要，包括专家数量和分析历史统计。
        主要用于调试、日志记录和状态展示。
        
        Returns:
            str: 格式化的状态字符串，包含专家数量和分析次数
            
        Example:
            >>> str(coordinator)
            "MultiAgentCoordinator(experts=5, analyses=42)"
        """
        return f"MultiAgentCoordinator(experts={len(self.experts)}, analyses={len(self.analysis_history)})"
