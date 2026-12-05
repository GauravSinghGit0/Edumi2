[← Back to Main EduMi README](../README.md) · [RAG Assistant](../rag_assistant/README.md) · [Academics Module](../academics/README.md) · [Meetings Module](../meetings/README.md)

# 📚 Course Materials (`course_materials/`) — Academic Digital Library & RAG Ingestion

> **Package Role:** Centralized curriculum document repository (`app_label = 'library'`) managing syllabus units, study materials (PDFs, slides, markdown notes, videos, links, e-books), student bookmarks, and vector-embedded text chunks consumed by `rag_assistant`.

---

## 📖 1. Beginner Overview: How `course_materials/` Works

`course_materials` was domain-extracted from `meetings/` in **Phase 1B** to cleanly separate document storage and text-chunking state from WebRTC conferencing:
- **App Label:** Uses `app_label = 'library'` (see [`apps.py`](apps.py)), so Django model references use `'library.StudyMaterial'`, `'library.MaterialUnit'`, etc.
- **Zero-Downtime Table Preservation:** Keeps physical tables `meetings_materialunit`, `meetings_studymaterial`, `meetings_materialchunk`, and `meetings_materialbookmark`, with backward-compatibility aliases re-exported in [`meetings/models.py`](../meetings/models.py).
- **UI & Upload Pipeline:** Views and URLs live in [`meetings/views/material_views.py`](../meetings/views/material_views.py) and [`meetings/urls/classroom_urls.py`](../meetings/urls/classroom_urls.py), while background vector indexing runs via `meetings.tasks.process_study_material_rag`.

---

## 🗄️ 2. Database Models (4 Models)

| Model | Table | Key Fields & Purpose |
|---|---|---|
| **`MaterialUnit`** | `meetings_materialunit` | Curriculum chapter/folder (`classroom` FK → `academics.Classroom`, `title`, `description`, `order`, `get_published_materials()`). |
| **`StudyMaterial`** | `meetings_studymaterial` | Core resource (`classroom`, `unit`, `title`, `description`, `material_type` [`document`/`slides`/`notes`/`video`/`link`/`book`], `file`, `external_url`, `content_text`, `file_size_bytes`, `file_extension`, `is_published`, `uploaded_by`, `download_count`, `view_count`, plus RAG fields: `extracted_text`, `summary_ai`, `key_topics`, `rag_indexed`, `rag_indexed_at`, `rag_metadata`). |
| **`MaterialChunk`** | `meetings_materialchunk` | Segmented document slice for RAG retrieval (`material` FK, `chunk_index`, `chunk_text`, `token_count`, `page_number`, `embedding_id`, `embedding_vector` JSON list, `metadata`). |
| **`MaterialBookmark`** | `meetings_materialbookmark` | Student personal bookmark (`material`, `user`, `unique_together = ['material', 'user']`). |

---

## 🔄 3. Document-to-RAG Pipeline

```mermaid
flowchart LR
    Upload["Teacher Uploads PDF / Slides / Notes<br/>(/meetings/classroom/<id>/materials/upload/)"] --> Save["Save StudyMaterial<br/>(database/media/study_materials/<classroom_id>/)"]
    Save --> Task["Celery: meetings.tasks.process_study_material_rag"]
    Task --> Extract["Extract Plaintext (pypdf / python-docx / notes)"]
    Extract --> Chunk["Split into Overlapping MaterialChunk Slices"]
    Chunk --> Embed["Vectorize via Gemini or Ollama nomic-embed-text"]
    Embed --> Mark["Set rag_indexed=True & rag_indexed_at"]
    Mark --> RAG["Query Ready in rag_assistant (/meetings/library/rag/)"]
```

---

## 🌐 4. Key Endpoints (Mounted under `/meetings/`)

| Route | View (`meetings/views/material_views.py`) | Purpose |
|---|---|---|
| `/meetings/classroom/<classroom_id>/materials/` | `classroom_materials_view` | Browse curriculum units & published resources |
| `/meetings/classroom/<classroom_id>/materials/upload/` | `upload_study_material` | Upload files/notes/links & trigger RAG indexing |
| `/meetings/classroom/<classroom_id>/units/create/` | `create_material_unit` | Create curriculum topic folders |
| `/meetings/materials/<material_id>/delete/` | `delete_study_material` | Delete material & associated chunks |
| `/meetings/materials/<material_id>/bookmark/` | `toggle_material_bookmark` | Toggle student bookmark |
| `/meetings/materials/<material_id>/download/` | `download_study_material` | Authenticated download with counter increment |
| `/meetings/materials/<material_id>/detail-api/` | `material_detail_api` | JSON metadata & indexing status |
| `/meetings/library/` | `digital_library_view` | Cross-classroom digital library catalog |

---

## 📂 5. File Breakdown

| File | Responsibility |
|---|---|
| [`models.py`](models.py) | Defines `MaterialUnit`, `StudyMaterial`, `MaterialChunk`, `MaterialBookmark`, and `study_material_upload_path`. |
| [`admin.py`](admin.py) | Django Admin registrations for library curation and RAG indexing inspection. |
| [`apps.py`](apps.py) | Sets `name = 'course_materials'` and `label = 'library'`. |

---

## 🧑‍💻 6. Developer Guide

- **Referencing Models in ForeignKeys:** Because `app_label` is `'library'`, use `'library.StudyMaterial'` (as seen in `rag_assistant/models.py`), or import classes directly from `course_materials.models`.
- **Re-indexing Materials:** Whenever `StudyMaterial` text changes, call `meetings.tasks.process_study_material_rag.delay(material.id)` to rebuild `MaterialChunk` embeddings.
- **Related Docs:** [`rag_assistant/README.md`](../rag_assistant/README.md) · [`academics/README.md`](../academics/README.md) · [`meetings/README.md`](../meetings/README.md)
