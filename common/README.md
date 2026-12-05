[← Back to Main EduMi README](../README.md) · [System Architecture Blueprint](../docs/SYSTEM_ARCHITECTURE.md) · [Accounts & Admin](README.md)

# 🛠️ Common Module (`common/`) — Shared Governance, Compression, Security & Telemetry

> **Package Role:** Cross-cutting enterprise infrastructure shared by every EduMi module: centralized multimedia compression (`EduMiCompressionService`), granular 7-flag RBAC (`AdminRole`), immutable audit trails, dynamic settings, announcements, microservice health probing, protected media range streaming, magic-byte upload validators, Fernet field encryption, and resilient sessions.

---

## 📖 1. Beginner Overview: Why `common/` Exists

Rather than duplicating FFmpeg subprocess calls, file upload security checks, encryption code, or audit models inside 10 different apps, EduMi centralizes all shared infrastructure in `common/`:
- **One Compression API:** `EduMiCompressionService` handles WebP images/thumbnails, H.265 lecture archives, 360p ultrafast editor proxies, filmstrip sprites, dual exports, WebRTC simulcast config, and GOP-chunked parallel transcoding.
- **One Governance Schema:** `AdminRole`, `AdminAuditTrail`, `SiteSetting`, `Announcement`, and `UserActivityLog` power the entire Admin Control Center.
- **One Security Gate:** `validators.py` inspects binary file signatures (magic bytes), `encryption.py` encrypts text columns with Fernet (`ENC:`), and `media_views.py` enforces role-based access + 1 MB bounded HTTP 206 streaming.
- **One Observability Hub:** `system_health.py` probes LiveKit, Redis, Celery, Camera Gateway, Ollama, DB, and disk storage, while `telemetry.py` writes daily rotated logs and ingests client UI telemetry.

---

## 🗄️ 2. Database Models (5 Models)

| Model | Table | Purpose & Key Fields |
|---|---|---|
| **`AdminRole`** | `common_adminrole` | Granular 7-flag RBAC role (`name`, `description`, `is_system_role`, `manage_users`, `manage_courses`, `manage_sessions`, `view_audit`, `manage_settings`, `manage_cameras`, `export_data`). Includes `seed_default_roles()` for *Super Admin*, *Academic Admin*, *Attendance Auditor*, *IT Admin*. |
| **`AdminAuditTrail`** | `common_adminaudittrail` | Immutable append-only compliance log (`timestamp`, `admin_user`, `action_type`, `target_type`, `target_id`, `target_label`, `ip_address`, `user_agent`, `changes_json`). Captures before/after JSON diffs for visual inspection. |
| **`Announcement`** | `common_announcement` | Campus or cohort broadcasts (`title`, `body`, `audience`, `target_id`, `target_label`, `created_by`, `scheduled_at`, `is_sent`, `sent_at`, `recipient_count`) with soft-delete support (`is_deleted`, `deleted_at`). |
| **`SiteSetting`** | `common_sitesetting` | Dynamic platform settings (`key`, `value`, `section` [institution/academic/attendance/security/email], `description`, `updated_at`, `updated_by`) cached in Redis/LocMem. |
| **`UserActivityLog`** | `common_useractivitylog` | Telemetry & activity event log (`user`, `username`, `user_role`, `session_key`, `ip_address`, `device_type`, `browser`, `os`, `event_type`, `event_name`, `page_url`, `target_element`, `metadata`). |

---

## 🎞️ 3. Unified Multimedia Compression Engine (`compression_service.py`)

Import anywhere via:
```python
from common.compression_service import EduMiCompressionService
```

