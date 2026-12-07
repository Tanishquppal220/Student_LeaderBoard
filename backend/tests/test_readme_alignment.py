from app.services.nlp.readme_alignment import (
    ReadmeAlignmentResult,
    compute_readme_code_alignment,
)


def test_alignment_high_for_matching_readme_and_code():
    readme = (
        "# TaskFlow API\n"
        "A FastAPI service backed by PostgreSQL and Redis streams.\n"
        "Implements `TaskEvaluator` and `score_submission` with async workers."
    )
    samples = {
        "README.md": readme,
        "app/main.py": (
            "from fastapi import FastAPI\n"
            "import redis\n"
            "class TaskEvaluator:\n"
            '    """Evaluate student submissions asynchronously."""\n'
            "    async def score_submission(self, task_id: int) -> float:\n"
            "        return 10.0\n"
        ),
        "app/models.py": (
            "import psycopg2\n"
            "class TaskFlowRecord:\n"
            '    """PostgreSQL persistence model for TaskFlow."""\n'
            "    pass\n"
        ),
    }
    ast_signals = {
        "symbol_names": ["TaskEvaluator", "score_submission", "TaskFlowRecord"],
        "imported_libraries": ["fastapi", "redis", "psycopg2"],
        "docstrings": [
            "Evaluate student submissions asynchronously.",
            "PostgreSQL persistence model for TaskFlow.",
        ],
    }

    result = compute_readme_code_alignment(readme, samples, ast_signals)

    assert isinstance(result, ReadmeAlignmentResult)
    assert 0.4 <= result.alignment_score <= 1.0
    assert 0.5 <= result.bm25_score <= 1.0
    assert 0.15 <= result.tfidf_cosine <= 1.0
    assert "fastapi" in result.matched_terms
    assert "postgresql" in result.matched_terms
    assert "redis" in result.matched_terms
    assert "taskevaluator" in result.matched_terms


def test_alignment_low_for_buzzword_unbacked_readme():
    readme = (
        "# Enterprise Distributed AI Mesh\n"
        "Powered by Kubernetes, Kafka, PyTorch, GraphQL, and Solidity smart contracts."
    )
    samples = {
        "README.md": readme,
        "main.py": (
            "def add_numbers(a: int, b: int) -> int:\n"
            '    """Add two integers."""\n'
            "    return a + b\n"
        ),
    }
    ast_signals = {
        "symbol_names": ["add_numbers"],
        "imported_libraries": [],
        "docstrings": ["Add two integers."],
    }

    result = compute_readme_code_alignment(readme, samples, ast_signals)

    assert result.alignment_score < 0.15
    assert result.bm25_score == 0.0
    assert result.tfidf_cosine == 0.0
    assert result.matched_terms == []
    for unbacked in ("kubernetes", "kafka", "pytorch", "graphql", "solidity"):
        assert unbacked in result.unbacked_readme_terms


def test_alignment_handles_empty_readme_and_empty_code():
    res_empty_readme = compute_readme_code_alignment(
        "",
        {"main.py": "def run():\n    return 1\n"},
        {},
    )
    assert res_empty_readme.alignment_score == 0.0
    assert res_empty_readme.bm25_score == 0.0
    assert res_empty_readme.tfidf_cosine == 0.0
    assert res_empty_readme.matched_terms == []
    assert res_empty_readme.unbacked_readme_terms == []

    res_empty_code = compute_readme_code_alignment(
        "# Project\nUses FastAPI and Celery.",
        {"README.md": "# Project\nUses FastAPI and Celery."},
        None,
    )
    assert res_empty_code.alignment_score == 0.0
    assert res_empty_code.bm25_score == 0.0
    assert res_empty_code.tfidf_cosine == 0.0
    assert res_empty_code.matched_terms == []
    assert "fastapi" in res_empty_code.unbacked_readme_terms
    assert "celery" in res_empty_code.unbacked_readme_terms

    res_both_none = compute_readme_code_alignment(None, None, None)
    assert res_both_none.alignment_score == 0.0


def test_alignment_excludes_readme_file_from_code_corpus():
    readme = "# Ray Cluster\nUses Ray actors and Terraform modules."
    samples = {
        "README.md": readme,
        "docs/README.md": readme,
        "script.py": "print('hello world')\n",
    }

    result = compute_readme_code_alignment(readme, samples, {})

    assert result.matched_terms == []
    assert "ray" in result.unbacked_readme_terms
    assert "terraform" in result.unbacked_readme_terms
    assert result.alignment_score == 0.0


def test_alignment_uses_ast_symbols_and_docstrings():
    readme = "# FraudDetector\nRuns `verify_signature` using cryptography."
    samples = {"app.py": "x = 1\n"}
    ast_signals = {
        "symbol_names": ["FraudDetector", "verify_signature"],
        "imported_libraries": ["cryptography"],
        "docstrings": ["Detects fraudulent certificates via signature verification."],
    }

    result = compute_readme_code_alignment(readme, samples, ast_signals)

    assert result.alignment_score > 0.35
    assert "frauddetector" in result.matched_terms
    assert "cryptography" in result.matched_terms


def test_alignment_result_supports_dict_and_attribute_access():
    result = compute_readme_code_alignment(
        "FastAPI service",
        {"main.py": "from fastapi import FastAPI\napp = FastAPI()\n"},
        {"imported_libraries": ["fastapi"]},
    )
    as_dict = result.to_dict()
    assert result["alignment_score"] == result.alignment_score
    assert result.get("bm25_score") == result.bm25_score
    assert as_dict["tfidf_cosine"] == result.tfidf_cosine
