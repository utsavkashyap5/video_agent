# Technical Audit Report: `transcribe_project`

---

### A. Executive Summary

- **What this project actually does:** `transcribe_project` is an early-stage, CLI/script-driven prototype for downloading YouTube videos (or ingesting local audio/video files), converting them to 16 kHz mono WAV, splitting them into 10-minute chunks, transcribing English audio locally via `faster-whisper` or translating non-English audio (hardcoded as `hi-IN`) via Sarvam AI (`saaras:v4`), and running standalone LangChain + Groq + HuggingFace + ChromaDB scripts for summarization, title generation, insight extraction (action items, key decisions, open questions), and single-transcript RAG Q&A.
- **Current architectural maturity:** **Early prototype / script collection (pre-alpha)**. There is no unified application entry point, no web UI (despite `streamlit` in `requirement.txt`), no API layer, no database beyond a single-collection local ChromaDB directory, no authentication or multi-user support, and no automated test suite.
- **Strongest components:**
  - Clean modular separation between media/STT utilities (`utils/`) and LLM/RAG logic (`core/`).
  - Working Map-Reduce pattern with concurrency throttling (`max_concurrency=2`) in `core/extractor.py` (L28-L69).
  - Proper temporary job directory cleanup (`finally: shutil.rmtree(...)`) in `utils/sarvam_transcriber.py` (L52-L53).
- **Biggest weaknesses:**
  1. **No end-to-end orchestration:** Transcription (`test.py`) and downstream AI features (`core/`) are disconnected scripts with hardcoded sample file paths.
  2. **Destructive single-collection vector store:** `build_vector_store()` (`core/vector_store.py`, L25-L64) deletes the entire `meeting_transcripts` collection on every call, preventing multi-video/library RAG.
  3. **Severe dependency manifest drift:** `requirement.txt` is missing 6 core runtime packages (`faster-whisper`, `sarvamai`, `yt-dlp`, `pydub`, `static-ffmpeg`, `pydantic`), has zero version pins, and lists 7 unused packages.
  4. **Zero authentication, multi-user isolation, or input validation:** No user model, no metadata filtering, and no guardrails on file paths, sizes, or URLs.
  5. **Disk/memory leaks and fragile chunk ordering:** Audio downloads, converted WAVs, and chunks in `downloads/` are never cleaned up; Sarvam JSON outputs are sorted lexicographically, which breaks ordering at ≥ 10 chunks.
- **Overall assessment:** Functional as a personal learning/proof-of-concept codebase for individual pipeline stages, but **not** an integrated application and **not** suitable for multi-user or production use without significant architectural work.

---

### B. Complete Project Structure

| Path | Responsibility / Contents |
| :--- | :--- |
| `.gitignore` | Excludes `.env`, `.venv`, `__pycache__/`, `downloads/`, `*.wav`, `sarvam_outputs/`, `transcripts/`, `vector_store/`. |
| `.env` | Environment variable file (not read per security rules). |
| `requirement.txt` | Unpinned dependency list (singular filename; incomplete and contains unused libraries). |
| `test.py` | Manual end-to-end transcription script for a hardcoded YouTube URL; routes `en` to Whisper and others to Sarvam (`hi-IN`). |
| `utils/audio_processor.py` | YouTube audio extraction (`yt-dlp`), FFmpeg path setup (`static-ffmpeg`), 16 kHz mono WAV conversion, and 10-minute chunking (`pydub`). |
| `utils/whisper_transcriber.py` | Module-level `faster-whisper` (`base`, `int8`, CPU) initialization, language detection, and English transcription. |
| `utils/sarvam_transcriber.py` | Sarvam AI (`saaras:v4`) batch job upload, polling, JSON transcript assembly, and temp directory cleanup. |
| `core/summarizer.py` | Map-Reduce transcript summarization and ≤8-word title generation via Groq (`openai/gpt-oss-120b`). |
| `core/extractor.py` | Map-Reduce extraction of action items, key decisions, and open questions via Groq (`openai/gpt-oss-20b`). |
| `core/vector_store.py` | Text chunking (500 chars), HuggingFace embeddings (`all-MiniLM-L6-v2`), ChromaDB persistence, and a standalone `ask_question` function. |
| `core/rag_chain.py` | Untracked in git; LCEL RAG chain wrapper around `core/vector_store.py` using Groq (`openai/gpt-oss-20b`). |
| `downloads/` | Generated media artifacts (2 YouTube downloads + converted WAVs + chunk WAVs; ~274 MB total). |
| `sarvam_outputs/` | Temporary Sarvam output directory (currently empty). |
| `transcripts/` | Contains 2 generated transcripts (`transcript_en_20261129_012044.txt`, `transcript_hi_20261129_012248.txt`). |
| `vector_store/` | Persisted ChromaDB SQLite + HNSW index (`meeting_transcripts` collection, verified 25 chunks). |

