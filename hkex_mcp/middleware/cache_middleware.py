# -*- coding: utf-8 -*-
"""
MCP缓存中间件

使用Redis实现MCP工具调用结果的缓存机制。
"""

import json
import hashlib
import logging
from typing import Optional, Dict, Any
from datetime import datetime

import redis.asyncio as redis
from ..config.mcp_settings import get_mcp_settings

logger = logging.getLogger(__name__)


class MCPCacheMiddleware:
    """MCP缓存中间件"""
    
    def __init__(self):
        self.settings = get_mcp_settings()
        self.redis_client: Optional[redis.Redis] = None
        self._initialized = False
    
    async def initialize(self) -> None:
        """初始化Redis连接"""
        if self._initialized:
            return
        
        try:
            redis_url = self.settings.get_redis_url()
            self.redis_client = redis.from_url(
                redis_url,
                encoding='utf-8',
                decode_responses=True,
                retry_on_timeout=True,
                socket_timeout=5.0,
                socket_connect_timeout=5.0
            )
            
            # 测试连接
            await self.redis_client.ping()
            self._initialized = True
            logger.info("Redis缓存中间件初始化成功")
            
        except Exception as e:
            logger.warning(f"Redis连接失败，缓存功能将被禁用: {e}")
            self.redis_client = None
    
    async def get_cached_result(self, cache_key: str) -> Optional[Dict]:
        """获取缓存结果"""
        if not self.redis_client:
            return None
        
        try:
            cached = await self.redis_client.get(cache_key)
            if cached:
                result = json.loads(cached)
                logger.debug(f"缓存命中: {cache_key}")
                return result
            return None
            
        except Exception as e:
            logger.warning(f"缓存读取失败: {e}")
            return None
    
    async def cache_result(self, cache_key: str, result: Dict, ttl: int = 300) -> bool:
        """缓存结果"""
        if not self.redis_client:
            return False
        
        try:
            # 添加缓存元数据
            cache_data = {
                "result": result,
                "cached_at": datetime.now().isoformat(),
                "ttl": ttl
            }
            
            await self.redis_client.setex(
                cache_key,
                ttl,
                json.dumps(cache_data, ensure_ascii=False, default=str)
            )
            
            logger.debug(f"结果已缓存: {cache_key}, TTL: {ttl}秒")
            return True
            
        except Exception as e:
            logger.warning(f"缓存写入失败: {e}")
            return False
    
    def generate_cache_key(self, tool_name: str, params: Dict) -> str:
        """生成缓存键"""
        # 创建参数的稳定字符串表示
        params_str = json.dumps(params, sort_keys=True, ensure_ascii=False)
        params_hash = hashlib.md5(params_str.encode()).hexdigest()
        
        return f"mcp:tool:{tool_name}:{params_hash}"
    
    async def invalidate_cache(self, pattern: str = None) -> int:
        """清理缓存"""
        if not self.redis_client:
            return 0
        
        try:
            if pattern:
                # 按模式删除
                keys = await self.redis_client.keys(pattern)
                if keys:
                    deleted = await self.redis_client.delete(*keys)
                    logger.info(f"清理缓存 {deleted} 个键，模式: {pattern}")
                    return deleted
            else:
                # 清理所有MCP缓存
                keys = await self.redis_client.keys("mcp:*")
                if keys:
                    deleted = await self.redis_client.delete(*keys)
                    logger.info(f"清理所有MCP缓存 {deleted} 个键")
                    return deleted
            return 0
            
        except Exception as e:
            logger.error(f"缓存清理失败: {e}")
            return 0
    
    async def get_cache_stats(self) -> Dict[str, Any]:
        """获取缓存统计信息"""
        if not self.redis_client:
            return {"status": "disabled"}
        
        try:
            # 获取所有MCP缓存键
            keys = await self.redis_client.keys("mcp:*")
            total_keys = len(keys)
            
            # 统计各类工具的缓存数量
            tool_stats = {}
            for key in keys:
                parts = key.split(":")
                if len(parts) >= 3:
                    tool_name = parts[2]
                    tool_stats[tool_name] = tool_stats.get(tool_name, 0) + 1
            
            # 获取Redis内存使用情况
            info = await self.redis_client.info('memory')
            memory_usage = info.get('used_memory_human', 'N/A')
            
            return {
                "status": "active",
                "total_cached_keys": total_keys,
                "tools_cached": len(tool_stats),
                "tool_cache_distribution": tool_stats,
                "redis_memory_usage": memory_usage,
                "cache_ttl": self.settings.mcp_cache_ttl
            }
            
        except Exception as e:
            logger.error(f"获取缓存统计失败: {e}")
            return {"status": "error", "error": str(e)}
    
    async def close(self) -> None:
        """关闭Redis连接"""
        if self.redis_client:
            try:
                await self.redis_client.close()
                logger.info("Redis连接已关闭")
            except Exception as e:
                logger.error(f"关闭Redis连接失败: {e}")
            finally:
                self.redis_client = None
                self._initialized = False
