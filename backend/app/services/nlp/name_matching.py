"""Fuzzy, OCR-tolerant, and phonetic name matching utilities."""

from __future__ import annotations

import itertools
import re
import unicodedata
from dataclasses import asdict, dataclass
from typing import Any, Dict, List, Optional, Tuple

from rapidfuzz import distance, fuzz

_HONORIFICS = frozenset(
    {
        "mr",
        "mrs",
        "ms",
        "miss",
        "dr",
        "prof",
        "shri",
        "smt",
        "km",
        "kumari",
        "er",
        "sir",
        "madam",
    }
)

_PLACEHOLDER_NAMES = frozenset(
    {
        "",
        "na",
        "n/a",
        "none",
        "null",
        "nil",
        "unknown",
        "unnamed",
        "anonymous",
        "anon",
        "not available",
        "not specified",
        "unspecified",
        "redacted",
        "tbd",
        "pending",
        "recipient",
        "student name",
        "your name",
        "full name",
        "name",
    }
)

_OCR_DIGITS = ("0", "1", "5")
_MAX_ONE_AMBIGUITIES = 4

_DIGRAPH_PHONETIC_RULES: Tuple[Tuple[str, str], ...] = (
    ("ksh", "x"),
    ("chh", "ch"),
    ("ph", "f"),
    ("sh", "s"),
    ("th", "t"),
    ("dh", "d"),
    ("bh", "b"),
    ("gh", "g"),
    ("kh", "k"),
    ("jh", "j"),
)

_VOWEL_PHONETIC_RULES: Tuple[Tuple[str, str], ...] = (
    ("aa", "a"),
    ("ee", "i"),
    ("ea", "i"),
    ("ie", "i"),
    ("oo", "u"),
    ("ou", "u"),
    ("uu", "u"),
    ("ai", "e"),
    ("ay", "e"),
    ("ei", "e"),
    ("au", "o"),
    ("o", "u"),
)


@dataclass(frozen=True)
class NameMatchDetails:
    """Detailed breakdown of name similarity scoring."""

    score: float
    token_set_score: float
    token_sort_score: float
    jaro_winkler_score: float
    lexical_score: float
    phonetic_score: float
    consonant_skeleton_score: float
    ocr_normalized: bool
    matched_method: str
    expected_normalized: str
    extracted_normalized: str
    is_placeholder: bool = False

    def to_dict(self) -> Dict[str, Any]:
        """Serialize match details to a plain dictionary."""
        return asdict(self)


def _strip_accents(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text)
    return "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn")


def is_placeholder_name(name: Optional[str]) -> bool:
    """Return True if the name is empty, non-alphanumeric, or a known placeholder."""
    if not name or not isinstance(name, str):
        return True
    stripped = _strip_accents(name).strip().lower()
    if not stripped or not any(ch.isalnum() for ch in stripped):
        return True
    if stripped in _PLACEHOLDER_NAMES:
        return True
    collapsed = re.sub(r"[^\w\s]", " ", stripped)
    collapsed = re.sub(r"\s+", " ", collapsed).strip()
    return collapsed in _PLACEHOLDER_NAMES


def normalize_name(name: str, *, strip_honorifics: bool = True) -> str:
    """Normalize casing, accents, punctuation, and optional leading honorifics."""
    cleaned = _strip_accents(name).lower().strip()
    cleaned = re.sub(r"['’`]", "", cleaned)
    cleaned = re.sub(r"[^\w\s]", " ", cleaned)
    tokens = [tok for tok in cleaned.split() if tok]
    if strip_honorifics and len(tokens) > 1 and tokens[0] in _HONORIFICS:
        tokens = tokens[1:]
    return " ".join(tokens)


def generate_ocr_variants(text: str) -> List[str]:
    """Generate OCR-corrected variants mapping 0->o, 5->s, and 1->i/l."""
    base = text.replace("0", "o").replace("5", "s")
    one_positions = [idx for idx, ch in enumerate(base) if ch == "1"]
    if not one_positions:
        return [base]

    if len(one_positions) <= _MAX_ONE_AMBIGUITIES:
        variants: List[str] = []
        chars = list(base)
        for combo in itertools.product(("i", "l"), repeat=len(one_positions)):
            candidate = chars.copy()
            for pos, replacement in zip(one_positions, combo):
                candidate[pos] = replacement
            variants.append("".join(candidate))
        return variants

    return [base.replace("1", "i"), base.replace("1", "l")]