---

### C. Actual System Architecture

#### 1. Environment & Configuration Audit
No `.env.example` exists. Based on source code inspection:

| Variable Name | Referenced In | Loader Used | Required / Optional | Validation Present? |
| :--- | :--- | :--- | :--- | :--- |
| `GROQ_API_KEY` | `core/extractor.py:13`, `core/rag_chain.py:34`, `core/vector_store.py:91`, implicit in `core/summarizer.py:10` | `load_dotenv(override=True)` in 3 files; `load_dotenv()` in `summarizer.py` | Required for all LLM calls | **No.** Empty string falls through to `SecretStr("")` and fails only at API call time. |
| `SARVAM_API_KEY` | `utils/sarvam_transcriber.py:11` | `load_dotenv()` | Required for non-English STT | **No.** Evaluated at **module import time**; missing key passes `None` to `SarvamAI(...)`. |

- **No hardcoded secrets** were found in any source file.
- **Inconsistent loading:** `core/summarizer.py` and `utils/sarvam_transcriber.py` use `load_dotenv()` (does not override existing OS env vars), whereas `extractor.py`, `rag_chain.py`, and `vector_store.py` use `load_dotenv(override=True)`.

#### 2. Verified Data Flow
There is **no single connected pipeline**. Instead, there are two disconnected execution flows:

1. **Transcription Flow (`test.py`):**
   - `process_input(url)` in `utils/audio_processor.py:59` → `download_youtube_audio` (`yt_dlp` → `downloads/<id>.wav`) → `convert_to_wav` (`pydub` → 16 kHz mono `*_converted.wav`) → `chunk_audio` (10-min `*_chunk_{i}.wav` files).
   - `detect_language(chunks[0])` in `utils/whisper_transcriber.py:10` inspects the first chunk.
   - If `"en"` → `transcribe_with_whisper(chunks)` loops sequentially over chunks.
   - Else → `transcribe_with_sarvam(chunks, language_code="hi-IN", mode="translate")` uploads all chunks as a batch job, polls to completion, downloads JSONs, concatenates `"transcript"` fields, and deletes `sarvam_outputs/<uuid>`.
   - Writes output text to `transcripts/transcript_{lang}_{timestamp}.txt`.

2. **Post-Transcription AI Flows (`core/*.py` via `__main__` blocks):**
   - Each module independently reads `transcripts/transcript_en_20261129_012044.txt` from disk:
     - `core/summarizer.py`: `generate_title()` (first 2,500 chars) + `summarize()` (4,000-char Map-Reduce).
     - `core/extractor.py`: `extract_all_insights()` runs 3 sequential Map-Reduce passes (8,000-char chunks, `max_concurrency=2`).
     - `core/vector_store.py` & `core/rag_chain.py`: `build_vector_store()` chunks into 500-char segments, **deletes** `meeting_transcripts`, embeds with `all-MiniLM-L6-v2` on CPU, persists to `vector_store/`, and answers queries using top-4 similarity search + Groq.

---

### D. Feature-by-Feature Audit

