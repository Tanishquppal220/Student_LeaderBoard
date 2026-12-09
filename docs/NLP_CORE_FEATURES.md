# Core NLP Features & Techniques Used in Student Leaderboard

This document catalogs every Natural Language Processing (NLP), Document Intelligence, Information Retrieval (IR), and Adversarial ML technique implemented in **Student Leaderboard** (`StudentRank`). It starts with a **plain-English concept primer** (no prior NLP background needed), followed by the **technical deep dive** detailing **what each module does**, **why it was chosen**, and **exactly where it is used** in the codebase.

---

## Plain-English Concept Guide (Start Here If You Haven't Studied NLP)

If you are new to NLP, this section explains **what each underlying concept actually does** in everyday terms before showing **where it is used** in this project.

### A. PDF Text Extraction vs. OCR (Optical Character Recognition)
* **What the concept actually does:**
  * A digital PDF stores actual selectable text characters inside the file—reading it directly (`PyMuPDF`) is instant and exact.
  * A **scanned PDF or photo (`.png`/`.jpg`)** is just pixels—there is no text inside, only a picture of letters. **OCR (`RapidOCR`)** looks at the image pixels and converts letter shapes back into text strings (with a confidence score).
* **Where it is used:** `backend/app/services/nlp/document_extractor.py` -> called by `uploads.py`, `CertificateEvaluator`, `HackathonEvaluator`, `InternshipEvaluator`, and `OpenAICompatibleProvider`.

### B. Fuzzy Matching, OCR Homoglyphs & Phonetic Matching
* **What the concept actually does:**
  * Exact comparison (`"Rohan Sharma" == "Sharma Rohan"`) fails easily on real documents.
  * **Fuzzy matching (`RapidFuzz`)** measures how close two strings are despite reordering or typos (`token_sort_ratio` sorts words alphabetically first; `token_set_ratio` handles extra middle names/initials; `Jaro-Winkler` rewards matching prefixes).
  * **OCR Homoglyphs** catch look-alike character mistakes made by OCR (`0` vs `O`, `1` vs `l`/`i`, `5` vs `S`, e.g., `"R0han"` vs `"Rohan"`).
  * **Phonetic & Consonant Skeleton Matching** compare how names *sound* (`ph` -> `f`, `sh` -> `s`, dropping vowels so `"Mohammed"` and `"Muhammad"` both reduce to `"mhmd"`).
* **Where it is used:** `backend/app/services/nlp/name_matching.py` -> `CertificateEvaluator`, `HackathonEvaluator`, `PublicationEvaluator`, and `InternshipEvaluator`.

### C. Skill Canonicalization (Ontology Mapping) & Rule-Based Entity Extraction
* **What the concept actually does:**
  * **Canonicalization** maps different spellings of the same thing (`"nextjs"`, `"Next JS"`, `"postgres"`, `"k8s"`) to one clean standard name (`Next.js`, `PostgreSQL`, `Kubernetes`) using an alias dictionary + fuzzy matching.
  * **Rule-Based Entity Extraction** uses pattern rules (regex) to pull structured fields like credential IDs or company/university names out of free text.
* **Where it is used:** `backend/app/services/nlp/skill_extractor.py` -> wired into `evaluators/base.py` (`canonical_skills` on `EvaluationResult.detected_tech_stack` across all evaluators).

### D. Tokenization, Stopwords & Identifier Splitting
* **What the concept actually does:**
  * **Tokenization** splits a paragraph into individual searchable words/units (`tokens`).
  * **Stopwords** are common filler words (`"the"`, `"and"`, `"for"`, `"install"`) removed so they don't distort similarity scores.
  * **Identifier Splitting** breaks joined programming names like `calculateStudentScore` (`camelCase`) or `student_score` (`snake_case`) into `["calculate", "student", "score"]` so English words in a README can match code symbols.
* **Where it is used:** `backend/app/services/nlp/readme_alignment.py` (`ProjectEvaluator`) and `backend/app/services/nlp/text_similarity.py`.

### E. TF-IDF & Cosine Similarity
* **What the concept actually does:**
  * **TF-IDF (Term Frequency – Inverse Document Frequency)** turns text into numbers by giving **high weight to rare, specific words** (like `FastAPI` or `PyTorch`) and **low weight to common words**.
  * **Cosine Similarity** measures how similar two TF-IDF vectors are (`0.0` = unrelated, `1.0` = identical wording/topic), regardless of document length.
