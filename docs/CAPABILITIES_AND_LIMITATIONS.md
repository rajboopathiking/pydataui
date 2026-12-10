# PyDataUI Capabilities, Tradeoffs & Architectural Limits (v2.26.1)

This engineering reference documents **three things candidly**:
1. What PyDataUI **implements and verifies** today (including all v2.2.0–v2.26.1 platform and DX capabilities),
2. What is **partial, conditional, or requires configuration/tradeoffs** ("what's not" out-of-the-box), and
3. What is **architecturally not possible at all** under an HTTP + CPython HTML-over-the-wire runtime — along with concrete solutions for each case.

---

## 1. What Is Implemented & Ready (v2.2.0 – v2.26.1)

### Six Platform Pillars
1. **Declarative Schema Models, Additive Migrations & Auto-Admin (`pydataui/db.py`, `pydataui db migrate`)**
   - `pdu.Model` (Pydantic V2 models mapped to SQLite / PostgreSQL via `Database`)
   - `TableRepository` CRUD + CSV export + `migrate_models()` (automatic table creation & `ALTER TABLE ADD COLUMN` with schema default decoding for older rows)
   - `app.admin(*models)` / `pdu.admin(*models)` mounting RBAC (`roles=("admin",)`) + CSRF-protected list/create/edit/delete HTML + CSV routes under `/admin`
2. **Zero-Config OAuth2 / OIDC Social Login + Passwordless Magic Links (`pydataui/auth/oauth.py`)**
   - `GitHubOAuth`, `GoogleOAuth`, `OIDCProvider` (`issuer=` or explicit URLs), and `OAuthProvider`
   - `app.enable_oauth(...)` + `LoginPage` automatic OAuth buttons + `/_pdu/auth/oauth/{provider}` + `/callback` with CSRF `state` validation and session rotation
   - Single-use `app.issue_magic_link(...)` (`/_pdu/auth/magic?token=...`) backed by signed JWT + `jti` revocation
3. **AI Token, Tool-Call, Citation & Interactive Component SSE Streaming (`pydataui/ai.py`)**
   - `@app.ai_stream()` / `@pdu.ai_stream()`, `StreamChat` / `pdu.stream_chat()`, and typed stream events `ai_token`, `ai_tool_call`, `ai_component`, `ai_citation` over SSE with RBAC/CSRF protection, live component rendering, and `AbortController` cancellation
4. **Optional Distributed Redis Backend (`pydataui/redis_backend.py`)**
   - `RedisSessionStore` (`_version` CAS optimistic locking + TTL), `RedisAuthStore` (lockout TTL + `jti` revocation), `RedisSharedCache` (distributed ISR HTML, `revalidate_tag()` ledger, `/_pdu/image` WebP cache), and `ChannelHub.bind_redis()` pub/sub via `storage="redis://..."` or `cache_url="redis://..."`
5. **Typed `@pdu.island` JS/React Bridge, Zero-Build Inline JS, `pdu.canvas` & Vite Hook (`pydataui/islands.py`, `pdu-bridge.js`)**
   - `@pdu.island` validates props with Pydantic V2 before rendering `data-pdu-island` / `data-pdu-src` / `data-pdu-props` and auto-mounts on page load + `htmx:afterSettle`
   - **Zero-build inline JS DX (`v2.2.2`):** `@pdu.island("Sketch", inline_js="export function mount(el, props) { ... }")` serves bundled ES modules directly from `/_pdu/island/<slug>.js` with ETag caching — no `npm` or `package.json` required
   - **Built-in 60–120 FPS Canvas Island (`v2.2.2`):** `pdu.canvas()` / `CanvasBoard` provides an interactive HTML5 pointer-events canvas (with optional `input_name` PNG form export) using zero Python round-trips per stroke
   - **Optional React/Vite CLI Scaffold (`v2.2.2`):** `pydataui add island <Name>` scaffolds `package.json`, `vite.config.js`, and `islands/<slug>.jsx`, automatically compiled when running `pydataui build`
