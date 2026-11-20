from unittest.mock import MagicMock

from app.models.connected_account import ConnectedAccount, PlatformType
from app.models.user import StudentProfile
from app.services.scoring import DEFAULT_WEIGHTS, ScoringEngine


def test_cgpa_normalization():
    assert ScoringEngine.normalize_cgpa(0.0) == 0.0
    assert ScoringEngine.normalize_cgpa(10.0) == 100.0
    assert ScoringEngine.normalize_cgpa(8.5) == 85.0
    assert ScoringEngine.normalize_cgpa(11.0) == 100.0  # Cap at 10.0


def test_projects_saturation_diminishing_returns():
    # Zero projects
    assert ScoringEngine.calculate_projects_score([]) == 0.0

    # 1 modest project
    p1 = MagicMock(score=10.0, repo_url=None, demo_url=None)
    score_1 = ScoringEngine.calculate_projects_score([p1])
    assert 0.0 < score_1 < 30.0

    # 5 high-quality projects with demos & repos
    projects = [
        MagicMock(
            score=20.0, repo_url="https://github.com", demo_url="https://demo.com"
        )
        for _ in range(5)
    ]
    score_5 = ScoringEngine.calculate_projects_score(projects)
    assert score_5 > score_1

    # 100 spam projects cannot break 100 cap
    spam_projects = [
        MagicMock(score=10.0, repo_url=None, demo_url=None) for _ in range(100)
    ]
    score_spam = ScoringEngine.calculate_projects_score(spam_projects)
    assert score_spam <= 100.0


def test_hackathons_placement_weighting():
    # 1st place vs participant
    first_place = MagicMock(position="1st Place Winner")
    participant = MagicMock(position="Participant")

    score_first = ScoringEngine.calculate_hackathons_score([first_place])
    score_part = ScoringEngine.calculate_hackathons_score([participant])

    assert score_first > score_part
    assert score_first <= 100.0


def test_evaluate_student_composite_score():
    profile = MagicMock(spec=StudentProfile)
    profile.cgpa = 8.00
    profile.projects = [
        MagicMock(
            score=20.0, repo_url="https://github.com/repo", demo_url="https://demo.app"
        )
    ]
    profile.hackathons = [MagicMock(position="1st Place")]
    profile.certifications = [MagicMock(issuer="AWS")]
    profile.internships = [MagicMock(duration_months=3, stipend=25000)]
    profile.publications = []
    profile.mooc_courses = [MagicMock()]
    profile.workshops = [MagicMock()]
    profile.leadership_roles = []
    profile.github_score = 65.0
    profile.leetcode_score = 50.0

    acc_gh = MagicMock(spec=ConnectedAccount)
    acc_gh.platform = PlatformType.GITHUB
    acc_gh.score = 75.0

    acc_lc = MagicMock(spec=ConnectedAccount)
    acc_lc.platform = PlatformType.LEETCODE
    acc_lc.score = 60.0

    composite_score, breakdown = ScoringEngine.evaluate_student(
        profile, [acc_gh, acc_lc], DEFAULT_WEIGHTS
    )

    assert 0.0 < composite_score <= 100.0
    assert "cgpa" in breakdown
    assert "github" in breakdown
    assert "leetcode" in breakdown
    assert breakdown["github"]["normalized"] == 75.0
    assert breakdown["leetcode"]["normalized"] == 60.0

    # Ensure sum of points_earned equals composite_score (within rounding margin)
    sum_pts = sum(dim["points_earned"] for dim in breakdown.values())
    assert abs(sum_pts - composite_score) < 0.1


def test_unverified_achievements_contribute_zero_points():
    """Verify that achievements in PENDING, PROCESSING, NEEDS_CLARIFICATION, FLAGGED_FOR_REVIEW, or REJECTED yield 0 points."""
    # 1. Projects
    pending_proj = MagicMock(
        verification_status="PENDING", score_awarded=40.0, score=20.0
    )
    flagged_proj = MagicMock(
        verification_status="FLAGGED_FOR_REVIEW", score_awarded=0.0, score=20.0
    )
    clarify_proj = MagicMock(
        verification_status="NEEDS_CLARIFICATION", score_awarded=None, score=20.0
    )
    rejected_proj = MagicMock(
        verification_status="REJECTED", score_awarded=0.0, score=20.0
    )

    assert (
        ScoringEngine.calculate_projects_score(
            [pending_proj, flagged_proj, clarify_proj, rejected_proj]
        )
        == 0.0
    )

    # 2. Certifications
    pending_cert = MagicMock(
        verification_status="PENDING", score_awarded=35.0, issuer="AWS"
    )
    assert ScoringEngine.calculate_certifications_score([pending_cert]) == 0.0

    # 3. Hackathons
    pending_hack = MagicMock(
        verification_status="PENDING", score_awarded=45.0, position="1st"
    )
    assert ScoringEngine.calculate_hackathons_score([pending_hack]) == 0.0

    # 4. Internships
    pending_intern = MagicMock(
        verification_status="PENDING", score_awarded=50.0, duration_months=6
    )
    assert ScoringEngine.calculate_internships_score([pending_intern]) == 0.0

    # 5. Publications
    pending_pub = MagicMock(
        verification_status="PENDING", score_awarded=40.0, doi="10.1145/123"
    )
    assert ScoringEngine.calculate_publications_score([pending_pub]) == 0.0


