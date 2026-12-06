"""Domain-specific AI evaluators for student achievements."""

from app.services.evaluators.base import BaseEvaluator, EvaluationResult
from app.services.evaluators.certificate_evaluator import (
    CertificateEvaluator,
    calculate_name_similarity,
)
from app.services.evaluators.github_crawler import GitHubCrawler, GitHubCrawlError
from app.services.evaluators.hackathon_evaluator import HackathonEvaluator
from app.services.evaluators.internship_evaluator import InternshipEvaluator
from app.services.evaluators.project_evaluator import ProjectEvaluator
from app.services.evaluators.publication_evaluator import (
    PublicationEvaluator,
    extract_doi_string,
)

__all__ = [
    "BaseEvaluator",
    "CertificateEvaluator",
    "EvaluationResult",
    "GitHubCrawlError",
    "GitHubCrawler",
    "HackathonEvaluator",
    "InternshipEvaluator",
    "ProjectEvaluator",
    "PublicationEvaluator",
    "calculate_name_similarity",
    "extract_doi_string",
]
