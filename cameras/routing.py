from django.urls import re_path
from . import consumers
from .nuc_bridge import NucAgentConsumer

websocket_urlpatterns = [
    re_path(r'^/?ws/audio/(?P<camera_id>\w+)/?$', consumers.AudioConsumer.as_asgi()),
    re_path(r'^/?ws/nuc-agent/?$', NucAgentConsumer.as_asgi()),
]