| Feature | Files & Main Symbols | Status | Evidence & Identified Problems |
| :--- | :--- | :--- | :--- |
| **YouTube Audio Download** | `utils/audio_processor.py:12-29` (`download_youtube_audio`) | **VERIFIED** (artifacts exist) | WAVs in `downloads/` (`2OMtkqsw034.wav`, `YGgNBcIgI4s.wav`). **Problem:** Line 28 uses `.replace(".webm", ".wav").replace(".m4a", ".wav")`, which fails for other containers (e.g., `.mp4`, `.opus`). |
| **Local Media Ingestion** | `utils/audio_processor.py:32-38` (`convert_to_wav`, `process_input`) | **IMPLEMENTED** | Code exists at L65-67; not tested in `test.py`. **Problem:** No file existence, extension, or size validation. |
| **Audio Chunking** | `utils/audio_processor.py:42-55` (`chunk_audio`) | **VERIFIED** (artifacts exist) | Chunks in `downloads/` (`*_chunk_0.wav`, `*_chunk_1.wav`). **Problem:** Loads full WAV into RAM; no cleanup of intermediate files. |
| **Language Detection & Routing** | `utils/whisper_transcriber.py:10-13`, `test.py:8-13` | **PARTIALLY IMPLEMENTED** | Detects language on `chunks[0]` only. **Problem:** Any non-English language is hardcoded to `language_code="hi-IN"` in `test.py:13`; code-switched/mixed-language audio after chunk 0 is misrouted. |
| **Whisper English STT** | `utils/whisper_transcriber.py:15-25` (`transcribe_with_whisper`) | **VERIFIED** (output exists) | `transcripts/transcript_en_20261129_012044.txt` (11,177 bytes). **Problem:** Model loads at import time (L3-8); sequential chunk processing; no timestamps. |
| **Sarvam Non-English STT** | `utils/sarvam_transcriber.py:15-53` (`transcribe_with_sarvam`) | **VERIFIED** (output exists) | `transcripts/transcript_hi_20261129_012248.txt` (3,884 bytes). **Problems:** Lexicographical JSON sorting breaks at ≥10 chunks (L46); partial chunk failures are silently ignored if ≥1 chunk succeeds (L39). |
| **Title Generation & Summarization** | `core/summarizer.py:24-74` (`summarize`, `generate_title`) | **IMPLEMENTED** | Code complete, not executed in this audit. **Problems:** `map_chain.batch(...)` has no `max_concurrency` limit (L42); `get_llm()` omits explicit `api_key` check. |
| **Insight Extraction** | `core/extractor.py:71-124` (`extract_all_insights`) | **IMPLEMENTED** | Extracts action items, key decisions, open questions. **Problems:** Runs 3 sequential Map-Reduce passes over the same text; `empty_fallback` substring check (L54) can drop valid chunks; reduce step does not bound combined length. |
| **Vector Store & Embeddings** | `core/vector_store.py:18-78` (`build_vector_store`, `load_vector_store`) | **VERIFIED** (DB exists) | `vector_store/chroma.sqlite3` contains `meeting_transcripts` with 25 chunks. **Problems:** `delete_collection()` (L55) destroys prior data; embeddings reload on every call; no document metadata beyond `chunk_index`. |
| **Single-Video RAG Q&A** | `core/rag_chain.py:45-70`, `core/vector_store.py:80-109` | **IMPLEMENTED** | Duplicated in two files (`rag_chain.py` and `vector_store.py`). **Problems:** No source attribution; `rag_chain.py` lacks empty-retrieval guard; `k=4` hardcoded. |
| **Full-Library / Multi-Doc RAG** | — | **NOT IMPLEMENTED** | `delete_collection()` wipes previous transcripts; no `video_id`/document metadata or filtering exists. |
| **Web UI (Streamlit)** | `requirement.txt:24` | **NOT IMPLEMENTED** | `streamlit` is listed in `requirement.txt` and installed, but no Streamlit app file exists. |
| **PDF/Word/Web/YT-Transcript Loaders** | `requirement.txt:17-20` | **NOT IMPLEMENTED** | `pypdf`, `pymupdf`, `beautifulsoup4`, `youtube-transcript-api` are listed in `requirement.txt` but unused. |
| **Auth & Multi-User Isolation** | — | **NOT IMPLEMENTED** | No user IDs, sessions, auth checks, or per-user collections/metadata exist anywhere. |

---

### E. AI/ML & RAG Assessment

