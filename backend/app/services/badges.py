from typing import List, Optional

from app.core.redis import zget_student_rank, zget_total_ranked
from app.models.user import StudentProfile
from app.schemas.badge import (
    BadgeCategory,
    BadgeDefinition,
    BadgeTier,
    StudentBadgesResponse,
)


def _check_hackathon_winner(hackathons: list) -> bool:
    for h in hackathons:
        pos = getattr(h, "position", None)
        if pos is not None:
            if isinstance(pos, int) and pos in (1, 2, 3):
                return True
            pos_str = str(pos).lower().strip()
            if any(
                w in pos_str
                for w in (
                    "1",
                    "2",
                    "3",
                    "first",
                    "second",
                    "third",
                    "winner",
                    "champion",
                    "runner",
                )
            ):
                return True
    return False


async def evaluate_student_badges(
    profile: StudentProfile, rank: Optional[int] = None
) -> StudentBadgesResponse:
    """Evaluate and compute all 12 institutional badges for a student profile."""
    sid = str(profile.id)

    if rank is None and profile.is_verified:
        rank = await zget_student_rank("overall", sid)

    total_ranked = await zget_total_ranked("overall")

    composite = float(profile.composite_score or 0.0)
    cgpa = float(profile.cgpa or 0.0)
    gh_score = float(profile.github_score or 0.0)
    lc_score = float(profile.leetcode_score or 0.0)

    projects = (
        profile.projects if hasattr(profile, "projects") and profile.projects else []
    )
    hackathons = (
        profile.hackathons
        if hasattr(profile, "hackathons") and profile.hackathons
        else []
    )
    certs = (
        profile.certifications
        if hasattr(profile, "certifications") and profile.certifications
        else []
    )
    pubs = (
        profile.publications
        if hasattr(profile, "publications") and profile.publications
        else []
    )

    all_definitions: List[BadgeDefinition] = []

    # 1. College Champion
    unlocked_r1 = bool(rank == 1)
    all_definitions.append(
        BadgeDefinition(
            id="rank_1",
            name="College Champion",
            category=BadgeCategory.HONORS,
            tier=BadgeTier.PLATINUM,
            description="Reigned supreme as the #1 overall student across the institution.",
            icon="crown",
            criteria="Attain Rank #1 on the overall composite leaderboard",
            is_unlocked=unlocked_r1,
            progress_percentage=100.0
            if unlocked_r1
            else (50.0 if rank and rank <= 5 else 10.0),
        )
    )

    # 2. Podium Finisher
    unlocked_podium = bool(rank is not None and rank <= 3)
    all_definitions.append(
        BadgeDefinition(
            id="podium_finisher",
            name="Podium Finisher",
            category=BadgeCategory.HONORS,
            tier=BadgeTier.GOLD,
            description="Stood on the Grand Podium among the top 3 scholars of the college.",
            icon="trophy",
            criteria="Rank within the Top 3 on any verified leaderboard",
            is_unlocked=unlocked_podium,
            progress_percentage=100.0
            if unlocked_podium
            else (60.0 if rank and rank <= 10 else 20.0),
        )
    )

    # 3. Top 1% Club
    is_top_1 = False
    if rank is not None and total_ranked > 0:
        is_top_1 = (rank / total_ranked <= 0.01) or (rank <= 3)
    all_definitions.append(
        BadgeDefinition(
            id="top_1_percent",
            name="Top 1% Club",
            category=BadgeCategory.HONORS,
            tier=BadgeTier.GOLD,
            description="Elite percentile standing representing the highest tier of university excellence.",
            icon="sparkles",
            criteria="Place in the Top 1% of the institutional verified directory",
            is_unlocked=is_top_1,
            progress_percentage=100.0
            if is_top_1
            else (75.0 if rank and rank <= 10 else 25.0),
        )
    )

    # 4. High Flyer
    unlocked_hf = composite >= 80.0
    all_definitions.append(
        BadgeDefinition(
            id="high_flyer",
            name="High Flyer",
            category=BadgeCategory.HONORS,
            tier=BadgeTier.GOLD,
            description="Achieved an exceptional multi-dimensional composite score surpassing 80.0 points.",
            icon="zap",
            criteria="Earn an overall composite score >= 80.0 pts",
            is_unlocked=unlocked_hf,
            progress_percentage=min(100.0, round((composite / 80.0) * 100.0, 1)),
        )
    )

    # 5. Dean's List
    unlocked_deans = cgpa >= 9.0
    all_definitions.append(
        BadgeDefinition(
            id="deans_list",
            name="Dean's List",
            category=BadgeCategory.ACADEMICS,
            tier=BadgeTier.GOLD,
            description="Distinguished academic record with a cumulative GPA of 9.0 or higher.",
            icon="graduation-cap",
            criteria="Maintain a cumulative CGPA >= 9.0",
            is_unlocked=unlocked_deans,
            progress_percentage=min(100.0, round((cgpa / 9.0) * 100.0, 1)),
        )
    )

    # 6. Academic Scholar
    unlocked_scholar = cgpa >= 8.0
    all_definitions.append(
        BadgeDefinition(
            id="academic_scholar",
            name="Academic Scholar",
            category=BadgeCategory.ACADEMICS,
            tier=BadgeTier.SILVER,
            description="Consistent academic excellence maintaining first-class honor standing.",
            icon="book-open",
            criteria="Maintain a cumulative CGPA >= 8.0",
            is_unlocked=unlocked_scholar,
            progress_percentage=min(100.0, round((cgpa / 8.0) * 100.0, 1)),
        )
    )

    # 7. Open Source Contributor
    unlocked_os = gh_score >= 60.0
    all_definitions.append(
        BadgeDefinition(
            id="open_source_contributor",
            name="Open Source Star",
            category=BadgeCategory.CODING,
            tier=BadgeTier.GOLD,
            description="Prolific public repository engineering output, stars, and pull requests.",
            icon="git-branch",
            criteria="Achieve a normalized GitHub engineering score >= 60.0 pts",
            is_unlocked=unlocked_os,
            progress_percentage=min(100.0, round((gh_score / 60.0) * 100.0, 1)),
        )
    )

    # 8. Algorithm Ace
    unlocked_lc = lc_score >= 60.0
    all_definitions.append(
        BadgeDefinition(
            id="algorithm_ace",
            name="Algorithm Ace",
            category=BadgeCategory.CODING,
            tier=BadgeTier.GOLD,
            description="Mastery over algorithmic data structures and competitive problem solving.",
            icon="code-2",
            criteria="Achieve a normalized LeetCode score >= 60.0 pts",
            is_unlocked=unlocked_lc,
            progress_percentage=min(100.0, round((lc_score / 60.0) * 100.0, 1)),
        )
    )

    # 9. Hackathon Winner
    is_hack_win = _check_hackathon_winner(hackathons)
    all_definitions.append(
        BadgeDefinition(
            id="hackathon_winner",
            name="Hackathon Champion",
            category=BadgeCategory.INNOVATION,
            tier=BadgeTier.PLATINUM,
            description="Demonstrated rapid prototyping under pressure, winning top placement in hackathons.",
            icon="award",
            criteria="Place 1st, 2nd, or 3rd in a competitive verified hackathon",
            is_unlocked=is_hack_win,
            progress_percentage=100.0
            if is_hack_win
            else (50.0 if len(hackathons) > 0 else 0.0),
        )
    )

    # 10. Prolific Builder
    proj_count = len(projects)
    unlocked_builder = proj_count >= 3
    all_definitions.append(
        BadgeDefinition(
            id="prolific_builder",
            name="Prolific Builder",
            category=BadgeCategory.INNOVATION,
            tier=BadgeTier.SILVER,
            description="Architected, developed, and deployed multiple full-stack technical solutions.",
            icon="layers",
            criteria="Build and verify 3 or more technical software projects",
            is_unlocked=unlocked_builder,
            progress_percentage=min(100.0, round((proj_count / 3.0) * 100.0, 1)),
        )
    )

    # 11. Industry Certified
    cert_count = len(certs)
    unlocked_cert = cert_count >= 2
    all_definitions.append(
        BadgeDefinition(
            id="certified_engineer",
            name="Certified Engineer",
            category=BadgeCategory.INNOVATION,
            tier=BadgeTier.SILVER,
            description="Validated domain competence with certified credentials from recognized industry bodies.",
            icon="check-circle",
            criteria="Earn and verify 2 or more industry certifications",
            is_unlocked=unlocked_cert,
            progress_percentage=min(100.0, round((cert_count / 2.0) * 100.0, 1)),
        )
    )

    # 12. Published Researcher
    pub_count = len(pubs)
    unlocked_pub = pub_count >= 1
    all_definitions.append(
        BadgeDefinition(
            id="published_author",
            name="Published Researcher",
            category=BadgeCategory.ACADEMICS,
            tier=BadgeTier.PLATINUM,
            description="Contributed original scientific inquiry to peer-reviewed academic publications.",
            icon="file-text",
            criteria="Publish 1 or more verified academic research papers",
            is_unlocked=unlocked_pub,
            progress_percentage=100.0 if unlocked_pub else 0.0,
        )
    )

    earned = [b for b in all_definitions if b.is_unlocked]

    full_name = profile.name or "Student"

    return StudentBadgesResponse(
        student_id=sid,
        student_name=full_name,
        earned_badges=earned,
        all_badges=all_definitions,
        total_unlocked=len(earned),
        total_available=len(all_definitions),
    )
