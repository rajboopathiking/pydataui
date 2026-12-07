# CHANGELOG

## [2.26.1] - 2026-12-07 - Track 1 Live ThemePicker Cascade Fix & `pdu.empty_state()`

- **Track 1 `ThemePicker` `!important` CSS Variable Override (`pdu-bridge.js`)**: Fixed `window.PyDataUI.setPalette()` setting inline CSS custom properties with `'important'` priority so switching presets dynamically on Track 1 (`_resolve_theme_css` `!important` blocks) immediately transforms backgrounds, cards, borders, and primary accents in `0 ms`.
- **Track 1 `pdu.empty_state()` (`dx.py`, `pydataui/__init__.py`)**: Added `pdu.empty_state(title=..., description=..., preset=...)` cleanly alongside Streamlit's `pdu.empty()` container placeholder and updated the `docs/CUSTOMIZATION.md` example.

## [2.26.0] - 2026-12-07 - 10 New Modern UI Themes (52 Total), High-Appeal UI Primitives & Visual Polish

- **10 Additional Modern UI Studio Themes (`pydataui/styling/theme.py`, `docs/CUSTOMIZATION.md`)**:
  - Added `raycast`, `cursor`, `notion`, `figma`, `openai`, `perplexity`, `arc` (`glass`), `mintlify`, `monokai`, and `cyber_neo` (`brutalist`) — expanding PyDataUI to **32 curated studio themes (`52` built-in themes total)** across Track 1 (`pdu.set_page_config(theme=...)`) & Track 2 (`App(theme=...)` / `App(palette=...)`), with fresh headless Chromium screenshots (`theme_modern_collage.png`, `ui_showcase_components.png`, and individual PNGs).
- **High-Appeal UI Primitives & 0 ms Live `ThemePicker` (`pydataui/components/`, `dx.py`, `pdu-bridge.js`)**:
  - Added interactive **`ThemePicker` / `pdu.theme_picker()`** (`window.PyDataUI.setPalette`) for instant `0 ms` client-side theme switching with `localStorage` (`pdu-palette` / `pdu-theme`) persistence and live surface CSS swapping (`brutalist`, `glass`, `elevated`).
  - Added **`BentoGrid` / `BentoCard`** (`pdu.bento_grid` / `pdu.bento_card`), **`ThinkingBlock`** (`pdu.thinking`), **`PromptChips`** (`pdu.prompt_chips`), Track 1 **`pdu.command_palette()`** (`⌘K` spotlight trigger + dialog), built-in minimalist SVG vector presets for **`Empty(preset="search" | "inbox" | "folder" | "chart")`** (`pydataui/components/feedback.py`), and a theme-aware copyable **`JSONViewer`** (`pydataui/components/data_science.py`).
  - Replaced emoji `🌓` in **`pdu.theme_toggle()`** with crisp adaptive Sun/Moon inline SVGs and added **`window.PyDataUI.toast()`** stacked notifications.
- **Visual & Mobile Polish Fixes (`pydataui/styling/css/pydataui.css`, `overlay.py`, `navigation.py`, `dx.py`)**:
  - Fixed `Breadcrumb` double `/` separator bug by removing the duplicate CSS `::after` rule.
  - Added active underline rules for `.pdu-tabs-nav` / `.pdu-tab-btn.pdu-tab-active` in `pydataui.css` and wired `.pdu-tabs-nav` on Track 1 `pdu.tabs(variant="line")`.
  - Fixed `.hidden` display override order in `pydataui.css` so offline modals/dialogs/toggles (`flex ... hidden`) remain hidden until toggled open.
  - Updated `Modal` & `Drawer` inline styles (`overlay.py`) to inherit `--pdu-color-card`, `--radius`, `--pdu-shadow-card`, and `--pdu-border-w` cleanly.
  - Added null-safe Toast DOM dismissal and responsive mobile drawer collapse (`pdu-dx-mobile-toggle` + `.pdu-dx-sidebar`) in `_ProceduralPageLayout`.

## [2.25.0] - 2026-12-07 - Popular Frontend Themes (GitDiagram Neo-Brutalist, SaaS Flagships, Glassmorphism & Surface Profiles)

- **12 Popular Frontend Themes & Surface Style Profiles (`pydataui/styling/theme.py`, `templates.py`, `dx.py`, `docs/CUSTOMIZATION.md`)**:
  - Added **GitDiagram-inspired Neo-Brutalist themes** (`gitdiagram`, `neo_lime`, `neo_amber`, `neo_sky`), **Silicon Valley SaaS flagships** (`vercel`, `linear`, `stripe`, `supabase`), **classic developer themes** (`catppuccin`, `tokyo_night`, `dracula`), and **VisionOS-style frosted glass** (`aurora_glass`) — expanding PyDataUI to **22 curated studio themes (42 built-in themes total)** across Track 1 & Track 2.
  - Added structural **surface profiles** (`brutalist` with `2.5px` ink borders + `6px 6px 0` offset shadows & press animations, `elevated` multi-stop fintech shadows, and `glass` with mesh backdrop + `backdrop-filter: blur(18px)`), plus adaptive `dark_primary` / `dark_primary_fg` tokens for monochrome and bright pastel CTAs.
  - Added full real headless Chromium screenshot documentation in `docs/CUSTOMIZATION.md` (`docs/assets/themes/theme_popular_collage.png` + individual theme screenshots).

## [2.24.0] - 2026-12-06 - Instant Prefetched Navigation & Client Inspector

- **Instant Prefetched Navigation (`pydataui/config.py`, `compiler/renderer.py`, `dx.py`, `pdu-bridge.js`)**:
  - Page HTML is `Cache-Control: no-store`, so the previous `<link rel="prefetch">` hint could never be reused on navigation. The bridge now keeps an in-memory HTML cache (30 s TTL, 40 entries) filled on hover/focus/idle for `data-pdu-prefetch="true"` links and `hx-boost` pages.
  - Clicking a prefetched `pdu.page_link()` / `pdu.outlet_link()` swaps the target instantly with the existing focus/scroll-preserving morph, updates history, title and active link, re-initialises islands/widgets/HTMX, and falls back to a normal htmx request on a cache miss.
  - `popstate` restores client-navigation history via a background fetch; `view_transitions=True` wraps swaps in `document.startViewTransition`.
  - Opt out with `App(instant_nav=False)` / `pdu.set_page_config(instant_nav=False)` or per link with `data-pdu-instant-nav="false"`.
- **Client Inspector & Time Travel (`pydataui/config.py`, `dx.py`, `compiler/renderer.py`, `pdu-bridge.js`)**:
  - `App(client_inspector=True)` or `pdu.set_page_config(client_inspector=True)` mounts a floating inspector for the Alpine `$store.pdu`: live JSON, editable store, snapshots, one-click restore/reset, and an htmx/navigation/offline event log.
  - Purely client-side and opt-in; keep it disabled in production.

## [2.23.0] - 2026-12-06 - Client-First Zero-Round-Trip Reactivity, DOM Morphing, Next.js Top Loader & 10 Curated Claude/Editorial Themes

- **Pydantic -> 0 ms Client Form Validation (`pydataui/client_runtime.py`, `pydataui/dx.py`, `pydataui/db.py`, `pdu-bridge.js`)**:
  - Added automatic constraint extraction (`required`, `minlength`, `maxlength`, `min`, `max`, `exclusive_min`/`exclusive_max`, `step`, `pattern`, `email`/`url`) onto form inputs and `data-pdu-schema` across `pdu.form(..., schema=...)`, `Form(..., schema=...)`, and `/admin` forms so invalid submissions abort in the browser with `0` round-trips.
- **Extended `ClientState` Lists, `@client_computed` & `client_list()` (`pydataui/client_runtime.py`, `pydataui/__init__.py`)**:
  - Added Track 2 `ClientState` list mutations (`.append()`, `.push()`, `.append_from()`, `.remove()`, `.remove_at()`, `.clear()`, `.each()`), arithmetic/indexing/ternary helpers (`+`, `-`, `*`, `/`, `[key]`, `.trim()`, `.format()`, `.when()`), `@client_computed`, and `<template x-for>` `client_list()`.
- **Focus/Scroll-Preserving DOM Morphing & Next.js-Style Top Loading Bar (`pydataui/config.py`, `renderer.py`, `templates.py`, `pdu-bridge.js`, `dx.py`)**:
  - Enabled `dom_morph=True` (`window.PyDataUI.morphDom`) across HTMX `innerHTML` swaps to keep focused inputs, cursor selection, scroll offsets, and mounted islands intact.
  - Enabled `loading_bar=True` (`#pdu-top-loader`) across both Track 1 & Track 2 page navigations and fetches while automatically ignoring `[data-pdu-silent="true"]` polling fragments (`@pdu.fragment(run_every=...)`).
