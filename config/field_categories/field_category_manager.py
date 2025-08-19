"""
字段分类管理器

统一管理供股Agent的字段分类配置，提供字段验证、模板生成、
配置加载等核心功能。支持动态配置更新和高性能缓存机制。

作者: HKEX分析团队
版本: 1.0.0
"""

import json
import logging
import re
from typing import Dict, List, Any, Optional, Callable, Union
from dataclasses import dataclass
from pathlib import Path
from functools import lru_cache, partial
from datetime import datetime
import asyncio

logger = logging.getLogger(__name__)


class FieldNotFoundError(Exception):
    """字段未找到异常"""
    pass


class FieldValidationError(Exception):
    """字段验证异常"""
    pass


class ConfigurationLoadError(Exception):
    """配置加载异常"""
    pass


@dataclass
class FieldValidationResult:
    """字段验证结果"""
    is_valid: bool
    validated_value: str
    error_message: str = ""
    validation_metadata: Dict[str, Any] = None
    
    def __post_init__(self):
        if self.validation_metadata is None:
            self.validation_metadata = {}


@dataclass
class FieldGroupInfo:
    """字段组信息"""
    group_name: str
    description: str
    fields: List[str]
    category: str
    template: Optional[str] = None


class FieldCategoryManager:
    """
    字段分类管理器
    
    提供统一的字段配置管理、验证、模板生成等功能。
    支持多种字段类型的验证和动态配置重载。
    """
    
    def __init__(self, config_dir: str = None):
        """
        初始化字段分类管理器
        
        Args:
            config_dir: 配置文件目录路径，默认为当前目录
        """
        self.config_dir = Path(config_dir) if config_dir else Path(__file__).parent
        
        # 配置数据
        self._categories: Dict[str, Dict[str, Any]] = {}
        self._field_definitions: Dict[str, Dict[str, Any]] = {}
        self._field_groups: Dict[str, FieldGroupInfo] = {}
        self._validation_config: Dict[str, Any] = {}
        
        # 缓存和性能优化
        self._template_cache: Dict[str, str] = {}
        self._validator_cache: Dict[str, Callable] = {}
        
        # 配置文件列表
        self._config_files = [
            "financial_stock_fields.json",
            "process_result_fields.json"
        ]
        
        # 初始化配置
        self._load_all_configurations()
        
        logger.info("字段分类管理器初始化完成")
    
    def _load_all_configurations(self):
        """加载所有配置文件"""
        try:
            for config_file in self._config_files:
                self._load_single_configuration(config_file)
            
            self._build_unified_index()
            logger.info(f"成功加载 {len(self._config_files)} 个配置文件")
            
        except Exception as e:
            logger.error(f"加载配置文件失败: {e}")
            raise ConfigurationLoadError(f"配置加载失败: {e}")
    
    def _load_single_configuration(self, filename: str):
        """加载单个配置文件"""
        config_path = self.config_dir / filename
        
        if not config_path.exists():
            raise ConfigurationLoadError(f"配置文件不存在: {config_path}")
        
        try:
            with open(config_path, 'r', encoding='utf-8') as f:
                config_data = json.load(f)
            
            category_name = config_data.get("category_name")
            if not category_name:
                raise ValueError(f"配置文件 {filename} 缺少 category_name")
            
            # 存储分类配置
            self._categories[category_name] = config_data
            
            # 提取字段定义
            field_definitions = config_data.get("field_definitions", {})
            for field_name, field_config in field_definitions.items():
                field_config["category"] = category_name
                self._field_definitions[field_name] = field_config
            
            # 提取字段组信息
            field_groups = config_data.get("field_groups", {})
            for group_key, group_info in field_groups.items():
                group_obj = FieldGroupInfo(
                    group_name=group_info.get("group_name", group_key),
                    description=group_info.get("description", ""),
                    fields=group_info.get("fields", []),
                    category=category_name
                )
                self._field_groups[f"{category_name}.{group_key}"] = group_obj
            
            # 合并验证配置
            validation_config = config_data.get("validation_config", {})
            self._validation_config.update(validation_config)
            
            logger.info(f"加载配置文件 {filename}: {len(field_definitions)} 个字段")
            
        except json.JSONDecodeError as e:
            raise ConfigurationLoadError(f"JSON解析失败 {filename}: {e}")
        except Exception as e:
            raise ConfigurationLoadError(f"加载配置文件失败 {filename}: {e}")
    
    def _build_unified_index(self):
        """构建统一索引"""
        # 清理缓存
        self._template_cache.clear()
        self._validator_cache.clear()
        
        logger.info(f"构建统一索引: "
                   f"{len(self._field_definitions)} 个字段, "
                   f"{len(self._field_groups)} 个字段组, "
                   f"{len(self._categories)} 个分类")
    
    async def reload_configurations(self):
        """异步重新加载配置"""
        try:
            await asyncio.to_thread(self._load_all_configurations)
            logger.info("配置重新加载完成")
        except Exception as e:
            logger.error(f"配置重新加载失败: {e}")
            raise
    
    def get_field_definition(self, field_name: str) -> Dict[str, Any]:
        """
        获取字段定义
        
        Args:
            field_name: 字段名称
            
        Returns:
            字段定义字典
            
        Raises:
            FieldNotFoundError: 字段不存在
        """
        if field_name not in self._field_definitions:
            raise FieldNotFoundError(f"字段 '{field_name}' 未找到")
        
        return self._field_definitions[field_name].copy()
    
    def get_fields_by_category(self, category: str) -> List[str]:
        """
        根据分类获取字段列表
        
        Args:
            category: 分类名称
            
        Returns:
            字段名称列表
        """
        return [field_name for field_name, field_config in self._field_definitions.items()
                if field_config.get("category") == category]
    
    def get_fields_by_group(self, category: str, group: str) -> List[str]:
        """
        根据分类和组获取字段列表
        
        Args:
            category: 分类名称
            group: 组名称
            
        Returns:
            字段名称列表
        """
        group_key = f"{category}.{group}"
        if group_key in self._field_groups:
            return self._field_groups[group_key].fields.copy()
        return []
    
    def validate_field(self, field_name: str, value: Any) -> FieldValidationResult:
        """
        验证字段值
        
        Args:
            field_name: 字段名称
            value: 字段值
            
        Returns:
            验证结果
        """
        try:
            field_config = self.get_field_definition(field_name)
            field_type = field_config.get("field_type", "text")
            validation_rules = field_config.get("validation_rules", {})
            
            # 获取或创建验证器
            validator = self._get_field_validator(field_type)
            
            # 执行验证
            validated_value = validator(value, validation_rules)
            
            return FieldValidationResult(
                is_valid=True,
                validated_value=validated_value,
                validation_metadata={
                    "field_type": field_type,
                    "original_value": value,
                    "validation_rules": validation_rules
                }
            )
            
        except FieldNotFoundError as e:
            return FieldValidationResult(
                is_valid=False,
                validated_value=str(value),
                error_message=str(e)
            )
        except Exception as e:
            return FieldValidationResult(
                is_valid=False,
                validated_value=str(value),
                error_message=f"验证失败: {e}"
            )
    
    def validate_fields_batch(self, field_values: Dict[str, Any]) -> Dict[str, FieldValidationResult]:
        """
        批量验证字段
        
        Args:
            field_values: 字段值字典
            
        Returns:
            验证结果字典
        """
        results = {}
        for field_name, value in field_values.items():
            results[field_name] = self.validate_field(field_name, value)
        return results
    
    @lru_cache(maxsize=128)
    def _get_field_validator(self, field_type: str) -> Callable:
        """获取字段验证器（带缓存）"""
        if field_type == "currency":
            return self._validate_currency
        elif field_type == "date":
            return self._validate_date
        elif field_type == "percentage":
            return self._validate_percentage
        elif field_type == "number":
            return self._validate_number
        elif field_type == "ratio":
            return self._validate_ratio
        elif field_type == "text":
            return self._validate_text
        else:
            return self._validate_default
    
    def _validate_currency(self, value: Any, rules: Dict[str, Any]) -> str:
        """验证货币类型字段"""
        value_str = str(value).strip()
        
        # 检查是否包含货币单位
        currency_units = self._validation_config.get("currency_units", ["港元", "HKD", "HK$", "元"])
        
        # 提取数值和单位
        import re
        pattern = r'([0-9,.-]+)\s*([^\d\s]*)'
        match = re.search(pattern, value_str)
        
        if not match:
            raise FieldValidationError(f"无效的货币格式: {value_str}")
        
        number_part = match.group(1).replace(',', '')
        unit_part = match.group(2) or ""
        
        # 验证数值
        try:
            numeric_value = float(number_part)
        except ValueError:
            raise FieldValidationError(f"无效的数值: {number_part}")
        
        # 验证最小值
        min_value = rules.get("min_value", 0)
        if numeric_value < min_value:
            raise FieldValidationError(f"数值 {numeric_value} 小于最小值 {min_value}")
        
        # 确保有货币单位
        required_unit = rules.get("required_unit", "港元")
        if not unit_part:
            return f"{value_str}{required_unit}"
        elif unit_part in currency_units:
            return value_str
        else:
            return f"{number_part}{required_unit}"
    
    def _validate_date(self, value: Any, rules: Dict[str, Any]) -> str:
        """验证日期类型字段"""
        value_str = str(value).strip()
        
        # 尝试各种日期格式
        date_patterns = [
            r'(\d{4})[年-](\d{1,2})[月-](\d{1,2})日?',
            r'(\d{4})-(\d{1,2})-(\d{1,2})',
            r'(\d{1,2})[月/](\d{1,2})[日/](\d{4})',
        ]
        
        for pattern in date_patterns:
            match = re.search(pattern, value_str)
            if match:
                groups = match.groups()
                if len(groups) == 3:
                    try:
                        if len(groups[0]) == 4:  # 年份在第一位
                            year, month, day = groups
                        else:  # 年份在最后
                            month, day, year = groups
                        
                        # 验证日期有效性
                        datetime(int(year), int(month), int(day))
                        return f"{year}-{month.zfill(2)}-{day.zfill(2)}"
                    except ValueError:
                        continue
        
        # 如果所有格式都匹配失败
        raise FieldValidationError(f"无效的日期格式: {value_str}")
    
    def _validate_percentage(self, value: Any, rules: Dict[str, Any]) -> str:
        """验证百分比类型字段"""
        value_str = str(value).strip()
        
        # 提取数值部分
        percentage_pattern = r'([0-9,.-]+)\s*%?'
        match = re.search(percentage_pattern, value_str)
        
        if not match:
            raise FieldValidationError(f"无效的百分比格式: {value_str}")
        
        number_part = match.group(1).replace(',', '')
        
        try:
            numeric_value = float(number_part)
        except ValueError:
            raise FieldValidationError(f"无效的数值: {number_part}")
        
        # 验证范围
        min_value = rules.get("min_value", 0)
        max_value = rules.get("max_value", 100)
        
        if numeric_value < min_value or numeric_value > max_value:
            raise FieldValidationError(f"百分比 {numeric_value} 超出范围 [{min_value}, {max_value}]")
        
        # 确保有百分号
        if "%" not in value_str:
            return f"{number_part}%"
        return value_str
    
    def _validate_number(self, value: Any, rules: Dict[str, Any]) -> str:
        """验证数值类型字段"""
        value_str = str(value).strip()
        
        # 提取数值和单位
        number_pattern = r'([0-9,.-]+)\s*([^\d\s]*)'
        match = re.search(number_pattern, value_str)
        
        if not match:
            raise FieldValidationError(f"无效的数值格式: {value_str}")
        
        number_part = match.group(1).replace(',', '')
        unit_part = match.group(2) or ""
        
        try:
            numeric_value = float(number_part)
        except ValueError:
            raise FieldValidationError(f"无效的数值: {number_part}")
        
        # 验证最小值
        min_value = rules.get("min_value", 0)
        if numeric_value < min_value:
            raise FieldValidationError(f"数值 {numeric_value} 小于最小值 {min_value}")
        
        # 确保有单位（如果需要）
        required_unit = rules.get("required_unit")
        if required_unit and not unit_part:
            return f"{value_str}{required_unit}"
        
        return value_str
    
    def _validate_ratio(self, value: Any, rules: Dict[str, Any]) -> str:
        """验证比例类型字段"""
        value_str = str(value).strip()
        
        # 比例模式: "1供2", "每2股供1股", "2:1"
        ratio_patterns = rules.get("pattern", r'^\d+供\d+$|^每\d+股供\d+股$|^\d+:\d+$')
        
        if re.match(ratio_patterns, value_str):
            return value_str
        
        raise FieldValidationError(f"无效的比例格式: {value_str}")
    
    def _validate_text(self, value: Any, rules: Dict[str, Any]) -> str:
        """验证文本类型字段"""
        value_str = str(value).strip()
        
        # 验证长度
        max_length = rules.get("max_length", 1000)
        if len(value_str) > max_length:
            raise FieldValidationError(f"文本长度 {len(value_str)} 超过最大限制 {max_length}")
        
        return value_str
    
    def _validate_default(self, value: Any, rules: Dict[str, Any]) -> str:
        """默认验证器"""
        return str(value).strip()
    
    def get_extraction_template(self, category: str, group: str) -> str:
        """
        获取字段提取模板
        
        Args:
            category: 分类名称
            group: 字段组名称
            
        Returns:
            提取模板字符串
        """
        cache_key = f"{category}.{group}"
        
        if cache_key in self._template_cache:
            return self._template_cache[cache_key]
        
        try:
            category_config = self._categories.get(category)
            if not category_config:
                raise ValueError(f"分类 '{category}' 不存在")
            
            extraction_templates = category_config.get("extraction_templates", {})
            group_template = extraction_templates.get(group)
            
            if not group_template:
                raise ValueError(f"分类 '{category}' 中的组 '{group}' 没有模板")
            
            # 构建模板字符串
            system_prompt = group_template.get("system_prompt", "")
            user_prompt = group_template.get("user_prompt", "")
            
            template = f"系统提示: {system_prompt}\n\n用户提示模板: {user_prompt}"
            
            # 缓存模板
            self._template_cache[cache_key] = template
            
            return template
            
        except Exception as e:
            logger.error(f"获取提取模板失败: {e}")
            return f"提取 {group} 相关字段的信息"
    
    def get_recall_query_template(self, category: str, group: str) -> str:
        """
        获取召回查询模板
        
        Args:
            category: 分类名称
            group: 字段组名称
            
        Returns:
            召回查询字符串
        """
        try:
            category_config = self._categories.get(category)
            if not category_config:
                return f"{category} {group} 相关信息"
            
            extraction_templates = category_config.get("extraction_templates", {})
            group_template = extraction_templates.get(group, {})
            
            return group_template.get("recall_query", f"{category} {group}")
            
        except Exception as e:
            logger.error(f"获取召回查询模板失败: {e}")
            return f"{category} {group}"
    
    def get_field_aliases(self, field_name: str) -> List[str]:
        """
        获取字段别名列表
        
        Args:
            field_name: 字段名称
            
        Returns:
            别名列表
        """
        try:
            field_config = self.get_field_definition(field_name)
            return field_config.get("aliases", [])
        except FieldNotFoundError:
            return []
    
    def get_field_keywords(self, field_name: str) -> List[str]:
        """
        获取字段提取关键词
        
        Args:
            field_name: 字段名称
            
        Returns:
            关键词列表
        """
        try:
            field_config = self.get_field_definition(field_name)
            return field_config.get("extraction_keywords", [])
        except FieldNotFoundError:
            return []
    
    def get_statistics(self) -> Dict[str, Any]:
        """
        获取管理器统计信息
        
        Returns:
            统计信息字典
        """
        field_type_counts = {}
        category_counts = {}
        
        for field_name, field_config in self._field_definitions.items():
            field_type = field_config.get("field_type", "unknown")
            category = field_config.get("category", "unknown")
            
            field_type_counts[field_type] = field_type_counts.get(field_type, 0) + 1
            category_counts[category] = category_counts.get(category, 0) + 1
        
        return {
            "total_fields": len(self._field_definitions),
            "total_categories": len(self._categories),
            "total_field_groups": len(self._field_groups),
            "field_type_distribution": field_type_counts,
            "category_distribution": category_counts,
            "template_cache_size": len(self._template_cache),
            "validator_cache_size": len(self._validator_cache)
        }


# 全局单例实例
_field_manager_instance: Optional[FieldCategoryManager] = None


def get_field_manager() -> FieldCategoryManager:
    """
    获取字段管理器单例实例
    
    Returns:
        字段管理器实例
    """
    global _field_manager_instance
    if _field_manager_instance is None:
        _field_manager_instance = FieldCategoryManager()
    return _field_manager_instance


# 便捷函数
def validate_field(field_name: str, value: Any) -> FieldValidationResult:
    """
    便捷函数：验证单个字段
    
    Args:
        field_name: 字段名称
        value: 字段值
        
    Returns:
        验证结果
    """
    return get_field_manager().validate_field(field_name, value)


def get_fields_by_category(category: str) -> List[str]:
    """
    便捷函数：获取分类下的所有字段
    
    Args:
        category: 分类名称
        
    Returns:
        字段名称列表
    """
    return get_field_manager().get_fields_by_category(category)


def get_extraction_template(category: str, group: str) -> str:
    """
    便捷函数：获取提取模板
    
    Args:
        category: 分类名称
        group: 字段组名称
        
    Returns:
        提取模板
    """
    return get_field_manager().get_extraction_template(category, group)