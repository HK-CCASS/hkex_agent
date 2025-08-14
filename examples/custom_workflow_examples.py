"""
自定义工作流使用示例
演示如何使用自定义工作流API进行各种场景的分析
"""

import requests
import json
from typing import Dict, Any, List


class CustomWorkflowClient:
    """自定义工作流客户端"""
    
    def __init__(self, base_url: str = "http://localhost:8168"):
        self.base_url = base_url
        self.session = requests.Session()
        self.session.headers.update({
            'Content-Type': 'application/json'
        })
    
    def execute_workflow(self, workflow_config: Dict[str, Any]) -> Dict[str, Any]:
        """执行自定义工作流"""
        url = f"{self.base_url}/api/v1/analyze/custom-workflow"
        
        try:
            response = self.session.post(url, json=workflow_config)
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            return {"error": f"请求失败: {str(e)}"}


def example_1_basic_four_agent_analysis():
    """示例1: 基础四Agent分析"""
    print("🔥 示例1: 基础四Agent分析")
    print("=" * 50)
    
    client = CustomWorkflowClient()
    
    config = {
        "action_type": "rights_issue",
        "stock_code": "00700",
        "company_name": "腾讯控股",
        "workflow_name": "基础四Agent分析",
        "description": "使用四个专家Agent进行全面分析",
        "enabled_agents": ["rights_issue", "placement", "consolidation", "summary"],
        "execution_mode": "parallel",
        "max_retries": 2
    }
    
    print("📋 配置:")
    print(json.dumps(config, ensure_ascii=False, indent=2))
    print("\n🚀 执行工作流...")
    
    result = client.execute_workflow(config)
    
    if "error" in result:
        print(f"❌ 执行失败: {result['error']}")
    else:
        print("✅ 执行成功!")
        print(f"📊 工作流状态: {result['result']['workflow_result']['workflow_status']}")
        print(f"🎯 分析Agent数量: {len(result['result']['workflow_result']['agent_results'])}")
        
        # 显示质量评分
        workflow_result = result['result']['workflow_result']
        if 'quality_metrics' in workflow_result:
            quality_metrics = workflow_result['quality_metrics']
            if quality_metrics and 'preliminary_insights' in quality_metrics:
                quality_score = quality_metrics['preliminary_insights'].get('quality_score', 0)
                print(f"📈 质量评分: {quality_score:.2f}")
        
        # 显示Agent结果摘要
        agent_results = workflow_result.get('agent_results', {})
        print(f"👥 执行的Agent: {list(agent_results.keys())}")
        for agent_name, agent_result in agent_results.items():
            if 'error' in agent_result:
                print(f"   ❌ {agent_name}: {agent_result['error']}")
            else:
                print(f"   ✅ {agent_name}: 分析完成")
    
    print("\n" + "=" * 50 + "\n")
    return result


