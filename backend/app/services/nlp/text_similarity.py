"""Text similarity, near-duplicate detection, and hybrid BM25+TF-IDF candidate ranking."""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

import numpy as np
from rank_bm25 import BM25Okapi
from scipy.sparse import hstack
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

_STOPWORDS: frozenset[str] = frozenset(
    {
        "a",
        "an",
        "and",
        "are",
        "as",
        "at",
        "be",
        "by",
        "for",
        "from",
        "has",
        "have",
        "in",
        "is",
        "it",
        "of",
        "on",
        "or",
        "that",
        "the",
        "to",
        "using",
        "via",
        "was",
        "were",
        "with",
    }
)

_TOKEN_PATTERN = re.compile(r"[a-z0-9][a-z0-9+#._-]*")
_SEGMENT_SPLIT_PATTERN = re.compile(r"(?:\r?\n|;|\.(?:\s+|$))+")


def normalize_text(text: Optional[str]) -> str:
    """Lowercase and collapse whitespace for consistent similarity comparison."""
    if not text:
        return ""
    return re.sub(r"\s+", " ", str(text).strip().lower())


def _clean_punctuation(text: Optional[str]) -> str:
    """Replace punctuation separators (e.g. hyphens, commas) with spaces."""
    normalized = normalize_text(text)
    if not normalized:
        return ""
    cleaned = re.sub(r"[^\w\s+#]", " ", normalized)
    return re.sub(r"\s+", " ", cleaned).strip()


def tokenize(text: Optional[str], remove_stopwords: bool = True) -> List[str]:
    """Tokenize text while preserving technical identifiers like next.js or c++."""
    normalized = normalize_text(text)
    if not normalized:
        return []
    tokens: List[str] = []
    for raw in _TOKEN_PATTERN.findall(normalized):
        cleaned = raw.rstrip("._-")
        if not cleaned:
            continue
        if remove_stopwords and cleaned in _STOPWORDS:
            continue
        tokens.append(cleaned)
    return tokens


def char_ngrams(text: Optional[str], n: int = 3) -> Set[str]:
    """Generate character n-grams over punctuation-cleaned lowercase text."""
    normalized = _clean_punctuation(text)
    if not normalized:
        return set()
    if len(normalized) < n:
        return {normalized}
    return {normalized[i : i + n] for i in range(len(normalized) - n + 1)}


def compute_jaccard_3gram(text_a: Optional[str], text_b: Optional[str]) -> float:
    """Compute character 3-gram Jaccard similarity in [0.0, 1.0]."""
    grams_a = char_ngrams(text_a, n=3)
    grams_b = char_ngrams(text_b, n=3)
    if not grams_a or not grams_b:
        return 0.0
    union_size = len(grams_a | grams_b)
    if union_size == 0:
        return 0.0
    return float(len(grams_a & grams_b) / union_size)


def compute_tfidf_cosine_scores(
    query_text: str,
    corpus_texts: Sequence[str],
    word_weight: float = 0.65,
    char_weight: float = 0.35,
) -> List[float]:
    """Compute blended word + char_wb TF-IDF cosine similarity for query vs corpus."""
    if not corpus_texts:
        return []
    norm_query = normalize_text(query_text)
    norm_docs = [normalize_text(doc) for doc in corpus_texts]
    if not norm_query or not any(norm_docs):
        return [0.0] * len(corpus_texts)

    all_docs = [norm_query, *norm_docs]
    blocks = []
    weights = []

    try:
        word_vec = TfidfVectorizer(
            analyzer="word",
            ngram_range=(1, 2),
            lowercase=True,
            sublinear_tf=True,
            token_pattern=r"(?u)\b[a-zA-Z0-9][a-zA-Z0-9+#._-]*\b",
        )
        word_mat = word_vec.fit_transform(all_docs)
        if word_mat.shape[1] > 0:
            blocks.append(word_mat * float(np.sqrt(word_weight)))
            weights.append(word_weight)
    except ValueError:
        pass

    try:
        char_vec = TfidfVectorizer(
            analyzer="char_wb",
            ngram_range=(3, 5),
            lowercase=True,
            sublinear_tf=True,
        )
        char_mat = char_vec.fit_transform(all_docs)
        if char_mat.shape[1] > 0:
            blocks.append(char_mat * float(np.sqrt(char_weight)))
            weights.append(char_weight)
    except ValueError:
        pass

    if not blocks:
        return [0.0] * len(corpus_texts)

    if len(blocks) == 1:
        # Re-normalize single active block back to unit scale
        scale = 1.0 / float(np.sqrt(weights[0])) if weights[0] > 0 else 1.0
        combined_mat = blocks[0] * scale
    else:
        combined_mat = hstack(blocks).tocsr()

    sims = cosine_similarity(combined_mat[0:1], combined_mat[1:])[0]
    return [float(max(0.0, min(1.0, val))) for val in sims]


