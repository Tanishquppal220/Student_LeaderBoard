# Student_LeaderBoard — Applied NLP & Document Intelligence Presentation Guide

> **How to pitch this tomorrow:** Present this as an **Applied NLP, Document Intelligence, Information Retrieval, and Adversarial Robustness system** for automated verification of unstructured academic evidence (resumes, certificates, offer letters, Letters of Recommendation, GitHub READMEs + Python ASTs, and recruiter queries)—using a **hybrid pipeline of classical lexical IR, phonetic/orthographic string matching, fine-tuned INT8 BERT ONNX inference, calibrated tabular forensics, and neuro-symbolic LLM guardrails** on a CPU-only production host.

---

## 1. 30-Second Opening Pitch (NLP Framing)

> *"Student portfolios and university placement portals suffer from unstructured, noisy, and adversarial text & document inputs—scanned certificates with OCR typos, unverified offer letters, inflated GitHub READMEs, and hidden prompt-injection attacks. Instead of building a naive third-party LLM API wrapper, I designed a multi-stage **NLP & Document Intelligence pipeline** combining dual-path OCR, orthographic/phonetic entity matching, code-to-README lexical alignment, sparse hybrid information retrieval (BM25 + char/word TF-IDF), a Colab-trained INT8 BERT multi-task classifier, and a calibrated 24-feature document tamper classifier—all running locally on CPU via `onnxruntime` before any constrained LLM rubric call."*

---

## 2. NLP Pipeline Architecture

```mermaid
flowchart TB
    subgraph ING["1. Ingestion & Text Extraction"]
        Doc["PDF / Image Upload"] --> Extractor["document_extractor.py\nPyMuPDF Native (<20 pages)\n+ Conditional RapidOCR Fallback (<40 chars)"]
        Repo["GitHub Tree + README"] --> AST["github_crawler.py\nPython ast.parse Symbol Graph"]
    end

    subgraph FEAT["2. Lexical, Phonetic & Structural NLP"]
        Extractor --> NameMatch["name_matching.py\nRapidFuzz + OCR Homoglyphs + Phonetic Skeleton"]
        Extractor --> NearDup["text_similarity.py\nTF-IDF (word 1-2 + char 3-5) + 3-gram Jaccard >= 0.88"]
        Extractor --> Forensics["document_forensics.py\n24 PDF/Layout/ELA/Sharpness/QR Features"]
        AST --> Align["readme_alignment.py\nIdentifier Splitting + BM25Okapi + TF-IDF Cosine"]
    end

    subgraph ML["3. Colab-Trained ONNX Models (CPU Runtime)"]
        Forensics --> TamperONNX["tamper_clf.onnx (0.57 MB)\nCalibrated HistGradientBoosting (ECE 0.0063)"]
        Extractor --> BertONNX["nlp_guard_and_substance.onnx (10.83 MB INT8)\ngoogle/bert_uncased_L-4_H-256_A-4\nPure-Python WordPiece (30,522 vocab)"]
        Align --> BertONNX
    end

    subgraph GUARD["4. Neuro-Symbolic Gates & IR"]
        TamperONNX --> Gate["Deterministic Policy & Triage Gates\n- Tamper >= 0.75 -> Fraud Flag\n- Offer-Only -> Hold (0 pts)\n- Unpaid Cap (5-6 pts) vs LOR + Substance (<=22 pts)\n- Untrusted Delimiter Fencing"]
        BertONNX --> Gate
        NameMatch --> Gate
        Gate --> LLM["Constrained LLM Rubric\n+ skill_extractor.py Canonicalization"]
        LLM --> Search["Recruiter Semantic Search\nPOST /leaderboard/semantic-match\nBM25 + TF-IDF Hybrid Ranker ($0 LLM tokens)"]
    end
```

---

## 3. Core NLP & ML Components (Technical Deep Dive)

