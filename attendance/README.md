[← Back to Main EduMi README](../README.md) · [Meetings Module](../meetings/README.md) · [System Architecture](../docs/SYSTEM_ARCHITECTURE.md)

# 📸 Attendance Module (`attendance/`) — AI Facial Biometrics & Engagement Telemetry

> **Package Role:** Automated, privacy-first facial biometric registration & verification using Apache 2.0 OpenCV ONNX models (`YuNet` + `SFace`), anti-spoofing liveness checks, Fernet-encrypted 128-D embeddings, class schedules, engagement emotion telemetry, and attendance reporting.

---

## 📖 1. Beginner Overview: How Biometric Attendance Works

1. **One-Time Student Registration (`/attendance/face/setup/`):**
   - Student aligns their face using client-side `face-api.js` or uploads a clear photo.
   - `face_service.py` runs **YuNet** detection, checks registration quality (minimum `50×50` px face, lighting, no mask, no glasses, plain background), and extracts a **128-D SFace** unit vector.
   - The vector + SHA-256 checksum are encrypted with **Fernet (`AES-128-CBC` + `HMAC-SHA256`)** via `encryption_service.py` and stored in `StudentFaceProfile`.
2. **Pre-Join Classroom Verification (`/meetings/verify-prejoin/`):**
   - Before entering a live WebRTC meeting, the browser captures live frames.
   - Server verifies liveness (ROI grayscale variance $\ge 4.0$ and multi-frame motion differential $\ge 1.0$), decrypts the stored 128-D vector, and matches via Cosine Similarity ($\ge 0.363$) / normalized distance ($\le \text{FACE\_MATCH\_THRESHOLD}$).
   - Logs an `AttendanceRecord` (`PRESENT` / `LATE`) and an audit entry in `FaceRecognitionLog`.
3. **Continuous Engagement Telemetry:**
   - During live meetings, `ws/face-tracking/<meeting_code>/` (`face_tracking_consumer.py`) analyzes 5-point YuNet landmarks via `engagement_service.py` (or offloads frames to `face_worker.py` via Redis when `FeatureFlags.USE_ASYNC_FACE_TRACKING` is enabled) to build `StudentEngagementSnapshot` and `EngagementReport`.

---

## 🗄️ 2. Database Models (8 Models)

| Model | Table | Key Fields & Purpose |
|---|---|---|
| **`StudentFaceProfile`** | `attendance_studentfaceprofile` | `student` (1:1), `face_embedding_encrypted` (Fernet blob), `embedding_checksum` (SHA-256), `face_photo` (optional legacy/async upload), `is_active`, `face_quality_score`, `registration_ip`, `consent_version`, `consent_at`, `enrolled_at`, `needs_reenroll`, `last_verified_at`. |
| **`ClassSchedule`** | `attendance_classschedule` | Recurring timetable (`classroom` FK → `academics.Classroom`, `day_of_week`, `start_time`, `end_time`, `is_active`, `created_by`). |
| **`AttendanceRecord`** | `attendance_attendancerecord` | Verified daily/session ledger (`student`, `meeting`, `classroom`, `date`, `status`, `verification_method`, `face_match_confidence`, `face_verified_at`, `marked_present_at`, `overridden_by`, `override_reason`). |
| **`FaceRecognitionLog`** | `attendance_facerecognitionlog` | Audit trail (`student`, `meeting`, `event_type`, `confidence_score`, `timestamp`). |
| **`AttendanceSettings`** | `attendance_attendancesettings` | Per-classroom rules (`classroom`, `face_recognition_enabled`, `match_similarity`, `confidence_threshold`, `presence_duration_seconds`, `late_threshold_minutes`, `recognition_interval_seconds`, `enforce_schedule`). |
| **`EngagementReport`** | `attendance_engagementreport` | Post-lecture summary (`meeting`, `classroom`, `teacher`, `generated_at`, `student_data` JSON, `class_engagement_score`). |
| **`FaceResetRequest`** | `attendance_faceresetrequest` | Student request to reset/re-enroll face (`student`, `subject`, `reason`, `status`, `admin_note`, `reviewed_by`, `reviewed_at`). |
| **`StudentEngagementSnapshot`** | `attendance_studentengagementsnapshot` | Time-series attention state (`meeting`, `student`, `timestamp`, `emotion`, `confidence`, `face_visible`). |

---

## 🧠 3. Biometric AI Pipeline & Mathematics (`face_service.py`)

