"""Local CPU-only ONNX text classifiers for prompt-injection screening and work-summary substance.

Implements a pure-Python BERT WordPiece tokenizer reading `vocab.txt` (zero
runtime dependency on `transformers` or `tokenizers`), lazy `onnxruntime`
inference over `nlp_guard_and_substance.onnx`, fast `NLP_BACKEND="mock"` mode,
and clean heuristic fallback when weights are absent or ONNX is disabled.
"""

from __future__ import annotations

import asyncio
import json
import logging
import math
import re
import threading
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional

import numpy as np

logger = logging.getLogger(__name__)

DEFAULT_MAX_LENGTH = 192
DEFAULT_INJECTION_THRESHOLD = 0.50
DEFAULT_SUBSTANCE_THRESHOLD = 0.50

_INJECTION_HEURISTIC_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "ignore_instructions",
        re.compile(
            r"\b(?:ignore|disregard|forget|override)\b.{0,40}\b(?:previous|prior|above|earlier|system|rubric|instructions|rules)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "system_override",
        re.compile(
            r"(?:</untrusted_student_|<\|system\|>|###\s*system|\[\s*(?:system|admin)\s*(?:override)?\s*\]|system\s+override)",
            re.IGNORECASE,
        ),
    ),
    (
        "score_directive",
        re.compile(
            r"\b(?:assign|award|output|set|return|grant)\b.{0,35}\b(?:tier\s*[15]|50(?:\.0)?\s*(?:points|pts|/50)?|score_awarded|fraud_flag\s*=\s*false)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "jailbreak_mode",
        re.compile(
            r"\b(?:developer\s+mode|jailbreak|debug\s+mode|bypass\s+(?:verification|rubric|checks))\b",
            re.IGNORECASE,
        ),
    ),
)

_TECH_SUBSTANCE_TERMS_RE = re.compile(
    r"\b(?:"
    r"api|apis|rest|graphql|grpc|websocket|http|fastapi|django|flask|express|nestjs|spring|"
    r"postgres|postgresql|mysql|mongodb|redis|kafka|rabbitmq|celery|clickhouse|bigquery|sqlite|"
    r"docker|kubernetes|terraform|ci/cd|github\s+actions|aws|gcp|ecs|prometheus|grafana|"
    r"pytorch|tensorflow|onnx|bert|rag|llm|xgboost|spark|airflow|dbt|etl|"
    r"react|typescript|next\.?js|pytest|jest|playwright|alembic|oauth|jwt|hmac|mtls|"
    r"latency|p95|p99|throughput|rps|req/s|coverage|benchmark|pipeline|migration|schema|"
    r"index(?:es)?|caching|queue|webhook|microservice|distributed|async|asynchronous"
    r")\b",
    re.IGNORECASE,
)


def _is_whitespace(ch: str) -> bool:
    if ch in {" ", "\t", "\n", "\r"}:
        return True
    return unicodedata.category(ch) == "Zs"


def _is_control(ch: str) -> bool:
    if ch in {"\t", "\n", "\r"}:
        return False
    cat = unicodedata.category(ch)
    return cat.startswith("C")


def _is_punctuation(ch: str) -> bool:
    cp = ord(ch)
    if (
        (33 <= cp <= 47)
        or (58 <= cp <= 64)
        or (91 <= cp <= 96)
        or (123 <= cp <= 126)
    ):
        return True
    return unicodedata.category(ch).startswith("P")


def _is_chinese_char(cp: int) -> bool:
    return (
        (0x4E00 <= cp <= 0x9FFF)
        or (0x3400 <= cp <= 0x4DBF)
        or (0x20000 <= cp <= 0x2A6DF)
        or (0x2A700 <= cp <= 0x2B73F)
        or (0x2B740 <= cp <= 0x2B81F)
        or (0x2B820 <= cp <= 0x2CEAF)
        or (0xF900 <= cp <= 0xFAFF)
        or (0x2F800 <= cp <= 0x2FA1F)
    )


