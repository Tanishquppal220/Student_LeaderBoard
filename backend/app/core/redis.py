import json
import logging
from typing import Any, Dict, Optional, Tuple

import redis.asyncio as aioredis
from redis.asyncio import Redis

from app.core.config import settings

logger = logging.getLogger(__name__)

# Global redis client pool singleton
_redis_client: Optional[Redis] = None


async def get_redis() -> Redis:
    """Retrieve or initialize the global async Redis client."""
    global _redis_client
    if _redis_client is None:
        _redis_client = aioredis.from_url(
            settings.REDIS_URL,
            decode_responses=True,
            socket_timeout=5.0,
            socket_connect_timeout=5.0,
        )
    return _redis_client


async def close_redis() -> None:
    """Close the global Redis client connection pool."""
    global _redis_client
    if _redis_client is not None:
        await _redis_client.close()
        _redis_client = None


async def get_cached_json(key: str) -> Optional[Dict[str, Any]]:
    """Retrieve and deserialize JSON data from Redis cache."""
    try:
        client = await get_redis()
        data = await client.get(key)
        if data:
            return json.loads(data)
    except Exception as e:
        logger.warning("Redis cache get failed for key %s: %s", key, e)
    return None


async def set_cached_json(key: str, data: Dict[str, Any], ttl_seconds: int = 43200) -> bool:
    """Serialize and store JSON data into Redis with TTL (default 12 hours)."""
    try:
        client = await get_redis()
        serialized = json.dumps(data)
        await client.set(key, serialized, ex=ttl_seconds)
        return True
    except Exception as e:
        logger.warning("Redis cache set failed for key %s: %s", key, e)
        return False


async def check_and_set_cooldown(
    key: str, cooldown_seconds: int = 3600
) -> Tuple[bool, int]:
    """
    Check if a rate-limiting cooldown is active.
    If not active, sets the cooldown.
    Returns (can_proceed, seconds_remaining).
    """
    try:
        client = await get_redis()
        ttl = await client.ttl(key)
        if ttl > 0:
            return False, ttl

        # Set the cooldown key with a flag value
        await client.set(key, "1", ex=cooldown_seconds)
        return True, 0
    except Exception as e:
        logger.warning("Redis cooldown check failed for key %s: %s", key, e)
        # In case Redis is down, allow action to proceed gracefully
        return True, 0
