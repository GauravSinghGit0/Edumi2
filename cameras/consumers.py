import json
import os
import sys
import subprocess
import asyncio
import logging
from channels.generic.websocket import AsyncWebsocketConsumer
from django.conf import settings
from .models import Camera
from channels.db import database_sync_to_async
from .ffmpeg_helpers import get_ffmpeg_binary

import traceback

logger = logging.getLogger('cameras')

# Dictionary to store the first chunk (header) for each active camera audio stream
# Keys: "mic_{camera_id}", "relay_{camera_id}", or "ip_cam_{camera_id}"
audio_headers = {}
# Active RTSP audio relay processes for teacher monitor {camera_id: subprocess}
rtsp_relays = {}
# Number of listeners per camera relay (teacher monitor) {camera_id: count}
relay_listeners = {}
# Active RTSP audio relay processes for student ip_cam feed {camera_id: subprocess}
ip_cam_relays = {}
# Number of student listeners per ip_cam relay {camera_id: count}
ip_cam_listeners = {}

class AudioConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        self.camera_id = self.scope['url_route']['kwargs']['camera_id']
        self.user = self.scope.get('user')
        
        # Enforce authentication and active account status
        if not self.user or not self.user.is_authenticated or not getattr(self.user, 'is_active', True):
            await self.close(code=4003)
            return

        has_access = await self.check_camera_access()
        if not has_access:
            await self.close(code=4003)
            return

        # Get source from query string
        query_params = self.scope.get('query_string', b'').decode()
        self.source = 'pc'
        if 'source=mobile' in query_params:
            self.source = 'mobile'
        elif 'source=pc_monitor' in query_params:
            self.source = 'pc_monitor'
        elif 'source=ip_cam' in query_params:
            self.source = 'ip_cam'
        
        # Initialize mute flag for this connection
        self.is_muted = False
        
        # Group Names:
        # - camera_audio_{id}: For teacher's mic audio OR ip_cam audio (sent to students)
        # - camera_monitor_{id}: For IP camera's internal mic audio (sent to teacher monitor)
        if self.source == 'pc_monitor':
            self.room_group_name = f'camera_monitor_{self.camera_id}'
            self.header_key = f'relay_{self.camera_id}'
        elif self.source == 'ip_cam':
            # Students listening to the camera's built-in mic via RTSP relay
            self.room_group_name = f'camera_audio_{self.camera_id}'
            self.header_key = f'ip_cam_{self.camera_id}'
        else:
            self.room_group_name = f'camera_audio_{self.camera_id}'
            self.header_key = f'mic_{self.camera_id}'
            
        self.is_teacher = await self.check_is_teacher()
        
        await self.channel_layer.group_add(
            self.room_group_name,
            self.channel_name
        )
        
        await self.accept()

        # Handle IP Camera Audio Relay for teacher monitoring
        if self.source == 'pc_monitor':
            if self.camera_id not in relay_listeners:
                relay_listeners[self.camera_id] = 0
            relay_listeners[self.camera_id] += 1

            if relay_listeners[self.camera_id] == 1:
                asyncio.create_task(self.start_rtsp_audio_relay())

        # Handle IP Camera Audio Relay for students (camera's built-in mic)
        elif self.source == 'ip_cam':
            if self.camera_id not in ip_cam_listeners:
                ip_cam_listeners[self.camera_id] = 0
            ip_cam_listeners[self.camera_id] += 1

            if ip_cam_listeners[self.camera_id] == 1:
                asyncio.create_task(self.start_ip_cam_audio_relay())
        
        # Send appropriate header immediately
        if self.header_key in audio_headers:
            await self.send(bytes_data=audio_headers[self.header_key])
        
        if self.is_teacher and self.source != 'pc_monitor':
            await self.channel_layer.group_send(
                self.room_group_name,
                {
                    'type': 'mic_status',
                    'source': self.source,
                    'status': 'connected',
                    'user_id': self.user.id
                }
            )
            
            suffix = '_mobile' if self.source == 'mobile' else ''
            self.audio_file_path = os.path.join(settings.MEDIA_ROOT, 'temp', f'audio_{self.camera_id}_{self.user.id}{suffix}.webm')
            os.makedirs(os.path.dirname(self.audio_file_path), exist_ok=True)
            self.audio_file = open(self.audio_file_path, 'wb')
        else:
            self.audio_file = None

    async def disconnect(self, close_code):
        await self.channel_layer.group_discard(
            self.room_group_name,
            self.channel_name
        )
        
        if self.audio_file:
            self.audio_file.close()
            # If teacher stops mic, clear mic header
            if self.source != 'pc_monitor' and self.header_key in audio_headers:
                del audio_headers[self.header_key]
        
        # Update relay listener count and stop relay if last one
        if self.source == 'pc_monitor' and self.camera_id in relay_listeners:
            relay_listeners[self.camera_id] -= 1
            if relay_listeners[self.camera_id] <= 0:
                self.stop_rtsp_audio_relay()

        # Update ip_cam listener count and stop relay if last student leaves
        elif self.source == 'ip_cam' and self.camera_id in ip_cam_listeners:
            ip_cam_listeners[self.camera_id] -= 1
            if ip_cam_listeners[self.camera_id] <= 0:
                self.stop_ip_cam_audio_relay()

    async def receive(self, text_data=None, bytes_data=None):
        # Handle binary audio chunks (microphone input)
        if bytes_data:
            # Only send audio if not muted and teacher is allowed (or any participant not in monitor mode)
            if not getattr(self, 'is_muted', False) and self.source != 'pc_monitor':
                # Store the first chunk as the header for new students
                if self.header_key not in audio_headers:
                    audio_headers[self.header_key] = bytes_data
                
                if self.audio_file:
                    self.audio_file.write(bytes_data)
                
                await self.channel_layer.group_send(
                    self.room_group_name,
                    {
                        'type': 'audio_chunk',
                        'data': bytes_data,
                        'sender_channel_name': self.channel_name
                    }
                )
        # Handle textual commands (e.g., mute/unmute) from any user
        if text_data:
            try:
                payload = json.loads(text_data)
                action = payload.get('action')
                if action == 'mute':
                    self.is_muted = True
                    await self.channel_layer.group_send(
                        self.room_group_name,
                        {
                            'type': 'mic_status',
                            'source': self.source,
                            'status': 'muted',
                            'user_id': self.user.id
                        }
                    )
                elif action == 'unmute':
                    self.is_muted = False
                    await self.channel_layer.group_send(
                        self.room_group_name,
                        {
                            'type': 'mic_status',
                            'source': self.source,
                            'status': 'unmuted',
                            'user_id': self.user.id
                        }
                    )
            except Exception as e:
                logger.warning(f"Failed to process control message: {e}")

    async def audio_chunk(self, event):
        # Don't send back to the sender
        if self.channel_name != event.get('sender_channel_name'):
            try:
                await self.send(bytes_data=event['data'])
            except Exception as e:
                logger.warning(f"Failed to send audio chunk (likely closed connection): {e}")

    async def mic_status(self, event):
        """Handle mic status updates (connected/disconnected)"""
        # Broadcast status to BOTH audio and monitor groups
        await self.send(text_data=json.dumps({
            'type': 'mic_status',
            'source': event['source'],
            'status': event['status'],
            'user_id': event['user_id']
        }))

    async def check_is_teacher(self):
        try:
            @database_sync_to_async
            def get_camera_teacher():
                try:
                    camera = Camera.objects.get(id=self.camera_id)
                    return camera.live_teacher == self.user or self.user.is_superuser
                except Exception as e:
                    logger.warning(f"Error checking camera teacher: {e}")
                    return False
            return await get_camera_teacher()
        except Exception as e:
            logger.warning(f"Error checking is_teacher: {e}")
            return False

    async def check_camera_access(self):
        try:
            @database_sync_to_async
            def verify():
                try:
                    if self.user.is_superuser or getattr(self.user, 'is_staff', False):
                        return True
                    if hasattr(self.user, 'userprofile') and self.user.userprofile.user_type == 'admin':
                        return True
                    from cameras.models import Camera, CameraPermission
                    camera = Camera.objects.get(id=self.camera_id)
                    if hasattr(self.user, 'userprofile') and self.user.userprofile.user_type == 'teacher':
                        return camera.live_teacher == self.user or CameraPermission.objects.filter(camera=camera, teacher=self.user).exists()
                    if hasattr(self.user, 'userprofile') and self.user.userprofile.user_type == 'student':
                        if not camera.is_active:
                            return False
                        from meetings.models import ClassroomMembership
                        # Check if camera is permitted for students under a teacher of student's approved classroom
                        perm_teacher_ids = list(CameraPermission.objects.filter(
                            camera=camera, show_to_students=True
                        ).values_list('teacher_id', flat=True))
                        if camera.live_teacher_id:
                            perm_teacher_ids.append(camera.live_teacher_id)

                        if not perm_teacher_ids:
                            return False

                        return ClassroomMembership.objects.filter(
                            classroom__teacher_id__in=perm_teacher_ids,
                            student=self.user,
                            status='approved'
                        ).exists()
                    return False
                except Exception as e:
                    logger.warning(f"Error checking camera access: {e}")
                    return False
            return await verify()
        except Exception as e:
            logger.warning(f"Error checking camera access: {e}")
            return False

    async def _run_audio_relay(
        self,
        relay_dict,
        header_prefix,
        group_prefix,
        sender_channel_name,
        label,
        loglevel,
        stop_fn,
    ):
        """Shared FFmpeg RTSP-to-WebM/Opus audio relay loop."""
        if self.camera_id in relay_dict:
            return

        loop = asyncio.get_running_loop()
        logger.info(f"{label} starting on loop: {type(loop).__name__}")
        if sys.platform == 'win32' and 'Proactor' not in type(loop).__name__:
            logger.warning(f"Not using ProactorEventLoop on Windows for {label}.")

        try:
            camera = await database_sync_to_async(Camera.objects.get)(id=self.camera_id)
            rtsp_url = camera.get_full_rtsp_url()

            cmd = [
                get_ffmpeg_binary(), '-y', '-hide_banner', '-loglevel', loglevel,
                '-nostdin',
                '-rtsp_transport', 'tcp',
                '-probesize', '40M', '-analyzeduration', '40M',
                '-i', rtsp_url,
                '-vn',
                '-map', '0:a?',
                '-acodec', 'libopus', '-b:a', '128k', '-ar', '48000', '-ac', '2',
                '-af', 'volume=10.0,aresample=async=1:min_hard_comp=0.1:first_pts=0',
                '-fflags', '+genpts+discardcorrupt+igndts+nobuffer+flush_packets',
                '-f', 'webm',
                'pipe:1'
            ]

            logger.info(f"Starting FFmpeg {label} for camera {self.camera_id}")

            try:
                process = await asyncio.create_subprocess_exec(
                    *cmd,
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.PIPE
                )
                is_async_process = True
            except (NotImplementedError, Exception) as e:
                logger.warning(f"asyncio subprocess not supported on loop {type(loop).__name__} ({e}). Falling back to Popen.")
                process = subprocess.Popen(
                    cmd,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    bufsize=0
                )
                is_async_process = False

            relay_dict[self.camera_id] = process
            header_key = f'{header_prefix}{self.camera_id}'
            target_group = f'{group_prefix}{self.camera_id}'
            first_chunk = True

            while self.camera_id in relay_dict:
                try:
                    chunk_size = 65536 if first_chunk else 4096

                    if is_async_process:
                        chunk = await asyncio.wait_for(process.stdout.read(chunk_size), timeout=15.0)
                    else:
                        chunk = await asyncio.get_event_loop().run_in_executor(
                            None, process.stdout.read, chunk_size
                        )

                    if not chunk:
                        err_data = await process.stderr.read() if is_async_process else process.stderr.read()
                        if err_data:
                            logger.error(f"FFmpeg {label} Error (Cam {self.camera_id}): {err_data.decode()}")
                        break

                    if first_chunk:
                        logger.info(f"Captured {label} Header for Cam {self.camera_id} ({len(chunk)} bytes)")
                        audio_headers[header_key] = chunk
                        first_chunk = False

                    await self.channel_layer.group_send(
                        target_group,
                        {
                            'type': 'audio_chunk',
                            'data': chunk,
                            'sender_channel_name': sender_channel_name
                        }
                    )
                except asyncio.TimeoutError:
                    logger.warning(f"{label} Timeout (Cam {self.camera_id})")
                    break
                except Exception as e:
                    logger.error(f"Error reading from {label} pipe: {e}")
                    break
        except Exception as e:
            logger.error(f"{label} Critical Error (Cam {self.camera_id}): {str(e)}")
            logger.error(traceback.format_exc())
        finally:
            stop_fn()

    def _stop_audio_relay(self, relay_dict, listener_dict, header_prefix, label):
        if self.camera_id in relay_dict:
            process = relay_dict.pop(self.camera_id)
            try:
                process.terminate()
            except Exception as e:
                logger.warning(f"Error terminating {label} process: {e}")

            header_key = f'{header_prefix}{self.camera_id}'
            if self.camera_id not in listener_dict or listener_dict[self.camera_id] <= 0:
                audio_headers.pop(header_key, None)

    async def start_rtsp_audio_relay(self):
        """Extracts audio from RTSP and broadcasts to group."""
        await self._run_audio_relay(
            relay_dict=rtsp_relays,
            header_prefix='relay_',
            group_prefix='camera_monitor_',
            sender_channel_name='rtsp_relay',
            label='RTSP Audio Relay',
            loglevel='info',
            stop_fn=self.stop_rtsp_audio_relay,
        )

    def stop_rtsp_audio_relay(self):
        self._stop_audio_relay(rtsp_relays, relay_listeners, 'relay_', 'RTSP relay')

    async def start_ip_cam_audio_relay(self):
        """Extracts audio from RTSP and broadcasts to the student group (camera_audio_{id})."""
        await self._run_audio_relay(
            relay_dict=ip_cam_relays,
            header_prefix='ip_cam_',
            group_prefix='camera_audio_',
            sender_channel_name='ip_cam_relay',
            label='IP-Cam Audio Relay (students)',
            loglevel='warning',
            stop_fn=self.stop_ip_cam_audio_relay,
        )

    def stop_ip_cam_audio_relay(self):
        self._stop_audio_relay(ip_cam_relays, ip_cam_listeners, 'ip_cam_', 'IP-Cam relay')
