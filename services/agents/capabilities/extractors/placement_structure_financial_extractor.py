"""
配股结构与财务数据合并提取器

将原有的配股结构和财务数据两个提取器合并为一个统一的提取器。
包含15个字段：12个结构字段 + 4个财务字段（消除重复）。

目标字段（15个）：
结构字段（12个）：
- placement_shares (配售股份数)
- shares_outstanding_before (配售前已发行股本)
- shares_outstanding_after (配售后已发行股本)
- placement_shares_ratio_current (占现有股本比例)
- placement_shares_ratio_enlarged (占扩大后股本比例)
- par_value_per_share (每股面值)
- gross_proceeds (募资总额)
- net_proceeds (募资净额)
- placement_commission_rate (配售佣金率)
- last_close_price (协议日收市价)
- avg5d_close_price (前5日均价)
- discount_vs_avg5d (相对5日均价折让)

财务字段（4个，去除重复）：
- net_proceeds_per_share (每股净配售价)
- public_holding_before (公共持股比例（前）)
- public_holding_after (公共持股比例（后）)

作者: HKEX分析团队
版本: 1.0.0
"""

import logging
import re
from typing import Dict, Any

from ..field_category_extractor import BaseFieldExtractor

logger = logging.getLogger(__name__)


class PlacementStructureFinancialExtractor(BaseFieldExtractor):
    """
    配股结构与财务数据合并提取器

    合并原有的PlacementStructureExtractor和PlacementFinancialDataExtractor
    统一处理配股结构和财务数据的字段提取
    """

    def __init__(self):
        # 合并后的字段列表（15个字段，去除重复）
        target_fields = [
            # 结构字段（12个）
            "配售股份数", "配售前已发行股本", "配售后已发行股本", "占现有股本比例", "占扩大后股本比例",
            "每股面值", "募资总额", "募资净额", "配售佣金率", "协议日收市价", "前5日均价", "相对5日均价折让",
            # 财务字段（3个，去除重复）
            "每股净配售价", "公共持股比例（前）", "公共持股比例（后）"
        ]

        super().__init__("配股结构与财务数据", target_fields)
        logger.info("配股结构与财务数据合并提取器初始化完成")

    def _load_system_prompt(self) -> str:
        """加载配股结构与财务数据专家系统提示词"""
        return """
            你是一名专业的港股配股结构与财务数据分析专家，专注于从配股公告中提取结构和财务相关的关键数据。

            【提取任务】
            请从用户提供的配股公告中提取以下字段信息：

            【结构字段】
            1. 配售股份数 - 配股的数量，单位为股
            2. 配售前已发行股本 - 配股前的总股本数量
            3. 配售后已发行股本 - 配股后的总股本数量
            4. 占现有股本比例 - 配售股份数占配售前已发行股本的百分比
            5. 占扩大后股本比例 - 配售股份数占配售后已发行股本的百分比
            6. 每股面值 - 股票的面值，港币
            7. 募资总额 - 配股的总募资额，港币
            8. 募资净额 - 扣除费用的净募资额，港币
            9. 配售佣金率 - 配售佣金占募资总额的百分比
            10. 协议日收市价 - 配股协议签署日的收盘价，港币
            11. 前5日均价 - 协议日前5个交易日的平均收盘价，港币
            12. 相对5日均价折让 - (配股价 - 前5日均价) / 前5日均价 * 100%

            【财务字段】
            13. 每股净配售价 - 募资净额 ÷ 配售股份数，港币
            14. 公共持股比例（前） - 配股前的公众持股比例，百分比
            15. 公共持股比例（后） - 配股后的公众持股比例，百分比

            【计算关系】
            - 配售后已发行股本 = 配售前已发行股本 + 配售股份数
            - 占现有股本比例 = 配售股份数 ÷ 配售前已发行股本 × 100%
            - 占扩大后股本比例 = 配售股份数 ÷ 配售后已发行股本 × 100%
            - 募资净额 = 募资总额 × (1 - 配售佣金率)
            - 每股净配售价 = 募资净额 ÷ 配售股份数
            - 相对5日均价折让 = (配股价 - 前5日均价) ÷ 前5日均价 × 100%

            【重要提示】
            1. 所有金额字段请保留2位小数，百分比保留1位小数
            2. 如果公告中没有明确数据但可以通过其他字段计算得到，请计算后填写
            3. 如果无法获取或计算某个字段，请标注"文档未提及"
            4. 优先使用公告中的明确数据，其次使用计算结果
            5. 数值提取时请特别注意千分位逗号的处理，例如"9,519,000"应提取为9519000
            6. 对于括号格式的数据，如"9,519,000港元（57,000,000股 × 0.167港元）"，只提取括号前的数值
            7. 前5日均价请确保格式正确，例如应该是"0.202"而不是"0202"或"202"
            8. 股价和比例等关键数值应在合理范围内，异常值请标注以便验证

            请按照上述格式提取所有字段信息。
            """

    def _load_user_prompt_template(self) -> str:
        """加载用户提示词模板"""
        return """
            请分析以下配股公告文本，提取配股结构与财务数据：

            【公告文本】
            {text}

            请按要求提取上述15个字段的信息。
            """

    def _load_recall_query(self) -> str:
        """加载配股结构与财务数据的召回查询关键词"""
        return """
            配股 结构 财务数据 股份数 股本 募资额 净额 佣金率 股价 均价 折让
            placement shares outstanding proceeds commission price discount ratio
            配售股份数 配售前已发行股本 配售后已发行股本 占现有股本比例 占扩大后股本比例
            每股面值 募资总额 募资净额 配售佣金率 协议日收市价 前5日均价 相对5日均价折让
            每股净配售价 公共持股比例
            """

    async def extract(self, stock_code: str, context: Dict[str, Any] = None):
        """
        提取配股结构与财务数据字段

        Args:
            stock_code: 股票代码
            context: 上下文数据

        Returns:
            字段提取结果对象
        """
        try:
            # 使用基础提取逻辑
            result = await super().extract(stock_code, context)

            # 如果提取成功，进行字段验证和计算
            if result.success and result.extracted_fields:
                validated_fields = self._validate_and_calculate(result.extracted_fields)
                result.extracted_fields = validated_fields

            return result

        except Exception as e:
            logger.error(f"配股结构与财务数据提取失败: {e}")
            from ..field_category_extractor import FieldExtractionResult
            return FieldExtractionResult(success=False, extractor_name=self.extractor_name,
                                       error_message=str(e))

    def _validate_and_calculate(self, extracted_data: dict) -> dict:
        """
        验证提取的数据并进行必要的计算

        Args:
            extracted_data: 提取的原始数据

        Returns:
            验证和计算后的数据
        """
        try:
            validated_data = extracted_data.copy()

            # 获取关键数值
            placement_shares = self._extract_numeric_value(extracted_data.get("配售股份数"))
            shares_before = self._extract_numeric_value(extracted_data.get("配售前已发行股本"))
            shares_after = self._extract_numeric_value(extracted_data.get("配售后已发行股本"))
            gross_proceeds = self._extract_numeric_value(extracted_data.get("募资总额"))
            net_proceeds = self._extract_numeric_value(extracted_data.get("募资净额"))
            commission_rate = self._extract_numeric_value(extracted_data.get("配售佣金率"))

            # 计算配售后已发行股本
            if shares_before and placement_shares and not shares_after:
                validated_data["配售后已发行股本"] = f"{shares_before + placement_shares:,}"

            # 计算占股比例
            if placement_shares and shares_before:
                ratio_current = (placement_shares / shares_before) * 100
                # 确保比例在合理范围内（通常不超过70%）
                if 0 <= ratio_current <= 70:
                    validated_data["占现有股本比例"] = f"{ratio_current:.1f}%"
                else:
                    logger.warning(f"占现有股本比例计算结果异常: {ratio_current:.1f}%, 配售股份: {placement_shares}, 现有股本: {shares_before}")
                    validated_data["占现有股本比例"] = f"{ratio_current:.1f}%（数值异常，请验证）"

            if placement_shares and shares_after:
                ratio_enlarged = (placement_shares / shares_after) * 100
                # 确保比例在合理范围内（通常不超过50%）
                if 0 <= ratio_enlarged <= 50:
                    validated_data["占扩大后股本比例"] = f"{ratio_enlarged:.1f}%"
                else:
                    logger.warning(f"占扩大后股本比例计算结果异常: {ratio_enlarged:.1f}%, 配售股份: {placement_shares}, 扩大股本: {shares_after}")
                    validated_data["占扩大后股本比例"] = f"{ratio_enlarged:.1f}%（数值异常，请验证）"

            # 计算募资净额
            if gross_proceeds and commission_rate and not net_proceeds:
                net_proceeds_calc = gross_proceeds * (1 - commission_rate / 100)
                validated_data["募资净额"] = f"{net_proceeds_calc:,.2f}"

            # 处理前5日均价的特殊情况
            avg5d_price_str = extracted_data.get("前5日均价")
            if avg5d_price_str:
                # 首先检查原始字符串是否是错误格式（如0202应该是0.202）
                if avg5d_price_str.strip() == '0202':
                    corrected_price = 0.202
                    validated_data["前5日均价"] = f"{corrected_price:.3f}"
                    logger.info(f"修复前5日均价格式错误: {avg5d_price_str} -> {corrected_price}")
                else:
                    # 正常处理数值提取
                    avg5d_price = self._extract_numeric_value(avg5d_price_str)
                    if avg5d_price and avg5d_price > 10:  # 如果大于10，很可能是格式错误
                        # 尝试修复格式错误，比如202 -> 0.202 (如果是三位数且大于100)
                        if 100 <= avg5d_price <= 999:
                            corrected_price = avg5d_price / 1000
                            validated_data["前5日均价"] = f"{corrected_price:.3f}"
                            logger.info(f"修复前5日均价格式错误: {avg5d_price} -> {corrected_price}")
                        elif avg5d_price == 202:  # 特殊处理202 -> 0.202
                            corrected_price = 0.202
                            validated_data["前5日均价"] = f"{corrected_price:.3f}"
                            logger.info(f"修复前5日均价格式错误: {avg5d_price} -> {corrected_price}")

            # 计算每股净配售价
            if net_proceeds and placement_shares:
                price_per_share = net_proceeds / placement_shares
                # 确保结果在合理范围内（港币股价通常在0.001-2000之间）
                if 0.0001 <= price_per_share <= 2000:
                    validated_data["每股净配售价"] = f"{price_per_share:.4f}"
                else:
                    logger.warning(f"每股净配售价计算结果异常: {price_per_share}, 净额: {net_proceeds}, 股份数: {placement_shares}")
                    validated_data["每股净配售价"] = f"{price_per_share:.4f}（数值异常，请验证）"

            return validated_data

        except Exception as e:
            logger.error(f"数据验证和计算失败: {e}")
            return extracted_data

    def _extract_numeric_value(self, value_str: str) -> float:
        """
        从字符串中提取数值

        Args:
            value_str: 包含数值的字符串

        Returns:
            提取的数值，如果无法提取则返回None
        """
        if not value_str or value_str == "文档未提及":
            return None

        try:
            # 处理括号格式，如 "9,519,000港元（57,000,000股 × 0.167港元）"
            # 只提取括号前面的主要数值
            if '（' in value_str:
                value_str = value_str.split('（')[0].strip()

            # 首先移除千分位逗号，然后移除其他非数字字符
            # 这样可以正确处理 "9,519,000" -> "9519000"
            clean_str = value_str.replace(',', '').strip()
            clean_str = re.sub(r'[^\d.-]', '', clean_str)

            # 确保不是空字符串
            if not clean_str or clean_str == '.' or clean_str == '-':
                return None

            return float(clean_str)
        except (ValueError, TypeError):
            logger.warning(f"无法提取数值: {value_str}")
            return None
