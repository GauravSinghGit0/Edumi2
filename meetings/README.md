[← Back to Main EduMi README](../README.md) · [Academics Module](../academics/README.md) · [Attendance Biometrics](../attendance/README.md) · [LiveKit Binary](../livekit-bin/README.md)

# 🤝 Meetings Module (`meetings/`) — LiveKit WebRTC Virtual Classrooms

> **Package Role:** Real-time virtual classrooms, scheduling, LiveKit SFU token issuance & WebSocket/HTTP proxying, 3-layer SVC simulcast, host classroom moderation, Fernet-encrypted live chat, priority hand-raising, live meeting quizzes, and session summaries.

---

## 📖 1. Beginner Overview: How Live Classes Work in EduMi

`meetings/` connects Django's academic classrooms (`academics.Classroom`) to the self-hosted **LiveKit WebRTC Selective Forwarding Unit (SFU)**:
1. **Teacher Creates / Starts Session:** Creates a `Meeting` (linked to a `Classroom` or standalone `temporary` session) with a unique `meeting_code`.
2. **Pre-Join Biometric Check:** Students pass through `pre_join` (`/meetings/prep/<code/>`) and `verify_face_prejoin` (`/meetings/verify-prejoin/`) using `attendance`'s YuNet + SFace pipeline before entering.
3. **JWT Token & WebRTC Connection:** Django's `livekit_api_client.py` mints a signed LiveKit JWT token (`/meetings/token/<code/>`), and the browser connects via `/livekit-proxy/` (`LiveKitProxyConsumer` in `livekit_ws_proxy.py`) or Nginx directly to LiveKit `:7880` / `:7882`.
4. **Live Classroom Controls & Channels:** WebSocket `ws/meeting/<meeting_code>/` (`consumers.py`) synchronizes real-time encrypted chat, raised hands, live quizzes, and teacher global controls (mute all, lock cameras, disable screen-share, sleep/unfreeze, kick/ban).

---

## 🗄️ 2. Database Models (6 Models + Backward-Compat Aliases)

| Model | Table | Purpose & Key Fields |
|---|---|---|
| **`Meeting`** | `meetings_meeting` | Virtual session (`classroom` FK → `academics.Classroom`, `title`, `teacher`, `meeting_type` [`classroom`/`temporary`], `meeting_code`, `scheduled_time`, `duration_minutes`, `status` [`scheduled`/`live`/`ended`/`cancelled`], `sleep_status` [`active`/`sleeping`], `max_participants`, `allow_screen_share`, `allow_chat`, `record_meeting`, `global_mute`, `global_camera_off`, `global_screenshare_off`, `student_can_view_camera`, `student_can_view_screenshare`, `started_at`, `ended_at`, `is_extended`). |
| **`MeetingParticipant`** | `meetings_meetingparticipant` | Per-user session state (`meeting`, `user`, `joined_at`, `left_at`, `is_active`, `total_duration_seconds`, `audio_permitted`, `video_permitted`, `screenshare_permitted`). |
| **`MeetingAttendanceLog`** | `meetings_meetingattendancelog` | Granular `join` / `leave` event timestamps per participant. |
| **`MeetingChat`** | `meetings_meetingchat` | Persistent in-meeting chat using `common.encryption.EncryptedTextField` (`ENC:` Fernet encryption at rest). |
| **`MeetingSummary`** | `meetings_meetingsummary` | 1:1 session summary (`summary_text`, `key_points` JSON list, `generated_at`). |
| **`KickedParticipant`** | `meetings_kickedparticipant` | Temporary ban/ejection record (`meeting`, `user`, `kicked_at`, `banned_until`, `is_banned()`). |

> **Compatibility Aliases:** `meetings/models.py` also re-exports `Classroom`, `ClassroomMembership` (from `academics.models`) and `MaterialUnit`, `StudyMaterial`, `MaterialChunk`, `MaterialBookmark` (from `course_materials.models`).

---

## 📡 3. LiveKit SFU & 3-Layer SVC Simulcast

### Why SFU Instead of Mesh?
In peer-to-peer mesh WebRTC, every student must upload $O(N)$ video streams. With **LiveKit SFU**, each publisher sends **1 stream** ($O(1)$ upstream), and LiveKit selectively forwards packets to subscribers across:
- **Port `7880` (TCP):** HTTP API & WebSocket signaling (proxied via `/livekit-proxy/`).
- **Port `7881` (TCP):** WebRTC ICE/TCP fallback when UDP is blocked.
- **Port `7882` / `50000–50200` (UDP):** Ultra-low latency RTP/RTCP media streams.