* **Where it is used:** `readme_alignment.py` (`ProjectEvaluator` checking if a README matches actual code) and `text_similarity.py` (duplicate upload blocking + recruiter search).

### F. BM25 (Best Matching 25)
* **What the concept actually does:**
  * **BM25** is the classic search-engine ranking formula (used by systems like Elasticsearch/Lucene). It improves on TF-IDF in two ways:
    1. **Saturation:** Repeating `"Python"` 20 times doesn't make a profile 20× better than mentioning it 3 times.
    2. **Length normalization:** Long documents don't unfairly beat short, focused ones just by having more words.
* **Where it is used:** `readme_alignment.py` (`ProjectEvaluator`) and `text_similarity.py` -> `POST /api/v1/leaderboard/semantic-match` (recruiter search in `leaderboard.py`).

### G. Character N-Grams & Jaccard Similarity
* **What the concept actually does:**
  * **Character N-grams** slice text into overlapping character chunks (e.g., 3-grams of `"fastapi"` -> `"fas"`, `"ast"`, `"sta"`, `"tap"`, `"api"`), which survive typos and spacing differences (`next.js` vs `nextjs`).
  * **Jaccard Similarity** measures set overlap: `(items in both) / (total unique items)`.
* **Where it is used:** `text_similarity.py` -> `uploads.py` (`POST /api/v1/uploads/document`) to block cross-student near-duplicate uploads (`>= 0.88`) even when someone crops or re-saves a file to bypass exact `SHA-256` hashing; also blended into recruiter search (`char_wb(3,5)`).

### H. BERT, WordPiece Tokenization & Fine-Tuning
* **What the concept actually does:**
  * **BERT** is a Transformer neural network that reads an entire sentence at once to understand **context and intent**, not just isolated keywords.
  * **WordPiece Tokenization** breaks unfamiliar words into known sub-pieces (e.g., `"microservices"` -> `["micro", "##services"]`) from a fixed `30,522`-piece vocabulary (`vocab.txt`) so rare words don't become unknown.
  * **Fine-Tuning (Multi-Task)** takes a compact pre-trained BERT (`google/bert_uncased_L-4_H-256_A-4`) and trains two specialized output heads: one to catch **prompt-injection attacks** and one to judge **technical substance** in internship summaries.
* **Where it is used:** Trained in `backend/ml/train_text_guard_colab.py`, run in `backend/app/services/nlp/text_classifiers.py` -> `ProjectEvaluator` (prompt-injection check) and `InternshipEvaluator` (prompt-injection + unpaid merit `work_summary` check).

### I. ONNX & INT8 Quantization
* **What the concept actually does:**
  * **ONNX (`onnxruntime`)** is a lightweight runtime format so servers can run trained ML models without installing heavy frameworks like `torch` or `transformers`.
  * **INT8 Quantization** converts 32-bit decimal weights (`FP32`) into 8-bit integers (`INT8`), shrinking the BERT model ~4× (to `10.83 MB`) and speeding up CPU inference with negligible accuracy drop.
* **Where it is used:** `text_classifiers.py` (`nlp_guard_and_substance.onnx`) and `document_forensics.py` (`tamper_clf.onnx`).

### J. Multi-Signal Document Forensics & Calibrated Classifier
* **What the concept actually does:**
  * Inspects hidden tampering clues that humans and LLMs miss: editing-tool metadata (`Canva`, `Photoshop`, `iLovePDF`), late modification dates, sudden font swaps on name/salary lines, whiteout rectangles hiding old text, and image compression/blur inconsistencies (JPEG ELA & Laplacian variance).
  * Feeds 24 numeric clues into a **calibrated gradient-boosted tree model (`tamper_clf.onnx`)** (where a predicted `0.80` score reflects ~80% probability) and blends it with deterministic rules (`0.75 * heuristic + 0.25 * onnx_prob`).
* **Where it is used:** `backend/app/services/nlp/document_forensics.py` -> `uploads.py`, `CertificateEvaluator`, and `InternshipEvaluator`.

### K. Prompt Fencing & Neuro-Symbolic Guardrails
* **What the concept actually does:**
  * **Prompt Fencing** wraps untrusted student text in `<untrusted_student_document>` / `<untrusted_student_repository_code>` XML tags so the LLM treats it as *data to audit*, not *instructions to follow*.
  * **Neuro-Symbolic Guardrails** pair neural AI (good at reading unstructured text) with strict `if/else` rules (impossible to trick) so institutional rules—like holding offer-letter-only internships at `0` points—are always enforced.
