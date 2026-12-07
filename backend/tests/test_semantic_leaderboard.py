import uuid
from types import SimpleNamespace
from typing import Any, List

import pytest
from httpx import AsyncClient
from pydantic import ValidationError

from app.core.database import get_db
from app.main import app
from app.models.achievements import VerificationStatus
from app.schemas.leaderboard import (
    SemanticMatchItem,
    SemanticMatchRequest,
    SemanticMatchResponse,
)


class _FakeScalarResult:
    def __init__(self, rows: List[Any]):
        self._rows = rows

    def all(self) -> List[Any]:
        return self._rows


class _FakeExecuteResult:
    def __init__(self, rows: List[Any]):
        self._rows = rows

    def scalars(self) -> _FakeScalarResult:
        return _FakeScalarResult(self._rows)


class _FakeAsyncSession:
    """Offline async DB session mock capturing executed SQL statements."""

    def __init__(self, profiles: List[Any]):
        self._profiles = profiles
        self.executed_statements: List[Any] = []

    async def execute(self, statement: Any) -> _FakeExecuteResult:
        self.executed_statements.append(statement)
        return _FakeExecuteResult(self._profiles)


def _make_mock_student(
    *,
    name: str,
    reg_no: str,
    branch: str = "CSE",
    batch: int = 2028,
    program: str = "BTech",
    cgpa: float = 8.5,
    composite_score: float = 75.0,
    projects: List[Any] | None = None,
    certifications: List[Any] | None = None,
    internships: List[Any] | None = None,
    publications: List[Any] | None = None,
) -> SimpleNamespace:
    return SimpleNamespace(
        id=uuid.uuid4(),
        name=name,
        registration_number=reg_no,
        program=program,
        branch=branch,
        batch=batch,
        cgpa=cgpa,
        composite_score=composite_score,
        is_verified=True,
        projects=projects or [],
        certifications=certifications or [],
        internships=internships or [],
        publications=publications or [],
    )


def test_semantic_match_schemas_validation():
    req = SemanticMatchRequest(
        query="  FastAPI Redis NLP  ",
        branch="  CSE  ",
        batch=2028,
        limit=5,
        alpha=0.7,
    )
    assert req.query == "FastAPI Redis NLP"
    assert req.branch == "CSE"

    with pytest.raises(ValidationError):
        SemanticMatchRequest(query="   ")

    with pytest.raises(ValidationError):
        SemanticMatchRequest(query="FastAPI", alpha=1.5)

    with pytest.raises(ValidationError):
        SemanticMatchRequest(query="FastAPI", limit=0)

    item = SemanticMatchItem(
        rank=1,
        id=uuid.uuid4(),
        name="Alice",
        registration_number="20280001",
        program="BTech",
        branch="CSE",
        batch=2028,
        cgpa=9.1,
        composite_score=85.0,
        semantic_score=0.92,
        final_score=0.892,
        matched_terms=["fastapi"],
        evidence_snippets=["Project: API Gateway"],
    )
    resp = SemanticMatchResponse(
        query="FastAPI", alpha=0.6, total_evaluated=1, items=[item]
    )
    assert resp.items[0].rank == 1


