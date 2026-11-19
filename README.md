<p align="center">
  <img src="./assets/readme/hero.svg" width="100%" alt="Student Leaderboard System — Anti-gaming, multi-dimensional student ranking engine with Redis Sorted Sets and live WebSocket sync">
</p>

<p align="center">
  <a href="#quickstart"><img src="https://img.shields.io/badge/FastAPI-0.111-009688?style=flat-square&logo=fastapi&logoColor=white" alt="FastAPI"></a>
  <a href="#quickstart"><img src="https://img.shields.io/badge/React-19.0-61DAFB?style=flat-square&logo=react&logoColor=black" alt="React 19"></a>
  <a href="#quickstart"><img src="https://img.shields.io/badge/PostgreSQL-16-4169E1?style=flat-square&logo=postgresql&logoColor=white" alt="PostgreSQL 16"></a>
  <a href="#quickstart"><img src="https://img.shields.io/badge/Redis-7.0-DC382D?style=flat-square&logo=redis&logoColor=white" alt="Redis 7"></a>
  <a href="#quickstart"><img src="https://img.shields.io/badge/TailwindCSS-v4.0-38BDF8?style=flat-square&logo=tailwindcss&logoColor=white" alt="Tailwind v4"></a>
  <a href="#verification--testing"><img src="https://img.shields.io/badge/Tests-65%20Passing-10B981?style=flat-square&logo=pytest&logoColor=white" alt="Pytest 65 Passing"></a>
  <a href="#verification--testing"><img src="https://img.shields.io/badge/Linter-Oxlint%20%2B%20Ruff-blueviolet?style=flat-square" alt="Oxlint + Ruff"></a>
</p>

---

## What It Is

**Student Leaderboard** is an institutional intelligence and talent discovery platform for universities. It evaluates engineering students across **coding platforms (GitHub + LeetCode)**, **academics (CGPA)**, and **portfolio milestones (8 normalized achievement types)**, generating a transparent, cheat-resistant composite score.

Traditional college leaderboards suffer from two fatal flaws:
1. **Gaming & Spamming**: Students spam trivial GitHub repositories, fork popular projects, or claim duplicate participation certificates to inflate raw counts.
2. **Query Bottlenecks**: Executing SQL table scans with dynamic multi-criteria sorts across thousands of students degrades database performance.

This platform resolves both through an **anti-gaming logarithmic saturation mathematical engine** and a **sub-millisecond Redis Sorted Set (`ZSET`) rank index** streamed to clients via **WebSockets**.

---

## Why It Is Different

### 1. Anti-Gaming Logarithmic Saturation
Raw counts do not scale linearly. Each category is normalized using an asymptotic saturation curve with diminishing returns:

$$S(x) = 100 \times \left(1 - e^{-\frac{x}{K}}\right)$$

* A student's first 5 merged pull requests or 50 LeetCode problems provide significant score velocity.
* Moving from 500 to 1,000 duplicate repositories yields marginal gains, disincentivizing automated spam.
* Parameter $K$ is tuned individually per dimension to maintain balanced distribution.

### 2. Multi-Dimensional Leaderboard Views
Students and recruiters can filter rankings across four distinct dimensions:
* **Overall Composite Leaderboard**: Full multi-parameter institutional evaluation.
* **Coding & Problem Solving**: Ranked strictly by verified GitHub contributions and LeetCode solved counts.
* **Academic Excellence**: Ranked strictly by verified university CGPA.
* **Innovation & Hackathons**: Ranked by hackathon podiums, research publications, and open-source projects.
* **Cohort Isolation**: Instant cohort filtering by Academic Program (e.g., *BTech*), Branch (*CSE, ECE*), and Batch (*2026, 2027, 2028*).

### 3. Dynamic Formula Governance
Admins can adjust institutional priority weights in real time using interactive formula sliders:
* Sliders enforce a strict **100.0% constraint**.
* Saving a new formula creates an immutable versioned record in PostgreSQL.
* Triggers an asynchronous batch recalculation that updates all student scores and re-indexes the Redis ranking cache.

