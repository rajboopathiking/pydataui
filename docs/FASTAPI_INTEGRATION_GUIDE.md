# FastAPI + PyDataUI Complete Integration Guide (v2 / 2.1.2)

> **Build APIs and UIs on the exact same `FastAPI` instance — same process, same event loop, same Pydantic models, same dependencies, and zero fear.**

Unlike Streamlit (which runs a separate Tornado server and re-executes your script on every click) or dual-runtime transpilers (which split Python from a separate Node.js frontend), **PyDataUI's default ASGI engine (`FastAPIEngine`) wraps a real `fastapi.FastAPI` instance directly** ([pydataui/backend.py](https://github.com/rajboopathiking/pydataui/blob/main/pydataui/backend.py)).

Whether you are adding REST endpoints to a PyDataUI Track 1 (`pdu.*`) dashboard or embedding an admin UI inside an existing FastAPI monolith, you keep **100% of FastAPI**: `APIRouter`, Pydantic v2 validation, `Depends()`, `BackgroundTasks`, `StreamingResponse`, `CORSMiddleware`, `lifespan`, Swagger UI (`/docs`), `TestClient`, and `uvicorn` / `gunicorn`.

---

## Table of Contents

1. [How Close Are FastAPI and PyDataUI?](#1-how-close-are-fastapi-and-pydataui)
2. [Pick Your Integration Pattern in 10 Seconds](#2-pick-your-integration-pattern-in-10-seconds)
3. [Pattern A: Unified App (Track 1 `pdu.get_fastapi()` + Routers + Middleware)](#3-pattern-a-unified-app-track-1-pduget_fastapi--routers--middleware)
4. [Pattern B: Mount PyDataUI Inside an Existing FastAPI Service](#4-pattern-b-mount-pydataui-inside-an-existing-fastapi-service)
5. [Pattern C: RBAC & CSRF-Guarded Internal Endpoints (`@app.api`)](#5-pattern-c-rbac--csrf-guarded-internal-endpoints-appapi)
6. [Dependencies, Lifespan, CORS, Streaming & WebSockets](#6-dependencies-lifespan-cors-streaming--websockets)
7. [Authentication, Session Cookies & Swagger Hardening](#7-authentication-session-cookies--swagger-hardening)
8. [No-Fear Guarantees & Gotchas Checklist](#8-no-fear-guarantees--gotchas-checklist)
9. [Copy-Paste Testing Guide (`TestClient` & `httpx`)](#9-copy-paste-testing-guide-testclient--httpx)
10. [Production Uvicorn / Gunicorn Checklist](#10-production-uvicorn--gunicorn-checklist)

---

## 1. How Close Are FastAPI and PyDataUI?

PyDataUI does **not** sit next to FastAPI over HTTP — it runs **directly inside FastAPI**:

```mermaid
flowchart TD
    Client["Browser / SDK / curl / TestClient"] --> ASGI["Uvicorn / Granian ASGI Server"]

    subgraph SameProcess["Single Python Process & Event Loop"]
        ASGI --> RootApp["fastapi.FastAPI instance<br/>(pdu.get_fastapi() / app.fastapi / parent_api)"]
        RootApp -->|"GET / or /ui/*"| Pages["PyDataUI SSR Pages + Sidebar<br/>(Track 1 pdu.* or Track 2 App)"]
        RootApp -->|"POST /_pdu/event/*"| HTMX["HTMX Partial Event Handlers<br/>(No full-script reruns)"]
        RootApp -->|"WS /_pdu/ws/*"| WS["PyDataUI ChannelHub & FastAPI WebSockets"]
        RootApp -->|"GET/POST /api/v1/*"| Routes["Your FastAPI @api.get / APIRouter / Depends"]
        RootApp -->|"GET /docs"| Docs["OpenAPI 3.1 Swagger UI"]
        Shared[("Shared Memory: ML Models, DB Pools, session_state")]
        Pages -. "0ms in-process" .-> Shared
        Routes -. "0ms in-process" .-> Shared
    end
```

### Direct FastAPI Escape Hatches Built Into PyDataUI

| Goal | Track 1 (`import pydataui as pdu`) | Track 2 (`App`) |
| :--- | :--- | :--- |
| Get the underlying `FastAPI` instance | `api = pdu.get_fastapi()` | `api = app.fastapi` |
| Get the ASGI callable (`uvicorn`, `TestClient`) | `pdu.get_app().asgi_app` (same `FastAPI` object) | `app.asgi_app` |
| Attach a FastAPI `APIRouter` | `pdu.get_app().include_router(router)` or `api.include_router(router)` | `app.include_router(router)` |
| Attach Starlette/FastAPI Middleware (CORS, etc.) | `pdu.get_app().add_middleware(...)` or `api.add_middleware(...)` | `app.add_middleware(...)` |
| Register RBAC/CSRF-protected custom endpoints | `@pdu.get_app().api("/path", method="POST", roles=[...])` | `@app.api("/path", method="POST", roles=[...])` |
| Mount inside an existing `FastAPI()` app | `pdu.mount(parent_api, pdu.get_app(), path="/ui")` | `pdu.mount(parent_api, dashboard, path="/ui")` or `dashboard.mount_to(parent_api, path="/ui")` |

---

## 2. Pick Your Integration Pattern in 10 Seconds

| Situation | Recommended Pattern | Why |
| :--- | :--- | :--- |
| **Starting a new Data/AI app** that needs a modern UI + REST endpoints (`/docs`, Pydantic, `Depends`) | **Pattern A (`api = pdu.get_fastapi()`)** | Everything lives at root `/`: zero subpath prefixing, every Track 1 helper works out of the box, supports `pdu.run()`, `uvicorn main:api`, and `pdu.run_tui()`. |
| **Adding a dashboard to an existing FastAPI backend** that already owns `/`, `/api/*`, `lifespan`, and `/docs` | **Pattern B (`pdu.mount(parent_api, ui_app, path="/ui")`)** | Leaves your existing FastAPI routes, cookies, middleware, and OpenAPI schema completely untouched. Supports mounting multiple isolated dashboards (`/portal`, `/admin`). |
| **Adding internal/admin endpoints** that should automatically reuse PyDataUI's login session, API keys (`pdu_live_...`), roles, and CSRF token | **Pattern C (`@app.api(..., roles=[...])`)** | Protects custom API routes with PyDataUI's `_guard_request` while still registering standard FastAPI OpenAPI schemas. |

---

## 3. Pattern A: Unified App (Track 1 `pdu.get_fastapi()` + Routers + Middleware)

When building a new AI tool or data service, **Pattern A is the simplest and most ergonomic setup**: keep your UI in PyDataUI Track 1 (`import pydataui as pdu`) and use `api = pdu.get_fastapi()` for any FastAPI endpoints, routers, dependencies, and background tasks.

A full runnable version lives at [`examples/fastapi_track1_unified.py`](examples/fastapi_track1_unified.py).

```python
import pydataui as pdu
from fastapi import APIRouter, BackgroundTasks, Depends, Header, HTTPException
from pydantic import BaseModel, Field
from starlette.middleware.cors import CORSMiddleware

# 1. Configure PyDataUI (Track 1 main UI)
pdu.set_page_config(
    title="Inference Gateway & Telemetry",
    layout="wide",
    theme="zinc",
    dark_mode=True,
    swagger_ui_parameters={"filter": True, "persistAuthorization": True},
)

app = pdu.get_app()
api = pdu.get_fastapi()  # Real fastapi.FastAPI instance!

# 2. Attach Starlette / FastAPI Middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["https://app.example.com", "http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 3. Shared in-memory state / queue updated by BOTH FastAPI & UI
JOB_LOG = []

class InferenceRequest(BaseModel):
    prompt: str = Field(..., min_length=1)
    model: str = "llama-3.3-70b"

def require_service_token(x_service_token: str = Header(default="")) -> str:
    if x_service_token != "dev-secret":
        raise HTTPException(status_code=401, detail="Invalid X-Service-Token header")
    return x_service_token

def record_audit_job(model: str, prompt: str) -> None:
    JOB_LOG.append({"model": model, "chars": len(prompt), "status": "completed"})

# 4. Standard FastAPI APIRouter with Pydantic, Depends(), and BackgroundTasks
v1_router = APIRouter(prefix="/api/v1", tags=["Inference API"])

@v1_router.get("/health")
async def health():
    return {"status": "healthy", "jobs_processed": len(JOB_LOG)}

@v1_router.post("/infer", dependencies=[Depends(require_service_token)])
async def infer(payload: InferenceRequest, bg: BackgroundTasks):
    bg.add_task(record_audit_job, payload.model, payload.prompt)
    return {
        "model": payload.model,
        "accepted": True,
        "preview": payload.prompt[:40],
    }

app.include_router(v1_router)

# 5. Track 1 UI (collapsible sidebar + telemetry, reads the same process memory)
with pdu.sidebar():
    pdu.header("Gateway Controls")
    pdu.selectbox("Default Model", ["llama-3.3-70b", "qwen-2.5-72b"], key="model")
    pdu.toggle("Audit Logging", value=True, key="audit")

pdu.title("FastAPI + PyDataUI Gateway")
pdu.metric("Processed API Jobs", lambda: str(len(JOB_LOG)), delta="Live")
pdu.info("Swagger UI is live at /docs and health JSON is at /api/v1/health.")

if __name__ == "__main__":
    # Works equally well with:
    #   uvicorn examples.fastapi_track1_unified:api --reload --workers 4
    #   pydataui tui examples/fastapi_track1_unified.py --once
    #   pdu.run(share=True)  # instant free Cloudflare HTTPS tunnel
    pdu.run(host="127.0.0.1", port=8000)
```

### Run Pattern A Any Way You Like
- **Pure Python**: `python main.py`
- **Production Uvicorn / Multi-Worker**: `uvicorn main:api --host 0.0.0.0 --port 8000 --workers 4`
- **Public HTTPS Demo (Free Cloudflare Quick Tunnel)**: `pdu.run(share=True)` exposes both `/` UI and `/api/v1/*` + `/docs` over `*.trycloudflare.com`
- **SSH / Headless Terminal UI**: `pydataui tui main.py --once` renders the Track 1 UI directly in your terminal

---

## 4. Pattern B: Mount PyDataUI Inside an Existing FastAPI Service

If you already have a FastAPI service in production (with its own `lifespan`, routers, CORS, Sentry, and `/docs`), mount PyDataUI under a prefix such as `/ui` or `/dashboard` using **`pdu.mount(parent_api, ui_app, path="/ui")`** or `ui_app.mount_to(parent_api, path="/ui")`.

> **Important:** Always use `pdu.mount(parent_api, ui_app, path="/dashboard")` or `ui_app.mount_to(...)` rather than calling `parent_api.mount(..., ui_app.fastapi)` directly. `pdu.mount()` sets `ui_app.config.root_path` consistently for mounted PWA manifests, service workers, and error shells before delegating `ui_app.asgi_app`.

### Mounting a Track 1 (`pdu.*`) UI Inside an Existing `FastAPI` Backend

```python
from fastapi import FastAPI
import pydataui as pdu

# 1. Existing FastAPI microservice
api = FastAPI(title="Enterprise Order API", version="2.0.0")

ORDERS = [
    {"id": "ORD-101", "customer": "Acme Corp", "total": "$1,420"},
    {"id": "ORD-102", "customer": "Northwind", "total": "$890"},
]

@api.get("/api/orders")
def list_orders():
    return ORDERS

# 2. Build Track 1 PyDataUI console
pdu.set_page_config(title="Order Console", layout="wide")

with pdu.sidebar():
    pdu.header("Filters")
    pdu.selectbox("Status", ["All", "Shipped", "Pending"], key="status_filter")

def add_sample_order():
    ORDERS.append({"id": f"ORD-{100 + len(ORDERS) + 1}", "customer": "Demo Co", "total": "$500"})

pdu.title("Live Order Operations")
pdu.button("Add Sample Order", on_click=add_sample_order)
pdu.table(ORDERS)

# 3. Mount cleanly under /ops (sets root_path="/ops" automatically)
pdu.mount(api, pdu.get_app(), path="/ops")

# Now served on ONE uvicorn server (`uvicorn app:api`):
#   - Parent REST API:      GET /api/orders
#   - Parent Swagger Docs:  GET /docs
#   - PyDataUI Console:     GET /ops/
#   - Mounted Assets:       GET /ops/_pdu/static/...
#   - Mounted Event POST:   POST /ops/_pdu/event/ActionState/...
#   - Sub-App Swagger Docs: GET /ops/docs
```

### Mounting Multiple Independent PyDataUI Apps (`Track 2`)

When you need separate themes, separate auth policies, or multiple independent teams in one FastAPI backend, create separate `App(...)` instances:

```python
from fastapi import FastAPI
from pydataui import App, Container, Heading, mount

api = FastAPI(title="Gateway API")

portal = App(title="Customer Portal", theme="light", palette="blue")
admin = App(title="Internal Admin", theme="dark", palette="zinc")

@portal.page("/")
def portal_home():
    return Container(Heading("Customer Portal"))

@admin.page("/")
def admin_home():
    return Container(Heading("Internal Admin Console"))

mount(api, portal, path="/portal")
admin.mount_to(api, path="/admin")
```

For a runnable Track 2 example, see [`examples/fastapi_mounting_example.py`](examples/fastapi_mounting_example.py).

---

## 5. Pattern C: RBAC & CSRF-Guarded Internal Endpoints (`@app.api`)

Inside PyDataUI, you have **two complementary ways** to expose JSON/HTTP APIs on the underlying FastAPI app:

1. **`@api.get` / `@api.post` / `APIRouter`** (on `pdu.get_fastapi()` or `parent_api`):
   - 100% pure FastAPI behavior.
   - Use standard FastAPI `Depends(...)`, OAuth2, JWT bearer headers, external webhooks, and SDK endpoints.
   - No PyDataUI cookie/CSRF guard runs unless you add FastAPI dependencies yourself.
2. **`@app.api(path, method="POST", public=False, roles=("admin",))`**:
   - Registers the route on FastAPI **wrapped with PyDataUI's `_guard_request`** ([pydataui/app.py](https://github.com/rajboopathiking/pydataui/blob/main/pydataui/app.py)).
   - Enforces CSRF (`X-CSRF-Token`) on write methods (`POST`, `PUT`, `PATCH`, `DELETE`) when browser session auth is active, verifies PyDataUI `AuthManager` session tokens or `Bearer pdu_live_...` API keys, checks `roles`, and automatically normalizes an unannotated `request` argument to FastAPI's `Request`.
   - Set `public=True` when an `@app.api(...)` route should bypass `AuthManager` login requirements.

```python
from fastapi import Request
from pydantic import BaseModel
from pydataui import App

app = App(title="Secure Internal Portal")

class ScalePayload(BaseModel):
    replicas: int

@app.api("/internal/ping", method="GET", public=True)
async def ping():
    return {"ok": True}

@app.api("/internal/scale", method="POST", roles=("admin",))
async def scale_cluster(payload: ScalePayload, request: Request):
    return {"scaled_to": payload.replicas}
```

Additionally, every Track 2 `State` subclass automatically exposes OpenAPI REST routes under `/api/{StateName}` (controlled by `AppConfig.auto_api = True`, `api_prefix="/api"`).

---

## 6. Dependencies, Lifespan, CORS, Streaming & WebSockets

### FastAPI `lifespan` (Load Models & DB Pools Once)

When using **Pattern B (`parent_api = FastAPI(...)`)**, pass `lifespan=...` to your parent FastAPI app as usual. Note that Starlette `Mount` sub-apps do not automatically invoke their own standalone lifespan handlers — managing shared resources (DB engines, HTTPX clients, loaded LLMs) on the root app (`parent_api` or `api.router.lifespan_context` in Pattern A) keeps startup and shutdown deterministic:

```python
from contextlib import asynccontextmanager
import pydataui as pdu

RESOURCES = {}

@asynccontextmanager
async def lifespan(fastapi_app):
    RESOURCES["model"] = "loaded-embedding-index"
    yield
    RESOURCES.clear()

pdu.title("RAG Console")
pdu.metric("Index State", lambda: RESOURCES.get("model", "not loaded"))

api = pdu.get_fastapi()
api.router.lifespan_context = lifespan
```

### CORS Middleware

Attach `CORSMiddleware` either on `pdu.get_app().add_middleware(...)` (Pattern A) or on your `parent_api` (Pattern B) **before** handling requests:

```python
from starlette.middleware.cors import CORSMiddleware
import pydataui as pdu

pdu.get_app().add_middleware(
    CORSMiddleware,
    allow_origins=["https://studio.example.com"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
```

### SSE Streaming + Bi-Directional WebSockets Together

Because both SSE endpoints and WebSockets share FastAPI's async event loop:

```python
import asyncio
import pydataui as pdu
from starlette.responses import StreamingResponse

api = pdu.get_fastapi()

@api.get("/api/stream")
async def sse_tokens():
    async def gen():
        for tok in ["FastAPI ", "and ", "PyDataUI ", "unified."]:
            await asyncio.sleep(0.05)
            yield f"data: {tok}\n\n"
    return StreamingResponse(gen(), media_type="text/event-stream")

@pdu.channel("telemetry")
async def push_telemetry():
    while True:
        await asyncio.sleep(2)
        yield pdu.metric("Queue Depth", "4 active")

with pdu.live_channel("telemetry"):
    pdu.metric("Queue Depth", "Connecting...")
```

> Both standard `@api.websocket("/ws/custom")` routes on `pdu.get_fastapi()` and PyDataUI's `@pdu.channel(...)` channels run on the exact same ASGI server.

---

## 7. Authentication, Session Cookies & Swagger Hardening

### Cookie & Header Coexistence

| Mechanism | Managed By | Touches Existing FastAPI Auth? |
| :--- | :--- | :--- |
| `pdu-session` (`HttpOnly`, `SameSite=Lax`) | PyDataUI `SessionManager` | **No** — isolated cookie name; never overwrites JWTs or parent session cookies. |
| `Authorization: Bearer <jwt>` or custom headers | Your FastAPI `Depends(...)` | **No** — passed straight through to FastAPI route handlers. |
| `Authorization: Bearer pdu_live_...` | PyDataUI `AuthManager` | Used for `@app.api(...)` and `/api/{StateName}` API key scopes. |

### OpenAPI & Swagger UI (`/docs`) Configuration

Understand the exact rules verified in PyDataUI v2 (2.1.2):

- **Customize or role-protect Swagger UI at runtime** (`Track 1` or `Track 2`):
  ```python
  pdu.set_page_config(
      docs_roles=["admin"],  # Require PyDataUI 'admin' role to view /docs & /openapi.json
      swagger_ui_parameters={
          "filter": True,
          "defaultModelsExpandDepth": -1,
          "syntaxHighlight.theme": "monokai",
          "persistAuthorization": True,
      },
  )
  ```
- **Completely disable `/docs` and `/openapi.json` (404 in hardened production)**:
  Configure `docs_url=None, openapi_url=None` when instantiating `App(...)` (rather than `pdu.set_page_config(docs_url=None)`, because `set_page_config` initializes the default app before applying `docs_url`):
  ```python
  from pydataui import App

  app = App(title="Hardened Service", docs_url=None, openapi_url=None)
  ```
- **When sub-mounted (`pdu.mount(parent_api, ui_app, path="/ui")`)**:
  - `parent_api` keeps its own `/docs` and `/openapi.json`.
  - `ui_app` exposes its isolated docs under `/ui/docs` and `/ui/openapi.json`.

---

## 8. No-Fear Guarantees & Gotchas Checklist

Read these **6 real engineering behaviors** verified directly against PyDataUI `2.1.2` so nothing surprises you in staging or production:

1. **Sub-mounted (`path="/ui"`) Track 1 helper URLs:**
   - Track 2 `EventHandler` actions and core Track 1 `EventHandler`-backed controls (`pdu.button`, `pdu.slider`, `pdu.selectbox`, `pdu.checkbox`, `pdu.radio`, `pdu.switch`) automatically prefix `_current_root_path` (emitting `/ui/_pdu/event/...`), and static assets / PWA files / login redirects also prefix `/ui`.
   - Track 1 raw-HTMX helpers (`@pdu.fragment(run_every=...)`, `pdu.form`, `pdu.chat_input`, `pdu.search_input`, `pdu.pricing_card`, `pdu.live_channel`, `pdu.page_link`, `pdu.switch_page`, `pdu.navigation`) emit root-relative `/_pdu/...` or `/path` URLs by default.
   - **Rule of thumb:** Use **Pattern A (`api = pdu.get_fastapi()`)** whenever building primarily with Track 1 `pdu.*`. When sub-mounting under `/ui`, pass explicit `ws_url="/ui/_pdu/ws/..."` on `live_channel` and `"/ui/..."` targets on `page_link`/`switch_page`, or build interactive panels with `App` + `State` / Track 1 `EventHandler` controls.
2. **10 MB Request Body Buffer (`BodyBufferASGIMiddleware`):**
   - `FastAPIEngine` buffers incoming HTTP request bodies up to `max_request_size` (`10 * 1024 * 1024` bytes by default) and returns `413 Request body too large` when exceeded.
   - Uploading large ML weights, Parquet archives, or audio/video files? Increase it explicitly on `App(max_request_size=100 * 1024 * 1024)` (before attaching routes) or stream huge uploads directly on a parent FastAPI `APIRouter` outside `BodyBufferASGIMiddleware`.
3. **Automatic `pages/` Directory Discovery:**
   - By default (`auto_discover=True`), creating `App()` (including via `pdu.get_app()`) scans for a `./pages/` folder in your working directory and registers numbered scripts (`01_*.py`) into Swagger/routes. Pass `App(..., auto_discover=False)` if an existing FastAPI project already has an unrelated `./pages/` folder.
4. **Always Use `pdu.mount(parent, child, path="/ui")`:**
   - Do not use private `child._engine.app` or raw `parent.mount("/ui", child.fastapi)`. Calling `pdu.mount(parent, child, path="/ui")` ensures `child.config.root_path` is synchronized with Starlette's `Mount`.
5. **Named Callbacks for Predictable Action IDs & Testing:**
   - Named Python functions (`def save_item(): ...`) produce readable HTMX endpoints (`/_pdu/event/ActionState/act_0_save_item`) and clean action names in TUI dock mode, whereas `<lambda>` functions HTML-escape `<` / `>` in attributes if scraped manually in tests.
6. **Multi-Worker State Consistency (`uvicorn --workers N`):**
   - Never rely on process-local Python globals for multi-user session state when `--workers > 1`. Pass a shared backend (`App(storage="sqlite:///pydataui_sessions.db")` with SQLite WAL mode or `App(storage="postgresql://...")`) and set `PYDATAUI_SESSION_SECRET` (or rely on the auto-persisted cluster secret in SQLite/Postgres storage).

---

## 9. Copy-Paste Testing Guide (`TestClient` & `httpx`)

Always call `pdu.reset()` between Track 1 tests so global registries and callbacks stay isolated:

```python
import html
import re
from fastapi import FastAPI
from fastapi.testclient import TestClient
import pydataui as pdu


def test_unified_track1_and_fastapi():
    pdu.reset()
    clicked = {"count": 0}

    def bump():
        clicked["count"] += 1

    pdu.title("API + UI Test")
    pdu.button("Increment", on_click=bump)

    api = pdu.get_fastapi()

    @api.get("/api/ping")
    def ping():
        return {"pong": True, "clicks": clicked["count"]}

    client = TestClient(api)

    # 1. Verify FastAPI route & OpenAPI
    assert client.get("/api/ping").json() == {"pong": True, "clicks": 0}
    assert client.get("/openapi.json").status_code == 200

    # 2. Render Track 1 UI and capture CSRF + action URL
    page = client.get("/")
    assert page.status_code == 200
    assert "API + UI Test" in page.text

    action_url = html.unescape(re.search(r'hx-post=[\'"]([^\'"]+)[\'"]', page.text).group(1))
    csrf = re.search(r'name="pdu-csrf-token" content="([^"]+)"', page.text).group(1)

    # 3. Trigger HTMX action and verify shared state reflects immediately in FastAPI endpoint
    res = client.post(action_url, headers={"X-CSRF-Token": csrf})
    assert res.status_code == 200
    assert client.get("/api/ping").json()["clicks"] == 1
    pdu.reset()


def test_mounted_track1_inside_existing_fastapi():
    pdu.reset()
    parent = FastAPI(title="Parent")

    @parent.get("/health")
    def health():
        return {"status": "ok"}

    pdu.title("Mounted UI")
    pdu.mount(parent, pdu.get_app(), path="/ui")

    client = TestClient(parent)
    assert client.get("/health").json() == {"status": "ok"}
    res_ui = client.get("/ui/")
    assert res_ui.status_code == 200
    assert "/ui/_pdu/static/pydataui.css" in res_ui.text
    assert client.get("/ui/_pdu/static/pydataui.css").status_code == 200
    pdu.reset()
```

---

## 10. Hybrid Client + Server Mode & `offline=True` (v2 / 2.1.2)

In the spirit of Livewire and Hotwire, PyDataUI `2.1.2` lets you keep heavy queries and auth on FastAPI while running typed `pdu.client_ref()` filters, dynamic `[slug]` / `_layout.py` file routing, KPIs, `Plotly.react()` redraws, nested `pdu.outlet()` regions, `stream=True` single-connection Suspense streaming, `cache_shell=True` PPR, on-demand `revalidate_tag()` ISR, and shared `App(cache_dir=...)` caching cleanly:

> **Scope note:** this is server-rendered HTML with client islands — not a Next.js clone. There is no file-system router, bundler, or React Server Components; routes are decorator-based (`@ui.page`) and components render to HTML in Python.

```python
import pydataui as ui
import plotly.express as px

df = px.data.tips()
ui.mount_static("/public", "./public")  # Standard FastAPI StaticFiles

@ui.page("/")
def dashboard():
    ui.set_page_config(title="Hybrid Offline BI", layout="wide", offline=True)
    ui.client_dataset("tips", df)

    with ui.sidebar():
        ui.selectbox("Day", ["All", "Sun", "Sat", "Thur", "Fri"], key="day_filter", client=True)

    filters = {"day": "day_filter"}
    ui.metric("Total Revenue", f"${df['total_bill'].sum():,.2f}",
              dataset="tips", col="total_bill", agg="sum", fmt="${:,.2f}", filters=filters)

    fig = px.scatter(df, x="total_bill", y="tip", color="sex")
    ui.plotly_chart(fig, dataset="tips", filters=filters, kind="scatter", x="total_bill", y="tip", color="sex")
    ui.dataframe(df, dataset="tips", filters=filters)
```

For large datasets backed by SQL/Polars on the server, pass `data_url="/api/tips"` and `watch_keys=["day_filter"]` to `ui.plotly_chart(...)` so Alpine fetches compact JSON deltas without re-rendering `#pdu-root`.

---

## 11. Production Uvicorn / Gunicorn Checklist

```bash
# Single process (dev / simple internal tool)
uvicorn main:api --host 0.0.0.0 --port 8000 --reload

# Multi-worker production (set storage="sqlite:///sessions.db" or "postgresql://...")
export PYDATAUI_SESSION_SECRET="replace-with-strong-32-byte-secret"
uvicorn main:api --host 0.0.0.0 --port 8000 --workers 4

# Or Gunicorn + Uvicorn workers
gunicorn main:api -k uvicorn.workers.UvicornWorker -w 4 -b 0.0.0.0:8000
```

- [ ] Pattern chosen cleanly (**Pattern A** `pdu.get_fastapi()` or **Pattern B** `pdu.mount(api, ui_app, path="/ui")`)
- [ ] `auto_discover=False` set if repo already contains an unrelated `pages/` directory
- [ ] Persistent `storage` + `PYDATAUI_SESSION_SECRET` configured whenever `workers > 1`
- [ ] `max_request_size` increased if handling large file/dataset uploads (>10 MB)
- [ ] Swagger UI either disabled via `App(docs_url=None, openapi_url=None)` or gated via `docs_roles=["admin"]`
- [ ] Shared dependencies/models initialized cleanly via `lifespan`
- [ ] End-to-end `TestClient` suite green on both FastAPI JSON routes and PyDataUI HTML/HTMX routes

---

### Related Guides
- [FastAPI Mounting, Conflicts & Sandboxing Deep Dive](FASTAPI_MOUNTING_AND_CONFLICTS.md)
- [Enterprise Internal Tooling with Track 2 (`App` + `State` + `ShadForm`)](FASTAPI_AND_INTERNAL_TOOLING_GUIDE.md)
- [Authentication, RBAC & API Keys](AUTHENTICATION.md)
- [Production Deployment & Free Cloudflare Tunnels](DEPLOYMENT.md)
