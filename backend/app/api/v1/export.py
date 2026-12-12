import csv
import io
import logging
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.deps import require_admin
from app.core.database import get_db
from app.models.user import StudentProfile

logger = logging.getLogger(__name__)
router = APIRouter(
    prefix="/export",
    tags=["Placement & Institutional Data Export"],
    dependencies=[Depends(require_admin)],
)


def _csv_safe(value: object) -> str:
    """Neutralize spreadsheet formula prefixes (=, +, -, @, tab, CR) in exported CSV cells."""
    text = "" if value is None else str(value)
    if text and text[0] in ("=", "+", "-", "@", "\t", "\r"):
        return f"'{text}"
    return text


def _get_export_ordering(sort_by: str):
    """Build primary and secondary SQL ordering clauses for CSV export."""
    if sort_by == "coding":
        coding_expr = (
            func.coalesce(StudentProfile.github_score, 0.0)
            + func.coalesce(StudentProfile.leetcode_score, 0.0)
        ) / 2.0
        return (coding_expr.desc(), StudentProfile.composite_score.desc())
    elif sort_by in ("academics", "cgpa"):
        return (StudentProfile.cgpa.desc(), StudentProfile.composite_score.desc())
    elif sort_by == "github":
        return (
            StudentProfile.github_score.desc(),
            StudentProfile.composite_score.desc(),
        )
    elif sort_by == "leetcode":
        return (
            StudentProfile.leetcode_score.desc(),
            StudentProfile.composite_score.desc(),
        )
    elif sort_by == "innovation":
        return (
            StudentProfile.innovation_score.desc(),
            StudentProfile.composite_score.desc(),
        )
    return (StudentProfile.composite_score.desc(), StudentProfile.cgpa.desc())


@router.get(
    "/students/csv",
    summary="Export filtered student leaderboard data to CSV for placement drives",
)
async def export_students_csv(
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
    sort_by: str = Query(
        "composite",
        pattern="^(composite|coding|academics|cgpa|github|leetcode|innovation)$",
        description="Sort field for placement shortlist export",
    ),
    limit: Optional[int] = Query(
        None,
        ge=1,
        le=500,
        description="Maximum number of top students to export (e.g. 20)",
    ),
    db: AsyncSession = Depends(get_db),
):
    """
    Generate and stream an institution-ready CSV data export with complete student metrics,
    achievement tallies, and connected account scores formatted for campus placement drives.
    """
    query = select(StudentProfile).options(
        selectinload(StudentProfile.user),
        selectinload(StudentProfile.projects),
        selectinload(StudentProfile.hackathons),
        selectinload(StudentProfile.certifications),
        selectinload(StudentProfile.internships),
        selectinload(StudentProfile.publications),
    )

    if verified_only:
        query = query.where(StudentProfile.is_verified.is_(True))

    if program and program.strip().lower() != "all programs":
        query = query.where(
            func.lower(StudentProfile.program) == program.strip().lower()
        )

    if branch and branch.strip().lower() != "all branches":
        query = query.where(
            func.lower(StudentProfile.branch) == branch.strip().lower()
        )

    if batch:
        query = query.where(StudentProfile.batch == batch)

    if min_cgpa is not None:
        query = query.where(StudentProfile.cgpa >= min_cgpa)

    if min_composite_score is not None:
        query = query.where(StudentProfile.composite_score >= min_composite_score)

    primary_order, secondary_order = _get_export_ordering(sort_by)
    query = query.order_by(
        primary_order,
        secondary_order,
        StudentProfile.created_at.asc(),
        StudentProfile.id.asc(),
    )

    if limit is not None:
        query = query.limit(limit)

    result = await db.execute(query)
    students = result.scalars().all()

    output = io.StringIO()
    writer = csv.writer(output, quoting=csv.QUOTE_MINIMAL)

    # Write Header Row
    writer.writerow(
        [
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
    )

    # Write Data Rows
    for rank_idx, s in enumerate(students, start=1):
        email = s.user.email if s.user else "N/A"
        projects_count = len(s.projects) if hasattr(s, "projects") and s.projects else 0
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
            len(s.publications) if hasattr(s, "publications") and s.publications else 0
        )

        writer.writerow(
            [
                rank_idx,
                _csv_safe(s.registration_number),
                _csv_safe(s.name),
                _csv_safe(email),
                _csv_safe(s.program),
                _csv_safe(s.branch),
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

    csv_data = output.getvalue()
    output.close()

    filename_ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    filename = f"placement_leaderboard_export_{filename_ts}.csv"

    logger.info(
        "CSV export generated: filename=%s rows=%d program=%s branch=%s batch=%s verified_only=%s sort_by=%s limit=%s",
        filename,
        len(students),
        program,
        branch,
        batch,
        verified_only,
        sort_by,
        limit,
    )

    return Response(
        content=csv_data,
        media_type="text/csv",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Cache-Control": "no-cache",
        },
    )
