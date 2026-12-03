"""
Dashboard views for teachers and students.
"""
from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages


@login_required
def teacher_dashboard(request):
    """Main dashboard for teachers — stats, classrooms, meetings."""
    if request.user.is_superuser or request.user.is_staff:
        return redirect('admin_panel')
    if not hasattr(request.user, 'userprofile') or request.user.userprofile.user_type != 'teacher':
        messages.warning(request, "This area is restricted to faculty members.")
        if hasattr(request.user, 'userprofile') and request.user.userprofile.user_type == 'student':
            return redirect('student_dashboard')
        return redirect('home')
    from accounts.services import get_teacher_stats
    context = get_teacher_stats(request.user)
    return render(request, 'accounts/dashboard/teacher_dashboard.html', context)


@login_required
def student_dashboard(request):
    """Main dashboard for students — enrolled courses, attendance, meetings."""
    if request.user.is_superuser or request.user.is_staff:
        return redirect('admin_panel')
    if not hasattr(request.user, 'userprofile') or request.user.userprofile.user_type != 'student':
        messages.warning(request, "This area is restricted to students.")
        if hasattr(request.user, 'userprofile') and request.user.userprofile.user_type == 'teacher':
            return redirect('teacher_dashboard')
        return redirect('home')
    profile = request.user.userprofile
    from accounts.services import get_student_stats, get_profile_completion
    context = get_student_stats(request.user)
    context['profile_completion'] = get_profile_completion(request.user)
    context['profile'] = profile
    return render(request, 'accounts/dashboard/student_dashboard.html', context)
