"""
股权结构字段提取器

财务组4：股权结构LLM提取器，专门提取股东持股和参与情况信息。

目标字段（13个）：
- CCASS持股占比
- 控股股东参与比例
- 公众持股量
- 机构投资者占比
- 公告日股价
- 当前股价
- 股价变化率
- 公告日券商持股前5
- 公告日券商持股前10
- 派送日券商持股前5
- 派送日券商持股前10
- 期间券商持股前5变化率
- 期间券商持股前10变化率

作者: HKEX分析团队
版本: 1.0.0
"""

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
        target_fields = ["CCASS持股占比", "控股股东参与比例", "公众持股量", "机构投资者占比", "公告日股价", "当前股价",
                         "股价变化率", "公告日券商持股前5", "公告日券商持股前10", "派送日券商持股前5",
                         "派送日券商持股前10", "期间券商持股前5变化率", "期间券商持股前10变化率"]

        super().__init__("股权结构", target_fields)

        # 初始化StockDataTool作为回退机制
        self.stock_data_tool = StockDataTool()
        self.fallback_enabled = True

        logger.info("股权结构字段提取器初始化完成（集成StockDataTool回退机制）")

    def _load_system_prompt(self) -> str:
        """加载股权结构专家系统提示词"""
        return """
                你是专业的股权结构分析专家，专门提取股东持股和参与情况信息。
                
                专业领域：
                1. CCASS持股占比：CCASS系统内的持股比例
                2. 控股股东参与比例：控股股东参与供股的比例 。（总股份减去“公众持股量”百分比，即为控股股东参与比例）
                3. 公众持股量：公众股东持有的股份比例
                4. 机构投资者占比：机构投资者持有的股份比例
                5. 公告日股价：供股公告发布当日的股票价格
                6. 当前股价：当前查询时点的股票价格
                7. 股价变化率：从公告日到当前的股价变化百分比
                
                专业要求：
                1. 所有比例都使用百分比格式，保留1位小数
                2. CCASS指香港中央结算系统
                3. 控股股东通常指持股50%以上的股东
                4. 公众持股量指非关联股东的持股
                5. 机构投资者包括基金、保险、银行等
                6. 股价使用港币（HKD）格式，保留2位小数
                7. 股价变化率使用百分比格式，正数表示上涨，负数表示下跌
                
                数据来源：
                - CCASS持股统计报告
                - 股东名册和持股分析
                - 供股参与情况公告
                - 机构投资者披露文件
                
                提取重点：
                - 在持股结构、CCASS统计章节查找
                - 关注"前十大股东"、"主要股东"信息
                - 注意供股前后的持股变化
                - 识别关联方和非关联方持股
                - 查找公告日股价和当前股价信息
                - 计算并提取股价变化趋势
                
                百分比处理：
                - 保留1位小数：75.2%
                - 小数形式转换：0.752 → 75.2%
                - 分数形式转换：3/4 → 75.0%
                
                输出格式：严格按照字段名称输出百分比，一行一个字段，使用中文冒号分隔。
                
                时间标注：
                - 在输出结果中标注分析基准时间（如：分析时间：2025年8月21日）
                - 标注公告期间和派送期间的时间范围（如可获得）
                - 明确各项数据的时间有效性
"""

    def _load_recall_query(self) -> str:
        """加载股权结构召回查询关键词（增强版）"""
        return "CCASS 控股股东 公众持股 机构投资者 持股比例 股东结构 中央结算 股东 持股 公众股东 机构 投资者 大股东 控制权 股份持有"

    def _validate_specific_field(self, field_name: str, field_value: str) -> str:
        """股权结构字段的特定验证"""
        if field_value == "文档未提及":
            return field_value

        # 根据字段类型进行不同的格式化
        if field_name in ["公告日股价", "当前股价"]:
            # 股价字段格式化
            formatted_price = self._format_stock_price(field_value)
            if formatted_price:
                return formatted_price
        elif field_name in ["股价变化率", "期间券商持股前5变化率", "期间券商持股前10变化率"]:
            # 变化率字段格式化
            formatted_change = self._format_price_change_rate(field_value)
            if formatted_change:
                return formatted_change
        elif field_name in ["公告日券商持股前5", "公告日券商持股前10", "派送日券商持股前5", "派送日券商持股前10"]:
            # 券商持股数量字段格式化
            formatted_holdings = self._format_broker_holdings(field_value)
            if formatted_holdings:
                return formatted_holdings
        else:
            # 其他字段都是百分比格式
            formatted_percentage = self._format_ownership_percentage(field_value)
            if formatted_percentage:
                return formatted_percentage

        return field_value

    def _format_ownership_percentage(self, value: str) -> str:
        """格式化持股百分比"""
        try:
            # 提取数字部分
            numbers = re.findall(r'[\d.]+', value)
            if not numbers:
                return value

            percentage = float(numbers[0])

            # 处理不同的数值形式
            if percentage <= 1 and "%" not in value:
                # 小数形式：0.752 → 75.2%
                percentage *= 100
            elif percentage > 100:
                # 可能是错误的格式，保持原值
                return value

            # 格式化为1位小数的百分比
            return f"{percentage:.1f}%"

        except (ValueError, IndexError):
            # 处理分数形式
            if "/" in value:
                try:
                    fraction_parts = value.split("/")
                    if len(fraction_parts) == 2:
                        numerator = float(re.findall(r'[\d.]+', fraction_parts[0])[0])
                        denominator = float(re.findall(r'[\d.]+', fraction_parts[1])[0])
                        percentage = (numerator / denominator) * 100
                        return f"{percentage:.1f}%"
                except:
                    pass

            # 确保有%符号
            if "%" not in value and any(char.isdigit() for char in value):
                return f"{value}%"

            return value

    def _format_stock_price(self, value: str) -> str:
        """格式化股价（港币）"""
        try:
            # 提取数字部分
            numbers = re.findall(r'[\d.]+', value)
            if not numbers:
                return value

            price = float(numbers[0])

            # 格式化为2位小数的港币格式
            return f"{price:.2f}"

        except (ValueError, IndexError):
            return value

    def _format_price_change_rate(self, value: str) -> str:
        """格式化股价变化率"""
        try:
            # 提取数字部分（可能包含负号）
            numbers = re.findall(r'[-]?[\d.]+', value)
            if not numbers:
                return value

            change_rate = float(numbers[0])

            # 如果原值不包含%，且数值在-1到1之间，转换为百分比
            if "%" not in value and -1 <= change_rate <= 1:
                change_rate *= 100

            # 格式化为1位小数的百分比，保留正负号
            return f"{change_rate:+.1f}%"

        except (ValueError, IndexError):
            # 确保有%符号
            if "%" not in value and any(char.isdigit() for char in value):
                return f"{value}%"
            return value

    def _format_broker_holdings(self, value: str) -> str:
        """格式化券商持股数量"""
        try:
            # 如果值已经是数字格式
            if isinstance(value, (int, float)):
                return f"{int(value):,}"

            # 提取数字部分
            numbers = re.findall(r'[\d,]+', str(value).replace(' ', ''))
            if not numbers:
                return value

            # 移除逗号并转换为整数
            holdings = int(numbers[0].replace(',', ''))

            # 格式化为带千位分隔符的整数
            return f"{holdings:,}"

        except (ValueError, IndexError):
            return value

    async def extract(self, stock_code: str, context: Dict[str, Any] = None) -> FieldExtractionResult:
        """
        股权结构字段提取（集成回退机制）
        
        提取流程：
        1. 优先使用LLM+向量搜索提取完整字段信息
        2. 如果关键字段提取失败，回退使用StockDataTool获取：
           - CCASS持股占比：从CCASS数据获取
           - 双时间股价：从公告日期和当前时间获取股价数据
        3. 合并结果并应用字段映射
        
        Args:
            stock_code: 股票代码
            context: 上下文数据
            
        Returns:
            字段提取结果（集成回退数据）
        """
        # 股票代码格式标准化：移除.hk/.HK后缀以确保与StockDataTool兼容
        normalized_stock_code = stock_code
        if stock_code and isinstance(stock_code, str):
            if stock_code.lower().endswith('.hk'):
                normalized_stock_code = stock_code[:-3]
                logger.info(f"股票代码格式标准化: {stock_code} -> {normalized_stock_code}")

        # 使用标准化后的股票代码继续处理
        stock_code = normalized_stock_code
        # 执行基础的LLM提取
        base_result = await super().extract(stock_code, context)

        # 如果回退机制被禁用，直接返回基础结果
        if not self.fallback_enabled:
            return base_result

        try:
            # 检查是否需要回退机制补充数据
            need_ccass_fallback = (
                    not base_result.success or not base_result.extracted_fields or base_result.extracted_fields.get(
                'CCASS持股占比') == '文档未提及' or not base_result.extracted_fields.get('CCASS持股占比'))

            # 检查是否需要双时间股价回退（如果上下文中有公告日期）
            # 支持中文和英文字段名：公告日期 或 announcement_date
            announcement_date = None
            if context:
                announcement_date = context.get('announcement_date') or context.get('公告日期')

            need_price_fallback = (announcement_date and (
                    not base_result.extracted_fields or base_result.extracted_fields.get(
                '公告日股价') == '文档未提及' or base_result.extracted_fields.get(
                '当前股价') == '文档未提及' or not base_result.extracted_fields.get(
                '公告日股价') or not base_result.extracted_fields.get('当前股价')))

            # 检查是否需要券商持股数据回退（如果有公告日期）
            broker_holding_fields = ["公告日券商持股前5", "公告日券商持股前10", "派送日券商持股前5",
                                     "派送日券商持股前10", "期间券商持股前5变化率", "期间券商持股前10变化率"]
            need_broker_fallback = (announcement_date and any(
                base_result.extracted_fields.get(field) == '文档未提及' or not base_result.extracted_fields.get(field)
                for field in broker_holding_fields))

            need_fallback = need_ccass_fallback or need_price_fallback or need_broker_fallback

            if need_fallback:
                logger.info(f"股权结构字段LLM提取不完整，启用StockDataTool回退机制: {stock_code}")
                await self._apply_stock_data_fallback(stock_code, base_result, context)

            # 在字段值后添加日期标注
            self._append_date_annotations_to_fields(base_result, context)

            return base_result

        except Exception as e:
            logger.error(f"股权结构回退机制执行失败 {stock_code}: {e}")
            # 回退机制失败时，返回原始结果
            return base_result

    async def _apply_stock_data_fallback(self, stock_code: str, result: FieldExtractionResult,
                                         context: Dict[str, Any] = None) -> None:
        """
        应用StockDataTool回退机制（支持双时间股价）
        
        Args:
            stock_code: 股票代码
            result: 要修改的提取结果
            context: 上下文数据（包含公告日期等信息）
        """
        try:
            # 初始化extracted_fields如果不存在
            if not result.extracted_fields:
                result.extracted_fields = {}

            # 获取CCASS数据（如果需要）
            need_ccass = (
                    result.extracted_fields.get('CCASS持股占比') == '文档未提及' or not result.extracted_fields.get(
                'CCASS持股占比'))

            if need_ccass:
                await self._fetch_ccass_data(stock_code, result)

            # 获取双时间股价数据（如果需要且有公告日期）
            # 支持中文和英文字段名：公告日期 或 announcement_date
            announcement_date = None
            if context:
                announcement_date = context.get('announcement_date') or context.get('公告日期')

            if announcement_date:
                await self._fetch_dual_time_price_data(stock_code, result, context)

                # 获取券商持股数据（如果需要）
                broker_holding_fields = ["公告日券商持股前5", "公告日券商持股前10", "派送日券商持股前5",
                                         "派送日券商持股前10", "期间券商持股前5变化率", "期间券商持股前10变化率"]
                need_broker_data = any(
                    result.extracted_fields.get(field) == '文档未提及' or not result.extracted_fields.get(field) for
                    field in broker_holding_fields)

                if need_broker_data:
                    await self._fetch_broker_holdings_data(stock_code, result, context)

        except Exception as e:
            logger.error(f"执行StockDataTool回退机制异常 {stock_code}: {e}")

    async def _fetch_ccass_data(self, stock_code: str, result: FieldExtractionResult) -> None:
        """获取CCASS数据"""
        try:
            capability_result = await self.stock_data_tool.execute(stock_code=stock_code, include_ccass=True,
                                                                   include_price=False, include_market_cap=False)

            if capability_result.success and capability_result.data:
                data = capability_result.data

                # 字段映射：free_float_ratio → CCASS持股占比
                free_float_ratio = data.get('free_float_ratio')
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
        """获取双时间股价数据"""
        try:
            # 支持中文和英文字段名：公告日期 或 announcement_date
            announcement_date = context.get('announcement_date') or context.get('公告日期')
            if not announcement_date:
                logger.warning(f"缺少公告日期，无法获取双时间股价数据: {stock_code}")
                return

            # 使用StockDataTool的双时间股价获取功能
            capability_result = await self.stock_data_tool.get_dual_time_stock_data(stock_code=stock_code,
                                                                                    announcement_date=announcement_date)

            if capability_result.success and capability_result.data:
                data = capability_result.data

                # 字段映射：双时间股价数据
                if data.get('announcement_price_hkd'):
                    price_str = f"{float(data['announcement_price_hkd']):.2f}"
                    result.extracted_fields['公告日股价'] = price_str
                    logger.info(f"回退机制成功补充公告日股价: {price_str}")

                if data.get('current_price_hkd'):
                    price_str = f"{float(data['current_price_hkd']):.2f}"
                    result.extracted_fields['当前股价'] = price_str
                    logger.info(f"回退机制成功补充当前股价: {price_str}")

                if data.get('price_change_ratio') is not None:
                    change_rate = float(data['price_change_ratio'])
                    change_str = f"{change_rate:+.1%}"
                    result.extracted_fields['股价变化率'] = change_str
                    logger.info(f"回退机制成功补充股价变化率: {change_str}")

                # 更新元数据
                dual_time_fields = []
                if data.get('announcement_price_hkd'):
                    dual_time_fields.append('公告日股价')
                if data.get('current_price_hkd'):
                    dual_time_fields.append('当前股价')
                if data.get('price_change_ratio') is not None:
                    dual_time_fields.append('股价变化率')

                if dual_time_fields:
                    self._update_result_metadata(result, 'DualTimePrice', dual_time_fields,
                                                 data.get('data_sources', {}))

            else:
                logger.warning(f"双时间股价数据获取失败 {stock_code}: {capability_result.error_message}")

        except Exception as e:
            logger.error(f"获取双时间股价数据异常 {stock_code}: {e}")

    async def _fetch_broker_holdings_data(self, stock_code: str, result: FieldExtractionResult,
                                          context: Dict[str, Any]) -> None:
        """获取券商持股数据"""
        try:
            # 从上下文获取日期信息
            announcement_date = context.get('announcement_date') or context.get('公告日期')
            allotment_date = context.get('allotment_date') or context.get('派送日')

            if not announcement_date:
                logger.warning(f"缺少公告日期，跳过券商持股数据获取: {stock_code}")
                return

            # 使用StockDataTool获取券商持股数据
            capability_result = await self.stock_data_tool.get_broker_holdings_data(stock_code=stock_code,
                announcement_date=announcement_date, distribution_date=allotment_date)

            if capability_result.success and capability_result.data:
                data = capability_result.data

                # 映射券商持股字段
                # 公告日前5和前10券商持股数
                if data.get('announcement_top5_brokers') is not None:
                    result.extracted_fields['公告日券商持股前5'] = self._format_broker_holdings(
                        data['announcement_top5_brokers'])

                if data.get('announcement_top10_brokers') is not None:
                    result.extracted_fields['公告日券商持股前10'] = self._format_broker_holdings(
                        data['announcement_top10_brokers'])

                # 派送日前5和前10券商持股数（如果有派送日）
                if allotment_date:
                    if data.get('distribution_top5_brokers') is not None:
                        result.extracted_fields['派送日券商持股前5'] = self._format_broker_holdings(
                            data['distribution_top5_brokers'])

                    if data.get('distribution_top10_brokers') is not None:
                        result.extracted_fields['派送日券商持股前10'] = self._format_broker_holdings(
                            data['distribution_top10_brokers'])

                    # 变化率
                    if data.get('top5_brokers_change_rate'):
                        result.extracted_fields['期间券商持股前5变化率'] = data['top5_brokers_change_rate']

                    if data.get('top10_brokers_change_rate'):
                        result.extracted_fields['期间券商持股前10变化率'] = data['top10_brokers_change_rate']
                else:
                    # 没有派送日的情况下，设置为"未到派送日"
                    result.extracted_fields['派送日券商持股前5'] = "未到派送日"
                    result.extracted_fields['派送日券商持股前10'] = "未到派送日"
                    result.extracted_fields['期间券商持股前5变化率'] = "未到派送日"
                    result.extracted_fields['期间券商持股前10变化率'] = "未到派送日"

                broker_fields = ['公告日券商持股前5', '公告日券商持股前10', '派送日券商持股前5', '派送日券商持股前10',
                                 '期间券商持股前5变化率', '期间券商持股前10变化率']
                updated_fields = [field for field in broker_fields if
                                  field in result.extracted_fields and result.extracted_fields[field] != '文档未提及']

                if updated_fields:
                    logger.info(f"回退机制成功补充券商持股数据: {', '.join(updated_fields)}")
                    self._update_result_metadata(result, 'broker_holdings', updated_fields,
                                                 data.get('data_sources', {}))
            else:
                logger.warning(f"券商持股数据获取失败 {stock_code}: {capability_result.error_message}")

        except Exception as e:
            logger.error(f"获取券商持股数据异常 {stock_code}: {e}")

    def _update_result_metadata(self, result: FieldExtractionResult, source_type: str, fields: list,
                                data_sources: dict) -> None:
        """更新结果元数据"""
        if not result.metadata:
            result.metadata = {}

        # 合并回退信息
        if 'fallback_applied' not in result.metadata:
            result.metadata['fallback_applied'] = True
            result.metadata['fallback_source'] = 'StockDataTool'
            result.metadata['fallback_fields'] = []
            result.metadata['data_sources'] = {}

        result.metadata['fallback_fields'].extend(fields)
        result.metadata['data_sources'].update(data_sources)

        # 更新字段数量和成功状态
        result.fields_count = len([v for v in result.extracted_fields.values() if v != '文档未提及'])

        if not result.success and result.fields_count > 0:
            result.success = True
            result.error_message = None

    def _convert_decimal_to_percentage(self, decimal_value: Optional[Decimal]) -> str:
        """
        转换Decimal值到百分比字符串格式
        
        Args:
            decimal_value: Decimal类型的比例值（如0.752）
            
        Returns:
            格式化的百分比字符串（如"75.2%"）
        """
        if decimal_value is None:
            return "文档未提及"

        try:
            # Decimal转换为百分比
            percentage = float(decimal_value) * 100
            return f"{percentage:.1f}%"

        except (ValueError, TypeError):
            return "文档未提及"

    def _append_date_annotations_to_fields(self, result: FieldExtractionResult, context: Dict[str, Any] = None) -> None:
        """
        在字段值后添加具体日期标注
        
        Args:
            result: 提取结果
            context: 上下文数据（包含公告日期和派送日期）
        """
        try:
            if not result.extracted_fields or not context:
                return

            # 获取日期信息
            announcement_date = context.get('announcement_date') or context.get('公告日期')
            allotment_date = context.get('allotment_date') or context.get('派送日')
            current_date = datetime.now().strftime("%Y-%m-%d")

            # 为不同字段添加相应的日期标注
            for field_name, field_value in result.extracted_fields.items():
                if field_value == '文档未提及' or not field_value:
                    continue

                # 公告日相关字段
                if field_name in ['公告日股价', '公告日券商持股前5', '公告日券商持股前10'] and announcement_date:
                    result.extracted_fields[field_name] = f"{field_value} ({announcement_date})"

                # 派送日相关字段
                elif field_name in ['派送日券商持股前5', '派送日券商持股前10'] and allotment_date:
                    result.extracted_fields[field_name] = f"{field_value} ({allotment_date})"

                # 当前股价字段
                elif field_name == '当前股价':
                    result.extracted_fields[field_name] = f"{field_value} ({current_date})"

                # 变化率字段（表示期间变化）
                elif field_name in ['股价变化率', '期间券商持股前5变化率',
                                    '期间券商持股前10变化率'] and announcement_date:
                    # 股价变化率始终使用公告日至当前日期，因为计算基于当前股价
                    if field_name == '股价变化率':
                        result.extracted_fields[field_name] = f"{field_value} ({announcement_date}至{current_date})"
                    else:
                        # 券商持股变化率使用派送日期间
                        if allotment_date:
                            result.extracted_fields[field_name] = f"{field_value} ({announcement_date}至{allotment_date})"
                        else:
                            result.extracted_fields[field_name] = f"{field_value} ({announcement_date}至{current_date})"

            logger.info("已为相关字段添加日期标注")

        except Exception as e:
            logger.warning(f"添加字段日期标注失败: {e}")

    def set_fallback_enabled(self, enabled: bool) -> None:
        """
        设置回退机制开关
        
        Args:
            enabled: 是否启用回退机制
        """
        self.fallback_enabled = enabled
        logger.info(f"股权结构提取器回退机制已{'启用' if enabled else '禁用'}")