def example_2_deep_rights_issue_analysis():
    """示例2: 深度供股分析"""
    print("🔍 示例2: 深度供股分析")
    print("=" * 50)
    
    client = CustomWorkflowClient()
    
    config = {
        "action_type": "rights_issue",
        "stock_code": "00339", 
        "company_name": "中国科创产业投资",
        "workflow_name": "深度供股影响分析",
        "description": "专注于供股稀释效应和市场反应的深度分析",
        "enabled_agents": ["rights_issue", "summary"],
        "execution_mode": "sequential",
        "max_retries": 3,
        "global_context": "中国科创产业投资是港股科技龙头，近期受到监管政策影响，投资者对供股反应敏感。需要重点关注稀释影响和资金用途。",
        "agent_configs": {
            "rights_issue": {
                "system_prompt": """
                    ## 一、回答结构  
                    按 **三大模块**逐项作答；若公告未载明，请标注 **"文档未提及"**。所有数字请标明币种（如：港元、人民币等）。

                    ### 1. 核心要素  
                    - 股票代码与公司名称（请优先检查 metadata）
                    - **供股比例（现有股份 : 新股份）** - 请特别注意识别以下复杂表述：
                    * "每持有X股经调整股份获发Y股" 
                    * "每持有X股合并股份获发Y股"
                    * "每持有X股现有股份获发Y股"
                    * 请提取数值并归一化为标准比例格式（如：1:2, 2:1, 5:2等）
                    - 每股供股价格（认购价）
                    - 每股供股股份净值（如有扣除开支，请注明）
                    - 供股股份数量（预计发行规模）
                    - 除权日 / 股权登记日 / 记录日期（如多日期，请标明类型）
                    - 认购期限（起止时间）
                    - **港股特色要素识别：**
                    * 是否涉及股份合并（"合並股份"关键词识别）
                    * 是否更改每手買賣單位（"每手買賣單位"关键词识别）
                    * 配股权证或附带可换股债券等衍生权利

                    ### 2. 财务影响  
                    - 募资总额（如有上下限，请列明）及用途（如未披露可写"文档未提及"）
                    - 每股净资产预期变动（如有）
                    - 股本结构变动（供股前后总股本对比）
                    - 摊薄效应（可列示计算过程）
                    - 募资成本（如：每股筹资净额）

                    ### 3. 程序安排  
                    - 审批情况（董事会、股东大会是否已通过）
                    - 包销或配售安排（是否有包销商，是否可转售）
                    - 认购手续、截止日期与缴款方式（可列明缴款账户或银行）
                    - 有效接纳结果（有效接纳份数、涉及股份数量及占发售股份百分比）
                    - 額外供股股份（如有，请列出申请额及占比）
                    - 未获认购股份的处理方式（如：转售、取消、配售）
                    - **多重业务特征识别：** 请识别并列出所有涉及的业务特征，包括：
                    * 暫停辦理股份过户
                    * 更改每手買賣單位  
                    * 交易安排
                    * 配售安排
                    * 資本重組
                    * 關連交易
                    * 主要交易

                    ---

                    ## 二、撰写原则  

                    | 编号 | 说明 |
                    | ---- | ---- |
                    | 1 | **先检查 metadata** 中的 *stock_code*、*company_name*，确保公司及证券代号准确无误。 |
                    | 2 | 仅引用公告中明确出现的数据；不得臆测、扩写或提供投资建议。 |
                    | 3 | 所有公式或估算请 **列明计算步骤与结果**，如："供股比例 = 现有股份 / 新发股份"。 |
                    | 4 | 使用 **财经专业术语**，统一货币单位及数字格式（千位逗号，两位小数）。 |
                    | 5 | 回答语言：**{language}**，保持客观、中立、专业语气。 |
                    | 6 | 遇到文档格式异常或结构混乱时，请说明"文档结构异常，部分数据可能缺失"以避免误判。 |
                    | 7 | **特别注意港股术语：** 准确识别"合並股份"、"每手買賣單位"、"经调整股份"等专业概念。 |
                    | 8 | 输出格式建议为 markdown，确保结构清晰、适合展示或存档。 |

                """,
                "user_question": "请详细分析这次供股的稀释影响，包括理论除权价、股权稀释比例、对现有股东的具体影响，以及供股价格的公平性评估。",
                "context_prompt": "重点关注以下方面：1) 供股价相对市价的折让程度是否合理 2) 稀释对每股收益(EPS)的预期影响 3) 供股资金对公司现金流的改善程度 4) 现有股东的参与意愿和能力",
                "output_format": "请用结构化格式输出，包含具体的数值计算、风险评估和明确的投资建议。每个关键指标都要给出计算过程。"
            },
            "summary": {
                "system_prompt": "你是资深投资决策顾问，能够综合多个专家意见，给出清晰、可操作的投资建议。你专门为专业投资者和机构客户提供决策支持。",
                "user_question": "基于供股专家和市场专家的详细分析，请给出综合投资建议和具体操作策略。",
                "context_prompt": "请明确回答以下关键问题：1) 是否建议现有股东参与供股认购？ 2) 预期供股后的股价表现和合理估值区间 3) 主要投资风险和潜在机会 4) 针对不同类型投资者的持有策略建议 5) 供股完成后的后续关注点"
            }
        }
    }
    
    print("📋 配置:")
    print(json.dumps(config, ensure_ascii=False, indent=2))
    print("\n🚀 执行深度分析工作流...")
    
    result = client.execute_workflow(config)
    
    if "error" in result:
        print(f"❌ 执行失败: {result['error']}")
    else:
        print("✅ 深度分析完成!")
        
        # 显示详细结果
        print(f"🔍 完整响应键值: {list(result.keys())}")
        
        if 'result' in result:
            main_result = result['result']
            print(f"📋 主结果键值: {list(main_result.keys())}")
            
            if 'workflow_result' in main_result:
                workflow_result = main_result['workflow_result']
                print(f"🔧 工作流状态: {workflow_result.get('workflow_status', 'Unknown')}")
                
                agent_results = workflow_result.get('agent_results', {})
                print(f"👥 参与Agent数量: {len(agent_results)}")
                
                for agent_name, agent_result in agent_results.items():
                    print(f"\n📊 {agent_name.upper()} 分析结果:")
                    print(f"   结果类型: {type(agent_result)}")
                    
                    if isinstance(agent_result, dict):
                        print(f"   可用键值: {list(agent_result.keys())}")
                        
                        # 检查错误
                        if 'error' in agent_result:
                            print(f"   ❌ 错误: {agent_result['error']}")
                            continue
                        
                        # 显示AI分析结果（最重要的）
                        if 'ai_analysis' in agent_result:
                            analysis = agent_result['ai_analysis']
                            print(f"   🤖 AI分析 ({len(analysis)} 字符):")
                            print(f"      {analysis[:500]}..." if len(analysis) > 500 else f"      {analysis}")
                        
                        # 显示投资建议
                        if 'investment_recommendation' in agent_result:
                            recommendation = agent_result['investment_recommendation']
                            print(f"   💰 投资建议:")
                            if isinstance(recommendation, dict):
                                for key, value in recommendation.items():
                                    if isinstance(value, str):
                                        print(f"      {key}: {value}")
                                    elif isinstance(value, dict):
                                        print(f"      {key}: {list(value.keys())}")
                                    else:
                                        print(f"      {key}: {value}")
                        
                        # 显示事件摘要
                        if 'event_summary' in agent_result:
                            summary = agent_result['event_summary']
                            print(f"   📋 事件摘要:")
                            if isinstance(summary, dict):
                                for key, value in summary.items():
                                    print(f"      {key}: {value}")
                        
                        # 显示详细信息（根据Agent类型）
                        detail_keys = {
                            'rights_issue': 'rights_details',
                            'placement': 'placement_details', 
                            'consolidation': 'consolidation_details',
                            'market': 'market_analysis'
                        }
                        
                        for agent_type, detail_key in detail_keys.items():
                            if agent_name == agent_type and detail_key in agent_result:
                                details = agent_result[detail_key]
                                print(f"   📊 {detail_key}:")
                                if isinstance(details, dict):
                                    for key, value in details.items():
                                        print(f"      {key}: {value}")
                        
                        # 显示自定义分析结果（如果存在）
                        if 'custom_analysis' in agent_result:
                            analysis = agent_result['custom_analysis']
                            print(f"   📋 自定义分析:")
                            print(f"      {analysis[:300]}..." if len(analysis) > 300 else f"      {analysis}")
                        
                        # 显示标准分析结果（如果存在）
                        if 'analysis_result' in agent_result:
                            analysis = agent_result['analysis_result']
                            print(f"   📈 标准分析:")
                            print(f"      {analysis[:300]}..." if len(analysis) > 300 else f"      {analysis}")
                    else:
                        print(f"   内容: {str(agent_result)[:200]}")
                
                # 显示质量指标
                if 'quality_metrics' in workflow_result:
                    quality_metrics = workflow_result['quality_metrics']
                    print(f"\n📈 质量评估:")
                    if isinstance(quality_metrics, dict):
                        for key, value in quality_metrics.items():
                            print(f"   {key}: {value}")
            else:
                print("❌ 未找到workflow_result")
        else:
            print("❌ 响应中未找到result字段")
    
    print("\n" + "=" * 50 + "\n")
    return result


