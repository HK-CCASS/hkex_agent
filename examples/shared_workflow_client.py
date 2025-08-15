"""
三Agent工作流分享客户端
包含供股、配股、总结专家的工作流配置和执行示例

这个模块演示如何使用预定义的三Agent模板进行分析，
支持不同复杂度和执行模式的工作流配置。

作者: HKEX分析团队
版本: 1.0.0
"""

import requests
import json
import time
from typing import Dict, List, Any, Optional
from datetime import datetime
import os


class TripleAgentWorkflowClient:
    """三Agent工作流客户端"""
    
    def __init__(self, base_url: str = "http://localhost:8168"):
        """
        初始化客户端
        
        Args:
            base_url: API服务器地址
        """
        self.base_url = base_url
        self.session = requests.Session()
        self.session.headers.update({
            'Content-Type': 'application/json',
            'User-Agent': 'HKEX-TripleAgent-Client/1.0.0'
        })
        
        # 加载模板
        self.templates = self._load_templates()
    
    def _load_templates(self) -> Dict[str, Any]:
        """加载工作流模板"""
        try:
            template_path = os.path.join(os.path.dirname(__file__), 'shared_workflow_templates.json')
            with open(template_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            print(f"警告：无法加载模板文件: {e}")
            return {}
    
    def list_templates(self) -> List[str]:
        """列出可用的工作流模板"""
        if 'workflow_templates' in self.templates:
            return list(self.templates['workflow_templates'].keys())
        return []
    
    def get_template(self, template_name: str) -> Optional[Dict[str, Any]]:
        """获取指定模板的配置"""
        if 'workflow_templates' in self.templates:
            return self.templates['workflow_templates'].get(template_name)
        return None
    
    def customize_template(self, 
                          template_name: str,
                          stock_code: str,
                          company_name: str,
                          action_type: str = "rights_issue",
                          custom_params: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
        """
        自定义模板参数
        
        Args:
            template_name: 模板名称
            stock_code: 股票代码
            company_name: 公司名称
            action_type: 行动类型
            custom_params: 自定义参数字典
            
        Returns:
            自定义后的配置
        """
        template = self.get_template(template_name)
        if not template:
            raise ValueError(f"模板 {template_name} 不存在")
        
        config = template['config'].copy()
        
        # 基础参数替换
        config['stock_code'] = stock_code
        config['company_name'] = company_name
        config['action_type'] = action_type
        config['workflow_name'] = f"{template['name']} - {stock_code}"
        
        # 自定义参数替换
        if custom_params and template_name == 'custom_triple_agent':
            config_str = json.dumps(config)
            for key, value in custom_params.items():
                config_str = config_str.replace(f"{{{key}}}", value)
            config = json.loads(config_str)
        
        return config
    
    def execute_workflow(self, config: Dict[str, Any]) -> Dict[str, Any]:
        """
        执行工作流
        
        Args:
            config: 工作流配置
            
        Returns:
            执行结果
        """
        url = f"{self.base_url}/api/v1/analyze/custom-workflow"
        
        try:
            print(f"🚀 开始执行工作流: {config.get('workflow_name', 'Unknown')}")
            print(f"📊 股票代码: {config.get('stock_code', 'Unknown')}")
            print(f"🔧 执行模式: {config.get('execution_mode', 'Unknown')}")
            print(f"👥 Agent列表: {', '.join(config.get('enabled_agents', []))}")
            
            start_time = time.time()
            response = self.session.post(url, json=config, timeout=300)
            end_time = time.time()
            
            response.raise_for_status()
            result = response.json()
            
            print(f"✅ 工作流执行完成，耗时: {end_time - start_time:.2f}秒")
            return result
            
        except requests.exceptions.RequestException as e:
            error_msg = f"API请求失败: {str(e)}"
            print(f"❌ {error_msg}")
            return {"error": error_msg}
        except Exception as e:
            error_msg = f"执行失败: {str(e)}"
            print(f"❌ {error_msg}")
            return {"error": error_msg}
    
    def execute_template(self,
                        template_name: str,
                        stock_code: str,
                        company_name: str,
                        action_type: str = "rights_issue",
                        custom_params: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
        """
        执行模板工作流
        
        Args:
            template_name: 模板名称
            stock_code: 股票代码
            company_name: 公司名称
            action_type: 行动类型
            custom_params: 自定义参数
            
        Returns:
            执行结果
        """
        try:
            config = self.customize_template(
                template_name, stock_code, company_name, action_type, custom_params
            )
            return self.execute_workflow(config)
        except Exception as e:
            return {"error": str(e)}
    
    def analyze_results(self, result: Dict[str, Any]) -> None:
        """
        分析和展示结果
        
        Args:
            result: 工作流执行结果
        """
        if "error" in result:
            print(f"❌ 执行失败: {result['error']}")
            return
        
        print("\n" + "="*60)
        print("📊 工作流执行结果分析")
        print("="*60)
        
        # 基础信息
        if 'request_summary' in result:
            summary = result['request_summary']
            print(f"📋 工作流名称: {summary.get('workflow_name', 'Unknown')}")
            print(f"🏢 分析对象: {summary.get('company_name', '')} ({summary.get('stock_code', '')})")
            print(f"📈 行动类型: {summary.get('action_type', 'Unknown')}")
            print(f"⚙️ 执行模式: {summary.get('execution_mode', 'Unknown')}")
            print(f"👥 使用Agent: {', '.join(summary.get('enabled_agents', []))}")
        
        # 工作流结果
        if 'result' in result and 'workflow_result' in result['result']:
            workflow_result = result['result']['workflow_result']
            
            # 执行状态
            print(f"\n🔄 执行状态: {workflow_result.get('workflow_status', 'Unknown')}")
            
            # Agent结果
            agent_results = workflow_result.get('agent_results', {})
            print(f"\n👥 Agent执行结果 ({len(agent_results)}个):")
            
            for agent_name, agent_result in agent_results.items():
                print(f"\n🤖 {agent_name.upper()}:")
                
                if 'error' in agent_result:
                    print(f"   ❌ 错误: {agent_result['error']}")
                    continue
                
                # 显示分析结果
                if 'custom_analysis' in agent_result:
                    analysis = agent_result['custom_analysis']
                    print(f"   📋 分析结果: {analysis[:200]}...")
                
                if 'analysis_result' in agent_result:
                    analysis = agent_result['analysis_result']
                    print(f"   📈 标准分析: {analysis[:200]}...")
                
                # 显示执行时间
                if 'execution_time' in agent_result:
                    print(f"   ⏱️ 执行时间: {agent_result['execution_time']:.2f}秒")
            
            # 质量指标
            quality_metrics = workflow_result.get('quality_metrics', {})
            if quality_metrics:
                print(f"\n📈 质量评估:")
                
                if 'preliminary_insights' in quality_metrics:
                    insights = quality_metrics['preliminary_insights']
                    print(f"   🎯 质量评分: {insights.get('quality_score', 0):.2f}")
                    print(f"   ✅ 成功Agent: {insights.get('successful_agents', 0)}")
                    print(f"   ❌ 失败Agent: {insights.get('failed_agents', 0)}")
                
                if 'confidence_scores' in quality_metrics:
                    scores = quality_metrics['confidence_scores']
                    print(f"   🔍 置信度分数:")
                    for agent, score in scores.items():
                        print(f"      {agent}: {score:.2f}")
        
        print("\n" + "="*60)


def example_basic_analysis():
    """示例1: 基础三Agent分析"""
    print("🔥 示例1: 基础三Agent分析")
    print("="*50)
    
    client = TripleAgentWorkflowClient()
    
    result = client.execute_template(
        template_name="basic_triple_agent",
        stock_code="00700",
        company_name="腾讯控股",
        action_type="rights_issue"
    )
    
    client.analyze_results(result)
    return result


def example_advanced_analysis():
    """示例2: 深度三Agent分析"""
    print("🔍 示例2: 深度三Agent分析")
    print("="*50)
    
    client = TripleAgentWorkflowClient()
    
    result = client.execute_template(
        template_name="advanced_triple_agent",
        stock_code="00700",
        company_name="腾讯控股",
        action_type="rights_issue"
    )
    
    client.analyze_results(result)
    return result


def example_parallel_analysis():
    """示例3: 并行三Agent分析"""
    print("⚡ 示例3: 并行三Agent快速分析")
    print("="*50)
    
    client = TripleAgentWorkflowClient()
    
    result = client.execute_template(
        template_name="parallel_triple_agent",
        stock_code="00700",
        company_name="腾讯控股",
        action_type="rights_issue"
    )
    
    client.analyze_results(result)
    return result


def example_custom_analysis():
    """示例4: 自定义三Agent分析"""
    print("🎨 示例4: 自定义三Agent分析")
    print("="*50)
    
    client = TripleAgentWorkflowClient()
    
    # 自定义参数
    custom_params = {
        "action_type": "rights_issue",
        "stock_code": "00939",
        "company_name": "建设银行",
        "execution_mode": "sequential",
        "global_context": "建设银行作为大型国有银行，其供股对金融板块有重要影响。需要特别关注监管要求和资本充足率影响。",
        
        # 供股专家配置
        "rights_issue_system_prompt": "你是银行业供股分析专家，深度了解银行业监管和资本要求。",
        "rights_issue_question": "请分析银行供股的监管背景和资本充足率影响",
        "rights_issue_context": "重点关注：巴塞尔协议要求、核心一级资本比率、监管批准程序",
        "rights_issue_format": "银行业专业分析报告格式",
        
        # 配股专家配置
        "placement_system_prompt": "你是银行股配售专家，了解机构投资者对银行股的配置策略。",
        "placement_question": "请评估银行股配售对机构投资者的吸引力",
        "placement_context": "考虑：股息收益率、估值水平、监管稳定性、行业前景",
        "placement_format": "机构投资者配置建议",
        
        # 总结专家配置
        "summary_system_prompt": "你是银行业投资顾问，为银行股投资者提供专业建议。",
        "summary_question": "请给出银行供股的综合投资建议",
        "summary_context": "综合考虑：银行业周期、利率环境、监管政策、估值水平",
        "summary_format": "银行股投资决策报告"
    }
    
    result = client.execute_template(
        template_name="custom_triple_agent",
        stock_code="00939",
        company_name="建设银行",
        action_type="rights_issue",
        custom_params=custom_params
    )
    
    client.analyze_results(result)
    return result


def example_batch_analysis():
    """示例5: 批量分析多只股票"""
    print("📊 示例5: 批量三Agent分析")
    print("="*50)
    
    client = TripleAgentWorkflowClient()
    
    # 股票列表
    stocks = [
        {"code": "00700", "name": "腾讯控股", "type": "rights_issue"},
        {"code": "00941", "name": "中国移动", "type": "rights_issue"},
        {"code": "02318", "name": "中国平安", "type": "placement"}
    ]
    
    results = []
    for stock in stocks:
        print(f"\n🔄 分析 {stock['name']} ({stock['code']})...")
        
        result = client.execute_template(
            template_name="basic_triple_agent",
            stock_code=stock['code'],
            company_name=stock['name'],
            action_type=stock['type']
        )
        
        results.append({
            'stock': stock,
            'result': result
        })
        
        # 简化结果显示
        if 'error' not in result:
            workflow_result = result.get('result', {}).get('workflow_result', {})
            quality_score = workflow_result.get('quality_metrics', {}).get('preliminary_insights', {}).get('quality_score', 0)
            print(f"   ✅ 完成，质量评分: {quality_score:.2f}")
        else:
            print(f"   ❌ 失败: {result['error']}")
        
        # 避免请求过快
        time.sleep(2)
    
    # 汇总结果
    print(f"\n📈 批量分析汇总:")
    successful = len([r for r in results if 'error' not in r['result']])
    print(f"   总计: {len(results)} 只股票")
    print(f"   成功: {successful} 只")
    print(f"   失败: {len(results) - successful} 只")
    
    return results


def show_available_templates():
    """显示可用模板"""
    print("📋 可用的三Agent工作流模板:")
    print("="*50)
    
    client = TripleAgentWorkflowClient()
    templates = client.list_templates()
    
    for i, template_name in enumerate(templates, 1):
        template = client.get_template(template_name)
        if template:
            print(f"{i}. {template['name']}")
            print(f"   描述: {template['description']}")
            config = template['config']
            print(f"   Agent: {', '.join(config['enabled_agents'])}")
            print(f"   模式: {config['execution_mode']}")
            print()


def main():
    """主函数 - 交互式菜单"""
    print("🎯 HKEX三Agent工作流分享客户端")
    print("="*60)
    print("选择要运行的示例:")
    print("1. 基础三Agent分析")
    print("2. 深度三Agent分析")
    print("3. 并行三Agent分析")
    print("4. 自定义三Agent分析")
    print("5. 批量分析多只股票")
    print("6. 查看可用模板")
    print("0. 退出")
    
    while True:
        try:
            choice = input("\n请输入选择 (0-6): ").strip()
            
            if choice == "0":
                print("👋 再见!")
                break
            elif choice == "1":
                example_basic_analysis()
            elif choice == "2":
                example_advanced_analysis()
            elif choice == "3":
                example_parallel_analysis()
            elif choice == "4":
                example_custom_analysis()
            elif choice == "5":
                example_batch_analysis()
            elif choice == "6":
                show_available_templates()
            else:
                print("❌ 无效选择，请输入 0-6")
                
        except KeyboardInterrupt:
            print("\n👋 用户中断，再见!")
            break
        except Exception as e:
            print(f"❌ 执行出错: {str(e)}")


if __name__ == "__main__":
    main()