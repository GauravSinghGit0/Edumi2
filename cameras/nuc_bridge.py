"""
Outbound Intel NUC Client WebSocket Bridge & Multi-NUC Registry.

Allows 1, 2, or N Intel NUC clients behind NAT/firewalls (no public IP or
open inbound ports required) to connect outbound to Main Server at:
    ws(s)://<MAIN_SERVER>/ws/nuc-agent/?nuc_id=<NUC_ID>

Supports both:
  - Single-process dev/test (`InMemoryChannelLayer` via main loop dispatch)
  - Multi-worker production (`RedisChannelLayer` across all Daphne workers)
"""
import asyncio
import concurrent.futures
import json
import logging
import queue
import threading
import time
import uuid
from urllib.parse import parse_qs

from asgiref.sync import async_to_sync, sync_to_async
from channels.generic.websocket import AsyncWebsocketConsumer
from channels.layers import get_channel_layer
from django.conf import settings
from django.core.cache import cache
from django.utils import timezone
from django.utils.crypto import constant_time_compare

logger = logging.getLogger('cameras')

NUC_REGISTRY_CACHE_KEY = 'edumi:nuc_agents:v1'
NUC_HEARTBEAT_TTL_SECONDS = 45

_local_lock = threading.Lock()
_local_nucs = {}          # nuc_id -> {'consumer': NucAgentConsumer, 'loop': AbstractEventLoop, 'meta': dict}
_local_pending = {}       # req_id -> concurrent.futures.Future
_local_streams = {}       # stream_id -> queue.Queue


def _is_redis_channel_layer(layer) -> bool:
    return layer is not None and 'redis' in layer.__class__.__name__.lower()


def _load_cache_registry() -> dict:
    try:
        data = cache.get(NUC_REGISTRY_CACHE_KEY) or {}
        if isinstance(data, dict):
            now = time.time()
            return {
                k: v for k, v in data.items()
                if now - float(v.get('last_seen', 0)) <= NUC_HEARTBEAT_TTL_SECONDS
            }
    except Exception:
        pass
    return {}


def _save_cache_registry(reg: dict):
    try:
        cache.set(NUC_REGISTRY_CACHE_KEY, reg, timeout=NUC_HEARTBEAT_TTL_SECONDS * 2)
    except Exception:
        pass


def register_nuc_node(nuc_id: str, meta: dict):
    now = time.time()
    entry = {
        'nuc_id': nuc_id,
        'hostname': meta.get('hostname', nuc_id),
        'last_seen': now,
        'active_streams': int(meta.get('active_streams', 0)),
        'active_headcounts': int(meta.get('active_headcounts', 0)),
        'mode': 'client',
    }
    reg = _load_cache_registry()
    reg[nuc_id] = entry
    _save_cache_registry(reg)


def unregister_nuc_node(nuc_id: str):
    reg = _load_cache_registry()
    if nuc_id in reg:
        reg.pop(nuc_id, None)
        _save_cache_registry(reg)


def list_connected_nucs() -> list:
    """Return currently online NUC client descriptors."""
    merged = _load_cache_registry()
    now = time.time()
    with _local_lock:
        for nuc_id, info in _local_nucs.items():
            meta = dict(info.get('meta', {}))
            meta['nuc_id'] = nuc_id
            meta.setdefault('last_seen', now)
            merged[nuc_id] = meta
    return [
        v for v in merged.values()
        if now - float(v.get('last_seen', 0)) <= NUC_HEARTBEAT_TTL_SECONDS
    ]


def pick_nuc_id(camera=None, preferred_nuc_id: str = None):
    """
    Pick an online NUC client ID:
      1. Explicit preferred_nuc_id or camera.nuc_id if online
      2. Freshest online NUC if camera has no pinned nuc_id
      3. None if no NUC client is connected (or pinned NUC is offline)
    """
    online = {n['nuc_id']: n for n in list_connected_nucs()}
    if not online:
        return None

    target = (preferred_nuc_id or getattr(camera, 'nuc_id', '') or '').strip()
    if target:
        return target if target in online else None

    freshest = max(online.values(), key=lambda n: float(n.get('last_seen', 0)))
    return freshest['nuc_id']


