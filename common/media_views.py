"""
Secure Protected Media Gateway for Edumi LMS.
Protects sensitive student biometric data, assignments, and recordings from unauthorized access,
while supporting high-throughput HTTP Range requests for video/audio streaming.
"""
import os
import re
import mimetypes
from django.conf import settings
from django.http import (
    HttpResponse, HttpResponseForbidden, Http404,
    StreamingHttpResponse
)
from django.core.exceptions import SuspiciousFileOperation
from django.utils._os import safe_join
import posixpath
from django.contrib.staticfiles import finders
from django.views import static as django_static_serve


def file_iterator(file_path, offset=0, length=None, chunk_size=1048576):
    """Memory-efficient streaming file iterator (1MB chunks). Never reads full file into memory."""
    with open(file_path, 'rb') as f:
        f.seek(offset)
        remaining = length if length is not None else os.path.getsize(file_path) - offset
        while remaining > 0:
            read_size = min(remaining, chunk_size)
            data = f.read(read_size)
            if not data:
                break
            remaining -= len(data)
            yield data


def is_media_access_permitted(user, relative_path):
    """
    Role-Based & Ownership Access Control for Media Assets:
    - face_photos/ & face_profiles/: Biometric pictures -> Only self or superuser/admin.
    - assignments/submissions/: Student homework -> Only submitter, teacher, or superuser.
    - chat_files/: Private chat attachments -> Authenticated users only.
    - recordings/: Classroom lectures -> Authenticated users only.
    - avatars / thumbnails / public UI: Accessible to authenticated and unauthenticated viewers.
    """
    clean_path = relative_path.replace('\\', '/').strip('/')

    # 1. Public media (avatars, thumbnails, icons, covers, editor proxies & filmstrips)
    public_prefixes = ('avatars/', 'thumbnails/', 'icons/', 'covers/', 'profile_pictures/', 'proxies/', 'filmstrip/')
    if any(clean_path.startswith(p) for p in public_prefixes):
        return True

    # All other media requires authentication
    if not (user and user.is_authenticated):
        return False

    # Superuser has master administrative access
    if user.is_superuser:
        return True

    # 2. Biometric Face Photos (Strict Privacy — face_photos/ and legacy face_profiles/)
    if clean_path.startswith(('face_photos/', 'face_profiles/')):
        # Staff/Admins can view for student identity verification
        if getattr(user, 'is_staff', False) or (hasattr(user, 'userprofile') and user.userprofile.user_type == 'admin'):
            return True

        # Database-backed ownership verification for student's own face photo
        try:
            from attendance.models import StudentFaceProfile
            if StudentFaceProfile.objects.filter(student=user, face_photo=clean_path).exists():
                return True
            # Also check matching on relative filename
            filename = os.path.basename(clean_path)
            if StudentFaceProfile.objects.filter(student=user, face_photo__endswith=filename).exists():
                return True
        except Exception:
            pass

        return False

    # 3. Assignment Submissions (Student Homework Privacy)
    is_submission = (
        clean_path.startswith(('assignments/submissions/', 'assignments/assignment_submission/')) or
        bool(re.match(r'^assignments/\d+/submissions/', clean_path))
    )
    if is_submission:
        # Teachers and staff can review
        if getattr(user, 'is_staff', False) or (hasattr(user, 'userprofile') and user.userprofile.user_type in ('teacher', 'admin')):
            return True

        # Exact database-backed ownership verification
        try:
            from assignments.models import AssignmentSubmissionFile
            filename = os.path.basename(clean_path)
            if AssignmentSubmissionFile.objects.filter(
                submission__student=user
            ).filter(file__endswith=filename).exists():
                return True
        except Exception:
            pass

        return False

    # 4. Student Photos (admin-only identity verification uploads)
    if clean_path.startswith('student_photos/'):
        if getattr(user, 'is_staff', False) or (hasattr(user, 'userprofile') and user.userprofile.user_type == 'admin'):
            return True
        try:
            from accounts.models import StudentPhoto
            filename = os.path.basename(clean_path)
            if StudentPhoto.objects.filter(student=user, photo__endswith=filename).exists():
                return True
        except Exception:
            pass
        return False

    # 5. User-specific video editing assets and projects
    if clean_path.startswith('videos/'):
        parts = clean_path.split('/')
        if len(parts) >= 2 and parts[1].isdigit():
            owner_id = int(parts[1])
            if user.id == owner_id or user.is_superuser or (hasattr(user, 'userprofile') and user.userprofile.user_type == 'admin'):
                return True
            try:
                from videos.models import Video
                if Video.objects.filter(uploaded_by_id=owner_id, status='published').exists():
                    return True
            except Exception:
                pass
            return False

    # 6. General recordings & study materials
    # Authenticated students and teachers in good standing have access
    return True


