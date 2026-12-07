"""Canonical tech-skill normalization and entity extraction from free text."""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from typing import Any, Dict, Iterable, List, Optional, Tuple

from rapidfuzz import fuzz, process

# Canonical skill -> list of common aliases (case-insensitive)
CANONICAL_SKILL_ALIASES: Dict[str, Tuple[str, ...]] = {
    # Languages
    "Python": ("python", "python3", "python 3", "py", "cpython"),
    "JavaScript": ("javascript", "java script", "js", "ecmascript", "es6", "es2022"),
    "TypeScript": ("typescript", "type script", "ts"),
    "Java": ("java", "jdk", "jvm"),
    "C++": ("c++", "cpp", "cplusplus", "c plus plus"),
    "C#": ("c#", "csharp", "c sharp"),
    "C": ("c", "ansi c", "c language"),
    "Go": ("go", "golang", "go lang"),
    "Rust": ("rust", "rustlang", "rust lang"),
    "Kotlin": ("kotlin",),
    "Swift": ("swift", "swiftui"),
    "Ruby": ("ruby", "ruby on rails", "rails"),
    "PHP": ("php",),
    "Scala": ("scala",),
    "R": ("r", "rlang", "r language"),
    "SQL": ("sql", "t-sql", "tsql", "pl/sql", "plsql"),
    "Bash": ("bash", "shell", "shell scripting", "zsh"),
    "HTML": ("html", "html5"),
    "CSS": ("css", "css3", "scss", "sass"),
    "Dart": ("dart",),
    # Frontend & Mobile
    "React": ("react", "reactjs", "react.js", "react js"),
    "Next.js": ("next.js", "nextjs", "next js", "next"),
    "Vue.js": ("vue.js", "vuejs", "vue js", "vue"),
    "Nuxt.js": ("nuxt.js", "nuxtjs", "nuxt js", "nuxt"),
    "Angular": ("angular", "angularjs", "angular.js"),
    "Svelte": ("svelte", "sveltekit", "svelte kit"),
    "Tailwind CSS": ("tailwind css", "tailwindcss", "tailwind"),
    "Redux": ("redux", "redux toolkit", "rtk"),
    "React Native": ("react native", "react-native", "reactnative"),
    "Flutter": ("flutter",),
    "Expo": ("expo",),
    "Vite": ("vite", "vitejs"),
    # Backend & APIs
    "FastAPI": ("fastapi", "fast api", "fast-api"),
    "Django": ("django", "django rest framework", "drf"),
    "Flask": ("flask",),
    "Node.js": ("node.js", "nodejs", "node js", "node"),
    "Express.js": ("express.js", "expressjs", "express js", "express"),
    "NestJS": ("nestjs", "nest.js", "nest js"),
    "Spring Boot": ("spring boot", "springboot", "spring"),
    "GraphQL": ("graphql", "graph ql"),
    "gRPC": ("grpc", "g-rpc"),
    "REST API": ("rest api", "rest apis", "restful", "restful api", "rest"),
    "Celery": ("celery",),
    "SQLAlchemy": ("sqlalchemy", "sql alchemy"),
    "Pydantic": ("pydantic",),
    "Prisma": ("prisma", "prisma orm"),
    ".NET": (".net", "dotnet", "asp.net", "asp.net core"),
    # Databases, Vector Stores & Messaging
    "PostgreSQL": ("postgresql", "postgres", "psql", "postgre", "postgres sql"),
    "pgvector": ("pgvector", "pg vector", "pg_vector"),
    "MySQL": ("mysql", "my sql"),
    "SQLite": ("sqlite", "sqlite3"),
    "MongoDB": ("mongodb", "mongo db", "mongo"),
    "Redis": ("redis", "redis streams"),
    "Elasticsearch": ("elasticsearch", "elastic search"),
    "Kafka": ("kafka", "apache kafka"),
    "RabbitMQ": ("rabbitmq", "rabbit mq"),
    "Supabase": ("supabase",),
    "Firebase": ("firebase", "firestore"),
    "DynamoDB": ("dynamodb", "dynamo db"),
    # ML, AI & Data Science
    "PyTorch": ("pytorch", "py torch", "torch"),
    "TensorFlow": ("tensorflow", "tensor flow"),
    "Keras": ("keras",),
    "scikit-learn": ("scikit-learn", "scikit learn", "scikitlearn", "sklearn"),
    "pandas": ("pandas",),
    "NumPy": ("numpy", "num py"),
    "SciPy": ("scipy",),
    "Hugging Face": ("huggingface", "hugging face", "hf", "transformers"),
    "LangChain": ("langchain", "lang chain"),
    "LangGraph": ("langgraph", "lang graph"),
    "LlamaIndex": ("llamaindex", "llama index"),
    "OpenAI": ("openai", "open ai"),
    "spaCy": ("spacy",),
    "NLTK": ("nltk",),
    "RapidFuzz": ("rapidfuzz", "rapid fuzz"),
    "OpenCV": ("opencv", "open cv", "cv2"),
    "XGBoost": ("xgboost", "xg boost"),
    "LightGBM": ("lightgbm", "light gbm"),
    "RAG": ("rag", "retrieval augmented generation", "retrieval-augmented generation"),
    "ONNX": ("onnx", "onnxruntime", "onnx runtime"),
    # Cloud, DevOps & Testing
    "AWS": ("aws", "amazon web services", "aws bedrock", "s3", "ec2"),
    "Google Cloud": ("google cloud", "google cloud platform", "gcp"),
    "Microsoft Azure": ("microsoft azure", "ms azure", "azure"),
    "Docker": ("docker", "docker compose", "docker-compose", "dockerfile"),
    "Kubernetes": ("kubernetes", "k8s", "kube"),
    "Terraform": ("terraform",),
    "GitHub Actions": ("github actions", "gh actions"),
    "CI/CD": ("ci/cd", "cicd", "ci cd"),
    "Linux": ("linux", "ubuntu"),
    "Nginx": ("nginx",),
    "Prometheus": ("prometheus",),
    "Grafana": ("grafana",),
    "Git": ("git", "github", "gitlab"),
    "pytest": ("pytest", "py.test"),
    "Jest": ("jest",),
    "Playwright": ("playwright",),
    "Cypress": ("cypress",),
}