- **Built-In Zero-Round-Trip Rich Widgets (`pydataui/components/forms.py`, `navigation.py`, `data_display.py`, `dx.py`)**:
  - Added `Combobox` / `pdu.combobox` (single & multi-select searchable chips), `Accordion` + `AccordionItem` / `pdu.accordion`, and `SortableList` / `pdu.sortable_list` (HTML5 drag + accessible Up/Down buttons).
- **Claude Classical Editorial & 10 Curated Studio Themes (`pydataui/styling/theme.py`, `templates.py`, `dx.py`, `docs/CUSTOMIZATION.md`)**:
  - Added `claude` (warm parchment `#FAF9F5`, terracotta coral `#D97757`, classical serif headings, plus warm obsidian dark mode) and 9 matching editorial, retro, and modern themes (`claude_retro`, `paperback`, `matcha`, `espresso`, `nordic`, `lavender`, `bauhaus`, `sunset_retro`, `midnight_ink`) across Track 1 & Track 2, alongside rendered screenshots in `docs/assets/themes/`.
- **Payload Slimming & Server Micro-Swaps (`pydataui/app.py`, `session.py`, `renderer.py`)**:
  - Added `@app.fragment` fast-path, `partial_re_render=True` OOB leaf patching, `_fast_clone` session snapshots, `tailwind_cdn=False` opt-out, and pre-compressed gzip caching in `/_pdu/static/`.

## [2.22.2] - 2026-12-03 - Lightweight Packaging Trim & Consolidated Release `2.22.2`

- **Lighter Base Install (`pyproject.toml`, `MANIFEST.in`)**:
  - Moved `rich>=12.0.0` (and its ~5.87 MB unpacked `Pygments`/`markdown-it-py` transitive tree) from core `dependencies` to the optional `[tui]` / `[all]` extras (`pip install "pydataui[tui]"`). `pydataui.tui` already falls back cleanly to ASCII output when `rich` is absent.
  - Added `MANIFEST.in` (`prune tests`) so the PyPI source archive (`.tar.gz`) contains only the `pydataui` package and packaging metadata without `tests/`.
- **Consolidated `2.22.2` Release (`2.22.2 > 2.2.3 > 2.2.2`)**:
  - Ships all `v2.2.2` platform + DX hardening features and the `v2.2.3` zero-`python-multipart` Admin/AI form parsing fix cleanly under version `2.22.2`.

## [2.2.3] - 2026-12-02 - Zero-Dependency Admin & AI Stream Form Parsing Fix

- **Zero-`python-multipart` Admin & AI Form Parsing (`pydataui/db.py`, `pydataui/ai.py`)**:
  - Replaced Starlette's `await request.form()` (which requires optional `python-multipart` on fresh `pip install pydataui` environments) with PyDataUI's built-in pure-Python `RequestContext.form()` parser across `/admin/{table}/create`, `/update`, `/delete`, and AI SSE form POST fallback.

## [2.2.2] - 2026-12-02 - DX-First Runtime Hardening, Offline Queue, Zero-Build Inline JS & Canvas Islands, Self-Benchmark CLI & Architectural Limits Docs

PyDataUI `2.2.2` builds on the `2.2.0` platform release with runtime concurrency fixes, offline/JS developer ergonomics, and full architectural transparency:

- **Per-Session Locking & Async Event Thread Offloading (`pydataui/session.py`, `pydataui/app.py`)**:
  - Updated `SessionManager` (`_lock_for(session_id)`) so external DB/Redis session I/O locks per session instead of serializing unrelated users behind a single worker lock.
  - Changed `POST /_pdu/event/{state_name}/{method_name}` to `async def` executing synchronous handlers cleanly via `asyncio.to_thread(...)`, preventing sync event handlers from stalling concurrent SSE streams, WebSockets, or `/_pdu/health`.
- **Opt-In Offline Mutation Queue & Enhanced Service Worker (`pydataui/config.py`, `pydataui/styling/js/pdu-bridge.js`, `pydataui/dx.py`)**:
  - Added `AppConfig.offline_queue` + `pdu.offline_banner()` to capture failed/offline non-GET HTMX requests in `localStorage`, refresh `/_pdu/csrf`, and replay queued actions FIFO on reconnect.
  - Enhanced `/_pdu/sw.js` to cache `/_pdu/static/`, `/_pdu/island/`, and `/static/` assets and provide network-first GET fallback when `offline=True` or `offline_queue=True`.
- **Zero-Build `@pdu.island(inline_js=...)`, Built-in `pdu.canvas()`, & `pydataui add island` (`pydataui/islands.py`, `pydataui/cli/add.py`)**:
  - Added `@pdu.island(..., inline_js=...)` serving validated inline ES modules from `/_pdu/island/<slug>.js` with ETag caching without `npm` or Vite.
  - Added `CanvasBoard` / `pdu.canvas()` 60–120 FPS pointer-events HTML5 canvas island and `pydataui add island <Name>` React/Vite scaffold CLI.
- **Built-In `pydataui bench` CLI, Inspector Guardrails & Capabilities/Limits Docs (`pydataui/cli/bench.py`, `docs/CAPABILITIES_AND_LIMITATIONS.md`)**:
  - Added `pydataui bench [file]` reporting real ASGI throughput, `p50`/`p95`/`p99` latency, Python `tracemalloc` heap delta, and two-client session isolation verification.
  - Added `slow_handler_warn_ms` and `session_warn_bytes` runtime guardrail warnings surfaced in `/_pdu/inspector` and `/_pdu/inspector.json`.
  - Documented implemented features, partial boundaries, and architecturally impossible/out-of-scope behaviors in `docs/CAPABILITIES_AND_LIMITATIONS.md`.

## [2.2.0] - 2026-12-02 - Next-Level Platform Release: ORM/Admin, OAuth2/Magic Links, AI SSE Streaming, Distributed Redis, Typed JS Islands & Cron/Inspector

PyDataUI `2.2.0` elevates the pure-Python full-stack platform across all six enterprise & AI workflow pillars:

- **1. Declarative Schema Models, Additive Migrations & Auto-Admin CRUD (`pydataui/db.py`, `pydataui db migrate`)**:
  - Added `pdu.Model` (Pydantic-backed SQL schemas), `TableRepository`, idempotent `migrate_models()` (with automatic `ALTER TABLE ADD COLUMN`), and `app.admin(*models)` / `pdu.admin(*models)` mounting RBAC + CSRF-protected list/create/edit/delete HTML + CSV export routes under `/admin`.
- **2. Zero-Config OAuth2 / OIDC Social Login + Passwordless Magic Links (`pydataui/auth/oauth.py`, `AuthManager`, `LoginPage`)**:
  - Added `GitHubOAuth`, `GoogleOAuth`, `OIDCProvider`, and custom `OAuthProvider`, plus `app.enable_oauth(...)`, `/_pdu/auth/oauth/{provider}` & `/callback` with CSRF state & session rotation, single-use `issue_magic_link()` (`/ _pdu/auth/magic`), and automatic OAuth buttons on `LoginPage`.
- **3. Streaming AI Tokens, Tool Calls, Citations & Live Interactive Widgets (`pydataui/ai.py`)**:
  - Added `StreamChat` / `pdu.stream_chat()`, `@app.ai_stream()` / `@pdu.ai_stream()`, and structured event constructors (`ai_token`, `ai_tool_call`, `ai_component`, `ai_citation`) over SSE with live HTML widget hydration and `AbortController` stop support.
- **4. Distributed Multi-Instance Redis Backend (`pydataui/redis_backend.py`)**:
  - Added optional Redis adapters (`storage="redis://..."` / `cache_url="redis://..."`) with `RedisSessionStore` (`_version` CAS + TTL), `RedisAuthStore` (lockout TTL + `jti` revocation), `RedisSharedCache` (distributed ISR + tag invalidation + resized image cache), and `ChannelHub.bind_redis()` pub/sub.
- **5. Typed `@pdu.island` JS/React Bridge & Vite Build Hook (`pydataui/islands.py`, `pdu-bridge.js`, `pydataui build`)**:
  - Added `@pdu.island` / `IslandComponent` enforcing Pydantic prop validation before rendering `data-pdu-island` / `data-pdu-props`, automatic lazy ESM mounting on load and `htmx:afterSettle`, and automatic `npx vite build` bundling inside `pydataui build` when `islands/` + `package.json` exist.
- **6. Built-In Async `@app.cron` Scheduler & Live Dev Inspector (`pydataui/cron.py`, `/_pdu/inspector`)**:
  - Added `@app.cron` / `@pdu.cron` supporting intervals and 5-field cron expressions (`*/5 * * * *`, `@daily`), FastAPI startup/shutdown lifecycle integration, recent request trace ring buffer, and debug-gated `/_pdu/inspector` + `/_pdu/inspector.json` (`404` when `debug=False` and `reload=False`).

