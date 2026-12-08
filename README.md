<p align="center">
  <img src="./assets/readme/hero.svg" width="100%" alt="Student Leaderboard System — Anti-gaming, multi-dimensional student ranking engine with Redis Sorted Sets and live WebSocket sync">
</p>

<p align="center">
  <a href="#quickstart"><img src="https://img.shields.io/badge/FastAPI-0.111+-009688?style=flat-square&logo=fastapi&logoColor=white" alt="FastAPI"></a>
  <a href="#quickstart"><img src="https://img.shields.io/badge/React-19.3-61DAFB?style=flat-square&logo=react&logoColor=black" alt="React 19"></a>
  <a href="#quickstart"><img src="https://img.shields.io/badge/PostgreSQL-16-4169E1?style=flat-square&logo=postgresql&logoColor=white" alt="PostgreSQL 16"></a>
  <a href="#quickstart"><img src="https://img.shields.io/badge/Redis-7.0-DC382D?style=flat-square&logo=redis&logoColor=white" alt="Redis 7"></a>
  <a href="#quickstart"><img src="https://img.shields.io/badge/TailwindCSS-v4-38BDF8?style=flat-square&logo=tailwindcss&logoColor=white" alt="Tailwind v4"></a>
  <a href="#verification--testing"><img src="https://img.shields.io/badge/Tests-39%20Suites%20%28296%20Cases%29-10B981?style=flat-square&logo=pytest&logoColor=white" alt="39 Pytest Suites (296 Collected Cases)"></a>
  <a href="#verification--testing"><img src="https://img.shields.io/badge/Linter-Oxlint%20%2B%20Ruff-blueviolet?style=flat-square" alt="Oxlint + Ruff"></a>
</p>

---

## What It Is

**Student Leaderboard** (`StudentRank`) is an institutional talent evaluation and placement discovery platform for engineering universities. It evaluates students across **coding platforms (GitHub + LeetCode)**, **academics (CGPA)**, and **8 normalized achievement domains** (projects, hackathons, certifications, internships & job offers, publications, workshops, leadership roles, and MOOCs), producing a transparent, anti-gaming composite score.

---

## Key Capabilities

### 1. Anti-Gaming Saturation & Rank-Ordered Geometric Decay
* **Exponential Saturation ($S(x) = 100(1 - e^{-x/K})$)**: Every achievement category uses calibrated saturation curves ($K = 45$ to $70$) so volume spam cannot outrank substantive work.
* **Geometric Decay ($\gamma = 0.70$) for Projects & Internships**: Verified projects and deduplicated internship/job-offer entries are sorted descending by awarded points and weighted by $0.70^r$, protecting flagship work regardless of upload order.
* **Internship Company & Date Deduplication**: `ScoringEngine` merges verified internship entries sharing the same normalized company and overlapping date windows (or matching company + role when undated), keeping only the highest-scoring entry per group.

### 2. Local NLP, Document Intelligence & Tamper Forensics (`backend/app/services/nlp/`)
Before invoking any multimodal LLM, uploaded proofs and repositories pass through a deterministic, CPU-only local pipeline:
* **PDF Extraction & Bounded OCR (`document_extractor.py`)**: Extracts native text with `PyMuPDF` (up to 20 pages) and falls back to bounded `RapidOCR` (`rapidocr-onnxruntime`, up to 3 pages at 150 DPI) when native text is below `NLP_MIN_OCR_CHARS` (40). Wired into `CertificateEvaluator`, `HackathonEvaluator`, `InternshipEvaluator`, `uploads.py`, and `OpenAICompatibleProvider` (feeding extracted text + rasterized page PNGs for reliable PDF multimodal handling).
* **Multi-Signal Document Forensics (`document_forensics.py`)**: Scores tampering risk (`0.0–1.0`) using PDF metadata/revision checks (flagging editors such as Canva, Photoshop, GIMP, iLovePDF, Smallpdf), font-span & opaque whiteout overlap checks on sensitive lines, JPEG Error Level Analysis (ELA) & local Laplacian sharpness variance outliers, and hyperlink/QR payload extraction via `cv2.QRCodeDetector`. Wired into `CertificateEvaluator`, `InternshipEvaluator`, and `POST /api/v1/uploads/document`.
* **Fuzzy, OCR-Tolerant & Phonetic Name Matching (`name_matching.py`)**: Combines `rapidfuzz` Jaro-Winkler, token-set, and token-sort ratios with OCR-digit normalization (`0/1/5`) and phonetic/consonant-skeleton matching across `CertificateEvaluator`, `HackathonEvaluator`, `InternshipEvaluator`, and `PublicationEvaluator`.
* **Canonical Skill & Credential Normalization (`skill_extractor.py`)**: Normalizes free-text tech stacks (`EvaluationResult.detected_tech_stack` via `canonical_skills`) and extracts credential IDs and issuing organizations.
* **AST & README Alignment (`readme_alignment.py` + `GitHubCrawler.extract_ast_signals`)**: Uses Python `ast.parse` structural signals (functions, async functions, classes, `try/except`, docstring/type coverage, imports, symbols) and `BM25Okapi` + TF-IDF cosine alignment in `ProjectEvaluator`.
* **Near-Duplicate Blocking & Semantic Search (`text_similarity.py`)**: Blocks cross-student exact SHA-256 and near-duplicate proof uploads in `uploads.py` (`409 Conflict`), and powers `POST /api/v1/leaderboard/semantic-match` for hybrid BM25 + TF-IDF recruiter/JD portfolio search.

