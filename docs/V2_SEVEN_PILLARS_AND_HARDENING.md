# PyDataUI v2 — Seven Pillars & Production Hardening

**Version:** `2.0.0` · **Status:** Stable

PyDataUI v2 is the supported baseline for production deployments. It combines the seven-pillar feature set introduced in 1.9.6 with the hardening contract in section 8. There are no breaking public API changes from 1.9.x.

| # | Pillar | Primary API |
|---|--------|-------------|
| 1 | Stateless signed sessions | `App(storage="signed")`, `SignedCookieSessionStore` |
| 2 | Declarative bindings + offline drafts | `Form`, `data-pdu-toggle`, `data-pdu-modal`, `data-pdu-tab`, `data-pdu-draft-scope` |
| 3 | Background tasks + SSE | `@background`, `task_progress`, `task_status`, `cancel_task` |
| 4 | URL query state | `query_state` |
| 5 | Virtual tables | `VirtualTable` |
| 6 | Unified RBAC | `@protect`, `@require_role`, `@app.api(roles=...)` |
| 7 | SEO static pages | `@app.static_page`, `/sitemap.xml`, `/robots.txt` |

---

## 1. Stateless Signed Sessions

Store the entire session in an HMAC-signed cookie (no Redis or database) while keeping every worker stateless.

```python
from pydataui import App

app = App(
    storage="signed",
    session_secret_file="/run/secrets/pydataui_session.secret",
    session_cookie_max_bytes=4000,
)
```

- Cookie format: `v1.<base64url(zlib(json))>.<hmac_sha256>`.
- `HttpOnly` + `SameSite=Lax`; `Secure` follows `cookie_secure=True`.
- Secret resolution order: explicit `session_secret=` → `PYDATAUI_SESSION_SECRET` → `session_secret_file=` → generated `.pydataui_signed_secret` (`0600`).
- All replicas must share the same secret. In containers, inject `PYDATAUI_SESSION_SECRET` or mount a shared secret file.
- Payloads are capped at `session_cookie_max_bytes` (default 4000). Oversized sessions raise `ConcurrencyError` before the browser rejects the cookie. Keep large data in your database or use `storage="sqlite:///..."`.

> Multi-worker note: authenticated user records live in the configured auth store. If auth is enabled across replicas, back it with SQLite/Postgres rather than the default in-memory store.

---

## 2. Declarative Bindings & Offline Drafts

```python
from pydataui import App
from pydataui.components import Button, Container, Form, Input, TextArea

app = App(title="Profile")

@app.page("/profile")
def profile():
    return Container(
        Form(
            Input("Name", name="name"),
            TextArea("Bio", name="bio"),
            Button("Save", type="submit"),
            **{"data-pdu-draft-scope": "profile"},
        )
    )
```

- Unsubmitted inputs are saved to `sessionStorage` and restored after reload/navigation.
- Drafts clear after a successful HTMX submit. Password and file inputs are never persisted.
- Toggles, modals, and tabs work with plain attributes: `data-pdu-toggle`, `data-pdu-modal`, `data-pdu-modal-close`, `data-pdu-tab`, `data-pdu-panel`.

---

## 3. Background Tasks with SSE Progress

```python
from pydataui import App, State, background, cancel_task, task_progress, task_status
from pydataui.components import Button, Container

@background                      # mode="process" for CPU-bound work
def train_model(rows):
    for step in range(10):
        task_progress(step * 10, f"Epoch {step + 1}")
    return {"accuracy": 0.94}

class TrainingState(State):
    task_id: str = ""

    def start_training(self):
        self.task_id = train_model(ROWS)

    def cancel_training(self):
        cancel_task(self.task_id)    # cooperative once running

app = App(title="Training")

@app.page("/")
def training_page():
    return Container(
        Button("Start training", on_click=TrainingState.start_training, variant="primary"),
        task_status(TrainingState.task_id, label="Training") if TrainingState.task_id else None,
        Button("Cancel", on_click=TrainingState.cancel_training),
    )
```

- Threads for I/O, processes for GIL-free CPU work. Process-mode functions must be importable (module-level).
- `GET /_pdu/tasks/{id}` returns JSON-safe status; DataFrames, dates, sets, and NaN become strings/`null`.
- `GET /_pdu/tasks/{id}/stream` is the SSE feed used by `task_status`: it starts with `retry: 3000`, sends `: keepalive` comments during silent periods, and closes on `done`, `error`, or `cancelled`.
- Task endpoints are owner-scoped to the session that created the task (`403` otherwise).
- Retention defaults: completed tasks expire after 1 hour and the registry keeps at most 200 entries. Instantiate `TaskRegistry(max_tasks=..., ttl_seconds=...)` if you need different limits for a custom registry.

---

## 4. Typed URL Query State

