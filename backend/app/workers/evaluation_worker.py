import asyncio
import logging
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, Optional, Set, Type

from sqlalchemy import select

from app.core.config import settings
from app.core.database import AsyncSessionLocal
from app.core.logging_config import setup_logging
from app.core.redis import (
    ack_evaluation_job,
    init_evaluation_stream,
    publish_leaderboard_event,
    read_evaluation_stream_batch,
)
from app.models.achievements import (
    AchievementClarification,
    Certification,
    Hackathon,
    Internship,
    Project,
    Publication,
    VerificationStatus,
)
from app.models.user import StudentProfile
from app.services.evaluators import (
    CertificateEvaluator,
    EvaluationResult,
    HackathonEvaluator,
    InternshipEvaluator,
    ProjectEvaluator,
    PublicationEvaluator,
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

EVALUATOR_REGISTRY: Dict[str, Any] = {
    "project": ProjectEvaluator(),
    "projects": ProjectEvaluator(),
    "certification": CertificateEvaluator(),
    "certifications": CertificateEvaluator(),
    "internship": InternshipEvaluator(),
    "internships": InternshipEvaluator(),
    "hackathon": HackathonEvaluator(),
    "hackathons": HackathonEvaluator(),
    "publication": PublicationEvaluator(),
    "publications": PublicationEvaluator(),
}


class EvaluationWorker:
    """
    Asynchronous consumer worker that reads evaluation tasks from Redis Streams,
    dispatches them to domain-specific AI evaluators, and triages decisions.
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
        setup_logging()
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
        Processes an individual evaluation task using the domain evaluator,
        applies confidence threshold triage, updates DB verification status,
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

            profile_stmt = select(StudentProfile).where(StudentProfile.id == student_id)
            profile_res = await session.execute(profile_stmt)
            student_profile = profile_res.scalar_one_or_none()

            previous_status = achievement.verification_status

            # Mark as processing
            achievement.verification_status = VerificationStatus.PROCESSING.value
            await session.commit()

            # 1. Dispatch to Domain Evaluator
            evaluator = EVALUATOR_REGISTRY.get(achievement_type)
            if evaluator:
                eval_result: EvaluationResult = await evaluator.evaluate(
                    achievement, student_profile
                )
            else:
                eval_result = EvaluationResult(
                    tier=2,
                    tier_label="Standard Verified Submission",
                    score_awarded=15.0,
                    confidence_score=0.90,
                    justification=f"Automated evaluation for {achievement_type}.",
                )

            # 2. Confidence & Two-Way Dialogue Triage
            auto_approve_thresh = settings.AI_AUTO_APPROVE_THRESHOLD
            score_to_award: Optional[float] = None

            if (
                eval_result.confidence_score >= auto_approve_thresh
                and not eval_result.fraud_flag
            ):
                # AUTO-APPROVE
                verification_status = VerificationStatus.VERIFIED.value
                score_to_award = eval_result.score_awarded
            elif (
                0.60 <= eval_result.confidence_score < auto_approve_thresh
                or eval_result.clarification_prompt
            ):
                # TWO-WAY CLARIFICATION: Post inquiry to student
                verification_status = VerificationStatus.NEEDS_CLARIFICATION.value
                score_to_award = None

                clarification = AchievementClarification(
                    achievement_type=achievement_type,
                    achievement_id=achievement_id,
                    student_id=student_id,
                    sender="AI_AGENT",
                    message=(
                        eval_result.clarification_prompt
                        or "Please provide additional supporting documentation or details for this achievement."
                    ),
                )
                session.add(clarification)
            else:
                # FLAGGED FOR HUMAN / ADMIN REVIEW
                verification_status = VerificationStatus.FLAGGED_FOR_REVIEW.value
                score_to_award = (
                    0.0 if eval_result.fraud_flag else eval_result.score_awarded
                )

            # 3. Update Database Record
            achievement.verification_status = verification_status
            achievement.score_awarded = score_to_award
            achievement.confidence_score = eval_result.confidence_score
            achievement.ai_evaluation = eval_result.model_dump()
            achievement.verified_at = datetime.now(timezone.utc)
            achievement.verified_by = f"AI_ENGINE_{settings.LLM_PROVIDER.upper()}"

            await session.commit()

            # 4. If newly verified OR previously verified (revocation/re-eval), recalculate student scores
            if (
                verification_status == VerificationStatus.VERIFIED.value
                or previous_status == VerificationStatus.VERIFIED.value
            ):
                await recalculate_student_score(student_id, session)

            # 5. Broadcast live update over WebSockets
            await publish_leaderboard_event(
                "ACHIEVEMENT_EVALUATED",
                {
                    "student_id": str(student_id),
                    "achievement_type": achievement_type,
                    "achievement_id": str(achievement_id),
                    "status": verification_status,
                    "score_awarded": score_to_award,
                    "confidence": eval_result.confidence_score,
                    "tier": eval_result.tier,
                    "tier_label": eval_result.tier_label,
                    "justification": eval_result.justification,
                    "actionable_tips": eval_result.actionable_tips,
                    "fraud_flag": eval_result.fraud_flag,
                    "clarification_prompt": eval_result.clarification_prompt,
                },
            )

            logger.info(
                "Evaluated %s %s for student %s -> Status: %s (Score: %s)",
                achievement_type,
                achievement_id,
                student_id,
                verification_status,
                score_to_award,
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
