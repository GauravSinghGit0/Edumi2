[← Back to Main EduMi README](../README.md) · [System Architecture Blueprint](../docs/SYSTEM_ARCHITECTURE.md) · [Developer Guide](../docs/DEVELOPER_GUIDE.md)

# ⚙️ Edumi Core (`edumi_core/`) — Root Configuration, ASGI Routing & Middleware

> **Package Role:** Central Django 4.2.9 LTS configuration root, ASGI/WSGI entry points, Celery & Beat orchestration, custom resilience/telemetry middleware, and root URL dispatcher.

---

## 📖 1. Beginner Overview: What Does `edumi_core/` Do?

Whenever **any** HTTP request, WebSocket connection, or Celery background job enters EduMi, it starts inside `edumi_core/`:
1. **Configuration (`settings.py`):** Loads `.env`, configures PostgreSQL with automatic SQLite3 failover, sets up Redis caching/Channels/Celery, registers all 11 custom Django apps, detects host LAN IP addresses for `ALLOWED_HOSTS`/`CSRF_TRUSTED_ORIGINS`, and locates `FFmpeg` / `FFprobe`.
2. **Protocol Routing (`asgi.py`):** Uses Daphne + Django Channels `ProtocolTypeRouter` to split incoming traffic:
   - **HTTP / HTTPS** → Django ASGI application (`django_asgi_app`).
   - **WebSockets (`ws://` / `wss://`)** → `AuthMiddlewareStack` → LiveKit SFU proxy (`/livekit-proxy/`) + app WebSocket consumers (`meetings`, `attendance`, `accounts`, `cameras`).
3. **URL Dispatch (`urls.py`):** Routes web requests to each app, exposes `/health/`, proxies `/livekit-proxy/` HTTP validation and `/cameras/<id>/feed/`, and serves `/media/` and `/static/` safely via `common/media_views.py`.
4. **Resilience & Telemetry (`middleware.py`):** Protects against SQLite lock crashes and stale session errors (`DatabaseErrorMiddleware`), and logs performance, security attacks, crashes, and audit trails (`SystemPerformanceLoggingMiddleware`).
5. **Background Jobs (`celery.py`):** Initializes Celery 5.3 with Redis and schedules the 5-minute `monitoring.celery_health.check_worker_health` Beat check.

---

## 🏗️ 2. Request & Protocol Architecture

```mermaid
flowchart TD
    Req["Incoming Request (Nginx :443 / Daphne :8002)"] --> Router{"asgi.py: ProtocolTypeRouter"}
    Router -->|"http"| ASGI["Django ASGI Handler"]
    Router -->|"websocket"| WS["AuthMiddlewareStack -> URLRouter"]

    WS --> LK["/livekit-proxy/* -> LiveKitProxyConsumer"]
    WS --> AppWS["/ws/meeting/, /ws/attendance/, /ws/face-tracking/, /ws/notifications/, /ws/audio/"]

    ASGI --> MW1["SecurityMiddleware + WhiteNoiseMiddleware"]
    MW1 --> MW2["DatabaseErrorMiddleware (SQLite lock 503 + SessionInterrupted recovery)"]
    MW2 --> MW3["SessionMiddleware (common.sessions.SessionStore)"]
    MW3 --> MW4["AuthenticationMiddleware + CentralizedIdentityMiddleware"]
    MW4 --> MW5["SystemPerformanceLoggingMiddleware (Attack + Latency + Crash Forensics)"]
    MW5 --> URLs["edumi_core/urls.py -> App Views"]
```

---

## ⚙️ 3. Core Subsystems Explained

### 3.1 Dual-Database Auto-Fallback (`settings.py`)
EduMi never crashes on startup if PostgreSQL is offline during local development or maintenance:
1. Reads `DATABASE_URL` from `.env`.
2. Runs `_is_tcp_reachable(url, 5432, timeout=1.0)` and (for local hosts) tests `psycopg2.connect(..., connect_timeout=2)`.
3. If reachable → connects to **PostgreSQL 15+** with `conn_max_age=60` and `conn_health_checks=True`.
4. If unreachable → emits a `RuntimeWarning` and binds **SQLite3** at `database/db.sqlite3` (`timeout=60`, `check_same_thread=False`).

