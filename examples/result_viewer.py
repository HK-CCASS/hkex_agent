"""
分析结果查看器
用于查看和导出自定义工作流的分析结果
"""

import json
import os
from datetime import datetime
from typing import Dict, Any
import requests


class AnalysisResultViewer:
    """分析结果查看器"""
    
    def __init__(self, base_url: str = "http://localhost:8168"):
        self.base_url = base_url
        self.results_dir = "analysis_results"
        self.ensure_results_dir()
    
    def ensure_results_dir(self):
        """确保结果目录存在"""
        if not os.path.exists(self.results_dir):
            os.makedirs(self.results_dir)
            print(f"📁 创建结果目录: {self.results_dir}")
    
    def save_result(self, result: Dict[str, Any], workflow_name: str = None) -> str:
        """保存分析结果到文件"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        if workflow_name:
            filename = f"{timestamp}_{workflow_name}.json"
        else:
            filename = f"{timestamp}_analysis_result.json"
        
        filepath = os.path.join(self.results_dir, filename)
        
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(result, f, ensure_ascii=False, indent=2)
        
        print(f"💾 结果已保存到: {filepath}")
        return filepath
    
    def format_agent_result(self, agent_name: str, agent_result: Dict[str, Any]) -> str:
        """格式化单个Agent结果"""
        output = f"\n{'='*50}\n"
        output += f"🤖 {agent_name.upper()} AGENT 分析结果\n"
        output += f"{'='*50}\n"
        
        if 'error' in agent_result:
            output += f"❌ 错误: {agent_result['error']}\n"
            return output
        
        # 自定义分析结果
        if 'custom_analysis' in agent_result:
            output += f"📋 自定义分析:\n{agent_result['custom_analysis']}\n\n"
        
        # 标准分析结果
        if 'analysis_result' in agent_result:
            output += f"📊 标准分析:\n{agent_result['analysis_result']}\n\n"
        
        # 执行信息
        if 'execution_time' in agent_result:
            output += f"⏱️ 执行时间: {agent_result['execution_time']:.2f}秒\n"
        
        if 'agent_metadata' in agent_result:
            metadata = agent_result['agent_metadata']
            output += f"🔧 Agent信息:\n"
            output += f"   - 名称: {metadata.get('agent_name', 'Unknown')}\n"
            output += f"   - 角色: {metadata.get('role', 'Unknown')}\n"
            output += f"   - 状态: {metadata.get('status', 'Unknown')}\n"
        
        return output
    
    def display_full_result(self, result: Dict[str, Any]):
        """显示完整的分析结果"""
        print("\n" + "="*80)
        print("🎯 HKEX 多Agent分析系统 - 完整结果报告")
        print("="*80)
        
        # 基本信息
        if 'request_summary' in result:
            summary = result['request_summary']
            print(f"\n📋 请求摘要:")
            print(f"   工作流名称: {summary.get('workflow_name', 'Unknown')}")
            print(f"   行动类型: {summary.get('action_type', 'Unknown')}")
            print(f"   股票代码: {summary.get('stock_code', 'Unknown')}")
            print(f"   执行模式: {summary.get('execution_mode', 'Unknown')}")
            print(f"   启用Agent: {summary.get('enabled_agents', [])}")
        
        # 工作流结果
        if 'result' in result and 'workflow_result' in result['result']:
            workflow_result = result['result']['workflow_result']
            
            print(f"\n🔄 工作流状态: {workflow_result.get('workflow_status', 'Unknown')}")
            
            # Agent结果
            if 'agent_results' in workflow_result:
                agent_results = workflow_result['agent_results']
                print(f"\n👥 参与Agent数量: {len(agent_results)}")
                
                for agent_name, agent_result in agent_results.items():
                    formatted_result = self.format_agent_result(agent_name, agent_result)
                    print(formatted_result)
            
            # 质量指标
            if 'quality_metrics' in workflow_result:
                quality_metrics = workflow_result['quality_metrics']
                print(f"\n📈 质量评估:")
                
                if 'preliminary_insights' in quality_metrics:
                    insights = quality_metrics['preliminary_insights']
                    print(f"   质量评分: {insights.get('quality_score', 'N/A')}")
                    print(f"   成功Agent: {insights.get('successful_agents', 0)}")
                    print(f"   失败Agent: {insights.get('failed_agents', 0)}")
                
                if 'confidence_scores' in quality_metrics:
                    scores = quality_metrics['confidence_scores']
                    print(f"   置信度分数: {scores}")
            
            # 工作流元数据
            if 'workflow_metadata' in workflow_result:
                metadata = workflow_result['workflow_metadata']
                print(f"\n🔧 执行元数据:")
                print(f"   执行模式: {metadata.get('execution_mode', 'Unknown')}")
                print(f"   完成步骤: {len(metadata.get('completed_steps', []))}")
                print(f"   总执行时间: {metadata.get('total_execution_time', 'Unknown')}")
        
        print("\n" + "="*80)
    
    def execute_and_view(self, workflow_config: Dict[str, Any]) -> Dict[str, Any]:
        """执行工作流并查看结果"""
        print("🚀 执行工作流...")
        
        # 执行工作流
        url = f"{self.base_url}/api/v1/analyze/custom-workflow"
        
        try:
            response = requests.post(url, json=workflow_config)
            response.raise_for_status()
            result = response.json()
            
            # 显示结果
            self.display_full_result(result)
            
            # 保存结果
            workflow_name = workflow_config.get('workflow_name', 'custom_workflow')
            self.save_result(result, workflow_name)
            
            return result
            
        except requests.exceptions.RequestException as e:
            error_result = {"error": f"请求失败: {str(e)}"}
            print(f"❌ 执行失败: {error_result['error']}")
            return error_result
    
    def load_saved_result(self, filename: str) -> Dict[str, Any]:
        """加载已保存的结果"""
        filepath = os.path.join(self.results_dir, filename)
        
        if not os.path.exists(filepath):
            print(f"❌ 文件不存在: {filepath}")
            return {}
        
        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                result = json.load(f)
            
            print(f"📂 加载结果文件: {filepath}")
            self.display_full_result(result)
            return result
            
        except Exception as e:
            print(f"❌ 加载文件失败: {str(e)}")
            return {}
    
    def list_saved_results(self):
        """列出所有保存的结果"""
        if not os.path.exists(self.results_dir):
            print("📁 结果目录不存在")
            return []
        
        files = [f for f in os.listdir(self.results_dir) if f.endswith('.json')]
        files.sort(reverse=True)  # 最新的在前
        
        print(f"\n📁 已保存的分析结果 ({len(files)} 个文件):")
        print("-" * 60)
        
        for i, filename in enumerate(files, 1):
            filepath = os.path.join(self.results_dir, filename)
            mtime = datetime.fromtimestamp(os.path.getmtime(filepath))
            size = os.path.getsize(filepath)
            
            print(f"{i:2d}. {filename}")
            print(f"    修改时间: {mtime.strftime('%Y-%m-%d %H:%M:%S')}")
            print(f"    文件大小: {size:,} bytes")
            print()
        
        return files


def quick_analysis_example():
    """快速分析示例"""
    viewer = AnalysisResultViewer()
    
    # 简单的供股分析配置
    config = {
        "action_type": "rights_issue",
        "stock_code": "00339",
        "company_name": "中国科创产业投资",
        "workflow_name": "快速供股分析",
        "description": "对00339进行快速供股分析",
        "enabled_agents": ["rights_issue", "market"],
        "execution_mode": "parallel",
        "max_retries": 2
    }
    
    print("🎯 执行快速分析示例")
    result = viewer.execute_and_view(config)
    return result


if __name__ == "__main__":
    viewer = AnalysisResultViewer()
    
    print("🎯 HKEX 分析结果查看器")
    print("=" * 50)
    print("1. 执行快速分析示例")
    print("2. 查看已保存的结果")
    print("3. 列出所有保存的结果")
    print("0. 退出")
    
    while True:
        try:
            choice = input("\n请选择 (0-3): ").strip()
            
            if choice == "0":
                print("👋 再见!")
                break
            elif choice == "1":
                quick_analysis_example()
            elif choice == "2":
                files = viewer.list_saved_results()
                if files:
                    try:
                        file_index = int(input("请输入文件编号: ")) - 1
                        if 0 <= file_index < len(files):
                            viewer.load_saved_result(files[file_index])
                        else:
                            print("❌ 无效的文件编号")
                    except ValueError:
                        print("❌ 请输入有效的数字")
            elif choice == "3":
                viewer.list_saved_results()
            else:
                print("❌ 无效选择，请输入 0-3")
                
        except KeyboardInterrupt:
            print("\n👋 用户中断，再见!")
            break
        except Exception as e:
            print(f"❌ 执行出错: {str(e)}")