def _save_headcount_log_sync(payload: dict):
    from cameras.models import HeadCountLog
    now = timezone.localtime(timezone.now())
    classroom_id = payload.get('classroom_id') or None
    HeadCountLog.objects.create(
        camera_type=str(payload.get('camera_type', 'rtsp'))[:10],
        camera_id=int(payload.get('camera_id', 0)),
        camera_name=str(payload.get('camera_name', 'Camera'))[:100],
        classroom_id=int(classroom_id) if str(classroom_id).isdigit() else None,
        head_count=int(payload.get('head_count', 0)),
        confidence_score=float(payload.get('confidence_score', 0.0)),
        date=now.date(),
        hour=now.hour,
    )


class NucAgentConsumer(AsyncWebsocketConsumer):
    """WebSocket endpoint on Main Server accepting outbound connections from Intel NUC clients."""

    async def connect(self):
        qs = parse_qs(self.scope.get('query_string', b'').decode('utf-8', errors='ignore'))
        headers = {k.decode('latin1').lower(): v.decode('latin1') for k, v in self.scope.get('headers', [])}

        provided_secret = (
            headers.get('x-camera-service-secret')
            or headers.get('x-streaming-service-secret')
            or (qs.get('secret') or [''])[0]
        ).strip()
        expected_secret = getattr(settings, 'CAMERA_SERVICE_SECRET', '')

        if not expected_secret or not provided_secret or not constant_time_compare(provided_secret, expected_secret):
            logger.warning("Rejected unauthorized NUC agent WebSocket connection")
            await self.close(code=4401)
            return

        raw_nuc_id = (
            (qs.get('nuc_id') or [''])[0]
            or headers.get('x-nuc-id')
            or 'nuc-1'
        ).strip()
        self.nuc_id = ''.join(ch for ch in raw_nuc_id if ch.isalnum() or ch in ('-', '_'))[:64] or 'nuc-1'
        self.group_name = f"nuc_agent_{self.nuc_id}"

        await self.channel_layer.group_add(self.group_name, self.channel_name)
        await self.accept()

        loop = asyncio.get_running_loop()
        meta = {
            'nuc_id': self.nuc_id,
            'hostname': (qs.get('hostname') or [self.nuc_id])[0],
            'last_seen': time.time(),
            'active_streams': 0,
            'active_headcounts': 0,
            'mode': 'client',
        }
        with _local_lock:
            _local_nucs[self.nuc_id] = {'consumer': self, 'loop': loop, 'meta': meta}
        await sync_to_async(register_nuc_node)(self.nuc_id, meta)
        logger.info(f"NUC client connected: {self.nuc_id}")

    async def disconnect(self, close_code):
        if hasattr(self, 'group_name'):
            try:
                await self.channel_layer.group_discard(self.group_name, self.channel_name)
            except Exception:
                pass
        if hasattr(self, 'nuc_id'):
            with _local_lock:
                cur = _local_nucs.get(self.nuc_id)
                if cur and cur.get('consumer') is self:
                    _local_nucs.pop(self.nuc_id, None)
            await sync_to_async(unregister_nuc_node)(self.nuc_id)
            logger.info(f"NUC client disconnected: {self.nuc_id} (code={close_code})")

    async def receive(self, text_data=None, bytes_data=None):
        if bytes_data is not None:
            if bytes_data.startswith(b'FRM:'):
                rest = bytes_data[4:]
                sep = rest.find(b':')
                if sep != -1:
                    stream_id = rest[:sep].decode('ascii', errors='ignore')
                    frame_bytes = rest[sep + 1:]
                    await self._dispatch_stream_frame(stream_id, frame_bytes)
            return

        if not text_data:
            return

        try:
            msg = json.loads(text_data)
        except Exception:
            return

        msg_type = msg.get('type')
        if msg_type == 'heartbeat':
            meta = {
                'nuc_id': self.nuc_id,
                'hostname': msg.get('hostname', self.nuc_id),
                'last_seen': time.time(),
                'active_streams': msg.get('active_streams', 0),
                'active_headcounts': msg.get('active_headcounts', 0),
                'mode': 'client',
            }
            with _local_lock:
                if self.nuc_id in _local_nucs:
                    _local_nucs[self.nuc_id]['meta'] = meta
            await sync_to_async(register_nuc_node)(self.nuc_id, meta)
            await self.send(text_data=json.dumps({'type': 'heartbeat_ack', 'ts': time.time()}))

        elif msg_type == 'response':
            req_id = msg.get('req_id')
            data = msg.get('data', {})
            reply_channel = msg.get('reply_channel')

            with _local_lock:
                fut = _local_pending.pop(req_id, None)
            if fut is not None and not fut.done():
                fut.set_result(data)
                return

            if reply_channel and self.channel_layer is not None:
                await self.channel_layer.send(reply_channel, {
                    'type': 'nuc.reply',
                    'req_id': req_id,
                    'data': data,
                })

        elif msg_type == 'stream_end':
            stream_id = msg.get('stream_id')
            if stream_id:
                await self._dispatch_stream_frame(stream_id, None)

        elif msg_type == 'headcount_log':
            try:
                await sync_to_async(_save_headcount_log_sync)(msg.get('data', {}))
            except Exception as exc:
                logger.warning(f"Failed saving headcount log from NUC {self.nuc_id}: {exc}")

    async def _dispatch_stream_frame(self, stream_id: str, frame_bytes):
        with _local_lock:
            q = _local_streams.get(stream_id)
        if q is not None:
            try:
                if q.full():
                    try:
                        q.get_nowait()
                    except queue.Empty:
                        pass
                q.put_nowait(frame_bytes)
            except Exception:
                pass
            return

        if self.channel_layer is not None:
            await self.channel_layer.group_send(f"nuc_stream_{stream_id}", {
                'type': 'nuc.frame',
                'frame': frame_bytes,
            })

    async def nuc_command(self, event):
        await self.send(text_data=json.dumps({
            'type': 'command',
            'req_id': event['req_id'],
            'reply_channel': event.get('reply_channel', ''),
            'action': event['action'],
            'payload': event.get('payload', {}),
        }))


