#!/usr/bin/env python3
"""
CCASS数据库连接和数据获取模块
分析dailylog和issue表结构，获取CCASS相关字段数据
"""

from typing import Dict, List, Any

import pymysql
from loguru import logger

from config.settings import Settings


class CcassDatabase:
    """CCASS数据库访问类"""

    def __init__(self):
        """初始化CCASS数据库配置"""
        self.settings = Settings()
        self.config = {
            'host': self.settings.ccass_host,
            'port': self.settings.ccass_port,
            'user': self.settings.ccass_user,
            'password': self.settings.ccass_password,
            'database': self.settings.ccass_database,
            'charset': self.settings.ccass_charset
        }
        self.connection = None

    def connect(self) -> bool:
        """连接到CCASS数据库"""
        try:
            self.connection = pymysql.connect(**self.config)
            logger.info("成功连接到CCASS数据库")
            return True
        except Exception as e:
            logger.error(f"连接CCASS数据库失败: {e}")
            return False

    def disconnect(self):
        """断开数据库连接"""
        if self.connection:
            self.connection.close()
            self.connection = None
            logger.info("已断开CCASS数据库连接")

    def analyze_table_structure(self, table_name: str) -> Dict[str, Any]:
        """分析表结构"""
        if not self.connection:
            return {"error": "数据库未连接"}

        try:
            with self.connection.cursor(pymysql.cursors.DictCursor) as cursor:
                # 获取表结构
                cursor.execute(f"DESCRIBE {table_name}")
                columns = cursor.fetchall()

                # 获取表记录数
                cursor.execute(f"SELECT COUNT(*) as count FROM {table_name}")
                count_result = cursor.fetchone()

                # 获取样本数据
                cursor.execute(f"SELECT * FROM {table_name} LIMIT 5")
                sample_data = cursor.fetchall()

                return {"table_name": table_name, "columns": columns, "record_count": count_result['count'],
                    "sample_data": sample_data}

        except Exception as e:
            logger.error(f"分析表结构失败 {table_name}: {e}")
            return {"error": str(e)}

    def get_available_tables(self) -> List[str]:
        """获取数据库中的所有表"""
        if not self.connection:
            return []

        try:
            with self.connection.cursor() as cursor:
                cursor.execute("SHOW TABLES")
                tables = [row[0] for row in cursor.fetchall()]
                return tables
        except Exception as e:
            logger.error(f"获取表列表失败: {e}")
            return []

    def analyze_stock_code_columns(self, table_name: str) -> List[Dict[str, Any]]:
        """分析表中可能包含股票代码的字段"""
        if not self.connection:
            return []

        try:
            with self.connection.cursor(pymysql.cursors.DictCursor) as cursor:
                # 查找可能的股票代码字段
                cursor.execute(f"DESCRIBE {table_name}")
                columns = cursor.fetchall()

                potential_stock_columns = []
                for col in columns:
                    col_name = col['Field'].lower()
                    if any(keyword in col_name for keyword in ['stock', 'code', '代码', '代號', 'symbol']):
                        # 获取该字段的样本数据
                        cursor.execute(f"SELECT DISTINCT {col['Field']} FROM {table_name} LIMIT 10")
                        samples = [row[col['Field']] for row in cursor.fetchall()]

                        potential_stock_columns.append(
                            {'column_name': col['Field'], 'data_type': col['Type'], 'samples': samples})

                return potential_stock_columns

        except Exception as e:
            logger.error(f"分析股票代码字段失败 {table_name}: {e}")
            return []

    def search_ccass_fields_data(self, stock_code: str) -> Dict[str, Any]:
        """搜索指定股票的CCASS相关数据"""
        if not self.connection:
            return {"error": "数据库未连接"}

        result = {"stock_code": stock_code, "market_cap_hkd": None, "free_float_ratio": None, "ccass_change_5d": None,
            "data_sources": {}}

        try:
            with self.connection.cursor(pymysql.cursors.DictCursor) as cursor:
                # 搜索dailylog表中的相关数据
                tables_to_search = ['dailylog', 'issue']

                for table in tables_to_search:
                    # 检查表是否存在
                    cursor.execute("SHOW TABLES LIKE %s", (table,))
                    if not cursor.fetchone():
                        continue

                    # 获取表结构
                    cursor.execute(f"DESCRIBE {table}")
                    columns = [row['Field'] for row in cursor.fetchall()]

                    # 寻找可能包含股票代码的字段
                    stock_columns = [col for col in columns if
                                     any(keyword in col.lower() for keyword in ['stock', 'code', '代码', 'symbol'])]

                    if stock_columns:
                        stock_col = stock_columns[0]  # 使用第一个匹配的字段

                        # 查询该股票的数据
                        query = f"SELECT * FROM {table} WHERE {stock_col} = %s LIMIT 5"
                        cursor.execute(query, (stock_code,))
                        records = cursor.fetchall()

                        result["data_sources"][table] = {"stock_column": stock_col, "records": records,
                            "columns": columns}

                        # 尝试从记录中提取CCASS相关字段
                        if records:
                            latest_record = records[0]

                            # 寻找可能的字段映射
                            for col_name, value in latest_record.items():
                                col_lower = col_name.lower()

                                # 市值相关
                                if any(keyword in col_lower for keyword in
                                       ['market_cap', 'market_value', '市值', '总市值']):
                                    result["market_cap_hkd"] = value

                                # 自由流通比例相关
                                elif any(keyword in col_lower for keyword in
                                         ['free_float', 'float_ratio', '自由流通', '流通比例']):
                                    result["free_float_ratio"] = value

                                # CCASS变化相关
                                elif any(keyword in col_lower for keyword in ['ccass', 'change', '变化', '集中度']):
                                    result["ccass_change_5d"] = value

                return result

        except Exception as e:
            logger.error(f"搜索CCASS数据失败: {e}")
            result["error"] = str(e)
            return result


