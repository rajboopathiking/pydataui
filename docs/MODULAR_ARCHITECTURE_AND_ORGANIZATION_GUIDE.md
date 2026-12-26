# PyDataUI Modular Architecture & Clean Organization Guide

This guide establishes the architectural standards for building clean, maintainable, production-ready applications with **PyDataUI**. It explains how to separate state, actions, components, and pages so your codebase stays modular as it grows.

---

## 1. The Core Philosophy: Why Organization Matters

PyDataUI runs on a persistent, session-isolated reactive engine on top of FastAPI and Starlette. Pages are Python functions that return declarative component trees, state lives in typed containers, and user events call Python actions on the server or update `ClientState` islands in the browser.

To prevent codebases from becoming tightly coupled, keep a clean separation of concerns:

```text
my_app/
├── app.py                  # App instance, routes, and startup
├── state.py                # State schemas and reactive containers (single source of truth)
├── actions.py              # Business logic and event handlers
├── components/             # Reusable UI presentation elements
│   ├── __init__.py
│   ├── layout.py           # AppShell, Navbar, Sidebar wrappers
│   └── cards.py            # Domain-specific UI widgets
└── pages/                  # Page views assembled from components and state
    ├── __init__.py
    ├── dashboard.py
    ├── data_view.py
    └── settings.py
```

---

## 2. Mental Model

| Concept | PyDataUI Equivalent | How It Works |
| :--- | :--- | :--- |
| **State container** | `state(...)` in `state.py` or `class MyState(State)` | Holds session-isolated reactive variables with typed defaults. |
| **Actions / reducers** | `@s.action` or methods on a `State` class | Python functions that mutate state fields for the current session. |
| **Views** | Functions returning a component tree | Return declarative UI built from `Container`, `Row`, `Card`, and other components. |
| **DOM updates** | Server-rendered HTML fragments via HTMX | The server returns only the affected HTML fragment (or a `@app.fragment` panel), and the browser swaps it in place. |
| **Reactive inputs** | `Input(..., bind=s.field)` or `name="field"` | Two-way binding for state fields; plain `name` attributes serialize standard form posts. |
| **Routing** | `@app.page("/path")` in `app.py` | Decorator-based multi-page routing with CSRF protection and SEO metadata. |
| **Client-only state** | `class FilterUI(ClientState)` | Handles toggles, tabs, inputs, and computed values in the browser with zero round-trips. |

### Component mapping

| HTML / Layout Construct | PyDataUI Component |
| :--- | :--- |
| `<h1>`, `<h2>`, `<h3>` | `Heading("Title", level=1)` |
| Centered page container | `Container(...)` |
| Horizontal flex row | `Row(...)` or `HStack(...)` |
| Vertical flex column | `Col(...)` or `VStack(...)` |
| CSS grid | `Grid(..., columns=4)` |
| Anchor link | `Link("Label", href="/path")` |
| Button | `Button("Click", on_click=action)` |

---

## 3. The 4 Essential Golden Rules

### Rule 1: Name Inputs or Bind Them to State

An `<input>` element must have a `name="..."` attribute to be serialized in form posts, or it should be bound to a state field with `bind=`:

```python
from pydataui import App, state
from pydataui.components import Container, Form, Input

s = state(query="")

app = App(title="Search")

@app.page("/")
def home():
    return Container(
        Form(
            Input("Search", name="query", bind=s.query),
        )
    )
```

For standard form posts, the `name` attribute maps directly to the action parameters:

```python
@s.action
def handle_search(query: str = "", **kwargs):
    s.query = query
    # Execute search logic...
```

### Rule 2: StateVarRef vs Evaluated Primitive Values

When passing state into UI components, the engine receives an active reference to the state field:

```python
Heading(s.count, level=2)
```

`s.count` is a **`StateVarRef`** — an active reference resolved at render time and used for reactive bindings. When an action modifies `s.count`, the affected UI updates.

If you need the raw primitive value outside a render context (for Python arithmetic or logging), convert it explicitly:

