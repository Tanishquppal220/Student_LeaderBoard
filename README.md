<p align="center">
  <img src="./assets/readme/hero.svg" width="100%" alt="Student Leaderboard — Anti-gaming student ranking platform with PyMuPDF and RapidOCR extraction, multi-signal tamper forensics, Colab-trained ONNX models, and Redis Sorted Sets">
</p>

<p align="center">
  <a href="#quickstart"><img src="https://img.shields.io/badge/FastAPI-0.111+-009688?style=flat-square&logo=fastapi&logoColor=white" alt="FastAPI"></a>
  <a href="#quickstart"><img src="https://img.shields.io/badge/React-19.3-61DAFB?style=flat-square&logo=react&logoColor=black" alt="React 19"></a>
  <a href="#quickstart"><img src="https://img.shields.io/badge/PostgreSQL-16-4169E1?style=flat-square&logo=postgresql&logoColor=white" alt="PostgreSQL 16"></a>
  <a href="#quickstart"><img src="https://img.shields.io/badge/Redis-7.0-DC382D?style=flat-square&logo=redis&logoColor=white" alt="Redis 7"></a>
  <a href="#why-it-is-different"><img src="https://img.shields.io/badge/ONNX%20Runtime-1.32%20(11.6%20MB)-005CED?style=flat-square&logo=onnx&logoColor=white" alt="ONNX Runtime 1.32"></a>
  <a href="#verification--testing"><img src="https://img.shields.io/badge/Tests-40%20Suites%20(314%20Cases)-10B981?style=flat-square&logo=pytest&logoColor=white" alt="40 Pytest Suites (314 Cases)"></a>
  <a href="#verification--testing"><img src="https://img.shields.io/badge/Linter-Oxlint%20%2B%20Ruff-blueviolet?style=flat-square" alt="Oxlint + Ruff"></a>
</p>

---

## What It Is

**Student Leaderboard** (`StudentRank`) is an institutional talent evaluation and placement discovery platform for engineering universities. It evaluates students across **coding platforms (GitHub + LeetCode)**, **academics (CGPA)**, and **8 normalized achievement domains** (projects, hackathons, certifications, internships & job offers, publications, workshops, leadership roles, and MOOCs)—screening every uploaded proof with local NLP, multi-signal tamper forensics, and Colab-trained ONNX models before any point hits the leaderboard.

---

## Why It Is Different

### 1. Anti-Gaming Saturation & Rank-Ordered Geometric Decay
* **Exponential Saturation ($S(x) = 100(1 - e^{-x/K})$)**: Every achievement domain uses calibrated saturation curves ($K = 45$ to $70$) so submitting dozens of minor certificates cannot outrank high-rigor work.
* **Geometric Decay ($\gamma = 0.70$) for Projects & Internships**: Verified projects and deduplicated internship/job-offer entries are sorted descending by awarded points and weighted by $0.70^r$, protecting flagship work regardless of upload order.
* **Company & Date-Overlap Deduplication**: `ScoringEngine` merges verified internship entries sharing the same normalized company and overlapping dates (or matching company + role when undated), keeping only the highest-scoring entry.

### 2. NLP, Forensics & Colab-Trained ONNX Pipeline (`backend/app/services/nlp/`)
Before invoking any cloud multimodal LLM, untrusted documents and repositories run locally on CPU:

