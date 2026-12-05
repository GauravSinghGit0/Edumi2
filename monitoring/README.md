[← Back to Main EduMi README](../README.md) · [Common Health Telemetry](../common/README.md) · [Edumi Core Celery Config](../edumi_core/README.md)

# 📡 Monitoring Module (`monitoring/`) — Celery Worker Health & Alerting

> **Package Role:** Lightweight Celery Beat monitoring package that periodically verifies background worker availability and triggers admin email or Slack alerts when workers go offline.

---

## 📖 1. Beginner Overview: What Does `monitoring/` Do?

EduMi relies on Celery background workers for long-running tasks (video proxy generation, timeline FFmpeg exports, lecture recording finalization, RAG indexing, and bulk CSV imports). If the Celery worker daemon stops silently, tasks queue up in Redis without executing.

`monitoring/` solves this by running a scheduled **Celery Beat** probe every **5 minutes**:
- Inspects active workers via `current_app.control.inspect(timeout=3.0).stats()`.
- If `0` workers respond, logs a `CRITICAL` error (`❌ NO CELERY WORKERS ACTIVE!`) and fires `send_alert()`.
- Dispatches alerts via Django's `mail_admins()` and an optional `settings.SLACK_WEBHOOK_URL` webhook.

---

## ⚙️ 2. Beat Schedule Configuration

Configured in [`edumi_core/celery.py`](../edumi_core/celery.py):
```python
app.conf.beat_schedule = {
    'check-worker-health': {
        'task': 'monitoring.celery_health.check_worker_health',
        'schedule': crontab(minute='*/5'),  # Runs every 5 minutes
    },
}
```

### Running Celery Beat
To enable automatic 5-minute health probes alongside your Celery worker:
```bash
# Terminal 1: Start worker
celery -A edumi_core worker -l info -P threads

# Terminal 2: Start Beat scheduler
celery -A edumi_core beat -l info
```

---

## 📂 3. File Breakdown

| File | Purpose |
|---|---|
| [`__init__.py`](__init__.py) | Package marker exposing `monitoring`. |
| [`celery_health.py`](celery_health.py) | Defines `@shared_task check_worker_health()` and `send_alert(message)` (Django `mail_admins` + optional `SLACK_WEBHOOK_URL`). |

---

## 🔗 4. Integration with `common/system_health.py`

- `monitoring/celery_health.py` provides **proactive background alerting** (push alerts when workers die).
- [`common/system_health.py`](../common/system_health.py) provides **on-demand live probing** for the Admin System Health Dashboard (`/admin/system-health/`).