## [2.1.2] - 2026-12-02 - PyDataUI v2: Dynamic FS Routes, Nested Layouts, Error Boundaries, i18n, On-Demand ISR, Draft Mode, Static Export, PPR, Progressive Forms, OG Cards, Fonts & Optimistic UI

PyDataUI `2.1.2` implements all remaining pure-Python Next.js App Router parity capabilities with zero Node.js required:

- **1. Dynamic File-System Segments & Path Param Coercion (`pages/[slug].py`, `pages/[...catchall].py`)**:
  - Updated `pydataui/routing.py` (`fs_path_to_route`) and `App.discover_pages()` to walk nested subdirectories, support `[slug]` / `[...path]` / `(group)` segments, and automatically coerce and inject `request.path_params` into page handler kwargs.
- **2. Directory `_layout.py` Inheritance & Chained Layouts**:
  - Automatically chains ancestor `pages/**/_layout.py` wrappers and explicit `layout=` handlers around nested routes.
- **3. Custom Styled `404` & `500` Boundaries (`@pdu.not_found`, `@pdu.error_page`, `not_found.py`, `error.py`)**:
  - Renders full-shell HTML error boundaries for browser requests while keeping JSON 404/500 responses intact on `/api/` and `/_pdu/` routes.
- **4. Built-in i18n Sub-Path Routing & Locale Negotiation**:
  - Added `AppConfig.locales`, `default_locale`, `translations`, `pdu.get_locale()`, `pdu.t(...)`, dynamic `<html lang="...">`, `?lang=` / cookie / `Accept-Language` resolution, and automatic `/{locale}/...` routes.
- **5. On-Demand ISR Invalidation (`pdu.revalidate_path`, `pdu.revalidate_tag`)**:
  - Added `tags=` on `@static_page` plus atomic disk timestamp invalidation so multi-worker ISR caches purge immediately across workers.
- **6. Signed Draft / CMS Preview Mode (`pdu.enable_draft_mode`, `pdu.disable_draft_mode`, `pdu.is_draft_mode`)**:
  - Bypass cached ISR/static HTML cleanly with an HMAC-signed `pdu-draft` HttpOnly cookie.
- **7. Static Site Export (`pydataui build --export`, `app.export_static()`)**:
  - Exports `@static_page` HTML routes, `/sitemap.xml`, `/robots.txt`, compiled CSS, and bundled assets into standalone static files.
- **8. CDN-Cacheable Public Shells / Partial Prerendering (`cache_shell=True` / seconds)**:
  - Omits `Set-Cookie` and emits `Cache-Control: public, s-maxage=...` + `X-PyDataUI-PPR: shell` for anonymous public GETs while streaming dynamic slots via `pdu.suspense`.
- **9. Progressive Non-JS Form POST + 303 PRG + Pydantic Validation (`schema=MyModel`, `pdu.get_form_errors`)**:
  - Added hidden `csrf_token` + form CSRF validation in `middleware/security.py`, 303 Post/Redirect/Get for standard `<form method="POST">` submissions, and automatic field-level Pydantic `ValidationError` capture in `pdu.form()`.
- **10. Dynamic Per-Page `metadata=fn` & `/_pdu/og` OpenGraph Card Endpoint**:
  - Injects dynamic per-request SEO/OG `<meta>` tags on `@pdu.page(..., metadata=fn)` and serves 1200x630 PNG/SVG preview cards via `pdu.og_image_url(...)` / `/_pdu/og`.
- **11. Self-Hosted Fonts (`pdu.font()`) + Native CSS View Transitions (`view_transitions=True`, `transition=True`)**:
  - Emits `<link rel="preload" as="font">`, `@font-face`, `--pdu-font-sans`, `@view-transition { navigation: auto; }`, and HTMX view transitions (`outerHTML transition:true`).
- **12. App-Root CSS Auto-Discovery & Critical CSS Inlining (`inline_css=True`)**:
  - Resolves `static/app.css` relative to `PYDATAUI_APP_FILE` and `static_dir` as well as CWD, and optionally inlines critical CSS into `<style data-pdu-critical="1">`.
- **13. Declarative Optimistic UI (`optimistic=...`)**:
  - Components emit `data-pdu-optimistic` metadata handled by `pdu-bridge.js` on `htmx:beforeRequest` with automatic rollback on `htmx:responseError` / `htmx:sendError`.
- **14. Route-Segment `loading.py`, `pdu.outlet()` Layout Injection, Per-Request Memoization & Navigation Polishes**:
  - Added automatic `pages/**/loading.py` wrapping via streaming `pdu.suspense()`, plus clean procedural `_layout.py` child injection into `pdu.outlet(...)`.
  - Added `@pdu.request_cache` (per-request sync/async deduplication), `pdu.abort_not_found()` (`NotFoundSignal` -> custom 404), and `pdu.redirect()` (307 / `HX-Redirect`).
  - Added `static_params=` on `@app.static_page` / `@pdu.static_page` (for dynamic `/sitemap.xml` & `export_static()`), `placeholder="blur"` + `blur_data_url` on `Image`, `{param}` exclusion in auto-generated `navigation()` / `Sidebar.from_app()`, and `scroll=True` (`data-pdu-scroll="top"`) on `page_link` / `outlet_link`.
- **15. Essential Production Parity (Routing, Middleware, SEO, LCP Media, Zero-FOUC & Server DX)**:
  - Added optional catch-all `pages/**/[[...slug]].py` routes and directory-scoped `pages/**/error.py` boundaries that keep ancestor `_layout.py` shells mounted.
  - Added `@app.route_middleware(matcher=...)` / `pages/middleware.py` with path glob matching & URL rewrites, plus configurable `AppConfig.security_headers`.
  - Added `<Image priority=True>` automatic `<link rel="preload" as="image">` injection in `<head>`, SSRF-guarded `AppConfig.image_remote_patterns` for `/_pdu/image`, and zero-FOUC `<head>` restoration for `localStorage.getItem('pdu-theme')`.
  - Added `@app.sitemap`, `@app.robots` / `AppConfig.robots`, `AppConfig.manifest` overrides, i18n `<link rel="alternate" hreflang="...">`, `page_link`/`outlet_link` `replace=True` & active `aria-current="page"`, `pdu.cookies()`/`pdu.headers()`/`pdu.pathname()`, and source-line code frames in `debug=True` error pages.

## [2.1.0] - 2026-12-01 - PyDataUI v2: Streaming SSR, Shared Multi-Worker Cache, Nested Outlets, ClientRef & Responsive Images

PyDataUI v2 (`2.1.0`) closes the remaining solvable architectural gaps with modern full-stack SSR frameworks while keeping the runtime 100% pure Python (zero Node.js, zero npm, zero Rust build toolchain):

- **1. Single-Connection HTTP Chunked Streaming SSR (`stream=True`)**:
  - Added `stream: bool = False` on `@pdu.page(..., stream=True)` and `@app.page(..., stream=True)`.
  - Fast page chrome flushes immediately over a single FastAPI `StreamingResponse`, while every `pdu.suspense()` boundary executes concurrently (sync loaders via threadpool, async coroutines natively) and streams out-of-order inline `<template>` + `.replaceWith(t.content)` swap chunks over the same HTTP connection (with graceful `hx-trigger="load"` fallback during HTMX soft navigations).
- **2. Shared Multi-Worker ISR & Image Cache (`cache_dir`)**:
  - Added `AppConfig.cache_dir` / `App(..., cache_dir=...)` (and `PYDATAUI_CACHE_DIR` env var) with atomic temp-file + `os.replace` writes so all Uvicorn/Gunicorn workers share pre-rendered ISR pages (`@pdu.static_page(..., revalidate=60)`) and resized `/_pdu/image` WebP assets without duplicate cold renders or duplicate Pillow image resizing.
- **3. Multi-Level Nested Persistent Layouts (`pdu.outlet` & `pdu.outlet_link`)**:
  - Added `pdu.outlet(name, ...)` (usable standalone or via `with pdu.outlet("settings"):`) and `pdu.outlet_link(page, outlet=..., prefetch=True)` so parent toolbars, tab bars, and outer sidebars stay mounted across nested sub-route swaps via `#pdu-outlet-{name}`.
  - Updated `pdu-bridge.js` (`htmx:beforeSwap`) to fall back cleanly to `#pdu-root` if an outlet link navigates to a route without that outlet.
