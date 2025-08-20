"""
CSV数据加载脚本
用于加载事件CSV数据到ClickHouse数据库
"""

import argparse
import asyncio
import logging
import sys
from pathlib import Path

# 添加项目根目录到Python路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from services.data_loader import DataLoadingPipeline

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler('csv_data_loading.log', encoding='utf-8')
    ]
)
logger = logging.getLogger(__name__)


async def main():
    """主函数"""
    parser = argparse.ArgumentParser(description='加载CSV事件数据到ClickHouse')
    parser.add_argument('--csv-dir', default='/Users/ericp/PycharmProjects/hkex_agent/event_csv', help='CSV文件目录')
    parser.add_argument('--clear-existing', action='store_true', help='清空现有数据')
    parser.add_argument('--validate-only', action='store_true', help='仅验证CSV文件，不加载数据')
    parser.add_argument('--summary', action='store_true', help='显示数据摘要')
    parser.add_argument('--clickhouse-host', default='localhost', help='ClickHouse主机')
    parser.add_argument('--clickhouse-port', type=int, default=8124, help='ClickHouse HTTP端口')
    
    args = parser.parse_args()
    
    logger.info("🚀 启动CSV数据加载脚本")
    logger.info(f"📁 CSV目录: {args.csv_dir}")
    logger.info(f"🗄️ ClickHouse: {args.clickhouse_host}:{args.clickhouse_port}")
    
    if args.clear_existing:
        logger.info("⚠️ 将清空现有数据")
    
    if args.validate_only:
        logger.info("ℹ️ 仅验证模式")
    
    try:
        # 创建数据加载管道
        pipeline = DataLoadingPipeline(
            csv_directory=args.csv_dir,
            clickhouse_host=args.clickhouse_host,
            clickhouse_port=args.clickhouse_port,
        )
        
        # 如果只是要显示摘要
        if args.summary:
            logger.info("📊 获取数据摘要...")
            summary = await pipeline.get_data_summary()
            
            if summary["success"]:
                logger.info("📈 当前数据统计:")
                for table, count in summary["table_counts"].items():
                    logger.info(f"  {table}: {count:,} 条记录")
                logger.info(f"  总计: {summary['total_records']:,} 条记录")
                return 0
            else:
                logger.error(f"❌ 获取数据摘要失败: {summary.get('error')}")
                return 1
        
        # 运行完整管道
        result = await pipeline.run_full_pipeline(
            clear_existing=args.clear_existing,
            validate_only=args.validate_only
        )
        
        # 处理结果
        if result["success"]:
            logger.info("🎉 操作完成!")
            
            if args.validate_only:
                # 验证模式结果
                logger.info("📋 文件验证结果:")
                for event_type, exists in result["file_status"].items():
                    status = "✅" if exists else "❌"
                    logger.info(f"  {status} {event_type}")
                
                parse_result = result["parse_result"]
                logger.info("📊 解析结果:")
                logger.info(f"  供股记录: {parse_result['rights_issue_count']}")
                logger.info(f"  配股记录: {parse_result['placement_count']}")
                logger.info(f"  合股记录: {parse_result['consolidation_count']}")
                logger.info(f"  总记录数: {parse_result['total_records']}")
                
            else:
                # 完整加载结果
                parse_result = result["parse_result"]
                load_result = result["load_result"]
                
                logger.info("📊 最终统计:")
                logger.info(f"  解析记录: {parse_result['total_records']}")
                logger.info(f"  加载记录: {load_result['total_records']}")
                logger.info(f"  成功表数: {load_result['tables_loaded']}")
                logger.info(f"  总耗时: {result['pipeline_time']:.2f}秒")
                
                # 显示各表的加载情况
                logger.info("📋 各表加载情况:")
                logger.info(f"  供股记录: {load_result['rights_issue_count']}")
                logger.info(f"  配股记录: {load_result['placement_count']}")
                logger.info(f"  合股记录: {load_result['consolidation_count']}")
            
            return 0
            
        else:
            logger.error(f"❌ 操作失败: {result.get('error', 'Unknown error')}")
            
            # 显示详细错误信息
            if "load_result" in result and result["load_result"].get("errors"):
                logger.error(f"详细错误: {result['load_result']['errors']}")
            
            return 1
            
    except KeyboardInterrupt:
        logger.info("⏹️ 用户中断操作")
        return 1
    except Exception as e:
        logger.error(f"❌ 脚本执行失败: {e}")
        import traceback
        traceback.print_exc()
        return 1
    finally:
        # 清理资源
        try:
            await pipeline.close()
        except:
            pass


if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code)
