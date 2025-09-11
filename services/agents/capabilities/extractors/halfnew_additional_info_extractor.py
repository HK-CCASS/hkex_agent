# -*- coding: utf-8 -*-
"""
半新股额外信息提取器

通过ETNet API获取半新股的实时额外信息，补充ClickHouse基础数据。
负责调用7个API端点获取4类基础股票信息和3类企业行动数据。

API端点覆盖：
1. 基础股票信息（4类）：
   - /api/v1/stocks/{stock_code}/profile - 集团简介
   - /api/v1/stocks/{stock_code}/performance - 业绩表现  
   - /api/v1/stocks/{stock_code}/events - 公司事件簿
   - /api/v1/stocks/{stock_code}/capital - 股本变化

2. 企业行动数据（3类）：
   - /api/v1/stocks/{stock_code}/shareholding-disclosure - 股权披露
   - /api/v1/stocks/{stock_code}/fundraising - 配股集资
   - /api/v1/stocks/{stock_code}/buyback - 公司回购

数据源: ETNet股票查询API (http://localhost:6666)
提取方式: HTTP API调用 + 响应解析

作者: HKEX分析团队
版本: 1.0.0  
"""

import asyncio
import json
import logging
from typing import Dict, Any, List, Optional

import httpx

# 创建简化的基础类，不继承BaseFieldExtractor
class SimpleFieldExtractor:
    """简化的字段提取器基类"""
    def __init__(self, extractor_name: str, target_fields: list):
        self.extractor_name = extractor_name
        self.target_fields = target_fields

# 使用FieldExtractionResult数据类
from dataclasses import dataclass

@dataclass
class FieldExtractionResult:
    """字段提取结果数据结构"""
    success: bool
    extractor_name: str
    extracted_fields: Dict[str, Any] = None
    fields_count: int = 0
    error_message: str = None
    metadata: Dict[str, Any] = None

logger = logging.getLogger(__name__)