| Module / Weight | Purpose & Method | Where Used |
| :--- | :--- | :--- |
| **`document_extractor.py`** | Native PDF text extraction via `PyMuPDF` ($\le 20$ pages) with conditional `RapidOCR` fallback ($< 40$ chars, $\le 3$ pages @ 150 DPI) | `uploads.py`, `CertificateEvaluator`, `HackathonEvaluator`, `InternshipEvaluator`, `OpenAICompatibleProvider` |
| **`document_forensics.py`** + **`tamper_clf.onnx`** (`0.57 MB`) | 24-feature tamper detector (PDF metadata/revisions, font-span swaps, whiteouts, JPEG ELA, Laplacian blur with NumPy fallback if `cv2` unavailable, QR/URL links) + calibrated HistGradientBoosting ONNX (`ECE = 0.0063`), blended `0.75 * heuristic + 0.25 * onnx` | `uploads.py`, `CertificateEvaluator`, `InternshipEvaluator` |
| **`text_classifiers.py`** + **`nlp_guard_and_substance.onnx`** (`10.83 MB` INT8) | Colab-trained `google/bert_uncased_L-4_H-256_A-4` dual-head classifier + pure-Python `WordPieceTokenizer` (`30,522` vocab): screens prompt injections (`Macro-F1 = 0.9697`, `PR-AUC = 0.9937` on `deepset` + `safe-guard` + domain data) and internship `work_summary` substance (`overall_macro_f1 = 0.9849`) | `ProjectEvaluator`, `InternshipEvaluator` |
| **`name_matching.py`** | `rapidfuzz` (`token_set`, `token_sort`, `JaroWinkler`) + OCR homoglyph variants (`0/1/5`) + NFKD + phonetic skeleton matching | `CertificateEvaluator`, `HackathonEvaluator`, `InternshipEvaluator`, `PublicationEvaluator` |
| **`skill_extractor.py`** | Regex credential ID/org extraction + alias dictionary + `86.0` fuzzy canonicalization with short-token guards (`go`, `c`, `r`) | `EvaluationResult.detected_tech_stack` via `canonical_skills` (`evaluators/base.py`) |
| **`readme_alignment.py`** + **`extract_ast_signals`** | Python `ast.parse` symbol/docstring/type-hint graph + identifier splitting + `BM25Okapi` & bigram TF-IDF alignment | `GitHubCrawler`, `ProjectEvaluator` |
| **`text_similarity.py`** | Word `(1,2)` + char `wb(3,5)` TF-IDF + 3-gram Jaccard near-duplicate blocking ($\ge 0.88$) and hybrid BM25 + TF-IDF candidate search (`alpha = 0.6`) | `uploads.py`, `POST /api/v1/leaderboard/semantic-match` |

> **Model note:** `tamper_clf.onnx` was trained on 2,530 programmatic PDF/image samples (because `Scam-AI/AIForge-Doc-v1` is gated on Hugging Face), so it is combined with the deterministic heuristic detector (`0.75 * heuristic + 0.25 * onnx`) rather than used standalone.

### 3. Hardened Internship, Job Offer & Proof-Stage Policy
* **Extended Data Model (`9d6be4c5f3a2`)**: `Internship` tracks `entry_type` (`internship` | `job_offer`), `proof_stage`, `start_date`/`end_date`, `ctc_annual`, `work_summary`, and optional Letter of Recommendation (`lor_document_*`).
* **Strict Verification Gates (`InternshipEvaluator`)**:
  * **No-Document & Offer-Letter-Only Holds**: Missing proof or `offer_letter`-only internships (without joining/completion proof or a verified LOR) are held in `NEEDS_CLARIFICATION` at `0.0` pts until updated via `PATCH /api/v1/students/me/internships/{id}/proof`.
  * **Stipend Verification**: Self-declared `stipend_monthly > 0` without document confirmation triggers `stipend_mismatch` (`0.0` pts).
  * **Unpaid Cap & LOR / Work-Summary Merit Path**: Unpaid joining/completion proofs cap at `5.0–6.0` pts (fee-based programs at `5.0` pts), unlocking up to `22.0` pts only when backed by a forensically clean LOR (`+4.0`) and/or a substantive technical `work_summary` verified by `nlp_guard_and_substance.onnx`.
  * **Job Offers & Overlap Guard**: `job_offer` entries verify CTC/compensation terms without internship completion gates; overlapping company/date entries for the same student return `409 Conflict`.

### 4. Real-Time Leaderboard, Formula Governance & Triage UI
* **4 Leaderboard Dimensions & Live WebSocket Sync**: Overall, Coding, Academics, and Innovation backed by Redis Sorted Sets (`leaderboard:{dimension}`), Redis Pub/Sub (`leaderboard:events`), and WebSockets (`/api/v1/leaderboard/ws`).
* **Admin Governance & Forensics Triage**: Dynamic 9-weight formula sliders (summing to `100.0%`), branch/batch analytics, streaming placement CSV export, and forensics/policy badges (`Offer-Letter Hold`, `Unpaid Cap`, `LOR Verified`, QR/URL links) in `ScorecardModal.tsx` and `AdminTriageQueueTab.tsx`.

---

## System Architecture

<p align="center">
  <img src="./assets/readme/architecture.svg" width="100%" alt="Student Leaderboard System Architecture — Client React 19, FastAPI Gateway, NLP/ONNX/Scoring Engines, and PostgreSQL/Redis Infrastructure">
</p>

* **Mermaid Source**: [`docs/Student Evaluation Platform Architecture.mmd`](docs/Student%20Evaluation%20Platform%20Architecture.mmd)
* **Interactive Visual Walkthrough (Dark Theme + Framer Motion)**: [`frontend/public/nlp-pipeline.html`](frontend/public/nlp-pipeline.html) (served at `/nlp-pipeline.html`)

---

## Quickstart

