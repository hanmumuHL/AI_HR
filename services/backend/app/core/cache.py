"""
Redis 缓存封装
JWT 黑名单 + LLM 响应缓存
"""

import json
from typing import Optional, Any
import redis.asyncio as aioredis
from loguru import logger

from app.core.config import settings

# 全局连接池
_redis_pool: Optional[aioredis.Redis] = None


async def init_redis():
    """初始化 Redis 连接"""
    global _redis_pool
    try:
        _redis_pool = aioredis.from_url(
            f"redis://{settings.REDIS_HOST}:{settings.REDIS_PORT}",
            encoding="utf-8",
            decode_responses=True,
            max_connections=10,
        )
        await _redis_pool.ping()
        logger.info(f"✅ Redis 连接成功: {settings.REDIS_HOST}:{settings.REDIS_PORT}")
    except Exception as e:
        logger.warning(f"⚠️ Redis 连接失败，缓存功能不可用: {e}")
        _redis_pool = None


async def close_redis():
    """关闭 Redis 连接"""
    global _redis_pool
    if _redis_pool:
        await _redis_pool.close()
        _redis_pool = None


def _get_redis() -> Optional[aioredis.Redis]:
    return _redis_pool


# ══════════════════════════════════════════════════════════
# 通用缓存
# ══════════════════════════════════════════════════════════

async def get_cache(key: str) -> Optional[str]:
    """获取缓存"""
    r = _get_redis()
    if r is None:
        return None
    try:
        return await r.get(key)
    except Exception:
        return None


async def set_cache(key: str, value: str, ttl: int = 86400):
    """设置缓存"""
    r = _get_redis()
    if r is None:
        return
    try:
        await r.setex(key, ttl, value)
    except Exception:
        pass


async def get_cache_json(key: str) -> Optional[Any]:
    """获取 JSON 缓存"""
    data = await get_cache(key)
    if data:
        try:
            return json.loads(data)
        except json.JSONDecodeError:
            return None
    return None


async def set_cache_json(key: str, value: Any, ttl: int = 86400):
    """设置 JSON 缓存"""
    await set_cache(key, json.dumps(value, ensure_ascii=False, default=str), ttl)


async def delete_cache(key: str):
    """删除缓存"""
    r = _get_redis()
    if r is None:
        return
    try:
        await r.delete(key)
    except Exception:
        pass


# ══════════════════════════════════════════════════════════
# JWT 黑名单
# ══════════════════════════════════════════════════════════

async def blacklist_token(jti: str, ttl: int):
    """将 JWT 加入黑名单"""
    await set_cache(f"jwt:blacklist:{jti}", "1", ttl)


async def is_token_blacklisted(jti: str) -> bool:
    """检查 JWT 是否在黑名单"""
    return await get_cache(f"jwt:blacklist:{jti}") is not None
