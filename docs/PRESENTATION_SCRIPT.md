# StudentRank — Presentation Spoken Script (Slides 01–14)

Use this slide-by-slide spoken script alongside [`StudentRank_Presentation.html`](StudentRank_Presentation.html) (~8–10 minutes total).  
**Shortcuts while presenting:** `←`/`→` or `Space` to advance slides, `N` for Speaker/Viva Notes, `G` for Grid Overview, `F` for Fullscreen.  
For follow-up examiner questions, see [`VIVA_QUESTIONS_AND_ANSWERS.md`](VIVA_QUESTIONS_AND_ANSWERS.md).

---

## Slide 01 — Title & Executive Overview (~35s)
> "Good morning/afternoon everyone. Today I'm presenting **StudentRank**, an anti-gaming institutional student evaluation and talent discovery platform.  
> Universities today struggle to evaluate students fairly beyond just CGPA, and naive point-based leaderboards are easy to game. StudentRank solves this by combining **calibrated anti-gaming math**, **local CPU NLP and ONNX tamper forensics**, **Redis Sorted Sets** for sub-millisecond rankings, and **autonomous AI evaluation** backed by human admin triage."

---

## Slide 02 — Why Traditional College Leaderboards Fail (~40s)
> "Why do traditional college leaderboards fail? There are four predictable problems.  
> First, **gaming and volume spam**: if every project or certificate adds linearly, submitting 15 small tutorial repos or duplicate certificates beats one genuine production system.  
> Second, **database bottlenecks**: running heavy multi-table SQL joins and sorting on every page load slows down as student data grows.  
> Third, **forged PDFs and adversarial inputs**: uploaded proofs can be edited in Canva or Photoshop, copied from another student, or even contain hidden prompt-injection text targeting AI graders.  
> Fourth, **placement friction**: placement officers need instant, verified shortlists rather than manual spreadsheets."

---

## Slide 03 — One Verified Source of Truth Across Three Roles (~40s)
> "StudentRank serves three user roles with a strict verification boundary—unverified accounts can build privately, but only `is_verified = true` students enter public rankings.  
> **Students** manage portfolios across 8 achievement domains, sync GitHub and LeetCode, upload proofs with LORs, and respond to AI clarifications.  
> **Faculty and Admins** approve accounts, review suspicious items in the Triage Queue with forensics badges, and tune the 9 scoring weights.  
> **Placement Officers** filter across 4 dimensions—Overall, Coding, Academics, and Innovation—search candidates using our hybrid semantic match API, and export filtered cohorts to CSV."

---

## Slide 04 — Four-Tier Event-Driven Architecture (~45s)
> "Here is our four-tier architecture.  
> On the left, **Tier 1** is a React 19 + TypeScript + Tailwind frontend with live WebSocket updates.  
> **Tier 2** is our async FastAPI gateway exposing 9 REST routers, WebSocket fan-out, and a background `EvaluationWorker` daemon.  
> **Tier 3** holds our domain logic: the `ScoringEngine`, GitHub/LeetCode providers, our local CPU NLP and ONNX pipeline, and 5 AI evaluators routed through a model-agnostic LLM gateway supporting AWS Bedrock, OpenAI-compatible servers like Ollama, or a Mock provider.  
> **Tier 4** pairs PostgreSQL 16 as the ACID master store with Redis 7 / Memurai and isolated quarantine storage."

---

## Slide 05 — Anti-Gaming Saturation, Decay & Deduplication (~45s)
> "To stop point-farming by math, every non-CGPA dimension uses an exponential saturation curve, $S(x) = 100(1 - e^{-x/K})$, which rewards real depth and flattens out spam.  
> For Projects and Internships, we also sort verified items descending and apply **rank-ordered geometric decay** ($\gamma = 0.70$), plus **company and date-overlap deduplication** for internships.  
> *(Cue: Click the interactive Geometric Decay buttons on the slide)*  
> As you can see here, 10 trivial 5-point tutorial apps converge to just `23.66` out of 100, whereas a single 45-point flagship system immediately scores `52.76`—and upload order never penalizes your best work."

---

## Slide 06 — PostgreSQL 16 Relational Schema & Audit Design (~30s)
> "PostgreSQL 16 is our source of truth via async SQLAlchemy and 6 Alembic migrations.  
> Alongside `users`, `student_profiles`, `connected_accounts`, immutable versioned `scoring_weights`, and `achievement_clarifications`, achievements are normalized across 8 tables—5 AI-evaluated and 3 rule-based. Notice that `internships` tracks `entry_type`, `proof_stage`, dates, annual CTC, `work_summary`, and optional LOR document hashes."

---

## Slide 07 — Redis 7 / Memurai: Four Roles in One Store (~40s)
> "Instead of adding heavy brokers like RabbitMQ or Celery, Redis handles four roles in one lightweight store:  
> 1. **Sorted Sets (`ZSET`)** for all 4 dimensions, giving $O(\log N + M)$ top-N lookups and $O(\log N)$ 'My Rank' lookups.  
> 2. **Redis Streams (`stream:evaluations`)** so document uploads return immediately while the worker evaluates asynchronously.  
> 3. **Pub/Sub (`leaderboard:events`)** pushing live rank shifts over WebSockets.  
> 4. **Platform caching and 1-hour sync cooldowns** to protect GitHub and LeetCode API quotas. And if Redis is cold or cohort filters are active, we cleanly fall back to indexed PostgreSQL."

