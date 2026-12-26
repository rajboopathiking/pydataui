# PyDataUI Documentation

PyDataUI is a **declarative Python web framework built natively on FastAPI**. Compose typed state, reactive actions, component trees, pages, and REST endpoints in one pure-Python process — no JavaScript build step, no `node_modules`.

> **Project focus:** PyDataUI focuses on **Track 2 declarative apps** (`App`, `State`, component trees). The procedural Track 1 DX is being delivered as a separate framework extension.

---

## Featured Guides

- **[⚡ Quick Reference](QUICKREF.md)** — Declarative state, routes, components, and event binding at a glance.
- **[🧩 Component Reference](COMPONENTS_REFERENCE.md)** — Every component with signatures, props, and examples.
- **[🔌 FastAPI + PyDataUI Complete Guide](FASTAPI_INTEGRATION_GUIDE.md)** — `app.fastapi`, `mount()`, `APIRouter`, `Depends()`, middleware, and `TestClient`.
- **[⚖️ Capabilities, Tradeoffs & Architectural Limits](CAPABILITIES_AND_LIMITATIONS.md)** — What PyDataUI implements, configuration tradeoffs, and architectural boundaries.
- **[🚀 PyDataUI v2: Seven Pillars & Production Hardening](V2_SEVEN_PILLARS_AND_HARDENING.md)** — Signed sessions, background tasks, virtual tables, URL state, RBAC guards, and SEO pages.
- **[🎨 UI Customization & Themes](CUSTOMIZATION.md)** — 52 built-in themes, Tailwind CSS, shadcn/ui tokens, and `ThemePicker`.
- **[🖥️ Client-Side Reactivity & SSR](CLIENT_SIDE_AND_SSR_GUIDE.md)** — SSR, fragments, islands, datasets, and instant navigation.
- **[🔐 Authentication, RBAC & API Keys](AUTHENTICATION.md)** — `AuthManager`, roles, API keys, OAuth/OIDC, and magic links.
- **[🏗️ Clean Modular Architecture](MODULAR_ARCHITECTURE_AND_ORGANIZATION_GUIDE.md)** — Structuring multi-page declarative applications.
- **[🔌 FastAPI Mounting & Multi-App Routing](FASTAPI_MOUNTING_AND_CONFLICTS.md)** — Mounting PyDataUI inside existing FastAPI/Starlette services.
- **[📱 Native Offline & Standalone Mobile](NATIVE_OFFLINE_AND_STANDALONE.md)** — Offline builds, bundled assets, and PWA packaging.
- **[📊 Template Gallery](TEMPLATE_GALLERY.md)** — Enterprise dashboards and pipeline templates.

---

## Table of Contents

