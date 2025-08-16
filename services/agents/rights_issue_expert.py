"""
供股专家Agent模块 - 简化版

这个模块实现了HKEX多Agent分析系统中的供股专家Agent的简化版本。
专注于核心功能：ClickHouse数据查询、向量搜索和LLM分析。

主要功能：
- ClickHouse结构化数据查询
- 向量搜索相关文档
- LLM智能分析处理

核心简化：
- 移除复杂的财务计算工具
- 简化输出结构为核心字段
- 去除过度复杂的重试机制
- 保留基础的异步处理能力

作者: HKEX分析团队
版本: 4.0.0 (简化版)
"""

import logging
from datetime import datetime
from typing import Dict, List, Any, Optional

from services.agents.base_agent import BaseExpertAgent, AgentCapability, AgentTask, AgentRole
from services.tools import ClickHouseQueryTool
from services.tools.enhanced_vector_search_tool import EnhancedVectorSearchTool
from services.llm.siliconflow_chat import SiliconFlowChatClient, ChatMessage
from services.utils import to_clickhouse_format, to_milvus_format

logger = logging.getLogger(__name__)


class RightsIssueExpert(BaseExpertAgent):
    """
    供股专家Agent - 简化版
    
    专注于核心功能的简化版供股专家Agent：
    1. 从ClickHouse获取结构化供股数据
    2. 通过向量搜索获取相关文档
    3. 使用LLM进行智能分析
    
    简化特性：
    - 去除复杂的财务计算
    - 简化输出结构
    - 保留核心的数据查询和AI分析能力
    - 异步处理支持
    """

    def __init__(self):
        """初始化简化版供股专家Agent"""
        agent_id = "rights_issue_expert"
        role = AgentRole.RIGHTS_ISSUE_EXPERT
        name = "供股专家Agent(简化版)"
        description = "专门查询供股数据和进行AI分析的简化版专家Agent"

        super().__init__(agent_id, role, name, description)

        # 初始化核心工具
        self.db_tool = ClickHouseQueryTool()
        self.search_tool = EnhancedVectorSearchTool()
        self.llm_client = SiliconFlowChatClient()

        # 系统提示词
        self._system_prompt = """你是一位专业的港股供股分析专家。
                        
                你的任务是基于提供的ClickHouse结构化数据和相关文档，
                对供股事件进行专业分析和解读。
                
                请始终保持：
                - 基于数据的客观分析
                - 专业的金融术语使用
                - 清晰的结构化输出
                - 准确的信息提取
"""

        logger.info(f"{self.name}初始化完成")

    @property
    def capabilities(self) -> List[AgentCapability]:
        """返回简化版Agent的能力列表"""
        return [
            AgentCapability(
                name="数据查询",
                description="从ClickHouse查询供股结构化数据",
                input_types=["stock_code", "date_range"],
                output_types=["structured_data"]
            ),
            AgentCapability(
                name="文档搜索",
                description="搜索相关供股文档和公告",
                input_types=["stock_code", "company_name"],
                output_types=["relevant_documents"]
            ),
            AgentCapability(
                name="AI分析",
                description="基于数据和文档进行LLM分析",
                input_types=["structured_data", "documents"],
                output_types=["analysis_result"]
            )
        ]

    @property
    def system_prompt(self) -> str:
        """返回Agent的系统提示词"""
        return self._system_prompt

    async def process_task(self, task: AgentTask) -> Any:
        """处理供股分析任务"""
        try:
            logger.info(f"供股专家开始处理任务: {task.title}")

            if "供股" in task.title or "rights_issue" in task.description:
                input_data = task.input_data or {}
                return await self.analyze_rights_issue(
                    stock_code=input_data.get("stock_code"),
                                                            company_name=input_data.get("company_name"),
                    announcement_date=input_data.get("announcement_date")
                )
            else:
                return {"error": f"不支持的任务类型: {task.title}"}

        except Exception as e:
            logger.error(f"供股分析任务处理失败: {e}")
            return {"error": f"任务处理失败: {str(e)}"}

    async def analyze_rights_issue(self, stock_code: str, company_name: str = None, 
                                        announcement_date: str = None) -> Dict[str, Any]:
        """
        供股分析主方法 - 简化版
        
        Args:
            stock_code: 股票代码
            company_name: 公司名称(可选)
            announcement_date: 公告日期(可选)
                
        Returns:
            简化的分析结果
        """
        try:
            logger.info(f"开始分析供股: {stock_code}")

            # 1. 获取ClickHouse结构化数据
            structured_data = await self.get_clickhouse_data(stock_code, announcement_date)
            if not structured_data:
                return {"error": f"未找到股票代码 {stock_code} 的供股数据"}

            # 2. 搜索相关文档
            documents = await self.search_related_documents(stock_code, company_name)

            # 3. LLM分析
            analysis_result = await self.llm_analysis(structured_data, documents)

            # 4. 构建简化结果
            result = {
                "analysis_summary": {
                    "stock_code": stock_code,
                    "company_name": structured_data.get("company_name", company_name),
                    "analysis_time": datetime.now().isoformat(),
                    "data_source": "ClickHouse + VectorSearch",
                    "documents_found": len(documents)
                },
                "structured_data": structured_data,
                "related_documents_count": len(documents),
                "ai_analysis": analysis_result
            }

            logger.info(f"供股分析完成: {stock_code}")
            return result
                
        except Exception as e:
            logger.error(f"供股分析失败: {e}")
            return {"error": f"分析过程中发生错误: {str(e)}"}

    async def get_clickhouse_data(self, stock_code: str, announcement_date: str = None) -> Optional[Dict[str, Any]]:
        """
        从ClickHouse获取供股结构化数据
        
        Args:
            stock_code: 股票代码
            announcement_date: 公告日期(可选)
            
        Returns:
            ClickHouse查询结果
        """
        try:
            clickhouse_stock_code = to_clickhouse_format(stock_code)

            if announcement_date:
                query = f"""
                SELECT *
                FROM rights_issue 
                WHERE stock_code = '{clickhouse_stock_code}' 
                AND announcement_date = '{announcement_date}'
                ORDER BY announcement_date DESC
                LIMIT 1
                """
            else:
                query = f"""
                SELECT *
                FROM rights_issue 
                WHERE stock_code = '{clickhouse_stock_code}' 
                AND announcement_date >= today() - 365
                ORDER BY announcement_date DESC
                LIMIT 1
                """

            result = await self.db_tool.execute_query(query)
            
            if result.success and result.data:
                logger.info(f"ClickHouse查询成功，返回 {len(result.data)} 条记录")
                return result.data[0]
            else:
                logger.warning(f"ClickHouse查询无结果: {stock_code}")
            return None

        except Exception as e:
            logger.error(f"ClickHouse查询失败: {e}")
            return None

    async def search_related_documents(self, stock_code: str, company_name: str = None) -> List[Dict[str, Any]]:
        """
        搜索相关供股文档
        
        Args:
            stock_code: 股票代码
            company_name: 公司名称(可选)
            
        Returns:
            相关文档列表
        """
        try:
            logger.info(f"stock_code: {stock_code}")
            milvus_stock_code = to_milvus_format(stock_code)
            logger.info(f"milvus_stock_code: {milvus_stock_code}")

            # 基础搜索查询
            search_queries = [
                f"{milvus_stock_code} 供股",
                f"{stock_code} 供股",
            ]

            # 如果有公司名称，添加公司名称搜索
            if company_name:
                search_queries.extend([
                    f"{company_name} 供股",
                ])

            all_documents = []
            
            for query in search_queries:
                logger.info(f"执行文档搜索: {query}")
                
                documents = await self.search_tool.enhanced_search(
                    query=query,
                    stock_code=milvus_stock_code,
                    document_types=["供股", "公告及通告","上市文件","有效接納及申請結果"],
                    top_k=200,
                    score_threshold=0.3
                )
                
                all_documents.extend(documents)

            # 去重并限制数量
            unique_docs = {}
            for doc in all_documents:
                doc_id = f"{doc.metadata.get('doc_id', 'unknown')}_{doc.id}"
                if doc_id not in unique_docs:
                    unique_docs[doc_id] = {
                        "content": doc.content[:8888],  # 限制内容长度
                        "relevance_score": doc.relevance_score,
                        "document_type": doc.metadata.get("document_type"),
                        "source": doc.metadata.get("source")
                    }

            final_documents = list(unique_docs.values())[:100]  # 最多保留10个文档
            
            logger.info(f"文档搜索完成，获得 {len(final_documents)} 个相关文档")
            return final_documents

        except Exception as e:
            logger.error(f"文档搜索失败: {e}")
            return []

    async def llm_analysis(self, structured_data: Dict[str, Any], documents: List[Dict[str, Any]]) -> str:
        """
        使用LLM进行供股分析
        
        Args:
            structured_data: ClickHouse结构化数据
            documents: 相关文档列表
            
        Returns:
            LLM分析结果
        """
        try:
            # 构建分析提示词
            data_summary = self._format_structured_data(structured_data)
            docs_summary = self._format_documents(documents)

            prompt = f"""
            你是一名港交所供股公告抽取专家。请在不编造的前提下，从 ClickHouse 基础数据与多份公告（可能为繁体）中，按“全流程模版”强制命中关键字段，并以纯文本输出（禁止使用 Markdown、禁止竖线表格、禁止代码围栏）。若某字段最终为“文档未提及”，必须在“缺失字段清单”中给出至少3组尝试过的关键词与失败原因（如：无结果公告/OCR缺页/标题不匹配/正则未命中）。

            =====================
            【输入】
            - ClickHouse 结构化数据（基础事实）
            {data_summary}
            - 相关文档信息（可能为繁体，多份：初始公告/通函/供股章程/PAL/EAF/权证交易公告/接纳结果/配发上市等）
            {docs_summary}

            =====================
            【输出总规则】
            1) 纯文本，用“字段名：值”的 KV 形式与换行分段，不使用 Markdown/表格/代码块/竖线。
            2) 缺失值统一写“文档未提及”，不要输出短横线或空白。
            3) 数值规范：金额与股本加千分位；百分比保留两位小数并加“%”；日期 YYYY-MM-DD；时间 HH:MM（24小时制）。中文数词/单位（百万/百萬/亿/億/m/bn）换算为阿拉伯数；若币种非港元需保留币种。
            4) 冲突取值优先级：接纳结果公告 > 供股章程 > 股东大会结果/通函 > 初始公告 > 其他。无法裁决时在“证据摘录”给出候选与来源，并在主值后标注（冲突）。

            =====================
            【繁简与英中同义词映射（必须应用，大小写不敏感）】
            淨額→净额，攤薄→摊薄，股數→股数，營運→运营，董事會→董事会，承銷→承销，發行→发行，配發→配发；
            每手股數→每手股数，記錄日期→记录日期，除權→除权，公佈→公布，權證/股證代碼→权证/股证代码；
            價→价，溢價→溢价，折讓→折让，毛額→毛额，港幣/毫港元→港元；
            控股股東→控股股东，持股比例→持股比例，資金用途→资金用途，營運資金→运营资金，償還→偿还，貸款→贷款；
            寄發→寄发，暫停過戶→暂停过户，承諾→承诺，額外/超額申請→额外/超额申请，縮減→缩减；
            未繳股款/Nil-paid rights/Rights entitlement/Provisional Allotment Letter(PAL)/Excess Application Form(EAF)；
            按盡辦基準/盡力配售/on a best effort basis → 视为“补偿安排”语境；placing/placing agent → 配售/配售代理。

            =====================
            【字段路由与强制命中】
            A. 包销商（Underwriter）
            - 若 ClickHouse 字段 underwriter 非空，直接采用；
            - 若其值或文档出现“非包銷/無包銷/不設包銷/Not underwritten/按非包銷基準”，则输出“非包销”，并将“承销股份数、承销费率、承销费金额、未认购处理方式(包销配发)”统一输出为“不适用”；
            - 仅当 ClickHouse 为空时再从文档抽取（检索：包銷/承銷/Underwriter/Underwriting/Placing）。

            B. 结果公告（必须定向命中）
            - 仅从标题或正文包含下列短语的文档优先抽取：
              “供股結果”/“有效接納及申請結果”/“Results of acceptance and excess application”/“受補償安排所規限之未獲認購股份數目”
            - 必取字段（禁止回避）：
              有效接纳份数、有效接纳股份数、有效接纳占比、未获认购股份数、未认购占比、未认购处理方式（补偿安排/包销配发/其他）、是否存在不合资格股东、配售代理最后时限（精确到分钟）、配售结果（配售股份数、承配人数量或名称、配售价是否等于认购价）

            C. 新股交易代码/简称（定向命中与回退）
            - 优先在“配发及上市/Allotment & Listing”“交易安排”“新股份上市及买卖”章节抽取。
            - 关键词（繁简+英中）：新股代码/新股代号/股份代号/股票代號/证券代码/證券代碼/stock code/stock code number/股份编号；新股简称/股份简称/证券简称/short name/stock short name/证券简称將維持不變。
            - 代码规范化：提取到纯数字代码时，先去空格与逗号；若仅3位则左侧补零至4位；输出统一为“XXXX.HK”。
            - 代码不变：出现“将维持不变/继续为/remains unchanged/繼續為/維持不變/保持不變”，则新股交易代码=现有正股代码，新股简称=现有简称。
            - 简称抓取：支持中文引号「」『』“”内的简称，以及“(股票|證券|股份)(簡稱|简称)：简称文本”。

            D. 有效接纳份数（必取强化）
            - 关键词（繁简+英中）：有效接納份數/有效申請份數/合共份數/申請份數/valid applications/valid acceptances/valid applications received。
            - 句式与容错：
              1) 合共 N 份有效申请（允许 N 含逗号或空格）
              2) 合共 中文或大写中文数字 份有效申请（需换算为阿拉伯数字，如 五/伍 → 5）
              3) 有效…applications…数字（就近取数字）
              4) 允许“有效接纳份数”与“有效接纳股份数”分行出现
            - 数字清洗：去逗号与空格，中文数字与大写中文数字统一转阿拉伯数字。

            E. 时间解析与统一
            - 下午四时正/下午4时正/下午4时30分/4:00 p.m./4:30 p.m./16:00/16:30 等均统一输出为 HH:MM。
            - 中文日期（XXXX年X月X日）统一转换为 YYYY-MM-DD。

            =====================
            【章节导航（按此顺序优先检索）】
            1) 预期时间表/Indicative Timetable：除权日、股权登记日、最后过户日、暂停过户起止、章程寄发、权证寄发、供股权交易起止、最后接纳时间、接纳结果公告日、派送日、新股上市日
            2) 结果公告（最关键）：有效接纳份数/股份数/占比、未获认购数/占比、处理方式（补偿/包销/尽力配售）、不合资格股东有无、配售代理最后时限、配售结果
            3) 承销与配售：包销商、承销股份数、费率/金额、终止条款、缩减机制；若非包销则不适用
            4) 供股条款：比例、价格、权证简称/代码（未缴股款）、币种
            5) 资金用途与费用：募资毛额/净额、费用构成、用途（用途+比例/金额）
            6) 股本变动：供股前/后已发行股本、新股占扩大后股本比例、每手股数变化（若单独公告）
            7) CCASS 集中度：公告日/完成后 前五/前十大占比
            8) EGM/通函：董事会批准/股东大会批准与投票结果

            =====================
            【强匹配模式（命中后请规范化）】
            - 供股比例：句式“每持有 X 股…获发 Y 股” → 输出为 X:Y
            - 结果公告专用抽取：
              有效接纳份数：合共 N 份有效申请 / 合共（中文或大写中文数字）份有效申请
              有效接纳股份数：已接获合共 M 股供股股份（允许换行与括号干扰）
              有效接纳占比：相当于…约 Z%
              未获认购股份数：余下 K 股未获认购供股股份
              未认购占比：约 R%
              不合资格股东：并无 或 没有 不合资格股东 → 否；若存在则写 是
              处理方式：出现“受补偿安排所规限/按尽办基准配售/尽力配售/on a best effort basis/由配售代理配售”→ 补偿安排；出现“由包销商承购/包销配发”→ 包销配发
              配售代理最后时限：识别日期与时间，统一 HH:MM
              配售结果：配售股份数、承配人数量或名称（如出现）、配售价是否等于认购价（出现“按每股 X 港元（相当于认购价）配售”即视为相等）
            - 新股代码与简称：
              股份代号/股票代码/证券代码：提取数字并规范为 XXXX.HK（左补零）
              若“代码将维持/继续为/保持不变/remains unchanged”，用现有正股代码与简称
              简称：抓取引号或“简称：”后的连续文本（去尾部句号/空格）
            - 最后接纳时间：识别至分钟，统一 YYYY-MM-DD HH:MM
            - NAV 摊薄：每股净资产由 P 变为 Q → 前=P，后=Q，摊薄额=Q-P，摊薄幅度=(Q-P)/P

            =====================
            【一致性校验（信息齐全则执行，并在文末给出“校验结论”）】
            - 供股后股本 ≈ 供股前股本 + 供股股份数
            - 募资毛额 ≈ 供股价 × 供股股份数
            - 有效接纳占比 ≈ 有效接纳股份数 / 供股股份数 × 100%

            =====================
            【最终输出（严格按以下纯文本顺序与格式；不要保留任何占位符）】

            一、基础事实
            股票代码：
            公司名称：
            公布日：
            供股价（港元）：
            供股价溢价(折让)文本：
            供股价溢价(折让)比例：
            供股比例：
            现价（港元）：
            现价溢价(折让)文本：
            现价溢价(折让)比例：
            合/拆/红股：
            包销商：
            除权日：
            供股权开始买卖：
            供股权结束买卖：
            最后接纳时间：
            接纳结果公告日期：
            派送日：
            状态：

            二、财务与股本
            供股前已发行股本（股）：
            供股后已发行股本（股）：
            新发行股份占供股后股本比例：
            改前每手股数：
            改后每手股数：
            控股股东参与比例：
            供股股份数量（股）：
            募资总额（毛额，港元）：
            发行费用（港元）：
            募资净额（港元）：
            供股前每股净资产（港元）：
            供股后每股净资产（港元）：
            每股净资产摊薄额（港元）：
            每股净资产摊薄幅度：
            资金用途：
            用途一：
            用途二：
            用途三：
            公告日CCASS前五大持股比例：
            公告日CCASS前十大持股比例：

            三、流程与结果
            董事会批准日期：
            股东大会批准日期：
            招股章程寄发日期：
            权证/股证寄发日期：
            股权登记日：
            有效接纳份数：
            有效接纳股份数（股）：
            有效接纳占比：
            未获认购股份数（股）：
            未认购占比：
            未认购处理方式：
            是否存在不合资格股东：
            配售代理最后时限：
            配售结果（配售股份数 承配人数量或名称 配售价是否等于认购价）：
            承销股份数（股）：
            承销费率：
            承销费金额（港元）：

            四、专业分析（不超过500字，整段输出，分号隔开要点）
            请综合供股比例、价格与折让、股本变化、募资毛/净额与用途、控股股东参与、接纳结果与补偿安排或承销安排、对股价与流动性的潜在影响，给出简洁的投资建议。

            五、缺失字段清单（必须包含关键词轨迹与失败原因）
            字段名：关键词1 / 关键词2 / 关键词3 → 失败原因
            字段名：关键词1 / 关键词2 / 关键词3 → 失败原因

            六、证据摘录（逐项一行，给最短可核对原文；若冲突则列两候选并标注来源）
            字段名：原文短句（来源文档编号或标题片段）

            七、校验结论
            结论：通过 或 未通过
            原因：如未通过，请简述偏差与可能原因
            """

            messages = [
                ChatMessage(role="system", content=self._system_prompt),
                ChatMessage(role="user", content=prompt)
            ]

            response = await self.llm_client.chat(messages, temperature=0.1, max_tokens=16386)
            
            logger.info("LLM分析完成")
            return response.content

        except Exception as e:
            logger.error(f"LLM分析失败: {e}")
            return f"LLM分析失败: {str(e)}"

    def _format_structured_data(self, data: Dict[str, Any]) -> str:
        """格式化结构化数据用于LLM分析"""
        if not data:
            return "无结构化数据"

        key_fields = [
            "stock_code", "company_name", "announcement_date",
            "rights_price", "rights_price_premium_text","rights_price_premium","rights_ratio", "current_price","current_price_premium_text","current_price_premium",
            "stock_adjustment","final_payment_date","result_announcement_date",
            "ex_rights_date", "rights_trading_start", "rights_trading_end","allotment_date",
            "underwriter", "status"
        ]

        formatted_lines = []
        for field in key_fields:
            if field in data and data[field]:
                formatted_lines.append(f"- {field}: {data[field]}")

        return "\n".join(formatted_lines) if formatted_lines else "结构化数据字段为空"

    def _format_documents(self, documents: List[Dict[str, Any]]) -> str:
        """格式化文档信息用于LLM分析"""
        if not documents:
            return "无相关文档"

        doc_summaries = []
        for i, doc in enumerate(documents[:200], 1):  # 最多使用5个文档
            content = doc.get("content", "")[:6666]  # 限制长度
            score = doc.get("relevance_score", 0)
            doc_type = doc.get("document_type", "未知")
            
            doc_summaries.append(f"文档{i} (相关度:{score:.3f}, 类型:{doc_type}): {content}")

        return "\n\n".join(doc_summaries)

    async def close(self):
        """关闭Agent资源"""
        try:
            if hasattr(self.db_tool, 'close'):
                await self.db_tool.close()

            if hasattr(self.search_tool, 'close'):
                await self.search_tool.close()

            if hasattr(self.llm_client, 'close'):
                await self.llm_client.close()

            logger.info(f"{self.name}资源已释放")
        except Exception as e:
            logger.error(f"关闭{self.name}资源失败: {e}")
