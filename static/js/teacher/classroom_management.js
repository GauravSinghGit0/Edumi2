/**
 * static/js/teacher/classroom_management.js
 * Teacher Classroom & Coursework Management:
 * - Student join request approval / rejection helpers
 * - Quick batch attendance approval
 * - Assignment publishing triggers
 */

(function(window, document) {
    'use strict';

    window.EdumiTeacher = window.EdumiTeacher || {};
    if (window.EdumiTeacher.classroomManagementLoaded) return;
    window.EdumiTeacher.classroomManagementLoaded = true;

    async function handleJoinRequest(arg1, arg2, arg3) {
        if (!window.fetchJSON) return;
        let membershipId = arg1;
        let action = arg2;
        if (arg3 !== undefined) {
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

    window.EdumiTeacher.ClassroomManagement = {
        handleJoinRequest
    };

})(window, document);