### 3.2 Dynamic Channel Layers & Caching (`settings.py`)
- **Channel Layers (`CHANNEL_LAYERS`):** Uses `channels_redis.core.RedisChannelLayer` on Linux/Production (or when `FORCE_REDIS_CHANNELS=True`), and `channels.layers.InMemoryChannelLayer` on Windows local dev.
- **Caching (`CACHES`):** Probes Redis port `6379` (`timeout=0.5s`); if reachable (and not running tests), uses `django_redis.cache.RedisCache` (`KEY_PREFIX='edumi'`, `IGNORE_EXCEPTIONS=True`), otherwise falls back to `LocMemCache`.
- **Sessions (`SESSION_ENGINE`):** Uses `common.sessions` (`cached_db` wrapper) for fast reads and DB persistence with automatic recovery on race conditions.

### 3.3 Auto-LAN IP Detection & Trusted Origins
At boot, `settings.py` inspects the host's active network interfaces via `socket.gethostbyname_ex()` and a UDP socket probe, automatically appending local LAN IPs (e.g., `192.168.x.x`) and hostnames to `ALLOWED_HOSTS` and `CSRF_TRUSTED_ORIGINS` (`http(s)://<ip>:8002` and `http(s)://<ip>`).

### 3.4 Custom Middleware Stack (`middleware.py`)
1. **`DatabaseErrorMiddleware`:**
   - Catches `SessionInterrupted` exceptions, deletes the stale session cookie, and redirects cleanly back to `request.path`.
   - Traps `OperationalError: database is locked` and returns HTTP `503` (JSON `{error, retry: true}` for AJAX or `error.html` for browsers).
2. **`SystemPerformanceLoggingMiddleware`:**
   - Attaches a unique `X-Request-ID` UUID to every request.
   - Runs `detect_attack_signatures()` (SQLi, XSS, path traversal, scanner signatures) and writes alerts to `logs/<YYYY-MM-DD>/security_audit.log`.
   - Logs request metrics, resident memory (`psutil`), and errors to `access.log`, `performance.log`, `activity_audit.jsonl`, and `crash_reports.log`.

### 3.5 Feature Flags (`feature_flags.py`)
`FeatureFlags` controls gradual rollout of architectural capabilities (configured via `FEATURE_*` settings):
- `USE_NEW_ACADEMICS_APP` (`FEATURE_USE_NEW_ACADEMICS_APP`, default `False`)
- `USE_NEW_LIBRARY_APP` (`FEATURE_USE_NEW_LIBRARY_APP`, default `False`)
- `USE_ASYNC_FACE_TRACKING` (`FEATURE_USE_ASYNC_FACE_TRACKING`, default `False` — offloads live face-tracking frames to Redis stream `attendance/face_worker.py`)
- `USE_PGVECTOR_RAG` (`FEATURE_USE_PGVECTOR_RAG`, default `False`)

### 3.6 Static Bundles & Django Compressor
- Uses `WhiteNoiseMiddleware` + `whitenoise.storage.CompressedStaticFilesStorage` (`WHITENOISE_MANIFEST_STRICT = False`).
- Uses `django-compressor` (`rcssmin`, `rjsmin`) to compile role-isolated bundles (`common.bundle`, `admin.bundle`, `teacher.bundle`, `student.bundle`).
- On Windows, `settings.py` auto-discovers WinGet FFmpeg installs or falls back to `shutil.which('ffmpeg')` / `FFMPEG_BINARY`.

### 3.7 Celery & Periodic Beat Schedule (`celery.py`)
- Auto-discovers `@shared_task` tasks across all `INSTALLED_APPS`.
- Enforces `CELERY_TASK_TIME_LIMIT = 1800s` (30 min hard), `CELERY_TASK_SOFT_TIME_LIMIT = 1500s` (25 min soft), and `CELERY_WORKER_MAX_TASKS_PER_CHILD = 100`.
- Configures Beat schedule:
  - `'check-worker-health'` → `monitoring.celery_health.check_worker_health` every **5 minutes** (`crontab(minute='*/5')`).

---

## 🌐 4. Root URL & WebSocket Endpoints

