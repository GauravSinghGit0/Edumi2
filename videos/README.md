[← Back to Main EduMi README](../README.md) · [Video Editing Studio](../video_editing/README.md) · [Common Compression](../common/README.md)

# 📹 Videos Module (`videos/`) — On-Demand Lecture Catalog & Access-Hardened HLS Streaming

> **Package Role:** Manages uploaded lecture videos, multi-bitrate renditions (`VideoQuality`), 10-second chunks (`VideoChunk`), WebP thumbnail extraction, access-hardened HLS playlists/segments, and HTTP 206 partial-range streaming.

---

## 📖 1. Beginner Overview: What Does `videos/` Do?

While `meetings/` handles live classes and `video_editing/` handles non-destructive editing, `videos/` is the on-demand lecture delivery library:
1. **Ingestion & Processing:** Instructors upload lectures (`/videos/upload/`). Celery task `videos.tasks.process_video` transcodes adaptive qualities (`1080p`, `720p`, `480p`, `360p`), generates HLS playlists (`.m3u8` + segments), and extracts a `.webp` thumbnail via `EduMiCompressionService.generate_video_thumbnail_webp()`.
2. **Access-Hardened Streaming:** Every HLS master playlist, quality variant playlist, segment (`.ts`/`.m4s`/`.mp4`), and `VideoChunk` endpoint verifies `@login_required`, `_can_access_video(request.user, video)`, `ALLOWED_QUALITIES`, and `safe_join` path containment.
3. **Instant Seeking:** Supports HTTP 206 byte-range streaming so students can scrub through long lectures without downloading the entire file.

---

## 🗄️ 2. Database Models (3 Models)

| Model | Table | Key Fields & Purpose |
|---|---|---|
| **`Video`** | `videos_video` | `title`, `description`, `original_file` (`validate_video_file`), `thumbnail` (`validate_image_file`, WebP), `file_size`, `duration_seconds`, `mime_type`, `views_count`, `likes_count`, `uploaded_by`, `is_processed`, `is_chunked`, `hls_master_playlist`. |
| **`VideoQuality`** | `videos_videoquality` | `video` FK, `quality` (`1080p`/`720p`/`480p`/`360p`), `file`, `hls_playlist`, `codec` (default `h265`), `bitrate`, `file_size`. |
| **`VideoChunk`** | `videos_videochunk` | `quality` FK, `chunk_number`, `start_time`, `end_time`, `file`, `file_size` (`unique_together = ('quality', 'chunk_number')`). |

---

## 🌐 3. URL Endpoints (`videos/urls.py`, mounted under `/videos/`)

| Route | View | Purpose |
|---|---|---|
| `/videos/` | `video_list` | Browse available lecture videos |
| `/videos/upload/` | `upload_video` | Upload new lecture video & trigger `process_video` |
| `/videos/<video_id>/` | `video_detail` | Video player page with adaptive quality/HLS |
| `/videos/<video_id>/edit/` & `delete/` | `edit_video`, `delete_video` | Owner/admin metadata update & deletion |
| `/videos/<video_id>/hls/master.m3u8` | `stream_hls_master` | Authenticated HLS master playlist |
| `/videos/<video_id>/hls/<quality_name>/playlist.m3u8` | `stream_hls_variant` | Authenticated quality variant playlist |
| `/videos/<video_id>/hls/<quality_name>/<segment_name>` | `stream_hls_segment` | Safe-joined HLS segment delivery |
| `/videos/quality/<quality_id>/stream/` | `stream_quality_video` | HTTP 206 range-streamed quality MP4 |
| `/videos/quality/<quality_id>/chunk/<chunk_number>/` | `stream_video_chunk` | Individual 10-second chunk stream |
| `/videos/like/<video_id>/` | `like_video` | Toggle/increment video likes |

---

## 📂 4. Key Files Breakdown

| File | Responsibility |
|---|---|
| [`models.py`](models.py) | `Video`, `VideoQuality`, `VideoChunk` with `common.validators` upload validation. |
| [`tasks.py`](tasks.py) | `@shared_task process_video(video_id)` calling `process_video_sync`. |
| [`views/core_views.py`](views/core_views.py) | Catalog, upload, detail, edit, delete, and likes views. |
| [`views/streaming_views.py`](views/streaming_views.py) | Access-hardened HLS master/variant/segment delivery, range streaming, and `_can_access_video`. |
| [`views/utils.py`](views/utils.py) | `extract_thumbnail()` (WebP via `EduMiCompressionService`) and `process_video_sync()`. |
| [`urls.py`](urls.py), [`admin.py`](admin.py), [`tests.py`](tests.py) | URL routing, Django Admin, and security/streaming tests. |

---

## 🧑‍💻 5. Developer Guide

- **Running Video Tests:**
  ```bash
  python manage.py test videos
  ```
- **Related Docs:** [`video_editing/README.md`](../video_editing/README.md) · [`common/README.md`](../common/README.md)