### OpenCV Model Zoo ONNX Stack (Stored in `models/`)
- **Detector:** `face_detection_yunet_2023mar.onnx` (and quantized `int8` variant) — input `320×320`, `score_threshold=0.6`, `nms_threshold=0.3`.
- **Recognizer:** `face_recognition_sface_2021dec.onnx` (and quantized `int8` variant) — extracts normalized 128-D feature vector.
- **Anti-Spoofing Model:** `2.7_80x80_MiniFASNetV2.onnx` staged in `models/` alongside ROI variance (`MIN_LIVENESS_VARIANCE = 4.0`) and multi-frame motion differential (`MIN_MOTION_DIFF = 1.0`).
- **Haar Fallback (`opencv_pseudo`):** Used only in `DEBUG` / `ALLOW_PSEUDO_FACE` testing when ONNX models are absent; strictly blocked for production registration.

### Similarity & Match Thresholds
- **Cosine Similarity:**
  $$\mathcal{S}_{\cos}(\vec{u}, \vec{v}) = \frac{\vec{u} \cdot \vec{v}}{\|\vec{u}\|_2 \|\vec{v}\|_2} \ge 0.363 \quad (\text{Official SFace Threshold})$$
- **Normalized Distance:** $\text{distance} = 1.0 - \mathcal{S}_{\cos}$
- **Match Accepted When:** `distance <= threshold` (default `FACE_MATCH_THRESHOLD = 0.50` in `.env`, `0.55` fallback) **or** `sim >= 0.363 and distance <= 0.65`.

---

## ⚡ 4. WebSockets, Celery Tasks & Management Commands

### WebSockets (`attendance/routing.py`)
- `ws/attendance/<meeting_code>/` → `attendance.consumers` (live attendance status updates)
- `ws/face-tracking/<meeting_code>/` → `attendance.face_tracking_consumer` (real-time landmark engagement telemetry; offloads to `face_worker.py` when `FeatureFlags.USE_ASYNC_FACE_TRACKING` is enabled)

### Celery Tasks (`attendance/tasks.py`)
- `process_face_registration(user_id, image_bytes, ip_address)` — asynchronous embedding extraction & encrypted persistence.

### Management Commands (`attendance/management/commands/`)
- `python manage.py cleanup_face_photos` — purges raw face image files on disk after verification/migration.
- `python manage.py cleanup_engagement_logs` — prunes aged `StudentEngagementSnapshot` records.

---

## 🌐 5. URL Endpoints (`attendance/urls/`, mounted under `/attendance/`)

| Group | File | Routes |
|---|---|---|
| **Face Setup** | `face_urls.py` | `face/setup/`, `face/upload/`, `face/capture/`, `face/detect/`, `face/status/`, `face/update-profile/` |
| **Teacher & Rules** | `teacher_urls.py` | `my/`, `schedule/<classroom_id>/set/`, `settings/<classroom_id>/`, `override/<record_id>/` |
| **Reports & API** | `report_urls.py` | `classroom/<classroom_id>/`, `classroom/<classroom_id>/daily/`, `classroom/<classroom_id>/student/<student_id>/`, `classroom/<classroom_id>/export/excel/`, `api/check-schedule/<meeting_code>/`, `engagement-report/<meeting_ident>/` |

---

## 📂 6. Key Files Breakdown

| File | Responsibility |
|---|---|
| `face_service.py` | Thread-safe `FaceService` singleton (YuNet, SFace, lighting/mask/glasses/background checks, liveness, cosine/Euclidean matching). |
| `encryption_service.py` | `FaceEncryptionService` wrapping Fernet encryption for `StudentFaceProfile`. |
| `engagement_service.py` | `estimate_emotion_from_landmarks()` and meeting engagement aggregation. |
| `face_worker.py` & `face_tracking_consumer.py` | Async Redis-backed frame worker & WebSocket consumer. |
| `face_metrics.py`, `services.py`, `signals.py`, `forms.py` | Attendance analytics, business helpers, signal hooks, and forms. |
| `views/` (`face_registration_views.py`, `teacher_views.py`, `report_views.py`) | Student registration, teacher overrides/schedules, and Excel/HTML reports. |

---

## 🧑‍💻 7. Developer Guide

- **Generating `FACE_ENCRYPTION_KEY`:** Never change `FACE_ENCRYPTION_KEY` in production without migrating existing `StudentFaceProfile` rows, or previously enrolled students will fail decryption and need re-enrollment.
- **Running Attendance Tests:**
  ```bash
  python manage.py test attendance
  ```
- **Related Docs:** [`meetings/README.md`](../meetings/README.md) · [`common/README.md`](../common/README.md)
