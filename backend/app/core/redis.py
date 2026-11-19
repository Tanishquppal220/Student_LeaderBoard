import json
import logging
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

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
        if hasattr(_redis_client, "aclose"):
            await _redis_client.aclose()
        else:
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


LEADERBOARD_DIMENSIONS = ("overall", "coding", "academics", "innovation")
LEADERBOARD_EVENTS_CHANNEL = "leaderboard:events"


async def publish_leaderboard_event(
    event_type: str, payload: Dict[str, Any]
) -> bool:
    """
    Publish an event message to the leaderboard Redis Pub/Sub channel.
    """
    try:
        client = await get_redis()
        event_data = {
            "type": event_type,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            **payload,
        }
        await client.publish(LEADERBOARD_EVENTS_CHANNEL, json.dumps(event_data))
        return True
    except Exception as e:
        logger.warning("Failed to publish event %s to Redis: %s", event_type, e)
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


# ============================================================================
# Redis Sorted Set (ZSET) Leaderboard Indexing
# ============================================================================


def _leaderboard_key(dimension: str) -> str:
    clean_dim = dimension.lower().strip()
    return f"leaderboard:{clean_dim}"


async def zadd_student_score(dimension: str, student_id: str, score: float) -> bool:
    """Store or update a student's score in a dimension's Sorted Set."""
    try:
        client = await get_redis()
        key = _leaderboard_key(dimension)
        await client.zadd(key, {str(student_id): float(score)})
        return True
    except Exception as e:
        logger.warning(
            "Redis zadd failed for dim %s student %s: %s", dimension, student_id, e
        )
        return False


async def zrem_student_all(student_id: str) -> bool:
    """Remove student from all leaderboard dimensions (e.g. unverified/deleted)."""
    try:
        client = await get_redis()
        for dim in LEADERBOARD_DIMENSIONS:
            await client.zrem(_leaderboard_key(dim), str(student_id))
        return True
    except Exception as e:
        logger.warning("Redis zrem failed for student %s: %s", student_id, e)
        return False


async def zget_student_rank(dimension: str, student_id: str) -> Optional[int]:
    """
    Get 1-indexed reverse rank for a student in a dimension.
    Returns None if student is not found or not ranked.
    """
    try:
        client = await get_redis()
        key = _leaderboard_key(dimension)
        rank_0 = await client.zrevrank(key, str(student_id))
        return (rank_0 + 1) if rank_0 is not None else None
    except Exception as e:
        logger.warning(
            "Redis zrevrank failed for dim %s student %s: %s", dimension, student_id, e
        )
        return None


async def zget_student_score(dimension: str, student_id: str) -> Optional[float]:
    """Get student score from Sorted Set."""
    try:
        client = await get_redis()
        key = _leaderboard_key(dimension)
        score = await client.zscore(key, str(student_id))
        return float(score) if score is not None else None
    except Exception as e:
        logger.warning(
            "Redis zscore failed for dim %s student %s: %s", dimension, student_id, e
        )
        return None


async def zget_top_students(
    dimension: str, offset: int = 0, limit: int = 20
) -> List[Tuple[str, float]]:
    """Retrieve top N students with scores from Sorted Set."""
    try:
        client = await get_redis()
        key = _leaderboard_key(dimension)
        # zrevrange returns list of (member, score)
        results = await client.zrevrange(
            key, offset, offset + limit - 1, withscores=True
        )
        return [(str(m), float(s)) for m, s in results]
    except Exception as e:
        logger.warning(
            "Redis zrevrange failed for dim %s: %s", dimension, e
        )
        return []


async def zget_total_ranked(dimension: str = "overall") -> int:
    """Get total count of ranked students in a dimension."""
    try:
        client = await get_redis()
        key = _leaderboard_key(dimension)
        return int(await client.zcard(key))
    except Exception as e:
        logger.warning("Redis zcard failed for dim %s: %s", dimension, e)
        return 0


async def zclear_leaderboard(dimension: str) -> bool:
    """Clear Sorted Set for a dimension."""
    try:
        client = await get_redis()
        key = _leaderboard_key(dimension)
        await client.delete(key)
        return True
    except Exception as e:
        logger.warning("Redis zclear failed for dim %s: %s", dimension, e)
        return False
