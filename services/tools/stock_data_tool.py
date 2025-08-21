#!/usr/bin/env python3
"""
股票数据工具 - 统一Agent接口
集成CCASS数据和股价API的Agent可调用工具
"""

import asyncio
import logging
from dataclasses import dataclass
from decimal import Decimal
from typing import Dict, List, Any, Optional

from services.agents.capabilities.base_capability import BaseCapability, CapabilityResult
from .ccass_data_fetcher import CcassDataFetcher
from .consensus_validator import ConsensusValidator, ValidationRequest
from .stock_price_api import StockPriceAPI

logger = logging.getLogger(__name__)


@dataclass
class StockDataRequest:
    """股票数据请求结构"""
    stock_code: str
    include_ccass: bool = True
    include_price: bool = True
    include_market_cap: bool = True
    announcement_date: Optional[str] = None  # 公告日期，用于获取历史数据
    include_dual_time_price: bool = False   # 是否包含双时间股价（公告日+当前）


@dataclass 
class StockDataResponse:
    """股票数据响应结构"""
    stock_code: str
    current_price_hkd: Optional[Decimal] = None
    market_cap_hkd: Optional[Decimal] = None
    free_float_ratio: Optional[Decimal] = None
    ccass_change_5d: Optional[Decimal] = None
    # 新增双时间股价字段
    announcement_date: Optional[str] = None
    announcement_price_hkd: Optional[Decimal] = None
    announcement_market_cap_hkd: Optional[Decimal] = None
    price_change_ratio: Optional[Decimal] = None  # 从公告日到当前的价格变化比例
    data_sources: Dict[str, str] = None
    success: bool = False
    errors: List[str] = None
    
    def __post_init__(self):
        if self.data_sources is None:
            self.data_sources = {}
        if self.errors is None:
            self.errors = []