6. **Built-In Async `@app.cron` Scheduler, Live Dev Inspector & Self-Benchmark CLI (`pydataui/cron.py`, `pydataui/cli/bench.py`)**
   - `@app.cron` / `@pdu.cron` supporting numeric intervals and 5-field UTC cron expressions (`*/5 * * * *`, `@daily`) synced with FastAPI startup/shutdown
   - Debug-gated `/_pdu/inspector` & `/_pdu/inspector.json` (`404` when `debug=False` and `reload=False`), including route inventory, cron telemetry, recent request traces, and runtime warnings (`slow_handler`, `large_session`)
   - **`pydataui bench` (`v2.2.2`):** Concurrent ASGI load + latency percentiles (`p50`/`p95`/`p99`) + Python `tracemalloc` heap delta + two-client session isolation check against your real `app.py`

### DX & Concurrency Hardening (`v2.2.2`)
- **Per-session locking in `SessionManager` (`pydataui/session.py`):** Session store I/O (`get`, `save`, `touch`, `delete`) uses per-session locks (`_lock_for(session_id)`) instead of holding a worker-global lock across external Postgres/Redis calls, preventing slow DB/Redis saves for User A from blocking User B.
- **Non-blocking HTMX event dispatch (`pydataui/app.py`):** `POST /_pdu/event/{state}/{method}` executes synchronously declared `@state.action` methods off the asyncio event loop via `asyncio.to_thread(...)`, keeping async SSE `StreamChat`, WebSockets, and `/_pdu/health` responsive.
- **Opt-in Offline Action Queue & Enhanced Service Worker (`v2.2.2`):** `App(offline_queue=True)` + `pdu.offline_banner()` save non-GET HTMX mutations into `localStorage` on disconnect/`htmx:sendError`, refresh `/_pdu/csrf`, and replay queued actions FIFO when `'online'` returns; `/_pdu/sw.js` caches `/_pdu/static/`, `/_pdu/island/`, and `/static/` assets (plus visited HTML documents when `offline=True` or `offline_queue=True`).

