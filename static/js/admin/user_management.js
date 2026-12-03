/**
 * static/js/admin/user_management.js
 * Admin User Directory & Moderation Controller:
 * - Table sorting and instant filter dispatch
 * - Batch user selection & status update
 * - Quick role toggle and approval actions
 */

(function(window, document) {
    'use strict';

    window.EdumiAdmin = window.EdumiAdmin || {};
    if (window.EdumiAdmin.userManagementLoaded) return;
    window.EdumiAdmin.userManagementLoaded = true;

    function initUserTableActions() {
        const selectAllCheckbox = document.getElementById('selectAllUsers');
        if (selectAllCheckbox) {
            selectAllCheckbox.addEventListener('change', function(e) {
                const checked = e.target.checked;
                document.querySelectorAll('.user-row-checkbox').forEach(cb => {
                    cb.checked = checked;
                });
                updateBatchActionToolbar();
            });
        }

        document.querySelectorAll('.user-row-checkbox').forEach(cb => {
            cb.addEventListener('change', updateBatchActionToolbar);
        });
    }

    function getSelectedUserIds() {
        const checked = document.querySelectorAll('.user-row-checkbox:checked');
        return Array.from(checked).map(cb => cb.value);
    }

    function updateBatchActionToolbar() {
        const toolbar = document.getElementById('batchActionToolbar');
        const countBadge = document.getElementById('selectedUsersCount');
        const ids = getSelectedUserIds();

        if (toolbar) {
            if (ids.length > 0) {
                toolbar.classList.add('visible');
                toolbar.style.display = 'flex';
                if (countBadge) countBadge.textContent = `${ids.length} selected`;
            } else {
                toolbar.classList.remove('visible');
                toolbar.style.display = 'none';
            }
        }
    }

    async function quickToggleUserActive(userId, activeStatus) {
        if (!window.fetchJSON) return;
        try {
            const data = await window.fetchJSON(`/admin/users/${userId}/toggle-active/`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ is_active: activeStatus })
            });
            if (window.showToast) {
                window.showToast('Success', data.message || 'User status updated', 'success');
            }
        } catch (err) {
            if (window.showToast) {
                window.showToast('Error', err.message || 'Failed to update user', 'danger');
            }
        }
    }

    document.addEventListener('DOMContentLoaded', initUserTableActions);
    document.addEventListener('turbo:load', initUserTableActions);

    window.EdumiAdmin.UserManagement = {
        init: initUserTableActions,
        getSelectedUserIds,
        quickToggleUserActive
    };

})(window, document);