def example_3_quick_placement_assessment():
    """示例3: 快速配股评估"""
    print("⚡ 示例3: 快速配股评估")
    print("=" * 50)
    
    client = CustomWorkflowClient()
    
    config = {
        "action_type": "placement",
        "stock_code": "00001",
        "company_name": "长和集团",
        "workflow_name": "快速配股评估",
        "description": "对配股事件进行快速评估和市场反应预测",
        "enabled_agents": ["placement", "market"],
        "execution_mode": "parallel",
        "global_context": "长和集团是港股蓝筹股，配股通常用于投资或债务优化。需要快速评估配股条件的合理性。",
        "agent_configs": {
            "placement": {
                "user_question": "这次配股的价格和条件是否公平合理？对投资者有什么影响？",
                "context_prompt": "重点关注配售价相对市价的折让程度、配股规模的合理性、资金用途的透明度和可信度",
                "output_format": "简洁明了的评估结论，包含关键数据和明确建议"
            },
            "market": {
                "user_question": "市场对长和集团这类蓝筹股配股的一般反应如何？预期表现如何？",
                "context_prompt": "分析类似规模和行业公司的配股表现，考虑蓝筹股的特殊性和投资者偏好",
                "output_format": "预期市场反应和建议关注时点"
            }
        }
    }
    
    print("📋 配置:")
    print(json.dumps(config, ensure_ascii=False, indent=2))
    print("\n🚀 执行快速评估...")
    
    result = client.execute_workflow(config)
    
    if "error" in result:
        print(f"❌ 执行失败: {result['error']}")
    else:
        print("✅ 快速评估完成!")
        
        # 显示执行统计
        workflow_result = result['result']['workflow_result']
        metadata = workflow_result.get('workflow_metadata', {})
        print(f"⏱️ 执行模式: {metadata.get('execution_mode', 'unknown')}")
        print(f"📈 完成步骤: {len(metadata.get('completed_steps', []))}")
        
        # 显示质量评分
        quality_metrics = workflow_result.get('quality_metrics', {})
        if quality_metrics and 'confidence_scores' in quality_metrics:
            avg_confidence = sum(quality_metrics['confidence_scores'].values()) / len(quality_metrics['confidence_scores'])
            print(f"🎯 平均置信度: {avg_confidence:.2f}")
    
    print("\n" + "=" * 50 + "\n")
    return result