```python
count_value = int(s.count)
label_value = str(s.label)
```

### Rule 3: Functional `state()` vs Class-Based `State`

PyDataUI supports two declarative state patterns:

1. **Functional state (`state(...)`) — concise for most apps**:

```python
# state.py
from pydataui import state

auth_state = state(username="", is_authenticated=False)

# actions.py
@auth_state.action
def login(username: str = ""):
    auth_state.username = username
    auth_state.is_authenticated = True
```

2. **Class-based state (`class MyState(State)`) — for complex reusable models**:

```python
from pydataui import State

class AnalyticsState(State):
    active_nodes: int = 12
    traffic_gb: float = 450.2

    def scale_cluster(self):
        self.active_nodes += 2
```

### Rule 4: Clean Layered Imports

Keep framework imports consistent and resilient so modules work both as package imports and standalone scripts:

```python
# pages/dashboard.py
from pydataui.components import Button, Card, Container, Heading
try:
    from ..state import dashboard_state
    from ..actions import scale_up_workers
    from ..components import AppShell
except ImportError:
    from state import dashboard_state
    from actions import scale_up_workers
    from components import AppShell
```

---

## 4. Complete Architecture Blueprint (File-by-File)

### Step 1: `state.py` (Centralized Data Models)

```python
# state.py
from pydataui import state

dashboard_state = state(
    active_workers=24,
    throughput_k=148.5,
    system_status="HEALTHY",
)
```

### Step 2: `actions.py` (Decoupled Business Logic)

```python
# actions.py
try:
    from .state import dashboard_state
except ImportError:
    from state import dashboard_state

@dashboard_state.action
def scale_up_workers():
    dashboard_state.active_workers += 4
    dashboard_state.throughput_k = round(dashboard_state.throughput_k * 1.15, 1)
```

### Step 3: `components/layout.py` (Reusable Visual Shell)

```python
# components/layout.py
from pydataui.components import Container, Heading, Link
from pydataui.components.layout import Col, Row

def AppShell(title: str, content, current_path: str = "/"):
    top_bar = Row(
        Heading("Enterprise Portal", level=3, class_name="font-bold text-lg"),
        Row(
            Link("Dashboard", href="/", class_name="px-3 py-1 hover:underline"),
            Link("Settings", href="/settings", class_name="px-3 py-1 hover:underline"),
            class_name="space-x-4",
        ),
        class_name="justify-between items-center pb-4 border-b border-border mb-6",
    )
    return Container(Col(top_bar, content), class_name="max-w-6xl py-6")
```

### Step 4: `pages/dashboard.py` (Declarative View)

```python
# pages/dashboard.py
from pydataui.components import Button, Card, Heading
from pydataui.components.layout import Col
try:
    from ..state import dashboard_state
    from ..actions import scale_up_workers
    from ..components import AppShell
except ImportError:
    from state import dashboard_state
    from actions import scale_up_workers
    from components import AppShell

def DashboardPage():
    body = Card(
        Col(
            Heading(f"Active Nodes: {dashboard_state.active_workers}", level=2),
            Button("Add Node", on_click=scale_up_workers, variant="primary"),
        ),
        class_name="p-6",
    )
    return AppShell(title="Operations Dashboard", content=body, current_path="/")
```

### Step 5: `app.py` (Routing & Application Bootstrap)

```python
# app.py
from pydataui import App
try:
    from .pages import DashboardPage
except ImportError:
    from pages import DashboardPage

app = App(title="Enterprise Ops Hub", theme="slate")

@app.page("/", title="Dashboard")
def route_dashboard():
    return DashboardPage()

if __name__ == "__main__":
    app.run(reload=True)
```

---

## 5. Component Catalog

Import components from `pydataui.components` (and layout helpers `Row`/`Col` from `pydataui.components.layout` when needed).