- **Audio & STT:**
  - `faster-whisper` (`base`, `int8`, `cpu_threads=8`) is lightweight and fast for English, but loading it at module import time (`utils/whisper_transcriber.py:3-8`) blocks imports and wastes RAM even when only running `core/` scripts.
  - `SarvamAI` uses `mode="translate"` (`test.py:13`), which translates Hindi to English text rather than preserving native Hindi script—this should be configurable.
  - No chunk overlap in audio splitting (`utils/audio_processor.py:48-51`), meaning words spoken across 10-minute boundaries can be clipped.
- **LLM Intelligence:**
  - Two different Groq models are used inconsistently: `openai/gpt-oss-120b` in `core/summarizer.py:11` (`temperature=0.0`) and `openai/gpt-oss-20b` in `core/extractor.py:15` (`temperature=0.2`) and `core/rag_chain.py:36` (`temperature=0.3`).
  - No structured output parsing (`with_structured_output` / Pydantic schemas) is used in `extractor.py`; outputs are free-form numbered text lists, making downstream UI rendering or DB storage brittle.
  - No token counting or context-window guard exists on the Reduce step in either `summarizer.py` or `extractor.py`.
- **Embeddings, Vector Search & RAG:**
  - `all-MiniLM-L6-v2` (384-dim, 256-token max sequence length) is instantiated fresh on every `build_vector_store()` / `load_vector_store()` call (`core/vector_store.py:18-23`), incurring repeated model load overhead.
  - 500-character chunks with 50-character overlap and `k=4` similarity search gives at most ~2,000 characters (~400–500 tokens) of context—sufficient for simple factoid lookup (e.g., *"How many hours..."*) but weak for broad or cross-topic questions.
  - **Hallucination / Attribution:** Prompts in `core/rag_chain.py:16-20` and `core/vector_store.py:101-103` instruct the model to stick strictly to context, which is good, but `rag_chain.py` does not short-circuit on empty retrieval, and neither implementation returns source chunk citations or timestamps.

---

### F. Security Assessment

1. **HIGH — Missing Input & Path Validation (Local File Ingestion / SSRF via `yt-dlp`):**
   - `process_input(source)` (`utils/audio_processor.py:59-67`) passes any `http://`/`https://` URL directly to `yt_dlp` and any non-URL string directly to `AudioSegment.from_file(source)`. If exposed via a web UI or API, this enables arbitrary local file reads / path traversal and SSRF.
2. **HIGH — Zero Authentication, Authorization, or Multi-User Isolation:**
   - All users share a single `vector_store/` directory, a single `meeting_transcripts` collection, and shared `downloads/` and `transcripts/` folders. One user's upload overwrites (`delete_collection()`) or leaks into another's queries.
3. **MEDIUM — Unbounded Disk & API Abuse Surface:**
   - No maximum video duration, file size, or rate limiting. A malicious or accidental multi-hour URL would exhaust disk space (uncompressed WAVs) and Groq/Sarvam API quotas.
4. **MEDIUM — Unvalidated API Keys at Runtime / Import Time:**
   - `SARVAM_API_KEY` is read at import time (`utils/sarvam_transcriber.py:11`); `GROQ_API_KEY` is not validated before invoking chains.
5. **LOW — Secrets Hygiene:**
   - `.env` is properly listed in `.gitignore:1` and no secrets are hardcoded.

---

### G. Performance & Scalability

*(Note: These are architectural assessments based on code inspection; stress tests were not executed.)*

- **Memory Risks:** `pydub.AudioSegment.from_file()` and `AudioSegment.from_wav()` (`utils/audio_processor.py:35,43`) decode the **entire** audio file into uncompressed PCM in RAM.
- **Synchronous Blocking:** All operations (`yt_dlp`, `pydub`, `faster-whisper`, `SarvamAI.wait_until_complete()`, Groq calls, ChromaDB writes) are synchronous and blocking.
- **Stress Scenarios:**
  - **10-minute recording:** Works smoothly (verified by existing `2OMtkqsw034` artifacts: 48 MB raw → 8 MB 16 kHz mono WAV).
  - **1-hour recording:** ~57 MB converted WAV (6 chunks). Whisper CPU transcription is slow (~several minutes); `summarizer.py` fires ~15–20 concurrent Groq `batch()` requests with no concurrency cap, risking `429 Rate Limit`.
  - **3-hour recording:** ~170 MB converted WAV (18 chunks). **Breaks Sarvam chunk ordering** (18 chunks sort lexicographically as `0, 1, 10..17, 2..9`); `summarizer.py` and `extractor.py` Map-Reduce `combined_text` may exceed Groq TPM/context limits; `pydub` peaks at high RAM usage.
  - **Multiple simultaneous users / uploads:** **Breaks immediately.** `build_vector_store()` deletes the shared `meeting_transcripts` collection; `downloads/` filenames collide if the same URL is processed; CPU-bound Whisper + HuggingFace embeddings starve the single process.