def _compute_bm25_normalized_scores(
    query_tokens: List[str],
    doc_token_lists: List[List[str]],
) -> List[float]:
    """Compute BM25Okapi scores normalized to [0.0, 1.0] with small-corpus guard."""
    if not query_tokens or not doc_token_lists:
        return [0.0] * len(doc_token_lists)
    if not any(doc_token_lists):
        return [0.0] * len(doc_token_lists)

    bm25 = BM25Okapi(doc_token_lists)
    raw_scores = [float(s) for s in bm25.get_scores(query_tokens)]
    max_raw = max(raw_scores) if raw_scores else 0.0

    if max_raw > 0.0:
        return [max(0.0, score) / max_raw for score in raw_scores]

    # Small corpora (N <= 2) or ubiquitous terms can yield non-positive ATIRE IDF;
    # fall back to saturated TF overlap so exact keyword matches still rank positively.
    doc_lens = [len(tokens) for tokens in doc_token_lists]
    non_empty_lens = [dl for dl in doc_lens if dl > 0]
    avg_dl = (sum(non_empty_lens) / len(non_empty_lens)) if non_empty_lens else 1.0
    k1 = 1.5
    b = 0.75
    fallback_scores: List[float] = []
    for tokens, dl in zip(doc_token_lists, doc_lens):
        if not tokens:
            fallback_scores.append(0.0)
            continue
        score = 0.0
        for qt in set(query_tokens):
            tf = tokens.count(qt)
            if tf > 0:
                denom = tf + k1 * (1.0 - b + b * (dl / avg_dl))
                score += (tf * (k1 + 1.0)) / denom
        fallback_scores.append(score)

    max_fb = max(fallback_scores) if fallback_scores else 0.0
    if max_fb <= 0.0:
        return [0.0] * len(doc_token_lists)
    return [score / max_fb for score in fallback_scores]


def _extract_corpus_id_and_text(item: Any, index: int) -> Tuple[Any, str]:
    """Extract identifier and text payload from dict, tuple, or object corpus item."""
    if isinstance(item, tuple) and len(item) >= 2:
        return item[0], str(item[1] or "")
    if isinstance(item, dict):
        item_id = item.get("id", index)
        text = item.get("text")
        if not text:
            parts = [
                str(item.get(k)).strip()
                for k in ("title", "description", "content")
                if item.get(k)
            ]
            text = " ".join(parts)
        return item_id, str(text or "")
    item_id = getattr(item, "id", index)
    text = getattr(item, "text", None)
    if not text:
        parts = [
            str(getattr(item, k)).strip()
            for k in ("title", "description", "content")
            if getattr(item, k, None)
        ]
        text = " ".join(parts)
    return item_id, str(text or "")


