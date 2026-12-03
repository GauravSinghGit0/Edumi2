/**
 * static/js/teacher/teacher_dashboard.js
 * Teacher Faculty Hub & Command Controls:
 * - Quick start meeting modal and trigger
 * - Classroom quick code copy with feedback
 * - Attendance summary widgets auto-refresh
 */

(function(window, document) {
    'use strict';

    window.EdumiTeacher = window.EdumiTeacher || {};
    if (window.EdumiTeacher.dashboardLoaded) return;
    window.EdumiTeacher.dashboardLoaded = true;

    function copyClassroomCode(code, element) {
        if (!code) return;
        if (window.copyToClipboard) {
            window.copyToClipboard(code);
        } else if (navigator.clipboard) {
            navigator.clipboard.writeText(code).then(() => {
                if (window.showToast) {
                    window.showToast('Code Copied', `Classroom code ${code} copied to clipboard!`, 'success');
                }
            });
        }

        if (element) {
            const originalText = element.getAttribute('data-original-text') || element.innerHTML;
            element.setAttribute('data-original-text', originalText);
            element.innerHTML = '<i data-lucide="check" style="width:14px;height:14px;display:inline-block;vertical-align:middle;"></i> Copied!';
            if (window.lucide && lucide.createIcons) lucide.createIcons();
            setTimeout(() => {
                element.innerHTML = originalText;
                if (window.lucide && lucide.createIcons) lucide.createIcons();
            }, 2000);
        }
    }

    function quickLaunchMeeting(classroomId) {
        if (!classroomId) return;
        window.location.href = `/meetings/classroom/${classroomId}/start-meeting/`;
    }

    function initTeacherWidgets() {
        document.querySelectorAll('[data-teacher-action="copy-code"]').forEach(btn => {
            btn.addEventListener('click', function(e) {
                e.preventDefault();
                const code = this.getAttribute('data-code');
                copyClassroomCode(code, this);
            });
        });

        document.querySelectorAll('[data-teacher-action="quick-meeting"]').forEach(btn => {
            btn.addEventListener('click', function(e) {
                e.preventDefault();
                const cid = this.getAttribute('data-classroom-id');
                quickLaunchMeeting(cid);
            });
        });
    }

    document.addEventListener('DOMContentLoaded', initTeacherWidgets);
    document.addEventListener('turbo:load', initTeacherWidgets);

    window.copyClassroomCode = copyClassroomCode;
    window.quickLaunchMeeting = quickLaunchMeeting;

    window.EdumiTeacher.Dashboard = {
        init: initTeacherWidgets,
        copyClassroomCode,
        quickLaunchMeeting
    };

})(window, document);