---

### H. Dependency & Compatibility Assessment

- **Python & OS:** Verified `.venv` runs **Python 3.11.9** on Windows. `pydub==0.25.1` works on 3.11 (would break on Python 3.13+ due to `audioop` removal). `static_ffmpeg==3.0` handles Windows FFmpeg binaries without requiring manual system `PATH` setup.
- **Manifest Mismatches (`requirement.txt` vs `.venv` & imports):**
  - **Non-standard filename:** `requirement.txt` instead of `requirements.txt`.
  - **Unpinned versions:** Every entry lacks `==` / `>=` pins, risking breaking changes on fresh installs.
  - **Missing from `requirement.txt` (imported in code):** `faster-whisper` (`1.2.1`), `sarvamai` (`0.1.50`), `yt-dlp` (`2026.11.23`), `pydub` (`0.25.1`), `static-ffmpeg` (`3.0`), `pydantic` (`2.14.4`).
  - **Unused in code (present in `requirement.txt`):** `langchain`, `langchain-community`, `pypdf`, `pymupdf`, `beautifulsoup4`, `youtube-transcript-api`, `streamlit`.
  - **Environment note:** `.venv` does not have `pip` installed (likely created with `uv`).

---

### I. Technical Debt

1. **Duplicated RAG Logic:** `ask_question` and `ChatGroq` setup are duplicated between `core/vector_store.py:80-109` and `core/rag_chain.py:33-70` with slightly different temperatures (`0.2` vs `0.3`) and prompts.
2. **Duplicated `get_llm()` & `split_transcript()`:** Implemented separately in `core/extractor.py`, `core/summarizer.py`, and `core/rag_chain.py` with inconsistent `load_dotenv` and `SecretStr` handling.
3. **Import-Time Side Effects:** `utils/whisper_transcriber.py` loads a neural model on import; `utils/sarvam_transcriber.py` instantiates the API client on import; `utils/audio_processor.py` creates `downloads/` on import.
4. **Hardcoded Values:** Sample transcript path in 4 `__main__` blocks, `language_code="hi-IN"` in `test.py`, model names, chunk sizes, and `CHROMA_DIR = "vector_store"`.
5. **Untracked & Uncommitted Code:** `core/rag_chain.py` is untracked in `git status`.

---

### J. Critical Findings

#### CRITICAL
1. **Destructive Vector Store Overwrite**
   - **Problem:** `build_vector_store()` unconditionally calls `existing_store.delete_collection()` before inserting new documents.
   - **Evidence:** `core/vector_store.py:49-55`.
   - **Impact:** Impossible to store multiple transcripts, perform library-wide RAG, or support concurrent users without data loss.
   - **Recommended Solution:** Replace `delete_collection()` with document-level `doc_id` / `video_id` + `user_id` metadata, and delete/upsert only chunks matching that `doc_id`.

2. **Severely Incomplete & Unpinned Dependency Manifest**
   - **Problem:** `requirement.txt` omits 6 required runtime libraries (`faster-whisper`, `sarvamai`, `yt-dlp`, `pydub`, `static-ffmpeg`, `pydantic`) and has no version pins.
   - **Evidence:** `requirement.txt` vs imports in `utils/*.py` and `core/*.py`.
   - **Impact:** Project cannot be reproduced or deployed in a clean environment from `requirement.txt`.
   - **Recommended Solution:** Rename to `requirements.txt`, add all actual dependencies with pinned versions (or adopt `pyproject.toml` + lockfile), and remove unused packages until needed.