# Aliases that are too ambiguous for case-insensitive prose extraction
_FREE_TEXT_AMBIGUOUS_ALIASES = frozenset(
    {
        "c",
        "r",
        "go",
        "py",
        "js",
        "ts",
        "hf",
        "next",
        "node",
        "express",
        "spring",
        "rest",
        "git",
        "expo",
        "shell",
        "torch",
        "rag",
    }
)

# Canonical known organizations/issuers for entity extraction
CANONICAL_ORGANIZATIONS: Tuple[Tuple[str, Tuple[str, ...]], ...] = (
    ("Amazon Web Services", ("amazon web services", "aws")),
    ("Google Cloud", ("google cloud", "google cloud platform")),
    ("Google", ("google",)),
    ("Microsoft", ("microsoft",)),
    ("DeepLearning.AI", ("deeplearning.ai", "deep learning ai")),
    ("Coursera", ("coursera",)),
    ("edX", ("edx",)),
    ("Udemy", ("udemy",)),
    ("Udacity", ("udacity",)),
    ("LinkedIn Learning", ("linkedin learning",)),
    ("freeCodeCamp", ("freecodecamp", "free code camp")),
    ("Stanford Online", ("stanford online",)),
    ("NPTEL", ("nptel",)),
    ("Oracle", ("oracle",)),
    ("Cisco", ("cisco",)),
    ("Red Hat", ("red hat", "redhat")),
    ("HashiCorp", ("hashicorp",)),
    ("Cloud Native Computing Foundation", ("cloud native computing foundation", "cncf")),
    ("Linux Foundation", ("linux foundation",)),
    ("NVIDIA", ("nvidia", "nvidia deep learning institute")),
    ("IBM", ("ibm",)),
    ("Meta", ("meta",)),
    ("Hugging Face", ("hugging face", "huggingface")),
    ("IEEE", ("ieee",)),
    ("ACM", ("acm",)),
    ("Springer", ("springer",)),
    ("Elsevier", ("elsevier",)),
    ("Devfolio", ("devfolio",)),
    ("Major League Hacking", ("major league hacking", "mlh")),
    ("Smart India Hackathon", ("smart india hackathon",)),
    ("Ministry of Education", ("ministry of education",)),
)