def send_nuc_command_sync(nuc_id: str, action: str, payload: dict = None, timeout: float = 15.0) -> dict:
    """Send an RPC command to a connected NUC client and wait for its JSON response."""
    payload = payload or {}
    req_id = uuid.uuid4().hex

    with _local_lock:
        local_entry = _local_nucs.get(nuc_id)
    if local_entry is not None:
        fut = concurrent.futures.Future()
        with _local_lock:
            _local_pending[req_id] = fut
        try:
            coro = local_entry['consumer'].send(text_data=json.dumps({
                'type': 'command',
                'req_id': req_id,
                'reply_channel': '',
                'action': action,
                'payload': payload,
            }))
            asyncio.run_coroutine_threadsafe(coro, local_entry['loop']).result(timeout=5.0)
            return fut.result(timeout=timeout)
        finally:
            with _local_lock:
                _local_pending.pop(req_id, None)

    layer = get_channel_layer()
    if not _is_redis_channel_layer(layer):
        raise ConnectionError(f"NUC client '{nuc_id}' is not connected to this worker.")

    async def _rpc():
        reply_ch = await layer.new_channel()
        await layer.group_send(f"nuc_agent_{nuc_id}", {
            'type': 'nuc.command',
            'req_id': req_id,
            'reply_channel': reply_ch,
            'action': action,
            'payload': payload,
        })
        msg = await asyncio.wait_for(layer.receive(reply_ch), timeout=timeout)
        return msg.get('data', {})

    return async_to_sync(_rpc)()