| Domain | Method | Codec & Parameters | Impact |
|---|---|---|---|
| **M1: UI Images & Thumbnails** | `compress_image_to_webp()` / `generate_video_thumbnail_webp()` | WebP (`quality=80`, `method=4`, Lanczos downscale) | **30–40% smaller** than JPEG, `<200ms` extraction |
| **M2: Classroom & Lecture Archival** | `compress_cctv_storage()` / `compress_lecture_storage()` | `libx265` (`-crf 28`, `-preset fast`, `-tag:v hvc1`, AAC `64k`) | **45–52% disk reduction** vs H.264 |
| **M3: Video Editor Proxies** | `generate_editor_proxy()` / `generate_hls_proxy_stream()` | H.264 `360p`, `ultrafast`, `crf=30` (MP4) / `crf=28` (HLS 6s segments), `-threads 2` | **<10s generation**, **95 ms** seek latency |
| **M3+: Timeline Filmstrip** | `generate_filmstrip_thumbnails()` | Parallel keyframe seeking (`-ss` before `-i`), WebP `160px` wide | **<1.2s** for 24 WebP scrubbing frames |
| **M4: Dual Export** | `export_dual_final()` | Dual H.264 (`+faststart`) + H.265 archival | Instant web playback + 44.6% archive savings |
| **M5: Rural Live WebRTC** | `get_livekit_simulcast_config()` | 3-Layer SVC Simulcast (`180p` @ 250k, `360p` @ 400k, `720p` @ 1200k) | **0.0% video freeze** on `<400 kbps` networks |
| **Core: Parallel Transcoder** | `chunked_transcode_video()` | 3-Phase: FFprobe GOP keyframe slice (`-c copy`) → `ThreadPoolExecutor` → FFmpeg concat demuxer | **2.5x–4.5x speedup**, **62.4% less RAM** |

---

## 🏥 4. Microservice Health Telemetry (`system_health.py`)

Powers `/admin/system-health/` and `/admin/api/system-health/` with **strict 5.0-second socket timeouts** and **15-second caching** (`CACHE_KEY_SYSTEM_HEALTH = 'edumi:system_health:v1'`):
- `check_livekit()` — TCP probe on `LIVEKIT_INTERNAL_HTTP_URL` (`:7880`) + active `Meeting(status='live')` count.
- `check_django_daphne()` — ASGI/channel layer status.
- `check_redis()` — Ping latency and memory usage.
- `check_celery()` — Active worker inspection and queue status.
- `check_database()` — Engine check (`postgresql` vs `sqlite3`) and query latency.
- `check_camera_gateway()` — Probes `CAMERA_SERVICE_URL` (`:8008`).
- `check_storage()` — Disk capacity and media breakdown (recordings, uploads, biometric assets).

---

## 🔐 5. Security, Media Streaming & Session Resilience

### 5.1 Magic-Byte Upload Validators (`validators.py`)
Inspects the first 512 bytes of uploaded files (`read_file_header()`) before saving to disk:
- **Blocks executables & scripts everywhere:** `DANGEROUS_EXTENSIONS` (`.exe`, `.bat`, `.sh`, `.php`, `.ps1`, `.py` in non-code contexts, `.dll`, `.so`) and `DANGEROUS_MAGIC_SIGNATURES` (`MZ`, `\x7fELF`, Mach-O headers).
- **Validators provided:** `validate_video_file` (`MAX_VIDEO_SIZE = 500 MB`), `validate_image_file` (`50 MB`), `validate_audio_file` (`50 MB`), `validate_assignment_file` (`100 MB`), `validate_assignment_submission_file` (`50 MB`), plus `sanitize_filename()`.

### 5.2 Protected Media & Range Streaming (`media_views.py`)
Serves `/media/<path>` and `/static/<path>` via `protected_media_serve` and `safe_static_serve`:
- **Path Traversal Prevention:** Uses Django `safe_join()` and regex `(?!.*\.\.)[^\s\\]+`.
- **Memory-Bounded HTTP 206 Partial Content:** `file_iterator(..., chunk_size=1048576)` streams videos in **1 MB chunks**, never loading large MP4s into ASGI memory.
- **Role-Gated Folders (`is_media_access_permitted`):**
  - Public UI prefixes (`avatars/`, `thumbnails/`, `icons/`, `covers/`, `profile_pictures/`, `proxies/`, `filmstrip/`) → accessible.
  - `face_photos/` & `face_profiles/` → strictly student owner or Admin/Staff.
  - `assignments/submissions/` → submitter, course teacher, or Admin.
  - `recordings/` & `chat_files/` → authenticated users only.

