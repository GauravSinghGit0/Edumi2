"""
meetings/summary_service.py

Lightweight AI Meeting Summary, Audio/Recording Transcription, and Session Analytics service.
Combines:
  1. Meeting metadata, Attendance records/participant logs, and Facial Engagement metrics
  2. In-meeting encrypted chat Q&A (MeetingChat)
  3. Lightweight voice-optimized FFmpeg audio extraction (16kHz mono 24kbps MP3 segments)
  4. Multi-tier transcription & synthesis:
     - Primary: Google Gemini Multimodal Audio + JSON generation (zero local GPU/RAM overhead)
     - Optional local fallback: faster-whisper (int8 CPU) + Ollama LLM via rag_assistant.services
     - Deterministic analytical fallback when no LLM API is configured or reachable
"""

import base64
import importlib.util
import json
import logging
import os
import re
import shutil
import subprocess
import tempfile
from collections import Counter
from datetime import timedelta

import requests
from django.db.models import Q
from django.utils import timezone

logger = logging.getLogger('meetings.summary')

_MAX_INLINE_AUDIO_BYTES = 16 * 1024 * 1024  # 16 MB cap per chunk for inline Gemini audio payloads


def _fmt_duration(seconds: int) -> str:
    seconds = max(0, int(seconds or 0))
    hrs, rem = divmod(seconds, 3600)
    mins, secs = divmod(rem, 60)
    if hrs:
        return f"{hrs}h {mins}m"
    if mins:
        return f"{mins}m {secs}s"
    return f"{secs}s" if secs else "0s"


def find_meeting_recording(meeting, recording_id=None):
    """Locate a CameraRecording linked directly or heuristically to this meeting."""
    from cameras.models import CameraRecording

    if recording_id:
        rec = CameraRecording.objects.filter(id=recording_id).first()
        if rec and (
            rec.teacher_id == meeting.teacher_id
            or (meeting.classroom_id and (rec.classroom_id == meeting.classroom_id or rec.classrooms.filter(id=meeting.classroom_id).exists()))
        ):
            return rec

    direct = CameraRecording.objects.filter(meeting=meeting).exclude(video_file='').order_by('-created_at').first()
    if direct:
        return direct

    # Heuristic match for legacy uploads before CameraRecording.meeting existed
    qs = CameraRecording.objects.filter(teacher=meeting.teacher).exclude(video_file='')
    if meeting.classroom_id:
        qs = qs.filter(Q(classroom_id=meeting.classroom_id) | Q(classrooms__id=meeting.classroom_id) | Q(classroom__isnull=True)).distinct()

    by_title = qs.filter(Q(title__icontains=meeting.title) | Q(title__icontains=meeting.meeting_code)).order_by('-created_at').first()
    if by_title:
        return by_title

    window_start = (meeting.started_at or meeting.created_at) - timedelta(minutes=15)
    window_end = (meeting.ended_at or timezone.now()) + timedelta(hours=2)
    return qs.filter(created_at__gte=window_start, created_at__lte=window_end).order_by('-created_at').first()


def get_eligible_recordings_for_meeting(meeting):
    """Return recordings belonging to the session, its classroom, or the host teacher for manual selection."""
    from cameras.models import CameraRecording

    q = Q(meeting=meeting) | Q(teacher=meeting.teacher)
    if meeting.classroom_id:
        q |= Q(classroom_id=meeting.classroom_id) | Q(classrooms__id=meeting.classroom_id)
    return list(CameraRecording.objects.filter(q).exclude(video_file='').distinct().order_by('-created_at')[:25])


def _get_participant_duration_secs(participant) -> int:
    total_secs = int(getattr(participant, 'total_duration_seconds', 0) or 0)
    if total_secs > 0:
        return total_secs

    logs = list(participant.attendance_logs.order_by('timestamp'))
    pending_join = None
    accumulated = 0
    for log in logs:
        if log.event_type == 'join':
            if pending_join is None:
                pending_join = log.timestamp
        elif log.event_type == 'leave' and pending_join is not None:
            accumulated += max(0, int((log.timestamp - pending_join).total_seconds()))
            pending_join = None
    return accumulated


