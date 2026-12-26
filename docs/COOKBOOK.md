# PyDataUI Developer Cookbook

> **Declarative Python UI on FastAPI** — reactive state, component trees, and REST APIs in one pure-Python process.

---

## Table of Contents
1. [The PyDataUI Mental Model](#1-the-pydataui-mental-model)
2. [Recipe 1: Functional State with `state()`](#recipe-1-functional-state-with-state)
3. [Recipe 2: Production AI Chatbot](#recipe-2-production-ai-chatbot)
4. [Recipe 3: Universal Tabular Data Sniffing (DuckDB, Polars, Pandas)](#recipe-3-universal-tabular-data-sniffing)
5. [Recipe 4: Spatial Layouts (Row, Col, Grid, Spacer)](#recipe-4-spatial-layouts)
6. [Recipe 5: Dynamic Forms from Pydantic Models](#recipe-5-dynamic-forms-from-pydantic-models)
7. [Recipe 6: Multi-Page Directory Routing (`pages/`)](#recipe-6-multi-page-directory-routing-pages)
8. [Recipe 7: Dual-Surface Terminal UI (TUI) Mode](#recipe-7-dual-surface-terminal-ui-tui-mode)
9. [Recipe 8: FastAPI Native Mounting](#recipe-8-fastapi-native-mounting)
10. [Recipe 9: Production Deployment & Dockerization](#recipe-9-production-deployment-dockerization)
11. [Recipe 10: Flexbox & Responsive CSS Grid Layouts](#recipe-10-flexbox-responsive-css-grid-layouts)
12. [Recipe 11: Absolute Floating Badges & Sticky Action Bars](#recipe-11-absolute-floating-badges-sticky-action-bars)
13. [Recipe 12: Multi-Step Interactive Wizard](#recipe-12-multi-step-interactive-wizard)
14. [Recipe 13: FinTech Executive Dashboard](#recipe-13-fintech-executive-dashboard)
15. [Recipe 14: FastAPI Production Hardening & Swagger Filtering](#recipe-14-fastapi-production-hardening-swagger-filtering)

---

## 1. The PyDataUI Mental Model

PyDataUI apps are **declarative component trees bound to per-session state** and served over standard ASGI (Starlette / FastAPI / HTMX):

1. **Declare State**: Define fields with a `State` subclass or the functional `state(...)` helper.
2. **Declare Actions**: Register handlers with `@s.action` or methods on a `State` class.
3. **Declare Pages**: Return component trees from `@app.page("/path")` functions.
4. **Targeted Mutation**: Clicking a button posts an HTMX event; only the bound action runs and only the affected component subtree is re-rendered and swapped into the DOM.
5. **Dual Surface**: The same component tree renders in the browser and in the terminal UI (TUI).

```python
from pydataui import App, state
from pydataui.components import Button, Container, Text
from pydataui.components.layout import Row

app = App(title="Counter")
s = state(count=0)

@s.action
def increment():
    s.count += 1

@s.action
def decrement():
    s.count -= 1

@app.page("/")
def home():
    return Container(
        Row(
            Button("-", on_click=decrement),
            Text(s.count),
            Button("+", on_click=increment),
        )
    )

if __name__ == "__main__":
    app.run()
```

---

## Recipe 1: Functional State with `state()`

Keep small apps compact with a state object and `@s.action` handlers — no boilerplate classes required.

```python
from pydataui import App, state
from pydataui.components import Button, Card, Input, Text
from pydataui.components.layout import Col

app = App(title="Search Console", theme="linear")

s = state(query="", results=[], status="Ready")

@s.action
def search(query: str = "", **kwargs):
    val = (query or kwargs.get("query") or s.query or "").strip()
    s.query = val
    s.status = "Searching..."
    s.results = [f"Result for: {val} #{i}" for i in range(1, 4)]
    s.status = f"Found {len(s.results)} items."

@app.page("/")
def home():
    return Col(
        Input(
            label="Search docs",
            placeholder="Search docs...",
            bind=s.query,
            on_change=search,
        ),
        Button("Search", on_click=search, variant="primary"),
        Text(s.status),
        Card(
            title="Search Results",
            children=[Text(r) for r in s.results] or [Text("No results yet.")],
        ),
    )

if __name__ == "__main__":
    app.run()
```

For typed multi-field apps, use a `State` subclass instead:

```python
from pydataui import State

class SearchState(State):
    query: str = ""
    results: list = []
    status: str = "Ready"

    def search(self, query: str = ""):
        self.query = query or self.query
        self.results = [f"Result for: {self.query} #{i}" for i in range(1, 4)]
        self.status = f"Found {len(self.results)} items."
```

---

## Recipe 2: Production AI Chatbot

Renders an interactive chat surface with IME-safe multiline input, suggestion chips, typing indicators, markdown rendering, auto-scroll, and clear-chat support.

```python
import httpx
from pydataui import App, state
from pydataui.components.advanced import Chat
from pydataui.components import Container

app = App(title="AI Agent Chat")

s = state(
    messages=[
        {
            "role": "assistant",
            "content": "Hello! I am your AI Assistant. Ask me anything or select a suggestion below.",
            "timestamp": "10:00 AM",
        }
    ],
    session_id="chat_session_01",
    loading=False,
)

@s.action
async def handle_message(message: str = "", **kwargs):
    user_msg = (message or kwargs.get("message", "")).strip()
    if not user_msg:
        return

    s.messages.append({"role": "user", "content": user_msg})
    s.loading = True

    try:
        # Non-blocking async call to your LLM or agent backend
        async with httpx.AsyncClient(timeout=120.0) as client:
            resp = await client.post(
                "http://127.0.0.1:8000/chat/invoke",
                json={"id": str(s.session_id), "message": user_msg},
            )
            resp.raise_for_status()
            reply = resp.json().get("response", "No response received.")
    except Exception as e:
        reply = f"Error: {e}"
    finally:
        s.loading = False

    s.messages.append({"role": "assistant", "content": reply})

@s.action
def clear_chat():
    s.messages = [
        {"role": "assistant", "content": "Chat history cleared. How can I assist you today?"}
    ]

@app.page("/")
def home():
    return Container(
        Chat(
            messages=s.messages,
            title="Customer Support AI",
            subtitle="SLM Agent • Model: Llama-3-8B • Context: 8k",
            placeholder="Type a message... (Shift+Enter for new line)",
            on_send=handle_message,
            on_clear=clear_chat,
            suggestions=[
                "How do I reset my password?",
                "What are your business hours?",
                "Show cluster compute telemetry",
            ],
            loading=s.loading,
            height="650px",
            show_clear=True,
        ),
        max_width="lg",
        padding="lg",
    )

if __name__ == "__main__":
    app.run(port=8000)
```

---

## Recipe 3: Universal Tabular Data Sniffing

Pass tabular data directly into `DataTable` — pandas, Polars, DuckDB relations, Arrow tables, lists of dicts, and Pydantic models are normalized automatically.

```python
import polars as pl
import duckdb
import pandas as pd
from pydataui import App
from pydataui.components import Card, DataTable, Heading
from pydataui.components.layout import Col

app = App(title="Data Sniffing")

pl_df = pl.DataFrame({
    "model": ["Llama-3-8B", "Mistral-7B", "Phi-3-Mini"],
    "params_b": [8.03, 7.24, 3.82],
    "mmlu": [68.4, 62.7, 69.1],
})

duck_conn = duckdb.connect(":memory:")
duck_rel = duck_conn.sql(
    "SELECT 'Worker-01' AS node, 98.4 AS load_pct "
    "UNION ALL SELECT 'Worker-02', 45.2"
)

pd_df = pd.DataFrame({
    "optimizer": ["AdamW", "Lion", "Sophia"],
    "lr": [0.0001, 0.00005, 0.0002],
})

@app.page("/")
def home():
    return Col(
        Heading("Universal Data Display", level=1),
        Card(title="Polars DataFrame", children=[DataTable(data=pl_df)]),
        Card(title="DuckDB Relation", children=[DataTable(data=duck_rel)]),
        Card(title="Pandas DataFrame", children=[DataTable(data=pd_df)]),
    )
```

---

## Recipe 4: Spatial Layouts

Compose dashboards with layout primitives and data widgets instead of raw CSS strings.

```python
from pydataui import App
from pydataui.components import Card, Grid, MetricCard, Spacer, Text
from pydataui.components.layout import Col, Row

app = App(title="Cluster Overview")

@app.page("/")
def home():
    return Col(
        Row(
            MetricCard(title="Active Workers", value=16, change="+4 scaled", trend="up"),
            MetricCard(title="Throughput", value="2,450 req/s", change="+14.2%", trend="up"),
            MetricCard(title="Error Rate", value="0.002%", change="-0.01%", trend="down"),
            gap="4",
        ),
        Spacer(size=8),
        Grid(
            Card(title="Node Alpha", children=[Text("Status: Healthy")]),
            Card(title="Node Beta", children=[Text("Status: Training")]),
            Card(title="Node Gamma", children=[Text("Status: Idle")]),
            columns=3,
            gap="6",
        ),
    )
```

---

## Recipe 5: Dynamic Forms from Pydantic Models

Generate validated forms straight from Pydantic v2 models with `ShadForm.from_pydantic`.

```python
from enum import Enum
from pydantic import BaseModel, Field
from pydataui import App, ShadForm, state
from pydataui.components import Container

class ComputeTier(str, Enum):
    STANDARD = "standard"
    ENTERPRISE = "enterprise"

class TrainingJob(BaseModel):
    experiment_name: str = Field(..., description="Unique job title")
    epochs: int = Field(10, description="Training epochs")
    learning_rate: float = Field(0.001, description="Learning rate")
    tier: ComputeTier = Field(ComputeTier.STANDARD, description="Compute tier")

app = App(title="Training Jobs")
s = state(job_submitted=None)

@s.action
def launch_job(form_data: dict = None, **kwargs):
    s.job_submitted = form_data or kwargs

@app.page("/")
def home():
    return Container(
        ShadForm.from_pydantic(
            TrainingJob,
            on_submit=launch_job,
            submit_label="Launch SLM Job",
        )
    )
```

---

## Recipe 6: Multi-Page Directory Routing (`pages/`)

Create a `pages/` directory next to `app.py`. PyDataUI's `App(auto_discover=True)` auto-discovers numbered files, `[slug].py` dynamic routes, nested `_layout.py` files, and `not_found.py` / `error.py` boundaries.

```text
my_app/
├── app.py
└── pages/
    ├── 01_dashboard.py
    ├── 02_analytics.py
    └── 03_settings.py
```

Inside `pages/01_dashboard.py`:

```python
from pydataui.components import Heading, Text
from pydataui.components.layout import Col

TITLE = "Analytics Dashboard"
ICON = "chart-bar"
ORDER = 1
PUBLIC = True

def render():
    return Col(
        Heading("Analytics", level=1),
        Text("Real-time telemetry overview."),
    )
```

Or register explicit routes with `@app.page`:

```python
from pydataui import App
from pydataui.components import Container, Heading

app = App(title="Ops Console")

@app.page("/")
def home():
    return Container(Heading("Operations Console"))

@app.page("/pipeline/{pipeline_id}")
def pipeline_detail(pipeline_id: str):
    return Container(Heading(f"Pipeline: {pipeline_id}"))
```

---

## Recipe 7: Dual-Surface Terminal UI (TUI) Mode

Run your declarative app without a browser over SSH, tmux, or Kubernetes pods:

```bash
# Launch interactive terminal UI
pydataui run --tui app.py

# Or single-shot ASCII render for cron logs
pydataui tui --once app.py
```

- When a `Chat` component is present, the TUI launches conversational chat mode (`You > hello`, suggestion indices `1`, `2`, ...).
- Press `q` or `quit` to exit cleanly.

---

## Recipe 8: FastAPI Native Mounting

Mount PyDataUI inside an existing FastAPI backend — or expose FastAPI APIs from a standalone PyDataUI app:

```python
from fastapi import FastAPI
from pydataui import App, mount
from pydataui.components import Container, Text

api = FastAPI(title="Backend Microservice")
dashboard = App(title="Admin Panel")

@dashboard.page("/")
def admin_home():
    return Container(Text("Welcome to the Admin Panel"))

@api.get("/api/v1/health")
def health():
    return {"status": "ok"}

# Mount PyDataUI at /dashboard (1 process, 1 port)
mount(api, dashboard, path="/dashboard")

# Run: uvicorn server:api --port 8000
```

For a standalone PyDataUI app, use the native FastAPI instance directly:

```python
@dashboard.api("/api/v1/health", method="GET", public=True)
def health():
    return {"status": "ok"}

# Add FastAPI routers, dependencies, or middleware via dashboard.fastapi
dashboard.fastapi.add_middleware(...)
```

---

## Recipe 9: Production Deployment & Dockerization

### Production Dockerfile
```dockerfile
FROM python:3.11-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 8000
CMD ["pydataui", "run", "app.py", "--host", "0.0.0.0", "--port", "8000", "--workers", "4"]
```

### Production Checklist
- [ ] Configure reverse proxy (`nginx` or AWS ALB) to forward `X-Forwarded-For` and `X-Forwarded-Proto`.
- [ ] Enable HTTPS for encrypted cookie transmission.
- [ ] Run with multiple Uvicorn workers (`--workers 4`) and a shared session backend (`storage="redis://..."` or `sqlite:///...`).
- [ ] Pre-validate routes with `pydataui check app.py`.
- [ ] Restrict `/docs` in production if needed (`docs_roles=["admin"]` or `docs_url=None`).

---

## Recipe 10: Flexbox & Responsive CSS Grid Layouts

Build modern, auto-wrapping dashboard layouts with layout components.

```python
from pydataui import App
from pydataui.components import (
    Badge, Button, Container, Flex, Grid, Heading, MetricCard, Spacer,
)

app = App(title="Cluster Telemetry", theme="zinc")

@app.page("/")
def home():
    return Container(
        # 1. Navigation header with Flexbox distribution
        Flex(
            Flex(
                Heading("Production Cluster Alpha", level=2),
                Badge("US-EAST-1", variant="secondary"),
                Badge("32/32 PODS HEALTHY", variant="success"),
                align="center",
                gap="md",
            ),
            Flex(
                Button("Drain Nodes", variant="danger"),
                Button("+ Deploy Pod", variant="primary"),
                align="center",
                gap="sm",
            ),
            justify="between",
            align="center",
        ),
        Spacer(size=16),
        # 2. Responsive grid: cards wrap automatically
        Grid(
            MetricCard(title="Active Pods", value="32 / 32", change="100% OK", trend="up"),
            MetricCard(title="P99 Latency", value="8.2 ms", change="-2.1ms", trend="down"),
            MetricCard(title="VRAM Allocated", value="1,180 GB", change="+12%", trend="up"),
            MetricCard(title="Token Throughput", value="18.4k t/s", change="+24.8%", trend="up"),
            columns=4,
            gap="lg",
        ),
        max_width="7xl",
        padding="lg",
    )

if __name__ == "__main__":
    app.run(port=8000)
```

---

## Recipe 11: Absolute Floating Badges & Sticky Action Bars

Combine relative parents, absolute children, and viewport-docked containers.

```python
from pydataui import App
from pydataui.components import (
    Badge, Box, Button, Card, Container, Flex, Heading, LineChart, Text,
)

app = App(title="Incident Remediation", theme="slate")

@app.page("/")
def home():
    return Container(
        # Relative Card with Absolute Floating Badge
        Card(
            Badge(
                "HOTSPOT DETECTED",
                variant="danger",
                position="absolute",
                top="14px",
                right="14px",
            ),
            Heading("Worker Node 04", level=2),
            Text("High thermal signature detected during distributed LLM checkpointing."),
            LineChart(
                labels=["09:00", "09:05", "09:10", "09:15", "09:20", "09:25"],
                datasets=[{"label": "Temperature °C", "data": [65, 72, 80, 85, 94, 98]}],
            ),
            position="relative",
        ),
        # Sticky action bar docked to bottom of viewport
        Box(
            Flex(
                Text("⚠️ 3 worker nodes require kernel updates before next training run."),
                Flex(
                    Button("Ignore for 24h", variant="outline"),
                    Button("Apply Batch Update", variant="primary"),
                    gap="sm",
                ),
                justify="between",
                align="center",
                class_name="max-w-4xl mx-auto py-2",
            ),
            position="sticky",
            bottom="0",
        ),
        max_width="5xl",
        padding="lg",
    )

if __name__ == "__main__":
    app.run(port=8000)
```

---

## Recipe 12: Multi-Step Interactive Wizard

Drive onboarding, checkout, and pipeline wizards with state and conditional component trees.

```python
from pydataui import App, state
from pydataui.components import (
    Alert, Badge, Button, Card, Container, Flex, Grid, Heading, Input, Select, Text,
)

app = App(title="SaaS Onboarding Wizard", theme="violet")

s = state(
    step=0,
    full_name="",
    work_email="",
    company="",
    team_size="1-10",
    plan="Pro",
)

STEPS = ["Account", "Organization", "Billing", "Finish"]

@s.action
def next_step():
    s.step = min(s.step + 1, 3)

@s.action
def prev_step():
    s.step = max(s.step - 1, 0)

@s.action
def go_to(step: int):
    s.step = step

@s.action
def choose_plan(plan: str):
    s.plan = plan

def step_indicator():
    return Flex(
        *[
            Badge(f"{i + 1}. {label}", variant="primary" if i == s.step else "secondary")
            for i, label in enumerate(STEPS)
        ],
        gap="sm",
    )

@app.page("/")
def home():
    if s.step == 0:
        body = Card(
            title="Step 1: Account Information",
            subtitle="Create your admin login",
            children=[
                Input(label="Full Name", bind=s.full_name),
                Input(label="Work Email", type="email", bind=s.work_email),
                Button("Next: Organization →", on_click=next_step, variant="primary"),
            ],
        )
    elif s.step == 1:
        body = Card(
            title="Step 2: Organization Setup",
            children=[
                Input(label="Company Name", bind=s.company),
                Select(label="Team Size", options=["1-10", "11-50", "51-200", "200+"], bind=s.team_size),
                Flex(
                    Button("← Back", on_click=prev_step),
                    Button("Next: Billing →", on_click=next_step, variant="primary"),
                    justify="between",
                ),
            ],
        )
    elif s.step == 2:
        body = Card(
            title="Step 3: Select Plan",
            children=[
                Grid(
                    Card(
                        Heading("Pro — $49/mo", level=3),
                        Text("Up to 10 nodes • Shared cluster"),
                        Button("Choose Pro", on_click=lambda: choose_plan("Pro"), variant="outline"),
                    ),
                    Card(
                        Heading("Enterprise — $199/mo", level=3),
                        Text("Unlimited nodes • Dedicated VPC"),
                        Button("Choose Enterprise", on_click=lambda: choose_plan("Enterprise"), variant="primary"),
                    ),
                    columns=2,
                    gap="md",
                ),
                Flex(
                    Button("← Back", on_click=prev_step),
                    Button("Complete Setup 🚀", on_click=next_step, variant="primary"),
                    justify="between",
                ),
            ],
        )
    else:
        body = Card(
            title="You're all set!",
            children=[
                Alert(f"Workspace provisioned on the {s.plan} plan.", variant="success"),
                Button("Start over", on_click=lambda: go_to(0), variant="outline"),
            ],
        )

    return Container(step_indicator(), body, max_width="3xl", padding="lg")

if __name__ == "__main__":
    app.run(port=8000)
```

---

## Recipe 13: FinTech Executive Dashboard

Compose KPI cards, filters, and tabular ledgers declaratively.

```python
import pandas as pd
from pydataui import App
from pydataui.components import (
    Alert, Button, Card, Container, DataFrameTable, Flex, Grid, Heading, MetricCard,
)

app = App(title="ApexPay FinTech Analytics", theme="emerald")

ledger = pd.DataFrame({
    "Transaction ID": [f"tx-894{i}" for i in range(1, 6)],
    "Customer": ["Acme Corp", "BioHealth AI", "FinFlow Inc", "DataMesh Labs", "ScaleOps"],
    "Tier": ["Enterprise", "Pro", "Pro", "Enterprise", "Pro"],
    "Amount": ["$12,400", "$4,900", "$4,900", "$15,200", "$4,900"],
    "Status": ["Settled", "Settled", "Settled", "Processing", "Settled"],
})

@app.page("/")
def home():
    return Container(
        Heading("ApexPay Revenue Operations & Cohorts", level=1),
        Alert("Stripe Webhook Sync: Active • 99.99% Gateway Uptime", variant="success"),
        Grid(
            MetricCard(title="Annual Run Rate (ARR)", value="$1,840,500", change="+24.8%", trend="up"),
            MetricCard(title="Monthly Recurring (MRR)", value="$154,200", change="+18.2%", trend="up"),
            MetricCard(title="Active Accounts", value="2,840", change="+142 mo", trend="up"),
            MetricCard(title="Net Retention Rate", value="118.4%", change="TOP 5%", trend="up"),
            columns=4,
            gap="lg",
        ),
        Card(
            title="Revenue Ingestion Ledger",
            children=[
                Flex(
                    Heading("Transactions", level=3),
                    Button("Export CSV", variant="outline"),
                    justify="between",
                    align="center",
                ),
                DataFrameTable(ledger),
            ],
        ),
        max_width="7xl",
        padding="lg",
    )

if __name__ == "__main__":
    app.run(port=8000)
```

---

## Recipe 14: FastAPI Production Hardening & Swagger Filtering

Configure secure Swagger UI, attach CORS middleware, and include FastAPI routers on `app.fastapi`.

```python
from fastapi import APIRouter, BackgroundTasks
from starlette.middleware.cors import CORSMiddleware
from pydataui import App
from pydataui.components import Container, Heading, Text

app = App(
    title="Production Hardened App",
    theme="linear",
    swagger_ui_parameters={"filter": True, "syntaxHighlight.theme": "monokai"},
    docs_roles=["admin"],  # restrict /docs to users with the admin role
)

# 1. Attach standard Starlette / FastAPI middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["https://mycompany.com"],
    allow_credentials=True,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)

# 2. Attach an APIRouter with BackgroundTasks
router = APIRouter(prefix="/v1")

def audit_log_worker(event: str):
    print(f"[AUDIT WORKER] Logging event: {event}")

@router.post("/trigger-audit")
def trigger_audit(bg: BackgroundTasks):
    bg.add_task(audit_log_worker, "User initiated cluster security scan")
    return {"status": "enqueued", "queue": "background"}

app.fastapi.include_router(router)

# 3. Declarative operations page
@app.page("/")
def home():
    return Container(
        Heading("Hardened Operations Center", level=1),
        Text("All requests secured with CORS and authenticated Swagger UI."),
    )

if __name__ == "__main__":
    app.run(port=8000)
```