### 5.3 Field-Level Cryptography (`encryption.py`)
- `EncryptedTextField` (used on `accounts.Message.content` and `meetings.MeetingChat.message`) transparently encrypts plain text using **Fernet (`AES-128-CBC` + `HMAC-SHA256`)** prefixed with `ENC:`.
- Uses `MESSAGE_ENCRYPTION_KEY` (if set) or derives a deterministic 256-bit key from `SECRET_KEY`, with fallback key rotation support via `LEGACY_SECRET_KEYS` and graceful `[Encrypted Message]` sanitization if ciphertext is unreadable.

### 5.4 Resilient Sessions (`sessions.py`) & Telemetry (`telemetry.py`)
- `common.sessions.SessionStore` extends `django.contrib.sessions.backends.cached_db.SessionStore` to recover automatically from `UpdateError`/`CreateError` cache-vs-DB race conditions.
- `common/telemetry.py` provides `DatedFolderRotatingFileHandler` (auto-creating `logs/<YYYY-MM-DD>/` daily folders), `detect_attack_signatures()`, and `POST /api/telemetry/events/` (`common/urls.py`).

---

## 📂 6. Complete File Breakdown

| File | Responsibility |
|---|---|
| [`models.py`](models.py) | `UserActivityLog`, `AdminAuditTrail`, `Announcement`, `SiteSetting`, `AdminRole`, `TimeStampedModel`, `SoftDeleteMixin`. |
| [`compression_service.py`](compression_service.py) | `EduMiCompressionService` (M1–M5 codecs, filmstrips, GOP parallel transcoder). |
| [`system_health.py`](system_health.py) | Non-blocking infrastructure probes with 5s timeout & 15s cache. |
| [`media_views.py`](media_views.py) | Protected `/media/` & `/static/` views with ownership ACL & 1 MB HTTP 206 range streaming. |
| [`validators.py`](validators.py) | Binary magic-byte header validators and filename sanitizer. |
| [`encryption.py`](encryption.py) | `EncryptedTextField` and `encrypt_message_content` / `decrypt_message_content`. |
| [`sessions.py`](sessions.py) | Resilient `cached_db` `SessionStore`. |
| [`telemetry.py`](telemetry.py) & [`telemetry_cache.py`](telemetry_cache.py) | Daily dated log rotation, attack signature detection, crash forensics, cached telemetry helpers. |
| [`announcement_service.py`](announcement_service.py) | Dispatches `Announcement` broadcasts to `accounts.Notification` and Channels WebSockets. |
| [`activity.py`](activity.py) & [`views.py`](views.py) | Client telemetry ingestion endpoint (`POST /api/telemetry/events/`). |
| [`utils.py`](utils.py) & [`test_base.py`](test_base.py) | Shared helpers (`get_client_ip`, `is_ajax_request`) and base test harness. |
| [`templatetags/common_tags.py`](templatetags/common_tags.py) | Template filters for durations, byte sizes, role badges, and RBAC checks. |
| [`urls.py`](urls.py) | Routes `/api/telemetry/events/`. |

---

## 🧑‍💻 7. Developer Guide

- **Adding a new uploaded file type:** Always attach a validator from `common/validators.py` to your `FileField` rather than relying on extensions alone.
- **Compressing media:** Call `EduMiCompressionService` methods instead of shelling out to `ffmpeg` directly—this guarantees consistent binary discovery (`get_ffmpeg_binary()`), thread caps, and Windows low-priority flags.
- **Logging an admin mutation:** Create an `AdminAuditTrail` entry with `changes_json={'field': {'old': ..., 'new': ...}}` so it renders in the Admin Security Audit diff drawer.
- **Related Docs:** [`edumi_core/README.md`](../edumi_core/README.md) · [`accounts/README.md`](../accounts/README.md) · [`monitoring/README.md`](../monitoring/README.md)