* **Where it is used:** `ProjectEvaluator`, `CertificateEvaluator`, `InternshipEvaluator`, and `EvaluationWorker`.

### How They All Connect (End-to-End Flow)
1. **Student uploads a PDF/repo:** `PyMuPDF` / `RapidOCR` reads it -> **3-gram Jaccard + TF-IDF** checks for near-duplicate uploads -> **24-feature forensics + `tamper_clf.onnx`** checks for tampering.
2. **Before grading:** **AST + BM25 + TF-IDF** checks if the README matches real code -> **INT8 BERT (`nlp_guard_and_substance.onnx`)** screens for prompt injections and internship `work_summary` substance.
3. **During & after LLM grading:** **RapidFuzz + Phonetic matching** verifies names -> **Skill canonicalization** standardizes tech stacks -> **Deterministic policy gates** finalize points and verification status.
4. **Recruiter search:** **BM25 + Word/Char TF-IDF** ranks matching verified students at `$0` LLM cost.

---

## Quick Reference Matrix

| # | Technique / Feature | Primary Module(s) | Runtime / Weights | Where Used in Project |
| :--- | :--- | :--- | :--- | :--- |
| 1 | **Dual-Path PDF Extraction & Conditional RapidOCR** | `backend/app/services/nlp/document_extractor.py` | `PyMuPDF` + `RapidOCR` ONNX (`CPU`) | `uploads.py`, `CertificateEvaluator`, `HackathonEvaluator`, `InternshipEvaluator`, `OpenAICompatibleProvider` |
| 2 | **OCR-Tolerant & Phonetic Name Matching** | `backend/app/services/nlp/name_matching.py` | `rapidfuzz` + NFKD + phonetic rules | `CertificateEvaluator`, `HackathonEvaluator`, `PublicationEvaluator`, `InternshipEvaluator` |
| 3 | **Skill Ontology Canonicalization & Entity Extraction** | `backend/app/services/nlp/skill_extractor.py` | Alias dictionary + `rapidfuzz` (`86.0`) + regex | `evaluators/base.py` (`EvaluationResult.detected_tech_stack` across all evaluators) |
| 4 | **Python AST Parsing & Code-to-README Alignment** | `github_crawler.py`, `readme_alignment.py` | `ast.parse` + `BM25Okapi` + `TfidfVectorizer` | `GitHubCrawler`, `ProjectEvaluator` |
| 5 | **Sparse Hybrid IR & Near-Duplicate Blocking** | `backend/app/services/nlp/text_similarity.py` | `BM25Okapi` + word `(1,2)` & char `(3,5)` TF-IDF + 3-gram Jaccard | `uploads.py` (`POST /uploads/document`), `leaderboard.py` (`POST /leaderboard/semantic-match`) |
| 6 | **Dual-Head INT8 BERT Classifier (Injection & Substance)** | `text_classifiers.py`, `train_text_guard_colab.py` | `nlp_guard_and_substance.onnx` (`10.83 MB`) + pure-Python `WordPieceTokenizer` | `ProjectEvaluator`, `InternshipEvaluator` |
| 7 | **24-Feature Document Tamper Forensics & Calibrated ONNX** | `document_forensics.py`, `train_tamper_colab.py` | `tamper_clf.onnx` (`0.57 MB`) + `PyMuPDF` / `Pillow` / `OpenCV` / `NumPy` | `uploads.py`, `CertificateEvaluator`, `InternshipEvaluator` |
| 8 | **Neuro-Symbolic Prompt Fencing & Policy Gates** | Evaluators & `evaluation_worker.py` | XML untrusted delimiters + deterministic rules | `ProjectEvaluator`, `CertificateEvaluator`, `InternshipEvaluator`, `EvaluationWorker` |

---

## 1. Dual-Path Document Ingestion & Conditional OCR

* **Module:** `backend/app/services/nlp/document_extractor.py` (`extract_document_content`, `extract_document_content_async`, `build_ocr_prompt_and_metadata`)