### 3.1 Document Ingestion & Dual-Path OCR
- **File:** `backend/app/services/nlp/document_extractor.py`
- **Problem:** Raw binary PDFs cannot be processed by downstream text classifiers or OpenAI-compatible vision endpoints (`image_url` rejects `application/pdf`). Unconditionally running OCR on every digital PDF wastes CPU and introduces OCR noise.
- **Approach:**
  1. **Native Digital Extraction First:** Uses `PyMuPDF` (`MAX_NATIVE_PDF_PAGES = 20`) inside `asyncio.to_thread` to extract clean text directly when available (`confidence = 1.0`).
  2. **Conditional Optical Fallback:** Only triggers `RapidOCR` ONNX (`OCR_DPI = 150`, bounded to `MAX_OCR_PAGES = 3`) when native text falls below `NLP_MIN_OCR_CHARS = 40` (e.g., scanned images or flattened PDFs), propagating mean token recognition confidence (`0.0–1.0`).
  3. **Vision Provider Normalization:** `OpenAICompatibleProvider` (`openai_provider.py`) converts PDFs into bounded extracted text (`MAX_EXTRACTED_PROMPT_CHARS = 4000`) plus rasterized PNG page images.

### 3.2 Approximate Name Matching Under OCR & Transliteration Noise
- **File:** `backend/app/services/nlp/name_matching.py`
- **Problem:** Exact or naive edit-distance string matching fails on real academic documents due to token reordering (`"Sharma Rohan"` vs `"Rohan Sharma"`), middle initials, diacritics, OCR digit-letter homoglyphs (`0`/`o`, `1`/`l`/`i`, `5`/`s`), and transliteration variants (`"Mohammed"` vs `"Muhammad"`).
- **Approach (`compute_name_similarity`):**
  1. Filters placeholder tokens, NFKD-normalizes accents, and strips honorifics (`Mr.`, `Ms.`, `Dr.`, etc.).
  2. Generates bounded OCR homoglyph substitution variants (capped at `_MAX_ONE_AMBIGUITIES = 4` to prevent combinatorial explosion).
  3. Computes a weighted ensemble over lexical, phonetic, and consonant-skeleton views:
     - **Lexical blend:** `0.45 * token_set_ratio + 0.35 * token_sort_ratio + 0.20 * JaroWinkler` (via `rapidfuzz`)
     - **Final score:** `0.50 * lexical + 0.30 * phonetic_normalized + 0.20 * consonant_skeleton`
  4. Thresholds drive triage: `< 0.60` triggers identity fraud flag; `0.60–0.85` routes to human/student clarification; `>= 0.85` passes.

### 3.3 Domain Entity Extraction & Skill Ontology Canonicalization
- **File:** `backend/app/services/nlp/skill_extractor.py` (wired into `evaluators/base.py`)
- **Problem:** Student descriptions and LLM outputs emit unnormalized surface forms (`"nextjs"`, `"Next JS"`, `"postgres"`, `"sklearn"`), fragmenting skill analytics and search recall.
- **Approach:**
  - Regex extractors recover credential IDs (`extract_credential_ids`) and organization entities (`extract_organizations`).
  - Surface skills map through `CANONICAL_SKILL_ALIASES` plus `rapidfuzz.process.extractOne` (`fuzzy_threshold = 86.0`).
  - **False-positive guards:** Short tokens (`len < 4`) skip fuzzy matching, and ambiguous aliases (`go`, `c`, `r`, `js`, `ts`, `next`, `node`) are blocked from free-text extraction unless explicitly declared in structured tech stacks.

### 3.4 Cross-Modal Code-to-README Alignment
- **Files:** `backend/app/services/evaluators/github_crawler.py` (`extract_ast_signals`), `backend/app/services/nlp/readme_alignment.py` (`compute_readme_code_alignment`)
- **Problem:** Path-based heuristics can be gamed with empty folders, and fluent markdown READMEs can exaggerate trivial starter code ("hallucinated claims").
- **Approach:**
  1. **Structural Extraction:** Python `ast.parse` extracts function/class/async counts, docstring coverage, type-annotation coverage (excluding `self`/`cls`), `try/except` blocks, imports, and symbol names.
  2. **Identifier Tokenization:** Splits `camelCase`, `PascalCase`, `snake_case`, and `kebab-case` tokens while removing generic markdown boilerplate stopwords and excluding README files from the target code corpus.
  3. **Hybrid Alignment Score:** Combines `BM25Okapi` (with Lucene-style positive IDF smoothing for small 1–5 file corpora) and word/bigram `TfidfVectorizer(ngram_range=(1, 2))` cosine similarity:
     $$\text{alignment} = 0.45 \cdot \text{BM25}_{\text{norm}} + 0.35 \cdot \text{TF-IDF}_{\text{cos}} + 0.20 \cdot \text{term\_coverage}$$
  4. Surfaces `matched_terms` and `unbacked_readme_terms` directly to `ProjectEvaluator` so exaggerated READMEs are exposed before grading.