def _compute_pairwise_tfidf_cosine(query_text: str, item_text: str) -> float:
    """Compute pairwise word+char TF-IDF cosine similarity for near-duplicate checks."""
    q_clean = _clean_punctuation(query_text)
    d_clean = _clean_punctuation(item_text)
    if not q_clean or not d_clean:
        return 0.0

    word_cos: Optional[float] = None
    for stop_words in ("english", None):
        try:
            word_vec = TfidfVectorizer(
                analyzer="word",
                ngram_range=(1, 2),
                lowercase=True,
                stop_words=stop_words,
            )
            word_mat = word_vec.fit_transform([q_clean, d_clean])
            if word_mat.shape[1] > 0:
                word_cos = float(cosine_similarity(word_mat[0:1], word_mat[1:2])[0][0])
                break
        except ValueError:
            continue

    char_cos: Optional[float] = None
    try:
        char_vec = TfidfVectorizer(
            analyzer="char_wb",
            ngram_range=(3, 5),
            lowercase=True,
        )
        char_mat = char_vec.fit_transform([q_clean, d_clean])
        if char_mat.shape[1] > 0:
            char_cos = float(cosine_similarity(char_mat[0:1], char_mat[1:2])[0][0])
    except ValueError:
        pass

    if word_cos is not None and char_cos is not None:
        return max(0.0, min(1.0, 0.5 * word_cos + 0.5 * char_cos))
    if word_cos is not None:
        return max(0.0, min(1.0, word_cos))
    if char_cos is not None:
        return max(0.0, min(1.0, char_cos))
    return 0.0


def find_near_duplicates(
    query_text: str,
    corpus_items: Sequence[Any],
    threshold: float = 0.75,
) -> List[Dict[str, Any]]:
    """
    Detect near-duplicate texts in a corpus for plagiarism / duplicate flagging.

    Combines word+char TF-IDF cosine similarity with character 3-gram Jaccard
    similarity and returns matches meeting ``threshold`` sorted descending.
    """
    if not normalize_text(query_text) or not corpus_items:
        return []

    extracted = [
        _extract_corpus_id_and_text(item, idx) for idx, item in enumerate(corpus_items)
    ]
    query_tokens = tokenize(query_text)

    matches: List[Dict[str, Any]] = []
    for item_id, item_text in extracted:
        if not _clean_punctuation(item_text):
            continue
        tfidf_cos = _compute_pairwise_tfidf_cosine(query_text, item_text)
        jaccard = compute_jaccard_3gram(query_text, item_text)
        combined = 0.7 * tfidf_cos + 0.3 * jaccard
        if combined < threshold:
            continue

        item_token_set = set(tokenize(item_text))
        matched_terms = list(
            dict.fromkeys(tok for tok in query_tokens if tok in item_token_set)
        )
        matches.append(
            {
                "id": item_id,
                "tfidf_cosine": round(float(tfidf_cos), 4),
                "jaccard_3gram": round(float(jaccard), 4),
                "combined_score": round(float(combined), 4),
                "matched_terms": matched_terms,
            }
        )

    matches.sort(
        key=lambda m: (m["combined_score"], m["tfidf_cosine"], str(m["id"])),
        reverse=True,
    )
    return matches


def _extract_candidate_fields(
    candidate: Any, index: int
) -> Tuple[Dict[str, Any], str, List[str], float]:
    """Normalize a candidate dict or object into metadata, full text, snippets, and score."""
    if isinstance(candidate, dict):
        base = dict(candidate)
        raw_evidence = (
            candidate.get("evidence_texts")
            or candidate.get("snippets")
            or candidate.get("documents")
            or []
        )
        evidence_list = [str(s).strip() for s in raw_evidence if str(s).strip()]
        text = str(candidate.get("text") or "").strip()
        if not text and evidence_list:
            text = " ".join(evidence_list)
        if not evidence_list and text:
            evidence_list = [
                seg.strip()
                for seg in _SEGMENT_SPLIT_PATTERN.split(text)
                if seg.strip()
            ]
        composite = float(candidate.get("composite_score", 0.0) or 0.0)
        base.setdefault("id", index)
        return base, text, evidence_list, composite

    cand_id = getattr(candidate, "id", index)
    composite = float(getattr(candidate, "composite_score", 0.0) or 0.0)
    raw_evidence = getattr(candidate, "evidence_texts", None) or []
    evidence_list = [str(s).strip() for s in raw_evidence if str(s).strip()]
    text = str(getattr(candidate, "text", "") or "").strip()
    if not text and evidence_list:
        text = " ".join(evidence_list)
    if not evidence_list and text:
        evidence_list = [
            seg.strip() for seg in _SEGMENT_SPLIT_PATTERN.split(text) if seg.strip()
        ]
    base = {"id": cand_id, "composite_score": composite}
    return base, text, evidence_list, composite