@pytest.mark.asyncio
async def test_semantic_match_endpoint_ranks_verified_achievements_offline(
    client: AsyncClient,
):
    alice = _make_mock_student(
        name="Alice Verma",
        reg_no="20280001",
        composite_score=76.0,
        projects=[
            SimpleNamespace(
                title="Semantic RAG Search Engine",
                description="Built hybrid BM25 and FastAPI retrieval over Redis",
                tech_stack=["FastAPI", "Redis", "scikit-learn"],
                verification_status=VerificationStatus.VERIFIED.value,
            )
        ],
        certifications=[
            SimpleNamespace(
                title="AWS Solutions Architect",
                issuer="AWS",
                verification_status=VerificationStatus.VERIFIED.value,
            )
        ],
    )
    bob = _make_mock_student(
        name="Bob Nair",
        reg_no="20280002",
        composite_score=94.0,
        projects=[
            SimpleNamespace(
                title="Embedded Drone Controller",
                description="STM32 flight control loop in C",
                tech_stack=["C", "FreeRTOS"],
                verification_status=VerificationStatus.VERIFIED.value,
            ),
            # Unverified project must NEVER be matched or leaked as evidence
            SimpleNamespace(
                title="FastAPI Redis RAG Clone",
                description="Unverified claim",
                tech_stack=["FastAPI", "Redis"],
                verification_status=VerificationStatus.PENDING.value,
            ),
        ],
    )
    charlie = _make_mock_student(
        name="Charlie Rao",
        reg_no="20280003",
        composite_score=80.0,
        internships=[
            SimpleNamespace(
                role="Backend Intern",
                company="FastAPI Cloud Labs",
                verification_status=VerificationStatus.VERIFIED.value,
            )
        ],
        publications=[
            SimpleNamespace(
                title="Neural Information Retrieval with BM25",
                journal_or_conference="ACL",
                year=2025,
                verification_status=VerificationStatus.VERIFIED.value,
            )
        ],
    )

    fake_db = _FakeAsyncSession([bob, alice, charlie])

    async def _override_get_db():
        yield fake_db

    app.dependency_overrides[get_db] = _override_get_db
    try:
        res = await client.post(
            "/api/v1/leaderboard/semantic-match",
            json={
                "query": "FastAPI Redis BM25 retrieval",
                "branch": "CSE",
                "batch": 2028,
                "limit": 2,
                "alpha": 0.75,
            },
        )
    finally:
        app.dependency_overrides.pop(get_db, None)

    assert res.status_code == 200
    data = res.json()
    assert data["query"] == "FastAPI Redis BM25 retrieval"
    assert data["alpha"] == 0.75
    assert data["total_evaluated"] == 3
    assert len(data["items"]) == 2

    top_item = data["items"][0]
    assert top_item["rank"] == 1
    assert top_item["name"] == "Alice Verma"
    assert top_item["semantic_score"] > 0.5
    assert "fastapi" in top_item["matched_terms"]
    assert any("Semantic RAG Search Engine" in s for s in top_item["evidence_snippets"])

    # Ensure unverified project on Bob did not match
    returned_names = [item["name"] for item in data["items"]]
    assert returned_names == ["Alice Verma", "Charlie Rao"]

    # Ensure branch & batch filter clauses were attached to the SQL query
    assert len(fake_db.executed_statements) == 1
    compiled_sql = str(fake_db.executed_statements[0]).lower()
    assert "student_profiles.branch" in compiled_sql
    assert "student_profiles.batch" in compiled_sql


@pytest.mark.asyncio
async def test_semantic_match_endpoint_empty_results_and_alpha_zero(
    client: AsyncClient,
):
    # 1. Empty DB result
    empty_db = _FakeAsyncSession([])

    async def _override_empty():
        yield empty_db

    app.dependency_overrides[get_db] = _override_empty
    try:
        res_empty = await client.post(
            "/api/v1/leaderboard/semantic-match",
            json={"query": "PyTorch Transformers", "limit": 10},
        )
    finally:
        app.dependency_overrides.pop(get_db, None)

    assert res_empty.status_code == 200
    assert res_empty.json() == {
        "query": "PyTorch Transformers",
        "alpha": 0.6,
        "total_evaluated": 0,
        "items": [],
    }

    # 2. alpha=0.0 ranks purely by composite_score
    low_comp = _make_mock_student(
        name="Low Composite",
        reg_no="20280010",
        composite_score=55.0,
        projects=[
            SimpleNamespace(
                title="PyTorch Transformers Engine",
                description="NLP model",
                tech_stack=["PyTorch"],
                verification_status=VerificationStatus.VERIFIED.value,
            )
        ],
    )
    high_comp = _make_mock_student(
        name="High Composite",
        reg_no="20280011",
        composite_score=95.0,
        projects=[],
    )
    fake_db = _FakeAsyncSession([low_comp, high_comp])

    async def _override_pair():
        yield fake_db

    app.dependency_overrides[get_db] = _override_pair
    try:
        res_alpha_zero = await client.post(
            "/api/v1/leaderboard/semantic-match",
            json={"query": "PyTorch Transformers", "alpha": 0.0, "limit": 5},
        )
    finally:
        app.dependency_overrides.pop(get_db, None)

    assert res_alpha_zero.status_code == 200
    items = res_alpha_zero.json()["items"]
    assert items[0]["name"] == "High Composite"
    assert items[0]["final_score"] == pytest.approx(0.95, abs=1e-4)
    assert items[1]["name"] == "Low Composite"


@pytest.mark.asyncio
async def test_semantic_match_endpoint_rejects_invalid_payload(client: AsyncClient):
    res = await client.post(
        "/api/v1/leaderboard/semantic-match",
        json={"query": "   ", "alpha": 0.6},
    )
    assert res.status_code == 422
