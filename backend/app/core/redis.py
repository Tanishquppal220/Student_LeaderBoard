import asyncio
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
    try:
        current_loop = asyncio.get_running_loop()
    except RuntimeError:
        current_loop = None

    if _redis_client is not None:
        pool_loop = getattr(_redis_client.connection_pool, "_loop", None)
        if pool_loop is not None and (
            pool_loop.is_closed() or (current_loop and pool_loop is not current_loop)
        ):
            _redis_client = None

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
        try:
            if hasattr(_redis_client, "aclose"):
                await _redis_client.aclose()
            else:
                await _redis_client.close()
        except Exception:
            pass
        finally:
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


async def set_cached_json(
    key: str, data: Dict[str, Any], ttl_seconds: int = 43200
) -> bool:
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


async def publish_leaderboard_event(event_type: str, payload: Dict[str, Any]) -> bool:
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


async def get_cooldown_remaining(key: str) -> int:
    """Return remaining cooldown TTL in seconds (0 when no cooldown is active)."""
    try:
        client = await get_redis()
        ttl = await client.ttl(key)
        return int(ttl) if ttl and ttl > 0 else 0
    except Exception as e:
        logger.warning("Redis cooldown read failed for key %s: %s", key, e)
        return 0


async def set_cooldown(key: str, cooldown_seconds: int = 3600) -> bool:
    """Activate a rate-limiting cooldown key for `cooldown_seconds`."""
    try:
        client = await get_redis()
        await client.set(key, "1", ex=cooldown_seconds)
        return True
    except Exception as e:
        logger.warning("Redis cooldown set failed for key %s: %s", key, e)
        return False


async def check_and_set_cooldown(
    key: str, cooldown_seconds: int = 3600
) -> Tuple[bool, int]:
    """
    Check if a rate-limiting cooldown is active.
    If not active, sets the cooldown.
    Returns (can_proceed, seconds_remaining).
    """
    ttl = await get_cooldown_remaining(key)
    if ttl > 0:
        return False, ttl
    await set_cooldown(key, cooldown_seconds)
    return True, 0


# ============================================================================
# Redis Sorted Set (ZSET) Leaderboard Indexing
# ============================================================================


def _leaderboard_key(dimension: str) -> str:
    clean_dim = dimension.lower().strip()
    return f"leaderboard:{clean_dim}"


def _student_profile_key(student_id: str) -> str:
    return f"leaderboard:student:{student_id}"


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
    """Remove student from all leaderboard dimensions and delete their cached profile."""
    try:
        client = await get_redis()
        for dim in LEADERBOARD_DIMENSIONS:
            await client.zrem(_leaderboard_key(dim), str(student_id))
        await client.delete(_student_profile_key(student_id))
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
        logger.warning("Redis zrevrange failed for dim %s: %s", dimension, e)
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


async def set_student_leaderboard_cache(
    student_id: str, profile_dict: Dict[str, Any], ttl_seconds: int = 86400
) -> bool:
    """Store serialized student leaderboard profile in Redis cache."""
    try:
        client = await get_redis()
        key = _student_profile_key(student_id)
        await client.set(key, json.dumps(profile_dict), ex=ttl_seconds)
        return True
    except Exception as e:
        logger.warning("Redis cache set failed for student %s: %s", student_id, e)
        return False


async def get_student_leaderboard_cache(
    student_id: str,
) -> Optional[Dict[str, Any]]:
    """Retrieve serialized student leaderboard profile from Redis cache."""
    try:
        client = await get_redis()
        key = _student_profile_key(student_id)
        data = await client.get(key)
        return json.loads(data) if data else None
    except Exception as e:
        logger.warning("Redis cache get failed for student %s: %s", student_id, e)
        return None


async def get_multiple_students_leaderboard_cache(
    student_ids: List[str],
) -> List[Optional[Dict[str, Any]]]:
    """
    Retrieve multiple student leaderboard profiles via Redis MGET in O(M) single round-trip.
    Preserves input order.
    """
    if not student_ids:
        return []
    try:
        client = await get_redis()
        keys = [_student_profile_key(sid) for sid in student_ids]
        raw_items = await client.mget(keys)
        results: List[Optional[Dict[str, Any]]] = []
        for item in raw_items:
            try:
                results.append(json.loads(item) if item else None)
            except Exception:
                results.append(None)
        return results
    except Exception as e:
        logger.warning("Redis mget failed for student profiles: %s", e)
        return [None] * len(student_ids)


