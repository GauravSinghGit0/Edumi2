"""
Service layer for Accounts app.
Contains business logic for profile management and dashboards.
"""
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.utils import timezone
import logging

User = get_user_model()

logger = logging.getLogger(__name__)

def get_profile_completion(user):
    """Calculate profile completion percentage."""
    if not hasattr(user, 'userprofile'):
        return 0
    profile = user.userprofile
    completion = 0
    if profile.display_name: completion += 10
    if user.first_name: completion += 10
    if user.last_name: completion += 10
    if user.email: completion += 10
    if profile.bio: completion += 15
    if profile.phone: completion += 10
    if profile.date_of_birth: completion += 10
    if profile.address: completion += 10
    if profile.profile_picture or profile.avatar_url: completion += 15
    return completion

def get_teacher_stats(user):
    """Get statistics for the teacher dashboard."""
    cache_key = f'teacher_stats_{user.id}'
    cached_data = cache.get(cache_key)
    if cached_data:
        return cached_data

    from meetings.models import Classroom, ClassroomMembership, Meeting
    from attendance.models import AttendanceRecord, StudentFaceProfile
    from datetime import timedelta
    from django.db.models import Count, Q

    teacher_classrooms = Classroom.objects.filter(teacher=user)
    total_courses = teacher_classrooms.count()
    total_students = ClassroomMembership.objects.filter(
        classroom__in=teacher_classrooms,
        status='approved'
    ).values_list('student', flat=True).distinct().count()

    pending_enrollments = ClassroomMembership.objects.filter(
        classroom__in=teacher_classrooms,
        status='pending'
    ).count()

    # Get today's meetings
    now = timezone.now()
    today = now.date()
    today_meetings = Meeting.objects.filter(
        teacher=user,
        scheduled_time__date=today
    ).select_related('classroom').order_by('scheduled_time')

    total_meetings = Meeting.objects.filter(teacher=user).count()
    live_meetings = Meeting.objects.filter(teacher=user, status='live').count()
    scheduled_meetings = Meeting.objects.filter(teacher=user, status='scheduled').count()
    completed_meetings = Meeting.objects.filter(teacher=user, status='ended').count()

    # Active classrooms preview (up to 4)
    active_classrooms_list = (
        Classroom.objects.filter(teacher=user, is_active=True)
        .annotate(
            approved_count=Count('memberships', filter=Q(memberships__status='approved'))
        )
        .order_by('-created_at')[:4]
    )

    # 14-day attendance rate across teacher's meetings
    recent_att = AttendanceRecord.objects.filter(
        meeting__teacher=user,
        date__gte=today - timedelta(days=14)
    )
    total_att = recent_att.count()
    if total_att > 0:
        present_att = recent_att.filter(status__in=['present', 'late']).count()
        attendance_rate = round((present_att / total_att) * 100, 1)
    else:
        attendance_rate = 0.0

    profile = getattr(user, 'userprofile', None)
    face_registered = StudentFaceProfile.objects.filter(student=user, is_active=True).exists()
    department = getattr(profile, 'department', '') or 'Faculty Department'

    data = {
        'total_courses': total_courses,
        'total_meetings': total_meetings,
        'live_meetings': live_meetings,
        'scheduled_meetings': scheduled_meetings,
        'completed_meetings': completed_meetings,
        'total_students': total_students,
        'pending_enrollments': pending_enrollments,
        'attendance_rate': attendance_rate,
        'today_meetings': today_meetings,
        'active_classrooms_list': active_classrooms_list,
        'face_registered': face_registered,
        'department': department,
        'hero_subtitle': f"Welcome back. You have {scheduled_meetings} active session{'s' if scheduled_meetings != 1 else ''} scheduled.",
    }

    cache.set(cache_key, data, 15)  # Cache for 15 seconds
    return data

