#!/usr/bin/env python3
"""
股价API获取模块
支持雅虎财经和腾讯财经API获取港股实时股价
"""

import asyncio
from datetime import datetime
from decimal import Decimal
from typing import Dict, List, Optional, Any

import aiohttp
from loguru import logger


class StockPriceAPI:
    """股价API获取器"""

    def __init__(self):
        self.yahoo_base_url = "https://query1.finance.yahoo.com/v8/finance/chart"
        self.tencent_base_url = "https://qt.gtimg.cn/q="
        self.timeout = aiohttp.ClientTimeout(total=10)
    
    def _handle_api_error(self, api_name: str, stock_code: str, error: Exception) -> Dict[str, Any]:
        """统一处理API错误"""
        logger.error(f"{api_name}获取失败 {stock_code}: {error}")
        return {'success': False, 'error': str(error)}

    async def get_yahoo_stock_data(self, stock_code: str, target_date: Optional[str] = None) -> Dict[str, Any]:
        """从雅虎财经获取港股数据
        
        Args:
            stock_code: 股票代码
            target_date: 目标日期 (YYYY-MM-DD格式)，None表示获取当前数据
        """
        # 港股代码格式转换 00339 -> 0339.HK
        yahoo_symbol = f"{stock_code.lstrip('0').zfill(4) if len(stock_code) <= 4 else stock_code}.HK"

        url = f"{self.yahoo_base_url}/{yahoo_symbol}"
        
        if target_date:
            # 获取历史数据
            try:
                target_dt = datetime.strptime(target_date, '%Y-%m-%d')
                start_timestamp = int(target_dt.timestamp())
                end_timestamp = start_timestamp + 86400  # 次日
                params = {
                    'period1': start_timestamp,
                    'period2': end_timestamp,
                    'interval': '1d',
                    'events': 'history'
                }
            except ValueError:
                logger.error(f"无效的日期格式: {target_date}")
                return {'success': False, 'error': f'无效的日期格式: {target_date}'}
        else:
            # 获取当前数据
            params = {'interval': '1d', 'range': '5d', 'events': 'history'}

        try:
            async with aiohttp.ClientSession(timeout=self.timeout) as session:
                async with session.get(url, params=params) as response:
                    if response.status == 200:
                        data = await response.json()

                        if 'chart' in data and 'result' in data['chart'] and data['chart']['result']:
                            result = data['chart']['result'][0]
                            meta = result.get('meta', {})
                            
                            # 如果是历史查询，尝试从timestamp数据中获取价格
                            price = meta.get('regularMarketPrice')
                            if target_date and 'timestamp' in result and 'indicators' in result:
                                indicators = result['indicators']
                                if 'quote' in indicators and len(indicators['quote']) > 0:
                                    quotes = indicators['quote'][0]
                                    if 'close' in quotes and quotes['close'] and len(quotes['close']) > 0:
                                        # 使用最后一个有效的收盘价（历史数据）
                                        close_prices = [p for p in quotes['close'] if p is not None]
                                        if close_prices:
                                            price = close_prices[-1]

                            return {'symbol': yahoo_symbol, 'current_price': price,
                                'previous_close': meta.get('previousClose'), 'market_cap': meta.get('marketCap'),
                                'shares_outstanding': meta.get('sharesOutstanding'),
                                'currency': meta.get('currency', 'HKD'), 'exchange': meta.get('exchangeName'),
                                'data_source': 'yahoo', 'target_date': target_date, 'success': True}

                    return {'success': False, 'error': f'HTTP {response.status}'}

        except Exception as e:
            return self._handle_api_error("雅虎财经API", stock_code, e)

    async def get_tencent_stock_data(self, stock_code: str) -> Dict[str, Any]:
        """从腾讯财经获取港股数据"""
        # 腾讯财经港股代码格式 hk00339
        tencent_symbol = f"hk{stock_code.zfill(5)}"

        url = f"{self.tencent_base_url}{tencent_symbol}"

        try:
            async with aiohttp.ClientSession(timeout=self.timeout) as session:
                async with session.get(url) as response:
                    if response.status == 200:
                        text = await response.text()

                        # 腾讯返回格式: v_hk00339="51~香港科技大学~00339~...~价格~...";
                        if f'v_{tencent_symbol}=' in text:
                            # 提取数据部分
                            start = text.find(f'v_{tencent_symbol}="') + len(f'v_{tencent_symbol}="')
                            end = text.find('";', start)
                            data_str = text[start:end]

                            # 按~分割数据
                            data_parts = data_str.split('~')

                            if len(data_parts) > 30:  # 腾讯数据通常有40+个字段
                                return {'symbol': tencent_symbol, 'company_name': data_parts[1],
                                    'stock_code': data_parts[2],
                                    'current_price': float(data_parts[3]) if data_parts[3] else None,
                                    'previous_close': float(data_parts[4]) if data_parts[4] else None,
                                    'change_amount': float(data_parts[31]) if len(data_parts) > 31 and data_parts[
                                        31] else None,
                                    'change_percent': float(data_parts[32]) if len(data_parts) > 32 and data_parts[
                                        32] else None,
                                    'volume': int(float(data_parts[6])) if data_parts[6] and data_parts[6].replace('.',
                                                                                                                   '').isdigit() else None,
                                    'turnover': float(data_parts[37]) if len(data_parts) > 37 and data_parts[
                                        37] else None,
                                    'market_cap': float(data_parts[45]) if len(data_parts) > 45 and data_parts[
                                        45] else None, 'currency': 'HKD', 'data_source': 'tencent', 'success': True,
                                    'raw_data': data_parts[:10]  # 保留前10个字段用于调试
                                }

                    return {'success': False, 'error': f'HTTP {response.status} or parse error'}

        except Exception as e:
            return self._handle_api_error("腾讯财经API", stock_code, e)

    async def get_stock_price_data(self, stock_code: str, prefer_source: str = 'yahoo', target_date: Optional[str] = None) -> Dict[str, Any]:
        """获取股价数据，支持多数据源回退
        
        Args:
            stock_code: 股票代码
            prefer_source: 优先数据源
            target_date: 目标日期 (YYYY-MM-DD格式)，None表示获取当前数据
        """
        result = {'stock_code': stock_code, 'current_price_hkd': None, 'market_cap_hkd': None,
            'shares_outstanding': None, 'data_source': None, 'success': False}

        # 尝试主要数据源
        if prefer_source == 'yahoo':
            yahoo_data = await self.get_yahoo_stock_data(stock_code, target_date)
            if yahoo_data.get('success'):
                result.update({'current_price_hkd': yahoo_data.get('current_price'),
                    'market_cap_hkd': yahoo_data.get('market_cap'),
                    'shares_outstanding': yahoo_data.get('shares_outstanding'), 'data_source': 'yahoo', 
                    'target_date': target_date, 'success': True, 'raw_data': yahoo_data})
                return result

        # 回退到腾讯数据源（注意：腾讯API不支持历史数据，仅用于当前数据回退）
        if not target_date:  # 只有当前数据查询才回退到腾讯
            tencent_data = await self.get_tencent_stock_data(stock_code)
        else:
            tencent_data = {'success': False, 'error': '腾讯API不支持历史数据查询'}
            
        if tencent_data.get('success'):
            # 腾讯的market_cap可能需要计算
            market_cap = tencent_data.get('market_cap')
            if not market_cap and tencent_data.get('current_price'):
                # 如果有当前价格但没有市值，可以尝试估算（需要流通股数据）
                pass
            
            # 腾讯API返回的market_cap单位是亿港币，需要转换为港币
            market_cap_hkd = market_cap * 100000000 if market_cap else None

            result.update({'current_price_hkd': tencent_data.get('current_price'), 'market_cap_hkd': market_cap_hkd,
                'company_name': tencent_data.get('company_name'), 'data_source': 'tencent', 'target_date': target_date,
                'success': True, 'raw_data': tencent_data})
            return result

        # 都失败了
        date_info = f"(日期: {target_date})" if target_date else "(当前数据)"
        result['error'] = f"所有数据源都无法获取 {stock_code} 的数据 {date_info}"
        return result

    async def get_dual_time_stock_data(self, stock_code: str, announcement_date: str, prefer_source: str = 'yahoo') -> Dict[str, Any]:
        """获取双时间基准股价数据（公告日 + 当前）
        
        Args:
            stock_code: 股票代码
            announcement_date: 公告日期 (YYYY-MM-DD格式)
            prefer_source: 优先数据源
            
        Returns:
            包含公告日和当前股价的字典
        """
        result = {
            'stock_code': stock_code,
            'announcement_date': announcement_date,
            'announcement_price_hkd': None,
            'current_price_hkd': None,
            'announcement_market_cap_hkd': None,
            'current_market_cap_hkd': None,
            'price_change_ratio': None,
            'data_sources': {},
            'success': False,
            'errors': []
        }
        
        try:
            # 并发获取公告日和当前股价
            tasks = [
                self.get_stock_price_data(stock_code, prefer_source, announcement_date),
                self.get_stock_price_data(stock_code, prefer_source, None)
            ]
            
            announcement_data, current_data = await asyncio.gather(*tasks, return_exceptions=True)
            
            # 处理公告日数据
            if not isinstance(announcement_data, Exception) and announcement_data.get('success'):
                result['announcement_price_hkd'] = announcement_data.get('current_price_hkd')
                result['announcement_market_cap_hkd'] = announcement_data.get('market_cap_hkd')
                result['data_sources']['announcement'] = announcement_data.get('data_source')
            else:
                error_msg = str(announcement_data) if isinstance(announcement_data, Exception) else announcement_data.get('error', '公告日股价获取失败')
                result['errors'].append(f"公告日股价获取失败: {error_msg}")
            
            # 处理当前数据
            if not isinstance(current_data, Exception) and current_data.get('success'):
                result['current_price_hkd'] = current_data.get('current_price_hkd')
                result['current_market_cap_hkd'] = current_data.get('market_cap_hkd')
                result['data_sources']['current'] = current_data.get('data_source')
            else:
                error_msg = str(current_data) if isinstance(current_data, Exception) else current_data.get('error', '当前股价获取失败')
                result['errors'].append(f"当前股价获取失败: {error_msg}")
            
            # 计算价格变化比例
            if result['announcement_price_hkd'] and result['current_price_hkd']:
                announcement_price = float(result['announcement_price_hkd'])
                current_price = float(result['current_price_hkd'])
                result['price_change_ratio'] = (current_price - announcement_price) / announcement_price
            
            # 判断整体成功状态
            result['success'] = (result['announcement_price_hkd'] is not None or result['current_price_hkd'] is not None)
            
            return result
            
        except Exception as e:
            logger.error(f"双时间股价获取失败 {stock_code}: {e}")
            result['errors'].append(f"执行异常: {str(e)}")
            return result

    async def batch_get_stock_data(self, stock_codes: List[str], prefer_source: str = 'yahoo', target_date: Optional[str] = None) -> Dict[
        str, Dict[str, Any]]:
        """批量获取多只股票数据
        
        Args:
            stock_codes: 股票代码列表
            prefer_source: 优先数据源
            target_date: 目标日期，None表示获取当前数据
        """
        tasks = []
        for stock_code in stock_codes:
            task = self.get_stock_price_data(stock_code, prefer_source, target_date)
            tasks.append(task)

        results = await asyncio.gather(*tasks, return_exceptions=True)

        batch_result = {}
        for i, result in enumerate(results):
            stock_code = stock_codes[i]
            if isinstance(result, Exception):
                batch_result[stock_code] = {'success': False, 'error': str(result)}
            else:
                batch_result[stock_code] = result

        return batch_result

    def calculate_market_cap_hkd(self, current_price_hkd: float, shares_outstanding: int) -> Optional[Decimal]:
        """计算港币市值"""
        if current_price_hkd and shares_outstanding:
            return Decimal(str(current_price_hkd * shares_outstanding))
        return None


