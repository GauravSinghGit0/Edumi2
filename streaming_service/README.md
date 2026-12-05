[← Back to Main EduMi README](../README.md) · [Cameras Module](../cameras/README.md) · [System Architecture](../docs/SYSTEM_ARCHITECTURE.md)

# 🧠 Streaming Service (`streaming_service/`) — Isolated Daphne Camera & CV Gateway

> **Package Role:** Standalone **Daphne ASGI** microservice (default port `8008`) that isolates CPU-intensive OpenCV RTSP/mobile stream decoding, async MJPEG frame caching, digital zoom, and real-time head counting away from EduMi's core web event loop.

---

## 📖 1. Beginner Overview: Why Is `streaming_service/` Separate?

Decoding continuous RTSP H.264/H.265 video streams and running OpenCV computer vision (`cv2.VideoCapture`, HOG/Haar headcount) blocks CPU threads and holds long-lived multipart HTTP connections (`multipart/x-mixed-replace`).

By running `streaming_service/serve.py` as its own **Daphne ASGI** process on port `8008`:
1. The core Django web portal (`:8002–:8007`) stays fast and responsive for all students and teachers.
2. If a camera driver hangs or drops, the main LMS remains 100% unaffected.
3. Nginx (in production) or `cameras/views/streaming_views.py` (`camera_feed_proxy`) forwards stream requests directly to `http://127.0.0.1:8008`.

---

## ⚙️ 2. Architecture & Security

### Startup (`streaming_service/serve.py`)
- Uses `edumi_core.settings` (sharing DB/media config) while overriding `ROOT_URLCONF = 'camera_api.urls'` and `SECURE_SSL_REDIRECT = False`.
- Binds `0.0.0.0:${CAMERA_SERVICE_PORT:-8008}` using **Daphne** (`http_timeout=86400`, `websocket_timeout=86400`).
- Supports optional TLS if `CAMERA_SERVICE_SSL=true` and `certs/edumi.crt` + `certs/edumi.key` exist.

### Authentication (`camera_api/auth.py`)
Every route in `camera_api/urls.py` is wrapped with `@require_streaming_service_auth`, validating either an authenticated Django user session or the shared internal `CAMERA_SERVICE_SECRET` header/token.

### Performance & Stream Caching (`camera_api/views/streamer.py`)
- Enables OpenCL hardware acceleration (`cv2.ocl.setUseOpenCL(True)`) and TCP RTSP (`OPENCV_FFMPEG_CAPTURE_OPTIONS = 'rtsp_transport;tcp'`).
- **Cached Encoded JPEGs & Idle Auto-Stop:** `CameraStreamer` tracks `_active_viewers`, caches encoded frames per quality tier (`4k`, `2k`, `high`, `auto`, `med`, `low`), and automatically releases idle `VideoCapture` threads after `IDLE_STREAM_TIMEOUT_SECONDS = 15` seconds with zero viewers.

---

## 🌐 3. Internal API Endpoints (`camera_api/urls.py`)

| Endpoint | View | Purpose |
|---|---|---|
| `/cameras/` | `list_cameras` | List active registered cameras |
| `/cameras/<camera_id>/feed/` | `camera_feed` | Async MJPEG multipart video stream (supports quality & zoom) |
| `/cameras/<camera_id>/zoom/` | `update_camera_zoom` | Update pan/digital zoom coordinates |
| `/cameras/<camera_id>/test/` | `test_camera` | Verify RTSP reachability & frame capture |
| `/mobile-cameras/<mobile_camera_id>/feed/` | `mobile_camera_feed` | MJPEG stream for smartphone IP/DroidCam feeds |
| `/mobile-cameras/<mobile_camera_id>/test/` | `test_mobile_camera` | Test mobile camera HTTP stream |
| `/head-count/start/<camera_type>/<camera_id>/` | `start_head_count` | Start periodic OpenCV occupancy session |
| `/head-count/stop/<camera_type>/<camera_id>/` | `stop_head_count` | Stop occupancy session & finalize averages |
| `/head-count/active-sessions/` | `active_head_count_sessions` | List currently running headcount workers |

---

## 🚀 4. Running Standalone

```bash
# HTTP mode (default, used behind Nginx or Django proxy):
python streaming_service/serve.py

# Optional HTTPS mode (when certs/edumi.crt & certs/edumi.key exist):
CAMERA_SERVICE_SSL=true CAMERA_SERVICE_PORT=8008 python streaming_service/serve.py
```

---

## 📂 5. File Breakdown

| File | Responsibility |
|---|---|
| [`serve.py`](serve.py) | Daphne ASGI entrypoint binding port `8008` with optional SSL. |
| [`camera_api/urls.py`](camera_api/urls.py) | Protected URL routes for RTSP, mobile feeds, zoom, tests, and headcounts. |
| [`camera_api/auth.py`](camera_api/auth.py) | `require_streaming_service_auth` decorator verifying `CAMERA_SERVICE_SECRET` or user session. |
| [`camera_api/views/streamer.py`](camera_api/views/streamer.py) | `CameraStreamer` & manager with OpenCL, TCP RTSP, cached JPEGs, digital zoom, and 15s idle cleanup. |
| [`camera_api/views/mobile_streamer.py`](camera_api/views/mobile_streamer.py) | Smartphone HTTP/MJPEG stream ingestion worker. |
| [`camera_api/views/rtsp_views.py`](camera_api/views/rtsp_views.py) & [`mobile_views.py`](camera_api/views/mobile_views.py) | Async MJPEG generators and connection-test endpoints. |
| [`camera_api/views/headcount_views.py`](camera_api/views/headcount_views.py) | Microservice endpoints starting/stopping `HeadCountSession` loops. |
