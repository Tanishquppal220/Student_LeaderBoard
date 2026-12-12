import logging
import secrets
from datetime import datetime, timezone
from typing import List

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_student
from app.core.database import get_db
from app.core.redis import get_cooldown_remaining, get_redis, set_cooldown
from app.models.connected_account import ConnectedAccount, PlatformType, SyncStatus
from app.models.user import StudentProfile
from app.schemas.connected_account import (
    ConnectedAccountResponse,
    GitHubOAuthCallbackRequest,
    GitHubReposResponse,
    LeetCodeConnectRequest,
    PlatformSyncResponse,
)
from app.services.platforms import (
    GitHubOAuthHelper,
    OAuthNotConfiguredError,
    get_platform_provider,
)
from app.services.scoring import recalculate_student_score

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/platforms", tags=["Connected Platforms"])


async def _ensure_unique_platform_account(
    db: AsyncSession,
    platform: PlatformType,
    username: str,
    current_student_id,
) -> None:
    """Prevent two different students from claiming the same external handle."""
    conflict_stmt = select(ConnectedAccount).where(
        ConnectedAccount.platform == platform,
        func.lower(ConnectedAccount.username) == username.strip().lower(),
        ConnectedAccount.student_id != current_student_id,
    )
    existing = (await db.execute(conflict_stmt)).scalar_one_or_none()
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"This {platform.value.capitalize()} account (@{username}) is already linked to another student profile.",
        )


@router.get(
    "/accounts",
    response_model=List[ConnectedAccountResponse],
    summary="List student's connected external accounts",
)
async def list_my_connected_accounts(
    current_profile: StudentProfile = Depends(require_student),
    db: AsyncSession = Depends(get_db),
):
    """Retrieve all external coding accounts connected to the student's portfolio."""
    stmt = (
        select(ConnectedAccount)
        .where(ConnectedAccount.student_id == current_profile.id)
        .order_by(ConnectedAccount.created_at.asc())
    )
    result = await db.execute(stmt)
    return result.scalars().all()


@router.get(
    "/github/repos",
    response_model=GitHubReposResponse,
    summary="List repositories from student's connected GitHub account",
)
async def list_my_github_repositories(
    current_profile: StudentProfile = Depends(require_student),
    db: AsyncSession = Depends(get_db),
):
    """Fetch repositories from the student's connected GitHub OAuth account or handle."""
    stmt = select(ConnectedAccount).where(
        ConnectedAccount.student_id == current_profile.id,
        ConnectedAccount.platform == PlatformType.GITHUB,
    )
    res = await db.execute(stmt)
    account = res.scalar_one_or_none()

    access_token = account.access_token if account else None
    username = (
        account.username if account else None
    ) or current_profile.github_username

    if not access_token and not username:
        return GitHubReposResponse(connected=False, username=None, repos=[])

    provider = get_platform_provider(PlatformType.GITHUB)
    try:
        repos = await provider.list_repositories(
            username=username, access_token=access_token
        )
        return GitHubReposResponse(
            connected=True,
            username=username,
            repos=repos,
        )
    except Exception as exc:
        logger.warning(
            "Failed to list GitHub repos for student_id=%s username=%s: %s",
            current_profile.id,
            username,
            exc,
        )
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Failed to fetch GitHub repositories: {exc}",
        )


@router.get(
    "/github/authorize",
    summary="Generate GitHub OAuth authorization URL",
)
async def get_github_oauth_url(
    current_profile: StudentProfile = Depends(require_student),
):
    """Generate authorization redirect URL for connecting GitHub account."""
    state = secrets.token_urlsafe(16)
    try:
        url = GitHubOAuthHelper.get_authorization_url(state=state)
        redis_client = await get_redis()
        await redis_client.set(
            f"oauth:github:state:{state}",
            str(current_profile.id),
            ex=300,
        )
        logger.info(
            "Generated GitHub OAuth authorization URL for student_id=%s",
            current_profile.id,
        )
        return {"authorization_url": url, "state": state}
    except OAuthNotConfiguredError as exc:
        logger.warning(
            "GitHub OAuth authorize requested while unconfigured for student_id=%s: %s",
            current_profile.id,
            exc,
        )
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        )