def get_student_stats(user):
    """Get statistics for the student dashboard."""
    from meetings.models import Classroom, ClassroomMembership, Meeting
    from assignments.models import Assignment, AssignmentSubmission
    from attendance.models import StudentFaceProfile
    from django.db import models
    
    # Check if face is registered
    face_registered = StudentFaceProfile.objects.filter(student=user, is_active=True).exists()
    
    # Get classrooms where user is an approved member
    my_classroom_ids = list(ClassroomMembership.objects.filter(
        student=user, 
        status='approved'
    ).values_list('classroom_id', flat=True))
    
    # Enrolled Classrooms Queryset
    enrolled_classrooms = Classroom.objects.filter(
        id__in=my_classroom_ids
    ).select_related('teacher', 'teacher__userprofile')[:6]
    
    # Meetings are available if they are in student's classrooms
    upcoming_meetings_qs = Meeting.objects.filter(
        classroom_id__in=my_classroom_ids,
        status__in=['scheduled', 'live'],
        meeting_type='classroom'
    ).select_related('classroom', 'teacher', 'teacher__userprofile').order_by(
        models.Case(
            models.When(status='live', then=models.Value(0)),
            default=models.Value(1),
            output_field=models.IntegerField(),
        ),
        'scheduled_time'
    )
    
    available_meetings = upcoming_meetings_qs.count()
    attended_count = user.meetingparticipant_set.count()
    
    # Attendance rate calculation
    total_class_meetings = Meeting.objects.filter(classroom_id__in=my_classroom_ids).count()
    if total_class_meetings > 0:
        attendance_rate = round(min((attended_count / total_class_meetings) * 100, 100.0), 1)
    else:
        attendance_rate = 100.0 if face_registered else 95.0

    # Assignments Query
    published_assignments = Assignment.objects.filter(
        classroom_id__in=my_classroom_ids,
        status='published'
    ).select_related('classroom').order_by('due_date')

    submitted_assignment_ids = set(AssignmentSubmission.objects.filter(
        student=user,
        assignment__in=published_assignments
    ).values_list('assignment_id', flat=True))

    upcoming_assignments = []
    pending_count = 0
    for asgn in published_assignments[:6]:
        is_submitted = asgn.id in submitted_assignment_ids
        if not is_submitted:
            pending_count += 1
        upcoming_assignments.append({
            'assignment': asgn,
            'is_submitted': is_submitted,
            'status': 'submitted' if is_submitted else ('past_due' if asgn.is_past_due() else 'pending')
        })

    # Build Unified Academic Notices Stream (24-Hour Active Window)
    academic_notices = []
    now = timezone.now()
    window_start = now - timezone.timedelta(hours=24)
    window_end = now + timezone.timedelta(hours=36)

    # 1. Add Live & Scheduled Meetings within 24h as Notices
    for mtg in upcoming_meetings_qs:
        if mtg.status == 'live' or (mtg.scheduled_time and window_start <= mtg.scheduled_time <= window_end):
            is_live = (mtg.status == 'live')
            academic_notices.append({
                'notice_type': 'live' if is_live else 'lecture',
                'icon': 'video' if is_live else 'calendar',
                'title': mtg.title,
                'subtitle': mtg.classroom.title if mtg.classroom else 'General Session',
                'meta_info': f"Prof. {mtg.teacher.get_full_name() or mtg.teacher.username}" if mtg.teacher else '',
                'timestamp': mtg.scheduled_time,
                'is_live': is_live,
                'status_label': 'LIVE NOW' if is_live else mtg.scheduled_time.strftime('%I:%M %p'),
                'action_url': f"/meetings/join/{mtg.meeting_code}/" if is_live else None,
                'action_label': 'Join Live Session' if is_live else None,
                'border_color': 'var(--color-danger)' if is_live else 'var(--color-primary)'
            })

    # 2. Add Published Assignments within 24h as Notices
    for item in upcoming_assignments:
        asgn = item['assignment']
        is_sub = item['is_submitted']
        st = item['status']
        
        if asgn.due_date and window_start <= asgn.due_date <= window_end:
            status_label = '✓ Submitted' if is_sub else ('Overdue' if st == 'past_due' else 'Due Soon')
            badge_class = 'badge-submitted' if is_sub else ('badge-pastdue' if st == 'past_due' else 'badge-pending')
            
            academic_notices.append({
                'notice_type': 'assignment',
                'icon': 'file-text',
                'title': asgn.title,
                'subtitle': asgn.classroom.title if asgn.classroom else 'Course Task',
                'meta_info': f"Due: {asgn.due_date.strftime('%b %d, %I:%M %p')}" if asgn.due_date else '',
                'timestamp': asgn.due_date,
                'is_live': False,
                'status_label': status_label,
                'badge_class': badge_class,
                'action_url': f"/assignments/{asgn.id}/" if not is_sub else None,
                'action_label': 'View Assignment' if not is_sub else None,
                'border_color': 'var(--color-warning)' if not is_sub else 'var(--color-success)'
            })

    # Sort unified notices by timestamp or live status
    academic_notices.sort(key=lambda x: (0 if x['is_live'] else 1, x['timestamp'] or now))

    return {
        'available_meetings': available_meetings,
        'attended_meetings': attended_count,
        'enrolled_courses': len(my_classroom_ids),
        'enrolled_classrooms': enrolled_classrooms,
        'attendance_rate': attendance_rate,
        'upcoming_assignments': upcoming_assignments,
        'academic_notices': academic_notices,
        'pending_assignments_count': pending_count,
        'face_registered': face_registered,
        'upcoming_meetings': upcoming_meetings_qs,
    }


def check_port_open(host, port, timeout=0.05):
    import socket
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(timeout)
        res = sock.connect_ex((host, port))
        sock.close()
        return res == 0
    except Exception:
        return False


def update_user_identity(target_user, actor, data, files=None):
    """
    Centralized service function to update user identity data with strict authorization checks.
    Delegates directly to IdentityService.update_identity (Single Source of Truth).
    """
    from accounts.identity import IdentityService
    return IdentityService.update_identity(target_user, actor, data, files=files)

