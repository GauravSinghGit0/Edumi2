# Intel NUC Client Setup Guide (CPU-Only Two-Node Architecture)

This guide explains **what changed**, **what to configure and where**, and **how to start** EduMi2 across:

- **Main Server** (CPU-only HP EliteDesk): Django ASGI (`edumi_core`), Database, Media/Recordings, **LiveKit SFU** (`:7880–7882`), Celery/FFmpeg, and external AI/RAG (`AI_LLM_URL` / Gemini).
- **Intel NUC(s)** (CPU-only client inside college LAN): Lightweight outbound client ([streaming_service/nuc_client.py](../streaming_service/nuc_client.py)) that reads local classroom RTSP/IP cameras, runs OpenCV decoding/zoom/head-counting on NUC CPU, and pushes frames & counts outbound to Main Server over WebSocket (`/ws/nuc-agent/`).
  - **No public IP, no domain, and no open inbound ports** are required on the NUC.
  - **Supports 1, 2, or more NUCs** (`nuc-1`, `nuc-2`, ...) with zero code changes.

---

## 1. How Data Flows

```text
Student 1 (Assignments/Quiz/Notes) <---> Main Server (eclass.dei.ac.in)

IP Camera (Classroom LAN)
   │  RTSP / HTTP
   ▼
Intel NUC (nuc_client.py — OpenCV decode, resize, zoom, headcount)
   │  Outbound WebSocket (ws(s)://<MAIN_SERVER>/ws/nuc-agent/)
   ▼
Main Server (eclass.dei.ac.in — relays MJPEG to browsers & saves HeadCountLog)
   ├──────────────────────┐
   ▼                      ▼
Teacher Browser     Student 2 Browser
```

*(If no NUC client is connected, Main Server automatically falls back to local `:8008` / in-process OpenCV.)*

---

## 2. All Files Changed & Added

### Modified Files (Main Server & Shared)

| File | What Changed |
|---|---|
| `.env` | Added explicit `CAMERA_SERVICE_SECRET` (LiveKit & `CAMERA_SERVICE_URL` remain on `127.0.0.1` on Main Server). |
| `cameras/models.py` | Added optional `Camera.nuc_id` (`blank=True, default=''`) to pin a camera to a specific NUC (blank = auto-pick any connected NUC). |
| `cameras/routing.py` | Registered `/ws/nuc-agent/` (`NucAgentConsumer`) for outbound NUC client WebSocket connections. |
| `cameras/views/service_client.py` | Unified dispatch (`proxy_camera_feed`, `call_nuc_or_http`, `get_all_active_headcount_sessions`, `make_streaming_response`) routing camera feeds, tests, probes, zoom, cache clear, and head-counting to connected NUC client(s) first (with `:8008`/local fallback) and ASGI-safe streaming. |
| `cameras/views/camera_views.py` | Routed `_rtsp_feed`, `_try_http_stream`, `_offline_frame`, `test_camera`, and `_probe_rtsp` through `service_client.py`. |
| `cameras/views/streaming_views.py` | Routed `camera_feed_proxy`, `update_zoom`, and `clear_stream_cache` through `service_client.py`. |
| `cameras/views/head_count_views.py` | Routed `head_count_dashboard`, `start_head_count`, `stop_head_count`, and `head_count_api` through `service_client.py` (replaced hardcoded `localhost:8003`). |
| `cameras/views/__init__.py` & `cameras/urls/camera.py` | Added `/cameras/internal/nucs/` (`internal_nuc_list`) diagnostic endpoint. |
| `cameras/head_count_service.py` | Guarded `cv2.HOGDescriptor` / `cv2.CascadeClassifier` init so `edumi_core` imports cleanly even with OpenCV 5.0 in Main Server's `venv`. |
| `common/system_health.py` | Updated `check_camera_gateway()` to display connected outbound NUC clients (`N NUC Client(s)`). |
| `streaming_service/camera_api/views/streamer.py` | Extracted `probe_rtsp_stream()` helper shared by `rtsp_views.py` and `nuc_client.py`. |
| `streaming_service/camera_api/views/rtsp_views.py` | Reused `probe_rtsp_stream()` from `streamer.py`. |
| `streaming_service/camera_api/views/__init__.py` | Guarded Django view imports when `DJANGO_SETTINGS_MODULE` is unset so the lightweight NUC client runs without Django installed. |

### New Files Created

