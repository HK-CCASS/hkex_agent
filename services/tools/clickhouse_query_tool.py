"""
ClickHouse查询工具
为Agent提供结构化的数据查询接口
"""

import logging
import asyncio
import httpx
from typing import Dict, List, Any, Optional, Union
from datetime import datetime, date
from dataclasses import dataclass
import json

from config.settings import settings

logger = logging.getLogger(__name__)


@dataclass
class QueryResult:
    """查询结果数据类"""
    success: bool
    data: List[Dict[str, Any]]
    total_rows: int
    execution_time: float
    error: Optional[str] = None
    query: Optional[str] = None


class ClickHouseQueryTool:
    """
    ClickHouse查询工具
    
    提供高级查询接口，支持：
    1. 结构化数据查询
    2. 聚合分析
    3. 时间序列分析
    4. 对比分析
    """
    
    def __init__(self, 
                 host: str = None,
                 port: int = None,
                 database: str = None):
        """
        初始化查询工具
        
        Args:
            host: ClickHouse主机
            port: HTTP端口  
            database: 数据库名
        """
        self.host = host or settings.clickhouse_host
        self.port = port or settings.clickhouse_port
        self.database = database or settings.clickhouse_database
        self.user = settings.clickhouse_user
        self.password = settings.clickhouse_password
        
        self.base_url = f"http://{self.host}:{self.port}"
        self.client = httpx.AsyncClient(timeout=30)
        
        logger.info(f"ClickHouse查询工具初始化: {self.host}:{self.port}/{self.database}")
    
    async def execute_query(self, query: str, params: dict = None) -> QueryResult:
        """
        执行查询
        
        Args:
            query: SQL查询语句（支持%(param_name)s占位符）
            params: 查询参数字典
            
        Returns:
            查询结果
        """
        start_time = asyncio.get_event_loop().time()
        
        try:
            # 参数化查询处理
            if params:
                # 简单的参数替换（注意：这是简化实现，生产环境需要更严格的SQL注入防护）
                formatted_query = query
                for key, value in params.items():
                    placeholder = f"%({key})s"
                    if isinstance(value, str):
                        # 字符串值需要加引号并转义
                        escaped_value = value.replace("'", "''")
                        formatted_query = formatted_query.replace(placeholder, f"'{escaped_value}'")
                    elif hasattr(value, 'strftime'):
                        # DateTime对象，格式化为ClickHouse支持的格式
                        formatted_value = value.strftime('%Y-%m-%d %H:%M:%S')
                        formatted_query = formatted_query.replace(placeholder, f"'{formatted_value}'")
                    elif isinstance(value, (int, float)):
                        formatted_query = formatted_query.replace(placeholder, str(value))
                    elif value is None:
                        formatted_query = formatted_query.replace(placeholder, "NULL")
                    elif isinstance(value, (list, tuple)):
                        # 处理数组类型
                        if all(isinstance(v, str) for v in value):
                            array_str = "[" + ",".join(f"'{v}'" for v in value) + "]"
                        else:
                            array_str = "[" + ",".join(str(v) for v in value) + "]"
                        formatted_query = formatted_query.replace(placeholder, array_str)
                    else:
                        # 其他类型转换为字符串
                        formatted_query = formatted_query.replace(placeholder, f"'{str(value)}'")
            else:
                formatted_query = query.strip()
            
            # 对于查询语句自动添加FORMAT JSON，但INSERT/UPDATE/DELETE语句不需要
            query_upper = formatted_query.upper().strip()
            is_select_query = query_upper.startswith('SELECT') or query_upper.startswith('SHOW') or query_upper.startswith('DESCRIBE')
            
            if is_select_query and not query_upper.endswith(('FORMAT JSON', 'FORMAT JSONLINES', 'FORMAT TSVORAW')):
                formatted_query += ' FORMAT JSON'
            
            response = await self.client.post(
                self.base_url,
                data=formatted_query,
                headers={"Content-Type": "text/plain"},
                auth=(self.user, self.password)
            )
            
            execution_time = asyncio.get_event_loop().time() - start_time
            
            if response.status_code != 200:
                return QueryResult(
                    success=False,
                    data=[],
                    total_rows=0,
                    execution_time=execution_time,
                    error=f"HTTP {response.status_code}: {response.text}",
                    query=query
                )
            
            # 解析结果
            result_text = response.text.strip()
            if not result_text:
                return QueryResult(
                    success=True,
                    data=[],
                    total_rows=0,
                    execution_time=execution_time,
                    query=query
                )
            
            # 尝试解析为JSON格式
            try:
                data = json.loads(result_text)
                if isinstance(data, list):
                    return QueryResult(
                        success=True,
                        data=data,
                        total_rows=len(data),
                        execution_time=execution_time,
                        query=query
                    )
                elif isinstance(data, dict):
                    # ClickHouse FORMAT JSON返回的结构: {"meta": [...], "data": [...], "rows": N}
                    if "data" in data and isinstance(data["data"], list):
                        return QueryResult(
                            success=True,
                            data=data["data"],
                            total_rows=data.get("rows", len(data["data"])),
                            execution_time=execution_time,
                            query=query
                        )
                    else:
                        # 单行结果，如统计查询
                        return QueryResult(
                            success=True,
                            data=[data],
                            total_rows=1,
                            execution_time=execution_time,
                            query=query
                        )
                else:
                    # 单个值，如COUNT(*)查询
                    return QueryResult(
                        success=True,
                        data=[{"value": data}],
                        total_rows=1,
                        execution_time=execution_time,
                        query=query
                    )
            except json.JSONDecodeError:
                # 解析为文本行
                lines = result_text.split('\n')
                clean_lines = [line.strip() for line in lines if line.strip()]
                
                if len(clean_lines) == 1 and clean_lines[0].isdigit():
                    # 单个数字结果
                    data = [{"count": int(clean_lines[0])}]
                else:
                    # 多行文本结果
                    data = [{"result": line} for line in clean_lines]
                
                return QueryResult(
                    success=True,
                    data=data,
                    total_rows=len(data),
                    execution_time=execution_time,
                    query=query
                )
                
        except Exception as e:
            execution_time = asyncio.get_event_loop().time() - start_time
            logger.error(f"查询执行失败: {e}")
            return QueryResult(
                success=False,
                data=[],
                total_rows=0,
                execution_time=execution_time,
                error=str(e),
                query=query
            )
    
    async def get_rights_issue_events(self,
                                    stock_code: Optional[str] = None,
                                    date_from: Optional[date] = None,
                                    date_to: Optional[date] = None,
                                    status: Optional[str] = None,
                                    limit: int = 100) -> QueryResult:
        """
        查询供股事件
        
        Args:
            stock_code: 股票代码
            date_from: 开始日期
            date_to: 结束日期
            status: 状态筛选
            limit: 结果限制
            
        Returns:
            供股事件查询结果
        """
        conditions = []
        
        if stock_code:
            conditions.append(f"stock_code = '{stock_code}'")
        if date_from:
            conditions.append(f"announcement_date >= '{date_from}'")
        if date_to:
            conditions.append(f"announcement_date <= '{date_to}'")
        if status:
            conditions.append(f"status = '{status}'")
        
        where_clause = " WHERE " + " AND ".join(conditions) if conditions else ""
        
        query = f"""
        SELECT 
            stock_code,
            company_name,
            announcement_date,
            rights_price,
            rights_ratio,
            current_price,
            ex_rights_date,
            status
        FROM {self.database}.rights_issue
        {where_clause}
        ORDER BY announcement_date DESC
        LIMIT {limit}
        FORMAT JSON
        """
        
        return await self.execute_query(query)
    
    async def get_placement_events(self,
                                 stock_code: Optional[str] = None,
                                 date_from: Optional[date] = None,
                                 date_to: Optional[date] = None,
                                 limit: int = 100) -> QueryResult:
        """
        查询配股事件
        
        Args:
            stock_code: 股票代码
            date_from: 开始日期
            date_to: 结束日期
            limit: 结果限制
            
        Returns:
            配股事件查询结果
        """
        conditions = []
        
        if stock_code:
            conditions.append(f"stock_code = '{stock_code}'")
        if date_from:
            conditions.append(f"announcement_date >= '{date_from}'")
        if date_to:
            conditions.append(f"announcement_date <= '{date_to}'")
        
        where_clause = " WHERE " + " AND ".join(conditions) if conditions else ""
        
        query = f"""
        SELECT 
            stock_code,
            company_name,
            announcement_date,
            placement_price,
            new_shares_ratio,
            current_price,
            placement_agent,
            completion_date,
            status
        FROM {self.database}.placement
        {where_clause}
        ORDER BY announcement_date DESC
        LIMIT {limit}
        FORMAT JSON
        """
        
        return await self.execute_query(query)
    
    async def get_consolidation_events(self,
                                     stock_code: Optional[str] = None,
                                     date_from: Optional[date] = None,
                                     date_to: Optional[date] = None,
                                     limit: int = 100) -> QueryResult:
        """
        查询合股事件
        
        Args:
            stock_code: 股票代码
            date_from: 开始日期
            date_to: 结束日期
            limit: 结果限制
            
        Returns:
            合股事件查询结果
        """
        conditions = []
        
        if stock_code:
            conditions.append(f"stock_code = '{stock_code}'")
        if date_from:
            conditions.append(f"announcement_date >= '{date_from}'")
        if date_to:
            conditions.append(f"announcement_date <= '{date_to}'")
        
        where_clause = " WHERE " + " AND ".join(conditions) if conditions else ""
        
        query = f"""
        SELECT 
            stock_code,
            company_name,
            announcement_date,
            consolidation_ratio,
            effective_date,
            other_corporate_actions,
            status
        FROM {self.database}.consolidation
        {where_clause}
        ORDER BY announcement_date DESC
        LIMIT {limit}
        FORMAT JSON
        """
        
        return await self.execute_query(query)
    
    async def get_company_events_summary(self, stock_code: str) -> QueryResult:
        """
        获取公司事件摘要
        
        Args:
            stock_code: 股票代码
            
        Returns:
            公司事件摘要
        """
        query = f"""
        SELECT 
            'rights_issue' as event_type,
            count() as total_events,
            min(announcement_date) as earliest_date,
            max(announcement_date) as latest_date
        FROM {self.database}.rights_issue 
        WHERE stock_code = '{stock_code}'
        
        UNION ALL
        
        SELECT 
            'placement' as event_type,
            count() as total_events,
            min(announcement_date) as earliest_date,
            max(announcement_date) as latest_date
        FROM {self.database}.placement 
        WHERE stock_code = '{stock_code}'
        
        UNION ALL
        
        SELECT 
            'consolidation' as event_type,
            count() as total_events,
            min(announcement_date) as earliest_date,
            max(announcement_date) as latest_date
        FROM {self.database}.consolidation 
        WHERE stock_code = '{stock_code}'
        
        FORMAT JSON
        """
        
        return await self.execute_query(query)
    
    async def get_market_trend_analysis(self,
                                      event_type: str = "rights_issue",
                                      months_back: int = 12) -> QueryResult:
        """
        获取市场趋势分析
        
        Args:
            event_type: 事件类型
            months_back: 回看月数
            
        Returns:
            市场趋势数据
        """
        start_date = datetime.now().date().replace(day=1)
        
        if event_type == "rights_issue":
            table = "rights_issue"
            price_field = "rights_price"
        elif event_type == "placement":
            table = "placement"
            price_field = "placement_price"
        else:
            table = "consolidation"
            price_field = "NULL"
        
        query = f"""
        SELECT 
            toYYYYMM(announcement_date) as month_key,
            count() as event_count,
            count(DISTINCT stock_code) as unique_companies,
            avg({price_field}) as avg_price,
            median({price_field}) as median_price
        FROM {self.database}.{table}
        WHERE announcement_date >= subtractMonths(today(), {months_back})
        GROUP BY month_key
        ORDER BY month_key DESC
        FORMAT JSON
        """
        
        return await self.execute_query(query)
    
    async def get_price_discount_analysis(self, 
                                        stock_codes: Optional[List[str]] = None,
                                        months_back: int = 12) -> QueryResult:
        """
        获取价格折让分析
        
        Args:
            stock_codes: 股票代码列表
            months_back: 回看月数
            
        Returns:
            价格折让分析结果
        """
        stock_filter = ""
        if stock_codes:
            stock_list = "','".join(stock_codes)
            stock_filter = f"AND stock_code IN ('{stock_list}')"
        
        query = f"""
        SELECT 
            stock_code,
            company_name,
            announcement_date,
            rights_price,
            current_price,
            round((current_price - rights_price) / current_price * 100, 2) as discount_rate,
            CASE 
                WHEN (current_price - rights_price) / current_price * 100 <= 10 THEN 'Low Discount'
                WHEN (current_price - rights_price) / current_price * 100 <= 20 THEN 'Medium Discount'
                ELSE 'High Discount'
            END as discount_category
        FROM {self.database}.rights_issue
        WHERE announcement_date >= subtractMonths(today(), {months_back})
        AND rights_price > 0 
        AND current_price > 0
        {stock_filter}
        ORDER BY discount_rate DESC
        FORMAT JSON
        """
        
        return await self.execute_query(query)
    
    async def get_industry_comparison(self, 
                                    stock_code: str,
                                    event_type: str = "rights_issue") -> QueryResult:
        """
        获取行业对比数据
        
        Args:
            stock_code: 目标股票代码
            event_type: 事件类型
            
        Returns:
            行业对比结果
        """
        # 注意：这个查询需要行业分类数据，目前简化为近期同类事件对比
        if event_type == "rights_issue":
            table = "rights_issue"
        elif event_type == "placement":
            table = "placement"
        else:
            table = "consolidation"
        
        query = f"""
        WITH target_company AS (
            SELECT company_name 
            FROM {self.database}.{table} 
            WHERE stock_code = '{stock_code}' 
            LIMIT 1
        )
        SELECT 
            stock_code,
            company_name,
            announcement_date,
            CASE 
                WHEN stock_code = '{stock_code}' THEN 'Target Company'
                ELSE 'Peer Company'
            END as comparison_type
        FROM {self.database}.{table}
        WHERE announcement_date >= subtractMonths(today(), 24)
        ORDER BY announcement_date DESC
        LIMIT 50
        FORMAT JSON
        """
        
        return await self.execute_query(query)
    
    async def get_statistical_summary(self, table_name: str) -> QueryResult:
        """
        获取表的统计摘要
        
        Args:
            table_name: 表名
            
        Returns:
            统计摘要
        """
        query = f"""
        SELECT 
            count() as total_records,
            count(DISTINCT stock_code) as unique_companies,
            min(announcement_date) as earliest_date,
            max(announcement_date) as latest_date,
            round(avg(CASE 
                WHEN announcement_date >= subtractMonths(today(), 12) THEN 1 
                ELSE 0 
            END) * count(), 0) as records_last_12_months
        FROM {self.database}.{table_name}
        FORMAT JSON
        """
        
        return await self.execute_query(query)
    
    async def close(self):
        """关闭连接"""
        await self.client.aclose()
        logger.info("ClickHouse查询工具连接已关闭")