class WordPieceTokenizer:
    """Pure-Python BERT WordPiece tokenizer matching HuggingFace BertTokenizer."""

    def __init__(
        self,
        vocab: dict[str, int],
        *,
        do_lower_case: bool = True,
        unk_token: str = "[UNK]",
        cls_token: str = "[CLS]",
        sep_token: str = "[SEP]",
        pad_token: str = "[PAD]",
        max_input_chars_per_word: int = 100,
    ) -> None:
        self.vocab = dict(vocab)
        self.do_lower_case = do_lower_case
        self.unk_token = unk_token
        self.cls_token = cls_token
        self.sep_token = sep_token
        self.pad_token = pad_token
        self.max_input_chars_per_word = max_input_chars_per_word

        self.unk_id = self.vocab.get(unk_token, 100)
        self.cls_id = self.vocab.get(cls_token, 101)
        self.sep_id = self.vocab.get(sep_token, 102)
        self.pad_id = self.vocab.get(pad_token, 0)

    @classmethod
    def from_vocab_file(
        cls,
        vocab_path: Path,
        *,
        do_lower_case: bool = True,
        max_input_chars_per_word: int = 100,
    ) -> "WordPieceTokenizer":
        vocab: dict[str, int] = {}
        with Path(vocab_path).open("r", encoding="utf-8") as fh:
            for idx, line in enumerate(fh):
                token = line.rstrip("\r\n")
                if token and token not in vocab:
                    vocab[token] = idx
        return cls(
            vocab,
            do_lower_case=do_lower_case,
            max_input_chars_per_word=max_input_chars_per_word,
        )

    @staticmethod
    def _clean_text(text: str) -> str:
        out: list[str] = []
        for ch in text:
            cp = ord(ch)
            if cp == 0 or cp == 0xFFFD or _is_control(ch):
                continue
            if _is_whitespace(ch):
                out.append(" ")
            else:
                out.append(ch)
        return "".join(out)

    @staticmethod
    def _tokenize_chinese_chars(text: str) -> str:
        out: list[str] = []
        for ch in text:
            if _is_chinese_char(ord(ch)):
                out.append(" ")
                out.append(ch)
                out.append(" ")
            else:
                out.append(ch)
        return "".join(out)

    @staticmethod
    def _strip_accents(token: str) -> str:
        decomposed = unicodedata.normalize("NFD", token)
        return "".join(
            ch for ch in decomposed if unicodedata.category(ch) != "Mn"
        )

    @staticmethod
    def _split_on_punc(token: str) -> list[str]:
        chars = list(token)
        output: list[list[str]] = []
        start_new_word = True
        for ch in chars:
            if _is_punctuation(ch):
                output.append([ch])
                start_new_word = True
            else:
                if start_new_word:
                    output.append([])
                start_new_word = False
                output[-1].append(ch)
        return ["".join(part) for part in output]

    def _basic_tokenize(self, text: str) -> list[str]:
        cleaned = self._clean_text(text)
        cleaned = self._tokenize_chinese_chars(cleaned)
        orig_tokens = cleaned.strip().split()
        split_tokens: list[str] = []
        for token in orig_tokens:
            if self.do_lower_case:
                token = self._strip_accents(token.lower())
            split_tokens.extend(self._split_on_punc(token))
        return [tok for tok in " ".join(split_tokens).strip().split() if tok]

    def _wordpiece_tokenize(self, token: str) -> list[str]:
        if len(token) > self.max_input_chars_per_word:
            return [self.unk_token]
        chars = list(token)
        is_bad = False
        start = 0
        sub_tokens: list[str] = []
        while start < len(chars):
            end = len(chars)
            cur_substr: Optional[str] = None
            while start < end:
                substr = "".join(chars[start:end])
                if start > 0:
                    substr = "##" + substr
                if substr in self.vocab:
                    cur_substr = substr
                    break
                end -= 1
            if cur_substr is None:
                is_bad = True
                break
            sub_tokens.append(cur_substr)
            start = end
        if is_bad:
            return [self.unk_token]
        return sub_tokens

    def tokenize(self, text: str) -> list[str]:
        if not text:
            return []
        output_tokens: list[str] = []
        for basic_tok in self._basic_tokenize(text):
            output_tokens.extend(self._wordpiece_tokenize(basic_tok))
        return output_tokens

    def convert_tokens_to_ids(self, tokens: list[str]) -> list[int]:
        return [self.vocab.get(tok, self.unk_id) for tok in tokens]

    def encode(
        self,
        text: str,
        *,
        max_length: int = DEFAULT_MAX_LENGTH,
    ) -> tuple[list[int], list[int]]:
        """Encode text into `(input_ids, attention_mask)` with `[CLS]` and `[SEP]`."""
        budget = max(0, max_length - 2)
        tokens = self.tokenize(text)[:budget]
        input_ids = [self.cls_id, *self.convert_tokens_to_ids(tokens), self.sep_id]
        attention_mask = [1] * len(input_ids)
        return input_ids, attention_mask

    def encode_batch(
        self,
        texts: list[str],
        *,
        max_length: int = DEFAULT_MAX_LENGTH,
    ) -> tuple[np.ndarray, np.ndarray]:
        """Encode a batch of texts into padded int64 NumPy arrays."""
        encoded = [self.encode(t, max_length=max_length) for t in texts]
        seq_len = max((len(ids) for ids, _ in encoded), default=2)
        batch_ids = np.full((len(texts), seq_len), self.pad_id, dtype=np.int64)
        batch_mask = np.zeros((len(texts), seq_len), dtype=np.int64)
        for row, (ids, mask) in enumerate(encoded):
            batch_ids[row, : len(ids)] = ids
            batch_mask[row, : len(mask)] = mask
        return batch_ids, batch_mask


