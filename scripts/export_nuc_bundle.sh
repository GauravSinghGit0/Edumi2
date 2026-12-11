#!/usr/bin/env bash
# ==============================================================================
# Export a tiny Intel NUC Client package (~20 KB, no DB/LiveKit/Django bloat)
# Output: dist/edumi-nuc-client.tar.gz
# ==============================================================================
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
APP_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
cd "$APP_DIR"

mkdir -p "$APP_DIR/dist"
OUT="$APP_DIR/dist/edumi-nuc-client.tar.gz"

tar -czf "$OUT" \
    --exclude='*/__pycache__' \
    --exclude='*.pyc' \
    streaming_service/nuc_client.py \
    streaming_service/camera_api/__init__.py \
    streaming_service/camera_api/views/__init__.py \
    streaming_service/camera_api/views/streamer.py \
    streaming_service/camera_api/views/head_detector.py \
    requirements-nuc.txt \
    .env.nuc.example \
    scripts/setup_nuc.sh \
    scripts/run_nuc.sh

echo "[+] Created NUC client bundle: $OUT ($(du -h "$OUT" | awk '{print $1}'))"
echo "Copy to Intel NUC:"
echo "  scp $OUT user@<NUC_LOCAL_IP>:~/"
echo "On Intel NUC:"
echo "  mkdir -p ~/edumi-nuc && tar -xzf ~/edumi-nuc-client.tar.gz -C ~/edumi-nuc"
echo "  cd ~/edumi-nuc && bash scripts/setup_nuc.sh && bash scripts/run_nuc.sh start"
