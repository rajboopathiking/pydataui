# 🌐 Community Components & JSX Guide: Build, Publish & Contribute

PyDataUI enables Python developers to build, publish, and share reusable UI components just like the **React, Angular, and Shadcn** communities—powered by **`from_jsx()`** with **zero Node.js, zero npm, and zero build toolchains**.

---

## 1. The Vision: Growing a Thriving Component Ecosystem

React and modern frontend frameworks exploded in adoption because developers could install, copy, and share thousands of open-source UI blocks from npm.

Today, the largest component registries in the world (**Shadcn UI**, **Tailwind UI**, **v0.dev**, **Magic UI**) author components in **JSX / Tailwind format**.

With **`from_jsx()`** (imported as `from pydataui import from_jsx`), PyDataUI bridges this ecosystem directly into Python:
- Copy any JSX snippet directly from Shadcn or v0.
- Transpile it on the server into a native declarative component factory.
- Bind `{props}` to Python arguments and reactive state, and wire interactions with declarative PyDataUI components backed by Python server actions.
- Package and publish your components to PyPI or GitHub for other developers to use.

```
┌────────────────────────────────────────────────────────────────────────┐
│                        HOW from_jsx() WORKS                            │
├────────────────────────────────────────────────────────────────────────┤
│ 1. Raw React / Shadcn JSX Snippet (from v0.dev, Shadcn UI, or GitHub)  │
│    <Card className="p-6 bg-card">                                      │
│      <Badge variant="outline">{status}</Badge>                         │
│      <h3 className="text-xl font-bold">{title}</h3>                    │
│      <button>Deploy Pod</button>                                       │
│    </Card>                                                             │
├────────────────────────────────────────────────────────────────────────┤
│                                  │ (Pure Python JSX Parser & Component Factory)
│                                  ▼                                     │
│ 2. Native PyDataUI Component Tree (PyDataUI Components + HTMX)         │
│    • className automatically mapped to Tailwind utility class          │
│    • Dynamic {props} bound to Python arguments or reactive state       │
│    • Interactive events wired with PyDataUI components and @s.action   │
│    • Zero Node.js / Zero npm compile process                           │
└────────────────────────────────────────────────────────────────────────┘
```

---

## 2. Authoring a Component with `from_jsx()`

Import `from_jsx` from `pydataui` and compose the resulting factory inside a declarative `@app.page` tree:

```python
from pydataui import App, from_jsx
from pydataui.components import Container, Grid

# 1. Create a component factory from raw JSX
JsxMetricCard = from_jsx("""
<div className="relative overflow-hidden rounded-xl border border-border bg-card p-6 shadow-sm hover:shadow-md transition">
    <div className="flex items-center justify-between">
        <span className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">{title}</span>
        <span className="rounded-full bg-emerald-500/10 px-2.5 py-0.5 text-xs font-medium text-emerald-500 border border-emerald-500/20">
            {badge}
        </span>
    </div>
    <div className="mt-3 flex items-baseline gap-2">
        <span className="text-3xl font-extrabold tracking-tight text-card-foreground">{value}</span>
        <span className="text-xs font-semibold text-emerald-500">{delta}</span>
    </div>
    <p className="mt-2 text-xs text-muted-foreground">{caption}</p>
</div>
""")

# 2. Compose it declaratively inside a page
app = App(title="GPU Cluster Telemetry", theme="dark")

@app.page("/")
def home():
    return Container(
        Grid(
            JsxMetricCard(title="Active GPU Nodes", value="16 / 16", delta="+2 nodes", badge="Healthy", caption="SXM5 H100 Cluster"),
            JsxMetricCard(title="P99 Inference Latency", value="12.4ms", delta="-1.8ms", badge="Optimal", caption="Measured over 50k reqs"),
            JsxMetricCard(title="Token Throughput", value="8.4k t/s", delta="+14.2%", badge="Streaming", caption="Real-time telemetry"),
            columns=3,
            gap="md",
        ),
        class_name="max-w-6xl py-8",
    )

if __name__ == "__main__":
    app.run(port=8000)
```

