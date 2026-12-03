/**
 * ==============================================================================
 * EduMi Admin Bundle (admin.bundle.js)
 * ==============================================================================
 * EXCLUSIVE ADMIN-ONLY BUNDLE.
 * Strictly delivered to browser sessions with Admin / Superuser permissions.
 * Modules included:
 *   1. Admin Security Guard & Execution Isolation
 *   2. Admin Layout Controls (Modals, Slide-over Drawers, Body Locks)
 *   3. Command Palette Engine (Ctrl+K, Category Tabs, Debounced Multi-Domain Search)
 *   4. User Directory & Faculty Management Batch Moderation
 * ==============================================================================
 */

(function(window, document) {
    'use strict';

    // 1. Strict Security Boundary Guard
    if (window.EdumiContext && window.EdumiContext.userRole && window.EdumiContext.userRole !== 'admin') {
        console.warn('[Edumi Security] Unauthorized attempt to load Admin bundle blocked.');
        return;
    }

    if (window._edumiAdminBundleLoaded) return;
    window._edumiAdminBundleLoaded = true;

    window.EdumiAdmin = window.EdumiAdmin || {};

    /* ─────────────────────────────────────────────────────────────────────────────
       2. Admin Layout Controllers (Modals & Drawers)
       ───────────────────────────────────────────────────────────────────────────── */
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

    /* ─────────────────────────────────────────────────────────────────────────────
       3. Command Palette Controller (Ctrl+K / Cmd+K)
       ───────────────────────────────────────────────────────────────────────────── */
    let currentResults = [];
    let selectedIndex = 0;
    let activeFilter = 'all';
    let debounceTimer = null;

    function escapeHtml(str) {
        if (!str) return '';
        return String(str)
            .replace(/&/g, '&amp;')
            .replace(/</g, '&lt;')
            .replace(/>/g, '&gt;')
            .replace(/"/g, '&quot;');
    }

    window.openCommandPalette = function() {
        const overlay = document.getElementById('commandPaletteOverlay');
        const input = document.getElementById('cmdPaletteInput');
        if (!overlay || !input) return;

        overlay.style.display = 'flex';
        void overlay.offsetWidth;
        overlay.classList.add('active');
        document.body.style.overflow = 'hidden';
        input.value = '';
        input.focus();
        fetchCommandPaletteResults('');
    };

    window.closeCommandPalette = function() {
        const overlay = document.getElementById('commandPaletteOverlay');
        if (!overlay) return;

        overlay.classList.remove('active');
        setTimeout(() => {
            overlay.style.display = 'none';
            document.body.style.overflow = '';
        }, 180);
    };

    window.toggleCommandPalette = function() {
        const overlay = document.getElementById('commandPaletteOverlay');
        if (overlay && overlay.classList.contains('active')) {
            window.closeCommandPalette();
        } else {
            window.openCommandPalette();
        }
    };

    window.filterCmdPalette = function(category, btn) {
        activeFilter = category;
        document.querySelectorAll('.cmd-filter-pill').forEach(p => p.classList.remove('active'));
        if (btn) btn.classList.add('active');
        renderCommandPaletteResults();
    };

    function fetchCommandPaletteResults(query) {
        const loading = document.getElementById('cmdPaletteLoading');
        const empty = document.getElementById('cmdPaletteEmpty');

        if (loading) loading.style.display = 'flex';
        if (empty) empty.style.display = 'none';

        fetch(`/admin/api/command-palette/?q=${encodeURIComponent(query)}`, {
            headers: {
                'Accept': 'application/json',
                'X-Requested-With': 'XMLHttpRequest'
            }
        })
            .then(res => res.json())
            .then(data => {
                if (loading) loading.style.display = 'none';
                if (data.status === 'success' || Array.isArray(data.results)) {
                    currentResults = data.results || [];
                    renderCommandPaletteResults();
                }
            })
            .catch(err => {
                if (loading) loading.style.display = 'none';
                console.warn('Command Palette search failed:', err);
            });
    }

    function setSelectedIndex(index) {
        const items = document.querySelectorAll('.cmd-item');
        if (!items.length) return;

        if (index < 0) index = items.length - 1;
        if (index >= items.length) index = 0;

        items.forEach(el => el.classList.remove('selected'));
        selectedIndex = index;

        const current = items[selectedIndex];
        if (current) {
            current.classList.add('selected');
            current.scrollIntoView({ block: 'nearest', behavior: 'smooth' });
        }
    }

    function renderCommandPaletteResults() {
        const list = document.getElementById('cmdPaletteList');
        const empty = document.getElementById('cmdPaletteEmpty');
        if (!list) return;

        const filtered = activeFilter === 'all'
            ? currentResults
            : currentResults.filter(item => item.category === activeFilter || item.type === activeFilter);

        list.innerHTML = '';
        selectedIndex = 0;

        if (filtered.length === 0) {
            if (empty) empty.style.display = 'flex';
            return;
        }
        if (empty) empty.style.display = 'none';

        const groups = {};
        filtered.forEach(item => {
            const cat = item.category || item.type || 'Results';
            if (!groups[cat]) groups[cat] = [];
            groups[cat].push(item);
        });

        let flatIndex = 0;
        for (const [catName, items] of Object.entries(groups)) {
            const catHeader = document.createElement('div');
            catHeader.className = 'cmd-category-title';
            catHeader.textContent = catName;
            list.appendChild(catHeader);

            items.forEach(item => {
                const el = document.createElement('a');
                el.href = item.url;
                el.className = 'cmd-item' + (flatIndex === 0 ? ' selected' : '');
                el.setAttribute('data-index', flatIndex);
                el.setAttribute('role', 'option');
                el.id = `cmd-item-${flatIndex}`;

                el.innerHTML = `
                    <div class="cmd-item-icon-box">
                        <i data-lucide="${item.icon || 'arrow-right'}"></i>
                    </div>
                    <div class="cmd-item-content">
                        <div class="cmd-item-title">${escapeHtml(item.title)}</div>
                        <div class="cmd-item-subtitle">${escapeHtml(item.subtitle || '')}</div>
                    </div>
                    <span class="cmd-item-badge">${escapeHtml(item.badge || item.category || '')}</span>
                `;

                el.addEventListener('mouseenter', function() {
                    setSelectedIndex(parseInt(this.getAttribute('data-index'), 10));
                });

                el.addEventListener('click', function() {
                    window.closeCommandPalette();
                });

                list.appendChild(el);
                flatIndex++;
            });
        }

        if (window.lucide && lucide.createIcons) {
            lucide.createIcons();
        }
    }

    // Keyboard navigation (Ctrl+K / Cmd+K)
    document.addEventListener('keydown', function(e) {
        if ((e.ctrlKey || e.metaKey) && (e.key === 'k' || e.key === 'K')) {
            e.preventDefault();
            window.toggleCommandPalette();
            return;
        }

        const overlay = document.getElementById('commandPaletteOverlay');
        if (!overlay || !overlay.classList.contains('active')) return;

        if (e.key === 'Escape') {
            e.preventDefault();
            window.closeCommandPalette();
            return;
        }

        if (e.key === 'ArrowDown') {
            e.preventDefault();
            setSelectedIndex(selectedIndex + 1);
            return;
        }

        if (e.key === 'ArrowUp') {
            e.preventDefault();
            setSelectedIndex(selectedIndex - 1);
            return;
        }

        if (e.key === 'Enter') {
            const items = document.querySelectorAll('.cmd-item');
            if (items[selectedIndex]) {
                e.preventDefault();
                items[selectedIndex].click();
                window.location.href = items[selectedIndex].href;
            }
        }
    });

    // Input debounce search
    document.addEventListener('input', function(e) {
        if (e.target && e.target.id === 'cmdPaletteInput') {
            clearTimeout(debounceTimer);
            debounceTimer = setTimeout(() => {
                fetchCommandPaletteResults(e.target.value.trim());
            }, 160);
        }
    });

    window.EdumiAdmin.CommandPalette = {
        open: window.openCommandPalette,
        close: window.closeCommandPalette,
        toggle: window.toggleCommandPalette
    };

})(window, document);
