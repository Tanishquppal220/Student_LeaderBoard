from types import SimpleNamespace

import pytest

from app.services.nlp.text_similarity import (
    compute_jaccard_3gram,
    compute_tfidf_cosine_scores,
    find_near_duplicates,
    rank_candidates_hybrid,
    tokenize,
)


def test_tokenize_preserves_tech_tokens_and_filters_stopwords():
    tokens = tokenize("Built a RAG pipeline with FastAPI, Next.js, C++, and scikit-learn.")
    assert "rag" in tokens
    assert "fastapi" in tokens
    assert "next.js" in tokens
    assert "c++" in tokens
    assert "scikit-learn" in tokens
    assert "with" not in tokens
    assert "and" not in tokens


def test_find_near_duplicates_detects_exact_and_near_matches():
    query = "AI-powered Student Leaderboard using FastAPI, Redis, and PostgreSQL"
    corpus = [
        {
            "id": "exact",
            "text": "AI-powered Student Leaderboard using FastAPI, Redis, and PostgreSQL",
        },
        {
            "id": "near",
            "text": "AI powered Student Leaderboard with FastAPI, Redis and PostgreSQL",
        },
        {
            "id": "unrelated",
            "text": "Autonomous quadcopter flight controller using ROS2 and PX4 firmware",
        },
    ]

    matches = find_near_duplicates(query, corpus, threshold=0.75)
    match_ids = [m["id"] for m in matches]

    assert match_ids == ["exact", "near"]
    assert matches[0]["tfidf_cosine"] == 1.0
    assert matches[0]["jaccard_3gram"] == 1.0
    assert matches[0]["combined_score"] == 1.0
    assert matches[1]["combined_score"] >= 0.75
    assert "fastapi" in matches[1]["matched_terms"]
    assert "redis" in matches[1]["matched_terms"]
    assert "unrelated" not in match_ids


def test_find_near_duplicates_threshold_and_input_formats():
    query = "Distributed rate limiter in Go and Redis"
    corpus = [
        ("tuple-item", "Distributed rate limiter with Go & Redis"),
        SimpleNamespace(
            id="obj-item",
            title="Distributed Rate Limiter",
            description="Built in Go using Redis token bucket",
        ),
        {"id": "empty-item", "text": "   "},
    ]

    strict_matches = find_near_duplicates(query, corpus, threshold=0.99)
    assert strict_matches == []

    lenient_matches = find_near_duplicates(query, corpus, threshold=0.45)
    assert [m["id"] for m in lenient_matches][0] == "tuple-item"
    assert len(lenient_matches) == 2


def test_find_near_duplicates_handles_empty_or_punctuation_inputs():
    assert find_near_duplicates("", [{"id": "1", "text": "FastAPI"}]) == []
    assert find_near_duplicates("   ", [{"id": "1", "text": "FastAPI"}]) == []
    assert find_near_duplicates("FastAPI", []) == []
    assert find_near_duplicates("!!!", [{"id": "1", "text": "---"}]) == []
    assert compute_jaccard_3gram("", "abc") == 0.0
    assert compute_tfidf_cosine_scores("FastAPI", []) == []


def test_rank_candidates_hybrid_blends_semantic_and_composite():
    query = "FastAPI Redis distributed RAG pipeline"
    candidates = [
        {
            "id": "high-composite-unrelated",
            "name": "Bob",
            "composite_score": 96.0,
            "evidence_texts": [
                "Project: Mobile Fitness Tracker | Built in Flutter and Firebase",
                "Certification: AWS Cloud Practitioner (AWS)",
            ],
        },
        {
            "id": "relevant-mid-composite",
            "name": "Alice",
            "composite_score": 78.0,
            "evidence_texts": [
                "Project: Distributed RAG Pipeline | Built with FastAPI and Redis",
                "Certification: Deep Learning Specialization (Coursera)",
            ],
        },
        {
            "id": "partial-match",
            "name": "Charlie",
            "composite_score": 82.0,
            "evidence_texts": [
                "Project: URL Shortener | Built with FastAPI and SQLite",
            ],
        },
    ]

    ranked_hybrid = rank_candidates_hybrid(query, candidates, alpha=0.6)
    assert len(ranked_hybrid) == 3
    assert ranked_hybrid[0]["id"] == "relevant-mid-composite"
    assert ranked_hybrid[0]["semantic_score"] > ranked_hybrid[2]["semantic_score"]
    assert ranked_hybrid[0]["semantic_score"] > ranked_hybrid[1]["semantic_score"]
    assert set(["fastapi", "redis", "distributed", "rag", "pipeline"]).issubset(
        set(ranked_hybrid[0]["matched_terms"])
    )
    assert ranked_hybrid[0]["evidence_snippets"] == [
        "Project: Distributed RAG Pipeline | Built with FastAPI and Redis"
    ]

    # Verify exact blending behavior for alpha=0.0 (pure composite) and alpha=1.0 (pure semantic)
    ranked_pure_composite = rank_candidates_hybrid(query, candidates, alpha=0.0)
    assert ranked_pure_composite[0]["id"] == "high-composite-unrelated"
    assert ranked_pure_composite[0]["final_score"] == pytest.approx(0.96, abs=1e-4)

    ranked_pure_semantic = rank_candidates_hybrid(query, candidates, alpha=1.0)
    assert ranked_pure_semantic[0]["id"] == "relevant-mid-composite"
    assert (
        ranked_pure_semantic[0]["final_score"]
        == ranked_pure_semantic[0]["semantic_score"]
    )


def test_rank_candidates_hybrid_small_corpus_bm25_guards():
    # Single-candidate corpus (BM25Okapi ATIRE IDF would be negative without guard)
    single = [
        {"id": "solo", "text": "PyTorch Transformer NLP search", "composite_score": 50.0}
    ]
    res_single = rank_candidates_hybrid("PyTorch NLP", single, alpha=0.8)
    assert len(res_single) == 1
    assert res_single[0]["semantic_score"] > 0.5
    assert res_single[0]["matched_terms"] == ["pytorch", "nlp"]

    # Two-candidate corpus (BM25Okapi ATIRE IDF is 0.0 when df=1, N=2 without guard)
    pair = [
        {"id": "match", "text": "PyTorch Transformer NLP", "composite_score": 60.0},
        {"id": "miss", "text": "Embedded C STM32 firmware", "composite_score": 60.0},
    ]
    res_pair = rank_candidates_hybrid("PyTorch NLP", pair, alpha=0.6)
    assert res_pair[0]["id"] == "match"
    assert res_pair[0]["semantic_score"] > res_pair[1]["semantic_score"]
    assert res_pair[1]["matched_terms"] == []
    assert res_pair[1]["evidence_snippets"] == []


def test_rank_candidates_hybrid_handles_empty_inputs():
    assert rank_candidates_hybrid("FastAPI", []) == []

    candidates = [
        {"id": "a", "text": "", "composite_score": 90.0},
        {"id": "b", "text": "FastAPI backend", "composite_score": 40.0},
    ]
    ranked_empty_query = rank_candidates_hybrid("   ", candidates, alpha=0.6)
    assert ranked_empty_query[0]["id"] == "a"
    assert ranked_empty_query[0]["semantic_score"] == 0.0
    assert ranked_empty_query[0]["final_score"] == pytest.approx(0.36, abs=1e-4)
