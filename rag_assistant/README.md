[← Back to Main EduMi README](../README.md) · [Course Materials](../course_materials/README.md) · [Meetings Module](../meetings/README.md)

# 🤖 RAG Assistant (`rag_assistant/`) — Hybrid AI Study Workspace

> **Package Role:** Grounded Retrieval-Augmented Generation (RAG) study engine (`app_label = 'rag_workspace'`) enabling students to query uploaded course PDFs, slides, and notes with strict grounding, page/material citations, 5 educational modes, hybrid Gemini/Ollama backends, and per-classroom instructor guardrails.

---

## 📖 1. Beginner Overview: How the AI Study Assistant Works

Standard LLMs hallucinate or lack access to an instructor's private lecture slides and syllabus. `rag_assistant` solves this:
1. **Material Indexing:** When teachers upload materials to `course_materials.StudyMaterial` (`app_label='library'`), text is split into overlapping `MaterialChunk` slices and embedded into dense float vectors using **Google Gemini** (`gemini-embedding-001` / `text-embedding-004`) or local **Ollama** (`nomic-embed-text`).
2. **Multi-Stage Query & Reranking (`services.py`):**
   - Rewrites follow-up queries using conversation history (`query_rewriter`) and detects meta-prompts.
   - Vectorizes the query and retrieves top candidates (`RAG_TOP_K_INITIAL = 20`, minimum similarity `0.08`, rerank threshold `0.12`, top `4` final chunks).
   - Caches responses (`get_rag_cached_response`) to avoid redundant API/LLM calls.
3. **Hybrid Provider Routing & Circuit Breaker:**
   - Supports `provider` selection (`auto`, `gemini`, `local`).
   - Uses **Google Gemini SSE streaming** when `GEMINI_API_KEY` is configured, or local **Ollama / Cloudflare Tunnel** (`AI_LLM_URL`, `AI_MODEL_NAME`, `AI_EMBEDDING_URL`, `AI_EMBEDDING_MODEL`).
   - Enforces a **30-second circuit breaker** (`_EMBEDDING_OFFLINE_UNTIL`) if the embedding service is unreachable, and falls back deterministically via `generate_fallback_ask()` using retrieved material excerpts if all LLMs are offline.
4. **Routing Location:** Mounted under `/meetings/library/rag/` (`meetings/urls/classroom_urls.py`), with `/rag/` redirecting directly to `rag_workspace`.

---

## 🗄️ 2. Database Models (4 Models — `app_label: rag_workspace`)

| Model | Table | Key Fields & Purpose |
|---|---|---|
| **`RagSession`** | `rag_workspace_ragsession` | Multi-turn study session (`user`, `classroom` FK → `academics.Classroom`, `title`, `selected_materials` M2M → `library.StudyMaterial`, `strict_mode`, `active_mode`, `explain_level` [`simple`/`detailed`/`exam`]). |
| **`RagChatMessage`** | `rag_workspace_ragchatmessage` | Turn-by-turn history (`session`, `role` [`user`/`assistant`/`system`], `content`, `sources` JSON list, `created_at`). |
| **`RagQueryLog`** | `rag_workspace_ragquerylog` | Audit/analytics log (`session`, `user`, `mode`, `prompt`, `response`, `retrieved_chunks_count`, `sources_cited`, `strict_mode_applied`, `not_found`). |
| **`RagInstructorSetting`** | `rag_workspace_raginstructorsetting` | Per-classroom guardrails (`classroom` 1:1, `allow_questions`, `allow_summaries`, `allow_quiz`, `allow_revision`, `show_citations`, `allow_change_scope`, `allow_outside_knowledge`, `strict_material_mode`). |

---

## 🎓 3. Five Specialized Educational Modes

| Mode | Purpose | Behavior |
|---|---|---|
| **`ask`** | Direct Fact Retrieval | Answers strictly from retrieved `MaterialChunk` context with cited sources. |
| **`explain`** | Conceptual Clarity | Explains concepts at `simple`, `detailed`, or `exam` depth (`explain_level`). |
| **`summarize`** | Executive Review | Produces structured bullet-point summaries of selected course documents. |
| **`quiz`** | Practice & Retention | Generates practice questions & answers grounded in uploaded course notes. |
| **`revision`** | Exam Preparation | Creates concise study notes, definitions, and formula revision sheets. |

---

## 🌐 4. API & UI Endpoints (`rag_assistant/urls.py`)

Mounted at `/meetings/library/rag/` (and `/rag/` → redirects to `rag_workspace`):

| Endpoint | View | Method | Purpose |
|---|---|---|---|
| `/meetings/library/rag/` | `rag_workspace_view` | `GET` | Main AI Study Workspace UI (`templates/rag_assistant/workspace.html`) |
| `/meetings/library/rag/api/materials/` | `rag_materials_api` | `GET` | List indexed classroom materials available for scoping |
| `/meetings/library/rag/api/chat/` | `rag_chat_api` | `POST` | Execute RAG query (supports SSE streaming & modes) |
| `/meetings/library/rag/api/instructor-settings/` | `rag_instructor_settings_api` | `GET` / `POST` | Read/update `RagInstructorSetting` guardrails |
| `/meetings/library/rag/api/sessions/` | `rag_sessions_api` | `GET` / `POST` | List or create `RagSession` chats |
| `/meetings/library/rag/api/sessions/<session_id>/` | `rag_session_detail_api` | `GET` / `PATCH` / `DELETE` | Load, update, or delete a study session |

---

## ⚙️ 5. Environment Configuration (`.env`)

- **Cloud Gemini (Recommended High-Speed):** `GEMINI_API_KEY`, `GEMINI_MODEL`
- **Local / Self-Hosted Ollama:** `AI_LLM_URL`, `AI_MODEL_NAME`, `AI_LLM_BEARER_TOKEN`, `AI_EMBEDDING_URL`, `AI_EMBEDDING_MODEL`

---

## 📂 6. File Breakdown

| File | Responsibility |
|---|---|
| [`models.py`](models.py) | `RagSession`, `RagQueryLog`, `RagChatMessage`, `RagInstructorSetting`. |
| [`services.py`](services.py) | Core 1,338-line RAG engine: config loader, Gemini/Ollama embeddings, 30s circuit breaker, query rewriter, cosine retrieval & reranking, SSE streaming, deterministic fallback, and caching. |
| [`views.py`](views.py) & [`urls.py`](urls.py) | Workspace template view and JSON/SSE API endpoints. |
| [`apps.py`](apps.py), [`admin.py`](admin.py), [`tests.py`](tests.py) | Sets `label = 'rag_workspace'`, Django Admin registration, and tests. |

---

## 🧑‍💻 7. Developer Guide

- **Running RAG Tests:**
  ```bash
  python manage.py test rag_assistant
  ```
- **Related Docs:** [`course_materials/README.md`](../course_materials/README.md) · [`meetings/README.md`](../meetings/README.md) · [`academics/README.md`](../academics/README.md)