### 4. Real-Time Live Sync & Position Shift Badges
* Any score recalculation publishes an event to Redis Pub/Sub channel `leaderboard:updates`.
* The FastAPI WebSocket gateway (`/ws/leaderboard`) broadcasts deltas to connected clients.
* Students observe live row re-ordering, podium animations, and rank change badges (e.g., `▲ +2 ranks`, `▼ -1 rank`).

### 5. Automated 12-Tier Badge Recognition & Placement Export
* **Milestone Engine**: Evaluates student profiles and unlocks badges across 4 tiers (*Platinum, Gold, Silver, Bronze*) and 4 tracks (*Coding, Academics, Innovation, Campus Leadership*).
* **Placement Cell Exporter**: Training & Placement Officers can export filtered student directories to CSV with custom thresholds (e.g., Minimum CGPA ≥ 8.5, Min Score ≥ 70, CSE only).

---

## System Architecture

<p align="center">
  <img src="./assets/readme/architecture.svg" width="100%" alt="Student Leaderboard System Architecture Diagram">
</p>

### Architectural Tiers:
1. **Client Tier (React 19 + Vite + Tailwind v4)**: Notion-styled productivity aesthetic with off-white canvas (`#f6f5f4`), hairline borders (`#e6e6e6`), and high-contrast typography. Features Top-3 podium, floating sticky "My Rank" bar, and public student showcase modals.
2. **API Gateway Tier (FastAPI 0.111)**: Async REST endpoints with OAuth2 Bearer JWT security, role-based access control (`STUDENT` vs `ADMIN`), and WebSocket broadcast manager.
3. **Logic & Provider Tier (Python 3.12)**:
   - **GitHub Provider**: OAuth 2.0 flow elevating API limits to 5,000 req/hr per student.
   - **LeetCode Provider**: Queries LeetCode's public GraphQL API for problem counts and contest ratings.
   - **Scoring Engine**: Logarithmic saturation and dynamic weight batch updates.
4. **Data & Cache Tier (PostgreSQL 16 + Redis 7)**:
   - **PostgreSQL 16**: Relational master store with 8 normalized achievement tables and Alembic migrations.
   - **Redis 7 ZSET**: Sub-millisecond rank lookups via `ZREVRANGE` and `ZREVRANK` in $O(\log N + M)$ time.
   - **Redis 7 Pub/Sub**: Real-time event broker for distributed WebSocket broadcasting.

---

## Quickstart