### Prerequisites
* [Docker & Docker Compose](https://docs.docker.com/get-docker/)
* [Python 3.12+](https://www.python.org/) with [`uv`](https://github.com/astral-sh/uv)
* [Node.js 24+](https://nodejs.org/) with `npm`

### Method A: Local Development with Hot-Reload (Recommended)

```bash
cp .env.example .env

# 1. Start PostgreSQL 16 (5432) and Redis 7 (6379)
docker compose up -d postgres redis

# 2. Run FastAPI backend at http://localhost:8000 (Swagger at /docs)
cd backend && uv run uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

# 3. In a second terminal, run React 19 + Vite at http://localhost:5173
cd frontend && npm run dev
```

### Method B: Fully Containerized Stack

```bash
cp .env.example .env
docker compose --profile full up --build -d
```

### Demo Credentials

Sample data initializes via `backend/app/core/init_db.py`:

| Role | Email | Password | Capabilities |
| :--- | :--- | :--- | :--- |
| **Administrator** | `admin@university.edu` | `AdminSecretPassword123!` | Student verification, forensics triage queue, formula weights, analytics, CSV export |
| **Demo Student** | `demo_student@university.edu` | `SecurePassword123!` | Portfolio across 8 domains, LOR/proof updates, GitHub/LeetCode sync, scorecards |

### Useful Commands

```bash
# Backend lint, migrations & tests
cd backend && uv run ruff check . && uv run pytest -v
cd backend && uv run alembic upgrade head

# Frontend lint, format check & production build
cd frontend && npm run lint && npm run format:check && npm run build

# Database containers
docker compose ps postgres redis
docker compose stop postgres redis
```

---

## Verification & Testing

* **Local Quality Gates**: Run `uv run ruff check .` and `uv run pytest` in `backend/`, and `npm run lint`, `npm run format:check`, and `ENVIRONMENT=production npm run build` in `frontend/`.
* **Backend Test Suite (`backend/tests/`)**: **40 test files** (**314 collected test cases**) running against `MockLLMProvider` (`LLM_PROVIDER=mock`) and real `onnxruntime` CPU inference:
  * **Colab ML & ONNX Models (`backend/ml/`)**: Reproducible training scripts (`train_tamper_colab.py`, `train_text_guard_colab.py`), metric reports (`backend/ml/reports/*.json`), and unit tests (`test_text_classifiers.py`, `test_document_forensics.py`).
  * **NLP, Forensics & Evaluators**: `test_document_extractor.py`, `test_name_matching.py`, `test_skill_extractor.py`, `test_readme_alignment.py`, `test_text_similarity.py`, `test_nlp_config.py`, `test_project_evaluator.py`, `test_github_crawler.py`, `test_certificate_evaluator.py`, `test_hackathon_evaluator.py`, `test_internship_evaluator.py`, `test_publication_evaluator.py`.
  * **API, Scoring, Streams & Integration**: `test_scoring_engine.py`, `test_scoring_integration.py`, `test_scoring_api.py`, `test_upload_dedup_and_internship_api.py`, `test_semantic_leaderboard.py`, `test_evaluation_worker.py`, `test_triage_clarification.py`, `test_leaderboard_api.py`, `test_websockets.py`, `test_auth.py`, `test_admin.py`, `test_analytics_api.py`, `test_export_api.py`, `test_health.py`.

---

## API Reference Overview

| Endpoint | Method | Role | Description |
| :--- | :---: | :---: | :--- |
| `/api/v1/auth/login` | `POST` | Public | Authenticate student or admin and receive JWT token pair |
| `/api/v1/auth/token` | `POST` | Public | OAuth2 form-encoded login for 1-click Swagger UI authorization |
| `/api/v1/uploads/document` | `POST` | Student | Upload proof (MIME/size check, SHA-256 + near-dup block, OCR & forensics) |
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

## Documentation

* **[Interactive Pipeline Visualizer](frontend/public/nlp-pipeline.html)**: Dark-theme animated walkthrough of all 6 background pipeline stages.
* **[Core Need & Proposed Solution](docs/CORE_NEED_AND_SOLUTION.md)**: Institutional rationale, anti-gaming math, and stakeholder impact.
* **[Product Specification](docs/PRODUCT.md)**: Target users, positioning, operating context, and UI principles.
* **[Design System](docs/DESIGN.md)**: Visual tokens, typography, layout rules, and component guidelines.
* **[Architecture Diagram (Mermaid)](docs/Student%20Evaluation%20Platform%20Architecture.mmd)**: End-to-end Mermaid system diagram.

---

## License

MIT License.