1. [Overview](#1-overview)
2. [Why PyDataUI](#2-why-pydataui)
3. [Architecture & Request Flow](#3-architecture-request-flow)
4. [Installation & Requirements](#4-installation-requirements)
5. [Quick Start](#5-quick-start)
6. [Core Concepts](#6-core-concepts)
   - [App Configuration](#app-configuration)
   - [Declarative State & Actions](#declarative-state-actions)
   - [Page Routing](#page-routing)
   - [Events & Two-Way Binding](#events-two-way-binding)
   - [Automatic REST APIs](#automatic-rest-apis)
   - [Fragments & Reusable Pages](#fragments-reusable-pages)
7. [Tailwind CSS & shadcn/ui Integration](#7-tailwind-css-shadcnui-integration)
8. [Components Overview](#8-components-overview)
9. [Authentication, RBAC & API Keys](#9-authentication-rbac-api-keys)
10. [Themes & UI Primitives](#10-themes-ui-primitives)
11. [FastAPI Integration & Mounting](#11-fastapi-integration-mounting)
12. [CLI Tooling & Deployment](#12-cli-tooling-deployment)
13. [Optional Surfaces (TUI, Desktop, Mobile)](#13-optional-surfaces-tui-desktop-mobile)

---

## 1. Overview

**PyDataUI** is a **declarative Python web framework embedded in FastAPI**. Designed for data teams, AI engineers, and Python backend developers, it turns any FastAPI service into a complete interactive application — or runs standalone with full FastAPI access underneath — without maintaining a separate frontend build chain.

With PyDataUI:
- 🧩 **Declarative Component Trees**: Build UIs by composing components (`Container`, `Grid`, `Card`, `Table`, `Form`, `Chart`, ...) inside `@app.page` functions.
- ⚡ **Reactive State & Actions**: Define typed state with `State` subclasses or `state(...)`, mutate it inside `@s.action` handlers or state methods, and let PyDataUI re-render only the affected slice over HTMX.
- 🔌 **Native FastAPI Engine & Mounting**: Use `app.fastapi` to attach `APIRouter`, `Depends()`, and middleware, or mount cleanly inside an existing FastAPI backend via `mount(api, ui_app, path="/ui")`.
- 📖 **Auto OpenAPI (`/docs`) & Streaming**: Automatic OpenAPI 3.1 Swagger docs plus `@app.api` and `@app.ai_stream` endpoints.
- 🔒 **Auth & API Keys**: Built-in JWT authentication, RBAC (`roles=(...)` on APIs), and `pdu_live_...` API keys.
- 🎨 **Tailwind CSS + shadcn/ui + 52 Themes**: 52 built-in themes, live 0 ms `ThemePicker`, `BentoGrid`, `ThinkingBlock`, `PromptChips`, and `ShadCommandPalette` with zero Node.js.
- 📦 **Optional Surfaces**: Run the same declarative `App` in a Terminal UI (`run_tui`) or package it for desktop and mobile/PWA delivery.

---

## 2. Why PyDataUI

| Capability | PyDataUI v2 | Typical Python UI Script Framework | Separate Frontend Stack |
|---|---|---|---|
| **UI Model** | Declarative component trees on typed state | Imperative top-down script | Component trees in JS/TS |
| **Embed Inside FastAPI App** | ✅ Native `mount()` / `app.fastapi` | ❌ Separate server process | ❌ Separate frontend + backend |
| **HTTP Engine** | ⚡ FastAPI / Starlette ASGI | Separate WSGI/ASGI server | Two runtimes |
| **Re-render Model** | ✅ Surgical HTMX/SSR swaps | ❌ Whole-script reruns | Client-side hydration |
| **Auto OpenAPI `/docs` + `Depends`** | ✅ Full FastAPI OpenAPI | ⚠️ Limited / custom | ⚠️ Separate API schema |
| **Zero Node.js Dependencies** | ✅ 100% pure Python | ✅ Pure Python | ❌ npm toolchain required |
| **Optional Bonus Surfaces** | ✅ TUI (`run_tui`), Desktop & Mobile | ❌ Browser only | ❌ Browser only |

---

## 3. Architecture & Request Flow

```
┌───────────────────────────────────────────────────────────────────────────┐
│                    CLIENT: BROWSER / MOBILE / DESKTOP                     │
│  - Web Browser / PWA (Standalone Display)                                 │
│  - Native Mobile Webview (Capacitor 8.x: Android APK / iOS IPA)           │
│  - Native Desktop Window (Tauri 2.0 or OS Webview)                        │
│  - Executes HTMX engine (bundled locally via /_pdu/static/htmx.min.js)     │
└─────────────────────┬───────────────────────────────▲─────────────────────┘
                      │                               │
       Initial Page   │ GET / or GET /dashboard       │ HTML Document (SSR)
       or User Event  │ POST /_pdu/action/<name>      │ HTML Partial (Fragment)
                      ▼                               │
┌─────────────────────────────────────────────────────┴─────────────────────┐
│                          PYDATAUI SERVER                                  │
│                                                                           │
│   ┌───────────────────────────────────────────────────────────────────┐   │
│   │   FastAPI / Starlette ASGI Engine (Uvicorn or Granian)           │   │
│   │   Supports standalone App() or mounted inside existing FastAPI    │   │
│   └─────────────────┬───────────────────────────────▲─────────────────┘   │
│                     │                               │                     │
│                     ▼                               │                     │
│          Session Manager & Cookies             HTML Response              │
│                     │                               │                     │
│                     ▼                               │                     │
│            State Mutation Handler              Renderer Engine            │
│          (Runs @s.action / methods)       (Component.render() to HTML)    │
│                     │                               ▲                     │
│                     └───────────────────────────────┘                     │
│                                                                           │
│   ┌───────────────────────────────────────────────────────────────────┐   │
│   │            Auto-Generated REST API (/api/{StateName})             │   │
│   │    GET, PUT, DELETE state & POST methods as JSON endpoints        │   │
│   └───────────────────────────────────────────────────────────────────┘   │
└───────────────────────────────────────────────────────────────────────────┘
```

---

## 4. Installation & Requirements

PyDataUI requires **Python 3.9+**.

```bash
# Core framework
pip install pydataui

# With data science & ML dependencies (pandas, plotly, pyarrow)
pip install "pydataui[data]"

# Full installation (data + tunnel + dev)
pip install "pydataui[all]"
```

---

## 5. Quick Start

Create an app file `app.py`:

```python
from pydataui import App, State
from pydataui.components import Container, Card, Flex, Button, Heading, Divider

class CounterState(State):
    count: int = 0
    def increment(self): self.count += 1
    def decrement(self): self.count -= 1
    def reset(self): self.count = 0

app = App(title="PyDataUI Counter")

@app.page("/")
def home():
    return Container(
        Card(
            title="Reactive Counter",
            children=[
                Flex(
                    Button("-", on_click=CounterState.decrement, variant="danger"),
                    Heading(CounterState.count, level=2),
                    Button("+", on_click=CounterState.increment, variant="success"),
                    align="center", justify="center", gap="lg",
                ),
                Divider(),
                Button("Reset", on_click=CounterState.reset, variant="outline", full_width=True),
            ]
        ),
        max_width="md",
        padding="lg",
    )

if __name__ == "__main__":
    app.run()
```

Run with the CLI:

```bash
pydataui dev app.py --reload
```

Open `http://127.0.0.1:8000/` for the app and `http://127.0.0.1:8000/docs` for Swagger UI.

---

## 6. Core Concepts

### App Configuration

```python
from pydataui import App

app = App(
    title="Data Hub",               # Browser & Swagger UI title
    description="Corporate Portal", # OpenAPI description
    theme="claude",                 # 52 built-in themes
    debug=True,                     # Verbose logs
    host="127.0.0.1",               # Host interface
    port=8000,                      # Port
    storage="signed",               # memory | signed | sqlite | postgres | redis
    session_max_age=86400,          # Session timeout in seconds (24h)
    max_request_size=10*1024*1024,  # Reject larger bodies with HTTP 413
)
```

### Declarative State & Actions

State can be declared as a typed `State` subclass or with the functional `state(...)` helper.

```python
from pydataui import State

class PipelineState(State):
    batch_size: int = 5000
    is_running: bool = False
    status_log: list = []

    def start_pipeline(self):
        self.is_running = True
        self.status_log.append("Started batch run")

    def stop_pipeline(self):
        self.is_running = False
        self.status_log.append("Halted by operator")
```

```python
from pydataui import state

s = state(batch_size=5000, is_running=False, status_log=[])

@s.action
def start_pipeline():
    s.is_running = True
    s.status_log.append("Started batch run")
```

- When referenced at the **class level** (e.g. `PipelineState.batch_size`), a `State` field returns a `StateVarRef` that resolves per session during rendering. `s.batch_size` on a `state(...)` object works the same way inside component trees.
- When accessed inside a method or action (`self.batch_size`, `s.batch_size`), it operates as a normal Python attribute and mutates that session's state.

### Page Routing

Register pages using `@app.page(path)`:

```python
@app.page("/")
def home():
    return Container(...)

@app.page("/models")
def models_view():
    return Container(...)

@app.page("/pipeline/{pipeline_id}")
def pipeline_details(pipeline_id: str):
    return Container(...)
```

### Events & Two-Way Binding

Buttons, forms, and inputs connect to state actions using props:

```python
# Direct method reference
Button("Start", on_click=PipelineState.start_pipeline)

# Action helper
Button("Stop", on_click=stop_pipeline)

# Lambda with argument capture
Button("Delete", on_click=lambda id=item.id: TableState.delete_item(id))

# Two-way input binding
Input("Batch Size", bind=PipelineState.batch_size, type="number")
```

### Automatic REST APIs

For every registered `State`, PyDataUI creates endpoints automatically:

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/{State}` | Full state dictionary serialized to JSON |
| `GET` | `/api/{State}/{field}` | Single field value |
| `PUT` | `/api/{State}` | Update state variables from JSON body |
| `DELETE` | `/api/{State}` | Reset state instance to class defaults |
| `POST` | `/api/{State}/{method}` | Execute a method (accepts optional JSON payload) |

Catalog all states and endpoints:

```bash
curl http://localhost:8000/api
```

Interactive Swagger UI:
- `http://localhost:8000/docs`
- `http://localhost:8000/api/docs`

Custom REST routes use `@app.api` with Pydantic validation:

```python
from pydantic import BaseModel

class PromptRequest(BaseModel):
    prompt: str

@app.api("/api/v1/generate", method="POST", tags=["AI Inference"])
async def generate(body: PromptRequest):
    return {"success": True, "output": body.prompt}
```

### Fragments & Reusable Pages

Register micro-render endpoints with `@app.fragment` for partial swaps, or build multi-page apps as Python page modules and register them with `@app.page`. See [Clean Modular Architecture](MODULAR_ARCHITECTURE_AND_ORGANIZATION_GUIDE.md).

---

## 7. Tailwind CSS & shadcn/ui Integration

PyDataUI includes **Tailwind CSS** and pre-configured **shadcn/ui CSS custom variables** (`--primary`, `--secondary`, `--destructive`, `--background`, `--card`, etc.) in the HTML shell.

### Using shadcn Components

```python
from pydataui.components.shadcn import (
    ShadCard, ShadCardHeader, ShadCardTitle, ShadCardContent,
    ShadButton, ShadBadge, ShadInput, ShadSwitch
)

ShadCard(
    ShadCardHeader(
        ShadCardTitle("Model Deployment"),
        ShadBadge("Active", variant="default")
    ),
    ShadCardContent(
        ShadButton("Deploy Model", variant="default", size="lg")
    )
)
```

All components support arbitrary Tailwind utility classes through the `class_name` or `className` prop:

```python
Box(
    Heading("Custom Styled"),
    class_name="bg-gradient-to-r from-blue-600 to-indigo-600 text-white p-6 rounded-2xl shadow-xl"
)
```

---

## 8. Components Overview

PyDataUI ships **80+ components**:

- **Layout:** `Container`, `Flex`, `Grid`, `BentoGrid`, `BentoCard`, `Card`, `Stack`, `HStack`, `VStack`, `Box`, `Center`, `Spacer`, `Divider`, `Wrap`
- **Typography:** `Heading`, `Text`, `Paragraph`, `Label`, `Link`, `Code`, `Blockquote`
- **Forms:** `Button`, `Input`, `TextArea`, `Select`, `Checkbox`, `Radio`, `RadioGroup`, `Switch`, `Slider`, `FileUpload`, `Combobox`, `Form`
- **Data Display:** `Table`, `DataTable`, `Stat`, `Badge`, `Tag`, `Avatar`, `KeyValue`, `DescriptionList`, `List`, `ListItem`, `SortableList`
- **Feedback:** `Alert`, `Spinner`, `Toast`, `Progress`, `Skeleton`, `Empty`, `ThinkingBlock`, `PromptChips`
- **Navigation:** `Navbar`, `Sidebar`, `Tabs`, `Tab`, `Breadcrumb`, `Menu`, `NavLink`, `Dropdown`, `Pagination`, `ThemePicker`
- **Overlay:** `Modal`, `Drawer`, `Tooltip`, `Popover`
- **Charts:** `BarChart`, `LineChart`, `PieChart`, `DoughnutChart`, `Sparkline`
- **Data Science:** `DataFrameTable`, `PlotlyChart`, `MetricCard`, `ModelMetrics`, `ConfusionMatrix`, `FeatureImportance`, `PipelineStatus`, `DataTimeline`, `SchemaViewer`, `SQLEditor`, `JSONViewer`, `FileDownload`, `DataUpload`
- **shadcn/ui:** `ShadButton`, `ShadCard`, `ShadInput`, `ShadBadge`, `ShadAlert`, `ShadSeparator`, `ShadProgress`, `ShadSkeleton`, `ShadSwitch`, `ShadTable`, `ShadSelect`, `ShadTextarea`, `ShadLabel`, `ShadDialog`, `ShadScrollArea`, `ShadTabs`, `ShadToast`, `ShadAvatar`, `ShadHoverCard`, `ShadAccordion`, `ShadSheet`, `ShadForm`

Full signatures and examples: [Component Reference](COMPONENTS_REFERENCE.md).

---

## 9. Authentication, RBAC & API Keys

See the full [Authentication Guide](AUTHENTICATION.md).

```python
from pydataui import App
from pydataui.auth import AuthManager, Role

app = App(title="Corporate Analytics")
auth = AuthManager(secret_key="a-secure-secret-key-at-least-32-characters!")
admin = auth.add_user("lead_eng", "secret123", roles=[Role.ADMIN, Role.DATA_ENGINEER])
app.setup_auth(auth)
```

Generate programmatic keys:

```python
key = auth.create_api_key(name="AirflowSync", user_id=admin.id, scopes=["read", "write"])
print(key.key)  # pdu_live_...
```

---

## 10. Themes & UI Primitives

PyDataUI ships **52 built-in themes** (32 curated studio themes + 20 Tailwind presets), each with light and dark modes, plus a 0 ms client-side `ThemePicker` that persists the selected palette in `localStorage`.

```python
from pydataui.components import Card, Container, ThemePicker

@app.page("/settings")
def settings():
    return Container(
        Card(
            title="Appearance",
            children=[ThemePicker(presets=["claude", "raycast", "arc", "cyber_neo"])],
        )
    )
```

Explore all themes in [UI Customization & Themes](CUSTOMIZATION.md).

---

## 11. FastAPI Integration & Mounting

Mount any PyDataUI application into an existing FastAPI app with a single call:

```python
from fastapi import FastAPI
from pydataui import App, mount

api = FastAPI(title="Production API")
dashboard = App(title="Internal Dashboard")

@dashboard.page("/")
def home():
    return Container(Heading("Operations Control Center"))

mount(api, dashboard, path="/dashboard")
```

- **Route Collisions**: Parent FastAPI routes and PyDataUI routes live in isolated routing subtrees.
- **OpenAPI / Swagger Separation**: Parent API keeps its root `/docs`; PyDataUI serves its docs under `/dashboard/docs`.
- **Static Asset Sandboxing**: Internal Tailwind CSS and HTMX live under `/_pdu/static/*`.
- **Session Isolation**: PyDataUI uses a distinct signed cookie (`pdu-session`).
- **Direct FastAPI access**: `dashboard.fastapi` exposes the underlying FastAPI app for routers, dependencies, and middleware.

Read more:
- [FastAPI + PyDataUI Complete Guide](FASTAPI_INTEGRATION_GUIDE.md)
- [FastAPI Mounting & Conflicts](FASTAPI_MOUNTING_AND_CONFLICTS.md)
- [FastAPI & Internal Tooling Guide](FASTAPI_AND_INTERNAL_TOOLING_GUIDE.md)

---

## 12. CLI Tooling & Deployment

```bash
# Create a project from starter templates
pydataui new analytics_hub --template ml-dashboard

# Start development server
pydataui dev app.py --port 8000 --reload

# Start production server with public tunnel
pydataui run app.py --workers 4 --share

# Validate app syntax and routes
pydataui check app.py

# Generate API key
pydataui generate key --name "ProductionETL"

# Containerize build
pydataui build app.py --output dist/
```

See the full [Deployment Guide](DEPLOYMENT.md) for Uvicorn/Granian, Docker, and systemd configurations, and [Production Readiness](PRODUCTION_READINESS.md) for security and concurrency notes.

---

## 13. Optional Surfaces (TUI, Desktop, Mobile)

The same declarative `App` can render beyond the browser:

- **Terminal UI**: `run_tui(app)` over SSH.
- **Desktop**: package with Tauri or a native window.
- **Mobile / PWA**: progressive web app manifest plus Capacitor-based Android/iOS shells.

See [Mobile & Desktop Guide](MOBILE_AND_DESKTOP.md) and [Native Offline & Standalone](NATIVE_OFFLINE_AND_STANDALONE.md).
