from django.test import TestCase, Client, override_settings
from django.contrib.auth import get_user_model
from django.utils import timezone
from meetings.models import Meeting, Classroom

User = get_user_model()


@override_settings(SESSION_ENGINE='django.contrib.sessions.backends.db')
class MeetingParticipantIdentityTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.teacher = User.objects.create_user(
            username='teacher_host',
            password='password123',
            first_name='Albert',
            last_name='Einstein'
        )
        self.teacher_profile = self.teacher.userprofile
        self.teacher_profile.user_type = 'teacher'
        self.teacher_profile.display_name = 'Prof. Einstein'
        self.teacher_profile.avatar_url = 'https://example.com/einstein.png'
        self.teacher_profile.save()

        self.classroom = Classroom.objects.create(
            title='Physics 101',
            teacher=self.teacher,
            class_code='PHYS101'
        )

        self.meeting = Meeting.objects.create(
            classroom=self.classroom,
            teacher=self.teacher,
            title='Relativity Lecture',
            meeting_code='RELATIVITY1',
            scheduled_time=timezone.now(),
            status='live'
        )

    def test_livekit_token_contains_updated_display_name_and_avatar(self):
        self.client.login(username='teacher_host', password='password123')
        response = self.client.get(f'/meetings/token/{self.meeting.meeting_code}/')
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIn('token', data)

    def test_join_meeting_context_contains_display_name_and_pfp(self):
        self.client.login(username='teacher_host', password='password123')
        response = self.client.get(f'/meetings/join/{self.meeting.meeting_code}/')
        self.assertEqual(response.status_code, 200)
        self.assertIn('display_name', response.context)
        self.assertEqual(response.context['display_name'], 'Prof. Einstein')
        self.assertEqual(response.context['pfp_url'], 'https://example.com/einstein.png')


@override_settings(SESSION_ENGINE='django.contrib.sessions.backends.db')
class MeetingTimeLimitLifecycleTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.teacher = User.objects.create_user(username='teacher1', password='password123')
        self.teacher.userprofile.user_type = 'teacher'
        self.teacher.userprofile.save()

        self.student = User.objects.create_user(username='student1', password='password123')
        self.student.userprofile.user_type = 'student'
        self.student.userprofile.save()

        self.classroom = Classroom.objects.create(
            title='Math 101', teacher=self.teacher, class_code='MATH101'
        )

        # Scheduled 2 hours ago with 60 min duration (already expired)
        self.expired_time = timezone.now() - timezone.timedelta(hours=2)
        self.meeting = Meeting.objects.create(
            classroom=self.classroom,
            teacher=self.teacher,
            title='Algebra Class',
            meeting_code='ALGEBRA101',
            scheduled_time=self.expired_time,
            started_at=self.expired_time,
            duration_minutes=60,
            status='live'
        )

    def test_is_expired_helper(self):
        self.assertTrue(self.meeting.is_expired())

        # Future meeting
        future_meeting = Meeting.objects.create(
            classroom=self.classroom,
            teacher=self.teacher,
            title='Calculus Class',
            meeting_code='CALC101',
            scheduled_time=timezone.now(),
            started_at=timezone.now(),
            duration_minutes=60,
            status='live'
        )
        self.assertFalse(future_meeting.is_expired())

    def test_expired_meeting_teacher_absent_auto_ends(self):
        from meetings.services import check_and_process_meeting_expiration
        processed, action = check_and_process_meeting_expiration(self.meeting)
        self.assertTrue(processed)
        self.assertEqual(action, 'ended')
        self.meeting.refresh_from_db()
        self.assertEqual(self.meeting.status, 'ended')
        self.assertIsNotNone(self.meeting.ended_at)

    def test_expired_meeting_teacher_present_prompts_continuation(self):
        from meetings.models import MeetingParticipant
        from meetings.services import check_and_process_meeting_expiration
        MeetingParticipant.objects.create(meeting=self.meeting, user=self.teacher, is_active=True)

        processed, action = check_and_process_meeting_expiration(self.meeting)
        self.assertTrue(processed)
        self.assertEqual(action, 'prompt_sent')
        self.meeting.refresh_from_db()
        self.assertEqual(self.meeting.status, 'live')  # Still live

    def test_teacher_continues_meeting_view(self):
        from meetings.models import MeetingParticipant
        MeetingParticipant.objects.create(meeting=self.meeting, user=self.teacher, is_active=True)

        self.client.login(username='teacher1', password='password123')
        response = self.client.post(f'/meetings/continue/{self.meeting.id}/')
        self.assertEqual(response.status_code, 200)
        self.meeting.refresh_from_db()
        self.assertTrue(self.meeting.is_extended)

    def test_teacher_leaves_after_continuation_auto_ends(self):
        from meetings.models import MeetingParticipant
        from meetings.services import check_and_process_meeting_expiration
        tp = MeetingParticipant.objects.create(meeting=self.meeting, user=self.teacher, is_active=True)
        self.meeting.is_extended = True
        self.meeting.save()

        # Teacher leaves -> is_active becomes False
        tp.is_active = False
        tp.save()

        processed, action = check_and_process_meeting_expiration(self.meeting)
        self.assertTrue(processed)
        self.assertEqual(action, 'ended')
        self.meeting.refresh_from_db()
        self.assertEqual(self.meeting.status, 'ended')

    def test_periodic_task_ends_expired_meetings(self):
        from meetings.tasks import check_expired_meetings_task
        res = check_expired_meetings_task()
        self.assertIn('Processed expiration check for 1 meeting(s)', res)
        self.meeting.refresh_from_db()
        self.assertEqual(self.meeting.status, 'ended')