def _select_evidence_snippets(
    query_tokens: List[str],
    evidence_list: List[str],
    max_snippets: int = 4,
) -> List[str]:
    """Select top evidence segments containing matched query terms."""
    if not query_tokens or not evidence_list:
        return []
    query_set = set(query_tokens)
    scored: List[Tuple[int, int, str]] = []
    seen = set()
    for idx, snippet in enumerate(evidence_list):
        if snippet in seen:
            continue
        seen.add(snippet)
        snippet_tokens = set(tokenize(snippet))
        overlap = len(query_set & snippet_tokens)
        if overlap > 0:
            scored.append((overlap, -idx, snippet))

    scored.sort(reverse=True)
    return [snippet for _, _, snippet in scored[:max_snippets]]


def rank_candidates_hybrid(
    query_text: str,
    candidates: Sequence[Any],
    alpha: float = 0.6,
) -> List[Dict[str, Any]]:
    """
    Rank candidates by blending hybrid BM25 + TF-IDF cosine relevance with composite_score.

    ``final_score = alpha * semantic_score + (1 - alpha) * (composite_score / 100.0)``
    """
    if not candidates:
        return []

    clamped_alpha = max(0.0, min(1.0, float(alpha)))
    extracted = [
        _extract_candidate_fields(cand, idx) for idx, cand in enumerate(candidates)
    ]

    candidate_texts = [text for _, text, _, _ in extracted]
    query_tokens = tokenize(query_text)

    if not query_tokens and not normalize_text(query_text):
        tfidf_scores = [0.0] * len(extracted)
        bm25_scores = [0.0] * len(extracted)
    else:
        tfidf_scores = compute_tfidf_cosine_scores(query_text, candidate_texts)
        doc_token_lists = [tokenize(text) for text in candidate_texts]
        bm25_scores = _compute_bm25_normalized_scores(query_tokens, doc_token_lists)

    ranked: List[Dict[str, Any]] = []
    for (base, text, evidence_list, composite), tfidf_cos, bm25_norm in zip(
        extracted, tfidf_scores, bm25_scores
    ):
        if not normalize_text(text) or not normalize_text(query_text):
            semantic_score = 0.0
        else:
            semantic_score = max(
                0.0, min(1.0, 0.5 * float(bm25_norm) + 0.5 * float(tfidf_cos))
            )

        norm_composite = max(0.0, min(100.0, composite)) / 100.0
        final_score = (
            clamped_alpha * semantic_score + (1.0 - clamped_alpha) * norm_composite
        )

        cand_token_set = set(tokenize(text))
        matched_terms = list(
            dict.fromkeys(tok for tok in query_tokens if tok in cand_token_set)
        )
        evidence_snippets = _select_evidence_snippets(query_tokens, evidence_list)

        result_item = dict(base)
        result_item.update(
            {
                "semantic_score": round(float(semantic_score), 4),
                "final_score": round(float(final_score), 4),
                "matched_terms": matched_terms,
                "evidence_snippets": evidence_snippets,
            }
        )
        ranked.append(result_item)

    ranked.sort(
        key=lambda item: (
            item["final_score"],
            item["semantic_score"],
            float(item.get("composite_score", 0.0) or 0.0),
        ),
        reverse=True,
    )
    return ranked