def _compact_key(text: str) -> str:
    """Collapse spaces, dots, hyphens, and underscores for resilient alias lookup."""
    return re.sub(r"[\s._-]+", "", text.lower().strip())


def _build_alias_maps() -> Tuple[Dict[str, str], Dict[str, str]]:
    exact_map: Dict[str, str] = {}
    compact_map: Dict[str, str] = {}
    for canonical, aliases in CANONICAL_SKILL_ALIASES.items():
        all_forms = (canonical.lower(),) + aliases
        for form in all_forms:
            norm = " ".join(form.lower().split())
            exact_map.setdefault(norm, canonical)
            compact = _compact_key(norm)
            if compact:
                compact_map.setdefault(compact, canonical)
    return exact_map, compact_map


_ALIAS_TO_CANONICAL, _COMPACT_TO_CANONICAL = _build_alias_maps()
_ALIAS_KEYS: Tuple[str, ...] = tuple(_ALIAS_TO_CANONICAL.keys())
_COMPACT_KEYS: Tuple[str, ...] = tuple(
    key for key in _COMPACT_TO_CANONICAL.keys() if len(key) >= 4
)


def _compile_skill_patterns() -> List[Tuple[str, re.Pattern[str]]]:
    """Compile boundary-aware regex patterns ordered longest-first."""
    entries: List[Tuple[str, str]] = []
    for canonical, aliases in CANONICAL_SKILL_ALIASES.items():
        for alias in (canonical,) + aliases:
            norm = " ".join(alias.lower().split())
            if norm in _FREE_TEXT_AMBIGUOUS_ALIASES:
                continue
            entries.append((norm, canonical))

    # Deduplicate and sort longest patterns first so "Next.js" beats "Next"
    seen: set[str] = set()
    unique_entries: List[Tuple[str, str]] = []
    for pattern_text, canonical in sorted(
        entries, key=lambda item: len(item[0]), reverse=True
    ):
        if pattern_text not in seen:
            seen.add(pattern_text)
            unique_entries.append((pattern_text, canonical))

    compiled: List[Tuple[str, re.Pattern[str]]] = []
    for pattern_text, canonical in unique_entries:
        escaped = re.escape(pattern_text).replace(r"\ ", r"[\s\-]+")
        prefix_boundary = r"(?<![A-Za-z0-9_+#.])"
        suffix_boundary = r"(?![A-Za-z0-9_+#]|(?:\.[A-Za-z0-9_]))"
        regex = re.compile(
            f"{prefix_boundary}{escaped}{suffix_boundary}",
            re.IGNORECASE,
        )
        compiled.append((canonical, regex))

    # Context-guarded patterns for short ambiguous languages (Go, C, R)
    compiled.append(
        (
            "Go",
            re.compile(
                r"(?:(?<=^)|(?<=[\s,;/|(]))Go(?=[,;/|)]|\s+(?:programming|language|backend|service|services|code|runtime))",
            ),
        )
    )
    return compiled


_SKILL_TEXT_PATTERNS = _compile_skill_patterns()

_ORG_PATTERNS: Tuple[Tuple[str, re.Pattern[str]], ...] = tuple(
    (
        canonical,
        re.compile(
            rf"(?<![A-Za-z0-9]){re.escape(alias)}(?![A-Za-z0-9])",
            re.IGNORECASE,
        ),
    )
    for canonical, aliases in CANONICAL_ORGANIZATIONS
    for alias in aliases
)

_CONTEXTUAL_ORG_REGEX = re.compile(
    r"(?:issued\s+by|offered\s+by|authorized\s+by|presented\s+by|awarded\s+by|"
    r"issuing\s+organization|organization|issuer|company|university|institute)"
    r"\s*[:\-]\s*([A-Z][A-Za-z0-9&.,'() \-]{2,64})",
)

_INSTITUTION_REGEX = re.compile(
    r"\b((?:Indian\s+Institute\s+of\s+Technology|National\s+Institute\s+of\s+Technology|"
    r"University\s+of\s+[A-Z][A-Za-z.\- ]{2,40}|[A-Z][A-Za-z.& ]{2,40}\s+"
    r"(?:University|Institute\s+of\s+Technology|Technologies|Inc\.|Ltd\.)))\b"
)

