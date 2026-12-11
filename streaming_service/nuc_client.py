"""
Outbound Intel NUC Client Agent (CPU-only, no public IP or open inbound ports needed).

Connects outbound via WebSocket to Main Server:
    ws(s)://<MAIN_SERVER_URL>/ws/nuc-agent/?nuc_id=<NUC_ID>

Runs classroom camera OpenCV decoding, JPEG encoding, digital zoom, RTSP tests,
and AI head-counting locally on the NUC, pushing frames & counts back to Main Server.
"""
import asyncio
import json
import logging
import os
import socket
import ssl
import sys
import threading
import time
from pathlib import Path
from urllib.parse import quote, urlparse

import cv2
import websockets

BASE_DIR = Path(__file__).resolve().parent
ROOT_DIR = BASE_DIR.parent
sys.path.insert(0, str(BASE_DIR))

try:
    from dotenv import load_dotenv
    for env_file in (ROOT_DIR / '.env.nuc', BASE_DIR / '.env.nuc', ROOT_DIR / '.env'):
        if env_file.exists():
            load_dotenv(env_file, override=False)
except ImportError:
    pass

from camera_api.views.head_detector import StandaloneHeadDetector
from camera_api.views.streamer import camera_manager, probe_rtsp_stream

logging.basicConfig(
    level=logging.INFO,
    format='[%(asctime)s] %(levelname)s [nuc_client:%(lineno)d] %(message)s',
    datefmt='%H:%M:%S',
)
logger = logging.getLogger('nuc_client')

QUALITY_ALIASES = {
    '4k': '4k', '2k': '2k', 'high': 'high', '1080p': 'high',
    'auto': 'auto', 'med': 'med', '720p': 'med', '480p': 'med',
    'low': 'low', '360p': 'low',
}
STREAM_THROTTLES = {'4k': 0.05, '2k': 0.05, 'high': 0.05, 'auto': 0.05, 'med': 0.05, 'low': 0.10}


def build_ws_url(main_url: str, nuc_id: str, hostname: str, secret: str) -> str:
    raw = main_url.strip().rstrip('/')
    if raw.startswith('https://'):
        ws_base = 'wss://' + raw[len('https://'):]
    elif raw.startswith('http://'):
        ws_base = 'ws://' + raw[len('http://'):]
    elif raw.startswith(('ws://', 'wss://')):
        ws_base = raw
    else:
        ws_base = 'ws://' + raw
    return (
        f"{ws_base}/ws/nuc-agent/"
        f"?nuc_id={quote(nuc_id)}&hostname={quote(hostname)}&secret={quote(secret)}"
    )


