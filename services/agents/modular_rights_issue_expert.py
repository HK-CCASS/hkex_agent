#!/usr/bin/env python3
"""
模块化供股信息提取专家
基于能力拆分设计：每个模块专门的提示词和提问句子
"""

import logging
from typing import Dict, Any, List
from services.llm.siliconflow_chat import SiliconFlowChatClient, ChatMessage

logger = logging.getLogger(__name__)


class ModularRightsIssueExpert:
    """模块化供股信息提取专家"""
    
    def __init__(self):
        self.llm_client = SiliconFlowChatClient()
        
        # 定义各模块的专门能力
        self.modules = {
            "financial_figures": FinancialFiguresExtractor(),
            "share_details": ShareDetailsExtractor(),
            "dates_timeline": DatesTimelineExtractor(),
            "approval_process": ApprovalProcessExtractor(),
            "subscription_procedures": SubscriptionProceduresExtractor()
        }
    
    async def extract_rights_info(self, structured_data: Dict, documents: List[Dict]) -> Dict[str, Any]:
        """模块化提取供股信息"""
        results = {}
        
        for module_name, extractor in self.modules.items():
            logger.info(f"执行{module_name}模块提取...")
            try:
                module_result = await extractor.extract(
                    structured_data=structured_data,
                    documents=documents,
                    llm_client=self.llm_client
                )
                results[module_name] = module_result
                logger.info(f"{module_name}模块提取完成")
            except Exception as e:
                logger.error(f"{module_name}模块提取失败: {e}")
                results[module_name] = {}
        
        return self._merge_results(results)
    
    def _merge_results(self, module_results: Dict[str, Any]) -> Dict[str, Any]:
        """合并各模块结果为最终格式"""
        # 合并为23字段格式
        merged = {
            "core_elements": {},
            "financial_impact": {},
            "process_arrangements": {}
        }
        
        # 从各模块结果中提取和映射
        if "financial_figures" in module_results:
            financial = module_results["financial_figures"]
            merged["financial_impact"].update({
                "total_fundraising": financial.get("fundraising_amount", "信息不足"),
                "nav_change": financial.get("nav_impact", "信息不足"),
                "capital_structure_change": financial.get("structure_change", "信息不足")
            })
        
        if "share_details" in module_results:
            shares = module_results["share_details"]
            merged["core_elements"].update({
                "total_rights_shares": shares.get("total_shares", "信息不足"),
                "rights_shares_nav": shares.get("nav_per_share", "信息不足"),
                "share_consolidation": shares.get("consolidation", "信息不足"),
                "trading_unit_change": shares.get("unit_change", "信息不足")
            })
        
        if "approval_process" in module_results:
            approval = module_results["approval_process"]
            merged["process_arrangements"].update({
                "approval_status": approval.get("status", "信息不足"),
                "underwriting_arrangements": approval.get("underwriting", "信息不足")
            })
        
        return merged


class FinancialFiguresExtractor:
    """财务数据提取器"""
    
    async def extract(self, structured_data: Dict, documents: List[Dict], llm_client) -> Dict[str, Any]:
        """提取财务相关数据"""
        
        # 筛选财务相关文档内容
        financial_content = self._filter_financial_content(documents)
        
        # 专门的财务提取提示词
        prompt = f"""
你是专业的财务分析师，专门从供股文档中提取财务数据。

文档内容：
{financial_content}

请回答以下财务问题（JSON格式）：

1. 募集资金总额是多少？（寻找"所得款项净额"、"筹款"、"million"等关键词）
2. 募集资金用途是什么？（寻找"用于"、"用途"、"投资"等）
3. 对每股净资产有什么影响？（寻找"净资产"、"NAV"等）
4. 股本结构如何变动？（寻找"股本"、"已发行股本"等）

输出格式：
{{
  "fundraising_amount": "具体金额和用途",
  "nav_impact": "净资产影响描述",
  "structure_change": "股本结构变动描述"
}}

只基于文档内容回答，没有信息时返回"信息不足"。
"""
        
        response = await llm_client.chat(
            messages=[ChatMessage(role="user", content=prompt)],
            temperature=0.1,
            max_tokens=800
        )
        
        return self._parse_response(response.content)
    
    def _filter_financial_content(self, documents: List[Dict]) -> str:
        """筛选财务相关文档内容"""
        financial_keywords = ["募集", "筹款", "资金", "净额", "million", "港元", "用途", "投资"]
        
        relevant_content = []
        for doc in documents[:10]:  # 检查前10个文档
            content = doc.get("content", "")
            if any(keyword in content for keyword in financial_keywords):
                relevant_content.append(content[:800])  # 每个文档最多800字符
        
        return "\n\n".join(relevant_content[:5])  # 最多5个相关片段
    
    def _parse_response(self, response: str) -> Dict[str, Any]:
        """解析LLM响应"""
        try:
            import json
            cleaned = response.strip().replace('```json', '').replace('```', '')
            return json.loads(cleaned)
        except:
            return {}