async def test_stock_price_apis():
    """测试股价API功能"""
    print("=== 股价API测试开始 ===\n")

    api = StockPriceAPI()
    test_stocks = ['00339', '01765', '00700', '09988']  # 测试不同的港股

    print("1. 测试单只股票数据获取:")
    for stock_code in test_stocks[:2]:  # 先测试2只
        print(f"\n   测试股票 {stock_code}:")

        # 测试雅虎财经
        print("   - 雅虎财经:")
        yahoo_result = await api.get_yahoo_stock_data(stock_code)
        if yahoo_result.get('success'):
            print(f"     ✅ 成功: 价格={yahoo_result.get('current_price')} 市值={yahoo_result.get('market_cap')}")
        else:
            print(f"     ❌ 失败: {yahoo_result.get('error')}")

        # 测试腾讯财经
        print("   - 腾讯财经:")
        tencent_result = await api.get_tencent_stock_data(stock_code)
        if tencent_result.get('success'):
            print(f"     ✅ 成功: 价格={tencent_result.get('current_price')} 公司={tencent_result.get('company_name')}")
        else:
            print(f"     ❌ 失败: {tencent_result.get('error')}")

        # 测试综合获取
        print("   - 综合获取:")
        combined_result = await api.get_stock_price_data(stock_code)
        if combined_result.get('success'):
            print(
                f"     ✅ 成功: 数据源={combined_result.get('data_source')} 价格={combined_result.get('current_price_hkd')}")
        else:
            print(f"     ❌ 失败: {combined_result.get('error')}")

    print(f"\n2. 测试批量获取:")
    batch_results = await api.batch_get_stock_data(test_stocks)

    for stock_code, result in batch_results.items():
        if result.get('success'):
            print(f"   ✅ {stock_code}: 价格={result.get('current_price_hkd')} 来源={result.get('data_source')}")
        else:
            print(f"   ❌ {stock_code}: {result.get('error')}")

    print(f"\n🎉 股价API测试完成")


if __name__ == "__main__":
    asyncio.run(test_stock_price_apis())