@router.post(
    "/github/callback",
    response_model=ConnectedAccountResponse,
    summary="Complete GitHub OAuth authorization code exchange",
)
async def github_oauth_callback(
    payload: GitHubOAuthCallbackRequest,
    current_profile: StudentProfile = Depends(require_student),
    db: AsyncSession = Depends(get_db),
):
    """Exchange OAuth code, fetch GitHub profile & metrics, and connect account."""
    if not payload.state:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Missing GitHub OAuth state parameter.",
        )

    state_key = f"oauth:github:state:{payload.state}"
    redis_client = await get_redis()
    expected_student_id = await redis_client.get(state_key)
    await redis_client.delete(state_key)
    if expected_student_id != str(current_profile.id):
        logger.warning(
            "GitHub OAuth state mismatch for student_id=%s", current_profile.id
        )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired GitHub OAuth state.",
        )

    try:
        token = await GitHubOAuthHelper.exchange_code_for_token(payload.code)
    except OAuthNotConfiguredError as exc:
        logger.warning(
            "GitHub OAuth callback failed (unconfigured) for student_id=%s",
            current_profile.id,
        )
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        )
    except Exception as exc:
        logger.warning(
            "GitHub OAuth token exchange failed for student_id=%s: %s",
            current_profile.id,
            exc,
        )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"GitHub authentication failed: {exc}",
        )

    provider = get_platform_provider(PlatformType.GITHUB)
    try:
        metrics = await provider.fetch_metrics(access_token=token)
    except Exception as exc:
        logger.error(
            "GitHub metrics fetch failed after OAuth for student_id=%s: %s",
            current_profile.id,
            exc,
        )
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Failed to fetch metrics from GitHub: {exc}",
        )

    await _ensure_unique_platform_account(
        db, PlatformType.GITHUB, metrics.username, current_profile.id
    )

    # Upsert ConnectedAccount
    stmt = select(ConnectedAccount).where(
        ConnectedAccount.student_id == current_profile.id,
        ConnectedAccount.platform == PlatformType.GITHUB,
    )
    res = await db.execute(stmt)
    account = res.scalar_one_or_none()

    if account is None:
        account = ConnectedAccount(
            student_id=current_profile.id,
            platform=PlatformType.GITHUB,
            username=metrics.username,
            display_name=metrics.display_name,
            avatar_url=metrics.avatar_url,
            profile_url=metrics.profile_url,
            access_token=token,
            is_verified=True,
            metrics=metrics.stats,
            score=metrics.normalized_score,
            sync_status=SyncStatus.SYNCED,
            last_synced_at=datetime.now(timezone.utc),
        )
        db.add(account)
    else:
        account.username = metrics.username
        account.display_name = metrics.display_name
        account.avatar_url = metrics.avatar_url
        account.profile_url = metrics.profile_url
        account.access_token = token
        account.is_verified = True
        account.metrics = metrics.stats
        account.score = metrics.normalized_score
        account.sync_status = SyncStatus.SYNCED
        account.last_synced_at = datetime.now(timezone.utc)
        account.sync_error = None

    # Mirror handle to student profile for backwards compatibility
    current_profile.github_username = metrics.username
    current_profile.github_score = metrics.normalized_score

    await db.commit()
    await db.refresh(account)

    # Recalculate composite score immediately
    await recalculate_student_score(current_profile.id, db)
    logger.info(
        "GitHub OAuth connected for student_id=%s github_username=%s score=%.2f",
        current_profile.id,
        metrics.username,
        metrics.normalized_score,
    )
    return account


@router.post(
    "/leetcode/connect",
    response_model=ConnectedAccountResponse,
    summary="Connect LeetCode account via username handle",
)
async def connect_leetcode_account(
    payload: LeetCodeConnectRequest,
    current_profile: StudentProfile = Depends(require_student),
    db: AsyncSession = Depends(get_db),
):
    """Directly link LeetCode handle, verify profile via GraphQL, and compute score."""
    provider = get_platform_provider(PlatformType.LEETCODE)
    try:
        metrics = await provider.fetch_metrics(username=payload.username)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        )

    await _ensure_unique_platform_account(
        db, PlatformType.LEETCODE, metrics.username, current_profile.id
    )

    # Upsert ConnectedAccount
    stmt = select(ConnectedAccount).where(
        ConnectedAccount.student_id == current_profile.id,
        ConnectedAccount.platform == PlatformType.LEETCODE,
    )
    res = await db.execute(stmt)
    account = res.scalar_one_or_none()

    if account is None:
        account = ConnectedAccount(
            student_id=current_profile.id,
            platform=PlatformType.LEETCODE,
            username=metrics.username,
            display_name=metrics.display_name,
            avatar_url=metrics.avatar_url,
            profile_url=metrics.profile_url,
            is_verified=True,
            metrics=metrics.stats,
            score=metrics.normalized_score,
            sync_status=SyncStatus.SYNCED,
            last_synced_at=datetime.now(timezone.utc),
        )
        db.add(account)
    else:
        account.username = metrics.username
        account.display_name = metrics.display_name
        account.avatar_url = metrics.avatar_url
        account.profile_url = metrics.profile_url
        account.is_verified = True
        account.metrics = metrics.stats
        account.score = metrics.normalized_score
        account.sync_status = SyncStatus.SYNCED
        account.last_synced_at = datetime.now(timezone.utc)
        account.sync_error = None

    current_profile.leetcode_username = metrics.username
    current_profile.leetcode_score = metrics.normalized_score

    await db.commit()
    await db.refresh(account)

    # Recalculate student composite score
    await recalculate_student_score(current_profile.id, db)
    logger.info(
        "LeetCode account connected for student_id=%s leetcode_username=%s score=%.2f",
        current_profile.id,
        metrics.username,
        metrics.normalized_score,
    )
    return account