class ShareDetailsExtractor:
    """股份详情提取器"""
    
    async def extract(self, structured_data: Dict, documents: List[Dict], llm_client) -> Dict[str, Any]:
        """提取股份相关详情"""
        
        share_content = self._filter_share_content(documents)
        
        prompt = f"""
你是专业的股份分析师，专门从供股文档中提取股份详情。

文档内容：
{share_content}

请回答以下股份问题（JSON格式）：

1. 供股股份的具体数量是多少？（寻找具体数字+"股"、"shares"、"million shares"等）
2. 每股供股股份的净值是多少？（寻找"净值"、"NAV"、"net asset value"等）
3. 是否涉及股份合并？（寻找"合并"、"consolidation"等）
4. 是否更改每手买卖单位？（寻找"买卖单位"、"trading unit"等）

输出格式：
{{
  "total_shares": "具体股份数量",
  "nav_per_share": "每股净值",
  "consolidation": "是否合并",
  "unit_change": "是否变更买卖单位"
}}

只基于文档内容回答，没有信息时返回"信息不足"。
"""
        
        response = await llm_client.chat(
            messages=[ChatMessage(role="user", content=prompt)],
            temperature=0.1,
            max_tokens=600
        )
        
        return self._parse_response(response.content)
    
    def _filter_share_content(self, documents: List[Dict]) -> str:
        """筛选股份相关内容"""
        share_keywords = ["股份", "shares", "million", "数量", "净值", "NAV", "合并", "买卖单位"]
        
        relevant_content = []
        for doc in documents[:10]:
            content = doc.get("content", "")
            if any(keyword in content for keyword in share_keywords):
                relevant_content.append(content[:600])
        
        return "\n\n".join(relevant_content[:5])
    
    def _parse_response(self, response: str) -> Dict[str, Any]:
        """解析LLM响应"""
        try:
            import json
            cleaned = response.strip().replace('```json', '').replace('```', '')
            return json.loads(cleaned)
        except:
            return {}


class DatesTimelineExtractor:
    """日期时间线提取器"""
    
    async def extract(self, structured_data: Dict, documents: List[Dict], llm_client) -> Dict[str, Any]:
        """提取关键日期信息"""
        
        dates_content = self._filter_dates_content(documents)
        
        prompt = f"""
你是专业的时间安排分析师，专门从供股文档中提取重要日期。

已知数据库日期：
- 除权日: {structured_data.get('ex_rights_date', '')}
- 供股交易期: {structured_data.get('rights_trading_start', '')} 至 {structured_data.get('rights_trading_end', '')}

文档内容：
{dates_content}

请回答以下日期问题（JSON格式）：

1. 股权登记日是什么时候？（寻找"记录日期"、"登记日"、"record date"等）
2. 认购截止日期是什么时候？（寻找"截止"、"deadline"、"最后"等）
3. 结果公布日期是什么时候？（寻找"结果"、"公布"、"announcement"等）

输出格式：
{{
  "record_date": "股权登记日",
  "subscription_deadline": "认购截止日",
  "result_date": "结果公布日"
}}

优先使用数据库日期，文档补充缺失信息。
"""
        
        response = await llm_client.chat(
            messages=[ChatMessage(role="user", content=prompt)],
            temperature=0.1,
            max_tokens=400
        )
        
        return self._parse_response(response.content)
    
    def _filter_dates_content(self, documents: List[Dict]) -> str:
        """筛选日期相关内容"""
        date_keywords = ["日期", "date", "截止", "deadline", "登记", "record", "公布", "announcement"]
        
        relevant_content = []
        for doc in documents[:8]:
            content = doc.get("content", "")
            if any(keyword in content for keyword in date_keywords):
                relevant_content.append(content[:400])
        
        return "\n\n".join(relevant_content[:4])
    
    def _parse_response(self, response: str) -> Dict[str, Any]:
        """解析LLM响应"""
        try:
            import json
            cleaned = response.strip().replace('```json', '').replace('```', '')
            return json.loads(cleaned)
        except:
            return {}


