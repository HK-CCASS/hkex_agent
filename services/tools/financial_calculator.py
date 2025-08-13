"""
财务计算器
提供专业的财务分析和估值计算功能
"""

import logging
import math
from typing import Dict, List, Any, Optional, Tuple, Union
from dataclasses import dataclass
from datetime import datetime, date
from decimal import Decimal, ROUND_HALF_UP

logger = logging.getLogger(__name__)


@dataclass
class RightsIssueCalculation:
    """供股计算结果"""
    # 基础数据
    stock_code: str
    current_price: float
    rights_price: float
    rights_ratio: str
    
    # 计算结果
    discount_rate: float  # 折让率
    theoretical_ex_rights_price: float  # 理论除权价
    value_of_rights: float  # 供股权价值
    dilution_effect: float  # 稀释效应
    participation_advice: str  # 参与建议
    
    # 详细分析
    break_even_price: float  # 盈亏平衡价
    max_loss_if_not_participate: float  # 不参与最大损失
    required_funds: float  # 所需资金
    new_average_cost: Optional[float] = None  # 新的平均成本


@dataclass
class PlacementCalculation:
    """配股计算结果"""
    stock_code: str
    current_price: float
    placement_price: float
    new_shares_ratio: float
    
    # 计算结果
    discount_rate: float
    dilution_effect: float
    market_impact_estimate: float
    placement_attractiveness: str


@dataclass
class ConsolidationCalculation:
    """合股计算结果"""
    stock_code: str
    consolidation_ratio: str
    current_price: float
    
    # 计算结果
    post_consolidation_price: float
    consolidation_multiple: float
    liquidity_impact: str
    small_shareholding_impact: str