_LABELED_CREDENTIAL_REGEX = re.compile(
    r"(?:credential\s*(?:id|no\.?|number|#)|certificate\s*(?:id|no\.?|number|#)|"
    r"cert(?:ificate)?\s*(?:id|no\.?|#)|verification\s*(?:id|code|no\.?|number)|"
    r"serial\s*(?:id|no\.?|number|#)|license\s*(?:id|no\.?|number|#)|"
    r"verify\s+at\s+[^\s]+/|credential\s+code)"
    r"\s*[:#\-]?\s*([A-Za-z0-9][A-Za-z0-9\-_/]{3,48})",
    re.IGNORECASE,
)

_VERIFY_URL_ID_REGEX = re.compile(
    r"(?:coursera\.org/verify|ude\.my|udemy\.com/certificate|credly\.com/badges|"
    r"credentials\.edx\.org/credentials|verify\.openedg\.org|certificate\.givemycertificate\.com)"
    r"/([A-Za-z0-9\-_]{5,48})",
    re.IGNORECASE,
)

_STRUCTURED_CREDENTIAL_REGEX = re.compile(
    r"\b((?:AWS|GCP|AZ|CKA|CKAD|CKS|OSCP|CCNA|RHCE|UC|CERT)-[A-Z0-9]{2,}(?:-[A-Z0-9]{2,})*)\b"
)


@dataclass(frozen=True)
class ExtractedEntities:
    """Structured NLP entities extracted from free text."""

    skills: List[str] = field(default_factory=list)
    organizations: List[str] = field(default_factory=list)
    credential_ids: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, List[str]]:
        """Serialize extracted entities to a plain dictionary."""
        return asdict(self)


def _clean_raw_skill(raw_skill: str) -> str:
    cleaned = " ".join(raw_skill.strip().split())
    return cleaned.strip(",;|()[]{}")


def resolve_known_skill(
    raw_skill: Optional[str],
    *,
    fuzzy_threshold: float = 86.0,
) -> Optional[str]:
    """
    Resolve a skill string to its canonical tech name via dictionary + RapidFuzz lookup.
    Returns None if the input is empty or does not match any known canonical skill.
    """
    if not raw_skill or not isinstance(raw_skill, str):
        return None
    cleaned = _clean_raw_skill(raw_skill)
    if not cleaned:
        return None

    lowered = cleaned.lower()
    if lowered in _ALIAS_TO_CANONICAL:
        return _ALIAS_TO_CANONICAL[lowered]

    compact = _compact_key(lowered)
    if compact in _COMPACT_TO_CANONICAL:
        return _COMPACT_TO_CANONICAL[compact]

    # Guard against accidental fuzzy matches on very short tokens (e.g. "foo", "bar")
    if len(compact) < 4:
        return None

    alias_match = process.extractOne(
        lowered,
        _ALIAS_KEYS,
        scorer=fuzz.ratio,
        score_cutoff=fuzzy_threshold,
    )
    if alias_match:
        matched_key, score, _ = alias_match
        if len(matched_key) >= 4:
            return _ALIAS_TO_CANONICAL[matched_key]

    compact_match = process.extractOne(
        compact,
        _COMPACT_KEYS,
        scorer=fuzz.ratio,
        score_cutoff=fuzzy_threshold,
    )
    if compact_match:
        matched_compact, _, _ = compact_match
        return _COMPACT_TO_CANONICAL[matched_compact]

    return None


def normalize_skill(
    raw_skill: Optional[str],
    *,
    fuzzy_threshold: float = 86.0,
) -> str:
    """
    Normalize a raw skill name to its canonical form when known, or return the
    cleaned input string for unrecognized skills.
    """
    if not raw_skill or not isinstance(raw_skill, str):
        return ""
    cleaned = _clean_raw_skill(raw_skill)
    if not cleaned:
        return ""
    resolved = resolve_known_skill(cleaned, fuzzy_threshold=fuzzy_threshold)
    return resolved if resolved is not None else cleaned