async def delete_student_leaderboard_cache(student_id: str) -> bool:
    """Delete a student's leaderboard profile cache in Redis."""
    try:
        client = await get_redis()
        key = _student_profile_key(student_id)
        await client.delete(key)
        return True
    except Exception as e:
        logger.warning("Redis cache delete failed for student %s: %s", student_id, e)
        return False


# =========================================================================
# Redis Streams Queue Functions for Asynchronous Evaluation
# =========================================================================


async def init_evaluation_stream(
    stream_key: Optional[str] = None, group_name: Optional[str] = None
) -> bool:
    """Ensure Redis Stream and consumer group exist for background evaluation workers."""
    stream = stream_key or settings.EVALUATION_STREAM_KEY
    group = group_name or settings.EVALUATION_CONSUMER_GROUP
    try:
        client = await get_redis()
        # Create group; mkstream=True creates the stream key if it doesn't exist
        await client.xgroup_create(
            stream,
            group,
            id="0",
            mkstream=True,
        )
        logger.info(
            "Created Redis Stream consumer group '%s' on '%s'",
            group,
            stream,
        )
        return True
    except Exception as exc:
        if "BUSYGROUP" in str(exc):
            # Consumer group already exists - perfectly normal on restarts
            logger.debug("Redis Stream consumer group '%s' already exists", group)
            return True
        logger.warning("Failed to initialize Redis Stream consumer group: %s", exc)
        return False


async def enqueue_evaluation_job(
    job_payload: Dict[str, Any], stream_key: Optional[str] = None
) -> str:
    """
    Publish an evaluation task to the Redis Stream queue in <15ms.
    Returns the generated Redis message ID.
    """
    stream = stream_key or settings.EVALUATION_STREAM_KEY
    try:
        client = await get_redis()
        event_data = {
            "enqueued_at": datetime.now(timezone.utc).isoformat(),
            **job_payload,
        }
        msg_id = await client.xadd(
            stream,
            {"payload": json.dumps(event_data)},
        )
        logger.info(
            "Enqueued evaluation job %s for %s (%s)",
            msg_id,
            job_payload.get("achievement_type"),
            job_payload.get("achievement_id"),
        )
        return str(msg_id)
    except Exception as exc:
        logger.warning("Failed to enqueue evaluation job: %s", exc)
        return ""


FAILED_EVALUATION_STREAM_SUFFIX = ":failed"


def _failed_stream_key(stream_key: Optional[str] = None) -> str:
    base = stream_key or settings.EVALUATION_STREAM_KEY
    return f"{base}{FAILED_EVALUATION_STREAM_SUFFIX}"


def _parse_stream_messages(messages: Any) -> List[Tuple[str, Dict[str, Any]]]:
    jobs: List[Tuple[str, Dict[str, Any]]] = []
    for msg_id, data in messages or []:
        try:
            raw_payload = data.get("payload", "{}") if isinstance(data, dict) else "{}"
            job_dict = (
                json.loads(raw_payload)
                if isinstance(raw_payload, str)
                else raw_payload
            )
            jobs.append((str(msg_id), job_dict))
        except Exception as parse_err:
            logger.warning(
                "Failed to parse evaluation payload %s: %s",
                msg_id,
                parse_err,
            )
    return jobs


async def read_evaluation_stream_batch(
    consumer_name: str,
    count: int = 5,
    block_ms: int = 2000,
    stream_key: Optional[str] = None,
    group_name: Optional[str] = None,
) -> List[Tuple[str, Dict[str, Any]]]:
    """
    Read up to `count` new messages from the stream under the consumer group.
    Returns a list of (message_id, job_data_dict) tuples.
    """
    stream = stream_key or settings.EVALUATION_STREAM_KEY
    group = group_name or settings.EVALUATION_CONSUMER_GROUP
    try:
        client = await get_redis()
        entries = await client.xreadgroup(
            groupname=group,
            consumername=consumer_name,
            streams={stream: ">"},
            count=count,
            block=block_ms,
        )
        jobs: List[Tuple[str, Dict[str, Any]]] = []
        if entries:
            for _stream_name, messages in entries:
                jobs.extend(_parse_stream_messages(messages))
        return jobs
    except Exception as exc:
        logger.warning("Redis xreadgroup failed on stream '%s': %s", stream, exc)
        return []


