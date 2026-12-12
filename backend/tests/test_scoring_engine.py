from datetime import date
from types import SimpleNamespace

from app.models.connected_account import PlatformType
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
    p1 = SimpleNamespace(score=10.0, github_url=None, live_url=None)
    score_1 = ScoringEngine.calculate_projects_score([p1])
    assert 0.0 < score_1 < 30.0

    # 5 high-quality projects with demos & repos
    projects = [
        SimpleNamespace(
            score=20.0, github_url="https://github.com", live_url="https://demo.com"
        )
        for _ in range(5)
    ]
    score_5 = ScoringEngine.calculate_projects_score(projects)
    assert score_5 > score_1

    # 100 spam projects cannot break 100 cap
    spam_projects = [
        SimpleNamespace(score=10.0, github_url=None, live_url=None) for _ in range(100)
    ]
    score_spam = ScoringEngine.calculate_projects_score(spam_projects)
    assert score_spam <= 100.0


def test_hackathons_placement_weighting():
    # 1st place vs participant
    first_place = SimpleNamespace(position="1st Place Winner")
    participant = SimpleNamespace(position="Participant")

    score_first = ScoringEngine.calculate_hackathons_score([first_place])
    score_part = ScoringEngine.calculate_hackathons_score([participant])

    assert score_first > score_part
    assert score_first <= 100.0


def test_evaluate_student_composite_score():
    profile = SimpleNamespace(
        cgpa=8.00,
        projects=[
            SimpleNamespace(
                score=20.0,
                github_url="https://github.com/repo",
                live_url="https://demo.app",
            )
        ],
        hackathons=[SimpleNamespace(position="1st Place")],
        certifications=[SimpleNamespace(issuer="AWS")],
        internships=[SimpleNamespace(duration_months=3, stipend=25000)],
        publications=[],
        mooc_courses=[SimpleNamespace()],
        workshops=[SimpleNamespace()],
        leadership_roles=[],
        github_score=65.0,
        leetcode_score=50.0,
        leetcode_username=None,
    )

    acc_gh = SimpleNamespace(
        platform=PlatformType.GITHUB,
        is_verified=True,
        score=75.0,
    )
    acc_lc = SimpleNamespace(
        platform=PlatformType.LEETCODE,
        is_verified=True,
        score=60.0,
    )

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
    pending_proj = SimpleNamespace(
        verification_status="PENDING", score_awarded=40.0, score=20.0
    )
    flagged_proj = SimpleNamespace(
        verification_status="FLAGGED_FOR_REVIEW", score_awarded=0.0, score=20.0
    )
    clarify_proj = SimpleNamespace(
        verification_status="NEEDS_CLARIFICATION", score_awarded=None, score=20.0
    )
    rejected_proj = SimpleNamespace(
        verification_status="REJECTED", score_awarded=0.0, score=20.0
    )

    assert (
        ScoringEngine.calculate_projects_score(
            [pending_proj, flagged_proj, clarify_proj, rejected_proj]
        )
        == 0.0
    )

    # 2. Certifications
    pending_cert = SimpleNamespace(
        verification_status="PENDING", score_awarded=35.0, issuer="AWS"
    )
    assert ScoringEngine.calculate_certifications_score([pending_cert]) == 0.0

    # 3. Hackathons
    pending_hack = SimpleNamespace(
        verification_status="PENDING", score_awarded=45.0, position="1st"
    )
    assert ScoringEngine.calculate_hackathons_score([pending_hack]) == 0.0

    # 4. Internships
    pending_intern = SimpleNamespace(
        verification_status="PENDING", score_awarded=50.0, duration_months=6
    )
    assert ScoringEngine.calculate_internships_score([pending_intern]) == 0.0

    # 5. Publications
    pending_pub = SimpleNamespace(
        verification_status="PENDING", score_awarded=40.0, doi="10.1145/123"
    )
    assert ScoringEngine.calculate_publications_score([pending_pub]) == 0.0