def serve_ranged_file(request, target_path, content_type='application/octet-stream', apply_security=True):
    """
    Support HTTP Range requests with strict 1MB chunk bounds (prevents Daphne/ASGI memory bloat).
    Handles both ranged (206) and non-ranged (200) streaming responses.
    """
    file_size = os.path.getsize(target_path)
    MAX_SERVE_CHUNK = 1048576  # 1 MB
    range_header = request.META.get('HTTP_RANGE', '').strip()

    ext = os.path.splitext(target_path)[1].lower().lstrip('.')
    is_scriptable = ext in ('svg', 'html', 'htm', 'xhtml', 'xml', 'js')

    def _apply_security_headers(resp):
        if not apply_security:
            return resp
        resp['X-Content-Type-Options'] = 'nosniff'
        resp['Access-Control-Allow-Origin'] = '*'
        resp['Access-Control-Allow-Headers'] = 'Range, Content-Type, Authorization'
        resp['Access-Control-Expose-Headers'] = 'Content-Range, Content-Length, Accept-Ranges'
        if is_scriptable:
            resp['Content-Security-Policy'] = "default-src 'none'; sandbox"
            resp['Content-Disposition'] = f'attachment; filename="{os.path.basename(target_path)}"'
        return resp

    if range_header:
        range_match = re.match(r'bytes=(\d+)-(\d*)', range_header)
        if range_match:
            start = int(range_match.group(1))
            end_val = range_match.group(2)
            if end_val:
                end = int(end_val)
            else:
                end = min(file_size - 1, start + MAX_SERVE_CHUNK - 1)

            if start >= file_size or start > end:
                resp = HttpResponse(status=416)
                resp['Content-Range'] = f'bytes */{file_size}'
                return _apply_security_headers(resp)

            # Cap range chunk to MAX_SERVE_CHUNK so ASGI layer never buffers massive ranges
            if (end - start + 1) > MAX_SERVE_CHUNK:
                end = start + MAX_SERVE_CHUNK - 1

            length = end - start + 1
            response = StreamingHttpResponse(
                file_iterator(target_path, offset=start, length=length, chunk_size=MAX_SERVE_CHUNK),
                status=206,
                content_type=content_type
            )
            response['Content-Range'] = f'bytes {start}-{end}/{file_size}'
            response['Accept-Ranges'] = 'bytes'
            response['Content-Length'] = str(length)
            return _apply_security_headers(response)

    response = StreamingHttpResponse(
        file_iterator(target_path, offset=0, length=file_size, chunk_size=MAX_SERVE_CHUNK),
        content_type=content_type
    )
    response['Accept-Ranges'] = 'bytes'
    response['Content-Length'] = str(file_size)
    return _apply_security_headers(response)


def protected_media_serve(request, path):
    """
    Enterprise protected media server with:
    - Path traversal defense
    - Permission checks
    - HTTP Range requests for video/audio seeking
    - Nginx X-Accel-Redirect support for zero-copy reverse proxy streaming
    - Strict Content-Security-Policy and attachment disposition for dangerous content (SVG/HTML)
    """
    # 1. Path traversal check (defense-in-depth)
    if not path or '\x00' in str(path):
        raise Http404("Invalid file path")
    normalized_path = str(path).replace('\\', '/').strip('/')
    if any(segment in ('..', '.') for segment in normalized_path.split('/')) or ':' in normalized_path:
        raise Http404("Invalid file path")

    media_root = os.path.abspath(str(settings.MEDIA_ROOT))
    try:
        target_path = safe_join(media_root, normalized_path)
    except (SuspiciousFileOperation, ValueError):
        raise Http404("Invalid file path")

    if not target_path.startswith(media_root + os.sep) and target_path != media_root:
        raise Http404("Invalid file path")

    # 2. Access control (checked before existence to prevent user/file enumeration)
    if not is_media_access_permitted(request.user, normalized_path):
        if not (request.user and request.user.is_authenticated):
            from django.shortcuts import redirect
            return redirect('login')
        return HttpResponseForbidden("Access Denied: You do not have permission to view this resource.")

    # 3. File existence check
    if not os.path.isfile(target_path):
        raise Http404("File not found")

    content_type, _ = mimetypes.guess_type(target_path)
    content_type = content_type or 'application/octet-stream'

    clean_path = normalized_path

    # 4. Check for Nginx X-Accel-Redirect
    if getattr(settings, 'USE_X_ACCEL_REDIRECT', False):
        response = HttpResponse()
        response['X-Accel-Redirect'] = f'/internal_media/{clean_path}'
        response['Content-Type'] = content_type
        return response

    return serve_ranged_file(request, target_path, content_type=content_type)