- **4. Typed Python Expression Builder (`pdu.client_ref` & `ClientRef`)**:
  - Added validated Python client-state proxy `S = pdu.client_ref(ModelOrDict)` supporting Python operators (`==`, `!=`, `>`, `>=`, `<`, `<=`, `&`, `|`, `~`, `.contains()`, `.length`) compiled cleanly to `$store.pdu["..."]` Alpine expressions, catching field typos at Python runtime with `AttributeError`.
- **5. Responsive `srcset` & `sizes` on `Image` / `pdu.image(..., optimize=True)`**:
  - Automatically emits responsive `/_pdu/image?... 320w / 640w / 1024w` (or `[w, 2*w]` for explicit `width`) `srcset` candidates plus `sizes` while respecting `root_path` sub-mounts and keeping Pillow optional.
- **6. Dev `reload=True` & Page Discovery Deduplication Fix**:
  - Fixed `get_app()` recursion during `pages/` discovery by assigning `_default_app` before running `discover_pages()`, and skipped double-registering filename slugs when `pages/*.py` uses `@pdu.page(...)` / `@app.page(...)`.
  - Replaced stale FastAPI `GET` routes cleanly in `_register_page_route()`, reset DX state in `_load_app()` before reloading modules, scoped `PYDATAUI_APP_FILE` cleanly, treated `HX-Boosted: true` as full-document swaps so `#pdu-root` is preserved, deduplicated `Sidebar.from_app` + `pdu.navigation()` (with lazy render-time route resolution), and guarded `window.__pduLiveReloadTimer` against duplicate timers.

## [1.9.9] - 2026-12-01 - Multi-Worker Callback Safety, Conditional JS, Production CSS Build & Client Repeaters

- **1. Deterministic Callbacks & `vals` / `hx-vals` (Zero Memory Leak + Multi-Worker Safe)**:
  - Replaced incremental `len(_callbacks)` IDs in `register_callback()` (`pydataui/dx.py`) with deterministic SHA-1 fingerprints (`_callback_fingerprint`) over function module/qualname/bytecode/defaults/closure, eliminating per-request memory growth and ensuring identical `action_id`s across Uvicorn workers.
  - Added first-class `vals=` / `hx_vals=` support in `Component._get_event_htmx_attrs()` (`pydataui/components/base.py`) so N catalog cards can share 1 static Python callback via JSON `hx-vals`.
- **2. Conditional JS Loading + `hx-boost="true"` + Immutable Static Caching**:
  - Updated `Renderer.render_page()` and `get_base_html()` to load `chart.umd.min.js`, `htmx-ws.js`, and `alpine.min.js` conditionally (`'auto'` default) only when the rendered HTML uses `<canvas>`, WebSockets, or Alpine directives/client state.
  - Added `hx-boost="true"` on `<body>` (configurable via `AppConfig.hx_boost`) for SPA-like soft navigation between `@pdu.page` routes.
  - Versioned `/_pdu/static/...?v=1.9.9` asset URLs and updated `app.py` static serving to emit `Cache-Control: public, max-age=31536000, immutable` on versioned assets.
- **3. Production CSS Compilation (`pydataui build --css-only`)**:
  - Added `pydataui/cli/build.py` (`compile_tailwind_css`) scanning `.py` files for Tailwind utility tokens (using standalone `tailwindcss` binary if present, or pure-Python purging from `pydataui.css` with zero Node.js required) to emit `static/app.css`.
  - When `static/app.css` (or `AppConfig.compiled_css_path`) exists in production (`debug=False`), `Renderer` serves it directly and omits `cdn.tailwindcss.com`.
- **4. Client Repeater (`pdu.client_each`) & HTMX Infinite Scroll (`pdu.infinite_scroll`)**:
  - Added `pdu.client_each()` (aliased as `pdu.repeater`) rendering Alpine `<template x-for>` lists directly from `pdu.client_dataset()` with zero SSR card bloat.
  - Added `pdu.infinite_scroll()` emitting `hx-trigger="revealed"` pagination sentinels.
- **5. Next.js-Parity Deferred SSR, ISR, Prefetch & Image Optimization**:
  - Added `pdu.suspense(loader_fn, fallback=...)` (and `@pdu.suspense` decorator) for non-blocking deferred SSR loading boundaries (`hx-trigger="load"`).
  - Upgraded `@pdu.static_page(..., revalidate=60)` to support timed Incremental Static Regeneration (ISR) with `stale-while-revalidate` headers alongside `bool` revalidation.
  - Added `#pdu-dx-main` persistent sidebar layout swaps in `pdu.page_link()` plus deduplicated hover/touch `<link rel="prefetch">` in `pdu-bridge.js`.
  - Upgraded `Image` / `pdu.image()` with `priority=True` (`fetchpriority="high"`), `decoding="async"`, explicit CLS `width`/`height` attributes, and `/_pdu/image` WebP resizing endpoint with bounded LRU cache and strict static-root SSRF/traversal checks.

## [2.0.0] - 2026-12-01 - PyDataUI v2: Seven Pillars + Production Hardening

**PyDataUI v2** is the first stable v2 release. It packages the seven-pillar feature set from 1.9.6 together with the production-hardening contract below. No existing public API was removed; v2 is the supported baseline going forward.

- **Seven Pillars (from 1.9.6)**:
  - `storage="signed"`: HMAC-SHA256 stateless session cookies (zlib + base64url), 4 KB guard, no Redis/DB.
  - Declarative client bindings (`data-pdu-toggle`, `data-pdu-modal`, `data-pdu-tab`) and offline form drafts via `pdu.form(persist_draft=True)`.
  - `@pdu.background` thread/process tasks, `pdu.task_progress`, SSE progress streams, and `pdu.task_status`.
  - `pdu.query_state` with Pydantic validation, session sync, and `HX-Push-Url`.
  - `pdu.virtual_table` server slicing for pandas, polars, DuckDB, Arrow, and callable sources.
  - Unified `@pdu.protect` / `@pdu.require_role` guards with `HX-Redirect` and CSRF enforcement.
  - `@pdu.static_page` pre-rendering with OpenGraph tags, ETag/Cache-Control, and `/sitemap.xml`.
- **Task hardening**:
  - Task status routes now emit JSON-safe payloads for DataFrames, dates, sets, and non-finite floats; SSE already streamed safely.
  - `TaskRegistry` prunes terminal tasks by TTL (default 3600s) and capacity (default 200) to prevent unbounded memory growth.
  - Added `pdu.cancel_task(task_id)` with cooperative cancellation; late completions cannot overwrite a `cancelled` state.
  - Per-task process executors are shut down after completion, and queued futures are cancelled where possible.
  - SSE streams start with `retry: 3000`, send `: keepalive` comments during silent periods, and treat `cancelled` as terminal.
- **VirtualTable hardening**:
  - Tables are bound to the session that created them; `/_pdu/vtable/{id}` returns `403` when requested from a different browser session.
  - Slice limits remain clamped to 500 rows per request; pagination/sort/search continue to run server-side.
  - Documented multi-worker caveat: sources are process-local, so use sticky sessions or keep tables in one worker.
- **Signed-session configuration**:
  - `App(..., session_secret_file=..., session_cookie_max_bytes=..., base_url=...)` now wires directly into the signed store.
  - Secret resolution stays lazy, so explicit secrets do not create `.pydataui_signed_secret`; generated secrets use `0600` and can be overridden with `PYDATAUI_SESSION_SECRET`.
- **query_state hardening**:
  - `HX-Push-Url` preserves unrelated query parameters (pagination, tracking) and emits repeated params for list filters.
  - Comma-separated list values round-trip (`?tags=a,b`), and `RequestContext.query_params` now exposes `multi_items()`/`getlist()`.
  - Invalid Pydantic payloads log a warning and fall back to declared defaults instead of failing silently.
- **Static page / SEO hardening**:
  - `@pdu.static_page(..., revalidate=True, cache_max_age=...)` re-renders on demand while still honoring `If-None-Match`; ETags are normalized across regenerated component ids.
  - Canonical/OpenGraph/sitemap URLs honor `X-Forwarded-Proto`/`X-Forwarded-Host`, `root_path`, or an explicit `base_url`.
  - `/sitemap.xml` includes `lastmod`; `/robots.txt` advertises the sitemap.
- **Tests**: 315 passed, 8 skipped (new `tests/test_v2_0_0_hardening.py` covers task JSON safety/retention/cancellation, vtable ownership, signed config plumbing, static revalidation/forwarded URLs/robots, and query-state URL fidelity).


## [1.9.6] - 2026-12-01 - Seven Pillars: Stateless Sessions, Background Tasks, Virtual Tables & SEO

