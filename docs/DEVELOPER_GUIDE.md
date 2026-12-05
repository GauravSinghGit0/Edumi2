[← Back to Main EduMi README](../README.md) · [System Architecture Blueprint](SYSTEM_ARCHITECTURE.md) · [Full Software Report](EDUMI_FULL_SOFTWARE_REPORT.md)

# 🧑‍💻 EduMi New Developer Onboarding & Continuation Guide

> **Audience:** Beginners, new contributors, and engineers continuing development on **EduMi (`d:\Edumi2`)**.  
> **Goal:** Explain how every piece of the codebase fits together in plain English so you can read, debug, modify, and extend the software with confidence.

---

## 1. Mental Model: How EduMi Works at Runtime

EduMi is a **modular Django 4.2.9 LTS ASGI application** paired with three background/edge services. When running locally (via `.\start_app.ps1`) or in production (via `deploy.sh` or `docker-compose.yml`), four core runtimes cooperate:

1. **Daphne ASGI Web Server (`edumi_core/asgi.py`):**
   - Handles all HTTP web pages, REST/AJAX endpoints, and Django Channels WebSockets (`/ws/*` and `/livekit-proxy/*`).
   - Port `8002` in Windows dev; load-balanced pool `8002–8007` behind Nginx in Linux production.
2. **LiveKit WebRTC SFU (`livekit-bin/`, `config/livekit.yaml`):**
   - Handles live video, audio, and screen-sharing packets for virtual classrooms (`:7880` signaling, `:7881` TCP, `:7882` UDP).
3. **Daphne Camera Gateway (`streaming_service/serve.py` on `:8008`):**
   - Separate Python/Daphne process sharing `edumi_core.settings` and the DB, dedicated to OpenCV RTSP/mobile video capture, cached MJPEG feeds, and crowd head-counting so heavy CV work never blocks web users.
4. **Celery Worker & Beat Scheduler (`edumi_core/celery.py` + Redis `:6379`):**
   - Runs slow/heavy tasks in the background: video proxy generation, FFmpeg timeline export, camera recording thumbnails, RAG document chunking/embedding, bulk CSV user imports, async emails, and 5-minute health probes (`monitoring/celery_health.py`).

---

## 2. How the Codebase Is Organized

### Core & Governance
- **[`edumi_core/`](../edumi_core/README.md):** Settings (`settings.py`), ASGI routing (`asgi.py`), root URLs (`urls.py`), Celery (`celery.py`), resilience/telemetry middleware (`middleware.py`), feature flags (`feature_flags.py`).
- **[`common/`](../common/README.md):** Shared services used across all apps: `EduMiCompressionService`, `AdminRole` (7-flag RBAC), `AdminAuditTrail`, `SiteSetting`, `Announcement`, `system_health.py`, `validators.py` (magic-byte checks), `encryption.py` (`EncryptedTextField`), `media_views.py` (1 MB range streaming + ACL), `sessions.py`, `telemetry.py`.
- **[`accounts/`](../accounts/README.md):** Users, `UserProfile` (with in-memory WebP avatar compression), OTP verification, IP rate limiting (`ratelimit.py`), Admin Portal (`/admin/dashboard/`, `/admin/users/`, `/admin/reports/`, `/admin/settings/`, `/admin/roles/`, `/admin/system-health/`), messaging, and notifications.
- **[`monitoring/`](../monitoring/README.md):** Periodic Celery Beat check (`check_worker_health`) alerting via email/Slack if workers go down.

### Academics & AI
- **[`academics/`](../academics/README.md):** Holds `Classroom` and `ClassroomMembership` (using `db_table = 'meetings_*'` for zero-downtime compatibility).
- **[`course_materials/`](../course_materials/README.md):** `app_label = 'library'` — holds `MaterialUnit`, `StudyMaterial`, `MaterialChunk`, and `MaterialBookmark`.
- **[`meetings/`](../meetings/README.md):** Live classrooms, LiveKit JWT & WS/HTTP proxies, host controls, encrypted chat, summaries, plus classroom & library UI views (`meetings/views/classroom_views.py`, `material_views.py`).
- **[`assignments/`](../assignments/README.md):** Assignments, file/link submissions, timed & live-meeting quizzes, and tab-switch anti-cheating tracking.
- **[`rag_assistant/`](../rag_assistant/README.md):** `app_label = 'rag_workspace'` — hybrid Gemini + Ollama RAG AI study assistant mounted at `/meetings/library/rag/` (`/rag/` redirects here).

### Biometrics, Cameras & Video Pipelines
- **[`attendance/`](../attendance/README.md):** YuNet + SFace 128-D face registration & verification, liveness checks, Fernet encryption, class schedules, and landmark engagement telemetry.
- **[`cameras/`](../cameras/README.md):** Unified RTSP + smartphone cameras, recording engine (`recording_engine.py`), head-count sessions/logs, and Unified Media Library.
- **[`streaming_service/`](../streaming_service/README.md):** Isolated Daphne ASGI camera gateway (`:8008`) with HMAC/session auth.
- **[`video_editing/`](../video_editing/README.md):** Non-destructive multi-track timeline NLE (`VideoProject`, `ProjectAsset`, `EditOperation`), modular `views/` and `static/js/video_editing/modules/`, `timeline_compiler.py`.
- **[`videos/`](../videos/README.md):** On-demand lecture catalog, multi-quality transcoding, and access-hardened HLS + range streaming.