class FinancialCalculator:
    """
    财务计算器
    
    提供各种财务分析计算功能：
    1. 供股分析计算
    2. 配股分析计算  
    3. 合股分析计算
    4. 估值计算
    5. 风险指标计算
    """
    
    def __init__(self):
        """初始化财务计算器"""
        self.precision = 4  # 计算精度
        logger.info("财务计算器初始化完成")
    
    def _round_decimal(self, value: float, precision: int = None) -> float:
        """精确四舍五入"""
        if value is None:
            return None
        
        precision = precision or self.precision
        decimal_value = Decimal(str(value))
        rounded = decimal_value.quantize(
            Decimal('0.' + '0' * precision), 
            rounding=ROUND_HALF_UP
        )
        return float(rounded)
    
    def parse_ratio(self, ratio_str: str) -> Tuple[float, float]:
        """
        解析比例字符串
        
        Args:
            ratio_str: 比例字符串，如"1:5"、"2:1"
            
        Returns:
            (现有股份, 新股份)元组
        """
        try:
            if ':' in ratio_str:
                parts = ratio_str.split(':')
                existing = float(parts[0].strip())
                new = float(parts[1].strip())
                return existing, new
            else:
                # 尝试解析其他格式
                raise ValueError(f"无法解析比例格式: {ratio_str}")
        except Exception as e:
            logger.error(f"解析比例失败: {e}")
            return 1.0, 1.0  # 默认1:1
    
    def calculate_rights_issue(self,
                             stock_code: str,
                             current_price: float,
                             rights_price: float,
                             rights_ratio: str,
                             existing_shares: int = 1000) -> RightsIssueCalculation:
        """
        计算供股分析
        
        Args:
            stock_code: 股票代码
            current_price: 现价
            rights_price: 供股价
            rights_ratio: 供股比例
            existing_shares: 现有股数（用于计算示例）
            
        Returns:
            供股计算结果
        """
        try:
            # 解析供股比例
            existing_ratio, rights_ratio_num = self.parse_ratio(rights_ratio)
            
            # 1. 计算折让率
            discount_rate = self._round_decimal(
                (current_price - rights_price) / current_price * 100
            ) if current_price > 0 else 0
            
            # 2. 计算理论除权价
            # 理论除权价 = (现价 × 原股数 + 供股价 × 供股数) / (原股数 + 供股数)
            total_existing = existing_shares
            new_shares = total_existing * (rights_ratio_num / existing_ratio)
            
            theoretical_ex_rights_price = self._round_decimal(
                (current_price * total_existing + rights_price * new_shares) / 
                (total_existing + new_shares)
            )
            
            # 3. 计算供股权价值
            value_of_rights = self._round_decimal(
                current_price - theoretical_ex_rights_price
            )
            
            # 4. 计算稀释效应
            dilution_effect = self._round_decimal(
                new_shares / (total_existing + new_shares) * 100
            )
            
            # 5. 计算盈亏平衡价
            break_even_price = self._round_decimal(rights_price)
            
            # 6. 计算不参与的最大损失
            max_loss_if_not_participate = self._round_decimal(
                (current_price - theoretical_ex_rights_price) * existing_shares
            )
            
            # 7. 计算所需资金
            required_funds = self._round_decimal(
                rights_price * new_shares
            )
            
            # 8. 计算新的平均成本（假设原成本等于现价）
            if existing_shares > 0:
                new_average_cost = self._round_decimal(
                    (current_price * existing_shares + rights_price * new_shares) / 
                    (existing_shares + new_shares)
                )
            else:
                new_average_cost = rights_price
            
            # 9. 生成参与建议
            if discount_rate >= 15:
                participation_advice = "强烈建议参与 - 折让率优厚"
            elif discount_rate >= 10:
                participation_advice = "建议参与 - 折让率合理"
            elif discount_rate >= 5:
                participation_advice = "谨慎考虑 - 折让率一般"
            else:
                participation_advice = "不建议参与 - 折让率过低"
            
            return RightsIssueCalculation(
                stock_code=stock_code,
                current_price=current_price,
                rights_price=rights_price,
                rights_ratio=rights_ratio,
                discount_rate=discount_rate,
                theoretical_ex_rights_price=theoretical_ex_rights_price,
                value_of_rights=value_of_rights,
                dilution_effect=dilution_effect,
                participation_advice=participation_advice,
                break_even_price=break_even_price,
                max_loss_if_not_participate=max_loss_if_not_participate,
                required_funds=required_funds,
                new_average_cost=new_average_cost
            )
            
        except Exception as e:
            logger.error(f"供股计算失败: {e}")
            raise
    
    def calculate_placement(self,
                          stock_code: str,
                          current_price: float,
                          placement_price: float,
                          new_shares_ratio: float,
                          total_shares_outstanding: int = 1000000) -> PlacementCalculation:
        """
        计算配股分析
        
        Args:
            stock_code: 股票代码
            current_price: 现价
            placement_price: 配股价
            new_shares_ratio: 新股比例（百分比）
            total_shares_outstanding: 总股本
            
        Returns:
            配股计算结果
        """
        try:
            # 1. 计算折让率
            discount_rate = self._round_decimal(
                (current_price - placement_price) / current_price * 100
            ) if current_price > 0 else 0
            
            # 2. 计算稀释效应
            dilution_effect = self._round_decimal(new_shares_ratio)
            
            # 3. 估算市场影响
            # 基于配股规模和折让率估算
            placement_scale = new_shares_ratio / 100
            if placement_scale > 0.3:  # 30%以上为大规模配股
                market_impact_estimate = self._round_decimal(
                    discount_rate * 0.8  # 大规模配股市场反应较强
                )
            elif placement_scale > 0.1:  # 10-30%为中等规模
                market_impact_estimate = self._round_decimal(
                    discount_rate * 0.6
                )
            else:  # 10%以下为小规模
                market_impact_estimate = self._round_decimal(
                    discount_rate * 0.4
                )
            
            # 4. 配股吸引力评估
            if discount_rate >= 20:
                placement_attractiveness = "高吸引力 - 大幅折让"
            elif discount_rate >= 10:
                placement_attractiveness = "中等吸引力 - 适度折让"
            elif discount_rate >= 5:
                placement_attractiveness = "低吸引力 - 小幅折让"
            else:
                placement_attractiveness = "无吸引力 - 折让不足"
            
            return PlacementCalculation(
                stock_code=stock_code,
                current_price=current_price,
                placement_price=placement_price,
                new_shares_ratio=new_shares_ratio,
                discount_rate=discount_rate,
                dilution_effect=dilution_effect,
                market_impact_estimate=market_impact_estimate,
                placement_attractiveness=placement_attractiveness
            )
            
        except Exception as e:
            logger.error(f"配股计算失败: {e}")
            raise
    
    def calculate_consolidation(self,
                              stock_code: str,
                              consolidation_ratio: str,
                              current_price: float) -> ConsolidationCalculation:
        """
        计算合股分析
        
        Args:
            stock_code: 股票代码
            consolidation_ratio: 合股比例，如"10:1"表示10股合1股
            current_price: 现价
            
        Returns:
            合股计算结果
        """
        try:
            # 解析合股比例
            old_shares, new_shares = self.parse_ratio(consolidation_ratio)
            
            # 计算合股倍数
            consolidation_multiple = self._round_decimal(old_shares / new_shares)
            
            # 1. 计算理论合股后价格
            post_consolidation_price = self._round_decimal(
                current_price * consolidation_multiple
            )
            
            # 2. 流动性影响评估
            if consolidation_multiple >= 10:
                liquidity_impact = "流动性显著改善 - 大幅合股"
            elif consolidation_multiple >= 5:
                liquidity_impact = "流动性适度改善 - 中等合股"
            elif consolidation_multiple >= 2:
                liquidity_impact = "流动性轻微改善 - 小幅合股"
            else:
                liquidity_impact = "流动性影响有限 - 微幅合股"
            
            # 3. 小股东影响评估
            if consolidation_multiple >= 10:
                small_shareholding_impact = "高风险 - 小股东可能被强制收购"
            elif consolidation_multiple >= 5:
                small_shareholding_impact = "中等风险 - 注意碎股处理"
            else:
                small_shareholding_impact = "低风险 - 影响相对较小"
            
            return ConsolidationCalculation(
                stock_code=stock_code,
                consolidation_ratio=consolidation_ratio,
                current_price=current_price,
                post_consolidation_price=post_consolidation_price,
                consolidation_multiple=consolidation_multiple,
                liquidity_impact=liquidity_impact,
                small_shareholding_impact=small_shareholding_impact
            )
            
        except Exception as e:
            logger.error(f"合股计算失败: {e}")
            raise
    
    def calculate_portfolio_impact(self,
                                 holdings: List[Dict[str, Any]],
                                 corporate_action: Dict[str, Any]) -> Dict[str, Any]:
        """
        计算组合影响
        
        Args:
            holdings: 持股信息列表
            corporate_action: 公司行动信息
            
        Returns:
            组合影响分析
        """
        try:
            total_impact = 0
            detailed_impacts = []
            
            action_type = corporate_action.get("type", "")
            stock_code = corporate_action.get("stock_code", "")
            
            for holding in holdings:
                if holding.get("stock_code") != stock_code:
                    continue
                
                shares = holding.get("shares", 0)
                avg_cost = holding.get("avg_cost", 0)
                current_value = shares * holding.get("current_price", 0)
                
                if action_type == "rights_issue":
                    # 供股影响计算
                    rights_calc = self.calculate_rights_issue(
                        stock_code=stock_code,
                        current_price=holding.get("current_price", 0),
                        rights_price=corporate_action.get("rights_price", 0),
                        rights_ratio=corporate_action.get("rights_ratio", "1:1"),
                        existing_shares=shares
                    )
                    
                    impact = {
                        "stock_code": stock_code,
                        "action_type": "rights_issue",
                        "current_value": current_value,
                        "required_investment": rights_calc.required_funds,
                        "new_average_cost": rights_calc.new_average_cost,
                        "dilution_if_not_participate": rights_calc.max_loss_if_not_participate
                    }
                    
                elif action_type == "placement":
                    # 配股影响（通常不直接影响现有股东）
                    placement_calc = self.calculate_placement(
                        stock_code=stock_code,
                        current_price=holding.get("current_price", 0),
                        placement_price=corporate_action.get("placement_price", 0),
                        new_shares_ratio=corporate_action.get("new_shares_ratio", 0)
                    )
                    
                    estimated_price_impact = current_value * (placement_calc.market_impact_estimate / 100)
                    
                    impact = {
                        "stock_code": stock_code,
                        "action_type": "placement",
                        "current_value": current_value,
                        "estimated_value_impact": -estimated_price_impact,
                        "dilution_effect": placement_calc.dilution_effect
                    }
                    
                elif action_type == "consolidation":
                    # 合股影响计算
                    consolidation_calc = self.calculate_consolidation(
                        stock_code=stock_code,
                        consolidation_ratio=corporate_action.get("consolidation_ratio", "1:1"),
                        current_price=holding.get("current_price", 0)
                    )
                    
                    old_shares, new_shares = self.parse_ratio(corporate_action.get("consolidation_ratio", "1:1"))
                    new_share_count = shares * (new_shares / old_shares)
                    
                    impact = {
                        "stock_code": stock_code,
                        "action_type": "consolidation",
                        "old_shares": shares,
                        "new_shares": new_share_count,
                        "new_price": consolidation_calc.post_consolidation_price,
                        "theoretical_value_unchanged": True
                    }
                
                detailed_impacts.append(impact)
                total_impact += impact.get("estimated_value_impact", 0)
            
            return {
                "total_portfolio_impact": self._round_decimal(total_impact),
                "detailed_impacts": detailed_impacts,
                "impact_summary": f"预估总影响: {total_impact:+.2f}",
                "recommendation": "建议详细评估每项公司行动的具体影响"
            }
            
        except Exception as e:
            logger.error(f"组合影响计算失败: {e}")
            raise
    
    def calculate_fair_value_estimate(self,
                                    financial_metrics: Dict[str, float],
                                    market_metrics: Dict[str, float],
                                    method: str = "pe_multiple") -> Dict[str, Any]:
        """
        计算公允价值估算
        
        Args:
            financial_metrics: 财务指标
            market_metrics: 市场指标
            method: 估值方法
            
        Returns:
            估值结果
        """
        try:
            if method == "pe_multiple":
                # 市盈率估值法
                eps = financial_metrics.get("eps", 0)
                industry_pe = market_metrics.get("industry_pe", 15)
                
                fair_value = self._round_decimal(eps * industry_pe)
                
                return {
                    "method": "PE Multiple",
                    "fair_value": fair_value,
                    "inputs": {
                        "eps": eps,
                        "industry_pe": industry_pe
                    },
                    "confidence": "Medium" if eps > 0 else "Low"
                }
                
            elif method == "pb_multiple":
                # 市净率估值法
                book_value_per_share = financial_metrics.get("bvps", 0)
                industry_pb = market_metrics.get("industry_pb", 1.5)
                
                fair_value = self._round_decimal(book_value_per_share * industry_pb)
                
                return {
                    "method": "PB Multiple",
                    "fair_value": fair_value,
                    "inputs": {
                        "book_value_per_share": book_value_per_share,
                        "industry_pb": industry_pb
                    },
                    "confidence": "Medium"
                }
                
            elif method == "dcf":
                # DCF估值法（简化版）
                fcf = financial_metrics.get("free_cash_flow", 0)
                growth_rate = financial_metrics.get("growth_rate", 0.05)
                discount_rate = market_metrics.get("discount_rate", 0.10)
                
                # 简化的永续增长模型
                if discount_rate > growth_rate:
                    terminal_value = fcf * (1 + growth_rate) / (discount_rate - growth_rate)
                    shares_outstanding = financial_metrics.get("shares_outstanding", 1)
                    fair_value = self._round_decimal(terminal_value / shares_outstanding)
                else:
                    fair_value = 0
                
                return {
                    "method": "DCF (Simplified)",
                    "fair_value": fair_value,
                    "inputs": {
                        "free_cash_flow": fcf,
                        "growth_rate": growth_rate,
                        "discount_rate": discount_rate
                    },
                    "confidence": "High" if fair_value > 0 else "Low"
                }
            
            else:
                raise ValueError(f"不支持的估值方法: {method}")
                
        except Exception as e:
            logger.error(f"估值计算失败: {e}")
            raise
    
    def calculate_risk_metrics(self,
                             price_data: List[float],
                             benchmark_data: Optional[List[float]] = None) -> Dict[str, float]:
        """
        计算风险指标
        
        Args:
            price_data: 价格数据
            benchmark_data: 基准数据（可选）
            
        Returns:
            风险指标
        """
        try:
            if len(price_data) < 2:
                return {"error": "价格数据不足"}
            
            # 计算收益率
            returns = []
            for i in range(1, len(price_data)):
                ret = (price_data[i] - price_data[i-1]) / price_data[i-1]
                returns.append(ret)
            
            if not returns:
                return {"error": "无法计算收益率"}
            
            # 基础统计
            mean_return = sum(returns) / len(returns)
            variance = sum((r - mean_return) ** 2 for r in returns) / len(returns)
            volatility = math.sqrt(variance)
            
            # 下行风险
            negative_returns = [r for r in returns if r < 0]
            downside_deviation = 0
            if negative_returns:
                downside_variance = sum(r ** 2 for r in negative_returns) / len(negative_returns)
                downside_deviation = math.sqrt(downside_variance)
            
            # 最大回撤
            peak = price_data[0]
            max_drawdown = 0
            for price in price_data:
                if price > peak:
                    peak = price
                drawdown = (peak - price) / peak
                max_drawdown = max(max_drawdown, drawdown)
            
            risk_metrics = {
                "volatility": self._round_decimal(volatility * 100),  # 转换为百分比
                "downside_deviation": self._round_decimal(downside_deviation * 100),
                "max_drawdown": self._round_decimal(max_drawdown * 100),
                "mean_return": self._round_decimal(mean_return * 100),
                "sharpe_ratio": self._round_decimal(mean_return / volatility) if volatility > 0 else 0
            }
            
            # 如果有基准数据，计算Beta和Alpha
            if benchmark_data and len(benchmark_data) == len(price_data):
                benchmark_returns = []
                for i in range(1, len(benchmark_data)):
                    ret = (benchmark_data[i] - benchmark_data[i-1]) / benchmark_data[i-1]
                    benchmark_returns.append(ret)
                
                if len(benchmark_returns) == len(returns):
                    # 计算Beta
                    mean_benchmark = sum(benchmark_returns) / len(benchmark_returns)
                    covariance = sum((returns[i] - mean_return) * (benchmark_returns[i] - mean_benchmark) 
                                   for i in range(len(returns))) / len(returns)
                    benchmark_variance = sum((r - mean_benchmark) ** 2 for r in benchmark_returns) / len(benchmark_returns)
                    
                    beta = covariance / benchmark_variance if benchmark_variance > 0 else 0
                    alpha = mean_return - beta * mean_benchmark
                    
                    risk_metrics.update({
                        "beta": self._round_decimal(beta),
                        "alpha": self._round_decimal(alpha * 100)
                    })
            
            return risk_metrics
            
        except Exception as e:
            logger.error(f"风险指标计算失败: {e}")
            return {"error": str(e)}