- **1. Stateless Signed-Cookie Sessions (`storage="signed"`)**:
  - Added `SignedCookieSessionStore` (`pydataui/storage.py`): HMAC-SHA256-signed, zlib-compressed, base64url session payload stored entirely in the `pdu-session` cookie — no Redis or database required.
  - Cookies remain `HttpOnly; SameSite=Lax` (plus `Secure` when configured) and are capped at 4 KB with a clear error before the browser rejects them. A per-process cache keeps hot sessions fast, while any worker can rehydrate a session from the cookie. Shared-worker signing uses `session_secret=`, `PYDATAUI_SESSION_SECRET`, or the generated `.pydataui_signed_secret` file.
- **2. Declarative Client Bindings & Offline Drafts**:
  - `pdu-bridge.js` now handles `data-pdu-toggle`, `data-pdu-modal`, `data-pdu-modal-close`, and `data-pdu-tab` declaratively with zero custom JavaScript.
  - Added `pdu.form(..., persist_draft=True)`: unsubmitted inputs are saved to `sessionStorage`, restored after reload/navigation, and cleared automatically after a successful HTMX submit. Password/file fields are never persisted.
- **3. Background Tasks with Live SSE Progress (`@pdu.background`)**:
  - New `pydataui/tasks.py` with a thread-safe task registry, thread pool for I/O work, and process pool for GIL-free CPU work.
  - `pdu.task_progress(percent, message)` reports progress from inside tasks; `pdu.task_status(task_id)` renders a live progress bar fed by `GET /_pdu/tasks/{id}/stream` (Server-Sent Events). `GET /_pdu/tasks/{id}` exposes JSON status, and task reads are owner-session scoped.
- **4. URL Query-State Binding (`pdu.query_state`)**:
  - Bind Pydantic models or typed default dicts to URL query parameters with strict coercion (`int`, `float`, `bool`, lists).
  - Validated values sync into `pdu.session_state` and emit `HX-Push-Url`, so filters survive reloads and browser Back/Forward. Event re-renders read the current URL via `HX-Current-URL`.
- **5. VirtualTable for 1M+ Row Datasets (`pdu.virtual_table`)**:
  - Server-sliced table (default 50 rows/page) with search, sortable headers, and pagination backed by `GET /_pdu/vtable/{id}`.
  - Supports pandas, polars, DuckDB relations, Arrow tables, and callables returning `(rows, total, columns)`. Only the current page is rendered into the DOM.
- **6. Unified RBAC Guard (`@pdu.protect` / `@pdu.require_role`)**:
  - One decorator for `@pdu.page`, `@app.api`, and event callbacks. Unauthenticated HTMX requests return `401` with `HX-Redirect` to the login page; non-HTMX requests redirect (`303`), JSON clients get structured `401/403` errors.
  - Enforces CSRF on cookie-authenticated mutations while allowing bearer/API-key clients. Unconfigured authentication fails closed with `401`.
- **7. Static Pages, OpenGraph & Sitemaps (`@pdu.static_page`)**:
  - Pre-rendered, cacheable pages with `description`, `og:title`, `og:description`, `og:image`, `og:url`, `twitter:card`, and canonical links.
  - Responses carry a strong `ETag` + `Cache-Control: public, max-age=3600` and honor `If-None-Match` (`304`). Seed pages are listed automatically in `/sitemap.xml`.
- **Tests**: 303 passed, 8 skipped (new `tests/test_v1_9_6_seven_pillars.py` covers all seven pillars).

## [1.9.1] - 2026-11-30 - Hybrid Client + Server Runtime (Alpine.js, Plotly.react, StaticFiles & Full Offline Mode)

- **1. Bundled Client Runtime (`alpine.min.js`) & First-Class Directives**:
  - Bundled Alpine.js (`3.14.8`) locally at `pydataui/styling/js/alpine.min.js` with SSR store seeding via `pdu.client_state(...)` (`#pdu-client-seed` -> `$store.pdu`).
  - Added first-class Alpine props (`x_data`, `x_show`, `x_text`, `x_model`, `x_effect`, `x_cloak`, `x_on={...}`, `x_bind={...}`) directly onto `Component`, and fixed `data_*` prop rendering to convert underscores to HTML hyphens (`data-*`).
- **2. Zero-Server Client Analytics & `Plotly.react()` Engine**:
  - Upgraded `PlotlyChart` (`pdu.plotly_chart`) to emit clean figure JSON specs updated in place via `PyDataUI.renderPlotly()` / `Plotly.react()`, loading Plotly JS once in `<head>` rather than repeating inline script tags.
  - Added `data_url=` + `watch_keys=` on `PlotlyChart` (`PyDataUI.fetchPlotly()`) for client-side JSON delta fetching from FastAPI endpoints without HTML swaps.
  - Added `pdu.client_dataset(name, df)` and declarative `dataset=` / `filters=` bindings on `pdu.metric()`, `pdu.plotly_chart()`, and `pdu.dataframe()` (`PyDataUI.updateClientMetric`, `updateClientPlotly`, `updateClientTable`) for 0ms, 0-server-CPU browser filtering.
- **3. Auto-Reactive Keyed Track 1 Widgets & Live Fragment Snapshots**:
  - Added `client=True` (0ms Alpine `x-model` binding) and background `sync=` support across Track 1 widgets (`selectbox`, `multiselect`, `slider`, `text_input`, `text_area`, `number_input`, `checkbox`, `switch`, `radio`), plus `pdu.get_value(key, default)`.
  - Keyed server widgets inside `@pdu.page` / `@pdu.fragment` automatically wire reactivity into `session_state[key]`, and `fragment_action_handler` now resolves live `_current_snapshot.get()` instead of `{}`.
- **4. FastAPI `StaticFiles` Mounting & Full `offline=True` Mode**:
  - Added `App.mount_static()` and `pdu.mount_static()` backed by Starlette/FastAPI `StaticFiles`, plus unified nested path serving under `/_pdu/static/{filepath:path}`.
  - Added `offline=True` (`set_page_config(..., offline=True)` / `App(offline=True)`): bundles local `chart.umd.min.js`, serves `/_pdu/static/plotly.min.js` from installed `plotly.offline.get_plotlyjs()`, expands responsive/grid/spacing utilities (`md:flex-row`, `grid-cols-*`, `gap-*`, `space-y-*`, dark/light tokens) in `pydataui.css`, and omits all external CDN tags.

## [1.9.0] - 2026-11-29 - Native Notebook / Colab Runner, Fearless FastAPI Guide & Safe TUI Parity

- **1. Native Jupyter / Google Colab Support (Zero `nest_asyncio` Needed)**:
  - Upgraded `FastAPIEngine` (`pydataui/backend.py`) and `App.run()` (`pydataui/app.py`) to detect running asyncio event loops (`Jupyter`, `Google Colab`, `VS Code Notebooks`) and run Uvicorn safely on a clean `loop="asyncio"` background thread (`install_signal_handlers` disabled), eliminating `RuntimeError: Runner.run() cannot be called from a running event loop`.
  - Re-running notebook cells now cleanly stops any prior in-process server/tunnel on the host/port (or auto-selects the next open port) and renders clickable HTML URLs (plus optional `inline=True` IFrame).
  - Exposed top-level `pdu.stop()` and `App.stop()`.
- **2. Server-Before-Tunnel Startup & Version Banner Fix**:
  - Updated `App.run(share=True)` to start Uvicorn and verify `/_pdu/health` *before* launching Cloudflare Quick Tunnels (`*.trycloudflare.com`), preventing first-request 502 races.
  - Fixed `App.__init__` to default `version` to `__version__` instead of `'1.3.1'`.
- **3. Safe TUI Attribute Resolution (`DataFrameTable` & `Card`)**:
  - Added `_raw_attr()` in `pydataui/tui.py` so rendering `pdu.dataframe(...)` and `pdu.card()` without an explicit title inspects raw instance attributes/props cleanly instead of invoking `Component.__getattr__`.
- **4. Comprehensive FastAPI Integration Hub**:
  - Added `docs/FASTAPI_INTEGRATION_GUIDE.md` and `examples/fastapi_track1_unified.py` covering `pdu.get_fastapi()`, `APIRouter`, `Depends()`, `CORSMiddleware`, `lifespan`, `@app.api` RBAC/CSRF, mounted Track 1/2 sandboxing, and `TestClient` recipes.

## [1.8.0] - 2026-11-29 - Track 1 Streamlit-Superior Release, Full Native TUI & Free Cloudflare Quick Tunnels

- **1. Track 1 Main Track Built-in Collapsible Sidebar (`Hide` & `Expand` + `⌘B`)**:
  - Upgraded `_ProceduralPageLayout` in `pydataui.dx` so every `with pdu.sidebar():` app includes a smooth 300ms Hide button (`#pdu-dx-sidebar`), floating Expand pill button (`#pdu-dx-sidebar-expand`), `Cmd+B`/`Ctrl+B` keyboard shortcut, and `localStorage` persistence across HTMX swaps.