def test_verified_dynamic_score_awarded_projects():
    """Verify dynamic score_awarded values aggregate into projects saturation curve (K=60.0)."""
    # Tier 5 SaaS Project (45 pts)
    p_saas = MagicMock(
        verification_status="VERIFIED",
        score_awarded=45.0,
        score=None,
        repo_url=None,
        demo_url=None,
    )
    score = ScoringEngine.calculate_projects_score([p_saas])
    # 100 * (1 - e^(-45 / 60)) = 100 * (1 - e^(-0.75)) = 100 * (1 - 0.472366) = 52.76
    assert score == 52.76

    # Adding a Tier 2 Todo project (10 pts) -> Total = 55 pts
    p_todo = MagicMock(
        verification_status="VERIFIED",
        score_awarded=10.0,
        score=None,
        repo_url=None,
        demo_url=None,
    )
    score_both = ScoringEngine.calculate_projects_score([p_saas, p_todo])
    # 100 * (1 - e^(-55 / 60)) = 100 * (1 - e^(-0.9167)) = 100 * (1 - 0.3998) = 60.01
    assert score_both == 60.02


def test_verified_dynamic_score_awarded_certifications():
    """Verify dynamic score_awarded values aggregate into certs saturation curve (K=50.0)."""
    c_aws = MagicMock(
        verification_status="VERIFIED",
        score_awarded=38.0,
        issuer="Amazon Web Services",
    )
    score = ScoringEngine.calculate_certifications_score([c_aws])
    # 100 * (1 - e^(-38 / 50)) = 100 * (1 - e^(-0.76)) = 100 * (1 - 0.4677) = 53.23
    assert score == 53.23


def test_verified_dynamic_score_awarded_hackathons():
    """Verify dynamic score_awarded values aggregate into hackathons saturation curve (K=70.0)."""
    h_win = MagicMock(
        verification_status="VERIFIED",
        score_awarded=48.0,
        position="1st Place Winner",
    )
    score = ScoringEngine.calculate_hackathons_score([h_win])
    # 100 * (1 - e^(-48 / 70)) = 100 * (1 - e^(-0.6857)) = 100 * (1 - 0.5037) = 49.63
    assert score == 49.63


def test_verified_dynamic_score_awarded_internships():
    """Verify dynamic score_awarded values aggregate into internships saturation curve (K=60.0)."""
    i_faang = MagicMock(
        verification_status="VERIFIED",
        score_awarded=50.0,
        duration_months=3,
        stipend=100000,
    )
    score = ScoringEngine.calculate_internships_score([i_faang])
    # 100 * (1 - e^(-50 / 60)) = 100 * (1 - e^(-0.8333)) = 100 * (1 - 0.4346) = 56.54
    assert score == 56.54


def test_verified_dynamic_score_awarded_publications():
    """Verify dynamic score_awarded values aggregate into publications saturation curve (K=50.0)."""
    pub_ieee = MagicMock(
        verification_status="VERIFIED",
        score_awarded=40.0,
        doi="10.1109/TEST.2026",
    )
    score = ScoringEngine.calculate_publications_score([pub_ieee])
    # 100 * (1 - e^(-40 / 50)) = 100 * (1 - e^(-0.80)) = 100 * (1 - 0.4493) = 55.07
    assert score == 55.07


def test_mixed_verified_and_unverified_achievements():
    """Verify that unverified items in mixed lists are completely ignored."""
    p_verified = MagicMock(
        verification_status="VERIFIED", score_awarded=30.0, repo_url=None, demo_url=None
    )
    p_pending = MagicMock(
        verification_status="PENDING", score_awarded=50.0, repo_url=None, demo_url=None
    )

    score_only_verified = ScoringEngine.calculate_projects_score([p_verified])
    score_mixed = ScoringEngine.calculate_projects_score([p_verified, p_pending])

    assert score_only_verified == score_mixed
    # 100 * (1 - e^(-30/60)) = 100 * (1 - e^(-0.5)) = 39.35
    assert score_mixed == 39.35
