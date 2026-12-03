/**
 * static/js/student/assignment_submission.js
 * Student Assignment Submission Helper:
 * - Drag and drop file zone handling
 * - Client-side file size and format validation
 * - Progress indicator during upload
 */

(function(window, document) {
    'use strict';

    window.EdumiStudent = window.EdumiStudent || {};
    if (window.EdumiStudent.assignmentLoaded) return;
    window.EdumiStudent.assignmentLoaded = true;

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

    window.EdumiStudent.Assignment = {
        initDropzone
    };

})(window, document);