- **2. Full Native Terminal UI (`pdu.run_tui()`) & Track 1 Parity**:
  - Added `rich>=12.0.0` to base `pyproject.toml` dependencies so Rich color TUI works out of the box on every `pip install pydataui`.
  - Zero-arg `pdu.run_tui()` automatically launches Track 1 scripts via `get_app()`.
  - Full Rich + ASCII rendering for `_ProceduralPageLayout` (`Sidebar` panel), `Chart`/`Sparkline` (Unicode horizontal bars & sparklines), `Progress`, `Markdown`, `CodeBlock`/`CodeEditor`, `JSONViewer`, `Select`, `Checkbox`, `Radio`, `Switch`, `Slider`, `DatePicker`, `_ExpanderWrapper`, `_StatusWrapper`, `_TabsWrapper`, chat wrappers, and `RawHtml`/`ParsedComponent` widgets (`badge`, `success`/`info`/`warning`/`error`, `stat_card`, `link_button`, `download_button`).
  - Interactive TUI dock now discovers inline Track 1 callbacks and synchronizes `set <k>=<v>` with `pdu.session_state`.
- **3. Track 1 & Top-Level API Completeness + Bug Fixes**:
  - Added `pdu.password_input()`, `pdu.download_button()`, `pdu.link_button()`, `DatePicker`, and top-level `pdu.*` exports for Charts, Data Science, Layout, and Shadcn components.
  - Fixed `StatusContext.__enter__` wrapper attachment order and `_normalize_chart_data` support for pre-formatted Chart.js dicts.
- **4. Zero-Config Free Cloudflare Quick Tunnels (`share=True`)**:
  - Upgraded `TunnelManager` (`pydataui/tunnel.py`) to prioritize free `trycloudflare.com` quick tunnels with automatic cross-platform `cloudflared` binary bootstrap into `~/.pydataui/bin/`, IPv4 `127.0.0.1` binding, and non-blocking async pipe draining.
- **5. Community JSX Contribution Showcase**:
  - Added `examples/community_modern_sidebar.py` and `docs/COMMUNITY_COMPONENTS_AND_JSX_GUIDE.md`.


## [1.7.0] - 2026-11-23 - Milestone v1.7.0: Native Bi-Directional WebSockets Engine & Community JSX Extensibility

- **1. Native Bi-Directional WebSocket Streaming Engine (`@pdu.channel` / `pdu.live_channel` / `pdu.broadcast`)**:
  - Full-duplex WebSocket channel architecture enabling sub-millisecond, low-latency DOM updates for financial tickers, live telemetry, and autonomous AI agent operations.
  - `@pdu.channel("channel_name")`: Decorator to register server-side streaming generators (sync or async), coroutines, or bi-directional socket handlers.
  - `with pdu.live_channel("channel_name"):`: Context manager that binds children to a live HTMX WebSocket stream (`hx-ext="ws"` and `ws-connect="/_pdu/ws/{channel_name}"`). Server pushes automatically trigger surgical DOM swaps without HTTP polling overhead.
  - `pdu.broadcast("channel_name", message)` / `app.broadcast("channel_name", message)`: Thread-safe broadcast method that sends HTML strings or rendered `Component` objects to all active WebSocket subscribers.
  - Automatic bundle integration: includes official HTMX WebSocket extension `htmx-ws.js` with CDN fallback for complete offline/air-gapped support.
  - Integrated directly with FastAPI / Starlette ASGI WebSocket routes at `/_pdu/ws/{channel_name}`.

- **2. Verified Universal JSX & Component Extensibility (`pdu.from_jsx` / `pdu.from_html`)**:
  - Direct ingestion and transpilation of community shadcn/ui and React/JSX snippets into callable, native Python component factories.
  - Automatic slot token interpolation (`{title}`, `{children}`, `{metric}`) and class normalization (`className` -> `class`).
  - Seamless community contribution path for third-party component libraries and templates.

- **3. Scoped Fragment Action Routing (`@pdu.fragment`)**:
  - Actions and form submissions inside an `@pdu.fragment` automatically scope their HTMX target to swap only the enclosing fragment container, preventing full-page DOM disruptions.


## [1.2.0] - 2026-11-11 - Stable DX Revolution: Zero-Class Reactive State Hook, Universal Tabular Sniffing, Pythonic Layouts, Pydantic Auto-Forms, Multi-Page Auto-Discovery & Terminal TUI Runner

- **1. Zero-Class Procedural State Hook (`state(**defaults)` / `reactive_state(**defaults)`)**:
  - Eliminates the mandatory `class MyState(State):` inheritance requirement for simple scripts, AI playgrounds, and rapid dashboard prototypes.
  - Dynamically constructs a reactive state subclass with metaclass binding, event delegation, and automatic session store sync.
  - Supports `@s.action` decorator to turn arbitrary inline Python functions into reactive server event handlers with zero boilerplate.
  - Supports quick state setters (`s.setter("field")`), direct mutation (`s.count += 1`), and automatic transparent `StateVarRef` binding in UI templates.
  - Callable module wrapper allows `from pydataui import state; s = state(...)` with zero namespace collisions.
- **2. Universal Tabular Data Sniffing for `DataTable` & `Table`**:
  - Auto-detects and seamlessly digests **Polars DataFrames / LazyFrames**, **Pandas DataFrames / Series**, **DuckDB PyRelations**, **PyArrow Tables / RecordBatches**, **SQLAlchemy mappings**, **Pydantic models**, **Python dataclasses**, **NamedTuples**, and **columnar dicts** with zero manual configuration.
  - Automatically extracts column names, normalizes headers, and formats rows.
  - Added micro-latency in-browser interactive client controls in `pdu-bridge.js`: real-time text search filtering, bidirectional column sorting (numeric and alphabetic), and client-side pagination with zero JavaScript required from the user.
- **3. Pythonic Spatial Layout Shorthands (`Row`, `Col`, `Grid`, `Spacer`)**:
  - Top-level spatial primitives avoiding raw Tailwind flex/grid classes.
  - `Row(*children, gap="4", align="center", justify="start", wrap=False)`: Flexible horizontal row layout with responsive gap parsing.
  - `Col(*children, span=6, width="1/2", gap="4")`: Flexible column layout supporting 12-column grid spans or fraction widths (`"1/3"`, `"1/2"`, `"full"`).
  - `Spacer(size=None, flex=1)`: Auto-expanding flexible spacer (`flex: 1 1 auto;`) or fixed-dimension gap.
  - `Grid(*children, columns=3, gap="4")`: Intuitive CSS grid container with responsive column repeat rules.
- **4. Instant Pydantic Auto-Form Generator (`ShadForm.from_pydantic(Model)` & `Form.from_pydantic(Model)`)**:
  - Automatically generates complete, typed, validated forms from Pydantic v1, Pydantic v2, or standard Python dataclasses.
  - Intelligently maps types to shadcn/ui components: strings to `ShadInput` (with automatic email, password, and URL type sniffing), numbers to `ShadInput(type="number")` or `ShadSlider`, booleans to `ShadSwitch`, enums and `Literal[...]` to `ShadSelect`, dates to `ShadDatePicker`.
  - Supports field overrides (`field_configs`), initial values (`initial_values`), customizable submit buttons, and automatic `hx-post` event handler binding.
- **5. Multi-Page Directory Auto-Discovery (`pages/` & `Sidebar.from_app(app)`)**:
  - Drop Python page files into a `pages/` directory (e.g. `01_dashboard.py`, `02_analytics.py`, `03_settings.py`) and PyDataUI automatically detects them, slugifies route URLs (`/dashboard`, `/analytics`, `/settings`), parses titles, icons, and roles.
  - `Sidebar.from_app(app)` and `DashboardLayout.from_app(app)` inspect discovered routes and automatically build complete, responsive navigation menus.
- **6. Terminal User Interface (TUI) Runner (`pydataui run --tui` & `pydataui tui`)**:
  - Launch live interactive terminal dashboards using `Rich` for remote SSH sessions, headless GPU training clusters, and headless containers without X11 or open web ports.
  - Recursively compiles PyDataUI component trees into Rich panels, tables, columns, and metric cards.
  - Built-in ASCII/ANSI fallback ensures graceful rendering on bare terminals without Rich installed.
  - Added CLI commands: `pydataui tui app.py`, `pydataui run --tui app.py`, and `pydataui tui --once app.py`.


> **Note on Versioning**: Version in git repository is maintained at `1.1.1` as requested. The PyPI registry distribution is tagged as `1.1.2` due to PyPI immutability rules. Both refer to the identical complete release.

