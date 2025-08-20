#!/usr/bin/env python3
"""
双模型共识验证服务
集成O3 Mini和Qwen3-Coder进行数据一致性验证
"""

import asyncio
import json
import logging
from dataclasses import dataclass
from typing import Dict, List, Any, Optional

from services.llm.siliconflow_chat import SiliconFlowChatClient, ChatMessage

logger = logging.getLogger(__name__)


@dataclass
class ValidationRequest:
    """验证请求结构"""
    data_type: str  # 'ccass_data', 'price_data', 'market_data'
    stock_code: str
    raw_data: Dict[str, Any]
    context: Optional[str] = None


@dataclass
class ValidationResult:
    """验证结果结构"""
    is_valid: bool
    confidence_score: float  # 0.0 - 1.0
    consensus_score: float   # 双模型一致性分数
    validation_details: Dict[str, Any]
    errors: List[str] = None
    
    def __post_init__(self):
        if self.errors is None:
            self.errors = []


class ConsensusValidator:
    """
    双模型共识验证器
    
    使用O3 Mini和Qwen3-Coder两个模型对股票数据进行交叉验证：
    1. 数据合理性检查
    2. 数值范围验证  
    3. 逻辑一致性分析
    4. 异常值检测
    """
    
    def __init__(self):
        """初始化双模型客户端"""
        self.o3_client = SiliconFlowChatClient()
        self.qwen_client = SiliconFlowChatClient()
        
        # 模型配置
        self.o3_model = "openai/o3-mini"
        self.qwen_model = "qwen/qwen3-coder-480b-a35b-instruct"
        
        # 验证阈值
        self.consensus_threshold = 0.7  # 共识分数阈值
        self.confidence_threshold = 0.6  # 置信度阈值
        
        logger.info("双模型共识验证器初始化完成")
    
    async def validate_stock_data(self, request: ValidationRequest) -> ValidationResult:
        """
        验证股票数据
        
        Args:
            request: 验证请求
            
        Returns:
            ValidationResult: 验证结果
        """
        try:
            # 并行调用两个模型
            o3_task = self._validate_with_o3_mini(request)
            qwen_task = self._validate_with_qwen_coder(request)
            
            o3_result, qwen_result = await asyncio.gather(o3_task, qwen_task)
            
            # 计算共识和最终结果
            consensus_result = self._compute_consensus(o3_result, qwen_result, request)
            
            return consensus_result
            
        except Exception as e:
            logger.error(f"双模型验证失败 {request.stock_code}: {e}")
            return ValidationResult(
                is_valid=False,
                confidence_score=0.0,
                consensus_score=0.0,
                validation_details={'error': str(e)},
                errors=[str(e)]
            )
    
    async def _validate_with_o3_mini(self, request: ValidationRequest) -> Dict[str, Any]:
        """使用O3 Mini验证数据"""
        system_prompt = self._build_validation_system_prompt(request.data_type)
        user_prompt = self._build_user_prompt(request)
        
        messages = [
            ChatMessage(role="system", content=system_prompt),
            ChatMessage(role="user", content=user_prompt)
        ]
        
        try:
            response = await self.o3_client.chat(
                messages=messages,
                model=self.o3_model,
                temperature=0.1,
                max_tokens=2048
            )
            
            if response.success:
                return self._parse_model_response(response.content, "o3_mini")
            else:
                return {'error': response.error, 'model': 'o3_mini'}
                
        except Exception as e:
            logger.error(f"O3 Mini验证异常: {e}")
            return {'error': str(e), 'model': 'o3_mini'}
    
    async def _validate_with_qwen_coder(self, request: ValidationRequest) -> Dict[str, Any]:
        """使用Qwen3-Coder验证数据"""
        system_prompt = self._build_validation_system_prompt(request.data_type)
        user_prompt = self._build_user_prompt(request)
        
        messages = [
            ChatMessage(role="system", content=system_prompt),
            ChatMessage(role="user", content=user_prompt)
        ]
        
        try:
            response = await self.qwen_client.chat(
                messages=messages,
                model=self.qwen_model,
                temperature=0.1,
                max_tokens=2048
            )
            
            if response.success:
                return self._parse_model_response(response.content, "qwen_coder")
            else:
                return {'error': response.error, 'model': 'qwen_coder'}
                
        except Exception as e:
            logger.error(f"Qwen3-Coder验证异常: {e}")
            return {'error': str(e), 'model': 'qwen_coder'}
    
    def _build_validation_system_prompt(self, data_type: str) -> str:
        """构建验证系统提示"""
        base_prompt = """你是一个专业的港股数据验证专家。请对提供的股票数据进行严格的验证分析。

验证要求：
1. 数据合理性：数值是否在正常范围内
2. 逻辑一致性：各字段之间的关系是否合理
3. 异常检测：识别明显的异常值或错误
4. 完整性检查：必要字段是否缺失

请以JSON格式返回验证结果：
{
    "is_valid": true/false,
    "confidence": 0.0-1.0,
    "issues": ["issue1", "issue2"],
    "analysis": "详细分析说明"
}"""
        
        if data_type == "ccass_data":
            return base_prompt + """

CCASS数据验证重点：
- 自由流通比例应在0-1之间
- 市值应为正数且合理（港币）
- CCASS变化应在-1到1之间
- 数据源信息应完整"""

        elif data_type == "price_data":
            return base_prompt + """

股价数据验证重点：
- 股价应为正数
- 市值计算的合理性
- 成交量数据的真实性
- 价格波动的合理性"""
        
        return base_prompt
    
    def _build_user_prompt(self, request: ValidationRequest) -> str:
        """构建用户提示"""
        return f"""请验证以下港股数据：

股票代码：{request.stock_code}
数据类型：{request.data_type}

原始数据：
{json.dumps(request.raw_data, indent=2, ensure_ascii=False, default=str)}

{f"上下文信息：{request.context}" if request.context else ""}

请仔细分析数据的合理性和一致性，返回验证结果。"""
    
    def _parse_model_response(self, response_text: str, model_name: str) -> Dict[str, Any]:
        """解析模型响应"""
        try:
            # 尝试提取JSON部分
            import re
            json_match = re.search(r'\{.*\}', response_text, re.DOTALL)
            if json_match:
                json_str = json_match.group()
                parsed = json.loads(json_str)
                parsed['model'] = model_name
                return parsed
            else:
                # 如果没有找到JSON，使用文本分析
                return {
                    'model': model_name,
                    'is_valid': 'valid' in response_text.lower() or 'true' in response_text.lower(),
                    'confidence': 0.5,
                    'issues': [],
                    'analysis': response_text
                }
        except Exception as e:
            logger.error(f"解析{model_name}响应失败: {e}")
            return {
                'model': model_name,
                'error': str(e),
                'raw_response': response_text
            }
    
    def _compute_consensus(self, o3_result: Dict[str, Any], qwen_result: Dict[str, Any], 
                          request: ValidationRequest) -> ValidationResult:
        """计算双模型共识"""
        try:
            # 检查是否有错误
            if 'error' in o3_result and 'error' in qwen_result:
                return ValidationResult(
                    is_valid=False,
                    confidence_score=0.0,
                    consensus_score=0.0,
                    validation_details={'errors': [o3_result['error'], qwen_result['error']]},
                    errors=[o3_result['error'], qwen_result['error']]
                )
            
            # 单个模型错误处理
            if 'error' in o3_result:
                return self._single_model_result(qwen_result)
            if 'error' in qwen_result:
                return self._single_model_result(o3_result)
            
            # 双模型正常情况
            o3_valid = o3_result.get('is_valid', False)
            qwen_valid = qwen_result.get('is_valid', False) 
            
            o3_confidence = float(o3_result.get('confidence', 0.0))
            qwen_confidence = float(qwen_result.get('confidence', 0.0))
            
            # 计算共识分数
            consensus_score = self._calculate_consensus_score(o3_result, qwen_result)
            
            # 最终验证结果
            final_valid = (o3_valid and qwen_valid) and consensus_score >= self.consensus_threshold
            final_confidence = (o3_confidence + qwen_confidence) / 2
            
            return ValidationResult(
                is_valid=final_valid,
                confidence_score=final_confidence,
                consensus_score=consensus_score,
                validation_details={
                    'o3_result': o3_result,
                    'qwen_result': qwen_result,
                    'stock_code': request.stock_code
                }
            )
            
        except Exception as e:
            logger.error(f"计算共识失败: {e}")
            return ValidationResult(
                is_valid=False,
                confidence_score=0.0,
                consensus_score=0.0,
                validation_details={'computation_error': str(e)},
                errors=[str(e)]
            )
    
    def _single_model_result(self, model_result: Dict[str, Any]) -> ValidationResult:
        """单模型结果处理"""
        return ValidationResult(
            is_valid=model_result.get('is_valid', False),
            confidence_score=float(model_result.get('confidence', 0.0)) * 0.8,  # 降低单模型置信度
            consensus_score=0.5,  # 无法计算共识
            validation_details={'single_model_only': True, 'result': model_result}
        )
    
    def _calculate_consensus_score(self, o3_result: Dict[str, Any], qwen_result: Dict[str, Any]) -> float:
        """计算共识分数"""
        try:
            # 基于验证结果一致性
            result_match = o3_result.get('is_valid') == qwen_result.get('is_valid')
            
            # 基于置信度相似性  
            o3_conf = float(o3_result.get('confidence', 0.0))
            qwen_conf = float(qwen_result.get('confidence', 0.0))
            confidence_diff = abs(o3_conf - qwen_conf)
            confidence_similarity = 1.0 - confidence_diff
            
            # 综合计算共识分数
            if result_match:
                consensus = 0.7 + 0.3 * confidence_similarity
            else:
                consensus = 0.3 * confidence_similarity
            
            return max(0.0, min(1.0, consensus))
            
        except Exception as e:
            logger.error(f"计算共识分数失败: {e}")
            return 0.0


async def test_consensus_validator():
    """测试双模型验证器"""
    print("=== 双模型共识验证器测试 ===\n")
    
    validator = ConsensusValidator()
    
    # 测试CCASS数据验证
    test_request = ValidationRequest(
        data_type="ccass_data",
        stock_code="00339",
        raw_data={
            "market_cap_hkd": "50000000000.00",
            "free_float_ratio": "0.85",
            "ccass_change_5d": "0.02",
            "data_sources": {"market_cap": "yahoo", "ccass_db": "dailylog"}
        },
        context="供股分析使用的CCASS数据"
    )
    
    print("1. 测试CCASS数据验证:")
    result = await validator.validate_stock_data(test_request)
    
    print(f"   验证结果: {'✅ 通过' if result.is_valid else '❌ 失败'}")
    print(f"   置信度分数: {result.confidence_score:.2f}")
    print(f"   共识分数: {result.consensus_score:.2f}")
    print(f"   错误信息: {result.errors if result.errors else '无'}")
    
    print(f"\n✅ 双模型验证器测试完成")


if __name__ == "__main__":
    asyncio.run(test_consensus_validator())