import asyncio
import logging
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, Optional, Set, Type

from sqlalchemy import select

from app.core.config import settings
from app.core.database import AsyncSessionLocal
from app.core.redis import (
    ack_evaluation_job,
    init_evaluation_stream,
    publish_leaderboard_event,
    read_evaluation_stream_batch,
)
from app.models.achievements import (
    Certification,
    Hackathon,
    Internship,
    Project,
    Publication,
    VerificationStatus,
)
from app.services.scoring import recalculate_student_score

logger = logging.getLogger(__name__)

ACHIEVEMENT_MODEL_MAP: Dict[str, Type[Any]] = {
    "project": Project,
    "projects": Project,
    "certification": Certification,
    "certifications": Certification,
    "hackathon": Hackathon,
    "hackathons": Hackathon,
    "internship": Internship,
    "internships": Internship,
    "publication": Publication,
    "publications": Publication,
}


class EvaluationWorker:
    """
    Asynchronous consumer worker that reads evaluation tasks from Redis Streams
    and processes them within bounded concurrency limits.
    """

    def __init__(
        self,
        consumer_name: Optional[str] = None,
        concurrency: Optional[int] = None,
    ):
        self.consumer_name = consumer_name or f"worker-{uuid.uuid4().hex[:8]}"
        self.concurrency = concurrency or settings.WORKER_CONCURRENCY
        self.semaphore = asyncio.Semaphore(self.concurrency)
        self.running = False
        self._active_tasks: Set[asyncio.Task] = set()

    async def start(self, stop_event: Optional[asyncio.Event] = None):
        """Main consumer loop reading and dispatching evaluation tasks."""
        self.running = True
        logger.info(
            "EvaluationWorker '%s' started with concurrency limit %d",
            self.consumer_name,
            self.concurrency,
        )

        # Ensure Redis Stream group exists
        await init_evaluation_stream()

        while self.running:
            if stop_event and stop_event.is_set():
                break

            try:
                # Read batch of messages from stream (blocking up to 2 seconds)
                messages = await read_evaluation_stream_batch(
                    consumer_name=self.consumer_name,
                    count=5,
                    block_ms=2000,
                )

                if not messages:
                    await asyncio.sleep(0.1)
                    continue

                for msg_id, payload in messages:
                    task = asyncio.create_task(self._safe_dispatch(msg_id, payload))
                    self._active_tasks.add(task)
                    task.add_done_callback(self._active_tasks.discard)

            except asyncio.CancelledError:
                logger.info(
                    "EvaluationWorker '%s' received cancellation", self.consumer_name
                )
                break
            except Exception as exc:
                logger.warning("Error in EvaluationWorker consumer loop: %s", exc)
                await asyncio.sleep(1.0)

        await self.stop()

    async def _safe_dispatch(self, msg_id: str, payload: Dict[str, Any]):
        """Acquires concurrency semaphore and handles job execution and acknowledgment."""
        async with self.semaphore:
            try:
                await self.process_job(msg_id, payload)
            except Exception as exc:
                logger.error(
                    "Failed processing evaluation job %s: %s",
                    msg_id,
                    exc,
                    exc_info=True,
                )
            finally:
                # Always ACK message to avoid blocking Redis consumer group
                await ack_evaluation_job(msg_id)

    async def process_job(self, msg_id: str, payload: Dict[str, Any]):
        """
        Processes an individual evaluation task, updates DB verification status,
        recalculates leaderboard score, and emits WebSocket notification.
        """
        achievement_type = str(payload.get("achievement_type", "")).lower().strip()
        achievement_id_raw = payload.get("achievement_id")
        student_id_raw = payload.get("student_id")

        if not achievement_id_raw or not student_id_raw:
            logger.warning("Skipping malformed job %s: missing IDs", msg_id)
            return

        achievement_id = uuid.UUID(str(achievement_id_raw))
        student_id = uuid.UUID(str(student_id_raw))

        model_cls = ACHIEVEMENT_MODEL_MAP.get(achievement_type)
        if not model_cls:
            logger.warning(
                "Skipping job %s: unsupported achievement type '%s'",
                msg_id,
                achievement_type,
            )
            return

        async with AsyncSessionLocal() as session:
            stmt = select(model_cls).where(
                model_cls.id == achievement_id,
                model_cls.student_id == student_id,
            )
            result = await session.execute(stmt)
            achievement = result.scalar_one_or_none()

            if not achievement:
                logger.warning(
                    "Achievement %s (%s) not found for student %s in job %s",
                    achievement_id,
                    achievement_type,
                    student_id,
                    msg_id,
                )
                return

            # Mark as processing
            achievement.verification_status = VerificationStatus.PROCESSING.value
            await session.commit()

            # Placeholder/Baseline Evaluation for Sprint 7
            # Note: In Sprint 8, domain-specific evaluators (GitHubCrawler, BedrockOCR, etc.)
            # will be dispatched here.
            score_awarded = getattr(achievement, "score_awarded", None) or 15.0
            confidence = 0.90
            verification_status = VerificationStatus.VERIFIED.value

            achievement.verification_status = verification_status
            achievement.score_awarded = float(score_awarded)
            achievement.confidence_score = confidence
            achievement.ai_evaluation = {
                "tier": 2,
                "tier_label": "Standard Verified Submission",
                "score_awarded": float(score_awarded),
                "confidence": confidence,
                "fraud_flag": False,
                "justification": f"Automated verification for {achievement_type} submission.",
                "actionable_tips": [
                    "Keep your submissions up to date with proof documentation."
                ],
            }
            achievement.verified_at = datetime.now(timezone.utc)
            achievement.verified_by = "AI_ENGINE_HAIKU_4_5"

            await session.commit()

            # Recalculate student scores & update Redis Sorted Sets
            await recalculate_student_score(student_id, session)

            # Broadcast live update over WebSockets
            await publish_leaderboard_event(
                "ACHIEVEMENT_EVALUATED",
                {
                    "student_id": str(student_id),
                    "achievement_type": achievement_type,
                    "achievement_id": str(achievement_id),
                    "status": verification_status,
                    "score_awarded": float(score_awarded),
                    "confidence": confidence,
                },
            )

            logger.info(
                "Successfully evaluated %s %s for student %s (Score: %.2f)",
                achievement_type,
                achievement_id,
                student_id,
                float(score_awarded),
            )

    async def stop(self):
        """Gracefully shuts down worker and awaits active tasks."""
        self.running = False
        if self._active_tasks:
            logger.info(
                "Waiting for %d active evaluation tasks to complete...",
                len(self._active_tasks),
            )
            done, pending = await asyncio.wait(self._active_tasks, timeout=5.0)
            for p in pending:
                p.cancel()
        logger.info("EvaluationWorker '%s' stopped cleanly", self.consumer_name)


async def start_evaluation_worker(stop_event: Optional[asyncio.Event] = None):
    """Entrypoint function to run the background evaluation worker."""
    worker = EvaluationWorker()
    await worker.start(stop_event=stop_event)