---

## 3. Interactive Callbacks: Binding JSX Components to Python Actions

`from_jsx` renders JSX markup with Python props. Pass reactive state values into the JSX slots, and wire interactions with declarative PyDataUI components and `@s.action` handlers:

```python
from pydataui import App, from_jsx, state
from pydataui.components import Button, Container

s = state(counter=0)

@s.action
def increment():
    s.counter += 1

# JSX readout bound to reactive state
CounterReadout = from_jsx("""
<div className="flex items-center gap-4 p-4 border rounded-lg bg-card">
    <span className="text-lg font-bold">Count: {count}</span>
</div>
""")

app = App(title="JSX Counter")

@app.page("/")
def home():
    return Container(
        CounterReadout(count=s.counter),
        Button("Increment +1", on_click=increment),
    )

if __name__ == "__main__":
    app.run(port=8000)
```

---

## 4. How to Build & Publish Your Own Component Library

You can build a standalone component library in your own GitHub repository and publish it to PyPI so any PyDataUI user can install it.

### Step 1: Package Structure
```text
pydataui_awesome_cards/
├── pyproject.toml
├── README.md
└── pydataui_awesome_cards/
    ├── __init__.py
    └── components.py
```

### Step 2: Implement Your Components (`components.py`)
```python
from pydataui import from_jsx

SpotlightCard = from_jsx("""
<div className="group relative rounded-2xl border border-border bg-card p-6 shadow-sm hover:border-primary/50 transition duration-300">
  <div className="flex items-center justify-between">
    <h3 className="text-lg font-semibold text-card-foreground">{title}</h3>
    <span className="text-xs text-muted-foreground">{category}</span>
  </div>
  <p className="mt-2 text-sm text-muted-foreground">{description}</p>
</div>
""")

AgentThoughtBox = from_jsx("""
<div className="rounded-lg border border-purple-500/20 bg-purple-500/5 p-4 font-mono text-xs">
  <div className="flex items-center gap-2 text-purple-400 font-semibold mb-2">
    <span>🧠 Agent Reasoning</span>
    <span className="animate-pulse">●</span>
  </div>
  <p className="text-foreground/90">{thought}</p>
</div>
""")
```

### Step 3: Export in `__init__.py`
```python
from .components import SpotlightCard, AgentThoughtBox

__all__ = ["SpotlightCard", "AgentThoughtBox"]
```

### Step 4: Publish to PyPI
```bash
python -m build
twine upload dist/*
```

Now any developer in the world can install and use your components:
```bash
pip install pydataui pydataui_awesome_cards
```
```python
from pydataui import App
from pydataui.components import Container
from pydataui_awesome_cards import SpotlightCard

app = App(title="Agent Ops")

@app.page("/")
def home():
    return Container(
        SpotlightCard(
            title="Autonomous Agent",
            category="AI Ops",
            description="Running inference pipeline",
        ),
        class_name="max-w-3xl py-8",
    )
```

---

## 5. Featured Community Components & Showcase

### 1. Modern Collapsible Sidebar (Hide & Expand) — `examples/community_modern_sidebar.py`
Contributed by `@rajboopathiking` using `from_jsx()`:
- **Smooth 300ms Hide & Expand Drawer:** Collapses to give 100% full-width canvas to wide DataTables, Plotly charts, or AI chat.
- **Floating Expand Button & `Cmd+B` / `Ctrl+B` Shortcut:** Re-expand cleanly at any time.
- **Theme-Aware:** Automatically adapts to all 20+ PyDataUI themes (`bg-card`, `border-border`, `text-foreground`).

Run locally:
```bash
python examples/community_modern_sidebar.py
```

---

## 6. Submit Your Components to the Official Showcase

Have you published a PyDataUI component package or template repository on GitHub?

1. Open an issue or Pull Request on [github.com/rajboopathiking/pydataui](https://github.com/rajboopathiking/pydataui).
2. Add your repository and package link to the **Community Components Registry**.
3. We will feature your component in the official PyDataUI Component Showcase!
