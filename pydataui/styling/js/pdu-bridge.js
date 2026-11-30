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

    ready(function () {
        window.PyDataUI.syncPlotlySpecs(document);
    });
})();
