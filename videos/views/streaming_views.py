"""
Video streaming views (HLS adaptive streams, playlists, segments, and fallbacks)
Secured with authentication, object-level access controls, and path traversal guards.
"""
import os
import posixpath
from django.conf import settings
from django.shortcuts import get_object_or_404
from django.contrib.auth.decorators import login_required
from django.http import FileResponse, Http404, HttpResponseForbidden
from django.core.exceptions import SuspiciousFileOperation
from django.utils._os import safe_join
from common.utils import is_admin

from videos.models import Video, VideoQuality, VideoChunk

ALLOWED_QUALITIES = {'1080p', '720p', '480p', '360p'}


def _can_access_video(user, video):
    """Verify whether user has permission to stream or view the video."""
    if not user or not user.is_authenticated:
        return False
    if user.is_superuser or is_admin(user) or video.uploaded_by_id == user.id:
        return True
    return bool(video.is_processed)


@login_required
def stream_hls_master(request, video_id):
    """Stream master HLS (.m3u8) playlist for adaptive bitrate video streaming."""
    video = get_object_or_404(Video, id=video_id)
    if not _can_access_video(request.user, video):
        raise Http404("Video not accessible")

    if not video.hls_master_playlist:
        raise Http404("HLS master playlist not found for this video")

    try:
        master_path = safe_join(str(settings.MEDIA_ROOT), video.hls_master_playlist.name)
    except (SuspiciousFileOperation, ValueError):
        raise Http404("Invalid master playlist path")

    if not os.path.exists(master_path):
        raise Http404("HLS master playlist file does not exist on disk")

    return FileResponse(
        open(master_path, 'rb'),
        content_type='application/vnd.apple.mpegurl'
    )


@login_required
def stream_hls_variant(request, video_id, quality_name):
    """Stream specific quality variant HLS (.m3u8) playlist (e.g. 1080p, 720p)."""
    video = get_object_or_404(Video, id=video_id)
    if not _can_access_video(request.user, video):
        raise Http404("Video not accessible")

    if quality_name not in ALLOWED_QUALITIES:
        raise Http404("Invalid video quality requested")

    variant_dir = os.path.join(str(settings.MEDIA_ROOT), 'videos', 'hls', str(video_id), quality_name)
    try:
        variant_path = safe_join(variant_dir, 'playlist.m3u8')
    except (SuspiciousFileOperation, ValueError):
        raise Http404("Invalid variant playlist path")

    if not os.path.exists(variant_path):
        raise Http404("HLS variant playlist file does not exist")

    return FileResponse(
        open(variant_path, 'rb'),
        content_type='application/vnd.apple.mpegurl'
    )


@login_required
def stream_hls_segment(request, video_id, quality_name, segment_name):
    """Stream individual HLS transport stream (.ts) segment file."""
    video = get_object_or_404(Video, id=video_id)
    if not _can_access_video(request.user, video):
        raise Http404("Video not accessible")

    if quality_name not in ALLOWED_QUALITIES:
        raise Http404("Invalid video quality requested")

    # Strict segment validation to prevent directory traversal
    clean_segment = posixpath.normpath(str(segment_name)).strip('/')
    if (
        not clean_segment or
        '..' in clean_segment or
        '/' in clean_segment or
        '\\' in clean_segment or
        ':' in clean_segment or
        '\x00' in clean_segment or
        not clean_segment.endswith(('.ts', '.m4s', '.mp4'))
    ):
        raise Http404("Invalid segment filename requested")

    segment_dir = os.path.join(str(settings.MEDIA_ROOT), 'videos', 'hls', str(video_id), quality_name)
    try:
        segment_path = safe_join(segment_dir, clean_segment)
    except (SuspiciousFileOperation, ValueError):
        raise Http404("Invalid segment path")

    if not os.path.exists(segment_path):
        raise Http404("HLS segment file does not exist")

    return FileResponse(
        open(segment_path, 'rb'),
        content_type='video/MP2T'
    )


@login_required
def stream_video_chunk(request, quality_id, chunk_number):
    """Stream a specific chunk of a video."""
    quality = get_object_or_404(VideoQuality, id=quality_id)
    if not _can_access_video(request.user, quality.video):
        raise Http404("Video not accessible")

    chunk = get_object_or_404(VideoChunk, quality=quality, chunk_number=chunk_number)

    content_type = 'video/MP2T' if chunk.file.name.endswith('.ts') else 'video/mp4'
    return FileResponse(
        chunk.file.open('rb'),
        content_type=content_type
    )


@login_required
def stream_quality_video(request, quality_id):
    """Stream an entire quality version (fallback if standalone file exists)."""
    quality = get_object_or_404(VideoQuality, id=quality_id)
    if not _can_access_video(request.user, quality.video):
        raise Http404("Video not accessible")

    if quality.hls_playlist:
        try:
            playlist_path = safe_join(str(settings.MEDIA_ROOT), quality.hls_playlist.name)
            if os.path.exists(playlist_path):
                return FileResponse(open(playlist_path, 'rb'), content_type='application/vnd.apple.mpegurl')
        except (SuspiciousFileOperation, ValueError):
            pass

    if quality.file:
        return FileResponse(quality.file.open('rb'), content_type='video/mp4')

    raise Http404("Quality file stream not found")