async def reclaim_stale_evaluation_jobs(
    consumer_name: str,
    min_idle_ms: int = 300000,
    count: int = 10,
    stream_key: Optional[str] = None,
    group_name: Optional[str] = None,
) -> List[Tuple[str, Dict[str, Any]]]:
    """Reclaim pending evaluation jobs left un-ACKed by a crashed worker via XAUTOCLAIM."""
    stream = stream_key or settings.EVALUATION_STREAM_KEY
    group = group_name or settings.EVALUATION_CONSUMER_GROUP
    try:
        client = await get_redis()
        claimed = await client.xautoclaim(
            name=stream,
            groupname=group,
            consumername=consumer_name,
            min_idle_time=min_idle_ms,
            start_id="0-0",
            count=count,
        )
        messages = claimed[1] if isinstance(claimed, (list, tuple)) and len(claimed) > 1 else []
        return _parse_stream_messages(messages)
    except Exception as exc:
        logger.warning("Redis XAUTOCLAIM failed on stream '%s': %s", stream, exc)
        return []


async def ack_evaluation_job(
    msg_id: str,
    stream_key: Optional[str] = None,
    group_name: Optional[str] = None,
) -> bool:
    """Acknowledge a completed evaluation job in the consumer group."""
    stream = stream_key or settings.EVALUATION_STREAM_KEY
    group = group_name or settings.EVALUATION_CONSUMER_GROUP
    try:
        client = await get_redis()
        res = await client.xack(
            stream,
            group,
            msg_id,
        )
        return bool(res)
    except Exception as exc:
        logger.warning("Failed to XACK job %s: %s", msg_id, exc)
        return False


async def move_to_failed_evaluation_stream(
    job_payload: Dict[str, Any],
    error_info: Dict[str, Any],
    stream_key: Optional[str] = None,
) -> str:
    """Persist a failed evaluation job in the dead-letter stream for admin inspection & replay."""
    failed_stream = _failed_stream_key(stream_key)
    try:
        client = await get_redis()
        record = {
            **job_payload,
            "failed_at": datetime.now(timezone.utc).isoformat(),
            "error": error_info,
        }
        msg_id = await client.xadd(failed_stream, {"payload": json.dumps(record)})
        logger.error(
            "Moved failed evaluation job to '%s' (msg=%s, type=%s, achievement_id=%s): %s",
            failed_stream,
            msg_id,
            job_payload.get("achievement_type"),
            job_payload.get("achievement_id"),
            error_info.get("message", "unknown error"),
        )
        return str(msg_id)
    except Exception as exc:
        logger.error("Failed to write job to failed stream '%s': %s", failed_stream, exc)
        return ""


async def list_failed_evaluation_jobs(
    count: int = 100,
    stream_key: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """List pending failed evaluation jobs stored in the failed-evaluation stream."""
    failed_stream = _failed_stream_key(stream_key)
    try:
        client = await get_redis()
        entries = await client.xrange(failed_stream, min="-", max="+", count=count)
        results: List[Dict[str, Any]] = []
        for msg_id, payload in _parse_stream_messages(entries):
            results.append({"failed_msg_id": msg_id, **payload})
        return results
    except Exception as exc:
        logger.warning("Failed to list failed evaluation jobs from '%s': %s", failed_stream, exc)
        return []


async def requeue_failed_evaluation_jobs(
    count: int = 100,
    stream_key: Optional[str] = None,
    allowed_msg_ids: Optional[set[str]] = None,
) -> List[Dict[str, Any]]:
    """Re-enqueue jobs from the failed stream back onto the active evaluation stream and remove them."""
    target_stream = stream_key or settings.EVALUATION_STREAM_KEY
    failed_stream = _failed_stream_key(stream_key)
    try:
        client = await get_redis()
        entries = await client.xrange(failed_stream, min="-", max="+", count=count)
        requeued: List[Dict[str, Any]] = []
        for msg_id, payload in _parse_stream_messages(entries):
            if allowed_msg_ids is not None and msg_id not in allowed_msg_ids:
                continue
            clean_job = {
                "achievement_type": payload.get("achievement_type"),
                "achievement_id": payload.get("achievement_id"),
                "student_id": payload.get("student_id"),
            }
            if not all(clean_job.values()):
                await client.xdel(failed_stream, msg_id)
                continue
            new_id = await enqueue_evaluation_job(clean_job, stream_key=target_stream)
            if new_id:
                await client.xdel(failed_stream, msg_id)
                requeued.append({"new_msg_id": new_id, **clean_job})
        return requeued
    except Exception as exc:
        logger.error("Failed to replay failed evaluation jobs from '%s': %s", failed_stream, exc)
        return []
