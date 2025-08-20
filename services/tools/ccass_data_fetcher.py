#!/usr/bin/env python3
"""
综合CCASS数据获取服务
整合数据库和股价API，为VectorRecord提供完整的CCASS字段数据
"""

import asyncio
from decimal import Decimal
from typing import Dict, Any, List

from loguru import logger

from .ccass_database import CcassDatabase
from .stock_price_api import StockPriceAPI


class CcassDataFetcher:
    """CCASS数据获取器"""

    def __init__(self):
        self.db = CcassDatabase()
        self.stock_api = StockPriceAPI()
        self.db_connected = False

    async def initialize(self) -> bool:
        """初始化服务连接"""
        try:
            self.db_connected = self.db.connect()
            if not self.db_connected:
                logger.error("CCASS数据库连接失败")
                return False

            logger.info("CCASS数据获取服务初始化成功")
            return True

        except Exception as e:
            logger.error(f"CCASS数据获取服务初始化失败: {e}")
            return False

    def cleanup(self):
        """清理资源"""
        if self.db_connected:
            self.db.disconnect()
            self.db_connected = False

    async def get_ccass_fields_data(self, stock_code: str) -> Dict[str, Any]:
        """
        获取指定股票的完整CCASS字段数据
        
        Args:
            stock_code: 股票代码，如 '00339'
            
        Returns:
            包含三个CCASS字段的字典:
            {
                'market_cap_hkd': Decimal,
                'free_float_ratio': Decimal, 
                'ccass_change_5d': Decimal,
                'data_sources': {...},
                'success': bool
            }
        """
        result = self._init_result_structure(stock_code)

        if not self.db_connected:
            result['errors'].append("数据库未连接")
            return result

        try:
            # 获取各项数据
            await self._fetch_market_cap_data(stock_code, result)
            await self._fetch_ccass_database_data(stock_code, result)

            # 聚合结果
            self._aggregate_final_result(result)
            return result

        except Exception as e:
            logger.error(f"获取CCASS字段数据失败 {stock_code}: {e}")
            result['errors'].append(str(e))
            return result

    def _init_result_structure(self, stock_code: str) -> Dict[str, Any]:
        """初始化结果数据结构"""
        return {'stock_code': stock_code, 'market_cap_hkd': None, 'free_float_ratio': None, 'ccass_change_5d': None,
            'data_sources': {}, 'success': False, 'errors': []}

    async def _fetch_market_cap_data(self, stock_code: str, result: Dict[str, Any]) -> None:
        """获取市值数据并更新结果"""
        market_cap_result = await self._get_market_cap(stock_code)
        if market_cap_result['success']:
            result['market_cap_hkd'] = market_cap_result['market_cap_hkd']
            result['data_sources']['market_cap'] = market_cap_result['data_source']
        else:
            result['errors'].append(f"市值获取失败: {market_cap_result.get('error')}")

    async def _fetch_ccass_database_data(self, stock_code: str, result: Dict[str, Any]) -> None:
        """获取CCASS数据库数据并更新结果"""
        ccass_db_result = await self._get_ccass_database_fields(stock_code)
        if ccass_db_result['success']:
            result['free_float_ratio'] = ccass_db_result.get('free_float_ratio')
            result['ccass_change_5d'] = ccass_db_result.get('ccass_change_5d')
            result['data_sources']['ccass_db'] = 'dailylog'
        else:
            result['errors'].append(f"CCASS数据库字段获取失败: {ccass_db_result.get('error')}")

    def _aggregate_final_result(self, result: Dict[str, Any]) -> None:
        """聚合最终结果状态"""
        result['success'] = (result['market_cap_hkd'] is not None or result['free_float_ratio'] is not None or result[
            'ccass_change_5d'] is not None)

    async def _get_market_cap(self, stock_code: str) -> Dict[str, Any]:
        """从股价API获取市值"""
        try:
            stock_data = await self.stock_api.get_stock_price_data(stock_code)

            if stock_data.get('success') and stock_data.get('market_cap_hkd'):
                return {'success': True, 'market_cap_hkd': Decimal(str(stock_data['market_cap_hkd'])),
                        'data_source': stock_data['data_source']}
            else:
                return {'success': False, 'error': stock_data.get('error', '股价API无市值数据')}

        except Exception as e:
            return {'success': False, 'error': f"股价API调用异常: {e}"}

    async def _get_ccass_database_fields(self, stock_code: str) -> Dict[str, Any]:
        """从CCASS数据库获取自由流通比例和5日变化"""
        try:
            with self.db.connection.cursor() as cursor:
                # 1. 获取issueID
                cursor.execute("SELECT issueID FROM issue WHERE stockCode = %s", (stock_code,))
                issue_result = cursor.fetchone()

                if not issue_result:
                    return {'success': False, 'error': f'未找到股票代码 {stock_code} 的issueID'}

                issue_id = issue_result[0]

                # 2. 查询总发行股本（从issuedshares表）
                cursor.execute("""
                               SELECT outstanding
                               FROM issuedshares
                               WHERE issueID = %s
                               ORDER BY atDate DESC LIMIT 1
                               """, (issue_id,))
                
                outstanding_result = cursor.fetchone()
                outstanding_shares = outstanding_result[0] if outstanding_result else None

                # 3. 查询最近的dailylog数据
                cursor.execute("""
                               SELECT atDate,
                                      CustHldg,
                                      BrokHldg,
                                      (CustHldg + BrokHldg) as total_shares,
                                      intermedHldg,
                                      NCIPhldg,
                                      CIPhldg
                               FROM dailylog
                               WHERE issueID = %s
                               ORDER BY atDate DESC LIMIT 10
                               """, (issue_id,))

                daily_records = cursor.fetchall()

                if not daily_records:
                    return {'success': False, 'error': f'未找到股票 {stock_code} 的dailylog数据'}

                # 4. 计算自由流通比例 (使用最新数据)
                latest_record = daily_records[0]
                cust_hldg = latest_record[1]  # CustHldg
                brok_hldg = latest_record[2]  # BrokHldg  
                free_float_shares = latest_record[3]  # free_float_shares (CustHldg + BrokHldg)

                free_float_ratio = None
                if outstanding_shares and outstanding_shares > 0:
                    # 自由流通比例 = (客户持股 + 经纪持股) / 总发行股本
                    free_float_ratio = Decimal(str((cust_hldg + brok_hldg) / outstanding_shares))
                elif free_float_shares and free_float_shares > 0:
                    # 如果无法获取总发行股本，记录错误但不返回1.0的错误结果
                    logger.warning(f"股票{stock_code}无法获取总发行股本数据，跳过自由流通比例计算")
                    free_float_ratio = None

                # 5. 计算5日变化 (如果有足够数据)
                ccass_change_5d = None
                if len(daily_records) >= 5:
                    latest_total = daily_records[0][3]  # 最新总持股
                    five_days_ago_total = daily_records[4][3]  # 5天前总持股

                    if five_days_ago_total and five_days_ago_total > 0:
                        change_ratio = (latest_total - five_days_ago_total) / five_days_ago_total
                        ccass_change_5d = Decimal(str(change_ratio))

                return {'success': True, 'free_float_ratio': free_float_ratio, 'ccass_change_5d': ccass_change_5d,
                        'total_records': len(daily_records), 'latest_date': daily_records[0][0]}

        except Exception as e:
            logger.error(f"查询CCASS数据库字段失败 {stock_code}: {e}")
            return {'success': False, 'error': str(e)}

    async def batch_get_ccass_data(self, stock_codes: List[str]) -> Dict[str, Dict[str, Any]]:
        """批量获取多只股票的CCASS数据"""
        results = {}

        # 使用并发处理提高效率
        tasks = []
        for stock_code in stock_codes:
            task = self.get_ccass_fields_data(stock_code)
            tasks.append(task)

        batch_results = await asyncio.gather(*tasks, return_exceptions=True)

        for i, result in enumerate(batch_results):
            stock_code = stock_codes[i]
            if isinstance(result, Exception):
                results[stock_code] = {'success': False, 'error': str(result)}
            else:
                results[stock_code] = result

        return results


