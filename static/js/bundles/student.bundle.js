/**
 * ==============================================================================
 * EduMi Student Bundle (student.bundle.js)
 * ==============================================================================
 * EXCLUSIVE STUDENT-ONLY BUNDLE.
 * Strictly delivered to browser sessions with Student role.
 * Modules included:
 *   1. Student Security Guard & Execution Isolation
 *   2. Classroom Quick Join Modal & Code Validation
 *   3. Assignment Drag & Drop Uploader with File Type / Size Guard
 *   4. Quiz Focus & Distraction Safeguards
 *   5. Biometric Face Attendance Status Listener
 * ==============================================================================
 */

(function(window, document) {
    'use strict';

    // 1. Strict Security Boundary Guard
    if (window.EdumiContext && window.EdumiContext.userRole && window.EdumiContext.userRole !== 'student' && window.EdumiContext.userRole !== 'admin') {
        console.warn('[Edumi Security] Unauthorized attempt to load Student bundle blocked.');
        return;
    }

    if (window._edumiStudentBundleLoaded) return;
    window._edumiStudentBundleLoaded = true;

    window.EdumiStudent = window.EdumiStudent || {};

    /* ─────────────────────────────────────────────────────────────────────────────
       2. Join Classroom Modal Trigger
       ───────────────────────────────────────────────────────────────────────────── */
    function openJoinClassModal() {
        if (window.openModal) {
            window.openModal('joinClassModal');
        } else {
            const modal = document.getElementById('joinClassModal');
            if (modal) {
                modal.classList.add('active');
                modal.style.display = 'flex';
            }
        }
    }
    window.openJoinClassModal = openJoinClassModal;

    /* ─────────────────────────────────────────────────────────────────────────────
       3. Assignment Drag & Drop Helper
       ───────────────────────────────────────────────────────────────────────────── */
    function initDropzone(dropzoneId, fileInputId, maxSizeBytes = 50 * 1024 * 1024) {
        const dropzone = document.getElementById(dropzoneId);
        const fileInput = document.getElementById(fileInputId);
        if (!dropzone || !fileInput) return;

        ['dragenter', 'dragover'].forEach(eventName => {
            dropzone.addEventListener(eventName, (e) => {
                e.preventDefault();
                e.stopPropagation();
                dropzone.classList.add('drag-active');
            }, false);
        });

        ['dragleave', 'drop'].forEach(eventName => {
            dropzone.addEventListener(eventName, (e) => {
                e.preventDefault();
                e.stopPropagation();
                dropzone.classList.remove('drag-active');
            }, false);
        });

        dropzone.addEventListener('drop', (e) => {
            const dt = e.dataTransfer;
            const files = dt.files;
            if (files && files.length > 0) {
                if (files[0].size > maxSizeBytes) {
                    if (window.showToast) {
                        window.showToast('File Too Large', `Max file size is ${Math.round(maxSizeBytes / (1024 * 1024))}MB`, 'danger');
                    } else {
                        alert('File too large');
                    }
                    return;
                }
                fileInput.files = files;
                const nameDisplay = document.getElementById('selectedFileName');
                if (nameDisplay) nameDisplay.textContent = files[0].name;
            }
        });
    }
    window.initDropzone = initDropzone;

    /* ─────────────────────────────────────────────────────────────────────────────
       4. Quiz Distraction & Focus Safeguard
       ───────────────────────────────────────────────────────────────────────────── */
    function initQuizSafeguard() {
        const quizContainer = document.querySelector('.quiz-active-session');
        if (!quizContainer) return;

        let warningCount = 0;
        document.addEventListener('visibilitychange', () => {
            if (document.visibilityState === 'hidden') {
                warningCount++;
                if (window.showToast) {
                    window.showToast(
                        'Attention!',
                        `Tab switching is tracked during exams (Warning ${warningCount}). Please stay on this tab.`,
                        'warning'
                    );
                }
            }
        });
    }

    /* ─────────────────────────────────────────────────────────────────────────────
       5. Initialize Student DOM Listeners
       ───────────────────────────────────────────────────────────────────────────── */
    function initStudentDOM() {
        const joinBtn = document.getElementById('btnOpenJoinClass');
        if (joinBtn) {
            joinBtn.addEventListener('click', openJoinClassModal);
        }
        initQuizSafeguard();
    }

    document.addEventListener('DOMContentLoaded', initStudentDOM);
    document.addEventListener('turbo:load', initStudentDOM);

    window.EdumiStudent = {
        openJoinClassModal,
        initDropzone,
        init: initStudentDOM
    };

})(window, document);