async def analyze_ccass_database():
    """分析CCASS数据库结构和数据"""
    print("=== CCASS数据库分析开始 ===\n")

    db = CcassDatabase()

    # 1. 尝试连接数据库
    print("1. 尝试连接CCASS数据库...")
    if not db.connect():
        print("❌ 无法连接到数据库，请检查配置和网络")
        return False

    try:
        # 2. 获取所有表
        print("\n2. 获取数据库表列表:")
        tables = db.get_available_tables()
        if not tables:
            print("❌ 未找到任何表")
            return False

        print(f"   找到 {len(tables)} 个表:")
        for i, table in enumerate(tables):
            print(f"   {i + 1}. {table}")

        # 3. 分析关键表结构
        key_tables = ['dailylog', 'issue']
        for table in key_tables:
            if table in tables:
                print(f"\n3. 分析 {table} 表结构:")
                structure = db.analyze_table_structure(table)

                if "error" in structure:
                    print(f"   ❌ {structure['error']}")
                    continue

                print(f"   记录数: {structure['record_count']}")
                print(f"   字段数: {len(structure['columns'])}")
                print("   字段列表:")
                for col in structure['columns']:
                    print(f"     - {col['Field']} ({col['Type']}) {'NOT NULL' if col['Null'] == 'NO' else 'NULL'}")

                # 分析股票代码相关字段
                print(f"\n   {table} 表中可能的股票代码字段:")
                stock_columns = db.analyze_stock_code_columns(table)
                if stock_columns:
                    for stock_col in stock_columns:
                        print(f"     - {stock_col['column_name']} ({stock_col['data_type']})")
                        print(f"       样本数据: {stock_col['samples'][:5]}")
                else:
                    print("     未找到明显的股票代码字段")

                # 显示样本数据
                if structure['sample_data']:
                    print(f"\n   {table} 样本数据 (前3条):")
                    for i, record in enumerate(structure['sample_data'][:3]):
                        print(f"     记录 {i + 1}: {dict(list(record.items())[:5])}{'...' if len(record) > 5 else ''}")
            else:
                print(f"\n❌ 表 {table} 不存在")

        # 4. 搜索测试股票的数据
        test_stock_codes = ['00339', '01765']
        print(f"\n4. 搜索测试股票数据:")

        for stock_code in test_stock_codes:
            print(f"\n   搜索股票 {stock_code}:")
            ccass_data = db.search_ccass_fields_data(stock_code)

            if "error" in ccass_data:
                print(f"   Error: {ccass_data['error']}")
                continue

            print(f"   找到数据源: {list(ccass_data['data_sources'].keys())}")

            # 显示找到的CCASS字段值
            ccass_fields = ['market_cap_hkd', 'free_float_ratio', 'ccass_change_5d']
            for field in ccass_fields:
                value = ccass_data.get(field)
                status = "OK" if value is not None else "NO"
                print(f"   {status} {field}: {value}")

            # 显示数据来源详情
            for table_name, table_data in ccass_data['data_sources'].items():
                if table_data['records']:
                    print(f"   {table_name}表找到 {len(table_data['records'])} 条记录")

        print(f"\n🎉 CCASS数据库分析完成")
        return True

    finally:
        db.disconnect()


if __name__ == "__main__":
    import asyncio

    asyncio.run(analyze_ccass_database())