### 3.5 Sparse Lexical + Character N-Gram IR & Near-Duplicate Detection
- **File:** `backend/app/services/nlp/text_similarity.py`
- **Why Sparse Hybrid IR over Dense Neural Embeddings Here:** On a `1 GB RAM` CPU host (`t3.micro`) without a vector database, combining word bigrams with character n-grams handles typos/technical tokens (`next.js`, `c++`, `scikit-learn`) deterministically at sub-millisecond latency with zero extra model RAM.
- **Two Production Tasks:**
  1. **Cross-Student Near-Duplicate Proof Detection (`uploads.py`, `find_near_duplicates`):** Computes `0.70 * tfidf_cosine + 0.30 * jaccard_3gram` over word `(1, 2)` and char-wb `(3, 5)` TF-IDF features; rejects cropped/re-saved cross-student duplicates at `>= 0.88` (where raw `SHA-256` fails).
  2. **Recruiter Semantic Search (`POST /api/v1/leaderboard/semantic-match`, `rank_candidates_hybrid`):** Combines `0.50 * bm25_norm + 0.50 * tfidf_cos` (`0.65` word + `0.35` char) blended with student merit (`alpha = 0.6`), returning matched evidence snippets at **$0 LLM API cost**. *(Note: the backend API is implemented and tested; the frontend UI trigger is planned next.)*

### 3.6 Fine-Tuned Multi-Task BERT Classifier (`nlp_guard_and_substance.onnx`)
- **Training Script:** `backend/ml/train_text_guard_colab.py` (executed on **Google Colab Tesla T4 GPU**)
- **Inference Wrapper:** `backend/app/services/nlp/text_classifiers.py`
- **Model & Compression:**
  - Base architecture: **`google/bert_uncased_L-4_H-256_A-4`** (`max_length = 192`), dual classification heads:
    1. **Prompt-Injection Detector:** Detects adversarial instruction overrides hidden inside student READMEs, OCR text, or form fields before LLM rubric evaluation.
    2. **Work-Summary Technical Substance Scorer:** Scores whether an unpaid intern's `work_summary` describes genuine engineering deliverables vs. generic filler.
  - Exported to **dynamic INT8 quantized ONNX** (**`10.825 MB`**, `11,350,831` bytes).
  - **Zero-dependency inference:** Implemented a custom pure-Python `WordPieceTokenizer` reading `vocab.txt` (`30,522` tokens, NFD accent stripping, CJK spacing, punctuation splitting) so EC2 runs `onnxruntime` on CPU without installing `torch` or `transformers`.
- **Dataset Composition (`7,862` samples; grouped split `5,319 train / 1,005 val / 1,538 test`):**
  - `deepset/prompt-injections`: `662` (`546` train + `116` test)
  - `xTRam1/safe-guard-prompt-injection`: `4,500` (`3,500` train + `1,000` test)
  - Domain-curated corpus (`2,700` samples): `665` domain prompt injections, `700` hard-negative benign README/OCR/code snippets, `675` substantive engineering work summaries, `660` vague/boilerplate summaries.
- **Held-Out Test Metrics (`backend/ml/reports/text_guard_metrics.json`):**
  - **Overall Macro-F1:** **`0.9849`**
  - **Prompt Injection (`n = 1,538`):** `Macro-F1 = 0.9697`, `PR-AUC = 0.9937`, `ROC-AUC = 0.9935`, `Recall = 0.9528`, `Precision = 0.9758`
  - **Work Substance (`n = 234`):** `Macro-F1 = 1.0`, `PR-AUC = 1.0`
  - **FP32 PyTorch vs. INT8 ONNX Parity:** Label agreement **`99.48%`** (injection, mean prob diff `0.0054`) and **`100%`** (substance, mean prob diff `0.0007`).

