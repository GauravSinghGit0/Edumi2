[← Back to Main EduMi README](../README.md) · [Common Infrastructure](../common/README.md) · [System Architecture](../docs/SYSTEM_ARCHITECTURE.md)

# 👥 Accounts Module (`accounts/`) — Identity, Auth, RBAC, Admin Portal & Messaging

> **Package Role:** Foundational Identity & Access Management (IAM), email OTP verification, IP rate limiting, granular 7-flag Admin Control Center, Bulk CSV Importer, Global Command Palette (`Ctrl+K`), User360 dossiers, direct/classroom messaging, and WebSocket notifications.

---

## 📖 1. Beginner Overview: What Does `accounts/` Manage?

`accounts/` is the entry point for every user (Admin, Teacher, Student):
1. **Authentication & Verification:** Handles login, registration, password reset, 6-digit SHA-256 hashed Email OTPs (`EmailVerificationOTP`), signed fallback tokens (`email_tokens.py`), and brute-force IP rate limiting (`ratelimit.py`).
2. **Unified Profile (`UserProfile`):** Extends Django's `auth.User` (1-to-1) with role (`student`, `teacher`, `admin`), `admin_role` (FK to `common.AdminRole`), academic metadata (roll number/student ID, branch, employee ID, department, availability), social links, and **in-memory WebP avatar compression**.
3. **Enterprise Admin Portal (`/admin/dashboard/`, `/admin/users/`, etc.):** Provides the Executive Dashboard, upgraded User Directory, Bulk CSV Importer Wizard, `Ctrl+K` Command Palette, Approvals Queue, Announcements, Reports (CSV + ReportLab PDF), Settings, System Health, and Security Audit diff viewer.
4. **Messaging & Notifications:** Powers 1-to-1 and classroom group chats (`Conversation`, `Message`), persistent alerts (`Notification`), and real-time WebSocket delivery (`ws/notifications/`).

---

## 🗄️ 2. Database Models (7 Models)

| Model | Table | Key Fields & Features |
|---|---|---|
| **`UserProfile`** | `accounts_userprofile` | `user` (1:1), `user_type` (`student`/`teacher`/`admin`), `admin_role` (FK → `common.AdminRole`), `profile_picture` (auto-compressed WebP), `display_name`, `student_id`, `branch`, `employee_id`, `department`, `is_verified`, `email_verified_at`, `last_seen`, soft-delete (`is_deleted`, `deleted_at`). |
| **`EmailVerificationOTP`** | `accounts_emailverificationotp` | `user`, `otp_hash` (SHA-256), `created_at`, `expires_at` (`300s` default), `is_used`, `attempts`. |
| **`StudentPhoto`** | `accounts_studentphoto` | `student`, `photo`, `caption`, `uploaded_at` — student avatar/gallery record. |
| **`UserAchievement`** | `accounts_userachievement` | `profile`, `title`, `description`, `date_str`, `icon_type`, `created_at`. |
| **`Conversation`** | `accounts_conversation` | `classroom` (optional FK → `academics.Classroom`), `participants` (M2M), `created_at`, `updated_at`. |
| **`Message`** | `accounts_message` | `conversation`, `sender`, `content`, `image`, `file`, `is_read`, `created_at`. |
| **`Notification`** | `accounts_notification` | `recipient`, `notification_type`, `title`, `message`, `link`, `is_read`, `related_user`, `related_meeting_id`, `related_classroom_id`, `related_message_id`. |

---

## 🔐 3. Authentication, Security & Storage Architecture

### 3.1 Email OTP & Rate Limiting (`ratelimit.py`, `email_tokens.py`)
- **OTP Verification:** Issues 6-digit codes stored as SHA-256 hashes (`EMAIL_OTP_LIFETIME = 300s`). Supports signed cryptographic fallback email links (`EMAIL_VERIFICATION_TOKEN_LIFETIME = 86400s`).
- **Sliding-Window IP Rate Limiter (`accounts/ratelimit.py`):** Uses Django cache (`rl:<action>:<ip>`) to block mutating requests (`POST`/`PUT`/`PATCH`/`DELETE`) with `HTTP 429` + `Retry-After`:
  - `register`: `10` attempts / `3600s` (1 hour)
  - `password_reset`: `10` attempts / `900s` (15 minutes)
  - `resend_verification`: `5` attempts / `900s` (15 minutes)

### 3.2 In-Memory WebP Avatar Compression (`models.py`)
In `UserProfile.save()`, uploaded profile pictures are intercepted in memory via Pillow:
- Downsampled to max **500×500** px using `Image.Resampling.LANCZOS`.
- Converted to RGB and encoded as `.webp` (`quality=80`) in `io.BytesIO`.
- Reduces typical 1.5–4 MB camera uploads to **35–65 KB** (75–85% savings) without writing temporary uncompressed files to disk.

### 3.3 Standardized Identity Layer (`identity.py`, `middleware.py`)
- `CentralizedIdentityMiddleware` attaches normalized identity metadata onto every `request`, backed by `IdentityService` caching and `/api/identity/` endpoints (`identity_urls.py`).

---

## 🏛️ 4. Enterprise Admin Control Center & Performance

### 4.1 Granular 7-Flag RBAC (`permissions.py`, `context_processors.py`)
- Enforced on admin routes via `@admin_permission_required(perm)` (`accounts/permissions.py`) using flags on `common.models.AdminRole`:
  `manage_users`, `manage_courses`, `manage_sessions`, `view_audit`, `manage_settings`, `manage_cameras`, `export_data`.