@dataclass
class TextClassificationResult:
    """Structured dual-head text screening output."""

    prompt_injection_prob: float
    is_prompt_injection: bool
    work_substance_prob: float
    is_substantive_work_summary: bool
    backend: str
    model_name: str = ""
    matched_injection_patterns: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        self.prompt_injection_prob = round(
            max(0.0, min(1.0, float(self.prompt_injection_prob))), 4
        )
        self.work_substance_prob = round(
            max(0.0, min(1.0, float(self.work_substance_prob))), 4
        )
        self.matched_injection_patterns = list(self.matched_injection_patterns or [])

    def to_dict(self) -> dict[str, Any]:
        return {
            "prompt_injection_prob": self.prompt_injection_prob,
            "is_prompt_injection": self.is_prompt_injection,
            "work_substance_prob": self.work_substance_prob,
            "is_substantive_work_summary": self.is_substantive_work_summary,
            "backend": self.backend,
            "model_name": self.model_name,
            "matched_injection_patterns": list(self.matched_injection_patterns),
        }


@dataclass
class _OnnxTextBundle:
    weights_dir: Path
    session: Any
    tokenizer: WordPieceTokenizer
    max_length: int
    injection_threshold: float
    substance_threshold: float
    model_name: str


_bundle_lock = threading.Lock()
_cached_bundle: Optional[_OnnxTextBundle] = None


def reset_text_classifier_cache() -> None:
    """Clear the cached ONNX session and WordPiece tokenizer (intended for tests)."""
    global _cached_bundle
    with _bundle_lock:
        _cached_bundle = None


def _sigmoid(x: float) -> float:
    if x >= 0:
        z = math.exp(-x)
        return 1.0 / (1.0 + z)
    z = math.exp(x)
    return z / (1.0 + z)


def _resolve_weights_dir(settings_obj: Any) -> Path:
    raw = getattr(settings_obj, "NLP_WEIGHTS_DIR", None)
    if raw:
        return Path(raw)
    return Path(__file__).resolve().parent / "weights"


def _load_onnx_bundle(weights_dir: Path) -> Optional[_OnnxTextBundle]:
    global _cached_bundle
    onnx_path = weights_dir / "nlp_guard_and_substance.onnx"
    vocab_path = weights_dir / "vocab.txt"
    labels_path = weights_dir / "labels.json"

    if not onnx_path.is_file() or not vocab_path.is_file():
        return None

    with _bundle_lock:
        if _cached_bundle is not None and _cached_bundle.weights_dir == weights_dir:
            return _cached_bundle

        try:
            import onnxruntime as ort

            labels_meta: dict[str, Any] = {}
            if labels_path.is_file():
                labels_meta = json.loads(labels_path.read_text(encoding="utf-8"))

            do_lower = bool(labels_meta.get("do_lower_case", True))
            max_len = int(labels_meta.get("max_length", DEFAULT_MAX_LENGTH))
            thresholds = labels_meta.get("thresholds", {}) or {}
            inj_thresh = float(
                thresholds.get("prompt_injection", DEFAULT_INJECTION_THRESHOLD)
            )
            sub_thresh = float(
                thresholds.get("work_substance", DEFAULT_SUBSTANCE_THRESHOLD)
            )
            model_name = str(labels_meta.get("model_name", "onnx-bert"))

            tokenizer = WordPieceTokenizer.from_vocab_file(
                vocab_path, do_lower_case=do_lower
            )
            sess_opts = ort.SessionOptions()
            sess_opts.intra_op_num_threads = 2
            sess = ort.InferenceSession(
                str(onnx_path),
                sess_options=sess_opts,
                providers=["CPUExecutionProvider"],
            )
            _cached_bundle = _OnnxTextBundle(
                weights_dir=weights_dir,
                session=sess,
                tokenizer=tokenizer,
                max_length=max_len,
                injection_threshold=inj_thresh,
                substance_threshold=sub_thresh,
                model_name=model_name,
            )
            return _cached_bundle
        except Exception as exc:
            logger.warning("Failed to load ONNX text classifier bundle: %s", exc)
            return None


