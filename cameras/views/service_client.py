"""
Shared client helpers for communicating with connected Intel NUC client(s)
over outbound WebSocket (`/ws/nuc-agent/`) with local/HTTP :8008 fallback.
"""
import asyncio
import logging
import requests as req_lib
from django.conf import settings
from django.http import StreamingHttpResponse

from ..nuc_bridge import (
    list_connected_nucs,
    pick_nuc_id,
    send_nuc_command_sync,
    stream_frames_from_nuc_async,
    stream_frames_from_nuc_sync,
)

logger = logging.getLogger('cameras')


def get_camera_service_url() -> str:
    return (getattr(settings, 'CAMERA_SERVICE_URL', 'http://localhost:8008') or 'http://localhost:8008').rstrip('/')


def get_camera_service_headers(camera=None, stream_url=None, camera_type=None, camera_name=None) -> dict:
    headers = {
        'X-Camera-Service-Secret': getattr(settings, 'CAMERA_SERVICE_SECRET', ''),
    }
    resolved_url = stream_url
    if not resolved_url and camera is not None:
        resolved_url = camera.get_full_rtsp_url() if getattr(camera, 'camera_type', 'rtsp') == 'rtsp' else camera.get_stream_url()
    if resolved_url:
        headers['X-Camera-Stream-Url'] = resolved_url
    if camera_name or (camera is not None and getattr(camera, 'name', None)):
        headers['X-Camera-Name'] = camera_name or camera.name
    if camera_type or (camera is not None and getattr(camera, 'camera_type', None)):
        headers['X-Camera-Type'] = camera_type or camera.camera_type
    return headers


def make_streaming_response(sync_gen_fn, content_type: str, request=None) -> StreamingHttpResponse:
    """
    Wrap a synchronous generator in an async generator when served over ASGI (Daphne)
    so Django 4.2 does not try to buffer infinite streams with list().
    """
    is_asgi = request is not None and hasattr(request, 'scope')
    if is_asgi:
        async def _async_stream():
            gen = sync_gen_fn()
            try:
                while True:
                    chunk = await asyncio.to_thread(next, gen, None)
                    if chunk is None:
                        break
                    yield chunk
            except (asyncio.CancelledError, GeneratorExit):
                pass
            finally:
                close = getattr(gen, 'close', None)
                if close is not None:
                    try:
                        await asyncio.to_thread(close)
                    except Exception:
                        pass

        resp = StreamingHttpResponse(_async_stream(), content_type=content_type)
    else:
        resp = StreamingHttpResponse(sync_gen_fn(), content_type=content_type)

    return _set_stream_headers(resp)


def _set_stream_headers(resp: StreamingHttpResponse) -> StreamingHttpResponse:
    resp['Cache-Control'] = 'no-cache, no-store, must-revalidate'
    resp['Pragma'] = 'no-cache'
    resp['Expires'] = '0'
    resp['X-Accel-Buffering'] = 'no'
    return resp


def call_nuc_or_http(
    action: str,
    http_path: str,
    camera=None,
    payload: dict = None,
    http_params: dict = None,
    stream_url: str = None,
    camera_type: str = None,
    timeout: float = 12.0,
):
    """
    Execute a camera/headcount command via a connected NUC WebSocket client first;
    fall back to local HTTP streaming_service (:8008) if no NUC client is connected.
    Returns (status_code, json_dict) or None if neither is reachable.
    """
    nuc_id = pick_nuc_id(camera)
    if nuc_id:
        try:
            rpc_payload = dict(payload or {})
            if camera is not None:
                rpc_payload.setdefault('camera_id', camera.id)
                rpc_payload.setdefault('camera_name', camera.name)
                rpc_payload.setdefault(
                    'stream_url',
                    camera.get_full_rtsp_url() if getattr(camera, 'camera_type', 'rtsp') == 'rtsp' else camera.get_stream_url(),
                )
            if stream_url:
                rpc_payload['stream_url'] = stream_url
            if camera_type:
                rpc_payload['camera_type'] = camera_type
            res = send_nuc_command_sync(nuc_id, action, rpc_payload, timeout=timeout)
            return int(res.get('_status', 200)), {k: v for k, v in res.items() if k != '_status'}
        except Exception as exc:
            logger.warning(f"NUC client '{nuc_id}' RPC '{action}' failed, trying local service fallback: {exc}")

    try:
        svc_url = get_camera_service_url()
        headers = get_camera_service_headers(camera=camera, stream_url=stream_url, camera_type=camera_type)
        r = req_lib.get(
            f"{svc_url}{http_path}",
            params=http_params,
            headers=headers,
            timeout=timeout,
            verify=False,
        )
        return r.status_code, r.json()
    except Exception:
        return None


def get_all_active_headcount_sessions() -> dict:
    """Aggregate active headcount sessions across connected NUC clients or local :8008."""
    merged = {}
    nucs = list_connected_nucs()
    if nucs:
        for n in nucs:
            try:
                res = send_nuc_command_sync(n['nuc_id'], 'active_headcounts', {}, timeout=3.0)
                sessions = res.get('active_sessions', {})
                if isinstance(sessions, dict):
                    merged.update(sessions)
            except Exception:
                pass
        return merged

    try:
        r = req_lib.get(
            f"{get_camera_service_url()}/head-count/active-sessions/",
            headers=get_camera_service_headers(),
            timeout=2,
            verify=False,
        )
        if r.status_code == 200:
            return r.json().get('active_sessions', {})
    except Exception:
        pass
    return {}


def proxy_camera_feed(camera, quality='med', request=None):
    """
    Stream MJPEG feed via connected NUC client (outbound WS) or local HTTP :8008.
    Returns a StreamingHttpResponse on success, or None if neither is available.
    """
    stream_url = camera.get_full_rtsp_url() if getattr(camera, 'camera_type', 'rtsp') == 'rtsp' else camera.get_stream_url()

    nuc_id = pick_nuc_id(camera)
    if nuc_id:
        is_asgi = request is not None and hasattr(request, 'scope')
        if is_asgi:
            resp = StreamingHttpResponse(
                stream_frames_from_nuc_async(nuc_id, camera.id, stream_url, quality=quality),
                content_type='multipart/x-mixed-replace; boundary=frame',
            )
        else:
            resp = StreamingHttpResponse(
                stream_frames_from_nuc_sync(nuc_id, camera.id, stream_url, quality=quality),
                content_type='multipart/x-mixed-replace; boundary=frame',
            )
        return _set_stream_headers(resp)

    svc_url = get_camera_service_url()
    feed_url = f"{svc_url}/cameras/{camera.id}/feed/?q={quality}"
    headers = get_camera_service_headers(camera=camera)

    try:
        upstream = req_lib.get(feed_url, headers=headers, stream=True, timeout=10, verify=False)
        if upstream.status_code != 200:
            upstream.close()
            return None
        ct = upstream.headers.get('Content-Type', 'multipart/x-mixed-replace; boundary=frame')

        def _stream():
            try:
                for chunk in upstream.iter_content(chunk_size=1024):
                    if chunk:
                        yield chunk
            except Exception:
                pass
            finally:
                upstream.close()

        return make_streaming_response(_stream, content_type=ct, request=request)
    except (req_lib.exceptions.ConnectionError, req_lib.exceptions.Timeout):
        return None
    except Exception as exc:
        logger.warning(f"Local streaming service feed error for camera {camera.id}: {exc}")
        return None
