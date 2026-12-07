/**
 * PyDataUI Mobile Bridge (v1.1.0)
 * Native Offline Parity, In-Process JNI Bridge & Micro-Latency Interactions.
 */
(function () {
    'use strict';

    // 1. Capacitor JNI Bridge Registration
    var hasCapacitor = typeof window !== 'undefined' && window.Capacitor && window.Capacitor.Plugins;
    window.PyDataUIBridge = {
        isAvailable: function () {
            return !!(hasCapacitor && window.Capacitor.Plugins.PyDataUIBridge);
        },
        dispatch: async function (method, path, headers, body) {
            if (!this.isAvailable()) {
                throw new Error("PyDataUIBridge is only available in native Android/iOS mobile shells.");
            }
            return await window.Capacitor.Plugins.PyDataUIBridge.dispatch({
                method: method || 'GET',
                path: path || '/',
                headers: headers || {},
                body: typeof body === 'object' ? JSON.stringify(body) : (body || '')
            });
        }
    };

    if (window.PyDataUIBridge.isAvailable()) {
        console.log("⚡ [PyDataUI] In-Process JNI Bridge detected (Zero-Socket / Direct Memory Mode)");
    }

    function ready(fn) {
        if (document.readyState === 'loading') {
            document.addEventListener('DOMContentLoaded', fn);
        } else {
            fn();
        }
    }

    ready(function () {
        window.__pduActiveTab = window.__pduActiveTab || 'dashboard';

        // 2. Generic Instant client-side tab switcher (works 100% offline with zero latency).
        window.switchTabMobile = function (tabId) {
            window.__pduActiveTab = tabId;
            try { localStorage.setItem('pdu_active_tab', tabId); } catch (e) {}

            var panels = document.querySelectorAll('.tab-panel');
            for (var i = 0; i < panels.length; i++) {
                panels[i].classList.add('hidden');
                panels[i].classList.remove('block');
            }

            var target = document.getElementById('tab-' + tabId);
            if (target) {
                target.classList.remove('hidden');
                target.classList.add('block');
            }

            // Update tab button highlights if tab buttons exist
            var buttons = document.querySelectorAll('[id^="btn-tab-"]');
            for (var j = 0; j < buttons.length; j++) {
                var btn = buttons[j];
                var t = btn.id.replace('btn-tab-', '');
                var dot = document.getElementById('dot-tab-' + t);
                if (t === tabId) {
                    btn.classList.add('text-primary', 'font-bold');
                    btn.classList.remove('text-muted-foreground');
                    if (dot) dot.classList.add('bg-primary');
                } else {
                    btn.classList.remove('text-primary', 'font-bold');
                    btn.classList.add('text-muted-foreground');
                    if (dot) dot.classList.remove('bg-primary');
                }
            }
        };

        // Restore selected tab from local storage on load.
        try {
            var savedTab = localStorage.getItem('pdu_active_tab');
            if (savedTab) window.switchTabMobile(savedTab);
        } catch (e) {}

        // 3. Strip redundant blanket includes to guarantee minimal action payloads.
        function stripRedundantIncludes() {
            var els = document.querySelectorAll('[hx-include="#pdu-root"]');
            for (var i = 0; i < els.length; i++) {
                var el = els[i];
                var post = el.getAttribute('hx-post') || '';
                // Keep include on specific complex forms if designated, otherwise strip
                if (el.hasAttribute('data-preserve-include')) continue;
                el.removeAttribute('hx-include');
            }
        }
        window.stripPduIncludes = stripRedundantIncludes;
        stripRedundantIncludes();

        // 4. Per-action latency telemetry.
        document.body.addEventListener('htmx:beforeRequest', function () {
            window.__pduActionT0 = performance.now();
        });
        document.body.addEventListener('htmx:afterSettle', function () {
            if (window.__pduActionT0) {
                console.log('⚡ [PyDataUI] Action round-trip: ' + Math.round(performance.now() - window.__pduActionT0) + 'ms');
                window.__pduActionT0 = 0;
            }
            stripRedundantIncludes();
        });

        // 5. Retain active tab and UI state across any SSR swaps.
        document.body.addEventListener('htmx:afterSwap', function () {
            if (window.__pduActiveTab) window.switchTabMobile(window.__pduActiveTab);
            stripRedundantIncludes();
        });

        // 6. Graceful offline error handling (toast notification instead of blank screen).
        document.body.addEventListener('htmx:responseError', function (evt) {
            console.warn('[PyDataUI] Action returned response error:', evt.detail);
        });
        document.body.addEventListener('htmx:sendError', function (evt) {
            console.warn('[PyDataUI] Network send error (offline):', evt.detail);
            showOfflineToast();
        });

        function showOfflineToast() {
            var toast = document.getElementById('pdu-offline-toast');
            if (!toast) {
                toast = document.createElement('div');
                toast.id = 'pdu-offline-toast';
                toast.className = 'fixed bottom-20 left-1/2 -translate-x-1/2 px-4 py-2 bg-zinc-900 border border-zinc-700 text-zinc-200 text-xs rounded-full shadow-lg z-50 transition-opacity duration-300';
                toast.innerText = '⚡ Offline Mode — Local Cache Active';
                document.body.appendChild(toast);
            }
            toast.style.opacity = '1';
            setTimeout(function () {
                toast.style.opacity = '0';
            }, 3000);
        }

        // 6.5 Declarative client bindings: toggles, modals, tabs, and offline drafts.
        function pduStorage(fn) {
            try { return fn(); } catch (e) { return null; }
        }

        function pduElement(target) {
            if (!target) return null;
            var id = String(target);
            if (id.charAt(0) === '#' || id.charAt(0) === '.') {
                try { return document.querySelector(id); } catch (e) { return null; }
            }
            return document.getElementById(id);
        }

        function pduShowModal(modal) {
            if (!modal) return;
            modal.classList.remove('hidden');
            modal.style.display = modal.classList.contains('pdu-modal-wrapper') ? 'flex' : 'block';
            modal.setAttribute('aria-hidden', 'false');
            modal.setAttribute('data-pdu-open', 'true');
        }

        function pduHideModal(modal) {
            if (!modal) return;
            modal.classList.add('hidden');
            modal.style.display = 'none';
            modal.setAttribute('aria-hidden', 'true');
            modal.removeAttribute('data-pdu-open');
        }

        function activatePduTab(group, tab) {
            if (!group || !tab) return;
            var targetId = tab.getAttribute('data-pdu-tab');
            var panel = pduElement(targetId);
            var variant = group.getAttribute('data-pdu-tab-variant') || 'line';
            var panels = group.querySelectorAll('[data-pdu-panel]');
            for (var i = 0; i < panels.length; i++) {
                panels[i].classList.add('hidden', 'pdu-tab-content-hidden');
                panels[i].classList.remove('pdu-tab-content-active');
                panels[i].setAttribute('aria-hidden', 'true');
                panels[i].style.display = '';
            }
            if (panel) {
                panel.classList.remove('hidden', 'pdu-tab-content-hidden');
                panel.classList.add('pdu-tab-content-active');
                panel.setAttribute('aria-hidden', 'false');
                panel.style.display = '';
            }
            var tabs = group.querySelectorAll('[data-pdu-tab]');
            for (var j = 0; j < tabs.length; j++) {
                var isAct = (tabs[j] === tab);
                tabs[j].setAttribute('aria-selected', isAct ? 'true' : 'false');
                tabs[j].classList.toggle('pdu-tab-active', isAct);
                tabs[j].classList.toggle('font-semibold', isAct);
                if (variant === 'pill') {
                    tabs[j].classList.toggle('bg-background', isAct);
                    tabs[j].classList.toggle('text-primary', isAct);
                    tabs[j].classList.toggle('shadow-xs', isAct);
                    tabs[j].classList.toggle('text-muted-foreground', !isAct);
                } else {
                    tabs[j].classList.toggle('border-primary', isAct);
                    tabs[j].classList.toggle('text-primary', isAct);
                    tabs[j].classList.toggle('border-transparent', !isAct);
                    tabs[j].classList.toggle('text-muted-foreground', !isAct);
                }
            }
            var persistKey = group.getAttribute('data-pdu-tab-key');
            if (persistKey && targetId) {
                var storeKey = persistKey.indexOf('pdu-active-tab-') === 0 ? persistKey : ('pdu-active-tab-' + persistKey);
                pduStorage(function () { localStorage.setItem(storeKey, targetId); });
            }
        }

        function restoreDeclarativeTabs(root) {
            var scope = root || document;
            var groups = scope.querySelectorAll('[data-pdu-tabs][data-pdu-tab-key]');
            for (var i = 0; i < groups.length; i++) {
                var key = groups[i].getAttribute('data-pdu-tab-key');
                var storeKey = key.indexOf('pdu-active-tab-') === 0 ? key : ('pdu-active-tab-' + key);
                var saved = pduStorage(function () { return localStorage.getItem(storeKey); });
                if (saved) {
                    var btn = groups[i].querySelector('[data-pdu-tab="' + saved + '"]');
                    if (btn) activatePduTab(groups[i], btn);
                }
            }
        }

        function initDeclarativeBindings() {
            restoreDeclarativeTabs(document);
            document.addEventListener('click', function (e) {
                var toggle = e.target.closest('[data-pdu-toggle]');
                if (toggle) {
                    e.preventDefault();
                    var target = pduElement(toggle.getAttribute('data-pdu-toggle'));
                    if (target) {
                        var hidden = target.classList.toggle('hidden');
                        toggle.setAttribute('aria-expanded', hidden ? 'false' : 'true');
                    }
                    return;
                }

                var opener = e.target.closest('[data-pdu-modal]');
                if (opener) {
                    e.preventDefault();
                    pduShowModal(pduElement(opener.getAttribute('data-pdu-modal')));
                    return;
                }

                var closer = e.target.closest('[data-pdu-modal-close]');
                if (closer) {
                    e.preventDefault();
                    var closeId = closer.getAttribute('data-pdu-modal-close');
                    pduHideModal(closeId ? pduElement(closeId) : closer.closest('[data-pdu-modal-panel], [role="dialog"]'));
                    return;
                }

                var tab = e.target.closest('[data-pdu-tab]');
                if (tab) {
                    if (!tab.hasAttribute('hx-post') && !tab.hasAttribute('hx-get')) {
                        e.preventDefault();
                    }
                    var group = tab.closest('[data-pdu-tabs]') || document;
                    activatePduTab(group, tab);
                }
            });
        }

        function pduDraftFields(root) {
            var fields = [];
            var scopes = root.querySelectorAll('[data-pdu-draft-scope]');
            for (var i = 0; i < scopes.length; i++) {
                var scope = scopes[i];
                var sk = scope.getAttribute('data-pdu-draft-scope');
                var inputs = scope.querySelectorAll('input[name], select[name], textarea[name]');
                for (var j = 0; j < inputs.length; j++) {
                    fields.push([inputs[j], 'pdu:draft:' + sk + ':' + inputs[j].name]);
                }
            }
            var standalone = root.querySelectorAll('[data-pdu-draft]');
            for (var k = 0; k < standalone.length; k++) {
                fields.push([standalone[k], 'pdu:draft:' + standalone[k].getAttribute('data-pdu-draft')]);
            }
            return fields;
        }

        function pduDraftable(field) {
            var tag = (field.tagName || '').toLowerCase();
            if (tag !== 'input' && tag !== 'select' && tag !== 'textarea') return false;
            if (tag === 'input') {
                var type = (field.type || 'text').toLowerCase();
                if (type === 'file' || type === 'password' || type === 'hidden' || type === 'submit' || type === 'button') return false;
            }
            return true;
        }

        function restoreDrafts(root) {
            var fields = pduDraftFields(root || document);
            for (var i = 0; i < fields.length; i++) {
                var field = fields[i][0], key = fields[i][1];
                if (!pduDraftable(field)) continue;
                var saved = pduStorage(function () { return sessionStorage.getItem(key); });
                if (saved === null || saved === undefined) continue;
                if (field.type === 'checkbox') {
                    field.checked = saved === '1';
                } else if (field.type === 'radio') {
                    var radios = document.getElementsByName(field.name);
                    for (var r = 0; r < radios.length; r++) {
                        radios[r].checked = radios[r].value === saved;
                    }
                } else if (!field.value) {
                    field.value = saved;
                }
            }
        }

        function saveDraftFor(field) {
            if (!field || !pduDraftable(field)) return;
            var form = field.closest('[data-pdu-draft-scope]');
            var key = null;
            if (form) {
                key = 'pdu:draft:' + form.getAttribute('data-pdu-draft-scope') + ':' + field.name;
            } else if (field.hasAttribute('data-pdu-draft')) {
                key = 'pdu:draft:' + field.getAttribute('data-pdu-draft');
            }
            if (!key || !field.name && !field.hasAttribute('data-pdu-draft')) return;
            var value = field.type === 'checkbox' ? (field.checked ? '1' : '0') : field.value;
            if (field.type === 'radio') {
                if (!field.checked) return;
                value = field.value;
            }
            pduStorage(function () { sessionStorage.setItem(key, value); });
        }

        function clearDrafts(container) {
            var fields = pduDraftFields(container || document);
            for (var i = 0; i < fields.length; i++) {
                (function (key) {
                    pduStorage(function () { sessionStorage.removeItem(key); });
                })(fields[i][1]);
            }
        }

        function initDraftPersistence() {
            restoreDrafts(document);
            document.addEventListener('input', function (e) { saveDraftFor(e.target); });
            document.addEventListener('change', function (e) { saveDraftFor(e.target); });
            document.body.addEventListener('htmx:afterSettle', function () { restoreDrafts(document); });
            document.body.addEventListener('htmx:afterRequest', function (evt) {
                var detail = evt.detail || {};
                if (!detail.successful) return;
                var elt = detail.elt;
                var scope = elt && elt.closest ? elt.closest('[data-pdu-draft-scope]') : null;
                if (scope) clearDrafts(scope);
            });
        }

        // 6.6 Background task progress (Server-Sent Events).
        function initTaskStreams(root) {
            if (!window.EventSource) return;
            var nodes = (root || document).querySelectorAll('[data-pdu-task-stream]');
            for (var i = 0; i < nodes.length; i++) {
                (function (node) {
                    if (node.__pduTaskStream) return;
                    var taskId = node.getAttribute('data-pdu-task-stream');
                    if (!taskId) return;
                    node.__pduTaskStream = true;
                    var source = new EventSource('/_pdu/tasks/' + encodeURIComponent(taskId) + '/stream');
                    node.__pduEventSource = source;
                    source.onmessage = function (evt) {
                        var data;
                        try { data = JSON.parse(evt.data); } catch (e) { return; }
                        if (data.status === 'missing') { source.close(); return; }
                        var pct = Math.max(0, Math.min(100, Number(data.progress) || 0));
                        var bar = node.querySelector('[data-pdu-task-progress]');
                        var percent = node.querySelector('[data-pdu-task-percent]');
                        var message = node.querySelector('[data-pdu-task-message]');
                        var label = node.getAttribute('data-pdu-task-label') || 'Task';
                        if (bar) bar.style.width = pct + '%';
                        if (percent) percent.innerText = Math.round(pct) + '%';
                        if (message) {
                            if (data.status === 'error') {
                                message.innerText = data.error || label;
                                node.classList.add('text-destructive');
                            } else if (data.status === 'done') {
                                message.innerText = (data.message || label) + ' — complete';
                            } else if (data.status === 'cancelled') {
                                message.innerText = (data.message || label) + ' — cancelled';
                            } else if (data.message) {
                                message.innerText = data.message;
                            }
                        }
                        node.setAttribute('data-pdu-task-status', data.status || 'running');
                        if (data.status === 'done' || data.status === 'error' || data.status === 'cancelled' || data.status === 'timeout') {
                            source.close();
                        }
                    };
                })(nodes[i]);
            }
        }

        // 6.7 Virtual tables (server-sliced for 1M+ row datasets).
        function pduVtableFetch(wrap) {
            if (!wrap) return;
            var id = wrap.getAttribute('data-pdu-vtable');
            var offset = parseInt(wrap.getAttribute('data-offset') || '0', 10) || 0;
            var limit = parseInt(wrap.getAttribute('data-page-size') || '50', 10) || 50;
            var sortBy = wrap.getAttribute('data-sort-by') || '';
            var sortDir = wrap.getAttribute('data-sort-dir') || 'asc';
            var q = wrap.getAttribute('data-q') || '';
            var params = new URLSearchParams({ offset: offset, limit: limit, sort_dir: sortDir });
            if (sortBy) params.set('sort_by', sortBy);
            if (q) params.set('q', q);
            fetch('/_pdu/vtable/' + encodeURIComponent(id) + '?' + params.toString(), {
                headers: { 'Accept': 'application/json' }
            })
                .then(function (r) { return r.json(); })
                .then(function (data) {
                    var body = wrap.querySelector('[data-pdu-vtable-body]');
                    if (!body) return;
                    var cols = data.columns || [];
                    var rows = data.rows || [];
                    while (body.firstChild) body.removeChild(body.firstChild);
                    if (!rows.length) {
                        var tr = document.createElement('tr');
                        var td = document.createElement('td');
                        td.colSpan = Math.max(1, cols.length);
                        td.className = 'px-4 py-6 text-center text-muted-foreground';
                        td.textContent = 'No rows';
                        tr.appendChild(td);
                        body.appendChild(tr);
                    } else {
                        for (var i = 0; i < rows.length; i++) {
                            var row = document.createElement('tr');
                            row.className = 'border-b border-border/60 hover:bg-muted/40';
                            for (var j = 0; j < rows[i].length; j++) {
                                var cell = document.createElement('td');
                                cell.className = 'px-4 py-2 align-middle whitespace-nowrap';
                                var v = rows[i][j];
                                cell.textContent = (v === null || v === undefined) ? '' : String(v);
                                row.appendChild(cell);
                            }
                            body.appendChild(row);
                        }
                    }
                    var total = Number(data.total) || 0;
                    wrap.setAttribute('data-total', String(total));
                    wrap.setAttribute('data-offset', String(offset));
                    var info = wrap.querySelector('[data-pdu-vtable-info]');
                    if (info) {
                        var start = total ? offset + 1 : 0;
                        var end = Math.min(offset + rows.length, total);
                        info.textContent = 'Showing ' + start + '-' + end + ' of ' + total;
                    }
                    var prev = wrap.querySelector('[data-pdu-vtable-prev]');
                    var next = wrap.querySelector('[data-pdu-vtable-next]');
                    if (prev) prev.disabled = offset <= 0;
                    if (next) next.disabled = offset + limit >= total;
                })
                .catch(function (err) {
                    console.warn('[PyDataUI] Virtual table fetch failed:', err);
                });
        }

        function initVirtualTables() {
            if (document.__pduVtableInit) return;
            document.__pduVtableInit = true;
            var timers = {};
            document.addEventListener('click', function (e) {
                var prev = e.target.closest('[data-pdu-vtable-prev]');
                var next = e.target.closest('[data-pdu-vtable-next]');
                var sort = e.target.closest('[data-pdu-vtable-sort]');
                if (!prev && !next && !sort) return;
                var wrap = e.target.closest('[data-pdu-vtable]');
                if (!wrap) return;
                var pageSize = parseInt(wrap.getAttribute('data-page-size') || '50', 10) || 50;
                var offset = parseInt(wrap.getAttribute('data-offset') || '0', 10) || 0;
                if (prev) {
                    wrap.setAttribute('data-offset', String(Math.max(0, offset - pageSize)));
                } else if (next) {
                    wrap.setAttribute('data-offset', String(offset + pageSize));
                } else if (sort) {
                    var col = sort.getAttribute('data-pdu-vtable-sort');
                    var current = wrap.getAttribute('data-sort-by') || '';
                    var dir = (current === col && (wrap.getAttribute('data-sort-dir') || 'asc') === 'asc') ? 'desc' : 'asc';
                    wrap.setAttribute('data-sort-by', col);
                    wrap.setAttribute('data-sort-dir', dir);
                    wrap.setAttribute('data-offset', '0');
                    var arrows = wrap.querySelectorAll('[data-pdu-vtable-arrow]');
                    for (var a = 0; a < arrows.length; a++) arrows[a].textContent = '';
                    var arrow = sort.querySelector('[data-pdu-vtable-arrow]');
                    if (arrow) arrow.textContent = dir === 'asc' ? '▲' : '▼';
                }
                e.preventDefault();
                pduVtableFetch(wrap);
            });
            document.addEventListener('input', function (e) {
                var input = e.target.closest('[data-pdu-vtable-q]');
                if (!input) return;
                var wrap = input.closest('[data-pdu-vtable]');
                if (!wrap) return;
                var id = wrap.getAttribute('data-pdu-vtable');
                wrap.setAttribute('data-q', input.value || '');
                wrap.setAttribute('data-offset', '0');
                clearTimeout(timers[id]);
                timers[id] = setTimeout(function () { pduVtableFetch(wrap); }, 250);
            });
        }

        initVirtualTables();

        initDeclarativeBindings();
        initDraftPersistence();
        initTaskStreams(document);
        document.body.addEventListener('htmx:afterSettle', function () { initTaskStreams(document); });


        // 7. Dynamic Backend Host Switcher & Health Watcher
        function defaultBackend() {
            try {
                if (window.location && /^https?:$/.test(window.location.protocol) && window.location.origin !== 'null') {
                    return window.location.origin;
                }
            } catch (e) {}
            return 'http://127.0.0.1:8000';
        }

        window.promptBackendConfig = function () {
            var current = localStorage.getItem('pdu_backend_url') || defaultBackend();
            var nextUrl = prompt('Enter Python Backend Server URL:\n(e.g. http://192.168.x.x:8000 or tunnel URL)', current);
            if (nextUrl !== null && nextUrl.trim() !== '') {
                localStorage.setItem('pdu_backend_url', nextUrl.trim().replace(/\/$/, ''));
                alert('Saved backend target: ' + nextUrl.trim());
                window.checkBackendHealth && window.checkBackendHealth();
            }
        };

        // Rewrite HTMX paths when a custom remote backend is configured
        document.body.addEventListener('htmx:configRequest', function (evt) {
            var backend = localStorage.getItem('pdu_backend_url');
            if (backend && evt.detail.path && evt.detail.path.indexOf('/') === 0) {
                evt.detail.path = backend.replace(/\/$/, '') + evt.detail.path;
            }
        });

        window.checkBackendHealth = function () {
            var backend = localStorage.getItem('pdu_backend_url') || defaultBackend();
            var dot = document.getElementById('conn-dot');
            var txt = document.getElementById('conn-text');
            if (!dot || !txt) return;
            fetch(backend.replace(/\/$/, '') + '/_pdu/health', { mode: 'cors' })
                .then(function (r) { return r.json(); })
                .then(function () {
                    dot.className = 'w-2 h-2 rounded-full bg-emerald-400';
                    txt.innerText = 'Backend Live: ' + backend.replace(/^https?:\/\//, '');
                })
                .catch(function () {
                    dot.className = 'w-2 h-2 rounded-full bg-amber-400';
                    txt.innerText = 'Standalone Mode (Tap to sync)';
                });
        };
        setTimeout(window.checkBackendHealth, 1000);

        // 8. Modern shadcn Sidebar & Drawer Controller (Zero-JS Full Keyboard & Mobile Support)
        function initSidebarController() {
            function toggleSidebar() {
                var provider = document.querySelector('[data-sidebar-provider="true"]');
                var sidebar = document.querySelector('aside.pdu-sidebar');
                var backdrop = document.querySelector('[data-pdu-sidebar-backdrop="true"]');
                if (!sidebar) return;

                var isMobile = window.innerWidth < 768;
                if (isMobile) {
                    var mobileOpen = sidebar.getAttribute('data-mobile-open') === 'true';
                    if (mobileOpen) {
                        sidebar.removeAttribute('data-mobile-open');
                        if (backdrop) backdrop.classList.add('hidden');
                    } else {
                        sidebar.setAttribute('data-mobile-open', 'true');
                        if (backdrop) backdrop.classList.remove('hidden');
                    }
                } else {
                    var currState = (provider ? provider.getAttribute('data-state') : sidebar.getAttribute('data-state')) || 'expanded';
                    var nextState = currState === 'expanded' ? 'collapsed' : 'expanded';
                    if (provider) provider.setAttribute('data-state', nextState);
                    sidebar.setAttribute('data-state', nextState);
                    try { localStorage.setItem('pdu-sidebar-state', nextState); } catch (e) {}
                }
            }

            // Restore saved desktop sidebar state
            try {
                var savedSidebar = localStorage.getItem('pdu-sidebar-state');
                if (savedSidebar && window.innerWidth >= 768) {
                    var provider = document.querySelector('[data-sidebar-provider="true"]');
                    var sidebar = document.querySelector('aside.pdu-sidebar');
                    if (provider) provider.setAttribute('data-state', savedSidebar);
                    if (sidebar) sidebar.setAttribute('data-state', savedSidebar);
                }
            } catch (e) {}

            // Delegate sidebar trigger clicks
            document.addEventListener('click', function (e) {
                if (e.target.closest('[data-pdu-sidebar-trigger="true"]') || e.target.closest('[data-pdu-sidebar-rail="true"]')) {
                    e.preventDefault();
                    toggleSidebar();
                } else if (e.target.closest('[data-pdu-sidebar-backdrop="true"]')) {
                    toggleSidebar();
                }
            });

            // Keyboard shortcut: Cmd+B / Ctrl+B
            document.addEventListener('keydown', function (e) {
                if ((e.metaKey || e.ctrlKey) && (e.key === 'b' || e.key === 'B')) {
                    e.preventDefault();
                    toggleSidebar();
                }
            });
        }
        initSidebarController();

        // 9. Dropdown & Popover Dismiss Controller
        document.addEventListener('click', function (e) {
            // Dropdown trigger
            var dropTrig = e.target.closest('[data-pdu-dropdown-trigger="true"]');
            if (dropTrig) {
                e.preventDefault();
                var dropContainer = dropTrig.closest('[data-pdu-dropdown="true"]');
                var content = dropContainer ? dropContainer.querySelector('.pdu-dropdown-content') : null;
                if (content) {
                    var isOpen = content.getAttribute('data-open') === 'true';
                    closeAllOverlays();
                    if (!isOpen) {
                        content.classList.remove('hidden');
                        content.setAttribute('data-open', 'true');
                    }
                }
                return;
            }

            // Popover trigger
            var popTrig = e.target.closest('[data-pdu-popover-trigger="true"]');
            if (popTrig) {
                e.preventDefault();
                var popContainer = popTrig.closest('[data-pdu-popover="true"]');
                var popContent = popContainer ? popContainer.querySelector('.pdu-popover-content') : null;
                if (popContent) {
                    var isPopOpen = popContent.getAttribute('data-open') === 'true';
                    closeAllOverlays();
                    if (!isPopOpen) {
                        popContent.classList.remove('hidden');
                        popContent.setAttribute('data-open', 'true');
                    }
                }
                return;
            }

            // Click outside closes open dropdowns/popovers
            if (!e.target.closest('.pdu-dropdown-content') && !e.target.closest('.pdu-popover-content')) {
                closeAllOverlays();
            }
        });

        function closeAllOverlays() {
            var drops = document.querySelectorAll('.pdu-dropdown-content');
            for (var i = 0; i < drops.length; i++) {
                drops[i].classList.add('hidden');
                drops[i].removeAttribute('data-open');
            }
            var pops = document.querySelectorAll('.pdu-popover-content');
            for (var j = 0; j < pops.length; j++) {
                pops[j].classList.add('hidden');
                pops[j].removeAttribute('data-open');
            }
        }

        // 10. Command Palette (Cmd+K / Ctrl+K Spotlight Search)
        function initCommandPalette() {
            function openCommand() {
                var dialog = document.querySelector('[data-pdu-command-dialog="true"]');
                if (dialog) {
                    dialog.classList.remove('hidden');
                    var input = dialog.querySelector('[data-pdu-command-input="true"]');
                    if (input) {
                        input.value = '';
                        input.focus();
                        filterCommandItems('');
                    }
                }
            }

            function closeCommand() {
                var dialog = document.querySelector('[data-pdu-command-dialog="true"]');
                if (dialog) dialog.classList.add('hidden');
            }

            function filterCommandItems(query) {
                var q = (query || '').toLowerCase().trim();
                var items = document.querySelectorAll('.pdu-command-item');
                for (var i = 0; i < items.length; i++) {
                    var it = items[i];
                    var val = it.getAttribute('data-value') || it.innerText.toLowerCase();
                    if (!q || val.indexOf(q) !== -1) {
                        it.style.display = 'flex';
                    } else {
                        it.style.display = 'none';
                    }
                }
            }

            document.addEventListener('keydown', function (e) {
                if ((e.metaKey || e.ctrlKey) && (e.key === 'k' || e.key === 'K')) {
                    e.preventDefault();
                    var dialog = document.querySelector('[data-pdu-command-dialog="true"]');
                    if (dialog && !dialog.classList.contains('hidden')) {
                        closeCommand();
                    } else {
                        openCommand();
                    }
                } else if (e.key === 'Escape') {
                    closeCommand();
                    closeAllOverlays();
                }
            });

            document.addEventListener('click', function (e) {
                if (e.target.closest('[data-pdu-command-trigger="true"]')) {
                    e.preventDefault();
                    openCommand();
                } else if (e.target.closest('[data-pdu-command-close="true"]')) {
                    e.preventDefault();
                    closeCommand();
                } else {
                    var cmdItem = e.target.closest('.pdu-command-item');
                    if (cmdItem) {
                        var cmdHref = cmdItem.getAttribute('data-pdu-command-href');
                        closeCommand();
                        if (cmdHref) {
                            window.location.href = cmdHref;
                        }
                    }
                }
            });

            document.addEventListener('input', function (e) {
                if (e.target.matches('[data-pdu-command-input="true"]')) {
                    filterCommandItems(e.target.value);
                }
            });
        }
        initCommandPalette();

        // 11. Hyperparameter Slider Bubble Sync
        document.addEventListener('input', function (e) {
            if (e.target.matches('[data-pdu-slider="true"]')) {
                var parent = e.target.closest('.w-full');
                if (parent) {
                    var bubble = parent.querySelector('.pdu-slider-value');
                    if (bubble) bubble.innerText = e.target.value;
                }
            }
        });

        // 12. Instant Interactive DataTable (Search, Sort & Pagination)
        function initDataTables() {
            // Live Search Filter
            document.addEventListener('input', function (e) {
                if (e.target.matches('.pdu-table-search-input')) {
                    var wrapper = e.target.closest('.pdu-datatable-wrapper');
                    if (!wrapper) return;
                    var q = (e.target.value || '').toLowerCase().trim();
                    var rows = wrapper.querySelectorAll('tbody tr');
                    var visibleCount = 0;
                    for (var i = 0; i < rows.length; i++) {
                        var text = rows[i].innerText.toLowerCase();
                        if (!q || text.indexOf(q) !== -1) {
                            rows[i].style.display = '';
                            visibleCount++;
                        } else {
                            rows[i].style.display = 'none';
                        }
                    }
                    var info = wrapper.querySelector('.pdu-page-info');
                    if (info) info.innerText = visibleCount + ' matching entries';
                }
            });

            // Column Sorting
            document.addEventListener('click', function (e) {
                var th = e.target.closest('th[data-sort]');
                if (!th) return;
                var table = th.closest('table');
                var wrapper = th.closest('.pdu-datatable-wrapper');
                if (!table || !wrapper) return;
                var tbody = table.querySelector('tbody');
                if (!tbody) return;

                var thList = Array.prototype.slice.call(th.parentNode.children);
                var colIdx = thList.indexOf(th);
                if (colIdx === -1) return;

                var isAsc = th.getAttribute('data-order') === 'asc';
                var newOrder = isAsc ? 'desc' : 'asc';

                // Reset other headers
                for (var i = 0; i < thList.length; i++) {
                    thList[i].removeAttribute('data-order');
                    var ind = thList[i].querySelector('.pdu-sort-indicator');
                    if (ind) ind.innerText = '↕';
                }

                th.setAttribute('data-order', newOrder);
                var currentInd = th.querySelector('.pdu-sort-indicator');
                if (currentInd) currentInd.innerText = newOrder === 'asc' ? '▲' : '▼';

                var rows = Array.prototype.slice.call(tbody.querySelectorAll('tr'));
                rows.sort(function (a, b) {
                    var aCell = a.children[colIdx] ? a.children[colIdx].innerText.trim() : '';
                    var bCell = b.children[colIdx] ? b.children[colIdx].innerText.trim() : '';
                    var aNum = parseFloat(aCell.replace(/[^0-9.-]+/g, ''));
                    var bNum = parseFloat(bCell.replace(/[^0-9.-]+/g, ''));
                    if (!isNaN(aNum) && !isNaN(bNum)) {
                        return newOrder === 'asc' ? aNum - bNum : bNum - aNum;
                    }
                    return newOrder === 'asc' ? aCell.localeCompare(bCell) : bCell.localeCompare(aCell);
                });

                for (var j = 0; j < rows.length; j++) {
                    tbody.appendChild(rows[j]);
                }
            });

            // Pagination Controls
            document.addEventListener('click', function (e) {
                var prevBtn = e.target.closest('.pdu-page-prev');
                var nextBtn = e.target.closest('.pdu-page-next');
                if (!prevBtn && !nextBtn) return;
                var wrapper = (prevBtn || nextBtn).closest('.pdu-datatable-wrapper');
                if (!wrapper) return;

                var pageSize = parseInt(wrapper.getAttribute('data-page-size') || '0', 10);
                if (pageSize <= 0) return;

                var rows = wrapper.querySelectorAll('tbody tr');
                var total = rows.length;
                var currentPage = parseInt(wrapper.getAttribute('data-current-page') || '1', 10);
                var maxPage = Math.max(1, Math.ceil(total / pageSize));

                if (prevBtn && currentPage > 1) currentPage--;
                if (nextBtn && currentPage < maxPage) currentPage++;

                wrapper.setAttribute('data-current-page', currentPage);

                var start = (currentPage - 1) * pageSize;
                var end = start + pageSize;
                for (var i = 0; i < total; i++) {
                    rows[i].style.display = (i >= start && i < end) ? '' : 'none';
                }

                var prev = wrapper.querySelector('.pdu-page-prev');
                var next = wrapper.querySelector('.pdu-page-next');
                if (prev) prev.disabled = (currentPage <= 1);
                if (next) next.disabled = (currentPage >= maxPage);

                var info = wrapper.querySelector('.pdu-page-info');
                if (info) {
                    info.innerText = (start + 1) + ' to ' + Math.min(end, total) + ' of ' + total + ' entries';
                }
            });
        }
        initDataTables();

        // 13. High-Performance Premium Scroll Reveal Animations (Zero 3D/No Three.js)
        function initScrollAnimations() {
            if (!('IntersectionObserver' in window)) return;
            var observer = new IntersectionObserver(function(entries) {
                entries.forEach(function(entry) {
                    if (entry.isIntersecting) {
                        entry.target.classList.add('pdu-revealed');
                        observer.unobserve(entry.target);
                    }
                });
            }, { threshold: 0.08, rootMargin: '0px 0px -30px 0px' });

            document.querySelectorAll('.pdu-reveal, [data-pdu-animate], .pdu-card, .pdu-metric-card, .pdu-chart-container, .pdu-datatable-wrapper').forEach(function(el) {
                if (!el.classList.contains('pdu-revealed')) {
                    el.classList.add('pdu-scroll-item');
                    observer.observe(el);
                }
            });
        }
        initScrollAnimations();
        if (document.body) {
            document.body.addEventListener('htmx:afterSwap', initScrollAnimations);
            document.body.addEventListener('htmx:afterSwap', function (evt) {
                if (window.PyDataUI && typeof window.PyDataUI.syncPlotlySpecs === 'function') {
                    window.PyDataUI.syncPlotlySpecs(evt.target || document);
                }
            });
        }
    });

    // 14. Hybrid Client-Side Runtime (Alpine.js Store Seed + Plotly.react Engine + Client Datasets)
    function readJsonScript(elId) {
        var el = document.getElementById(elId);
        if (!el) return null;
        try {
            return JSON.parse(el.textContent || '{}');
        } catch (e) {
            return null;
        }
    }

    var plotlyQueue = [];
    var plotlyPollActive = false;

    function flushPlotlyQueue() {
        if (typeof window.Plotly === 'undefined') {
            if (!plotlyPollActive) {
                plotlyPollActive = true;
                var timer = setInterval(function () {
                    if (typeof window.Plotly !== 'undefined') {
                        clearInterval(timer);
                        plotlyPollActive = false;
                        var items = plotlyQueue.splice(0, plotlyQueue.length);
                        for (var i = 0; i < items.length; i++) {
                            renderPlotlyNow(items[i].targetId, items[i].spec);
                        }
                    }
                }, 40);
                setTimeout(function () { clearInterval(timer); plotlyPollActive = false; }, 10000);
            }
            return;
        }
        var items = plotlyQueue.splice(0, plotlyQueue.length);
        for (var i = 0; i < items.length; i++) {
            renderPlotlyNow(items[i].targetId, items[i].spec);
        }
    }

    function renderPlotlyNow(targetId, spec) {
        var el = document.getElementById(targetId);
        if (!el || !spec) return;
        if (typeof window.Plotly === 'undefined') {
            plotlyQueue.push({ targetId: targetId, spec: spec });
            flushPlotlyQueue();
            return;
        }
        var data = spec.data || [];
        var layout = spec.layout || {};
        var config = Object.assign({ responsive: true }, spec.config || {});
        if (typeof window.Plotly.react === 'function') {
            window.Plotly.react(el, data, layout, config);
        } else {
            window.Plotly.newPlot(el, data, layout, config);
        }
    }

    window.PyDataUI = {
        renderPlotly: function (targetId, specOrScriptId) {
            var spec = typeof specOrScriptId === 'string'
                ? readJsonScript(specOrScriptId)
                : specOrScriptId;
            if (spec) renderPlotlyNow(targetId, spec);
        },
        fetchPlotly: async function (targetId, url, params) {
            var query = params ? ('?' + new URLSearchParams(params).toString()) : '';
            var resp = await fetch(url + query, { credentials: 'same-origin' });
            if (!resp.ok) return;
            var spec = await resp.json();
            renderPlotlyNow(targetId, spec);
        },
        syncPlotlySpecs: function (root) {
            var scope = root || document;
            var nodes = scope.querySelectorAll('[data-pdu-plotly="true"]');
            for (var i = 0; i < nodes.length; i++) {
                var targetId = nodes[i].getAttribute('data-pdu-plotly-target');
                var specId = nodes[i].getAttribute('data-pdu-plotly-spec');
                if (targetId && specId) {
                    this.renderPlotly(targetId, specId);
                }
            }
        },
        getDataset: function (name) {
            var el = document.getElementById('pdu-dataset-' + name);
            if (!el) return [];
            try { return JSON.parse(el.textContent || '[]'); } catch (e) { return []; }
        },
        filterRows: function (name, filters) {
            var rows = this.getDataset(name);
            if (!filters) return rows;
            return rows.filter(function (row) {
                for (var key in filters) {
                    if (!Object.prototype.hasOwnProperty.call(filters, key)) continue;
                    var fv = filters[key];
                    if (fv === null || fv === undefined || fv === '' || fv === 'All') continue;
                    if (String(row[key]) !== String(fv)) return false;
                }
                return true;
            });
        },
        _resolveFilters: function (filterMap) {
            var store = (window.Alpine && window.Alpine.store('pdu')) || readJsonScript('pdu-client-seed') || {};
            var resolved = {};
            if (!filterMap) return resolved;
            if (Array.isArray(filterMap)) {
                for (var i = 0; i < filterMap.length; i++) {
                    resolved[filterMap[i]] = store[filterMap[i]];
                }
                return resolved;
            }
            for (var col in filterMap) {
                if (Object.prototype.hasOwnProperty.call(filterMap, col)) {
                    resolved[col] = store[filterMap[col]];
                }
            }
            return resolved;
        },
        formatValue: function (num, fmt) {
            if (num === null || num === undefined || isNaN(num)) num = 0;
            if (!fmt) return String(num);
            var prefix = fmt.charAt(0) === '$' ? '$' : '';
            var decimalsMatch = fmt.match(/\.(\d+)f/);
            var decimals = decimalsMatch ? parseInt(decimalsMatch[1], 10) : (fmt.indexOf(',') !== -1 && fmt.indexOf('.') === -1 ? 0 : null);
            var useComma = fmt.indexOf(',') !== -1;
            var out = decimals !== null ? Number(num).toFixed(decimals) : String(num);
            if (useComma) {
                var parts = out.split('.');
                parts[0] = parts[0].replace(/\B(?=(\d{3})+(?!\d))/g, ',');
                out = parts.join('.');
            }
            return prefix + out;
        },
        computeMetric: function (datasetName, col, agg, filterMap, fmt) {
            var rows = this.filterRows(datasetName, this._resolveFilters(filterMap));
            var op = (agg || 'sum').toLowerCase();
            if (op === 'count' || !col) {
                return this.formatValue(rows.length, fmt || '{:,}');
            }
            var vals = [];
            for (var i = 0; i < rows.length; i++) {
                var n = parseFloat(rows[i][col]);
                if (!isNaN(n)) vals.push(n);
            }
            if (!vals.length) return this.formatValue(0, fmt);
            var result = 0;
            if (op === 'sum') {
                result = vals.reduce(function (a, b) { return a + b; }, 0);
            } else if (op === 'mean' || op === 'avg') {
                result = vals.reduce(function (a, b) { return a + b; }, 0) / vals.length;
            } else if (op === 'min') {
                result = Math.min.apply(null, vals);
            } else if (op === 'max') {
                result = Math.max.apply(null, vals);
            }
            return this.formatValue(result, fmt);
        },
        updateClientMetric: function (elOrId, datasetName, col, agg, filterMap, fmt) {
            var el = typeof elOrId === 'string' ? document.getElementById(elOrId) : elOrId;
            if (!el) return;
            el.innerText = this.computeMetric(datasetName, col, agg, filterMap, fmt);
        },
        updateClientTable: function (wrapperId, datasetName, filterMap, maxRows) {
            var wrapper = document.getElementById(wrapperId);
            if (!wrapper) return;
            var tbody = wrapper.querySelector('tbody');
            if (!tbody) return;
            var ths = wrapper.querySelectorAll('thead th');
            var cols = [];
            for (var c = 1; c < ths.length; c++) {
                cols.push((ths[c].innerText || '').trim());
            }
            var filtered = this.filterRows(datasetName, this._resolveFilters(filterMap));
            var limit = maxRows || 100;
            var shown = filtered.slice(0, limit);
            while (tbody.firstChild) tbody.removeChild(tbody.firstChild);
            for (var r = 0; r < shown.length; r++) {
                var tr = document.createElement('tr');
                tr.className = 'border-b transition-colors hover:bg-muted/50';
                var thIdx = document.createElement('th');
                thIdx.className = 'h-10 px-4 text-left align-middle font-medium text-muted-foreground';
                thIdx.textContent = String(r);
                tr.appendChild(thIdx);
                for (var ci = 0; ci < cols.length; ci++) {
                    var td = document.createElement('td');
                    td.className = 'p-4 align-middle';
                    var v = shown[r][cols[ci]];
                    td.textContent = (v === null || v === undefined) ? '' : String(v);
                    tr.appendChild(td);
                }
                tbody.appendChild(tr);
            }
            var note = wrapper.querySelector('.pdu-dataframe-note');
            if (note) {
                var msg = filtered.length > limit
                    ? ('Showing ' + shown.length + ' of ' + filtered.length + ' rows × ' + cols.length + ' columns')
                    : (shown.length + ' rows × ' + cols.length + ' columns');
                note.innerHTML = '<p class="text-xs text-muted-foreground mt-2"></p>';
                note.firstChild.textContent = msg;
            }
        },
        updateClientPlotly: function (targetId, specId, opts) {
            if (!opts || !opts.dataset) return;
            var baseSpec = readJsonScript(specId) || { data: [], layout: {} };
            var rows = this.filterRows(opts.dataset, this._resolveFilters(opts.filters));
            var baseTrace = (baseSpec.data && baseSpec.data[0]) ? baseSpec.data[0] : {};
            var kind = (opts.kind || baseTrace.type || 'scatter').toLowerCase();
            var traces = [];

            if (kind === 'pie') {
                var counts = {};
                var labelCol = opts.x || opts.names;
                for (var i = 0; i < rows.length; i++) {
                    var lbl = String(rows[i][labelCol] || 'Unknown');
                    var valInc = opts.y ? (parseFloat(rows[i][opts.y]) || 0) : 1;
                    counts[lbl] = (counts[lbl] || 0) + valInc;
                }
                var pieTrace = Object.assign({}, baseTrace, {
                    type: 'pie',
                    labels: Object.keys(counts),
                    values: Object.keys(counts).map(function (k) { return counts[k]; })
                });
                traces = [pieTrace];
            } else if (kind === 'bar') {
                var buckets = {};
                var bCounts = {};
                var aggOp = (opts.agg || 'sum').toLowerCase();
                for (var j = 0; j < rows.length; j++) {
                    var bx = String(rows[j][opts.x]);
                    var by = opts.y ? (parseFloat(rows[j][opts.y]) || 0) : 1;
                    buckets[bx] = (buckets[bx] || 0) + by;
                    bCounts[bx] = (bCounts[bx] || 0) + 1;
                }
                var bxKeys = Object.keys(buckets);
                var byVals = bxKeys.map(function (k) {
                    return (aggOp === 'mean' || aggOp === 'avg') ? (buckets[k] / bCounts[k]) : (aggOp === 'count' ? bCounts[k] : buckets[k]);
                });
                traces = [Object.assign({}, baseTrace, { type: 'bar', x: bxKeys, y: byVals })];
            } else if (kind === 'heatmap' || kind === 'corr') {
                var numCols = opts.cols || [];
                var z = [];
                for (var a = 0; a < numCols.length; a++) {
                    var rowCorr = [];
                    for (var b = 0; b < numCols.length; b++) {
                        if (a === b) { rowCorr.push(1.0); continue; }
                        var xs = [], ys = [];
                        for (var ri = 0; ri < rows.length; ri++) {
                            var xv = parseFloat(rows[ri][numCols[a]]);
                            var yv = parseFloat(rows[ri][numCols[b]]);
                            if (!isNaN(xv) && !isNaN(yv)) { xs.push(xv); ys.push(yv); }
                        }
                        if (xs.length < 2) { rowCorr.push(0); continue; }
                        var mx = xs.reduce(function (p, c) { return p + c; }, 0) / xs.length;
                        var my = ys.reduce(function (p, c) { return p + c; }, 0) / ys.length;
                        var num = 0, dx2 = 0, dy2 = 0;
                        for (var k = 0; k < xs.length; k++) {
                            var dx = xs[k] - mx, dy = ys[k] - my;
                            num += dx * dy; dx2 += dx * dx; dy2 += dy * dy;
                        }
                        var denom = Math.sqrt(dx2 * dy2);
                        rowCorr.push(denom > 0 ? Math.round((num / denom) * 100) / 100 : 0);
                    }
                    z.push(rowCorr);
                }
                traces = [Object.assign({}, baseTrace, { type: 'heatmap', x: numCols, y: numCols, z: z })];
            } else {
                var groups = {};
                var groupField = opts.color;
                for (var s = 0; s < rows.length; s++) {
                    var gName = groupField ? String(rows[s][groupField]) : (baseTrace.name || '');
                    if (!groups[gName]) groups[gName] = { x: [], y: [] };
                    groups[gName].x.push(rows[s][opts.x]);
                    groups[gName].y.push(rows[s][opts.y]);
                }
                var groupNames = Object.keys(groups);
                if (!groupNames.length) {
                    traces = [Object.assign({}, baseTrace, { x: [], y: [] })];
                } else {
                    for (var gi = 0; gi < groupNames.length; gi++) {
                        var gn = groupNames[gi];
                        var tmpl = (baseSpec.data && baseSpec.data.find(function (t) { return t.name === gn; })) || baseTrace;
                        traces.push(Object.assign({}, tmpl, {
                            name: gn,
                            x: groups[gn].x,
                            y: groups[gn].y
                        }));
                    }
                }
            }
            renderPlotlyNow(targetId, {
                data: traces,
                layout: baseSpec.layout || {},
                config: { responsive: true }
            });
        }
    };

    document.addEventListener('alpine:init', function () {
        if (!window.Alpine) return;
        var seed = readJsonScript('pdu-client-seed') || {};
        window.Alpine.store('pdu', seed);
    });

    function initClientInspector() {
        if (window.__pduClientInspector) return;
        window.__pduClientInspector = true;
        var snapshots = [];
        var events = [];
        var inspectorCss = 'font:12px/1.45 ui-monospace,SFMono-Regular,Menlo,monospace;';
        var panel = document.createElement('div');
        panel.id = 'pdu-client-inspector';
        panel.setAttribute('role', 'dialog');
        panel.setAttribute('aria-label', 'PyDataUI Client Inspector');
        panel.style.cssText = inspectorCss + 'position:fixed;right:14px;bottom:14px;z-index:2147483000;width:min(390px,calc(100vw - 28px));max-height:72vh;display:flex;flex-direction:column;gap:7px;padding:10px;border-radius:14px;border:1px solid hsl(var(--border,214 32% 91%));background:hsl(var(--card,0 0% 100%));color:hsl(var(--card-foreground,222 47% 11%));box-shadow:0 18px 50px rgba(0,0,0,.28);';

        var header = document.createElement('div');
        header.style.cssText = 'display:flex;align-items:center;justify-content:space-between;gap:8px;font-weight:700;font-size:12px;letter-spacing:.03em;';
        var title = document.createElement('span');
        title.textContent = 'CLIENT INSPECTOR';
        var hideBtn = document.createElement('button');
        hideBtn.type = 'button';
        hideBtn.textContent = 'Hide';
        hideBtn.style.cssText = inspectorCss + 'cursor:pointer;border:1px solid hsl(var(--border,214 32% 91%));background:transparent;color:inherit;border-radius:6px;padding:2px 8px;';
        header.appendChild(title);
        header.appendChild(hideBtn);

        var storePre = document.createElement('pre');
        storePre.style.cssText = 'margin:0;max-height:170px;overflow:auto;padding:8px;border-radius:8px;background:hsl(var(--muted,210 40% 96%));white-space:pre-wrap;word-break:break-word;';
        storePre.textContent = '// waiting for the Alpine $store.pdu';

        var edit = document.createElement('textarea');
        edit.rows = 4;
        edit.spellcheck = false;
        edit.setAttribute('aria-label', 'Client store JSON');
        edit.style.cssText = inspectorCss + 'width:100%;box-sizing:border-box;resize:vertical;padding:8px;border-radius:8px;border:1px solid hsl(var(--border,214 32% 91%));background:transparent;color:inherit;';

        var actions = document.createElement('div');
        actions.style.cssText = 'display:flex;gap:6px;flex-wrap:wrap;';
        function addBtn(label, fn) {
            var b = document.createElement('button');
            b.type = 'button';
            b.textContent = label;
            b.style.cssText = inspectorCss + 'cursor:pointer;border:1px solid hsl(var(--border,214 32% 91%));background:hsl(var(--primary,221 83% 53%));color:hsl(var(--primary-foreground,210 40% 98%));border-radius:6px;padding:3px 8px;';
            b.addEventListener('click', fn);
            actions.appendChild(b);
            return b;
        }

        var snapsEl = document.createElement('div');
        snapsEl.style.cssText = 'display:flex;gap:4px;flex-wrap:wrap;';
        var logPre = document.createElement('pre');
        logPre.style.cssText = 'margin:0;max-height:110px;overflow:auto;padding:8px;border-radius:8px;border:1px dashed hsl(var(--border,214 32% 91%));white-space:pre-wrap;word-break:break-word;opacity:.9;';
        logPre.textContent = '// events';

        var toggle = document.createElement('button');
        toggle.type = 'button';
        toggle.textContent = 'PUI';
        toggle.title = 'Open PyDataUI client inspector';
        toggle.style.cssText = inspectorCss + 'position:fixed;right:14px;bottom:14px;z-index:2147483000;display:none;cursor:pointer;border:1px solid hsl(var(--border,214 32% 91%));background:hsl(var(--primary,221 83% 53%));color:hsl(var(--primary-foreground,210 40% 98%));border-radius:999px;padding:6px 10px;box-shadow:0 8px 24px rgba(0,0,0,.25);';

        function getStore() {
            try {
                return (window.Alpine && window.Alpine.store && window.Alpine.store('pdu')) || {};
            } catch (e) {
                return {};
            }
        }
        function snapshotData() {
            try { return JSON.parse(JSON.stringify(getStore())); } catch (e) { return {}; }
        }
        function applyData(data) {
            var store = getStore();
            Object.keys(store).forEach(function (k) {
                if (!(k in data)) delete store[k];
            });
            Object.keys(data).forEach(function (k) { store[k] = data[k]; });
        }
        function renderStore() {
            var text = JSON.stringify(snapshotData(), null, 2);
            storePre.textContent = text;
            if (document.activeElement !== edit) edit.value = text;
        }
        function renderSnapshots() {
            snapsEl.innerHTML = '';
            var shown = snapshots.slice(0, 6);
            if (!shown.length) {
                var empty = document.createElement('span');
                empty.style.cssText = 'opacity:.6;';
                empty.textContent = 'No snapshots yet';
                snapsEl.appendChild(empty);
                return;
            }
            shown.forEach(function (snap, idx) {
                var b = document.createElement('button');
                b.type = 'button';
                b.textContent = snap.label;
                b.title = 'Restore snapshot ' + (idx + 1);
                b.style.cssText = inspectorCss + 'cursor:pointer;border:1px dashed hsl(var(--border,214 32% 91%));background:transparent;color:inherit;border-radius:6px;padding:2px 6px;';
                b.addEventListener('click', function () {
                    applyData(snap.data);
                    renderStore();
                    logEvent('restore-snapshot ' + snap.label);
                });
                snapsEl.appendChild(b);
            });
        }
        function logEvent(msg) {
            events.unshift(new Date().toLocaleTimeString() + '  ' + msg);
            if (events.length > 30) events.pop();
            logPre.textContent = events.join('\n');
        }
        function setOpen(open) {
            panel.style.display = open ? 'flex' : 'none';
            toggle.style.display = open ? 'none' : 'block';
            if (open) renderStore();
        }

        addBtn('Apply', function () {
            try {
                applyData(JSON.parse(edit.value || '{}'));
                renderStore();
                logEvent('apply-store');
            } catch (e) {
                logEvent('apply-error ' + e.message);
            }
        });
        addBtn('Snapshot', function () {
            var label = new Date().toLocaleTimeString();
            snapshots.unshift({ label: label, data: snapshotData() });
            if (snapshots.length > 50) snapshots.pop();
            renderSnapshots();
            logEvent('snapshot ' + label);
        });
        addBtn('Restore', function () {
            if (!snapshots.length) return;
            applyData(snapshots[0].data);
            renderStore();
            logEvent('restore ' + snapshots[0].label);
        });
        addBtn('Reset', function () {
            applyData(readJsonScript('pdu-client-seed') || {});
            renderStore();
            logEvent('reset-client-seed');
        });

        hideBtn.addEventListener('click', function () { setOpen(false); });
        toggle.addEventListener('click', function () { setOpen(true); });

        ['htmx:beforeRequest', 'htmx:afterRequest', 'htmx:responseError', 'htmx:sendError'].forEach(function (name) {
            document.body.addEventListener(name, function (evt) {
                var cfg = evt.detail && evt.detail.requestConfig;
                var verb = cfg && cfg.verb ? String(cfg.verb).toUpperCase() : '';
                var path = cfg && cfg.path ? cfg.path : '';
                logEvent(name.replace('htmx:', '') + (verb ? ' ' + verb : '') + (path ? ' ' + path : ''));
            });
        });
        document.addEventListener('pdu:instantnav', function (evt) {
            logEvent('instantnav ' + ((evt.detail && evt.detail.url) || ''));
        });
        document.addEventListener('pdu:offline-queued', function (evt) {
            logEvent('offline-queued ' + ((evt.detail && evt.detail.count) || 0));
        });
        document.addEventListener('pdu:offline-synced', function (evt) {
            logEvent('offline-synced ' + ((evt.detail && evt.detail.synced) || 0));
        });

        panel.appendChild(header);
        panel.appendChild(storePre);
        panel.appendChild(edit);
        panel.appendChild(actions);
        panel.appendChild(snapsEl);
        panel.appendChild(logPre);
        document.body.appendChild(panel);
        document.body.appendChild(toggle);

        try {
            if (window.Alpine && window.Alpine.effect) {
                window.Alpine.effect(renderStore);
            } else {
                setInterval(renderStore, 1000);
            }
        } catch (e) {
            setInterval(renderStore, 1000);
        }
        renderStore();
        renderSnapshots();
        logEvent('inspector-ready');
    }

    ready(function () {
        window.PyDataUI.syncPlotlySpecs(document);

        // 15. Instant Prefetched Navigation (Next.js <Link> parity)
        // HTML responses are Cache-Control: no-store, so <link rel=prefetch> never gets reused on
        // navigation. Keep an in-memory document cache instead and swap the target instantly on click.
        var prefetchedUrls = new Set();
        var prefetchInFlight = new Set();
        var prefetchCache = new Map();
        var PREFETCH_TTL_MS = 30000;
        var PREFETCH_MAX_ENTRIES = 40;

        function isInstantNavEnabled() {
            var meta = document.querySelector('meta[name="pdu-instant-nav"]');
            return !meta || meta.getAttribute('content') !== '0';
        }

        function isViewTransitionsEnabled() {
            var meta = document.querySelector('meta[name="pdu-view-transitions"]');
            return !meta || meta.getAttribute('content') === '1';
        }

        function prefetchCachePut(href, html) {
            if (prefetchCache.size >= PREFETCH_MAX_ENTRIES) {
                var oldestKey = prefetchCache.keys().next().value;
                if (oldestKey) prefetchCache.delete(oldestKey);
            }
            prefetchCache.set(href, { html: html, ts: Date.now() });
        }

        function prefetchCacheGet(href) {
            var entry = prefetchCache.get(href);
            if (!entry) return null;
            if (Date.now() - entry.ts > PREFETCH_TTL_MS) {
                prefetchCache.delete(href);
                return null;
            }
            return entry;
        }

        function clearPrefetchCache() {
            prefetchCache.clear();
            prefetchedUrls.clear();
        }

        function prefetchUrl(href) {
            if (!href || prefetchedUrls.has(href) || prefetchInFlight.has(href)) return;
            prefetchedUrls.add(href);
            prefetchInFlight.add(href);
            try {
                fetch(href, {
                    credentials: 'same-origin',
                    headers: {
                        'HX-Request': 'true',
                        'HX-Boosted': 'true',
                        'X-PDU-Prefetch': '1'
                    }
                }).then(function (resp) {
                    if (!resp || !resp.ok) return null;
                    var ct = String(resp.headers.get('content-type') || '');
                    if (ct && ct.indexOf('text/html') === -1) return null;
                    return resp.text();
                }).then(function (html) {
                    if (html) prefetchCachePut(href, html);
                }).catch(function () {
                    prefetchedUrls.delete(href);
                }).finally(function () {
                    prefetchInFlight.delete(href);
                });
            } catch (e) {
                prefetchInFlight.delete(href);
                prefetchedUrls.delete(href);
            }
        }

        function maybePrefetchLink(el) {
            if (!el || !el.tagName || el.tagName.toLowerCase() !== 'a') return;
            if (el.getAttribute('data-pdu-prefetch') === 'false') return;
            if (el.hasAttribute('download') || el.getAttribute('target') === '_blank') return;
            if (el.hasAttribute('hx-post') || el.hasAttribute('hx-delete') || el.hasAttribute('hx-put')) return;
            var href = el.getAttribute('href') || '';
            if (!href || href.charAt(0) !== '/' || href.indexOf('//') === 0) return;
            if (href.indexOf('/_pdu/') === 0 || href.indexOf('/api/') === 0) return;
            var isBoosted = !!(document.body && document.body.getAttribute('hx-boost') === 'true');
            if (!isBoosted && el.getAttribute('data-pdu-prefetch') !== 'true') return;
            prefetchUrl(href);
        }

        document.addEventListener('htmx:afterRequest', function (evt) {
            var cfg = evt.detail && evt.detail.requestConfig;
            var verb = cfg && String(cfg.verb || 'get').toUpperCase();
            if (verb !== 'GET') clearPrefetchCache();
        });
        document.addEventListener('pdu:offline-synced', clearPrefetchCache);

        function prefetchVisibleLinks() {
            var links = document.querySelectorAll('a[data-pdu-prefetch="true"]');
            for (var i = 0; i < links.length && i < 30; i++) {
                maybePrefetchLink(links[i]);
            }
        }
        if (window.requestIdleCallback) {
            window.requestIdleCallback(prefetchVisibleLinks, { timeout: 1500 });
        } else {
            setTimeout(prefetchVisibleLinks, 800);
        }

        document.addEventListener('mouseover', function (e) {
            var a = e.target && e.target.closest ? e.target.closest('a') : null;
            if (a) maybePrefetchLink(a);
        }, { passive: true });
        document.addEventListener('touchstart', function (e) {
            var a = e.target && e.target.closest ? e.target.closest('a') : null;
            if (a) maybePrefetchLink(a);
        }, { passive: true });
        document.addEventListener('focusin', function (e) {
            var a = e.target && e.target.closest ? e.target.closest('a') : null;
            if (a) maybePrefetchLink(a);
        });

        var inspectorMeta = document.querySelector('meta[name="pdu-client-inspector"]');
        if (inspectorMeta && inspectorMeta.getAttribute('content') === '1') {
            initClientInspector();
        }

        if (document.body) {
            // 16. Declarative Optimistic UI (`optimistic="..."` / `data-pdu-optimistic`)
            function applyOptimistic(elt) {
                if (!elt || !elt.getAttribute) return;
                var raw = elt.getAttribute('data-pdu-optimistic');
                if (!raw) return;
                try {
                    var cfg = JSON.parse(raw);
                    var targetEl = elt;
                    if (cfg.target && cfg.target !== 'self') {
                        targetEl = document.querySelector(cfg.target) || elt;
                    }
                    if (!targetEl) return;
                    elt.__pduOptState = {
                        el: targetEl,
                        html: targetEl.innerHTML,
                        cls: targetEl.className,
                        disabled: targetEl.disabled
                    };
                    if (cfg.text !== undefined && cfg.text !== null) {
                        targetEl.textContent = String(cfg.text);
                    }
                    if (cfg.add_class) {
                        String(cfg.add_class).split(/\s+/).filter(Boolean).forEach(function (c) {
                            targetEl.classList.add(c);
                        });
                    }
                    if (cfg.remove_class) {
                        String(cfg.remove_class).split(/\s+/).filter(Boolean).forEach(function (c) {
                            targetEl.classList.remove(c);
                        });
                    }
                    if (cfg.disable) {
                        targetEl.disabled = true;
                    }
                } catch (e) {}
            }

            function rollbackOptimistic(elt) {
                if (!elt || !elt.__pduOptState) return;
                var st = elt.__pduOptState;
                if (st.el) {
                    st.el.innerHTML = st.html;
                    st.el.className = st.cls;
                    if (typeof st.disabled === 'boolean') st.el.disabled = st.disabled;
                }
                elt.__pduOptState = null;
            }

            document.body.addEventListener('htmx:beforeRequest', function (evt) {
                var elt = evt.detail && (evt.detail.elt || (evt.detail.requestConfig && evt.detail.requestConfig.elt));
                if (elt) applyOptimistic(elt);
            });
            document.body.addEventListener('htmx:responseError', function (evt) {
                var elt = evt.detail && (evt.detail.elt || (evt.detail.requestConfig && evt.detail.requestConfig.elt));
                if (elt) rollbackOptimistic(elt);
            });
            document.body.addEventListener('htmx:sendError', function (evt) {
                var elt = evt.detail && (evt.detail.elt || (evt.detail.requestConfig && evt.detail.requestConfig.elt));
                if (elt) rollbackOptimistic(elt);
            });

            function mountPduIslands(root) {
                var scope = (root && root.querySelectorAll) ? root : document;
                var nodes = scope.querySelectorAll('[data-pdu-island]');
                window.PyDataUIIslands = window.PyDataUIIslands || {};
                for (var i = 0; i < nodes.length; i++) {
                    (function (el) {
                        var name = el.getAttribute('data-pdu-island') || '';
                        var src = el.getAttribute('data-pdu-src') || '';
                        var propsRaw = el.getAttribute('data-pdu-props') || '{}';
                        var sig = name + '|' + src + '|' + propsRaw;
                        if (el.__pduIslandSig === sig) return;
                        if (typeof el.__pduUnmount === 'function') {
                            try { el.__pduUnmount(); } catch (e) {}
                            el.__pduUnmount = null;
                        }
                        el.__pduIslandSig = sig;
                        var props = {};
                        try { props = JSON.parse(propsRaw); } catch (e) { props = {}; }
                        var mountFn = window.PyDataUIIslands[name];
                        if (typeof mountFn === 'function') {
                            try {
                                var cleanup = mountFn(el, props);
                                if (typeof cleanup === 'function') el.__pduUnmount = cleanup;
                            } catch (err) {
                                console.error('[PyDataUI Island]', name, err);
                            }
                            return;
                        }
                        if (src) {
                            import(src).then(function (mod) {
                                var fn = (mod && (mod.mount || mod.default || mod[name])) || window.PyDataUIIslands[name];
                                if (typeof fn === 'function') {
                                    var cleanup = fn(el, props);
                                    if (typeof cleanup === 'function') el.__pduUnmount = cleanup;
                                }
                            }).catch(function (err) {
                                console.error('[PyDataUI Island load failed]', name, src, err);
                            });
                        }
                    })(nodes[i]);
                }
            }

            window.PyDataUIIslands = window.PyDataUIIslands || {};
            window.PyDataUI = window.PyDataUI || {};
            window.PyDataUI.mountIslands = mountPduIslands;
            window.PyDataUI.registerIsland = function (name, mountFn) {
                window.PyDataUIIslands[name] = mountFn;
                mountPduIslands(document);
            };
            mountPduIslands(document);

            var OFFLINE_QUEUE_KEY = 'pdu_offline_queue';
            function readOfflineQueue() {
                try {
                    var raw = window.localStorage && window.localStorage.getItem(OFFLINE_QUEUE_KEY);
                    var parsed = raw ? JSON.parse(raw) : [];
                    return Array.isArray(parsed) ? parsed : [];
                } catch (e) { return []; }
            }
            function writeOfflineQueue(items) {
                try {
                    if (window.localStorage) {
                        window.localStorage.setItem(OFFLINE_QUEUE_KEY, JSON.stringify((items || []).slice(-50)));
                    }
                } catch (e) {}
                updateOfflineBanner();
            }
            function updateOfflineBanner() {
                var isOffline = (typeof navigator !== 'undefined' && navigator.onLine === false);
                var q = readOfflineQueue();
                var banners = document.querySelectorAll('[data-pdu-offline-banner]');
                for (var i = 0; i < banners.length; i++) {
                    var el = banners[i];
                    var countEl = el.querySelector('[data-pdu-offline-count]');
                    if (countEl) countEl.textContent = String(q.length);
                    if (isOffline || q.length > 0) {
                        el.removeAttribute('hidden');
                        el.style.display = 'flex';
                    } else {
                        el.setAttribute('hidden', '');
                        el.style.display = 'none';
                    }
                }
            }
            function isOfflineQueueEnabled(elt) {
                if (document.querySelector('meta[name="pdu-offline-queue"][content="1"]')) return true;
                return !!(elt && elt.closest && elt.closest('[data-pdu-offline-queue="true"]'));
            }
            function serializeHtmxParams(cfg) {
                if (!cfg || !cfg.parameters) return '';
                var parts = [];
                for (var k in cfg.parameters) {
                    if (!Object.prototype.hasOwnProperty.call(cfg.parameters, k) || k === 'csrf_token') continue;
                    var v = cfg.parameters[k];
                    if (Array.isArray(v)) {
                        for (var j = 0; j < v.length; j++) parts.push(encodeURIComponent(k) + '=' + encodeURIComponent(String(v[j])));
                    } else if (v !== undefined && v !== null) {
                        parts.push(encodeURIComponent(k) + '=' + encodeURIComponent(String(v)));
                    }
                }
                return parts.join('&');
            }
            function enqueueOfflineAction(cfg) {
                if (!cfg || !cfg.path) return;
                var verb = String(cfg.verb || 'post').toUpperCase();
                if (verb === 'GET' || verb === 'HEAD') return;
                var q = readOfflineQueue();
                var tgtId = (cfg.target && cfg.target.id) ? ('#' + cfg.target.id) : '';
                q.push({ url: cfg.path, verb: verb, body: serializeHtmxParams(cfg), targetSelector: tgtId, queuedAt: Date.now() });
                writeOfflineQueue(q);
                window.dispatchEvent(new CustomEvent('pdu:offline-queued', { detail: { count: q.length } }));
            }
            function getInternalPrefix() {
                var meta = document.querySelector('meta[name="pdu-internal-prefix"]');
                return (meta && meta.getAttribute('content')) ? meta.getAttribute('content') : '/_pdu';
            }
            var _flushingQueue = false;
            async function flushOfflineQueue() {
                if (_flushingQueue || (typeof navigator !== 'undefined' && navigator.onLine === false)) return 0;
                var q = readOfflineQueue();
                if (!q.length) return 0;
                _flushingQueue = true;
                var synced = 0;
                try {
                    var csrfResp = await fetch(getInternalPrefix() + '/csrf', { credentials: 'same-origin' });
                    var csrfData = csrfResp.ok ? await csrfResp.json() : {};
                    var tok = csrfData.csrf_token || '';
                    while (q.length) {
                        var item = q[0];
                        var resp = await fetch(item.url, {
                            method: item.verb || 'POST',
                            credentials: 'same-origin',
                            headers: {
                                'Content-Type': 'application/x-www-form-urlencoded; charset=UTF-8',
                                'HX-Request': 'true',
                                'X-CSRF-Token': tok
                            },
                            body: item.body || ''
                        });
                        if (!resp.ok) break;
                        var html = await resp.text();
                        if (item.targetSelector) {
                            var tgt = document.querySelector(item.targetSelector);
                            if (tgt) {
                                tgt.innerHTML = html;
                                if (window.htmx && window.htmx.process) window.htmx.process(tgt);
                                mountPduIslands(tgt);
                            }
                        }
                        q.shift();
                        synced++;
                        writeOfflineQueue(q);
                    }
                    if (synced > 0) {
                        window.dispatchEvent(new CustomEvent('pdu:offline-synced', { detail: { synced: synced, remaining: q.length } }));
                    }
                } catch (e) {
                } finally {
                    _flushingQueue = false;
                    updateOfflineBanner();
                }
                return synced;
            }
            window.PyDataUI.flushOfflineQueue = flushOfflineQueue;
            window.addEventListener('online', function () { updateOfflineBanner(); flushOfflineQueue(); });
            window.addEventListener('offline', updateOfflineBanner);
            updateOfflineBanner();

            // 17. Pydantic Zero-Round-Trip Client Form Validation
            function parsePduSchema(formEl) {
                if (!formEl) return null;
                var raw = formEl.getAttribute('data-pdu-schema');
                if (!raw) return null;
                try { return JSON.parse(raw); } catch (e) { return null; }
            }
            function setFieldClientError(field, msg) {
                if (!field) return;
                var parent = field.closest('.pdu-input-group') || field.parentElement;
                if (msg) {
                    field.classList.add('pdu-input-error');
                    field.setAttribute('aria-invalid', 'true');
                    if (parent) {
                        var errEl = parent.querySelector('.pdu-client-error');
                        if (!errEl) {
                            errEl = document.createElement('div');
                            errEl.className = 'pdu-error-text pdu-client-error text-xs text-destructive mt-1';
                            parent.appendChild(errEl);
                        }
                        errEl.textContent = msg;
                    }
                } else {
                    field.classList.remove('pdu-input-error');
                    field.removeAttribute('aria-invalid');
                    if (parent) {
                        var existing = parent.querySelector('.pdu-client-error');
                        if (existing) existing.remove();
                    }
                }
            }
            function validatePduField(field, rule) {
                if (!field || field.disabled) return '';
                var val = (field.type === 'checkbox') ? (field.checked ? 'true' : '') : String(field.value || '');
                var label = (rule && rule.label) || field.name || 'This field';
                if ((field.required || (rule && rule.required)) && val.trim() === '') {
                    return label + ' is required.';
                }
                if (val === '') return '';
                if (rule) {
                    if (rule.minlength !== undefined && val.length < Number(rule.minlength)) {
                        return label + ' must be at least ' + rule.minlength + ' characters.';
                    }
                    if (rule.maxlength !== undefined && val.length > Number(rule.maxlength)) {
                        return label + ' must be at most ' + rule.maxlength + ' characters.';
                    }
                    if (rule.type === 'number') {
                        var num = Number(val);
                        if (isNaN(num)) return label + ' must be a valid number.';
                        if (rule.min !== undefined && num < Number(rule.min)) {
                            return label + ' must be >= ' + rule.min + '.';
                        }
                        if (rule.exclusive_min !== undefined && num <= Number(rule.exclusive_min)) {
                            return label + ' must be > ' + rule.exclusive_min + '.';
                        }
                        if (rule.max !== undefined && num > Number(rule.max)) {
                            return label + ' must be <= ' + rule.max + '.';
                        }
                        if (rule.exclusive_max !== undefined && num >= Number(rule.exclusive_max)) {
                            return label + ' must be < ' + rule.exclusive_max + '.';
                        }
                    }
                    if (rule.pattern) {
                        try {
                            var re = new RegExp('^(?:' + rule.pattern + ')$');
                            if (!re.test(val)) return label + ' format is invalid.';
                        } catch (e) {}
                    }
                }
                if (typeof field.checkValidity === 'function' && !field.checkValidity()) {
                    return field.validationMessage || (label + ' is invalid.');
                }
                return '';
            }
            function validatePduForm(formEl) {
                var rules = parsePduSchema(formEl);
                if (!formEl) return true;
                var firstInvalid = null;
                var ok = true;
                var inputs = formEl.querySelectorAll('input[name], textarea[name], select[name]');
                for (var i = 0; i < inputs.length; i++) {
                    var inp = inputs[i];
                    if (inp.type === 'hidden') continue;
                    var rule = rules ? rules[inp.name] : null;
                    if (!rule && !inp.required && !inp.getAttribute('minlength') && !inp.getAttribute('pattern')) continue;
                    var err = validatePduField(inp, rule);
                    setFieldClientError(inp, err);
                    if (err) {
                        ok = false;
                        if (!firstInvalid) firstInvalid = inp;
                    }
                }
                if (firstInvalid && typeof firstInvalid.focus === 'function') {
                    try { firstInvalid.focus(); } catch (e) {}
                }
                return ok;
            }
            function bindSchemaForms(root) {
                var scope = root || document;
                var forms = scope.querySelectorAll('form[data-pdu-schema]');
                for (var i = 0; i < forms.length; i++) {
                    var f = forms[i];
                    if (f.__pduSchemaBound) continue;
                    f.__pduSchemaBound = true;
                    f.setAttribute('novalidate', 'novalidate');
                    f.addEventListener('submit', function (evt) {
                        if (!validatePduForm(this)) {
                            evt.preventDefault();
                            evt.stopPropagation();
                        }
                    });
                    f.addEventListener('blur', function (evt) {
                        var t = evt.target;
                        if (!t || !t.name || t.type === 'hidden') return;
                        var rules = parsePduSchema(this);
                        var rule = rules ? rules[t.name] : null;
                        if (!rule && !t.required) return;
                        setFieldClientError(t, validatePduField(t, rule));
                    }, true);
                    f.addEventListener('input', function (evt) {
                        var t = evt.target;
                        if (!t || !t.classList || !t.classList.contains('pdu-input-error')) return;
                        var rules = parsePduSchema(this);
                        var rule = rules ? rules[t.name] : null;
                        setFieldClientError(t, validatePduField(t, rule));
                    }, true);
                }
            }
            window.PyDataUI.validateForm = validatePduForm;
            bindSchemaForms(document);

            // 18. Next.js-Style Top Page & Action Loading Animation (Track 1 + Track 2)
            var _topLoaderCount = 0;
            var _topLoaderProgress = 0;
            var _topLoaderTick = null;
            var _topLoaderHide = null;
            function isTopLoaderEnabled() {
                var meta = document.querySelector('meta[name="pdu-loading-bar"]');
                if (meta && meta.getAttribute('content') === '0') return false;
                return !!document.getElementById('pdu-top-loader');
            }
            function startTopLoader(triggerEl) {
                if (triggerEl && triggerEl.setAttribute) triggerEl.setAttribute('aria-busy', 'true');
                if (!isTopLoaderEnabled()) return;
                var bar = document.getElementById('pdu-top-loader');
                if (!bar) return;
                _topLoaderCount++;
                if (_topLoaderHide) { clearTimeout(_topLoaderHide); _topLoaderHide = null; }
                bar.classList.add('active');
                if (_topLoaderProgress < 18) {
                    _topLoaderProgress = 18;
                    bar.style.width = '18%';
                }
                if (!_topLoaderTick) {
                    _topLoaderTick = setInterval(function () {
                        _topLoaderProgress = Math.min(92, _topLoaderProgress + (92 - _topLoaderProgress) * 0.16);
                        bar.style.width = _topLoaderProgress.toFixed(1) + '%';
                    }, 120);
                }
            }
            function doneTopLoader(triggerEl) {
                if (triggerEl && triggerEl.removeAttribute) triggerEl.removeAttribute('aria-busy');
                _topLoaderCount = Math.max(0, _topLoaderCount - 1);
                if (_topLoaderCount > 0) return;
                if (_topLoaderTick) { clearInterval(_topLoaderTick); _topLoaderTick = null; }
                var bar = document.getElementById('pdu-top-loader');
                if (!bar) { _topLoaderProgress = 0; return; }
                _topLoaderProgress = 100;
                bar.style.width = '100%';
                _topLoaderHide = setTimeout(function () {
                    bar.classList.remove('active');
                    _topLoaderProgress = 0;
                    setTimeout(function () {
                        if (_topLoaderCount === 0) bar.style.width = '0%';
                    }, 220);
                }, 140);
            }
            window.PyDataUI.startLoader = startTopLoader;
            window.PyDataUI.doneLoader = doneTopLoader;

            document.addEventListener('click', function (evt) {
                var link = evt.target && evt.target.closest ? evt.target.closest('a[href]') : null;
                if (!link || evt.defaultPrevented || evt.metaKey || evt.ctrlKey || evt.shiftKey || evt.altKey) return;
                if (link.hasAttribute('download') || link.getAttribute('target') === '_blank') return;
                var href = link.getAttribute('href') || '';
                if (!href || href.charAt(0) === '#' || href.indexOf('javascript:') === 0) return;
                if (link.closest('[data-pdu-silent="true"]') || link.closest('[hx-boost="false"]')) return;
                // Only native non-HTMX links trigger here (HTMX handles boosted links via beforeRequest)
                if (!link.hasAttribute('hx-get') && !link.closest('[hx-boost="true"]')) {
                    startTopLoader(link);
                }
            });

            // 19. Focus & Scroll-Preserving DOM Morph Engine
            function isMorphEnabled() {
                var meta = document.querySelector('meta[name="pdu-dom-morph"]');
                return !meta || meta.getAttribute('content') !== '0';
            }
            function syncNodeAttrs(oldEl, newEl, activeEl) {
                var oldAttrs = oldEl.attributes;
                for (var i = oldAttrs.length - 1; i >= 0; i--) {
                    var aName = oldAttrs[i].name;
                    if (aName.indexOf('x-') === 0 || aName === 'aria-busy' || aName === 'data-pdu-open') continue;
                    if (!newEl.hasAttribute(aName)) oldEl.removeAttribute(aName);
                }
                var newAttrs = newEl.attributes;
                for (var j = 0; j < newAttrs.length; j++) {
                    var attr = newAttrs[j];
                    if (oldEl === activeEl && (attr.name === 'value' || attr.name === 'checked')) continue;
                    if (oldEl.getAttribute(attr.name) !== attr.value) {
                        oldEl.setAttribute(attr.name, attr.value);
                    }
                }
                if (oldEl !== activeEl) {
                    if (oldEl.tagName === 'INPUT') {
                        if (oldEl.type === 'checkbox' || oldEl.type === 'radio') {
                            oldEl.checked = newEl.hasAttribute('checked');
                        } else if (newEl.hasAttribute('value')) {
                            oldEl.value = newEl.getAttribute('value') || '';
                        }
                    } else if (oldEl.tagName === 'TEXTAREA') {
                        oldEl.value = newEl.textContent || '';
                    } else if (oldEl.tagName === 'SELECT') {
                        oldEl.selectedIndex = newEl.selectedIndex;
                    }
                }
            }
            function morphChildren(oldParent, newParent, activeEl) {
                var oldById = {};
                for (var k = 0; k < oldParent.children.length; k++) {
                    var ch = oldParent.children[k];
                    if (ch.id) oldById[ch.id] = ch;
                }
                var newNodes = Array.prototype.slice.call(newParent.childNodes);
                var cursor = oldParent.firstChild;
                for (var i = 0; i < newNodes.length; i++) {
                    var nNode = newNodes[i];
                    var matched = null;
                    if (nNode.nodeType === 1 && nNode.id && oldById[nNode.id]) {
                        matched = oldById[nNode.id];
                    } else {
                        while (cursor && cursor.nodeType === 1 && cursor.id && newParent.querySelector('#' + CSS.escape(cursor.id))) {
                            cursor = cursor.nextSibling;
                        }
                        if (cursor && cursor.nodeType === nNode.nodeType && (nNode.nodeType !== 1 || cursor.tagName === nNode.tagName)) {
                            matched = cursor;
                        }
                    }
                    if (matched) {
                        if (matched !== cursor) oldParent.insertBefore(matched, cursor);
                        cursor = matched.nextSibling;
                        if (nNode.nodeType === 3 || nNode.nodeType === 8) {
                            if (matched.nodeValue !== nNode.nodeValue) matched.nodeValue = nNode.nodeValue;
                        } else if (nNode.nodeType === 1) {
                            var sameIsland = matched.hasAttribute('data-pdu-island') &&
                                matched.getAttribute('data-pdu-src') === nNode.getAttribute('data-pdu-src') &&
                                matched.getAttribute('data-pdu-props') === nNode.getAttribute('data-pdu-props');
                            if (!sameIsland) {
                                syncNodeAttrs(matched, nNode, activeEl);
                                morphChildren(matched, nNode, activeEl);
                            }
                        }
                    } else {
                        oldParent.insertBefore(nNode.cloneNode(true), cursor);
                    }
                }
                while (cursor) {
                    var toRem = cursor;
                    cursor = cursor.nextSibling;
                    if (toRem.nodeType === 1 && toRem.hasAttribute && toRem.hasAttribute('data-pdu-preserve')) continue;
                    oldParent.removeChild(toRem);
                }
            }
            function morphHtmlIntoTarget(targetEl, htmlStr) {
                if (!targetEl) return;
                var activeEl = document.activeElement;
                var activeId = activeEl && activeEl.id ? activeEl.id : null;
                var selStart = null, selEnd = null;
                try {
                    if (activeEl && typeof activeEl.selectionStart === 'number') {
                        selStart = activeEl.selectionStart;
                        selEnd = activeEl.selectionEnd;
                    }
                } catch (e) {}
                var scrollTop = targetEl.scrollTop;
                var scrollLeft = targetEl.scrollLeft;

                var tpl = document.createElement('template');
                tpl.innerHTML = String(htmlStr || '');
                var frag = tpl.content;
                var oobNodes = frag.querySelectorAll('[hx-swap-oob]');
                for (var o = 0; o < oobNodes.length; o++) {
                    var oobEl = oobNodes[o];
                    if (oobEl.parentNode) oobEl.parentNode.removeChild(oobEl);
                    if (oobEl.id) {
                        var dest = document.getElementById(oobEl.id);
                        if (dest) {
                            oobEl.removeAttribute('hx-swap-oob');
                            dest.outerHTML = oobEl.outerHTML;
                        }
                    }
                }
                morphChildren(targetEl, frag, activeEl);
                targetEl.scrollTop = scrollTop;
                targetEl.scrollLeft = scrollLeft;
                if (activeEl && !document.contains(activeEl) && activeId) {
                    var restored = document.getElementById(activeId);
                    if (restored && restored.focus) {
                        try {
                            restored.focus({ preventScroll: true });
                            if (selStart !== null && restored.setSelectionRange) restored.setSelectionRange(selStart, selEnd);
                        } catch (e) {}
                    }
                } else if (activeEl && document.contains(activeEl) && selStart !== null && activeEl.setSelectionRange) {
                    try { activeEl.setSelectionRange(selStart, selEnd); } catch (e) {}
                }
            }
            window.PyDataUI.morphDom = morphHtmlIntoTarget;

            // 20. Built-in Zero-Round-Trip Rich Client Widgets (Combobox, Accordion, SortableList)
            function setAlpineStorePath(storePath, val) {
                if (!storePath || !window.Alpine || !window.Alpine.store) return;
                var store = window.Alpine.store('pdu');
                if (!store) return;
                var parts = storePath.split('.');
                if (parts.length === 2 && store[parts[0]] && typeof store[parts[0]] === 'object') {
                    store[parts[0]][parts[1]] = val;
                } else if (parts.length === 1) {
                    store[parts[0]] = val;
                }
            }
            function syncComboboxUi(box) {
                var hidden = box.querySelector('[data-pdu-cb-value]');
                var chips = box.querySelector('[data-pdu-cb-chips]');
                var labelEl = box.querySelector('[data-pdu-cb-label]');
                var isMulti = box.getAttribute('data-pdu-cb-multiple') === 'true';
                if (!hidden) return;
                var selected = [];
                if (isMulti) {
                    try { selected = JSON.parse(hidden.value || '[]'); } catch (e) { selected = []; }
                    if (!Array.isArray(selected)) selected = [];
                } else {
                    if (hidden.value) selected = [hidden.value];
                }
                var opts = box.querySelectorAll('[data-pdu-cb-option]');
                for (var i = 0; i < opts.length; i++) {
                    var v = opts[i].getAttribute('data-pdu-cb-option');
                    var isSel = selected.indexOf(v) !== -1;
                    opts[i].setAttribute('aria-selected', isSel ? 'true' : 'false');
                    opts[i].classList.toggle('font-semibold', isSel);
                    opts[i].classList.toggle('bg-muted', isSel);
                }
                if (labelEl && !isMulti) {
                    var ph = box.getAttribute('data-pdu-cb-placeholder') || 'Select...';
                    labelEl.textContent = selected.length ? selected[0] : ph;
                }
                if (chips && isMulti) {
                    chips.innerHTML = '';
                    for (var c = 0; c < selected.length; c++) {
                        var chip = document.createElement('span');
                        chip.className = 'inline-flex items-center gap-1 px-2 py-0.5 rounded-md text-xs bg-primary/10 text-primary font-medium';
                        chip.textContent = selected[c];
                        var rm = document.createElement('button');
                        rm.type = 'button';
                        rm.textContent = '×';
                        rm.className = 'hover:text-destructive font-bold cursor-pointer';
                        rm.setAttribute('data-pdu-cb-remove', selected[c]);
                        chip.appendChild(rm);
                        chips.appendChild(chip);
                    }
                }
            }
            function commitComboboxValue(box, newVal) {
                var hidden = box.querySelector('[data-pdu-cb-value]');
                var isMulti = box.getAttribute('data-pdu-cb-multiple') === 'true';
                if (!hidden) return;
                hidden.value = isMulti ? JSON.stringify(newVal) : String(newVal || '');
                syncComboboxUi(box);
                setAlpineStorePath(box.getAttribute('data-pdu-store-path'), isMulti ? newVal : hidden.value);
                hidden.dispatchEvent(new Event('input', { bubbles: true }));
                hidden.dispatchEvent(new Event('change', { bubbles: true }));
            }
            function syncSortableOrder(listEl) {
                var items = listEl.querySelectorAll('[data-pdu-sort-item]');
                var order = [];
                for (var i = 0; i < items.length; i++) {
                    order.push(items[i].getAttribute('data-pdu-sort-val') || items[i].textContent.trim());
                }
                var hidden = listEl.querySelector('[data-pdu-sort-value]');
                if (hidden) {
                    hidden.value = JSON.stringify(order);
                    hidden.dispatchEvent(new Event('input', { bubbles: true }));
                    hidden.dispatchEvent(new Event('change', { bubbles: true }));
                }
                setAlpineStorePath(listEl.getAttribute('data-pdu-store-path'), order);
                listEl.dispatchEvent(new CustomEvent('pdu:reordered', { detail: { order: order }, bubbles: true }));
            }
            function initRichClientWidgets(root) {
                var scope = root || document;
                var boxes = scope.querySelectorAll('[data-pdu-combobox]');
                for (var b = 0; b < boxes.length; b++) {
                    (function (box) {
                        if (box.__pduCbInit) return;
                        box.__pduCbInit = true;
                        syncComboboxUi(box);
                        var search = box.querySelector('[data-pdu-cb-search]');
                        if (search) {
                            search.addEventListener('input', function () {
                                var q = (search.value || '').toLowerCase();
                                var opts = box.querySelectorAll('[data-pdu-cb-option]');
                                for (var i = 0; i < opts.length; i++) {
                                    var txt = (opts[i].textContent || '').toLowerCase();
                                    opts[i].classList.toggle('hidden', q !== '' && txt.indexOf(q) === -1);
                                }
                            });
                        }
                    })(boxes[b]);
                }
                var sortLists = scope.querySelectorAll('[data-pdu-sortable]');
                for (var s = 0; s < sortLists.length; s++) {
                    (function (listEl) {
                        if (listEl.__pduSortInit) return;
                        listEl.__pduSortInit = true;
                        var dragItem = null;
                        listEl.addEventListener('dragstart', function (e) {
                            var it = e.target && e.target.closest ? e.target.closest('[data-pdu-sort-item]') : null;
                            if (!it) return;
                            dragItem = it;
                            it.classList.add('pdu-dragging');
                            if (e.dataTransfer) { e.dataTransfer.effectAllowed = 'move'; e.dataTransfer.setData('text/plain', ''); }
                        });
                        listEl.addEventListener('dragover', function (e) {
                            var over = e.target && e.target.closest ? e.target.closest('[data-pdu-sort-item]') : null;
                            if (!over || !dragItem || over === dragItem) return;
                            e.preventDefault();
                            var rect = over.getBoundingClientRect();
                            var after = (e.clientY - rect.top) > (rect.height / 2);
                            listEl.insertBefore(dragItem, after ? over.nextSibling : over);
                        });
                        listEl.addEventListener('dragend', function () {
                            if (dragItem) dragItem.classList.remove('pdu-dragging');
                            dragItem = null;
                            syncSortableOrder(listEl);
                        });
                    })(sortLists[s]);
                }
            }
            document.addEventListener('click', function (evt) {
                // Combobox toggle, option select, chip remove, outside close
                var rmChip = evt.target && evt.target.closest ? evt.target.closest('[data-pdu-cb-remove]') : null;
                if (rmChip) {
                    evt.preventDefault();
                    var box = rmChip.closest('[data-pdu-combobox]');
                    var valToRm = rmChip.getAttribute('data-pdu-cb-remove');
                    var h = box && box.querySelector('[data-pdu-cb-value]');
                    if (h) {
                        var arr = [];
                        try { arr = JSON.parse(h.value || '[]'); } catch (e) {}
                        commitComboboxValue(box, arr.filter(function (x) { return String(x) !== String(valToRm); }));
                    }
                    return;
                }
                var cbTrig = evt.target && evt.target.closest ? evt.target.closest('[data-pdu-cb-trigger]') : null;
                if (cbTrig) {
                    evt.preventDefault();
                    var box2 = cbTrig.closest('[data-pdu-combobox]');
                    var menu = box2 && box2.querySelector('[data-pdu-cb-menu]');
                    if (menu) menu.classList.toggle('hidden');
                    return;
                }
                var cbOpt = evt.target && evt.target.closest ? evt.target.closest('[data-pdu-cb-option]') : null;
                if (cbOpt) {
                    evt.preventDefault();
                    var box3 = cbOpt.closest('[data-pdu-combobox]');
                    var optVal = cbOpt.getAttribute('data-pdu-cb-option');
                    var isMulti = box3.getAttribute('data-pdu-cb-multiple') === 'true';
                    var h3 = box3.querySelector('[data-pdu-cb-value]');
                    if (isMulti) {
                        var cur = [];
                        try { cur = JSON.parse((h3 && h3.value) || '[]'); } catch (e) {}
                        var idx = cur.indexOf(optVal);
                        if (idx === -1) cur.push(optVal); else cur.splice(idx, 1);
                        commitComboboxValue(box3, cur);
                    } else {
                        commitComboboxValue(box3, optVal);
                        var m3 = box3.querySelector('[data-pdu-cb-menu]');
                        if (m3) m3.classList.add('hidden');
                    }
                    return;
                }
                if (!evt.target.closest || !evt.target.closest('[data-pdu-combobox]')) {
                    var openMenus = document.querySelectorAll('[data-pdu-combobox] [data-pdu-cb-menu]:not(.hidden)');
                    for (var om = 0; om < openMenus.length; om++) openMenus[om].classList.add('hidden');
                }
                // Accordion trigger
                var accTrig = evt.target && evt.target.closest ? evt.target.closest('[data-pdu-acc-trigger]') : null;
                if (accTrig) {
                    evt.preventDefault();
                    var accGroup = accTrig.closest('[data-pdu-accordion]');
                    var item = accTrig.closest('[data-pdu-acc-item]');
                    var panel = item && item.querySelector('[data-pdu-acc-panel]');
                    var allowMulti = accGroup && accGroup.getAttribute('data-pdu-accordion-multiple') === 'true';
                    if (panel) {
                        var willOpen = panel.classList.contains('hidden');
                        if (!allowMulti && accGroup && willOpen) {
                            var allPanels = accGroup.querySelectorAll('[data-pdu-acc-panel]');
                            var allTrigs = accGroup.querySelectorAll('[data-pdu-acc-trigger]');
                            for (var ap = 0; ap < allPanels.length; ap++) allPanels[ap].classList.add('hidden');
                            for (var at = 0; at < allTrigs.length; at++) allTrigs[at].setAttribute('aria-expanded', 'false');
                        }
                        panel.classList.toggle('hidden', !willOpen);
                        accTrig.setAttribute('aria-expanded', willOpen ? 'true' : 'false');
                    }
                    return;
                }
                // Sortable Move Up / Move Down buttons
                var moveUp = evt.target && evt.target.closest ? evt.target.closest('[data-pdu-sort-up]') : null;
                var moveDn = evt.target && evt.target.closest ? evt.target.closest('[data-pdu-sort-down]') : null;
                if (moveUp || moveDn) {
                    evt.preventDefault();
                    var btnEl = moveUp || moveDn;
                    var rowEl = btnEl.closest('[data-pdu-sort-item]');
                    var parentList = btnEl.closest('[data-pdu-sortable]');
                    if (rowEl && parentList) {
                        if (moveUp && rowEl.previousElementSibling && rowEl.previousElementSibling.hasAttribute('data-pdu-sort-item')) {
                            parentList.insertBefore(rowEl, rowEl.previousElementSibling);
                        } else if (moveDn && rowEl.nextElementSibling && rowEl.nextElementSibling.hasAttribute('data-pdu-sort-item')) {
                            parentList.insertBefore(rowEl.nextElementSibling, rowEl);
                        }
                        syncSortableOrder(parentList);
                    }
                    return;
                }
                // PromptChips 0ms fill + optional auto-submit
                var chipEl = evt.target && evt.target.closest ? evt.target.closest('[data-pdu-prompt-chip]') : null;
                if (chipEl) {
                    var chipText = chipEl.getAttribute('data-pdu-prompt-chip') || '';
                    var targetId = chipEl.getAttribute('data-pdu-chip-target') || '';
                    var submitId = chipEl.getAttribute('data-pdu-chip-submit') || '';
                    var autoSub = chipEl.getAttribute('data-pdu-chip-auto-submit') === 'true';
                    var inpEl = targetId ? document.getElementById(targetId) : null;
                    if (!inpEl) {
                        var scopeBox = chipEl.closest('[id^="chat-"], form, .pdu-card, main, body');
                        if (scopeBox) inpEl = scopeBox.querySelector('.chat-input, textarea, input[type="text"], input:not([type])');
                    }
                    if (inpEl) {
                        inpEl.value = chipText;
                        inpEl.dispatchEvent(new Event('input', { bubbles: true }));
                        inpEl.focus();
                    }
                    if (autoSub && !chipEl.hasAttribute('hx-post')) {
                        var subBtn = submitId ? document.getElementById(submitId) : null;
                        if (!subBtn) {
                            var scope2 = chipEl.closest('[id^="chat-"], form, main, body');
                            if (scope2) subBtn = scope2.querySelector('[id$="-send-btn"], button[type="submit"]');
                        }
                        if (subBtn) subBtn.click();
                    }
                    return;
                }
                // Live ThemePicker swatch & Dark-mode button
                var swatchBtn = evt.target && evt.target.closest ? evt.target.closest('[data-pdu-theme-swatch]') : null;
                if (swatchBtn && window.PyDataUI && window.PyDataUI.setPalette) {
                    window.PyDataUI.setPalette(swatchBtn.getAttribute('data-pdu-theme-swatch'));
                    return;
                }
                var modeToggleBtn = evt.target && evt.target.closest ? evt.target.closest('[data-pdu-theme-toggle]') : null;
                if (modeToggleBtn && !modeToggleBtn.getAttribute('onclick')) {
                    var htmlRoot = document.documentElement;
                    var nowDark = htmlRoot.classList.toggle('dark');
                    htmlRoot.setAttribute('data-theme', nowDark ? 'dark' : 'light');
                    try { localStorage.setItem('pdu-theme', nowDark ? 'dark' : 'light'); } catch (e) {}
                    if (window.PyDataUI && window.PyDataUI._reapplySavedPalette) {
                        window.PyDataUI._reapplySavedPalette();
                    }
                    return;
                }
            });

            // 21. Client-side 0ms Live ThemePicker + Stacked Toast API
            function readThemePickerData() {
                var el = document.getElementById('pdu-theme-picker-data');
                if (!el) return null;
                try { return JSON.parse(el.textContent || '{}'); } catch (e) { return null; }
            }
            function applyThemeVars(paletteName, opts) {
                var data = readThemePickerData();
                if (!data || !data.themes || !data.themes[paletteName]) return false;
                var info = data.themes[paletteName];
                var htmlEl = document.documentElement;
                if (!(opts && opts.preserveMode)) {
                    var wantDark = info.default_mode === 'dark';
                    htmlEl.classList.toggle('dark', wantDark);
                    htmlEl.setAttribute('data-theme', wantDark ? 'dark' : 'light');
                    try { localStorage.setItem('pdu-theme', wantDark ? 'dark' : 'light'); } catch (e) {}
                }
                var isDark = htmlEl.classList.contains('dark');
                var tokens = isDark ? (info.dark || {}) : (info.light || {});
                for (var k in tokens) {
                    if (Object.prototype.hasOwnProperty.call(tokens, k)) {
                        htmlEl.style.setProperty(k, tokens[k], 'important');
                    }
                }
                var surfName = info.surface_style || 'default';
                var surfCss = (data.surfaces && data.surfaces[surfName]) ? data.surfaces[surfName] : '';
                var styleTag = document.getElementById('pdu-theme-surface-live');
                if (!styleTag) {
                    styleTag = document.createElement('style');
                    styleTag.id = 'pdu-theme-surface-live';
                    document.head.appendChild(styleTag);
                }
                styleTag.textContent = surfCss;
                var btns = document.querySelectorAll('[data-pdu-theme-swatch]');
                for (var b = 0; b < btns.length; b++) {
                    btns[b].classList.toggle('active', btns[b].getAttribute('data-pdu-theme-swatch') === paletteName);
                }
                try { localStorage.setItem('pdu-palette', paletteName); } catch (e) {}
                window.dispatchEvent(new CustomEvent('pdu:theme-change', { detail: { palette: paletteName, mode: isDark ? 'dark' : 'light' } }));
                return true;
            }
            window.PyDataUI.setPalette = function (name) {
                return applyThemeVars(String(name || '').trim().toLowerCase(), { preserveMode: false });
            };
            window.PyDataUI._reapplySavedPalette = function () {
                try {
                    var cur = localStorage.getItem('pdu-palette');
                    if (cur) applyThemeVars(cur, { preserveMode: true });
                } catch (e) {}
            };
            window.PyDataUI.toast = function (message, opts) {
                var cfg = opts || {};
                var variant = cfg.variant || 'info';
                var duration = typeof cfg.duration === 'number' ? cfg.duration : 3200;
                var stack = document.getElementById('pdu-toast-stack');
                if (!stack) {
                    stack = document.createElement('div');
                    stack.id = 'pdu-toast-stack';
                    stack.className = 'pdu-toast-stack';
                    document.body.appendChild(stack);
                }
                var dotColors = { success: '#10b981', error: '#ef4444', warning: '#f59e0b', info: 'var(--pdu-color-primary, #3b82f6)' };
                var el = document.createElement('div');
                el.className = 'pdu-toast pdu-toast-' + variant;
                el.setAttribute('role', 'status');
                var dot = document.createElement('span');
                dot.className = 'inline-block w-2 h-2 rounded-full shrink-0';
                dot.style.backgroundColor = dotColors[variant] || dotColors.info;
                var txt = document.createElement('div');
                txt.className = 'pdu-toast-message text-sm font-medium';
                txt.textContent = String(message || '');
                var cls = document.createElement('button');
                cls.type = 'button';
                cls.className = 'pdu-toast-close';
                cls.setAttribute('aria-label', 'Dismiss notification');
                cls.innerHTML = '&times;';
                cls.onclick = function () { el.remove(); };
                el.appendChild(dot);
                el.appendChild(txt);
                el.appendChild(cls);
                stack.appendChild(el);
                if (duration > 0) {
                    setTimeout(function () { if (el.parentNode) el.remove(); }, duration);
                }
                return el;
            };
            (function restoreInitialPalette() {
                if (!document.getElementById('pdu-theme-picker-data')) return;
                try {
                    var savedPal = localStorage.getItem('pdu-palette');
                    if (savedPal) applyThemeVars(savedPal, { preserveMode: true });
                } catch (e) {}
            })();
            initRichClientWidgets(document);

            function syncActiveNav(activeLink, href) {
                var navLinks = document.querySelectorAll('a[data-pdu-active-class]');
                if (!navLinks.length) {
                    if (activeLink) {
                        var current = document.querySelectorAll('a[aria-current="page"]');
                        for (var c = 0; c < current.length; c++) {
                            if (current[c] !== activeLink) current[c].removeAttribute('aria-current');
                        }
                        activeLink.setAttribute('aria-current', 'page');
                    }
                    return;
                }
                for (var i = 0; i < navLinks.length; i++) {
                    var el = navLinks[i];
                    var isActive = activeLink ? el === activeLink : (!!href && el.getAttribute('href') === href);
                    var activeCls = el.getAttribute('data-pdu-active-class') || '';
                    var inactiveCls = el.getAttribute('data-pdu-inactive-class') || '';
                    var removeCls = isActive ? inactiveCls : activeCls;
                    var addCls = isActive ? activeCls : inactiveCls;
                    removeCls.split(/\s+/).forEach(function (cls) { if (cls) el.classList.remove(cls); });
                    addCls.split(/\s+/).forEach(function (cls) { if (cls) el.classList.add(cls); });
                    if (isActive) el.setAttribute('aria-current', 'page');
                    else el.removeAttribute('aria-current');
                }
            }

            function performInstantNav(link, href, html, targetSel, selectSel, opts) {
                opts = opts || {};
                var doc;
                try {
                    doc = new DOMParser().parseFromString(html, 'text/html');
                } catch (e) {
                    window.location.assign(href);
                    return;
                }
                var newTarget = null;
                var target = null;
                try { newTarget = doc.querySelector(selectSel); } catch (e) {}
                try { target = document.querySelector(targetSel); } catch (e) {}
                if (!newTarget || !target) {
                    window.location.assign(href);
                    return;
                }
                prefetchCache.delete(href);
                if (link) startTopLoader(link);
                var commit = function () {
                    try { syncNodeAttrs(target, newTarget, document.activeElement); } catch (e) {}
                    morphHtmlIntoTarget(target, newTarget.innerHTML);
                    if (doc.title) document.title = doc.title;
                    if (!opts.skipHistory) {
                        var replaceUrl = !!(link && link.getAttribute('hx-replace-url') === 'true');
                        try {
                            var state = { pduInstant: true, target: targetSel, select: selectSel };
                            if (replaceUrl) history.replaceState(state, '', href);
                            else history.pushState(state, '', href);
                        } catch (e) {}
                    }
                    if (!opts.skipActive) syncActiveNav(link, href);
                    if (link && link.getAttribute('data-pdu-scroll') === 'top') {
                        window.scrollTo({ top: 0, behavior: 'auto' });
                    }
                    if (window.htmx && window.htmx.process) window.htmx.process(target);
                    mountPduIslands(target);
                    bindSchemaForms(target);
                    if (typeof restoreDeclarativeTabs === 'function') restoreDeclarativeTabs(target);
                    initRichClientWidgets(target);
                    if (window.PyDataUI && window.PyDataUI.syncPlotlySpecs) window.PyDataUI.syncPlotlySpecs(target);
                    document.dispatchEvent(new CustomEvent('pdu:instantnav', {
                        detail: { url: href, link: link, history: !opts.skipHistory }
                    }));
                    if (link) doneTopLoader(link);
                };
                if (isViewTransitionsEnabled() && typeof document.startViewTransition === 'function') {
                    try { document.startViewTransition(commit); } catch (e) { commit(); }
                } else {
                    commit();
                }
            }

            document.addEventListener('click', function (evt) {
                if (!isInstantNavEnabled()) return;
                if (evt.defaultPrevented || evt.button !== 0 || evt.metaKey || evt.ctrlKey || evt.shiftKey || evt.altKey) return;
                var link = evt.target && evt.target.closest ? evt.target.closest('a[href]') : null;
                if (!link) return;
                if (link.hasAttribute('download') || link.getAttribute('target') === '_blank') return;
                if (link.getAttribute('data-pdu-instant-nav') === 'false') return;
                if (link.closest('[data-pdu-silent="true"]') || link.closest('[hx-boost="false"]')) return;
                if (link.getAttribute('data-pdu-prefetch') === 'false') return;
                var targetSel = link.getAttribute('hx-target');
                if (!targetSel) return;
                var selectSel = link.getAttribute('hx-select') || targetSel;
                var href = link.getAttribute('href') || '';
                if (!href || href.charAt(0) !== '/' || href.indexOf('//') === 0) return;
                var cached = prefetchCacheGet(href);
                if (!cached) return;
                evt.preventDefault();
                evt.stopPropagation();
                performInstantNav(link, href, cached.html, targetSel, selectSel);
            }, true);

            window.addEventListener('popstate', function (evt) {
                if (!isInstantNavEnabled()) return;
                var state = evt.state;
                if (!state || !state.pduInstant || !state.target) return;
                var href = window.location.pathname + window.location.search;
                startTopLoader(null);
                fetch(href, {
                    credentials: 'same-origin',
                    headers: { 'HX-Request': 'true', 'HX-Boosted': 'true' }
                }).then(function (resp) {
                    return resp && resp.ok ? resp.text() : null;
                }).then(function (html) {
                    if (!html) { window.location.reload(); return; }
                    performInstantNav(null, href, html, state.target, state.select || state.target, {
                        skipHistory: true
                    });
                    doneTopLoader(null);
                }).catch(function () {
                    window.location.reload();
                });
            });

            document.body.addEventListener('htmx:beforeRequest', function (evt) {
                var cfg = evt.detail && evt.detail.requestConfig;
                var elt = cfg && cfg.elt;
                var formEl = elt ? (elt.tagName === 'FORM' ? elt : (elt.closest && elt.closest('form[data-pdu-schema]'))) : null;
                if (formEl && formEl.hasAttribute('data-pdu-schema') && !validatePduForm(formEl)) {
                    evt.preventDefault();
                    return;
                }
                var verb = cfg && String(cfg.verb || 'get').toUpperCase();
                if (typeof navigator !== 'undefined' && navigator.onLine === false && verb !== 'GET' && isOfflineQueueEnabled(elt)) {
                    evt.preventDefault();
                    enqueueOfflineAction(cfg);
                    return;
                }
                var isSilent = elt && elt.closest && elt.closest('[data-pdu-silent="true"]');
                if (!isSilent) startTopLoader(elt);
            });
            document.body.addEventListener('htmx:afterRequest', function (evt) {
                var elt = evt.detail && (evt.detail.elt || (evt.detail.requestConfig && evt.detail.requestConfig.elt));
                var isSilent = elt && elt.closest && elt.closest('[data-pdu-silent="true"]');
                if (!isSilent) doneTopLoader(elt);
            });
            document.body.addEventListener('htmx:responseError', function (evt) {
                var elt = evt.detail && (evt.detail.elt || (evt.detail.requestConfig && evt.detail.requestConfig.elt));
                doneTopLoader(elt);
            });
            document.body.addEventListener('htmx:sendError', function (evt) {
                var cfg = evt.detail && evt.detail.requestConfig;
                var elt = cfg && cfg.elt;
                doneTopLoader(elt);
                var verb = cfg && String(cfg.verb || 'get').toUpperCase();
                if (verb !== 'GET' && isOfflineQueueEnabled(elt)) {
                    enqueueOfflineAction(cfg);
                }
            });

            document.body.addEventListener('htmx:afterSettle', function (evt) {
                var elt = evt.detail && (evt.detail.elt || (evt.detail.requestConfig && evt.detail.requestConfig.elt));
                if (elt && elt.getAttribute && elt.getAttribute('data-pdu-scroll') === 'top') {
                    window.scrollTo({ top: 0, behavior: 'auto' });
                }
                var tgt = (evt.detail && evt.detail.target) || document;
                mountPduIslands(tgt);
                bindSchemaForms(tgt);
                if (typeof restoreDeclarativeTabs === 'function') restoreDeclarativeTabs(tgt);
                initRichClientWidgets(tgt);
            });

            document.body.addEventListener('htmx:beforeSwap', function (evt) {
                var elt = evt.detail && evt.detail.requestConfig && evt.detail.requestConfig.elt;
                var selectAttr = elt && elt.getAttribute ? elt.getAttribute('hx-select') : null;
                var isPersistentTarget = selectAttr === '#pdu-dx-main' || (selectAttr && selectAttr.indexOf('#pdu-outlet-') === 0);
                if (isPersistentTarget && evt.detail.serverResponse) {
                    var targetId = selectAttr.slice(1);
                    var hasTarget = evt.detail.serverResponse.indexOf("id='" + targetId + "'") !== -1 ||
                                    evt.detail.serverResponse.indexOf('id="' + targetId + '"') !== -1;
                    if (!hasTarget) {
                        var rootEl = document.getElementById('pdu-root');
                        if (rootEl) {
                            evt.detail.target = rootEl;
                            if (isMorphEnabled()) {
                                morphHtmlIntoTarget(rootEl, evt.detail.serverResponse);
                            } else {
                                rootEl.innerHTML = evt.detail.serverResponse;
                            }
                            evt.detail.shouldSwap = false;
                            return;
                        }
                    }
                }
                var xhr = evt.detail && evt.detail.xhr;
                var reswap = xhr && xhr.getResponseHeader ? String(xhr.getResponseHeader('HX-Reswap') || '').trim().toLowerCase() : '';
                var hxSwapAttr = elt && elt.getAttribute ? String(elt.getAttribute('hx-swap') || 'innerHTML').trim().toLowerCase() : 'innerHTML';
                var swapMode = (reswap || hxSwapAttr).split(' ')[0];
                var htmlResp = evt.detail && evt.detail.serverResponse;
                var tgtEl = evt.detail && evt.detail.target;
                if (
                    isMorphEnabled() &&
                    evt.detail.shouldSwap !== false &&
                    !evt.detail.isError &&
                    tgtEl &&
                    htmlResp &&
                    (!swapMode || swapMode === 'innerhtml') &&
                    !tgtEl.hasAttribute('data-pdu-no-morph') &&
                    htmlResp.indexOf('pdu-error-boundary') === -1 &&
                    htmlResp.indexOf('<html') === -1
                ) {
                    morphHtmlIntoTarget(tgtEl, htmlResp);
                    if (window.htmx && window.htmx.process) window.htmx.process(tgtEl);
                    mountPduIslands(tgtEl);
                    bindSchemaForms(tgtEl);
                    if (typeof restoreDeclarativeTabs === 'function') restoreDeclarativeTabs(tgtEl);
                    initRichClientWidgets(tgtEl);
                    evt.detail.shouldSwap = false;
                }
            });
        }
    });
})();