---

## Slide 08 — Local CPU NLP & Document Intelligence Pipeline (~45s)
> "Before any untrusted PDF or repository reaches a cloud LLM, it passes through our local CPU NLP pipeline in `services/nlp/`:  
> - **Dual-path extraction:** `PyMuPDF` reads digital PDFs directly; `RapidOCR` only runs as a fallback on images or when extracted text is under 40 characters.  
> - **Name and skill NLP:** `RapidFuzz` blended with OCR homoglyph checks (`0/1/5`) and phonetic/consonant-skeleton matching handles spelling and transliteration noise, while `skill_extractor` normalizes tech stacks with short-token guards.  
> - **Code-to-README alignment:** Python `ast.parse` extracts real symbols and docstrings, then `BM25Okapi` plus `TF-IDF` exposes `unbacked_readme_terms` so exaggerated READMEs are caught.  
> - **Sparse Hybrid IR:** `text_similarity.py` catches cropped near-duplicate uploads at `>= 0.88` and powers `$0`-cost recruiter semantic search."

---

## Slide 09 — CPU ONNX Models: BERT Guard & 24-Feature Tamper (~45s)
> "We also trained two compact CPU ONNX models on Google Colab—running via `onnxruntime` with zero PyTorch or Transformers dependency in production, totaling `11.4 MB`.  
> First, `nlp_guard_and_substance.onnx` is an INT8-quantized 4-layer BERT with a custom pure-Python WordPiece tokenizer (`30,522` vocab). Trained on `7,862` samples including `deepset` and `safe-guard`, it achieves `0.9697` Macro-F1 on prompt-injection detection and also scores internship `work_summary` technical substance.  
> Second, `tamper_clf.onnx` (`0.57 MB`, `ECE = 0.00633`) is a calibrated HistGradientBoosting classifier over 24 forensic features—PDF revisions, Canva/Photoshop tags, font-span swaps, whiteouts, JPEG Error Level Analysis, blur variance, and QR extraction—blended `0.75 * heuristic + 0.25 * onnx_prob`. Because `AIForge-Doc-v1` was gated, we are transparent that the tamper and substance splits are programmatic/curated, which is why deterministic heuristics carry 75% weight."

---

## Slide 10 — Model-Agnostic Evaluators & Hardened Policy Gates (~40s)
> "Our `BaseLLMClient` works identically across AWS Bedrock, OpenAI-compatible local models, or Mock mode.  
> All untrusted text is fenced inside `<untrusted_student_*>` XML tags and flagged if our BERT guard fires.  
> Most importantly, deterministic gates prevent LLM loopholes: in `InternshipEvaluator`, offer-letter-only submissions are held at `0` points until joining or completion proof arrives, unverified stipends fail with `stipend_mismatch`, and unpaid internships cap at `5–6` points—unlocking up to `22` points only with a clean LOR and BERT-verified technical work summary."

---

## Slide 11 — Confidence & Forensics Triage State Machine (~35s)
> "Every submission moves through a deterministic triage state machine.  
> Submissions with confidence `>= 0.85` and clean forensics auto-verify, update PostgreSQL and Redis ZSETs, and broadcast live WebSocket updates.  
> Moderate tamper scores (`0.40–0.74`), offer-letter holds, or `0.60–0.85` confidence route to `NEEDS_CLARIFICATION`, letting students upload proof or reply. Anything `< 0.60` or flagged for fraud/high tampering (`>= 0.75`) is isolated in `FLAGGED_FOR_REVIEW` with `0` points until an admin reviews it."

---

## Slide 12 — Authentication, RBAC & Zero-Trust Quarantine (~30s)
> "Security is enforced across four layers: `bcrypt` password hashing with 60-minute access and 7-day refresh JWTs backed by an Axios single-refresh lock; strict `STUDENT` vs `ADMIN` route guards; zero-trust upload quarantine checking MIME, 10 MB size, exact `SHA-256` hashes, and `>= 0.88` near-duplicate text; and strict `ENVIRONMENT=production` isolation that disables demo credentials and debug logging."

---

## Slide 13 — Notion-Calm UI & Forensics-Aware Governance (~30s)
> "On the frontend, we follow a clean Notion-inspired design focused on data clarity—a live podium and filterable leaderboard, a student workspace with `ScorecardModal` badges like *Offer-Letter Hold*, *Unpaid Cap*, and *LOR Verified*, and an Admin Triage Queue showing PDFs side-by-side with tamper scores and extracted QR/URL links—plus an interactive `/nlp-pipeline.html` walkthrough."

---

## Slide 14 — Engineering Quality Gates & Takeaways (~30s)
> "Finally, the entire platform is backed by automated quality gates: **40 pytest suites** exercising real CPU ONNX inference, Redis Streams, WebSockets, and scoring math; **Ruff** for Python linting; **Oxlint, Prettier, and TypeScript builds** on the frontend; and GitHub Actions CI/CD deploying to AWS EC2.  
> To summarize: StudentRank delivers fairness through math, trust through local NLP and forensics before LLMs, and speed through Redis. Thank you—I'm ready for your questions."