### Root HTTP Routes (`edumi_core/urls.py`)
| Path Prefix | Target | Purpose |
|---|---|---|
| `/health/` | `health_check` | Returns `{status, db, version}` (HTTP 200 or 503) |
| `/admin/` | `django.contrib.admin` | Built-in Django Admin (`admin/logout/` overrides next page) |
| `/livekit-proxy/...` | `livekit_http_proxy` | HTTP proxy for LiveKit when running without Nginx |
| `/cameras/<id>/feed/` | `camera_feed_proxy` | Direct MJPEG camera stream proxy to port `8008` |
| `/cameras/` | `cameras.urls` | Smart classroom cameras & recordings |
| `/mobile-cameras/` | `RedirectView` → `/cameras/` | Backward-compatible redirect |
| `/meetings/` | `meetings.urls` | Virtual classrooms, LiveKit sessions, library & RAG |
| `/attendance/` | `attendance.urls` | Facial registration, verification, schedules & reports |
| `/videos/` | `videos.urls` | Lecture catalog & HLS/range streaming |
| `/video-editing/` | `video_editing.urls` | Non-destructive in-browser NLE video studio |
| `/assignments/` | `assignments.urls` | Coursework assignments & `/assignments/quizzes/` |
| `/rag/` | `RedirectView` → `rag_workspace` | Shortcut to `/meetings/library/rag/` |
| `/` (root) | `accounts.urls` & `common.urls` | Auth, dashboards, custom `/admin/*`, messaging, telemetry API |
| `/media/<path>` | `protected_media_serve` | Role-gated & HTTP 206 Range media gateway |
| `/static/<path>` | `safe_static_serve` | Traversal-hardened static asset fallback |

### WebSocket Routes (`edumi_core/asgi.py`)
- `ws(s)://<host>/livekit-proxy/...` → `meetings.livekit_ws_proxy.LiveKitProxyConsumer`
- `ws(s)://<host>/ws/meeting/<meeting_code>/` → `meetings.consumers`
- `ws(s)://<host>/ws/attendance/<meeting_code>/` → `attendance.consumers`
- `ws(s)://<host>/ws/face-tracking/<meeting_code>/` → `attendance.face_tracking_consumer`
- `ws(s)://<host>/ws/notifications/` → `accounts.consumers`
- `ws(s)://<host>/ws/audio/<camera_id>/` → `cameras.consumers`

---

## 📂 5. File Breakdown

| File | Responsibility |
|---|---|
| [`settings.py`](settings.py) | Master configuration: `.env` parsing, security headers, `INSTALLED_APPS`, dual-DB, Redis, Channels, Celery, logging, LiveKit, FFmpeg, RAG AI keys. |
| [`asgi.py`](asgi.py) | Daphne ASGI entrypoint combining HTTP Django app + Channels WebSocket `URLRouter`. |
| [`wsgi.py`](wsgi.py) | Standard WSGI entrypoint for synchronous tools/compatibility. |
| [`celery.py`](celery.py) | Celery app instance, task autodiscovery, and Beat schedule (`check_worker_health`). |
| [`urls.py`](urls.py) | Master URL table, `/health/` check, custom 404/500 handlers (`accounts.views.error_404` / `error_500`), media/static gateways. |
| [`middleware.py`](middleware.py) | `DatabaseErrorMiddleware` and `SystemPerformanceLoggingMiddleware`. |
| [`feature_flags.py`](feature_flags.py) | `FeatureFlags` helper class for phased rollouts. |

---

## 🧑‍💻 6. Developer Guide: Working Safely in `edumi_core/`

- **Adding a New App:** Register it in `INSTALLED_APPS` in `settings.py`, include its URLs in `urls.py`, and (if it has WebSockets) append its `websocket_urlpatterns` in `asgi.py`.
- **Running Locally Without Nginx:** Use `.\start_app.ps1` (Windows) or `python scripts/run_ssl_server.py` (with `USE_SSL=True`) to launch Daphne with HTTPS/WSS on port `8002`.
- **Debugging Logs:** All runtime logs are written automatically to `logs/<YYYY-MM-DD>/` (`access.log`, `system_errors.log`, `performance.log`, `security_audit.log`, `activity_audit.jsonl`, `crash_reports.log`, `meetings_quiz.log`, `user_interactions.log`).
- **Related Docs:** [`common/README.md`](../common/README.md) · [`accounts/README.md`](../accounts/README.md) · [`monitoring/README.md`](../monitoring/README.md)
