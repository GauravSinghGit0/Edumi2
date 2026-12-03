/**
 * static/js/core/telemetry.js
 * Edumi Enterprise Telemetry & Clickstream Tracker
 * Inspired by Google Analytics, Meta Pixel, and Instagram client event pipelines.
 * Non-blocking, privacy-conscious, batched event streaming.
 */
(function(window, document) {
    'use strict';

    if (window.EdumiTelemetry) {
        return;
    }

    const TELEMETRY_ENDPOINT = '/api/telemetry/events/';
    const BATCH_INTERVAL_MS = 5000;
    const MAX_QUEUE_SIZE = 10;

    function generateUUID() {
        if (typeof crypto !== 'undefined' && crypto.randomUUID) {
            return crypto.randomUUID();
        }
        return 'xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx'.replace(/[xy]/g, function(c) {
            const r = Math.random() * 16 | 0;
            const v = c === 'x' ? r : (r & 0x3 | 0x8);
            return v.toString(16);
        });
    }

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

    function getElementCssPath(el) {
        if (!(el instanceof Element)) return '';
        const path = [];
        let current = el;
        while (current && current.nodeType === Node.ELEMENT_NODE) {
            let selector = current.nodeName.toLowerCase();
            if (current.id) {
                selector += `#${current.id}`;
                path.unshift(selector);
                break;
            } else {
                let sibling = current;
                let nth = 1;
                while (sibling.previousElementSibling) {
                    sibling = sibling.previousElementSibling;
                    if (sibling.nodeName.toLowerCase() === selector) nth++;
                }
                if (nth > 1) selector += `:nth-of-type(${nth})`;
            }
            path.unshift(selector);
            current = current.parentNode;
            if (path.length >= 4) break;
        }
        return path.join(' > ');
    }

    class TelemetryClient {
        constructor() {
            this.queue = [];
            this.timer = null;
            this.sessionId = this.getOrCreateSessionId();
            this.anonId = this.getOrCreateAnonId();
            this.pageEnteredAt = Date.now();
            this.isFlushing = false;
            this.init();
        }

        getOrCreateSessionId() {
            let sid = sessionStorage.getItem('edumi_sid');
            if (!sid) {
                sid = generateUUID();
                sessionStorage.setItem('edumi_sid', sid);
            }
            return sid;
        }

        getOrCreateAnonId() {
            let aid = localStorage.getItem('edumi_aid');
            if (!aid) {
                aid = generateUUID();
                localStorage.setItem('edumi_aid', aid);
            }
            return aid;
        }

        init() {
            this.trackPageView();
            this.bindEvents();
            this.startBatchTimer();
        }

        startBatchTimer() {
            if (this.timer) clearInterval(this.timer);
            this.timer = setInterval(() => {
                if (this.queue.length > 0) {
                    this.flush();
                }
            }, BATCH_INTERVAL_MS);
        }

        trackPageView() {
            this.pageEnteredAt = Date.now();
            this.track('page_view', {
                url: window.location.href,
                pathname: window.location.pathname,
                referrer: document.referrer || '',
                title: document.title,
                screen_width: window.innerWidth,
                screen_height: window.innerHeight,
            });
        }

        track(eventType, payload = {}) {
            const eventObj = {
                event_type: eventType,
                timestamp: new Date().toISOString(),
                session_id: this.sessionId,
                anon_id: this.anonId,
                url: window.location.href,
                payload: payload
            };

            this.queue.push(eventObj);

            if (this.queue.length >= MAX_QUEUE_SIZE) {
                this.flush();
            }
        }

        flush(useBeacon = false) {
            if (this.queue.length === 0 || this.isFlushing) return;

            const batch = this.queue.splice(0, MAX_QUEUE_SIZE);
            const dataStr = JSON.stringify({ events: batch });

            if (useBeacon && navigator.sendBeacon) {
                const blob = new Blob([dataStr], { type: 'application/json' });
                const success = navigator.sendBeacon(TELEMETRY_ENDPOINT, blob);
                if (!success) {
                    this.queue.unshift(...batch);
                }
                return;
            }

            this.isFlushing = true;
            const csrfToken = getCookie('csrftoken');

            fetch(TELEMETRY_ENDPOINT, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': csrfToken || '',
                    'X-Requested-With': 'XMLHttpRequest'
                },
                body: dataStr,
                keepalive: true
            })
            .then(res => {
                if (!res.ok) {
                    this.queue.unshift(...batch);
                }
            })
            .catch(() => {
                this.queue.unshift(...batch);
            })
            .finally(() => {
                this.isFlushing = false;
            });
        }

        bindEvents() {
            document.addEventListener('click', (e) => {
                const target = e.target.closest('a, button, [data-track], input[type="submit"]');
                if (!target) return;

                const tag = target.tagName.toLowerCase();
                const text = (target.innerText || target.value || target.getAttribute('aria-label') || '').trim().substring(0, 80);
                const href = target.getAttribute('href') || '';
                const trackingKey = target.getAttribute('data-track') || '';

                this.track('click', {
                    tag: tag,
                    text: text,
                    href: href,
                    css_path: getElementCssPath(target),
                    track_key: trackingKey
                });
            }, { passive: true });

            document.addEventListener('turbo:load', () => {
                this.trackPageView();
            });

            window.addEventListener('beforeunload', () => {
                const duration = Math.round((Date.now() - this.pageEnteredAt) / 1000);
                this.track('page_leave', { duration_seconds: duration });
                this.flush(true);
            });

            document.addEventListener('visibilitychange', () => {
                if (document.visibilityState === 'hidden') {
                    this.flush(true);
                }
            });
        }
    }

    window.EdumiTelemetry = new TelemetryClient();

})(window, document);