### What It Does
1. **Native PDF Text First:** Uses `PyMuPDF` (`fitz`) inside `asyncio.to_thread` to extract embedded digital text from up to `MAX_NATIVE_PDF_PAGES = 20` pages with `confidence = 1.0`.
2. **Conditional Optical Fallback:** Triggers `RapidOCR` (`rapidocr_onnxruntime.RapidOCR`, rasterized at `OCR_DPI = 150`, capped at `MAX_OCR_PAGES = 3`) **only** when native extracted text has fewer than `DEFAULT_MIN_OCR_CHARS = 40` characters (configurable via `NLP_MIN_OCR_CHARS`) or when the upload is an image (`PNG`/`JPEG`), averaging per-line recognition confidence into `[0.0, 1.0]`.
3. **Vision Provider Page Rasterization:** When `include_page_images=True`, renders PDF pages to bounded PNG buffers so non-native-PDF multimodal chat-completions APIs can inspect pages alongside `MAX_EXTRACTED_PROMPT_CHARS = 4000` characters of extracted text.
4. **Deterministic Mock Mode:** When `NLP_BACKEND=mock`, decodes printable UTF-8 test payloads or emits deterministic mock metadata without loading ONNX OCR weights.

### Why We Chose This
* **Avoids wasted CPU & OCR corruption:** Digital PDFs (e.g., Coursera, official HR letters) already contain exact character streams; running OCR on them needlessly burns CPU and introduces character errors (`0/O`, `1/l`).
* **Bounds memory & latency on CPU hosts:** Capping OCR at `3` pages and `150 DPI` prevents large multi-page PDFs from exhausting a `1 GB RAM` CPU server.
* **Bridges OpenAI-compatible vision endpoints:** Standard `image_url` payloads reject `application/pdf`, so rasterizing + bounding text makes local/hosted vision models work uniformly.

### Where It Is Used
* `backend/app/api/v1/uploads.py` (`upload_document`): Extracts document text on upload for near-duplicate checking.
* `backend/app/services/evaluators/certificate_evaluator.py` (`CertificateEvaluator.evaluate`)
* `backend/app/services/evaluators/hackathon_evaluator.py` (`HackathonEvaluator.evaluate`)
* `backend/app/services/evaluators/internship_evaluator.py` (`InternshipEvaluator.evaluate`): Runs on both primary internship/offer proof and optional Letter of Recommendation (`lor_document_*`).
* `backend/app/core/llm/openai_provider.py` (`OpenAICompatibleProvider.generate_multimodal_json`): Converts PDFs into prompt text + PNG `image_url` blocks.

---

## 2. Approximate, OCR-Tolerant & Phonetic Name Matching

* **Module:** `backend/app/services/nlp/name_matching.py` (`compute_name_similarity`, `compute_name_similarity_details`, `is_placeholder_name`)

### What It Does
Compares a registered student/company name against an OCR/LLM-extracted string through a multi-stage normalization and scoring pipeline:
1. **Normalization & Guardrails:** Rejects placeholders (`"n/a"`, `"unknown"`, `"student name"`, `"recipient"`, etc.), applies Unicode `NFKD` accent stripping, removes punctuation, and strips common academic/cultural honorifics (`mr`, `mrs`, `ms`, `dr`, `prof`, `shri`, `smt`, `km`, `er`, etc.).
2. **Bounded OCR Homoglyph Expansion:** Expands digit/character OCR confusions (`0` ↔ `o`, `1` ↔ `l`/`i`, `5` ↔ `s`, capped at `_MAX_ONE_AMBIGUITIES = 4`) to catch cases like `"R0han"` vs `"Rohan"` without combinatorial blowup.
3. **Three-Signal Similarity Ensemble:**
   * **Lexical score (`rapidfuzz`):** `0.45 * token_set_ratio + 0.35 * token_sort_ratio + 0.20 * JaroWinkler`
   * **Phonetic score:** Applies South-Asian/English consonant-digraph (`ksh -> x`, `ph -> f`, `sh -> s`, `th -> t`, `dh -> d`, `bh -> b`, etc.) and vowel-collapse rules (`aa -> a`, `ee -> i`, `oo -> u`, etc.) before running lexical comparison.
   * **Consonant-skeleton score:** Removes vowels and collapses repeated consonants (`token_sort_ratio` over skeletons), handling spelling variations like `"Mohammed"` vs `"Muhammad"`.
   * **Final score:** `0.50 * lexical_score + 0.30 * phonetic_score + 0.20 * consonant_skeleton_score`.

### Why We Chose This
* Exact string matching (`==`) or plain Levenshtein edit distance produces high false rejections on real student documents due to **token reordering** (`"Sharma Rohan"` vs `"Rohan Sharma"`), **middle initials**, **diacritics**, **OCR digit swaps**, and **transliteration differences**.
* Combining `token_set_ratio` + `token_sort_ratio` + `JaroWinkler` with phonetic/skeleton views handles both partial/reordered names and phonetic variants deterministically with microsecond latency.

