[← Back to Main EduMi README](../README.md) · [Streaming Microservice](../streaming_service/README.md) · [Common Compression](../common/README.md)

# 🎥 Cameras Module (`cameras/`) — Smart Classroom RTSP, Mobile Cameras & Head Counting

> **Package Role:** Unified management for campus RTSP IP cameras and teacher smartphone studio cameras (IP Webcam, DroidCam, HTTP), teacher camera permissions, FFmpeg lecture recording, WebP thumbnails, crowd head-count analytics, and classroom video publishing.

---

## 📖 1. Beginner Overview: How Smart Classroom Cameras Work

EduMi connects physical classroom cameras and teacher phones without expensive proprietary NVRs:
1. **Unified Camera Registry (`Camera`):** Supports RTSP IP cameras (`rtsp`) and mobile phone cameras (`ip_webcam`, `droidcam`, `other`) in a single model (`/mobile-cameras/` redirects to `/cameras/`).
2. **Live Streaming via Isolated Microservice:** Rather than decoding RTSP inside the main Django ASGI loop, `cameras/` delegates live MJPEG streaming and head-counting to the dedicated Daphne ASGI microservice in [`streaming_service/`](../streaming_service/README.md) on port `8008`, authenticating requests with `CAMERA_SERVICE_SECRET`.
3. **Headless Recording Engine (`recording_engine.py`):** Captures camera audio/video via FFmpeg, auto-probing hardware encoders (`h264_nvenc`, `h264_qsv`, `h264_amf`) with fallback to `libx264`, and finalizes recordings via Celery (`process_recording_task`) with WebP thumbnails (`EduMiCompressionService`).
4. **Crowd Head Counting (`head_count_service.py`):** Runs periodic occupancy detection (`HeadCountSession`, `HeadCountLog`) using OpenCV HOG + Haar cascade fusion.

---

## 🗄️ 2. Database Models (6 Models)

| Model | Table | Key Fields & Purpose |
|---|---|---|
| **`Camera`** | `cameras_camera` | `name`, `camera_type` (`rtsp`/`ip_webcam`/`droidcam`/`other`), `ip_address`, `port`, `username`, `password`, `stream_path`, `livekit_room`, `is_live`, `live_teacher`, `is_active`. Generates URLs via `get_stream_url()`. |
| **`CameraPermission`** | `cameras_camerapermission` | Grants a teacher access to a camera (`camera`, `teacher`, `granted_by`, `show_to_students`). |
| **`CameraRecording`** | `cameras_camerarecording` | Captured lecture (`camera`, `classroom`, `teacher`, `title`, `video_file`, `thumbnail`, `duration`, `file_size`, `is_published`, `is_chunked`, `recording_status` [`recording`/`processing`/`completed`/`failed`], `edit_start_time`, `edit_end_time`, `views_count`, `likes_count`, `classrooms` M2M). |
| **`RecordingChunk`** | `cameras_recordingchunk` | Binary TS/chunk slices (`recording`, `sequence`, `data`, `duration`). |
| **`HeadCountSession`** | `cameras_headcountsession` | Timed occupancy tracking window (`camera_type`, `camera_id`, `classroom`, `started_by`, `status`, `capture_interval`, `total_captures`, `average_head_count`, `max_head_count`, `min_head_count`). |
| **`HeadCountLog`** | `cameras_headcountlog` | Individual occupancy snapshot (`camera_type`, `camera_id`, `classroom`, `head_count`, `confidence_score`, `timestamp`, `date`, `hour`, `snapshot`, `recorded_by`). |

---

## ⚡ 3. Background Tasks & WebSockets

- **Celery Task (`cameras/tasks.py`):** `process_recording_task(recording_id)` waits for FFmpeg file lock release, generates a `.webp` thumbnail via `CameraRecording.generate_thumbnail(time_sec=1.0)`, and marks `recording_status = 'completed'`.
- **WebSocket (`cameras/routing.py`, `cameras/consumers.py`):** `ws/audio/<camera_id>/` streams browser microphone audio during camera recording/broadcasting.

---

## 🌐 4. URL Endpoints (`cameras/urls/`, mounted under `/cameras/`)

| Sub-module | Key Routes |
|---|---|
| **`camera.py`** | `admin-dashboard/`, `add-camera/`, `edit-camera/<camera_id>/`, `delete-camera/<camera_id>/`, `camera-feed/<camera_id>/`, `test-camera/<camera_id>/`, `probe/` |
| **`streaming.py`** | `teacher-dashboard/`, `control-room/<camera_id>/`, `start-streaming/<camera_id>/`, `stop-streaming/<camera_id>/`, `update-zoom/<camera_id>/`, `start-recording/<camera_id>/`, `stop-recording/<camera_id>/`, `publish-recording/`, `mobile-mic/<camera_id>/`, `lectures/`, `watch-live/<camera_id>/`, `<camera_id>/feed/`, `clear-stream-cache/<camera_id>/` |
| **`video.py`** | `manage-recordings/`, `manage-recordings/analytics/`, `recordings-folder/`, `upload-video/`, `chunked-upload/`, `stream-video/<recording_id>/`, `recording-playlist/<recording_id>/`, `stream-chunk/<recording_id>/<sequence>/`, `watch-recording/<recording_id>/`, `edit-recording/<recording_id>/`, `apply-trim/<recording_id>/`, `toggle-publish/<recording_id>/`, `assign-classroom/<recording_id>/` |
| **`head_count.py`** | `head-count/`, `head-count/start/<camera_type>/<camera_id>/`, `head-count/stop/<camera_type>/<camera_id>/`, `head-count/logs/`, `head-count/sessions/`, `head-count/api/<camera_type>/<camera_id>/`, `head-count/report/`, `head-count/export/` |
| **`permissions.py`** | Teacher permission grant/revoke endpoints |

---

## 📂 5. Key Files Breakdown

| File | Responsibility |
|---|---|
| `models.py` | 6 ORM models + WebP thumbnail generation & `apply_trim()` FFmpeg helper. |
| `recording_engine.py` | Thread-safe `RecordingEngine` with hardware encoder probing (`h264_nvenc`/`qsv`/`amf`/`libx264`). |
| `head_count_service.py` | OpenCV head counting & occupancy estimation logic. |
| `ffmpeg_helpers.py` | Resolves `FFMPEG_BINARY` / `FFPROBE_BINARY`. |
| `tasks.py`, `consumers.py`, `routing.py` | Celery recording post-processor & audio WebSocket consumer. |
| `views/` (`camera_views.py`, `streaming_views.py`, `video_views.py`, `head_count_views.py`, `permissions_views.py`, `utils.py`) | UI & API handlers plus proxy helpers calling port `8008`. |

---

## 🧑‍💻 6. Developer Guide

- **Running Camera Tests:**
  ```bash
  python manage.py test cameras
  ```
- **Troubleshooting Streams:** Ensure `streaming_service/serve.py` is running on port `8008` and `CAMERA_SERVICE_SECRET` matches between Django and the microservice (they share `edumi_core.settings`).
- **Related Docs:** [`streaming_service/README.md`](../streaming_service/README.md) · [`common/README.md`](../common/README.md)
