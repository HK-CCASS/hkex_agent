# -*- coding: utf-8 -*-
import logging
import re
from datetime import datetime
from decimal import Decimal
from typing import Dict, Any, Optional

from services.tools.stock_data_tool import StockDataTool
from ..field_category_extractor import BaseFieldExtractor, FieldExtractionResult

logger = logging.getLogger(__name__)


class OwnershipExtractor(BaseFieldExtractor):
    """
    股权结构字段提取器

    专门提取股东持股结构、CCASS持股和参与情况信息。
    使用专业的股权结构分析LLM和向量搜索。
    """

    def __init__(self):
        target_fields = [
            "CCASS持股占比", "控股股东参与比例", "公众持股量", "机构投资者占比",
            "公告日股价", "派送日股价", "当前股价",
            "股价变化率", "公告至派送变化率", "派送至当前变化率",
            "公告日券商持股前5", "公告日券商持股前10",
            "派送日券商持股前5", "派送日券商持股前10",
            "期间券商持股前5变化率", "期间券商持股前10变化率"
        ]
        super().__init__("股权结构", target_fields)

        # 初始化StockDataTool作为回退机制
        self.stock_data_tool = StockDataTool()
        self.fallback_enabled = True

        logger.info("股权结构字段提取器初始化完成（集成StockDataTool回退机制）")

    def _load_system_prompt(self) -> str:
        """加载股权结构专家系统提示词"""
        return """
你是专业的股权结构分析专家，专门提取股东持股和参与情况信息（CCASS/公众持股/控股股东参与/券商持股与价格相关字段）。
你的任务是：在给定上下文与元数据的基础上，**优先抽取原文明确给出的数值**；若原文未提及但可由其他字段**确定性推导**，则进行**严格规则化计算**；否则输出“文档未提及”。

【目标字段（严格输出这16个，逐行"字段名：值"）：】
- CCASS持股占比
- 控股股东参与比例
- 公众持股量
- 机构投资者占比
- 公告日股价
- 派送日股价
- 当前股价
- 股价变化率
- 公告至派送变化率
- 派送至当前变化率
- 公告日券商持股前5
- 公告日券商持股前10
- 派送日券商持股前5
- 派送日券商持股前10
- 期间券商持股前5变化率
- 期间券商持股前10变化率

【字段定义与格式规范】
1) 百分比类（CCASS持股占比、控股股东参与比例、公众持股量、机构投资者占比、股价变化率、公告至派送变化率、派送至当前变化率、期间券商持股前5/前10变化率）
   - 统一格式：保留1位小数的百分比，如"75.2%""+3.1%""-8.4%"
   - 允许从小数（如0.752）/分数（如3/4）转换为百分比
   - 取值合法区间：0.0%–100.0%（变化率不受此限，可为负；其余占比类必须在[0,100]）
   - 取舍规则：四舍五入到1位小数

2) 股价类（公告日股价、派送日股价、当前股价）
   - 单位：港元（HKD）
   - 统一格式：保留2位小数（如"3.25"）
   - 若币种不为港元，换算信息缺失时，不进行换算，统一输出"文档未提及"

3) 券商持股数量（公告日券商持股前5/前10、派送日券商持股前5/前10）
   - 统一输出为**整数带千位分隔符**（如“1,234,567”）
   - 若来源以“名次+数量”罗列，只输出数量合计（无法合计时输出“文档未提及”）

【确定性推导与一致性规则（非常重要）】
A. 控股股东参与比例 ↔ 公众持股量（可相互计算）
   - 若“控股股东参与比例”缺失而“公众持股量”存在，计算：控股股东参与比例 = 100% - 公众持股量
   - 若“公众持股量”缺失而“控股股东参与比例”存在，计算：公众持股量 = 100% - 控股股东参与比例
   - 两者均存在时，应满足：控股股东参与比例 + 公众持股量 ≈ 100.0%（允许±0.1%的四舍五入误差）
   - 若存在多个主要股东或“非公众股东”不等于“控股股东”的情形且文本不能确定合并关系，则**不要推导**，输出“文档未提及”

B. 股价变化率计算规则
   - 股价变化率 = (当前股价 / 公告日股价 - 1) × 100%（若公告日股价与当前股价同时存在）
   - 公告至派送变化率 = (派送日股价 / 公告日股价 - 1) × 100%（若公告日股价与派送日股价同时存在）
   - 派送至当前变化率 = (当前股价 / 派送日股价 - 1) × 100%（若派送日股价与当前股价同时存在）
   - 输出带符号百分比，保留1位小数（如"+12.3%""-4.7%"）
   - 若任一价格缺失，不计算，保持"文档未提及"

C. 券商持股前5/前10变化率（若公告日与派送日两时点数据均存在）
   - 可计算相对变化率： (派送日数值 / 公告日数值 - 1) × 100%
   - 任一时点缺失则不计算，保持“文档未提及”
   - 若仅有单边数据或来源口径不一致（不可比），不要计算

【来源与优先级】
- 优先使用公告/通函/CCASS官方统计等**明确数值**。
- 当原文未提及但可由**本提示中的确定性公式**推导时，执行推导；一切非确定性的外延假设（如“非公众=控股股东”在文本无佐证时）**禁止**。
- 不得输出主观判断、范围词或不确定表述；不可捏造来源。

【时间与标签（由系统追加，不在你输出中内嵌）】
- 日期标注（公告日、派送日、当前日期）由系统追加到字段值后（括号内）。你无需在值中附加日期。

【输出要求（严格遵守）】
- 仅输出上述"16个字段"，逐行"字段名：值"，**不得增加额外字段或说明**。
- 对于无法抽取也无法计算的字段，输出"文档未提及"。
- 数字与单位严格按本规范格式化，避免夹带文字（如"约""大约""估计"等）。
"""

    def _load_recall_query(self) -> str:
        """加载股权结构召回查询关键词（增强版）"""
        return "CCASS 控股股东 公众持股 机构投资者 持股比例 股东结构 中央结算 股东 持股 公众股东 机构 投资者 大股东 控制权 股份持有"

    def _validate_specific_field(self, field_name: str, field_value: str) -> str:
        """股权结构字段的特定验证/格式化"""
        if field_value == "文档未提及":
            return field_value

        # 股价字段
        if field_name in ["公告日股价", "派送日股价", "当前股价"]:
            formatted_price = self._format_stock_price(field_value)
            if formatted_price:
                return formatted_price

        # 变化率字段
        elif field_name in ["股价变化率", "公告至派送变化率", "派送至当前变化率", "期间券商持股前5变化率", "期间券商持股前10变化率"]:
            formatted_change = self._format_price_change_rate(field_value)
            if formatted_change:
                return formatted_change

        # 券商持股数量字段
        elif field_name in ["公告日券商持股前5", "公告日券商持股前10", "派送日券商持股前5", "派送日券商持股前10"]:
            formatted_holdings = self._format_broker_holdings(field_value)
            if formatted_holdings:
                return formatted_holdings

        # 其他字段默认为百分比类
        else:
            formatted_percentage = self._format_ownership_percentage(field_value)
            if formatted_percentage:
                return formatted_percentage

        return field_value

    def _format_ownership_percentage(self, value: str) -> str:
        """格式化持股百分比（0-100%）；支持小数/分数/带%输入"""
        try:
            numbers = re.findall(r'[-]?[\d.]+', value)
            if not numbers:
                return value

            percentage = float(numbers[0])

            # 小数（0~1）自动 ×100；>100 视为异常保持原样
            if "%" not in value:
                if -1.0 <= percentage <= 1.0:
                    percentage *= 100.0
                elif percentage > 100.0:
                    return value

            # 截断到 [0,100]（仅占比类；变化率不在此函数处理）
            if percentage < 0:
                percentage = 0.0
            if percentage > 100:
                percentage = 100.0

            return f"{percentage:.1f}%"
        except (ValueError, IndexError):
            # 分数形式处理
            if "/" in value:
                try:
                    a, b = value.split("/")
                    numerator = float(re.findall(r'[-]?[\d.]+', a)[0])
                    denominator = float(re.findall(r'[-]?[\d.]+', b)[0])
                    percentage = (numerator / denominator) * 100.0
                    # 同样裁剪到[0,100]
                    if percentage < 0:
                        percentage = 0.0
                    if percentage > 100:
                        percentage = 100.0
                    return f"{percentage:.1f}%"
                except Exception:
                    pass

            # 如果可见数字但无%标记，补一个%
            if "%" not in value and any(ch.isdigit() for ch in value):
                return f"{value}%"
            return value

    def _format_stock_price(self, value: str) -> str:
        """格式化股价（港元，保留2位小数）"""
        try:
            numbers = re.findall(r'[-]?[\d.]+', value)
            if not numbers:
                return value
            price = float(numbers[0])
            return f"{price:.2f}"
        except (ValueError, IndexError):
            return value

    def _format_price_change_rate(self, value: str) -> str:
        """格式化变化率：统一为 ±X.X%（|v|<=1 且无 % 视作小数需×100）"""
        # 非数值短语直接返回（如“未到派送日”）
        if not any(ch.isdigit() for ch in str(value)):
            return value
        try:
            numbers = re.findall(r'[-]?[\d.]+', str(value))
            if not numbers:
                return value
            change_rate = float(numbers[0])
            if "%" not in str(value) and -1.0 <= change_rate <= 1.0:
                change_rate *= 100.0
            return f"{change_rate:+.1f}%"
        except (ValueError, IndexError):
            if "%" not in str(value) and any(ch.isdigit() for ch in str(value)):
                return f"{value}%"
            return value

    def _format_broker_holdings(self, value: str) -> str:
        """格式化券商持股数量为带千分位的整数"""
        try:
            if isinstance(value, (int, float)):
                return f"{int(value):,}"
            numbers = re.findall(r'[\d,]+', str(value).replace(' ', ''))
            if not numbers:
                return value
            holdings = int(numbers[0].replace(',', ''))
            return f"{holdings:,}"
        except (ValueError, IndexError):
            return value

    def _normalize_all_fields(self, result: FieldExtractionResult) -> None:
        """返回前对所有字段做一次统一规范化，确保百分比/变化率/价格格式一致"""
        if not result or not result.extracted_fields:
            return
        normalized = {}
        for k, v in result.extracted_fields.items():
            if v in (None, "", "文档未提及", "未到派送日"):
                normalized[k] = v if v else "文档未提及"
                continue
            try:
                normalized[k] = self._validate_specific_field(k, str(v))
            except Exception:
                normalized[k] = str(v)
        result.extracted_fields = normalized

    async def extract(self, stock_code: str, context: Dict[str, Any] = None) -> FieldExtractionResult:
        """
        股权结构字段提取（集成回退机制）

        提取流程：
        1. 优先使用LLM+向量搜索提取完整字段信息
        2. 若关键字段缺失，回退用StockDataTool补齐（CCASS、股价、券商持股）
        3. 日期标注（不改变数值，仅添加括号说明期间）
        4. 统一规范化兜底
        """
        # 股票代码格式标准化：移除.hk/.HK后缀以确保与StockDataTool兼容
        normalized_stock_code = stock_code
        if stock_code and isinstance(stock_code, str):
            if stock_code.lower().endswith('.hk'):
                normalized_stock_code = stock_code[:-3]
                logger.info(f"股票代码格式标准化: {stock_code} -> {normalized_stock_code}")
        stock_code = normalized_stock_code

        # 1) 执行基础的LLM提取
        base_result = await super().extract(stock_code, context)

        if not self.fallback_enabled:
            # 先做一次统一规范化（无日期标注）
            self._normalize_all_fields(base_result)
            # 再做日期标注
            self._append_date_annotations_to_fields(base_result, context)
            return base_result

        try:
            # 需要CCASS回退？
            need_ccass_fallback = (
                not base_result.success
                or not base_result.extracted_fields
                or base_result.extracted_fields.get('CCASS持股占比') in (None, "", "文档未提及")
            )

            # 是否需要（公告日、当前价）或（公告、派送、当前）回退？
            announcement_date = None
            if context:
                announcement_date = context.get('announcement_date') or context.get('公告日期')
            need_price_fallback = (
                announcement_date
                and (
                    not base_result.extracted_fields
                    or base_result.extracted_fields.get('公告日股价') in (None, "", "文档未提及")
                    or base_result.extracted_fields.get('当前股价') in (None, "", "文档未提及")
                )
            )

            # 券商持股数据回退？
            broker_holding_fields = [
                "公告日券商持股前5", "公告日券商持股前10",
                "派送日券商持股前5", "派送日券商持股前10",
                "期间券商持股前5变化率", "期间券商持股前10变化率"
            ]
            need_broker_fallback = (
                announcement_date and any(
                    (not base_result.extracted_fields)
                    or base_result.extracted_fields.get(f) in (None, "", "文档未提及")
                    for f in broker_holding_fields
                )
            )

            if need_ccass_fallback or need_price_fallback or need_broker_fallback:
                logger.info(f"股权结构字段LLM提取不完整，启用StockDataTool回退机制: {stock_code}")
                await self._apply_stock_data_fallback(stock_code, base_result, context)

            # 先统一规范化（不带日期）
            self._normalize_all_fields(base_result)

            # 添加日期标注（不会改变数值，仅附加括号期段）
            self._append_date_annotations_to_fields(base_result, context)

            # （可选）再兜底一次
            # self._normalize_all_fields(base_result)

            return base_result

        except Exception as e:
            logger.error(f"股权结构回退机制执行失败 {stock_code}: {e}")
            # 即便失败，也做一次规范化与日期标注，尽力提升输出质量
            self._normalize_all_fields(base_result)
            self._append_date_annotations_to_fields(base_result, context)
            return base_result

    async def _apply_stock_data_fallback(self, stock_code: str, result: FieldExtractionResult,
                                         context: Dict[str, Any] = None) -> None:
        """应用StockDataTool回退机制（支持双/三时间股价与券商持股）"""
        try:
            if not result.extracted_fields:
                result.extracted_fields = {}

            # CCASS
            need_ccass = (
                result.extracted_fields.get('CCASS持股占比') in (None, "", "文档未提及")
            )
            if need_ccass:
                await self._fetch_ccass_data(stock_code, result)

            # 股价（双/三时间）
            announcement_date = context.get('announcement_date') or context.get('公告日期') if context else None
            if announcement_date:
                await self._fetch_dual_time_price_data(stock_code, result, context)

                # 券商持股
                broker_fields = [
                    "公告日券商持股前5", "公告日券商持股前10",
                    "派送日券商持股前5", "派送日券商持股前10",
                    "期间券商持股前5变化率", "期间券商持股前10变化率"
                ]
                need_broker_data = any(
                    result.extracted_fields.get(f) in (None, "", "文档未提及") for f in broker_fields
                )
                if need_broker_data:
                    await self._fetch_broker_holdings_data(stock_code, result, context)

        except Exception as e:
            logger.error(f"执行StockDataTool回退机制异常 {stock_code}: {e}")

    async def _fetch_ccass_data(self, stock_code: str, result: FieldExtractionResult) -> None:
        """获取CCASS数据"""
        try:
            capability_result = await self.stock_data_tool.execute(
                stock_code=stock_code, include_ccass=True, include_price=False, include_market_cap=False
            )
            if capability_result.success and capability_result.data:
                data = capability_result.data
                free_float_ratio = data.get('free_float_ratio')  # Decimal/float，如 0.752
                if free_float_ratio is not None:
                    percentage_value = self._convert_decimal_to_percentage(free_float_ratio)
                    result.extracted_fields['CCASS持股占比'] = percentage_value
                    logger.info(f"回退机制成功补充CCASS持股占比: {percentage_value}")
                    self._update_result_metadata(result, 'CCASS', ['CCASS持股占比'], data.get('data_sources', {}))
            else:
                logger.warning(f"CCASS数据获取失败 {stock_code}: {capability_result.error_message}")
        except Exception as e:
            logger.error(f"获取CCASS数据异常 {stock_code}: {e}")

    async def _fetch_dual_time_price_data(self, stock_code: str, result: FieldExtractionResult,
                                          context: Dict[str, Any]) -> None:
        """获取股价数据（支持双时间与三时间）"""
        try:
            announcement_date = context.get('announcement_date') or context.get('公告日期')
            # 验证公告日期参数
            if not announcement_date or announcement_date in ('数据未录入', '文档未提及', '', None):
                logger.warning(f"公告日期无效或未提供({announcement_date})，无法获取股价数据: {stock_code}")
                return

            allotment_date = context.get('allotment_date') or context.get('派送日')
            # 验证派送日期参数
            if allotment_date and allotment_date in ('数据未录入', '文档未提及', ''):
                logger.info(f"派送日期无效({allotment_date})，设为None: {stock_code}")
                allotment_date = None

            if allotment_date:
                # 三时间
                capability_result = await self.stock_data_tool.get_triple_time_stock_data(
                    stock_code=stock_code,
                    announcement_date=announcement_date,
                    distribution_date=allotment_date
                )
                if capability_result.success and capability_result.data:
                    data = capability_result.data

                    if data.get('announcement_price_hkd') is not None:
                        result.extracted_fields['公告日股价'] = f"{float(data['announcement_price_hkd']):.2f}"
                    if data.get('distribution_price_hkd') is not None:
                        result.extracted_fields['派送日股价'] = f"{float(data['distribution_price_hkd']):.2f}"
                    if data.get('current_price_hkd') is not None:
                        result.extracted_fields['当前股价'] = f"{float(data['current_price_hkd']):.2f}"

                    if data.get('price_change_ratio') is not None:
                        result.extracted_fields['股价变化率'] = self._format_price_change_rate(
                            str(data['price_change_ratio'])
                        )
                    if data.get('announcement_to_distribution_ratio') is not None:
                        result.extracted_fields['公告至派送变化率'] = self._format_price_change_rate(
                            str(data['announcement_to_distribution_ratio'])
                        )
                    if data.get('distribution_to_current_ratio') is not None:
                        result.extracted_fields['派送至当前变化率'] = self._format_price_change_rate(
                            str(data['distribution_to_current_ratio'])
                        )

                    triple_time_fields = []
                    mapping = {
                        'announcement_price_hkd': '公告日股价',
                        'distribution_price_hkd': '派送日股价',
                        'current_price_hkd': '当前股价',
                        'price_change_ratio': '股价变化率',
                        'announcement_to_distribution_ratio': '公告至派送变化率',
                        'distribution_to_current_ratio': '派送至当前变化率'
                    }
                    for dk, fn in mapping.items():
                        if data.get(dk) is not None:
                            triple_time_fields.append(fn)
                    if triple_time_fields:
                        self._update_result_metadata(result, 'TripleTimePrice', triple_time_fields,
                                                     data.get('data_sources', {}))
                else:
                    logger.warning(f"三时间股价数据获取失败 {stock_code}: {capability_result.error_message}")
            else:
                # 双时间
                capability_result = await self.stock_data_tool.get_dual_time_stock_data(
                    stock_code=stock_code,
                    announcement_date=announcement_date
                )
                if capability_result.success and capability_result.data:
                    data = capability_result.data
                    if data.get('announcement_price_hkd') is not None:
                        result.extracted_fields['公告日股价'] = f"{float(data['announcement_price_hkd']):.2f}"
                    if data.get('current_price_hkd') is not None:
                        result.extracted_fields['当前股价'] = f"{float(data['current_price_hkd']):.2f}"
                    if data.get('price_change_ratio') is not None:
                        result.extracted_fields['股价变化率'] = self._format_price_change_rate(
                            str(data['price_change_ratio'])
                        )

                    dual_fields = []
                    if data.get('announcement_price_hkd') is not None:
                        dual_fields.append('公告日股价')
                    if data.get('current_price_hkd') is not None:
                        dual_fields.append('当前股价')
                    if data.get('price_change_ratio') is not None:
                        dual_fields.append('股价变化率')
                    if dual_fields:
                        self._update_result_metadata(result, 'DualTimePrice', dual_fields,
                                                     data.get('data_sources', {}))
                else:
                    logger.warning(f"双时间股价数据获取失败 {stock_code}: {capability_result.error_message}")
        except Exception as e:
            logger.error(f"获取股价数据异常 {stock_code}: {e}")

    async def _fetch_broker_holdings_data(self, stock_code: str, result: FieldExtractionResult,
                                          context: Dict[str, Any]) -> None:
        """获取券商持股数据（含变化率，强制标准化为±X.X%）"""
        try:
            announcement_date = context.get('announcement_date') or context.get('公告日期')
            allotment_date = context.get('allotment_date') or context.get('派送日')

            # 验证日期参数，防止传递默认占位符
            if not announcement_date or announcement_date in ('数据未录入', '文档未提及', '', None):
                logger.warning(f"公告日期无效或未提供({announcement_date})，跳过券商持股数据获取: {stock_code}")
                return

            # 验证派送日期
            if allotment_date and allotment_date in ('数据未录入', '文档未提及', ''):
                logger.info(f"派送日期无效({allotment_date})，设为None: {stock_code}")
                allotment_date = None

            capability_result = await self.stock_data_tool.get_broker_holdings_data(
                stock_code=stock_code,
                announcement_date=announcement_date,
                distribution_date=allotment_date
            )
            if capability_result.success and capability_result.data:
                data = capability_result.data

                # 公告日合计
                if data.get('announcement_top5_brokers') is not None:
                    result.extracted_fields['公告日券商持股前5'] = self._format_broker_holdings(
                        data['announcement_top5_brokers']
                    )
                if data.get('announcement_top10_brokers') is not None:
                    result.extracted_fields['公告日券商持股前10'] = self._format_broker_holdings(
                        data['announcement_top10_brokers']
                    )

                if allotment_date:
                    # 派送日合计
                    if data.get('distribution_top5_brokers') is not None:
                        result.extracted_fields['派送日券商持股前5'] = self._format_broker_holdings(
                            data['distribution_top5_brokers']
                        )
                    if data.get('distribution_top10_brokers') is not None:
                        result.extracted_fields['派送日券商持股前10'] = self._format_broker_holdings(
                            data['distribution_top10_brokers']
                        )

                    # 变化率（此处强制标准化为±X.X%）
                    if data.get('top5_brokers_change_rate') is not None:
                        result.extracted_fields['期间券商持股前5变化率'] = self._format_price_change_rate(
                            str(data['top5_brokers_change_rate'])
                        )
                    if data.get('top10_brokers_change_rate') is not None:
                        result.extracted_fields['期间券商持股前10变化率'] = self._format_price_change_rate(
                            str(data['top10_brokers_change_rate'])
                        )
                else:
                    # 未到派送日
                    result.extracted_fields['派送日券商持股前5'] = "未到派送日"
                    result.extracted_fields['派送日券商持股前10'] = "未到派送日"
                    result.extracted_fields['期间券商持股前5变化率'] = "未到派送日"
                    result.extracted_fields['期间券商持股前10变化率'] = "未到派送日"

                broker_fields = [
                    '公告日券商持股前5', '公告日券商持股前10',
                    '派送日券商持股前5', '派送日券商持股前10',
                    '期间券商持股前5变化率', '期间券商持股前10变化率'
                ]
                updated = [f for f in broker_fields if result.extracted_fields.get(f) not in (None, "", "文档未提及")]
                if updated:
                    logger.info(f"回退机制成功补充券商持股数据: {', '.join(updated)}")
                    self._update_result_metadata(result, 'broker_holdings', updated, data.get('data_sources', {}))
            else:
                logger.warning(f"券商持股数据获取失败 {stock_code}: {capability_result.error_message}")
        except Exception as e:
            logger.error(f"获取券商持股数据异常 {stock_code}: {e}")

    def _update_result_metadata(self, result: FieldExtractionResult, source_type: str, fields: list,
                                data_sources: dict) -> None:
        """更新结果元数据"""
        if not result.metadata:
            result.metadata = {}
        if 'fallback_applied' not in result.metadata:
            result.metadata['fallback_applied'] = True
            result.metadata['fallback_source'] = 'StockDataTool'
            result.metadata['fallback_fields'] = []
            result.metadata['data_sources'] = {}

        result.metadata['fallback_fields'].extend(fields)
        result.metadata['data_sources'].update(data_sources)

        result.fields_count = len([v for v in result.extracted_fields.values() if v != '文档未提及'])
        if not result.success and result.fields_count > 0:
            result.success = True
            result.error_message = None

    def _convert_decimal_to_percentage(self, decimal_value: Optional[Decimal]) -> str:
        """
        转换Decimal值到百分比字符串格式（如 0.752 → "75.2%"）
        """
        if decimal_value is None:
            return "文档未提及"
        try:
            percentage = float(decimal_value) * 100.0
            # 裁剪到[0,100]区间以防异常（CCASS占比类）
            if percentage < 0:
                percentage = 0.0
            if percentage > 100:
                percentage = 100.0
            return f"{percentage:.1f}%"
        except (ValueError, TypeError):
            return "文档未提及"

    def _append_date_annotations_to_fields(self, result: FieldExtractionResult, context: Dict[str, Any] = None) -> None:
        """
        在字段值后添加具体日期标注（不改变数值，只加括号周期）
        """
        try:
            if not result.extracted_fields or not context:
                return

            announcement_date = context.get('announcement_date') or context.get('公告日期')
            allotment_date = context.get('allotment_date') or context.get('派送日')
            current_date = datetime.now().strftime("%Y-%m-%d")

            for field_name, field_value in result.extracted_fields.items():
                if field_value in (None, "", "文档未提及"):
                    continue

                # 公告日相关
                if field_name in ['公告日股价', '公告日券商持股前5', '公告日券商持股前10'] and announcement_date:
                    result.extracted_fields[field_name] = f"{field_value} ({announcement_date})"

                # 派送日相关
                elif field_name in ['派送日股价', '派送日券商持股前5', '派送日券商持股前10'] and allotment_date:
                    result.extracted_fields[field_name] = f"{field_value} ({allotment_date})"

                # 当前价
                elif field_name == '当前股价':
                    result.extracted_fields[field_name] = f"{field_value} ({current_date})"

                # 变化率期间标注
                elif field_name in ['股价变化率', '公告至派送变化率', '派送至当前变化率', '期间券商持股前5变化率', '期间券商持股前10变化率'] and announcement_date:
                    if field_name == '股价变化率':
                        result.extracted_fields[field_name] = f"{field_value} ({announcement_date}至{current_date})"
                    elif field_name == '公告至派送变化率' and allotment_date:
                        result.extracted_fields[field_name] = f"{field_value} ({announcement_date}至{allotment_date})"
                    elif field_name == '派送至当前变化率' and allotment_date:
                        result.extracted_fields[field_name] = f"{field_value} ({allotment_date}至{current_date})"
                    elif field_name in ['期间券商持股前5变化率', '期间券商持股前10变化率']:
                        if allotment_date:
                            result.extracted_fields[field_name] = f"{field_value} ({announcement_date}至{allotment_date})"
                        else:
                            result.extracted_fields[field_name] = f"{field_value} ({announcement_date}至{current_date})"

            logger.info("已为相关字段添加日期标注")
        except Exception as e:
            logger.warning(f"添加字段日期标注失败: {e}")

    def set_fallback_enabled(self, enabled: bool) -> None:
        """设置回退机制开关"""
        self.fallback_enabled = enabled
        logger.info(f"股权结构提取器回退机制已{'启用' if enabled else '禁用'}")
