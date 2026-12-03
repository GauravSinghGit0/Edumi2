/**
 * ==============================================================================
 * EduMi Teacher Bundle (teacher.bundle.js)
 * ==============================================================================
 * EXCLUSIVE TEACHER-ONLY BUNDLE.
 * Strictly delivered to browser sessions with Teacher / Instructor roles.
 * Modules included:
 *   1. Faculty Security Guard & Execution Isolation
 *   2. Classroom Code Quick-Copy & Share Feedback
 *   3. Instant Live Lecture / Meeting Launcher
 *   4. Student Join Request Approval / Rejection Handlers
 *   5. Attendance Fast Review & Verification Controls
 * ==============================================================================
 */

(function(window, document) {
    'use strict';

    // 1. Strict Security Boundary Guard
    if (window.EdumiContext && window.EdumiContext.userRole && window.EdumiContext.userRole !== 'teacher' && window.EdumiContext.userRole !== 'admin') {
        console.warn('[Edumi Security] Unauthorized attempt to load Teacher bundle blocked.');
        return;
    }

    if (window._edumiTeacherBundleLoaded) return;
    window._edumiTeacherBundleLoaded = true;

    window.EdumiTeacher = window.EdumiTeacher || {};

    /* ─────────────────────────────────────────────────────────────────────────────
       2. Classroom Code Copy & Share Helper
       ───────────────────────────────────────────────────────────────────────────── */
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
    window.copyClassroomCode = copyClassroomCode;

    /* ─────────────────────────────────────────────────────────────────────────────
       3. Quick Meeting Launch Dispatcher
       ───────────────────────────────────────────────────────────────────────────── */
    function quickLaunchMeeting(classroomId) {
        if (!classroomId) return;
        window.location.href = `/meetings/classroom/${classroomId}/start-meeting/`;
    }
    window.quickLaunchMeeting = quickLaunchMeeting;

    /* ─────────────────────────────────────────────────────────────────────────────
       4. Join Request Moderation Helper
       ───────────────────────────────────────────────────────────────────────────── */
    async function handleJoinRequest(arg1, arg2, arg3) {
        if (!window.fetchJSON) return;
        let membershipId = arg1;
        let action = arg2;
        if (arg3 !== undefined) {
            // Supports both (membershipId, action) and (classroomId, membershipId, action)
            membershipId = arg2;
            action = arg3;
        }
        const endpointAction = (action === 'reject' || action === 'deny') ? 'deny' : 'approve';
        try {
            const res = await window.fetchJSON(`/meetings/classroom/${endpointAction}/${membershipId}/`, {
                method: 'POST'
            });
            if (window.showToast) {
                window.showToast('Request Handled', res.message || `Student request ${endpointAction}ed.`, 'success');
            }
            const item = document.getElementById(`join-request-${membershipId}`);
            if (item) item.remove();
        } catch (err) {
            if (window.showToast) {
                window.showToast('Action Failed', err.message || 'Could not process request.', 'danger');
            }
        }
    }
    window.handleJoinRequest = handleJoinRequest;

    /* ─────────────────────────────────────────────────────────────────────────────
       5. Initialize Faculty Hub DOM Listeners
       ───────────────────────────────────────────────────────────────────────────── */
    function initTeacherDOM() {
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

    document.addEventListener('DOMContentLoaded', initTeacherDOM);
    document.addEventListener('turbo:load', initTeacherDOM);

    window.EdumiTeacher = {
        copyClassroomCode,
        quickLaunchMeeting,
        handleJoinRequest,
        init: initTeacherDOM
    };

})(window, document);
