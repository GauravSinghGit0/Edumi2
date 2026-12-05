[← Back to Main EduMi README](../README.md) · [Videos Module](../videos/README.md) · [Common Compression](../common/README.md)

# 🎬 Video Editing Module (`video_editing/`) — Non-Destructive Multi-Track NLE Studio

> **Package Role:** Canva/CapCut-inspired in-browser non-destructive video editor and Celery/FFmpeg rendering studio featuring `UnifiedMediaUploader`, 5 MB chunked parallel uploads, sub-10s 360p ultrafast proxies, HLS proxies, 8 kHz PCM waveforms, WebP filmstrips, multi-track timeline JSON (`timeline_state`), and `-movflags +faststart` exports.

---

## 📖 1. Beginner Overview: How the Video Studio Works

1. **Zero-Destruction Editing:** Source clips (`original_file`, `ProjectAsset`) are never overwritten. Every trim, split, speed change, volume adjustment, background audio clip, and text overlay is saved in `VideoProject.timeline_state` (JSON) and logged in `EditOperation`.
2. **Modular Frontend & Backend:**
   - **Backend (`video_editing/views/`):** Split cleanly into `project_views.py`, `asset_views.py`, `timeline_views.py`, `export_views.py`, and `utils.py`.
   - **Frontend (`static/js/video_editing/modules/`):** Modular ES modules (`media_uploader.js`, `editor_state.js`, `timeline_engine.js`, `clips_manager.js`, `audio_engine.js`, `player_controller.js`, `text_overlay.js`) + `project_detail.js` and `app.js`.
3. **Instant Scrubbing Without Browser Lag:** Upon upload, background Celery tasks generate a **360p ultrafast proxy** (`<10s`, `95 ms` seek latency), **8 kHz mono PCM waveform peaks**, and **WebP filmstrip sprites** (`<1.2s`).
4. **FFmpeg Filtergraph Export (`timeline_compiler.py`):** Compiles the JSON timeline into a single-pass FFmpeg filtergraph (`scale`, `pad`, `setpts`, synthetic silent audio `anullsrc`, `amix`, `drawtext`) with `-movflags +faststart`, and supports 1-click `publish_to_lecture` directly into `videos.Video`.

---

## 🗄️ 2. Database Models (3 Models)

| Model | Table | Key Fields & Purpose |
|---|---|---|
| **`VideoProject`** | `video_editing_videoproject` | `owner`, `title`, `original_file`, `current_file` (latest rendered export), `duration_seconds`, `width`, `height`, `has_audio`, `trim_start`, `trim_end`, `status` (`ready`/`processing`/`error`), `proxy_status` (`none`/`pending`/`processing`/`completed`/`failed`), `proxy_url`, `current_export_id`, `export_version`, `timeline_version`, `timeline_state` (JSON). |
| **`ProjectAsset`** | `video_editing_projectasset` | Multi-clip assets (`project`, `asset_type` [video/audio/image], `file`, `filename`, `title`, `duration_seconds`). |
| **`EditOperation`** | `video_editing_editoperation` | Operation history (`project`, `operation_type`, `description`, `active`, `video_file`, `resource_file`, `parameters`, `trim_start`, `trim_end`). |

---

## ⚡ 3. Asynchronous Celery Tasks (`video_editing/tasks.py`)

All tasks use `dispatch_async()` (Celery `.delay()` with automatic daemon-thread fallback if broker is unavailable):

| Task | Purpose |
|---|---|
| `extract_metadata_and_proxies_task(project_id)` | Probes duration/resolution/audio via FFprobe and initializes `timeline_state` + 360p proxy |
| `generate_hls_proxy(project_id)` | Builds 360p ultrafast HLS segments for multi-hour timeline streaming |
| `generate_filmstrip_task(project_id)` | Extracts 24 evenly spaced WebP scrubbing thumbnails |
| `generate_waveform_task(project_id)` | Extracts normalized 8 kHz mono PCM peak JSON for waveform rendering |
| `export_video_task(project_id, timeline_json)` | Executes `compile_timeline_to_ffmpeg()` and updates `current_file` |
| `cleanup_stale_temp_uploads()` | Cleans orphaned incomplete chunked upload temp directories |

