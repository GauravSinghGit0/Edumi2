/**
 * static/js/core/utils.js
 * EduMi Core Utility Functions:
 * - Delete action confirmation modal/prompt
 * - DOM visibility toggle
 * - Date & Time localized formatters
 * - Clipboard copy helper
 * - Legacy floating toast/notifications
 * - Django alert auto-dismissal
 * - Turbo state reset
 */

(function(window, document) {
    'use strict';

    window.EdumiCore = window.EdumiCore || {};
    if (window.EdumiCore.utilsLoaded) return;
    window.EdumiCore.utilsLoaded = true;

    // Confirm delete actions with optional modal popup
    function confirmDelete(message) {
        if (window.EdumiPopup) {
            return window.EdumiPopup.danger({
                title: 'Confirm Deletion',
                message: message || 'Are you sure you want to delete this?',
                confirmText: 'Delete'
            });
        }
        return confirm(message || 'Are you sure you want to delete this?');
    }

    // Show or hide elements by ID
    function toggleElement(elementId) {
        const element = document.getElementById(elementId);
        if (element) {
            element.style.display = element.style.display === 'none' ? 'block' : 'none';
        }
    }

    // Format ISO date strings into readable human dates
    function formatDate(dateString) {
        const date = new Date(dateString);
        return date.toLocaleDateString('en-US', {
            year: 'numeric',
            month: 'short',
            day: 'numeric'
        });
    }

    // Format ISO date strings into readable time
    function formatTime(dateString) {
        const date = new Date(dateString);
        return date.toLocaleTimeString('en-US', {
            hour: '2-digit',
            minute: '2-digit'
        });
    }

    // Safe clipboard copy with fallback
    function copyToClipboard(text) {
        if (navigator.clipboard && navigator.clipboard.writeText) {
            navigator.clipboard.writeText(text).then(() => {
                if (window.showToast) {
                    window.showToast('Copied!', 'Text copied to clipboard.', 'success');
                } else {
                    alert('Copied to clipboard!');
                }
            }).catch(err => {
                console.error('Failed to copy to clipboard:', err);
            });
        } else {
            const textarea = document.createElement('textarea');
            textarea.value = text;
            textarea.style.position = 'fixed';
            textarea.style.opacity = '0';
            document.body.appendChild(textarea);
            textarea.select();
            try {
                document.execCommand('copy');
                if (window.showToast) {
                    window.showToast('Copied!', 'Text copied to clipboard.', 'success');
                } else {
                    alert('Copied to clipboard!');
                }
            } catch (err) {
                console.error('Fallback copy failed:', err);
            }
            document.body.removeChild(textarea);
        }
    }

    // Toast/Notification pill
    function showNotification(message, type = 'info') {
        if (window.showToast) {
            window.showToast('Notice', message, type);
            return;
        }

        const notification = document.createElement('div');
        notification.className = `notification notification-${type}`;
        notification.textContent = message;
        notification.style.cssText = `
            position: fixed;
            top: 20px;
            right: 20px;
            padding: 1rem 1.5rem;
            background: ${type === 'success' ? '#10b981' : type === 'error' ? '#ef4444' : '#6366f1'};
            color: white;
            border-radius: 8px;
            box-shadow: 0 10px 15px -3px rgb(0 0 0 / 0.1);
            z-index: 9999;
            animation: slideIn 0.3s ease;
        `;

        document.body.appendChild(notification);

        setTimeout(() => {
            notification.style.animation = 'slideOut 0.3s ease';
            setTimeout(() => notification.remove(), 300);
        }, 3000);
    }

    // Inject notification keyframes if needed
    if (!document.getElementById('edumi-notification-styles')) {
        const style = document.createElement('style');
        style.id = 'edumi-notification-styles';
        style.textContent = `
            @keyframes slideIn {
                from { transform: translateX(100%); opacity: 0; }
                to { transform: translateX(0); opacity: 1; }
            }
            @keyframes slideOut {
                from { transform: translateX(0); opacity: 1; }
                to { transform: translateX(100%); opacity: 0; }
            }
        `;
        document.head.appendChild(style);
    }

    // Auto-dismiss Django alerts system-wide
    function initAlertDismissal() {
        const alerts = document.querySelectorAll('.messages-container .alert');
        alerts.forEach(alert => {
            if (alert.dataset.dismissed) return;
            alert.dataset.dismissed = "true";

            setTimeout(() => {
                alert.style.transition = 'opacity 0.6s cubic-bezier(0.4, 0, 0.2, 1), transform 0.6s cubic-bezier(0.4, 0, 0.2, 1), max-height 0.6s cubic-bezier(0.4, 0, 0.2, 1), padding 0.6s cubic-bezier(0.4, 0, 0.2, 1), margin 0.6s cubic-bezier(0.4, 0, 0.2, 1)';
                alert.style.opacity = '0';
                alert.style.transform = 'translateY(-12px)';
                alert.style.maxHeight = '0';
                alert.style.paddingTop = '0';
                alert.style.paddingBottom = '0';
                alert.style.marginTop = '0';
                alert.style.marginBottom = '0';
                alert.style.overflow = 'hidden';
                alert.style.border = 'none';
                setTimeout(() => {
                    alert.remove();
                }, 600);
            }, 6000);
        });
    }

    function pauseMjpegStreams(isUnload) {
        try {
            document.querySelectorAll('img[src*="/feed/"]').forEach(img => {
                if (img._mjpegRetryTimer) {
                    clearTimeout(img._mjpegRetryTimer);
                    img._mjpegRetryTimer = null;
                }
                if (isUnload) {
                    img.dataset.mjpegStopped = '1';
                    delete img.dataset.mjpegPaused;
                    delete img.dataset.mjpegResumeSrc;
                    img.onerror = null;
                } else {
                    const currentSrc = img.getAttribute('src');
                    if (currentSrc) {
                        img.dataset.mjpegResumeSrc = currentSrc;
                        img.dataset.mjpegPaused = '1';
                        img._savedOnerror = img.onerror;
                        img.onerror = null;
                    }
                }
                img.removeAttribute('src');
            });
        } catch (_) {}
    }

    function resumeMjpegStreams() {
        try {
            document.querySelectorAll('img[data-mjpeg-paused="1"]').forEach(img => {
                if (!document.body.contains(img)) return;
                const savedSrc = img.dataset.mjpegResumeSrc || '';
                delete img.dataset.mjpegPaused;
                delete img.dataset.mjpegResumeSrc;
                delete img.dataset.mjpegStopped;
                if (img._savedOnerror) {
                    img.onerror = img._savedOnerror;
                    delete img._savedOnerror;
                }
                if (savedSrc) {
                    const cleanBase = savedSrc
                        .replace(/([?&])t=\d+(&|$)/, (_, p1, p2) => (p2 ? p1 : ''))
                        .replace(/[?&]$/, '');
                    img.src = cleanBase + (cleanBase.includes('?') ? '&' : '?') + 't=' + Date.now();
                }
            });
        } catch (_) {}
    }

    // Hotwired Turbo resets
    function globalTurboReset() {
        document.body.style.overflow = '';
        document.body.classList.remove('modal-open');
        document.body.classList.remove('messages-layout-active');
        const backdrops = document.querySelectorAll('.modal-backdrop');
        backdrops.forEach(backdrop => backdrop.remove());
    }

    // Event bindings
    document.addEventListener('DOMContentLoaded', initAlertDismissal);
    if (typeof document.addEventListener === 'function') {
        document.addEventListener('turbo:load', initAlertDismissal);
        document.addEventListener('turbo:before-visit', globalTurboReset);
        document.addEventListener('turbo:before-cache', globalTurboReset);
        document.addEventListener('turbo:load', globalTurboReset);
        if (!window._edumiMjpegLifecycleBound) {
            window._edumiMjpegLifecycleBound = true;
            document.addEventListener('turbo:before-visit', () => pauseMjpegStreams(true));
            document.addEventListener('turbo:before-cache', () => pauseMjpegStreams(true));
            window.addEventListener('pagehide', () => pauseMjpegStreams(true));
            document.addEventListener('visibilitychange', () => {
                if (document.hidden) {
                    pauseMjpegStreams(false);
                } else {
                    resumeMjpegStreams();
                }
            });
        }
    }

    // Global exports
    window.confirmDelete = confirmDelete;
    window.toggleElement = toggleElement;
    window.formatDate = formatDate;
    window.formatTime = formatTime;
    window.copyToClipboard = copyToClipboard;
    window.showNotification = showNotification;
    window.initAlertDismissal = initAlertDismissal;

    window.EdumiCore.utils = {
        confirmDelete,
        toggleElement,
        formatDate,
        formatTime,
        copyToClipboard,
        showNotification,
        initAlertDismissal,
        globalTurboReset
    };

})(window, document);