async def test_ccass_data_fetcher():
    """测试CCASS数据获取服务"""
    print("=== CCASS数据获取服务测试 ===\n")

    fetcher = CcassDataFetcher()

    try:
        # 初始化服务
        print("1. 初始化服务...")
        if not await fetcher.initialize():
            print("   初始化失败")
            return

        # 测试单只股票
        test_stocks = ['00339', '01765']
        print(f"\n2. 测试单只股票数据获取:")

        for stock_code in test_stocks:
            print(f"\n   测试股票 {stock_code}:")
            result = await fetcher.get_ccass_fields_data(stock_code)

            if result['success']:
                print(f"   OK 获取成功")
                print(f"     market_cap_hkd: {result.get('market_cap_hkd')}")
                print(f"     free_float_ratio: {result.get('free_float_ratio')}")
                print(f"     ccass_change_5d: {result.get('ccass_change_5d')}")
                print(f"     数据源: {result.get('data_sources')}")
            else:
                print(f"   NO 获取失败: {result.get('errors')}")

        # 测试批量获取
        print(f"\n3. 测试批量获取:")
        batch_results = await fetcher.batch_get_ccass_data(test_stocks)

        for stock_code, result in batch_results.items():
            success_count = sum(1 for field in ['market_cap_hkd', 'free_float_ratio', 'ccass_change_5d'] if
                                result.get(field) is not None)
            print(f"   {stock_code}: {success_count}/3 字段获取成功")

        print("\n=== CCASS数据获取服务测试完成 ===")

    finally:
        fetcher.cleanup()


if __name__ == "__main__":
    asyncio.run(test_ccass_data_fetcher())