### 3. Hardened Internship, Job Offer & Proof-Stage Policy
* **Extended Data Model (`9d6be4c5f3a2`)**: `Internship` tracks `entry_type` (`internship` | `job_offer`), `proof_stage`, `start_date`/`end_date`, `ctc_annual`, `work_summary`, and optional LOR document provenance (`lor_document_path`, `lor_document_hash`, `lor_document_mime_type`).
* **Anti-Gaming Policy Gates (`InternshipEvaluator`)**:
  * **No-Document Hold**: Missing primary proof scores `0.0` pts (`NEEDS_CLARIFICATION`).
  * **Offer-Letter-Only Hold**: Internship submissions at `offer_letter` stage (or with offer-only OCR markers) without a verified LOR are held at `0.0` pts (`NEEDS_CLARIFICATION`) until joining/completion proof is attached via `PATCH /api/v1/students/me/internships/{id}/proof`.
  * **Stipend Bypass Removed**: Declaring `stipend_monthly > 0` without document verification triggers `stipend_mismatch` (`0.0` pts) instead of awarding paid credit.
  * **Unpaid Cap & LOR/Work-Summary Merit Upgrade**: Unpaid joining/completion proofs are capped at `5.0–6.0` pts (fee-based programs at `5.0` pts), with a merit upgrade up to `22.0` pts when backed by a verified LOR (`+4.0` bonus) and/or a substantive technical `work_summary` ($\ge 120$ chars, lexical diversity check).
  * **Job Offers & Overlap Guard**: `job_offer` entries verify annual CTC or formal compensation terms; same-student overlapping company/date submissions return `409 Conflict`.

### 4. Multi-Dimensional Leaderboard, Formula Governance & Admin Triage
* **4 Leaderboard Views & Cohort Filters**: Overall, Coding, Academics, and Innovation rankings backed by Redis Sorted Sets (`leaderboard:{dimension}`) with PostgreSQL fallback, Top-3 podium, sticky "My Rank" bar, and recruiter semantic search (`POST /api/v1/leaderboard/semantic-match`).
* **Real-Time Live Sync**: Score changes publish to Redis Pub/Sub channel `leaderboard:events` and stream over WebSocket (`/api/v1/leaderboard/ws`).
* **Dynamic Formula Weights & Placement Export**: Admins adjust the 9 formula weights (enforcing a strict `100.0%` sum), inspect department/batch analytics (`/api/v1/analytics/*`), and stream filtered CSV shortlists (`GET /api/v1/export/students/csv`).
* **Human-in-the-Loop Triage & Forensics UI**: `AddAchievementModal.tsx`, `ScorecardModal.tsx`, `AdminTriageQueueTab.tsx`, and `StudentInspectionModal.tsx` expose entry types, proof stages, work summaries, LOR upload dropzones, forensic flags/URLs/QR payloads, and policy badges (`Offer-Letter Hold`, `Unpaid Cap (5–6 pts)`, `LOR Verified`).

---

## System Architecture

