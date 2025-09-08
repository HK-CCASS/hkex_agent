#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
分析00164中国宝力科技配股提取结果
验证智能分配算法的效果和准确性
"""

import sys
import os
import asyncio
import re
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from services.agents.capabilities.extractors.placement_shareholder_structure_extractor import PlacementShareholderStructureExtractor


def parse_markdown_table(markdown_content):
    """解析Markdown表格内容"""
    if not markdown_content:
        return []
    
    lines = markdown_content.strip().split('\n')
    shareholders = []
    
    # 跳过标题行和分隔符行
    for line in lines[2:]:  # 前两行是标题和分隔符
        if line.strip() and '|' in line:
            cells = [cell.strip() for cell in line.split('|')[1:-1]]  # 去掉首尾空cell
            if len(cells) >= 5:
                shareholder = {
                    'name': cells[0],
                    'before_shares': cells[1],
                    'before_pct': cells[2],
                    'after_shares': cells[3],
                    'after_pct': cells[4],
                    'relationship': cells[5] if len(cells) > 5 else ''
                }
                shareholders.append(shareholder)
    
    return shareholders


def analyze_placement_logic(shareholders):
    """分析配股逻辑的正确性"""
    results = []
    
    for shareholder in shareholders:
        name = shareholder['name']
        before_shares_str = shareholder['before_shares'].replace(',', '')
        after_shares_str = shareholder['after_shares'].replace(',', '')
        before_pct = shareholder['before_pct']
        after_pct = shareholder['after_pct']
        
        analysis = {
            'name': name,
            'before_shares_str': before_shares_str,
            'after_shares_str': after_shares_str,
            'before_pct': before_pct,
            'after_pct': after_pct,
            'logic_check': 'unknown'
        }
        
        try:
            # 解析股份数
            before_shares_num = int(before_shares_str) if before_shares_str.isdigit() else 0
            after_shares_num = int(after_shares_str) if after_shares_str.isdigit() else 0
            
            # 解析百分比
            before_pct_num = float(before_pct) if before_pct and before_pct.replace('.', '').isdigit() else 0
            after_pct_num = float(after_pct) if after_pct and after_pct.replace('.', '').isdigit() else 0
            
            analysis['before_shares_num'] = before_shares_num
            analysis['after_shares_num'] = after_shares_num
            analysis['before_pct_num'] = before_pct_num
            analysis['after_pct_num'] = after_pct_num
            
            # 分析配股逻辑
            if before_shares_num == 0 and after_shares_num > 0:
                analysis['logic_check'] = '新股东/承配人逻辑正确'
                analysis['category'] = 'new_shareholder'
            elif after_shares_num > before_shares_num and before_shares_num > 0:
                ratio = after_shares_num / before_shares_num
                analysis['placement_ratio'] = ratio
                analysis['logic_check'] = f'现有股东配股逻辑正确 (比例 1:{ratio:.1f})'
                analysis['category'] = 'existing_shareholder'
                
                # 检查是否符合1:4的配股比例
                if abs(ratio - 5.0) < 0.1:  # 1股变5股，即1:4配股
                    analysis['ratio_match'] = '符合1:4配股比例'
                else:
                    analysis['ratio_match'] = f'配股比例异常 (期望1:4, 实际1:{ratio-1:.1f})'
            elif after_shares_num == before_shares_num and before_shares_num > 0:
                analysis['logic_check'] = '股份数量不变 (可能未参与配股)'
                analysis['category'] = 'no_placement'
            elif before_shares_num > after_shares_num:
                analysis['logic_check'] = '股份数量减少 (数据异常)'
                analysis['category'] = 'error'
            else:
                analysis['logic_check'] = '数据解析异常'
                analysis['category'] = 'parse_error'
                
        except Exception as e:
            analysis['logic_check'] = f'解析异常: {str(e)}'
            analysis['category'] = 'exception'
            
        results.append(analysis)
    
    return results


async def run_analysis():
    """运行完整的分析"""
    stock_code = "00164"
    
    print("=== 00164中國寶力科技配股結果分析 ===")
    print(f"股票代码: {stock_code}")
    print(f"公司名称: 中國寶力科技")
    print()
    
    # 获取提取结果
    extractor = PlacementShareholderStructureExtractor()
    result = await extractor.extract(stock_code)
    
    if not result.success:
        print(f"❌ 提取失败: {getattr(result, 'error_message', '未知错误')}")
        return
    
    extracted_data = result.extracted_fields if hasattr(result, 'extracted_fields') else {}
    
    # 分析公司股东结构
    corporate_structure = extracted_data.get('公司股东结构', '')
    public_structure = extracted_data.get('公众股东结构', '')
    
    print("=== 原始提取结果 ===")
    print("公司股东结构:")
    print(corporate_structure)
    print("\n公众股东结构:")
    print(public_structure)
    print()
    
    # 解析并分析
    corporate_shareholders = parse_markdown_table(corporate_structure)
    public_shareholders = parse_markdown_table(public_structure)
    
    all_shareholders = corporate_shareholders + public_shareholders
    
    print(f"=== 解析结果统计 ===")
    print(f"公司股东: {len(corporate_shareholders)} 个")
    print(f"公众股东: {len(public_shareholders)} 个")
    print(f"总计: {len(all_shareholders)} 个股东记录")
    print()
    
    # 详细分析
    analysis_results = analyze_placement_logic(all_shareholders)
    
    print("=== 智能分配算法效果分析 ===")
    
    categories = {}
    for analysis in analysis_results:
        category = analysis.get('category', 'unknown')
        if category not in categories:
            categories[category] = []
        categories[category].append(analysis)
    
    for category, analyses in categories.items():
        print(f"\n📊 {category.upper()} ({len(analyses)}个):")
        for analysis in analyses:
            name = analysis['name']
            logic_check = analysis['logic_check']
            print(f"  • {name}: {logic_check}")
            
            if 'ratio_match' in analysis:
                print(f"    {analysis['ratio_match']}")
    
    print(f"\n=== 智能分配算法验证总结 ===")
    
    # 统计分析
    total_records = len(analysis_results)
    successful_logic = len([a for a in analysis_results if 'correct' in a['logic_check'] or 'logical' in a['logic_check']])
    existing_shareholders = len([a for a in analysis_results if a.get('category') == 'existing_shareholder'])
    new_shareholders = len([a for a in analysis_results if a.get('category') == 'new_shareholder'])
    error_records = len([a for a in analysis_results if a.get('category') in ['error', 'parse_error', 'exception']])
    
    print(f"📈 总记录数: {total_records}")
    print(f"✅ 逻辑正确: {successful_logic} ({successful_logic/total_records*100:.1f}%)")
    print(f"👥 现有股东: {existing_shareholders}")
    print(f"🆕 新股东/承配人: {new_shareholders}")
    print(f"❌ 异常记录: {error_records}")
    
    # 验证1:4配股比例
    ratio_matches = [a for a in analysis_results if a.get('ratio_match') and '符合1:4' in a['ratio_match']]
    if ratio_matches:
        print(f"🎯 符合1:4配股比例: {len(ratio_matches)} 个股东")
    
    print(f"\n🔧 修复后的智能分配算法表现:")
    if successful_logic / total_records > 0.8:
        print(f"✅ 优秀 - 逻辑正确率达到 {successful_logic/total_records*100:.1f}%")
    elif successful_logic / total_records > 0.6:
        print(f"⚠️  良好 - 逻辑正确率为 {successful_logic/total_records*100:.1f}%，仍有改进空间")
    else:
        print(f"❌ 需要进一步优化 - 逻辑正确率仅为 {successful_logic/total_records*100:.1f}%")


if __name__ == "__main__":
    asyncio.run(run_analysis())