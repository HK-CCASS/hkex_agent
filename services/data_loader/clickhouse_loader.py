"""
ClickHouse数据加载器
将解析的CSV事件数据加载到ClickHouse数据库
"""

import asyncio
import httpx
import logging
from typing import List, Dict, Any, Optional
from datetime import datetime, date
import json
import time

from config.settings import settings
from .csv_parser import RightsIssueRecord, PlacementRecord, ConsolidationRecord

logger = logging.getLogger(__name__)


class ClickHouseLoader:
    """ClickHouse数据加载器"""
    
    def __init__(self, 
                 host: str = None,
                 port: int = None,
                 database: str = None,
                 user: str = None,
                 password: str = None):
        """
        初始化ClickHouse加载器
        
        Args:
            host: ClickHouse主机
            port: HTTP端口
            database: 数据库名
            user: 用户名
            password: 密码
        """
        self.host = host or "localhost"
        self.port = port or 8124  # HTTP端口
        self.database = database or settings.clickhouse_database
        self.user = user or settings.clickhouse_user
        self.password = password or settings.clickhouse_password
        
        # 构建包含数据库的URL，确保查询在正确的数据库上下文中执行
        self.base_url = f"http://{self.host}:{self.port}/{self.database}"
        
        # HTTP客户端
        self.client = httpx.AsyncClient(timeout=30)
        
        logger.info(f"ClickHouse加载器初始化: {self.host}:{self.port}/{self.database}")
    
    async def execute_query(self, query: str) -> str:
        """
        执行ClickHouse查询
        
        Args:
            query: SQL查询语句
            
        Returns:
            查询结果
        """
        try:
            # 记录查询日志用于调试
            logger.debug(f"执行ClickHouse查询: {query[:100]}...")
            
            response = await self.client.post(
                self.base_url,
                data=query,
                headers={"Content-Type": "text/plain"}
            )
            
            if response.status_code != 200:
                error_msg = f"ClickHouse查询失败: {response.status_code} - {response.text}"
                logger.error(f"查询失败，URL: {self.base_url}")
                logger.error(f"查询语句: {query}")
                raise Exception(error_msg)
            
            return response.text.strip()
            
        except Exception as e:
            logger.error(f"执行ClickHouse查询失败: {e}")
            logger.error(f"数据库URL: {self.base_url}")
            raise
    
    async def test_connection(self) -> bool:
        """测试ClickHouse连接"""
        try:
            result = await self.execute_query("SELECT 1")
            if result == "1":
                logger.info("✅ ClickHouse连接成功")
                return True
            else:
                logger.error("❌ ClickHouse连接测试失败")
                return False
        except Exception as e:
            logger.error(f"❌ ClickHouse连接失败: {e}")
            return False
    
    def format_date(self, date_obj: Optional[date]) -> str:
        """格式化日期为ClickHouse格式"""
        if date_obj is None:
            return "NULL"
        return f"'{date_obj.strftime('%Y-%m-%d')}'"
    
    def format_string(self, text: str) -> str:
        """格式化字符串为ClickHouse格式"""
        if not text:
            return "''"
        # 转义单引号
        escaped = text.replace("'", "\\'")
        return f"'{escaped}'"
    
    def format_decimal(self, value: Optional[float]) -> str:
        """格式化小数为ClickHouse格式"""
        if value is None:
            return "NULL"
        return str(value)
    
    async def load_rights_issue_records(self, records: List[RightsIssueRecord]) -> bool:
        """
        加载供股记录到ClickHouse
        
        Args:
            records: 供股记录列表
            
        Returns:
            是否成功
        """
        try:
            if not records:
                logger.info("没有供股记录需要加载")
                return True
            
            logger.info(f"开始加载 {len(records)} 条供股记录")
            
            # 分批插入，每批50条
            batch_size = 50
            total_inserted = 0
            
            for i in range(0, len(records), batch_size):
                batch = records[i:i + batch_size]
                
                # 构建插入语句
                values = []
                for record in batch:
                    value_parts = [
                        self.format_string(record.stock_code),
                        self.format_string(record.company_name),
                        self.format_date(record.announcement_date),
                        self.format_decimal(record.rights_price),
                        self.format_string(record.rights_price_premium_text),
                        self.format_decimal(record.rights_price_premium),
                        self.format_string(record.rights_ratio),
                        self.format_decimal(record.current_price),
                        self.format_string(record.current_price_premium_text),
                        self.format_decimal(record.current_price_premium),
                        self.format_string(record.stock_adjustment),
                        self.format_string(record.underwriter),
                        self.format_date(record.ex_rights_date),
                        self.format_date(record.rights_trading_start),
                        self.format_date(record.rights_trading_end),
                        self.format_date(record.final_payment_date),
                        self.format_date(record.result_announcement_date),
                        self.format_date(record.allotment_date),
                        self.format_string(record.status)
                    ]
                    values.append(f"({', '.join(value_parts)})")
                
                # 构建完整的INSERT语句
                insert_query = f"""
                INSERT INTO rights_issue (
                    stock_code, company_name, announcement_date,
                    rights_price, rights_price_premium_text, rights_price_premium,
                    rights_ratio, current_price, current_price_premium_text, current_price_premium,
                    stock_adjustment, underwriter,
                    ex_rights_date, rights_trading_start, rights_trading_end,
                    final_payment_date, result_announcement_date, allotment_date,
                    status
                ) VALUES {', '.join(values)}
                """
                
                # 执行插入
                await self.execute_query(insert_query)
                total_inserted += len(batch)
                logger.info(f"✅ 已插入供股记录: {total_inserted}/{len(records)}")
            
            logger.info(f"✅ 成功加载 {total_inserted} 条供股记录")
            return True
            
        except Exception as e:
            logger.error(f"❌ 加载供股记录失败: {e}")
            return False
    
    async def load_placement_records(self, records: List[PlacementRecord]) -> bool:
        """
        加载配股记录到ClickHouse
        
        Args:
            records: 配股记录列表
            
        Returns:
            是否成功
        """
        try:
            if not records:
                logger.info("没有配股记录需要加载")
                return True
            
            logger.info(f"开始加载 {len(records)} 条配股记录")
            
            # 分批插入，每批50条
            batch_size = 50
            total_inserted = 0
            
            for i in range(0, len(records), batch_size):
                batch = records[i:i + batch_size]
                
                # 构建插入语句
                values = []
                for record in batch:
                    value_parts = [
                        self.format_string(record.stock_code),
                        self.format_string(record.company_name),
                        self.format_date(record.announcement_date),
                        self.format_decimal(record.placement_price),
                        self.format_string(record.placement_price_premium_text),
                        self.format_decimal(record.placement_price_premium),
                        self.format_decimal(record.new_shares_ratio),
                        self.format_decimal(record.current_price),
                        self.format_string(record.current_price_premium_text),
                        self.format_decimal(record.current_price_premium),
                        self.format_string(record.placement_agent),
                        self.format_string(record.authorization_method),
                        self.format_string(record.placement_method),
                        self.format_date(record.completion_date),
                        self.format_string(record.status)
                    ]
                    values.append(f"({', '.join(value_parts)})")
                
                # 构建完整的INSERT语句
                insert_query = f"""
                INSERT INTO placement (
                    stock_code, company_name, announcement_date,
                    placement_price, placement_price_premium_text, placement_price_premium,
                    new_shares_ratio, current_price, current_price_premium_text, current_price_premium,
                    placement_agent, authorization_method, placement_method,
                    completion_date, status
                ) VALUES {', '.join(values)}
                """
                
                # 执行插入
                await self.execute_query(insert_query)
                total_inserted += len(batch)
                logger.info(f"✅ 已插入配股记录: {total_inserted}/{len(records)}")
            
            logger.info(f"✅ 成功加载 {total_inserted} 条配股记录")
            return True
            
        except Exception as e:
            logger.error(f"❌ 加载配股记录失败: {e}")
            return False
    
    async def load_consolidation_records(self, records: List[ConsolidationRecord]) -> bool:
        """
        加载合股记录到ClickHouse
        
        Args:
            records: 合股记录列表
            
        Returns:
            是否成功
        """
        try:
            if not records:
                logger.info("没有合股记录需要加载")
                return True
            
            logger.info(f"开始加载 {len(records)} 条合股记录")
            
            # 分批插入，每批20条（合股记录较少）
            batch_size = 20
            total_inserted = 0
            
            for i in range(0, len(records), batch_size):
                batch = records[i:i + batch_size]
                
                # 构建插入语句
                values = []
                for record in batch:
                    value_parts = [
                        self.format_string(record.stock_code),
                        self.format_string(record.company_name),
                        self.format_date(record.announcement_date),
                        self.format_string(record.temporary_counter),
                        self.format_string(record.consolidation_ratio),
                        self.format_date(record.effective_date),
                        self.format_string(record.other_corporate_actions),
                        self.format_string(record.status)
                    ]
                    values.append(f"({', '.join(value_parts)})")
                
                # 构建完整的INSERT语句
                insert_query = f"""
                INSERT INTO consolidation (
                    stock_code, company_name, announcement_date,
                    temporary_counter, consolidation_ratio, effective_date,
                    other_corporate_actions, status
                ) VALUES {', '.join(values)}
                """
                
                # 执行插入
                await self.execute_query(insert_query)
                total_inserted += len(batch)
                logger.info(f"✅ 已插入合股记录: {total_inserted}/{len(records)}")
            
            logger.info(f"✅ 成功加载 {total_inserted} 条合股记录")
            return True
            
        except Exception as e:
            logger.error(f"❌ 加载合股记录失败: {e}")
            return False
    
    async def get_table_count(self, table_name: str) -> int:
        """获取表的记录数"""
        try:
            result = await self.execute_query(f"SELECT count() FROM {table_name}")
            return int(result)
        except Exception as e:
            logger.error(f"获取表 {table_name} 记录数失败: {e}")
            return 0
    
    async def clear_table(self, table_name: str) -> bool:
        """清空表数据"""
        try:
            await self.execute_query(f"TRUNCATE TABLE {table_name}")
            logger.info(f"✅ 已清空表 {table_name}")
            return True
        except Exception as e:
            logger.error(f"❌ 清空表 {table_name} 失败: {e}")
            return False
    
    async def load_all_events(self, 
                            events_data: Dict[str, List],
                            clear_existing: bool = False) -> Dict[str, Any]:
        """
        加载所有事件数据
        
        Args:
            events_data: 包含所有事件数据的字典
            clear_existing: 是否清空现有数据
            
        Returns:
            加载结果统计
        """
        start_time = time.time()
        
        results = {
            "success": True,
            "tables_loaded": 0,
            "total_records": 0,
            "rights_issue_count": 0,
            "placement_count": 0,
            "consolidation_count": 0,
            "errors": [],
            "loading_time": 0
        }
        
        try:
            logger.info("🚀 开始加载事件数据到ClickHouse")
            
            # 测试连接
            if not await self.test_connection():
                results["success"] = False
                results["errors"].append("ClickHouse连接失败")
                return results
            
            # 获取加载前的记录数
            tables = ["rights_issue", "placement", "consolidation"]
            initial_counts = {}
            
            for table in tables:
                initial_counts[table] = await self.get_table_count(table)
                logger.info(f"表 {table} 当前记录数: {initial_counts[table]}")
            
            # 清空现有数据（如果需要）
            if clear_existing:
                logger.info("🗑️ 清空现有数据...")
                for table in tables:
                    await self.clear_table(table)
            
            # 加载供股数据
            if events_data.get('rights_issue'):
                success = await self.load_rights_issue_records(events_data['rights_issue'])
                if success:
                    results["tables_loaded"] += 1
                    results["rights_issue_count"] = len(events_data['rights_issue'])
                else:
                    results["errors"].append("供股数据加载失败")
            
            # 加载配股数据
            if events_data.get('placement'):
                success = await self.load_placement_records(events_data['placement'])
                if success:
                    results["tables_loaded"] += 1
                    results["placement_count"] = len(events_data['placement'])
                else:
                    results["errors"].append("配股数据加载失败")
            
            # 加载合股数据
            if events_data.get('consolidation'):
                success = await self.load_consolidation_records(events_data['consolidation'])
                if success:
                    results["tables_loaded"] += 1
                    results["consolidation_count"] = len(events_data['consolidation'])
                else:
                    results["errors"].append("合股数据加载失败")
            
            # 统计总记录数
            results["total_records"] = (
                results["rights_issue_count"] + 
                results["placement_count"] + 
                results["consolidation_count"]
            )
            
            # 获取加载后的记录数
            final_counts = {}
            for table in tables:
                final_counts[table] = await self.get_table_count(table)
                logger.info(f"表 {table} 最终记录数: {final_counts[table]} (增加: {final_counts[table] - initial_counts[table]})")
            
            results["loading_time"] = time.time() - start_time
            
            if results["errors"]:
                results["success"] = False
                logger.error(f"数据加载完成，但有错误: {results['errors']}")
            else:
                logger.info(f"✅ 事件数据加载成功!")
                logger.info(f"  加载表数: {results['tables_loaded']}")
                logger.info(f"  总记录数: {results['total_records']}")
                logger.info(f"  耗时: {results['loading_time']:.2f}秒")
            
            return results
            
        except Exception as e:
            logger.error(f"❌ 加载事件数据失败: {e}")
            results["success"] = False
            results["errors"].append(str(e))
            results["loading_time"] = time.time() - start_time
            return results
    
    async def close(self):
        """关闭连接"""
        await self.client.aclose()
        logger.info("ClickHouse加载器连接已关闭")