def collect_meeting_analytics(meeting, ensure_engagement=True) -> dict:
    """Gather live Meeting metadata, Attendance breakdown, EngagementReport metrics, and Chat stats."""
    from attendance.models import AttendanceRecord, EngagementReport
    from attendance.engagement_service import generate_engagement_report

    participants = list(meeting.participants.select_related('user', 'user__userprofile').prefetch_related('attendance_logs'))
    att_records = list(
        AttendanceRecord.objects.filter(meeting=meeting).select_related('student', 'student__userprofile')
    )
    att_by_uid = {rec.student_id: rec for rec in att_records}

    if ensure_engagement:
        report = EngagementReport.objects.filter(meeting=meeting).first()
        if report is None and (meeting.engagement_snapshots.exists() or len(participants) > 0):
            try:
                report = generate_engagement_report(meeting.id)
            except Exception as err:
                logger.warning(f"Engagement report auto-generation skipped for meeting {meeting.id}: {err}")
    else:
        report = EngagementReport.objects.filter(meeting=meeting).first()

    # Build unified student roster rows (Attendance + Duration + Engagement)
    engagement_by_uid = {}
    emotion_counter = Counter()
    if report and isinstance(report.student_data, list):
        for entry in report.student_data:
            if not isinstance(entry, dict):
                continue
            uid = entry.get('user_id')
            if uid is not None:
                engagement_by_uid[uid] = entry
            dom = entry.get('dominant_emotion')
            if dom:
                emotion_counter[dom] += 1

    seen_uids = set()
    roster_rows = []

    for rec in att_records:
        seen_uids.add(rec.student_id)
        participant = next((p for p in participants if p.user_id == rec.student_id), None)
        dur_secs = _get_participant_duration_secs(participant) if participant else 0
        eng = engagement_by_uid.get(rec.student_id, {})
        roster_rows.append({
            'user_id': rec.student_id,
            'name': rec.student.get_full_name() or rec.student.username,
            'username': rec.student.username,
            'status': rec.status,
            'status_label': rec.get_status_display(),
            'verification_method': rec.get_verification_method_display(),
            'confidence_pct': round(float(rec.face_match_confidence or 0.0) * 100, 1),
            'duration_secs': dur_secs,
            'duration_fmt': _fmt_duration(dur_secs),
            'engagement_score': round(float(eng.get('engagement_score', 0.0) or 0.0), 1) if eng else None,
            'dominant_emotion': eng.get('dominant_emotion', ''),
        })

    for p in participants:
        if p.user_id in seen_uids:
            continue
        seen_uids.add(p.user_id)
        dur_secs = _get_participant_duration_secs(p)
        eng = engagement_by_uid.get(p.user_id, {})
        has_joined = bool(p.joined_at or p.is_active or dur_secs > 0 or p.attendance_logs.exists())
        status_val = getattr(p, 'attendance_status', None) or ('present' if has_joined else 'absent')
        roster_rows.append({
            'user_id': p.user_id,
            'name': p.user.get_full_name() or p.user.username,
            'username': p.user.username,
            'status': status_val,
            'status_label': status_val.title(),
            'verification_method': 'Session Join',
            'confidence_pct': 0.0,
            'duration_secs': dur_secs,
            'duration_fmt': _fmt_duration(dur_secs),
            'engagement_score': round(float(eng.get('engagement_score', 0.0) or 0.0), 1) if eng else None,
            'dominant_emotion': eng.get('dominant_emotion', ''),
        })

    enrolled_count = (
        meeting.classroom.get_approved_students().count()
        if meeting.classroom_id
        else len(roster_rows)
    )
    present_count = sum(1 for r in roster_rows if r['status'] == 'present')
    late_count = sum(1 for r in roster_rows if r['status'] == 'late')
    partial_count = sum(1 for r in roster_rows if r['status'] == 'partial')
    explicit_absent = sum(1 for r in roster_rows if r['status'] == 'absent')
    attended_count = present_count + late_count + partial_count
    denom = enrolled_count or len(roster_rows) or 0
    absent_count = max(explicit_absent, denom - attended_count) if denom else 0
    attendance_rate = round((attended_count / denom) * 100, 1) if denom else 0.0

    # Actual vs scheduled duration
    actual_duration_mins = meeting.duration_minutes
    if meeting.started_at and meeting.ended_at:
        actual_duration_mins = max(1, round((meeting.ended_at - meeting.started_at).total_seconds() / 60))

    teacher_profile = getattr(meeting.teacher, 'userprofile', None)
    teacher_name = (
        teacher_profile.get_display_name()
        if teacher_profile and hasattr(teacher_profile, 'get_display_name')
        else (meeting.teacher.get_full_name() or meeting.teacher.username)
    )

    chat_count = meeting.chats.count()
    emotion_breakdown = [
        {'emotion': emo.title(), 'key': emo, 'count': cnt}
        for emo, cnt in emotion_counter.most_common()
    ]

    return {
        'meeting_info': {
            'title': meeting.title,
            'meeting_code': meeting.meeting_code,
            'status': meeting.status,
            'status_label': meeting.get_status_display(),
            'teacher_name': teacher_name,
            'classroom_title': meeting.classroom.title if meeting.classroom else None,
            'classroom_code': meeting.classroom.class_code if meeting.classroom else None,
            'classroom_url': meeting.classroom.get_absolute_url() if meeting.classroom else None,
            'scheduled_time': meeting.scheduled_time.isoformat() if meeting.scheduled_time else None,
            'started_at': meeting.started_at.isoformat() if meeting.started_at else None,
            'ended_at': meeting.ended_at.isoformat() if meeting.ended_at else None,
            'scheduled_duration_mins': meeting.duration_minutes,
            'actual_duration_mins': actual_duration_mins,
            'chat_count': chat_count,
        },
        'attendance': {
            'enrolled_count': enrolled_count,
            'joined_count': len(participants) or len(roster_rows),
            'attended_count': attended_count,
            'present_count': present_count,
            'late_count': late_count,
            'partial_count': partial_count,
            'absent_count': absent_count,
            'attendance_rate_pct': attendance_rate,
            'rows': roster_rows,
        },
        'engagement': {
            'available': report is not None,
            'class_score': round(float(report.class_engagement_score or 0.0), 1) if report else 0.0,
            'avg_attention_score': report.avg_attention_score if report else 0.0,
            'avg_head_pose_score': report.avg_head_pose_score if report else 0.0,
            'tracked_students': report.attended_students if report else 0,
            'emotion_breakdown': emotion_breakdown,
            'student_data': report.student_data if (report and isinstance(report.student_data, list)) else [],
        },
    }