def test_verified_dynamic_score_awarded_projects():
    """Verify dynamic score_awarded values aggregate into projects saturation curve (K=60.0)."""
    # Tier 5 SaaS Project (45 pts)
    p_saas = SimpleNamespace(
        verification_status="VERIFIED",
        score_awarded=45.0,
        score=None,
        github_url=None,
        live_url=None,
    )
    score = ScoringEngine.calculate_projects_score([p_saas])
    # 100 * (1 - e^(-45 / 60)) = 100 * (1 - e^(-0.75)) = 100 * (1 - 0.472366) = 52.76
    assert score == 52.76

    # Adding a Tier 2 Todo project (10 pts)
    # Under Rank-Ordered Decay (gamma=0.70):
    # p_saas is Rank 0 (100% weight) -> 45.0 pts
    # p_todo is Rank 1 (70% weight)  -> 7.0 pts
    # Effective Points = 52.0 pts
    # 100 * (1 - e^(-52 / 60)) = 57.96
    p_todo = SimpleNamespace(
        verification_status="VERIFIED",
        score_awarded=10.0,
        score=None,
        github_url=None,
        live_url=None,
    )
    score_both = ScoringEngine.calculate_projects_score([p_saas, p_todo])
    assert score_both == 57.96


def test_projects_rank_ordered_decay_order_independence():
    """Verify that uploading order does not affect the final cumulative score."""
    p_early_sem1 = SimpleNamespace(
        verification_status="VERIFIED",
        score_awarded=15.0,
        score=None,
        github_url=None,
        live_url=None,
    )
    p_late_sem5 = SimpleNamespace(
        verification_status="VERIFIED",
        score_awarded=38.5,
        score=None,
        github_url=None,
        live_url=None,
    )

    # Order 1: Sem 1 first, then Sem 5
    score_order_1 = ScoringEngine.calculate_projects_score([p_early_sem1, p_late_sem5])
    # Order 2: Sem 5 first, then Sem 1
    score_order_2 = ScoringEngine.calculate_projects_score([p_late_sem5, p_early_sem1])

    # Both must be strictly identical:
    # Effective Points = 38.5 * 1.0 + 15.0 * 0.70 = 38.5 + 10.5 = 49.0
    # 100 * (1 - e^(-49 / 60)) = 55.81
    assert score_order_1 == score_order_2 == 55.81


def test_projects_rank_ordered_decay_flagship_dominance():
    """Verify that a high-value late project is never diluted by multiple small early projects."""
    # 5 toy projects (10 pts each)
    toy_projects = [
        SimpleNamespace(
            verification_status="VERIFIED",
            score_awarded=10.0,
            score=None,
            github_url=None,
            live_url=None,
        )
        for _ in range(5)
    ]
    score_toys = ScoringEngine.calculate_projects_score(toy_projects)
    # 10 * (1 + 0.7 + 0.49 + 0.343 + 0.2401) = 27.731 effective pts -> score = 37.01
    assert score_toys == 37.01

    # Student adds 1 stellar flagship project (40.0 pts)
    flagship = SimpleNamespace(
        verification_status="VERIFIED",
        score_awarded=40.0,
        score=None,
        github_url=None,
        live_url=None,
    )
    score_with_flagship = ScoringEngine.calculate_projects_score(
        toy_projects + [flagship]
    )
    # Flagship claims Rank 0 (40.0 * 1.0)
    # Effective points = 40.0 + 27.73 * 0.70 = 40.0 + 19.41 = 59.41
    # 100 * (1 - e^(-59.41 / 60)) = 62.85
    assert score_with_flagship == 62.85
    assert score_with_flagship > score_toys + 25.0


