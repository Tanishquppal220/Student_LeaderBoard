# 🏛️ Student Leaderboard System — Engineering Handoff & Technical Guide

This engineering handoff documents the live architecture, data models, NLP/forensics pipeline, hardened evaluation policies, and operational playbooks on `main`.

> [!NOTE]
> For the institutional problem statement, mathematical saturation rationale, and stakeholder value analysis, see **[Core Need & Proposed Solution](CORE_NEED_AND_SOLUTION.md)**.

---

## 📑 Table of Contents
1. [System Architecture & Technology Map](#1-system-architecture--technology-map)
2. [Relational Data Models & Alembic Migrations](#2-relational-data-models--alembic-migrations)
3. [Authentication, Security & Notion UI Foundation](#3-authentication-security--notion-ui-foundation)
4. [Scoring Engine, Deduplication & Geometric Decay](#4-scoring-engine-deduplication--geometric-decay)
5. [Real-Time Leaderboard, WebSockets & Semantic Search](#5-real-time-leaderboard-websockets--semantic-search)
6. [Local NLP & Document-Intelligence Pipeline (`services/nlp/`)](#6-local-nlp--document-intelligence-pipeline-servicesnlp)
7. [Model-Agnostic LLM Gateway & 5 Domain Evaluators](#7-model-agnostic-llm-gateway--5-domain-evaluators)
8. [Hardened Internship, Job Offer & Proof-Stage Rules](#8-hardened-internship-job-offer--proof-stage-rules)
9. [Admin Triage, Analytics, Placement Export & Frontend UI](#9-admin-triage-analytics-placement-export--frontend-ui)
10. [Event-Driven Evaluation Lifecycle](#10-event-driven-evaluation-lifecycle)
11. [Configuration, CI/CD & Test Suite Map](#11-configuration-cicd--test-suite-map)
12. [Developer Playbook: How to Extend & Maintain](#12-developer-playbook-how-to-extend--maintain)

---

## 1. System Architecture & Technology Map

| Layer | Technology (`main`) | Architectural Role |
| :--- | :--- | :--- |
| **Backend API** | **FastAPI 0.111+** (Python 3.12) | Async REST endpoints (`/api/v1/*`), OAuth2 JWT + Swagger form auth, WebSocket broadcast gateway. |
| **Database & Migrations** | **PostgreSQL 16** (`asyncpg`, SQLAlchemy 2.0, Alembic) | ACID relational store for users, profiles, 8 achievement tables, clarifications, connected accounts, and formula versions. |
| **Cache, Streams & Pub/Sub** | **Redis 7** (Alpine) | Sorted Sets (`leaderboard:{dimension}`), Redis Streams (`stream:evaluations`, group `evaluators_group`), and Pub/Sub (`leaderboard:events`). |
| **Local NLP & Forensics** | **PyMuPDF, RapidOCR, RapidFuzz, OpenCV, NumPy, Pillow, rank-bm25, scikit-learn** | CPU-only document text/OCR extraction, multi-signal tamper forensics, OCR/phonetic name matching, AST + README alignment, near-dup upload blocking, and hybrid semantic search. |
| **Model-Agnostic LLM Gateway** | **Bedrock / OpenAI-Compatible / Mock** | Abstracted `BaseLLMClient` supporting AWS Bedrock Converse API, local Ollama/vLLM/OpenAI-compatible endpoints, and deterministic `MockLLMProvider`. |
| **Document Storage** | **Local Quarantine (`backend/uploads/`)** | Tenant-isolated document storage with SHA-256 fingerprinting, near-duplicate text blocking, and MIME/size validation. |
| **Frontend** | **React 19.3 + Vite 8 + Tailwind CSS v4 + TypeScript** | Warm Notion paper-calm interface (`#f6f5f4` canvas, `#e6e6e6` borders) across landing, leaderboard, student portal, and admin console. |
| **CI/CD & Quality** | **GitHub Actions (Node.js 24, Ruff, Oxlint, Prettier)** | Automated frontend lint/format/build and backend Ruff checks prior to EC2 SSH deploy. |

---

## 2. Relational Data Models & Alembic Migrations

Student portfolios are stored across **8 normalized achievement tables** (`certifications`, `hackathons`, `projects`, `publications`, `internships`, `workshops`, `leadership_roles`, `mooc_courses`), plus `users`, `student_profiles`, `connected_accounts`, `scoring_weights`, and `achievement_clarifications`.

- **Audit & Provenance Columns**: AI-evaluated categories carry `verification_status` (`PENDING`, `PROCESSING`, `VERIFIED`, `NEEDS_CLARIFICATION`, `FLAGGED_FOR_REVIEW`, `REJECTED`), `score_awarded`, `confidence_score`, `ai_evaluation` (JSON), `verified_at`, `verified_by`, and proof metadata (`document_path`, `document_hash`, `document_mime_type`).
- **Alembic Migrations ([backend/alembic/versions/](../backend/alembic/versions/))**:
  - `3f9ca8ab870b_initial_schema.py` — Baseline UUID schema.
  - `4a2b1c8d9e0f_numeric_registration_and_academic_columns.py` — Numeric `registration_number`, `program`, `branch`, `batch`.
  - `6a3ed1904309_add_connected_accounts_and_leetcode_.py` — `connected_accounts` & LeetCode fields.
  - `7b4fc2a3d8e1_add_ai_evaluation_fields.py` — Verification audit columns & `achievement_clarifications`.
  - `8c5ad3b4e2f1_add_innovation_score_to_student_profiles.py` — `innovation_score` projection column.
  - `9d6be4c5f3a2_extend_internships_table_for_proof_stages_and_lor.py` — Adds `entry_type`, `proof_stage`, `start_date`, `end_date`, `ctc_annual`, `work_summary`, `lor_document_path`, `lor_document_hash` (indexed), and `lor_document_mime_type` to `internships`.

**Where to Look**: [backend/app/core/database.py](../backend/app/core/database.py), [backend/app/models/base.py](../backend/app/models/base.py), [backend/app/models/user.py](../backend/app/models/user.py), [backend/app/models/achievements.py](../backend/app/models/achievements.py), [backend/app/core/init_db.py](../backend/app/core/init_db.py).

---

## 3. Authentication, Security & Notion UI Foundation

- **Stateless JWT & Role Guards**: `ACCESS_TOKEN_EXPIRE_MINUTES = 60`, `REFRESH_TOKEN_EXPIRE_DAYS = 7` (`HS256`). `POST /api/v1/auth/login` serves JSON clients; `POST /api/v1/auth/token` serves Swagger UI `OAuth2PasswordRequestForm`. `require_student` and `require_admin` enforce role access in [deps.py](../backend/app/api/deps.py).
- **Student Verification Quarantine**: Self-registered accounts begin with `is_verified = False` and remain hidden from public leaderboards, semantic match, analytics, and CSV exports until approved by an admin (`PATCH /api/v1/admin/students/{id}/verify`).
- **Frontend Routing & Primitives**: Defined in [frontend/src/App.tsx](../frontend/src/App.tsx) (`/`, `/leaderboard`, `/login`, `/register`, `/auth/callback/github`, `/student`, `/student/platforms`, `/student/breakdown`, `/admin`, `/admin/export`) using shared tokens in [frontend/src/index.css](../frontend/src/index.css) and types in [frontend/src/types/index.ts](../frontend/src/types/index.ts).

---

## 4. Scoring Engine, Deduplication & Geometric Decay

Implemented in [backend/app/services/scoring.py](../backend/app/services/scoring.py):

- **Default 9-Track Formula (Sum = 100%)**: `cgpa` (25%), `projects` (15%), `hackathons` (15%), `certifications` (10%), `internships` (10%), `github` (8%), `leetcode` (7%), `publications` (5%), `moocs_workshops` (5%).
- **Strict Verification Gating (`_is_achievement_verified`)**: Only `VERIFIED` achievements contribute points.
- **Calibrated Exponential Saturation ($S(x) = 100(1 - e^{-x/K})$)**:
  - Projects: $K = 60.0$ (with `0.70` rank-ordered geometric decay)
  - Internships: $K = 60.0$ (with company/date deduplication + `0.70` rank-ordered geometric decay)
  - Hackathons: $K = 70.0$
  - Certifications, Publications: $K = 50.0$
  - MOOCs, Workshops, Leadership: $K = 45.0$
- **Platform Sync Providers**: [GitHubProvider](../backend/app/services/platforms/github.py) (OAuth) and [LeetCodeProvider](../backend/app/services/platforms/leetcode.py) (GraphQL) under [backend/app/services/platforms/](../backend/app/services/platforms/), managed via `/api/v1/platforms/*`.

---

## 5. Real-Time Leaderboard, WebSockets & Semantic Search

- **Redis ZSET Ranking ([backend/app/core/redis.py](../backend/app/core/redis.py))**: Maintains `leaderboard:overall`, `leaderboard:coding`, `leaderboard:academics`, and `leaderboard:innovation` Sorted Sets plus cached student summaries, with PostgreSQL fallback in [leaderboard.py](../backend/app/api/v1/leaderboard.py).
- **WebSocket Broadcasts ([websockets.py](../backend/app/api/v1/websockets.py))**: Subscribes to Redis Pub/Sub channel `leaderboard:events` and pushes `SCORE_UPDATED`, `ACHIEVEMENT_EVALUATED`, `FORMULA_UPDATED`, and triage notifications over `/api/v1/leaderboard/ws` to [useLeaderboardSocket.ts](../frontend/src/hooks/useLeaderboardSocket.ts).
- **Recruiter Hybrid Semantic Search (`POST /api/v1/leaderboard/semantic-match`)**: Evaluates natural-language queries or skill stacks against verified students' verified projects, certifications, internships, and publications using `rank_candidates_hybrid` (BM25Okapi + word/char TF-IDF cosine similarity blended with composite score), filterable by `program`, `branch`, and `batch`.

---

## 6. Local NLP & Document-Intelligence Pipeline (`services/nlp/`)

All local NLP modules live in [backend/app/services/nlp/](../backend/app/services/nlp/) and execute deterministically on CPU:

| Module | Responsibilities & Key Functions | Wired Into |
| :--- | :--- | :--- |
| **`document_extractor.py`** | Native PDF text extraction via `PyMuPDF` (`MAX_NATIVE_PDF_PAGES = 20`) + bounded `RapidOCR` fallback (`MAX_OCR_PAGES = 3`, `OCR_DPI = 150`, `DEFAULT_MIN_OCR_CHARS = 40`, `MAX_EXTRACTED_PROMPT_CHARS = 4000`). Deterministic mock decoding when `NLP_BACKEND=mock`. | `CertificateEvaluator`, `HackathonEvaluator`, `InternshipEvaluator`, `uploads.py`, `OpenAICompatibleProvider` |
| **`document_forensics.py`** | Zero-LLM `analyze_document_forensics_async` returning `ForensicReport` (`tamper_risk_score`, `forensic_flags`, `extracted_urls`, `qr_payloads`, `metadata`, `prompt_summary`). Inspects PDF metadata/incremental revisions (suspicious editors like Canva, Photoshop, GIMP, iLovePDF, Smallpdf), font-span & opaque whiteout overlaps on sensitive lines, hyperlinks & QR codes via `cv2.QRCodeDetector`, image EXIF/Software tags, JPEG Error Level Analysis (`_compute_jpeg_ela_metrics`), and local Laplacian sharpness variance outliers (`_compute_laplacian_sharpness_metrics`). | `CertificateEvaluator`, `InternshipEvaluator`, `POST /api/v1/uploads/document` |
| **`name_matching.py`** | `compute_name_similarity` & `compute_name_similarity_details` using `rapidfuzz` (`JaroWinkler`, `token_set_ratio`, `token_sort_ratio`) + OCR-digit variant expansion (`0/1/5`) + phonetic/consonant-skeleton matching and placeholder rejection (`is_placeholder_name`). | `CertificateEvaluator`, `HackathonEvaluator`, `InternshipEvaluator`, `PublicationEvaluator` |
| **`skill_extractor.py`** | Canonical tech-skill normalization (`CANONICAL_SKILL_ALIASES` + `rapidfuzz`), credential ID extraction (`extract_credential_ids`), and organization extraction (`extract_organizations`). | `EvaluationResult.detected_tech_stack` via `canonical_skills` (`evaluators/base.py`) |
| **`readme_alignment.py`** | `compute_readme_code_alignment` combining `BM25Okapi`, TF-IDF cosine similarity, and symbol/import coverage against AST signals. | `ProjectEvaluator` |
| **`text_similarity.py`** | Character 3-gram Jaccard (`compute_jaccard_3gram`), pairwise word+char TF-IDF cosine, `find_near_duplicates`, and `rank_candidates_hybrid` (BM25 + TF-IDF). | `uploads.py` (near-duplicate upload blocking), `POST /api/v1/leaderboard/semantic-match` |

- **Project AST Signals (`GitHubCrawler.extract_ast_signals`)**: In [github_crawler.py](../backend/app/services/evaluators/github_crawler.py), sampled `.py` files are parsed with Python's `ast.parse` to extract function/async/class counts, `try/except` blocks, docstring & type-annotation coverage, imported libraries, symbol names, and docstrings before feeding `readme_alignment.py` and the LLM prompt in [project_evaluator.py](../backend/app/services/evaluators/project_evaluator.py).
- **Upload Dedup & Forensics ([uploads.py](../backend/app/api/v1/uploads.py))**: `POST /api/v1/uploads/document` validates MIME/size, blocks cross-student exact SHA-256 matches (including `Internship.lor_document_hash`) and near-duplicate extracted text (`409 Conflict`), runs `analyze_document_forensics_async`, and returns `tamper_risk_score`, `forensic_flags`, and `extracted_urls`.

---

## 7. Model-Agnostic LLM Gateway & 5 Domain Evaluators

- **Gateway ([backend/app/core/llm/](../backend/app/core/llm/))**:
  - `BedrockLLMProvider` ([bedrock_provider.py](../backend/app/core/llm/bedrock_provider.py)): AWS Bedrock Converse API.
  - `OpenAICompatibleProvider` ([openai_provider.py](../backend/app/core/llm/openai_provider.py)): Supports Ollama, vLLM, DeepSeek, Groq, and OpenAI; `generate_multimodal_json` extracts PDF text + rasterized page PNGs via `extract_document_content_async(..., include_page_images=True)` for vision-capable chat-completions endpoints.
  - `MockLLMProvider` ([mock_provider.py](../backend/app/core/llm/mock_provider.py)): Deterministic offline responses for tests.
- **5 Evaluators ([backend/app/services/evaluators/](../backend/app/services/evaluators/))**: `ProjectEvaluator`, `CertificateEvaluator`, `HackathonEvaluator`, `InternshipEvaluator`, and `PublicationEvaluator`, each wrapping untrusted document/repo text in defensive delimiters.
- **Background Worker ([evaluation_worker.py](../backend/app/workers/evaluation_worker.py))**: Consumes `stream:evaluations` (`evaluators_group`), routes `>= 0.85` confidence (no fraud) to `VERIFIED`, `0.60–0.85` to `NEEDS_CLARIFICATION` (creating an `AchievementClarification` record), and `< 0.60` or `fraud_flag=True` to `FLAGGED_FOR_REVIEW`.

---

## 8. Hardened Internship, Job Offer & Proof-Stage Rules

Implemented across [models/achievements.py](../backend/app/models/achievements.py), [students.py](../backend/app/api/v1/students.py), [internship_evaluator.py](../backend/app/services/evaluators/internship_evaluator.py), and [scoring.py](../backend/app/services/scoring.py):

1. **Duplicate / Overlap Guard (`POST /api/v1/students/me/internships`)**: Checks `_is_overlapping_internship` across the student's existing entries (same normalized company + overlapping `start_date`/`end_date` window, or matching normalized role when dates are omitted) and returns `409 Conflict`.
2. **Proof-Stage Upgrade Endpoint (`PATCH /api/v1/students/me/internships/{id}/proof`)**: Lets students attach completion certificates, payslips, dates, `work_summary`, or an LOR to an existing entry, resetting status to `PENDING` and re-enqueueing AI evaluation.
3. **Evaluator Policy Gates (`InternshipEvaluator`)**:
   - **No-Document Hold**: Missing primary proof returns `0.0` pts (`NEEDS_CLARIFICATION`).
   - **Forensic & Letterhead Gates**: `tamper_risk_score >= 0.75` (primary or LOR) triggers `fraud_flag=True` (`0.0` pts); `0.40 <= score < 0.75`, `is_official_letterhead=False`, company mismatch (`< 0.55`), duration inflation (`> 2x` verified), or unverified issuer without URL/QR holds at `0.0` pts (`NEEDS_CLARIFICATION`).
   - **`job_offer` Branch**: Requires verified `ctc_annual` or formal compensation terms (`offer_terms_verified` / OCR markers); non-technical roles are capped at Tier 4 (`<= 15.0` pts).
   - **Offer-Letter-Only Hold (`entry_type == "internship"`)**: Entries at `proof_stage == "offer_letter"` (or matching offer-only OCR markers without completion markers) without a verified LOR are held at `0.0` pts (`offer_letter_only_hold=True`, `NEEDS_CLARIFICATION`).
   - **Stipend Bypass Removed**: Declaring `stipend_monthly > 0` when the proof shows no verified stipend triggers `stipend_mismatch` (`0.0` pts, `NEEDS_CLARIFICATION`). Verified paid internships receive a `+5.0` boost (capped at `50.0`).
   - **Unpaid Cap & LOR / Work-Summary Merit Upgrade**: Fee-based programs are capped at `5.0` pts (`fee_based_program=True`). Unpaid joining/completion proofs default to a `5.0–6.0` pt cap (`unpaid_cap_applied=True`), unless upgraded via a verified LOR (`+4.0` bonus) and/or a substantive `work_summary` ($\ge 120$ chars, $\ge 15$ words, $\ge 12$ unique words, $\ge 0.35$ lexical diversity, weighted by LLM `work_impact_score` `0.0–16.0`), up to `MAX_UNPAID_MERIT_SCORE = 22.0` pts.
4. **Scoring Deduplication**: `ScoringEngine.calculate_internships_score` deduplicates verified entries by normalized company + overlapping date interval (or normalized company + role if undated), keeps the highest-scoring entry per group, and applies `0.70` rank-ordered geometric decay before saturation ($K = 60.0$).

---

## 9. Admin Triage, Analytics, Placement Export & Frontend UI

- **Student UI**: [AddAchievementModal.tsx](../frontend/src/components/student/AddAchievementModal.tsx) supports `entry_type` (`internship` | `job_offer`), `proof_stage`, `start_date`/`end_date`, `ctc_annual`, `work_summary`, and optional LOR upload; [ScorecardModal.tsx](../frontend/src/components/student/ScorecardModal.tsx) renders forensic metrics/URLs/QR payloads and policy badges (`Offer-Letter Hold`, `Unpaid Cap (5–6 pts)`, `LOR Verified`).
- **Admin UI & Endpoints**:
  - [AdminTriageQueueTab.tsx](../frontend/src/components/admin/AdminTriageQueueTab.tsx) & [StudentInspectionModal.tsx](../frontend/src/components/admin/StudentInspectionModal.tsx) display forensic risk, flags, URLs/QR payloads, LOR links, work summaries, and cap/hold badges, backed by `GET /api/v1/admin/triage/queue` and `POST /api/v1/admin/triage/{category}/{id}/action` in [admin.py](../backend/app/api/v1/admin.py).
  - [AnalyticsDashboardTab.tsx](../frontend/src/components/admin/AnalyticsDashboardTab.tsx) consumes `/api/v1/analytics/*` ([analytics.py](../backend/app/api/v1/analytics.py)).
  - [AdminExportPage.tsx](../frontend/src/pages/AdminExportPage.tsx) streams filtered CSV candidate rosters from `GET /api/v1/export/students/csv` ([export.py](../backend/app/api/v1/export.py)).

---

## 10. Event-Driven Evaluation Lifecycle

```mermaid
sequenceDiagram
    autonumber
    actor Student as Student
    participant UI as React 19 UI
    participant API as FastAPI Gateway
    participant NLP as Local NLP & Forensics
    participant Stream as Redis Stream (stream:evaluations)
    participant Worker as EvaluationWorker
    participant AI as Evaluators & LLM Gateway
    participant PG as PostgreSQL 16
    participant Score as ScoringEngine
    participant Redis as Redis 7 (ZSET & Pub/Sub)
    participant WS as WebSocket Clients

    Student->>UI: Upload proof document (PDF/image + optional LOR)
    UI->>API: POST /api/v1/uploads/document
    API->>NLP: SHA-256 + near-dup check + forensics
    NLP-->>API: DocumentUploadResponse (path, hash, tamper_risk, flags, URLs)
    Student->>UI: Submit achievement or PATCH /internships/{id}/proof
    UI->>API: POST /api/v1/students/me/{type}
    API->>PG: Persist achievement (status = PENDING)
    API->>Stream: XADD stream:evaluations
    API-->>UI: HTTP 201 / 200

    Stream->>Worker: XREADGROUP (evaluators_group)
    Worker->>PG: Load achievement & profile
    Worker->>AI: Run domain evaluator (NLP + AST/forensics + LLM + policy gates)
    AI-->>Worker: EvaluationResult (tier, score, confidence, fraud_flag, metadata)

    alt Confidence >= 0.85 and not fraud_flag
        Worker->>PG: Set VERIFIED & score_awarded
        Worker->>Score: recalculate_student_score(student_id)
        Score->>PG: Dedup + 0.70 decay + saturation update
        Score->>Redis: ZADD leaderboard:{dimension} & PUBLISH leaderboard:events
        Redis->>API: Forward event to WS /api/v1/leaderboard/ws
        API->>WS: Update live table & scorecard
    else fraud_flag or Confidence < 0.60
        Worker->>PG: Set FLAGGED_FOR_REVIEW
    else 0.60 <= Confidence < 0.85 or Policy Hold
        Worker->>PG: Set NEEDS_CLARIFICATION + insert achievement_clarifications
    end
    Worker->>Stream: XACK stream:evaluations
```

---

## 11. Configuration, CI/CD & Test Suite Map

- **Key Settings ([backend/app/core/config.py](../backend/app/core/config.py))**:
  - Core: `ENVIRONMENT` (`development` | `production`), `DATABASE_URL`, `REDIS_URL`, `SECRET_KEY`, `ACCESS_TOKEN_EXPIRE_MINUTES` (60), `REFRESH_TOKEN_EXPIRE_DAYS` (7), `UPLOAD_DIR`, `MAX_UPLOAD_SIZE_BYTES` (10 MB).
  - LLM: `LLM_PROVIDER` (`bedrock` | `ollama` | `openai_compatible` | `mock`), `LLM_REPO_MODEL`, `LLM_DOC_MODEL`, `LLM_BASE_URL`, `LLM_API_KEY`, `AWS_REGION`.
  - NLP/OCR: `NLP_BACKEND` (`local` | `mock`), `OCR_ENGINE` (`rapidocr`), `ENABLE_LOCAL_OCR` (`True`), `NLP_MIN_OCR_CHARS` (`40`).
  - Worker: `EVALUATION_STREAM_KEY` (`stream:evaluations`), `EVALUATION_CONSUMER_GROUP` (`evaluators_group`), `WORKER_CONCURRENCY` (`3`), `AI_AUTO_APPROVE_THRESHOLD` (`0.85`).
- **CI/CD ([.github/workflows/deploy-ec2.yml](../.github/workflows/deploy-ec2.yml))**: Uses **Node.js 24** (`actions/setup-node@v7`), runs `npm ci`, `npm run lint` (`oxlint`), `npm run format:check` (`prettier`), `ENVIRONMENT=production npm run build`, and backend `ruff check .` via `uv` before deploying over SSH to EC2.
- **Test Suite ([backend/tests/](../backend/tests/))**: **39 test files** (`253` test functions / `296` collected parametrized test cases) defaulting to `LLM_PROVIDER=mock` in `conftest.py` for offline execution via `make test` or `cd backend && uv run pytest -vv`.

---

## 12. Developer Playbook: How to Extend & Maintain

```bash
make check   # Backend Ruff + Pytest + Frontend Oxlint + Prettier + Vite build
make test    # Backend pytest suite
make lint    # Backend Ruff + Frontend Oxlint/Prettier
```

- **Add a Domain Evaluator**: Subclass `BaseEvaluator` in `backend/app/services/evaluators/`, integrate relevant `services/nlp/` checks, wrap untrusted text in delimiters, and register in `EVALUATOR_REGISTRY` inside `backend/app/workers/evaluation_worker.py`.
- **Add a Platform Provider**: Subclass `BasePlatformProvider` in `backend/app/services/platforms/` and register it in [registry.py](../backend/app/services/platforms/registry.py).
- **Inspect Redis State**:
  ```bash
  docker compose exec redis redis-cli
  XPENDING stream:evaluations evaluators_group
  ZREVRANGE leaderboard:overall 0 9 WITHSCORES
  ZREVRANK leaderboard:overall "<student-uuid>"
  ```
