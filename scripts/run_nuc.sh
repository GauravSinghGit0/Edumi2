#!/usr/bin/env bash
# ==============================================================================
# EduMi2 — Intel NUC Client Runner
# Usage: bash scripts/run_nuc.sh {start|stop|restart|status|logs}
# ==============================================================================
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
APP_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
cd "$APP_DIR"

LOG_DIR="$APP_DIR/logs"
PID_DIR="$APP_DIR/logs/pids"
mkdir -p "$LOG_DIR" "$PID_DIR"

if [[ -f "$APP_DIR/.env.nuc" ]]; then
    set -a
    # shellcheck disable=SC1091
    source "$APP_DIR/.env.nuc"
    set +a
fi

VENV_PY="$APP_DIR/venv-nuc/bin/python"
[[ -x "$VENV_PY" ]] || VENV_PY="$APP_DIR/venv/bin/python"
PID_FILE="$PID_DIR/nuc_client.pid"

is_running() {
    if [[ -f "$PID_FILE" ]]; then
        local pid
        pid="$(cat "$PID_FILE" 2>/dev/null || true)"
        if [[ -n "$pid" ]] && kill -0 "$pid" 2>/dev/null; then
            return 0
        fi
    fi
    return 1
}

case "${1:-status}" in
    start)
        if [[ ! -x "$VENV_PY" ]]; then
            echo "[!] Python venv missing. Run: bash scripts/setup_nuc.sh"
            exit 1
        fi
        if [[ -z "${MAIN_SERVER_URL:-}" ]]; then
            echo "[!] MAIN_SERVER_URL is not set in .env.nuc"
            exit 1
        fi
        if is_running; then
            echo "[=] NUC Client already running (PID $(cat "$PID_FILE"))"
        else
            nohup "$VENV_PY" "$APP_DIR/streaming_service/nuc_client.py" > "$LOG_DIR/nuc-client.log" 2>&1 &
            echo $! > "$PID_FILE"
            echo "[+] Started NUC Client (${NUC_ID:-nuc-1} -> ${MAIN_SERVER_URL}, PID $(cat "$PID_FILE"))"
        fi
        ;;
    stop)
        if is_running; then
            pid="$(cat "$PID_FILE")"
            kill "$pid" 2>/dev/null || true
            sleep 1
            kill -9 "$pid" 2>/dev/null || true
            echo "[-] Stopped NUC Client (PID $pid)"
        fi
        rm -f "$PID_FILE"
        ;;
    restart)
        "$0" stop
        sleep 1
        "$0" start
        ;;
    status)
        if is_running; then
            echo "[UP]   NUC Client  PID=$(cat "$PID_FILE")  nuc_id=${NUC_ID:-nuc-1} -> ${MAIN_SERVER_URL:-unset}"
        else
            echo "[DOWN] NUC Client"
        fi
        ;;
    logs)
        touch "$LOG_DIR/nuc-client.log"
        tail -n 50 -f "$LOG_DIR/nuc-client.log"
        ;;
    *)
        echo "Usage: $0 {start|stop|restart|status|logs}"
        exit 1
        ;;
esac