async def stream_frames_from_nuc_async(nuc_id: str, camera_id: int, stream_url: str, quality: str = 'med'):
    """Async generator yielding MJPEG boundary chunks pushed outbound by a connected NUC client."""
    stream_id = uuid.uuid4().hex
    with _local_lock:
        local_entry = _local_nucs.get(nuc_id)

    if local_entry is not None:
        q = queue.Queue(maxsize=4)
        with _local_lock:
            _local_streams[stream_id] = q
        try:
            await local_entry['consumer'].send(text_data=json.dumps({
                'type': 'command',
                'req_id': uuid.uuid4().hex,
                'reply_channel': '',
                'action': 'start_stream',
                'payload': {
                    'stream_id': stream_id,
                    'camera_id': camera_id,
                    'stream_url': stream_url,
                    'quality': quality,
                },
            }))
            while True:
                try:
                    frame = await asyncio.to_thread(q.get, True, 10.0)
                except queue.Empty:
                    continue
                if frame is None:
                    break
                yield (
                    b'--frame\r\nContent-Type: image/jpeg\r\nContent-Length: '
                    + str(len(frame)).encode('ascii') + b'\r\n\r\n' + frame + b'\r\n'
                )
        except (asyncio.CancelledError, GeneratorExit):
            pass
        finally:
            with _local_lock:
                _local_streams.pop(stream_id, None)
            try:
                await local_entry['consumer'].send(text_data=json.dumps({
                    'type': 'command',
                    'req_id': uuid.uuid4().hex,
                    'reply_channel': '',
                    'action': 'stop_stream',
                    'payload': {'stream_id': stream_id},
                }))
            except Exception:
                pass
        return

    layer = get_channel_layer()
    if not _is_redis_channel_layer(layer):
        return

    frame_ch = await layer.new_channel()
    group_name = f"nuc_stream_{stream_id}"
    await layer.group_add(group_name, frame_ch)
    try:
        await layer.group_send(f"nuc_agent_{nuc_id}", {
            'type': 'nuc.command',
            'req_id': uuid.uuid4().hex,
            'reply_channel': '',
            'action': 'start_stream',
            'payload': {
                'stream_id': stream_id,
                'camera_id': camera_id,
                'stream_url': stream_url,
                'quality': quality,
            },
        })
        while True:
            try:
                msg = await asyncio.wait_for(layer.receive(frame_ch), timeout=10.0)
            except asyncio.TimeoutError:
                continue
            frame = msg.get('frame')
            if frame is None:
                break
            yield (
                b'--frame\r\nContent-Type: image/jpeg\r\nContent-Length: '
                + str(len(frame)).encode('ascii') + b'\r\n\r\n' + frame + b'\r\n'
            )
    except (asyncio.CancelledError, GeneratorExit):
        pass
    finally:
        try:
            await layer.group_discard(group_name, frame_ch)
        except Exception:
            pass
        try:
            await layer.group_send(f"nuc_agent_{nuc_id}", {
                'type': 'nuc.command',
                'req_id': uuid.uuid4().hex,
                'reply_channel': '',
                'action': 'stop_stream',
                'payload': {'stream_id': stream_id},
            })
        except Exception:
            pass


def stream_frames_from_nuc_sync(nuc_id: str, camera_id: int, stream_url: str, quality: str = 'med'):
    """Synchronous generator wrapper for WSGI/test-client compatibility."""
    agen = stream_frames_from_nuc_async(nuc_id, camera_id, stream_url, quality)
    loop = asyncio.new_event_loop()
    try:
        while True:
            try:
                chunk = loop.run_until_complete(agen.__anext__())
                yield chunk
            except StopAsyncIteration:
                break
    finally:
        try:
            loop.run_until_complete(agen.aclose())
        except Exception:
            pass
        loop.close()