### Client-First Zero-Round-Trip, UX & Curated Themes (`2.23.0`)
- **Pydantic -> 0 ms Client Form Validation (`pydataui/client_runtime.py`, `pydataui/dx.py`, `pydataui/db.py`, `pdu-bridge.js`):** `pdu.form(..., schema=Model)`, `Form(..., schema=Model)`, and `/admin` forms extract Pydantic V2 schema constraints (`required`, `minlength`, `maxlength`, `min`, `max`, `exclusive_min`/`exclusive_max`, `step`, `pattern`, `email`/`url`) onto inputs + `data-pdu-schema` so invalid submissions abort in the browser (`0 ms`, `0` server round-trips), while the server still runs `model_validate()`.
- **Track 2 `ClientState`, List Mutations, `@client_computed` & Zero-Script Chrome (`pydataui/client_runtime.py`, `components/`):** Declarative `pdu.ClientState` subclasses support `.toggle()`/`.set()`/`.inc()`/`.dec()` AND client list mutations (`.append()`, `.push()`, `.append_from()`, `.remove()`, `.remove_at()`, `.clear()`, `.each()`), arithmetic/ternary helpers (`+`, `-`, `*`, `/`, `[key]`, `.trim()`, `.format()`, `.when()`), `@client_computed`, and `<template x-for>` `client_list()`. Combined with unified `Tabs` / `Accordion` (`AccordionItem`), `Combobox` (searchable single/multi-select tags), `SortableList` (HTML5 drag + Up/Down controls), client-toggleable `Modal`/`Drawer`, and `client_first=True`, UI interactions stay in the browser with `0` HTTP events.
- **Focus-Preserving DOM Morphing & Next.js-Style Top Loading Bar (`pydataui/config.py`, `renderer.py`, `templates.py`, `pdu-bridge.js`):** Enabled by default across Track 1 & Track 2 (`AppConfig.dom_morph = True`, `AppConfig.loading_bar = True`), HTMX `innerHTML` swaps morph DOM nodes in place to preserve focused inputs, cursor selection, scroll offsets, and mounted `@pdu.island` subtrees, while `#pdu-top-loader` renders a smooth navigation progress bar on page transitions and user-triggered fetches (automatically skipping `[data-pdu-silent="true"]` polling fragments).
- **Micro-Swaps & Asset Slimming (`pydataui/app.py`, `pydataui/session.py`, `pydataui/compiler/renderer.py`):** Added `@app.fragment` fast-path bypassing full page rebuilds, wired `AppConfig.partial_re_render=True` for safe leaf-bound `hx-swap-oob="outerHTML"` + `HX-Reswap: none` micro-patches (with automatic structural fallback), `_fast_clone` in `Session.snapshot_baseline()`, `App(tailwind_cdn=False)` to skip external Tailwind Play CDN runtime JS, and pre-compressed gzip caching in `/_pdu/static/`.
- **Claude Classical Editorial, GitDiagram Neo-Brutalist & 32 Curated Studio Themes (`pydataui/styling/theme.py`, `dx.py`, `compiler/templates.py`):** Added `claude` + 9 warm editorial/retro/modern studio themes (`claude_retro`, `paperback`, `matcha`, `espresso`, `nordic`, `lavender`, `bauhaus`, `sunset_retro`, `midnight_ink`), 12 popular frontend/developer design systems (`gitdiagram`, `neo_lime`, `neo_amber`, `neo_sky`, `vercel`, `linear`, `stripe`, `supabase`, `catppuccin`, `tokyo_night`, `dracula`, `aurora_glass`), AND 10 modern AI/dev flagship themes (`raycast`, `cursor`, `notion`, `figma`, `openai`, `perplexity`, `arc`, `mintlify`, `monokai`, `cyber_neo`) with structural brutalist/elevated/glass CSS surface profiles across Track 1 & Track 2 (`52` built-in themes total). See [Theme Customization & Visual Gallery](CUSTOMIZATION.md).
- **High-Appeal UI Primitives & Visual Polish (`v2.26.0`):** Added `0 ms` client-side live `ThemePicker` (`pdu.theme_picker()`), `BentoGrid`/`BentoCard` (`pdu.bento_grid`/`pdu.bento_card`), AI `ThinkingBlock` (`pdu.thinking`), 0 ms `PromptChips` (`pdu.prompt_chips`), Track 1 `pdu.command_palette()`, built-in SVG vector presets for `Empty(preset=...)`, theme-aware copyable `JSONViewer`, SVG `pdu.theme_toggle()`, responsive mobile sidebar drawer toggle, and fixes for `Breadcrumb` separators, `Tabs(variant='line')` active underline, `.hidden` CSS cascade order, `Modal`/`Drawer` theme inheritance, and `Toast` dismiss safety.
- **Instant Prefetched Navigation & Client Inspector (`pydataui/config.py`, `compiler/renderer.py`, `dx.py`, `pdu-bridge.js`):** `pdu.page_link()` / `pdu.outlet_link()` now prefetch into an in-memory HTML cache (30 s TTL) and swap the target on click without a network round-trip, with history/popstate, `aria-current`, title updates, and optional View Transitions. `App(instant_nav=False)` opts out globally. `App(client_inspector=True)` (or `pdu.set_page_config(client_inspector=True)`) mounts a floating Alpine `$store.pdu` inspector with live JSON, snapshots, restore/reset, and an htmx/navigation/offline event log. See [Client-Side & SSR Guide](CLIENT_SIDE_AND_SSR_GUIDE.md#35-instant-prefetched-navigation-nextjs-link-parity).

---

## 2. What Is Not Built-In / Partial ("What's Not")

| Area | Current Behavior / Partial Limitation | Practical Solution |
|---|---|---|
| **Offline-First Multi-Table Conflict Resolution** | `offline=True` removes external CDN URLs for air-gapped servers (and disables Tailwind Play CDN JIT unless CSS is compiled with `pydataui build --css-only`). `offline_queue=True` queues discrete HTMX mutations linearly in `localStorage` (up to 50 items) without CRDT/SQLite-WASM local queries. | Use `offline=True` + `pydataui build --css-only` for air-gapped networks; move offline-heavy editors/search into `@pdu.island` backed by IndexedDB / SQLite-WASM + a custom SW if full disconnected workflows are required. |
| **Network Latency on Server-Driven Actions** | Only `@state.action` server mutations require an HTTP round-trip (`POST /_pdu/event/...`); arbitrary CPython logic inside callbacks cannot execute client-side without WASM/JS. | Use `pdu.ClientState`, `client_ref`, `client_first=True`, client-mode `Modal`/`Drawer`/`Tabs`, and `pdu.form(schema=...)` for 0 ms browser UI & form validation; keep `@app.fragment` / `partial_re_render=True` for compact server mutations. |
| **True Client-Side Router & Route Loaders** | Instant prefetched navigation (`page_link` / `outlet_link`, `data-pdu-prefetch`) removes the network wait for known links, but there is no client route manifest, route-level loader/error boundaries, or per-route code splitting — routes are still Python decorators rendered by the server. | Model nested layouts with `pdu.outlet()` + `pdu.outlet_link()`; reach for an `@pdu.island` (inline JS or React/Vite) only when an entire screen must run client-side. |
| **CPython GIL & Long-Running Background Jobs** | `asyncio.to_thread` frees the event loop for I/O waits, while heavy CPU Python loops still hold the GIL in that worker process. Built-in `@pdu.background` runs inside local `ThreadPoolExecutor` / `ProcessPoolExecutor` and does not survive worker crashes or restarts. | Use `@pdu.background(..., mode="process")` for short per-request CPU bursts, deploy multiple Uvicorn/Granian workers (`--workers N`), and use Celery/ARQ/RQ over Redis for durable cross-restart retries. |
| **React / TypeScript Dev Workflow in Islands** | Writing third-party React/TS npm widgets inside `islands/*.jsx` re-introduces Node/Vite into your project, lacks unified hot-module replacement inside `pydataui run --reload`, and does not auto-generate Pydantic schemas from `.tsx`. | Use built-in pure-Python components and `@pdu.island(inline_js=...)` first; only reach for Vite `islands/` when wrapping high-value npm widgets (`react-flow`, `tiptap`, `@tanstack/react-table`). |
| **Synthetic Reference Benchmarks (`BENCHMARKS.md`)** | [BENCHMARKS.md](BENCHMARKS.md) reports microbenchmarks (`ab` / `wrk` on minimal handlers), not your app's DB queries, auth checks, HTML size, or `Session.snapshot_baseline` cloning / JSON serialization cost when storing large session dicts. | Always benchmark your real app under realistic session sizes using `pydataui bench app.py -n 200 -c 25` plus k6/Locust multi-step user journeys; keep large DataFrames in `app.db` / `RedisSharedCache`, not `session_state`. |
| **Ecosystem Scale vs. React** | PyDataUI (`v2.26.1`) is much younger than React with fewer community third-party plugins, fewer IDE JSX affordances, and fewer long-term production case studies. | Rely on standard FastAPI routers (`app.fastapi`), Pydantic V2 models, Postgres/Redis, and Playwright E2E tests in your repo; wrap proven npm libraries cleanly behind `@pdu.island`. |

---

## 3. What Is Architecturally Not Possible At All

These constraints follow directly from CPython + ASGI + browser physics and cannot be "configured away":

1. **Running Server-Side CPython Application Logic Offline Inside an Isolated Browser Tab:**
   - `@app.page`, `@state.action`, `app.db`, `AuthManager`, PyTorch, DuckDB, and Pandas run inside your Python ASGI server — **not** in the browser DOM. When the server is unreachable, server callbacks cannot run until connectivity resumes (unless re-implemented in client JS/`@pdu.island`).
2. **Driving 60–120 FPS Frame Loops Over HTTP Round-Trips:**
   - Achieving `< 8.3 ms`–`16.6 ms` frame pacing (`pointermove` physics, Figma vector pan/zoom, video scrubbing, WebGL shaders) over network HTTP + HTML morphing is physically impossible across the wire. High-frequency frame loops **must** execute natively in client JavaScript (`pdu.canvas()`, Chart.js, Plotly, WebGL/PixiJS `@pdu.island`).
3. **True Parallel Multi-Core Pure-Python Bytecode Inside One Standard CPython Worker Process:**
   - Under standard GIL CPython builds, one CPU-bound Python thread blocks CPU concurrency in that process. Horizontal CPU scaling requires multi-process workers (`--workers N`, `ProcessPoolExecutor`, or separate worker queues).
4. **Sharing React Context Providers Directly Across Disconnected Server HTML Subtrees Without a Client React Root:**
   - Because PyDataUI renders server HTML shells swapped by HTMX rather than maintaining a client-side React Fiber tree across the whole document, React libraries inside `@pdu.island` cannot implicitly inherit a parent React Router or Redux Context unless wrapped together inside one island mount root. If 80%+ of your application depends on tightly coupled cross-tree React libraries, build a React/Next.js SPA backed by FastAPI instead.

---

## 4. Verification Scope & Test Details (`v2.26.1`)

Before tagging or publishing `v2.26.1`, tests explicitly verify:
- **Live local ASGI + SQLite + FastAPI `TestClient` tests** ([test_v2_2_0_platform_features.py](https://github.com/rajboopathiking/pydataui/blob/main/tests/test_v2_2_0_platform_features.py), [test_v2_2_0_dx_resilience.py](https://github.com/rajboopathiking/pydataui/blob/main/tests/test_v2_2_0_dx_resilience.py)):
  - Pillar 1 SQLite DDL + `ALTER TABLE` default decoding + `/admin` RBAC/CSRF CRUD + CLI `pydataui db migrate`
  - Pillar 2 OAuth state check + session rotation + single-use magic links + `LoginPage` social links *(with mocked async `exchange_code` rather than live GitHub/Google OAuth servers)*
  - Pillar 3 `StreamChat` + `@app.ai_stream` SSE (`token`, `tool`, `component`, `citation`, `done`) + RBAC/CSRF
  - Pillar 4 `RedisSessionStore` CAS, `RedisAuthStore` lockout/revocation, cross-app ISR + `revalidate_tag`, `RedisSharedCache` images, and `ChannelHub.bind_redis()` pub/sub *(against an in-memory `_FakeRedis` client double rather than a live `redis-server`)*
  - Pillar 5 Pydantic `@pdu.island` validation + inline `/_pdu/island/{slug}.js` + `CanvasBoard` (`pdu.canvas`) + Vite hook *(verified against a local fake executable rather than downloading npm packages)* + `pydataui add island`
  - Pillar 6 `CronScheduler` UTC parsing + execution/error isolation + production `404` / dev `200` `/_pdu/inspector` + `slow_handler` / `large_session` warnings
  - Runtime hardening: `SessionManager` cross-session non-blocking test under simulated slow I/O, async `event_handler` non-blocking `/_pdu/health` concurrency race, `offline_queue=True` meta/SW/JS queue hooks + `pdu.offline_banner()`, and `pydataui bench` concurrency/latency/isolation checks
  - Client-first layer (`tests/test_v2_3_client_first.py`): Pydantic constraint extraction + HTML5/`data-pdu-schema` wiring across `pdu.form`, Track 2 `Form`, and `/admin`; `ClientState` + `client_when` + client `Tabs`/`Modal`/`Drawer` + `client_first=True`; `@app.fragment` fast-path + `partial_re_render=True` OOB micro-patches & structural fallback + `_fast_clone` isolation; `tailwind_cdn=False` and static gzip negotiation
  - Modern UI layer (`tests/test_v2_3_client_first.py`): 52-theme catalog + `raycast` dark default, `arc` glass blur and `cyber_neo` brutalist surfaces; `ThemePicker` 0 ms token payload, `BentoGrid`/`BentoCard`, `PromptChips`, `ThinkingBlock`, SVG `Empty` presets, copyable `JSONViewer`, and Breadcrumb/Tabs/Modal/Drawer/Toast fixes
  - Instant navigation & client inspector (`tests/test_v2_23_1_client_nav_inspector.py`): prefetch cache, `aria-current` state, and `$store.pdu` inspector meta defaults/opt-in/opt-out
- **CI test suite scope:** Runs `pytest tests/ -q --ignore=tests/test_browser_security.py` and `mkdocs build --strict`. Note that Playwright real-browser DOM E2E execution for `offline_queue` localStorage replay, `pdu-bridge.js` client schema rejection before network POST, and live pointer drawing is outside the headless unit test run unless Playwright tests are executed separately.