def extract_lightweight_audio_chunks(video_path: str, work_dir: str, segment_seconds: int = 900) -> list:
    """
    Extract speech-optimized mono 16kHz 24kbps MP3 audio segments using FFmpeg.
    Keeps payloads lightweight (~10.8 MB/hour, ~2.7 MB per 15-min segment).
    Returns sorted list of generated .mp3 paths (or [] if no audio stream exists).
    """
    if not video_path or not os.path.exists(video_path):
        return []

    from video_editing.ffmpeg_utils import get_ffmpeg_binary

    ffmpeg_bin = get_ffmpeg_binary()
    pattern = os.path.join(work_dir, 'audio_chunk_%03d.mp3')
    cmd = [
        ffmpeg_bin, '-y',
        '-i', video_path,
        '-vn',
        '-ac', '1',
        '-ar', '16000',
        '-b:a', '24k',
        '-f', 'segment',
        '-segment_time', str(segment_seconds),
        '-reset_timestamps', '1',
        pattern,
    ]
    try:
        proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=180)
        if proc.returncode != 0:
            stderr_txt = proc.stderr.decode('utf-8', errors='ignore')
            logger.info(f"FFmpeg audio extraction skipped/non-zero for {video_path}: {stderr_txt[-300:]}")
    except Exception as err:
        logger.warning(f"FFmpeg audio extraction error: {err}")
        return []

    chunks = sorted(
        os.path.join(work_dir, name)
        for name in os.listdir(work_dir)
        if name.startswith('audio_chunk_') and name.endswith('.mp3') and os.path.getsize(os.path.join(work_dir, name)) > 512
    )
    return chunks