def test_verified_dynamic_score_awarded_certifications():
    """Verify dynamic score_awarded values aggregate into certs saturation curve (K=50.0)."""
    c_aws = SimpleNamespace(
        verification_status="VERIFIED",
        score_awarded=38.0,
        issuer="Amazon Web Services",
    )
    score = ScoringEngine.calculate_certifications_score([c_aws])
    # 100 * (1 - e^(-38 / 50)) = 100 * (1 - e^(-0.76)) = 100 * (1 - 0.4677) = 53.23
    assert score == 53.23


def test_verified_dynamic_score_awarded_hackathons():
    """Verify dynamic score_awarded values aggregate into hackathons saturation curve (K=70.0)."""
    h_win = SimpleNamespace(
        verification_status="VERIFIED",
        score_awarded=48.0,
        position="1st Place Winner",
    )
    score = ScoringEngine.calculate_hackathons_score([h_win])
    # 100 * (1 - e^(-48 / 70)) = 100 * (1 - e^(-0.6857)) = 100 * (1 - 0.5037) = 49.63
    assert score == 49.63


def test_verified_dynamic_score_awarded_internships():
    """Verify dynamic score_awarded values aggregate into internships saturation curve (K=60.0)."""
    i_faang = SimpleNamespace(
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
    pub_ieee = SimpleNamespace(
        verification_status="VERIFIED",
        score_awarded=40.0,
        doi="10.1109/TEST.2026",
    )
    score = ScoringEngine.calculate_publications_score([pub_ieee])
    # 100 * (1 - e^(-40 / 50)) = 100 * (1 - e^(-0.80)) = 100 * (1 - 0.4493) = 55.07
    assert score == 55.07


def test_mixed_verified_and_unverified_achievements():
    """Verify that unverified items in mixed lists are completely ignored."""
    p_verified = SimpleNamespace(
        verification_status="VERIFIED", score_awarded=30.0, github_url=None, live_url=None
    )
    p_pending = SimpleNamespace(
        verification_status="PENDING", score_awarded=50.0, github_url=None, live_url=None
    )

    score_only_verified = ScoringEngine.calculate_projects_score([p_verified])
    score_mixed = ScoringEngine.calculate_projects_score([p_verified, p_pending])

    assert score_only_verified == score_mixed
    # 100 * (1 - e^(-30/60)) = 100 * (1 - e^(-0.5)) = 39.35
    assert score_mixed == 39.35


def test_internships_stipend_monthly_and_legacy_fallback():
    """Verify calculate_internships_score reads stipend_monthly with fallback to stipend."""
    paid_monthly = SimpleNamespace(
        verification_status="VERIFIED",
        score_awarded=None,
        company="Acme",
        role="SWE Intern",
        duration_months=3,
        stipend_monthly=30000.0,
        start_date=date(2026, 5, 1),
        end_date=date(2026, 7, 31),
    )
    unpaid_monthly = SimpleNamespace(
        verification_status="VERIFIED",
        score_awarded=None,
        company="Acme",
        role="SWE Intern",
        duration_months=3,
        stipend_monthly=0.0,
        start_date=date(2026, 5, 1),
        end_date=date(2026, 7, 31),
    )
    legacy_stipend = SimpleNamespace(
        verification_status="VERIFIED",
        score_awarded=None,
        company="Beta",
        role="Intern",
        duration_months=3,
        stipend=25000.0,
    )

    # paid_monthly: 3*8 + 10 = 34 pts -> 100*(1 - exp(-34/60)) = 43.26
    assert ScoringEngine.calculate_internships_score([paid_monthly]) == 43.26
    # unpaid_monthly: 3*8 = 24 pts -> 100*(1 - exp(-24/60)) = 32.97
    assert ScoringEngine.calculate_internships_score([unpaid_monthly]) == 32.97
    # legacy fallback matches 34 pts -> 43.26
    assert ScoringEngine.calculate_internships_score([legacy_stipend]) == 43.26


def test_internships_dedup_overlapping_company_dates_and_missing_dates():
    """Verify overlapping proof stages at the same company deduplicate to max score."""
    offer_letter = SimpleNamespace(
        verification_status="VERIFIED",
        score_awarded=30.0,
        company="  Google LLC ",
        role="SWE Intern",
        proof_stage="offer_letter",
        start_date=date(2026, 5, 1),
        end_date=date(2026, 7, 31),
    )
    completion_cert = SimpleNamespace(
        verification_status="VERIFIED",
        score_awarded=50.0,
        company="google",
        role="Software Engineering Intern",
        proof_stage="completion_certificate",
        start_date=date(2026, 5, 15),
        end_date=date(2026, 8, 1),
    )
    # Overlapping window at same normalized company -> keeps only 50.0 pts (56.54)
    assert (
        ScoringEngine.calculate_internships_score([offer_letter, completion_cert])
        == 56.54
    )

    # Non-overlapping term at the same company is NOT deduplicated
    prior_summer = SimpleNamespace(
        verification_status="VERIFIED",
        score_awarded=40.0,
        company="Google",
        role="STEP Intern",
        start_date=date(2025, 5, 1),
        end_date=date(2025, 7, 31),
    )
    # Rank 0: 50.0 * 1.0, Rank 1: 40.0 * 0.70 -> 78.0 effective pts -> 72.75
    assert (
        ScoringEngine.calculate_internships_score(
            [offer_letter, completion_cert, prior_summer]
        )
        == 72.75
    )

    # Missing dates: identical normalized company+role deduplicates; distinct role does not
    undated_offer = SimpleNamespace(
        verification_status="VERIFIED",
        score_awarded=20.0,
        company="Microsoft Corp.",
        role="SWE Intern",
        start_date=None,
        end_date=None,
    )
    undated_completion = SimpleNamespace(
        verification_status="VERIFIED",
        score_awarded=45.0,
        company="microsoft",
        role="  swe   intern ",
        start_date=None,
        end_date=None,
    )
    undated_other_role = SimpleNamespace(
        verification_status="VERIFIED",
        score_awarded=25.0,
        company="Microsoft",
        role="PM Intern",
        start_date=None,
        end_date=None,
    )
    # Deduped undated groups: [45.0, 25.0] -> 45.0 + 25.0*0.70 = 62.5 -> 64.71
    assert (
        ScoringEngine.calculate_internships_score(
            [undated_offer, undated_completion, undated_other_role]
        )
        == 64.71
    )


def test_internships_rank_ordered_decay_and_unverified_filtering():
    """Verify geometric decay order-independence and that unverified entries never suppress verified ones."""
    verified_lower = SimpleNamespace(
        verification_status="VERIFIED",
        score_awarded=30.0,
        company="Amazon",
        role="SDE Intern",
        start_date=date(2026, 1, 1),
        end_date=date(2026, 6, 1),
    )
    pending_higher = SimpleNamespace(
        verification_status="PENDING",
        score_awarded=60.0,
        company="Amazon",
        role="SDE Intern",
        start_date=date(2026, 1, 1),
        end_date=date(2026, 6, 1),
    )
    # Pending entry must be ignored so verified_lower still scores 100*(1-exp(-30/60)) = 39.35
    assert (
        ScoringEngine.calculate_internships_score([verified_lower, pending_higher])
        == 39.35
    )

    other_company = SimpleNamespace(
        verification_status="VERIFIED",
        score_awarded=50.0,
        company="NVIDIA",
        role="ML Intern",
        start_date=date(2025, 5, 1),
        end_date=date(2025, 8, 1),
    )
    # Order independence under gamma=0.70: 50.0 + 30.0*0.70 = 71.0 -> 69.37
    score_a = ScoringEngine.calculate_internships_score([verified_lower, other_company])
    score_b = ScoringEngine.calculate_internships_score([other_company, verified_lower])
    assert score_a == score_b == 69.37
