"""Semantic and lexical alignment scoring between README documentation and source code."""

import math
import os
import re
from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Mapping, Optional, Set, Tuple

import numpy as np
from rank_bm25 import BM25Okapi
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

_URL_RE = re.compile(r"https?://[^\s)\]>\"']+")
_MARKDOWN_LINK_TARGET_RE = re.compile(r"\[([^\]]+)\]\([^)]+\)")
_TOKEN_RE = re.compile(r"[a-zA-Z][a-zA-Z0-9_+-]{1,}")
_CAMEL_BOUNDARY_RE = re.compile(r"([a-z0-9])([A-Z])")
_ACRONYM_BOUNDARY_RE = re.compile(r"([A-Z]+)([A-Z][a-z])")

_STOPWORDS: Set[str] = {
    "about",
    "above",
    "after",
    "all",
    "also",
    "and",
    "any",
    "app",
    "application",
    "are",
    "available",
    "based",
    "because",
    "been",
    "before",
    "below",
    "between",
    "both",
    "build",
    "built",
    "but",
    "can",
    "class",
    "code",
    "com",
    "create",
    "created",
    "data",
    "def",
    "default",
    "description",
    "docs",
    "documentation",
    "does",
    "each",
    "else",
    "ensure",
    "every",
    "example",
    "examples",
    "false",
    "features",
    "file",
    "files",
    "following",
    "for",
    "from",
    "function",
    "get",
    "getting",
    "github",
    "good",
    "had",
    "has",
    "have",
    "here",
    "how",
    "http",
    "https",
    "import",
    "include",
    "includes",
    "including",
    "info",
    "init",
    "install",
    "installation",
    "into",
    "its",
    "js",
    "json",
    "just",
    "license",
    "like",
    "local",
    "main",
    "make",
    "may",
    "mit",
    "more",
    "most",
    "need",
    "new",
    "none",
    "not",
    "note",
    "now",
    "one",
    "only",
    "onto",
    "open",
    "other",
    "our",
    "out",
    "over",
    "overview",
    "please",
    "project",
    "provides",
    "py",
    "python",
    "readme",
    "repo",
    "repository",
    "requirements",
    "return",
    "run",
    "running",
    "see",
    "self",
    "set",
    "setup",
    "should",
    "simple",
    "some",
    "src",
    "start",
    "started",
    "step",
    "steps",
    "such",
    "support",
    "supported",
    "supports",
    "system",
    "than",
    "that",
    "the",
    "their",
    "them",
    "then",
    "there",
    "these",
    "they",
    "this",
    "those",
    "three",
    "through",
    "todo",
    "true",
    "two",
    "txt",
    "under",
    "usage",
    "use",
    "used",
    "user",
    "users",
    "uses",
    "using",
    "utils",
    "value",
    "values",
    "very",
    "was",
    "way",
    "well",
    "were",
    "what",
    "when",
    "where",
    "which",
    "while",
    "who",
    "why",
    "will",
    "with",
    "without",
    "would",
    "yaml",
    "yml",
    "you",
    "your",
}


@dataclass
class ReadmeAlignmentResult:
    """Structured alignment report comparing README claims against inspected code and AST signals."""

    alignment_score: float = 0.0
    bm25_score: float = 0.0
    tfidf_cosine: float = 0.0
    matched_terms: List[str] = field(default_factory=list)
    unbacked_readme_terms: List[str] = field(default_factory=list)
    readme_term_count: int = 0
    code_term_count: int = 0

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    def __getitem__(self, key: str) -> Any:
        return getattr(self, key)

    def get(self, key: str, default: Any = None) -> Any:
        return getattr(self, key, default)


def _is_readme_path(path: str) -> bool:
    basename = os.path.basename(path.replace("\\", "/")).lower()
    return basename.startswith("readme")


def _clean_text(text: str) -> str:
    cleaned = _MARKDOWN_LINK_TARGET_RE.sub(r"\1", text)
    cleaned = _URL_RE.sub(" ", cleaned)
    return cleaned


