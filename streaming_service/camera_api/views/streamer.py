"""
streaming_service/camera_api/views/streamer.py
CameraStreamer and CameraManager classes for RTSP cameras.
Handles connection, reconnection, digital zoom, and adaptive frame encoding.
"""
import os
import time
import threading
import logging
from typing import Optional

import cv2
import numpy as np

logger = logging.getLogger('camera_api')

os.environ['OPENCV_FFMPEG_CAPTURE_OPTIONS'] = 'rtsp_transport;tcp'
cv2.ocl.setUseOpenCL(True)
if cv2.ocl.haveOpenCL():
    logger.info("OpenCL Hardware Acceleration ENABLED")
else:
    logger.warning("OpenCL Hardware Acceleration NOT available")

RTSP_OPEN_TIMEOUT = 2500
RTSP_READ_TIMEOUT = 2500
RTSP_RECONNECT_DELAY = 2
RTSP_MAX_RECONNECT = 10
IDLE_STREAM_TIMEOUT_SECONDS = 15

ADAPTIVE_QUALITY_CONFIGS = {
    '4k':   {'res': (3840, 2160), 'quality': 82},
    '2k':   {'res': (2560, 1440), 'quality': 82},
    'high': {'res': (1920, 1080), 'quality': 80},
    'auto': {'res': (1280, 720),  'quality': 78},
    'med':  {'res': (1280, 720),  'quality': 75},
    'low':  {'res': (640, 360),   'quality': 60},
}


