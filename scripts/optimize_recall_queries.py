#!/usr/bin/env python3
"""
精细化优化recall_query策略
系统地测试不同关键词组合的效果
"""

import asyncio
import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from services.tools.multipath_vector_search_tool import MultipathVectorSearchTool

async def optimize_recall_queries():
    """精细化优化recall_query策略"""
    print("🔬 精细化优化recall_query策略")
    print("=" * 70)
    
    multipath_search = MultipathVectorSearchTool()
    
    # 测试股票 - 选择表现差异明显的股票
    test_stocks = ["02013", "01072", "01676"]
    
    # 定义各字段组的候选关键词（基于之前的成功经验）
    field_group_keywords = {
        "配股结构与财务数据": [
            "募資總額",  # 已验证最有效
            "發行新股份 根據一般授權",  # 之前有效的组合
            "已發行股本",  # 在01676有效
            "股份數目 概約百分比",  # 表格相关
            "配售協議",  # 协议相关
            "根據一般授權 發行新股份 募資總額",  # 三重组合
        ],
        "股东结构": [
            "股份數目 概約百分比",  # 当前使用
            "對本公司股權架構之影響",  # 段落标题
            "股東名稱",  # 表格列
            "承配人",  # 投资者类型
            "公眾股東",  # 股东类型
            "股權架構 股份數目",  # 组合
        ],
        "时间节点": [
            "根據一般授權 配售協議",  # 当前使用
            "配售协议日期",  # 具体时间
            "完成最迟日期",  # 截止时间
            "配售協議日期",  # 繁体版本
            "二零二四年",  # 具体年份
            "配售協議 日期",  # 分离组合
        ],
        "承销信息": [
            "根據一般授權",  # 当前使用
            "配售代理",  # 承销商
            "一般授權",  # 简化版本
            "配售方式",  # 方式
            "授權方式",  # 授权
            "配售代理 一般授權",  # 组合
        ],
        "资金用途": [
            "所得款項用途",  # 当前核心词
            "所得款項",  # 简化版本  
            "用途",  # 最简版本
            "資金使用",  # 资金相关
            "募資用途",  # 募资相关
            "所得款項用途 募資用途",  # 组合
        ]
    }
    
    # 为每个字段组测试关键词效果
    results = {}
    
    for field_group, keywords in field_group_keywords.items():
        print(f"\n📊 测试字段组: {field_group}")
        print("-" * 50)
        
        results[field_group] = {}
        
        for keyword in keywords:
            print(f"\n🔍 测试关键词: '{keyword}'")
            stock_results = {}
            
            for stock_code in test_stocks:
                try:
                    search_results = await multipath_search.multipath_search(
                        query=keyword,
                        stock_code=stock_code,
                        document_types=["公告及通告", "配售", "配股", "供股", "通函", "上市文件", "上市公告", "上市通告", "其他"],
                        date_range_months=12,
                        target_results=5,
                        enable_rerank=False
                    )
                    
                    if search_results:
                        avg_score = sum(getattr(r, 'relevance_score', getattr(r, 'similarity_score', 0)) for r in search_results) / len(search_results)
                        stock_results[stock_code] = {
                            "count": len(search_results),
                            "avg_score": avg_score,
                            "max_score": max(getattr(r, 'relevance_score', getattr(r, 'similarity_score', 0)) for r in search_results)
                        }
                        print(f"   {stock_code}: {len(search_results)} 结果, 平均分: {avg_score:.3f}, 最高分: {stock_results[stock_code]['max_score']:.3f}")
                    else:
                        stock_results[stock_code] = {"count": 0, "avg_score": 0, "max_score": 0}
                        print(f"   {stock_code}: 无结果")
                        
                except Exception as e:
                    stock_results[stock_code] = {"count": 0, "avg_score": 0, "max_score": 0}
                    print(f"   {stock_code}: 异常 - {e}")
            
            # 计算关键词综合得分
            total_count = sum(r["count"] for r in stock_results.values())
            avg_score = sum(r["avg_score"] for r in stock_results.values()) / len(stock_results) if stock_results else 0
            coverage = sum(1 for r in stock_results.values() if r["count"] > 0) / len(test_stocks)
            
            # 综合评分：结果数量 + 平均分数 + 覆盖率
            composite_score = total_count * 0.4 + avg_score * 10 * 0.3 + coverage * 10 * 0.3
            
            results[field_group][keyword] = {
                "total_count": total_count,
                "avg_score": avg_score,
                "coverage": coverage,
                "composite_score": composite_score,
                "stock_details": stock_results
            }
            
            print(f"   📊 综合评分: {composite_score:.2f} (数量:{total_count}, 平均分:{avg_score:.3f}, 覆盖率:{coverage:.1%})")
    
    # 输出最优关键词推荐
    print("\n" + "=" * 70)
    print("🎯 最优关键词推荐")
    print("=" * 70)
    
    recommendations = {}
    
    for field_group, keyword_results in results.items():
        # 按综合评分排序
        sorted_keywords = sorted(keyword_results.items(), key=lambda x: x[1]["composite_score"], reverse=True)
        
        print(f"\n📁 {field_group}:")
        print("   排名 | 关键词 | 综合评分 | 总结果数 | 平均分 | 覆盖率")
        print("   " + "-" * 60)
        
        for i, (keyword, data) in enumerate(sorted_keywords[:3], 1):
            print(f"   {i:2d}   | {keyword:20s} | {data['composite_score']:6.2f}   | {data['total_count']:4d}     | {data['avg_score']:5.3f}  | {data['coverage']:5.1%}")
        
        # 推荐最佳关键词
        if sorted_keywords:
            best_keyword = sorted_keywords[0][0]
            recommendations[field_group] = best_keyword
            print(f"   🎯 推荐: {best_keyword}")
    
    # 输出实施建议
    print("\n" + "=" * 70)
    print("🔧 实施建议")
    print("=" * 70)
    
    for field_group, recommended_keyword in recommendations.items():
        extractor_files = {
            "配股结构与财务数据": "placement_structure_financial_extractor.py",
            "股东结构": "placement_shareholder_structure_extractor.py", 
            "时间节点": "placement_timeline_extractor.py",
            "承销信息": "placement_underwriting_extractor.py",
            "资金用途": "placement_fund_usage_extractor.py"
        }
        
        if field_group in extractor_files:
            print(f"\n📝 {field_group}:")
            print(f"   文件: services/agents/capabilities/extractors/{extractor_files[field_group]}")
            print(f"   推荐关键词: \"{recommended_keyword}\"")
            print(f"   预期改进: 基于测试数据，应该能提升该字段组的提取率")

if __name__ == "__main__":
    asyncio.run(optimize_recall_queries())
