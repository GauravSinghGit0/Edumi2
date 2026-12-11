"""Internal diagnostic endpoint listing currently connected Intel NUC clients."""
from functools import wraps
from django.conf import settings
from django.http import JsonResponse
from django.utils.crypto import constant_time_compare

from ..nuc_bridge import list_connected_nucs


def require_service_secret(view_func):
    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        expected = getattr(settings, 'CAMERA_SERVICE_SECRET', '')
        provided = (
            request.headers.get('X-Camera-Service-Secret')
            or request.headers.get('X-Streaming-Service-Secret')
            or ''
        )
        if not provided:
            bearer = request.headers.get('Authorization', '')
            if bearer.startswith('Bearer '):
                provided = bearer[7:].strip()
        if not expected or not provided or not constant_time_compare(provided, expected):
            return JsonResponse({'error': 'Unauthorized'}, status=401)
        return view_func(request, *args, **kwargs)
    return _wrapped


@require_service_secret
def internal_nuc_list(request):
    """Return currently connected Intel NUC WebSocket clients."""
    nucs = list_connected_nucs()
    return JsonResponse({'count': len(nucs), 'nucs': nucs})
