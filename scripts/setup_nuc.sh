#!/usr/bin/env bash
# ==============================================================================
# EduMi2 — Intel NUC Client Setup Script (CPU-only, Outbound WebSocket)
# Usage:
#   bash scripts/setup_nuc.sh --nuc-id nuc-1 --main-url https://eclass.dei.ac.in
#   sudo bash scripts/setup_nuc.sh --nuc-id nuc-1 --main-url https://eclass.dei.ac.in --install-systemd
# ==============================================================================
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
APP_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
cd "$APP_DIR"

NUC_ID_ARG=""
MAIN_URL_ARG=""
SECRET_ARG=""
INSTALL_SYSTEMD=false

while [[ $# -gt 0 ]]; do
    case "$1" in
        --nuc-id) NUC_ID_ARG="${2:-}"; shift 2 ;;
        --main-url) MAIN_URL_ARG="${2:-}"; shift 2 ;;
        --secret) SECRET_ARG="${2:-}"; shift 2 ;;
        --install-systemd) INSTALL_SYSTEMD=true; shift ;;
        *) echo "Unknown argument: $1"; exit 1 ;;
    esac
done

echo "=== EduMi2 Intel NUC Client Setup ==="

ENV_FILE="$APP_DIR/.env.nuc"
if [[ ! -f "$ENV_FILE" ]]; then
    cp "$APP_DIR/.env.nuc.example" "$ENV_FILE"
    echo "[+] Created $ENV_FILE from .env.nuc.example"
fi

set -a
# shellcheck disable=SC1090
source "$ENV_FILE"
set +a

FINAL_NUC_ID="${NUC_ID_ARG:-${NUC_ID:-$(hostname)}}"
FINAL_MAIN_URL="${MAIN_URL_ARG:-${MAIN_SERVER_URL:-}}"
FINAL_SECRET="${SECRET_ARG:-${CAMERA_SERVICE_SECRET:-}}"

if [[ -z "$MAIN_URL_ARG" && -z "${MAIN_SERVER_URL:-}" && -t 0 ]]; then
    read -r -p "Main Server URL (e.g. https://eclass.dei.ac.in or http://10.17.5.162:8002): " INPUT_MAIN
    FINAL_MAIN_URL="${INPUT_MAIN:-$FINAL_MAIN_URL}"
fi

if [[ -z "$SECRET_ARG" && ( -z "${CAMERA_SERVICE_SECRET:-}" || "${CAMERA_SERVICE_SECRET:-}" == "replace_with_matching_camera_service_secret" ) && -t 0 ]]; then
    read -r -p "CAMERA_SERVICE_SECRET (from Main Server .env): " INPUT_SEC
    FINAL_SECRET="${INPUT_SEC:-$FINAL_SECRET}"
fi

python3 - <<PY
from pathlib import Path
p = Path("$ENV_FILE")
lines = p.read_text().splitlines()
updates = {
    "NUC_ID": "$FINAL_NUC_ID",
    "MAIN_SERVER_URL": "$FINAL_MAIN_URL",
    "CAMERA_SERVICE_SECRET": "$FINAL_SECRET",
}
seen = set()
out = []
for line in lines:
    stripped = line.strip()
    if stripped and not stripped.startswith("#") and "=" in stripped:
        k = stripped.split("=", 1)[0].strip()
        if k in updates:
            out.append(f"{k}={updates[k]}")
            seen.add(k)
            continue
    out.append(line)
for k, v in updates.items():
    if k not in seen:
        out.append(f"{k}={v}")
p.write_text("\n".join(out) + "\n")
PY
echo "[+] Updated $ENV_FILE (NUC_ID=$FINAL_NUC_ID, MAIN_SERVER_URL=$FINAL_MAIN_URL)"

VENV_DIR="$APP_DIR/venv-nuc"
if [[ ! -d "$VENV_DIR" ]]; then
    echo "[+] Creating lightweight Python virtualenv at $VENV_DIR..."
    python3 -m venv "$VENV_DIR"
fi
echo "[+] Installing dependencies from requirements-nuc.txt..."
"$VENV_DIR/bin/pip" install --upgrade pip -q
"$VENV_DIR/bin/pip" install -r "$APP_DIR/requirements-nuc.txt" -q
echo "[+] Python environment ready"

if [[ "$INSTALL_SYSTEMD" == "true" ]]; then
    if [[ "$EUID" -ne 0 ]]; then
        echo "[!] --install-systemd requires root: sudo bash scripts/setup_nuc.sh --install-systemd"
        exit 1
    fi
    cat > /etc/systemd/system/edumi-nuc-client.service <<EOF
[Unit]
Description=EduMi2 Intel NUC Outbound Client (${FINAL_NUC_ID})
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
WorkingDirectory=${APP_DIR}
EnvironmentFile=${ENV_FILE}
ExecStart=${VENV_DIR}/bin/python ${APP_DIR}/streaming_service/nuc_client.py
Restart=always
RestartSec=3
StandardOutput=journal
StandardError=journal

[Install]
WantedBy=multi-user.target
EOF
    systemctl daemon-reload
    systemctl enable edumi-nuc-client
    systemctl restart edumi-nuc-client
    echo "[+] Systemd service installed & started: edumi-nuc-client"
fi

echo ""
echo "=== NUC Client Setup Complete ==="
echo "Start on this Intel NUC:"
echo "  bash scripts/run_nuc.sh start"
echo "  bash scripts/run_nuc.sh status"
echo "  bash scripts/run_nuc.sh logs"