### Layout & Containers
- `Container(*children, max_width="lg", padding="md")`: Centered responsive container.
- `Row(*children, gap="4", align="start"|"center"|"end", class_name=...)`: Horizontal flex container.
- `Col(*children, gap="4", align="stretch"|"start"|"center", class_name=...)`: Vertical flex container.
- `Grid(*children, columns=4, gap="md", class_name=...)`: Responsive CSS grid.
- `Card(*children, title=..., subtitle=...)`: Elevated container with border, padding, and subtle shadow.
- `Divider()`: Subtle horizontal rule.

### Forms & Input
- `Button(text, on_click=None, variant="primary"|"outline"|"secondary", size="sm"|"md"|"lg")`
- `Input(label="Name", name="fieldName", bind=None, type="text"|"number"|"password")`
- `TextArea(label="Bio", name="bio", rows=4, bind=None)`
- `Select(label="Region", options=["All", "EMEA", "APAC"], bind=None)`
- `Slider(min=0, max=100, step=1, bind=None)`
- `Checkbox(label="Accept terms", bind=None)`
- `Switch(label="Enable notifications")`
- `Form(*children, schema=Model, on_submit=action_function)`: Validates and serializes named inputs; add `**{"data-pdu-draft-scope": "profile"}` to persist drafts in session storage.

### Data Display
- `DataTable(data=records, sortable=True, searchable=True, paginated=True, page_size=10)`: Tabular data grid with automatic schema sniffing.
- `DataFrameTable(data=df, ...)`: DataFrame-focused table wrapper.
- `Badge(text, variant="primary"|"secondary"|"outline")`: Status and tag indicators.
- `MetricCard(title="Revenue", value="$1.2M", delta="+12%")`: KPI metric card.
- `Avatar(src=None, name="JD")`: User avatar with fallback initials.
- `Tooltip(Button("Hover me"), text="Help info")`: Hover tooltip.

### Typography
- `Heading(text, level=1|2|3|4|5|6)`: Semantic heading (`h1` through `h6`).
- `Text(text, class_name="...")`: Inline text span with typography tokens.
- `Paragraph(text)`: Body copy paragraph.
- `Link(label, href="/path", external=False)`: Navigational anchor.
- `Code(snippet, language="python")`: Styled code block.
- `Markdown(content="## Title")`: Server-rendered Markdown.

### Feedback & Overlays
- `Alert("Backup complete", title="Notice", variant="info"|"warning"|"success"|"danger")`
- `Progress(value=75, max=100)`: Animated progress bar.
- `Spinner(size="sm"|"md"|"lg")`: Loading spinner.
- `Modal(title="Confirm", Text("Are you sure?"), trigger=Button("Open"))`: Accessible dialog overlay.

### Advanced & AI
- `Chat(messages=s.messages, on_send=handle_chat, suggestions=[...])`: Turn-key conversational AI chat interface.
- `ThinkingBlock(summary=..., steps=[...])`: Collapsible reasoning/trace display.
- `PromptChips(["Summarize data", "Flag anomalies"])`: Clickable AI suggestion pills.
- `CodeEditor(code=s.code, language="sql", on_change=...)`: Interactive code editor.
- `ThemePicker()`: Live client-side palette switcher.

---

## 6. Testing & Quality Assurance

PyDataUI apps expose `app.asgi_app`, so you can test them with Starlette/FastAPI's `TestClient`:

```python
# test_app.py
import html
import re
from fastapi.testclient import TestClient
from app import app
from state import dashboard_state

def test_dashboard_flow():
    client = TestClient(app.asgi_app)

    # 1. Verify GET renders 200 OK
    res = client.get("/")
    assert res.status_code == 200
    assert "Active Nodes" in res.text

    # 2. Find the action endpoint from rendered HTMX attributes and trigger it
    action_url = html.unescape(re.search(r'hx-post=[\'"]([^\'"]+)[\'"]', res.text).group(1))
    post_res = client.post(action_url, headers={"HX-Request": "true"})
    assert post_res.status_code == 200
```

For full test patterns, including CSRF headers and mounted apps, see [FastAPI + PyDataUI Integration Guide](FASTAPI_INTEGRATION_GUIDE.md#9-copy-paste-testing-guide-testclient-httpx).