### Prerequisites
* [Docker & Docker Compose](https://docs.docker.com/get-docker/)
* [Python 3.12+](https://www.python.org/) with [`uv`](https://github.com/astral-sh/uv)
* [Node.js 20+](https://nodejs.org/) with `npm`

### Method A: Local Development with Hot-Reload (Recommended)

1. **Clone the repository**:
   ```bash
   git clone https://github.com/your-org/student-leaderboard.git
   cd student-leaderboard
   ```

2. **Configure environment variables**:
   ```bash
   cp .env.example .env
   ```

3. **Start isolated database containers**:
   ```bash
   make db-up
   ```
   *This starts PostgreSQL 16 on port `5432` and Redis 7 on port `6379` in the background.*

4. **Launch backend server**:
   ```bash
   make backend
   ```
   *Runs FastAPI at `http://localhost:8000` with hot-reload and OpenAPI docs at `/docs`.*

5. **Launch frontend web client**:
   ```bash
   make frontend
   ```
   *Runs Vite + React 19 at `http://localhost:5173`.*

---

### Method B: Fully Containerized Stack

To run the entire system (Databases, Backend, and Frontend) in Docker:
```bash
docker compose --profile full up --build -d
```
Access the client at `http://localhost:5173` and backend at `http://localhost:8000`.

---

## Demo Credentials

The database automatically initializes with sample verified data:

| Role | Email | Password | Access Capabilities |
| :--- | :--- | :--- | :--- |
| **Administrator** | `admin@university.edu` | `AdminSecretPassword123!` | Formula Sliders, Student Verification, Inspection Modal, Analytics, CSV Export |
| **Demo Student** | `demo_student@university.edu` | `SecurePassword123!` | Rank #1 Portfolio, 8 Achievement Dimensions, GitHub & LeetCode Sync, Badge Gallery |

---

## Useful Commands

All standard maintenance tasks are coordinated via the root `Makefile`:

```bash
make help        # Display all available development commands
make db-up       # Start PostgreSQL and Redis containers in background
make db-down     # Stop PostgreSQL and Redis containers
make db-status   # Inspect container status
make db-logs     # Follow database logs in real time
make backend     # Run FastAPI with uvicorn reload
make frontend    # Run React 19 client with Vite reload
make check       # Run full quality gate (Ruff + Pytest + Oxlint + Prettier + Vite build)
make test        # Run backend pytest suite (65 tests)
make lint        # Run backend Ruff and frontend Oxlint/Prettier checks
```

---

## Verification & Testing

The codebase enforces strict code quality and formatting parity:
* **Backend**: Ruff for linting/formatting + Pytest for async tests.
* **Frontend**: Rust-based Oxlint (45ms execution) + Prettier with `printWidth: 88` + TypeScript compilation.

To execute the complete full-stack quality check:
```bash
make check
```

**Test Suite Coverage (65 Tests Passing)**:
* `tests/test_auth.py`: JWT generation, refresh tokens, role guards.
* `tests/test_scoring_engine.py`: Logarithmic saturation curves, weight recalculations.
* `tests/test_leaderboard_api.py`: Redis ZSET ranking, podium endpoints, cohort filters.
* `tests/test_websockets.py`: Event streaming, pub/sub reconnection.
* `tests/test_badges_api.py`: 12-tier badge milestone evaluations.
* `tests/test_analytics_api.py`: Comparative branch histograms, platform adoption.
* `tests/test_export_api.py`: Placement officer CSV streaming and filtering.

---

## API Reference Overview

| Endpoint | Method | Role | Description |
| :--- | :---: | :---: | :--- |
| `/api/v1/auth/login` | `POST` | Public | Authenticate student or admin and receive JWT token pair |
| `/api/v1/leaderboard` | `GET` | Public | Paginated rankings with dimension and cohort filters |
| `/api/v1/leaderboard/podium` | `GET` | Public | Enriched top-3 students for podium presentation |
| `/api/v1/leaderboard/rank/me` | `GET` | Student | Logged-in student's live rank, total cohort, and point delta |
| `/api/v1/students/{id}/public` | `GET` | Authenticated | Verified public showcase profile without exposing private emails |
| `/api/v1/scoring/breakdown/me` | `GET` | Student | Transparent score breakdown across all evaluated dimensions |
| `/api/v1/admin/formula` | `GET/PUT` | Admin | Retrieve or revise institutional formula weights |
| `/api/v1/admin/analytics` | `GET` | Admin | Comparative branch score distributions and platform adoption |
| `/api/v1/admin/export/placements` | `GET` | Admin | Stream CSV of verified students with customizable filters |
| `/ws/leaderboard` | `WS` | Public | Real-time WebSocket event stream for live rank updates |

---

## Institutional Documentation & Architecture Guides

* 🎯 **[Core Need & Proposed Solution](docs/CORE_NEED_AND_SOLUTION.md)**: Institutional whitepaper on the failure of CGPA-only evaluation, anti-gaming logarithmic saturation math, and stakeholder value for students, placement cells, and university deans.
* 🏛️ **[Engineering Handoff Guide](docs/HANDOFF.md)**: Deep-dive technical guide covering all 6 development sprints, architectural decisions (*why was what used*), component maps (*where to look for things*), and operational playbooks.

---

## License

Distributed under the [MIT License](LICENSE).