def _gemini_generate_content(parts: list, system_prompt: str = "", response_mime_type: str = "", max_tokens: int = 2048, temperature: float = 0.2):
    """Call Google Gemini generateContent endpoint using configured GEMINI_API_KEY and GEMINI_MODEL."""
    from rag_assistant.services import get_ai_config

    cfg = get_ai_config()
    api_key = (cfg.get('gemini_api_key') or '').strip()
    model = (cfg.get('gemini_model') or '').strip() or 'gemini-2.0-flash'
    if not api_key:
        return None

    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
    gen_cfg = {
        'temperature': temperature,
        'maxOutputTokens': max_tokens,
    }
    if response_mime_type:
        gen_cfg['responseMimeType'] = response_mime_type

    payload = {
        'contents': [{'role': 'user', 'parts': parts}],
        'generationConfig': gen_cfg,
    }
    if system_prompt:
        payload['systemInstruction'] = {'parts': [{'text': system_prompt}]}

    try:
        res = requests.post(url, json=payload, headers={'Content-Type': 'application/json'}, timeout=(10, 120))
        if res.status_code != 200:
            logger.warning(f"[Gemini generateContent HTTP {res.status_code}] {res.text[:240]}")
            return None
        data = res.json()
        candidates = data.get('candidates', [])
        if not candidates:
            return None
        out_parts = candidates[0].get('content', {}).get('parts', [])
        return ''.join(p.get('text', '') for p in out_parts).strip() or None
    except Exception as err:
        logger.warning(f"[Gemini generateContent Exception] {err}")
        return None


def _transcribe_chunks_gemini(chunk_paths: list, meeting, segment_seconds: int = 900):
    """Transcribe lightweight MP3 chunks directly via Gemini multimodal audio."""
    from rag_assistant.services import get_ai_config

    cfg = get_ai_config()
    if not (cfg.get('gemini_api_key') or '').strip():
        return "", ""

    model_label = f"gemini:{cfg.get('gemini_model') or 'gemini-2.0-flash'}"
    transcript_sections = []

    for idx, path in enumerate(chunk_paths):
        file_size = os.path.getsize(path)
        if file_size > _MAX_INLINE_AUDIO_BYTES:
            logger.warning(f"Audio chunk {path} exceeds inline limit ({file_size} bytes); skipping chunk.")
            continue

        with open(path, 'rb') as f:
            audio_b64 = base64.b64encode(f.read()).decode('ascii')

        offset_mins = (idx * segment_seconds) // 60
        prompt = (
            f"Transcribe the spoken lecture audio from the class '{meeting.title}' cleanly into plain text "
            f"with [MM:SS] timestamps (segment offset starts at {offset_mins:02d}:00). "
            "Preserve technical terms accurately, group by speaker/paragraph where clear, and omit filler noise. "
            "If the audio contains only silence or unintelligible background noise, reply exactly with: [No spoken audio detected]"
        )
        text = _gemini_generate_content(
            parts=[
                {'text': prompt},
                {'inline_data': {'mime_type': 'audio/mp3', 'data': audio_b64}},
            ],
            max_tokens=4096,
            temperature=0.1,
        )
        if text:
            transcript_sections.append(text.strip())

    if not transcript_sections:
        return "", ""

    combined = "\n\n".join(transcript_sections).strip()
    if combined == "[No spoken audio detected]":
        return "", model_label
    return combined, model_label