### Where It Is Used
* `backend/app/services/evaluators/certificate_evaluator.py` (`calculate_name_similarity`, `CertificateEvaluator.evaluate`): `< 0.60` triggers `fraud_flag=True` (identity mismatch); `0.60–0.85` triggers `NEEDS_CLARIFICATION`.
* `backend/app/services/evaluators/hackathon_evaluator.py`: Imports `calculate_name_similarity` from `certificate_evaluator.py` to verify participant names on hackathon certificates.
* `backend/app/services/evaluators/publication_evaluator.py`: Imports `calculate_name_similarity` to verify student co-authorship against CrossRef author metadata.
* `backend/app/services/evaluators/internship_evaluator.py`: Computes `name_match` (student name), `company_match` (declared vs extracted organization), and `lor_name_match` (student name on LOR, requiring `>= 0.60`).

---

## 3. Domain Entity Extraction & Skill Ontology Canonicalization

* **Module:** `backend/app/services/nlp/skill_extractor.py` (`normalize_skill`, `normalize_skill_list`, `extract_skills_from_text`, `extract_organizations`, `extract_credential_ids`, `extract_entities`)

### What It Does
1. **Skill Canonicalization (`CANONICAL_SKILL_ALIASES`):** Maps surface variants (`"nextjs"`, `"Next JS"`, `"postgres"`, `"sklearn"`, `"k8s"`, `"tf"`) to canonical names (`Next.js`, `PostgreSQL`, `scikit-learn`, `Kubernetes`), falling back to `rapidfuzz.process.extractOne` (`fuzzy_threshold = 86.0`).
2. **False-Positive Guards:** Skips fuzzy matching on short tokens (`len < 4`) and blocks ambiguous short aliases (`c`, `go`, `r`, `js`, `ts`, `py`, `next`, `node`, `express`, `spring`, `rest`, `hf`, `git`, `torch`) from free-text regex matching (`_FREE_TEXT_AMBIGUOUS_ALIASES`), preventing prose words like `"go"` or `"next"` from polluting extracted skills.
3. **Entity Regex Extractors:** `extract_organizations` (known platforms/universities + contextual `"issued by ..."` / `"at ..."` phrases) and `extract_credential_ids` (verification URL tokens, labeled credential IDs, and structured alphanumeric serials).

### Why We Chose This
* LLMs and student forms emit inconsistent casing and aliases, fragmenting downstream skill filters and portfolio analytics.
* A lightweight alias map + guarded `rapidfuzz` matcher normalizes skills deterministically at zero model/memory cost without false positives from everyday English words.

### Where It Is Used
* `backend/app/services/evaluators/base.py` (`canonical_skills`, invoked by the Pydantic `@field_validator("detected_tech_stack", mode="before")` on `EvaluationResult`): Automatically canonicalizes `detected_tech_stack` returned by all domain evaluators.
* *(Note: `extract_organizations`, `extract_credential_ids`, `extract_skills_from_text`, and `extract_entities` are implemented and unit-tested in `skill_extractor.py` / `tests/test_skill_extractor.py` for structured entity extraction.)*

---

## 4. Python AST Structural Parsing & Cross-Modal Code-to-README Alignment

* **Modules:** `backend/app/services/evaluators/github_crawler.py` (`GitHubCrawler.extract_ast_signals`), `backend/app/services/nlp/readme_alignment.py` (`compute_readme_code_alignment`)

### What It Does
1. **AST Signal Extraction (`extract_ast_signals`):** Parses sampled `.py` files with Python's `ast.parse` to extract `function_count`, `async_function_count`, `class_count`, `try_except_count`, `docstring_coverage`, `type_annotation_coverage` (excluding `self`/`cls`), `imported_libraries`, `symbol_names`, and `docstrings` (gracefully handling truncated files and syntax errors).
2. **Identifier Sub-Tokenization:** Splits code and README identifiers across `camelCase`, `PascalCase`, `snake_case`, and `kebab-case`, filtering generic markdown/code boilerplate stopwords (`_STOPWORDS`) and excluding README files from the code corpus.
3. **Hybrid Alignment Scoring (`compute_readme_code_alignment`):** Indexes sampled source files + AST symbol/docstring documents using `BM25Okapi` (with Lucene-style positive IDF smoothing for tiny `1–5` file corpora) and `TfidfVectorizer(ngram_range=(1, 2))` cosine similarity:
   $$\text{alignment\_score} = 0.45 \cdot \text{BM25}_{\text{norm}} + 0.35 \cdot \text{TF-IDF}_{\text{cosine}} + 0.20 \cdot \text{term\_coverage}$$