#### HIGH
3. **No End-to-End Application Orchestration**
   - **Problem:** Transcription (`test.py`) and AI processing (`core/*.py`) are disconnected scripts; no unified entry point or UI exists.
   - **Evidence:** `test.py` only saves `.txt`; `core/*.py` only run via `__main__` on a hardcoded `.txt` file.
   - **Impact:** Users cannot run the full workflow without manually editing file paths in scripts.
   - **Recommended Solution:** Create a dedicated pipeline service (`core/pipeline.py`) that chains ingestion → STT → summarization/extraction → indexing, and wire it to a UI/API.

4. **Sarvam Chunk Ordering Bug & Silent Partial Failure**
   - **Problem:** Output JSONs are sorted lexicographically (`glob` + `sorted`), and `get_file_results()` only errors if `successful` is empty.
   - **Evidence:** `utils/sarvam_transcriber.py:38-46`.
   - **Impact:** Recordings ≥100 minutes (≥10 chunks) will scramble transcript order (`chunk_10` before `chunk_2`), and failed chunks can be silently dropped.
   - **Recommended Solution:** Sort by numeric chunk index, fail or retry explicitly when `file_result["failed"]` is non-empty, and pass a timeout to `wait_until_complete()`.

5. **Zero Cleanup of Downloaded & Chunked Audio Files**
   - **Problem:** `downloads/` retains raw `.wav`, `_converted.wav`, and all `_chunk_*.wav` files indefinitely.
   - **Evidence:** `utils/audio_processor.py:59-72` and 274 MB of leftover files in `downloads/`.
   - **Impact:** Rapid disk exhaustion.
   - **Recommended Solution:** Use a per-job temporary directory (`tempfile.TemporaryDirectory`) with `try...finally` cleanup after transcription completes.

#### MEDIUM
6. **Hardcoded `hi-IN` Language Routing**
   - **Problem:** Any non-English language detected by Whisper is routed to Sarvam with `language_code="hi-IN"`.
   - **Evidence:** `test.py:10-13`.
   - **Impact:** Other languages (e.g., Tamil, Spanish, Marathi) are forced into Hindi decoding.
   - **Recommended Solution:** Map Whisper ISO codes to Sarvam BCP-47 codes or accept an explicit user language selection.

7. **Unbounded Concurrency in Summarizer**
   - **Problem:** `map_chain.batch(...)` in `summarizer.py` has no `max_concurrency` cap, unlike `extractor.py` (`max_concurrency=2`).
   - **Evidence:** `core/summarizer.py:42` vs `core/extractor.py:50`.
   - **Impact:** Long transcripts will trigger Groq `429` rate-limit errors.
   - **Recommended Solution:** Set `config={"max_concurrency": 2}` and add bounded reduce/re-chunking.

8. **Fragile `yt-dlp` Filename Resolution**
   - **Problem:** `.replace(".webm", ".wav").replace(".m4a", ".wav")` assumes only `.webm` or `.m4a` source extensions.
   - **Evidence:** `utils/audio_processor.py:28`.
   - **Impact:** Breaks if `yt-dlp` downloads `.mp4`, `.opus`, etc.
   - **Recommended Solution:** Use `os.path.splitext(ydl.prepare_filename(info))[0] + ".wav"`.

#### LOW
9. **Duplicated RAG / LLM Boilerplate & Import-Time Model Loading**
   - **Evidence:** `core/vector_store.py:80-109` vs `core/rag_chain.py`; `utils/whisper_transcriber.py:3-8`.
   - **Recommended Solution:** Centralize LLM/embedding factories (`@lru_cache` / lazy init) and remove duplicate `ask_question` in `vector_store.py`.

---

### K. What's Missing?

- **Unified Orchestrator & UI/API:** No `app.py` (Streamlit) or `main.py` / FastAPI backend tying ingestion, STT, summarization, extraction, and Q&A together.
- **Persistent Metadata Store:** No SQLite/PostgreSQL table tracking processed videos, titles, summaries, insights, timestamps, or status.
- **Automated Test Suite & CI:** No `tests/` directory, mocked unit tests, or linter/type-checker config.
- **Structured Logging & Observability:** Uses bare `print()` statements; no `logging` module, error tracking, or latency/cost metrics.
- **Configuration Validation & `.env.example`:** No startup check for required API keys or `.env.example` template.
- **Source Citations & Timestamps:** Transcripts are flat text without timestamps or speaker labels, and RAG answers do not cite chunks or timestamps.

