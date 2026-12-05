[← Back to Main EduMi README](../README.md) · [Academics Module](../academics/README.md) · [Meetings Module](../meetings/README.md) · [Common Validators](../common/README.md)

# 📝 Assignments & Quizzes Module (`assignments/`) — Coursework LMS & Anti-Cheating Surveillance

> **Package Role:** Manages academic coursework assignments, file/link submissions, teacher grading, timed & live-meeting quizzes, automated MCQ scoring, and browser anti-cheating surveillance (`tab_switch_count`).

---

## 📖 1. Beginner Overview: What Does `assignments/` Do?

The `assignments` app handles all graded academic work inside an `academics.Classroom`:
1. **Homework Assignments:** Teachers publish assignments with `AssignmentQuestionFile` attachments or external links; students upload `AssignmentSubmission` files/links; teachers grade and return feedback.
2. **Timed & Live-Meeting Quizzes:** Teachers build `Quiz` assessments with `Question` (`mcq` or `text`) and `Choice` items. Quizzes can be taken independently (`/assignments/quizzes/<id>/take/`) or launched live inside a virtual classroom (`is_live_meeting_quiz=True`, linked to `meetings.Meeting`).
3. **Anti-Cheating Surveillance:** During timed quizzes, client JS tracks tab switches, window blurs, and fullscreen exits, persisting `tab_switch_count` alongside `started_at`, `submitted_at`, and `time_taken_seconds` on `QuizSubmission`.
4. **Malware Upload Protection:** All uploaded question sheets, student submissions, and question images pass through `common/validators.py` binary magic-byte inspection (`validate_assignment_file`, `validate_assignment_submission_file`, `validate_image_file`).

---

## 🗄️ 2. Database Models (9 Models)

| Model | Table | Key Fields & Purpose |
|---|---|---|
| **`Assignment`** | `assignments_assignment` | `classroom` (FK → `academics.Classroom`), `title`, `description`, `instructions`, `total_marks`, `due_date`, `status` (`draft`/`published`/`archived`), `created_by`. Helpers: `is_past_due()`, `get_submission_status(student)`. |
| **`AssignmentQuestionFile`** | `assignments_assignmentquestionfile` | Question attachments (`assignment` FK, `file` validated via `validate_assignment_file`, `link_url`, `filename`, `file_type` [`file`/`link`]). |
| **`AssignmentSubmission`** | `assignments_assignmentsubmission` | Student submission (`assignment`, `student` [`PROTECT`], `status` [`submitted`/`late`/`returned`], `marks_obtained`, `feedback`, `evaluated_at`, `evaluated_by`). Auto-flags `late` on `save()` if past `due_date`. |
| **`AssignmentSubmissionFile`** | `assignments_assignmentsubmissionfile` | Uploaded submission files/links (`submission`, `file` validated via `validate_assignment_submission_file`, `link_url`, `filename`, `file_type`). |
| **`Quiz`** | `assignments_quiz` | Timed assessment (`classroom`, `title`, `description`, `total_marks`, `time_limit` in minutes, `due_date`, `status` [`draft`/`published`/`archived`], `created_by`). |
| **`Question`** | `assignments_question` | Individual question (`quiz`, `question_type` [`mcq`/`text`], `question_text`, `question_image` validated via `validate_image_file`, `marks`, `order`). |
| **`Choice`** | `assignments_choice` | MCQ option (`question`, `choice_text`, `is_correct`, `order`). |
| **`QuizSubmission`** | `assignments_quizsubmission` | Exam attempt (`quiz`, `student` [`PROTECT`], `meeting` optional FK → `meetings.Meeting`, `is_live_meeting_quiz`, `tab_switch_count`, `started_at`, `submitted_at`, `time_taken_seconds`, `marks_obtained`, `feedback`, `evaluated_at`, `evaluated_by`). `unique_together = ['quiz', 'student', 'meeting']`. |
| **`StudentAnswer`** | `assignments_studentanswer` | Answer per question (`submission`, `question`, `text_answer`, `selected_choice`, `marks_obtained`). |

---

## 🌐 3. URL Endpoints (`assignments/urls/`)

### Assignment Routes (`assignment_urls.py`, under `/assignments/`)
| Route | View | Role / Purpose |
|---|---|---|
| `classroom/<classroom_id>/` | `classroom_assignments` | List classroom assignments |
| `classroom/<classroom_id>/create/` | `create_assignment` | Create assignment + question attachments |
| `<assignment_id>/` | `assignment_detail` | Assignment details & status |
| `<assignment_id>/edit/` / `delete/` / `toggle-status/` | Teacher management | Edit, delete, or publish/archive |
| `<assignment_id>/submit/` | `submit_assignment` | Student file/link submission |
| `<assignment_id>/submissions/` | `assignment_submissions` | Teacher submission roster |
| `submissions/<submission_id>/evaluate/` | `evaluate_submission` | Grade & return feedback |
| `question-files/<file_id>/delete/` | `delete_question_file` | Remove question attachment |

### Quiz Routes (`quiz_urls.py`, under `/assignments/quizzes/`)
| Route | View | Role / Purpose |
|---|---|---|
| `classroom/<classroom_id>/` | `classroom_quizzes` | List classroom quizzes |
| `classroom/<classroom_id>/create/` | `create_quiz` | Create timed quiz |
| `<quiz_id>/` / `edit/` / `delete/` / `toggle-status/` | Teacher management | Manage quiz & status |
| `<quiz_id>/add-question/` | `add_question` | Add MCQ or text question |
| `questions/<question_id>/edit/` / `delete/` | Teacher management | Edit/remove question |
| `<quiz_id>/take/` | `take_quiz` | Student timed exam interface (anti-cheat enabled) |
| `<quiz_id>/time-status/` | `quiz_time_status` | Server-authoritative remaining timer API |
| `<quiz_id>/submissions/` | `quiz_submissions` | Teacher submissions & violation counts |
| `submissions/<submission_id>/evaluate/` | `evaluate_quiz_submission` | Grade subjective answers & review `tab_switch_count` |

---

## 📂 4. Key Files Breakdown

| File | Responsibility |
|---|---|
| [`models.py`](models.py) | Defines all 9 coursework & quiz models with `common.validators` upload guards. |
| [`views/assignment_views.py`](views/assignment_views.py) | Assignment CRUD, student submission, and teacher evaluation views. |
| [`views/quiz_views.py`](views/quiz_views.py) | Quiz builder, timed exam runner, server time-status check, and evaluation views. |
| [`urls/assignment_urls.py`](urls/assignment_urls.py) & [`urls/quiz_urls.py`](urls/quiz_urls.py) | Modular URL routing under `/assignments/` and `/assignments/quizzes/`. |
| [`admin.py`](admin.py) & [`tests.py`](tests.py) | Django Admin configuration and regression tests. |

---

## 🧑‍💻 5. Developer Guide

- **Live Meeting Quizzes:** In-meeting quiz launches are orchestrated from [`meetings/views/quiz_live_views.py`](../meetings/views/quiz_live_views.py) and reuse `Quiz`, `Question`, `Choice`, and `QuizSubmission` (`is_live_meeting_quiz=True`, `meeting=<Meeting>`).
- **Running Assignment Tests:**
  ```bash
  python manage.py test assignments
  ```
- **Related Docs:** [`academics/README.md`](../academics/README.md) · [`meetings/README.md`](../meetings/README.md) · [`common/README.md`](../common/README.md)