```python
from pydantic import BaseModel
from pydataui import App, VirtualTable, query_state
from pydataui.components import Container

class OrderFilters(BaseModel):
    region: str = "APAC"
    year: int = 2025
    tags: list[str] = []

app = App(title="Orders")

@app.page("/orders")
def orders():
    filters = query_state(OrderFilters)
    return Container(
        VirtualTable(load_orders(filters.region, filters.year), page_size=50),
    )
```

- Values are coerced and validated against the Pydantic model, then synced into session state.
- `HX-Push-Url` keeps the browser URL shareable and Back/Forward-safe.
- Unrelated params (pagination, UTM) are preserved; lists emit repeated params (`tags=a&tags=b`) and accept comma-separated values (`?tags=a,b`).
- Invalid payloads log a warning and fall back to declared defaults.

---

## 5. Virtual Tables for 1M+ Rows

```python
from pydataui import VirtualTable

VirtualTable(orders_df, page_size=50, height="520px")
```

- Server-side search, sort, and pagination over pandas, polars, DuckDB relations, Arrow tables, or `callable(offset, limit, sort_by, sort_dir, query) -> (rows, total, columns)`.
- Only one page is rendered into the DOM; slice `limit` is clamped to 500.
- The table id is bound to the registering browser session; another session receives `403`.
- Registry is process-local (LRU, 256 tables): use sticky sessions behind a load balancer, or construct the table on each request for stateless routing.

---

## 6. Unified RBAC Guards

```python
from pydataui import App, protect

app = App(title="Admin")

@app.page("/admin")
@protect(roles=["admin"])
def admin_page():
    ...

@app.api("/api/admin", roles=["admin"])
def admin_api():
    ...
```

- One decorator for pages, API routes, and event callbacks.
- HTMX requests get `401` + `HX-Redirect`; browser requests redirect (`303`); JSON clients get structured `401/403`.
- Mutating cookie-authenticated requests enforce CSRF; bearer/API-key clients are exempt.
- If authentication is not configured, protected routes fail closed with `401` instead of silently allowing access.

---

## 7. SEO Static Pages

```python
from pydataui.components import Heading

@app.static_page(
    "/pricing",
    title="Pricing | Acme",
    description="Simple, usage-based pricing.",
    og_image="https://cdn.acme.com/og/pricing.png",
    cache_max_age=3600,
    revalidate=True,
)
def pricing():
    return Heading("Pricing")
```

- OpenGraph, Twitter card, description, and canonical tags are emitted server-side.
- `ETag` + `Cache-Control` are returned; `If-None-Match` yields `304`.
- `revalidate=True` re-renders on each request but keeps a stable ETag by normalizing regenerated component ids. `cache_max_age=0` disables caching.
- Canonical/sitemap URLs honor `X-Forwarded-Proto`/`X-Forwarded-Host`, `root_path`, or `App(base_url=...)`.
- `/sitemap.xml` lists static pages with `lastmod`; `/robots.txt` points at the sitemap.

---

## 8. v2 Hardening Contract

The following behaviors are guaranteed in v2 and covered by `tests/test_v2_0_0_hardening.py`:

1. **JSON-safe task payloads** — non-JSON task results never break `GET /_pdu/tasks/{id}`.
2. **Bounded task memory** — TTL and capacity pruning apply to every registry lookup/create.
3. **Cooperative cancellation** — `cancel_task()` marks queued/running work cancelled; late completions cannot flip the status back.
4. **Process cleanup** — per-task process executors shut down after completion.
5. **Owner-scoped data** — tasks and virtual tables are readable only by the creating browser session.
6. **Configurable signed sessions** — `session_secret_file`, `session_cookie_max_bytes`, and lazy secret creation are wired through `App`.
7. **Resilient SSE** — retry hints, keepalive comments, `cancelled` terminal state.
8. **URL fidelity** — query-state pushes preserve unrelated parameters and round-trip list filters.
9. **Cache-correct static pages** — revalidation, per-page max-age, proxy-aware URLs, normalized ETags, `lastmod`, and `robots.txt`.

### Production checklist

- [ ] Set a shared `PYDATAUI_SESSION_SECRET` (or mount `session_secret_file`) on every replica.
- [ ] Use SQLite/Postgres storage when sessions or auth must survive restarts and scale horizontally.
- [ ] Put large datasets behind `VirtualTable` and use sticky sessions (registry is process-local).
- [ ] Keep `offline=True` when serving air-gapped deployments; no CDN is required.
- [ ] Verify `/robots.txt` and `/sitemap.xml` after setting `base_url` or proxy headers.
- [ ] Run `pytest tests/test_v2_0_0_hardening.py` after upgrading.

---

## Verify

```bash
PYTHONPATH=. python -m pytest tests/test_v2_0_0_hardening.py -v
```

See also: [Client-Side Reactivity & SSR Guide](CLIENT_SIDE_AND_SSR_GUIDE.md) · [Authentication & RBAC](AUTHENTICATION.md) · [Production Readiness](PRODUCTION_READINESS.md).
