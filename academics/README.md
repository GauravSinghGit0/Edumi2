[← Back to Main EduMi README](../README.md) · [Meetings Module](../meetings/README.md) · [Course Materials](../course_materials/README.md) · [System Architecture](../docs/SYSTEM_ARCHITECTURE.md)

# 🏫 Academics Module (`academics/`) — Core Classrooms & Enrollment Domain

> **Package Role:** Domain-extracted core academic entities (`Classroom` and `ClassroomMembership`) connecting instructors, students, live meetings, coursework, attendance, cameras, and AI study materials across EduMi.

---

## 📖 1. Beginner Overview: Why Does `academics/` Exist?

Originally, classroom models lived inside `meetings/`. During EduMi's **Phase 1B domain extraction**, `Classroom` and `ClassroomMembership` were extracted into `academics/` so that non-meeting modules (`assignments`, `attendance`, `course_materials`, `cameras`, `rag_assistant`, `accounts`) depend on a clean, lightweight academic domain rather than coupling directly to LiveKit WebRTC logic.

### Zero-Downtime Database Compatibility
Both models declare explicit `Meta.db_table` mappings:
- `Classroom` → `db_table = 'meetings_classroom'`
- `ClassroomMembership` → `db_table = 'meetings_classroommembership'`

For backward compatibility, [`meetings/models.py`](../meetings/models.py) still re-exports `Classroom` and `ClassroomMembership` as aliases, while new code should import directly from `academics.models`.

---

## 🗄️ 2. Database Models (2 Models)

### 2.1 `Classroom` (`meetings_classroom`)
Represents a persistent academic course/section across multiple sessions:
- **Core Fields:** `class_code` (unique, max 20 chars), `title`, `password`, `teacher` (`PROTECT` FK → `User`), `description`, `auto_approve` (auto-approve students joining with valid code & password), `is_active`, `created_at`, `updated_at`.
- **Helper Methods:**
  - `get_approved_students()` / `get_approved_memberships()` / `get_pending_requests()`
  - `auto_clean_stale_meetings()` — automatically transitions expired `live` meetings to `ended`.
  - `has_active_meeting()` / `get_active_meeting()`
  - `get_or_create_conversation()` — ensures an `accounts.Conversation` group thread exists and syncs the teacher + all approved students.

### 2.2 `ClassroomMembership` (`meetings_classroommembership`)
Tracks student enrollment lifecycle per classroom (`unique_together = ['classroom', 'student']`):
- **Statuses:** `pending`, `approved`, `denied`, `removed`, `left`.
- **Fields:** `classroom`, `student`, `status`, `requested_at`, `approved_at`, `approved_by`.

---

## 🔗 3. Cross-App Relationship Hub

Every academic subsystem anchors onto `academics.Classroom`:

```mermaid
flowchart LR
    C["academics.Classroom"] --> M["meetings.Meeting"]
    C --> CM["course_materials.MaterialUnit / StudyMaterial"]
    C --> A["assignments.Assignment & Quiz"]
    C --> ATT["attendance.ClassSchedule / AttendanceRecord / AttendanceSettings / EngagementReport"]
    C --> CAM["cameras.CameraRecording / HeadCountSession / HeadCountLog"]
    C --> RAG["rag_assistant.RagSession / RagInstructorSetting"]
    C --> MSG["accounts.Conversation"]
```

---

## 📂 4. File Breakdown & Entrypoints

| File | Responsibility |
|---|---|
| [`models.py`](models.py) | Defines `Classroom` and `ClassroomMembership` with `db_table` preservation and helper methods. |
| [`admin.py`](admin.py) | Registers `ClassroomAdmin` and `ClassroomMembershipAdmin` in Django Admin. |
| [`apps.py`](apps.py) | App configuration (`name = 'academics'`). |
| `migrations/` | Initial schema state synced to existing `meetings_*` tables. |

> **Where are the Classroom UI views & URLs?** Classroom views and routes live in [`meetings/views/classroom_views.py`](../meetings/views/classroom_views.py) and [`meetings/urls/classroom_urls.py`](../meetings/urls/classroom_urls.py) (`/meetings/classroom/...`), and Admin classroom management lives in [`accounts/views/admin_list_views.py`](../accounts/views/admin_list_views.py) (`/admin/classrooms/...`).

---

## 🧑‍💻 5. Developer Guide

- **Foreign Keys to `Classroom`:** In new models, reference `'academics.Classroom'` (as used in `assignments`, `attendance`, `cameras`, `course_materials`, `meetings`, and `rag_assistant`).
- **Protecting Course Instructors:** `Classroom.teacher` uses `on_delete=models.PROTECT` so instructors with active classrooms cannot be accidentally deleted without reassigning courses. Check integrity anytime via `python manage.py check_classroom_instructors`.
- **Related Docs:** [`meetings/README.md`](../meetings/README.md) · [`course_materials/README.md`](../course_materials/README.md) · [`assignments/README.md`](../assignments/README.md)