@router.post(
    "/{platform}/sync",
    response_model=PlatformSyncResponse,
    summary="Trigger on-demand sync for a connected platform",
)
async def sync_connected_platform(
    platform: PlatformType,
    current_profile: StudentProfile = Depends(require_student),
    db: AsyncSession = Depends(get_db),
):
    """Re-fetch metrics for a connected platform respecting 1-hour rate limiting cooldown."""
    stmt = select(ConnectedAccount).where(
        ConnectedAccount.student_id == current_profile.id,
        ConnectedAccount.platform == platform,
    )
    res = await db.execute(stmt)
    account = res.scalar_one_or_none()
    if not account:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"{platform.value.capitalize()} account is not connected.",
        )

    # Check 1-hour cooldown (do not activate cooldown until sync succeeds)
    cooldown_key = f"cooldown:sync:{current_profile.id}:{platform.value}"
    seconds_remaining = await get_cooldown_remaining(cooldown_key)
    if seconds_remaining > 0:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Rate limit cooldown active. Please wait {int(seconds_remaining / 60)} minutes before syncing again.",
        )

    # Clear cached provider payload so explicit sync fetches fresh metrics
    try:
        redis_client = await get_redis()
        await redis_client.delete(
            f"platform:{platform.value}:{account.username.strip().lower()}"
        )
    except Exception as exc:
        logger.warning("Could not clear platform cache before sync: %s", exc)

    provider = get_platform_provider(platform)
    try:
        metrics = await provider.fetch_metrics(
            username=account.username,
            access_token=account.access_token,
        )
        account.metrics = metrics.stats
        account.score = metrics.normalized_score
        account.sync_status = SyncStatus.SYNCED
        account.last_synced_at = datetime.now(timezone.utc)
        account.sync_error = None
        await db.commit()
        await db.refresh(account)

        await set_cooldown(cooldown_key, cooldown_seconds=3600)
        comp_score, _ = await recalculate_student_score(current_profile.id, db)
        logger.info(
            "Platform synced: student_id=%s platform=%s username=%s score=%.2f composite_score=%.2f",
            current_profile.id,
            platform.value,
            account.username,
            account.score,
            comp_score,
        )

        return PlatformSyncResponse(
            platform=platform,
            username=account.username,
            score=account.score,
            composite_score=comp_score,
            sync_status=account.sync_status,
            last_synced_at=account.last_synced_at,
            cooldown_remaining_seconds=3600,
            metrics=account.metrics,
        )
    except Exception as exc:
        account.sync_status = SyncStatus.FAILED
        account.sync_error = str(exc)
        await db.commit()
        logger.error(
            "Platform sync failed: student_id=%s platform=%s error=%s",
            current_profile.id,
            platform.value,
            exc,
        )
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Failed to sync {platform.value}: {exc}",
        )


@router.delete(
    "/{platform}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Disconnect an external platform account",
)
async def disconnect_platform(
    platform: PlatformType,
    current_profile: StudentProfile = Depends(require_student),
    db: AsyncSession = Depends(get_db),
):
    """Remove connection to third-party platform and update composite score."""
    stmt = select(ConnectedAccount).where(
        ConnectedAccount.student_id == current_profile.id,
        ConnectedAccount.platform == platform,
    )
    res = await db.execute(stmt)
    acc = res.scalar_one_or_none()
    if acc:
        await db.delete(acc)

    if platform == PlatformType.GITHUB:
        current_profile.github_score = 0.0
        current_profile.github_username = None
    elif platform == PlatformType.LEETCODE:
        current_profile.leetcode_score = 0.0
        current_profile.leetcode_username = None

    await db.commit()
    await db.refresh(current_profile)
    await recalculate_student_score(current_profile.id, db)
    logger.info(
        "Platform disconnected: student_id=%s platform=%s",
        current_profile.id,
        platform.value,
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)