def _split_identifier(raw: str) -> List[str]:
    """Split snake_case, kebab-case, and camelCase identifiers into lowercase sub-tokens."""
    step1 = _ACRONYM_BOUNDARY_RE.sub(r"\1 \2", raw)
    step2 = _CAMEL_BOUNDARY_RE.sub(r"\1 \2", step1)
    parts = re.split(r"[_\-+/.\s]+", step2.lower())
    return [p for p in parts if len(p) >= 2 and p not in _STOPWORDS and not p.isdigit()]


def _tokenize_for_indexing(text: str) -> List[str]:
    """
    Code-aware tokenizer producing both normalized compound identifiers and
    split snake_case / camelCase sub-tokens for BM25 and TF-IDF indexing.
    """
    if not text or not isinstance(text, str):
        return []
    cleaned = _clean_text(text)
    tokens: List[str] = []
    for match in _TOKEN_RE.finditer(cleaned):
        raw = match.group(0)
        compact = re.sub(r"[_\-+.]+", "", raw.lower())
        if len(compact) >= 2 and compact not in _STOPWORDS and not compact.isdigit():
            tokens.append(compact)
        sub_tokens = _split_identifier(raw)
        for sub in sub_tokens:
            if sub != compact:
                tokens.append(sub)
    return tokens


def _extract_readme_terms(readme_text: str) -> Tuple[List[str], Dict[str, List[str]]]:
    """
    Extract ordered unique README terms alongside their split sub-tokens so
    identifiers like `ProjectEvaluator` or `task_manager` match cleanly without
    duplicating fragments in `unbacked_readme_terms`.
    """
    if not readme_text or not isinstance(readme_text, str):
        return [], {}

    cleaned = _clean_text(readme_text)
    ordered_terms: List[str] = []
    seen: Set[str] = set()
    subtoken_map: Dict[str, List[str]] = {}

    for match in _TOKEN_RE.finditer(cleaned):
        raw = match.group(0)
        # Split explicit separators like snake_case / kebab-case in prose/code blocks
        segments = [seg for seg in re.split(r"[_\-+]+", raw) if seg]
        for seg in segments:
            norm = seg.lower()
            if len(norm) < 2 or norm in _STOPWORDS or norm.isdigit():
                continue
            if norm not in seen:
                seen.add(norm)
                ordered_terms.append(norm)
                subs = _split_identifier(seg)
                subtoken_map[norm] = subs if subs else [norm]

    return ordered_terms, subtoken_map


def _build_ast_tokens(ast_signals: Optional[Mapping[str, Any]]) -> List[str]:
    if not ast_signals or not isinstance(ast_signals, Mapping):
        return []

    parts: List[str] = []
    for key in ("symbol_names", "imported_libraries", "docstrings"):
        vals = ast_signals.get(key)
        if isinstance(vals, (list, tuple)):
            parts.extend(str(v) for v in vals if v)
    return _tokenize_for_indexing(" ".join(parts))


def _compute_bm25_alignment(
    readme_tokens: List[str],
    corpus_docs: List[List[str]],
) -> float:
    """
    Compute normalized BM25 alignment in [0.0, 1.0] using rank_bm25.BM25Okapi.
    Applies positive Lucene-style IDF smoothing for terms occurring in >= half
    of a small sampled-file corpus so genuine shared terms stay positive.
    """
    if not readme_tokens or not corpus_docs:
        return 0.0

    bm25 = BM25Okapi(corpus_docs)
    for word, idf_val in list(bm25.idf.items()):
        if idf_val <= 0:
            df = sum(1 for doc_f in bm25.doc_freqs if word in doc_f)
            bm25.idf[word] = math.log(
                1.0 + (bm25.corpus_size - df + 0.5) / (df + 0.5)
            )

    # Ensure full-query scoring runs cleanly
    _ = bm25.get_scores(readme_tokens)

    positive_idfs = [v for v in bm25.idf.values() if v > 0]
    fallback_idf = (
        float(np.mean(positive_idfs))
        if positive_idfs
        else math.log(1.0 + (bm25.corpus_size + 0.5) / 0.5)
    )

    unique_query_terms = list(dict.fromkeys(readme_tokens))
    achieved_total = 0.0
    ideal_total = 0.0

    for term in unique_query_terms:
        if term in bm25.idf:
            ideal_q = bm25.idf[term]
            best_score = float(np.max(bm25.get_scores([term])))
            achieved_total += min(ideal_q, max(0.0, best_score))
            ideal_total += ideal_q
        else:
            ideal_total += fallback_idf

    if ideal_total <= 0.0:
        return 0.0
    return round(max(0.0, min(1.0, achieved_total / ideal_total)), 4)


