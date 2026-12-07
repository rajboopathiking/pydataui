# PyDataUI Documentation

<div align="center">

![PyDataUI Hero Banner](assets/pydataui_banner.svg)

</div>

> **The Embedded Streamlit-Like Python Web Framework Built Natively Into FastAPI.**  
> Write familiar procedural Python (`pdu.*`) directly inside your FastAPI backend — with 0 script re-runs, Hide/Expand sidebar (`⌘B`), OpenAPI `/docs`, Tailwind/shadcn themes, and optional TUI / Desktop / Mobile surfaces.

![Theme Gallery Showcase](assets/theme_gallery_showcase.svg)

![Claude Editorial & 10 Curated Studio Themes](assets/themes/theme_editorial_collage.png)

![GitDiagram Neo-Brutalist, Silicon Valley & Glassmorphism Themes](assets/themes/theme_popular_collage.png)

<div style="background: rgba(59, 130, 246, 0.08); border: 1px solid rgba(59, 130, 246, 0.25); border-radius: 8px; padding: 1.25rem; margin: 1.5rem 0;" markdown="1">

### 📖 Featured Architecture & Implementation Guides
- **[⚡ FastAPI + PyDataUI Complete Guide](FASTAPI_INTEGRATION_GUIDE.md)** — Use `pdu.get_fastapi()`, `pdu.mount()`, `APIRouter`, `Depends()`, CORS, WebSockets, and `TestClient` without fear.
- **[⚖️ Capabilities, Tradeoffs & Architectural Limits (v2.2.2)](CAPABILITIES_AND_LIMITATIONS.md)** — Honest engineering guide to what PyDataUI implements, what requires config/tradeoffs, and what is out of scope.
- **[🚀 PyDataUI v2: Seven Pillars & Production Hardening](V2_SEVEN_PILLARS_AND_HARDENING.md)** — Signed sessions, background tasks, virtual tables, URL state, RBAC guards, SEO pages, and the v2 hardening contract.
- **[📱 Native Offline & Standalone Mobile](NATIVE_OFFLINE_AND_STANDALONE.md)** — React Native-parity offline builds, bundled assets, and in-process JNI routing.
- **[🎨 UI Customization, shadcn/ui & GSAP](CUSTOMIZATION.md)** — Tailwind CSS, Radix HSL design tokens, and 60fps GSAP timelines.
- **[🔌 FastAPI Mounting & Multi-App Routing](FASTAPI_MOUNTING_AND_CONFLICTS.md)** — Seamless mounting onto existing FastAPI/Starlette applications.
- **[🧩 API Reference](API_REFERENCE.md)** — Complete component signatures, state management, and lifecycle hooks.
- **[📊 Template Gallery](TEMPLATE_GALLERY.md)** — Live enterprise data dashboards and pipeline templates.
</div>

---

## Table of Contents