def normalize_skill_list(
    skills: Iterable[Any],
    *,
    limit: Optional[int] = None,
    fuzzy_threshold: float = 86.0,
) -> List[str]:
    """Normalize and deduplicate (case-insensitively) an iterable of skill strings."""
    if not skills:
        return []
    result: List[str] = []
    seen: set[str] = set()
    for item in skills:
        if not isinstance(item, str):
            text = str(item).strip() if item is not None else ""
        else:
            text = item
        normalized = normalize_skill(text, fuzzy_threshold=fuzzy_threshold)
        if not normalized:
            continue
        dedup_key = normalized.lower()
        if dedup_key not in seen:
            seen.add(dedup_key)
            result.append(normalized)
            if limit is not None and len(result) >= limit:
                break
    return result


def extract_skills_from_text(
    text: Optional[str],
    *,
    limit: Optional[int] = None,
) -> List[str]:
    """Extract canonical technology skills from free-form text."""
    if not text or not isinstance(text, str):
        return []

    matches: List[Tuple[int, str]] = []
    for canonical, regex in _SKILL_TEXT_PATTERNS:
        match = regex.search(text)
        if match:
            matches.append((match.start(), canonical))

    # Order by appearance in text and deduplicate preserving first occurrence
    matches.sort(key=lambda item: item[0])
    ordered: List[str] = []
    seen: set[str] = set()
    for _, canonical in matches:
        key = canonical.lower()
        if key not in seen:
            seen.add(key)
            ordered.append(canonical)
            if limit is not None and len(ordered) >= limit:
                break
    return ordered


def extract_organizations(text: Optional[str]) -> List[str]:
    """Extract issuing organizations, companies, and universities from free text."""
    if not text or not isinstance(text, str):
        return []

    found: List[Tuple[int, str]] = []
    for canonical, regex in _ORG_PATTERNS:
        match = regex.search(text)
        if match:
            found.append((match.start(), canonical))

    for match in _CONTEXTUAL_ORG_REGEX.finditer(text):
        candidate = match.group(1).strip().rstrip(".,;:")
        # Stop before newline or trailing clauses like "on 2025-01-01"
        candidate = re.split(r"[\r\n]|\s+(?:on|dated|for)\s+", candidate, maxsplit=1)[0].strip(" .,;:")
        if len(candidate) >= 2:
            # Map to known canonical org if it matches
            canonical_candidate = candidate
            for canonical, regex in _ORG_PATTERNS:
                if regex.fullmatch(candidate):
                    canonical_candidate = canonical
                    break
            found.append((match.start(), canonical_candidate))

    for match in _INSTITUTION_REGEX.finditer(text):
        candidate = match.group(1).strip(" .,;:")
        if len(candidate) >= 4:
            found.append((match.start(), candidate))

    found.sort(key=lambda item: item[0])
    result: List[str] = []
    seen: set[str] = set()
    for _, org in found:
        key = org.lower()
        if key not in seen:
            seen.add(key)
            result.append(org)
    return result


def extract_credential_ids(text: Optional[str]) -> List[str]:
    """Extract certificate/credential IDs and verification codes from free text."""
    if not text or not isinstance(text, str):
        return []

    found: List[Tuple[int, str]] = []
    for regex in (
        _VERIFY_URL_ID_REGEX,
        _LABELED_CREDENTIAL_REGEX,
        _STRUCTURED_CREDENTIAL_REGEX,
    ):
        for match in regex.finditer(text):
            token = match.group(1).strip().rstrip(".,;:")
            if len(token) >= 4 and any(ch.isdigit() or ch.isalpha() for ch in token):
                found.append((match.start(), token))

    found.sort(key=lambda item: item[0])
    result: List[str] = []
    seen: set[str] = set()
    for _, cred_id in found:
        key = cred_id.lower()
        if key not in seen:
            seen.add(key)
            result.append(cred_id)
    return result


def extract_entities(text: Optional[str]) -> ExtractedEntities:
    """Extract canonical skills, organizations, and credential IDs from free text."""
    return ExtractedEntities(
        skills=extract_skills_from_text(text),
        organizations=extract_organizations(text),
        credential_ids=extract_credential_ids(text),
    )