def safe_static_serve(request, path, **kwargs):
    """
    Guaranteed static file serving gateway with strict canonical path validation.
    Prevents directory traversal and ensures files are ONLY served from explicitly
    allowed static directories:
      1. settings.STATIC_ROOT (collected production staticfiles)
      2. settings.STATICFILES_DIRS (configured static asset folders)
      3. settings.BASE_DIR / 'static' (local project static folder)
      4. App static directories via staticfiles finders
    """
    if not path:
        raise Http404("Path not provided.")

    # 1. Reject traversal sequences, null bytes, backslashes, drive letters upfront
    raw_path = str(path)
    if '\x00' in raw_path:
        raise Http404("Invalid file path.")

    normalized = raw_path.replace('\\', '/').strip('/')
    parts = normalized.split('/')
    if any(p in ('..', '.', '') for p in parts) or ':' in normalized:
        raise Http404("Invalid static path traversal attempt.")

    clean_path = posixpath.normpath(normalized)
    if clean_path.startswith(('../', '..')):
        raise Http404("Path traversal detected.")

    # 2. Check STATIC_ROOT (production collected static directory)
    static_root = getattr(settings, 'STATIC_ROOT', None)
    if static_root:
        try:
            root_abs = os.path.abspath(str(static_root))
            candidate = safe_join(root_abs, clean_path)
            if candidate.startswith(root_abs + os.sep) and os.path.isfile(candidate):
                return django_static_serve.serve(request, clean_path, document_root=root_abs, **kwargs)
        except (SuspiciousFileOperation, ValueError):
            pass

    # 3. Check STATICFILES_DIRS (configured static directories)
    staticfiles_dirs = getattr(settings, 'STATICFILES_DIRS', []) or []
    for sdir in staticfiles_dirs:
        try:
            sdir_abs = os.path.abspath(str(sdir))
            candidate = safe_join(sdir_abs, clean_path)
            if candidate.startswith(sdir_abs + os.sep) and os.path.isfile(candidate):
                return django_static_serve.serve(request, clean_path, document_root=sdir_abs, **kwargs)
        except (SuspiciousFileOperation, ValueError):
            pass

    # 4. Check BASE_DIR / 'static' (local project static directory)
    base_static = os.path.abspath(os.path.join(str(settings.BASE_DIR), 'static'))
    try:
        candidate = safe_join(base_static, clean_path)
        if candidate.startswith(base_static + os.sep) and os.path.isfile(candidate):
            return django_static_serve.serve(request, clean_path, document_root=base_static, **kwargs)
    except (SuspiciousFileOperation, ValueError):
        pass

    # 5. Check Staticfiles Finders (resolves app static directories, e.g. accounts/static, meetings/static)
    try:
        found = finders.find(clean_path)
        if found and os.path.isfile(found):
            found_abs = os.path.abspath(found)
            base_dir_abs = os.path.abspath(str(settings.BASE_DIR))
            # Verify the resolved file is strictly located inside a 'static' or 'staticfiles' folder
            # within the project or an installed app, never escaping the project root
            norm_found = found_abs.replace('\\', '/')
            if found_abs.startswith(base_dir_abs + os.sep) and ('/static/' in norm_found or '/staticfiles/' in norm_found):
                doc_root, rel = os.path.split(found_abs)
                return django_static_serve.serve(request, rel, document_root=doc_root, **kwargs)
    except (SuspiciousFileOperation, ValueError, Exception):
        pass

    raise Http404(f"Static file '{clean_path}' could not be found.")

