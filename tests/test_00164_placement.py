#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
测试00164中国宝力科技配股股东结构提取
验证修复后的智能分配算法在实际案例中的表现
"""

import sys
import os
import asyncio
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from services.agents.capabilities.extractors.placement_shareholder_structure_extractor import PlacementShareholderStructureExtractor


async def test_00164_placement_extraction():
    """测试00164中国宝力科技的配股股东结构提取"""
    
    # 股票代码
    stock_code = "00164"
    
    print("=== 00164中國寶力科技配股股東結構提取測試 ===")
    print(f"股票代码: {stock_code}")
    print(f"公司: 中國寶力科技")
    print()
    
    # 创建提取器实例
    extractor = PlacementShareholderStructureExtractor()
    
    try:
        # 提取股东结构
        print("🔄 開始提取股東結構數據...")
        result = await extractor.extract(stock_code)
        
        if result.success:
            # 从提取结果中获取股东数据
            extracted_data = result.extracted_fields if hasattr(result, 'extracted_fields') and result.extracted_fields else {}
            shareholders = extracted_data.get('shareholders', [])
            
            print(f"✅ 成功提取到 {len(shareholders)} 個股東記錄")
            print()
            
            if shareholders:
                print("=== 股東結構詳細信息 ===")
                for i, shareholder in enumerate(shareholders, 1):
                    name = shareholder.get('name', '未知股東')
                    before_shares = shareholder.get('before_shares', 'N/A')
                    after_shares = shareholder.get('after_shares', 'N/A')
                    before_pct = shareholder.get('before_pct', 'N/A')
                    after_pct = shareholder.get('after_pct', 'N/A')
                    
                    print(f"{i}. 股東: {name}")
                    print(f"   配股前: {before_shares} 股 ({before_pct}%)")
                    print(f"   配股後: {after_shares} 股 ({after_pct}%)")
                    print()
                
                # 分析结果
                print("=== 提取結果分析 ===")
                
                # 检查是否有承配人或新股东
                new_shareholders = [s for s in shareholders if s.get('before_shares') == '0' or not s.get('before_shares')]
                existing_shareholders = [s for s in shareholders if s.get('before_shares') != '0' and s.get('before_shares')]
                
                print(f"🔍 現有股東（參與配股）: {len(existing_shareholders)} 個")
                print(f"🔍 新股東/承配人: {len(new_shareholders)} 個")
                
                # 验证智能分配逻辑
                for shareholder in existing_shareholders:
                    name = shareholder.get('name', '')
                    before_shares_str = shareholder.get('before_shares', '0').replace(',', '')
                    after_shares_str = shareholder.get('after_shares', '0').replace(',', '')
                    
                    try:
                        before_shares_num = int(before_shares_str) if before_shares_str.isdigit() else 0
                        after_shares_num = int(after_shares_str) if after_shares_str.isdigit() else 0
                        
                        if after_shares_num > before_shares_num:
                            increase_ratio = (after_shares_num - before_shares_num) / before_shares_num * 100 if before_shares_num > 0 else 0
                            print(f"  ✅ {name}: 股份增長 {increase_ratio:.1f}% (配股邏輯正確)")
                        elif after_shares_num == before_shares_num and before_shares_num > 0:
                            print(f"  ⚠️  {name}: 股份數量未變 (可能未參與配股)")
                        elif before_shares_num == 0 and after_shares_num > 0:
                            print(f"  ✅ {name}: 新股東邏輯正確 (0 → {after_shares_num})")
                    except:
                        print(f"  ❓ {name}: 股份數量解析異常")
                
            else:
                print("⚠️ 未提取到股東記錄，可能PDF格式特殊或不包含股東結構表格")
            
            # 输出其他提取到的信息
            if extracted_data:
                print("=== 其他提取信息 ===")
                for key, value in extracted_data.items():
                    if key != 'shareholders' and value:
                        print(f"{key}: {value}")
                        
        else:
            error_msg = getattr(result, 'error_message', '未知錯誤')
            print(f"❌ 提取失敗: {error_msg}")
            
    except Exception as e:
        print(f"❌ 測試過程中發生異常: {str(e)}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    asyncio.run(test_00164_placement_extraction())