def _transcribe_chunks_faster_whisper(chunk_paths: list, segment_seconds: int = 900):
    """Optional offline fallback using lightweight int8 faster-whisper tiny model if installed."""
    if importlib.util.find_spec('faster_whisper') is None:
        return "", ""

    try:
        from faster_whisper import WhisperModel
        model = WhisperModel("tiny", device="cpu", compute_type="int8")
        lines = []
        for idx, path in enumerate(chunk_paths):
            offset = idx * segment_seconds
            segments, _ = model.transcribe(path, beam_size=1, vad_filter=True)
            for seg in segments:
                total_sec = int(seg.start) + offset
                mm, ss = divmod(total_sec, 60)
                txt = (seg.text or '').strip()
                if txt:
                    lines.append(f"[{mm:02d}:{ss:02d}] {txt}")
        return "\n".join(lines), "faster-whisper:tiny"
    except Exception as err:
        logger.warning(f"Optional faster-whisper transcription failed: {err}")
        return "", ""


def transcribe_audio_chunks(chunk_paths: list, meeting, segment_seconds: int = 900):
    """Transcribe lightweight MP3 chunks using Gemini audio API first, then optional faster-whisper."""
    if not chunk_paths:
        return "", ""

    transcript, engine = _transcribe_chunks_gemini(chunk_paths, meeting, segment_seconds=segment_seconds)
    if transcript or engine:
        return transcript, engine

    return _transcribe_chunks_faster_whisper(chunk_paths, segment_seconds=segment_seconds)


def _strip_json_fences(raw_text: str) -> dict | None:
    if not raw_text:
        return None
    cleaned = raw_text.strip()
    fence_match = re.search(r'```(?:json)?\s*(\{.*\})\s*```', cleaned, re.DOTALL)
    if fence_match:
        cleaned = fence_match.group(1)
    else:
        brace_match = re.search(r'(\{.*\})', cleaned, re.DOTALL)
        if brace_match:
            cleaned = brace_match.group(1)
    try:
        parsed = json.loads(cleaned)
        return parsed if isinstance(parsed, dict) else None
    except Exception:
        return None


def _build_deterministic_summary(meeting, analytics: dict, chat_lines: list, transcript_text: str) -> dict:
    """Zero-dependency fallback summary built from real session analytics, chat, and transcript."""
    info = analytics['meeting_info']
    att = analytics['attendance']
    eng = analytics['engagement']

    classroom_note = f" in {info['classroom_title']}" if info.get('classroom_title') else ""
    summary_parts = [
        f"The session '{info['title']}'{classroom_note} hosted by {info['teacher_name']} ran for "
        f"{info['actual_duration_mins']} minutes with {att['attended_count']} of {att['enrolled_count'] or att['joined_count']} "
        f"students attending ({att['attendance_rate_pct']}% attendance)."
    ]
    if eng.get('available'):
        summary_parts.append(
            f"Overall class engagement averaged {eng['class_score']}% (attention {eng['avg_attention_score']}%)."
        )
    if transcript_text:
        snippet = " ".join(re.sub(r'\[\d{2}:\d{2}\]\s*', '', transcript_text).split())[:380]
        summary_parts.append(f"Recorded lecture highlights: {snippet}...")
    elif chat_lines:
        summary_parts.append(f"Participants exchanged {len(chat_lines)} chat messages during the live class.")
    else:
        summary_parts.append("No spoken recording transcript or chat messages were captured for this session.")

    questions = [line for line in chat_lines if '?' in line][:8]
    key_points = [
        f"Host: {info['teacher_name']} | Code: {info['meeting_code']} | Duration: {info['actual_duration_mins']}m",
        f"Attendance: {att['present_count']} present, {att['late_count']} late, {att['partial_count']} partial, {att['absent_count']} absent ({att['attendance_rate_pct']}%)",
    ]
    if eng.get('available'):
        top_emo = eng['emotion_breakdown'][0]['emotion'] if eng['emotion_breakdown'] else 'Focused'
        key_points.append(f"Engagement Score: {eng['class_score']}% (dominant state: {top_emo})")
    if transcript_text:
        key_points.append("Audio transcript extracted from session recording.")

    return {
        'summary_text': " ".join(summary_parts),
        'key_points': key_points,
        'topics_covered': [info['classroom_title'] or info['title']],
        'questions_raised': questions,
        'action_items': ["Review session attendance and engagement logs."],
    }