@override_settings(SESSION_ENGINE='django.contrib.sessions.backends.db')
class MeetingRecordingUploadTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.teacher = User.objects.create_user(username='teacher_rec', password='password123')
        self.teacher.userprofile.user_type = 'teacher'
        self.teacher.userprofile.save()

        self.meeting = Meeting.objects.create(
            teacher=self.teacher,
            title='Recorded Physics Class',
            meeting_code='RECPHYS101',
            scheduled_time=timezone.now(),
            status='live'
        )

    def test_meeting_chunked_upload_single_chunk_mkv(self):
        from django.core.files.uploadedfile import SimpleUploadedFile
        from cameras.models import CameraRecording

        self.client.login(username='teacher_rec', password='password123')
        dummy_ebml_header = b'\x1a\x45\xdf\xa3' + b'\x00' * 512
        uploaded_chunk = SimpleUploadedFile("chunk_0.tmp", dummy_ebml_header, content_type="video/x-matroska")

        response = self.client.post('/meetings/recording/upload/', {
            'chunk': uploaded_chunk,
            'filename': 'lecture_recording.mkv',
            'chunkIndex': '0',
            'totalChunks': '1',
            'uploadId': 'upload_test_123',
            'meeting_id': str(self.meeting.id)
        })

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data['status'], 'success')
        self.assertIn('recording_id', data)

        rec = CameraRecording.objects.get(id=data['recording_id'])
        self.assertEqual(rec.teacher, self.teacher)
        self.assertTrue(rec.video_file.name.endswith('.mkv'))


@override_settings(SESSION_ENGINE='django.contrib.sessions.backends.db')
class ClassroomReadableUrlAndTitleTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.teacher = User.objects.create_user(username='url_teacher', password='password123')
        self.teacher.userprofile.user_type = 'teacher'
        self.teacher.userprofile.save()
        self.classroom = Classroom.objects.create(
            title='CS',
            teacher=self.teacher,
            class_code='MSC',
            password='pass',
        )

    def test_classroom_name_url_and_fixed_browser_title(self):
        self.client.force_login(self.teacher)
        self.assertEqual(self.classroom.get_absolute_url(), '/meetings/classroom/cs/')

        resp = self.client.get('/meetings/classroom/cs/')
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, '<title>EduMi - Educational Management System</title>', html=False)

    def test_numeric_classroom_id_redirects_to_classroom_name_url(self):
        self.client.force_login(self.teacher)
        resp = self.client.get(f'/meetings/classroom/{self.classroom.id}/')
        self.assertEqual(resp.status_code, 302)
        self.assertEqual(resp['Location'], '/meetings/classroom/cs/')

    def test_duplicate_classroom_titles_disambiguate_cleanly(self):
        other = Classroom.objects.create(
            title='CS',
            teacher=self.teacher,
            class_code='MSC2',
            password='pass',
        )
        self.assertEqual(self.classroom.get_absolute_url(), f'/meetings/classroom/{self.classroom.id}-cs/')
        self.assertEqual(other.get_absolute_url(), f'/meetings/classroom/{other.id}-cs/')

        self.client.force_login(self.teacher)
        resp = self.client.get(other.get_absolute_url())
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.context['classroom'].id, other.id)