- Unauthorized browser requests render `403.html`; AJAX requests receive JSON `{status: 'error', message: '...'}` with HTTP `403`.
- `admin_permissions_context` injects `admin_perms` globally into templates; `admin_approvals_context` injects pending approval counts for sidebar badges.

### 4.2 Upgraded User Directory (`/admin/users/`)
- **Tabs:** *All*, *Students*, *Teachers*, *Admins*, and *Suspended* (legacy `/admin/teachers/` redirects to `/admin/users/?tab=teachers`).
- **"Paginate First, Enrich Second" Pipeline:** Filters and paginates the queryset at the DB level (`K = 10` rows) *before* computing attendance percentages, session counts, and enrollments—cutting server tab latency from **6,694 ms to 99.6 ms** (**98.5% faster**).
- **Client `tabCache` Map & 60s Counter Cache:** Instant `<1 ms` tab switching in browser memory, with 60-second server badge count caching and automatic invalidation on user mutations.
- **Bulk Action Toolbar:** Floating bar to *Suspend*, *Activate*, *Change role*, or *Export selected* users via `EdumiConfirm`.

### 4.3 3-Step Bulk User CSV Importer (`tasks.py`)
1. **Upload:** Drag-and-drop CSV with downloadable template (`/admin/users/import/sample-template/`).
2. **Preview & Validate:** Dry-run validation (`/admin/users/import/preview/`) flagging missing emails, duplicate usernames, or invalid roles.
3. **Async Execution:** Dispatches Celery task `accounts.tasks.bulk_import_users_task` with live progress polling (`/admin/api/user-import-progress/<task_id>/`), downloadable failed-rows CSV, and `AdminAuditTrail` logging.

### 4.4 Command Palette, Reports, Settings & Seed Data
- **Global Command Palette (`Ctrl+K` / `Cmd+K`):** Debounced spotlight search across quick actions, users, classrooms, and live meetings.
- **Reports (`/admin/reports/`):** `report_services.py` exports Attendance, Engagement, and Course/User reports to **CSV** and **ReportLab PDF**.
- **Platform Settings (`/admin/settings/`):** `settings_services.py` manages Institution, Academic (semesters/departments), Attendance, Security, and SMTP Email settings + live test-email sender.
- **Demo Seeder:** `python manage.py seed_demo_data --clean-test-users` creates 3 Admins (`rajesh.sharma`, `priya.patel`, `vikram.singh`), 8 Teachers, 60 Students, 10 Courses, 30 Sessions, attendance, submissions, and 45 audit logs (default password: `Demo@1234`).

---

## ⚡ 5. Background Celery Tasks, WebSockets & Commands

### Celery Tasks (`accounts/tasks.py`)
| Task | Purpose |
|---|---|
| `send_email_async_task` | Retrying SMTP email dispatcher (max 3 retries, 10s delay in prod) |
| `send_bulk_emails_async_task` | Single-connection pooled batch email sender |
| `cleanup_expired_otps_task` | Prunes expired/used `EmailVerificationOTP` rows |
| `check_and_deliver_scheduled_announcements` | Processes scheduled `Announcement` broadcasts |
| `bulk_import_users_task` | Asynchronous CSV bulk user onboarding with progress reporting |

### WebSockets (`accounts/routing.py`, `accounts/consumers.py`)
- `ws/notifications/` → `NotificationConsumer` pushes real-time notifications and announcements to user groups.

### Management Commands (`accounts/management/commands/`)
- `seed_demo_data` — Seeds full realistic institutional demo dataset.
- `audit_identity_duplicates` — Audits duplicate student/employee IDs across `UserProfile`.
- `check_classroom_instructors` — Validates classroom-to-instructor integrity.

---

## 📂 6. Key Files Breakdown

| Directory / File | Responsibility |
|---|---|
| `models.py`, `messaging_models.py`, `notification_models.py` | Core identity, chat, and notification ORM models. |
| `urls/` (`auth_urls.py`, `profile_urls.py`, `admin_urls.py`, `messaging_urls.py`, `notification_urls.py`, `identity_urls.py`) | Modular URL routing across all 6 functional areas. |
| `views/` (`auth_views.py`, `dashboard_views.py`, `profile_views.py`, `admin_views.py`, `admin_list_views.py`, `messaging_views.py`, `notification_views.py`, `identity_views.py`) | Request handlers for auth, role dashboards, User360, admin control center, inbox, notifications, and identity APIs. |
| `permissions.py` & `context_processors.py` | `@admin_permission_required`, RBAC helpers, and global template variables. |
| `admin_services.py`, `report_services.py`, `settings_services.py`, `services.py` | Service layer keeping views lean and reusable. |
| `ratelimit.py`, `email_tokens.py`, `identity.py`, `serializers.py`, `signals.py`, `forms.py` | Rate limiting, signed tokens, identity resolution, JSON serialization, signals, and forms. |

---

## 🧑‍💻 7. Developer Guide

- **Protecting a New Admin Route:** Decorate the view with `@admin_permission_required('manage_users')` (or the appropriate 7-flag permission) from `accounts.permissions` and register the URL in `accounts/urls/admin_urls.py`.
- **Running Account & Admin Tests:**
  ```bash
  python manage.py test accounts
  ```
- **Related Docs:** [`common/README.md`](../common/README.md) · [`edumi_core/README.md`](../edumi_core/README.md) · [`academics/README.md`](../academics/README.md)
