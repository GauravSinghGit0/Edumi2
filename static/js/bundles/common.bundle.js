/**
 * ==============================================================================
 * EduMi Core Common Bundle (common.bundle.js)
 * ==============================================================================
 * Shared foundational application shell bundle delivered to all authenticated users.
 * Modules included:
 *   1. Edumi Namespace & Environment Setup
 *   2. Core DOM & Formatting Utilities (confirmDelete, copyToClipboard, etc.)
 *   3. Shell Controllers (Sidebar, Navigation, Themes, Toasts, CSRF fetchJSON)
 *   4. Real-time Notification Engine (WebSocket + Fallback Poller)
 *   5. Single Source of Truth Identity Synchronization
 *   6. Enterprise Telemetry & Clickstream Pipeline
 * ==============================================================================
 */

(function(window, document) {
    'use strict';

    // Prevent duplicate bundle execution
    if (window._edumiCommonBundleLoaded) return;
    window._edumiCommonBundleLoaded = true;

    window.Edumi = window.Edumi || {};
    window.EdumiCore = window.EdumiCore || {};

    /* ─────────────────────────────────────────────────────────────────────────────
       1. CSRF & API Client Helper
       ───────────────────────────────────────────────────────────────────────────── */
    function getCookie(name) {
        let cookieValue = null;
        if (document.cookie && document.cookie !== '') {
            const cookies = document.cookie.split(';');
            for (let i = 0; i < cookies.length; i++) {
                const cookie = cookies[i].trim();
                if (cookie.substring(0, name.length + 1) === (name + '=')) {
                    cookieValue = decodeURIComponent(cookie.substring(name.length + 1));
                    break;
                }
            }
        }
        return cookieValue;
    }
    window.getCookie = getCookie;

    async function fetchJSON(url, options = {}) {
        const defaultHeaders = {
            'Accept': 'application/json',
            'X-Requested-With': 'XMLHttpRequest'
        };
        const method = (options.method || 'GET').toUpperCase();
        if (method !== 'GET') {
            const csrfToken = getCookie('csrftoken');
            if (csrfToken) {
                defaultHeaders['X-CSRFToken'] = csrfToken;
            }
        }
        options.headers = { ...defaultHeaders, ...options.headers };

        const response = await fetch(url, options);
        const contentType = response.headers.get('content-type') || '';
        let data = null;
        if (contentType.includes('application/json')) {
            try {
                data = await response.json();
            } catch (e) {
                data = null;
            }
        }

        if (!response.ok) {
            const message = (data && data.message) || `HTTP Error ${response.status}`;
            const err = new Error(message);
            err.status = response.status;
            err.data = data;
            throw err;
        }

        return data || {};
    }
    window.fetchJSON = fetchJSON;

    /* ─────────────────────────────────────────────────────────────────────────────
       2. Core Utilities (Clipboard, Modals, Formatters, Alerts)
       ───────────────────────────────────────────────────────────────────────────── */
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
    window.confirmDelete = confirmDelete;

    function toggleElement(elementId) {
        const element = document.getElementById(elementId);
        if (element) {
            element.style.display = element.style.display === 'none' ? 'block' : 'none';
        }
    }
    window.toggleElement = toggleElement;

    function formatDate(dateString) {
        const date = new Date(dateString);
        return date.toLocaleDateString('en-US', {
            year: 'numeric',
            month: 'short',
            day: 'numeric'
        });
    }
    window.formatDate = formatDate;

    function formatTime(dateString) {
        const date = new Date(dateString);
        return date.toLocaleTimeString('en-US', {
            hour: '2-digit',
            minute: '2-digit'
        });
    }
    window.formatTime = formatTime;

    function copyToClipboard(text) {
        if (navigator.clipboard && navigator.clipboard.writeText) {
            navigator.clipboard.writeText(text).then(() => {
                showToast('Copied!', 'Text copied to clipboard.', 'success');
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
                showToast('Copied!', 'Text copied to clipboard.', 'success');
            } catch (err) {
                console.error('Fallback copy failed:', err);
            }
            document.body.removeChild(textarea);
        }
    }
    window.copyToClipboard = copyToClipboard;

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

    function globalTurboReset() {
        document.body.style.overflow = '';
        document.body.classList.remove('modal-open');
        document.body.classList.remove('messages-layout-active');
        const backdrops = document.querySelectorAll('.modal-backdrop');
        backdrops.forEach(backdrop => backdrop.remove());
    }

    /* ─────────────────────────────────────────────────────────────────────────────
       3. Responsive Sidebar Navigation
       ───────────────────────────────────────────────────────────────────────────── */
    function openMobileSidebar() {
        const sidebar = document.getElementById('sidebar');
        const overlay = document.getElementById('sidebarOverlay');
        if (sidebar && overlay) {
            sidebar.classList.add('mobile-open');
            overlay.classList.add('active');
            document.body.style.overflow = 'hidden';
        }
    }
    window.openMobileSidebar = openMobileSidebar;

    function closeMobileSidebar() {
        const sidebar = document.getElementById('sidebar');
        const overlay = document.getElementById('sidebarOverlay');
        if (sidebar && overlay) {
            sidebar.classList.remove('mobile-open');
            overlay.classList.remove('active');
            document.body.style.overflow = '';
        }
    }
    window.closeMobileSidebar = closeMobileSidebar;

    window.addEventListener('resize', function () {
        if (window.innerWidth > 768) {
            closeMobileSidebar();
        }
    });

    /* ─────────────────────────────────────────────────────────────────────────────
       4. Real-time Notification Engine
       ───────────────────────────────────────────────────────────────────────────── */
    function toggleNotifications(event) {
        if (event) {
            event.preventDefault();
            event.stopPropagation();
        }
        const dropdown = document.getElementById('notificationDropdown');
        if (!dropdown) return;
        const isShowing = dropdown.classList.contains('show');

        if (!isShowing) {
            dropdown.classList.add('show');
            loadRecentNotifications();
        } else {
            dropdown.classList.remove('show');
        }
    }
    window.toggleNotifications = toggleNotifications;

    function loadRecentNotifications() {
        const list = document.getElementById('notificationList');
        if (list) list.innerHTML = '<div class="notification-loading">Loading...</div>';

        fetchJSON('/notifications/recent/')
            .then(data => {
                const badge = document.getElementById('notificationBadge');
                if (badge) {
                    if (data.unread_count > 0) {
                        badge.textContent = data.unread_count > 99 ? '99+' : data.unread_count;
                        badge.style.display = 'flex';
                    } else {
                        badge.style.display = 'none';
                    }
                }

                const unreadNotifications = data.notifications ? data.notifications.filter(n => !n.is_read) : [];
                if (unreadNotifications.length > 0) {
                    list.innerHTML = unreadNotifications.map(n => `
                        <div class="notification-item ${n.is_read ? '' : 'unread'}" onclick="handleNotificationClick(event, '${n.link || '#'}', ${n.id})">
                            <div class="notification-item-content">
                                <h4 class="notification-item-title">${n.title}</h4>
                                <p class="notification-item-message">${n.message}</p>
                                <span class="notification-item-time">${n.created_at}</span>
                            </div>
                            ${n.is_read ? '' : '<span class="unread-dot"></span>'}
                        </div>
                    `).join('');
                } else {
                    list.innerHTML = '<div class="notification-empty" style="display:flex;flex-direction:column;align-items:center;padding:2rem 1rem;"><i data-lucide="bell-off" style="width:32px;height:32px;margin-bottom:1rem;color:var(--text-muted);opacity:0.5;"></i><span style="font-weight:500;">No new notifications</span></div>';
                }

                if (window.lucide && lucide.createIcons) {
                    lucide.createIcons();
                }

                const markAllBtn = document.querySelector('.mark-all-read-btn');
                if (markAllBtn) {
                    if (data.unread_count > 0) {
                        markAllBtn.disabled = false;
                        markAllBtn.classList.remove('disabled');
                    } else {
                        markAllBtn.disabled = true;
                        markAllBtn.classList.add('disabled');
                    }
                }
            })
            .catch(error => {
                console.error('Error loading notifications:', error);
                if (list) list.innerHTML = '<div class="notification-error">Failed to load notifications</div>';
            });
    }
    window.loadRecentNotifications = loadRecentNotifications;

    function handleNotificationClick(event, link, id) {
        if (event) event.stopPropagation();

        fetchJSON(`/notifications/mark-read/${id}/`, { method: 'POST' })
            .catch(err => console.warn('Error marking notification read:', err))
            .finally(() => {
                if (link && link !== '#') {
                    window.location.href = link;
                } else {
                    loadRecentNotifications();
                    updateNotificationCount();
                }
            });
    }
    window.handleNotificationClick = handleNotificationClick;

    function markAllNotificationsRead(event) {
        if (event) event.stopPropagation();
        fetchJSON('/notifications/mark-all-read/', { method: 'POST' })
            .then(data => {
                if (data.status === 'success') {
                    loadRecentNotifications();
                    updateNotificationCount();
                }
            })
            .catch(error => console.error('Error marking all as read:', error));
    }
    window.markAllNotificationsRead = markAllNotificationsRead;

    function updateNotificationCount(count = null) {
        const badge = document.getElementById('notificationBadge');
        if (!badge) return;

        if (count !== null) {
            if (count > 0) {
                badge.textContent = count > 99 ? '99+' : count;
                badge.style.display = 'flex';
            } else {
                badge.style.display = 'none';
            }
            return;
        }
        fetchJSON('/notifications/unread-count/')
            .then(data => {
                if (data.count > 0) {
                    badge.textContent = data.count > 99 ? '99+' : data.count;
                    badge.style.display = 'flex';
                } else {
                    badge.style.display = 'none';
                }
            })
            .catch(error => console.warn('Error fetching notification count:', error));
    }
    window.updateNotificationCount = updateNotificationCount;

    document.addEventListener('click', function (event) {
        const dropdown = document.getElementById('notificationDropdown');
        const btn = document.getElementById('notificationBtn');
        if (dropdown && !dropdown.contains(event.target) && !btn?.contains(event.target)) {
            dropdown.classList.remove('show');
        }
    });

    document.addEventListener('keydown', function (event) {
        if (event.key === 'Escape') {
            const dropdown = document.getElementById('notificationDropdown');
            if (dropdown && dropdown.classList.contains('show')) {
                dropdown.classList.remove('show');
            }
        }
    });

    function connectNotificationWS() {
        if (window.notificationSocket && 
            (window.notificationSocket.readyState === WebSocket.OPEN || 
             window.notificationSocket.readyState === WebSocket.CONNECTING)) {
            return;
        }

        try {
            const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
            const wsUrl = `${protocol}//${window.location.host}/ws/notifications/`;
            const socket = new WebSocket(wsUrl);
            window.notificationSocket = socket;

            socket.onopen = function () {
                window.notificationReconnectAttempts = 0;
            };

            socket.onmessage = function (e) {
                try {
                    const data = JSON.parse(e.data);

                    if (data.type === 'new_message') {
                        showToast(`Message from ${data.sender}`, data.message, 'info');
                        updateNotificationCount();
                        if (window.location.pathname.includes('/inbox/') || window.location.pathname.includes('/conversation/')) {
                            debouncedPageRefresh();
                        }
                        window.dispatchEvent(new CustomEvent('new_message', { detail: data }));
                    } else if (data.type === 'meeting_started') {
                        showToast(`Class Started!`, `${data.title} is now LIVE.`, 'success');
                        updateNotificationCount();
                        debouncedPageRefresh();
                        window.dispatchEvent(new CustomEvent('meeting_state_change', { detail: data }));
                    } else if (data.type === 'live_status_change') {
                        if (data.status === 'started') {
                            showToast(`Live Lecture!`, `${data.teacher_name} is now live in ${data.camera_name}`, 'success');
                        }
                        if (!window.location.pathname.includes('/meetings/join/') && 
                            !window.location.pathname.includes('/cameras/control-room/') && 
                            !window.location.pathname.includes('/cameras/watch-live/')) {
                            debouncedPageRefresh();
                        }
                        window.dispatchEvent(new CustomEvent('live_status_change', { detail: data }));
                    } else if (data.type === 'classroom_request') {
                        showToast(`New Join Request`, `${data.student_name} wants to join ${data.classroom_title}`, 'info');
                        updateNotificationCount();
                        if (window.location.pathname.includes('/classrooms/') || window.location.pathname.includes('/manage/')) {
                            debouncedPageRefresh();
                        }
                    } else if (data.type === 'classroom_approved') {
                        showToast(`Request Approved!`, `You have been added to ${data.classroom_title}`, 'success');
                        updateNotificationCount();
                        debouncedPageRefresh();
                    } else if (data.type === 'meeting_scheduled') {
                        showToast(`New Meeting`, `A new meeting "${data.title}" has been scheduled.`, 'info');
                        updateNotificationCount();
                        if (window.location.pathname.includes('/dashboard/') || window.location.pathname === '/') {
                            debouncedPageRefresh();
                        }
                    } else if (data.type === 'meeting_cancelled') {
                        showToast(`Meeting Cancelled`, `"${data.title}" has been cancelled.`, 'warning');
                        updateNotificationCount();
                        debouncedPageRefresh();
                    } else if (data.type === 'classroom_denied') {
                        showToast(`Join Request Denied`, `Your request for ${data.classroom_title} was denied.`, 'error');
                        updateNotificationCount();
                        debouncedPageRefresh();
                    } else if (data.type === 'classroom_removed') {
                        showToast(`Removed from Class`, `You were removed from ${data.classroom_title}.`, 'warning');
                        updateNotificationCount();
                        debouncedPageRefresh();
                    } else if (data.type === 'student_joined') {
                        showToast(`Student Joined`, `${data.student_name} joined ${data.classroom_title}`, 'success');
                        updateNotificationCount();
                        if (window.location.pathname.includes('/classrooms/view/')) {
                            debouncedPageRefresh();
                        }
                    }
                } catch (err) {
                    console.error('Error handling notification message:', err);
                }
            };

            let refreshTimeout = null;
            function debouncedPageRefresh() {
                if (window.room && window.room.state === 'connected') return;
                if (window.isStreaming || window.isRecording) return;
                if (refreshTimeout) clearTimeout(refreshTimeout);
                refreshTimeout = setTimeout(() => {
                    if (typeof Turbo !== 'undefined') {
                        Turbo.visit(window.location.href, { action: 'replace' });
                    } else {
                        window.location.reload();
                    }
                }, 500);
            }

            window.notificationReconnectAttempts = window.notificationReconnectAttempts || 0;
            const maxAttempts = 5;

            socket.onclose = function () {
                if (window.notificationReconnectAttempts < maxAttempts) {
                    window.notificationReconnectAttempts++;
                    const delay = Math.min(3000 * window.notificationReconnectAttempts, 15000);
                    window.notificationReconnectTimer = setTimeout(connectNotificationWS, delay);
                }
            };

            socket.onerror = function () {};
        } catch (err) {
            console.warn('Notification socket initialization skipped:', err);
        }
    }
    window.connectNotificationWS = connectNotificationWS;

    function cleanupNotificationSocket() {
        if (window.notificationSocket) {
            if (window.notificationSocket.readyState === WebSocket.OPEN) {
                window.notificationSocket.onclose = null;
                window.notificationSocket.close();
            }
            window.notificationSocket = null;
        }
        if (window.notificationReconnectTimer) {
            clearTimeout(window.notificationReconnectTimer);
            window.notificationReconnectTimer = null;
        }
    }
    window.cleanupNotificationSocket = cleanupNotificationSocket;
    window.addEventListener('beforeunload', cleanupNotificationSocket);

    /* ─────────────────────────────────────────────────────────────────────────────
       5. Modern Toast Notification System
       ───────────────────────────────────────────────────────────────────────────── */
    window._lastToastSignature = window._lastToastSignature || '';
    window._lastToastTime = window._lastToastTime || 0;

    function dismissToast(toast) {
        if (!toast || toast.classList.contains('fade-out')) return;
        toast.classList.add('fade-out');
        setTimeout(() => {
            if (toast && toast.parentNode) toast.remove();
        }, 260);
    }
    window.dismissToast = dismissToast;

    function createToastContainer() {
        let container = document.getElementById('toastContainer');
        if (!container) {
            container = document.createElement('div');
            container.id = 'toastContainer';
            container.className = 'toast-container';
            document.body.appendChild(container);
        }
        return container;
    }
    window.createToastContainer = createToastContainer;

    function showToast(title, message, type = 'info') {
        if (arguments.length === 2 && ['success', 'info', 'warning', 'danger', 'error'].includes(arguments[1])) {
            type = arguments[1];
            message = '';
        } else if (arguments.length === 1) {
            message = '';
            type = 'info';
        }
        if (type === 'error') type = 'danger';

        const sig = `${title}::${message}::${type}`;
        const now = Date.now();
        if (sig === window._lastToastSignature && (now - window._lastToastTime) < 1200) {
            return;
        }
        window._lastToastSignature = sig;
        window._lastToastTime = now;

        const container = document.getElementById('toastContainer') || createToastContainer();

        while (container.children.length >= 3) {
            container.firstElementChild.remove();
        }

        const icons = {
            success: '<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><polyline points="20 6 9 17 4 12"></polyline></svg>',
            danger: '<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"></circle><line x1="15" y1="9" x2="9" y2="15"></line><line x1="9" y1="9" x2="15" y2="15"></line></svg>',
            warning: '<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><path d="m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3Z"></path><line x1="12" y1="9" x2="12" y2="13"></line><line x1="12" y1="17" x2="12.01" y2="17"></line></svg>',
            info: '<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"></circle><line x1="12" y1="16" x2="12" y2="12"></line><line x1="12" y1="8" x2="12.01" y2="8"></line></svg>'
        };

        const toast = document.createElement('div');
        toast.className = `custom-toast ${type}`;
        toast.setAttribute('role', 'status');
        toast.innerHTML = `
            <div class="toast-icon-wrap ${type}">
                ${icons[type] || icons.info}
            </div>
            <div class="toast-content">
                <strong class="toast-title">${title}</strong>
                ${message ? `<p class="toast-desc">${message}</p>` : ''}
            </div>
            <button type="button" class="toast-close" aria-label="Close">
                <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">
                    <line x1="18" y1="6" x2="6" y2="18"></line>
                    <line x1="6" y1="6" x2="18" y2="18"></line>
                </svg>
            </button>
        `;

        const closeBtn = toast.querySelector('.toast-close');
        if (closeBtn) {
            closeBtn.onclick = function(e) {
                e.stopPropagation();
                dismissToast(toast);
            };
        }

        container.appendChild(toast);

        const timer = setTimeout(() => {
            dismissToast(toast);
        }, 3200);

        toast.onmouseenter = () => clearTimeout(timer);
        toast.onmouseleave = () => setTimeout(() => dismissToast(toast), 1500);
    }
    window.showToast = showToast;

    /* ─────────────────────────────────────────────────────────────────────────────
       6. Theme Toggle Logic
       ───────────────────────────────────────────────────────────────────────────── */
    function toggleTheme() {
        const isDark = document.body.classList.toggle('dark-mode');
        if (isDark) {
            document.documentElement.classList.add('dark-mode');
        } else {
            document.documentElement.classList.remove('dark-mode');
        }
        localStorage.setItem('theme', isDark ? 'dark' : 'light');
        updateThemeIcons(isDark);
    }
    window.toggleTheme = toggleTheme;

    function updateThemeIcons(isDark) {
        const sunIcon = document.getElementById('sunIcon');
        const moonIcon = document.getElementById('moonIcon');
        if (!sunIcon || !moonIcon) return;
        if (isDark) {
            sunIcon.style.display = 'block';
            moonIcon.style.display = 'none';
        } else {
            sunIcon.style.display = 'none';
            moonIcon.style.display = 'block';
        }
    }
    window.updateThemeIcons = updateThemeIcons;

    /* ─────────────────────────────────────────────────────────────────────────────
       7. App Initialization
       ───────────────────────────────────────────────────────────────────────────── */
    function initializeApp() {
        const savedTheme = localStorage.getItem('theme');
        const isDark = savedTheme === 'dark';
        if (isDark) {
            document.body.classList.add('dark-mode');
            document.documentElement.classList.add('dark-mode');
        } else {
            document.body.classList.remove('dark-mode');
            document.documentElement.classList.remove('dark-mode');
        }
        updateThemeIcons(isDark);

        updateNotificationCount();
        connectNotificationWS();
        initAlertDismissal();
    }
    window.initializeApp = initializeApp;

    document.addEventListener('DOMContentLoaded', initializeApp);
    document.addEventListener('turbo:load', initializeApp);
    document.addEventListener('turbo:before-visit', globalTurboReset);
    document.addEventListener('turbo:before-cache', globalTurboReset);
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

    window.EdumiCore = {
        getCookie,
        fetchJSON,
        openMobileSidebar,
        closeMobileSidebar,
        confirmDelete,
        copyToClipboard,
        showToast,
        toggleTheme,
        initializeApp
    };

})(window, document);
