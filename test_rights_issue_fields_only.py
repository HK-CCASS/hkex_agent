#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
供股字段提取器极简版使用示例

演示如何使用修改后的RightsIssueExpertV2进行纯字段提取
"""

import asyncio
import json
from services.agents.rights_issue_expert_v2 import RightsIssueExpertV2


async def test_field_extraction_only():
    """测试极简版字段提取功能"""
    
    print("🚀 启动供股字段提取器 V2 (极简版)")
    print("=" * 50)
    
    # 初始化字段提取器
    extractor = RightsIssueExpertV2()
    
    # 测试股票代码
    stock_code = "00328"  # 交通银行
    
    print(f"📊 开始提取股票 {stock_code} 的供股字段数据...")
    
    try:
        # 执行字段提取（仅返回字段数据）
        result = await extractor.analyze_rights_issue_v2(stock_code=stock_code)
        
        if "error" not in result:
            print("✅ 字段提取成功!")
            print()
            
            # 显示基础信息
            basic_info = result["basic_info"]
            print("📋 基础信息字段:")
            print(f"   字段数量: {len(basic_info)}")
            print("   核心字段示例:")
            
            key_fields = ["股票代码", "公司名称", "公告日期", "供股价（港币）", "供股比例", "状态"]
            for field in key_fields:
                if field in basic_info:
                    print(f"     {field}: {basic_info[field]}")
            
            print()
            
            # 显示专业字段组
            professional_fields = result["professional_fields"]
            print("🔧 专业字段组:")
            print(f"   字段组数量: {len(professional_fields)}")
            
            for group_name, fields in professional_fields.items():
                print(f"   📦 {group_name}: {len(fields)}个字段")
                
                # 显示每组的前几个字段作为示例
                field_names = list(fields.keys())[:3]
                for field_name in field_names:
                    value = fields[field_name]
                    # 截断过长的值
                    display_value = value if len(str(value)) <= 30 else str(value)[:27] + "..."
                    print(f"       └─ {field_name}: {display_value}")
                
                if len(fields) > 3:
                    print(f"       └─ ... 还有 {len(fields) - 3} 个字段")
                print()
            
            # 统计信息
            total_basic_fields = len(basic_info)
            total_professional_fields = sum(len(fields) for fields in professional_fields.values())
            total_fields = total_basic_fields + total_professional_fields
            
            print("📊 提取统计:")
            print(f"   基础字段: {total_basic_fields}个")
            print(f"   专业字段: {total_professional_fields}个")
            print(f"   总字段数: {total_fields}个")
            
            # 可选：保存为JSON文件查看完整数据
            save_to_file = True
            if save_to_file:
                output_file = f"sample_output_{stock_code}.json"
                with open(output_file, 'w', encoding='utf-8') as f:
                    json.dump(result, f, ensure_ascii=False, indent=2, default=str)
                print(f"📁 完整数据已保存到: {output_file}")
            
        else:
            print(f"❌ 字段提取失败: {result['error']}")
    
    except Exception as e:
        print(f"❌ 执行过程中发生错误: {e}")
    
    print()
    print("🎯 极简版特点:")
    print("   ✅ 仅返回字段数据")
    print("   ❌ 无投资建议和分析报告")
    print("   ❌ 无质量指标和统计信息")
    print("   ❌ 无文件自动保存")
    print("   ⚡ 更快的执行速度")


async def compare_field_groups():
    """对比显示字段分组结构"""
    
    print("\n" + "=" * 50)
    print("📋 字段分组结构说明")
    print("=" * 50)
    
    field_groups_info = {
        "基础信息": {
            "字段数": 19,
            "说明": "核心供股条件和基本信息",
            "示例": ["股票代码", "公司名称", "供股价（港币）", "供股比例", "除权日"]
        },
        "股本结构": {
            "字段数": 7,
            "说明": "股本变化和结构数据",
            "示例": ["供股前已发行股本（股）", "供股后已发行股本（股）", "供股股份数量（股）"]
        },
        "财务数据": {
            "字段数": 6,
            "说明": "募资金额和财务影响",
            "示例": ["募资总额（毛额，港元）", "募资净额（港元）", "每股净资产摊薄额（港元）"]
        },
        "资金用途": {
            "字段数": 3,
            "说明": "募集资金使用计划",
            "示例": ["资金用途", "投资方向", "偿还债务金额（港元）"]
        },
        "股权结构": {
            "字段数": 21,
            "说明": "持股分布和价格变化",
            "示例": ["CCASS持股占比", "控股股东参与比例", "公告日股价"]
        },
        "时间节点": {
            "字段数": 5,
            "说明": "关键时间安排",
            "示例": ["董事会批准日期", "股东大会批准日期", "招股章程寄发日期"]
        },
        "供股结果": {
            "字段数": 17,
            "说明": "认购结果和配发情况",
            "示例": ["有效接纳份数", "有效接纳占比", "超额认购倍数"]
        },
        "承销信息": {
            "字段数": 4,
            "说明": "包销商和费用信息",
            "示例": ["包销商名称", "包销费率", "包销费金额（港元）"]
        }
    }
    
    total_fields = sum(info["字段数"] for info in field_groups_info.values())
    
    for group_name, info in field_groups_info.items():
        print(f"\n📦 {group_name} ({info['字段数']}个字段)")
        print(f"   📝 {info['说明']}")
        print(f"   🔍 示例字段: {', '.join(info['示例'][:3])}")
        if len(info['示例']) > 3:
            print(f"   📚 等...")
    
    print(f"\n📊 总计: {total_fields}个字段")


if __name__ == "__main__":
    print("供股字段提取器极简版测试")
    asyncio.run(test_field_extraction_only())
    asyncio.run(compare_field_groups())