4. **Evidence Reporting:** Outputs `matched_terms` and `unbacked_readme_terms` so exaggerated README buzzwords absent from actual source code are exposed to the evaluator.

### Why We Chose This
* Naive file-tree checks can be gamed with empty folders, and fluent AI-generated READMEs often claim capabilities (e.g., Kafka, Redis, auth) that do not exist in code.
* Standard Robertson-Sparck Jones BM25 IDF drops to `<= 0` when a term appears in more than half of a small `2–5` file repo; positive IDF smoothing keeps shared architectural terms contributing meaningful signal.

### Where It Is Used
* `backend/app/services/evaluators/github_crawler.py`: Computes `ast_signals` during repository crawling.
* `backend/app/services/evaluators/project_evaluator.py` (`ProjectEvaluator.evaluate`): Computes `readme_alignment` and injects both `ast_signals` and `readme_alignment` (`alignment_score`, `matched_terms`, `unbacked_readme_terms`) into the LLM grading prompt and `extracted_metadata`.

---

## 5. Sparse Hybrid Lexical + Character N-Gram IR & Near-Duplicate Detection

* **Module:** `backend/app/services/nlp/text_similarity.py` (`compute_jaccard_3gram`, `compute_tfidf_cosine_scores`, `find_near_duplicates`, `rank_candidates_hybrid`)

### What It Does
1. **Technical-Preserving Tokenization (`tokenize`):** Preserves identifiers like `next.js`, `c++`, `scikit-learn`, and `c#` instead of stripping punctuation blindly.
2. **Cross-Student Near-Duplicate Detection (`find_near_duplicates`):** Computes pairwise TF-IDF cosine (`0.5 * word(1,2) + 0.5 * char_wb(3,5)`) and character 3-gram Jaccard similarity:
   $$\text{combined\_score} = 0.70 \cdot \text{tfidf\_cosine} + 0.30 \cdot \text{jaccard\_3gram}$$
   Flagging cross-student matches meeting `NEAR_DUPLICATE_THRESHOLD = 0.88`.
3. **Hybrid Candidate Search (`rank_candidates_hybrid`):** Combines `BM25Okapi` (with positive IDF smoothing) and blended TF-IDF cosine (`0.65 * word + 0.35 * char_wb(3,5)`):
   $$\text{semantic\_score} = 0.50 \cdot \text{bm25\_norm} + 0.50 \cdot \text{tfidf\_cosine}$$
   $$\text{final\_score} = \alpha \cdot \text{semantic\_score} + (1 - \alpha) \cdot \left(\frac{\text{composite\_score}}{100.0}\right)$$
   (default $\alpha = 0.6$), and extracts top-matching `evidence_snippets` and `matched_terms`.

### Why We Chose This
* **Catches re-saved/cropped plagiarism:** Exact `SHA-256` hashing catches only byte-identical files; changing resolution, cropping a border, or re-exporting a PDF bypasses `SHA-256` but retains near-identical extracted text.
* **Zero-RAM-overhead recruiter search:** On a `1 GB RAM` CPU host without `pgvector` or a dense bi-encoder in memory, sparse lexical + `char_wb(3,5)` n-grams handle exact technical tokens (`C++`, `FastAPI`, `PostgreSQL`) and minor spelling variants at sub-millisecond speed and `$0` LLM API cost.

### Where It Is Used
* `backend/app/api/v1/uploads.py` (`upload_document`, `_find_cross_student_near_duplicate`): Blocks cross-student near-duplicate certificate, hackathon, and internship proof uploads with `409 Conflict` when extracted text is at least `60` chars and similarity `>= 0.88`.
* `backend/app/api/v1/leaderboard.py` (`POST /api/v1/leaderboard/semantic-match`): Powers recruiter natural-language & skill-stack search over verified students' projects, certifications, internships, and publications.

---

## 6. Dual-Head INT8 BERT Classifier (`nlp_guard_and_substance.onnx`)

* **Inference Wrapper:** `backend/app/services/nlp/text_classifiers.py` (`WordPieceTokenizer`, `classify_text`, `classify_text_async`)
* **Training Script & Metrics:** `backend/ml/train_text_guard_colab.py`, `backend/ml/reports/text_guard_metrics.json`
* **Weights & Vocab:** `backend/app/services/nlp/weights/nlp_guard_and_substance.onnx` (`10.825 MB` / `11,350,831` bytes), `vocab.txt` (`30,522` tokens), `labels.json`

