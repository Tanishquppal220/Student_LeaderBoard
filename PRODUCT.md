# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

- **University students**: Create a profile, connect GitHub and LeetCode accounts, upload and update verified academic and technical records (CGPA, certifications, MOOCs, hackathons, projects, publications, internships & job offers, workshops, and campus leadership), inspect AI scorecards and forensic/policy statuses, and track their standing and score breakdown.
- **Faculty, placement officers, and admins (teachers)**: Audit and verify student submissions, triage flagged/clarification items with side-by-side document forensics, customize scoring formula weights across 9 evaluation parameters, inspect department analytics, run natural-language semantic candidate searches, and filter/sort the leaderboard to generate company-ready shortlists with CSV export.

## Product Purpose

**StudentRank** gives engineering colleges a single verified source of truth for student capability beyond raw CGPA. Students keep their portfolios up to date in one place; teachers and placement coordinators filter, semantically match, and export verified candidate shortlists in seconds when recruiters ask for specific specializations and cutoffs.

## Positioning

Unlike static grade sheets or gameable coding-only leaderboards, StudentRank combines:
1. **Anti-gaming saturation math** (`S(x) = 100 * (1 - e^(-x/K))`) and rank-ordered geometric decay (`gamma = 0.70`) for projects and deduplicated internships so volume spam or repeat proof filings cannot outrank substantive work.
2. **Local NLP, document forensics & hardened proof policies**: CPU-only `PyMuPDF`/`RapidOCR` text extraction, multi-signal tamper detection (PDF metadata/layout/whiteout, JPEG ELA/Laplacian sharpness, QR/URL extraction), cross-student SHA-256 and near-duplicate upload blocking, AST + README-vs-code alignment for repositories, and strict internship/job-offer proof-stage rules (offer-letter-only holds, unpaid caps with LOR + technical work-summary merit upgrades, and verified stipend/CTC checks).
3. **Quarantined admin verification** where unverified accounts can build privately (`is_verified = false`) while only verified profiles enter public rankings, semantic search, and recruiter shortlists.
4. **Sub-millisecond Redis Sorted Set (`ZSET`) ranking** paired with live WebSocket updates (`leaderboard:events` Pub/Sub) and multi-criteria cohort filtering plus hybrid BM25 + TF-IDF semantic search (`POST /api/v1/leaderboard/semantic-match`).

## Operating Context

- **Academic cohorts**: Programs (`BTech`, `MTech`, `BCA`, `MCA`, `BSc`, `MSc`), branches (`CSE`, `AIML`, `Cybersecurity`, `AI/DS`, `IT`, `ECE`, `EEE`, `MECH`, `CIVIL`), and passing batches (`2024`–`2030`).
- **Evaluation dimensions**: Overall Composite, Coding & Problem Solving (GitHub + LeetCode), Academics (CGPA), and Innovation & Building (Projects + Hackathons), backed by 9 underlying weighted formula tracks summing to 100%.
- **Recruitment drives**: Placement officers receive ad-hoc company criteria (e.g., "Top 20 AIML students with CGPA >= 8.0" or skill-stack/JD queries via `POST /api/v1/leaderboard/semantic-match`) and need an immediate shortlist view and streaming CSV export.

## Capabilities and Constraints

- Existing stack: React 19, TypeScript, Vite 8, Tailwind CSS v4 (`frontend/`), backed by FastAPI, PostgreSQL 16, Redis 7, Redis Streams, and WebSockets (`backend/`).
- Routes: public landing page (`/`), live leaderboard (`/leaderboard`), authentication (`/login`, `/register`), GitHub OAuth callback (`/auth/callback/github`), student portal (`/student`, `/student/platforms`, `/student/breakdown`), and admin console (`/admin`, `/admin/export`).
- Public leaderboard and semantic match only rank verified students (`is_verified = true`), and only `VERIFIED` achievements contribute points to institutional scores.

## Brand Commitments

- **Product name**: `StudentRank`
- **Visual design system**: Warm paper-calm Notion aesthetic (`#f6f5f4` soft canvas, `#ffffff` elevated surface, `#0075de` primary blue action, `#000000` / `#31302e` / `#615d59` ink hierarchy, `#e6e6e6` hairline borders, subtle sticker palette reserved strictly for category/policy/status badges).
- **Minimal, non-AI-template feel**: No synthetic developer-preview health widgets, no floating emoji stickers, no gratuitous glow/gradient clutter, no generic icon-plus-text card grids.

## Evidence on Hand

- Live FastAPI backend with PostgreSQL/Redis schema (`backend/app/models/`), 9-parameter scoring (`backend/app/services/scoring.py`), local NLP & forensics pipeline (`backend/app/services/nlp/`), domain evaluators (`backend/app/services/evaluators/`), leaderboard ZSET + SQL fallback + semantic search (`backend/app/api/v1/leaderboard.py`), upload deduplication/forensics (`backend/app/api/v1/uploads.py`), internship proof-stage updates (`backend/app/api/v1/students.py`), and streaming CSV export (`backend/app/api/v1/export.py`).
- Backend test suite (`backend/tests/`: 39 test files, 253 test functions / 296 collected test cases).

## Product Principles

1. **Data clarity over decoration**: Rankings, scores, forensic flags, and verification statuses are the interface; chrome stays quiet.
2. **Instant teacher shortlisting**: Filtering by specialization, minimum CGPA, sort order, and Top-N count — or matching against a JD — must stay fast and transparent.
3. **Low-friction student updates**: Adding an achievement, attaching follow-up internship completion/LOR proof, or syncing GitHub/LeetCode uses clear, direct controls.
4. **Honest verification boundaries**: Pending, offer-letter-only hold, unpaid cap, flagged, and verified states and active scoring weights are always explicit.

## Accessibility & Inclusion

- High-contrast text on `#f6f5f4` / `#ffffff`, keyboard-accessible tabs, tables, and dialogs, explicit `<label>` elements on all filters and form fields, and `tabular-nums` on all scores, ranks, and CGPAs.
