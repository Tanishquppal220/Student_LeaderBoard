# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

- **University students**: Create a profile, connect GitHub and LeetCode accounts, upload and update verified academic and technical records (CGPA, certifications, MOOCs, hackathons, projects, publications, internships, workshops, and campus leadership), and track their standing and score breakdown.
- **Faculty, placement officers, and admins (teachers)**: Audit and verify student submissions, customize scoring formula weights across 9 evaluation parameters, inspect department analytics, and filter/sort the leaderboard to generate company-ready shortlists (such as the top 20 students in AIML or Cybersecurity) with CSV export.

## Product Purpose

**StudentRank** gives engineering colleges a single verified source of truth for student capability beyond raw CGPA. Students keep their portfolios up to date in one place; teachers and placement coordinators filter, sort, and export verified candidate shortlists in seconds when recruiters ask for specific specializations and cutoffs.

## Positioning

Unlike static grade sheets or gameable coding-only leaderboards, StudentRank combines:
1. **Anti-gaming saturation math** (`S(x) = 100 * (1 - e^(-x/K))`) and rank-ordered geometric decay (`gamma = 0.70`) for projects so volume spam cannot outrank substantive work.
2. **Quarantined admin verification** where unverified accounts can build privately but only verified profiles enter public rankings and recruiter shortlists.
3. **Sub-millisecond Redis Sorted Set (`ZSET`) ranking** paired with live WebSocket updates and multi-criteria cohort filtering (program, branch including AIML and Cybersecurity, batch, minimum CGPA, Top-N shortlist slicing, and custom dimension/sort views).

## Operating Context

- **Academic cohorts**: Programs (`BTech`, `MTech`, `BCA`, `MCA`, `BSc`, `MSc`), branches (`CSE`, `AIML`, `Cybersecurity`, `AI/DS`, `IT`, `ECE`, `EEE`, `MECH`, `CIVIL`), and passing batches (`2024`–`2030`).
- **Evaluation dimensions**: Overall Composite, Coding & Problem Solving (GitHub + LeetCode), Academics (CGPA), and Innovation & Building (Projects + Hackathons), plus 9 underlying weighted formula tracks summing to 100%.
- **Recruitment drives**: Placement officers receive ad-hoc company criteria (e.g., "Top 20 AIML students with CGPA >= 8.0" or "Top 20 Cybersecurity students sorted by coding + certifications") and need an immediate shortlist view and CSV export.

## Capabilities and Constraints

- Existing stack: React 19, TypeScript, Vite, Tailwind CSS v4 (`frontend/`), backed by FastAPI, PostgreSQL 16, Redis 7, and WebSockets (`backend/`).
- Public landing page (`/`) introduces StudentRank for students and teachers/TPOs; live leaderboard (`/leaderboard`) supports multi-criteria filtering, Top-N shortlist limits, custom sorting, and authenticated student showcase inspection; student portal (`/student`) manages profile, connected accounts, achievements, score breakdown, and badges; admin console (`/admin`) handles student verification, AI triage queue, scoring formula weights, analytics, and CSV export.
- Public leaderboard only ranks verified students (`is_verified = true`).

## Brand Commitments

- **Product name**: `StudentRank`
- **Visual design system**: Warm paper-calm Notion aesthetic defined in `DESIGN.md` (`#f6f5f4` soft canvas, `#ffffff` elevated surface, `#0075de` primary blue action, `#000000` / `#31302e` / `#615d59` ink hierarchy, `#e6e6e6` hairline borders, subtle sticker palette reserved strictly for category/badge accents).
- **Minimal, non-AI-template feel**: No synthetic developer-preview health widgets, no floating emoji stickers, no gratuitous glow/gradient clutter, no generic icon-plus-text card grids.

## Evidence on Hand

- Live FastAPI backend and PostgreSQL/Redis schema with 9-parameter scoring (`backend/app/services/scoring.py`), leaderboard ZSET + relational fallback (`backend/app/api/v1/leaderboard.py`), and streaming CSV export (`backend/app/api/v1/export.py`).
- Existing `DESIGN.md` defining the Notion Analysis token system.
- Backend test suite (`backend/tests/`, including `test_leaderboard_api.py`, `test_export_api.py`, `test_scoring_api.py`).

## Product Principles

1. **Data clarity over decoration**: Rankings, scores, and verification statuses are the interface; chrome stays quiet.
2. **Instant teacher shortlisting**: Filtering by specialization (AIML, Cybersecurity, CSE, etc.), minimum CGPA, sort order, and Top-N count must feel effortless on one screen.
3. **Low-friction student updates**: Adding an achievement or syncing GitHub/LeetCode takes clear, direct controls without modal maze clutter.
4. **Honest verification boundaries**: Pending vs. verified status and active scoring weights are always transparent.

## Accessibility & Inclusion

- High-contrast text on `#f6f5f4` / `#ffffff`, keyboard-accessible tabs, tables, and dialogs, explicit `<label>` elements on all filters and form fields, and `tabular-nums` on all scores, ranks, and CGPAs.
