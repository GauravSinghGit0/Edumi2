<div align="center">

<img src="static/images/logo.svg" alt="EduMi Logo" width="320" />

# EduMi — Enterprise AI-Powered Academic Operating System

**A self-hosted, on-premise Academic Operating System (AOS) integrating ultra-low latency LiveKit WebRTC virtual classrooms, Apache 2.0 facial biometric attendance, smart classroom & mobile camera streaming, occupancy analytics, anti-cheating coursework & timed quizzes, a grounded hybrid RAG study assistant, and an in-browser non-destructive video editing studio.**

<br/>

[![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://python.org)
[![Django](https://img.shields.io/badge/Django-4.2.9%20LTS-092E20?style=for-the-badge&logo=django&logoColor=white)](https://djangoproject.com)
[![LiveKit](https://img.shields.io/badge/LiveKit-WebRTC%20SFU-00C58E?style=for-the-badge)](livekit-bin/README.md)
[![Daphne](https://img.shields.io/badge/Daphne-ASGI%20%2F%20HTTPS-7B3F85?style=for-the-badge)](edumi_core/README.md)
[![OpenCV](https://img.shields.io/badge/OpenCV-YuNet%20%2B%20SFace-5C3EE8?style=for-the-badge&logo=opencv&logoColor=white)](attendance/README.md)
[![FFmpeg](https://img.shields.io/badge/FFmpeg-6.0%2B%20Engine-007808?style=for-the-badge&logo=ffmpeg&logoColor=white)](common/README.md)
[![Celery](https://img.shields.io/badge/Celery-5.3%20%2B%20Beat-37814A?style=for-the-badge&logo=celery&logoColor=white)](monitoring/README.md)
[![Redis](https://img.shields.io/badge/Redis-7%20Cache%20%26%20Channels-DC382D?style=for-the-badge&logo=redis&logoColor=white)](https://redis.io)
[![Tests](https://img.shields.io/badge/Tests-205%2F205%20Passing-brightgreen?style=for-the-badge)](#-developer-onboarding--diagnostic-utilities)
[![License](https://img.shields.io/badge/License-Commercial%20Enterprise-blue?style=for-the-badge)](LICENSE)

<br/><br/>

<img src="static/images/login_page.png" alt="EduMi Platform Portal Preview" width="840" />

<br/>
<sub><em>EduMi Unified Academic Operating System — Authentication & Institutional Portal</em></sub>

</div>

---

## 📑 Table of Contents

1. [Executive Summary](#-executive-summary)
2. [Engineering Documentation Suite](#-engineering-documentation-suite)
3. [Subsystem & Service Documentation Directory](#-subsystem--service-documentation-directory)
4. [Key Capabilities & Platform Modules](#-key-capabilities--platform-modules)
5. [On-Premise Deployment & Data Sovereignty](#-on-premise-deployment--data-sovereignty)
6. [System Architecture Overview](#-system-architecture-overview)
7. [Technology Stack](#-technology-stack)
8. [Prerequisites & System Requirements](#-prerequisites--system-requirements)
9. [Quick Start & Deployment](#-quick-start--deployment)
10. [Configuration & Environment Variables](#-configuration--environment-variables)
11. [Microservices & Port Matrix](#-microservices--port-matrix)
12. [Developer Onboarding & Diagnostic Utilities](#-developer-onboarding--diagnostic-utilities)
13. [Repository Structure](#-repository-structure)
14. [User Roles & Granular RBAC](#-user-roles--granular-rbac)
15. [Security, Privacy & Biometric Hardening](#-security-privacy--biometric-hardening)
16. [License & Maintainers](#-license--maintainers)

---

## 📌 Executive Summary

**EduMi** replaces fragmented, subscription-heavy third-party educational tools (Zoom/Teams per-seat licenses, external LMS portals, manual attendance sheets, closed CCTV NVRs, and cloud video editors) with a unified, **self-hosted, privacy-first institution platform**.

### 🌟 Core Engineering Principles
- **100% On-Premise Data Sovereignty:** Runs completely inside an institution's local LAN server or private cloud. Video classrooms, encrypted facial embeddings, RTSP camera feeds, and exam submissions stay inside the campus firewall—supporting **DPDP Act (2023)**, **FERPA**, and **GDPR** compliance.
- **Apache 2.0 Biometric Privacy:** Uses OpenCV Model Zoo’s **YuNet** (face detection) + **SFace** (128-D embeddings) ONNX models alongside ROI variance and motion differential liveness checks. Extracted 128-D vectors are encrypted at rest with **Fernet (`AES-128-CBC` + `HMAC-SHA256`)** and paired with SHA-256 integrity checksums.
- **Domain-Adaptive Multimedia Compression:** Centralized `EduMiCompressionService` applies benchmark-proven codecs per domain: WebP (`q80`) for avatars/thumbnails, **H.265 (HEVC)** CRF 28/32 for smart classroom archival (`>50%` storage reduction), **H.264 360p ultrafast** proxies (`95 ms` seek latency) for timeline editing, `-movflags +faststart` web exports, and **3-layer SVC simulcast** for WebRTC.
- **Decoupled Asynchronous Microservices:** Django 4.2.9 LTS ASGI (**Daphne**) powers HTTP and WebSockets, **LiveKit SFU** routes real-time WebRTC packets, an isolated **Daphne Camera Gateway (`streaming_service/`)** handles OpenCV RTSP decoding & async MJPEG streaming on port `8008`, and **Celery 5.3 + Beat** runs background transcoding, RAG indexing, bulk imports, and worker health probes.
- **Self-Healing Dual-Database Resilience:** Automatically probes **PostgreSQL 15+** via TCP + `psycopg2` and fails over seamlessly to **SQLite3** (`database/db.sqlite3`) for offline development or resilient local recovery, protected by `DatabaseErrorMiddleware`.

---

## 📚 Engineering Documentation Suite

Start here for deep architectural blueprints, full data dictionaries, and step-by-step developer onboarding:

| Document | Audience | What You Will Find |
|---|---|---|
| 🏛️ **[System Architecture & Engineering Blueprint](docs/SYSTEM_ARCHITECTURE.md)** | Architects, Senior Devs, DevOps | 5-tier architecture, network & port topology, subsystem sequence diagrams, 63-model ER diagram, dual-DB failover, security matrix, hardware sizing, and log telemetry. |
| 🎓 **[Full Software Engineering & System Report](docs/EDUMI_FULL_SOFTWARE_REPORT.md)** | Evaluators, Tech Leads, New Devs | Exhaustive technical report covering all 11 Django apps + 3 core/edge packages, 57 custom / 63 total ORM models, mathematical formulations, compression benchmarks, and 205/205 test verification. |
| 🧑‍💻 **[New Developer Onboarding & Continuation Guide](docs/DEVELOPER_GUIDE.md)** | New Developers & Beginners | Practical codebase walkthrough: request lifecycle, how apps connect, how to add new views/models/tasks/WebSockets, frontend CSS/JS bundles, debugging logs, and test execution. |

---

## 🧭 Subsystem & Service Documentation Directory

Every application module and edge service in EduMi maintains its own detailed `README.md` covering models, endpoints, architecture, configuration, and developer walkthroughs. Click any module below to explore it in depth:

### Core Infrastructure & Governance
| Module | Role | Documentation |
|---|---|---|
| `edumi_core/` | Django settings, ASGI/WSGI routing, middleware stack, Celery Beat, feature flags, startup scripts | [Read `edumi_core/README.md`](edumi_core/README.md) |
| `common/` | `EduMiCompressionService`, `AdminRole` (7-flag RBAC), `AdminAuditTrail`, `SiteSetting`, `Announcement`, `system_health`, `RangeFileResponse`, validators, Fernet encryption | [Read `common/README.md`](common/README.md) |
| `accounts/` | Auth, 6-digit Email OTP, IP rate limiting, granular RBAC, User Directory, 3-step CSV Importer, `Ctrl+K` Command Palette, messaging & notifications | [Read `accounts/README.md`](accounts/README.md) |
| `monitoring/` | Celery Beat worker health probe (`check_worker_health` every 5 min) with email & Slack webhook alerting | [Read `monitoring/README.md`](monitoring/README.md) |

### Academics, Live Classrooms & AI Study Workspace
| Module | Role | Documentation |
|---|---|---|
| `academics/` | Domain-extracted `Classroom` & `ClassroomMembership` core academic models (`db_table='meetings_*'`) | [Read `academics/README.md`](academics/README.md) |
| `course_materials/` | Digital library (`app_label='library'`): `MaterialUnit`, `StudyMaterial`, `MaterialChunk`, `MaterialBookmark` & RAG prep | [Read `course_materials/README.md`](course_materials/README.md) |
| `meetings/` | LiveKit WebRTC virtual classrooms, 3-layer SVC simulcast, JWT tokens, host controls, encrypted chat, summaries | [Read `meetings/README.md`](meetings/README.md) |
| `assignments/` | Homework submission workflows, magic-byte upload security, timed & live-meeting quizzes, anti-cheating telemetry | [Read `assignments/README.md`](assignments/README.md) |
| `rag_assistant/` | Hybrid RAG AI Study Workspace (`app_label='rag_workspace'`): Gemini & Ollama embeddings, 5 study modes, circuit breaker | [Read `rag_assistant/README.md`](rag_assistant/README.md) |

### Biometrics, Smart Cameras & Media Production
| Module | Role | Documentation |
|---|---|---|
| `attendance/` | OpenCV YuNet + SFace 128-D biometrics, liveness checks, Fernet encryption, async face worker, engagement telemetry | [Read `attendance/README.md`](attendance/README.md) |
| `cameras/` | Smart classroom RTSP & mobile cameras, hardware-accelerated H.265/H.264 recording engine, head counting, Media Library | [Read `cameras/README.md`](cameras/README.md) |
| `streaming_service/` | Isolated Daphne ASGI microservice (Port `8008`) for OpenCV RTSP/mobile decoding, async MJPEG streaming, and headcounts | [Read `streaming_service/README.md`](streaming_service/README.md) |
| `video_editing/` | Canva/CapCut-style non-destructive multi-track timeline NLE, `UnifiedMediaUploader`, 360p proxies, waveforms, FFmpeg compiler | [Read `video_editing/README.md`](video_editing/README.md) |
| `videos/` | On-demand lecture catalog, multi-quality transcoding, access-hardened HLS & 1 MB chunk-bounded HTTP 206 streaming | [Read `videos/README.md`](videos/README.md) |
| `livekit-bin/` | Platform-specific LiveKit SFU server binary management & setup instructions | [Read `livekit-bin/README.md`](livekit-bin/README.md) |

---

## ✨ Key Capabilities & Platform Modules

| Domain | Key Capabilities | Deep Dive |
|---|---|---|
| **Live Virtual Classrooms** | Sub-second WebRTC conferencing via LiveKit SFU; 3-layer SVC simulcast (180p/360p/720p); host controls (mute-all, camera lock, kick/ban, freeze session); encrypted live chat; priority hand-raising; live quizzes. | [meetings](meetings/README.md) |
| **AI Biometric Attendance** | Pre-join face verification with YuNet + SFace (128-D); registration quality guards (lighting, mask, glasses, plain background); ROI variance & motion differential liveness; Fernet AES encryption; landmark engagement reports. | [attendance](attendance/README.md) |
| **Smart Classroom Cameras** | Unified RTSP IP & smartphone cameras (IP Webcam, DroidCam, HTTP); isolated Daphne `:8008` gateway with HMAC auth; headless FFmpeg recording (`h264_nvenc`/`qsv`/`amf`/`libx264` + H.265 archival); HOG+Haar crowd head counting. | [cameras](cameras/README.md) · [streaming_service](streaming_service/README.md) |
| **In-Browser Video NLE Studio** | Multi-track timeline (Video, Audio, Text); `UnifiedMediaUploader` with client-side duration extraction & 5 MB parallel chunk uploads (`>10 MB`); `<10s` 360p ultrafast proxy (`95 ms` seek); 8 kHz waveforms; WebP filmstrips; `-movflags +faststart` export. | [video_editing](video_editing/README.md) |
| **LMS, Quizzes & Digital Library** | Coursework & timed quizzes with `visibilitychange`/`blur`/fullscreen anti-cheating (`tab_switch_count`); magic-byte MIME validation; curriculum `MaterialUnit` folders; HTTP 206 Range & access-hardened HLS video streaming. | [assignments](assignments/README.md) · [course_materials](course_materials/README.md) · [videos](videos/README.md) |
| **Hybrid Syllabus RAG AI** | Grounded Q&A over uploaded course PDFs/notes (`Ask`, `Explain`, `Summarize`, `Quiz`, `Revision`); supports Google Gemini (`gemini-embedding-001` + SSE) & local Ollama (`nomic-embed-text` + `phi`); 30s circuit breaker & instructor guardrails. | [rag_assistant](rag_assistant/README.md) |
| **Enterprise Admin Control Center** | `Ctrl+K` global command palette; 7-flag `AdminRole` RBAC; immutable `AdminAuditTrail` with visual JSON diffs; 3-step Celery CSV importer; live health dashboard; targeted WebSocket announcements; CSV & ReportLab PDF reports. | [accounts](accounts/README.md) · [common](common/README.md) |

---

## 🏛️ On-Premise Deployment & Data Sovereignty

EduMi runs directly inside a campus **Local Area Network (LAN)** or sovereign private data center:

```
                  ┌──────────────────────────────────────────────┐
                  │    Institute Local Server (Server Room/Lab)  │
                  │   (Ubuntu 22.04/24.04 LTS or Windows 10/11)  │
                  │                                              │
                  │   • PostgreSQL 15+ (with SQLite3 Fallback)   │
                  │   • LiveKit WebRTC SFU (:7880/:7881/:7882)   │
                  │   • Nginx + Daphne ASGI Pool (:8002–:8007)   │
                  │   • Camera AI Gateway (:8008) & Celery Fleet │
                  │   • Redis 7 (Channels, Cache & Task Broker)  │
                  └──────────────────────┬───────────────────────┘
                                         │
             ┌───────────────────────────┼───────────────────────────┐
             │       Campus Gigabit LAN / Wi-Fi Access Points        │
             │                     (192.168.x.x)                     │
    ┌────────▼────────┐         ┌────────▼────────┐         ┌────────▼────────┐
    │ Student Devices │         │ Teacher Laptops │         │ Campus RTSP /   │
    │ (Phones / PCs)  │         │ (Live Classes)  │         │ Mobile Cameras  │
    └─────────────────┘         └─────────────────┘         └─────────────────┘
```

1. **Zero External Bandwidth for Campus Classes:** WebRTC streams and classroom RTSP feeds stay inside the LAN. Classes continue seamlessly even during ISP outages.
2. **Regulatory Privacy Compliance:** Biometrics, grades, and recordings stay on campus premises (DPDP Act 2023, FERPA, GDPR).
3. **Zero Per-Seat Licensing Fees:** Scale from 100 to 5,000+ students without recurring per-user SaaS charges.

---

## 🏗️ System Architecture Overview

```mermaid
flowchart TD
    Client["Client Browsers & RTSP/Mobile Cameras<br/>(WebRTC, WSS, HTTPS, RTSP/MJPEG)"]
    Nginx["Nginx Reverse Proxy & SSL Termination<br/>(Ports 80 / 443 — Gzip/Brotli, X-Accel-Redirect, Rate Limits)"]
    Daphne["Daphne ASGI Application Core<br/>(:8002 Dev | :8002–:8007 Prod Pool)"]
    LiveKit["LiveKit WebRTC SFU<br/>(:7880 WS, :7881 TCP, :7882 UDP)"]
    CamGW["Camera Gateway Microservice<br/>(Daphne ASGI :8008 — OpenCV + MJPEG + Headcount)"]
    Celery["Celery 5.3 Workers & Beat<br/>(FFmpeg NLE, Transcoding, RAG, Health Probes)"]
    Redis[("Redis 7<br/>(Channels, Broker, Cache, Sessions)")]
    DB[("PostgreSQL 15+ Primary<br/>(Auto-Fallback to SQLite3)")]

    Client -->|HTTPS / WSS| Nginx
    Client -->|WebRTC RTP/RTCP :7882 UDP| LiveKit
    Client -->|RTSP / HTTP Streams| CamGW
    Nginx -->|"/" & "/ws/"| Daphne
    Nginx -->|"/livekit-proxy/"| LiveKit
    Nginx -->|"/cameras/*/feed/"| CamGW
    Daphne <--> Redis
    Daphne <--> DB
    Daphne -->|Task Dispatch| Redis
    Redis --> Celery
    Celery --> DB
    CamGW --> DB
```

> For the complete 5-tier blueprint, sequence diagrams, and 63-model Entity-Relationship diagram, see [`docs/SYSTEM_ARCHITECTURE.md`](docs/SYSTEM_ARCHITECTURE.md).

---

## 🧰 Technology Stack

| Layer | Technologies |
|---|---|
| **Backend & ASGI** | Python 3.11+, Django 4.2.9 LTS, Daphne 4.0+, Django Channels 4.0+, `channels-redis` |
| **Real-Time Media** | LiveKit WebRTC SFU (`livekit-api`), WebSockets (`ws://` / `wss://`), 3-Layer SVC Simulcast |
| **Computer Vision & AI** | `opencv-python-headless` 4.8+, YuNet ONNX, SFace ONNX (128-D), MiniFASNetV2 ONNX, HOG + Haar Cascades, `face-api.js` |
| **Multimedia Engine** | FFmpeg 6.0+ & FFprobe (`libx264`, `libx265`, `h264_nvenc`/`qsv`/`amf`, HLS), Pillow 10+ (WebP) |
| **Task Queue & Cache** | Celery 5.3+ (threads pool & Beat scheduler), Redis 7 (`django-redis`) |
| **Persistence** | PostgreSQL 15+ (`psycopg2-binary`, `dj-database-url`) with automated SQLite3 fallback |
| **Frontend & Assets** | Semantic HTML5, Role-Isolated CSS/JS Bundles, Django Compressor (`rcssmin`, `rjsmin`), WhiteNoise, Hotwired Turbo 8 |
| **AI / RAG & Docs** | Google Gemini API (`gemini-embedding-001` / SSE LLM), Ollama (`nomic-embed-text`, `phi`), `pypdf`, `python-docx`, `reportlab` |
| **Security** | `cryptography` (Fernet AES-128-CBC + HMAC-SHA256), SHA-256 OTP hashing, Magic-Byte validators, Nginx host/rate-limit shields |

---

## 📋 Prerequisites & System Requirements

| Requirement | Minimum Version | Notes |
|---|---|---|
| **Operating System** | Ubuntu 20.04/22.04/24.04 LTS, Debian 11/12, or Windows 10/11 | Ubuntu recommended for production (`deploy.sh`) |
| **Python** | `3.11+` | With `pip` and `venv` |
| **FFmpeg & FFprobe** | `6.0+` | On `PATH` or configured via `FFMPEG_BINARY` / `FFPROBE_BINARY` |
| **Redis Server** | `6.0+` / `7.0+` | Required for Celery queues, cache, and Channels in production |
| **LiveKit Server** | `1.5+` | Binary placed in `livekit-bin/` (see [`livekit-bin/README.md`](livekit-bin/README.md)) or Docker |
| **Database** | PostgreSQL `14+` / `15+` | Recommended for multi-user production; falls back to SQLite3 in dev |

---

## 🚀 Quick Start & Deployment

### 1. Clone & Configure Environment
```bash
git clone https://github.com/GAuravgiy87/Edumi2.git
cd Edumi2
```

Copy `.env.example` to `.env`:
```powershell
# Windows PowerShell:
Copy-Item .env.example .env
```
```bash
# Linux / macOS:
cp .env.example .env
```

Generate a valid Fernet encryption key for `FACE_ENCRYPTION_KEY`:
```bash
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

### 2. Python Virtual Environment & Database Setup
```powershell
# Windows PowerShell:
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install --upgrade pip
pip install -r requirements.txt
python manage.py migrate
python manage.py createsuperuser
```
```bash
# Linux / macOS:
python3 -m venv venv
source venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
python manage.py migrate
python manage.py createsuperuser
```

### 3. Launch Options

#### Option A: One-Click Windows Launcher (Development & LAN Testing)
`start_app.ps1` (or double-clicking `start_app.bat`) releases stale ports (`8002, 8003, 8008, 7880, 7881, 7882`), detects your LAN IP, updates `config/livekit.yaml`, runs migrations, runs `collectstatic` + `compress --force`, starts LiveKit, `streaming_service/serve.py` (`:8008`), and Celery worker, and boots Daphne SSL on `:8002`:
```powershell
.\start_app.ps1
```
- **Local URL:** `https://localhost:8002`
- **LAN URL:** `https://<YOUR-LAN-IP>:8002`

#### Option B: Single-File Ubuntu Production Deployment
`deploy.sh` installs system packages, PostgreSQL, Redis, Nginx, LiveKit, systemd units (`edumi-livekit`, `edumi-camera`, `edumi-celery`, `edumi-auth`..`edumi-video`), and SSL certificates:
```bash
sudo bash deploy.sh --domain edumi.yourcollege.ac.in --email admin@yourcollege.ac.in
# Add --letsencrypt for a public Let's Encrypt certificate
```

#### Option C: Docker Compose Stack
`docker-compose.yml` orchestrates `db`, `redis`, `livekit`, `web`, `streaming_service`, `celery`, and `nginx`:
```bash
docker compose up -d --build
```

---

## ⚙️ Configuration & Environment Variables

Key parameters loaded from `.env` by [`edumi_core/settings.py`](edumi_core/settings.py) (see [`.env.example`](.env.example)):

| Variable | Example / Default | Purpose |
|---|---|---|
| `SECRET_KEY` | *(Required)* | Django cryptographic signing seed |
| `DEBUG` | `False` | Must be `False` in production |
| `ALLOWED_HOSTS` | `localhost,127.0.0.1` | Permitted hostnames (LAN IPs are auto-appended at boot) |
| `DATABASE_URL` | `postgres://edumi_admin:pass@127.0.0.1:5432/edumi_db` | PostgreSQL DSN (auto-falls back to `database/db.sqlite3` if unreachable) |
| `REDIS_URL` | `redis://127.0.0.1:6379/0` | Redis URL for cache, Celery broker, and Channels |
| `LIVEKIT_URL` | `wss://<DOMAIN>/livekit-proxy` | Client-facing WebRTC signaling URL |
| `LIVEKIT_INTERNAL_URL` | `ws://127.0.0.1:7880` | Internal LiveKit WebSocket endpoint |
| `LIVEKIT_INTERNAL_HTTP_URL` | `http://127.0.0.1:7880` | Internal LiveKit REST API endpoint |
| `LIVEKIT_API_KEY` | *(Required)* | LiveKit API key matching `config/livekit.yaml` |
| `LIVEKIT_API_SECRET` | *(Required, 32+ chars)* | LiveKit HMAC secret matching `config/livekit.yaml` |
| `FACE_ENCRYPTION_KEY` | *(Required Fernet Base64 Key)* | Key for encrypting 128-D facial embeddings (`StudentFaceProfile`) |
| `FACE_MATCH_THRESHOLD` | `0.50` | Maximum normalized distance for SFace face matching |
| `FACE_PRESENCE_DURATION` | `30` | Seconds required for verified presence tracking |
| `CAMERA_SERVICE_PORT` | `8008` | Port bound by `streaming_service/serve.py` |
| `CAMERA_SERVICE_URL` | `http://127.0.0.1:8008` | Internal URL for Django-to-Camera-Gateway calls |
| `CAMERA_SERVICE_SECRET` | *(32-char secret)* | HMAC-SHA256 shared secret authenticating internal camera API calls |
| `FFMPEG_BINARY` / `FFPROBE_BINARY` | `ffmpeg` / `ffprobe` | Paths to FFmpeg & FFprobe (auto-detects WinGet installs on Windows) |
| `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `DEFAULT_DOMAIN` | `smtp.gmail.com` / `587` | SMTP credentials and base domain for OTP & notification emails |
| `GEMINI_API_KEY` / `GEMINI_MODEL` | *(Optional)* | Google Gemini API credentials for cloud RAG embeddings & SSE LLM |
| `AI_LLM_URL`, `AI_MODEL_NAME`, `AI_EMBEDDING_URL`, `AI_EMBEDDING_MODEL`, `AI_LLM_BEARER_TOKEN` | *(Optional)* | Local Ollama or Cloudflare Tunnel LLM/embedding endpoints for RAG |

---

## 🔢 Microservices & Port Matrix

| Service | Port(s) | Protocol | Purpose |
|---|---|---|---|
| **Nginx Reverse Proxy** | `80`, `443` | HTTP → HTTPS / WSS | TLS termination, static/media serving (`X-Accel-Redirect`), rate limiting, forged Host drop (`444`) |
| **Daphne (Main ASGI)** | `8002` *(Dev)* / `8002–8007` *(Linux Pool)* | HTTPS / HTTP / WSS | Core Django application, REST APIs, and Channels WebSockets (`edumi-auth`..`edumi-video`) |
| **Daphne Camera Gateway** | `8008` | HTTP / HTTPS | Isolated `streaming_service/serve.py` for OpenCV RTSP/mobile decoding, MJPEG & headcounts |
| **LiveKit Signaling** | `7880` | HTTP / WS | WebRTC room signaling, token validation, participant management |
| **LiveKit RTC Media** | `7881` (TCP) / `7882` (UDP) | TCP / UDP | WebRTC ICE/TCP fallback and primary RTP/RTCP media transport |
| **LiveKit UDP Media Range** | `50000–50200` | UDP | High-concurrency WebRTC peer media ports (Docker / production) |
| **Redis Server** | `6379` | TCP | Channel layers, Celery broker/results, session cache, rate limiting |
| **PostgreSQL Database** | `5432` | TCP | Primary relational database |
| **Ollama (Optional Local AI)** | `11434` | HTTP | Local `nomic-embed-text` embeddings & `phi` LLM inference for `rag_assistant` |

---

## 🧪 Developer Onboarding & Diagnostic Utilities

New developers can bootstrap a realistic campus environment, verify health, and run the full test suite in minutes (see [`docs/DEVELOPER_GUIDE.md`](docs/DEVELOPER_GUIDE.md) for a complete walkthrough):

1. **Seed Realistic Demonstration Dataset:**
   ```bash
   # Seeds 3 Admins, 8 Teachers, 60 Students, 10 Courses, 30 Sessions,
   # attendance records, submissions, and 45 audit logs (default password: Demo@1234):
   python manage.py seed_demo_data --clean-test-users
   ```

2. **Run System Checks & Full 205-Test Suite:**
   ```bash
   python manage.py check
   python manage.py test --verbosity=1
   ```
   *(Verified baseline: **205/205 tests passing** across `accounts` [103], `common` [50], `video_editing` [20], `meetings` [9], `attendance` [7], `cameras` [6], `assignments` [4], `rag_assistant` [4], and `videos` [2].)*

3. **Run Periodic Celery Beat Scheduler (Worker Health Probes):**
   ```bash
   celery -A edumi_core beat -l info
   ```

4. **Maintenance Management Commands & Helper Scripts:**
   ```bash
   python manage.py audit_identity_duplicates      # Check duplicate student/employee IDs
   python manage.py check_classroom_instructors    # Verify classroom teacher integrity
   python manage.py cleanup_face_photos            # Purge legacy raw face photos
   python manage.py cleanup_engagement_logs        # Prune old engagement snapshots
   python scripts/test_smtp.py user@college.ac.in --verbose
   python scripts/generate_ssl_cert.py
   ```
   ```powershell
   # Windows firewall & self-signed cert helpers:
   .\scripts\allow_firewall.ps1
   .\scripts\trust_ssl_cert.ps1
   ```

5. **Live Health Check:**
   ```bash
   curl -k https://localhost:8002/health/
   ```

---

## 📁 Repository Structure

```
Edumi2/
├── edumi_core/          # Core Django settings, ASGI/WSGI routing, middleware, Celery & Beat -> edumi_core/README.md
├── common/              # Compression service, RBAC AdminRole, AuditTrail, health, validators  -> common/README.md
├── accounts/            # IAM, Auth, OTP, RBAC, Admin Control Center, messaging, alerts   -> accounts/README.md
├── academics/           # Classroom & ClassroomMembership core academic models              -> academics/README.md
├── course_materials/    # Digital library (app_label: library), units & RAG chunks          -> course_materials/README.md
├── meetings/            # LiveKit WebRTC classrooms, host controls, encrypted chat          -> meetings/README.md
├── attendance/          # YuNet + SFace biometrics, liveness, async face worker, engagement -> attendance/README.md
├── cameras/             # Unified RTSP & mobile cameras, FFmpeg recording, head counting    -> cameras/README.md
├── streaming_service/   # Standalone Daphne ASGI camera gateway microservice (Port 8008)    -> streaming_service/README.md
├── video_editing/       # Modular in-browser multi-track NLE studio & FFmpeg compiler       -> video_editing/README.md
├── videos/              # Lecture video catalog, multi-quality HLS & Range streaming        -> videos/README.md
├── assignments/         # Homework submissions, magic-byte checks, anti-cheat quizzes       -> assignments/README.md
├── rag_assistant/       # Hybrid Gemini/Ollama RAG AI study assistant (rag_workspace)       -> rag_assistant/README.md
├── monitoring/          # Celery Beat worker health checks & email/Slack alerting           -> monitoring/README.md
├── docs/                # System architecture, full software report & developer guide       -> docs/
├── config/              # Microservice configurations (livekit.yaml)
├── livekit-bin/         # LiveKit SFU server binary (git-ignored)                         -> livekit-bin/README.md
├── models/              # ONNX AI models (YuNet, SFace, MiniFASNetV2 + int8 variants)
├── nginx/               # Production Nginx reverse proxy configuration (nginx.conf)
├── scripts/             # SSL cert gen, firewall, SMTP test, Let's Encrypt & update scripts
├── static/              # Role-isolated CSS/JS bundles, video NLE modules, vendor models
├── templates/           # Semantic HTML5 templates, layouts, reusable admin/UI components
├── deploy.sh            # Master Ubuntu Server deployment orchestrator
├── docker-compose.yml   # Multi-container production Docker Compose stack
├── Dockerfile           # Python 3.11 production container image
├── start_app.bat        # Double-click Windows launcher wrapper
├── start_app.ps1        # Unified PowerShell microservice orchestrator
└── requirements.txt     # Python dependencies
```

---

## 👥 User Roles & Granular RBAC

EduMi enforces a 3-tier user model (`admin`, `teacher`, `student`) combined with a **7-flag granular `AdminRole` matrix** (`manage_users`, `manage_courses`, `manage_sessions`, `view_audit`, `manage_settings`, `manage_cameras`, `export_data`):

```
                      ┌──────────────────────────────────────────────┐
                      │          Super Admin (Full Access)           │
                      │         (All 7 AdminRole Flags True)         │
                      └──────────────────────┬───────────────────────┘
                                             │
         ┌───────────────────────────────────┼───────────────────────────────────┐
         │                                   │                                   │
┌────────▼──────────────┐         ┌──────────▼──────────┐             ┌──────────▼──────────┐
│    Academic Admin     │         │ Attendance Auditor  │             │      IT Admin       │
├───────────────────────┤         ├─────────────────────┤             ├─────────────────────┤
│• manage_courses       │         │• view_audit         │             │• manage_cameras      │
│• manage_sessions      │         │• export_data        │             │• manage_settings     │
│• manage_users         │         │• Attendance Reports │             │• view_audit         │
│• export_data          │         │• Review Biometrics  │             │• System Health      │
└───────────────────────┘         └─────────────────────┘             └─────────────────────┘
         │                                   │                                   │
         └───────────────────────────────────┼───────────────────────────────────┘
                                             │
                        ┌────────────────────┴────────────────────┐
                        │                                         │
          ┌─────────────▼─────────────┐             ┌─────────────▼─────────────┐
          │          Teacher          │             │          Student          │
          │  • Create Classrooms      │             │  • Join Approved Classes  │
          │  • Host LiveKit Rooms     │             │  • Complete Face Setup    │
          │  • Manage Materials & RAG │             │  • Attend Live Sessions   │
          │  • Assignments & Quizzes  │             │  • Submit Work & Quizzes  │
          │  • Video Editing Studio   │             │  • Watch Lectures & RAG   │
          └───────────────────────────┘             └───────────────────────────┘
```

---

## 🔒 Security, Privacy & Biometric Hardening

- **Encrypted Biometric Embeddings:** 128-D SFace vectors are encrypted at rest via Fernet (`AES-128-CBC` + `HMAC-SHA256`) with SHA-256 integrity checksums and registration compliance checks.
- **Anti-Spoofing & Liveness:** ROI grayscale variance (`MIN_LIVENESS_VARIANCE = 4.0`) and multi-frame motion differential (`MIN_MOTION_DIFF = 1.0`) block printed photos and screen replays.
- **Encrypted Chat & Secrets:** `EncryptedTextField` (`ENC:` prefix, Fernet) transparently encrypts in-meeting chat (`MeetingChat`) at rest.
- **Magic-Byte Upload Inspection:** `common/validators.py` verifies binary headers (`%PDF`, `PK\x03\x04`, JPEG/PNG/GIF/WebP, MP4/MKV/WebM/AVI) and rejects disguised executables (`MZ`, `\x7fELF`, scripts).
- **Brute-Force Rate Limiting:** `accounts/ratelimit.py` protects registration, login/password reset, and OTP resend routes with cache-backed throttling (`HTTP 429`), reinforced by Nginx `limit_req` zones.
- **Bounded Streaming & Path Containment:** `common/media_views.py` caps HTTP 206 streaming chunks to 1 MB (`MAX_SERVE_CHUNK = 1048576`) and enforces `safe_join` + traversal guards on every media and HLS endpoint.

---

## 📄 License & Maintainers

**Copyright (c) 2026 EduMi Systems. All Rights Reserved.**

This software is licensed under the **EduMi Commercial Enterprise Software License Agreement**. See [`LICENSE`](LICENSE) for terms, conditions, and usage restrictions.

### Project Authors & Core Maintainers
- **Gaurav Singh** ([@GAuravgiy87](https://github.com/GAuravgiy87))
- **Tarun Kumar** ([@tarunkumar-sys](https://github.com/tarunkumar-sys))