---

## 3. Tracing a Request End-to-End (Beginner Walkthrough)

When a user opens `https://localhost:8002/admin/users/`:
1. **ASGI Entry:** Daphne calls `edumi_core/asgi.py` → HTTP handler.
2. **Middleware Chain (`edumi_core/settings.py`):**
   - `SecurityMiddleware` & `WhiteNoiseMiddleware`
   - `DatabaseErrorMiddleware` (catches SQLite locks / `SessionInterrupted`)
   - `SessionMiddleware` (uses `common.sessions.SessionStore`)
   - `AuthenticationMiddleware` & `CentralizedIdentityMiddleware` (hydrates `request.user` & identity context)
   - `SystemPerformanceLoggingMiddleware` (assigns `X-Request-ID`, scans for SQLi/XSS/path traversal, logs latency/memory to `logs/<YYYY-MM-DD>/`)
3. **URL Resolution:** `edumi_core/urls.py` → `accounts/urls/__init__.py` → `accounts/urls/admin_urls.py` → `accounts.views.admin_views.user_management`.
4. **RBAC Check:** `@admin_permission_required('manage_users')` in `accounts/permissions.py` inspects `request.user.userprofile.admin_role` flags.
5. **Template & Bundles:** Renders `templates/accounts/admin/user_management.html` extending `templates/layouts/admin_base.html`, loading compressed role bundles via Django Compressor and Hotwired Turbo 8.

---

## 4. Common Developer Tasks (How to Continue Work)

### 4.1 First-Time Local Setup & Demo Data
```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
# Generate FACE_ENCRYPTION_KEY and paste into .env:
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
python manage.py migrate
python manage.py seed_demo_data --clean-test-users
.\start_app.ps1
```
Demo login credentials seeded by `seed_demo_data`: password `Demo@1234` for `rajesh.sharma` (Super Admin), `priya.patel` (Academic Admin), `vikram.singh` (IT Admin), plus 8 teachers and 60 students.

### 4.2 Adding a New Feature / Page
1. **Models:** Add or update models in `<app>/models.py`. If referencing a classroom, use `ForeignKey('academics.Classroom', ...)`; if referencing study materials, use `'library.StudyMaterial'`.
2. **Migrations:** Always run:
   ```bash
   python manage.py makemigrations <app_name>
   python manage.py migrate
   ```
3. **File Uploads:** Attach validators from `common/validators.py` (`validate_image_file`, `validate_video_file`, `validate_assignment_file`, etc.)—never accept raw uploads without magic-byte inspection.
4. **Permissions:**
   - For admin endpoints, decorate views with `@admin_permission_required('<flag>')` from `accounts/permissions.py`.
   - For media endpoints, verify ownership/enrollment (see `common/media_views.py` and `videos/views/streaming_views.py`).
5. **Templates & Static Assets:**
   - Templates live under `templates/<app>/` and reusable components under `templates/components/` (including `templates/components/admin/breadcrumbs.html`).
   - CSS/JS bundles live in `static/css/` and `static/js/` (with role bundles `common.bundle`, `admin.bundle`, `teacher.bundle`, `student.bundle`).
   - After editing bundled CSS/JS, rebuild static compression:
     ```bash
     python manage.py collectstatic --noinput
     python manage.py compress --force
     ```

### 4.3 Adding a Background Task (Celery)
1. Define `@shared_task` inside `<app>/tasks.py`.
2. Celery auto-discovers tasks from every app in `INSTALLED_APPS`.
3. For tasks that must still work even if Redis/Celery isn't running locally in dev, follow the `dispatch_async()` pattern in `video_editing/tasks.py` (uses `.delay()` with daemon-thread fallback).

### 4.4 Adding a WebSocket Consumer
1. Create a `AsyncWebsocketConsumer` (or `AsyncJsonWebsocketConsumer`) in `<app>/consumers.py`.
2. Export `websocket_urlpatterns` in `<app>/routing.py`.
3. Register it in `edumi_core/asgi.py` inside `websocket_urlpatterns`.

---

## 5. Debugging & Testing Checklist

### Reading Daily Logs (`logs/<YYYY-MM-DD>/`)
- `system_errors.log` — Python tracebacks and Django 500 errors
- `crash_reports.log` — Full forensic dumps with request IDs and context
- `security_audit.log` — Detected attack signatures and auth anomalies
- `access.log` & `performance.log` — Request timings, statuses, and memory usage
- `livekit.*.log`, `streaming_service.*.log`, `celery.*.log` — Background daemon stdout/stderr logs created by `start_app.ps1`

### Running Tests & Sanity Checks
```bash
# 1. Django static & configuration validation
python manage.py check

# 2. Full regression test suite (205 tests)
python manage.py test --verbosity=1

# 3. Single app test run (fast iteration)
python manage.py test accounts
python manage.py test common
python manage.py test video_editing
```

### Useful Diagnostic Scripts (`scripts/`)
- `python scripts/test_smtp.py recipient@domain.com --verbose` — Verify SMTP OTP delivery
- `python scripts/generate_ssl_cert.py` — Regenerate local SAN SSL cert in `certs/`
- `.\scripts\allow_firewall.ps1` / `.\scripts\trust_ssl_cert.ps1` — Windows LAN firewall & cert trust
- `bash scripts/healthcheck.sh` / `bash scripts/update.sh` — Linux health probe & safe update helper