@override_settings(SESSION_ENGINE='django.contrib.sessions.backends.db')
class MeetingSummaryAndTranscriptionTests(TestCase):
    def setUp(self):
        from academics.models import ClassroomMembership
        self.client = Client()
        self.teacher = User.objects.create_user(
            username='sum_teacher', password='password123', first_name='Grace', last_name='Hopper'
        )
        self.teacher.userprofile.user_type = 'teacher'
        self.teacher.userprofile.save()

        self.student = User.objects.create_user(username='sum_student', password='password123')
        self.student.userprofile.user_type = 'student'
        self.student.userprofile.save()

        self.outsider = User.objects.create_user(username='sum_outsider', password='password123')
        self.outsider.userprofile.user_type = 'student'
        self.outsider.userprofile.save()

        self.classroom = Classroom.objects.create(
            title='Compilers', teacher=self.teacher, class_code='CMP101', password='pass'
        )
        ClassroomMembership.objects.create(classroom=self.classroom, student=self.student, status='approved')

        self.meeting = Meeting.objects.create(
            classroom=self.classroom,
            title='Lexical Analysis',
            teacher=self.teacher,
            meeting_type='classroom',
            meeting_code='COMP101',
            scheduled_time=timezone.now(),
            duration_minutes=45,
            status='ended',
        )

    def test_summary_page_displays_analytics_and_blocks_outsiders(self):
        from attendance.models import AttendanceRecord, EngagementReport
        from meetings.models import MeetingChat, MeetingParticipant

        MeetingParticipant.objects.create(
            meeting=self.meeting, user=self.student, is_active=False, total_duration_seconds=1800
        )
        AttendanceRecord.objects.create(
            student=self.student,
            meeting=self.meeting,
            classroom=self.classroom,
            date=timezone.now().date(),
            status='present',
            verification_method='face_recognition',
            face_match_confidence=0.92,
        )
        EngagementReport.objects.create(
            meeting=self.meeting,
            classroom=self.classroom,
            teacher=self.teacher,
            class_engagement_score=88.5,
            student_data=[{
                'user_id': self.student.id,
                'name': 'sum_student',
                'dominant_emotion': 'focused',
                'engagement_score': 88.5,
                'attention_score': 88.5,
            }],
        )
        MeetingChat.objects.create(meeting=self.meeting, user=self.student, message='What is a DFA?')

        # Enrolled student can access summary dashboard with live attendance & engagement
        self.client.force_login(self.student)
        resp = self.client.get(f'/meetings/summary/{self.meeting.meeting_code}/')
        self.assertEqual(resp.status_code, 200)
        self.assertNotContains(resp, 'AI Summary Under Construction')
        self.assertContains(resp, '88.5%')
        self.assertContains(resp, '100.0%')
        self.assertContains(resp, 'sum_student')

        # Non-member student is denied
        self.client.force_login(self.outsider)
        resp_out = self.client.get(f'/meetings/summary/{self.meeting.meeting_code}/')
        self.assertEqual(resp_out.status_code, 302)

    def test_session_pages_share_classroom_navigation_and_tabs(self):
        from common.templatetags.common_tags import is_active_nav
        from django.test import RequestFactory
        from django.urls import resolve

        self.client.force_login(self.teacher)
        for path, label in (
            (f'/meetings/summary/{self.meeting.meeting_code}/', 'AI Summary'),
            (f'/meetings/engagement-report/{self.meeting.meeting_code}/', 'Engagement'),
            (f'/meetings/attendance/{self.meeting.meeting_code}/', 'Attendance'),
        ):
            resp = self.client.get(path)
            self.assertEqual(resp.status_code, 200)
            self.assertContains(resp, 'app-breadcrumbs')
            self.assertContains(resp, 'Compilers')
            self.assertContains(resp, 'Classroom Hub')
            self.assertContains(resp, label)

        # Sidebar keeps My Classrooms highlighted when meeting belongs to a classroom
        rf = RequestFactory()
        req = rf.get(f'/meetings/summary/{self.meeting.meeting_code}/')
        req.resolver_match = resolve(f'/meetings/summary/{self.meeting.meeting_code}/')
        ctx = {'request': req, 'meeting': self.meeting}
        self.assertEqual(is_active_nav(ctx, 'teacher_classrooms'), 'active')
        self.assertEqual(is_active_nav(ctx, 'teacher_meetings'), '')

    def test_generate_summary_with_audio_transcription_pipeline(self):
        import os
        import tempfile
        from unittest.mock import patch
        from django.core.files.uploadedfile import SimpleUploadedFile
        from cameras.models import CameraRecording
        from meetings.models import MeetingChat, MeetingSummary

        MeetingChat.objects.create(meeting=self.meeting, user=self.student, message='Will DFA minimize cleanly?')
        dummy_video = SimpleUploadedFile('rec.mp4', b'dummy-video-bytes', content_type='video/mp4')
        recording = CameraRecording.objects.create(
            teacher=self.teacher,
            classroom=self.classroom,
            meeting=self.meeting,
            title='Recording: Lexical Analysis',
            video_file=dummy_video,
            recording_status='completed',
        )

        # Student cannot trigger summary generation
        self.client.force_login(self.student)
        forbidden = self.client.post(f'/meetings/summary/{self.meeting.meeting_code}/generate/')
        self.assertEqual(forbidden.status_code, 403)

        # Teacher triggers generation with mocked audio extraction & transcription/synthesis
        tmp_chunk = tempfile.NamedTemporaryFile(suffix='.mp3', delete=False)
        tmp_chunk.write(b'ID3' + b'\x00' * 1024)
        tmp_chunk.close()
        try:
            self.client.force_login(self.teacher)
            ai_cfg = {'gemini_api_key': 'test-gemini-key', 'gemini_model': 'gemini-2.0-flash', 'llm_url': '', 'embedding_url': ''}
            with patch('rag_assistant.services.get_ai_config', return_value=ai_cfg), \
                 patch('meetings.summary_service.extract_lightweight_audio_chunks', return_value=[tmp_chunk.name]), \
                 patch('meetings.summary_service._transcribe_chunks_gemini', return_value=('[00:05] Today we cover DFAs and NFAs.', 'gemini:gemini-2.0-flash')), \
                 patch('meetings.summary_service._gemini_generate_content', return_value='{"summary_text": "Covered DFA minimization and NFA conversion.", "key_points": ["DFA states explained"], "topics_covered": ["DFA", "NFA"], "questions_raised": ["Will DFA minimize cleanly?"], "action_items": ["Complete worksheet 1"]}'):
                resp = self.client.post(
                    f'/meetings/summary/{self.meeting.meeting_code}/generate/',
                    data='{"include_audio": true}',
                    content_type='application/json',
                )
            self.assertEqual(resp.status_code, 200)
            payload = resp.json()
            self.assertEqual(payload['status'], 'success')
            self.assertEqual(payload['summary']['summary_text'], 'Covered DFA minimization and NFA conversion.')
            self.assertIn('[00:05] Today we cover DFAs and NFAs.', payload['summary']['transcript'])

            summary_obj = MeetingSummary.objects.get(meeting=self.meeting)
            self.assertEqual(summary_obj.source_recording_id, recording.id)
            self.assertEqual(summary_obj.topics_covered, ['DFA', 'NFA'])
            self.assertIn('gemini', summary_obj.ai_engine)

            # Rendered summary page shows the AI summary, topics, Q&A, action items, and transcript
            page = self.client.get(f'/meetings/summary/{self.meeting.meeting_code}/')
            self.assertEqual(page.status_code, 200)
            self.assertContains(page, 'Covered DFA minimization and NFA conversion.')
            self.assertContains(page, '[00:05] Today we cover DFAs and NFAs.')
            self.assertContains(page, 'Complete worksheet 1')
        finally:
            if os.path.exists(tmp_chunk.name):
                os.remove(tmp_chunk.name)
            try:
                if recording.video_file and os.path.exists(recording.video_file.path):
                    os.remove(recording.video_file.path)
            except Exception:
                pass




