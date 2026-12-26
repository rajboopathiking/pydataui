# FastAPI + PyDataUI Complete Integration Guide

> **Build APIs and UIs on the exact same `FastAPI` instance — same process, same event loop, same Pydantic models, same dependencies.**

PyDataUI's default ASGI engine (`FastAPIEngine`) wraps a real `fastapi.FastAPI` instance directly ([pydataui/backend.py](https://github.com/rajboopathiking/pydataui/blob/main/pydataui/backend.py)). Whether you are building a new declarative dashboard or mounting an admin UI inside an existing FastAPI service, you keep **100% of FastAPI**: `APIRouter`, Pydantic v2 validation, `Depends()`, `BackgroundTasks`, `StreamingResponse`, `CORSMiddleware`, `lifespan`, Swagger UI (`/docs`), `TestClient`, and `uvicorn` / `granian`.

---

## Table of Contents

1. [How Close Are FastAPI and PyDataUI?](#1-how-close-are-fastapi-and-pydataui)
2. [Pick Your Integration Pattern in 10 Seconds](#2-pick-your-integration-pattern-in-10-seconds)
3. [Pattern A: Standalone App + FastAPI Routers & Middleware](#3-pattern-a-standalone-app-fastapi-routers-middleware)
4. [Pattern B: Mount PyDataUI Inside an Existing FastAPI Service](#4-pattern-b-mount-pydataui-inside-an-existing-fastapi-service)
5. [Pattern C: RBAC & CSRF-Guarded Internal Endpoints (`@app.api`)](#5-pattern-c-rbac-csrf-guarded-internal-endpoints-appapi)
6. [Dependencies, Lifespan, CORS, Streaming & WebSockets](#6-dependencies-lifespan-cors-streaming-websockets)
7. [Authentication, Session Cookies & Swagger Hardening](#7-authentication-session-cookies-swagger-hardening)
8. [No-Fear Guarantees & Gotchas Checklist](#8-no-fear-guarantees-gotchas-checklist)
9. [Copy-Paste Testing Guide (`TestClient` & `httpx`)](#9-copy-paste-testing-guide-testclient-httpx)
10. [Hybrid Client + Server Mode & `offline=True`](#10-hybrid-client-server-mode-offlinetrue)
11. [Production Uvicorn / Gunicorn Checklist](#11-production-uvicorn-gunicorn-checklist)

---

## 1. How Close Are FastAPI and PyDataUI?

PyDataUI does **not** sit next to FastAPI over HTTP — it runs **directly inside FastAPI**:

```mermaid
flowchart TD
    Client["Browser / SDK / curl / TestClient"] --> ASGI["Uvicorn / Granian ASGI Server"]

    subgraph SameProcess["Single Python Process & Event Loop"]
        ASGI --> RootApp["fastapi.FastAPI instance<br/>(app.fastapi / parent_api)"]
        RootApp -->|"GET / or /ui/*"| Pages["PyDataUI SSR Pages<br/>@app.page component trees"]
        RootApp -->|"POST /_pdu/event/*"| HTMX["HTMX Partial Event Handlers<br/>(targeted state actions)"]
        RootApp -->|"WS /_pdu/ws/*"| WS["app.channel WebSocket streams"]
        RootApp -->|"GET/POST /api/v1/*"| Routes["Your FastAPI @api.get / APIRouter / Depends"]
        RootApp -->|"GET /docs"| Docs["OpenAPI 3.1 Swagger UI"]
        Shared[("Shared Memory: ML Models, DB Pools, State")]
        Pages -. "0ms in-process" .-> Shared
        Routes -. "0ms in-process" .-> Shared
    end
```

### Direct FastAPI Escape Hatches Built Into `App`

| Goal | Declarative `App` API |
| :--- | :--- |
| Get the underlying `FastAPI` instance | `api = app.fastapi` |
| Get the ASGI callable (`uvicorn`, `TestClient`) | `app.asgi_app` |
| Attach a FastAPI `APIRouter` | `app.fastapi.include_router(router)` or `app.include_router(router)` |
| Attach Starlette/FastAPI middleware (CORS, etc.) | `app.add_middleware(...)` or `app.fastapi.add_middleware(...)` |
| Register RBAC/CSRF-protected custom endpoints | `@app.api("/path", method="POST", roles=(...))` |
| Mount inside an existing `FastAPI()` app | `mount(parent_api, dashboard, path="/ui")` or `dashboard.mount_to(parent_api, path="/ui")` |
| Validate route/syntax health | `pydataui check app.py` |

---

## 2. Pick Your Integration Pattern in 10 Seconds

| Situation | Recommended Pattern | Why |
| :--- | :--- | :--- |
| **Starting a new Data/AI app** that needs a modern UI + REST endpoints (`/docs`, Pydantic, `Depends`) | **Pattern A (`App` + `app.fastapi`)** | Everything lives at root `/`: zero subpath prefixing, native OpenAPI, `uvicorn app:app.asgi_app`, and `pydataui run`. |
| **Adding a dashboard to an existing FastAPI backend** that already owns `/`, `/api/*`, `lifespan`, and `/docs` | **Pattern B (`mount(parent_api, ui_app, path="/ui")`)** | Leaves existing FastAPI routes, cookies, middleware, and OpenAPI schema untouched. Supports mounting multiple isolated dashboards (`/portal`, `/admin`). |
| **Adding internal/admin endpoints** that reuse PyDataUI's login session, API keys (`pdu_live_...`), roles, and CSRF token | **Pattern C (`@app.api(..., roles=...)`)** | Protects custom API routes with PyDataUI's `_guard_request` while registering standard FastAPI OpenAPI schemas. |

---

## 3. Pattern A: Standalone App + FastAPI Routers & Middleware

When building a new AI tool or data service, keep your UI in declarative `App` and reach the same FastAPI instance through `app.fastapi` for endpoints, routers, dependencies, and background tasks.

```python
from fastapi import APIRouter, BackgroundTasks, Depends, Header, HTTPException
from pydantic import BaseModel, Field
from starlette.middleware.cors import CORSMiddleware

from pydataui import App, State
from pydataui.components import Card, Container, Heading, MetricCard, Navbar, Text

class GatewayState(State):
    processed_jobs: int = 0

    def record_job(self):
        self.processed_jobs += 1

app = App(
    title="Inference Gateway & Telemetry",
    theme="zinc",
    swagger_ui_parameters={"filter": True, "persistAuthorization": True},
)

# 1. Attach Starlette / FastAPI middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["https://app.example.com", "http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 2. Shared in-memory state updated by BOTH FastAPI routes and UI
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

# 3. Standard FastAPI APIRouter with Pydantic, Depends(), and BackgroundTasks
v1_router = APIRouter(prefix="/api/v1", tags=["Inference API"])

@v1_router.get("/health", tags=["Inference API"])
async def health():
    return {"status": "healthy", "jobs_processed": len(JOB_LOG)}

@v1_router.post("/infer", dependencies=[Depends(require_service_token)], tags=["Inference API"])
async def infer(payload: InferenceRequest, bg: BackgroundTasks):
    bg.add_task(record_audit_job, payload.model, payload.prompt)
    return {
        "model": payload.model,
        "accepted": True,
        "preview": payload.prompt[:40],
    }

app.fastapi.include_router(v1_router)

# 4. Declarative UI reading the same process memory
@app.page("/")
def gateway_page():
    return Container(
        Navbar(title="Gateway Controls"),
        Heading("FastAPI + PyDataUI Gateway", level=1),
        MetricCard(
            title="Processed API Jobs",
            value=str(len(JOB_LOG)),
            delta="Live",
        ),
        Card(
            title="Endpoints",
            children=[Text("Swagger UI is live at /docs and health JSON is at /api/v1/health.")],
        ),
        max_width="5xl",
        padding="lg",
    )

if __name__ == "__main__":
    # Works equally well with:
    #   uvicorn main:app.asgi_app --reload --workers 4
    #   pydataui tui main.py --once
    #   pydataui run main.py --share
    app.run(host="127.0.0.1", port=8000)
```

### Run Pattern A Any Way You Like
- **Pure Python**: `python main.py`
- **Production Uvicorn / Multi-Worker**: `uvicorn main:app.asgi_app --host 0.0.0.0 --port 8000 --workers 4`
- **Granian multi-worker**: `granian --interface asgi main:app.asgi_app --host 0.0.0.0 --port 8000 --workers 4`
- **Public HTTPS Demo**: `pydataui run main.py --share` exposes both `/` UI and `/api/v1/*` + `/docs` over a quick tunnel
- **SSH / Headless Terminal UI**: `pydataui tui main.py --once` renders the component tree directly in your terminal

---

## 4. Pattern B: Mount PyDataUI Inside an Existing FastAPI Service

If you already have a FastAPI service in production (with its own `lifespan`, routers, CORS, Sentry, and `/docs`), mount PyDataUI under a prefix such as `/ui` or `/dashboard` using **`mount(parent_api, ui_app, path="/ui")`** or `ui_app.mount_to(parent_api, path="/ui")`.

> **Important:** Always use `mount(parent_api, ui_app, path="/dashboard")` or `ui_app.mount_to(...)` rather than calling `parent_api.mount(..., ui_app.fastapi)` directly. `mount()` sets `ui_app.config.root_path` consistently for mounted PWA manifests, service workers, and error shells before delegating `ui_app.asgi_app`.

### Mounting a Declarative App Inside an Existing `FastAPI` Backend

```python
from fastapi import FastAPI
from pydataui import App, State, mount
from pydataui.components import Button, Card, Container, Heading, Navbar, Table

# 1. Existing FastAPI microservice
api = FastAPI(title="Enterprise Order API", version="2.0.0")

ORDERS = [
    {"id": "ORD-101", "customer": "Acme Corp", "total": "$1,420"},
    {"id": "ORD-102", "customer": "Northwind", "total": "$890"},
]

@api.get("/api/orders")
def list_orders():
    return ORDERS

# 2. Declarative PyDataUI console
class OrderAppState(State):
    orders: list = list(ORDERS)

    def add_sample_order(self):
        self.orders = [
            *self.orders,
            {"id": f"ORD-{100 + len(self.orders) + 1}", "customer": "Demo Co", "total": "$500"},
        ]

console = App(title="Order Console", theme="light")

@console.page("/")
def orders_page():
    return Container(
        Navbar(title="Order Console", links=[
            {"label": "Home", "href": "/"},
            {"label": "API Docs", "href": "/docs"},
        ]),
        Heading("Live Order Operations", level=1),
        Button("Add Sample Order", on_click=OrderAppState.add_sample_order, variant="primary"),
        Card(title="Orders", children=[Table(data=OrderAppState.orders)]),
        max_width="5xl",
        padding="lg",
    )

# 3. Mount cleanly under /ops (sets root_path="/ops" automatically)
mount(api, console, path="/ops")

# Now served on ONE uvicorn server (`uvicorn app:api`):
#   - Parent REST API:      GET /api/orders
#   - Parent Swagger Docs:  GET /docs
#   - PyDataUI Console:     GET /ops/
#   - Mounted Assets:       GET /ops/_pdu/static/...
#   - Mounted Event POST:   POST /ops/_pdu/event/OrderAppState/add_sample_order
#   - Sub-App Swagger Docs: GET /ops/docs
```

### Mounting Multiple Independent PyDataUI Apps

When you need separate themes, separate auth policies, or multiple independent teams in one FastAPI backend, create separate `App(...)` instances:

```python
from fastapi import FastAPI
from pydataui import App, mount
from pydataui.components import Container, Heading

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

For a runnable declarative example, see [`examples/fastapi_mounting_example.py`](examples/fastapi_mounting_example.py).

---

## 5. Pattern C: RBAC & CSRF-Guarded Internal Endpoints (`@app.api`)

Inside PyDataUI, you have **two complementary ways** to expose JSON/HTTP APIs on the underlying FastAPI app:

1. **`@app.fastapi.get` / `@app.fastapi.post` / `APIRouter`**:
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

Additionally, every registered `State` subclass automatically exposes OpenAPI REST routes under `/api/{StateName}` (controlled by `AppConfig.auto_api = True`, `api_prefix="/api"`).

---

## 6. Dependencies, Lifespan, CORS, Streaming & WebSockets

### FastAPI `lifespan` (Load Models & DB Pools Once)

When using **Pattern B (`parent_api = FastAPI(...)`)**, pass `lifespan=...` to your parent FastAPI app as usual. Starlette `Mount` sub-apps do not automatically invoke their own standalone lifespan handlers — managing shared resources (DB engines, HTTPX clients, loaded LLMs) on the root app keeps startup and shutdown deterministic:

```python
from contextlib import asynccontextmanager
from fastapi import FastAPI
from pydataui import App, mount
from pydataui.components import Card, Container, Heading, MetricCard, Text

RESOURCES = {}

@asynccontextmanager
async def lifespan(fastapi_app):
    RESOURCES["model"] = "loaded-embedding-index"
    yield
    RESOURCES.clear()

api = FastAPI(title="RAG Platform", lifespan=lifespan)

rag_app = App(title="RAG Console", theme="claude")

@rag_app.page("/")
def rag_page():
    return Container(
        Heading("RAG Console", level=1),
        MetricCard(title="Index State", value=RESOURCES.get("model", "not loaded")),
        Card(title="Ready", children=[Text("Shared resources load once in the FastAPI lifespan.")]),
        max_width="5xl",
        padding="lg",
    )

mount(api, rag_app, path="/rag")
```

For a standalone `App`, assign a lifespan context on its FastAPI router:

```python
app = App(title="RAG Console")
app.fastapi.router.lifespan_context = lifespan
```

### CORS Middleware

Attach `CORSMiddleware` on `app.add_middleware(...)` (Pattern A) or on your `parent_api` (Pattern B) **before** handling requests:

```python
from starlette.middleware.cors import CORSMiddleware
from pydataui import App

app = App(title="Studio API")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["https://studio.example.com"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
```

### SSE Streaming + Bi-Directional WebSockets

Because both SSE endpoints and WebSockets share FastAPI's async event loop:

```python
import asyncio
from starlette.responses import StreamingResponse
from pydataui import App

app = App(title="Streaming Gateway")

@app.fastapi.get("/api/stream")
async def sse_tokens():
    async def gen():
        for tok in ["FastAPI ", "and ", "PyDataUI ", "unified."]:
            await asyncio.sleep(0.05)
            yield f"data: {tok}\n\n"
    return StreamingResponse(gen(), media_type="text/event-stream")

@app.channel("telemetry")
async def push_telemetry():
    while True:
        await asyncio.sleep(2)
        yield {"queue_depth": 4}

@app.fastapi.websocket("/ws/custom")
async def custom_ws(websocket):
    await websocket.accept()
    await websocket.send_json({"status": "connected"})
    await websocket.close()
```

For AI token/tool streaming into a `StreamChat` component, use `@app.ai_stream(...)`.

---

## 7. Authentication, Session Cookies & Swagger Hardening

### Cookie & Header Coexistence

| Mechanism | Managed By | Touches Existing FastAPI Auth? |
| :--- | :--- | :--- |
| `pdu-session` (`HttpOnly`, `SameSite=Lax`) | PyDataUI `SessionManager` | **No** — isolated cookie name; never overwrites JWTs or parent session cookies. |
| `Authorization: Bearer <jwt>` or custom headers | Your FastAPI `Depends(...)` | **No** — passed straight through to FastAPI route handlers. |
| `Authorization: Bearer pdu_live_...` | PyDataUI `AuthManager` | Used for `@app.api(...)` and `/api/{StateName}` API key scopes. |

### OpenAPI & Swagger UI (`/docs`) Configuration

- **Customize or role-protect Swagger UI at runtime**:
  ```python
  from pydataui import App

  app = App(
      title="Secure Analytics",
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
  ```python
  from pydataui import App

  app = App(title="Hardened Service", docs_url=None, openapi_url=None)
  ```
- **When sub-mounted (`mount(parent_api, ui_app, path="/ui")`)**:
  - `parent_api` keeps its own `/docs` and `/openapi.json`.
  - `ui_app` exposes its isolated docs under `/ui/docs` and `/ui/openapi.json`.

---

## 8. No-Fear Guarantees & Gotchas Checklist

Read these **6 real engineering behaviors** so nothing surprises you in staging or production:

1. **Sub-mounted (`path="/ui"`) URLs:**
   - `State` action events and components automatically prefix `_current_root_path` (emitting `/ui/_pdu/event/...`), and static assets / PWA files / login redirects also prefix `/ui`.
   - Assets under `/_pdu/static/*` are sandboxed per mounted app; parent `/static/*` is untouched.
   - **Rule of thumb:** when mounting under a prefix, link to `/ui/...` URLs or let `mount()` set `root_path` and use relative navigation components.
2. **10 MB Request Body Buffer (`BodyBufferASGIMiddleware`):**
   - `FastAPIEngine` buffers incoming HTTP request bodies up to `max_request_size` (`10 * 1024 * 1024` bytes by default) and returns `413 Request body too large` when exceeded.
   - Uploading large ML weights, Parquet archives, or audio/video files? Increase it explicitly on `App(max_request_size=100 * 1024 * 1024)` (before attaching routes) or stream huge uploads directly on a parent FastAPI `APIRouter` outside `BodyBufferASGIMiddleware`.
3. **Automatic `pages/` Directory Discovery:**
   - By default (`auto_discover=True`), creating `App()` scans for a `./pages/` folder in your working directory and registers numbered/route files into the page router. Pass `App(..., auto_discover=False)` if an existing FastAPI project already has an unrelated `./pages/` folder.
4. **Always Use `mount(parent, child, path="/ui")`:**
   - Do not use private internals or raw `parent.mount("/ui", child.fastapi)`. Calling `mount(parent, child, path="/ui")` ensures `child.config.root_path` is synchronized with Starlette's `Mount`.
5. **Named Callbacks for Predictable Action IDs & Testing:**
   - Prefer named state methods / actions (`def save_item(self): ...`) over reliance on generated IDs; they produce readable HTMX endpoints and clean action names.
6. **Multi-Worker State Consistency (`uvicorn --workers N`):**
   - Never rely on process-local Python globals for multi-user session state when `--workers > 1`. Pass a shared backend (`App(storage="sqlite:///sessions.db")` with SQLite WAL mode or `App(storage="postgresql://...")` / Redis) and set `PYDATAUI_SESSION_SECRET` (or use `session_secret_file`).

---

## 9. Copy-Paste Testing Guide (`TestClient` & `httpx`)

Use `TestClient(app.asgi_app)` for standalone apps and `TestClient(parent_api)` for mounted apps:

```python
import html
import re
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydataui import App, State, mount
from pydataui.components import Button, Container, Heading, Text


class CounterState(State):
    count: int = 0

    def increment(self):
        self.count += 1


def test_standalone_app_and_fastapi():
    app = App(title="API + UI Test", auto_discover=False)

    @app.page("/")
    def home():
        return Container(
            Heading("API + UI Test"),
            Text(CounterState.count),
            Button("Increment", on_click=CounterState.increment),
        )

    @app.fastapi.get("/api/ping")
    def ping():
        return {"pong": True}

    client = TestClient(app.asgi_app)

    # 1. Verify FastAPI route & OpenAPI
    assert client.get("/api/ping").json() == {"pong": True}
    assert client.get("/openapi.json").status_code == 200

    # 2. Render declarative page and capture CSRF + action URL
    page = client.get("/")
    assert page.status_code == 200
    assert "API + UI Test" in page.text

    action_url = html.unescape(re.search(r'hx-post=[\'"]([^\'"]+)[\'"]', page.text).group(1))
    csrf = re.search(r'name="pdu-csrf-token" content="([^"]+)"', page.text).group(1)

    # 3. Trigger HTMX action and verify updated HTML
    res = client.post(action_url, headers={"X-CSRF-Token": csrf})
    assert res.status_code == 200


def test_mounted_app_inside_existing_fastapi():
    parent = FastAPI(title="Parent")

    @parent.get("/health")
    def health():
        return {"status": "ok"}

    ui = App(title="Mounted UI", auto_discover=False)

    @ui.page("/")
    def home():
        return Container(Heading("Mounted UI"))

    mount(parent, ui, path="/ui")

    client = TestClient(parent)
    assert client.get("/health").json() == {"status": "ok"}
    res_ui = client.get("/ui/")
    assert res_ui.status_code == 200
    assert "/ui/_pdu/static/pydataui.css" in res_ui.text
    assert client.get("/ui/_pdu/static/pydataui.css").status_code == 200
```

---

## 10. Hybrid Client + Server Mode & `offline=True`

PyDataUI keeps heavy queries and auth on FastAPI while allowing declarative `ClientState` islands, `@app.fragment` partial re-renders, `Plotly.react()` updates with `data_url`, nested layouts, and shared `App(cache_dir=...)` caching:

> **Scope note:** this is server-rendered HTML with client islands — not a single-page app framework. There is no file-system bundler or client-side router; routes are decorator-based (`@app.page`) and components render to HTML in Python.

```python
import plotly.express as px
from pydataui import App, ClientState
from pydataui.components import Card, Container, Navbar, PlotlyChart, Select, ThemePicker

df = px.data.tips()

class FilterUI(ClientState):
    day_filter: str = "All"

app = App(title="Hybrid Offline BI", offline=True, theme="linear")
app.mount_static("/public", "./public")  # Standard FastAPI StaticFiles

@app.api("/api/tips", method="GET", public=True)
def tips_delta(request=None):
    day = (request.query_params.get("day_filter") if request else None) or "All"
    data = df if day == "All" else df[df["day"] == day]
    fig = px.histogram(data, x="total_bill", nbins=20)
    return fig.to_plotly_json()

@app.page("/")
def dashboard():
    fig = px.scatter(df, x="total_bill", y="tip", color="sex")
    return Container(
        Navbar(title="Hybrid Offline BI"),
        ThemePicker(presets=["linear", "claude", "vercel"]),
        Select(
            label="Day",
            options=["All", "Sun", "Sat", "Thur", "Fri"],
            bind=FilterUI.day_filter,
        ),
        Card(
            title="Bills vs Tips",
            children=[
                PlotlyChart(
                    fig,
                    data_url="/api/tips",
                    watch_keys=["day_filter"],
                )
            ],
        ),
        max_width="7xl",
        padding="lg",
    )
```

`data_url` + `watch_keys` lets Alpine fetch compact JSON figure specs without re-rendering `#pdu-root`. For client-side state, see [Client-Side Reactivity & SSR Guide](CLIENT_SIDE_AND_SSR_GUIDE.md).

---

## 11. Production Uvicorn / Gunicorn Checklist

```bash
# Single process (dev / simple internal tool)
uvicorn main:app.asgi_app --host 0.0.0.0 --port 8000 --reload

# Multi-worker production (set storage="sqlite:///sessions.db" or "postgresql://...")
export PYDATAUI_SESSION_SECRET="replace-with-strong-32-byte-secret"
uvicorn main:app.asgi_app --host 0.0.0.0 --port 8000 --workers 4

# Or Gunicorn + Uvicorn workers
gunicorn main:app.asgi_app -k uvicorn.workers.UvicornWorker -w 4 -b 0.0.0.0:8000
```

- [ ] Pattern chosen cleanly (**Pattern A** standalone `App` or **Pattern B** `mount(api, ui_app, path="/ui")`)
- [ ] `auto_discover=False` set if repo already contains an unrelated `pages/` directory
- [ ] Persistent `storage` + `PYDATAUI_SESSION_SECRET` configured whenever `workers > 1`
- [ ] `max_request_size` increased if handling large file/dataset uploads (>10 MB)
- [ ] Swagger UI either disabled via `App(docs_url=None, openapi_url=None)` or gated via `docs_roles=["admin"]`
- [ ] Shared dependencies/models initialized cleanly via `lifespan`
- [ ] End-to-end `TestClient` suite green on both FastAPI JSON routes and PyDataUI HTML/HTMX routes

---

### Related Guides
- [FastAPI Mounting, Conflicts & Sandboxing Deep Dive](FASTAPI_MOUNTING_AND_CONFLICTS.md)
- [Enterprise Internal Tooling (`App` + `State` + `ShadForm`)](FASTAPI_AND_INTERNAL_TOOLING_GUIDE.md)
- [Authentication, RBAC & API Keys](AUTHENTICATION.md)
- [Production Deployment & Cloudflare Tunnels](DEPLOYMENT.md)