---

### L. Recommended Development Roadmap

#### Phase 1 — Critical Fixes
1. **Fix `requirements.txt` & `.env.example`** | *Priority:* P0 | *Reason:* Reproducible installs & onboarding | *Files:* `requirement.txt` → `requirements.txt`, `.env.example` | *Complexity:* Low | *Outcome:* Clean install from scratch.
2. **Replace `delete_collection()` with metadata-scoped upsert** | *Priority:* P0 | *Reason:* Prevent data loss and enable multi-video storage | *Files:* `core/vector_store.py`, `core/rag_chain.py` | *Complexity:* Medium | *Outcome:* Multi-transcript persistence with `doc_id` filtering.
3. **Fix Sarvam chunk sorting, partial failure check, and audio temp cleanup** | *Priority:* P0 | *Reason:* Prevent scrambled transcripts and disk exhaustion | *Files:* `utils/sarvam_transcriber.py`, `utils/audio_processor.py` | *Complexity:* Low | *Outcome:* Reliable long-audio transcription and clean disk.

#### Phase 2 — Engineering Improvements
4. **Centralize config, lazy-loaded models, and LLM factory** | *Priority:* P1 | *Reason:* Eliminate duplicate `get_llm()`/`ask_question()`, import-time model loading, and inconsistent `load_dotenv` | *Files:* `core/config.py` (new), `core/summarizer.py`, `core/extractor.py`, `core/rag_chain.py`, `core/vector_store.py`, `utils/whisper_transcriber.py` | *Complexity:* Medium | *Outcome:* Faster imports, consistent retries/concurrency (`max_concurrency=2` in summarizer), early key validation.
5. **Build unified `core/pipeline.py` orchestrator** | *Priority:* P1 | *Reason:* Connect STT and AI modules without hardcoded paths | *Files:* `core/pipeline.py` (new), `test.py` | *Complexity:* Medium | *Outcome:* Single callable pipeline from URL/file to summary, insights, and indexed vector store.
6. **Add unit tests with mocked APIs** | *Priority:* P1 | *Reason:* Verify chunking, routing, Map-Reduce, and RAG logic without paid API calls | *Files:* `tests/` (new) | *Complexity:* Medium | *Outcome:* Safe regression suite.

#### Phase 3 — Product Improvements
7. **Build Streamlit UI (`app.py`)** | *Priority:* P2 | *Reason:* Fulfill the intended UI (`streamlit` is already in deps) | *Files:* `app.py` (new) | *Complexity:* Medium | *Outcome:* Interactive upload/URL input, summary/insights tabs, and chat Q&A.
8. **Add timestamped transcripts & RAG source citations** | *Priority:* P2 | *Reason:* Improve trust and verifiability of Q&A | *Files:* `utils/whisper_transcriber.py`, `core/vector_store.py`, `core/rag_chain.py` | *Complexity:* Medium | *Outcome:* Answers cite `[chunk / timestamp]`.
9. **Support structured JSON extraction & configurable language/mode** | *Priority:* P2 | *Reason:* Clean UI rendering and non-Hindi language support | *Files:* `core/extractor.py`, `utils/sarvam_transcriber.py` | *Complexity:* Medium | *Outcome:* Reliable action-item tables and multi-language support.

#### Phase 4 — Scalability
10. **Switch to streaming/FFmpeg chunking & background job queue** | *Priority:* P3 | *Reason:* Avoid full-WAV RAM spikes and HTTP/UI timeouts on 1–3 hr recordings | *Files:* `utils/audio_processor.py`, worker queue | *Complexity:* High | *Outcome:* Non-blocking processing of large media.
11. **Add relational metadata DB (SQLite/Postgres) & multi-user isolation** | *Priority:* P3 | *Reason:* Support library history and user-scoped data | *Files:* `core/db.py` (new), `core/vector_store.py` | *Complexity:* High | *Outcome:* True multi-user isolation via `user_id` auth and filtered retrieval.