---

## 🌐 4. Complete REST / AJAX Endpoints (`video_editing/urls.py`, under `/video-editing/`)

| Endpoint | View | Purpose |
|---|---|---|
| `/video-editing/` | `project_list` | Projects dashboard |
| `/video-editing/chunked-upload/` | `chunked_upload_view` | Parallel 5 MB chunked upload & atomic reassembly (`>10 MB`) |
| `/video-editing/project/<pk>/` | `project_detail` | Main Canva/CapCut NLE workbench |
| `/video-editing/project/<pk>/proxy-status/` | `proxy_status_view` | Poll 360p proxy readiness |
| `/video-editing/project/<pk>/filmstrip/` | `project_filmstrip` | Fetch WebP filmstrip URLs (`filmstrip/<filename>` serves frames) |
| `/video-editing/project/<pk>/waveform/` | `project_waveform` | Fetch 8 kHz PCM audio peak array |
| `/video-editing/project/<pk>/save-timeline/` | `save_timeline` | Auto-save `timeline_state` JSON |
| `/video-editing/project/<pk>/export/` | `export_project` | Dispatch `export_video_task` FFmpeg render |
| `/video-editing/project/<pk>/publish/` | `publish_to_lecture` | Publish rendered lecture to `videos` catalog |
| `/video-editing/project/<pk>/download/` & `download/mkv/` | `project_download`, `project_download_mkv` | Download rendered MP4 or MKV |
| `/video-editing/project/<pk>/status/` & `rename/` & `delete/` | `project_status`, `project_rename`, `project_delete` | Status polling, in-place rename, project delete |
| `/video-editing/project/<pk>/upload-asset/` & `upload-audio/` | `upload_asset`, `upload_audio_temp` | Standard AJAX asset upload ($\le 10$ MB) & audio upload |
| `/video-editing/project/<pk>/asset/<asset_id>/delete/` & `rename/` | `delete_asset`, `rename_asset` | Asset deletion and renaming |
| `/video-editing/project/<pk>/trim/`, `text/`, `background-audio/`, `speed/`, `split/`, `reset/` | `op_trim`, `op_text`, `op_bg_audio`, `op_speed`, `op_split`, `op_reset` | Individual non-destructive / server edit operations |
| `/video-editing/media-ranges/<path:path>` | `serve_media_ranges` | Owner-scoped HTTP 206 media range proxy |

---

## 📂 5. Key Files Breakdown

| File | Responsibility |
|---|---|
| [`models.py`](models.py) & [`forms.py`](forms.py) | `VideoProject`, `ProjectAsset`, `EditOperation`, dirty-edit tracking (`has_unexported_edits`), and upload forms. |
| [`timeline_compiler.py`](timeline_compiler.py) | Translates `timeline_state` JSON into multi-input FFmpeg filtergraphs with `-movflags +faststart`. |
| [`ffmpeg_utils.py`](ffmpeg_utils.py) | FFmpeg/FFprobe metadata probing and filter utilities. |
| [`tasks.py`](tasks.py) | Asynchronous Celery tasks + thread fallback dispatcher. |
| `views/` (`project_views.py`, `asset_views.py`, `timeline_views.py`, `export_views.py`, `utils.py`) | Modular REST/AJAX view handlers. |
| `static/js/video_editing/modules/` & `static/css/video_editing/modules/` | Modular JS timeline/audio/uploader engines and studio stylesheets. |

---

## 🧑‍💻 6. Developer Guide

- **Security Note (`media-ranges`):** `serve_media_ranges` enforces path containment and project ownership (`owner_id`) so users cannot traverse into private `assignments/` or `face_profiles/` files.
- **Running Video Editing Tests:**
  ```bash
  python manage.py test video_editing
  ```
- **Related Docs:** [`videos/README.md`](../videos/README.md) · [`common/README.md`](../common/README.md)