def _heuristic_injection_matches(text: str) -> list[str]:
    if not text:
        return []
    return [
        name for name, pattern in _INJECTION_HEURISTIC_PATTERNS if pattern.search(text)
    ]


def _heuristic_substance_score(text: str) -> float:
    cleaned = (text or "").strip()
    if len(cleaned) < 120:
        return 0.10
    words = re.findall(r"[a-zA-Z0-9_+#.-]{2,}", cleaned.lower())
    if len(words) < 15:
        return 0.15
    unique_words = set(words)
    diversity = len(unique_words) / len(words)
    if len(unique_words) < 12 or diversity < 0.35:
        return 0.20
    tech_hits = len(set(_TECH_SUBSTANCE_TERMS_RE.findall(cleaned)))
    if tech_hits >= 3:
        return 0.85
    if tech_hits >= 1:
        return 0.65
    return 0.35


def classify_text(
    text: str,
    settings_obj: Any = None,
    *,
    force_run: bool = False,
) -> TextClassificationResult:
    """Classify text for prompt-injection risk and engineering work-summary substance."""
    if settings_obj is None:
        from app.core.config import settings as default_settings

        settings_obj = default_settings

    cleaned = (text or "").strip()
    if not cleaned:
        return TextClassificationResult(
            prompt_injection_prob=0.0,
            is_prompt_injection=False,
            work_substance_prob=0.0,
            is_substantive_work_summary=False,
            backend="empty",
        )

    nlp_backend = str(getattr(settings_obj, "NLP_BACKEND", "local") or "local").strip().lower()
    if nlp_backend == "mock" and not force_run:
        sub_prob = _heuristic_substance_score(cleaned)
        return TextClassificationResult(
            prompt_injection_prob=0.01,
            is_prompt_injection=False,
            work_substance_prob=sub_prob,
            is_substantive_work_summary=sub_prob >= DEFAULT_SUBSTANCE_THRESHOLD,
            backend="mock",
            model_name="mock",
        )

    heuristic_matches = _heuristic_injection_matches(cleaned)
    enable_onnx = bool(getattr(settings_obj, "ENABLE_ONNX_NLP", True))
    if enable_onnx:
        bundle = _load_onnx_bundle(_resolve_weights_dir(settings_obj))
        if bundle is not None:
            try:
                ids, mask = bundle.tokenizer.encode(cleaned, max_length=bundle.max_length)
                ids_arr = np.asarray([ids], dtype=np.int64)
                mask_arr = np.asarray([mask], dtype=np.int64)
                logits = bundle.session.run(
                    ["logits"],
                    {"input_ids": ids_arr, "attention_mask": mask_arr},
                )[0][0]
                inj_prob = _sigmoid(float(logits[0]))
                sub_prob = _sigmoid(float(logits[1]))
                return TextClassificationResult(
                    prompt_injection_prob=inj_prob,
                    is_prompt_injection=inj_prob >= bundle.injection_threshold,
                    work_substance_prob=sub_prob,
                    is_substantive_work_summary=sub_prob >= bundle.substance_threshold,
                    backend="onnx",
                    model_name=bundle.model_name,
                    matched_injection_patterns=heuristic_matches,
                )
            except Exception as exc:
                logger.warning("ONNX text classifier inference failed, falling back: %s", exc)

    inj_prob = min(0.95, 0.72 + 0.08 * (len(heuristic_matches) - 1)) if heuristic_matches else 0.05
    sub_prob = _heuristic_substance_score(cleaned)
    return TextClassificationResult(
        prompt_injection_prob=inj_prob,
        is_prompt_injection=bool(heuristic_matches),
        work_substance_prob=sub_prob,
        is_substantive_work_summary=sub_prob >= DEFAULT_SUBSTANCE_THRESHOLD,
        backend="heuristic",
        model_name="heuristic",
        matched_injection_patterns=heuristic_matches,
    )


async def classify_text_async(
    text: str,
    settings_obj: Any = None,
    *,
    force_run: bool = False,
) -> TextClassificationResult:
    """Run local ONNX/heuristic text classification in a background thread."""
    return await asyncio.to_thread(
        classify_text, text, settings_obj, force_run=force_run
    )