### 3-Layer SVC Simulcast (`EduMiCompressionService.get_livekit_simulcast_config()`)
Configured in the meeting room (`static/js/meeting/livekit_room.js` & `video_quality_manager.js`):
- **Layer 1 (Low):** `320×180` @ 15 fps, `250 kbps` — rural 3G/4G & small gallery tiles.
- **Layer 2 (Medium):** `640×360` @ 24 fps, `400 kbps` — standard multi-student grid.
- **Layer 3 (High):** `1280×720` @ 30 fps, `1,200 kbps` — active speaker spotlight & screen sharing.

---

## ⚡ 4. Celery Tasks & WebSockets

### Celery Tasks (`meetings/tasks.py`)
| Task | Purpose |
|---|---|
| `generate_meeting_summary(meeting_id)` | Compiles `MeetingSummary` text and key points from decrypted `MeetingChat` logs |
| `process_study_material_rag(material_id)` | Extracts text, chunks `StudyMaterial`, and generates vector embeddings for `rag_assistant` |
| `check_expired_meetings_task()` | Automatically closes expired live meetings |

### WebSockets (`meetings/routing.py` & `edumi_core/asgi.py`)
- `ws/meeting/<meeting_code>/` → `meetings.consumers` (live chat, hand-raise queue, quiz broadcasts, host moderation events)
- `livekit-proxy/...` → `meetings.livekit_ws_proxy.LiveKitProxyConsumer` (bridges browser WebRTC signaling to internal `LIVEKIT_INTERNAL_URL` when running without Nginx)

---

## 🌐 5. URL Endpoints (`meetings/urls/`)

| Group | File | Key Routes (under `/meetings/`) |
|---|---|---|
| **Classrooms & Library** | `classroom_urls.py` | `classroom/create/`, `classroom/teacher/`, `classroom/student/`, `classroom/<id>/`, `classroom/join/`, `classroom/<id>/start-meeting/`, `classroom/<id>/materials/`, `library/`, `library/rag/` |
| **Meetings & Quizzes** | `meeting_urls.py` | `create/`, `teacher/`, `student/`, `join/<code>/`, `token/<code>/`, `prep/<code>/`, `verify-prejoin/`, `end/<id>/`, `continue/<id>/`, `leave/<id>/`, `attendance/<code>/`, `engagement-report/<ident>/`, `summary/<code>/`, `recording/upload/`, `start-quiz/<code>/`, `submit-quiz/<code>/` |
| **Host Controls** | `control_urls.py` | `sleep/<code>/`, `unfreeze/<code>/`, `status/<code>/`, `kick/<id>/<uid>/`, `revoke-ban/<id>/<uid>/`, `banned-users/<id>/`, `global-control/<id>/` |

---

## 📂 6. Key Files Breakdown

| File | Responsibility |
|---|---|
| `models.py` | `Meeting`, `MeetingParticipant`, `MeetingAttendanceLog`, `MeetingChat`, `MeetingSummary`, `KickedParticipant` + Phase 1C model aliases. |
| `livekit_api_client.py`, `livekit_http_proxy.py`, `livekit_ws_proxy.py`, `livekit_proxy.py` | LiveKit token generation, server API calls, HTTP proxy, and ASGI WebSocket proxy. |
| `consumers.py` & `routing.py` | Django Channels WebSocket consumer for classroom state & messaging. |
| `services.py` & `tasks.py` | Meeting lifecycle services and Celery background tasks. |
| `views/` (`classroom_views.py`, `meeting_views.py`, `meeting_controls.py`, `attendance_history_views.py`, `material_views.py`, `quiz_live_views.py`, `rag_views.py`, `recording_views.py`) | Modular view handlers for every classroom, meeting, material, live quiz, and recording workflow. |

---

## 🧑‍💻 7. Developer Guide

- **Testing LiveKit Locally:** Make sure `livekit-bin/livekit-server.exe` (Windows) or `livekit-server` (Linux) is running on `:7880` and keys match `.env` (`LIVEKIT_API_KEY`, `LIVEKIT_API_SECRET`) and `config/livekit.yaml`.
- **Running Meeting Tests:**
  ```bash
  python manage.py test meetings
  ```
- **Related Docs:** [`academics/README.md`](../academics/README.md) · [`attendance/README.md`](../attendance/README.md) · [`livekit-bin/README.md`](../livekit-bin/README.md)
