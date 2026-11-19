import uuid

import pytest

from app.core.redis import (
    ack_evaluation_job,
    enqueue_evaluation_job,
    init_evaluation_stream,
    read_evaluation_stream_batch,
)


@pytest.mark.asyncio
async def test_redis_streams_queue_lifecycle():
    stream_key = f"stream:test_evaluations_{uuid.uuid4().hex[:6]}"
    group_name = "test_evaluators_group"

    # 1. Initialize stream and consumer group
    initialized = await init_evaluation_stream(
        stream_key=stream_key, group_name=group_name
    )
    assert initialized is True

    # Call again to ensure BUSYGROUP is handled gracefully
    re_initialized = await init_evaluation_stream(
        stream_key=stream_key, group_name=group_name
    )
    assert re_initialized is True

    # 2. Enqueue job
    test_achievement_id = uuid.uuid4()
    test_student_id = uuid.uuid4()
    job_payload = {
        "achievement_type": "project",
        "achievement_id": str(test_achievement_id),
        "student_id": str(test_student_id),
        "action": "evaluate",
    }

    msg_id = await enqueue_evaluation_job(job_payload, stream_key=stream_key)
    assert msg_id != ""
    assert "-" in msg_id  # Redis stream IDs format: <timestamp>-<sequence>

    # 3. Read batch under consumer group
    consumer_name = f"test-consumer-{uuid.uuid4().hex[:6]}"
    batch = await read_evaluation_stream_batch(
        consumer_name=consumer_name,
        count=10,
        block_ms=1000,
        stream_key=stream_key,
        group_name=group_name,
    )
    assert len(batch) > 0

    # Locate our enqueued message
    matching_job = next((data for m_id, data in batch if m_id == msg_id), None)
    assert matching_job is not None
    assert matching_job["achievement_id"] == str(test_achievement_id)
    assert matching_job["achievement_type"] == "project"

    # 4. Acknowledge message
    ack_result = await ack_evaluation_job(
        msg_id, stream_key=stream_key, group_name=group_name
    )
    assert ack_result is True
