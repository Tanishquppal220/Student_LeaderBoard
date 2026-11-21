# 🏛️ Student Leaderboard System — Engineering Handoff & Technical Guide

This document is the master engineering handoff covering all **10 development sprints and scoring engine architecture** of the Student Leaderboard System. It is designed for new developers, maintainers, and system architects. Rather than burying you in raw line-by-line code, it provides a comprehensive guide to **why** each technology and architecture was chosen, and **where** to find every component across the codebase.

> [!NOTE]
> For the institutional problem statement, systemic failures of CGPA-only evaluation, anti-gaming mathematical justification, and stakeholder impact analysis, read the **[Core Need & Proposed Solution Whitepaper](CORE_NEED_AND_SOLUTION.md)**.

---

## 📑 Table of Contents
1. [System Architecture & Technology Map](#1-system-architecture--technology-map)
2. [Sprint 1: Relational Data Models, Persistence & Migrations](#2-sprint-1-relational-data-models-persistence--migrations)
3. [Sprint 2: Authentication, Security & Notion UI Foundation](#3-sprint-2-authentication-security--notion-ui-foundation)
4. [Sprint 3: Multi-Dimensional Scoring Engine & Platform Strategy](#4-sprint-3-multi-dimensional-scoring-engine--platform-strategy)
5. [Sprint 3.5: Code Quality, Type Safety & Formatting Parity](#5-sprint-35-code-quality-type-safety--formatting-parity)
6. [Sprint 4: The Public Real-Time Leaderboard Engine](#6-sprint-4-the-public-real-time-leaderboard-engine)
7. [Sprint 5: Real-Time Live Sync & Developer DB Tooling](#7-sprint-5-real-time-live-sync--developer-db-tooling)
8. [Sprint 6: Comparative Analytics, Automated Badges & Placement Export](#8-sprint-6-comparative-analytics-automated-badges--placement-export)
9. [Sprint 7: Asynchronous Evaluation Queue, Document Storage & Verification Audit Schema](#9-sprint-7-asynchronous-evaluation-queue-document-storage--verification-audit-schema)
10. [Sprint 8: Model-Agnostic AI Evaluation Engine & 5 Domain Evaluators](#10-sprint-8-model-agnostic-ai-evaluation-engine--5-domain-evaluators)
11. [Sprint 9: Calibrated Saturation Scoring, Verification Gating & 1-Click Swagger Form Auth](#11-sprint-9-calibrated-saturation-scoring-verification-gating--1-click-swagger-form-auth)
12. [Sprint 10: Student AI Scorecards, Document Dropzones & Admin Triage Queue](#12-sprint-10-student-ai-scorecards-document-dropzones--admin-triage-queue)
13. [Scoring Refinements: Rank-Ordered Geometric Decay for Projects](#13-scoring-refinements-rank-ordered-geometric-decay-for-projects)
14. [Event-Driven Data Flow & Lifecycle Trace](#14-event-driven-data-flow--lifecycle-trace)
15. [Configuration, Secrets & Environment Map](#15-configuration-secrets--environment-map)
16. [Developer Playbook: How to Extend & Maintain](#16-developer-playbook-how-to-extend--maintain)

---

## 1. System Architecture & Technology Map

### Why This Stack?

| Layer | Chosen Technology | Architectural Rationale & Why It Was Used |
| :--- | :--- | :--- |
| **Backend Framework** | **FastAPI 0.111** (Python 3.12) | High-throughput asynchronous performance built on Starlette and Pydantic v2. Native OpenAPI generation, dependency injection, and native WebSocket support. |
| **Relational Database** | **PostgreSQL 16** via **`asyncpg`** & SQLAlchemy 2.0 | Full ACID guarantees with non-blocking async connection pooling. Strictly typed relational schema required for university credential integrity. |
| **High-Speed Cache & Pub/Sub** | **Redis 7** (Alpine) | Dual role: (1) **Sorted Sets (`ZSET`)** for sub-millisecond $O(\log N + M)$ leaderboard ranking lookups; (2) **Pub/Sub Broker** for broadcasting live score deltas across distributed WebSocket servers. |
| **Asynchronous Job Queue** | **Redis Streams** (`XADD`, `XREADGROUP`) | High-throughput asynchronous event streaming for background AI evaluations. Eliminates heavy broker dependencies (RabbitMQ/Celery) while providing native consumer groups and ack guarantees. |
| **Model-Agnostic AI Gateway** | **AWS Bedrock / Ollama / OpenAI-Compatible** | Abstracted LLM gateway (`BaseLLMClient`) supporting Claude Haiku/Sonnet on AWS Bedrock for production, local Ollama/vLLM (Qwen, Gemma) for private offline institutional deployments, and mock providers for hermetic testing. |
| **File Storage & Integrity** | **Isolated Local Filesystem + SHA-256** | Secure document quarantine for uploaded certificates and proof (`uploads/achievements/`) with SHA-256 fingerprinting, MIME type verification, and tamper detection. |
| **Frontend Framework** | **React 19** + **Vite** | Modern component rendering with concurrent features, fast HMR, and strict TypeScript types. |
| **Styling & Design System** | **Tailwind CSS v4** (Notion Palette) | Zero-runtime CSS engine with custom `@theme` tokens matching Notion's paper-calm aesthetic (`#f6f5f4` canvas, `#e6e6e6` hairline borders, deep near-black Inter typography). |
| **Code Quality & Linters** | **Ruff** (Python) + **Oxlint** & **Prettier** (TypeScript) | Rust-based linters executing in under 45ms. Prettier configured with `printWidth: 88` to maintain strict width parity with Python Ruff standards. |

---

## 2. Sprint 1: Relational Data Models, Persistence & Migrations

### Why Was What Used?
- **Strict Normalized Tables vs JSON Blob**: Student achievements are partitioned into **8 normalized relational tables** (`certifications`, `hackathons`, `projects`, `publications`, `internships`, `workshops`, `leadership_roles`, `mooc_courses`). Normalization prevents data corruption, enforces foreign-key cascade integrity, and allows granular auditing by college evaluators.
- **Async Connection Pooling (`asyncpg`)**: FastAPI endpoints do not block waiting for database I/O. Async sessions (`AsyncSessionLocal`) run concurrently under high student traffic.
- **Alembic Versioning**: All schema alterations are version-controlled with reversible migration scripts rather than manual SQL queries or raw `create_all()`.
- **Numeric Registration Number**: Replaced alphanumeric roll numbers with standardized numeric registration numbers (`registration_number`) and distinct columns for `program` (BTech), `branch` (CSE), and `batch` (2026) for precise cohort grouping.

### Where to Look
- **Database Engine & Session Management**: [backend/app/core/database.py](file:///home/tanishq/Projects/Student_LeaderBoard/backend/app/core/database.py)
- **Base Declarative Model & Mixins**: [backend/app/models/base.py](file:///home/tanishq/Projects/Student_LeaderBoard/backend/app/models/base.py)
- **User & Student Profile Models**: [backend/app/models/user.py](file:///home/tanishq/Projects/Student_LeaderBoard/backend/app/models/user.py)
- **8 Normalized Achievement Models**: [backend/app/models/achievements.py](file:///home/tanishq/Projects/Student_LeaderBoard/backend/app/models/achievements.py)
- **Alembic Migration Revisions**:
  - Initial baseline: [backend/alembic/versions/3f9ca8ab870b_initial_migration_with_uuid_pks.py](file:///home/tanishq/Projects/Student_LeaderBoard/backend/alembic/versions/3f9ca8ab870b_initial_migration_with_uuid_pks.py)
  - Numeric reg number & academic split: [backend/alembic/versions/4a2b1c8d9e0f_replace_roll_number_with_registration_.py](file:///home/tanishq/Projects/Student_LeaderBoard/backend/alembic/versions/4a2b1c8d9e0f_replace_roll_number_with_registration_.py)
  - Connected accounts table: [backend/alembic/versions/6a3ed1904309_add_connected_accounts_and_leetcode_.py](file:///home/tanishq/Projects/Student_LeaderBoard/backend/alembic/versions/6a3ed1904309_add_connected_accounts_and_leetcode_.py)
- **Database Seeding Script**: [backend/scripts/seed.py](file:///home/tanishq/Projects/Student_LeaderBoard/backend/scripts/seed.py) & [backend/app/core/init_db.py](file:///home/tanishq/Projects/Student_LeaderBoard/backend/app/core/init_db.py)

---

## 3. Sprint 2: Authentication, Security & Notion UI Foundation

### Why Was What Used?
- **Stateless OAuth2 Bearer Tokens (JWT)**: Avoids session database lookups on every request. Short-lived Access Tokens (60 minutes) minimize leak windows, while Refresh Tokens (7 days) provide smooth user experience.
- **RBAC Dependency Guards (`deps.py`)**: `require_student` and `require_admin` are reusable FastAPI dependencies that validate roles cryptographically before any route code executes.
- **Student Verification Quarantine**: Self-registered students start with `is_verified = False`. They can log in, edit their profile, and preview scores, but are filtered out of public leaderboards and podiums until verified by an Administrator.
- **Notion Design System**: Built directly into Tailwind v4 tokens ([frontend/src/index.css](file:///home/tanishq/Projects/Student_LeaderBoard/frontend/src/index.css)), prioritizing readability, clean white cards, soft borders (`#e6e6e6`), and high-contrast typography over flashy marketing animations.

### Where to Look
- **Password Hashing & JWT Crypto**: [backend/app/core/security.py](file:///home/tanishq/Projects/Student_LeaderBoard/backend/app/core/security.py)
- **Authentication Endpoints (`/api/v1/auth`)**: [backend/app/api/v1/auth.py](file:///home/tanishq/Projects/Student_LeaderBoard/backend/app/api/v1/auth.py)
- **Role Guards & Injected Dependencies**: [backend/app/api/deps.py](file:///home/tanishq/Projects/Student_LeaderBoard/backend/app/api/deps.py)
- **Client Auth Context & Token Storage**: [frontend/src/context/AuthContext.tsx](file:///home/tanishq/Projects/Student_LeaderBoard/frontend/src/context/AuthContext.tsx)
- **Client Route Guards**: [frontend/src/components/auth/RouteGuards.tsx](file:///home/tanishq/Projects/Student_LeaderBoard/frontend/src/components/auth/RouteGuards.tsx)
- **Notion UI Primitives**:
  - Button: [frontend/src/components/ui/Button.tsx](file:///home/tanishq/Projects/Student_LeaderBoard/frontend/src/components/ui/Button.tsx)
  - Card: [frontend/src/components/ui/Card.tsx](file:///home/tanishq/Projects/Student_LeaderBoard/frontend/src/components/ui/Card.tsx)
  - Input: [frontend/src/components/ui/Input.tsx](file:///home/tanishq/Projects/Student_LeaderBoard/frontend/src/components/ui/Input.tsx)
  - Badge: [frontend/src/components/ui/Badge.tsx](file:///home/tanishq/Projects/Student_LeaderBoard/frontend/src/components/ui/Badge.tsx)
- **Student Portfolio Portal**: [frontend/src/pages/StudentProfilePage.tsx](file:///home/tanishq/Projects/Student_LeaderBoard/frontend/src/pages/StudentProfilePage.tsx)
- **Admin Verification Hub**: [frontend/src/pages/AdminDashboardPage.tsx](file:///home/tanishq/Projects/Student_LeaderBoard/frontend/src/pages/AdminDashboardPage.tsx) & [frontend/src/components/admin/StudentInspectionModal.tsx](file:///home/tanishq/Projects/Student_LeaderBoard/frontend/src/components/admin/StudentInspectionModal.tsx)

---

## 4. Sprint 3: Multi-Dimensional Scoring Engine & Platform Strategy

### Why Was What Used?
- **Anti-Gaming Logarithmic Saturation ($S(x) = 100(1 - e^{-x/K})$)**:
  Linear scoring allows students to inflate rankings by creating 100 trivial repositories or collecting duplicate participation certificates. Logarithmic saturation provides diminishing returns, rewarding depth and consistency while capping spam.
- **Strategy Pattern for External Platforms**:
  `BasePlatformProvider` decouples platform harvesting from business logic. Adding a new platform (e.g. Codeforces) requires only implementing `fetch_metrics` and `calculate_score` without touching the scoring engine or routers.
- **GitHub OAuth vs Scrapers**:
  Public unauthenticated GitHub requests hit a 60 req/hr rate limit per IP. Using OAuth tokens increases rate limits to **5,000 req/hr per student**, allowing accurate harvesting of stars, merged PRs, and commits.
- **LeetCode GraphQL Integration**:
  Direct queries to LeetCode's public GraphQL endpoint extract solved problem counts (Easy, Medium, Hard) and contest ratings with zero third-party web scrapers.
- **Redis Cooldowns**: Enforces a 1-hour cooldown per student per platform on manual "Sync Now" requests, preventing rate-limit exhaustion.

### Where to Look
- **Scoring Engine Core Math & Recalculation**: [backend/app/services/scoring.py](file:///home/tanishq/Projects/Student_LeaderBoard/backend/app/services/scoring.py)
- **Base Platform Strategy Interface**: [backend/app/services/platforms/base.py](file:///home/tanishq/Projects/Student_LeaderBoard/backend/app/services/platforms/base.py)
- **Platform Provider Registry**: [backend/app/services/platforms/registry.py](file:///home/tanishq/Projects/Student_LeaderBoard/backend/app/services/platforms/registry.py)
- **GitHub OAuth Provider**: [backend/app/services/platforms/github.py](file:///home/tanishq/Projects/Student_LeaderBoard/backend/app/services/platforms/github.py)
- **LeetCode GraphQL Provider**: [backend/app/services/platforms/leetcode.py](file:///home/tanishq/Projects/Student_LeaderBoard/backend/app/services/platforms/leetcode.py)
- **Admin Formula Sliders**: [frontend/src/components/admin/ScoringFormulaTab.tsx](file:///home/tanishq/Projects/Student_LeaderBoard/frontend/src/components/admin/ScoringFormulaTab.tsx)
- **Student Score Breakdown Card**: [frontend/src/components/student/ScoreBreakdownCard.tsx](file:///home/tanishq/Projects/Student_LeaderBoard/frontend/src/components/student/ScoreBreakdownCard.tsx)
- **Platform Connect UI**: [frontend/src/components/student/ConnectedPlatformsSection.tsx](file:///home/tanishq/Projects/Student_LeaderBoard/frontend/src/components/student/ConnectedPlatformsSection.tsx)

---

## 5. Sprint 3.5: Code Quality, Type Safety & Formatting Parity

### Why Was What Used?
- **Oxlint**: Replaced legacy ESLint with Oxlint (written in Rust). Lints all 37 frontend files in **41 milliseconds** with zero configuration fatigue.
- **Prettier with `printWidth: 88`**: Python's Ruff formatter defaults to an 88-character line limit. Aligning Prettier to `printWidth: 88` creates visual consistency across full-stack pull requests.
- **Single Source of Truth Types**: Schema changes in Pydantic models ([backend/app/schemas/student.py](file:///home/tanishq/Projects/Student_LeaderBoard/backend/app/schemas/student.py)) are mirrored in TypeScript interfaces ([frontend/src/types/index.ts](file:///home/tanishq/Projects/Student_LeaderBoard/frontend/src/types/index.ts)), guaranteeing compile-time type safety.

### Where to Look
- **Frontend Oxlint Configuration**: [frontend/.oxlintrc.json](file:///home/tanishq/Projects/Student_LeaderBoard/frontend/.oxlintrc.json)
- **Frontend Prettier Configuration**: [frontend/.prettierrc.json](file:///home/tanishq/Projects/Student_LeaderBoard/frontend/.prettierrc.json)
- **Unified Quality Gate Commands**: [Makefile](file:///home/tanishq/Projects/Student_LeaderBoard/Makefile) (run `make check`, `make lint`)
- **Shared Frontend Interfaces**: [frontend/src/types/index.ts](file:///home/tanishq/Projects/Student_LeaderBoard/frontend/src/types/index.ts)

---

## 6. Sprint 4: The Public Real-Time Leaderboard Engine

### Why Was What Used?
- **Redis Sorted Sets (`ZSET`)**:
  Running `SELECT ... ORDER BY composite_score DESC` on PostgreSQL scans tables and locks memory under high traffic. By indexing verified students in Redis Sorted Set `leaderboard:composite`, rank queries (`ZREVRANGE`) and individual rank lookups (`ZREVRANK`) execute in $O(\log N + M)$ sub-millisecond time.
- **Specialized Dimension Tabs**:
  Recruiters care about specific skills, not just a composite number. The engine projects 4 distinct views:
  1. *Overall Composite*: Full institutional formula.
  2. *Coding*: Filtered strictly by $(GitHub + LeetCode)$.
  3. *Academics*: Filtered strictly by CGPA.
  4. *Innovation*: Filtered strictly by $(Hackathons + Projects)$.
- **Top-3 Grand Podium**: Visually elevates the top three students with gold, silver, and bronze elevation cards before the pagination table.
- **Sticky "My Rank" Bar**: For logged-in students, a persistent floating footer shows their exact position, cohort size, and point delta to the next rank with a one-click "Jump to My Rank" scroll anchor.
- **Public Student Showcase Modal**: Clicking any student row opens a verified, read-only portfolio modal without exposing sensitive private emails.

### Where to Look
- **Redis ZSET Ranking Helpers**: [backend/app/core/redis.py](file:///home/tanishq/Projects/Student_LeaderBoard/backend/app/core/redis.py)
- **Leaderboard Endpoints (`/api/v1/leaderboard`)**: [backend/app/api/v1/leaderboard.py](file:///home/tanishq/Projects/Student_LeaderBoard/backend/app/api/v1/leaderboard.py)
- **Public Student Profile Endpoint**: [backend/app/api/v1/students.py](file:///home/tanishq/Projects/Student_LeaderBoard/backend/app/api/v1/students.py) (`GET /{id}/public`)
- **Leaderboard Main Page**: [frontend/src/pages/LeaderboardPage.tsx](file:///home/tanishq/Projects/Student_LeaderBoard/frontend/src/pages/LeaderboardPage.tsx)
- **Top-3 Podium Section**: [frontend/src/components/leaderboard/PodiumSection.tsx](file:///home/tanishq/Projects/Student_LeaderBoard/frontend/src/components/leaderboard/PodiumSection.tsx)
- **Ranked Student Data Table**: [frontend/src/components/leaderboard/LeaderboardTable.tsx](file:///home/tanishq/Projects/Student_LeaderBoard/frontend/src/components/leaderboard/LeaderboardTable.tsx)
- **Floating "My Rank" Bar**: [frontend/src/components/leaderboard/MyRankBar.tsx](file:///home/tanishq/Projects/Student_LeaderBoard/frontend/src/components/leaderboard/MyRankBar.tsx)
- **Public Showcase Modal**: [frontend/src/components/leaderboard/StudentShowcaseModal.tsx](file:///home/tanishq/Projects/Student_LeaderBoard/frontend/src/components/leaderboard/StudentShowcaseModal.tsx)

---

## 7. Sprint 5: Real-Time Live Sync & Developer DB Tooling

### Why Was What Used?
- **Redis Pub/Sub Event Broker**:
  When a student score changes or an admin updates formula weights, publishing to Redis channel `leaderboard:updates` ensures that multiple horizontally-scaled FastAPI instances can broadcast the event without shared memory.
- **WebSockets (`/ws/leaderboard`)**:
  Eliminates client HTTP polling. Browsers maintain a single lightweight WebSocket connection that receives instantaneous event payloads (`SCORE_UPDATED`, `PODIUM_CHANGED`, `FORMULA_UPDATED`).
- **Position Shift Badges (`RankShiftBadge`)**:
  Computes rank deltas in real time. If a score update moves a student from Rank #7 to Rank #4, the table animates with a green badge (`▲ +3`).
- **Live Sync Pause/Resume Toggle**:
  Allows users to pause incoming live updates so the table does not shift while they are reading or inspecting a specific student.
- **Isolated Developer DB Setup (`make db-up`)**:
  Configured Docker Compose service profiles (`profiles: ["app", "full"]`) so developers can run databases in Docker (`postgres`, `redis`) while developing backend and frontend locally using `uvicorn` and `vite` hot-reloading.

### Where to Look
- **WebSocket Gateway & Connection Manager**: [backend/app/api/v1/websockets.py](file:///home/tanishq/Projects/Student_LeaderBoard/backend/app/api/v1/websockets.py)
- **Pub/Sub Broadcast Trigger**: [backend/app/services/scoring.py](file:///home/tanishq/Projects/Student_LeaderBoard/backend/app/services/scoring.py) (inside `recalculate_student_score`)
- **Client WebSocket Hook**: [frontend/src/hooks/useLeaderboardSocket.ts](file:///home/tanishq/Projects/Student_LeaderBoard/frontend/src/hooks/useLeaderboardSocket.ts)
- **Rank Shift Badge Component**: [frontend/src/components/leaderboard/RankShiftBadge.tsx](file:///home/tanishq/Projects/Student_LeaderBoard/frontend/src/components/leaderboard/RankShiftBadge.tsx)
- **Live Activity Banner**: [frontend/src/components/leaderboard/LiveActivityBanner.tsx](file:///home/tanishq/Projects/Student_LeaderBoard/frontend/src/components/leaderboard/LiveActivityBanner.tsx)
- **Docker Compose Profiles & Services**: [docker-compose.yml](file:///home/tanishq/Projects/Student_LeaderBoard/docker-compose.yml)
- **Dev DB Commands**: [Makefile](file:///home/tanishq/Projects/Student_LeaderBoard/Makefile) (`make db-up`, `make db-down`, `make db-status`)

---

## 8. Sprint 6: Comparative Analytics, Automated Badges & Placement Export

### Why Was What Used?
- **Comparative Institutional Analytics**:
  Provides department heads with aggregate benchmarks: average composite scores across branches (CSE vs ECE), score distribution deciles, and platform adoption counts (total GitHub and LeetCode connected accounts).
- **Automated 12-Tier Badge Recognition Engine**:
  Encourages student achievement through verifiable milestones across 4 tiers (*Platinum, Gold, Silver, Bronze*) and 4 tracks (*Coding, Academics, Innovation, Campus Leadership*). Computed dynamically from verified achievement records without manual admin assignment.
- **Memory-Efficient Streaming CSV Export**:
  Allows Training & Placement Officers to export verified candidate lists. Uses Python generator streaming with SQL server-side filtering (Minimum CGPA, Min Score, Branch, Batch) so exports never buffer large datasets in server memory.
- **Tailwind v4 Scoped Dark-Mode Isolation**:
  Tailwind v4 defaults `dark:` variants to `@media (prefers-color-scheme: dark)`. Because the application is intentionally styled in Notion's paper-calm light palette, scoping `@custom-variant dark (&:where(.dark, .dark *))` prevents dark-mode browser themes from leaking murky background colors into UI components.

### Where to Look
- **Institutional Analytics Service & Router**: [backend/app/services/analytics.py](file:///home/tanishq/Projects/Student_LeaderBoard/backend/app/services/analytics.py) & [backend/app/api/v1/analytics.py](file:///home/tanishq/Projects/Student_LeaderBoard/backend/app/api/v1/analytics.py)
- **12-Badge Recognition Engine**: [backend/app/services/badges.py](file:///home/tanishq/Projects/Student_LeaderBoard/backend/app/services/badges.py) & [backend/app/api/v1/badges.py](file:///home/tanishq/Projects/Student_LeaderBoard/backend/app/api/v1/badges.py)
- **Placement Officer CSV Streaming Endpoint**: [backend/app/api/v1/export.py](file:///home/tanishq/Projects/Student_LeaderBoard/backend/app/api/v1/export.py)
- **Analytics Dashboard UI Tab**: [frontend/src/components/admin/AnalyticsDashboardTab.tsx](file:///home/tanishq/Projects/Student_LeaderBoard/frontend/src/components/admin/AnalyticsDashboardTab.tsx)
- **Badge Recognition Gallery UI**: [frontend/src/components/badges/BadgeGallery.tsx](file:///home/tanishq/Projects/Student_LeaderBoard/frontend/src/components/badges/BadgeGallery.tsx)
- **Placement Export Modal UI**: [frontend/src/components/admin/PlacementExportModal.tsx](file:///home/tanishq/Projects/Student_LeaderBoard/frontend/src/components/admin/PlacementExportModal.tsx)
- **Scoped Dark-Mode Variant Rule**: [frontend/src/index.css](file:///home/tanishq/Projects/Student_LeaderBoard/frontend/src/index.css)

---

## 9. Sprint 7: Asynchronous Evaluation Queue, Document Storage & Verification Audit Schema

### Why Was What Used?
- **Redis Streams (`XADD`, `XREADGROUP`) over Celery/RabbitMQ**:
  External task queues (RabbitMQ, Celery) require heavy dependencies, additional background brokers, and operational overhead. Because Redis 7 was already operating as the cache and Pub/Sub broker, leveraging **Redis Streams** provided high-throughput asynchronous job streaming with native persistence, consumer groups (`ai_evaluation_group`), and message acknowledgment (`XACK`) with zero added infrastructure.
- **Isolated File Storage & SHA-256 Quarantine (`uploads/achievements/`)**:
  Uploaded certificates and internship proof are stored locally in an isolated quarantine directory rather than directly in the database. Every document receives a cryptographic SHA-256 fingerprint (`document_hash`) and MIME type validation (`application/pdf`, `image/png`, `image/jpeg`), ensuring file integrity and preventing tamper attempts or duplicate uploads.
- **Auditable Verification Schema (`alembic/versions/7b8c9d0e1f2a_*`)**:
  All achievement models were upgraded with unified audit columns:
  - `verification_status`: Enum (`PENDING`, `VERIFIED`, `NEEDS_CLARIFICATION`, `FLAGGED_FOR_REVIEW`, `REJECTED`)
  - `score_awarded`: Floating point score determined by the evaluator
  - `confidence_score`: Evaluator confidence rating ($0.0 \dots 1.0$)
  - `ai_evaluation`: Structured JSON containing tier, tier label, justification, tips, and dimensional radar scores
  - `document_path`, `document_hash`, `document_mime_type`: Evidence provenance metadata
  - `verified_at`, `verified_by`: Verification timestamps and auditor agent identifiers
- **Bi-Directional Clarification Dialogue (`achievement_clarifications`)**:
  When an achievement has minor discrepancies (e.g., student name variation or missing link), rather than outright rejecting it, the system creates a clarification dialogue record where students can upload supporting proof.

### Where to Look
- **Redis Streams Client & Event Enqueuing**: [backend/app/core/redis_streams.py](file:///home/tanishq/Projects/Student_LeaderBoard/backend/app/core/redis_streams.py)
- **Secure Document Upload API**: [backend/app/api/v1/uploads.py](file:///home/tanishq/Projects/Student_LeaderBoard/backend/app/api/v1/uploads.py)
- **Verification Audit Models & Clarifications**: [backend/app/models/achievements.py](file:///home/tanishq/Projects/Student_LeaderBoard/backend/app/models/achievements.py)
- **Alembic Verification Audit Migration**: [backend/alembic/versions/7b8c9d0e1f2a_add_verification_audit_fields_and_clarifications.py](file:///home/tanishq/Projects/Student_LeaderBoard/backend/alembic/versions/7b8c9d0e1f2a_add_verification_audit_fields_and_clarifications.py)

---

## 10. Sprint 8: Model-Agnostic AI Evaluation Engine & 5 Domain Evaluators

### Why Was What Used?
- **Model-Agnostic LLM Gateway Pattern (`BaseLLMClient`)**:
  Universities have varying cloud policies, privacy requirements, and budget constraints. Rather than coupling to a single proprietary SDK, the platform implements an abstract gateway with interchangeable providers:
  - `BedrockLLMProvider`: AWS Bedrock Converse API supporting Claude Haiku 4.5 and Claude Sonnet 4.
  - `OpenAICompatibleProvider`: Local Ollama, vLLM, DeepSeek, or Groq for offline or on-premises GPU deployments.
  - `MockLLMProvider`: Deterministic offline provider for hermetic, zero-cost CI test execution.
  - Providers are dynamically switched via `settings.LLM_PROVIDER` via the factory function [backend/app/core/llm/factory.py](file:///home/tanishq/Projects/Student_LeaderBoard/backend/app/core/llm/factory.py).
- **Specialized Multi-Domain Evaluators with Prompt Injection Defense**:
  Each portfolio domain is evaluated using strict few-shot system prompts with defensive delimiter framing to neutralize prompt injection overrides:
  1. **`ProjectEvaluator`**: Crawls GitHub repositories, parses AST structures, analyzes README documentation depth, and evaluates architecture across 4 dimensions: Code Quality, Architectural Depth, Engineering Rigor, and Originality.
  2. **`CertificateEvaluator`**: Employs multimodal OCR to extract certificate recipient names, credential IDs, and issuing bodies. Uses string similarity (`calculate_name_similarity` combining Jaro-Winkler and Levenshtein metrics) to detect identity fraud when a student submits someone else's certificate.
  3. **`HackathonEvaluator`**: Differentiates prestigious national hackathons (Govt of India, Devfolio, MLH, major cloud providers) from local hackathons and applies podium placement multipliers.
  4. **`InternshipEvaluator`**: Parses offer letters and completion certificates, validates duration and technical role depth, and verifies monthly stipend realism.
  5. **`PublicationEvaluator`**: Resolves DOI URLs via CrossRef API to verify title, journal, citation count, and impact factor.
- **Background Worker Daemon with Confidence-Threshold Routing**:
  The `EvaluationWorker` listens on Redis Streams (`ai_evaluation_group`) and routes outcomes based on confidence:
  - **Auto-Approval ($\ge 0.85$ confidence, no fraud)**: Sets status to `VERIFIED`, updates score, and triggers profile score recalculation.
  - **Needs Clarification ($0.60 \le \text{confidence} < 0.85$)**: Prompts student to provide verifiable URL or institutional ID.
  - **Flagged for Review ($< 0.60$ or `fraud_flag=True`)**: Quarantines item with status `FLAGGED_FOR_REVIEW` for Administrator Triage Queue review.

### Where to Look
- **Abstract LLM Gateway & Factory**: [backend/app/core/llm/base.py](file:///home/tanishq/Projects/Student_LeaderBoard/backend/app/core/llm/base.py) & [backend/app/core/llm/factory.py](file:///home/tanishq/Projects/Student_LeaderBoard/backend/app/core/llm/factory.py)
- **AWS Bedrock Provider**: [backend/app/core/llm/bedrock_provider.py](file:///home/tanishq/Projects/Student_LeaderBoard/backend/app/core/llm/bedrock_provider.py)
- **OpenAI/Ollama Compatible Provider**: [backend/app/core/llm/openai_provider.py](file:///home/tanishq/Projects/Student_LeaderBoard/backend/app/core/llm/openai_provider.py)
- **Domain Evaluators**:
  - Project Evaluator: [backend/app/services/evaluators/project_evaluator.py](file:///home/tanishq/Projects/Student_LeaderBoard/backend/app/services/evaluators/project_evaluator.py)
  - Certificate Evaluator: [backend/app/services/evaluators/certificate_evaluator.py](file:///home/tanishq/Projects/Student_LeaderBoard/backend/app/services/evaluators/certificate_evaluator.py)
  - Hackathon Evaluator: [backend/app/services/evaluators/hackathon_evaluator.py](file:///home/tanishq/Projects/Student_LeaderBoard/backend/app/services/evaluators/hackathon_evaluator.py)
  - Internship Evaluator: [backend/app/services/evaluators/internship_evaluator.py](file:///home/tanishq/Projects/Student_LeaderBoard/backend/app/services/evaluators/internship_evaluator.py)
  - Publication Evaluator: [backend/app/services/evaluators/publication_evaluator.py](file:///home/tanishq/Projects/Student_LeaderBoard/backend/app/services/evaluators/publication_evaluator.py)
- **Background Evaluation Worker**: [backend/app/workers/evaluation_worker.py](file:///home/tanishq/Projects/Student_LeaderBoard/backend/app/workers/evaluation_worker.py)

---

## 11. Sprint 9: Calibrated Saturation Scoring, Verification Gating & 1-Click Swagger Form Auth

### Why Was What Used?
- **Calibrated Saturation Curves Across All 6 Domains**:
  Replaced raw linear points across all achievements with calibrated asymptotic exponential saturation curves ($S(x) = 100(1 - e^{-x/K})$):
  - Projects: $K = 60.0$
  - Hackathons: $K = 70.0$
  - Certifications: $K = 50.0$
  - Internships: $K = 60.0$
  - Publications: $K = 50.0$
  - MOOC Courses: $K = 50.0$
- **Strict Verification Gating**:
  All score computation helper methods (`_is_achievement_verified(item)`) strictly gate points behind `VERIFIED` status. Achievements that are `PENDING`, `FLAGGED_FOR_REVIEW`, or `REJECTED` contribute exactly $0.0$ points to composite scores.
- **Score Recalculation on Lifecycle Events**:
  Whenever a worker evaluates an achievement, an admin approves/overrides a score, or an achievement is revoked, the scoring engine recomputes composite scores, updates the Redis ZSET leaderboard cache, and broadcasts `ACHIEVEMENT_EVALUATED` and `SCORE_UPDATED` events via WebSockets.
- **1-Click Swagger UI OAuth2 Form Login (`POST /api/v1/auth/token`)**:
  FastAPI's interactive OpenAPI documentation (`/docs`) natively requests form-encoded credentials via `OAuth2PasswordRequestForm`. Adding this dedicated endpoint allows developers and testers to click the green **Authorize** 🔓 button, enter credentials, leave client secrets blank, and authorize all endpoints in 1 click.
- **Schema Resiliency & Field Aliasing**:
  `ProjectCreate` in `achievements.py` uses `AliasChoices` to seamlessly support both `github_url`/`repo_url` and `live_url`/`demo_url`, and a `mode="before"` validator to automatically parse comma-separated `tech_stack` strings into lists.

### Where to Look
- **Scoring Engine Saturation & Gating**: [backend/app/services/scoring.py](file:///home/tanishq/Projects/Student_LeaderBoard/backend/app/services/scoring.py)
- **OAuth2 Token Endpoint for Swagger UI**: [backend/app/api/v1/auth.py](file:///home/tanishq/Projects/Student_LeaderBoard/backend/app/api/v1/auth.py#L137-L172)
- **Pydantic Schema Aliases & Validators**: [backend/app/schemas/achievements.py](file:///home/tanishq/Projects/Student_LeaderBoard/backend/app/schemas/achievements.py#L179-L222)

---

## 12. Sprint 10: Student AI Scorecards, Document Dropzones & Admin Triage Queue

### Why Was What Used?
- **Document Upload Dropzones**:
  `AddAchievementModal.tsx` integrates seamless drag-and-drop file upload zones for certifications and internships, immediately uploading to `/api/v1/uploads` and attaching the returned `document_path` and `document_hash` to the achievement creation payload.
- **Student AI Scorecards & Justification Modals**:
  Students can inspect the real-time AI evaluation scorecard for any verified achievement, displaying:
  - Visual Tier Badge (e.g. `Tier 4: Production`, `Tier 1: National Premier`)
  - AI Confidence Meter
  - Dimensional Radar / Breakdown (Code Quality, Architecture, Originality, Rigor)
  - Evaluator Justification & Actionable Improvement Tips
  - Interactive Clarification dialogue modal when an item requires further proof
- **Admin Triage Queue (`TriageQueueTab.tsx`)**:
  Provides university administrators with a dedicated queue to review achievements flagged for suspicious activity (`FLAGGED_FOR_REVIEW`) or requiring clarification (`NEEDS_CLARIFICATION`).
  - Side-by-side document inspection view
  - AI reasoning notes and prompt injection warnings
  - Quick action controls: **Approve with Score Override**, **Request Further Student Clarification**, or **Reject**.

### Where to Look
- **Admin Triage Queue Tab**: [frontend/src/components/admin/TriageQueueTab.tsx](file:///home/tanishq/Projects/Student_LeaderBoard/frontend/src/components/admin/TriageQueueTab.tsx)
- **Admin Triage Inspection Modal**: [frontend/src/components/admin/TriageInspectionModal.tsx](file:///home/tanishq/Projects/Student_LeaderBoard/frontend/src/components/admin/TriageInspectionModal.tsx)
- **Student AI Scorecard Modal**: [frontend/src/components/student/AIScorecardModal.tsx](file:///home/tanishq/Projects/Student_LeaderBoard/frontend/src/components/student/AIScorecardModal.tsx)
- **Document Dropzone in Add Achievement Modal**: [frontend/src/components/student/AddAchievementModal.tsx](file:///home/tanishq/Projects/Student_LeaderBoard/frontend/src/components/student/AddAchievementModal.tsx)
- **Admin Triage Endpoints**: [backend/app/api/v1/admin.py](file:///home/tanishq/Projects/Student_LeaderBoard/backend/app/api/v1/admin.py)
- **Student Clarification Endpoints**: [backend/app/api/v1/students.py](file:///home/tanishq/Projects/Student_LeaderBoard/backend/app/api/v1/students.py)

---

## 13. Scoring Refinements: Rank-Ordered Geometric Decay for Projects

### Why Was What Used?
- **The Dilution Problem with Pure Summation**:
  Under a simple sum $\sum p_i$, early toy projects (e.g. basic tutorial apps uploaded in Semester 1) saturate the curve early. When a student later in Semester 5 builds a high-rigor, production-grade project, the marginal visual delta (+Δ) felt diminished.
- **Rank-Ordered Geometric Decay ($\gamma = 0.70$)**:
  In [backend/app/services/scoring.py](file:///home/tanishq/Projects/Student_LeaderBoard/backend/app/services/scoring.py#L60-L115), verified projects are sorted in descending order of points:
  $$\text{Effective Points} = \sum_{r=0}^{n-1} p_{(r)} \cdot 0.70^r = 1.0 \cdot p_{(0)} + 0.70 \cdot p_{(1)} + 0.49 \cdot p_{(2)} + 0.343 \cdot p_{(3)} + \dots$$
  $$\text{Projects Score} = 100 \times \left(1 - e^{-\frac{\text{Effective Points}}{60}}\right)$$
- **Guaranteed Properties**:
  1. **Flagship Protection**: The student's best project is *always* assigned Rank 0 ($100\%$ weight) regardless of when it was submitted.
  2. **Order Independence**: Submitting Project A in Semester 1 and Project B in Semester 5 yields the exact same cumulative score as submitting Project B first and Project A second.
  3. **Anti-Spamming**: 10 tutorial projects are bounded at $\approx 32.4$ effective points (Score: $41.72$), making it mathematically impossible to spam weak projects to cap the category.

---

## 14. Event-Driven Data Flow & Lifecycle Trace

```mermaid
sequenceDiagram
    autonumber
    actor Student as Student User
    participant Browser as Web Browser (React 19)
    participant API as FastAPI Gateway
    participant Stream as Redis Streams (ai_evaluation_group)
    participant Worker as Background EvaluationWorker
    participant AI as Model-Agnostic LLM Gateway
    participant PG as PostgreSQL 16
    participant Scoring as Scoring Engine
    participant Redis as Redis 7 (ZSET & Pub/Sub)
    participant WS as WebSocket Clients

    Student->>Browser: Uploads project / cert with document proof
    Browser->>API: POST /api/v1/students/me/{type}
    API->>PG: INSERT achievement (status = 'PENDING')
    API->>Stream: XADD evaluation_stream (achievement_id, student_id)
    API-->>Browser: HTTP 201 Created (Pending Evaluation)

    Stream->>Worker: XREADGROUP consumes evaluation job
    Worker->>PG: Fetch achievement & student profile metadata
    Worker->>AI: Evaluate code / document OCR (ProjectEvaluator / CertificateEvaluator)
    AI-->>Worker: EvaluationResult (tier, score, confidence, justification, fraud_flag)

    alt Confidence >= 0.85 (Auto-Approval)
        Worker->>PG: UPDATE achievement (status = 'VERIFIED', score_awarded = 38.5)
        Worker->>Scoring: recalculate_student_score(student_id)
        Scoring->>PG: Recompute composite score using Rank-Decay & Saturation
        Scoring->>Redis: ZADD leaderboard:composite (new_score, student_id)
        Scoring->>Redis: PUBLISH leaderboard:updates (SCORE_UPDATED & ACHIEVEMENT_EVALUATED)
        Redis->>API: Pub/Sub Listener catches event
        API->>WS: Broadcast JSON payload to active WebSocket clients
        WS->>Browser: Update live leaderboard table & AI scorecard
    else Confidence < 0.60 or Fraud Flagged
        Worker->>PG: UPDATE achievement (status = 'FLAGGED_FOR_REVIEW')
        Worker->>Redis: PUBLISH leaderboard:updates (TRIAGE_FLAGGED event)
    else 0.60 <= Confidence < 0.85
        Worker->>PG: UPDATE achievement (status = 'NEEDS_CLARIFICATION')
        Worker->>PG: INSERT into achievement_clarifications
    end
    Worker->>Stream: XACK evaluation_stream
```

---

## 15. Configuration, Secrets & Environment Map

All environment configuration is centrally managed via Pydantic Settings in [backend/app/core/config.py](file:///home/tanishq/Projects/Student_LeaderBoard/backend/app/core/config.py):

| Key | Default Value | Purpose & Where Used |
| :--- | :--- | :--- |
| `ENVIRONMENT` | `development` | Toggles debug modes, CORS allowances, and logging verbosity. |
| `DATABASE_URL` | `postgresql+asyncpg://...` | Connection string for PostgreSQL async connection pooling. |
| `REDIS_URL` | `redis://localhost:6379/0` | Connection string for Redis ZSET leaderboard cache, Streams, and Pub/Sub broker. |
| `SECRET_KEY` | *(Secret string)* | Symmetric cryptographic key used to sign and verify JWT tokens. |
| `ALGORITHM` | `HS256` | HMAC algorithm for JWT signing. |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `60` | Validity window of the short-lived access token. |
| `REFRESH_TOKEN_EXPIRE_DAYS` | `7` | Validity window of the long-lived refresh token. |
| `LLM_PROVIDER` | `bedrock` | Active AI provider (`bedrock`, `ollama`, `openai_compatible`, `mock`). |
| `LLM_REPO_MODEL` | `us.anthropic.claude-haiku-4-5-20251001-v1:0` | Model for code analysis & project evaluation (Haiku, Qwen 2.5, Gemma). |
| `LLM_DOC_MODEL` | `us.anthropic.claude-sonnet-4-20250514-v1:0` | Multimodal model for certificate OCR & document verification. |
| `AWS_REGION` | `us-east-1` | AWS region for AWS Bedrock Converse API calls. |
| `OPENAI_API_BASE` | `http://localhost:11434/v1` | Base URL for local Ollama or OpenAI-compatible inference servers. |
| `OPENAI_API_KEY` | `""` | API key for OpenAI-compatible providers (Ollama accepts dummy key). |
| `UPLOAD_DIR` | `uploads/achievements` | Local filesystem directory for quarantined document proof. |
| `MAX_UPLOAD_SIZE_MB` | `10` | Maximum file size allowed for certificate/internship uploads. |
| `GITHUB_CLIENT_ID` | `""` | OAuth Client ID from registered GitHub OAuth application. |
| `GITHUB_CLIENT_SECRET` | `""` | OAuth Client Secret used in backend token exchange. |
| `GITHUB_REDIRECT_URI` | `http://localhost:5173/auth/callback/github` | Whitelisted callback URL for GitHub OAuth. |

---

## 16. Developer Playbook: How to Extend & Maintain

### How to Run Quality Checks
```bash
# Full quality gate (Backend Ruff + Pytest 122 tests + Frontend Oxlint + Prettier + Build)
make check

# Backend test suite only (122 tests)
make test

# Frontend linting and formatting check
make lint
```

### How to Run Hermetic Offline Tests
By default, `backend/tests/conftest.py` configures `os.environ["LLM_PROVIDER"] = "mock"`, ensuring the test suite executes offline, fast, and deterministically without incurring AWS API costs or requiring live model servers:
```bash
cd backend && uv run pytest -vv
```

### How to Add a New Domain Evaluator
1. Inherit from `BaseDomainEvaluator` in `backend/app/services/evaluators/`.
2. Define a strict few-shot system prompt with injection defense delimiters.
3. Implement `evaluate(achievement, student_profile)` returning an `EvaluationResult`.
4. Register the evaluator dispatch in `backend/app/workers/evaluation_worker.py`.

### How to Add a New Coding Platform (e.g. Codeforces)
1. Create `backend/app/services/platforms/codeforces.py` inheriting from `BasePlatformProvider`.
2. Implement `platform_name`, `fetch_metrics(username)`, and `calculate_score(metrics)`.
3. Register the provider in [backend/app/services/platforms/registry.py](file:///home/tanishq/Projects/Student_LeaderBoard/backend/app/services/platforms/registry.py).

### How to Inspect Live Redis Streams & Rankings from Terminal
```bash
# Connect to Redis CLI in container
docker compose exec redis redis-cli

# View pending jobs in evaluation stream
XPENDING evaluation_stream ai_evaluation_group

# View top 10 ranked student IDs with scores
ZREVRANGE leaderboard:composite 0 9 WITHSCORES

# Get rank of specific student ID (0-indexed)
ZREVRANK leaderboard:composite "<student-uuid>"
```
