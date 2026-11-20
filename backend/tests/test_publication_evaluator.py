from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.models.achievements import Publication
from app.models.user import StudentProfile
from app.services.evaluators.publication_evaluator import (
    PublicationEvaluator,
    extract_doi_string,
)


def test_extract_doi_string():
    assert (
        extract_doi_string("https://doi.org/10.1109/CVPR.2024.12345")
        == "10.1109/CVPR.2024.12345"
    )
    assert (
        extract_doi_string("doi: 10.1007/s10462-023-10654-x.")
        == "10.1007/s10462-023-10654-x"
    )
    assert extract_doi_string("https://example.com/not-a-doi") is None
    assert extract_doi_string("") is None


@pytest.mark.asyncio
async def test_publication_evaluator_standard():
    evaluator = PublicationEvaluator()
    pub = Publication(
        title="Attention Is All You Need",
        journal_or_conference="NeurIPS",
        year=2026,
        impact_factor=4.5,
    )
    profile = StudentProfile(name="Mock Student")

    result = await evaluator.evaluate(pub, profile)
    assert result.tier >= 1 and result.tier <= 3
    assert result.score_awarded >= 10.0 and result.score_awarded <= 40.0
    assert result.fraud_flag is False


@pytest.mark.asyncio
async def test_publication_evaluator_crossref_authorship_mismatch():
    evaluator = PublicationEvaluator()
    pub = Publication(
        title="Quantum Graph Neural Networks",
        journal_or_conference="IEEE Transactions on Neural Networks",
        doi_url="https://doi.org/10.1109/TNNLS.2024.123456",
        year=2026,
    )
    # Student profile name is NOT in author list
    profile = StudentProfile(name="Impostor Student")

    mock_crossref_res = MagicMock()
    mock_crossref_res.status_code = 200
    mock_crossref_res.json.return_value = {
        "message": {
            "title": ["Quantum Graph Neural Networks"],
            "container-title": ["IEEE Transactions on Neural Networks"],
            "publisher": "IEEE",
            "author": [
                {"given": "Jane", "family": "Goodall"},
                {"given": "Alan", "family": "Turing"},
            ],
        }
    }

    with patch(
        "httpx.AsyncClient.get", new_callable=AsyncMock, return_value=mock_crossref_res
    ):
        result = await evaluator.evaluate(pub, profile)
        assert result.fraud_flag is True
        assert result.score_awarded == 0.0
        assert "Authorship Mismatch" in result.justification
