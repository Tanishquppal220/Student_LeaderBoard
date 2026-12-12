import asyncio
import logging
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Set, Type

from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.core.config import settings
from app.core.database import AsyncSessionLocal
from app.core.llm.base import LLMProviderError
from app.core.logging_config import setup_logging
from app.core.redis import (
    ack_evaluation_job,
    init_evaluation_stream,
    move_to_failed_evaluation_stream,
    publish_leaderboard_event,
    read_evaluation_stream_batch,
    reclaim_stale_evaluation_jobs,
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
    GitHubCrawlError,
    HackathonEvaluator,
    InternshipEvaluator,
    ProjectEvaluator,
    PublicationEvaluator,
)
from app.services.scoring import recalculate_student_score

logger = logging.getLogger(__name__)

STAGE_PROGRESS_MAP: Dict[str, int] = {
    "PROCESSING": 15,
    "CRAWLING_REPO": 30,
    "CRAWLING_RETRY": 35,
    "SAMPLING_FILES": 50,
    "CALLING_LLM": 70,
    "LLM_COMPLETE": 85,
    "TRIAGE_AND_SCORING": 95,
    "COMPLETED": 100,
    "ERROR": 100,
}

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
        self._in_flight_msg_ids: Set[str] = set()

    async def start(self, stop_event: Optional[asyncio.Event] = None):
        """Main consumer loop reading and dispatching evaluation tasks."""
        setup_logging()
        self.running = True
        logger.info(
            "EvaluationWorker '%s' started with concurrency limit %d",
            self.consumer_name,
            self.concurrency,
        )

        # Ensure Redis Stream group exists and reclaim any stalled mid-flight jobs
        await init_evaluation_stream()
        self._dispatch_jobs(
            await reclaim_stale_evaluation_jobs(
                self.consumer_name, count=self.concurrency
            )
        )
        last_reclaim_at = asyncio.get_running_loop().time()

        while self.running:
            if stop_event and stop_event.is_set():
                break

            try:
                free_slots = self.concurrency - len(self._active_tasks)
                if free_slots <= 0:
                    await asyncio.sleep(0.1)
                    continue

                now = asyncio.get_running_loop().time()
                if now - last_reclaim_at >= 60.0:
                    self._dispatch_jobs(
                        await reclaim_stale_evaluation_jobs(
                            self.consumer_name, count=free_slots
                        )
                    )
                    last_reclaim_at = now
                    free_slots = self.concurrency - len(self._active_tasks)
                    if free_slots <= 0:
                        await asyncio.sleep(0.1)
                        continue

                # Read at most available worker slots to avoid leaving jobs idle in Redis PEL
                messages = await read_evaluation_stream_batch(
                    consumer_name=self.consumer_name,
                    count=min(5, free_slots),
                    block_ms=2000,
                )

                if not messages:
                    await asyncio.sleep(0.1)
                    continue

                self._dispatch_jobs(messages)

            except asyncio.CancelledError:
                logger.info(
                    "EvaluationWorker '%s' received cancellation", self.consumer_name
                )
                break
            except Exception as exc:
                logger.warning("Error in EvaluationWorker consumer loop: %s", exc)
                await asyncio.sleep(1.0)

        await self.stop()

    def _dispatch_jobs(self, messages: list[tuple[str, Dict[str, Any]]]) -> None:
        """Schedule evaluation tasks while deduplicating in-flight messages."""
        for msg_id, payload in messages:
            if msg_id in self._in_flight_msg_ids:
                continue
            self._in_flight_msg_ids.add(msg_id)
            task = asyncio.create_task(self._safe_dispatch(msg_id, payload))
            self._active_tasks.add(task)
            task.add_done_callback(self._active_tasks.discard)

    async def _safe_dispatch(self, msg_id: str, payload: Dict[str, Any]):
        """Acquires concurrency semaphore and acknowledges completed or dead-lettered jobs."""
        should_ack = False
        try:
            async with self.semaphore:
                try:
                    await self.process_job(msg_id, payload)
                    should_ack = True
                except Exception as exc:
                    logger.error(
                        "Failed processing evaluation job %s: %s",
                        msg_id,
                        exc,
                        exc_info=True,
                    )
                    moved_id = await move_to_failed_evaluation_stream(
                        payload,
                        {
                            "error_type": type(exc).__name__,
                            "message": str(exc),
                        },
                    )
                    should_ack = bool(moved_id)
        except asyncio.CancelledError:
            logger.warning(
                "Evaluation job %s cancelled during shutdown; leaving un-ACKed for XAUTOCLAIM.",
                msg_id,
            )
            raise
        finally:
            self._in_flight_msg_ids.discard(msg_id)
            if should_ack:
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
            logger.warning("⚠️ [JOB SKIPPED] Malformed job %s: missing IDs", msg_id)
            return

        achievement_id = uuid.UUID(str(achievement_id_raw))
        student_id = uuid.UUID(str(student_id_raw))

        logger.info(
            "📥 [STAGE 0/5: DEQUEUED] msg=%s type=%s achievement=%s student=%s",
            msg_id,
            achievement_type,
            achievement_id,
            student_id,
        )

        model_cls = ACHIEVEMENT_MODEL_MAP.get(achievement_type)
        if not model_cls:
            logger.warning(
                "⚠️ [JOB SKIPPED] Job %s has unsupported achievement type '%s'",
                msg_id,
                achievement_type,
            )
            return

        stage_history: List[Dict[str, Any]] = []

        async def emit_stage(
            stage: str,
            stage_label: str,
            detail: Optional[Dict[str, Any]] = None,
            error: Optional[Dict[str, Any]] = None,
        ) -> None:
            entry: Dict[str, Any] = {
                "stage": stage,
                "label": stage_label,
                "progress_pct": STAGE_PROGRESS_MAP.get(stage, 50),
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
            if detail:
                entry["detail"] = detail
            if error:
                entry["error"] = error
            stage_history.append(entry)

            await publish_leaderboard_event(
                "EVALUATION_STAGE",
                {
                    "student_id": str(student_id),
                    "achievement_type": achievement_type,
                    "achievement_id": str(achievement_id),
                    "stage": stage,
                    "stage_label": stage_label,
                    "progress_pct": entry["progress_pct"],
                    "detail": detail,
                    "error": error,
                },
            )

        async with AsyncSessionLocal() as session:
            stmt = select(model_cls).where(
                model_cls.id == achievement_id,
                model_cls.student_id == student_id,
            )
            result = await session.execute(stmt)
            achievement = result.scalar_one_or_none()

            if not achievement:
                logger.warning(
                    "⚠️ [JOB MISSING] Achievement %s (%s) not found for student %s (msg=%s)",
                    achievement_id,
                    achievement_type,
                    student_id,
                    msg_id,
                )
                return

            profile_stmt = (
                select(StudentProfile)
                .options(selectinload(StudentProfile.connected_accounts))
                .where(StudentProfile.id == student_id)
            )
            profile_res = await session.execute(profile_stmt)
            student_profile = profile_res.scalar_one_or_none()

            previous_status = achievement.verification_status

            # Stage 1: Mark as processing
            achievement.verification_status = VerificationStatus.PROCESSING.value
            await session.commit()
            logger.info(
                "🔄 [STAGE 1/5: PROCESSING] Marked %s %s as PROCESSING",
                achievement_type,
                achievement_id,
            )
            await emit_stage("PROCESSING", "Starting AI evaluation pipeline...")

            async def record_failure(
                *,
                stage_label: str,
                ai_status: str,
                error_payload: Dict[str, Any],
                justification: str,
                actionable_tips: List[str],
                clarification_message: str,
            ) -> None:
                await emit_stage("ERROR", stage_label, error=error_payload)

                achievement.verification_status = (
                    VerificationStatus.NEEDS_CLARIFICATION.value
                )
                achievement.score_awarded = None
                achievement.confidence_score = 0.0
                achievement.verified_at = datetime.now(timezone.utc)
                achievement.verified_by = f"AI_ENGINE_{settings.LLM_PROVIDER.upper()}"
                achievement.ai_evaluation = {
                    "status": ai_status,
                    "stage": "ERROR",
                    "crawl_error": error_payload,
                    "stage_history": stage_history,
                    "justification": justification,
                    "actionable_tips": actionable_tips,
                }

                clarification = AchievementClarification(
                    achievement_type=achievement_type,
                    achievement_id=achievement_id,
                    student_id=student_id,
                    sender="AI_AGENT",
                    message=clarification_message,
                )
                session.add(clarification)
                await session.commit()

                if previous_status == VerificationStatus.VERIFIED.value:
                    await recalculate_student_score(student_id, session)

                await publish_leaderboard_event(
                    "ACHIEVEMENT_EVALUATED",
                    {
                        "student_id": str(student_id),
                        "achievement_type": achievement_type,
                        "achievement_id": str(achievement_id),
                        "status": VerificationStatus.NEEDS_CLARIFICATION.value,
                        "score_awarded": None,
                        "confidence": 0.0,
                        "justification": justification,
                        "crawl_error": error_payload,
                    },
                )

            # Stage 2 & 3: Dispatch to Domain Evaluator
            evaluator = EVALUATOR_REGISTRY.get(achievement_type)
            try:
                if isinstance(evaluator, ProjectEvaluator):
                    logger.info(
                        "🔍 [STAGE 2/5: EVIDENCE] Inspecting project repository & evidence for %s",
                        achievement_id,
                    )
                    eval_result: EvaluationResult = await evaluator.evaluate(
                        achievement, student_profile, stage_callback=emit_stage
                    )
                elif evaluator:
                    logger.info(
                        "🤖 [STAGE 2-3/5: EVALUATING] Running %s for %s %s",
                        type(evaluator).__name__,
                        achievement_type,
                        achievement_id,
                    )
                    await emit_stage(
                        "CALLING_LLM",
                        f"Evaluating {achievement_type} evidence with AI...",
                    )
                    eval_result = await evaluator.evaluate(achievement, student_profile)
                else:
                    eval_result = EvaluationResult(
                        tier=2,
                        tier_label="Standard Verified Submission",
                        score_awarded=15.0,
                        confidence_score=0.90,
                        justification=f"Automated evaluation for {achievement_type}.",
                    )
            except LLMProviderError as exc:
                error_payload = exc.to_dict()
                logger.error(
                    "❌ [STAGE ERROR: LLM PROVIDER] %s %s failed (%s/%s): %s",
                    achievement_type,
                    achievement_id,
                    exc.provider,
                    exc.model,
                    exc.message,
                )
                await emit_stage(
                    "ERROR",
                    f"AI provider unavailable ({exc.provider})",
                    error=error_payload,
                )

                achievement.verification_status = VerificationStatus.PENDING.value
                achievement.score_awarded = None
                achievement.confidence_score = None
                achievement.verified_at = None
                achievement.verified_by = None
                achievement.ai_evaluation = {
                    "status": "LLM_FAILED",
                    "stage": "ERROR",
                    "error": error_payload,
                    "stage_history": stage_history,
                    "justification": (
                        f"AI evaluation provider '{exc.provider}' failed: {exc.message}"
                    ),
                    "actionable_tips": [
                        "Your submission is preserved in the failed-evaluation queue and will be re-evaluated automatically once the AI service recovers."
                    ],
                }
                await session.commit()

                if previous_status == VerificationStatus.VERIFIED.value:
                    await recalculate_student_score(student_id, session)

                await move_to_failed_evaluation_stream(
                    {
                        "achievement_type": achievement_type,
                        "achievement_id": str(achievement_id),
                        "student_id": str(student_id),
                    },
                    error_payload,
                )
                await publish_leaderboard_event(
                    "ACHIEVEMENT_EVALUATED",
                    {
                        "student_id": str(student_id),
                        "achievement_type": achievement_type,
                        "achievement_id": str(achievement_id),
                        "status": VerificationStatus.PENDING.value,
                        "ai_status": "LLM_FAILED",
                        "score_awarded": None,
                        "error": error_payload,
                        "justification": achievement.ai_evaluation["justification"],
                    },
                )
                return
            except GitHubCrawlError as exc:
                logger.error(
                    "❌ [STAGE ERROR: GITHUB] Crawl failed for %s %s (%s, status=%s): %s",
                    achievement_type,
                    achievement_id,
                    exc.error_type,
                    exc.status_code,
                    exc.message,
                )
                await record_failure(
                    stage_label="GitHub repository inspection failed",
                    ai_status="CRAWL_ERROR",
                    error_payload=exc.to_dict(),
                    justification=exc.message,
                    actionable_tips=[
                        "Verify the GitHub repository URL is spelled correctly and points to a public repository.",
                        "If GitHub rate-limited the request, wait a few minutes and submit a clarification reply to retry inspection.",
                    ],
                    clarification_message=(
                        f"GitHub repository inspection failed ({exc.error_type}"
                        f"{f' · HTTP {exc.status_code}' if exc.status_code else ''}): {exc.message} "
                        "Please update or confirm a public GitHub URL and reply here to retry automated grading."
                    ),
                )
                return
            except Exception as exc:
                logger.error(
                    "❌ [STAGE ERROR: EVALUATION] Evaluation failed for %s %s (%s): %s",
                    achievement_type,
                    achievement_id,
                    type(exc).__name__,
                    exc,
                    exc_info=True,
                )
                await record_failure(
                    stage_label="AI evaluation failed to complete",
                    ai_status="EVALUATION_ERROR",
                    error_payload={
                        "error_type": type(exc).__name__,
                        "message": str(exc),
                    },
                    justification=f"Automated evaluation could not complete ({type(exc).__name__}): {exc}",
                    actionable_tips=[
                        "Submit a clarification reply to retry automated evaluation.",
                        "Ensure your project URL and README/details are clear and accessible.",
                    ],
                    clarification_message=(
                        f"Automated evaluation could not finish ({type(exc).__name__}): {exc} "
                        "Reply here to retry evaluation, or ask an administrator to review your submission."
                    ),
                )
                return

            # Stage 4: Confidence & Two-Way Dialogue Triage
            await emit_stage(
                "TRIAGE_AND_SCORING",
                "Applying verification triage & updating leaderboard...",
            )
            auto_approve_thresh = settings.AI_AUTO_APPROVE_THRESHOLD
            score_to_award: Optional[float] = None

            if eval_result.fraud_flag:
                verification_status = VerificationStatus.FLAGGED_FOR_REVIEW.value
                score_to_award = 0.0
                triage_emoji = "🚩"
            elif eval_result.confidence_score >= auto_approve_thresh:
                verification_status = VerificationStatus.VERIFIED.value
                score_to_award = eval_result.score_awarded
                triage_emoji = "✅"
            elif (
                0.60 <= eval_result.confidence_score < auto_approve_thresh
                or eval_result.clarification_prompt
            ):
                verification_status = VerificationStatus.NEEDS_CLARIFICATION.value
                score_to_award = None
                triage_emoji = "💬"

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
                verification_status = VerificationStatus.FLAGGED_FOR_REVIEW.value
                score_to_award = eval_result.score_awarded
                triage_emoji = "🚩"

            logger.info(
                "%s [STAGE 4/5: TRIAGE] %s %s -> %s (score=%s, confidence=%.2f, tier=%d, fraud=%s)",
                triage_emoji,
                achievement_type,
                achievement_id,
                verification_status,
                score_to_award,
                eval_result.confidence_score,
                eval_result.tier,
                eval_result.fraud_flag,
            )

            # 3. Update Database Record (and auto-fill missing Project metadata from AI)
            if isinstance(achievement, Project):
                auto_filled: List[str] = []
                if not achievement.description and eval_result.extracted_description:
                    achievement.description = eval_result.extracted_description
                    auto_filled.append("description")
                if not achievement.tech_stack and eval_result.detected_tech_stack:
                    achievement.tech_stack = eval_result.detected_tech_stack[:12]
                    auto_filled.append("tech_stack")
                if eval_result.suggested_title and achievement.github_url:
                    repo_slug = (
                        achievement.github_url.rstrip("/")
                        .split("/")[-1]
                        .removesuffix(".git")
                    )
                    if (
                        achievement.title
                        and achievement.title.strip().lower() == repo_slug.lower()
                    ):
                        achievement.title = eval_result.suggested_title[:200]
                        auto_filled.append("title")
                if auto_filled:
                    logger.info(
                        "📝 [PROJECT AUTO-FILL] Populated %s for project %s from README & code",
                        auto_filled,
                        achievement_id,
                    )

            eval_dump = eval_result.model_dump()
            eval_dump["stage_history"] = stage_history

            achievement.verification_status = verification_status
            achievement.score_awarded = score_to_award
            achievement.confidence_score = eval_result.confidence_score
            achievement.ai_evaluation = eval_dump
            achievement.verified_at = datetime.now(timezone.utc)
            achievement.verified_by = f"AI_ENGINE_{settings.LLM_PROVIDER.upper()}"

            await session.commit()

            # Stage 5: Recalculate student scores & broadcast
            if (
                verification_status == VerificationStatus.VERIFIED.value
                or previous_status == VerificationStatus.VERIFIED.value
            ):
                await recalculate_student_score(student_id, session)

            await emit_stage("COMPLETED", f"Evaluation complete ({verification_status})")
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
                    "inspected_files": eval_result.inspected_files,
                    "dimensions": eval_result.dimensions,
                },
            )

            logger.info(
                "📊 [STAGE 5/5: BROADCAST] Evaluated %s %s for student %s -> Status: %s (Score: %s)",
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