def example_4_comparative_analysis():
    """示例4: 比较分析工作流"""
    print("📊 示例4: 比较分析工作流")
    print("=" * 50)
    
    client = CustomWorkflowClient()
    
    config = {
        "action_type": "rights_issue",
        "stock_code": "00700",
        "company_name": "腾讯控股",
        "workflow_name": "供股比较分析",
        "description": "将目标公司的供股与同行业公司进行比较分析",
        "enabled_agents": ["market", "rights_issue", "summary"],
        "execution_mode": "sequential",
        "global_context": "将腾讯的供股与阿里巴巴、美团、小米等港股科技公司的类似案例进行比较，评估相对投资价值。",
        "agent_configs": {
            "market": {
                "system_prompt": "你是港股科技行业研究专家，对主要科技公司的资本运作有深入了解。",
                "user_question": "近12个月内，港股科技公司(如阿里巴巴、美团、小米、快手等)有哪些供股或类似融资案例？市场反应如何？",
                "context_prompt": "收集并分析以下信息：1) 类似案例的供股条件和市场表现 2) 投资者参与度和认购情况 3) 供股后股价的短期和中期表现 4) 市场对不同公司供股的接受度差异",
                "output_format": "列表形式的案例对比，包含关键数据和表现总结"
            },
            "rights_issue": {
                "system_prompt": "你是供股比较分析专家，擅长通过对比评估供股条件的相对吸引力。",
                "user_question": "相比市场专家提到的同行业公司案例，腾讯这次供股的条件如何？有什么优势和劣势？",
                "context_prompt": "从多个维度进行比较：1) 供股价折让程度的对比 2) 认购比例和门槛的差异 3) 资金用途的明确性和可信度对比 4) 公司基本面和财务状况的相对优势 5) 供股时机的选择",
                "output_format": "结构化的对比分析，明确指出相对优势和风险点"
            },
            "summary": {
                "system_prompt": "你是投资策略顾问，专门提供基于比较分析的投资建议。",
                "user_question": "基于与同行公司的比较分析，腾讯供股的相对投资价值如何？应该如何选择？",
                "context_prompt": "综合考虑：1) 相对估值优势 2) 供股条件的吸引力排名 3) 风险收益比较 4) 投资时机的选择 5) 资金分配建议",
                "output_format": "明确的投资评级和具体操作建议，包含风险提示"
            }
        }
    }
    
    print("📋 配置:")
    print(json.dumps(config, ensure_ascii=False, indent=2))
    print("\n🚀 执行比较分析...")
    
    result = client.execute_workflow(config)
    
    if "error" in result:
        print(f"❌ 执行失败: {result['error']}")
    else:
        print("✅ 比较分析完成!")
        
        # 显示工作流元数据
        workflow_result = result['result']['workflow_result']
        print(f"🔄 执行模式: {workflow_result['workflow_metadata']['execution_mode']}")
        print(f"📋 完成步骤数: {len(workflow_result['workflow_metadata']['completed_steps'])}")
        
        # 显示各Agent的参与情况
        agent_results = workflow_result.get('agent_results', {})
        print(f"👥 参与Agent: {list(agent_results.keys())}")
    
    print("\n" + "=" * 50 + "\n")
    return result


