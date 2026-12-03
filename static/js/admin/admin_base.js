/**
 * static/js/admin/admin_base.js
 * Admin layout controllers:
 * - Admin modal opening & closing with body scroll lock
 * - Admin drawer sliding panels
 * - Keyboard escape handlers for overlays
 */

(function(window, document) {
    'use strict';

    if (window._edumiAdminBaseLoaded) return;
    window._edumiAdminBaseLoaded = true;

    window.openModal = function(id) {
        const el = document.getElementById(id);
        if (el) {
            el.classList.add('active');
            el.style.display = 'flex';
            document.body.style.overflow = 'hidden';
            document.body.style.position = 'fixed';
            document.body.style.width = '100%';
        }
    };

    window.closeModal = function(id) {
        const el = document.getElementById(id);
        if (el) {
            el.classList.remove('active');
            el.style.display = 'none';
            document.body.style.overflow = '';
            document.body.style.position = '';
            document.body.style.width = '';
        }
    };

    window.openDrawer = function(id) {
        const el = document.getElementById(id);
        if (el) {
            el.classList.add('active');
            document.body.style.overflow = 'hidden';
            document.body.style.position = 'fixed';
            document.body.style.width = '100%';
        }
    };

    window.closeDrawer = function(id) {
        const el = document.getElementById(id);
        if (el) {
            el.classList.remove('active');
            document.body.style.overflow = '';
            document.body.style.position = '';
            document.body.style.width = '';
        }
    };

    document.addEventListener('keydown', function(e) {
        if (e.key === 'Escape') {
            document.querySelectorAll('.admin-modal-overlay.active, .admin-drawer-overlay.active').forEach(function(m) {
                m.classList.remove('active');
                if (m.classList.contains('admin-modal-overlay') && !m.classList.contains('edumi-confirm-overlay')) {
                    m.style.display = 'none';
                }
            });
            document.body.style.overflow = '';
            document.body.style.position = '';
            document.body.style.width = '';
        }
    });

})(window, document);
