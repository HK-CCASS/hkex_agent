#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
验证实际PDF文档的配股股东结构提取修复效果
"""

import sys
import os
import asyncio
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from services.agents.capabilities.extractors.placement_shareholder_structure_extractor import PlacementShareholderStructureExtractor


async def test_actual_pdf_extraction():
    """测试实际PDF文档的股东结构提取"""
    
    # PDF文件路径
    pdf_path = "/Users/ericp/PycharmProjects/hkex_agent/hekxannpdf/配股/公告及通告/配售_根據一般性授權發行股份/2025-02-28_00339_中國科創產業投資_根據一般授權配售新股份.pdf"
    
    if not os.path.exists(pdf_path):
        print(f"❌ PDF文件不存在: {pdf_path}")
        return
    
    print("=== 实际PDF文档股东结构提取测试 ===")
    print(f"PDF文件: {pdf_path}")
    print()
    
    # 创建提取器实例
    extractor = PlacementShareholderStructureExtractor()
    
    try:
        # 提取股东结构
        result = await extractor.extract(pdf_path)
        
        if result.success:
            # 从提取结果中获取股东数据
            shareholders = result.extracted_fields.get('shareholders', []) if hasattr(result, 'extracted_fields') and result.extracted_fields else []
            print(f"成功提取到 {len(shareholders)} 个股东记录:")
            print()
            
            # 查找孙博先生的记录验证修复效果
            sun_bo_found = False
            chenpeiren_found = False
            
            for shareholder in shareholders:
                name = shareholder.get('name', '')
                before_shares = shareholder.get('before_shares', '')
                after_shares = shareholder.get('after_shares', '')
                before_pct = shareholder.get('before_pct', '')
                after_pct = shareholder.get('after_pct', '')
                
                print(f"股东: {name}")
                print(f"  配股前: {before_shares} 股 ({before_pct}%)")
                print(f"  配股后: {after_shares} 股 ({after_pct}%)")
                print()
                
                # 验证孙博先生的数据
                if "孙博" in name:
                    sun_bo_found = True
                    print("🔍 验证孙博先生数据:")
                    if after_shares == "21,412,500" and after_pct == "4.96":
                        print("  ✅ 配股后股份数和比例正确!")
                    else:
                        print(f"  ❌ 配股后数据错误: 期望 21,412,500 (4.96%), 实际 {after_shares} ({after_pct}%)")
                    print()
                
                # 验证承配人的数据
                if "承配人" in name:
                    chenpeiren_found = True
                    print("🔍 验证承配人数据:")
                    if before_shares == "0" and after_shares == "57,000,000":
                        print("  ✅ 承配人配股前后股份数正确!")
                    else:
                        print(f"  ❌ 承配人数据错误: 期望 0 → 57,000,000, 实际 {before_shares} → {after_shares}")
                    print()
            
            # 检查是否找到了关键股东
            if not sun_bo_found:
                print("⚠️ 未找到孙博先生的记录")
            if not chenpeiren_found:
                print("⚠️ 未找到承配人的记录")
                
            print("✅ PDF文档提取测试完成!")
            
        else:
            error = getattr(result, 'error_message', '未知错误')
            print(f"❌ 提取失败: {error}")
            
    except Exception as e:
        print(f"❌ 测试过程中发生异常: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    asyncio.run(test_actual_pdf_extraction())