### 3.7 Calibrated Multi-Signal Document Tamper Classifier (`tamper_clf.onnx`)
- **Files:** `backend/app/services/nlp/document_forensics.py`, `backend/ml/train_tamper_colab.py`
- **Feature Engineering (`24` ordered features):**
  - *File & Metadata Rules:* `is_pdf`, `is_image`, `log_byte_size`, `suspicious_editor` (`Canva`, `Photoshop`, `GIMP`, `ILovePDF`, etc.), `page_count`, `eof_count`, `prev_count`, `has_digital_signature`, `incremental_revision_signal`, `has_mod_delta`, `mod_delta_hours_clipped`, `invalid_date_order`.
  - *Layout & Typography Geometry:* `mixed_font_line_count`, `sensitive_font_line_count` (font/size/color swaps on name/salary/date lines), `whiteout_overlap_count`, `borderless_whiteout_count`.
  - *Visual / Pixel Residuals:* JPEG Error Level Analysis (`ela_mean_residual`, `ela_max_block_mean`, `ela_median_residual`, `ela_kurtosis`, `ela_outlier_ratio`) + local Laplacian sharpness/blur grid outliers (`sharpness_median_lap_var`, `sharpness_outlier_ratio`, `blur_outlier_ratio`), with a pure-NumPy Laplacian fallback if OpenCV (`libGL.so.1`) is unavailable.
  - *Verification Link Extraction:* QR decoding (`cv2.QRCodeDetector`) + PDF hyperlink extraction.
- **Model & Metrics (`backend/ml/reports/tamper_metrics.json`):**
  - `CalibratedClassifierCV` + `HistGradientBoostingClassifier` trained on `2,530` programmatic PDF+image samples (`1,771 train / 379 val / 380 test`, `52.17%` positive rate), exported to **`tamper_clf.onnx`** (`0.57 MB` / `601,528` bytes).
  - Test metrics: `ROC-AUC = 1.0`, `PR-AUC = 1.0`, `Macro-F1 = 1.0`, **`ECE = 0.00633`** (well-calibrated probabilities), ONNX parity `max_abs_prob_diff = 1.3e-07`.
  - Production inference blends `0.75 * heuristic + 0.25 * onnx_prob` (`>= 0.75` auto-flags fraud; `0.40–0.74` requests issuer verification).

### 3.8 Neuro-Symbolic Policy Gates & Prompt Fencing
- **Files:** `internship_evaluator.py`, `certificate_evaluator.py`, `project_evaluator.py`, `evaluation_worker.py`
- **Design Principle:** Never trust an LLM's scalar output or self-reported confidence unguarded.
  - Untrusted text sits inside `<untrusted_student_document>` / `<untrusted_student_repository_code>` XML delimiters, prefixed with `SECURITY SCREENING ALERT` if `nlp_guard_and_substance.onnx` fires.
  - **Deterministic Internship Anti-Gaming Gates:**
    - Missing proof → `0.0` pts (`NEEDS_CLARIFICATION`).
    - Offer-letter-only internship (`proof_stage == "offer_letter"` or offer-only OCR phrases without completion/joining proof) → **`NEEDS_CLARIFICATION` (`0.0` pts)** instead of awarding full prestige points for unattended offers.
    - Self-declared stipend ignored unless verified in document; unpaid joining proof is capped at **`5.0–6.0` pts**, unlocking up to **`22.0` pts** *only* with a forensically clean LOR and/or substantive `work_summary` verified by the INT8 BERT substance head + length/diversity checks.

### 3.9 Dataset Inventory & Exact Sample Counts

