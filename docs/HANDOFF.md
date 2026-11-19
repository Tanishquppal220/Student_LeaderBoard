# 🏛️ Student Leaderboard System — Engineering Handoff & Technical Guide

This document is the master engineering handoff covering all **6 development sprints** of the Student Leaderboard System. It is designed for new developers, maintainers, and system architects. Rather than burying you in raw line-by-line code, it provides a comprehensive guide to **why** each technology and architecture was chosen, and **where** to find every component across the codebase.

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
9. [Event-Driven Data Flow & Lifecycle Trace](#9-event-driven-data-flow--lifecycle-trace)
10. [Configuration, Secrets & Environment Map](#10-configuration-secrets--environment-map)
11. [Developer Playbook: How to Extend & Maintain](#11-developer-playbook-how-to-extend--maintain)

---

## 1. System Architecture & Technology Map

### Why This Stack?

| Layer | Chosen Technology | Architectural Rationale & Why It Was Used |
| :--- | :--- | :--- |
| **Backend Framework** | **FastAPI 0.111** (Python 3.12) | High-throughput asynchronous performance built on Starlette and Pydantic v2. Native OpenAPI generation, dependency injection, and native WebSocket support. |
| **Relational Database** | **PostgreSQL 16** via **`asyncpg`** & SQLAlchemy 2.0 | Full ACID guarantees with non-blocking async connection pooling. Strictly typed relational schema required for university credential integrity. |
| **High-Speed Cache & Pub/Sub** | **Redis 7** (Alpine) | Dual role: (1) **Sorted Sets (`ZSET`)** for sub-millisecond $O(\log N + M)$ leaderboard ranking lookups; (2) **Pub/Sub Broker** for broadcasting live score deltas across distributed WebSocket servers. |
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

## 9. Event-Driven Data Flow & Lifecycle Trace

```mermaid
sequenceDiagram
    autonumber
    actor Student as Student User
    participant Browser as Web Browser (React 19)
    participant API as FastAPI Gateway
    participant Scoring as Scoring Service
    participant PG as PostgreSQL 16
    participant Redis as Redis 7 (ZSET & Pub/Sub)
    participant WS as WebSocket Clients

    Student->>Browser: Adds AWS Certification / Syncs GitHub
    Browser->>API: POST /api/v1/students/me/certifications
    API->>PG: INSERT into certifications table
    API->>Scoring: recalculate_student_score(student_id)
    Scoring->>PG: Fetch all verified student achievements
    Scoring->>Scoring: Apply S(x) = 100(1 - e^-x/K) & Formula Weights
    Scoring->>PG: UPDATE student_profiles (composite_score = 82.5)
    alt Student is Verified
        Scoring->>Redis: ZADD leaderboard:composite (82.5, student_id)
        Scoring->>Redis: PUBLISH leaderboard:updates (SCORE_UPDATED event)
        Redis->>API: Pub/Sub Listener catches event
        API->>WS: Broadcast JSON payload to active sockets
        WS->>Browser: OnEvent: reorder table & render RankShiftBadge (▲ +2)
    end
    API-->>Browser: HTTP 201 Created
```

---

## 10. Configuration, Secrets & Environment Map

All environment configuration is centrally managed via Pydantic Settings in [backend/app/core/config.py](file:///home/tanishq/Projects/Student_LeaderBoard/backend/app/core/config.py):

| Key | Default Value | Purpose & Where Used |
| :--- | :--- | :--- |
| `ENVIRONMENT` | `development` | Toggles debug modes, CORS allowances, and logging verbosity. |
| `DATABASE_URL` | `postgresql+asyncpg://...` | Connection string for PostgreSQL async connection pooling. |
| `REDIS_URL` | `redis://localhost:6379/0` | Connection string for Redis ZSET leaderboard cache and Pub/Sub broker. |
| `SECRET_KEY` | *(Secret string)* | Symmetric cryptographic key used to sign and verify JWT tokens. |
| `ALGORITHM` | `HS256` | HMAC algorithm for JWT signing. |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `60` | Validity window of the short-lived access token. |
| `REFRESH_TOKEN_EXPIRE_DAYS` | `7` | Validity window of the long-lived refresh token. |
| `GITHUB_CLIENT_ID` | `""` | OAuth Client ID from registered GitHub OAuth application. |
| `GITHUB_CLIENT_SECRET` | `""` | OAuth Client Secret used in backend token exchange. |
| `GITHUB_REDIRECT_URI` | `http://localhost:5173/auth/callback/github` | Whitelisted callback URL for GitHub OAuth. |

---

## 11. Developer Playbook: How to Extend & Maintain

### How to Run Quality Checks
```bash
# Full quality gate (Backend Ruff + Pytest 65 tests + Frontend Oxlint + Prettier + Build)
make check

# Backend test suite only
make test

# Frontend linting and formatting check
make lint
```

### How to Add a New Coding Platform (e.g. Codeforces)
1. Create `backend/app/services/platforms/codeforces.py` inheriting from `BasePlatformProvider`.
2. Implement `platform_name`, `fetch_metrics(username)`, and `calculate_score(metrics)`.
3. Register the provider in [backend/app/services/platforms/registry.py](file:///home/tanishq/Projects/Student_LeaderBoard/backend/app/services/platforms/registry.py):
   ```python
   PlatformRegistry.register(CodeforcesProvider())
   ```
4. The scoring engine and connected accounts endpoints will dynamically support Codeforces.

### How to Add a New Achievement Milestone Badge
1. Open [backend/app/services/badges.py](file:///home/tanishq/Projects/Student_LeaderBoard/backend/app/services/badges.py).
2. Add a new badge definition to `BADGE_DEFINITIONS` specifying `id`, `name`, `track`, `tier`, `description`, `criteria`, and the evaluation lambda.
3. The badge gallery automatically reflects the badge on the frontend with no manual database migration required.

### How to Inspect Live Redis Rankings from Terminal
```bash
# Connect to Redis CLI in container
docker compose exec redis redis-cli

# View top 10 ranked student IDs with scores
ZREVRANGE leaderboard:composite 0 9 WITHSCORES

# Get rank of specific student ID (0-indexed)
ZREVRANK leaderboard:composite "<student-uuid>"
```