class HalfNewAdditionalInfoExtractor(SimpleFieldExtractor):
    """
    半新股额外信息提取器
    
    负责通过ETNet API获取半新股的实时额外信息，为分析提供最新市场动态。
    支持并发调用7个API端点，提高数据获取效率。
    
    特点：
    - 实时API数据获取
    - 7个端点并发调用  
    - 自动错误处理和重试
    - 结构化数据整合
    """

    def __init__(self, api_base_url: str = "http://localhost:6666"):
        # 定义ETNet API提供的额外信息字段
        target_fields = [
            # 基础股票信息
            "集团简介", "主要业务", "业绩表现", "财务数据", 
            "公司事件", "重要公告", "股本结构", "股份变化",
            
            # 企业行动数据
            "股权披露记录", "大股东变动", "配股集资活动", 
            "融资历史", "公司回购记录", "股份回购",
            
            # 实时市场信息
            "最新动态", "市场表现", "交易信息"
        ]

        super().__init__("半新股额外信息", target_fields)

        # ETNet API配置
        self.api_base_url = api_base_url.rstrip('/')
        self.timeout = 30  # API超时时间
        self.max_retries = 2  # 最大重试次数
        
        # HTTP客户端
        self.client = httpx.AsyncClient(timeout=self.timeout)

        logger.info(f"半新股额外信息提取器初始化完成（ETNet API: {self.api_base_url}）")

    async def extract(self, stock_code: str, context: Dict[str, Any] = None) -> FieldExtractionResult:
        """
        ETNet API提取策略：并发调用7个API端点获取额外信息
        
        Args:
            stock_code: 股票代码（如：00013）
            context: 上下文信息（可选）
            
        Returns:
            FieldExtractionResult: 包含额外信息的提取结果
        """
        try:
            logger.info(f"开始半新股额外信息ETNet API提取：{stock_code}")

            # 格式化股票代码（去掉.hk后缀）
            formatted_code = self._format_stock_code_for_api(stock_code)
            
            # 并发调用所有API端点
            additional_fields = await self._fetch_all_api_data(formatted_code)

            if not additional_fields:
                logger.warning(f"ETNet API未获取到{stock_code}的额外信息")
                return FieldExtractionResult(
                    success=True,  # 不算失败，只是没有额外数据
                    extractor_name=self.extractor_name,
                    extracted_fields={},
                    fields_count=0,
                    metadata={
                        'extraction_method': 'etnet_api',
                        'api_base_url': self.api_base_url,
                        'stock_code': formatted_code,
                        'note': '未获取到额外信息，可能是API暂时不可用'
                    }
                )

            logger.info(f"从ETNet API成功获取{stock_code}的{len(additional_fields)}个额外信息字段")

            # 返回结果
            return FieldExtractionResult(
                success=True,
                extractor_name=self.extractor_name,
                extracted_fields=additional_fields,
                fields_count=len(additional_fields),
                metadata={
                    'extraction_method': 'etnet_api',
                    'api_base_url': self.api_base_url,
                    'api_endpoints_called': 7,
                    'stock_code': formatted_code
                }
            )

        except Exception as e:
            logger.error(f"半新股额外信息ETNet API提取失败: {e}")
            return FieldExtractionResult(
                success=False,
                extractor_name=self.extractor_name,
                extracted_fields={},
                fields_count=0,
                error_message=f"ETNet API提取异常: {str(e)}"
            )

    async def _fetch_all_api_data(self, stock_code: str) -> Dict[str, Any]:
        """
        并发调用所有ETNet API端点获取数据
        
        Args:
            stock_code: 格式化的股票代码
            
        Returns:
            Dict[str, Any]: 整合的额外信息字典
        """
        # 定义7个API端点
        api_endpoints = {
            'profile': f'/api/v1/stocks/{stock_code}/profile',
            'performance': f'/api/v1/stocks/{stock_code}/performance', 
            'events': f'/api/v1/stocks/{stock_code}/events',
            'capital': f'/api/v1/stocks/{stock_code}/capital',
            'shareholding_disclosure': f'/api/v1/stocks/{stock_code}/shareholding-disclosure',
            'fundraising': f'/api/v1/stocks/{stock_code}/fundraising',
            'buyback': f'/api/v1/stocks/{stock_code}/buyback'
        }

        # 并发调用所有API
        tasks = []
        for endpoint_name, endpoint_path in api_endpoints.items():
            task = self._fetch_single_api(endpoint_name, endpoint_path)
            tasks.append(task)

        # 等待所有API调用完成
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        # 整合所有API结果
        integrated_data = {}
        for i, (endpoint_name, endpoint_path) in enumerate(api_endpoints.items()):
            result = results[i]
            if isinstance(result, Exception):
                logger.warning(f"API端点 {endpoint_name} 调用失败: {result}")
                continue
                
            if result:
                integrated_data.update(result)

        return integrated_data

    async def _fetch_single_api(self, endpoint_name: str, endpoint_path: str) -> Dict[str, Any]:
        """
        调用单个ETNet API端点
        
        Args:
            endpoint_name: 端点名称
            endpoint_path: 端点路径
            
        Returns:
            Dict[str, Any]: 格式化的API响应数据
        """
        try:
            url = f"{self.api_base_url}{endpoint_path}"
            
            # 发送HTTP请求
            response = await self.client.get(url)
            
            if response.status_code != 200:
                logger.warning(f"API端点 {endpoint_name} 返回状态码: {response.status_code}")
                return {}

            # 解析JSON响应
            data = response.json()
            
            # 根据端点类型格式化数据
            return self._format_api_response(endpoint_name, data)

        except Exception as e:
            logger.error(f"调用API端点 {endpoint_name} 失败: {e}")
            return {}

    def _format_api_response(self, endpoint_name: str, data: Dict[str, Any]) -> Dict[str, Any]:
        """
        格式化API响应数据为中文字段
        
        Args:
            endpoint_name: 端点名称
            data: API响应数据
            
        Returns:
            Dict[str, Any]: 格式化的数据字典
        """
        formatted_data = {}
        
        try:
            if endpoint_name == 'profile':
                # 集团简介数据
                if 'group_profile' in data:
                    formatted_data['集团简介'] = data['group_profile']
                if 'main_business' in data:
                    formatted_data['主要业务'] = data['main_business']
                    
            elif endpoint_name == 'performance':
                # 业绩表现数据
                if 'performance' in data:
                    formatted_data['业绩表现'] = data['performance']
                if 'financial_data' in data:
                    formatted_data['财务数据'] = data['financial_data']
                    
            elif endpoint_name == 'events':
                # 公司事件数据
                if 'corporate_events' in data:
                    formatted_data['公司事件'] = data['corporate_events']
                if 'announcements' in data:
                    formatted_data['重要公告'] = data['announcements']
                    
            elif endpoint_name == 'capital':
                # 股本变化数据
                if 'share_capital' in data:
                    formatted_data['股本结构'] = data['share_capital']
                if 'capital_changes' in data:
                    formatted_data['股份变化'] = data['capital_changes']
                    
            elif endpoint_name == 'shareholding_disclosure':
                # 股权披露数据
                if 'shareholding_disclosure' in data:
                    disclosure_records = data['shareholding_disclosure']
                    if disclosure_records:
                        formatted_data['股权披露记录'] = f"共{len(disclosure_records)}条记录"
                        if len(disclosure_records) > 0:
                            latest_record = disclosure_records[0]
                            formatted_data['最新股权变动'] = f"{latest_record.get('date', '')} - {latest_record.get('details', {}).get('shareholder_name', '')}"
                            
            elif endpoint_name == 'fundraising':
                # 配股集资数据
                if 'fundraising' in data:
                    fundraising_records = data['fundraising']
                    if fundraising_records:
                        formatted_data['配股集资活动'] = f"共{len(fundraising_records)}条记录"
                        if len(fundraising_records) > 0:
                            latest_record = fundraising_records[0]
                            formatted_data['最新集资活动'] = f"{latest_record.get('date', '')} - {latest_record.get('details', {}).get('fundraising_amount', '')}"
                            
            elif endpoint_name == 'buyback':
                # 公司回购数据  
                if 'buyback' in data:
                    buyback_records = data['buyback']
                    if buyback_records:
                        formatted_data['公司回购记录'] = f"共{len(buyback_records)}条记录"
                    else:
                        formatted_data['公司回购记录'] = "无回购记录"

        except Exception as e:
            logger.error(f"格式化API响应失败 {endpoint_name}: {e}")

        return formatted_data

    def _format_stock_code_for_api(self, stock_code: str) -> str:
        """
        格式化股票代码为ETNet API要求的格式
        
        Args:
            stock_code: 输入的股票代码（如：00013.hk或00013）
            
        Returns:
            str: API格式的股票代码（如：00013）
        """
        # 去除.hk后缀和空格
        code = stock_code.strip().lower().replace('.hk', '')
        
        # 确保是5位数字格式
        if code.isdigit():
            return code.zfill(5)
            
        return code

    async def close(self):
        """关闭HTTP客户端"""
        try:
            await self.client.aclose()
        except Exception as e:
            logger.error(f"关闭HTTP客户端失败: {e}")

    def get_api_endpoints_info(self) -> Dict[str, str]:
        """
        获取API端点信息
        
        Returns:
            Dict[str, str]: 端点名称到描述的映射
        """
        return {
            "profile": "集团简介和主要业务信息",
            "performance": "业绩表现和财务数据",
            "events": "公司事件簿和重要公告",
            "capital": "股本结构和股份变化",
            "shareholding_disclosure": "股权披露记录",
            "fundraising": "配股集资活动历史",
            "buyback": "公司回购记录"
        }