<p align="center">
  <img src="./assets/readme/architecture.svg" width="100%" alt="Student Leaderboard System Architecture Diagram">
</p>

See [`docs/Student Evaluation Platform Architecture.mmd`](docs/Student%20Evaluation%20Platform%20Architecture.mmd) for the live Mermaid architecture diagram.

1. **Client Tier (React 19 + Vite 8 + Tailwind CSS v4)**: Warm Notion paper-calm UI (`#f6f5f4` canvas, `#e6e6e6` borders) across `/`, `/leaderboard`, `/student`, `/admin`, and `/admin/export`.
2. **API Gateway Tier (FastAPI)**: Async REST endpoints (`/api/v1/*`) with OAuth2 Bearer JWT auth (plus 1-click Swagger form login at `/api/v1/auth/token`), role guards (`STUDENT` vs `ADMIN`), and WebSocket gateway (`/api/v1/leaderboard/ws`).
3. **Evaluation, NLP & Scoring Tier (Python 3.12)**: Redis Streams worker (`stream:evaluations`, group `evaluators_group`), `services/nlp/` local extraction/forensics/similarity modules, 5 domain evaluators, model-agnostic `BaseLLMClient` (`BedrockLLMProvider`, `OpenAICompatibleProvider`, `MockLLMProvider`), GitHub/LeetCode platform sync, and `ScoringEngine`.
4. **Data, Cache & Storage Tier**: PostgreSQL 16 (`asyncpg` + Alembic), Redis 7 (`ZSET` rank indices, Streams, Pub/Sub), and quarantined local document storage (`backend/uploads/`).

---

## Quickstart