def example_5_consolidation_focused_analysis():
    """示例5: 专注合股分析"""
    print("🔗 示例5: 专注合股分析")
    print("=" * 50)
    
    client = CustomWorkflowClient()
    
    config = {
        "action_type": "consolidation", 
        "stock_code": "00339",
        "company_name": "中国科创产业投资",
        "workflow_name": "合股影响专项分析",
        "description": "专门分析合股对股价、流动性和投资者的影响",
        "enabled_agents": ["consolidation", "market"],
        "execution_mode": "parallel",
        "global_context": "中国科创产业投资进行合股，需要评估对投资者的影响和后续投资价值。",
        "agent_configs": {
            "consolidation": {
                "system_prompt": "你是合股分析专家，特别了解合股对中小企业的影响机制。",
                "user_question": "分析这次合股对股价、流动性和投资者持股的具体影响",
                "context_prompt": "重点分析：1) 合股比例的合理性 2) 对股价的技术调整影响 3) 流动性变化预期 4) 投资者接受度 5) 合股后的交易活跃度",
                "output_format": "分条列出各项影响，并给出量化预期"
            },
            "market": {
                "system_prompt": "你是中小企业市场分析专家，了解投资者对合股的一般反应。",
                "user_question": "市场对中小企业合股的典型反应是什么？有什么经验规律？",
                "context_prompt": "分析：1) 类似企业合股后的市场表现 2) 投资者参与度变化 3) 机构投资者的态度 4) 合股成功的关键因素",
                "output_format": "经验总结和预期指引"
            }
        }
    }
    
    print("📋 配置:")
    print(json.dumps(config, ensure_ascii=False, indent=2))
    print("\n🚀 执行专项分析...")
    
    result = client.execute_workflow(config)
    
    if "error" in result:
        print(f"❌ 执行失败: {result['error']}")
    else:
        print("✅ 专项分析完成!")
        print(f"🎯 工作流名称: {result['request_summary']['workflow_name']}")
        print(f"📊 分析类型: {result['result']['analysis_type']}")
        
        # 显示质量指标
        quality_metrics = result['result']['workflow_result']['quality_metrics']
        if quality_metrics and 'preliminary_insights' in quality_metrics:
            insights = quality_metrics['preliminary_insights']
            print(f"✅ 成功Agent: {insights.get('successful_agents', 0)}")
            print(f"❌ 失败Agent: {insights.get('failed_agents', 0)}")
    
    print("\n" + "=" * 50 + "\n")
    return result


def run_all_examples():
    """运行所有示例"""
    print("🚀 开始运行自定义工作流示例")
    print("=" * 60)
    
    examples = [
        example_1_basic_four_agent_analysis,
        example_2_deep_rights_issue_analysis,
        example_3_quick_placement_assessment,
        example_4_comparative_analysis,
        example_5_consolidation_focused_analysis
    ]
    
    results = []
    
    for i, example_func in enumerate(examples, 1):
        print(f"\n🔢 运行示例 {i}/{len(examples)}")
        try:
            result = example_func()
            results.append(result)
        except Exception as e:
            print(f"❌ 示例 {i} 执行失败: {str(e)}")
            results.append({"error": str(e)})
        
        print("⏱️ 等待3秒后继续...")
        import time
        time.sleep(3)
    
    print("\n" + "=" * 60)
    print("📊 所有示例执行完成!")
    
    # 统计结果
    success_count = len([r for r in results if "error" not in r])
    print(f"✅ 成功: {success_count}/{len(results)}")
    print(f"❌ 失败: {len(results) - success_count}/{len(results)}")
    
    return results


if __name__ == "__main__":
    print("🎯 HKEX多Agent系统 - 自定义工作流示例")
    print("=" * 60)
    print("选择要运行的示例:")
    print("1. 基础四Agent分析")
    print("2. 深度供股分析") 
    print("3. 快速配股评估")
    print("4. 比较分析工作流")
    print("5. 专注合股分析")
    print("6. 运行所有示例")
    print("0. 退出")
    
    while True:
        try:
            choice = input("\n请输入选择 (0-6): ").strip()
            
            if choice == "0":
                print("👋 再见!")
                break
            elif choice == "1":
                example_1_basic_four_agent_analysis()
            elif choice == "2":
                example_2_deep_rights_issue_analysis()
            elif choice == "3":
                example_3_quick_placement_assessment()
            elif choice == "4":
                example_4_comparative_analysis()
            elif choice == "5":
                example_5_consolidation_focused_analysis()
            elif choice == "6":
                run_all_examples()
            else:
                print("❌ 无效选择，请输入 0-6")
                
        except KeyboardInterrupt:
            print("\n👋 用户中断，再见!")
            break
        except Exception as e:
            print(f"❌ 执行出错: {str(e)}")
