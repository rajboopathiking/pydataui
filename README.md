# ⚡ PyDataUI v2

<div align="center">

[![PyPI version](https://img.shields.io/pypi/v/pydataui.svg?color=6366f1&label=PyPI%20Version)](https://pypi.org/project/pydataui/)
[![PyPI Downloads](https://img.shields.io/pypi/dm/pydataui?color=blue&label=Downloads)](https://pypi.org/project/pydataui/)
[![Python Version](https://img.shields.io/badge/python-3.10%20%7C%203.11%20%7C%203.12%20%7C%203.13-blue.svg)](https://pypi.org/project/pydataui/)
[![Tests](https://img.shields.io/badge/tests-371%20passed%20(100%25)-emerald.svg)](https://github.com/rajboopathiking/pydataui/actions)
[![License](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
[![Docs](https://img.shields.io/badge/docs-GitHub%20Pages-indigo.svg)](https://rajboopathiking.github.io/pydataui/)

**The Declarative Python Web Framework Built Natively Into FastAPI.**<br>
*Data Teams • AI Engineers • FastAPI Developers*

[🌐 Documentation](https://rajboopathiking.github.io/pydataui/) • [🚀 Quick Start](#-quick-start--declarative-app) • [🔌 FastAPI Integration](#-fastapi-integration) • [🧩 Components](#-components--layout) • [🎨 Themes](#-themes--ui-primitives)

</div>

---

## 💡 Why PyDataUI

PyDataUI is a **declarative** Python UI framework that runs directly on FastAPI and Starlette. Describe typed state, reactive actions, component trees, routes, and REST APIs in one Python process — with no JavaScript build step and no `node_modules`.

- **Declarative State & Components**: `state(...)` or `State` subclasses, `@s.action` handlers, and composable components (`Container`, `Grid`, `Card`, `Table`, `Chart`, `Form`, ...).
- **Native FastAPI Engine & Mounting**: `App` is an ASGI application; access `app.fastapi`, attach `APIRouter` / `Depends()` / middleware, or mount into an existing FastAPI service with `mount(api, app, path="/dashboard")`.
- **Surgical SSR over HTMX**: Only the targeted state action or fragment re-renders — there are no full-script reruns.
- **Automatic REST APIs & OpenAPI 3.1**: Every `State` exposes JSON endpoints and every `@app.api` route is documented at `/docs`.
- **Zero Node.js Toolchain**: 100% pure Python. No bundler, no npm, no separate frontend runtime, no `node_modules`.
- **52 Built-in Themes**: Tailwind CSS + shadcn/ui design tokens, curated light/dark studio themes, and a 0 ms live `ThemePicker`.
- **Auth, Sessions & RBAC**: Built-in `AuthManager`, role-protected routes/APIs, API keys, and signed / SQLite / Postgres / Redis-backed sessions.
- **Optional Surfaces**: Render the same app in a Terminal UI (`run_tui`), desktop shell, or mobile/PWA wrapper.

> **Project focus:** PyDataUI focuses on **Track 2 declarative apps** (`App`, `State`, component trees). The procedural Track 1 DX is being delivered as a separate framework extension.

---

## 🆕 What's New in PyDataUI v2 (v2.26.1) — 52 Studio Themes, 0 ms ThemePicker, Instant Navigation & Client-First UI

- **52 Curated Studio Themes & 0 ms `ThemePicker`**: 10 modern AI/dev themes (`raycast`, `cursor`, `notion`, `figma`, `openai`, `perplexity`, `arc`, `mintlify`, `monokai`, `cyber_neo`) plus Claude editorial, neo-brutalist, glassmorphism, and Tailwind presets. Drop `ThemePicker(presets=[...])` into any page for live switching with persisted light/dark mode.
- **High-Appeal UI Primitives**: `BentoGrid` / `BentoCard`, AI `ThinkingBlock`, 0 ms `PromptChips`, `ShadCommandPalette`, SVG `Empty(preset=...)`, theme-aware copyable `JSONViewer`, and fixes for Breadcrumb separators, `Tabs(variant="line")`, Modal/Drawer surfaces, Toast dismiss, and mobile sidebar collapse.
- **Instant Prefetched Navigation & Client Inspector**: Hover/focus prefetch swaps cached HTML with history and `aria-current` support; `App(client_inspector=True)` mounts a live `$store.pdu` JSON snapshot and event inspector.
- **Client-First 0 ms Interactions**: Pydantic → HTML5 client form validation, `ClientState` list mutations + `@client_computed`, unified `Tabs` / `Accordion` / `Combobox` / `SortableList`, client-toggleable `Modal` / `Drawer`, focus-preserving DOM morphing, top loading bar, and `@app.fragment` / `partial_re_render` micro-swaps.
- **Platform & Scale**: Pydantic models with additive migrations + auto-admin (`app.admin()`), OAuth2/OIDC + magic links, AI token/tool/citation SSE streaming (`@app.ai_stream`), optional Redis backend, typed islands, built-in `@app.cron` scheduler, debug inspector, and `pydataui bench`.

---

## 🎨 Visual Theme Showcase: One-Line Production Aesthetics

PyDataUI ships **52 built-in themes (32 curated studios + 20 Tailwind presets)** — including structural surface profiles (neo-brutalist ink borders with offset shadows, frosted glassmorphism, Raycast/Cursor/Linear dark precision, Stripe elevation, Notion/OpenAI/Perplexity/Mintlify clarity, and Claude warm classical editorial) plus a **0 ms live `ThemePicker`** in one line of Python:

![10 New Modern UI Studio Themes Collage](assets/themes/theme_modern_collage.png)

![GitDiagram Neo-Brutalist, Silicon Valley & Glassmorphism Themes](assets/themes/theme_popular_collage.png)

![Claude Editorial & 10 Curated Studio Themes](assets/themes/theme_editorial_collage.png)

![Modern UI Primitives + Live ThemePicker](assets/themes/ui_showcase_components.png)

<div align="center">

| Popular Theme Preset | Design System & Surface Profile | Ideal For | Activate with 1 Line |
| :--- | :--- | :--- | :--- |
| **`gitdiagram`** *(Neo-Brutalist)* | Pastel Lilac `#F2E6FF` + Electric Orchid `#BF81FD` + `2.5px` Ink & `6px` Offset Shadows | Code Visualizers, AI Dev Tools, Interactive Launches | `App(theme="gitdiagram")` |
| **`neo_lime`** *(Acid Brutalist)* | Raw Chalk `#FAF9F0` + Electric Lime `#B8F227` + Hard Ink Block Shadows | Creator Stores, CLI Showcase Apps, Hacker Launches | `App(theme="neo_lime")` |
| **`neo_amber`** *(Retro Putty Pop)* | Warm Putty `#FFF6E5` + Signal Tangerine `#FF6B35` + Brutalist Ink Frames | Hardware/Audio UIs, Retro Dashboards | `App(theme="neo_amber")` |
| **`neo_sky`** *(Blueprint Sky)* | Ice Paper `#EFF6FF` + Cyan Spark `#38BDF8` + Architectural Frames | Architecture Maps, Whiteboard & Diagram Tools | `App(theme="neo_sky")` |
| **`vercel`** *(Monochrome Edge)* | Pure Black `#000000` / `#FAFAFA` + High-Contrast Stark CTAs | Cloud Edge Consoles, Deployment Dashboards | `App(theme="vercel")` |
| **`linear`** *(Precision Dark)* | Steel Obsidian `#0B0C10` + Linear Indigo `#5E6AD2` + Hairline Surfaces | Issue Trackers, Engineering & AI Triage Portals | `App(theme="linear")` |
| **`stripe`** *(Fintech Velvet)* | Layered Velvet `#F6F9FC` + Blurple `#635BFF` + Multi-Stop Elevation | Billing Portals, SaaS Checkout & Analytics | `App(theme="stripe")` |
| **`supabase`** *(Emerald Studio)* | Matte Charcoal `#121212` + Signature Emerald `#3ECF8E` | Database Explorers, Auth & API Consoles | `App(theme="supabase")` |
| **`catppuccin` / `tokyo_night` / `dracula`** | Beloved Pastel Mocha (`#CBA6F7`), Storm Blue (`#7AA2F7`), Vampire Orchid (`#BD93F9`) | Code Playgrounds, IDE Tools & Model Evaluators | `App(theme="catppuccin")` |
| **`aurora_glass`** *(Frosted Glass)* | Mesh Gradient Canvas + Frosted `backdrop-filter: blur(18px)` Cards + `#5B5FE8` | VisionOS / Arc-Style AI Workspaces & Consumer Apps | `App(theme="aurora_glass")` |
| **`raycast` / `cursor` / `monokai`** | Raycast Obsidian Coral (`#FF6363`), Cursor Cobalt Slate (`#60A5FA`), Monokai Gold (`#FFD866`) | Command Launchers, IDEs, Code Reviewers | `App(theme="raycast")` |
| **`notion` / `figma` / `openai` / `perplexity` / `mintlify`** | Notion Warm Stone (`#2383E2`), Figma Canvas (`#0D99FF`), OpenAI Emerald (`#10A37F`), Perplexity Teal (`#20808D`), Mintlify Docs (`#0D9373`) | AI Copilots, Knowledge Hubs, Developer Docs | `App(theme="perplexity")` |
| **`arc`** *(Pastel Glass)* & **`cyber_neo`** *(Voltage Brutalist)* | Arc Pastel Iris Glass (`#7C3AED`), High-Voltage Cyber Yellow (`#FACC15` + 6px ink shadow) | Spatial Glass Apps & Bold Hacker Launches | `App(theme="cyber_neo")` |
| **`claude`** *(Warm Classical)* | Warm Parchment `#FAF9F5` + Terracotta Coral `#D97757` + Serif Headings | Editorial AI Copilots, Knowledge Studios, Reading Tools | `App(theme="claude")` |
| **`claude_retro`** *(Retro Study)* | Antique Vellum `#F5EFE4` + Sienna `#C85A32` + Library Sage `#4E6E58` | Timeless Web Journals, Research Notes, Classic Docs | `App(theme="claude_retro")` |
| **`paperback` / `matcha` / `espresso`** | Literary Oxblood, Kyoto Washi Matcha (`#3D6E4C`), Cozy Espresso Copper | Long-Form Notebooks, Analytical Studios | `App(theme="matcha")` |
| **`nordic` / `lavender` / `bauhaus` / `sunset_retro` / `midnight_ink`** | Arctic Fjord, Soft Iris, Swiss Poster Vermilion, 70s Analog, Nocturne Ink | Modern SaaS Consoles & Creative Studios | `App(theme="nordic")` |

</div>

> Every curated theme includes hand-tuned **Light Mode** and **Dark Mode** (switchable in `0 ms` via `ThemePicker` or `App(theme=..., palette=...)`), plus the 20 standard Tailwind palettes (`zinc`, `violet`, `emerald`, etc.). Inspect all 33 real Chromium screenshots in [`docs/CUSTOMIZATION.md`](docs/CUSTOMIZATION.md).

<div align="center">

| Classic Tailwind Preset | Ideal For | Activate with 1 Line |
| :--- | :--- | :--- |
| **Violet** (`theme="violet"`) | AI Agent Copilots, LLM Workbenches, Chatbots | `App(theme="violet")` |
| **Emerald** (`theme="emerald"`) | FinTech, Executive SaaS, Billing & MRR KPIs | `App(theme="emerald")` |
| **Zinc Dark** (`theme="zinc", palette="zinc"`) | DevOps, Kubernetes Telemetry, Dark Mode Analytics | `App(theme="zinc")` |
| **Amber** (`theme="amber"`) | Logistics, E-Commerce Operations, Warehouse Fleet | `App(theme="amber")` |

</div>

---

## 📦 Installation

```bash
pip install pydataui
```

Optional extras:
```bash
pip install "pydataui[data]"   # pandas, plotly, pyarrow
pip install "pydataui[all]"    # data + tunnel + dev tools
```

---

## 🚀 Quick Start — Declarative App

Create `app.py`:

```python
from pydataui import App, state
from pydataui.components import (
    Card, Container, Heading, Row, Table, Text, Button,
)

app = App(title="CloudAI Console", theme="raycast")

# 1. Declarative server state & reactive actions
s = state(
    credits=1500,
    deployments=[
        {"id": "dep-01", "model": "Llama-3.3-70B", "status": "Running"},
    ],
)

@s.action
def deploy_model(model_name: str = "Mistral-Large"):
    s.deployments.append({
        "id": f"dep-0{len(s.deployments) + 1}",
        "model": model_name,
        "status": "Running",
    })
    s.credits -= 100

# 2. Declarative component tree & page route
@app.page("/")
def dashboard_page():
    return Container(
        Row(
            Heading("Enterprise AI Dashboard", level=1),
            Button("+ Deploy Mistral", on_click=lambda: deploy_model("Mistral-Large"), variant="primary"),
            class_name="flex justify-between items-center mb-6",
        ),
        Card(
            title="Remaining Credits",
            children=[
                Text(s.credits, class_name="text-2xl font-bold text-emerald-600"),
                Table(data=s.deployments),
            ],
        ),
        max_width="5xl",
        padding="lg",
    )

if __name__ == "__main__":
    app.run(port=8000)
```

Run it:

```bash
pydataui dev app.py --reload
```

Open `http://127.0.0.1:8000/` for the app and `http://127.0.0.1:8000/docs` for Swagger UI.

---

## 🧠 Core Concepts

### Application Configuration

```python
from pydataui import App

app = App(
    title="Data Hub",               # Browser & Swagger UI title
    description="Internal Portal",  # OpenAPI description
    theme="claude",                 # 52 built-in themes
    debug=True,                     # Verbose logs
    host="127.0.0.1",
    port=8000,
    storage="sqlite:///sessions.db",  # memory | signed | sqlite | postgres | redis
    session_max_age=86400,
    max_request_size=10 * 1024 * 1024,
)
```

### State & Reactive Actions

Two equivalent declarative styles are supported:

```python
# Style A — typed State class
from pydataui import State
from pydataui.components import Button, Container, Heading

class CounterState(State):
    count: int = 0

    def increment(self):
        self.count += 1

@app.page("/counter")
def counter_page():
    return Container(
        Heading(CounterState.count, level=2),
        Button("+1", on_click=CounterState.increment, variant="primary"),
    )
```

```python
# Style B — state() object with @s.action
from pydataui import state

s = state(count=0)

@s.action
def increment():
    s.count += 1

# Bind `s` fields directly in components: Heading(s.count)
```

- Class-level references like `CounterState.count` return a reactive `StateVarRef` resolved per session during render.
- Inside a method, `self.count` behaves as a normal Python attribute and mutates that session's state.

### Pages & Routing

```python
@app.page("/")
def home():
    return Container(Heading("Home"))

@app.page("/models/{model_id}")
def model_detail(model_id: str):
    return Container(Heading(f"Model: {model_id}"))
```

### Events & Two-Way Binding

```python
from pydataui.components import Button, Input

Button("Deploy", on_click=CounterState.increment, variant="primary")

# Two-way input binding to a State field
Input("Batch Size", bind=CounterState.batch_size, type="number", label="Batch Size")
```

### Automatic REST APIs

Every registered `State` automatically exposes JSON endpoints (prefix `/api`, controlled by `AppConfig.auto_api`):

```python
@app.api("/api/v1/generate", method="POST", tags=["AI Inference"])
async def generate_api(body: PromptRequest):
    return {"success": True, "output": f"Completion for: {body.prompt[:40]}..."}
```

Custom endpoints use Pydantic validation and appear in OpenAPI 3.1 at `/docs`.

---

## 🧩 Components & Layout

Import from `pydataui.components`:

```python
from pydataui.components import (
    Container, Grid, Flex, Card, Row, Box, Divider,           # Layout
    Heading, Text, Paragraph, Code, Link,                      # Typography
    Button, Input, Select, Checkbox, Switch, Slider, Form,     # Forms & inputs
    DataTable, Table, Badge, Stat, KeyValue,                   # Data display
    ThemePicker, Navbar, Sidebar, Tabs, Accordion,             # Navigation & chrome
    MetricCard, DataFrameTable, PlotlyChart, JSONViewer,       # Data & ML
    BentoGrid, BentoCard, ThinkingBlock, PromptChips,          # Modern AI UI
    Modal, Drawer, Toast, Empty, Progress, Spinner,            # Feedback & overlays
)
```

Example dashboard layout:

```python
from pydataui.components import (
    BarChart, Card, Container, Grid, Heading, MetricCard, Sidebar, Table,
)

@app.page("/dashboard")
def dashboard():
    return Grid(
        Card(Sidebar(links=[{"label": "Overview", "href": "/dashboard"}])),
        Card(
            MetricCard("Active Users", "1,520", delta="+8.2%", icon="users"),
            MetricCard("Revenue", "$12,400", delta="+3.1%", icon="dollar"),
            MetricCard("Conversion", "4.2%", delta="+0.4%", icon="target"),
            columns=3,
        ),
        Card(
            title="Traffic Overview",
            children=[BarChart(labels=["Mon", "Tue", "Wed"], data=[120, 200, 150])],
        ),
        Card(
            title="Recent Signups",
            children=[Table(data=[
                {"ID": 1, "Name": "Alice", "Plan": "Pro"},
                {"ID": 2, "Name": "Bob", "Plan": "Free"},
            ])],
        ),
        columns=2,
        gap="lg",
    )
```

See the full catalog in [`docs/COMPONENTS_REFERENCE.md`](docs/COMPONENTS_REFERENCE.md) and data-focused widgets in [`docs/DATA_COMPONENTS.md`](docs/DATA_COMPONENTS.md).

### Pydantic Forms

```python
from pydantic import BaseModel
from pydataui import ShadForm

class PromptRequest(BaseModel):
    prompt: str
    temperature: float = 0.7

form = ShadForm.from_pydantic(PromptRequest, on_submit=handle_prompt)
```

Constraints are validated both in the browser (HTML5 attributes, 0 ms) and by Pydantic on the server.

---

## 🔌 FastAPI Integration

Because `App` runs on FastAPI + Starlette, all FastAPI features are available:

```python
from fastapi import FastAPI
from pydataui import App, Container, Heading, mount

api = FastAPI(title="Core Service")

@api.get("/api/health")
def health():
    return {"status": "healthy"}

dashboard = App(title="Ops Portal", theme="linear")

@dashboard.page("/")
def ops_home():
    return Container(Heading("Operations Portal"))

# 1-line mount: 1 process, 1 port, in-memory access
mount(api, dashboard, path="/dashboard")
```

- **Native routing & docs**: `dashboard.fastapi` returns the underlying FastAPI app; attach `APIRouter`, `Depends()`, CORS middleware, or exception handlers.
- **Typed API endpoints**: `@app.api("/api/v1/...", method="POST", roles=("admin",))`.
- **State isolation**: each browser session gets its own state snapshot; `storage="signed"`, SQLite, Postgres, and Redis backends are available for multi-worker deployments.
- **Tests**: use FastAPI `TestClient` against `app.asgi_app` or the mounted API.

Read the complete guides:
- [`docs/FASTAPI_INTEGRATION_GUIDE.md`](docs/FASTAPI_INTEGRATION_GUIDE.md)
- [`docs/FASTAPI_AND_INTERNAL_TOOLING_GUIDE.md`](docs/FASTAPI_AND_INTERNAL_TOOLING_GUIDE.md)
- [`docs/FASTAPI_MOUNTING_AND_CONFLICTS.md`](docs/FASTAPI_MOUNTING_AND_CONFLICTS.md)

---

## 🎨 Themes & UI Primitives

- **52 built-in themes**: 32 curated studio themes + 20 Tailwind presets with automatic light/dark modes and surface profiles.
- **`ThemePicker` component**: 0 ms client-side switching with `localStorage` persistence.
- **Modern primitives**: `BentoGrid` / `BentoCard`, `ThinkingBlock`, `PromptChips`, `Empty(preset="search")`, `JSONViewer`, `Modal`, `Drawer`, `Tabs`, `Accordion`, `Combobox`, `SortableList`.
- **Client-first widgets**: `ClientState`, `@client_computed`, `client_ref`, `data-pdu-schema` validation, and optional `client_first=True`.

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

Explore the full gallery in [`docs/CUSTOMIZATION.md`](docs/CUSTOMIZATION.md) and [`docs/CSS_REFERENCE.md`](docs/CSS_REFERENCE.md).

---

## 🔐 Authentication & RBAC

```python
from pydataui import App
from pydataui.auth import AuthManager, Role

app = App(title="Corporate Analytics")
auth = AuthManager(secret_key="your-secure-random-secret-key-min-32-chars!")

auth.add_user("admin", "SuperSecurePassword123!", roles=[Role.ADMIN])
app.setup_auth(auth)
```

- API routes support `roles=(...)` and `public=True`.
- OAuth2/OIDC providers, magic links, CSRF-protected forms, token revocation, and lockout policies are documented in [`docs/AUTHENTICATION.md`](docs/AUTHENTICATION.md).

---

## 🌐 Community Components & JSX

Turn any JSX / Tailwind / shadcn-style snippet into a declarative Python component with `from_jsx`:

```python
from pydataui import from_jsx
from pydataui.components import Container, Grid

MetricTile = from_jsx("""
<div className="rounded-xl border bg-card p-6 shadow-sm">
    <span className="text-xs uppercase text-muted-foreground">{label}</span>
    <div className="mt-2 text-2xl font-bold">{value}</div>
</div>
""")

@app.page("/metrics")
def metrics():
    return Container(
        Grid(
            MetricTile(label="Active Nodes", value="16 / 16"),
            MetricTile(label="P99 Latency", value="12.4 ms"),
            columns=2,
        )
    )
```

Build and publish your own component packages with zero Node.js tooling. See [`docs/COMMUNITY_COMPONENTS_AND_JSX_GUIDE.md`](docs/COMMUNITY_COMPONENTS_AND_JSX_GUIDE.md).

---

## ⚡ Deployment & Operations

Production ASGI runners:

```bash
# Uvicorn multi-worker
uvicorn app:app.asgi_app --host 0.0.0.0 --port 8000 --workers 4

# Granian (Rust Tokio/Hyper ASGI)
pip install granian
granian --interface asgi app:app.asgi_app --host 0.0.0.0 --port 8000 --workers 4

# Built-in CLI
pydataui run app.py --workers 4
pydataui run app.py --share     # Cloudflare quick tunnel
```

Operations toolkit:
- `pydataui bench app.py` — concurrent load, latency percentiles, memory delta, session isolation.
- `/_pdu/inspector` — debug-gated route/cron/request diagnostics (`debug=True` or `reload=True`).
- `pydataui build` — production CSS compilation and optional island bundling.
- Optional Redis backend via `storage="redis://..."` / `cache_url="redis://..."`.

See [`docs/DEPLOYMENT.md`](docs/DEPLOYMENT.md), [`docs/BENCHMARKS.md`](docs/BENCHMARKS.md), and [`docs/PRODUCTION_READINESS.md`](docs/PRODUCTION_READINESS.md).

---

## 📦 Optional Surfaces (TUI, Desktop & Mobile)

The same declarative `App` and component tree can render beyond the browser:

- **Terminal UI**: `run_tui(app)` (or `pydataui tui app.py --once`) for headless SSH dashboards.
- **Desktop**: package with Tauri or a lightweight native window.
- **Mobile / PWA**: progressive web app manifest plus Capacitor-based Android/iOS shells.

See [`docs/PYTHON_DX_AND_MODERN_UI_GUIDE.md`](docs/PYTHON_DX_AND_MODERN_UI_GUIDE.md), [`docs/MOBILE_AND_DESKTOP.md`](docs/MOBILE_AND_DESKTOP.md), and [`docs/NATIVE_OFFLINE_AND_STANDALONE.md`](docs/NATIVE_OFFLINE_AND_STANDALONE.md).

---

## 📖 Documentation Map

| Guide | What it covers |
| :--- | :--- |
| [Documentation Home](docs/index.md) | Overview, architecture, quick start, core concepts |
| [Quick Reference](docs/QUICKREF.md) | State, routes, components, event binding cheat sheet |
| [Complete Component Reference](docs/COMPONENTS_REFERENCE.md) | Every component with signatures and examples |
| [Client-Side & SSR Guide](docs/CLIENT_SIDE_AND_SSR_GUIDE.md) | SSR, fragments, Alpine islands, datasets, instant navigation |
| [Customization & Themes](docs/CUSTOMIZATION.md) | 52 themes, design tokens, ThemePicker, UI primitives |
| [Authentication & RBAC](docs/AUTHENTICATION.md) | AuthManager, roles, API keys, OAuth/OIDC |
| [Capabilities & Limits](docs/CAPABILITIES_AND_LIMITATIONS.md) | What is implemented, tradeoffs, and architectural boundaries |
| [FastAPI Integration Guide](docs/FASTAPI_INTEGRATION_GUIDE.md) | Mounting, routers, middleware, testing |
| [Deployment Guide](docs/DEPLOYMENT.md) | Uvicorn/Granian, Docker, Nginx, tunnels |
| [Production Readiness](docs/PRODUCTION_READINESS.md) | Security, concurrency, and architecture assessment |
| [Troubleshooting](docs/TROUBLESHOOTING.md) | Common issues and platform notes |

---

## 🤝 Community & Support

- 🌐 **Documentation Website**: [https://rajboopathiking.github.io/pydataui/](https://rajboopathiking.github.io/pydataui/)
- 📦 **PyPI Package**: [https://pypi.org/project/pydataui/](https://pypi.org/project/pydataui/)
- ⭐ **GitHub Star**: Support the project by starring the repository on GitHub!

Licensed under the **MIT License**.