def _compute_tfidf_cosine(
    readme_tokens: List[str],
    code_tokens: List[str],
) -> float:
    """Compute TF-IDF cosine similarity (1-2 word n-grams) between README and code tokens."""
    if not readme_tokens or not code_tokens:
        return 0.0

    readme_doc = " ".join(readme_tokens)
    code_doc = " ".join(code_tokens)
    try:
        vectorizer = TfidfVectorizer(
            lowercase=True,
            token_pattern=r"(?u)\b[a-zA-Z0-9]{2,}\b",
            ngram_range=(1, 2),
            max_features=5000,
        )
        matrix = vectorizer.fit_transform([readme_doc, code_doc])
        sim = float(cosine_similarity(matrix[0:1], matrix[1:2])[0][0])
    except ValueError:
        return 0.0
    return round(max(0.0, min(1.0, sim)), 4)


def compute_readme_code_alignment(
    readme_text: Optional[str],
    sampled_files: Optional[Mapping[str, str]],
    ast_signals: Optional[Mapping[str, Any]] = None,
    max_terms: int = 30,
) -> ReadmeAlignmentResult:
    """
    Score lexical and semantic alignment between README documentation and
    sampled source files + AST-extracted symbols/docstrings using BM25Okapi
    and TF-IDF cosine similarity.
    """
    readme_str = readme_text.strip() if isinstance(readme_text, str) else ""
    readme_terms, subtoken_map = _extract_readme_terms(readme_str)
    readme_tokens = _tokenize_for_indexing(readme_str)

    corpus_docs: List[List[str]] = []
    combined_code_tokens: List[str] = []

    for path, content in (sampled_files or {}).items():
        if not isinstance(path, str) or not isinstance(content, str):
            continue
        if _is_readme_path(path):
            continue
        doc_tokens = _tokenize_for_indexing(f"{path} {content}")
        if doc_tokens:
            corpus_docs.append(doc_tokens)
            combined_code_tokens.extend(doc_tokens)

    ast_tokens = _build_ast_tokens(ast_signals)
    if ast_tokens:
        corpus_docs.append(ast_tokens)
        combined_code_tokens.extend(ast_tokens)

    code_token_set = set(combined_code_tokens)

    if not readme_tokens or not combined_code_tokens:
        return ReadmeAlignmentResult(
            alignment_score=0.0,
            bm25_score=0.0,
            tfidf_cosine=0.0,
            matched_terms=[],
            unbacked_readme_terms=readme_terms[:max_terms] if not combined_code_tokens else [],
            readme_term_count=len(readme_terms),
            code_term_count=len(code_token_set),
        )

    matched_terms: List[str] = []
    unbacked_terms: List[str] = []
    for term in readme_terms:
        subs = subtoken_map.get(term, [term])
        if term in code_token_set or (subs and all(sub in code_token_set for sub in subs)):
            matched_terms.append(term)
        else:
            unbacked_terms.append(term)

    bm25_score = _compute_bm25_alignment(readme_tokens, corpus_docs)
    tfidf_cosine = _compute_tfidf_cosine(readme_tokens, combined_code_tokens)
    term_coverage = len(matched_terms) / len(readme_terms) if readme_terms else 0.0

    # Blend BM25 lexical saturation, TF-IDF cosine similarity, and README term coverage
    alignment_score = round(
        max(
            0.0,
            min(
                1.0,
                0.45 * bm25_score + 0.35 * tfidf_cosine + 0.20 * term_coverage,
            ),
        ),
        4,
    )

    return ReadmeAlignmentResult(
        alignment_score=alignment_score,
        bm25_score=bm25_score,
        tfidf_cosine=tfidf_cosine,
        matched_terms=matched_terms[:max_terms],
        unbacked_readme_terms=unbacked_terms[:max_terms],
        readme_term_count=len(readme_terms),
        code_term_count=len(code_token_set),
    )