def phonetic_normalize_token(token: str) -> str:
    """Normalize transliteration and phonetic equivalences within a single token."""
    cleaned = re.sub(r"[^a-z]", "", token.lower())
    if not cleaned:
        return ""
    for src, dst in _DIGRAPH_PHONETIC_RULES:
        cleaned = cleaned.replace(src, dst)
    cleaned = cleaned.replace("q", "k").replace("w", "v")
    cleaned = re.sub(r"c(?=[eiy])", "s", cleaned)
    cleaned = cleaned.replace("c", "k")
    for src, dst in _VOWEL_PHONETIC_RULES:
        cleaned = cleaned.replace(src, dst)
    cleaned = re.sub(r"(.)\1+", r"\1", cleaned)
    return cleaned


def consonant_skeleton_token(token: str) -> str:
    """Extract a consonant-only phonetic skeleton for a name token."""
    phonetic = phonetic_normalize_token(token)
    if not phonetic:
        return ""
    skeleton = re.sub(r"[aeiouy]", "", phonetic)
    return skeleton or phonetic


def _phonetic_string(text: str) -> str:
    tokens = [phonetic_normalize_token(tok) for tok in text.split()]
    return " ".join(tok for tok in tokens if tok)


def _skeleton_string(text: str) -> str:
    tokens = [consonant_skeleton_token(tok) for tok in text.split()]
    return " ".join(tok for tok in tokens if tok)


def _compute_lexical_metrics(a: str, b: str) -> Tuple[float, float, float, float]:
    token_set = fuzz.token_set_ratio(a, b) / 100.0
    token_sort = fuzz.token_sort_ratio(a, b) / 100.0
    sorted_a = " ".join(sorted(a.split()))
    sorted_b = " ".join(sorted(b.split()))
    jaro_winkler = max(
        distance.JaroWinkler.normalized_similarity(a, b),
        distance.JaroWinkler.normalized_similarity(sorted_a, sorted_b),
    )
    lexical = 0.45 * token_set + 0.35 * token_sort + 0.20 * jaro_winkler
    return token_set, token_sort, jaro_winkler, lexical


def _best_ocr_pair(n1: str, n2: str) -> Tuple[str, str, bool]:
    has_ocr_digits = any(d in n1 or d in n2 for d in _OCR_DIGITS)
    if not has_ocr_digits:
        return n1, n2, False

    variants1 = generate_ocr_variants(n1)
    variants2 = generate_ocr_variants(n2)

    best_pair = (variants1[0], variants2[0])
    best_lex = -1.0
    for v1 in variants1:
        for v2 in variants2:
            if v1 == v2:
                return v1, v2, True
            _, _, _, lex = _compute_lexical_metrics(v1, v2)
            if lex > best_lex:
                best_lex = lex
                best_pair = (v1, v2)

    return best_pair[0], best_pair[1], True