#### Phase 5 — Production Readiness
12. **Add structured logging, input/SSRF validation, rate limiting, and CI** | *Priority:* P4 | *Reason:* Operational safety and observability | *Files:* All modules, CI workflow | *Complexity:* Medium | *Outcome:* Production-hardened deployment.

---

### M. Final Engineering Verdict

1. **What percentage of the described architecture is actually implemented?**
   **~45–50%.** Methodology: Of the 14 core capabilities implied by the codebase and `requirement.txt` (YouTube/local audio ingestion, chunking, Whisper STT, Sarvam STT, language routing, summarization, title generation, insight extraction, vector storage, single-doc RAG, multi-doc library RAG, Streamlit UI, document loaders, and auth/multi-user isolation), 6 are implemented/verified at the script level, 2 are partially implemented (routing, RAG without citations/guard), and 6 are completely unimplemented (orchestrator, UI, library RAG, doc loaders, tests, auth).
2. **What percentage has been functionally verified?**
   **~25–30%.** Only the transcription artifacts (`downloads/`, `transcripts/`) and the ChromaDB `meeting_transcripts` collection (25 chunks) are verified by existing outputs on disk; `summarizer.py`, `extractor.py`, `rag_chain.py`, and local file ingestion were not executed during this read-only audit.
3. **What are the five biggest technical weaknesses?**
   1. `build_vector_store()` deletes the entire Chroma collection on every run.
   2. `requirement.txt` is missing 6 required packages and has no version pins.
   3. No unified pipeline or UI connects transcription to LLM/RAG modules.
   4. Audio files in `downloads/` are never cleaned up, and Sarvam output sorting breaks at ≥10 chunks.
   5. Zero input validation, authentication, or rate-limit/concurrency consistency.
4. **What should I fix before adding new features?**
   Fix `requirements.txt`, remove `delete_collection()` in favor of `doc_id` metadata, add temp audio cleanup and numeric Sarvam chunk sorting, and unify `core/` into a single `pipeline.py` with centralized config.
5. **What should I avoid building right now?**
   Avoid PDF/Word/web scraping loaders (`pypdf`, `pymupdf`, `beautifulsoup4`), complex multi-agent workflows, or multi-tenant auth before the core audio→transcript→RAG pipeline is unified and tested.
6. **Is the existing architecture suitable for a portfolio-level project?**
   **Not yet.** In its current state (disconnected scripts, missing deps in `requirement.txt`, destructive vector store, no UI), a reviewer cloning the repo cannot even install or run it end-to-end. Completing **Phases 1–3** (clean `requirements.txt`, unified pipeline, multi-doc RAG, and a working Streamlit UI) will make it a strong portfolio project.
7. **What would need to change before production deployment?**
   Authentication/authorization, `user_id`-scoped storage and retrieval, SSRF/path-traversal validation, async background job queues for long audio, structured logging, rate limiting, and an automated test suite.
8. **If you were the lead engineer taking ownership of this codebase, what would your next 10 development tasks be?**
   1. Audit `.venv` imports and write a pinned `requirements.txt` + `.env.example`.
   2. Create `core/config.py` for validated env vars and lazy-loaded LLM/embedding/Whisper singletons.
   3. Fix `utils/audio_processor.py` filename replacement and wrap jobs in `tempfile.TemporaryDirectory` cleanup.
   4. Fix `utils/sarvam_transcriber.py` numeric chunk sorting, partial-failure handling, and job timeout.
   5. Refactor `core/vector_store.py` to use `doc_id` metadata upserts instead of `delete_collection()`.
   6. Remove duplicate `ask_question` from `core/vector_store.py` and add empty-retrieval guard + citations to `core/rag_chain.py`.
   7. Add `max_concurrency=2` and reduce-length guards to `core/summarizer.py` and `core/extractor.py`.
   8. Build `core/pipeline.py` to orchestrate ingestion → STT → summary/insights → indexing.
   9. Add a `pytest` suite with mocked Groq/Sarvam/Whisper responses.
   10. Build a clean Streamlit `app.py` (or FastAPI backend) on top of `core/pipeline.py` and `core/rag_chain.py`.