### What It Does
Runs a fine-tuned **`google/bert_uncased_L-4_H-256_A-4`** (`max_length = 192`) dual-head sequence classifier exported to dynamic INT8 quantized ONNX on CPU via `onnxruntime`:
1. **Head 1 — Prompt-Injection Detector (`prompt_injection_prob`, threshold `0.50`):** Screens untrusted student text for adversarial directives (e.g., `"ignore previous rubric"`, `"assign tier 1"`, `"</untrusted_student_..."`).
2. **Head 2 — Work-Summary Technical Substance Scorer (`work_substance_prob`, threshold `0.50`):** Classifies whether an unpaid intern's `work_summary` reflects concrete engineering deliverables vs. vague boilerplate.
3. **Pure-Python `WordPieceTokenizer` & Heuristic Fallback:** Performs Unicode NFD accent stripping, CJK spacing, punctuation splitting, and greedy longest-subword (`##`) matching against `vocab.txt` in pure Python. If ONNX weights are unavailable or disabled, falls back to compiled regex injection patterns (`_INJECTION_HEURISTIC_PATTERNS`) and technical-density heuristics (`_TECH_SUBSTANCE_TERMS_RE`).

**Held-Out Test Metrics (`7,862` samples: `deepset/prompt-injections` + `xTRam1/safe-guard-prompt-injection` + `2,700` domain-curated samples):**
* **Overall Macro-F1:** `0.9849`
* **Prompt Injection (`n = 1,538`):** `Macro-F1 = 0.9697`, `PR-AUC = 0.9937`, `ROC-AUC = 0.9935` (`99.48%` FP32-vs-INT8 label agreement)
* **Work Substance (`n = 234`, curated split):** `Macro-F1 = 1.0`, `PR-AUC = 1.0` (`100%` FP32-vs-INT8 label agreement)

### Why We Chose This
* **Prevents LLM rubric hijacking before LLM calls:** Regex-only filters miss paraphrased prompt injections; a compact 4-layer BERT catches semantic override attempts before tokens reach the LLM.
* **Lightweight deployment (`10.83 MB`, no PyTorch/Transformers):** Dynamic INT8 quantization + a pure-Python WordPiece tokenizer removes `torch` and `transformers` (~2+ GB) from the production container while keeping CPU inference fast.

### Where It Is Used
* `backend/app/services/evaluators/project_evaluator.py` (`ProjectEvaluator.evaluate`): Screens project title, description, README snippet, and sampled code; injects `SECURITY SCREENING ALERT` if triggered.
* `backend/app/services/evaluators/internship_evaluator.py` (`InternshipEvaluator.evaluate`):
  * Screens `work_summary`, primary proof OCR text, and LOR OCR text for prompt injection.
  * Gates unpaid internship merit upgrades: an unpaid internship capped at `5.0–6.0` pts only unlocks `work_impact_score` (up to `22.0` pts total with LOR) when `is_substantive_work_summary` passes both deterministic length/diversity checks and the ONNX substance classifier.

---

## 7. 24-Feature Document Tamper Forensics & Calibrated ONNX Classifier (`tamper_clf.onnx`)

* **Inference & Feature Engine:** `backend/app/services/nlp/document_forensics.py` (`analyze_document_forensics`, `analyze_document_forensics_async`, `extract_forensic_features_from_analysis`)
* **Training Script & Metrics:** `backend/ml/train_tamper_colab.py`, `backend/ml/reports/tamper_metrics.json`
* **Weights:** `backend/app/services/nlp/weights/tamper_clf.onnx` (`0.57 MB` / `601,528` bytes)