def synthesize_meeting_summary(meeting, analytics: dict, chat_lines: list, transcript_text: str):
    """Synthesize structured executive summary JSON via Gemini -> Ollama -> deterministic fallback."""
    from rag_assistant.services import call_llm_stream_with_engine, get_ai_config

    info = analytics['meeting_info']
    att = analytics['attendance']
    eng = analytics['engagement']

    chat_block = "\n".join(chat_lines[:150]) if chat_lines else "No live chat messages recorded."
    transcript_block = transcript_text[:18000] if transcript_text else "No audio transcript available."

    prompt = (
        "Analyze this university live class session and return ONLY valid JSON with exact keys:\n"
        '{"summary_text": string, "key_points": [string], "topics_covered": [string], '
        '"questions_raised": [string], "action_items": [string]}.\n\n'
        "Rules:\n"
        "- Be concise, factual, and grounded ONLY in the session data below.\n"
        "- summary_text: 2-4 sentence executive overview covering what was taught/discussed plus attendance & engagement.\n"
        "- key_points: 3-6 concise bullet strings.\n"
        "- topics_covered: 2-6 short topic labels.\n"
        "- questions_raised: list student doubts/questions asked in chat or lecture (empty [] if none).\n"
        "- action_items: practical follow-ups, homework, or review actions (1-5 items).\n\n"
        f"=== MEETING INFO ===\n"
        f"Title: {info['title']}\nClassroom: {info.get('classroom_title') or 'Standalone'}\n"
        f"Instructor: {info['teacher_name']}\nDuration: {info['actual_duration_mins']} min\n\n"
        f"=== ATTENDANCE & ENGAGEMENT ===\n"
        f"Attendance: {att['attended_count']}/{att['enrolled_count'] or att['joined_count']} ({att['attendance_rate_pct']}%) "
        f"[Present={att['present_count']}, Late={att['late_count']}, Partial={att['partial_count']}, Absent={att['absent_count']}]\n"
        f"Class Engagement Score: {eng.get('class_score', 0)}% | Avg Attention: {eng.get('avg_attention_score', 0)}%\n\n"
        f"=== CHAT TRANSCRIPT ===\n{chat_block}\n\n"
        f"=== RECORDING AUDIO TRANSCRIPT ===\n{transcript_block}\n"
    )
    system_prompt = "You are EduMi's Academic Session Summarizer. Respond strictly with valid JSON."

    cfg = get_ai_config()
    if (cfg.get('gemini_api_key') or '').strip():
        raw = _gemini_generate_content(
            parts=[{'text': prompt}],
            system_prompt=system_prompt,
            response_mime_type='application/json',
            max_tokens=2048,
            temperature=0.2,
        )
        parsed = _strip_json_fences(raw)
        if parsed and parsed.get('summary_text'):
            return parsed, f"gemini:{cfg.get('gemini_model') or 'gemini-2.0-flash'}"

    # Fallback to local/Ollama endpoint if configured
    if (cfg.get('llm_url') or cfg.get('embedding_url')):
        try:
            chunks = []
            used_engine = 'ollama'
            for token, eng_name in call_llm_stream_with_engine(prompt, system_prompt=system_prompt, provider='local'):
                chunks.append(token)
                used_engine = eng_name
            parsed = _strip_json_fences("".join(chunks))
            if parsed and parsed.get('summary_text'):
                return parsed, used_engine
        except Exception as err:
            logger.warning(f"Local LLM summary fallback error: {err}")

    return _build_deterministic_summary(meeting, analytics, chat_lines, transcript_text), 'analytical-fallback'