class CameraStreamer:
    """Non-blocking RTSP camera streamer with auto-reconnection and digital zoom."""

    def __init__(self, camera_id, rtsp_url):
        self.camera_id = camera_id
        self.rtsp_url = rtsp_url
        self.configured_url = rtsp_url
        self.active_url = rtsp_url
        self.cap: Optional[cv2.VideoCapture] = None
        self.running: bool = False
        self.thread: Optional[threading.Thread] = None
        self.lock = threading.Lock()
        self.last_access = time.time()
        self.last_frame_time = time.time()
        self.connection_attempts = 0
        self.zoom_level = 1.0
        self.zoom_center_x = 0.5
        self.zoom_center_y = 0.5
        self.frame_seq = 0
        self._cached_jpegs = {}
        self._active_viewers = 0
        self._viewer_lock = threading.Lock()
        self._last_viewer_time = time.time()

        # Pre-populate frame with placeholder immediately so get_frame() is never None
        placeholder = self._generate_placeholder()
        self.last_frame = placeholder
        ret_j, jpeg = cv2.imencode('.jpg', placeholder, [cv2.IMWRITE_JPEG_QUALITY, 75])
        self.frame: Optional[bytes] = jpeg.tobytes() if ret_j else None
        if self.frame is not None:
            self._cached_jpegs['med'] = (0, self.frame)

    def acquire_viewer(self):
        """Register an active MJPEG viewer so the capture thread stays alive."""
        with self._viewer_lock:
            self._active_viewers += 1
            self._last_viewer_time = time.time()
        self.last_access = time.time()

    def release_viewer(self):
        """Unregister an active MJPEG viewer on disconnect."""
        with self._viewer_lock:
            if self._active_viewers > 0:
                self._active_viewers -= 1
            self._last_viewer_time = time.time()

    def set_zoom(self, level, x=None, y=None):
        """Update digital zoom level (1.0–5.0) and optional center point."""
        try:
            self.zoom_level = max(1.0, min(5.0, float(level)))
            if x is not None:
                self.zoom_center_x = max(0.0, min(1.0, float(x)))
            if y is not None:
                self.zoom_center_y = max(0.0, min(1.0, float(y)))
            with self.lock:
                self._cached_jpegs.clear()
            return True
        except Exception:
            return False

    def _apply_zoom(self, frame):
        """Crop and resize frame to simulate digital zoom."""
        if self.zoom_level <= 1.0:
            return frame
        h, w = frame.shape[:2]
        crop_w, crop_h = int(w / self.zoom_level), int(h / self.zoom_level)
        cx, cy = int(w * self.zoom_center_x), int(h * self.zoom_center_y)
        x1 = max(0, min(w - crop_w, cx - crop_w // 2))
        y1 = max(0, min(h - crop_h, cy - crop_h // 2))
        cropped = frame[y1:y1 + crop_h, x1:x1 + crop_w]
        if cv2.ocl.useOpenCL():
            try:
                return cv2.resize(cv2.UMat(cropped), (w, h), interpolation=cv2.INTER_LINEAR).get()
            except Exception:
                pass
        return cv2.resize(cropped, (w, h), interpolation=cv2.INTER_LINEAR)

    def start(self):
        if not self.running:
            self.running = True
            self.thread = threading.Thread(target=self._update, daemon=True)
            self.thread.start()

    def stop(self):
        self.running = False
        # Do not block thread join here to prevent freezing Daphne ASGI workers

    def _connect_camera(self):
        """Try connection using specified RTSP URL and common stream paths dynamically."""
        target_urls = []
        if self.rtsp_url:
            target_urls.append(self.rtsp_url)
            from urllib.parse import urlparse, urlunparse
            parsed = urlparse(self.rtsp_url)
            base_netloc = parsed.netloc
            if base_netloc:
                common_paths = [
                    "/cam/realmonitor?channel=1&subtype=0",
                    "/cam/realmonitor?channel=1&subtype=1",
                    "/Streaming/Channels/101",
                    "/Streaming/Channels/1",
                    "/h264/ch1/main/av_stream",
                    "/h264Preview_01_main",
                    "/stream1",
                    "/live/ch0",
                    "/ch0",
                    "/videoMain",
                    "/media/video1",
                    "/onvif1",
                ]
                for p in common_paths:
                    target_urls.append(urlunparse((parsed.scheme or 'rtsp', base_netloc, p, '', '', '')))

        # Remove duplicate URLs while keeping order
        seen = set()
        unique_urls = []
        for u in target_urls:
            if u not in seen and u:
                seen.add(u)
                unique_urls.append(u)

        for current_url in unique_urls:
            is_http = current_url.lower().startswith('http')
            if is_http:
                try:
                    os.environ.pop('OPENCV_FFMPEG_CAPTURE_OPTIONS', None)
                    cap = cv2.VideoCapture(current_url)
                    cap.set(cv2.CAP_PROP_OPEN_TIMEOUT_MSEC, RTSP_OPEN_TIMEOUT * 2)
                    cap.set(cv2.CAP_PROP_READ_TIMEOUT_MSEC, RTSP_READ_TIMEOUT * 2)
                    cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
                    if cap.isOpened():
                        for _ in range(8):
                            ret, frame = cap.read()
                            if ret and frame is not None and frame.size > 0:
                                self.connection_attempts = 0
                                self.active_url = current_url
                                logger.warning(f"SUCCESS: HTTP Camera connected on {current_url}")
                                return cap
                            time.sleep(0.3)
                    cap.release()
                except Exception as e:
                    logger.debug(f"HTTP attempt failed for {current_url}: {e}")
                continue

            # RTSP camera attempts — clean FFMPEG transport options for Linux
            combos = [
                ('tcp', 'rtsp_transport;tcp'),
                ('udp', 'rtsp_transport;udp'),
            ]
            for transport, opts in combos:
                cap = None
                try:
                    os.environ['OPENCV_FFMPEG_CAPTURE_OPTIONS'] = opts
                    cap = cv2.VideoCapture(current_url, cv2.CAP_FFMPEG)
                    cap.set(cv2.CAP_PROP_OPEN_TIMEOUT_MSEC, RTSP_OPEN_TIMEOUT)
                    cap.set(cv2.CAP_PROP_READ_TIMEOUT_MSEC, RTSP_READ_TIMEOUT)
                    cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
                    if cap.isOpened():
                        for _ in range(5):
                            ret, frame = cap.read()
                            if ret and frame is not None and frame.size > 0:
                                self.connection_attempts = 0
                                self.active_url = current_url
                                logger.warning(f"SUCCESS: RTSP Camera connected on {current_url} ({transport})")
                                return cap
                            time.sleep(0.2)
                    if cap:
                        cap.release()
                except Exception as e:
                    logger.debug(f"RTSP attempt failed for {current_url}: {e}")
                    if cap:
                        cap.release()

        # Last-resort fallback with no options
        try:
            os.environ.pop('OPENCV_FFMPEG_CAPTURE_OPTIONS', None)
            cap = cv2.VideoCapture(self.rtsp_url)
            cap.set(cv2.CAP_PROP_OPEN_TIMEOUT_MSEC, RTSP_OPEN_TIMEOUT)
            if cap.isOpened():
                ret, frame = cap.read()
                if ret and frame is not None and frame.size > 0:
                    logger.info(f"Camera {self.camera_id} connected via fallback (no options)")
                    return cap
            cap.release()
        except Exception:
            pass

        logger.warning(f"Camera {self.camera_id}: all connection attempts failed for {self.rtsp_url}")
        return None

    def _generate_placeholder(self):
        """Generate a placeholder frame when no real camera is available."""
        import datetime
        # Create a black background
        height, width = 1080, 1920
        frame = np.zeros((height, width, 3), dtype=np.uint8)
        
        # Add some color (Bright Blue for visibility)
        frame[:] = (255, 150, 0) # BGR for Bright Blue
        
        # Add text
        font = cv2.FONT_HERSHEY_SIMPLEX
        text1 = f"Camera {self.camera_id}: Waiting for Feed"
        text2 = f"Time: {datetime.datetime.now().strftime('%H:%M:%S')}"
        
        # Calculate positions
        (w1, h1), _ = cv2.getTextSize(text1, font, 2, 3)
        (w2, h2), _ = cv2.getTextSize(text2, font, 1.5, 2)
        
        x1 = (width - w1) // 2
        y1 = (height + h1) // 2 - 50
        x2 = (width - w2) // 2
        y2 = (height + h2) // 2 + 50
        
        cv2.putText(frame, text1, (x1, y1), font, 2, (255, 255, 255), 3)
        cv2.putText(frame, text2, (x2, y2), font, 1.5, (150, 150, 255), 2)
        
        return frame
    
    def _update(self):
        """Background capture loop — reads frames, applies zoom, invalidates JPEG cache."""
        try:
            while self.running:
                with self._viewer_lock:
                    has_viewers = self._active_viewers > 0
                    idle_anchor = max(self.last_access, self._last_viewer_time)
                if not has_viewers and (time.time() - idle_anchor > IDLE_STREAM_TIMEOUT_SECONDS):
                    logger.info(f"Camera {self.camera_id}: stopping idle RTSP streamer after {IDLE_STREAM_TIMEOUT_SECONDS}s with 0 viewers")
                    break

                if self.cap is None:
                    # Try to connect, but if not available, keep showing placeholder
                    self.connection_attempts += 1
                    self.cap = self._connect_camera()
                    if self.cap is None:
                        placeholder = self._generate_placeholder()
                        self.last_frame_time = time.time()
                        with self.lock:
                            self.last_frame = placeholder
                            self.frame_seq += 1
                            self._cached_jpegs.clear()
                        time.sleep(RTSP_RECONNECT_DELAY)
                        continue
                try:
                    ret, frame = self.cap.read()
                    if ret and frame is not None and frame.size > 0:
                        self.connection_attempts = 0
                        self.last_frame_time = time.time()
                        frame = self._apply_zoom(frame)
                        with self.lock:
                            self.last_frame = frame
                            self.frame_seq += 1
                            self._cached_jpegs.clear()
                        # Yield slightly to avoid tight-loop CPU spin while matching camera FPS
                        time.sleep(0.02)
                    else:
                        if self.cap:
                            try:
                                self.cap.release()
                            except Exception:
                                pass
                        self.cap = None
                        time.sleep(RTSP_RECONNECT_DELAY)
                except Exception as e:
                    logger.error(f"Camera {self.camera_id} read error: {e}")
                    if self.cap:
                        try:
                            self.cap.release()
                        except Exception:
                            pass
                    self.cap = None
                    time.sleep(RTSP_RECONNECT_DELAY)
        finally:
            self.running = False
            if self.cap:
                try:
                    self.cap.release()
                except Exception:
                    pass
                self.cap = None

    def get_frame(self):
        return self.get_adaptive_frame('med')

    def get_adaptive_frame_with_seq(self, quality_level='med', last_seq=None):
        """Return (frame_seq, jpeg_bytes) using per-frame cached encoding per quality tier.

        If last_seq matches the current frame_seq, returns (frame_seq, None) so callers
        do not re-encode or re-transmit duplicate frames.
        """
        self.last_access = time.time()
        cfg = ADAPTIVE_QUALITY_CONFIGS.get(quality_level, ADAPTIVE_QUALITY_CONFIGS['med'])
        cache_key = quality_level if quality_level in ADAPTIVE_QUALITY_CONFIGS else 'med'

        with self.lock:
            seq = self.frame_seq
            if last_seq is not None and seq == last_seq:
                return seq, None
            cached = self._cached_jpegs.get(cache_key)
            if cached and cached[0] == seq:
                return seq, cached[1]
            if self.last_frame is None:
                return seq, self.frame
            frame = self.last_frame

        try:
            h, w = frame.shape[:2]
            target_w, target_h = cfg['res']
            if w != target_w or h != target_h:
                if cv2.ocl.useOpenCL():
                    try:
                        frame = cv2.resize(cv2.UMat(frame), (target_w, target_h), interpolation=cv2.INTER_LINEAR).get()
                    except Exception:
                        frame = cv2.resize(frame, (target_w, target_h), interpolation=cv2.INTER_LINEAR)
                else:
                    frame = cv2.resize(frame, (target_w, target_h), interpolation=cv2.INTER_LINEAR)
            ret, jpeg = cv2.imencode('.jpg', frame, [cv2.IMWRITE_JPEG_QUALITY, cfg['quality']])
            if not ret:
                return seq, self.frame
            jpeg_bytes = jpeg.tobytes()
            with self.lock:
                if self.frame_seq == seq:
                    self._cached_jpegs[cache_key] = (seq, jpeg_bytes)
                    if cache_key == 'med':
                        self.frame = jpeg_bytes
            return seq, jpeg_bytes
        except Exception:
            return seq, self.frame

    def get_adaptive_frame(self, quality_level='med'):
        """Return frame encoded at requested quality level (4k/2k/high/auto/med/low)."""
        _, jpeg_bytes = self.get_adaptive_frame_with_seq(quality_level)
        return jpeg_bytes


class CameraManager:
    """Singleton-like registry of active CameraStreamer instances."""
    _lock = threading.Lock()
    _streamers = {}

    @classmethod
    def get_streamer(cls, camera_id, rtsp_url, force_restart=False):
        with cls._lock:
            existing = cls._streamers.get(camera_id)
            configured_url = getattr(existing, 'configured_url', getattr(existing, 'rtsp_url', None))

            # Restart if not exists, if forced, if not running, OR if configured URL actually changed
            should_restart = (
                existing is None or 
                force_restart or 
                not existing.running or 
                (configured_url and rtsp_url and configured_url != rtsp_url)
            )

            if should_restart:
                if existing:
                    existing.stop()
                s = CameraStreamer(camera_id, rtsp_url)
                s.start()
                cls._streamers[camera_id] = s
            return cls._streamers[camera_id]

    @classmethod
    def stop_streamer(cls, camera_id):
        with cls._lock:
            if camera_id in cls._streamers:
                cls._streamers[camera_id].stop()
                del cls._streamers[camera_id]


camera_manager = CameraManager()


def probe_rtsp_stream(full_url: str, timeout_ms: int = 10000) -> list:
    """Test RTSP/HTTP stream connectivity over TCP and UDP using OpenCV."""
    results = []
    for transport in ('tcp', 'udp'):
        os.environ['OPENCV_FFMPEG_CAPTURE_OPTIONS'] = f'rtsp_transport;{transport}'
        cap = cv2.VideoCapture(full_url, cv2.CAP_FFMPEG)
        cap.set(cv2.CAP_PROP_OPEN_TIMEOUT_MSEC, timeout_ms)
        if cap.isOpened():
            ret, frame = cap.read()
            status = 'success' if (ret and frame is not None) else 'opened_but_no_frame'
            entry = {'method': f'OpenCV {transport.upper()}', 'status': status}
            if ret and frame is not None:
                entry['frame_size'] = f"{frame.shape[1]}x{frame.shape[0]}"
            results.append(entry)
        else:
            results.append({'method': f'OpenCV {transport.upper()}', 'status': 'failed_to_open'})
        cap.release()
    return results
