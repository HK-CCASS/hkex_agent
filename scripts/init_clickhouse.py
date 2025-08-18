"""
初始化ClickHouse数据库表结构
"""

import glob
import os
import sys
from pathlib import Path
import httpx
import asyncio
import logging

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# ClickHouse HTTP接口配置
CLICKHOUSE_HOST = "localhost"
CLICKHOUSE_PORT = 8124
CLICKHOUSE_USER = "root"
CLICKHOUSE_PASSWORD = "123456"
CLICKHOUSE_URL = f"http://{CLICKHOUSE_HOST}:{CLICKHOUSE_PORT}"

async def execute_sql_file(file_path: Path) -> bool:
    """执行SQL文件"""
    try:
        logger.info(f"执行SQL文件: {file_path.name}")
        
        # 读取SQL文件
        with open(file_path, 'r', encoding='utf-8') as f:
            sql_content = f.read()
        
        # 分割SQL语句（按分号分割）
        sql_statements = [stmt.strip() for stmt in sql_content.split(';') if stmt.strip()]
        
        async with httpx.AsyncClient() as client:
            for i, sql in enumerate(sql_statements):
                if not sql:
                    continue
                
                try:
                    logger.debug(f"执行语句 {i+1}/{len(sql_statements)}: {sql[:100]}...")
                    
                    response = await client.post(
                        CLICKHOUSE_URL,
                        data=sql,
                        headers={"Content-Type": "text/plain"},
                        auth=(CLICKHOUSE_USER, CLICKHOUSE_PASSWORD),
                        timeout=30
                    )
                    
                    if response.status_code != 200:
                        logger.error(f"SQL执行失败: {response.text}")
                        return False
                        
                except Exception as e:
                    logger.error(f"执行SQL语句失败: {e}")
                    return False
        
        logger.info(f"✅ {file_path.name} 执行成功")
        return True
        
    except Exception as e:
        logger.error(f"❌ 执行 {file_path.name} 失败: {e}")
        return False

async def check_clickhouse_connection() -> bool:
    """检查ClickHouse连接"""
    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(f"{CLICKHOUSE_URL}/ping", timeout=10)
            if response.status_code == 200:
                logger.info("✅ ClickHouse连接成功")
                return True
            else:
                logger.error(f"ClickHouse连接失败: {response.status_code}")
                return False
    except Exception as e:
        logger.error(f"ClickHouse连接失败: {e}")
        return False

async def get_database_info():
    """获取数据库信息"""
    try:
        async with httpx.AsyncClient() as client:
            # 获取数据库列表
            response = await client.post(
                CLICKHOUSE_URL,
                data="SHOW DATABASES",
                headers={"Content-Type": "text/plain"}
            )
            
            if response.status_code == 200:
                databases = response.text.strip().split('\n')
                logger.info(f"现有数据库: {databases}")
                
                # 如果hkex_analysis数据库存在，显示表信息
                if 'hkex_analysis' in databases:
                    response = await client.post(
                        CLICKHOUSE_URL,
                        data="SHOW TABLES FROM hkex_analysis",
                        headers={"Content-Type": "text/plain"}
                    )
                    
                    if response.status_code == 200:
                        tables = response.text.strip().split('\n') if response.text.strip() else []
                        logger.info(f"hkex_analysis数据库中的表: {tables}")
                        return tables
                    
    except Exception as e:
        logger.error(f"获取数据库信息失败: {e}")
    
    return []

async def init_clickhouse_schema():
    """初始化ClickHouse数据库架构"""
    
    logger.info("🚀 开始初始化ClickHouse数据库架构...")
    
    # 1. 检查连接
    if not await check_clickhouse_connection():
        logger.error("❌ ClickHouse连接失败，请确保服务正在运行")
        return False
    
    # 2. 获取SQL文件列表
    sql_dir = Path("/Users/ericp/PycharmProjects/hkex_agent/sql/clickhouse")
    if not sql_dir.exists():
        logger.error(f"❌ SQL目录不存在: {sql_dir}")
        return False
    
    sql_files = sorted(sql_dir.glob("*.sql"))
    if not sql_files:
        logger.error(f"❌ 在 {sql_dir} 中未找到SQL文件")
        return False
    
    logger.info(f"📁 找到 {len(sql_files)} 个SQL文件")
    
    # 3. 获取初始状态
    initial_tables = await get_database_info()
    
    # 4. 执行SQL文件
    success_count = 0
    for sql_file in sql_files:
        if await execute_sql_file(sql_file):
            success_count += 1
        else:
            logger.error(f"❌ 停止执行，因为 {sql_file.name} 失败")
            return False
    
    # 5. 获取最终状态
    final_tables = await get_database_info()
    
    # 6. 报告结果
    logger.info(f"✅ 成功执行 {success_count}/{len(sql_files)} 个SQL文件")
    logger.info(f"📊 数据库表数量: {len(initial_tables)} -> {len(final_tables)}")
    
    if final_tables:
        logger.info("📋 创建的表:")
        for table in final_tables:
            logger.info(f"  - {table}")
    
    logger.info("🎉 ClickHouse数据库初始化完成!")
    return True

if __name__ == "__main__":
    success = asyncio.run(init_clickhouse_schema())
    sys.exit(0 if success else 1)
