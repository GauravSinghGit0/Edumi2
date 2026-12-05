# 🏛️ EduMi — Enterprise System Architecture & Engineering Blueprint

> **System Designation:** EduMi Academic Operating System  
> **Architecture Version:** 3.1.0 (Current Production Enterprise Release)  
> **Primary Technology Stack:** Python 3.11+, Django 4.2.9 LTS (ASGI / Daphne), LiveKit WebRTC SFU, OpenCV DNN (YuNet + SFace), FFmpeg 6+, Redis 7, PostgreSQL 15+ (with SQLite3 Resilient Fallback), Celery 5.3 + Beat, Django Compressor + Hotwired Turbo 8  
> **Coursework & Compliance:** SIV864 / CSM 011 Special Module on Multimedia Processing & Communication (DEI & IIT Delhi) | DPDP Act (2023) | FERPA | GDPR  
> **Repository:** `d:\Edumi2` | **Status:** Production Ready | 205/205 Tests Passing (100% OK)
> **Related Docs:** [Main README](../README.md) · [Full Software Report](EDUMI_FULL_SOFTWARE_REPORT.md) · [Developer Onboarding Guide](DEVELOPER_GUIDE.md)

---

## 📑 Master Architecture Table of Contents

1. [Executive Architectural Summary & System Philosophy](#1-executive-architectural-summary--system-philosophy)
2. [Global 5-Tier System Architecture](#2-global-5-tier-system-architecture)
3. [Network & Communications Topology](#3-network--communications-topology)
4. [Subsystem Deep-Dive & Modular Architecture (All Modules)](#4-subsystem-deep-dive--modular-architecture-all-modules)
   - 4.1 [Core ASGI Routing, Gateway & Middleware (`edumi_core/`)](#41-core-asgi-routing-gateway--middleware-edumi_core)
   - 4.2 [Identity, Authentication & RBAC Lifecycle (`accounts/`)](#42-identity-authentication--rbac-lifecycle-accounts)
   - 4.3 [Academics, Real-Time WebRTC Virtual Classrooms & Library (`academics/`, `meetings/`, `course_materials/`)](#43-academics-real-time-webrtc-virtual-classrooms--library-academics-meetings-course_materials)
   - 4.4 [AI Facial Biometrics & Engagement Telemetry (`attendance/`)](#44-ai-facial-biometrics--engagement-telemetry-attendance)
   - 4.5 [Smart Classroom & Studio Camera Ingestion (`cameras/`, `streaming_service/`)](#45-smart-classroom--studio-camera-ingestion-cameras-streaming_service)
   - 4.6 [In-Browser Non-Destructive Video Editing Studio (`video_editing/`)](#46-in-browser-non-destructive-video-editing-studio-video_editing)
   - 4.7 [Video Lecture Library & Progressive Streaming (`videos/`)](#47-video-lecture-library--progressive-streaming-videos)
   - 4.8 [Academic LMS & Anti-Cheating Surveillance (`assignments/`)](#48-academic-lms--anti-cheating-surveillance-assignments)
   - 4.9 [On-Premise AI Knowledge Base & RAG Assistant (`rag_assistant/`)](#49-on-premise-ai-knowledge-base--rag-assistant-rag_assistant)
   - 4.10 [Unified Compression Engine & Transcoding Pipeline (`common/`)](#410-unified-compression-engine--transcoding-pipeline-common)
   - 4.11 [Administrative Governance, Audit & Telemetry Control Center (`accounts/`, `common/`, `monitoring/`)](#411-administrative-governance-audit--telemetry-control-center-accounts-common-monitoring)
5. [Data Architecture & Dual-Database Resilience](#5-data-architecture--dual-database-resilience)
6. [System-Wide Entity-Relationship Architecture (63 ORM Models)](#6-system-wide-entity-relationship-architecture-63-orm-models)
7. [End-to-End System Data Flows & Sequence Diagrams](#7-end-to-end-system-data-flows--sequence-diagrams)
8. [Security, Cryptography & Privacy Architecture](#8-security-cryptography--privacy-architecture)
9. [Deployment Topology, Microservice Port Matrix & Hardware Sizing](#9-deployment-topology-microservice-port-matrix--hardware-sizing)
10. [Verification, Diagnostics & System Telemetry](#10-verification-diagnostics--system-telemetry)

---

## 1. Executive Architectural Summary & System Philosophy

### 1.1 The Institutional Paradigm Shift
Academic institutions operate under extreme operational friction when managing disparate commercial SaaS software:
- **Cloud Licensing Drain:** Zoom/Teams ($15–$30/seat/month), Canvas/Blackboard LMS, commercial cloud video editors (Adobe/Canva), and proprietary biometric turnstiles impose crippling annual subscription overheads.
- **Biometric & Data Sovereignty Violations:** Relinquishing student facial biometrics, examination logs, and classroom lectures to multi-tenant public clouds violates the Indian **Digital Personal Data Protection (DPDP) Act of 2023**, the United States **FERPA**, and European **GDPR** mandates.
- **Campus Network Constraints:** In developing and rural regions, external Internet connections suffer from low uplink throughput ($< 400\text{ kbps}$) and packet loss ($> 4\%$), while the campus Local Area Network (Gigabit Ethernet and Wi-Fi 6) possesses high bandwidth and ultra-low jitter.

**EduMi** is engineered as a unified, self-hosted, on-premise **Academic Operating System (AOS)**. It consolidates synchronous WebRTC conferencing, AI facial biometric attendance, automated physical camera ingestion, anti-cheating LMS coursework, an in-browser timeline video editor, and local RAG intelligence into a single cohesive, high-performance platform.

```
       TRADITIONAL FRAGMENTED UNIVERSITY                EDUMI UNIFIED ON-PREMISE AOS
┌───────────────────────────────────────────────┐     ┌───────────────────────────────────────────────┐
│ • Zoom / Google Meet (Per-Seat Cloud License) │     │                                               │
│ • Canvas / Blackboard LMS (External Cloud)    │     │       EduMi Academic Operating System         │
│ • Turnstile Biometric Readers (Proprietary)   │ ──> │                                               │
│ • Hikvision Closed NVR Hardware Boxes         │     │  • 100% On-Premise LAN Data Sovereignty       │
│ • Adobe Premiere / Canva (Cloud Subscriptions)│     │  • Zero Per-Seat Licensing Fees               │
│ • Third-Party Cloud AI LLMs (Hallucinations)  │     │  • End-to-End Privacy-Preserving Biometrics   │
└───────────────────────────────────────────────┘     │  • Domain-Adaptive Multimedia Compression     │
                                                      │  • Sub-Second Real-Time WebRTC (LiveKit)      │
                                                      │  • Native Browser Non-Destructive Video NLE   │
                                                      │  • Local Grounded Syllabus RAG Workspace      │
                                                      └───────────────────────────────────────────────┘
```

### 1.2 Core Architectural Principles

1. **Absolute Data Sovereignty (Zero Cloud Leakage):**  
   EduMi runs entirely on on-premise bare-metal servers or private campus clouds. Video conferences, facial biometric embeddings, surveillance streams, and examination submissions never leave the institution's physical firewall. Even during a complete campus internet outage, all internal lectures, camera streams, and attendance checks execute without interruption over the local subnet.

2. **Decoupled Asynchronous Monolith + Edge Microservices:**  
   EduMi couples an asynchronous Django 4.2.9 ASGI application core with purpose-built edge microservices:
   - **Daphne ASGI Monolith:** Manages HTTP requests, business logic, ORM transactions, and WebSocket connections (`ws://`, `wss://`).
   - **LiveKit WebRTC SFU:** Offloads real-time media packets via selective forwarding with zero server transcoding overhead.
   - **Daphne Camera AI Gateway (`streaming_service/`):** Isolates heavy OpenCV RTSP video decoding, async MJPEG streaming, and headcount computer vision from the core ASGI event loop on port `8008`.
   - **Celery Distributed Worker Fleet:** Executes heavy asynchronous transcoding, proxy generation, bulk CSV onboarding, thumbnail rendering, and scheduled worker health monitoring (`monitoring/`) without stalling user-facing request threads.

3. **Domain-Adaptive Multimedia Compression Pipeline:**  
   A centralized `EduMiCompressionService` applies empirical codecs matched to operational constraints:
   - *UI Avatars & Thumbnails:* WebP (`q70–q80`, Lanczos downsampling) $\implies$ **35%–50% storage reduction** over baseline JPEG.
   - *Lecture Archival Storage:* H.265 (HEVC) CRF 28/32 fast $\implies$ **>50% disk storage savings**, doubling 1 TB hard drive capacity from 20 to 42+ days of continuous lecture capture.
   - *Timeline Video Scrubbing Proxies:* H.264 360p ultrafast (`crf=30`, `-g 15`) $\implies$ **95 ms seeking latency** on low-spec teacher laptops.
   - *Rural Low-Bitrate WebRTC:* 3-Layer Scalable Video Coding (SVC) simulcast $\implies$ **0.0% video freeze** down to 250 kbps.
   - *Master Web Publishing:* FastStart MP4 containerization (`-movflags +faststart`) $\implies$ instant progressive playback.

4. **Biometric Privacy-by-Design:**  
   Enrollment student photographs are processed strictly in volatile memory using Apache 2.0-licensed **YuNet** (detection) and **SFace** (128-dimensional embedding extraction) neural networks. Raw facial photos are purged from disk immediately after vector extraction. Vectors are encrypted at rest with **Fernet (AES-128-CBC + HMAC-SHA256)** and verified via Euclidean and Cosine hypersphere geometry.

5. **Self-Healing Dual-Database Resilience:**  
   EduMi pairs an enterprise PostgreSQL 15+ production database with an automated local SQLite3 fallback engine. The system actively probes PostgreSQL connectivity; if the server is offline or network routes drop, it fails over to local SQLite with zero downtime, guarded by `DatabaseErrorMiddleware` against concurrency lockouts.

---

## 2. Global 5-Tier System Architecture

EduMi is structured into five distinct, decoupled architectural tiers designed for high concurrency, zero-downtime fault isolation, and sub-second media delivery:

![EduMi System Architecture Diagram](../static/images/edumi_architecture.svg)

```mermaid
flowchart TD
    %% TIER 1: CLIENT LAYER
    subgraph TIER_1 ["Tier 1: Client Presentation Layer (Cross-Platform)"]
        BrowserStudent["Student Browser / Mobile Device<br/>(Chrome / Safari / Firefox)"]
        BrowserTeacher["Teacher Laptop / Studio Podium<br/>(Classroom Control & Video NLE)"]
        BrowserAdmin["Administrator Workstation<br/>(System Telemetry & User Audit)"]
        MobileCam["Teacher Smartphone Camera<br/>(IP Webcam / DroidCam - RTSP)"]
        RTSPCam["Campus Overhead IP Cameras<br/>(H.264 / H.265 RTSP Streams)"]
    end

    %% TIER 2: EDGE & INGRESS PROXY LAYER
    subgraph TIER_2 ["Tier 2: Edge & Ingress Proxy Layer"]
        Nginx["Nginx Reverse Proxy & SSL Termination<br/>(Ports 443 / 8002 HTTPS & WSS)"]
        StaticCache["Static & WebP Asset Cache<br/>(WhiteNoise Offline Manifest Storage)"]
    end

    %% TIER 3: CORE APPLICATION & REALTIME LAYER
    subgraph TIER_3 ["Tier 3: Core Application & Real-Time ASGI Monolith"]
        Daphne["Daphne ASGI Server<br/>(Port 8002 — Twisted Engine)"]
        DjangoCore["Django 4.2.9 LTS Application Core<br/>(Business Logic & Identity Control)"]
        ChannelLayers["Django Channels 4.0<br/>(WebSocket Consumer Protocols)"]
        AppModules["Core Business Apps:<br/>accounts | academics | course_materials | meetings<br/>attendance | cameras | assignments | videos | video_editing | rag_assistant"]
    end

    %% TIER 4: EDGE MICROSERVICES & WORKERS
    subgraph TIER_4 ["Tier 4: Edge Microservices & Asynchronous Engines"]
        LiveKit["LiveKit WebRTC SFU Server<br/>(Ports 7880 Signaling / 7881 TCP / 7882 UDP)"]
        CameraGateway["Camera Gateway Service<br/>(Daphne ASGI — Port 8008 — HMAC Secured)"]
        CeleryFleet["Celery 5.3 Distributed Workers<br/>(Multi-threaded Task Execution + Health Beat)"]
        OpenCVEngine["OpenCV DNN & CV Engine<br/>(YuNet + SFace + HOG/Haar Fusion)"]
        FFmpegEngine["Unified Compression Engine<br/>(FFmpeg 6+ / Dynamic GOP Chunk Transcoder)"]
        RagAIEngine["Hybrid RAG AI Engine<br/>(Google Gemini / Ollama nomic-embed-text + phi)"]
    end

    %% TIER 5: PERSISTENCE & IN-MEMORY LAYER
    subgraph TIER_5 ["Tier 5: Persistence & In-Memory Data Layer"]
        PostgresDB[("Primary Database:<br/>PostgreSQL 15+ Enterprise Tier")]
        SQLiteFallback[("Zero-Downtime Fallback:<br/>Local Resilient SQLite3 Engine")]
        RedisStore[("In-Memory Datastore (Port 6379):<br/>• Redis Channel Layers<br/>• Celery Task Queue Broker<br/>• Sliding-Window Rate Limit Cache")]
        DiskMedia[("Persistent Storage System:<br/>• Encrypted Biometric Vectors<br/>• H.265 Lecture Archives<br/>• 360p Fast Proxies & WebP Sprites")]
    end

    %% INTER-TIER CONNECTIONS
    BrowserStudent & BrowserTeacher & BrowserAdmin -->|HTTPS :443 / :8002| Nginx
    BrowserStudent & BrowserTeacher -->|WSS WebSockets| Nginx
    BrowserStudent & BrowserTeacher -->|WebRTC RTP/RTCP :7882 UDP| LiveKit
    MobileCam & RTSPCam -->|RTSP Feeds| CameraGateway

    Nginx -->|Static File Cache Hits| StaticCache
    Nginx -->|Dynamic HTTP & WSS Traffic| Daphne
    Nginx -->|/livekit-proxy/| LiveKit
    Nginx -->|/camera-service/| CameraGateway

    Daphne --> DjangoCore
    DjangoCore --> ChannelLayers
    DjangoCore --> AppModules

    DjangoCore -->|Health Probe & Queries| PostgresDB
    DjangoCore -.->|Failover on Error| SQLiteFallback
    DjangoCore -->|Session & Cache| RedisStore
    ChannelLayers <-->|Pub/Sub Message Bus| RedisStore

    AppModules -->|Async Job Dispatch| RedisStore
    RedisStore -->|Task Queue Delivery| CeleryFleet
    CeleryFleet --> FFmpegEngine
    FFmpegEngine --> DiskMedia

    CameraGateway --> OpenCVEngine
    CameraGateway --> FFmpegEngine
    AppModules --> OpenCVEngine
    AppModules --> RagAIEngine
```

---

## 3. Network & Communications Topology

### 3.1 Microservice Port & Protocol Matrix

The EduMi ecosystem coordinates six specialized system daemons running over distinct network ports:

| Service / Subsystem | Port | Protocol | Binding Address | Ingress / Internal | Functional Purpose |
|---|---|---|---|---|---|
| **Daphne ASGI Server** | `8002` *(Dev)* / `8002–8007` *(Linux Pool)* | HTTP / HTTPS / WSS | `0.0.0.0` (Dev) / `127.0.0.1` (Prod) | Internal & Ingress | Core application monolith (`edumi-auth`, `edumi-admin`, `edumi-meeting`, `edumi-msg`, `edumi-profile`, `edumi-video`), REST APIs, WebSocket consumers, Django Admin. |
| **Nginx Reverse Proxy** | `80` / `443` | HTTP -> HTTPS / WSS | `0.0.0.0` | Public Ingress | SSL termination, Gzip/Brotli compression, static file caching, `X-Accel-Redirect` (`/internal_media/`), forged Host drop (`444`), rate limiting, reverse proxy routing. |
| **LiveKit SFU (Signaling)** | `7880` | HTTP / WebSocket | `0.0.0.0` | Public & Internal | WebRTC room signaling, client authentication JWT validation, room metadata. |
| **LiveKit SFU (TCP Media)** | `7881` | TCP | `0.0.0.0` | Public Ingress | Fallback WebRTC RTP/RTCP transport for firewalls blocking UDP. |
| **LiveKit SFU (UDP Media)** | `7882` / `50000–50200` | UDP | `0.0.0.0` | Public Ingress | Primary ultra-low latency WebRTC RTP/RTCP audio and video transport. |
| **Camera Gateway Microservice** | `8008` | HTTP / HTTPS (Daphne ASGI) | `0.0.0.0` | Internal / Proxied | Decoupled OpenCV RTSP/mobile stream ingestion, cached async MJPEG proxy, real-time headcount (`streaming_service/serve.py`). |
| **Redis Broker & Cache** | `6379` | TCP | `127.0.0.1` (Localhost) | Internal Only | In-memory message bus for Channels, Celery task queue, sliding-window cache. |
| **PostgreSQL Database** | `5432` | TCP | `127.0.0.1` (Localhost) | Internal Only | Primary ACID relational database storing users, courses, attendance, and metadata. |
| **Ollama Local AI Server** | `11434` | HTTP REST | `127.0.0.1` (Localhost) | Internal Only | Local vector embedding extraction (`nomic-embed-text`) and LLM inference (`phi:latest`), alongside optional Gemini API. |

### 3.2 Ingress Routing & Protocol Multiplexing

All incoming client connections terminate at Nginx (or Daphne directly in local SSL development mode):

```mermaid
sequenceDiagram
    autonumber
    actor Client as User Browser / Device
    participant Nginx as Nginx (:443 / :8002)
    participant Daphne as Daphne ASGI (:8002)
    participant Redis as Redis (:6379)
    participant CamSvc as Camera Service (:8008)
    participant LiveKit as LiveKit SFU (:7880/:7882)

    alt Static or Uploaded Media Request
        Client->>Nginx: GET /static/* or /media/thumbnails/*
        Nginx-->>Client: 200 OK (Served directly from disk / WhiteNoise cache)
    else Standard HTTP Page Request
        Client->>Nginx: GET /student-dashboard/
        Nginx->>Daphne: HTTP Proxy Pass
        Daphne-->>Client: 200 OK HTML (Server-rendered via Django Templates)
    else Real-Time WebSocket Channel
        Client->>Nginx: UPGRADE wss://domain/ws/notifications/
        Nginx->>Daphne: WebSocket Protocol Upgrade
        Daphne->>Redis: Subscribe user to personal & class broadcast groups
        Redis-->>Daphne: Push real-time event
        Daphne-->>Client: WSS Frame: {type: "assignment_due", payload: {...}}
    else Camera Stream Proxy
        Client->>Nginx: GET /cameras/stream/4/
        Nginx->>CamSvc: Forward with X-Camera-Service-Secret HMAC token
        CamSvc-->>Client: 200 OK (Multipart MJPEG byte stream @ 25 fps)
    else Live WebRTC Video Conference
        Client->>Daphne: POST /meetings/meeting/join/ -> Request JWT Token
        Daphne-->>Client: Signed LiveKit JWT Token (Grants: publish, subscribe)
        Client->>LiveKit: Connect WebRTC via :7880 (WS Signaling) & :7882 (UDP RTP/RTCP)
        LiveKit-->>Client: Selective Forwarding: 3-Layer SVC Simulcast (180p / 360p / 720p)
    end
```

### 3.3 Campus LAN vs. Rural Cellular Connectivity

The network architecture is explicitly optimized for asymmetric network conditions:
- **Inside Campus (LAN Gigabit Ethernet & Wi-Fi):** Video conferences connect via direct local UDP on port `7882`. High bitrate 720p 30 fps video streams execute with sub-50ms latency without consuming external ISP internet bandwidth.
- **Outside Campus (Rural 3G/4G Cellular Links):** When client RTCP reports packet loss $> 3\%$ or bandwidth drops $< 300\text{ kbps}$, LiveKit automatically drops downstream subscription to **Layer 1 (180p @ 155–250 kbps)**. If corporate firewalls or carrier-grade NATs block UDP port 7882, the connection automatically falls back to TCP port 7881.

---

## 4. Subsystem Deep-Dive & Modular Architecture (All Modules)

EduMi consists of **11 Django application modules** plus **3 core/edge packages** (`edumi_core/`, `streaming_service/`, `monitoring/`), comprising **57 custom relational models** (**63 total ORM models** including Django built-ins) and **620 registered URL patterns**.

```
Edumi2/
├── edumi_core/        # Core Configuration, ASGI Routing, Feature Flags, Middleware Stack -> edumi_core/README.md
├── accounts/          # Identity Access Management, Granular RBAC, WebP Avatars, OTP    -> accounts/README.md
├── academics/         # Domain-Extracted Course & Classroom Enrollment                  -> academics/README.md
├── course_materials/  # Digital Library & Course Materials (app_label: library)         -> course_materials/README.md
├── meetings/          # LiveKit WebRTC Virtual Classrooms, Host Controls, Encrypted Chat-> meetings/README.md
├── attendance/        # YuNet + SFace Biometric Attendance, Liveness, Async Face Worker -> attendance/README.md
├── cameras/           # Unified RTSP & Mobile Camera Fleet, Recording, Head Counting     -> cameras/README.md
├── streaming_service/ # Standalone Daphne ASGI OpenCV & Async MJPEG Microservice (:8008)-> streaming_service/README.md
├── video_editing/     # Modular In-Browser Multi-Track Timeline Video Editor & FFmpeg NLE-> video_editing/README.md
├── videos/            # Progressive Streaming & Access-Hardened HLS Video Catalog       -> videos/README.md
├── assignments/       # Coursework LMS, Magic-Byte Inspection, Anti-Cheating Quizzes    -> assignments/README.md
├── rag_assistant/     # Hybrid Gemini / Ollama Vector Embeddings & Grounded Syllabus RAG-> rag_assistant/README.md
├── monitoring/        # Celery Beat Worker Health Probes & Alerting                     -> monitoring/README.md
└── common/            # Compression Service, Resilient Sessions, Governance & Telemetry -> common/README.md
```

> **Note:** Every module above includes its own detailed `README.md` covering models, endpoints, architecture, and developer workflows. See the [Main README](../README.md) for quick navigation.

---

### 4.1 Core ASGI Routing, Gateway & Middleware (`edumi_core/`)

The `edumi_core` package serves as the system nucleus, configuring asynchronous protocol routing, resilient database drivers, and security middleware:

```mermaid
flowchart TD
    Req[Incoming Ingress Connection] --> ProtoCheck{"Protocol Type?"}
    ProtoCheck -->|HTTP / HTTPS| HttpHandler["Django ASGI HTTP Handler<br/>edumi_core.asgi.django_asgi_app"]
    ProtoCheck -->|WebSocket WS / WSS| WsHandler["Django Channels URLRouter<br/>livekit_proxy + accounts/attendance/cameras/meetings"]

    HttpHandler --> MW1["SecurityMiddleware (HSTS, SSL, X-Frame)"]
    MW1 --> MW2["WhiteNoiseMiddleware (Gzip / Brotli Static Cache)"]
    MW2 --> MW3["DatabaseErrorMiddleware (Catches SQLite Locks & SessionInterrupted)"]
    MW3 --> MW4["SessionMiddleware (common.sessions.SessionStore)"]
    MW4 --> MW5["CentralizedIdentityMiddleware (Standardized Request Identity)"]
    MW5 --> MW6["SystemPerformanceLoggingMiddleware (Latency, Memory, Attack & Crash Forensics)"]
    MW6 --> ViewExec["View Logic Dispatch & Template Rendering"]
```

#### Key Capabilities & Architecture:
- **Asynchronous Protocol Router (`asgi.py`):** Uses Channels' `ProtocolTypeRouter` to split incoming connections: standard HTTP requests are handed to the core Django ASGI application, while `websocket` connections are routed through `AuthMiddlewareStack` to `LiveKitProxyConsumer` (`/livekit-proxy/`) and modular WebSocket consumers (`meetings`, `attendance`, `accounts`, `cameras`).
- **Resilient Middleware & Session Pipeline (`edumi_core/middleware.py`, `common/sessions.py`):**
  - `DatabaseErrorMiddleware`: Traps `OperationalError: database is locked` exceptions during SQLite fallback mode (returning automated HTTP 503 retry responses) and gracefully recovers from `SessionInterrupted` exceptions by purging stale session cookies.
  - `common.sessions.SessionStore`: Extends `cached_db` to auto-recover from `UpdateError`/`CreateError` race conditions when Redis cache entries outlive database session rows.
  - `CentralizedIdentityMiddleware`: Attaches normalized identity objects to `request.identity`, computing user roles, permissions, active classrooms, and biometric registration statuses.
  - `SystemPerformanceLoggingMiddleware`: Monitors resident memory consumption, request execution time, client IP addresses, attack signatures, and crash forensics, outputting to date-partitioned `logs/<YYYY-MM-DD>/` files (`access.log`, `performance.log`, `security_audit.log`, `activity_audit.jsonl`, `crash_reports.log`).
- **Static Asset & Role-Isolated Bundle Optimization:** Employs `whitenoise.storage.CompressedStaticFilesStorage` alongside **Django Compressor** (`compressor`, `rcssmin`, `rjsmin`), **Hotwired Turbo 8** (`@hotwired/turbo@8.0.5`), and role-isolated CSS/JS bundles (`common.bundle`, `admin.bundle`, `teacher.bundle`, `student.bundle`).

---

### 4.2 Identity, Authentication & RBAC Lifecycle (`accounts/`)

The `accounts` app implements strict role-based access control, cryptographic two-factor email verification, automated in-memory avatar compression, and real-time push alerts.

```mermaid
flowchart LR
    subgraph Auth_Lifecycle ["Authentication & Profile Lifecycle"]
        Reg["User Registration"] --> SendOTP["Generate 6-Digit Code<br/>Store SHA-256 Hash in EmailVerificationOTP"]
        SendOTP --> VerifyOTP{"OTP Matches &<br/>Not Expired (<300s)?"}
        VerifyOTP -->|No| Fail["Reject & Increment Attempts"]
        VerifyOTP -->|Yes| Activate["Activate Account & Create UserProfile"]
        Activate --> AvatarUpload["User Uploads Profile Avatar"]
        AvatarUpload --> WebPComp["In-Memory Pillow Pipeline:<br/>Lanczos Resample (500x500) -> WebP q80"]
        WebPComp --> SaveDB[("Persist to DB (35-65 KB Payload)<br/>75-85% Size Reduction")]
    end
```

#### Key Capabilities & Architecture:
- **Role Hierarchy & Extended Profile (`UserProfile`):** Implements a `OneToOneField` with Django's `auth.User`. Defines three immutable roles: `student`, `teacher`, and `admin`. Governs university roll numbers, department codes, semester levels, bios, and emergency contact details.
- **In-Memory WebP Avatar Compression:** Overrides `UserProfile.save()` to intercept image uploads entirely in RAM. Using Pillow, it downsamples images to a maximum bounding box of $500 \times 500$ via `LANCZOS` resampling, converts the color space to RGB, and encodes to WebP (`quality=80`, `method=4`) into an in-memory `BytesIO` buffer. Raw multi-megabyte JPEGs/PNGs are permanently shrunk to **35–65 KB**, cutting student directory page load sizes by **75%–85%**.
- **Cryptographic Email OTP Lifecycle (`EmailVerificationOTP`):** Issues time-delimited 6-digit numeric OTPs valid for 300 seconds. To protect against database breach token exposure, raw OTPs are hashed using SHA-256 before persistence.
- **Sliding-Window Rate Limiting (`accounts/ratelimit.py`):** Utilizes cache-backed rate-limit windows (`rl:<action>:<ip>`) to throttle registration (`REGISTRATION_RATE_LIMIT = 10` per hour), password reset (`10` per 15 min), and verification resend (`5` per 15 min), returning HTTP 429 with `Retry-After`.
- **WebSocket Push Notifications (`consumers.py`):** Binds active user browser sessions to unique WebSocket groups (`user_<id>`), instantly pushing real-time assignment alerts, grade publications, and system announcements.

---

### 4.3 Academics, Real-Time WebRTC Virtual Classrooms & Library (`academics/`, `meetings/`, `course_materials/`)

Academic course organization (`academics/`) and digital study libraries (`course_materials/`, `app_label='library'`) were domain-extracted from `meetings/` in Phase 1B while retaining physical database tables (`meetings_classroom`, `meetings_classroommembership`, `meetings_materialunit`, `meetings_studymaterial`, `meetings_materialchunk`, `meetings_materialbookmark`) for zero-downtime compatibility. The `meetings` module remains the synchronous collaboration powerhouse of EduMi, coupling LiveKit SFU media forwarding with comprehensive teacher administrative governance.

```mermaid
sequenceDiagram
    autonumber
    actor Teacher as Teacher (Classroom Host)
    participant Django as Django Monolith (:8002)
    participant LK as LiveKit WebRTC SFU (:7880/:7882)
    actor Student as Student (Class Participant)

    Teacher->>Django: Launch Virtual Meeting (POST /meetings/create/)
    Django->>LK: Generate Host JWT Token (Grants: room_admin, publish, subscribe)
    Teacher->>LK: Establish WebRTC PeerConnection (Publish 720p Camera + Mic)

    Student->>Django: Join Classroom (POST /meetings/join/<code-or-id>/)
    Django->>Django: Verify Biometric Attendance & Enrollment
    Django->>LK: Generate Student JWT Token (Grants: subscribe, can_publish=conditional)
    Student->>LK: Establish WebRTC PeerConnection

    Note over Student,LK: 3-Layer SVC Simulcast Active
    LK-->>Student: Deliver Adaptive Layer (180p @ 250k / 360p @ 400k / 720p @ 1200k)

    Teacher->>Django: Action: Global Mute All (POST /meetings/controls/)
    Django->>LK: Dispatch Room Command: Mute all participant audio tracks
    LK-->>Student: Enforce track mute on client WebRTC receiver

    Teacher->>Django: Launch Live In-Meeting Quiz
    Django-->>Student: Push WebSocket Event: Render Quiz Overlay Modal
    Student->>Django: Submit Answers -> Real-time Scorecard Generated
```

#### Key Capabilities & Architecture:
- **LiveKit Selective Forwarding Unit (SFU) Integration:** Offloads real-time audio, video, and screen-share packet routing from the Python runtime to a dedicated Go/Rust-based LiveKit daemon. Unlike legacy mesh WebRTC ($O(N^2)$ client connections) or compute-heavy MCU transcoders, the SFU selectively routes existing packets ($O(N)$), supporting up to 500 concurrent participants per classroom server.
- **3-Layer Scalable Video Coding (SVC) Simulcast:** As configured in `EduMiCompressionService.get_livekit_simulcast_config()`:
  - **Layer 1 (`q` - Quarter / 180p):** $320 \times 180$ @ 15 fps, 250 kbps (Constrained cellular networks).
  - **Layer 2 (`h` - Half / 360p):** $640 \times 360$ @ 24 fps, 400 kbps (Standard multi-student gallery view).
  - **Layer 3 (`f` - Full / 720p):** $1280 \times 720$ @ 30 fps, 1200 kbps (Active speaker spotlight and high-res screen sharing).
  The LiveKit SFU dynamically switches client downlink layers based on RTCP receiver reports, ensuring **zero video freezes** even on lossy rural links.
- **Teacher Master Room Governance (`meeting_controls.py`):** Provides instant classroom orchestration endpoints:
  - `meeting_global_control`: Broadcasts `global_mute`, `global_camera_off`, `global_screenshare_off`, `allow_chat`, `allow_screen_share`, `student_can_view_camera`, and `student_can_view_screenshare` updates via Django Channels.
  - `kick_participant` / `revoke_ban`: Immediately disconnects a student with a 1-hour ban in `KickedParticipant` (or revokes early).
  - `sleep_meeting` / `unfreeze_meeting`: Temporarily pauses or resumes live classroom sessions (`sleep_status`).
- **Encrypted In-Meeting Chat (`MeetingChat`):** Text communication during lectures is encrypted at rest using `EncryptedTextField` (Fernet AES-128-CBC + HMAC-SHA256).

---

### 4.4 AI Facial Biometrics & Engagement Telemetry (`attendance/`)

The `attendance` subsystem provides automated, privacy-first biometric presence logging, anti-spoofing verification, and continuous attention analytics.

```mermaid
flowchart TD
    subgraph Client_Guidance ["1. Client-Side Pre-Capture (Browser)"]
        CamFrame[Client Webcam Video Stream] --> FaceAPI["face-api.js<br/>Real-Time Landmark Tracker"]
        FaceAPI --> PoseCheck{"Yaw, Pitch & Roll within<br/>±15° Tolerances?"}
        PoseCheck -->|No| GuidanceMessage["Display Positioning Pill:<br/>'Turn Face Toward Center'"]
        PoseCheck -->|Yes| SendCapture["Capture 320x320 PNG Frame<br/>POST /attendance/verify-face/"]
    end

    subgraph Server_AI_Pipeline ["2. OpenCV Neural Pipeline (face_service.py & face_worker.py)"]
        SendCapture --> Preproc["Low-Light CLAHE Enhancement & Denoising"]
        Preproc --> YuNet["YuNet Face Detector (ONNX)<br/>Input: 320x320 | Score: 0.6 | NMS: 0.3"]
        YuNet --> AntiSpoof["Liveness Verification<br/>ROI Variance (MIN_VAR = 4.0) & Motion Diff (MIN = 1.0)"]
        AntiSpoof -->|Spoof / Static Detected| SpoofReject["Reject: Spoofing Attempt Logged"]
        AntiSpoof -->|Liveness Confirmed| SFace["SFace Face Recognizer (ONNX)<br/>Extract 128-D Unit-Normalized Vector"]
    end

    subgraph Verification_And_Storage ["3. Biometric Verification & Cryptography"]
        SFace --> Vector[(128-Dimensional Float Vector)]
        Vector --> MetricMatch{"Compute Distance vs Stored Profile<br/>Cosine Similarity >= 0.363 OR<br/>Distance <= 0.50 / 0.55?"}
        MetricMatch -->|Match Verified| MarkPresent["Log AttendanceRecord: PRESENT<br/>Trigger Welcome Animation"]
        MetricMatch -->|Match Failed| LogAnomaly["Log FaceRecognitionLog (Audit Failed)"]

        Vector --> Encrypt["Fernet AES-128-CBC + HMAC-SHA256"]
        Encrypt --> DBStore[("StudentFaceProfile Table<br/>RAW ENROLLMENT PHOTOS PERMANENTLY PURGED")]
    end
```

#### Key Capabilities & Architecture:
- **Apache 2.0 Neural Models:** Eliminates restrictive commercial models (e.g., dlib/face_recognition under CC-BY-NC 4.0) by adopting OpenCV Model Zoo’s official Apache 2.0 models (with standard and quantized `int8` variants stored in `models/`):
  - **Detector:** `face_detection_yunet_2023mar.onnx` ($320 \times 320$ base input, 0.6 score threshold, 0.3 NMS).
  - **Recognizer:** `face_recognition_sface_2021dec.onnx` extracting normalized 128-dimensional embedding vectors.
- **Zero Raw Photo Retention (Interactive Capture):** During webcam registration (`capture_face_photo`) and live pre-join checks, images are processed purely in RAM via `FaceService.extract_embedding()` and discarded immediately. Registration enforces compliance checks (min `50×50` px face, lighting, no mask, no glasses, plain background). Note: async upload tasks (`process_face_registration`) may temporarily store `face_photo` which can be purged anytime via `python manage.py cleanup_face_photos`.
- **Biometric Encryption at Rest (`encryption_service.py`):** The extracted 128-D vector is serialized, encrypted using Fernet (`AES-128-CBC` with `HMAC-SHA256` integrity authentication), and paired with a SHA-256 integrity checksum in `StudentFaceProfile`.
- **Anti-Spoofing & Liveness Assurance:** Applies face ROI grayscale variance validation (`MIN_LIVENESS_VARIANCE = 4.0`) and multi-frame motion differential checks (`MIN_MOTION_DIFF = 1.0`, with `2.7_80x80_MiniFASNetV2.onnx` staged in `models/`) alongside `face-api.js` client alignment guidance, rejecting static photograph printouts and screen replays.
- **Engagement & Landmark Telemetry (`engagement_service.py`, `face_tracking_consumer.py`, `face_worker.py`):** Periodically samples classroom video streams (with optional Redis stream offloading via `FeatureFlags.USE_ASYNC_FACE_TRACKING`) and runs `estimate_emotion_from_landmarks()` using YuNet 5-point facial geometry to classify attention (`focused`, `distracted`, `happy`, `tired`, `confused`), generating post-lecture heatmaps in `EngagementReport`.

---

### 4.5 Smart Classroom & Studio Camera Ingestion (`cameras/`, `streaming_service/`)

This ecosystem ingests physical campus RTSP cameras, teacher smartphone cameras (consolidated directly into `cameras/`), automated classroom recording, and real-time crowd headcount analytics.

```mermaid
flowchart LR
    subgraph Camera_Sources ["Physical Video Sources"]
        RTSP_Podium["Overhead IP Camera<br/>(RTSP Stream: 1080p)"]
        RTSP_Board["Smartboard Camera<br/>(RTSP Stream: 1080p)"]
        Mobile_Cam["Teacher Smartphone<br/>(Android IP Webcam / iOS DroidCam / HTTP)"]
    end

    subgraph Microservice ["Camera Gateway Microservice (:8008 Daphne ASGI)"]
        RTSP_Podium & RTSP_Board & Mobile_Cam --> CVStream["OpenCV VideoCapture Thread Pool"]
        CVStream --> HeadCount["HeadCountService (HOG + Haar Fusion)<br/>20-Frame Median Stabilization"]
        CVStream --> MJPEGProxy["Async HTTP MJPEG Multipart Streamer<br/>(/cameras/<id>/feed/)"]
    end

    subgraph Core_Engine ["Continuous Archival Engine (cameras/recording_engine.py)"]
        CVStream --> RecEngine["Headless FFmpeg Capturer<br/>Partitioned Chunk Slicer (RecordingChunk)"]
        RecEngine --> H265Encode["M2: H.265 CRF 28/32 Fast Archival<br/>2.0s GOP Keyframes (-tag:v hvc1)"]
        RecEngine --> WebPThumb["M1: WebP 480x270 Thumbnails"]
        H265Encode --> LectureArchive[("Permanent Lecture Storage<br/>(>50% Disk Savings)")]
    end
```

#### Key Capabilities & Architecture:
- **Dedicated Camera Gateway Microservice (`streaming_service/`):** Heavy OpenCV video stream decoding, async MJPEG streaming, and computer vision analytics are decoupled from the core web process into a dedicated **Daphne ASGI microservice** (`streaming_service/serve.py`) running on port **8008** (with optional SSL/TLS support). Communications are authenticated via an HMAC SHA-256 header token (`CAMERA_SERVICE_SECRET`) and authenticated session checks.
- **Continuous Lecture Recording Engine (`cameras/recording_engine.py`):** Spawns background FFmpeg threads (`RecordingEngine`) capturing camera feeds (auto-probing hardware encoders `h264_nvenc`, `h264_qsv`, `h264_amf` with fallback to `libx264`) into partitioned recordings (`CameraRecording`, `RecordingChunk`), finalized asynchronously by Celery (`cameras.tasks.process_recording_task`). Complementary offline/batch archival uses **H.265 (HEVC) CRF 28/32 fast** (`-tag:v hvc1`) via `EduMiCompressionService.compress_cctv_storage()`, reducing raw 5.2 Mbps streams to ~1.8 Mbps (**>50% disk savings**).
- **Automated WebP Thumbnail Extraction:** Replaces uncompressed JPEG frame dumps with `EduMiCompressionService.generate_video_thumbnail_webp()`, producing WebP frames at `quality=80` (15–25 KB, 35% smaller than JPEG).
- **Classroom Crowd Head Counting (`HeadCountSession`, `HeadCountLog`):** Performs continuous occupancy monitoring at configurable intervals (`HEAD_COUNT_INTERVAL = 30s`) using a multi-model fusion detector (OpenCV HOG people detector + frontal/profile face and upper-body Haar cascades with 20-frame median stabilization). Logs timestamped student counts, bounding box coordinates, and room density metrics.
- **Unified Mobile Camera Integration (`cameras/`):** Previously separated `mobile_cameras/` routes were consolidated into `cameras.models.Camera` (`camera_type` choices: `rtsp`, `ip_webcam`, `droidcam`, `other`; `/mobile-cameras/` redirects to `/cameras/`). Permits teachers to connect smartphones over campus Wi-Fi with full DVR recording and headcount support.

---

### 4.6 In-Browser Non-Destructive Video Editing Studio (`video_editing/`)

The `video_editing` module is an in-browser, non-destructive timeline video editing studio inspired by modern Canva and CapCut workflows:

```mermaid
flowchart TD
    subgraph Browser_Studio ["In-Browser NLE Studio (HTML5 Video & Canvas)"]
        Upload["UnifiedMediaUploader (Video, Audio, Image)<br/>Zero-Page-Reload AJAX"] --> SizeCheck{"File Size > 10 MB?"}
        SizeCheck -->|Yes| ParallelChunks["Parallel Chunked Upload<br/>(/video-editing/chunked-upload/)"]
        SizeCheck -->|No| DirectUpload["Multipart POST<br/>(/video-editing/project/<id>/upload-asset/)"]

        ParallelChunks & DirectUpload --> ProxyReady[Proxy & Waveform Ready]
        ProxyReady --> MultiTrackTimeline["Multi-Track Canvas Timeline Lanes<br/>• Video Track (#video-track-row)<br/>• Audio Track (#audio-track-row)<br/>• Text Track (#text-track-row)"]
        MultiTrackTimeline --> UserEdits["Perform Edits: Cut, Split, Trim, Speed,<br/>Audio Leveling, Text Captions, Filters"]
        UserEdits --> StatePersistence["Non-Destructive State:<br/>Persist VideoProject.timeline_state JSON"]
    end

    subgraph Background_Workers ["Background Celery Worker Fleet (tasks.py)"]
        ParallelChunks & DirectUpload --> TaskProxy["extract_metadata_and_proxies_task<br/>H.264 360p Ultrafast (CRF 30)"]
        ParallelChunks & DirectUpload --> TaskWave["generate_waveform_task<br/>8 kHz Mono PCM Waveform Peak Array"]
        ParallelChunks & DirectUpload --> TaskFilm["generate_filmstrip_task<br/>WebP Filmstrip Sprite Frames"]

        TaskProxy --> Sub10Proxy["Sub-10s Proxy (95ms Seek Latency)"]
        TaskWave --> WaveSurfer["waveform.json for wavesurfer.js"]
        TaskFilm --> TimelineSprites["Visual Scrubbing Sprites"]
        Sub10Proxy & WaveSurfer & TimelineSprites --> MultiTrackTimeline
    end

    subgraph Compiler_Pipeline ["FFmpeg Compilation Engine (timeline_compiler.py)"]
        StatePersistence --> CompileTrigger["Export Triggered (Celery / Thread)"]
        CompileTrigger --> ComplexFiltergraph["Build Complex Multi-Input Filtergraph:<br/>• Aspect Ratio Pad: 1920x1080<br/>• Synthetic Silent Audio Sync: anullsrc (44.1 kHz)<br/>• Audio Mix: amix=inputs=...:duration=longest<br/>• Drawtext Clamping: between(t, start, end)"]
        ComplexFiltergraph --> FastStart["Master MP4 Render with -movflags +faststart"]
        FastStart --> DualExportPipeline["Dual-Export Matrix:<br/>1. H.264 CRF 23 Web Stream (100% Playback)<br/>2. H.265 CRF 26 Archival (44.6% Storage Reduction)"]
        DualExportPipeline --> CourseCatalog["Publish Directly to LMS Course Lectures"]
    end
```

#### Key Capabilities & Architecture:
- **Non-Destructive JSON Timeline Model (`VideoProject.timeline_state`):** User operations (trimming, splitting, rotating, audio leveling, speed modification, color filters, text overlays) are stored as a structured JSON state. The original video file is never modified or destructively overwritten.
- **Modular Studio Architecture (`video_editing/views/` & `static/js/video_editing/modules/`):** Both backend endpoints (`asset_views.py`, `export_views.py`, `project_views.py`, `timeline_views.py`, `utils.py`) and frontend engine modules (`audio_engine.js`, `clips_manager.js`, `editor_state.js`, `media_uploader.js`, `player_controller.js`, `text_overlay.js`, `timeline_engine.js`) plus CSS (`static/css/video_editing/modules/`) are cleanly modularized.
- **Unified Media Uploader (`media_uploader.js`):** Industry-standard reusable client class handling all media types (video, audio, images) with zero page reloads (`e.preventDefault()`). Features:
  - Client-side duration extraction via temporary in-memory `<video>` and `<audio>` objects (`loadedmetadata` listener), assigning default 5.0s to images.
  - Dual-mode upload routing: files $\le 10$ MB use direct multipart AJAX POST, while files $> 10$ MB are sliced into parallel chunks sent to `/video-editing/chunked-upload/` with progress bar callbacks.
  - Asynchronous DOM injection: dynamically renders `.ve-grid-item.asset-card` elements into `#assets-grid-container` with draggable JSON metadata.
- **Multi-Track Timeline Lanes (`#timeline-tracks-wrapper`):** Modern CapCut/Canva layout featuring dedicated tracks for Video (`#video-track-row` / `#trim-track`), Audio (`#audio-track-row` / `#audio-track`), and Text (`#text-track-row` / `#text-track-content`). Lanes dynamically toggle visibility (`display: flex`), preventing clutter when certain tracks are unused.
- **Linked vs. Separated Audio Modes:** Allows instructors to either keep video and audio linked in lockstep or split the audio track into an independent audio lane for volume ducking, background music blending, or asynchronous trimming.
- **Sub-10 Second 360p Ultrafast Proxy Generation:** Generates a lightweight editing proxy via `EduMiCompressionService.generate_editor_proxy()` using `scale=-2:360`, `libx264`, `preset=ultrafast`, `crf=30`, `-an`, and `-movflags +faststart` (plus optional HLS proxy segments via `generate_hls_proxy_stream()` at `crf=28`). Yields a **95 ms seeking latency** on HTML5 video elements, eliminating scrubbing lag on budget teacher laptops.
- **8 kHz Mono PCM Waveform Generation:** Extracts audio stream data into normalized peak arrays (`waveform.json`) for real-time visualization on audio tracks using `wavesurfer.js`.
- **WebP Filmstrip Extraction:** Asynchronously extracts timeline preview sprites as WebP thumbnails every 5 seconds, enabling visual scrubbing previews across the timeline playhead.
- **Complex Filtergraph Compiler (`timeline_compiler.py`):** Translates multi-track JSON timelines into multi-input FFmpeg filtergraphs:
  - Video stream trimming, aspect ratio normalization (`scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:(oh-ih)/2,setsar=1,fps=30`).
  - Audio sample rate synchronization: Clips lacking audio are padded with synthetic silent channels (`anullsrc=d=...:r=44100:cl=stereo`), preventing FFmpeg filtergraph crashes during concatenation.
  - Multi-track background audio mixing (`amix=inputs=...:duration=longest:dropout_transition=0`).
  - Text overlay rendering via UTF-8 `textfile=` injection protection, font fallback, box borders, and time interval clamping (`between(t, start, end)`).
- **Web-Optimized FastStart Finalization:** Master exports are compiled with `-movflags +faststart`, shifting the MP4 `moov` atom header to the beginning of the container. Students can begin streaming the video immediately without waiting for multi-gigabyte downloads.
- **Direct Publishing to Course Catalog:** Teachers can publish edited projects directly into course lectures via `publish_to_lecture`.

---

### 4.7 Video Lecture Library & Progressive Streaming (`videos/`)

The `videos` module governs recorded lecture video catalogs, chunked browser uploads, and memory-bounded progressive streaming:

```mermaid
sequenceDiagram
    autonumber
    actor Student as Student Browser
    participant Nginx as Nginx Reverse Proxy
    participant MediaView as Protected Media View (common/media_views.py)
    participant Disk as Local Lecture Media Storage

    Student->>Nginx: GET /videos/lecture/42/stream/ (Header: Range: bytes=10485760-20971520)
    Nginx->>MediaView: Pass-Through with Range Header
    MediaView->>MediaView: Authenticate Student Enrollment & Course Access
    MediaView->>Disk: Seek to Offset 10,485,760 (10 MB)
    Disk-->>MediaView: Read Bounded 1 MB Slice (MAX_SERVE_CHUNK = 1048576)
    MediaView-->>Student: 206 Partial Content (Content-Range: bytes 10485760-11534335/524288000)
    Note over Student,MediaView: Student scrubs seamlessly without buffering entire 500 MB video
```

#### Key Capabilities & Architecture:
- **Memory-Bounded HTTP 206 Partial Content Range Streaming (`common/media_views.py`):** Unlike unconstrained file streams that buffer multi-gigabyte files into ASGI worker memory, EduMi strictly bounds each range response to a **1 MB chunk buffer** (`MAX_SERVE_CHUNK = 1048576`) and hardens path resolution with Django `safe_join` and traversal guards (`(?!.*\.\.)[^\s\\]+`). This eliminates memory bloat, allowing hundreds of students to stream concurrently on modest hardware.
- **Access-Hardened HLS & Chunk Streaming (`videos/views/streaming_views.py`):** Every HLS master playlist, variant playlist, `.ts`/`.m4s`/`.mp4` segment, and `VideoChunk` endpoint enforces `@login_required`, `_can_access_video(request.user, video)` authorization, `ALLOWED_QUALITIES` validation, and `safe_join` directory containment.
- **Chunked Large File Uploads (`VideoChunk`):** Multi-gigabyte lecture recordings are uploaded in small slices from the client browser and reassembled sequentially on the server, ensuring resilience over unreliable campus Wi-Fi connections.
- **Adaptive Multi-Quality Renditions (`VideoQuality`):** Automatically encodes uploaded lectures into multi-bitrate renditions (360p, 720p, 1080p) allowing adaptive selection based on student device capabilities.
- **Automated WebP Thumbnail Extraction:** Automatically extracts crisp WebP thumbnails at 1.0s timestamps, cutting lecture catalog payload weight by **40%**.

---

### 4.8 Academic LMS & Anti-Cheating Surveillance (`assignments/`)

The `assignments` app manages coursework lifecycles, homework submissions, teacher grading rubrics, and online examinations equipped with anti-cheating telemetry:

```mermaid
flowchart LR
    subgraph Homework_Lifecycle ["1. Homework Submission Engine"]
        CreateHW["Teacher Creates Assignment"] --> AttachDoc["Attach Question Materials"]
        AttachDoc --> MagicCheck1{"Magic-Byte Check:<br/>PDF / DOCX Only?"}
        MagicCheck1 -->|Valid| PublishHW["Assignment Published"]
        MagicCheck1 -->|Invalid Payload| BlockHW["Reject File Upload"]

        PublishHW --> StudentSub["Student Submits Assignment"]
        StudentSub --> MagicCheck2{"Inspect Magic Bytes:<br/>Reject MZ, ELF, Scripts"}
        MagicCheck2 -->|Clean| PersistSub[("Persist AssignmentSubmission")]
        MagicCheck2 -->|Malicious| RejectSub["Security Violation Logged"]
    end

    subgraph Exam_Surveillance ["2. Anti-Cheating Quiz Surveillance Engine"]
        QuizStart["Student Launches Timed Quiz"] --> Fullscreen["Enforce Browser Fullscreen Mode"]
        Fullscreen --> ClientListeners["Bind Client Listeners:<br/>• document.visibilitychange<br/>• window.onblur<br/>• document.fullscreenchange"]
        ClientListeners -->|Tab Defocused or Minimized| TabSwitch["Increment tab_switch_count Violation"]
        TabSwitch --> PushTelemetry["Submit Violation Counter with Answers"]
        PushTelemetry --> AutoScore["Auto-Score MCQs + Audit Flag for Instructor"]
    end
```

#### Key Capabilities & Architecture:
- **Magic-Byte Binary Inspection (`common/validators.py`):** Protects the university server against malicious file upload attacks. Rather than trusting user-supplied file extensions, EduMi inspects initial binary magic bytes:
  - *Allowed Documents:* PDF (`%PDF`), DOCX / ZIP (`PK\x03\x04`).
  - *Blocked Executables:* Windows PE (`MZ`), Linux ELF (`\x7fELF`), script payloads (`.bat`, `.sh`, `.php`, `.ps1`).
- **Timed MCQ & Free-Text Quizzes (`Quiz`, `Question`, `Choice`):** Supports multiple-choice questions with randomized options, automated scoring, and subjective free-text answers with teacher grading interfaces.
- **Anti-Cheating Surveillance Engine (`QuizSubmission.tab_switch_count`):** During quiz execution, client JavaScript binds to `document.visibilitychange`, `window.onblur`, and fullscreen exit events. Any tab switch or window defocus increments an active violation counter submitted with the final payload and logged for teacher review.

---

### 4.9 On-Premise AI Knowledge Base & RAG Assistant (`rag_assistant/`)

The `rag_assistant` module (Django `app_label='rag_workspace'`, mounted under `/meetings/library/rag/` with `/rag/` shortcut) provides a hybrid Retrieval-Augmented Generation (RAG) study assistant enabling students to query course syllabus materials with strict grounding and source citations.

```mermaid
flowchart TD
    subgraph Ingestion_Pipeline ["1. Document Ingestion & Vectorization"]
        Doc[Lecture Slides / PDF / DOCX] --> Ingest[Document Text Normalizer]
        Ingest --> Chunk[Overlapping Semantic Text Chunking]
        Chunk --> Embed["Google Gemini (gemini-embedding-001 / text-embedding-004)<br/>OR Local Ollama nomic-embed-text"]
        Embed --> Store[("Vector Embedding Store (MaterialChunk)")]
    end

    subgraph Retrieval_And_Inference ["2. Grounded Multi-Stage Query Execution"]
        StudentQuery[Student Question / Prompt] --> QueryRewrite["Query Rewriter & Meta-Prompt Detector"]
        QueryRewrite --> QueryEmbed["Vectorize Query (Gemini / nomic-embed-text)"]
        QueryEmbed --> Search["Multi-Stage Retrieval (Top-20 Pool -> Rerank >= 0.12 -> Top-4)"]
        Store --> Search
        Search --> Context[Retrieved Relevant Course Chunks]

        Context & StudentQuery --> PromptEngine["Prompt Builder with Strict Grounding Guardrails<br/>Modes: Ask, Explain, Summarize, Quiz, Revision"]
        PromptEngine --> LLMRouter["Hybrid Provider Router (auto / gemini / local):<br/>Gemini SSE Stream OR Ollama (phi / Custom Endpoint)<br/>(Circuit Breaker: 30s Offline Cache)"]
        LLMRouter --> Response[Grounded Answer with Source Citations]
        Response --> Log[(RagQueryLog & RagChatMessage)]
    end
```

#### Key Capabilities & Architecture:
- **Dedicated Service Layer (`rag_assistant/services.py` — 1,338 lines):** Implements query rewriting, semantic query caching (`get_rag_cached_response`), multi-stage document chunk retrieval (`RAG_TOP_K_INITIAL = 20`, `RAG_MIN_SIMILARITY_THRESHOLD = 0.08`, `RAG_MIN_RERANK_THRESHOLD = 0.12`, `RAG_MAX_FINAL_CHUNKS = 4`), deduplication, SSE streaming, and multi-turn chat sessions.
- **Hybrid Embedding & LLM Provider Engine:** Supports **Google Gemini** (`gemini-embedding-001` / `text-embedding-004` + `GEMINI_MODEL` via SSE streaming) and **Ollama / Cloudflare** (`nomic-embed-text` + `phi:latest` / `AI_LLM_URL`), with selectable `provider` modes (`auto`, `gemini`, `local`), a 30-second circuit breaker (`_EMBEDDING_OFFLINE_UNTIL`), and grounded deterministic fallback synthesis (`generate_fallback_ask`) when external AI backends are offline.
- **5 Specialized Educational Modes:**
  1. `Ask`: Direct factual queries strictly answered from course notes.
  2. `Explain`: Conceptual breakdowns formatted at simple, detailed, or exam levels.
  3. `Summarize`: Executive bullet-point synthesis of uploaded documents.
  4. `Practice/Quiz`: Generates practice questions derived from lecture chunks.
  5. `Study/Revision`: Builds exam-oriented revision sheets and memory aids.
- **Instructor Control Guardrails (`RagInstructorSetting`):** Teachers can restrict student AI capabilities per classroom: enforce strict material-only mode, toggle citation displays, disable outside knowledge lookup, or limit AI quiz generation.

---

### 4.10 Unified Compression Engine & Transcoding Pipeline (`common/`)

The `common` app centralizes system-wide compression utilities, hosting the original **3-Phase Dynamic GOP-Chunked Transcoder**:

```mermaid
flowchart TD
    MasterInput["Master Input Video File<br/>(e.g., 60-Minute 1080p Lecture)"] --> Phase1["Phase 1: Lossless GOP Keyframe Slicing (-c copy)<br/>Detect Keyframes via FFprobe -> Slice in < 0.25s"]
    
    Phase1 --> Chunks["Temporal Keyframe Chunks (GOP Aligned)"]
    Chunks --> Chunk0["Chunk 0"]
    Chunks --> Chunk1["Chunk 1"]
    Chunks --> Chunk2["Chunk 2"]
    Chunks --> ChunkN["Chunk N"]

    subgraph ThreadPool ["Phase 2: Parallel ThreadPoolExecutor Transcoding"]
        Chunk0 --> Worker1["Worker 1 (Cores 1-2)<br/>libx265 -crf 28 -threads 2"]
        Chunk1 --> Worker2["Worker 2 (Cores 3-4)<br/>libx265 -crf 28 -threads 2"]
        Chunk2 --> Worker3["Worker 3 (Cores 5-6)<br/>libx265 -crf 28 -threads 2"]
        ChunkN --> Worker4["Worker 4 (Cores 7-8)<br/>libx265 -crf 28 -threads 2"]
    end

    Worker1 --> Enc0["Encoded C0"]
    Worker2 --> Enc1["Encoded C1"]
    Worker3 --> Enc2["Encoded C2"]
    Worker4 --> EncN["Encoded CN"]

    Enc0 & Enc1 & Enc2 & EncN --> Phase3["Phase 3: Lossless Demuxer Concatenation<br/>ffmpeg -f concat -safe 0 -c copy -reset_timestamps 1"]
    Phase3 --> FastStart["Apply FastStart Optimization (-movflags +faststart)"]
    FastStart --> MasterOutput["Final Master Output File<br/>(Zero Dropped Frames | 3.5x Speedup | 62.4% Less RAM)"]
```

#### Five Domain-Adaptive Compression Modules:
1. **Module 1 (M1) — UI Avatars & Catalog Thumbnails:** WebP `q80` ($500 \times 500$ Lanczos) $\implies$ **35%–50% storage saving** over JPEG.
2. **Module 2 (M2) — Continuous Smart Classroom Archival:** H.265 (HEVC) CRF 28/32 fast $\implies$ **52% storage saving**, doubling 1 TB hard drive capacity to 42+ days.
3. **Module 3 (M3) — Browser Studio Timeline Scrubbing Proxy:** H.264 360p ultrafast (`crf=30`, `-g 15`) $\implies$ **95 ms seeking latency** on HTML5 video elements.
4. **Module 4 (M4) — Master Dual-Export Pipeline:** Parallel render producing H.264 CRF 23 (100% web browser compatibility) and H.265 CRF 26 (permanent archival).
5. **Module 5 (M5) — Rural WebRTC Low-Bitrate SVC Simulcast:** 3-layer adaptive simulcast matrix (`180p` @ 250k, `360p` @ 400k, `720p` @ 1200k) $\implies$ **0.0% video freeze** down to 250 kbps.

---

### 4.11 Administrative Governance, Audit & Telemetry Control Center (`accounts/`, `common/`, `monitoring/`)

The administrative subsystem unifies institutional operations under a hardened, granularly authorized governance suite:

```mermaid
flowchart TD
    subgraph Governance_Pipeline ["Administrative Control & Observability"]
        CmdPalette["Global Command Palette (Ctrl+K)<br/>Instant Keyboard Nav across Actions, Users, Courses, Meetings"]
        
        CmdPalette --> PermGate{"@admin_permission_required(perm)<br/>Inspects AdminRole 7-Flag Matrix"}
        PermGate -->|Denied (403)| ShieldPage["Render 403.html Security Shield<br/>OR JSON 403 for Fetch API"]
        PermGate -->|Allowed (200)| ExecAction["Execute Action View"]
        
        ExecAction --> AuditLog["Append-Only AdminAuditTrail<br/>Log Timestamp, User, Action, Target, IP & Diff JSON"]
        AuditLog --> DiffDrawer["Slide-Out Diffs Drawer<br/>Side-by-Side Visual Before & After"]
        
        ExecAction --> SysHealth["System Health Telemetry Engine<br/>common/system_health.py (15s TTL, 5s Timeouts)"]
        SysHealth --> LiveTelemetry["Probe LiveKit, Redis, Celery, DB & Disk Allocation"]
    end
```

#### Key Capabilities & Architecture:
- **Universal Command Palette (`Ctrl+K`):** Spotlight-style modal providing debounced autocomplete across user profiles, course catalogs, live sessions, and admin workflows (Add User, Import CSV, Schedule Session, System Health, Reports).
- **Granular 7-Flag Role-Based Access Control (`AdminRole`):** Deconstructs binary superuser checks into modular boolean capabilities (`manage_users`, `manage_courses`, `manage_sessions`, `view_audit`, `manage_settings`, `manage_cameras`, `export_data`). Seeded with *Super Admin*, *Academic Admin*, *Attendance Auditor*, and *IT Admin*.
- **Immutable Security Audit Trail (`AdminAuditTrail`):** Tamper-proof governance ledger recording all administrative updates with before-and-after attribute diffs. Evaluators and auditors can inspect exact changes via a visual side-by-side JSON comparison drawer.
- **Asynchronous Bulk User Onboarding:** 3-step CSV wizard with client/server validation, dry-run previews, background creation via Celery, and error-annotated CSV exports.
- **Microservice Probing & Storage Telemetry (`common/system_health.py` & `monitoring/celery_health.py`):** Live telemetry checking LiveKit SFU port 7880, Django/Daphne runtime, Redis latency, Celery worker concurrency, Camera Gateway port 8008, Ollama port 11434, database ping, and disk usage split across recordings, uploads, and avatars. Built with 5-second socket timeouts and 15-second caching (`edumi:system_health:v1`) to prevent worker starvation, complemented by a 5-minute Celery Beat health task (`monitoring.celery_health.check_worker_health`) with admin email and Slack webhook alerting.
- **Dynamic Institutional Reporting (`report_services.py`):** Aggregates cross-app data for Attendance, Engagement, and Course Performance, generating downloadable CSV spreadsheets and styled ReportLab PDF reports (with defensive fallback).
- **High-Performance User Directory Architecture ("Paginate First, Enrich Second"):** Solves $O(N)$ query storms by filtering and paginating database records *first* before running expensive metric computations. Bio-metrics, attendance %, and enrollment tallies are computed exclusively for the 10 displayed records on the active page.
- **Sub-Millisecond Client-Side Tab Pre-Rendering & Caching:** Front-end maintains an in-memory `Map` (`tabCache`), delivering instant **< 1ms** tab transitions without repeating HTTP round-trips. Back-end tab counter pills are cached for 60 seconds with automatic invalidation upon user mutations.
- **Unified Enterprise Breadcrumbs & Standardized Typography:** Centralized `templates/components/admin/breadcrumbs.html` component with Lucide chevron dividers, combined with ergonomic 22px heading typography and compact card padding (`16px 20px`) for zero visual clipping.

---

## 5. Data Architecture & Dual-Database Resilience

EduMi implements a self-healing, zero-downtime database failover architecture configured in [`edumi_core/settings.py`](../edumi_core/settings.py):

```mermaid
flowchart TD
    Boot[Django Startup / Request Cycle] --> Probe{"Active TCP Probe:<br/>_is_tcp_reachable(DATABASE_URL, 5432)"}
    
    Probe -->|Reachable| PostgresConn["Connect to PostgreSQL 15+<br/>• Connection Pooling (conn_max_age=60)<br/>• Health Checks (conn_health_checks=True)"]
    PostgresConn --> PgTest{"Local Connection Test:<br/>psycopg2.connect(timeout=2s)"}
    PgTest -->|Success| PrimaryDB[("PostgreSQL 15+ Enterprise Mode ACTIVE")]
    
    PgTest -->|Failure| WarnFallback["Emit RuntimeWarning:<br/>PostgreSQL connection failed. Falling back."]
    Probe -->|Unreachable| WarnFallback
    
    WarnFallback --> SQLiteConn["Bind Local Resilient SQLite3 Engine<br/>• Path: database/db.sqlite3<br/>• timeout=30–60s | check_same_thread=False"]
    SQLiteConn --> FallbackDB[("SQLite3 Resilient Mode ACTIVE")]
    
    FallbackDB --> MiddlewareGuard["DatabaseErrorMiddleware Active:<br/>Catches 'database is locked'<br/>Returns HTTP 503 Retry Response"]
```

### Redis Memory Topology & Multi-Role Utilisation

Redis 7 serves four critical architectural functions simultaneously:
1. **Django Channels Channel Layer (`channels_redis`):** High-speed IPC message bus routing WebSocket broadcasts across meeting rooms and private messaging channels.
2. **Celery Task Broker & Result Backend:** Manages asynchronous queues for video proxy generation, waveform extraction, filmstrip generation, and dynamic GOP chunk transcoding.
3. **Sliding-Window Rate Limiter:** Tracks IP request timestamps in sorted sets (`ZADD` / `ZREMRANGEBYSCORE`), thwarting brute-force credential stuffing.
4. **Resilient Session & Cache Tier (`common.sessions.SessionStore`):** Extends `cached_db` so user sessions are cached in Redis/LocMem with write-through persistence to PostgreSQL/SQLite, automatically recovering from `UpdateError`/`CreateError` and `SessionInterrupted` conditions during concurrent requests.

---

## 6. System-Wide Entity-Relationship Architecture (63 ORM Models)

The relational schema links **57 custom application models** (**63 total Django ORM models** including 6 built-in Django models) across all applications (`common`, `accounts`, `academics`, `course_materials` [`library`], `meetings`, `attendance`, `cameras`, `videos`, `video_editing`, `assignments`, `rag_assistant` [`rag_workspace`]):

```mermaid
erDiagram
    %% COMMON APP
    User ||--o{ UserActivityLog : "logs activity"
    User ||--o{ AdminAuditTrail : "audits"
    User ||--o{ Announcement : "broadcasts"
    UserProfile }o--o| AdminRole : "assigned admin role"

    %% ACCOUNTS APP
    User ||--o| UserProfile : "has profile"
    User ||--o{ EmailVerificationOTP : "receives"
    User ||--o{ StudentPhoto : "stores gallery"
    User ||--o{ UserAchievement : "earns"
    User ||--o{ Conversation : "participates in"
    Conversation ||--o{ Message : "contains"
    User ||--o{ Notification : "receives"

    %% ATTENDANCE APP
    User ||--o| StudentFaceProfile : "biometric vector"
    User ||--o{ AttendanceRecord : "logs"
    User ||--o{ FaceRecognitionLog : "verifies"
    Classroom ||--o{ ClassSchedule : "schedules"
    ClassSchedule ||--o{ AttendanceRecord : "governs"
    Classroom ||--o{ AttendanceSettings : "configures"
    Meeting ||--o{ EngagementReport : "generates"
    EngagementReport ||--o{ StudentEngagementSnapshot : "aggregates"
    User ||--o{ FaceResetRequest : "submits"

    %% ACADEMICS, COURSE MATERIALS & MEETINGS
    User ||--o{ Classroom : "teaches"
    Classroom ||--o{ ClassroomMembership : "enrolls"
    Classroom ||--o{ Meeting : "hosts"
    Meeting ||--o{ MeetingParticipant : "joins"
    MeetingParticipant ||--o{ MeetingAttendanceLog : "tracks"
    Meeting ||--o{ MeetingChat : "chats"
    Meeting ||--o{ MeetingSummary : "summarizes"
    Meeting ||--o{ KickedParticipant : "blacklists"
    Classroom ||--o{ MaterialUnit : "organizes"
    MaterialUnit ||--o{ StudyMaterial : "contains"
    StudyMaterial ||--o{ MaterialChunk : "chunks"
    StudyMaterial ||--o{ MaterialBookmark : "bookmarks"

    %% CAMERAS (UNIFIED RTSP & MOBILE)
    Camera ||--o{ CameraPermission : "authorizes"
    Camera ||--o{ CameraRecording : "records"
    CameraRecording ||--o{ RecordingChunk : "partitions"
    Camera ||--o{ HeadCountSession : "runs"
    HeadCountSession ||--o{ HeadCountLog : "records"

    %% VIDEO EDITING & VIDEOS
    User ||--o{ VideoProject : "creates"
    VideoProject ||--o{ ProjectAsset : "utilizes"
    VideoProject ||--o{ EditOperation : "logs"
    User ||--o{ Video : "uploads"
    Video ||--o{ VideoQuality : "transcodes"
    VideoQuality ||--o{ VideoChunk : "buffers"

    %% ASSIGNMENTS & QUIZZES
    Classroom ||--o{ Assignment : "assigns"
    Assignment ||--o{ AssignmentQuestionFile : "attaches"
    Assignment ||--o{ AssignmentSubmission : "receives"
    AssignmentSubmission ||--o{ AssignmentSubmissionFile : "attaches"
    Classroom ||--o{ Quiz : "quizzes"
    Quiz ||--o{ Question : "contains"
    Question ||--o{ Choice : "provides"
    Quiz ||--o{ QuizSubmission : "submits"
    QuizSubmission ||--o{ StudentAnswer : "answers"

    %% RAG ASSISTANT (rag_workspace)
    Classroom ||--o{ RagSession : "attaches"
    RagSession ||--o{ RagChatMessage : "exchanges"
    RagSession ||--o{ RagQueryLog : "audits"
    Classroom ||--o| RagInstructorSetting : "governs"
```

---

## 7. End-to-End System Data Flows & Sequence Diagrams

### 7.1 Data Flow 1: Biometric Verification & WebRTC Live Classroom Join Flow

```mermaid
sequenceDiagram
    autonumber
    actor S as Student Browser
    participant N as Nginx Reverse Proxy
    participant D as Daphne ASGI Monolith
    participant A as Attendance Service (OpenCV)
    participant DB as Relational Database (Encrypted)
    participant L as LiveKit SFU Server

    S->>N: 1. Request Classroom Join (/meetings/join/CS101/)
    N->>D: Route HTTP Request
    D->>DB: Check Classroom Membership (CS101)
    DB-->>D: Status: APPROVED
    D-->>S: Render Pre-Join Biometric Verification Modal

    S->>S: 2. face-api.js verifies head yaw/pitch alignment
    S->>N: 3. POST /attendance/face/capture/ or /meetings/verify-prejoin/ (Base64 Image)
    N->>D: Route to Attendance / Meetings App
    D->>A: Invoke face_service.extract_embedding() & verify match
    A->>A: YuNet ONNX Face Detection (Score >= 0.6)
    A->>A: ROI Variance (MIN_VAR=4.0) & Motion Differential Liveness
    A->>A: SFace ONNX 128-D Vector Extraction
    A->>DB: Fetch Encrypted StudentFaceProfile
    DB-->>A: Encrypted Vector + SHA-256 Checksum
    A->>A: Decrypt via Fernet (AES-128-CBC + HMAC-SHA256)
    A->>A: Cosine Similarity >= 0.363 / Distance <= 0.50
    A-->>D: Verification: SUCCESS
    D->>DB: Log AttendanceRecord: PRESENT (Method: FACE_AI)

    D->>L: 4. Generate LiveKit JWT Token (Grant: room=CS101, can_publish=true)
    L-->>D: Cryptographic JWT
    D-->>S: 200 OK: {status: "verified", livekit_token: "..."}
    S->>L: 5. Connect WebRTC (Signal: :7880, Media: :7882 UDP)
    L-->>S: Stream 3-Layer SVC Media Tracks
```

### 7.2 Data Flow 2: In-Browser Video Project Editing, Proxy & Background Compile Flow

```mermaid
sequenceDiagram
    autonumber
    actor T as Teacher Browser
    participant N as Nginx Proxy
    participant D as Daphne ASGI
    participant R as Redis Queue
    participant C as Celery Workers
    participant TC as Timeline Compiler (FFmpeg)
    participant S as Local Storage

    T->>N: 1. Upload Video Clip (media_uploader.js)
    N->>D: POST /video-editing/project/<id>/upload-asset/ (or /video-editing/chunked-upload/)
    D->>S: Save Master Raw Video Asset
    D->>R: Dispatch Tasks: extract_metadata_and_proxies_task & generate_waveform_task
    D-->>T: 200 OK: Asset Created (Asset ID: 88)

    R->>C: Worker picks up extract_metadata_and_proxies_task
    C->>C: FFmpeg: H.264 360p Ultrafast (crf=30, -an, +faststart)
    C->>S: Save proxy_360p.mp4 (Sub-10s Turnaround)
    R->>C: Worker picks up generate_waveform_task
    C->>C: FFprobe 8 kHz Mono PCM Peak Extraction
    C->>S: Save waveform.json
    C-->>D: Notify completion via Redis Channels
    D-->>T: WebSocket: Proxy & Waveform Ready

    T->>T: 2. Teacher performs Cuts, Splits, Speed changes, and Audio mix
    T->>D: POST /video-editing/project/12/save-timeline/ (JSON Payload)
    D->>D: Save VideoProject.timeline_state

    T->>D: 3. Click "Export Project" (/video-editing/project/12/export/)
    D->>R: Dispatch export_video_task
    R->>C: Worker executes export
    C->>TC: Compile Filtergraph (timeline_compiler.py)
    TC->>TC: Normalize video dimensions (1080p pad), inject anullsrc silent audio, overlay drawtext
    TC->>TC: Execute FFmpeg Render with -movflags +faststart
    TC->>S: Write Master Video Render (H.264 Web Stream + H.265 Archive)
    TC-->>D: Export Completed (100%)
    D-->>T: WebSocket Push: "Export Ready for Download / Publish"
```

---

## 8. Security, Cryptography & Privacy Architecture

EduMi is engineered with defense-in-depth principles across every operational boundary:

```mermaid
flowchart TD
    subgraph Network_Security ["Layer 1: Network & Protocol Security"]
        N1["Nginx SSL / TLS 1.3 Termination"]
        N2["HSTS (Strict-Transport-Security: 31536000)"]
        N3["X-Frame-Options: DENY (Anti-Clickjacking)"]
        N4["X-Content-Type-Options: nosniff"]
    end

    subgraph App_Security ["Layer 2: Application Access & RBAC"]
        A1["CentralizedIdentityMiddleware (Session Token Validation)"]
        A2["Sliding-Window Redis Rate Limiter (Brute-Force Shield)"]
        A3["Multi-Tenant Media IDOR Containment (Owner Scoping)"]
        A4["Magic-Byte Binary Inspection (Blocks MZ, ELF, Scripts)"]
    end

    subgraph Data_Security ["Layer 3: Cryptography & Biometric Hardening"]
        D1["Fernet AES-128-CBC + HMAC-SHA256 Biometric Vector Encryption"]
        D2["Zero Raw Photo Retention (Volatile Memory Purging)"]
        D3["SHA-256 OTP Code Hashing at Rest"]
        D4["EncryptedTextField for In-Meeting Classroom Chat"]
    end

    Network_Security --> App_Security --> Data_Security
```

### 8.1 Remediated Security Matrix

| Security Domain | Vulnerability / Threat | Engineered Defense & Verification |
|---|---|---|
| **Biometric Privacy** | Extraction or theft of student facial photographs violating DPDP Act 2023. | **Zero Raw Photo Retention:** Photographs purged immediately upon vector calculation. Vectors encrypted with **Fernet AES-128-CBC + HMAC-SHA256** with SHA-256 integrity checksums. |
| **Media IDOR & Traversal** | Cross-tenant access to private video project assets or proxies. | Path containment validation (`abs_clip_path.startswith(media_root)`) and project ownership scoping (`proxies/<owner_id>/<project_id>/`). |
| **Malicious Uploads** | Attackers disguising executables as `.pdf` or `.png` homework submissions. | Binary magic-byte header inspection (`common/validators.py`), blocking Windows PE (`MZ`), Linux ELF (`\x7fELF`), and shell scripts. |
| **Memory Exhaustion** | Unbounded HTTP Range streaming causing ASGI Daphne worker memory bloat. | Enforced **1 MB chunk buffer** (`MAX_SERVE_CHUNK = 1048576`), capping streaming memory footprints to $< 2$ MB per client. |
| **Authentication Throttling**| Distributed brute-force login and OTP credential stuffing attacks. | Cache-backed rate limiters (`accounts/ratelimit.py`), restricting registrations to 10 attempts/hour and password resets to 10 attempts/15 min, backed by Nginx `auth_limit`. |
| **Inter-Service API Spoofing**| Unauthorized direct HTTP calls to the Camera Gateway Microservice on port 8008. | Cryptographic HMAC-SHA256 inter-service signature validation (`CAMERA_SERVICE_SECRET`). |

---

## 9. Deployment Topology, Microservice Port Matrix & Hardware Sizing

### 9.1 Hardware Sizing Recommendations

| Institution Scale | Target Concurrency | Minimum Hardware Specifications | Recommended Server Configuration |
|---|---|---|---|
| **Department / Lab** | 100 Students<br/>2 Smart Classrooms | 4 CPU Cores (x86_64)<br/>8 GB RAM<br/>256 GB NVMe SSD | Intel Core i5 / AMD Ryzen 5<br/>16 GB DDR4 RAM<br/>500 GB NVMe SSD |
| **College / Institute** | 1,000 Students<br/>10 Smart Classrooms | 8 CPU Cores (16 Threads)<br/>32 GB RAM<br/>2 TB Enterprise SSD | AMD EPYC 7002 / Intel Xeon Silver<br/>32 GB ECC DDR4 RAM<br/>2x 2 TB NVMe RAID-1 |
| **University Campus** | 5,000+ Students<br/>50 Smart Classrooms | 16–32 CPU Cores (64 Threads)<br/>64–128 GB RAM<br/>8–16 TB NVMe / ZFS Pool | Dual AMD EPYC / Dual Xeon Gold<br/>128 GB ECC RAM<br/>ZFS RAID-10 NVMe Storage Pool |

### 9.2 Unified Startup Orchestration (`start_app.ps1` & `start_app.bat`)

On Windows server environments, administrators launch the complete ecosystem with a single command:
```powershell
.\start_app.ps1
```
The startup orchestrator executes the following sequence:
1. **Port Cleanup:** Kills stale processes occupying ports `8002`, `8003`, `8008`, `7880`, `7881`, or `7882`.
2. **LiveKit LAN & STUN Config (`config/livekit.yaml`):** Resolves the active primary network adapter IPv4 address, updates `node_ip` and Google STUN servers (`stun.l.google.com:19302`) in `config/livekit.yaml`, while `edumi_core/settings.py` dynamically appends detected host/LAN IPs to `ALLOWED_HOSTS` and `CSRF_TRUSTED_ORIGINS`.
3. **Migrations & Asset Compression:** Executes `manage.py migrate --noinput`, `manage.py collectstatic --noinput`, and `manage.py compress --force` (Django Compressor).
4. **Daemon Dispatch:** Spawns background daemons with dedicated `.stdout.log` / `.stderr.log` streams in `logs/<YYYY-MM-DD>/`:
   - `livekit-bin\livekit-server.exe` (WebRTC SFU on ports 7880, 7881, 7882)
   - `python streaming_service/serve.py` (Daphne ASGI Camera Gateway Microservice on port 8008)
   - `python -m celery -A edumi_core worker -l info -P threads` (Celery Task Worker Fleet)
5. **Port Health Probes:** Verifies TCP socket readiness via `Test-TcpPort` / `Wait-ForPort` before launching the main server.
6. **Daphne SSL Ingress:** Launches `run_ssl_server.py` (Daphne HTTPS/WSS on port `8002`), outputting accessible local and LAN URLs.

### 9.3 Linux Production Systemd & Nginx Topology (`deploy.sh`)

On Ubuntu 20.04/22.04/24.04 LTS production servers (`sudo bash deploy.sh`), EduMi runs a multi-process systemd architecture behind Nginx:
- **6 Load-Balanced Daphne ASGI Workers (`edumi_backend` upstream):** `edumi-auth` (`:8002`), `edumi-admin` (`:8003`), `edumi-meeting` (`:8004`), `edumi-msg` (`:8005`), `edumi-profile` (`:8006`), `edumi-video` (`:8007`).
- **Edge & Async Services:** `edumi-livekit` (`:7880/:7881/:7882`), `edumi-camera` (`streaming_service/serve.py` on `:8008`), and `edumi-celery` (`celery -A edumi_core worker -l info -P threads`).
- **Hardened Nginx Ingress:** Drops unknown/forged `Host` header probes with HTTP `444`, serves `/static/` directly, delegates `/internal_media/` via `X-Accel-Redirect`, proxies `/livekit-proxy/`, `/ws/`, and camera `/feed|/zoom|/test` endpoints, and blocks `.env`/`.py`/`.sqlite3`/`.log` paths.

---

## 10. Verification, Diagnostics & System Telemetry

### 10.1 Daily Structured Telemetry Logging
EduMi organizes logs into daily rotating directories via `DatedFolderRotatingFileHandler` and `SystemPerformanceLoggingMiddleware`:
```
logs/
└── <YYYY-MM-DD>/
    ├── access.log              # Ingress HTTP request method, path, IP, status, device, latency
    ├── system_errors.log       # Server-side tracebacks and Django/app errors
    ├── performance.log         # Slow endpoint & key-path latencies, resident memory usage
    ├── security_audit.log      # Attack signatures (SQLi/XSS/traversal), biometric & auth alerts
    ├── activity_audit.jsonl    # Structured JSONL audit stream of HTTP requests & user context
    ├── crash_reports.log       # Deep crash forensics with request context & tracebacks
    ├── meetings_quiz.log       # In-meeting quiz launch events and student scorecards
    └── user_interactions.log   # Tab switches, video player scrubs, UI engagements
```

### 10.2 Regression Test Suite Verification

EduMi includes a comprehensive 205-test suite across all application modules (`accounts`: 103, `common`: 50, `video_editing`: 20, `meetings`: 9, `attendance`: 7, `cameras`: 6, `assignments`: 4, `rag_assistant`: 4, `videos`: 2) validating security boundaries, admin RBAC, compression algorithms, and identity models:
```bash
python manage.py test --verbosity=1
```

#### Test Execution Audit Log:
```text
Found 205 test(s).
Creating test database for alias 'default'...
System check identified no issues (0 silenced).
...
----------------------------------------------------------------------
Ran 205 tests in 809.334s

OK
Destroying test database for alias 'default'...
```
- **Security Tests:** Confirmed HTTP 403 Forbidden blocks on unauthorized media range access (`/video-editing/media-ranges/assignments/...` and `/media/face_profiles/...`).
- **Identity Tests:** Verified batch identity resolution and 401 Unauthorized blocks on unauthenticated `/api/identity/me/` endpoints.
- **Compression Tests:** Verified WebP image generation, H.265 lecture transcoding, and sub-10s 360p editor proxy generation.

---

## 🏛️ Summary Architecture Matrix

| Architectural Layer | Core Technologies | Primary Responsibilities |
|---|---|---|
| **Presentation Tier** | HTML5, Modular CSS/JS Bundles, Django Compressor, Hotwired Turbo 8, Canvas API, `face-api.js` | Role-isolated bundles (`admin`/`teacher`/`student`), zero-reload uploads, non-destructive timeline UX, client-side biometric pose guidance, anti-cheating telemetry. |
| **Ingress & Proxy Tier** | Nginx Reverse Proxy, WhiteNoise, SSL/TLS | SSL termination, Gzip/Brotli compression, X-Accel-Redirect, static file caching, port multiplexing, reverse proxying. |
| **Application Tier** | Python 3.11+, Django 4.2.9 LTS, Daphne (Twisted ASGI), Django Channels 4.0 | Business logic, relational ORM, WebSocket consumer routing, granular 7-flag RBAC, REST APIs. |
| **Real-Time Media Tier** | LiveKit WebRTC SFU, Daphne ASGI Camera Gateway (Port 8008), OpenCV VideoCapture | Sub-second WebRTC audio/video conferencing, 3-layer SVC simulcast, RTSP & mobile camera ingestion, async MJPEG proxy. |
| **Computer Vision Tier** | OpenCV DNN, YuNet ONNX, SFace ONNX (128-D), HOG + Haar Cascades | Pre-join biometric face verification, ROI variance & motion liveness verification, landmark attention estimation, real-time room head-counting. |
| **Multimedia Processing Tier**| FFmpeg 6+, FFprobe, Pillow, Dynamic GOP Transcoder, Celery 5.3 | Domain-adaptive compression (WebP, H.265, 360p proxies), non-destructive filtergraph compilation, FastStart MP4 rendering, Celery Beat health checks. |
| **Persistence Tier** | PostgreSQL 15+ Enterprise, SQLite3 Resilient Fallback, Redis 7 In-Memory | ACID multi-tenant relational persistence, automated TCP-probed fallback, Channels pub/sub, Celery broker, resilient `cached_db` sessions, rate limiting. |

---

*Document compiled and verified against the EduMi production codebase (`d:\Edumi2`).*