- **Modern Collapsible Sidebar System**: Added full-stack shadcn Sidebar suite (`ShadSidebarProvider`, `ShadSidebar`, `ShadSidebarHeader`, `ShadSidebarContent`, `ShadSidebarGroup`, `ShadSidebarGroupLabel`, `ShadSidebarMenu`, `ShadSidebarMenuItem`, `ShadSidebarMenuButton`, `ShadSidebarFooter`, `ShadSidebarRail`, `ShadSidebarTrigger`) with `collapsible="icon" | "offcanvas"`, keyboard shortcut `Cmd+B` toggling, localStorage persistence, and responsive touch slide-over sheet drawer on mobile viewports (`< 768px`).
- **High-Level Composable Dashboard Shell**: Added `DashboardLayout`, `Sidebar`, `Header`, `NavGroup`, and `NavItem` allowing data and AI professionals to declare complete production dashboards in pure Python with zero HTML/JS.
- **Hierarchical Breadcrumbs**: Added accessible breadcrumb navigation suite (`ShadBreadcrumb`, `ShadBreadcrumbList`, `ShadBreadcrumbItem`, `ShadBreadcrumbLink`, `ShadBreadcrumbPage`, `ShadBreadcrumbSeparator`).
- **Zero-JS Overlays & Menus**: Added headless accessible overlays with click-outside auto-dismiss, backdrop blur, and keyboard escape dismiss: `ShadDropdownMenu`, `ShadDropdownItem`, `ShadDropdownSeparator`, `ShadDropdownLabel`, `ShadPopover`, `ShadTooltip` (`role="tooltip"`), `ShadAlertDialog`, and `ShadCommandPalette` (`⌘K` Spotlight search modal).
- **Precision AI & ML Form Controls**: Added `ShadSlider` with live value bubble indicator and state binding, `ShadRadioGroup` with styled card options, `ShadDatePicker`, and `ShadPagination`.
- **Universal Extensibility Engine**:
  - `from_jsx(jsx_string)`: Copy-paste raw JSX snippets from [ui.shadcn.com](https://ui.shadcn.com) or [21st.dev](https://21st.dev) directly into Python docstrings to produce callable typed components.
  - `from_html(html_string)`: Instant component factory from raw HTML snippets with `{slot}` placeholders.
  - `dynamic(schema_or_url)`: Runtime dynamic loader for external shadcn registry JSON schemas.
  - `create_shadcn_component(...)`: 5-line declarative pure-Python component and variant generator.
  - `pydataui add <component | url>`: CLI tool to pull upcoming shadcn registry JSON schemas and transpile them into native Python classes under `components/shadcn/`.
- **Client Interaction Bridge**: Enhanced `pdu-bridge.js` with lightweight event delegation for sidebar collapse, mobile drawer toggles, dropdown dismiss, popover dismiss, `⌘K` listener, and live slider value updates.
- **Documentation & Flagship Example App**:
  - Added reference AI model registry portal: `examples/ai_model_dashboard.py`.
  - Added in-line interactive **Rendered UI Previews** for all components in `docs/CUSTOMIZATION.md`.
  - Added architecture comparison guide in `docs/PYDATAUI_VS_REFLEX.md`.

## [1.1.1] - 2026-10-29 - Native Offline Mobile Parity & Standalone Architecture Release

- **Native Offline Parity (Standalone Mobile Default)**: Decoupled Standalone mode from Wi-Fi sync in `pydataui.shell.capacitor`. By default, builds omit the `server` block from `capacitor.config.json`, serving bundled assets (`assets/public/`) directly from device flash memory at `https://localhost/` with <150 ms cold start. Completely eliminates `net::ERR_CONNECTION_REFUSED` ("Web page not available") in Airplane mode and offline environments.
- **Automated Native Android Scaffolding**: Added `install_android_scaffolding()` which automatically installs `PyDataUIBridgePlugin.java`, `PyDataUIWebViewInterceptor.java`, and `MainActivity.java` into Android native projects during `pydataui mobile build`.
- **Standalone vs Live-Sync CLI**: Added `--standalone` (default: True) and `--live-sync` flags to `pydataui mobile build`.
- **Module Auto-Discovery in JNI Bridge**: Added entry point auto-discovery (`mobile_app`, `app`, `main`) in `pydataui.shell.bridge.JNIBridge.get_app()`, guaranteeing automatic app instance resolution inside Chaquopy APKs.
- **Client-Side Micro-Interactions**: Enhanced `pdu-bridge.js` with instant client-side tab switching (`switchTabMobile`), localStorage state retention, action telemetry, offline toast fallback, and dynamic runtime backend host switcher.
- **Documentation**: Added comprehensive guide `docs/NATIVE_OFFLINE_AND_STANDALONE.md` and updated build references across the documentation suite.

## [1.1.0] - 2026-10-29 - High-Performance Mobile & Native Architecture Release
- **PEP 562 Lazy Package Imports**: Completely eliminated eager top-level dependency loading in `pydataui/__init__.py`. Top-level cold-start import time dropped from **562.89 ms** down to **10.68 ms** (**−98.1% / 52× faster**), cutting mobile Chaquopy startup by ~2–3 seconds while maintaining complete static typing and autocompletion via `TYPE_CHECKING`.
- **Component-Level Dirty Tracking & Partial SSR Re-rendering**: Added reactive mutation tracking (`_mark_dirty`, `is_dirty()`, `get_dirty_fields()`, `clear_dirty()`) and fluent event targeting (`target_to()`). Subtree searches via `find_component_by_id` render only modified component fragments rather than full-page `#pdu-root` replacements, with `X-PDU-Dirty` mutation telemetry.
- **Auto-Generated Minimal Payloads**: Eliminated global `hx-include="#pdu-root"` DOM serialization across buttons, cards, and containers. Form inputs are now scoped strictly to `hx-include="this"`, reducing network interaction payloads from tens of kilobytes down to bytes.
- **Mobile Mode Preset**: Added `mobile_mode=True` and `gzip=True` to `AppConfig` (and `PYDATAUI_MOBILE_MODE=1`). Automatically mounts Starlette `GZipMiddleware(minimum_size=500)` compressing responses by 70–85%, while completely stripping PWA service-worker and manifest boilerplate inside native mobile wrappers.
- **In-Process JNI Bridge (Chaquopy Direct ASGI Dispatch)**: Added native zero-socket in-process request routing (`pydataui.shell.bridge.dispatch_in_process`, `PyDataUIWebViewInterceptor.java`, and `PyDataUIBridgePlugin.java`). Captures `/_pdu/*` requests directly in native Android code, bypassing Uvicorn, port binding, and loopback TCP sockets for an extra 5–15 ms latency reduction.
- **Native Renderer Backend Prototype**: Added `pydataui.compiler.native` (`NativeRenderer`, `NativeWidgetNode`, `compile_native`) mapping PyDataUI components to Flutter (Flet) and BeeWare (Toga) widget trees for 60fps gestures and React Native-level parity.

## [1.0.0] - 2026-10-28 - Official Production / Stable Release

- **Graduation to Stable (v1.0.0)**: PyDataUI reaches official Production/Stable release maturity on PyPI with complete enterprise-grade full-stack features.
- **FastAPI First-Class Citizen**: Native ASGI sub-application mounting via `mount(api, app, path="/dashboard")` with complete route isolation, independent Swagger UI (`/dashboard/docs`), internal static sandboxing (`/_pdu/static/*`), and cryptographic session scoping (`pdu-session`).
- **Dual Developer Experience (DX)**: Declarative production component architecture (`App`, `State`, `DataTable`, `MetricCard`, `Modal`) or rapid procedural script mode (`import pydataui as ui; ui.title(); ui.button()`).
- **Zero-Touch Live Auto-Reload**: Headless Uvicorn ASGI factory reloading (`_app_factory()`) monitoring both workspace and parent directories, with automatic simulator iframe refresh.
- **Cross-Platform Mobile & Desktop**: Direct headless Android `.apk` and iOS `.ipa` packaging with automated local Wi-Fi LAN IP detection, plus Tauri 2.0 / OS native window runner (`--desktop`).
- **High-Throughput Compiled Engine**: Default FastAPI core with optional plug-and-play PyRustAPI engine (Tokio/Hyper) delivering sub-millisecond latencies and up to 34,000+ req/sec.

## [0.3.6] - 2026-10-28

- **True Live Auto-Reload**: Added dynamic ASGI factory reloading (`_app_factory()`) for `pydataui mobile preview` and `pydataui dev`, monitoring both parent directories and workspace roots.
- **Server Instance Lifecycle Tracking**: Unique random `boot_id` generated per server boot and exposed via `/_pdu/health`.
- **Mobile Simulator Live Refresh**: In-browser preview simulator automatically polls server health, reloads iframe on code change, and displays `🟢 Auto-Reload: ON` status with live toast banners.
- **Standalone Web & Phone Live Reload**: Automatic reload watcher injected during dev mode for direct browser views and physical phone testing via QR code.
- **Headless Mobile Pipeline**: Added automated local Wi-Fi LAN IP detection and direct `.apk` / `.ipa` packaging without Xcode or Android Studio GUI requirements.
- **FastAPI Mounting & Conflict Sandboxing**: Documented native ASGI delegation, route isolation, independent Swagger UI (`/dashboard/docs`), static sandboxing (`/_pdu/static/*`), and cryptographic session scoping.

## [0.3.5] - 2026-10-28

- Full Project URLs & PyPI display metadata: Homepage, Documentation, Repository, and Bug Tracker.
- Modernized Groovy DSL syntax in `android/app/build.gradle` and silenced deprecation warnings with `org.gradle.warning.mode=none`.
- Clean APK verification and ADB mobile device installation flow.

## [0.3.4] - 2026-10-28

- Robust Android Gradle builds: automated JDK 17/21 discovery (`find_java_home()`), explicit `-Dorg.gradle.java.home` routing to prevent Class 69 incompatibilities on Java 25+, and automatic Gradle `afterEvaluate` compileOptions override.
- Headless Android APK generation: dynamic patching of Capacitor 7's generated `JavaVersion.VERSION_21` down to `VERSION_17`.
- Enhanced `pydataui mobile install`: automatic `adb` discovery across Android SDK directories and clear detection of connected devices with actionable developer feedback.
- Clean stale APK handling: prevents false success reporting on failed Gradle compilation passes.

## [0.3.3] - 2026-10-28

- Add In-Browser Mobile Device Simulator (`/_pdu/preview`, `pydataui mobile preview`, `--mobile-preview`) with iPhone 15 Pro, Pixel 8, and iPad Mini frames, fast reload, and real physical device testing via instant QR code without Xcode or Android Studio.
- Add Progressive Web App (PWA) manifest and service worker generation (`/_pdu/manifest.json`, `/_pdu/sw.js`, `viewport-fit=cover`).
- Add Capacitor mobile integration with headless Android APK compilation (`pydataui mobile build android`) and direct device install (`pydataui mobile install android`).
- Add Tauri 2.0 native shell scaffolding and standalone desktop window runner (`pydataui run --desktop`).
- Add comprehensive Documentation Developer Guide for Markdown, HTML, and automated GitHub Pages deployment.
- Add `pydataui.templates` with analyst, data-quality, pipeline-operations, and ML-registry page templates.
- Add a deterministic static template gallery, sample data builders, and runnable four-page example app.
- Add developer HTML and CSS references covering rendering, attributes, escaping, tokens, class names, theme layers, and testing.
- Fix framework dark tokens so `.dark` and `[data-theme="dark"]` apply the intended values.
- Include request-body limits, upload handling, Markdown sanitization, and browser security test hardening.


## [0.2.1] — 2026-10-04 (source update)

- Add pluggable storage engine (`pydataui.storage`) supporting `MemoryStore` and high-performance `SQLiteStore` with Write-Ahead Logging (WAL) mode.
- Remove single-process isolation bottleneck: enable cross-process multi-worker support (`workers=4+`) and container volume sharing with zero external infrastructure.
- Add `Session.to_dict()` and `Session.from_dict()` for full state tree and data persistence across worker processes.
- Add `_UsersDictProxy`, `_ApiKeysDictProxy`, and `_UsersByUsernameProxy` to `AuthManager` for seamless transparent persistence on SQLite.
- Protect generated APIs, custom APIs, browser actions, and pages when auth is configured.
- Isolate REST state per signed session; remove implicit class-store synchronization.
- Add state action allowlists, API opt-out, private fields, typed/atomic inputs, and role gates.
- Disable public registration by default and reject caller-supplied roles.
- Hide password hashes; enforce key ownership/scopes; retain only API key digests.
- Use randomly salted password hashes and random default auth/session secrets.
- Rotate browser sessions at login, implement token/session logout, and reject inactive users.
- Wire per-session CSRF tokens into HTMX and protect cookie-bearing mutation endpoints.
- Escape authentication UI values and suppress production error details.
- Refuse to delete nonempty CLI build output directories.
- Add dispatcher regressions, optional Chromium coverage, and migration documentation.

See `docs/MIGRATION_0_2_1.md` and `docs/PRODUCTION_READINESS.md` for compatibility changes and deployment guides.
This source version has not been published to PyPI by this change.


## [0.1.1] — 2024-10-03

### 🐛 Critical Bug Fixes

#### HTMX not executing in browser (UI not responding)
- **Root cause:** `pyrustapi`'s `Response(content=string)` wraps the string body in JSON
  double-quotes when `Content-Type: application/javascript`. The browser received
  `"(function...)()"` — a JSON string literal — instead of executable JavaScript.
  HTMX silently failed to initialise, so no button clicks produced any network requests.
- **Fix:** Changed static file serving in `_setup_internal_routes` to use
  `StreamingResponse(iter([bytes_content]))` for all `.js` and `.css` files.
  `StreamingResponse` passes raw bytes to pyrustapi's Rust core unchanged, preserving
  the correct content.
- **Files changed:** `pydataui/app.py`

#### Buttons not wiring up (`hx-include` crash)
- **Root cause:** `_get_event_htmx_attrs` defaulted to
  `hx-include="closest form, input, select, textarea"`. HTMX's `closest` modifier
  expects a single CSS selector. With a comma-separated list the function returned
  `null` for elements not inside a `<form>`, causing a fatal JS `TypeError` on click.
- **Fix:** Changed default to `hx-include="#pdu-root"`. Since every PyDataUI page
  wraps content in `<div id="pdu-root">`, HTMX finds it immediately and collects all
  named inputs inside it without errors.
- **Files changed:** `pydataui/components/base.py`

### ✨ New Features

#### REST API catalog at `/api`
- `GET /api` and `GET /api/` now return a JSON catalog listing all registered states,
  their fields, methods, default values, and both REST endpoint URLs.

#### Dual REST route pattern
- All state endpoints are now accessible via both
  `/api/{StateName}` (short form) and `/api/state/{StateName}` (legacy form).

#### Swagger UI on both `/docs` and `/api/docs`
- Both routes serve the interactive Swagger UI directly (no redirect).
- Both `/openapi.json` and `/api/openapi.json` return the full OpenAPI schema.

#### Early API endpoint registration
- State REST endpoints are now registered in `App.__init__` (not only on `app.run()`),
  so they are available immediately after creating the `App` object.

#### Local HTMX bundle with CDN fallback
- HTMX is bundled locally at `pydataui/styling/js/htmx.min.js` and served via
  `/_pdu/static/htmx.min.js`.
- Template includes `onerror` CDN fallback to `cdn.jsdelivr.net` for offline safety.

#### Robust body parsing in event handler
- Added `urllib.parse.parse_qs` fallback in `_handle_event` to parse
  `application/x-www-form-urlencoded` bodies (what HTMX sends for `hx-vals`).
- `pyrustapi`'s `request.json()` raises an exception for urlencoded bodies — this is
  now caught silently and the parse_qs path handles it instead.

#### Single-parameter argument remapping
- When HTMX sends `id=1` (from `hx-vals`) but the method signature uses `user_id`,
  the framework automatically remaps the single kwarg to the single accepted parameter.

#### Enhanced `APIGenerator`
- Added `_registered_states` set to prevent double-registration of routes.
- Added `_sync_to_class_store` for stateless REST calls to propagate changes to the
  shared class-level store.
- REST responses now include `Set-Cookie` headers to start/continue sessions.

### 🛠 Improvements

- `pyproject.toml`: Added `"styling/js/*.js"` to `package-data` so `htmx.min.js` is
  included when the package is installed via pip.
- `static_handler` now matches by file extension (`.js`, `.css`) instead of exact
  filename, enabling future additional static assets.
- State auto-update loop in `_handle_event` now only updates fields that exist in the
  state's declared `get_state_vars()` to prevent accidental property injection.

### 🧪 Tests

- Added `tests/test_bff_and_events.py` with 1 async integration test covering:
  - Static JS/CSS serving
  - Page rendering with correct HTMX attributes
  - SSR fragment update on event
  - API catalog, Swagger docs, OpenAPI spec
  - State CRUD REST endpoints (GET, POST method, GET field, PUT, DELETE)

---

## [0.1.0] — 2024-10-02

### Initial Release

- PyDataUI full-stack framework with pyrustapi backend
- 70+ production-ready components
- Reactive state management with `State`
- SSR + HTMX event system
- Automatic REST API for all states
- Multi-page routing
- Session management
- CLI (`pydataui new`, `pydataui dev`, `pydataui run`)
- Examples: counter, todo, CRUD, dashboard, hello world
- Full test suite
