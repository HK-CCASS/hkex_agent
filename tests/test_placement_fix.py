#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
配股股东结构提取器修复验证测试
测试孙博先生配股比例计算的修复效果
"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from services.agents.capabilities.extractors.placement_shareholder_structure_extractor import PlacementShareholderStructureExtractor


def test_sun_bo_placement_ratio_fix():
    """测试孙博先生配股比例计算修复"""
    extractor = PlacementShareholderStructureExtractor()
    
    # 模拟孙博先生的数据：配股前14,275,000股，配股后21,412,500股
    test_name = "孙博先生"
    test_shares = ["14,275,000", "21,412,500"]  # 配股前后股份数
    test_pcts = ["4.14", "4.96"]  # 配股前后百分比
    test_nums = "14,275,000 4.14 21,412,500 4.96"
    
    # 调用智能分配方法
    before_sh, after_sh, before_pc, after_pc = extractor._smart_assign_shares_and_pcts(
        test_name, test_shares, test_pcts, test_nums
    )
    
    print("=== 孙博先生配股比例修复测试 ===")
    print(f"姓名: {test_name}")
    print(f"配股前股份: {before_sh} ({before_pc}%)")
    print(f"配股后股份: {after_sh} ({after_pc}%)")
    print()
    
    # 验证结果
    assert before_sh == "14,275,000", f"配股前股份错误: 期望 14,275,000, 实际 {before_sh}"
    assert after_sh == "21,412,500", f"配股后股份错误: 期望 21,412,500, 实际 {after_sh}"
    assert before_pc == "4.14", f"配股前比例错误: 期望 4.14, 实际 {before_pc}"
    assert after_pc == "4.96", f"配股后比例错误: 期望 4.96, 实际 {after_pc}"
    
    print("✅ 孙博先生配股比例计算修复验证通过!")


def test_chenpeiren_placement_ratio():
    """测试承配人配股比例计算"""
    extractor = PlacementShareholderStructureExtractor()
    
    # 模拟承配人数据：配股前0股，配股后57,000,000股
    test_name = "承配人"
    test_shares = ["57,000,000"]  # 只有配股后股份数
    test_pcts = ["13.20"]  # 只有配股后百分比
    test_nums = "57,000,000 13.20"
    
    # 调用智能分配方法
    before_sh, after_sh, before_pc, after_pc = extractor._smart_assign_shares_and_pcts(
        test_name, test_shares, test_pcts, test_nums
    )
    
    print("=== 承配人配股比例测试 ===")
    print(f"姓名: {test_name}")
    print(f"配股前股份: {before_sh} ({before_pc}%)")
    print(f"配股后股份: {after_sh} ({after_pc}%)")
    print()
    
    # 验证结果
    assert before_sh == "0", f"承配人配股前股份应为0: 实际 {before_sh}"
    assert after_sh == "57,000,000", f"承配人配股后股份错误: 期望 57,000,000, 实际 {after_sh}"
    assert before_pc == "0.00", f"承配人配股前比例应为0.00: 实际 {before_pc}"
    assert after_pc == "13.20", f"承配人配股后比例错误: 期望 13.20, 实际 {after_pc}"
    
    print("✅ 承配人配股比例计算验证通过!")


def test_edge_cases():
    """测试边界情况"""
    extractor = PlacementShareholderStructureExtractor()
    
    # 测试只有一个股份数的情况
    test_name = "某股东先生"
    test_shares = ["10,000,000"]
    test_pcts = ["5.00"]
    test_nums = "10,000,000 5.00"
    
    before_sh, after_sh, before_pc, after_pc = extractor._smart_assign_shares_and_pcts(
        test_name, test_shares, test_pcts, test_nums
    )
    
    print("=== 单一股份数边界测试 ===")
    print(f"姓名: {test_name}")
    print(f"配股前股份: {before_sh} ({before_pc}%)")
    print(f"配股后股份: {after_sh} ({after_pc}%)")
    print()
    
    # 对于现有具名股东，单一数据应作为配股前数据
    assert before_sh == "10,000,000"
    assert before_pc == "5.00"
    
    print("✅ 边界情况测试通过!")


if __name__ == "__main__":
    try:
        test_sun_bo_placement_ratio_fix()
        test_chenpeiren_placement_ratio()
        test_edge_cases()
        print("\n🎉 所有测试通过! 配股比例提取修复验证成功!")
    except Exception as e:
        print(f"\n❌ 测试失败: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)