1. [Overview](#1-overview)
2. [Why PyDataUI?](#2-why-pydataui)
3. [Architecture & Request Flow](#3-architecture-request-flow)
4. [Installation & Requirements](#4-installation-requirements)
5. [Quick Start](#5-quick-start)
6. [Core Concepts](#6-core-concepts)
   - [App Configuration](#app-configuration)
   - [Reactive State & StateVar](#reactive-state-statevar)
   - [Page Routing](#page-routing)
   - [Event Handlers & SSR](#event-handlers-ssr)
   - [Automatic REST APIs](#automatic-rest-apis)
7. [Tailwind CSS & shadcn/ui Integration](#7-tailwind-css-shadcnui-integration)
8. [Components Overview](#8-components-overview)
9. [Authentication, RBAC & API Keys](#9-authentication-rbac-api-keys)
10. [Port Forwarding (share=True)](#10-port-forwarding-sharetrue)
11. [CLI Tooling](#11-cli-tooling)
12. [Production Deployment](#12-production-deployment)
13. [Troubleshooting & Architecture Guide](TROUBLESHOOTING.md)
14. [UI Customization Guide (Tailwind, shadcn & HTML)](CUSTOMIZATION.md)
15. [Production Readiness & Architecture Assessment](PRODUCTION_READINESS.md)
16. [Performance & Real Benchmarks Guide (PyDataUI vs FastAPI)](BENCHMARKS.md)
17. [Mobile & Desktop App Guide (PWA, Capacitor & Tauri)](MOBILE_AND_DESKTOP.md)
18. [Documentation Developer Guide (Markdown, HTML & GitHub Pages)](DOCS_DEVELOPER_GUIDE.md)

---

## 1. Overview

**PyDataUI** is an **embedded, Streamlit-like Python web framework built natively on FastAPI**. Designed for AI engineers, data teams, and Python backend developers, it turns any FastAPI service into a complete interactive application—or runs standalone with full FastAPI access underneath—without maintaining a separate React/Next.js frontend.

With PyDataUI:
- 🚀 **Streamlit-Style Procedural UI (`pdu.*`)**: Write top-to-bottom Python (`pdu.title`, `with pdu.sidebar():`, `pdu.metric`, `pdu.chat_input`)—with a built-in Hide/Expand sidebar (`⌘B`) and **0 full-script re-runs** via HTMX DOM morphing.
- 🔌 **Native FastAPI Engine & Mounting**: Use `pdu.get_fastapi()` to add `APIRouter`, `Depends()`, and middleware directly, or mount cleanly inside an existing FastAPI backend via `pdu.mount(api, ui_app, path="/ui")`.
- 📖 **Auto OpenAPI (`/docs`) & WebSockets**: Automatic OpenAPI 3.1 Swagger docs, FastAPI dependencies, and sub-millisecond streaming via `@pdu.channel` and `with pdu.live_channel("...")`.
- 🌐 **Zero-Config Notebooks & Sharing (`share=True`)**: Runs smoothly in Jupyter & Google Colab without `nest_asyncio` and shares via free Cloudflare Quick Tunnels (`*.trycloudflare.com`).
- 🎨 **Tailwind CSS + shadcn/ui + 52 Studio Themes**: **52 built-in themes** (`raycast`, `cursor`, `notion`, `figma`, `openai`, `perplexity`, `arc`, `mintlify`, `monokai`, `cyber_neo`, `gitdiagram`, `neo_lime`, `neo_amber`, `neo_sky`, `claude`, `claude_retro`, `vercel`, `linear`, `stripe`, `supabase`, `catppuccin`, `tokyo_night`, `dracula`, `aurora_glass`, plus editorial/Tailwind presets), live `0 ms` `ThemePicker`, `BentoGrid`, `ThinkingBlock`, `PromptChips`, `⌘K` `command_palette`, and automatic structural surface profiles (neo-brutalist ink frames, glass blur, fintech elevation) with zero Node.js.
- 🔒 **Auth & API Keys**: Built-in JWT authentication, RBAC (`@require_auth(roles=[...])`), and `pdu_live_...` API keys.
- 📦 **Secondary / Optional Bonus Surfaces**: Need extra delivery targets later? Optionally run the same app in **Terminal UI (`pdu.run_tui()`)** over SSH or package it for **Desktop (`desktop=True` / Tauri)** and **Mobile (PWA / Capacitor)**.

---

## 2. Why PyDataUI?

### Comparison with Existing Frameworks

| Capability | PyDataUI v2 (2.22.2 Stable) | Streamlit | Reflex (Transpiler) | FastAPI (Backend Only) |
|---|---|---|---|---|
| **Main Workflow** | **Streamlit DX (`pdu.*`) on FastAPI** | `st.*` procedural | Component trees | API endpoints only |
| **Embed Inside FastAPI App** | ✅ **Native (`mount()` & `get_fastapi()`)** | ❌ Separate process | ❌ Separate front/backend | ✅ Core backend only |
| **Default HTTP Engine** | ⚡ **FastAPI / Starlette ASGI** | 🐍 Tornado | 🐍 FastAPI + Node.js | 🐍 Starlette / Uvicorn |
| **Zero Full-Script Re-runs** | ✅ **Surgical HTMX swaps** | ❌ Reruns whole script | ✅ State diffs | N/A |
| **Sidebar UX** | ✅ **Hide/Expand + `⌘B` Persisted** | Basic toggle | Manual CSS/props | ❌ None |
| **Real-Time WebSockets** | ✅ **Native (`@pdu.channel`)** | ⚠️ Internal only | ⚠️ Mandatory on every click | ⚠️ Manual config |
| **Auto OpenAPI `/docs` + `Depends`** | ✅ **Full FastAPI OpenAPI** | ❌ None | ⚠️ Separate API | ✅ Native |
| **Jupyter / Colab + `share=True`** | ✅ **Zero `nest_asyncio` + Cloudflare** | ⚠️ Hacky proxies | ❌ Manual deploy | ❌ API only |
| **Optional Bonus Surfaces** | ✅ **TUI (`run_tui`), Desktop & Mobile** | ❌ Browser only | ❌ Browser only | ❌ None |
| **Zero Node.js Dependencies** | ✅ **100% Clean Python (0 MB npm)** | ✅ Clean Python | ❌ 450 MB+ `node_modules` | ✅ Clean Python |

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
       or User Event  │ POST /_pdu/event/State/method │ HTML Partial (Fragment)
                      ▼                               │
┌─────────────────────────────────────────────────────┴─────────────────────┐
│                          PYDATAUI SERVER                                  │
│                                                                           │
│   ┌───────────────────────────────────────────────────────────────────┐   │
│   │   FastAPI / Starlette ASGI Engine (Uvicorn or Granian)         │   │
│   │   Supports standalone App() or mounted inside existing FastAPI    │   │
│   └─────────────────┬───────────────────────────────▲─────────────────┘   │
│                     │                               │                     │
│                     ▼                               │                     │
│          Session Manager & Cookies             HTML Response              │
│                     │                               │                     │
│                     ▼                               │                     │
│            State Mutation Handler              Renderer Engine            │
│          (Executes Python methods)       (Component.render() to HTML)     │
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

---

## 6. Core Concepts

### App Configuration

```python
from pydataui import App

app = App(
    title="Data Hub",              # Browser & Swagger UI title
    description="Corporate Portal",# OpenAPI description
    version="0.3.1",               # Semantic version
    debug=True,                    # Verbose logs
    host="127.0.0.1",              # Host interface
    port=8000,                     # Port
    session_max_age=86400,         # Session timeout in seconds (24h)
    max_request_size=10*1024*1024, # Reject larger bodies with HTTP 413
)
```

### Reactive State & StateVar

State in PyDataUI is defined by subclassing `State`. Typed class variables become reactive state descriptors:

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

- When referenced at the **class level** (e.g. `PipelineState.batch_size`), it returns a `StateVarRef` which binds to the current user's session snapshot during rendering.
- When accessed inside a method (`self.batch_size`), it operates as a standard Python attribute.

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

### Event Handlers & SSR

Buttons, forms, and inputs connect to State methods using props:

```python
# Direct method reference
Button("Start", on_click=PipelineState.start_pipeline)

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

### Native FastAPI Mounting & Conflict Handling

You can mount any PyDataUI application directly into an existing FastAPI application with a single line of code:

```python
from fastapi import FastAPI
from pydataui import App, mount

api = FastAPI(title="Production API")
dashboard = App(title="Internal Dashboard")

@dashboard.page("/")
def home():
    return "Operations Control Center"

mount(api, dashboard, path="/dashboard")
# or: dashboard.mount_to(api, path="/dashboard")
```

#### How PyDataUI Resolves & Prevents Conflicts:
- **Route Collisions**: Parent FastAPI routes (e.g. `/users`) and PyDataUI routes (e.g. `/dashboard/users`) live in isolated routing subtrees with zero collisions.
- **OpenAPI / Swagger Separation**: Parent API keeps its root `/docs`; PyDataUI automatically serves its dedicated interactive docs at `/dashboard/docs`.
- **Static Asset Sandboxing**: PyDataUI isolates internal Tailwind CSS & HTMX under `/_pdu/static/*`, never clashing with parent `/static/*`.
- **Session & Cookie Isolation**: PyDataUI uses a distinct signed cookie (`pdu-session`). Parent JWT or session cookies are never touched.
- **Multiple Sub-Apps**: You can mount multiple distinct PyDataUI apps (`/admin`, `/portal`, `/analytics`) on one FastAPI app with zero state leakage.

> 📖 **Full Architectural Guide**: See [FastAPI Mounting & Conflicts](FASTAPI_MOUNTING_AND_CONFLICTS.md).

---

## 7. Tailwind CSS & shadcn/ui Integration

PyDataUI includes the **Tailwind CSS Play CDN** and pre-configured **shadcn/ui CSS custom variables** (`--primary`, `--secondary`, `--destructive`, `--background`, `--card`, etc.) in the HTML shell.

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

All standard HTML elements also support arbitrary Tailwind utility classes through the `class_name` or `className` prop:
```python
Box(
    Heading("Custom Styled"),
    class_name="bg-gradient-to-r from-blue-600 to-indigo-600 text-white p-6 rounded-2xl shadow-xl"
)
```

---

## 8. Components Overview

PyDataUI comes with **80+ components**:

- **Layout:** `Container`, `Flex`, `Grid`, `Stack`, `HStack`, `VStack`, `Box`, `Center`, `Spacer`, `Divider`, `Wrap`
- **Typography:** `Heading`, `Text`, `Paragraph`, `Label`, `Link`, `Code`, `Blockquote`
- **Forms:** `Button`, `Input`, `TextArea`, `Select`, `Checkbox`, `Radio`, `RadioGroup`, `Switch`, `Slider`, `FileUpload`, `Form`
- **Data Display:** `Table`, `DataTable`, `Stat`, `Badge`, `Tag`, `Avatar`, `KeyValue`, `DescriptionList`, `List`, `ListItem`
- **Feedback:** `Alert`, `Spinner`, `Toast`, `Progress`, `Skeleton`, `Empty`
- **Navigation:** `Navbar`, `Sidebar`, `Tabs`, `Tab`, `Breadcrumb`, `Menu`, `NavLink`, `Dropdown`, `Pagination`
- **Overlay:** `Modal`, `Drawer`, `Tooltip`, `Popover`
- **Charts:** `BarChart`, `LineChart`, `PieChart`, `DoughnutChart`, `Sparkline`
- **Data Science:** `DataFrameTable`, `PlotlyChart`, `MetricCard`, `ModelMetrics`, `ConfusionMatrix`, `FeatureImportance`, `PipelineStatus`, `DataTimeline`, `SchemaViewer`, `SQLEditor`, `JSONViewer`, `FileDownload`, `DataUpload`
- **shadcn/ui:** `ShadButton`, `ShadCard`, `ShadInput`, `ShadBadge`, `ShadAlert`, `ShadSeparator`, `ShadProgress`, `ShadSkeleton`, `ShadSwitch`, `ShadTable`, `ShadSelect`, `ShadTextarea`, `ShadLabel`, `ShadDialog`, `ShadScrollArea`, `ShadTabs`, `ShadToast`, `ShadAvatar`, `ShadHoverCard`, `ShadAccordion`, `ShadSheet`

---

## 9. Authentication, RBAC & API Keys

See the full [Authentication Guide](AUTHENTICATION.md).

```python
from pydataui.auth import AuthManager, Role, LoginPage, UserMenu, require_auth

auth = AuthManager(secret_key="a-secure-secret-key-at-least-32-characters!")
admin = auth.add_user("lead_eng", "secret123", roles=[Role.ADMIN, Role.DATA_ENGINEER])
app.setup_auth(auth)
```

Generate programmatic keys:
```python
key = auth.create_api_key(name="AirflowSync", user_id=admin.id, scopes=["read", "write"])
print(key.key) # pdu_live_...
```

---

## 10. Port Forwarding (`share=True`)

Share your application with remote stakeholders, clients, or team members with a single flag:

```python
app.run(share=True)
```
Or via CLI:
```bash
pydataui run app.py --share
```

Tunnels use `pyngrok` if installed, or fallback to encrypted SSH port-forwarding via `serveo.net`.

---

## 11. CLI Tooling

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

---

## 12. Production Deployment

See the full [Deployment Guide](DEPLOYMENT.md) for Docker, Kubernetes, and Systemd configurations.
