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
