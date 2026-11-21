import csv
import io
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload, selectinload

from app.api.deps import require_admin
from app.core.database import get_db
from app.models.user import StudentProfile

router = APIRouter(
    tags=["Placement & Institutional Data Export"],
    dependencies=[Depends(require_admin)],
)

CSV_HEADERS = [
    "Rank",
    "Registration Number",
    "Full Name",
    "Email Address",
    "Program",
    "Branch",
    "Graduation Batch",
    "CGPA",
    "Composite Score",
    "GitHub Score",
    "LeetCode Score",
    "Projects Count",
    "Hackathons Count",
    "Certifications Count",
    "Internships Count",
    "Publications Count",
    "Verification Status",
]


@router.get(
    "/admin/export/placements",
    summary="Export filtered student leaderboard data to CSV for placement drives",
)
@router.get(
    "/export/students/csv",
    summary="Export filtered student leaderboard data to CSV (legacy alias)",
    include_in_schema=False,
)
@router.get(
    "/export/placements",
    summary="Export filtered student leaderboard data to CSV (alias)",
    include_in_schema=False,
)
async def export_placements_csv(
    program: Optional[str] = Query(
        None, description="Filter by academic program (e.g. BTech)"
    ),
    branch: Optional[str] = Query(
        None, description="Filter by engineering branch (e.g. CSE)"
    ),
    batch: Optional[int] = Query(
        None, description="Filter by graduation year (e.g. 2026)"
    ),
    min_cgpa: Optional[float] = Query(
        None, description="Minimum CGPA filter (e.g. 8.0)"
    ),
    min_composite_score: Optional[float] = Query(
        None, description="Minimum composite score (e.g. 70.0)"
    ),
    verified_only: bool = Query(True, description="Export only verified students"),
    db: AsyncSession = Depends(get_db),
):
    """
    Generate and stream an institution-ready CSV data export with complete student metrics,
    achievement tallies, and connected account scores formatted for campus placement drives.
    Uses Python generator streaming with server-side batching to maintain flat memory usage.
    """
    query = (
        select(StudentProfile)
        .options(
            joinedload(StudentProfile.user),
            selectinload(StudentProfile.projects),
            selectinload(StudentProfile.hackathons),
            selectinload(StudentProfile.certifications),
            selectinload(StudentProfile.internships),
            selectinload(StudentProfile.publications),
        )
    )

    if verified_only:
        query = query.where(StudentProfile.is_verified.is_(True))

    if program and program != "All Programs":
        query = query.where(StudentProfile.program == program)

    if branch and branch != "All Branches":
        query = query.where(StudentProfile.branch == branch)

    if batch:
        query = query.where(StudentProfile.batch == batch)

    if min_cgpa is not None:
        query = query.where(StudentProfile.cgpa >= min_cgpa)

    if min_composite_score is not None:
        query = query.where(StudentProfile.composite_score >= min_composite_score)

    query = query.order_by(
        StudentProfile.composite_score.desc(), StudentProfile.cgpa.desc()
    )

    filename_ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    filename = f"placement_leaderboard_export_{filename_ts}.csv"

    async def generate_csv_chunks():
        buffer = io.StringIO()
        writer = csv.writer(buffer, quoting=csv.QUOTE_MINIMAL)

        # 1. Stream CSV Header
        writer.writerow(CSV_HEADERS)
        yield buffer.getvalue()
        buffer.seek(0)
        buffer.truncate(0)

        # 2. Stream records via server-side cursor batching (yield_per=100)
        stream = await db.stream_scalars(query.execution_options(yield_per=100))
        rank_idx = 1
        async for s in stream:
            email = s.user.email if s.user else "N/A"
            projects_count = (
                len(s.projects) if hasattr(s, "projects") and s.projects else 0
            )
            hackathons_count = (
                len(s.hackathons) if hasattr(s, "hackathons") and s.hackathons else 0
            )
            certs_count = (
                len(s.certifications)
                if hasattr(s, "certifications") and s.certifications
                else 0
            )
            interns_count = (
                len(s.internships) if hasattr(s, "internships") and s.internships else 0
            )
            pubs_count = (
                len(s.publications)
                if hasattr(s, "publications") and s.publications
                else 0
            )

            writer.writerow(
                [
                    rank_idx,
                    s.registration_number,
                    s.name,
                    email,
                    s.program,
                    s.branch,
                    s.batch,
                    f"{float(s.cgpa):.2f}",
                    f"{float(s.composite_score or 0.0):.2f}",
                    f"{float(s.github_score or 0.0):.2f}",
                    f"{float(s.leetcode_score or 0.0):.2f}",
                    projects_count,
                    hackathons_count,
                    certs_count,
                    interns_count,
                    pubs_count,
                    "Verified" if s.is_verified else "Pending",
                ]
            )
            rank_idx += 1
            yield buffer.getvalue()
            buffer.seek(0)
            buffer.truncate(0)

    return StreamingResponse(
        generate_csv_chunks(),
        media_type="text/csv",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )
