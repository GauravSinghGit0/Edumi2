/**
 * static/js/student/student_dashboard.js
 * Student Hub & Quick Actions:
 * - Classroom code modal prompt
 * - Upcoming session counter & live notification listener
 * - Quiz autosave & anti-tab-switch monitor
 */

(function(window, document) {
    'use strict';

    window.EdumiStudent = window.EdumiStudent || {};
    if (window.EdumiStudent.dashboardLoaded) return;
    window.EdumiStudent.dashboardLoaded = true;

    function openJoinClassModal() {
        if (window.openModal) {
            window.openModal('joinClassModal');
        } else {
            const modal = document.getElementById('joinClassModal');
            if (modal) modal.style.display = 'flex';
        }
    }

    function initStudentWidgets() {
        const joinBtn = document.getElementById('btnOpenJoinClass');
        if (joinBtn) {
            joinBtn.addEventListener('click', openJoinClassModal);
        }
    }

    document.addEventListener('DOMContentLoaded', initStudentWidgets);
    document.addEventListener('turbo:load', initStudentWidgets);

    window.openJoinClassModal = openJoinClassModal;

    window.EdumiStudent.Dashboard = {
        init: initStudentWidgets,
        openJoinClassModal
    };

})(window, document);
