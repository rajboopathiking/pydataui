# Enterprise Operations Hub - PyDataUI Modular Reference Architecture

This reference application demonstrates how to structure a production-grade, multi-page **PyDataUI** application with a clean separation of concerns.

It shows how state mutation, form serialization, reusable components, and page routing fit together in a declarative codebase.

---

## Architecture & Project Structure

A clean PyDataUI application isolates **State**, **Logic**, **Components**, and **Pages**:

```text
examples/modular_enterprise_app/
├── app.py                  # Main entrypoint: initializes App and registers page routes
├── state.py                # Reactive state definitions (Single Source of Truth)
├── actions.py              # Business logic & event handlers (@s.action)
├── components/             # Reusable UI presentation components
│   ├── __init__.py         # Component exports
│   ├── layout.py           # AppShell, AppHeader, NavItem (shared visual chrome)
│   └── kpi_card.py         # Reusable analytical metric card with trend indicators
├── pages/                  # Page route definitions (View layer)
│   ├── __init__.py         # Page exports
│   ├── dashboard.py        # Analytics dashboard with live KPI grid & controls
│   ├── data_hub.py         # Tabular data management with DataTable & filters
│   ├── copilot.py          # AI Copilot chat interface
│   └── settings.py         # Configuration form with input controls
├── test_modular_app.py     # End-to-end integration test suite
└── README.md               # Architecture and developer guide
```

---

## Architecture at a Glance

| Dimension | PyDataUI Modular Pattern |
| :--- | :--- |
| **State Management** | `state(...)` in `state.py` (single source of truth) |
| **Mutations / Logic** | `@s.action` handlers in `actions.py` |
| **Component Model** | Composable declarative components (`Container`, `Card`, `Row`, `Col`, `DataTable`, ...) |
| **Re-rendering** | Hyper-granular HTMX fragment swaps |
| **Form Serialization** | Standard HTML forms with `name="..."` fields and `Form(..., on_submit=...)` |
| **Multi-page Routing** | Explicit `@app.page("/path")` decorators |

---

## The Golden Rules of PyDataUI Architecture

### 1. The Mandatory `name="..."` Rule for Forms

An `<input>` element must have a `name="..."` attribute to be serialized in HTTP POST payloads:

```python
from pydataui.components import Input

# ❌ INCORRECT (Lacks a name attribute, so the browser sends an empty payload)
Input(placeholder="Enter email", bind=s.email)

# ✅ CORRECT (name="email" ensures data is sent to the action)
Input(placeholder="Enter email", name="email", value=s.email)
```

When wrapped in `Form(..., on_submit=save_settings)`, PyDataUI maps the submitted form fields as keyword arguments to your action function:

```python
# actions.py
@settings_state.action
def save_settings(email: str = "", **kwargs):
    settings_state.email = email
```

### 2. StateVarRef vs Evaluated Values

When you pass a state variable into a component layout:

```python
from pydataui.components import Heading

Heading(s.count, level=2)
```

`s.count` is a **`StateVarRef`** (a reactive reference). When an action updates `s.count`, PyDataUI identifies which DOM elements depend on `s.count` and updates only those elements over HTMX without reloading the page.

If you need the primitive Python value for math outside a render context, convert it explicitly with `int(s.count)` or `str(s.name)`.

### 3. Decouple Layout (`pages/`) from Logic (`actions.py`)

Never put raw business logic or database calls inside page render functions. Pages describe **what the UI looks like**:

```python
# pages/dashboard.py
from pydataui.components import Button

Button("Scale Up", on_click=scale_up_workers, variant="primary")
```

All logic belongs in `actions.py`:

```python
# actions.py
@dashboard_state.action
def scale_up_workers():
    dashboard_state.active_workers += 4
    dashboard_state.throughput_k = round(dashboard_state.throughput_k * 1.15, 1)
```

### 4. Layered Imports

Keep imports explicit and consistent so modules work as both package imports and standalone scripts:

```python
# pages/dashboard.py
from pydataui.components import Button, Card, Container, Heading
from pydataui.components.layout import Row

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

## Running the Application

### 1. Web Mode (Reactive Web Server)

```bash
python examples/modular_enterprise_app/app.py
```

Open [http://127.0.0.1:8000](http://127.0.0.1:8000) in your browser.

### 2. Terminal UI Mode (Interactive Terminal Dashboard)

```bash
python examples/modular_enterprise_app/app.py --tui
```

Runs the same application in your terminal with keyboard navigation.

### 3. Running Automated Tests

```bash
python examples/modular_enterprise_app/test_modular_app.py
```

Validates:
- GET `/` (Dashboard KPI grid)
- GET `/data` (Data Hub table)
- GET `/copilot` (AI Chat)
- GET `/settings` (Settings form)
- Live HTMX action event triggering and state mutation
