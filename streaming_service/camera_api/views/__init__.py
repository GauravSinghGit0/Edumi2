# streaming_service/camera_api/views/__init__.py
import os

from .streamer import CameraStreamer, CameraManager, camera_manager, probe_rtsp_stream
from .head_detector import StandaloneHeadDetector

if os.environ.get('DJANGO_SETTINGS_MODULE'):
    from .rtsp_views import list_cameras, camera_feed, update_camera_zoom, test_camera
    from .mobile_views import mobile_camera_feed, test_mobile_camera
    from .headcount_views import start_head_count, stop_head_count, active_head_count_sessions
    from .mobile_streamer import MobileCameraStreamer, mobile_camera_manager