### Prerequisites
* [Docker & Docker Compose](https://docs.docker.com/get-docker/)
* [Python 3.12+](https://www.python.org/) with [`uv`](https://github.com/astral-sh/uv)
* [Node.js 24+](https://nodejs.org/) with `npm`

### Method A: Local Development with Hot-Reload (Recommended)

```bash
cp .env.example .env
make db-up       # Starts PostgreSQL 16 (5432) and Redis 7 (6379)
make backend     # Runs FastAPI at http://localhost:8000 (Swagger at /docs)
make frontend    # Runs React 19 + Vite at http://localhost:5173
```

### Method B: Fully Containerized Stack

```bash
docker compose --profile full up --build -d
```

---

## Demo Credentials

The database initializes with sample data via `backend/app/core/init_db.py`:

| Role | Email | Password | Capabilities |
| :--- | :--- | :--- | :--- |
| **Administrator** | `admin@university.edu` | `AdminSecretPassword123!` | Student verification, triage queue, formula weights, analytics, CSV export |
| **Demo Student** | `demo_student@university.edu` | `SecurePassword123!` | Portfolio across 8 achievement domains, GitHub/LeetCode sync, scorecards |

---

## Useful Commands

```bash
make help        # Display available commands
make db-up       # Start PostgreSQL and Redis containers
make db-down     # Stop PostgreSQL and Redis containers
make db-status   # Inspect container status
make db-logs     # Follow database logs
make backend     # Run FastAPI with uvicorn --reload
make frontend    # Run Vite dev server
make check       # Run backend Ruff + Pytest and frontend Oxlint + Prettier + Vite build
make test        # Run backend pytest suite
make lint        # Run backend Ruff and frontend Oxlint/Prettier checks
```

---

## Verification & Testing

* **CI/CD Pipeline (`.github/workflows/deploy-ec2.yml`)**: Runs on pushes to `main` using **Node.js 24** (`npm ci && npm run lint && npm run format:check && ENVIRONMENT=production npm run build`) and **Ruff** (`ruff check .`) before deploying to AWS EC2 over SSH.
* **Backend Test Suite (`backend/tests/`)**: **39 test files** (`253` test functions / `296` parametrized test cases) running offline against `MockLLMProvider` (`LLM_PROVIDER=mock`), covering:
  * Auth, security, dependencies, models, schemas, and production logging (`test_auth.py`, `test_security.py`, `test_deps.py`, `test_models.py`, `test_schemas.py`, `test_production_env_and_logging.py`)
  * Scoring engine, integration, and API (`test_scoring_engine.py`, `test_scoring_integration.py`, `test_scoring_api.py`)
  * Evaluators & GitHub crawler AST signals (`test_project_evaluator.py`, `test_github_crawler.py`, `test_certificate_evaluator.py`, `test_hackathon_evaluator.py`, `test_internship_evaluator.py`, `test_publication_evaluator.py`)
  * Local NLP & document forensics (`test_document_extractor.py`, `test_document_forensics.py`, `test_name_matching.py`, `test_skill_extractor.py`, `test_readme_alignment.py`, `test_text_similarity.py`, `test_nlp_config.py`)
  * Uploads, deduplication, internship proof stages, triage, and worker (`test_uploads_api.py`, `test_upload_dedup_and_internship_api.py`, `test_triage_clarification.py`, `test_evaluation_worker.py`, `test_redis_streams.py`, `test_llm_gateway.py`, `test_bedrock_client.py`)
  * Leaderboard, semantic search, WebSockets, platforms, analytics, and CSV export (`test_leaderboard_api.py`, `test_semantic_leaderboard.py`, `test_websockets.py`, `test_platform_providers.py`, `test_students_me.py`, `test_achievements.py`, `test_admin.py`, `test_analytics_api.py`, `test_export_api.py`, `test_health.py`)

---

## API Reference Overview

| Endpoint | Method | Role | Description |
| :--- | :---: | :---: | :--- |
| `/api/v1/auth/login` | `POST` | Public | Authenticate student or admin and receive JWT token pair |
| `/api/v1/auth/token` | `POST` | Public | OAuth2 form-encoded login for 1-click Swagger UI authorization |
| `/api/v1/uploads/document` | `POST` | Student | Upload proof (MIME/size check, SHA-256 + near-dup check, local forensics) |
| `/api/v1/uploads/document/{student_id}/{filename}` | `GET` | Authenticated | Tenant-isolated document retrieval |
| `/api/v1/students/me/internships/{id}/proof` | `PATCH` | Student | Attach completion proof, LOR, dates, or work summary & re-evaluate |
| `/api/v1/students/me/{category}/{id}/clarifications` | `GET/POST` | Student | View or reply to AI clarification inquiries |
| `/api/v1/leaderboard` | `GET` | Public | Paginated rankings with dimension, cohort, and shortlist filters |
| `/api/v1/leaderboard/podium` | `GET` | Public | Enriched top-3 students for podium presentation |
| `/api/v1/leaderboard/rank/me` | `GET` | Student | Logged-in student's live rank, cohort total, and point delta |
| `/api/v1/leaderboard/students/{id}/public` | `GET` | Authenticated | Verified public showcase profile without exposing private email |
| `/api/v1/leaderboard/semantic-match` | `POST` | Public | Hybrid BM25 + TF-IDF semantic search over verified student portfolios |
| `/api/v1/scoring/breakdown/me` | `GET` | Student | Transparent score breakdown across all evaluated dimensions |
| `/api/v1/scoring/weights` | `POST` | Admin | Save new 9-parameter formula weights (must sum to 100%) |
| `/api/v1/admin/triage/queue` | `GET` | Admin | Pending queue of flagged and clarification-needed achievements |
| `/api/v1/admin/triage/{category}/{id}/action` | `POST` | Admin | Approve (with optional score override), request clarification, or reject |
| `/api/v1/analytics/dashboard` | `GET` | Admin | Combined branch, batch, and score distribution analytics |
| `/api/v1/export/students/csv` | `GET` | Admin | Stream filtered CSV of verified students for placement drives |
| `/api/v1/leaderboard/ws` | `WS` | Public | Real-time WebSocket stream for live rank and evaluation updates |

---

## Institutional Documentation

* **[Product Specification](PRODUCT.md)**: Target users, positioning, operating context, and UI principles.
* **[Core Need & Proposed Solution](docs/CORE_NEED_AND_SOLUTION.md)**: Institutional rationale, anti-gaming math, forensics & policy design, and stakeholder impact.
* **[Engineering Handoff Guide](docs/HANDOFF.md)**: Technical architecture, sprint history, module map, config reference, and developer playbook.
* **[Architecture Diagram](docs/Student%20Evaluation%20Platform%20Architecture.mmd)**: End-to-end Mermaid system diagram.

---

## License

Distributed under the [MIT License](LICENSE).