| File | Purpose |
|---|---|
| `cameras/nuc_bridge.py` | `NucAgentConsumer` WebSocket endpoint, multi-NUC registry (`list_connected_nucs`, `pick_nuc_id`), RPC bridge (`send_nuc_command_sync`), and outbound frame streamer (`stream_frames_from_nuc_async` / `_sync`). Supports both `InMemoryChannelLayer` and multi-worker `RedisChannelLayer`. |
| `cameras/migrations/0024_camera_nuc_id.py` | Adds optional `nuc_id` column to `cameras_camera`. |
| `cameras/views/internal_views.py` | Secret-authenticated `/cameras/internal/nucs/` endpoint listing online NUC clients. |
| `cameras/views/service_client.py` | Main Server NUC/HTTP dispatch & ASGI streaming adapter. |
| `streaming_service/nuc_client.py` | Lightweight CPU-only outbound NUC client (OpenCV streaming, zoom, RTSP probe, headcount). |
| `streaming_service/camera_api/views/head_detector.py` | Pure-OpenCV HOG + Haar head detector (no Django ORM dependency). |
| `requirements-nuc.txt` | Minimal NUC dependencies (`opencv-python-headless`, `numpy`, `websockets`, `requests`, `python-dotenv`). |
| `.env.nuc.example` | NUC client configuration template. |
| `scripts/setup_nuc.sh` | Sets up `.env.nuc`, creates `venv-nuc`, installs `requirements-nuc.txt`, and optionally installs `edumi-nuc-client.service`. |
| `scripts/run_nuc.sh` | CLI runner on the NUC (`start`, `stop`, `restart`, `status`, `logs`). |
| `scripts/export_nuc_bundle.sh` | Builds `dist/edumi-nuc-client.tar.gz` (~16 KB) for copying to NUCs. |
| `docs/NUC_CLIENT_SETUP.md` | This guide. |

---

## 3. What to Change & Where

### A. Main Server — `/home/core/ubuntu/Edumi2/.env`
LiveKit and AI stay on Main Server (`127.0.0.1:7880` and your `AI_LLM_URL`). Just keep `CAMERA_SERVICE_SECRET` set (already added in `.env`):

```dotenv
CAMERA_SERVICE_PORT=8008
CAMERA_SERVICE_URL=http://127.0.0.1:8008
CAMERA_SERVICE_SECRET=<copy-this-exact-secret-to-nuc>
```

### B. Intel NUC — `.env.nuc` (created by `scripts/setup_nuc.sh`)
```dotenv
NUC_ID=nuc-1
MAIN_SERVER_URL=https://eclass.dei.ac.in
NUC_VERIFY_SSL=false
CAMERA_SERVICE_SECRET=<same-CAMERA_SERVICE_SECRET-as-Main-Server-.env>
```
*(To add a 2nd or 3rd NUC, set `NUC_ID=nuc-2`, `NUC_ID=nuc-3`, etc.)*

---

## 4. How to Start Everything

### Step 1 — Update & Start Services on the Main Server
Your Main Server's systemd units currently still reference the legacy `school_project` / `camera_service` paths from before `edumi_core` / `streaming_service`. Update them once and apply DB migrations:

```bash
cd /home/core/ubuntu/Edumi2

# 1. Apply pending database migrations (including Camera.nuc_id)
./venv/bin/python manage.py migrate --settings=edumi_core.settings

# 2. Update systemd units from legacy names to edumi_core & streaming_service
sudo sed -i 's/school_project/edumi_core/g; s|camera_service/serve.py|streaming_service/serve.py|g' /etc/systemd/system/edumi-*.service
sudo systemctl daemon-reload

# 3. Restart Main Server services
sudo systemctl restart edumi-livekit edumi-auth edumi-admin edumi-meeting edumi-msg edumi-profile edumi-video edumi-camera edumi-celery
```
*(Optional: if you want Redis for multi-worker NUC WebSocket routing & Celery, install/start it with `sudo apt install -y redis-server && sudo systemctl enable --now redis-server`, then restart `edumi-*`.)*

---

### Step 2 — Copy & Start on the Intel NUC (No Open Ports Needed)

**On the Main Server** (build and copy the 16 KB client bundle):
```bash
cd /home/core/ubuntu/Edumi2
bash scripts/export_nuc_bundle.sh
scp dist/edumi-nuc-client.tar.gz <nuc-user>@<NUC_LOCAL_IP>:~/
```

**On the Intel NUC:**
```bash
mkdir -p ~/edumi-nuc && tar -xzf ~/edumi-nuc-client.tar.gz -C ~/edumi-nuc
cd ~/edumi-nuc

# Setup (creates .env.nuc and installs minimal Python packages)
bash scripts/setup_nuc.sh \
  --nuc-id nuc-1 \
  --main-url https://eclass.dei.ac.in \
  --secret "<CAMERA_SERVICE_SECRET_FROM_MAIN_ENV>"

# Start NUC client in background
bash scripts/run_nuc.sh start
bash scripts/run_nuc.sh status
bash scripts/run_nuc.sh logs
```

**Or install on the NUC to auto-start on boot (with `sudo`):**
```bash
sudo bash scripts/setup_nuc.sh \
  --nuc-id nuc-1 \
  --main-url https://eclass.dei.ac.in \
  --secret "<CAMERA_SERVICE_SECRET_FROM_MAIN_ENV>" \
  --install-systemd
sudo systemctl status edumi-nuc-client
```

*(To stop/restart later without systemd: `bash scripts/run_nuc.sh stop` / `restart`.)*

---

### Step 3 — Verify Main Server ↔ Intel NUC Communication

Run on the **Main Server**:
```bash
curl -H "X-Camera-Service-Secret: <CAMERA_SERVICE_SECRET_FROM_MAIN_ENV>" \
     http://127.0.0.1:8002/cameras/internal/nucs/
```
Expected response when connected:
```json
{"count": 1, "nucs": [{"nuc_id": "nuc-1", ...}]}
```
