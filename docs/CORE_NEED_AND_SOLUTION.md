# 🎯 Student Leaderboard System — Core Need & Proposed Solution

An institutional design whitepaper detailing the systemic challenges in university talent evaluation and the mathematical, NLP/forensic, and architectural solution engineered on `main`.

---

## 📑 Table of Contents
1. [Executive Summary](#1-executive-summary)
2. [The Core Need: Why Existing Methods Fail](#2-the-core-need-why-existing-methods-fail)
3. [The Proposed Solution: Engineering Architecture & Mechanics](#3-the-proposed-solution-engineering-architecture--mechanics)
   - [3.1 Anti-Gaming Saturation & Rank-Ordered Geometric Decay](#31-anti-gaming-saturation--rank-ordered-geometric-decay)
   - [3.2 The 9-Parameter Holistic Evaluation Matrix](#32-the-9-parameter-holistic-evaluation-matrix)
   - [3.3 Local NLP, Document Forensics & Hardened Proof Policies](#33-local-nlp-document-forensics--hardened-proof-policies)
   - [3.4 Institutional Governance & Verification Quarantine](#34-institutional-governance--verification-quarantine)
   - [3.5 Sub-Millisecond Redis ZSET Ranking & Hybrid Semantic Search](#35-sub-millisecond-redis-zset-ranking--hybrid-semantic-search)
   - [3.6 Real-Time Live Sync (WebSockets + Pub/Sub)](#36-real-time-live-sync-websockets--pubsub)
   - [3.7 Dynamic Formula Control & Placement Export](#37-dynamic-formula-control--placement-export)
   - [3.8 Notion Paper-Calm Visual System](#38-notion-paper-calm-visual-system)
4. [Comparative Matrix: Traditional Evaluation vs Proposed Platform](#4-comparative-matrix-traditional-evaluation-vs-proposed-platform)
5. [Institutional Impact & Stakeholder Value](#5-institutional-impact--stakeholder-value)

---

## 1. Executive Summary

Higher education institutions face a talent discovery gap: **academic grades (CGPA) alone do not capture practical engineering capability**. Industry recruiters look for verified code contributions, algorithmic problem-solving, substantive projects, peer-reviewed research, and genuine corporate internships.

However, naive student leaderboards fail in two predictable ways:
1. **Gaming, Spam & Forgery**: Students inflate raw counts with trivial repos, duplicate filings, offer-letter-only claims, pay-to-intern certificates, or edited PDFs.
2. **Query & Screening Bottlenecks**: Heavy SQL sorting across unverified resumes collapses during campus placement drives.

The **Student Leaderboard System** (`StudentRank`) resolves both through:
- **Anti-gaming saturation math** ($S(x) = 100(1 - e^{-x/K})$) paired with **rank-ordered geometric decay ($\gamma = 0.70$)** and **internship company/date deduplication**.
- **Deterministic local NLP & document forensics** (`backend/app/services/nlp/`) running `PyMuPDF`/`RapidOCR`, multi-signal tamper detection, `rapidfuzz` + phonetic name matching, Python `ast.parse` + `BM25Okapi`/TF-IDF alignment, and cross-student SHA-256 + near-duplicate upload blocking.
- **Hardened internship & job-offer policy gates** requiring proof progression beyond offer letters, verifying declared stipends/CTCs, and capping unpaid internships unless backed by verified LORs and substantive technical work summaries.
- **Dual-tier PostgreSQL 16 + Redis 7 (`ZSET`, Streams, Pub/Sub)** architecture with sub-millisecond ranking, live WebSockets, and hybrid BM25 + TF-IDF recruiter semantic search (`POST /api/v1/leaderboard/semantic-match`).

---

## 2. The Core Need: Why Existing Methods Fail

```mermaid
flowchart TD
    subgraph TraditionalProblems ["The Four Failures of Traditional University Talent Evaluation"]
        P1["1. CGPA Myopia\nGrades ignore GitHub PRs, LeetCode, projects, and engineering depth"]
        P2["2. Metric Gaming & Proof Inflation\nEmpty commits, offer-only claims, unpaid/fee certs, and edited PDFs"]
        P3["3. Placement Chaos\nPlacement officers screen thousands of unverified resumes manually"]
        P4["4. Database Collapse\nHeavy multi-table SQL sorting fails during placement drives"]
    end

    TraditionalProblems --> Impact["Recruiter Distrust • Student Frustration • Discredited College Rankings"]
```

- **CGPA Myopia**: Classroom grades miss open-source engineering, algorithmic fluency, and hackathon execution.
- **Metric Gaming & Document Fraud**: Goodhart's Law turns raw counts into targets—commit spam, fork collecting, duplicate internship filings for the same stint, unverified stipends, and tampered PDFs.
- **Placement Cell Friction**: TPOs need instant, multi-criteria candidate shortlists (program, branch, batch, minimum CGPA, or natural-language skill/JD match) backed by audited evidence.
- **Scalability Bottlenecks**: Sorting multi-table joins directly in PostgreSQL degrades under concurrent traffic.

---

## 3. The Proposed Solution: Engineering Architecture & Mechanics

```mermaid
flowchart TB
    subgraph InputSources ["Verified Data Inputs & Local Pre-Checks"]
        GH["GitHub OAuth & Crawler\n(Repos, PRs, ast.parse, README alignment)"]
        LC["LeetCode GraphQL\n(Easy, Medium, Hard, Contests)"]
        AC["Academics\n(Verified University CGPA)"]
        PF["8 Achievement Domains\n(Uploads: SHA-256 + Near-Dup + Forensics)"]
    end

    subgraph SolutionCore ["Engineered Solution Core"]
        NLP["Local NLP & Forensics\n(PyMuPDF, RapidOCR, ELA/Laplacian, QR)"]
        AI["Async Redis Streams Evaluators\n(Model-Agnostic LLM + Policy Gates)"]
        SE["Anti-Gaming Scoring Engine\n(Saturation + 0.70 Decay + Dedup)"]
        REDIS["Redis 7 ZSET + Semantic Match\n(Sub-ms Rank + Hybrid BM25/TF-IDF)"]
        LIVE["Redis Pub/Sub + WebSockets\n(Live Broadcast & Rank Shifts)"]
    end

    subgraph StakeholderOutputs ["Stakeholder Outcomes"]
        StudentView["Student: Live Leaderboard, Podium, AI Scorecards & Proof Updates"]
        TPOView["Placement Officer: Filters, Semantic Search & Streaming CSV Export"]
        DeanView["Admin / Dean: Triage Forensics, Formula Sliders & Branch Analytics"]
    end

    InputSources --> NLP --> AI --> SE --> REDIS --> StakeholderOutputs
    SE --> LIVE --> StakeholderOutputs
```

### 3.1 Anti-Gaming Saturation & Rank-Ordered Geometric Decay
- **Exponential Saturation**: $S(x) = 100 \times (1 - e^{-x/K})$ with domain-calibrated constants ($K = 50$ to $70$) bounds volume spam asymptotically below `100.0`.
- **Rank-Ordered Geometric Decay ($\gamma = 0.70$)**: Both **Projects** and **Internships** sort verified entries descending by awarded points and weight them by $0.70^r$ ($1.0, 0.70, 0.49, \dots$). A student's flagship project or internship always receives 100% weight regardless of submission order.
- **Internship Company & Date Deduplication**: `ScoringEngine` ([scoring.py](../backend/app/services/scoring.py)) merges verified entries sharing a normalized company and overlapping date window (or matching company + role when undated), retaining only the highest-scoring record per group.

### 3.2 The 9-Parameter Holistic Evaluation Matrix

| Dimension | Evaluated Parameter | Data Provider / Validation Method |
| :--- | :--- | :--- |
| **Coding & Problem Solving** | **GitHub Contributions** | OAuth 2.0 API: public repos, stars, merged PRs, commits. |
| | **LeetCode Milestones** | LeetCode GraphQL: Easy/Medium/Hard counts, acceptance rate, contest rating. |
| **Academic Excellence** | **University CGPA** | Verified university CGPA (`0.00–10.00` scale). |
| | **MOOC Certifications** | Verified online courses (Coursera, edX, NPTEL) and technical certifications. |
| **Innovation & Research** | **Hackathon Placements** | Organizer prestige tiering and verified podium finishes. |
| | **Technical Projects** | Zero-disk GitHub crawl, Python `ast.parse` structural signals, `BM25Okapi`/TF-IDF README alignment, LLM rubric. |
| | **Research Publications** | Peer-reviewed papers with CrossRef DOI resolution. |
| **Leadership & Experience** | **Internships & Job Offers** | Proof-staged corporate documents, forensics, LOR/work-summary merit, verified stipend/CTC. |
| | **Campus Leadership & Workshops** | Verified student leadership roles and technical workshops. |

### 3.3 Local NLP, Document Forensics & Hardened Proof Policies
Implemented in [backend/app/services/nlp/](../backend/app/services/nlp/), [uploads.py](../backend/app/api/v1/uploads.py), [students.py](../backend/app/api/v1/students.py), and [internship_evaluator.py](../backend/app/services/evaluators/internship_evaluator.py):
- **Native PDF + Bounded OCR (`document_extractor.py`)**: Uses `PyMuPDF` (up to 20 pages) with bounded `RapidOCR` fallback (up to 3 pages at 150 DPI) when native text is below `NLP_MIN_OCR_CHARS` (40).
- **Multi-Signal Tamper Forensics (`document_forensics.py`)**: Inspects PDF metadata/revisions (flagging editors like Canva, Photoshop, GIMP, iLovePDF, Smallpdf), font-span & opaque whiteout overlaps, EXIF tags, JPEG ELA & Laplacian sharpness variance outliers, and hyperlinks/QR codes (`cv2.QRCodeDetector`). High tamper risk (`>= 0.75`) flags fraud (`0.0` pts); moderate risk (`0.40–0.75`) or missing letterhead holds for clarification.
- **Identity & Duplicate Protection (`name_matching.py`, `text_similarity.py`)**: Uses `rapidfuzz` (Jaro-Winkler, token-set, token-sort) + OCR-digit variants + phonetic matching for recipient names, and blocks cross-student exact SHA-256 and near-duplicate uploads (`409 Conflict`).
- **Hardened Internship & Job-Offer Rules**:
  - `Internship` supports `entry_type` (`internship` | `job_offer`), `proof_stage`, `start_date`/`end_date`, `ctc_annual`, `work_summary`, and LOR uploads (`9d6be4c5f3a2`).
  - Same-student overlapping company/date submissions are rejected (`409 Conflict`) in favor of `PATCH /api/v1/students/me/internships/{id}/proof`.
  - No-document submissions and offer-letter-only internships (without a verified LOR) are held at `0.0` pts (`NEEDS_CLARIFICATION`).
  - Declaring `stipend_monthly > 0` without proof verification triggers `stipend_mismatch` (`0.0` pts). Unpaid joining/completion proofs are capped at `5.0–6.0` pts (fee-based at `5.0` pts) unless upgraded by a verified LOR (`+4.0`) and/or substantive technical `work_summary` ($\le 22.0$ pts).

### 3.4 Institutional Governance & Verification Quarantine
- **Two-Phase Registration**: Self-registered students start with `is_verified = False`. They can build portfolios and preview private breakdowns, while public rankings, semantic search, analytics, and CSV exports include only verified profiles (`is_verified = True`).
- **Strict Achievement Gating**: Only `VERIFIED` achievements contribute points; `PENDING`, `PROCESSING`, `NEEDS_CLARIFICATION`, `FLAGGED_FOR_REVIEW`, and `REJECTED` items contribute `0.0` points.
- **Admin Audit & Triage**: Evaluators inspect documents, forensic flags, extracted URLs/QR payloads, and policy badges in [AdminTriageQueueTab.tsx](../frontend/src/components/admin/AdminTriageQueueTab.tsx) and [StudentInspectionModal.tsx](../frontend/src/components/admin/StudentInspectionModal.tsx).

### 3.5 Sub-Millisecond Redis ZSET Ranking & Hybrid Semantic Search
- **Redis Sorted Sets**: Verified students are indexed in dimension-specific Sorted Sets (`leaderboard:overall`, `leaderboard:coding`, `leaderboard:academics`, `leaderboard:innovation`) for $O(\log N + M)$ pagination (`ZREVRANGE`) and $O(\log N)$ rank lookups (`ZREVRANK`), with transparent PostgreSQL fallback.
- **Hybrid Semantic Search (`POST /api/v1/leaderboard/semantic-match`)**: Recruiters and placement teams can query verified student portfolios with natural-language job descriptions or skill stacks; `rank_candidates_hybrid` in [text_similarity.py](../backend/app/services/nlp/text_similarity.py) blends `BM25Okapi` + word/char TF-IDF cosine similarity with composite score across verified projects, certifications, internships, and publications.

### 3.6 Real-Time Live Sync (WebSockets + Pub/Sub)
- Score recalculations (`recalculate_student_score()`) publish delta events to Redis Pub/Sub channel `leaderboard:events`.
- FastAPI's WebSocket gateway (`/api/v1/leaderboard/ws`) broadcasts updates to connected clients, animating podium changes and rank-shift badges (`RankShiftBadge.tsx`) with a pause/resume toggle (`LiveActivityBanner.tsx`).

### 3.7 Dynamic Formula Control & Placement Export
- **Formula Sliders (`ScoringFormulaTab.tsx`)**: Admins adjust the 9 parameter weights under a strict `100.0%` sum constraint, creating versioned `scoring_weights` records and triggering batch recalculation (`POST /api/v1/scoring/recompute-all`).
- **Streaming CSV Export ([export.py](../backend/app/api/v1/export.py))**: Streams filtered verified candidate rosters (`GET /api/v1/export/students/csv`) directly to the browser with flat server memory usage.

### 3.8 Notion Paper-Calm Visual System
- Warm paper-calm light palette (`#f6f5f4` canvas, `#ffffff` cards, `#e6e6e6` hairline borders, `#0075de` primary action) with scoped dark-mode rules, `tabular-nums` alignment, and compact policy/forensic badges.

---

## 4. Comparative Matrix: Traditional Evaluation vs Proposed Platform

| Evaluation Dimension | Traditional University System | Simplistic Coding Leaderboards | Student Leaderboard Platform (`main`) |
| :--- | :--- | :--- | :--- |
| **Primary Metric** | CGPA only | Raw commit / problem count | 9-track multi-dimensional composite score |
| **Spam & Proof Integrity** | Unverified self-reported resumes | Vulnerable to empty commits & forks | Logarithmic saturation, `0.70` decay, offer-only holds, unpaid caps & forensics |
| **Verification Level** | Manual spot checks | None | Two-phase account quarantine + AI evaluators + admin triage |
| **Platform Integration** | None | GitHub or LeetCode only | GitHub OAuth + LeetCode GraphQL + CGPA + 8 achievement tables |
| **Ranking & Discovery** | Static spreadsheets | Daily batch jobs | Sub-ms Redis `ZSET`, WebSockets, and hybrid BM25 + TF-IDF semantic search |
| **Recruitment Utility** | Manual spreadsheet sorting | No academic/experience context | Multi-criteria cohort filters, semantic JD match & streaming CSV export |

---

## 5. Institutional Impact & Stakeholder Value

```mermaid
flowchart LR
    Platform["Student Leaderboard Platform"]

    Platform --> S["Students\n• Transparent breakdown & scorecards\n• Flagship protection (0.70 decay)\n• Proof-stage upgrade path (LOR + summary)"]
    Platform --> T["Placement Officers\n• Instant cohort & semantic JD search\n• Forensics-backed verified claims\n• Streaming CSV shortlist export"]
    Platform --> D["Department Deans\n• Branch & batch analytics\n• Configurable 100% formula weights\n• Auditable accreditation records"]
```

- **Students**: Transparent score breakdown ([ScoreBreakdownCard.tsx](../frontend/src/components/student/ScoreBreakdownCard.tsx)), AI scorecards with improvement tips ([ScorecardModal.tsx](../frontend/src/components/student/ScorecardModal.tsx)), and clear upgrade paths for internships via proof stages and LORs.
- **Training & Placement Officers**: Instant candidate shortlisting by branch/CGPA/score or semantic JD query, backed by anti-tamper forensics and streaming CSV export ([AdminExportPage.tsx](../frontend/src/pages/AdminExportPage.tsx)).
- **Department Deans & Administration**: Real-time branch and batch comparisons ([AnalyticsDashboardTab.tsx](../frontend/src/components/admin/AnalyticsDashboardTab.tsx)) and auditable, tamper-resistant student credential records.