class NucClientAgent:
    def __init__(self, main_url: str, nuc_id: str, secret: str, verify_ssl: bool = True):
        self.main_url = main_url
        self.nuc_id = nuc_id
        self.secret = secret
        self.verify_ssl = verify_ssl
        self.hostname = socket.gethostname()
        self.stream_tasks = {}
        self.hc_lock = threading.Lock()
        self.hc_sessions = {}
        self.detector = StandaloneHeadDetector()
        self._ws = None
        self._loop = None

    async def _send_json(self, obj: dict):
        ws = self._ws
        if ws is not None:
            await ws.send(json.dumps(obj))

    def _emit_headcount_log(self, info: dict, count: int, confidence: float):
        loop = self._loop
        ws = self._ws
        if loop is None or ws is None:
            return
        msg = {
            'type': 'headcount_log',
            'data': {
                'camera_type': info['camera_type'],
                'camera_id': info['camera_id'],
                'camera_name': info['camera_name'],
                'classroom_id': info.get('classroom_id') or None,
                'head_count': count,
                'confidence_score': confidence,
            },
        }
        try:
            asyncio.run_coroutine_threadsafe(self._send_json(msg), loop)
        except Exception:
            pass

    def _headcount_worker(self, session_key: str, info: dict):
        os.environ['OPENCV_FFMPEG_CAPTURE_OPTIONS'] = 'rtsp_transport;tcp'
        stream_url = info['stream_url']
        interval = max(5, int(info.get('interval', 30)))

        while info.get('running'):
            cap = None
            try:
                cap = cv2.VideoCapture(stream_url, cv2.CAP_FFMPEG)
                cap.set(cv2.CAP_PROP_OPEN_TIMEOUT_MSEC, 5000)
                if cap.isOpened():
                    ret, frame = cap.read()
                    if ret and frame is not None:
                        count, _, _, confidence, _ = self.detector.detect_heads(frame)
                        with self.hc_lock:
                            if session_key in self.hc_sessions:
                                self.hc_sessions[session_key]['current_count'] = int(count)
                                self.hc_sessions[session_key]['confidence'] = float(confidence)
                                self.hc_sessions[session_key]['last_updated'] = time.time()
                        self._emit_headcount_log(info, int(count), float(confidence))
            except Exception as exc:
                logger.warning(f"Headcount error ({session_key}): {exc}")
            finally:
                if cap is not None:
                    try:
                        cap.release()
                    except Exception:
                        pass

            for _ in range(interval):
                if not info.get('running'):
                    break
                time.sleep(1)

    async def _push_stream(self, stream_id: str, camera_id: int, stream_url: str, quality: str):
        q = QUALITY_ALIASES.get(quality, 'med')
        delay = STREAM_THROTTLES.get(q, 0.05)
        streamer = camera_manager.get_streamer(camera_id, stream_url)
        streamer.acquire_viewer()
        last_seq = None
        prefix = f"FRM:{stream_id}:".encode('ascii')
        try:
            while True:
                seq, frame = streamer.get_adaptive_frame_with_seq(q, last_seq=last_seq)
                if frame and self._ws is not None:
                    last_seq = seq
                    await self._ws.send(prefix + frame)
                await asyncio.sleep(delay)
        except (asyncio.CancelledError, websockets.ConnectionClosed):
            pass
        except Exception as exc:
            logger.warning(f"Stream pusher error ({stream_id}): {exc}")
        finally:
            streamer.release_viewer()
            self.stream_tasks.pop(stream_id, None)

    async def _handle_command(self, msg: dict):
        action = msg.get('action')
        payload = msg.get('payload') or {}
        req_id = msg.get('req_id')
        reply_channel = msg.get('reply_channel', '')

        if action == 'start_stream':
            stream_id = payload['stream_id']
            if stream_id not in self.stream_tasks:
                task = asyncio.create_task(self._push_stream(
                    stream_id=stream_id,
                    camera_id=int(payload['camera_id']),
                    stream_url=payload['stream_url'],
                    quality=payload.get('quality', 'med'),
                ))
                self.stream_tasks[stream_id] = task
            return

        if action == 'stop_stream':
            task = self.stream_tasks.pop(payload.get('stream_id'), None)
            if task and not task.done():
                task.cancel()
            return

        data = {'_status': 200}
        try:
            if action == 'test_camera':
                results = await asyncio.to_thread(probe_rtsp_stream, payload['stream_url'], 10000)
                ok = [r for r in results if r['status'] == 'success']
                data = {
                    '_status': 200,
                    'status': 'success' if ok else 'error',
                    'camera_id': payload.get('camera_id'),
                    'camera_name': payload.get('camera_name', ''),
                    'results': results,
                    'overall_status': 'success' if ok else 'failed',
                    'working_methods': [r['method'] for r in ok],
                }

            elif action == 'probe_rtsp':
                url = payload.get('stream_url', '')
                results = await asyncio.to_thread(probe_rtsp_stream, url, 5000)
                ok = any(r['status'] == 'success' for r in results)
                data = {
                    '_status': 200,
                    'overall_status': 'success' if ok else 'failed',
                    'results': results,
                    'hint': (
                        f"RTSP reachable from NUC client '{self.nuc_id}' at {url}"
                        if ok else
                        f"Cannot reach {url} from NUC client '{self.nuc_id}'."
                    ),
                }

            elif action == 'set_zoom':
                streamer = camera_manager.get_streamer(int(payload['camera_id']), payload['stream_url'])
                if streamer.set_zoom(payload.get('level', 1.0), payload.get('x'), payload.get('y')):
                    data = {
                        '_status': 200,
                        'status': 'success',
                        'zoom': streamer.zoom_level,
                        'x': streamer.zoom_center_x,
                        'y': streamer.zoom_center_y,
                    }
                else:
                    data = {'_status': 400, 'status': 'error', 'message': 'Invalid zoom level'}

            elif action == 'clear_cache':
                camera_manager.get_streamer(int(payload['camera_id']), payload['stream_url'], force_restart=True)
                data = {'_status': 200, 'status': 'success', 'message': 'Stream cache cleared'}

            elif action == 'start_headcount':
                cam_type = payload.get('camera_type', 'rtsp')
                cam_id = int(payload['camera_id'])
                session_key = f"{cam_type}_{cam_id}"
                with self.hc_lock:
                    already = session_key in self.hc_sessions and self.hc_sessions[session_key].get('running')
                if already:
                    data = {'_status': 200, 'status': 'already_running', 'session_key': session_key}
                else:
                    info = {
                        'camera_type': cam_type,
                        'camera_id': cam_id,
                        'camera_name': payload.get('camera_name', f'Camera {cam_id}'),
                        'stream_url': payload['stream_url'],
                        'classroom_id': payload.get('classroom_id', ''),
                        'interval': int(payload.get('interval') or 30),
                        'status': 'running',
                        'running': True,
                        'current_count': 0,
                        'confidence': 0.0,
                        'started_at': time.time(),
                        'last_updated': None,
                    }
                    t = threading.Thread(target=self._headcount_worker, args=(session_key, info), daemon=True)
                    with self.hc_lock:
                        self.hc_sessions[session_key] = info
                    t.start()
                    data = {'_status': 200, 'status': 'started', 'session_key': session_key}

            elif action == 'stop_headcount':
                cam_type = payload.get('camera_type', 'rtsp')
                cam_id = int(payload['camera_id'])
                session_key = f"{cam_type}_{cam_id}"
                with self.hc_lock:
                    info = self.hc_sessions.pop(session_key, None)
                if info:
                    info['running'] = False
                    data = {'_status': 200, 'status': 'stopped', 'session_key': session_key}
                else:
                    data = {'_status': 404, 'status': 'not_found'}

            elif action == 'headcount_status':
                cam_type = payload.get('camera_type', 'rtsp')
                cam_id = int(payload['camera_id'])
                session_key = f"{cam_type}_{cam_id}"
                with self.hc_lock:
                    info = self.hc_sessions.get(session_key)
                    if not info:
                        data = {'_status': 200, 'camera_type': cam_type, 'camera_id': cam_id, 'is_active': False, 'current_count': 0}
                    else:
                        data = {
                            '_status': 200,
                            'camera_type': cam_type,
                            'camera_id': cam_id,
                            'is_active': bool(info.get('running')),
                            'current_count': info.get('current_count', 0),
                            'confidence': info.get('confidence', 0.0),
                            'last_updated': info.get('last_updated'),
                        }

            elif action == 'active_headcounts':
                with self.hc_lock:
                    public_map = {
                        k: {kk: vv for kk, vv in v.items() if kk != 'stream_url'}
                        for k, v in self.hc_sessions.items()
                    }
                data = {'_status': 200, 'active_sessions': public_map}

            else:
                data = {'_status': 400, 'error': f'Unknown action: {action}'}
        except Exception as exc:
            data = {'_status': 500, 'error': str(exc)}

        if req_id:
            await self._send_json({
                'type': 'response',
                'req_id': req_id,
                'reply_channel': reply_channel,
                'data': data,
            })

    async def _heartbeat_loop(self):
        while True:
            await asyncio.sleep(15)
            with self.hc_lock:
                hc_cnt = len(self.hc_sessions)
            await self._send_json({
                'type': 'heartbeat',
                'hostname': self.hostname,
                'active_streams': len(self.stream_tasks),
                'active_headcounts': hc_cnt,
            })

    async def run_forever(self):
        self._loop = asyncio.get_running_loop()
        ws_url = build_ws_url(self.main_url, self.nuc_id, self.hostname, self.secret)
        ssl_ctx = None
        if ws_url.startswith('wss://') and not self.verify_ssl:
            ssl_ctx = ssl._create_unverified_context()

        backoff = 2
        while True:
            try:
                logger.info(f"Connecting outbound as NUC client '{self.nuc_id}' -> {urlparse(ws_url).scheme}://{urlparse(ws_url).netloc}/ws/nuc-agent/")
                async with websockets.connect(
                    ws_url,
                    ssl=ssl_ctx,
                    ping_interval=20,
                    ping_timeout=20,
                    max_size=16 * 1024 * 1024,
                    additional_headers={
                        'X-Camera-Service-Secret': self.secret,
                        'X-Nuc-Id': self.nuc_id,
                    },
                ) as ws:
                    self._ws = ws
                    backoff = 2
                    logger.info(f"Connected to Main Server as '{self.nuc_id}'!")
                    hb_task = asyncio.create_task(self._heartbeat_loop())
                    try:
                        async for raw in ws:
                            if isinstance(raw, str):
                                msg = json.loads(raw)
                                if msg.get('type') == 'command':
                                    asyncio.create_task(self._handle_command(msg))
                    finally:
                        hb_task.cancel()
                        for t in list(self.stream_tasks.values()):
                            t.cancel()
                        self.stream_tasks.clear()
                        self._ws = None
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                logger.warning(f"Disconnected from Main Server ({exc}). Retrying in {backoff}s...")
                await asyncio.sleep(backoff)
                backoff = min(15, backoff * 2)


if __name__ == '__main__':
    main_url = (os.environ.get('MAIN_SERVER_URL') or '').strip()
    if not main_url:
        logger.error("MAIN_SERVER_URL is required in .env.nuc or environment (e.g. https://eclass.dei.ac.in or http://10.17.5.162:8002)")
        sys.exit(1)

    nuc_id = (os.environ.get('NUC_ID') or socket.gethostname() or 'nuc-1').strip()
    secret = (os.environ.get('CAMERA_SERVICE_SECRET') or os.environ.get('STREAMING_SERVICE_SECRET') or '').strip()
    if not secret:
        logger.error("CAMERA_SERVICE_SECRET is required and must match Main Server's .env")
        sys.exit(1)

    verify_ssl = os.environ.get('NUC_VERIFY_SSL', 'false').lower() in ('true', '1', 'yes')
    agent = NucClientAgent(main_url=main_url, nuc_id=nuc_id, secret=secret, verify_ssl=verify_ssl)
    try:
        asyncio.run(agent.run_forever())
    except KeyboardInterrupt:
        logger.info("NUC client stopped.")