| Target Component | Source Dataset | Samples Used | Split / Label Breakdown | Role in Pipeline |
|---|---|---|---|---|
| **INT8 BERT Guard & Substance** (`nlp_guard_and_substance.onnx`) | [`deepset/prompt-injections`](https://huggingface.co/datasets/deepset/prompt-injections) | **662** | `546` train + `116` test | Public prompt-injection benchmark |
| | [`xTRam1/safe-guard-prompt-injection`](https://huggingface.co/datasets/xTRam1/safe-guard-prompt-injection) | **4,500** | `3,500` train + `1,000` test | Diverse jailbreak & override attacks |
| | Domain-Curated Corpus (`train_text_guard_colab.py`) | **2,700** | `665` domain injections + `700` benign README/OCR/code hard negatives + `675` substantive summaries + `660` vague/boilerplate summaries | Domain adaptation + `work_substance` head |
| | **Combined Total** | **7,862** | `5,319` train / `1,005` val / `1,538` test (`3,178` inj+ / `4,684` inj-; `675` sub+ / `660` sub-) | Dual-head prompt injection + work substance |
| **Document Tamper Classifier** (`tamper_clf.onnx`) | Programmatic PDF + Image Corpus (`train_tamper_colab.py`) | **2,530** | `1,771` train / `379` val / `380` test (`52.17%` tampered positives across PDF & image attack families) | 24-feature metadata, layout, ELA & blur classification |
| | `Scam-AI/AIForge-Doc-v1` (Hugging Face) | **0** | Attempted, gated (`DatasetNotFoundError`), triggered fallback | Intended real image forgery supplement (requires HF auth) |
| **Zero-Shot / Classical NLP** (`document_extractor`, `name_matching`, `skill_extractor`, `readme_alignment`, `text_similarity`) | No custom training dataset required | **N/A** | Pretrained `RapidOCR` ONNX + deterministic `ast.parse`, `BM25Okapi`, `TfidfVectorizer`, `RapidFuzz` | OCR, name matching, skill normalization, AST-README alignment, near-dup & search |

---

## 4. Honest Limitations & Scientific Rigor (State These Upfront!)

Teachers strongly appreciate candid error analysis and clear distinction between real benchmarks vs. synthetic splits:

1. **Public vs. Synthetic Training Splits:**
   - The **prompt-injection head** was evaluated on real public benchmarks (`deepset/prompt-injections` + `xTRam1/safe-guard-prompt-injection`, `n = 1,538` test, `Macro-F1 = 0.9697`, `PR-AUC = 0.9937`).
   - By contrast, Hugging Face `Scam-AI/AIForge-Doc-v1` is gated (returned `DatasetNotFoundError`), so **`tamper_clf.onnx` (`1.0`) and the `work_substance` head (`1.0`) achieved `1.0` on programmatic/curated splits**—which overstates real-world accuracy because real-world scanned forgeries and human-written essays have out-of-distribution noise. That is exactly why production blends `0.75 * heuristic + 0.25 * onnx_prob` and routes borderline cases (`0.40–0.74`) to human review.
2. **No Labeled University Gold Benchmark Yet:** There is not yet a human-annotated institutional corpus (`backend/evals/`) with labeled ground-truth tiers across real student submissions—curating anonymized triage logs into a 70/15/15 gold benchmark is the immediate next evaluation step.
3. **Sparse Lexical/Char IR vs. Dense Embeddings:** `text_similarity.py` uses `BM25Okapi` + word/char `TfidfVectorizer` rather than dense neural embeddings (`pgvector` + `bge-small-en-v1.5`), trading synonym recall for sub-millisecond CPU speed and zero vector-DB RAM overhead.

---

## 5. Slide-by-Slide Presentation Outline (8–10 Minutes)

| Slide | Focus | Key Talking Point & Visual |
|---|---|---|
| **1. Title & Problem** | Why naive LLM wrappers fail | Unstructured academic proof has 4 failure modes: OCR noise, tampered PDFs, prompt injections, and unverified claims. |
| **2. NLP Architecture** | Pipeline overview | Show the Mermaid diagram (or live interactive demo via `frontend/public/nlp-pipeline.html`). |
| **3. Document Ingestion & Name Matching** | `PyMuPDF` + `RapidOCR` + `RapidFuzz` | Dual-path OCR (`<40` chars threshold) + orthographic/homoglyph (`0/O`, `1/l`) + phonetic matching. |
| **4. Cross-Modal Code & IR** | `ast.parse` + `BM25` + `TF-IDF` | How we detect README hype vs. real code symbols, catch cropped duplicate uploads (`0.88`), and run `$0` semantic recruiter search. |
| **5. Colab Fine-Tuned INT8 BERT** | `bert_uncased_L-4_H-256_A-4` | `7,862` samples (`deepset` + `safe-guard` + domain), INT8 `10.83 MB`, pure-Python `WordPieceTokenizer`, `0.9849` Macro-F1. |
| **6. Multi-Signal Tamper Forensics** | `24` features + `tamper_clf.onnx` | PDF metadata, font-span swaps, whiteouts, JPEG ELA + Laplacian blur, QR extraction, calibrated `ECE = 0.0063`. |
| **7. Neuro-Symbolic Policy Gates** | Case study: Offer-Letter loophole | How deterministic NLP rules + `work_substance` stopped an unattended unpaid offer from scoring `42–43` pts (`0` pts hold; `5–6` pt base; `<=22` pt LOR+work merit). |
| **8. Limitations & Future Work** | Scientific honesty | Synthetic/curated `1.0` caveat vs. `deepset`/`safe-guard`, future human gold dataset + `pgvector` dense retrieval. |

---

## 6. Professor Viva Q&A Cheat-Sheet

1. **"Why not just send everything to GPT-4 / Claude and skip local NLP?"**
   - *Answer:* Three reasons: **(1) Adversarial vulnerability**—untrusted READMEs/PDFs can inject rubric overrides unless screened beforehand; **(2) Subtle PDF/pixel forensics**—vision LLMs routinely miss font-span swaps, whiteout vector overlays, and JPEG ELA residuals; **(3) Cost & latency**—local PyMuPDF, BM25/TF-IDF, RapidFuzz, and INT8 ONNX cut `$0` on search, duplicate blocking, and name matching while keeping inference CPU-friendly.
2. **"Why did you choose `bert_uncased_L-4_H-256_A-4` with INT8 quantization instead of DeBERTa-v3-large?"**
   - *Answer:* Production runs on a `1 GB RAM` CPU host (`t3.micro`) alongside PostgreSQL, Redis, and FastAPI. Dynamic INT8 quantization compressed the 4-layer BERT model to **`10.83 MB`** with **`99.48%` / `100%` label agreement** against FP32 PyTorch—and implementing a pure-Python `WordPieceTokenizer` avoided bundling `torch` or `transformers`.
3. **"Your `tamper_clf` and `work_substance` test metrics are `1.0`—isn't that overfitting or synthetic?"**
   - *Answer:* Yes—be completely transparent! When `Scam-AI/AIForge-Doc-v1` returned a gated-dataset error, `tamper_clf` and `work_substance` were trained/tested on programmatic and domain-curated splits, which are cleaner than real-world scans. In contrast, the `prompt_injection` head (`0.9697` Macro-F1, `0.9937` PR-AUC) was tested on real external `deepset` and `safe-guard` benchmarks. That's also why runtime blends `0.75 * heuristic + 0.25 * onnx_prob` instead of relying 100% on the synthetic classifier.
4. **"How does your WordPiece tokenizer handle out-of-vocabulary (OOV) tokens?"**
   - *Answer:* Just like standard BERT WordPiece: it normalizes Unicode (NFD accent stripping), splits punctuation and CJK characters, lowercases, and greedily matches longest prefix/subword (`##...`) entries against the `30,522`-token `vocab.txt`, falling back to `[UNK]` only if no subword matches (`max_length = 192`).
5. **"Why use `BM25Okapi` + character n-gram `TfidfVectorizer` instead of BERT sentence embeddings for recruiter search?"**
   - *Answer:* Technical queries are full of exact identifiers (`FastAPI`, `C++`, `Next.js`, `PostgreSQL`) where exact lexical + subword character n-grams (`3–5` chars) preserve rare tokens and minor spelling variants without needing a dense bi-encoder + `pgvector` index in memory. Adding `pgvector` dense retrieval + Reciprocal Rank Fusion is the natural Phase 2 upgrade for true synonym matching (e.g., `"ML"` ↔ `"neural network"`).
6. **"Why didn't `BM25Okapi` break on small 2–5 file GitHub repositories?"**
   - *Answer:* Standard Robertson-Sparck Jones BM25 IDF (`log((N - df + 0.5) / (df + 0.5))`) becomes `<= 0` when a term appears in more than half of a tiny corpus (`N = 2..5`). Both `readme_alignment.py` and `text_similarity.py` apply Lucene-style positive IDF smoothing (`log(1 + ...)`) when `N` is small so shared symbols still contribute positive alignment signal.
7. **"What proves your models aren't broken after ONNX export?"**
   - *Answer:* Both Colab scripts run automated FP32-vs-ONNX parity verification (`1.3e-07` max prob diff for `tamper_clf.onnx`; `99.48%` / `100%` label agreement for `nlp_guard_and_substance.onnx`), and the local test suite exercises real `onnxruntime 1.32.0` CPU inference (`tests/test_text_classifiers.py`, `tests/test_document_forensics.py`).