def generate_and_save_meeting_summary(meeting_id: int, recording_id=None, include_audio: bool = True):
    """
    End-to-end summary generator:
      1. Collect live attendance, engagement, and chat data
      2. Extract lightweight MP3 voice track from matched CameraRecording (if available)
      3. Transcribe speech + synthesize structured AI summary
      4. Persist result onto MeetingSummary
    """
    from meetings.models import Meeting, MeetingChat, MeetingSummary

    meeting = Meeting.objects.select_related('classroom', 'teacher', 'teacher__userprofile').get(id=meeting_id)
    summary_obj, _ = MeetingSummary.objects.get_or_create(
        meeting=meeting,
        defaults={'summary_text': '', 'key_points': [], 'generation_status': 'processing'},
    )
    summary_obj.generation_status = 'processing'
    summary_obj.error_message = ''
    summary_obj.save(update_fields=['generation_status', 'error_message'])

    try:
        analytics = collect_meeting_analytics(meeting, ensure_engagement=True)
        chats = MeetingChat.objects.filter(meeting=meeting).select_related('user').order_by('timestamp')
        chat_lines = [f"{c.user.username}: {c.message}" for c in chats if (c.message or '').strip()]

        recording = find_meeting_recording(meeting, recording_id=recording_id)
        transcript_text = ""
        transcript_engine = ""

        if include_audio and recording and recording.video_file:
            try:
                video_path = recording.video_file.path
                if os.path.exists(video_path):
                    work_dir = tempfile.mkdtemp(prefix=f'edumi_sum_{meeting.id}_')
                    try:
                        chunks = extract_lightweight_audio_chunks(video_path, work_dir)
                        if chunks:
                            transcript_text, transcript_engine = transcribe_audio_chunks(chunks, meeting)
                    finally:
                        shutil.rmtree(work_dir, ignore_errors=True)
            except Exception as rec_err:
                logger.warning(f"Recording transcription step skipped for meeting {meeting.id}: {rec_err}")

        # Preserve prior transcript if no new audio was provided on a text-only refresh
        if not transcript_text and summary_obj.transcript and not recording_id:
            transcript_text = summary_obj.transcript

        structured, synth_engine = synthesize_meeting_summary(meeting, analytics, chat_lines, transcript_text)

        engine_label = synth_engine
        if transcript_engine and transcript_engine not in synth_engine:
            engine_label = f"{synth_engine} ({transcript_engine})"

        summary_obj.summary_text = str(structured.get('summary_text') or '').strip()
        summary_obj.key_points = [str(x) for x in (structured.get('key_points') or []) if str(x).strip()]
        summary_obj.topics_covered = [str(x) for x in (structured.get('topics_covered') or []) if str(x).strip()]
        summary_obj.questions_raised = [str(x) for x in (structured.get('questions_raised') or []) if str(x).strip()]
        summary_obj.action_items = [str(x) for x in (structured.get('action_items') or []) if str(x).strip()]
        summary_obj.transcript = transcript_text
        summary_obj.source_recording = recording
        summary_obj.ai_engine = engine_label[:64]
        summary_obj.generation_status = 'completed'
        summary_obj.metrics_snapshot = {
            'attendance_rate_pct': analytics['attendance']['attendance_rate_pct'],
            'attended_count': analytics['attendance']['attended_count'],
            'enrolled_count': analytics['attendance']['enrolled_count'],
            'class_engagement_score': analytics['engagement']['class_score'],
            'avg_attention_score': analytics['engagement']['avg_attention_score'],
            'actual_duration_mins': analytics['meeting_info']['actual_duration_mins'],
            'chat_count': analytics['meeting_info']['chat_count'],
        }
        summary_obj.generated_at = timezone.now()
        summary_obj.save()
        return summary_obj
    except Exception as exc:
        logger.error(f"Failed generating summary for meeting {meeting_id}: {exc}", exc_info=True)
        summary_obj.generation_status = 'failed'
        summary_obj.error_message = str(exc)[:500]
        summary_obj.save(update_fields=['generation_status', 'error_message'])
        raise