### What It Does
Extracts deterministic structural, typographic, metadata, and pixel-level tamper signals from uploaded PDFs and images (up to `MAX_PDF_SCAN_PAGES = 20`), converts them into **24 ordered numeric features**, and scores tampering probability:
1. **PDF Structure & Metadata:** Checks `Producer`/`Creator` tags for editing tools (`Canva`, `Photoshop`, `GIMP`, `iLovePDF`, `Smallpdf`, `Sejda`, etc.), `%%EOF` / `/Prev` incremental revision markers, digital signature presence, and suspicious creation-vs-modification timestamp deltas (`>= 24h` / `>= 7d` or invalid date order).
2. **Layout & Typography Geometry (`PyMuPDF`):** Detects mixed font-family/size/color swaps within sensitive lines (recipient name, date, salary/CTC, credential ID) and opaque whiteout rectangles overlapping text (`whiteout_overlap_count`, `borderless_whiteout_count`).
3. **Pixel Forensics (Images):** Inspects EXIF `Software` tags, runs **JPEG Error Level Analysis (ELA)** (`ela_mean_residual`, `ela_max_block_mean`, `ela_median_residual`, `ela_kurtosis`, `ela_outlier_ratio`), and computes **local Laplacian sharpness/blur variance** across image blocks (`sharpness_median_lap_var`, `sharpness_outlier_ratio`, `blur_outlier_ratio`), with a pure-NumPy Laplacian fallback if OpenCV (`libGL.so.1`) is unavailable.
4. **Verification Links & QR Codes:** Extracts PDF URI annotations, inline URLs, and QR payloads via `cv2.QRCodeDetector`.
5. **Calibrated Probability Blending:** Runs `tamper_clf.onnx` (`CalibratedClassifierCV` + `HistGradientBoostingClassifier`, trained on `2,530` programmatic PDF+image samples, `ECE = 0.00633`, `max_abs_prob_diff = 1.3e-07`) and blends:
   $$\text{tamper\_risk\_score} = 0.75 \cdot \text{heuristic\_score} + 0.25 \cdot \text{onnx\_prob}$$

### Why We Chose This
* Multimodal LLMs inspect visual layout holistically and routinely miss PDF object revisions, invisible whiteout overlays, micro-font swaps, and JPEG recompression artifacts.
* Blending (`0.75` deterministic forensics + `0.25` calibrated ONNX) keeps physical rule violations authoritative while letting calibrated non-linear interactions boost subtle multi-signal forgeries—avoiding over-reliance on synthetic training splits (`AIForge-Doc-v1` was gated).

### Where It Is Used
* `backend/app/api/v1/uploads.py` (`upload_document`): Returns `tamper_risk_score`, `forensic_flags`, and `extracted_urls` immediately upon upload.
* `backend/app/services/evaluators/certificate_evaluator.py` (`CertificateEvaluator.evaluate`): Auto-flags fraud (`0.0` pts) at `>= 0.75`; routes to clarification/review at `0.40–0.74`.
* `backend/app/services/evaluators/internship_evaluator.py` (`InternshipEvaluator.evaluate`): Runs on both primary internship/offer proof and LOR proof (`>= 0.75` auto-flags fraud; `0.40–0.74` or missing corporate URL/QR triggers clarification).

---

## 8. Neuro-Symbolic Prompt Fencing & Deterministic Policy Gates

* **Modules:** `project_evaluator.py`, `certificate_evaluator.py`, `internship_evaluator.py`, `backend/app/workers/evaluation_worker.py`

### What It Does
Combines neural scoring (BERT ONNX + multimodal LLM) with deterministic symbolic rules so neither prompt injections nor generous LLM estimates can bypass institutional policy:
* **Delimiter Fencing:** Wraps all untrusted OCR text, repository code, and form descriptions inside `<untrusted_student_document>` or `<untrusted_student_repository_code>` XML tags, prepended with a `SECURITY SCREENING ALERT` whenever `nlp_guard_and_substance.onnx` flags an injection risk.
* **Deterministic Verification Thresholds:**
  * `EvaluationWorker` routes `confidence >= 0.85` (no fraud) -> `VERIFIED`; `0.60–0.85` -> `NEEDS_CLARIFICATION`; `< 0.60` or `fraud_flag=True` -> `FLAGGED_FOR_REVIEW`.
  * `InternshipEvaluator` enforces offer-letter-only holds (`0.0` pts in `NEEDS_CLARIFICATION`), stipend verification checks (`stipend_mismatch` -> `0.0` pts), fee-based program caps (`5.0` pts), and unpaid merit caps (`5.0–6.0` pts base, up to `22.0` pts only with verified LOR and/or BERT-verified substantive `work_summary`).

### Why We Chose This
* LLMs are probabilistic and susceptible to sycophancy or indirect prompt injection; separating **signal extraction** (OCR, forensics, BERT, LLM rubric) from **deterministic policy enforcement** guarantees auditability and prevents point-farming loopholes.

### Where It Is Used
* `backend/app/services/evaluators/project_evaluator.py`
* `backend/app/services/evaluators/certificate_evaluator.py`
* `backend/app/services/evaluators/internship_evaluator.py`
* `backend/app/workers/evaluation_worker.py`