class StockDataTool(BaseCapability):
    """
    股票数据获取工具 - 符合Agent调用规范
    
    提供统一的股票数据获取接口，支持：
    1. CCASS持仓数据（自由流通比例、变化趋势）  
    2. 实时股价数据（当前价格、市值）
    3. 多数据源整合和验证
    4. 批量数据获取
    """
    
    def __init__(self, enable_consensus_validation: bool = False):
        """初始化股票数据工具"""
        super().__init__("StockDataTool")
        self.ccass_fetcher = CcassDataFetcher()
        self.price_api = StockPriceAPI()
        self.consensus_validator = ConsensusValidator() if enable_consensus_validation else None
        self.enable_validation = enable_consensus_validation
        self.initialized = False
    
    async def initialize(self) -> bool:
        """初始化工具依赖"""
        try:
            if not self.initialized:
                self.initialized = await self.ccass_fetcher.initialize()
                if not self.initialized:
                    self.logger.error("CCASS数据获取器初始化失败")
                    return False
                
                self.logger.info("股票数据工具初始化成功")
            return self.initialized
        
        except Exception as e:
            self.logger.error(f"股票数据工具初始化失败: {e}")
            return False
    
    async def execute(self, 
                     stock_code: str, 
                     context_data: Dict[str, Any] = None, 
                     **kwargs) -> CapabilityResult:
        """
        执行股票数据获取 - Agent标准接口
        
        Args:
            stock_code: 股票代码，如 '00339'
            context_data: 上下文数据（可选）
            **kwargs: 额外参数
                - include_ccass: 是否包含CCASS数据 (default: True)
                - include_price: 是否包含价格数据 (default: True)
                - include_market_cap: 是否包含市值数据 (default: True)
                - announcement_date: 公告日期 (YYYY-MM-DD格式)，用于获取历史数据
                - include_dual_time_price: 是否包含双时间股价（公告日+当前）
                
        Returns:
            CapabilityResult: 标准能力执行结果
        """
        if not await self.initialize():
            return CapabilityResult(
                success=False,
                data={},
                error_message="工具初始化失败"
            )
        
        try:
            # 解析请求参数
            request = StockDataRequest(
                stock_code=stock_code,
                include_ccass=kwargs.get('include_ccass', True),
                include_price=kwargs.get('include_price', True),
                include_market_cap=kwargs.get('include_market_cap', True),
                announcement_date=kwargs.get('announcement_date'),
                include_dual_time_price=kwargs.get('include_dual_time_price', False)
            )
            
            # 获取综合数据
            response = await self._fetch_comprehensive_data(request)
            
            # 双模型验证（如果启用）
            if self.enable_validation and response.success and self.consensus_validator:
                validation_result = await self._validate_data(request.stock_code, response)
                response = self._apply_validation_result(response, validation_result)
            
            # 转换为CapabilityResult格式
            return CapabilityResult(
                success=response.success,
                data={
                    'stock_code': response.stock_code,
                    'current_price_hkd': response.current_price_hkd,
                    'market_cap_hkd': response.market_cap_hkd,
                    'free_float_ratio': response.free_float_ratio,
                    'ccass_change_5d': response.ccass_change_5d,
                    'announcement_date': response.announcement_date,
                    'announcement_price_hkd': response.announcement_price_hkd,
                    'announcement_market_cap_hkd': response.announcement_market_cap_hkd,
                    'price_change_ratio': response.price_change_ratio,
                    'data_sources': response.data_sources
                },
                error_message='; '.join(response.errors) if response.errors else None,
                metadata={
                    'tool_name': self.capability_name,
                    'request_params': {
                        'include_ccass': request.include_ccass,
                        'include_price': request.include_price,
                        'include_market_cap': request.include_market_cap,
                        'announcement_date': request.announcement_date,
                        'include_dual_time_price': request.include_dual_time_price
                    }
                }
            )
            
        except Exception as e:
            self.logger.error(f"股票数据获取执行失败 {stock_code}: {e}")
            return CapabilityResult(
                success=False,
                data={},
                error_message=f"执行异常: {str(e)}"
            )
    
    async def _fetch_comprehensive_data(self, request: StockDataRequest) -> StockDataResponse:
        """获取综合股票数据"""
        response = StockDataResponse(
            stock_code=request.stock_code,
            announcement_date=request.announcement_date
        )
        
        try:
            # 根据请求参数决定获取哪些数据
            if request.include_ccass or request.include_market_cap:
                # 使用现有的综合获取方法
                ccass_result = await self.ccass_fetcher.get_ccass_fields_data(request.stock_code)
                
                if ccass_result.get('success'):
                    if request.include_market_cap:
                        response.market_cap_hkd = ccass_result.get('market_cap_hkd')
                    if request.include_ccass:
                        response.free_float_ratio = ccass_result.get('free_float_ratio')
                        response.ccass_change_5d = ccass_result.get('ccass_change_5d')
                    
                    response.data_sources.update(ccass_result.get('data_sources', {}))
                else:
                    response.errors.extend(ccass_result.get('errors', []))
            
            # 如果需要双时间股价数据
            if request.include_dual_time_price and request.announcement_date:
                await self._fetch_dual_time_price_data(request, response)
            # 如果需要实时价格且未通过CCASS获取
            elif request.include_price and not response.current_price_hkd:
                price_result = await self.price_api.get_stock_price_data(request.stock_code, prefer_source='yfinance')
                
                if price_result.get('success'):
                    response.current_price_hkd = price_result.get('current_price_hkd')
                    if not response.market_cap_hkd and request.include_market_cap:
                        response.market_cap_hkd = price_result.get('market_cap_hkd')
                    
                    response.data_sources['price'] = price_result.get('data_source')
                else:
                    response.errors.append(f"价格获取失败: {price_result.get('error')}")
            
            # 判断整体成功状态
            response.success = (
                response.current_price_hkd is not None or 
                response.market_cap_hkd is not None or
                response.free_float_ratio is not None or
                response.ccass_change_5d is not None or
                response.announcement_price_hkd is not None
            )
            
            return response
            
        except Exception as e:
            self.logger.error(f"综合数据获取异常 {request.stock_code}: {e}")
            response.errors.append(str(e))
            return response
    
    async def _fetch_dual_time_price_data(self, request: StockDataRequest, response: StockDataResponse) -> None:
        """获取双时间股价数据（公告日 + 当前）"""
        try:
            dual_time_result = await self.price_api.get_dual_time_stock_data(
                request.stock_code, 
                request.announcement_date,
                prefer_source='yfinance'
            )
            
            if dual_time_result.get('success'):
                # 公告日数据
                if dual_time_result.get('announcement_price_hkd'):
                    response.announcement_price_hkd = Decimal(str(dual_time_result['announcement_price_hkd']))
                if dual_time_result.get('announcement_market_cap_hkd'):
                    response.announcement_market_cap_hkd = Decimal(str(dual_time_result['announcement_market_cap_hkd']))
                
                # 当前数据
                if dual_time_result.get('current_price_hkd'):
                    response.current_price_hkd = Decimal(str(dual_time_result['current_price_hkd']))
                if dual_time_result.get('current_market_cap_hkd'):
                    response.market_cap_hkd = Decimal(str(dual_time_result['current_market_cap_hkd']))
                
                # 价格变化比例
                if dual_time_result.get('price_change_ratio') is not None:
                    response.price_change_ratio = Decimal(str(dual_time_result['price_change_ratio']))
                
                # 数据源信息
                response.data_sources.update(dual_time_result.get('data_sources', {}))
                
                self.logger.info(f"双时间股价数据获取成功 {request.stock_code}: 公告日={response.announcement_price_hkd}, 当前={response.current_price_hkd}")
            else:
                errors = dual_time_result.get('errors', [])
                response.errors.extend(errors)
                self.logger.warning(f"双时间股价获取失败 {request.stock_code}: {errors}")
                
        except Exception as e:
            error_msg = f"双时间股价数据获取异常: {str(e)}"
            response.errors.append(error_msg)
            self.logger.error(f"{error_msg} - {request.stock_code}")
    
    async def get_dual_time_stock_data(self, stock_code: str, announcement_date: str, **kwargs) -> CapabilityResult:
        """
        专用接口：获取双时间股价数据（公告日 + 当前）
        
        Args:
            stock_code: 股票代码
            announcement_date: 公告日期 (YYYY-MM-DD格式)
            **kwargs: 其他参数
        
        Returns:
            CapabilityResult: 包含双时间股价数据
        """
        return await self.execute(
            stock_code=stock_code,
            announcement_date=announcement_date,
            include_dual_time_price=True,
            include_ccass=kwargs.get('include_ccass', True),
            include_price=True,
            include_market_cap=kwargs.get('include_market_cap', True)
        )
    
    async def batch_execute(self, 
                           stock_codes: List[str],
                           **kwargs) -> Dict[str, CapabilityResult]:
        """批量执行股票数据获取"""
        if not await self.initialize():
            error_result = CapabilityResult(
                success=False,
                data={},
                error_message="工具初始化失败"
            )
            return {code: error_result for code in stock_codes}
        
        # 并发获取数据
        tasks = []
        for stock_code in stock_codes:
            task = self.execute(stock_code, **kwargs)
            tasks.append(task)
        
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        # 组织返回结果
        batch_result = {}
        for i, result in enumerate(results):
            stock_code = stock_codes[i]
            if isinstance(result, Exception):
                batch_result[stock_code] = CapabilityResult(
                    success=False,
                    data={},
                    error_message=str(result)
                )
            else:
                batch_result[stock_code] = result
        
        return batch_result
    
    async def _validate_data(self, stock_code: str, response: StockDataResponse) -> Any:
        """使用双模型验证数据"""
        try:
            # 构建验证请求
            validation_request = ValidationRequest(
                data_type="ccass_data" if response.free_float_ratio or response.ccass_change_5d else "price_data",
                stock_code=stock_code,
                raw_data={
                    'current_price_hkd': str(response.current_price_hkd) if response.current_price_hkd else None,
                    'market_cap_hkd': str(response.market_cap_hkd) if response.market_cap_hkd else None,
                    'free_float_ratio': str(response.free_float_ratio) if response.free_float_ratio else None,
                    'ccass_change_5d': str(response.ccass_change_5d) if response.ccass_change_5d else None,
                    'data_sources': response.data_sources
                },
                context="Agent工具获取的股票数据验证"
            )
            
            # 执行验证
            validation_result = await self.consensus_validator.validate_stock_data(validation_request)
            return validation_result
            
        except Exception as e:
            self.logger.error(f"数据验证失败 {stock_code}: {e}")
            return None
    
    def _apply_validation_result(self, response: StockDataResponse, validation_result) -> StockDataResponse:
        """应用验证结果"""
        if validation_result is None:
            response.errors.append("数据验证执行失败")
            return response
        
        if not validation_result.is_valid:
            response.success = False
            response.errors.extend(validation_result.errors)
            response.errors.append(f"双模型验证失败 (共识分数: {validation_result.consensus_score:.2f})")
        else:
            # 验证通过，可以在data_sources中标记验证状态
            response.data_sources['validation'] = {
                'status': 'validated',
                'confidence': validation_result.confidence_score,
                'consensus': validation_result.consensus_score
            }
        
        return response
    
    def get_required_fields(self) -> List[str]:
        """获取该工具负责提取的字段列表"""
        return [
            'current_price_hkd',
            'market_cap_hkd', 
            'free_float_ratio',
            'ccass_change_5d'
        ]
    
    def cleanup(self):
        """清理资源"""
        if self.ccass_fetcher:
            self.ccass_fetcher.cleanup()
            
        self.initialized = False
        self.logger.info("股票数据工具资源清理完成")


async def test_stock_data_tool():
    """测试股票数据工具"""
    print("=== 股票数据工具测试 ===\n")
    
    tool = StockDataTool()
    
    try:
        # 测试单只股票
        print("1. 测试单只股票数据获取:")
        result = await tool.execute('00339')
        
        if result.success:
            print(f"   ✅ 获取成功")
            print(f"   数据: {result.data}")
        else:
            print(f"   ❌ 获取失败: {result.error_message}")
        
        # 测试批量获取
        print(f"\n2. 测试批量获取:")
        batch_results = await tool.batch_execute(['00339', '01765'])
        
        for stock_code, result in batch_results.items():
            status = "✅" if result.success else "❌"
            print(f"   {status} {stock_code}: {len(result.data) if result.success else result.error_message}")
        
        print(f"\n✅ 股票数据工具测试完成")
        
    finally:
        tool.cleanup()


if __name__ == "__main__":
    asyncio.run(test_stock_data_tool())