def compute_name_similarity_details(
    expected_name: Optional[str],
    extracted_name: Optional[str],
) -> NameMatchDetails:
    """Compute fuzzy, OCR-tolerant, and phonetic name similarity with full breakdown."""
    if is_placeholder_name(expected_name) or is_placeholder_name(extracted_name):
        return NameMatchDetails(
            score=0.0,
            token_set_score=0.0,
            token_sort_score=0.0,
            jaro_winkler_score=0.0,
            lexical_score=0.0,
            phonetic_score=0.0,
            consonant_skeleton_score=0.0,
            ocr_normalized=False,
            matched_method="empty_or_placeholder",
            expected_normalized="",
            extracted_normalized="",
            is_placeholder=True,
        )

    assert expected_name is not None and extracted_name is not None

    raw1 = " ".join(_strip_accents(expected_name).lower().split())
    raw2 = " ".join(_strip_accents(extracted_name).lower().split())
    if raw1 == raw2:
        return NameMatchDetails(
            score=1.0,
            token_set_score=1.0,
            token_sort_score=1.0,
            jaro_winkler_score=1.0,
            lexical_score=1.0,
            phonetic_score=1.0,
            consonant_skeleton_score=1.0,
            ocr_normalized=False,
            matched_method="exact",
            expected_normalized=raw1,
            extracted_normalized=raw2,
        )

    n1 = normalize_name(expected_name)
    n2 = normalize_name(extracted_name)
    if not n1 or not n2:
        return NameMatchDetails(
            score=0.0,
            token_set_score=0.0,
            token_sort_score=0.0,
            jaro_winkler_score=0.0,
            lexical_score=0.0,
            phonetic_score=0.0,
            consonant_skeleton_score=0.0,
            ocr_normalized=False,
            matched_method="empty_after_normalization",
            expected_normalized=n1,
            extracted_normalized=n2,
            is_placeholder=True,
        )

    if n1 == n2:
        return NameMatchDetails(
            score=1.0,
            token_set_score=1.0,
            token_sort_score=1.0,
            jaro_winkler_score=1.0,
            lexical_score=1.0,
            phonetic_score=1.0,
            consonant_skeleton_score=1.0,
            ocr_normalized=False,
            matched_method="normalized_exact",
            expected_normalized=n1,
            extracted_normalized=n2,
        )

    if sorted(n1.split()) == sorted(n2.split()):
        return NameMatchDetails(
            score=0.98,
            token_set_score=1.0,
            token_sort_score=1.0,
            jaro_winkler_score=1.0,
            lexical_score=1.0,
            phonetic_score=1.0,
            consonant_skeleton_score=1.0,
            ocr_normalized=False,
            matched_method="token_reorder",
            expected_normalized=n1,
            extracted_normalized=n2,
        )

    v1, v2, ocr_applied = _best_ocr_pair(n1, n2)
    if ocr_applied and v1 == v2:
        return NameMatchDetails(
            score=0.98,
            token_set_score=1.0,
            token_sort_score=1.0,
            jaro_winkler_score=1.0,
            lexical_score=1.0,
            phonetic_score=1.0,
            consonant_skeleton_score=1.0,
            ocr_normalized=True,
            matched_method="ocr_exact",
            expected_normalized=v1,
            extracted_normalized=v2,
        )

    if ocr_applied and sorted(v1.split()) == sorted(v2.split()):
        return NameMatchDetails(
            score=0.96,
            token_set_score=1.0,
            token_sort_score=1.0,
            jaro_winkler_score=1.0,
            lexical_score=1.0,
            phonetic_score=1.0,
            consonant_skeleton_score=1.0,
            ocr_normalized=True,
            matched_method="ocr_token_reorder",
            expected_normalized=v1,
            extracted_normalized=v2,
        )

    token_set, token_sort, jaro_winkler, lexical_score = _compute_lexical_metrics(v1, v2)

    p1 = _phonetic_string(v1)
    p2 = _phonetic_string(v2)
    if p1 and p2:
        _, _, _, phonetic_score = _compute_lexical_metrics(p1, p2)
    else:
        phonetic_score = lexical_score

    sk1 = _skeleton_string(v1)
    sk2 = _skeleton_string(v2)
    if sk1 and sk2:
        skeleton_score = fuzz.token_sort_ratio(sk1, sk2) / 100.0
    else:
        skeleton_score = phonetic_score

    combined = 0.50 * lexical_score + 0.30 * phonetic_score + 0.20 * skeleton_score
    combined = max(0.0, min(1.0, round(combined, 3)))

    if ocr_applied:
        method = "ocr_fuzzy_phonetic"
    elif phonetic_score > lexical_score + 0.03:
        method = "phonetic_fuzzy"
    else:
        method = "fuzzy_lexical"

    return NameMatchDetails(
        score=combined,
        token_set_score=round(token_set, 3),
        token_sort_score=round(token_sort, 3),
        jaro_winkler_score=round(jaro_winkler, 3),
        lexical_score=round(lexical_score, 3),
        phonetic_score=round(phonetic_score, 3),
        consonant_skeleton_score=round(skeleton_score, 3),
        ocr_normalized=ocr_applied,
        matched_method=method,
        expected_normalized=v1,
        extracted_normalized=v2,
    )


def compute_name_similarity(
    expected_name: Optional[str],
    extracted_name: Optional[str],
) -> float:
    """Compute normalized similarity (0.0..1.0) between expected and extracted names."""
    return compute_name_similarity_details(expected_name, extracted_name).score