class ApprovalProcessExtractor:
    """审批流程提取器"""
    
    async def extract(self, structured_data: Dict, documents: List[Dict], llm_client) -> Dict[str, Any]:
        """提取审批相关信息"""
        
        approval_content = self._filter_approval_content(documents)
        
        prompt = f"""
你是专业的公司治理分析师，专门从供股文档中提取审批流程信息。

已知状态：{structured_data.get('status', '')}

文档内容：
{approval_content}

请回答以下审批问题（JSON格式）：

1. 供股的审批状态如何？（寻找"董事会"、"股东大会"、"批准"、"通过"、"完成"等）
2. 包销安排是什么？（寻找"包销"、"非包销"、"underwriting"、"配售"等）
3. 是否有包销商？（寻找"包销商"、"underwriter"、"代理"等）

输出格式：
{{
  "status": "详细审批状态",
  "underwriting": "包销安排描述",
  "underwriter": "包销商信息"
}}

基于文档内容回答，结合已知状态信息。
"""
        
        response = await llm_client.chat(
            messages=[ChatMessage(role="user", content=prompt)],
            temperature=0.1,
            max_tokens=500
        )
        
        return self._parse_response(response.content)
    
    def _filter_approval_content(self, documents: List[Dict]) -> str:
        """筛选审批相关内容"""
        approval_keywords = ["董事会", "股东", "批准", "通过", "包销", "underwriting", "代理", "完成"]
        
        relevant_content = []
        for doc in documents[:8]:
            content = doc.get("content", "")
            if any(keyword in content for keyword in approval_keywords):
                relevant_content.append(content[:500])
        
        return "\n\n".join(relevant_content[:4])
    
    def _parse_response(self, response: str) -> Dict[str, Any]:
        """解析LLM响应"""
        try:
            import json
            cleaned = response.strip().replace('```json', '').replace('```', '')
            return json.loads(cleaned)
        except:
            return {}


class SubscriptionProceduresExtractor:
    """认购程序提取器"""
    
    async def extract(self, structured_data: Dict, documents: List[Dict], llm_client) -> Dict[str, Any]:
        """提取认购程序信息"""
        
        procedure_content = self._filter_procedure_content(documents)
        
        prompt = f"""
你是专业的投资程序分析师，专门从供股文档中提取认购程序信息。

文档内容：
{procedure_content}

请回答以下程序问题（JSON格式）：

1. 认购手续是什么？（寻找"认购"、"申请"、"手续"、"程序"、"通知书"等）
2. 缴款方式如何？（寻找"缴款"、"支付"、"payment"、"银行"等）
3. 未认购股份如何处理？（寻找"未认购"、"放弃"、"注销"、"转售"等）
4. 有效接纳情况如何？（寻找"接纳"、"有效"、"acceptance"等）

输出格式：
{{
  "procedures": "认购手续详情",
  "payment": "缴款方式",
  "unsubscribed": "未认购处理",
  "acceptance": "接纳情况"
}}

基于文档内容提供详细程序信息。
"""
        
        response = await llm_client.chat(
            messages=[ChatMessage(role="user", content=prompt)],
            temperature=0.1,
            max_tokens=600
        )
        
        return self._parse_response(response.content)
    
    def _filter_procedure_content(self, documents: List[Dict]) -> str:
        """筛选程序相关内容"""
        procedure_keywords = ["认购", "申请", "手续", "程序", "通知书", "缴款", "接纳", "放弃"]
        
        relevant_content = []
        for doc in documents[:8]:
            content = doc.get("content", "")
            if any(keyword in content for keyword in procedure_keywords):
                relevant_content.append(content[:500])
        
        return "\n\n".join(relevant_content[:4])
    
    def _parse_response(self, response: str) -> Dict[str, Any]:
        """解析LLM响应"""
        try:
            import json
            cleaned = response.strip().replace('```json', '').replace('```', '')
            return json.loads(cleaned)
        except:
            return {}
