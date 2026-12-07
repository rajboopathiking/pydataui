# UI Customization Guide: Tailwind CSS, shadcn/ui & HTML

PyDataUI gives you complete design freedom. Whether you prefer utility-first styling with **Tailwind CSS**, pre-built **shadcn/ui** components, semantic **HTML tags in pure Python**, or direct **raw HTML/SVG templates**, you can build any interface without feeling boxed into rigid defaults.

!!! tip "Developer references"
    For the full component and attribute contract, see the [Component Encyclopedia](COMPONENTS_REFERENCE.md). For framework tokens, class names, dark mode, and cascade rules, see the [CSS Reference](CSS_REFERENCE.md).

---

## 1. Quick Overview

| Customization Layer | How to Use | Example |
|---|---|---|
| **Tailwind CSS** | Pass `class_name="..."` to any component | `Box(class_name="p-6 bg-slate-900 rounded-2xl shadow-xl hover:scale-105 transition-all")` |
| **shadcn/ui Components** | Import `ShadCard`, `ShadButton`, `ShadDialog`, etc. | `ShadButton("Save", variant="default", size="lg")` |
| **Theme Palettes** | Set `palette="..."` on `App()` | `App(theme="dark", palette="violet")` |
| **Semantic HTML in Python** | Import from `pydataui.html` | `from pydataui.html import Section, Header, Nav, Svg, Path, H1, P` |
| **Raw HTML & SVG** | Use `Html("""<svg>...</svg>""")` | `Html('<div class="badge">Live</div>')` |
| **Custom Tailwind Config** | Pass `tailwind_config={...}` to `App()` | `App(tailwind_config={"theme": {"extend": {"colors": {"brand": "#ff5722"}}}}) ` |
| **External Styles & Scripts** | Pass `stylesheets` and `scripts` to `App()` | `App(stylesheets=["https://fonts.googleapis.com/..."])` |

---

## 2. Tailwind CSS Styling

Tailwind CSS Play CDN is loaded by default. **Every component** accepts the `class_name` parameter.

### Responsive Breakpoints & Flex/Grid
```python
from pydataui import Component, Text
from pydataui.html import Div

grid_layout = Div(
    Div(Text("Sidebar"), class_name="w-full md:w-64 bg-slate-100 p-4 rounded-xl"),
    Div(Text("Main Content"), class_name="flex-1 bg-white p-6 rounded-xl shadow-sm"),
    class_name="flex flex-col md:flex-row gap-6 p-6 max-w-7xl mx-auto"
)
```

### Pythonic Spatial Layout Shorthands (`Row`, `Col`, `Grid`, `Spacer`)

In PyDataUI v1.2.0+, you can avoid manual Tailwind flex/grid classes by using high-level spatial primitives:

```python
from pydataui import Row, Col, Grid, Spacer, Card, Text

# Intuitive row layout with column spans:
layout = Row(
    Col(Card(Text("Sidebar")), span=3),                # 3/12 columns
    Col(Card(Text("Main Feed")), width="1/2"),         # 50% width
    Spacer(),                                          # Auto-flex expanding spacer
    Col(Card(Text("Details")), width="full"),          # Full width on wrap
    gap="6",
    align="start"
)
```


### Arbitrary Tailwind Values
You can use Tailwind arbitrary value syntax (`[...]`):
```python
Div(
    class_name="h-[450px] w-[95%] bg-[#0a0f1d] border border-cyan-500/30 rounded-[1.5rem] backdrop-blur-md shadow-[0_20px_50px_rgba(8,_112,_184,_0.2)]"
)
```

### Interactive Hover & Transition States
```python
from pydataui.components.shadcn import ShadButton

btn = ShadButton(
    "Explore Models",
    class_name="bg-gradient-to-r from-violet-600 to-indigo-600 hover:from-violet-700 hover:to-indigo-700 text-white font-semibold px-6 py-3 rounded-xl shadow-lg hover:shadow-violet-500/25 active:scale-95 transition-all duration-200"
)
```

---

## 3. shadcn/ui Theme Palettes & Components

PyDataUI comes with built-in support for shadcn/ui color palettes and design tokens.

### Selecting a Theme Palette
Choose a palette when initializing your `App`:
```python
from pydataui import App

app = App(
    title="Data Studio",
    theme="dark",      # Options: 'light', 'dark', 'auto' (detects system dark mode)
    palette="violet"   # Options: 'zinc', 'slate', 'blue', 'violet', 'green', 'rose', 'orange'
)
```

Each palette automatically configures CSS variables for `:root` and `.dark`:
- `--primary` & `--primary-foreground`
- `--secondary` & `--secondary-foreground`
- `--card` & `--card-foreground`
- `--muted` & `--muted-foreground`
- `--accent` & `--accent-foreground`
- `--destructive` & `--destructive-foreground`
- `--border`, `--input`, `--ring`, `--radius`

### Built-In shadcn/ui Components

All shadcn components can be imported directly from `pydataui.shadcn`, `pydataui.components.shadcn`, or `pydataui.components`:

```python
from pydataui.shadcn import (
    ShadButton,
    ShadCard, ShadCardHeader, ShadCardTitle, ShadCardDescription, ShadCardContent, ShadCardFooter,
    ShadInput, ShadBadge, ShadDialog, ShadSheet, ShadTabs, ShadSwitch
)
```

#### Buttons
```python
from pydataui.shadcn import ShadButton

ShadButton("Primary Button", variant="default")
ShadButton("Destructive Action", variant="destructive")
ShadButton("Outline Option", variant="outline")
ShadButton("Secondary", variant="secondary")
ShadButton("Ghost", variant="ghost")
ShadButton("Link Style", variant="link")
```
Supported sizes: `size="default"`, `size="sm"`, `size="lg"`, `size="icon"`.

<div style="margin: 1rem 0 2rem 0; padding: 1.5rem; background: #09090b; border: 1px solid #27272a; border-radius: 0.75rem;">
  <div style="font-size: 0.7rem; text-transform: uppercase; letter-spacing: 0.05em; color: #71717a; margin-bottom: 1rem; font-weight: 700;">Rendered UI Preview</div>
  <div style="display: flex; flex-wrap: wrap; gap: 0.75rem; align-items: center;">
    <button type="button" style="background: #fafafa; color: #09090b; font-weight: 500; font-size: 0.875rem; padding: 0.5rem 1rem; border-radius: 0.375rem; border: none; cursor: pointer; box-shadow: 0 1px 2px rgba(0,0,0,0.05);">Primary Button</button>
    <button type="button" style="background: #ef4444; color: #fafafa; font-weight: 500; font-size: 0.875rem; padding: 0.5rem 1rem; border-radius: 0.375rem; border: none; cursor: pointer;">Destructive Action</button>
    <button type="button" style="background: transparent; color: #fafafa; font-weight: 500; font-size: 0.875rem; padding: 0.5rem 1rem; border-radius: 0.375rem; border: 1px solid #27272a; cursor: pointer;">Outline Option</button>
    <button type="button" style="background: #27272a; color: #fafafa; font-weight: 500; font-size: 0.875rem; padding: 0.5rem 1rem; border-radius: 0.375rem; border: none; cursor: pointer;">Secondary</button>
    <button type="button" style="background: transparent; color: #a1a1aa; font-weight: 500; font-size: 0.875rem; padding: 0.5rem 1rem; border-radius: 0.375rem; border: none; cursor: pointer;">Ghost</button>
    <button type="button" style="background: transparent; color: #fafafa; font-weight: 500; font-size: 0.875rem; padding: 0.5rem 0.5rem; border-radius: 0.375rem; border: none; text-decoration: underline; cursor: pointer;">Link Style</button>
  </div>
</div>

#### Cards
```python
from pydataui.shadcn import (
    ShadCard, ShadCardHeader, ShadCardTitle, ShadCardDescription,
    ShadCardContent, ShadCardFooter, ShadButton
)

card = ShadCard(
    ShadCardHeader(
        ShadCardTitle("Model Deployment"),
        ShadCardDescription("Manage endpoint scaling and compute clusters.")
    ),
    ShadCardContent(
        Text("Current status: Healthy across 3 replicas.")
    ),
    ShadCardFooter(
        ShadButton("Scale Up", variant="default")
    ),
    class_name="max-w-md shadow-md"
)
```

<div style="margin: 1rem 0 2rem 0; padding: 1.5rem; background: #09090b; border: 1px solid #27272a; border-radius: 0.75rem;">
  <div style="font-size: 0.7rem; text-transform: uppercase; letter-spacing: 0.05em; color: #71717a; margin-bottom: 1rem; font-weight: 700;">Rendered UI Preview</div>
  <div style="max-width: 24rem; background: #18181b; border: 1px solid #27272a; border-radius: 0.5rem; padding: 1.5rem; box-shadow: 0 4px 6px -1px rgba(0,0,0,0.1);">
    <div style="display: flex; justify-content: space-between; align-items: flex-start; margin-bottom: 0.75rem;">
      <div>
        <h4 style="margin: 0; font-size: 1.125rem; font-weight: 600; color: #fafafa; letter-spacing: -0.025em;">Model Deployment</h4>
        <p style="margin: 0.25rem 0 0 0; font-size: 0.875rem; color: #a1a1aa;">Manage endpoint scaling and compute clusters.</p>
      </div>
      <span style="display: inline-flex; align-items: center; padding: 0.125rem 0.5rem; font-size: 0.75rem; font-weight: 600; border-radius: 9999px; background: rgba(34, 197, 94, 0.15); color: #4ade80; border: 1px solid rgba(34, 197, 94, 0.3);">v1.1.1</span>
    </div>
    <div style="padding: 1rem 0; color: #e4e4e7; font-size: 0.875rem; border-top: 1px solid #27272a; border-bottom: 1px solid #27272a; margin: 0.75rem 0;">
      Current status: <strong style="color: #4ade80;">Healthy</strong> across 3 replicas (sub-15ms latency).
    </div>
    <div style="display: flex; justify-content: flex-end; gap: 0.5rem; margin-top: 1rem;">
      <button type="button" style="background: transparent; color: #fafafa; border: 1px solid #27272a; padding: 0.375rem 0.75rem; font-size: 0.875rem; border-radius: 0.375rem; cursor: pointer;">Settings</button>
      <button type="button" style="background: #fafafa; color: #09090b; border: none; padding: 0.375rem 0.75rem; font-size: 0.875rem; font-weight: 500; border-radius: 0.375rem; cursor: pointer;">Scale Up</button>
    </div>
  </div>
</div>

#### Modals & Drawers (Dialog & Sheet)
Driven by pure Python state without writing JavaScript:
```python
from pydataui import State
from pydataui.components.shadcn import ShadDialog, ShadSheet, ShadButton

class ModalState(State):
    is_open: bool = False
    
    def open_modal(self):
        self.is_open = True
        
    def close_modal(self):
        self.is_open = False

dialog = ShadDialog(
    Text("Do you want to delete this dataset? This action cannot be undone."),
    title="Confirm Action",
    description="Permanent deletion warning",
    open=ModalState.is_open,
    on_close=ModalState.close_modal
)
```

#### Inputs, Selects, Switches, & Forms
```python
from pydataui.shadcn import (
    ShadInput, ShadTextarea, ShadSelect, ShadCheckbox, ShadSwitch, ShadBadge
)

ShadInput(bind=FormState.search_query, placeholder="Search tables...")
ShadSelect(options=["PostgreSQL", "BigQuery", "Snowflake"], bind=FormState.db_type)
ShadSwitch(checked=FormState.enable_cache, label="Enable Query Cache")
ShadBadge("Production", variant="default")
```

<div style="margin: 1rem 0 2rem 0; padding: 1.5rem; background: #09090b; border: 1px solid #27272a; border-radius: 0.75rem;">
  <div style="font-size: 0.7rem; text-transform: uppercase; letter-spacing: 0.05em; color: #71717a; margin-bottom: 1rem; font-weight: 700;">Rendered UI Preview</div>
  <div style="max-width: 24rem; display: flex; flex-direction: column; gap: 1rem;">
    <div>
      <label style="display: block; font-size: 0.875rem; font-weight: 500; color: #fafafa; margin-bottom: 0.35rem;">Search Query</label>
      <input type="text" placeholder="Search tables..." value="warehouse_analytics_prod" readonly style="width: 100%; box-sizing: border-box; background: #09090b; border: 1px solid #27272a; color: #fafafa; padding: 0.5rem 0.75rem; font-size: 0.875rem; border-radius: 0.375rem; outline: none;">
    </div>
    <div style="display: flex; items-center; justify-content: space-between;">
      <span style="font-size: 0.875rem; color: #fafafa;">Target Database</span>
      <select style="background: #18181b; border: 1px solid #27272a; color: #fafafa; padding: 0.375rem 0.75rem; font-size: 0.875rem; border-radius: 0.375rem; outline: none;">
        <option>PostgreSQL</option>
        <option>BigQuery</option>
        <option>Snowflake</option>
      </select>
    </div>
    <div style="display: flex; align-items: center; justify-content: space-between;">
      <span style="font-size: 0.875rem; color: #fafafa;">Enable Query Cache</span>
      <div style="width: 2.75rem; height: 1.5rem; background: #fafafa; border-radius: 9999px; position: relative; cursor: pointer;">
        <div style="width: 1.25rem; height: 1.25rem; background: #09090b; border-radius: 9999px; position: absolute; right: 0.125rem; top: 0.125rem;"></div>
      </div>
    </div>
    <div style="display: flex; align-items: center; gap: 0.5rem; margin-top: 0.25rem;">
      <span style="font-size: 0.875rem; color: #a1a1aa;">Environment:</span>
      <span style="display: inline-flex; align-items: center; padding: 0.125rem 0.6rem; font-size: 0.75rem; font-weight: 600; border-radius: 9999px; background: #fafafa; color: #09090b;">Production</span>
      <span style="display: inline-flex; align-items: center; padding: 0.125rem 0.6rem; font-size: 0.75rem; font-weight: 600; border-radius: 9999px; background: rgba(34, 197, 94, 0.15); color: #4ade80; border: 1px solid rgba(34, 197, 94, 0.3);">99.9% SLI</span>
    </div>
  </div>
</div>

#### Modern Collapsible Sidebar & Dashboard Layout
Build production AI and data portals with zero frontend plumbing. The sidebar supports icon-only collapsed state, mobile drawer auto-folding, group badges, and user snippets:

```python
from pydataui.shadcn import DashboardLayout, Sidebar, NavGroup, NavItem, Header, MetricCard

@app.page("/")
def home():
    return DashboardLayout(
        sidebar=Sidebar(
            brand={"name": "PyDataUI Platform", "logo": "cpu", "plan": "Enterprise"},
            groups=[
                NavGroup("Platform", [
                    NavItem("Model Registry", icon="box", href="/", active=True, badge="14"),
                    NavItem("Prompt Studio", icon="sparkles", href="/prompts"),
                    NavItem("Evaluation", icon="activity", href="/eval"),
                ]),
                NavGroup("Operations", [
                    NavItem("Telemetry", icon="activity", href="/telemetry"),
                    NavItem("Audit Logs", icon="shield-check", href="/audit"),
                ]),
            ],
            footer={"name": "PyDataUI Admin", "email": "admin@pydataui.org", "avatar": "UI"},
            collapsible="icon"
        ),
        header=Header(
            breadcrumbs=["Home", "Models", "Mistral-7B"],
            search=True,
            actions=[ShadButton("Deploy Model", variant="default")]
        ),
        content=[
            MetricCard(title="Inference Latency", value="14.2 ms", delta="-3.1 ms", delta_type="decrease")
        ]
    )
```

<div style="margin: 1rem 0 2rem 0; padding: 1.5rem; background: #09090b; border: 1px solid #27272a; border-radius: 0.75rem; overflow: hidden;">
  <div style="font-size: 0.7rem; text-transform: uppercase; letter-spacing: 0.05em; color: #71717a; margin-bottom: 1rem; font-weight: 700;">Rendered UI Preview (Collapsible Sidebar & Shell)</div>
  <div style="display: flex; height: 18rem; border: 1px solid #27272a; border-radius: 0.5rem; background: #121215; overflow: hidden;">
    <!-- Sidebar -->
    <div style="width: 14rem; background: #18181b; border-right: 1px solid #27272a; display: flex; flex-direction: column;">
      <div style="height: 3rem; display: flex; align-items: center; gap: 0.5rem; padding: 0 1rem; border-bottom: 1px solid #27272a;">
        <div style="width: 1.5rem; height: 1.5rem; border-radius: 0.375rem; background: rgba(99, 102, 241, 0.2); color: #818cf8; display: flex; align-items: center; justify-content: center; font-size: 0.75rem; font-weight: bold;">⚡</div>
        <span style="font-size: 0.875rem; font-weight: 600; color: #fafafa;">PyDataUI Platform</span>
        <span style="margin-left: auto; font-size: 0.625rem; font-weight: 700; background: rgba(99, 102, 241, 0.15); color: #818cf8; padding: 0.125rem 0.375rem; border-radius: 0.25rem;">ENT</span>
      </div>
      <div style="padding: 0.75rem; display: flex; flex-direction: column; gap: 0.25rem; flex: 1;">
        <span style="font-size: 0.65rem; font-weight: 700; color: #71717a; text-transform: uppercase; padding: 0.25rem 0.5rem;">Platform</span>
        <div style="display: flex; align-items: center; gap: 0.5rem; padding: 0.375rem 0.5rem; background: #27272a; color: #fafafa; border-radius: 0.375rem; font-size: 0.8125rem; font-weight: 500;">
          <span>📦</span><span>Model Registry</span><span style="margin-left: auto; font-size: 0.625rem; background: #3f3f46; padding: 0.125rem 0.375rem; border-radius: 9999px;">14</span>
        </div>
        <div style="display: flex; align-items: center; gap: 0.5rem; padding: 0.375rem 0.5rem; color: #a1a1aa; border-radius: 0.375rem; font-size: 0.8125rem;">
          <span>✨</span><span>Prompt Studio</span>
        </div>
        <div style="display: flex; align-items: center; gap: 0.5rem; padding: 0.375rem 0.5rem; color: #a1a1aa; border-radius: 0.375rem; font-size: 0.8125rem;">
          <span>📈</span><span>Telemetry & Drift</span>
        </div>
      </div>
      <div style="padding: 0.75rem; border-top: 1px solid #27272a; display: flex; align-items: center; gap: 0.5rem;">
        <div style="width: 1.75rem; height: 1.75rem; border-radius: 9999px; background: #27272a; color: #e4e4e7; font-size: 0.65rem; font-weight: bold; display: flex; align-items: center; justify-content: center;">UI</div>
        <div style="display: flex; flex-direction: column;">
          <span style="font-size: 0.75rem; font-weight: 600; color: #fafafa;">PyDataUI Admin</span>
          <span style="font-size: 0.625rem; color: #71717a;">admin@pydataui.org</span>
        </div>
      </div>
    </div>
    <!-- Main Shell -->
    <div style="flex: 1; display: flex; flex-direction: column;">
      <div style="height: 3rem; border-bottom: 1px solid #27272a; background: #141417; display: flex; align-items: center; justify-content: space-between; padding: 0 1rem;">
        <div style="display: flex; align-items: center; gap: 0.5rem; font-size: 0.8125rem; color: #71717a;">
          <span>Home</span><span>/</span><span>Models</span><span>/</span><strong style="color: #fafafa;">Mistral-7B</strong>
        </div>
        <div style="display: flex; align-items: center; gap: 0.5rem;">
          <div style="background: #1f1f23; border: 1px solid #27272a; border-radius: 0.375rem; padding: 0.25rem 0.5rem; font-size: 0.75rem; color: #71717a; display: flex; align-items: center; gap: 0.5rem;">
            <span>Search actions...</span><kbd style="background: #27272a; color: #a1a1aa; padding: 0.1rem 0.25rem; border-radius: 0.25rem; font-size: 0.625rem;">⌘K</kbd>
          </div>
          <button style="background: #fafafa; color: #09090b; font-size: 0.75rem; font-weight: 600; padding: 0.25rem 0.75rem; border-radius: 0.375rem; border: none; cursor: pointer;">Deploy</button>
        </div>
      </div>
      <div style="flex: 1; padding: 1rem; background: #0c0c0e;">
        <div style="background: #18181b; border: 1px solid #27272a; border-radius: 0.5rem; padding: 1rem; width: 14rem;">
          <span style="font-size: 0.75rem; color: #a1a1aa;">Inference Latency</span>
          <div style="font-size: 1.5rem; font-weight: 700; color: #fafafa; margin-top: 0.25rem;">14.2 ms</div>
          <span style="font-size: 0.7rem; color: #4ade80; font-weight: 600;">↓ -3.1 ms optimal</span>
        </div>
      </div>
    </div>
  </div>
</div>

#### Overlays: DropdownMenu, Popover, Tooltip, and Spotlight (Cmd+K)
Zero JavaScript needed from you. Built-in headless dismiss, click-outside handling, and keyboard shortcuts:

```python
from pydataui.shadcn import (
    ShadDropdownMenu, ShadDropdownItem, ShadDropdownSeparator,
    ShadPopover, ShadTooltip, ShadCommandPalette
)

# 1. Action Dropdown
dropdown = ShadDropdownMenu(
    trigger=ShadButton("Actions", variant="outline"),
    content=[
        ShadDropdownItem("View Metrics", icon="activity", shortcut="⌘M"),
        ShadDropdownItem("Clone Config", icon="box"),
        ShadDropdownSeparator(),
        ShadDropdownItem("Delete Cluster", icon="x", danger=True)
    ]
)

# 2. Accessible Tooltip
tooltip = ShadTooltip("GPU Cluster Online", ShadButton("Node #01", size="sm"))

# 3. Spotlight Command Palette
command = ShadCommandPalette(
    items=[
        {"label": "Deploy Mistral-7B", "category": "Serving", "shortcut": "⌘D"},
        {"label": "Export Vector Embeddings", "category": "Data"},
    ]
)
```

<div style="margin: 1rem 0 2rem 0; padding: 1.5rem; background: #09090b; border: 1px solid #27272a; border-radius: 0.75rem;">
  <div style="font-size: 0.7rem; text-transform: uppercase; letter-spacing: 0.05em; color: #71717a; margin-bottom: 1rem; font-weight: 700;">Rendered UI Preview (Dropdown & Tooltip)</div>
  <div style="display: flex; gap: 2rem; align-items: flex-start;">
    <!-- Dropdown Menu -->
    <div style="width: 13rem; background: #18181b; border: 1px solid #27272a; border-radius: 0.5rem; padding: 0.25rem; box-shadow: 0 10px 15px -3px rgba(0,0,0,0.5);">
      <div style="padding: 0.375rem 0.5rem; font-size: 0.8125rem; color: #fafafa; display: flex; align-items: center; justify-content: space-between; border-radius: 0.25rem; background: #27272a;">
        <span>📊 View Metrics</span><span style="font-size: 0.65rem; color: #a1a1aa; font-family: monospace;">⌘M</span>
      </div>
      <div style="padding: 0.375rem 0.5rem; font-size: 0.8125rem; color: #e4e4e7; display: flex; align-items: center; border-radius: 0.25rem;">
        <span>📦 Clone Config</span>
      </div>
      <div style="height: 1px; background: #27272a; margin: 0.25rem 0;"></div>
      <div style="padding: 0.375rem 0.5rem; font-size: 0.8125rem; color: #f87171; display: flex; align-items: center; border-radius: 0.25rem;">
        <span>🗑️ Delete Cluster</span>
      </div>
    </div>
    <!-- Tooltip -->
    <div style="display: flex; flex-direction: column; align-items: center; gap: 0.5rem;">
      <div style="background: #fafafa; color: #09090b; font-size: 0.75rem; font-weight: 600; padding: 0.25rem 0.6rem; border-radius: 0.375rem; box-shadow: 0 4px 6px -1px rgba(0,0,0,0.3);">
        GPU Cluster Online (8x H100)
      </div>
      <button type="button" style="background: #27272a; color: #fafafa; font-size: 0.8125rem; padding: 0.375rem 0.75rem; border-radius: 0.375rem; border: 1px solid #3f3f46; cursor: pointer;">Hovered Trigger</button>
    </div>
  </div>
</div>

#### Precision AI & ML Form Controls
Tune generation hyperparameters, select model inference engines, and navigate tables:

```python
from pydataui.shadcn import ShadSlider, ShadRadioGroup, ShadDatePicker, ShadPagination

# 1. Hyperparameter Slider with live value bubble
temp_slider = ShadSlider(label="Temperature", min_val=0.0, max_val=2.0, step=0.05, value=0.7)

# 2. Model Selection Card Group
model_radio = ShadRadioGroup(
    name="model",
    value="vllm",
    options=[
        {"value": "vllm", "label": "vLLM Engine", "description": "High-speed PagedAttention", "badge": "Fast"},
        {"value": "tgi", "label": "HuggingFace TGI", "description": "Tensor-parallel optimized"}
    ]
)

# 3. Date Picker & Pagination
date_filter = ShadDatePicker(label="Run Timestamp", value="2026-11-11")
pagination = ShadPagination(total_pages=5, current_page=2)
```

<div style="margin: 1rem 0 2rem 0; padding: 1.5rem; background: #09090b; border: 1px solid #27272a; border-radius: 0.75rem;">
  <div style="font-size: 0.7rem; text-transform: uppercase; letter-spacing: 0.05em; color: #71717a; margin-bottom: 1rem; font-weight: 700;">Rendered UI Preview (Slider & Radio Cards)</div>
  <div style="max-width: 26rem; display: flex; flex-direction: column; gap: 1.25rem;">
    <!-- Slider -->
    <div>
      <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 0.5rem;">
        <span style="font-size: 0.875rem; font-weight: 600; color: #fafafa;">Sampling Temperature</span>
        <span style="font-size: 0.75rem; font-family: monospace; background: #27272a; color: #a1a1aa; padding: 0.125rem 0.5rem; border-radius: 0.25rem;">0.70</span>
      </div>
      <input type="range" min="0" max="2" step="0.05" value="0.7" style="width: 100%; accent-color: #fafafa; cursor: pointer;">
    </div>
    <!-- Radio Cards -->
    <div style="display: flex; flex-direction: column; gap: 0.5rem;">
      <div style="border: 1px solid #fafafa; background: rgba(255,255,255,0.03); border-radius: 0.5rem; padding: 0.75rem; display: flex; align-items: flex-start; gap: 0.75rem; cursor: pointer;">
        <input type="radio" checked style="accent-color: #fafafa; margin-top: 0.2rem;">
        <div style="flex: 1;">
          <div style="display: flex; justify-content: space-between; align-items: center;">
            <strong style="font-size: 0.875rem; color: #fafafa;">vLLM Engine</strong>
            <span style="font-size: 0.65rem; background: rgba(99,102,241,0.2); color: #818cf8; padding: 0.1rem 0.4rem; border-radius: 9999px; font-weight: bold;">FAST</span>
          </div>
          <p style="margin: 0.2rem 0 0 0; font-size: 0.75rem; color: #a1a1aa;">High-speed PagedAttention inference server</p>
        </div>
      </div>
      <div style="border: 1px solid #27272a; border-radius: 0.5rem; padding: 0.75rem; display: flex; align-items: flex-start; gap: 0.75rem; cursor: pointer;">
        <input type="radio" style="accent-color: #fafafa; margin-top: 0.2rem;">
        <div style="flex: 1;">
          <strong style="font-size: 0.875rem; color: #e4e4e7;">HuggingFace TGI</strong>
          <p style="margin: 0.2rem 0 0 0; font-size: 0.75rem; color: #71717a;">Tensor-parallel optimized</p>
        </div>
      </div>
    </div>
  </div>
</div>

---

## 4. Universal Extensibility Engine: Ingesting Any Upcoming shadcn/ui Component

> **"Can I use new or upcoming shadcn/ui and community components directly without waiting for PyDataUI framework updates?"**
> 
> **YES.** Because shadcn/ui is an open registry of Tailwind CSS classes and HTML elements rather than a compiled npm package, PyDataUI lets you consume new widgets through **4 direct zero-JS pathways**:

### Pathway 1: Instant JSX / HTML Copy-Paste (`from_jsx` & `from_html`)
Whenever you find a snippet on [ui.shadcn.com](https://ui.shadcn.com), [21st.dev](https://21st.dev), or GitHub, paste the raw JSX or HTML code directly into Python:

```python
from pydataui.shadcn import from_jsx

# 1. Paste snippet as a docstring:
UpcomingSparkCard = from_jsx("""
<div className="rounded-xl border bg-card text-card-foreground p-6 shadow-sm hover:shadow-md transition-shadow">
  <div className="flex items-center justify-between pb-2">
    <h4 className="text-sm font-medium text-muted-foreground">{title}</h4>
    <span className="text-xs font-semibold px-2 py-0.5 rounded-full bg-emerald-500/10 text-emerald-400">{status}</span>
  </div>
  <div className="text-2xl font-bold">{metric}</div>
  <p className="text-xs text-muted-foreground mt-1">{subtitle}</p>
  <div className="mt-4">{children}</div>
</div>
""")

# 2. Use immediately with typed parameters:
card = UpcomingSparkCard(
    title="Daily Active Tokens",
    status="Optimal",
    metric="4.8M",
    subtitle="Processed across 64 H100 nodes",
    children=[ShadButton("View Logs", size="sm")]
)
```

### Pathway 2: CLI Component Ingester (`pydataui add <component>`)
Download and generate a standalone Python component file in your project from the official shadcn JSON registry or any custom URL:

```bash
# Add official upcoming shadcn component:
pydataui add carousel
pydataui add resizable

# Add from any direct registry URL:
pydataui add https://ui.shadcn.com/r/styles/default/animated-beam.json
```
Use it immediately in pure Python:
```python
from components.shadcn.carousel import Carousel

Carousel(items=[Card(...), Card(...)])
```

### Pathway 3: Pure Python Declarative Factory (`create_shadcn_component`)
Define custom variants in 4 lines:

```python
from pydataui.shadcn import create_shadcn_component

StatusBadge = create_shadcn_component(
    tag="span",
    base_classes="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold border",
    variants={
        "healthy": "bg-emerald-500/10 text-emerald-400 border-emerald-500/20",
        "critical": "bg-rose-500/10 text-rose-400 border-rose-500/20",
    },
    default_variant="healthy"
)
```

---

## 5. Semantic HTML in Pure Python (`pydataui.html`)

Instead of being restricted to high-level widgets, you can compose standard semantic HTML tags directly in Python using `pydataui.html`:

```python
from pydataui.html import (
    Header, Nav, Main, Section, Footer, Article, Aside,
    Div, Span, P, H1, H2, H3, H4, A, Ul, Li,
    Svg, Path, Circle, Rect
)

page_layout = Section(
    Header(
        Nav(
            Span("My Brand", class_name="font-extrabold text-xl"),
            A("Documentation", href="/docs", class_name="text-sm hover:underline"),
            class_name="flex justify-between items-center max-w-7xl mx-auto p-4"
        ),
        class_name="border-b bg-card/80 backdrop-blur-md"
    ),
    Main(
        H1("Semantic HTML in Python", class_name="text-3xl font-bold tracking-tight"),
        P("Write native tags with Tailwind classes and Python reactivity.", class_name="text-muted-foreground mt-2"),
        class_name="p-8 max-w-7xl mx-auto"
    ),
    Footer(
        P("© 2026 PyDataUI", class_name="text-center text-xs text-muted-foreground"),
        class_name="border-t p-4"
    ),
    class_name="min-h-screen bg-background"
)
```

### SVG Icons & Vector Graphics
Create clean vector icons without external asset bundles:
```python
from pydataui.html import Svg, Path

bolt_icon = Svg(
    Path(d="M13 10V3L4 14h7v7l9-11h-7z"),
    viewBox="0 0 24 24",
    fill="currentColor",
    class_name="w-6 h-6 text-amber-500"
)
```

### HTML5 Boolean Attributes
PyDataUI intelligently formats HTML boolean attributes according to HTML5 standards:
- `disabled=True` renders as `disabled`
- `disabled=False` is completely omitted (no invalid `disabled="False"`)
- `required=True`, `checked=True`, `readonly=True`, `autofocus=True` work out of the box.

---

## 5. Raw HTML & Custom Templates (`Html` / `RawHtml`)

If you have existing HTML snippets, complex SVG graphics, or third-party web embeds, use `Html`:

```python
from pydataui import Html

custom_embed = Html("""
<div class="relative overflow-hidden rounded-2xl bg-slate-900 p-8 text-white shadow-2xl">
    <div class="absolute -right-10 -top-10 h-40 w-40 rounded-full bg-violet-600/30 blur-3xl"></div>
    <h3 class="text-xl font-bold">Hardware Accelerated Streaming</h3>
    <p class="text-slate-400 text-sm mt-2">Zero JavaScript required on the client side.</p>
</div>
""")
```

---

## 6. Application-Level Customization (`App` Configuration)

Customize fonts, third-party libraries, and Tailwind themes directly when creating the `App`:

```python
from pydataui import App

app = App(
    title="Analytics Portal",
    theme="dark",          # 'light', 'dark', or 'auto'
    palette="blue",        # 'zinc', 'slate', 'blue', 'violet', 'green', 'rose', 'orange'
    
    # Custom Tailwind extensions
    tailwind_config={
        "theme": {
            "extend": {
                "colors": {
                    "brand": "#0ea5e9",
                    "accent-glow": "#38bdf8"
                },
                "fontFamily": {
                    "mono": ["Fira Code", "monospace"]
                }
            }
        }
    },
    
    # Custom Google Fonts or external CSS
    stylesheets=[
        "https://fonts.googleapis.com/css2?family=Fira+Code:wght@400;600&display=swap"
    ],
    
    # External JavaScript CDN libraries (e.g. Canvas Confetti, Lucide)
    scripts=[
        "https://cdn.jsdelivr.net/npm/canvas-confetti@1.9.3/dist/confetti.browser.min.js"
    ],
    
    # Custom global CSS rules
    custom_css="""
    body { font-family: 'Inter', sans-serif; }
    code, pre { font-family: 'Fira Code', monospace; }
    """,
    
    # Custom <head> tags (e.g. meta tags, OpenGraph, favicon)
    head="""
    <meta name="description" content="Production Analytics Portal powered by PyDataUI">
    <link rel="icon" type="image/svg+xml" href="data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 100 100'><text y='.9em' font-size='90'>🚀</text></svg>">
    """
)
```

---

## 7. Creating Reusable Custom Components

You can encapsulate your own custom UI design system components by subclassing `Component`:

```python
from pydataui import Component

class GlassCard(Component):
    """Reusable Glassmorphism Card with Tailwind CSS."""
    tag = "div"

    def _get_classes(self):
        return [
            "backdrop-blur-xl bg-card/60 border border-border/50",
            "rounded-2xl p-6 shadow-xl hover:shadow-2xl transition-all duration-300"
        ]

# Usage:
card = GlassCard(
    H2("Custom Glass Component", class_name="text-lg font-bold"),
    P("Encapsulated styling that can be reused across pages.")
)
```

<div style="margin: 1rem 0 2rem 0; padding: 2rem; background: radial-gradient(circle at 50% 50%, #1e1b4b 0%, #09090b 100%); border: 1px solid #27272a; border-radius: 0.75rem;">
  <div style="font-size: 0.7rem; text-transform: uppercase; letter-spacing: 0.05em; color: #818cf8; margin-bottom: 1rem; font-weight: 700;">Rendered UI Preview (Glassmorphism)</div>
  <div style="max-width: 22rem; background: rgba(24, 24, 27, 0.65); backdrop-filter: blur(16px); -webkit-backdrop-filter: blur(16px); border: 1px solid rgba(255, 255, 255, 0.12); border-radius: 1rem; padding: 1.5rem; box-shadow: 0 20px 25px -5px rgba(0, 0, 0, 0.5);">
    <h3 style="margin: 0; font-size: 1.125rem; font-weight: 700; color: #fafafa;">Custom Glass Component</h3>
    <p style="margin: 0.5rem 0 0 0; font-size: 0.875rem; color: #a1a1aa; line-height: 1.4;">Encapsulated styling with blur and glowing border that can be reused across pages.</p>
  </div>
</div>

---

## 8. Advanced Animations with GSAP (GreenSock)

PyDataUI has **zero limitations** on client-side animation and script libraries. You can integrate **GSAP (GreenSock)**, ScrollTrigger, Anime.js, Lucide Icons, Canvas Confetti, and Three.js with full reactive state support.

### Loading GSAP in `App`
Pass the official GSAP CDN links directly to the `scripts` parameter:

```python
from pydataui import App

app = App(
    title="GSAP Animated App",
    theme="dark",
    palette="zinc",
    scripts=[
        "https://cdnjs.cloudflare.com/ajax/libs/gsap/3.12.5/gsap.min.js",
        "https://cdnjs.cloudflare.com/ajax/libs/gsap/3.12.5/ScrollTrigger.min.js",
    ]
)
```

### Staggered Entrance & Micro-Interactions
Attach standard CSS classes (`gsap-hero`, `gsap-card`) to any PyDataUI or shadcn component, and embed your animation logic using `Html`:

```python
from pydataui.html import Div, H1, P, Html
from pydataui.shadcn import ShadCard, ShadButton

@app.page("/")
def home():
    return Div(
        H1("Fluid Animations", class_name="gsap-hero text-5xl font-extrabold tracking-tight"),
        P("60fps physics-based motion with zero configuration.", class_name="gsap-hero text-muted-foreground mt-2"),
        
        Div(
            ShadCard(H3("Card 1"), class_name="gsap-card p-6"),
            ShadCard(H3("Card 2"), class_name="gsap-card p-6"),
            ShadCard(H3("Card 3"), class_name="gsap-card p-6"),
            class_name="grid grid-cols-3 gap-6 mt-8"
        ),

        # Embedded GSAP Script
        Html("""
        <script>
            function runAnimations() {
                // Staggered hero text entrance
                gsap.from(".gsap-hero", {
                    y: -30,
                    opacity: 0,
                    duration: 0.9,
                    stagger: 0.15,
                    ease: "power4.out"
                });

                // Spring entrance for cards
                gsap.from(".gsap-card", {
                    scale: 0.88,
                    opacity: 0,
                    duration: 0.8,
                    delay: 0.3,
                    stagger: 0.18,
                    ease: "back.out(1.7)"
                });
            }

            // Execute on initial page load
            document.addEventListener("DOMContentLoaded", runAnimations);

            // Re-trigger after HTMX partial page swaps (reactive updates)
            document.addEventListener("htmx:afterSwap", runAnimations);
        </script>
        """),
        class_name="min-h-screen p-12 bg-background text-foreground"
    )
```

### Coordinating GSAP with Reactive Server State (HTMX)
When Python updates state on the server (e.g. via HTMX swaps), simply listen to `htmx:afterSwap` or `htmx:afterSettle`:
- Initial render: `DOMContentLoaded` runs the entrance timeline.
- Dynamic data refresh: `htmx:afterSwap` animates updated numbers, flash badges, or newly inserted list rows.

---

## 9. Working Example

See the full working showcase in [`examples/custom_ui_app.py`](file:///Users/boopathiraj/Downloads/AI_Browsers/Full-Web-Framework/examples/custom_ui_app.py):

```bash
python examples/custom_ui_app.py
```
Open [http://127.0.0.1:8080](http://127.0.0.1:8080) to inspect the dark theme, violet palette, interactive progress bars, and custom SVG animations.

---

## 10. 20 Modern Theme Presets & Visual Gallery

PyDataUI ships with **20 official out-of-the-box color presets** matching all standard Shadcn/Tailwind design tokens. Switch between themes with a single line of Python:

![20 Color Presets](assets/theme_swatches_palette.svg)

![Theme Gallery Showcase](assets/theme_gallery_showcase.svg)

### High-Fidelity UI Gallery

#### 🔮 1. AI Copilot & Agent Playground (`theme="violet"`)
Built for LLM workbenches, multi-turn chat agents, and real-time inference telemetry:

![Violet AI Copilot Theme](assets/theme_preview_violet_ai.svg)

#### 💎 2. FinTech, Billing & Revenue Analytics (`theme="emerald"`)
Engineered for SaaS metrics, ARR/MRR acceleration, transaction ledgers, and executive board reporting:

![Emerald FinTech Theme](assets/theme_preview_emerald_fintech.svg)

#### ⚡ 3. DevOps, Cluster Telemetry & Dark Mode Analytics (`theme="zinc"`, `dark_mode=True`)
High-density, low-eye-strain telemetry for Kubernetes clusters, GPU farms, and real-time distributed systems:

![Zinc Dark Mode Telemetry](assets/theme_preview_zinc_dark.svg)

---

## 11. Claude Classical Editorial & 10 Curated Studio Themes (With Real Screenshots)

Beyond the 20 standard Tailwind color utilities, PyDataUI ships **10 signature curated themes** crafted around calm paper canvases, reduced blue-light glare, harmonious secondary surfaces, refined radii, and system editorial serif or geometric humanist headings (**no external Google Fonts or Node build required**).

![Claude Editorial & 10 Curated Studio Themes Overview](assets/themes/theme_editorial_collage.png)

### Quick Usage (Track 1 & Track 2)

Every curated theme works identically in **Track 1 (`pdu.*`)** and **Track 2 (`App`)** — and pairs with a matching Light and Dark variant:

```python
import pydataui as pdu

# Track 1 (Procedural Streamlit DX): defaults to warm light mode for daylight themes
pdu.set_page_config(title="Editorial AI Studio", theme="claude")

# Track 1 Dark variant (override explicit dark_mode=True)
pdu.set_page_config(title="Claude Night Studio", theme="claude", dark_mode=True)

# Track 2 (Declarative App): pass theme="claude" OR palette="claude"
app = pdu.App(title="Claude Studio", theme="claude")
app_dark = pdu.App(title="Claude Dark Studio", theme="dark", palette="claude")

# Inspect all curated presets programmatically
print(list(pdu.list_themes().keys()))
```

### Curated Theme Index

| Theme Name | Aesthetic & Typography | Light Surface / Dark Surface | Primary Accent | Default Mode |
| :--- | :--- | :--- | :--- | :--- |
| `claude` | Warm Classical Editorial · Serif headings | `#FAF9F5` / `#1F1E1B` | `#D97757` Terracotta Coral | Light |
| `claude_retro` | Antique Vellum & Classical Study · Classic serif | `#F5EFE4` / `#1D1714` | `#C85A32` Sienna Rust | Light |
| `paperback` | Literary Ivory Bookstock · Serif headings | `#FAF7F0` / `#1A1516` | `#8E2937` Oxblood Crimson | Light |
| `matcha` | Kyoto Washi Paper & Botanical · Editorial serif | `#F6F8F3` / `#121914` | `#3D6E4C` Ceremonial Matcha | Light |
| `espresso` | Roasted Coffee House & Brass · Warm serif | `#F8F4EE` / `#16110E` | `#A3582B` Mahogany Copper | Light |
| `nordic` | Scandinavian Mist & Arctic Fjord · Clean sans | `#F4F7FA` / `#11161D` | `#2B5B84` Fjord Cobalt | Light |
| `lavender` | Soft Alabaster & Linear Atelier · Clean sans | `#F9F8FD` / `#13111C` | `#6A57CE` Soft Iris | Light |
| `bauhaus` | Gallery Chalk & Swiss Poster · Crisp geometric | `#F7F6F1` / `#141413` | `#D64531` Signal Vermilion | Light |
| `sunset_retro` | 70s Warm Apricot & Analog Vinyl · Serif headings | `#FDF6EE` / `#19120E` | `#D65D3B` Retro Persimmon | Light |
| `midnight_ink` | Low-Glare Nocturne Studio · Clean sans | `#F5F6F8` / `#111318` | `#D97E38` Luminous Copper | Dark |

---

### Individual Theme Screenshots & Copy-Paste Presets

#### 1. `claude` — Warm Classical Editorial (Light Default + Dark Espresso Mode)

Warm paper parchment (`#FAF9F5`), terracotta coral buttons & Next.js-style top loading bar (`#D97757`), warm sand hairline borders, and editorial serif headings inspired by Claude web. Switch to warm espresso dark mode with `dark_mode=True` or `theme="dark", palette="claude"`.

```python
pdu.set_page_config(title="Research Workbench", theme="claude")
# Or Track 2: App(title="Research Workbench", theme="claude")
```

![Claude Editorial Light Mode Screenshot](assets/themes/theme_claude.png)

```python
pdu.set_page_config(title="Research Workbench", theme="claude", dark_mode=True)
# Or Track 2: App(title="Research Workbench", theme="dark", palette="claude")
```

![Claude Editorial Dark Mode Screenshot](assets/themes/theme_claude_dark.png)

---

#### 2. `claude_retro` — Classical Study & Antique Vellum

Aged parchment paper (`#F5EFE4`), classic Book Antiqua/Palatino headings, warm burnt-sienna terracotta (`#C85A32`), and library sage highlights.

```python
pdu.set_page_config(title="Classical Journal", theme="claude_retro")
```

![Claude Retro Study Theme Screenshot](assets/themes/theme_claude_retro.png)

---

#### 3. `paperback` — Literary Ivory Print & Oxblood Crimson

Crisp bookstock ivory (`#FAF7F0`), deep espresso ink (`#1F1B18`), oxblood burgundy primary (`#8E2937`), and antique brass accents tailored for documentation portals and reading-first workspaces.

```python
pdu.set_page_config(title="Reader Edition", theme="paperback")
```

![Paperback Literary Theme Screenshot](assets/themes/theme_paperback.png)

---

#### 4. `matcha` — Kyoto Washi Paper & Botanical Calm

Soft rice-paper background (`#F6F8F3`), ceremonial matcha green (`#3D6E4C`), and bamboo sage tones engineered for calm all-day analytical dashboards.

```python
pdu.set_page_config(title="Botanical Lab", theme="matcha")
```

![Kyoto Matcha Theme Screenshot](assets/themes/theme_matcha.png)

---

#### 5. `espresso` — Roasted Coffee House & Crema Brass

Cozy oat milk paper (`#F8F4EE`), roasted copper-brown primary (`#A3582B`), and golden crema accents.

```python
pdu.set_page_config(title="Prompt Notebook", theme="espresso")
```

![Espresso and Brass Theme Screenshot](assets/themes/theme_espresso.png)

---

#### 6. `nordic` — Scandinavian Mist & Arctic Fjord

Clean northern gallery daylight (`#F4F7FA`) paired with fjord cobalt (`#2B5B84`), frosted pine accents, and crisp humanist sans typography.

```python
pdu.set_page_config(title="Enterprise Console", theme="nordic")
```

![Nordic Fjord Theme Screenshot](assets/themes/theme_nordic.png)

---

#### 7. `lavender` — Modern Alabaster & Linear Soft Iris

Crisp studio alabaster (`#F9F8FD`) accented by refined iris (`#6A57CE`) and soft periwinkle neutrals suited to modern SaaS & AI evaluation consoles.

```python
pdu.set_page_config(title="Evaluation Hub", theme="lavender")
```

![Lavender Atelier Theme Screenshot](assets/themes/theme_lavender.png)

---

#### 8. `bauhaus` — Mid-Century Swiss Poster Geometry

Warm gallery chalk (`#F7F6F1`), sharp architectural radii (`0.375rem`), vermilion red primary (`#D64531`), and structural cobalt highlights.

```python
pdu.set_page_config(title="Design Systems", theme="bauhaus")
```

![Bauhaus Swiss Poster Theme Screenshot](assets/themes/theme_bauhaus.png)

---

#### 9. `sunset_retro` — 70s Analog Cream & Persimmon

Soft apricot cream canvas (`#FDF6EE`), warm walnut ink (`#271913`), persimmon primary (`#D65D3B`), and mustard gold highlights with generous rounded geometry (`0.875rem`).

```python
pdu.set_page_config(title="Creative Studio", theme="sunset_retro")
```

![70s Sunset Retro Theme Screenshot](assets/themes/theme_sunset_retro.png)

---

#### 10. `midnight_ink` — Low-Glare Nocturne Obsidian & Copper (Dark Default)

Designed intentionally for nocturnal work sessions: deep low-glare ink (`#111318`), elevated charcoal surfaces (`#181C23`), and luminous amber-copper (`#D97E38`) buttons & progress bar. Defaults automatically to Dark Mode in both Track 1 & Track 2.

```python
pdu.set_page_config(title="Nocturne Monitor", theme="midnight_ink")
# Or Track 2: App(palette="midnight_ink")
```

![Midnight Ink Dark Theme Screenshot](assets/themes/theme_midnight_ink.png)

---

## 12. Popular Frontend Themes: GitDiagram Neo-Brutalist, SaaS Flagships & Glassmorphism (With Real Screenshots)

Traditional Python UI tools like **Streamlit** and **Gradio** mostly look flat and repetitive because every theme swaps a single primary hex color without changing **borders, shadows, button physics, surface blur, or typography contrast**.

PyDataUI includes **22 additional modern frontend themes** featuring automatic **structural surface profiles** (`brutalist`, `elevated`, `glass`) across both **Track 1 (`pdu.set_page_config(theme=...)`)** and **Track 2 (`App(theme=...)` / `App(palette=...)`)** — giving Python developers **52 built-in themes total** (`32` curated studios + `20` Tailwind presets) with zero custom CSS required.

![Popular Frontend Themes Overview: GitDiagram, Neo-Brutalist, SaaS Flagships & Glassmorphism](assets/themes/theme_popular_collage.png)

### Popular Themes Index

| Theme Name | Inspiration & Surface Profile | Default Mode | Primary Accent | Key Frontend Distinction |
| :--- | :--- | :--- | :--- | :--- |
| `gitdiagram` | **GitDiagram** Neo-Brutalist (`brutalist`) | Light | `#BF81FD` Electric Orchid | `2.5px` solid ink borders + `6px 6px 0 #000` offset panel shadows on `#F2E6FF` pastel lilac |
| `neo_lime` | Gumroad / Acid Brutalist (`brutalist`) | Light | `#B8F227` Electric Lime | High-energy chalk canvas `#FAF9F0` + hard ink offset cards & tactile buttons |
| `neo_amber` | Retro Mac / Teenage Engineering (`brutalist`) | Light | `#FF6B35` Signal Tangerine | Warm putty cream `#FFF6E5` + marigold highlights & inked panels |
| `neo_sky` | Excalidraw / Blueprint Pop (`brutalist`) | Light | `#38BDF8` Cyan Spark | Crisp blueprint canvas `#EFF6FF` + architectural dark-slate frames |
| `vercel` | **Vercel / Next.js** Monochrome Edge | Dark | `#FAFAFA` / `#171717` | Stark pure obsidian `#000000`, crisp hairline `#262626` borders, adaptive light/dark CTAs |
| `linear` | **Linear** App Precision Dark | Dark | `#5E6AD2` Linear Indigo | Deep steel obsidian `#0B0C10` + high-legibility dark surfaces |
| `stripe` | **Stripe** Fintech Velvet (`elevated`) | Light | `#635BFF` Stripe Blurple | Velvet ivory `#F6F9FC` + multi-stop ambient depth shadows & mint accents |
| `supabase` | **Supabase** Emerald Console | Dark | `#3ECF8E` Emerald | Matte charcoal `#121212` + vivid emerald contrast CTAs |
| `catppuccin` | **Catppuccin** Mocha & Mauve | Dark | `#CBA6F7` Pastel Mauve | Pastel Latte light + Mocha dark with balanced ink contrast |
| `tokyo_night` | **Tokyo Night** Storm Indigo | Dark | `#7AA2F7` Storm Blue | Midnight indigo `#1A1B26` + luminous periwinkle controls |
| `dracula` | **Dracula** Vampire Twilight | Dark | `#BD93F9` Orchid | Iconic slate twilight `#282A36` + purple/emerald/pink accents |
| `aurora_glass` | VisionOS / Arc Frosted Glass (`glass`) | Light | `#5B5FE8` Sapphire Iris | Mesh gradient backdrop + translucent `backdrop-filter: blur(18px)` cards |

---

### Individual Screenshots & Quick-Start Snippets

#### 11. `gitdiagram` — Lilac Neo-Brutalist (Inspired by gitdiagram.com)

Combines GitDiagram's signature soft lilac canvas (`#F2E6FF`), vibrant orchid CTAs (`#BF81FD`), `2.5px` solid ink borders, and hard `6px 6px 0` offset shadows across every `Card`, `Button`, `Combobox`, `Accordion`, and `SortableList`.

```python
pdu.set_page_config(title="Repo Explainer", theme="gitdiagram")
# Or Track 2: App(title="Repo Explainer", theme="gitdiagram")
```

![GitDiagram Lilac Neo-Brutalist Theme Screenshot](assets/themes/theme_gitdiagram.png)

---

#### 12. `neo_lime` — Gumroad Acid Lime Brutalist

```python
pdu.set_page_config(title="Creator Telemetry", theme="neo_lime")
```

![Acid Lime Brutalist Theme Screenshot](assets/themes/theme_neo_lime.png)

---

#### 13. `neo_amber` — Retro Putty & Signal Tangerine Brutalist

```python
pdu.set_page_config(title="Hardware Console", theme="neo_amber")
```

![Retro Putty Tangerine Brutalist Theme Screenshot](assets/themes/theme_neo_amber.png)

---

#### 14. `neo_sky` — Blueprint Sky Brutalist

```python
pdu.set_page_config(title="System Blueprints", theme="neo_sky")
```

![Blueprint Sky Brutalist Theme Screenshot](assets/themes/theme_neo_sky.png)

---

#### 15. `vercel` — Vercel Monochrome Edge

Automatically switches primary ink between `#171717` (Light) and `#FAFAFA` (Dark) with crisp monochrome borders.

```python
pdu.set_page_config(title="Edge Deployments", theme="vercel")
```

![Vercel Monochrome Edge Theme Screenshot](assets/themes/theme_vercel.png)

---

#### 16. `linear` — Linear Precision Dark

```python
pdu.set_page_config(title="Issue Triage", theme="linear")
```

![Linear Precision Dark Theme Screenshot](assets/themes/theme_linear.png)

---

#### 17. `stripe` — Stripe Fintech Velvet (Elevated)

```python
pdu.set_page_config(title="Billing & Revenue", theme="stripe")
```

![Stripe Fintech Velvet Theme Screenshot](assets/themes/theme_stripe.png)

---

#### 18. `supabase` — Supabase Emerald Console

```python
pdu.set_page_config(title="Database Studio", theme="supabase")
```

![Supabase Emerald Console Theme Screenshot](assets/themes/theme_supabase.png)

---

#### 19. `catppuccin` — Catppuccin Mocha & Latte

```python
pdu.set_page_config(title="Prompt Workbench", theme="catppuccin")
```

![Catppuccin Mocha Theme Screenshot](assets/themes/theme_catppuccin.png)

---

#### 20. `tokyo_night` — Tokyo Night Storm Indigo

```python
pdu.set_page_config(title="Cluster Inspector", theme="tokyo_night")
```

![Tokyo Night Storm Theme Screenshot](assets/themes/theme_tokyo_night.png)

---

#### 21. `dracula` — Dracula Vampire Twilight

```python
pdu.set_page_config(title="SQL Explorer", theme="dracula")
```

![Dracula Twilight Theme Screenshot](assets/themes/theme_dracula.png)

---

#### 22. `aurora_glass` — VisionOS / Arc Frosted Glass

Adds a subtle mesh background gradient and translucent `backdrop-filter: blur(18px)` frosted cards automatically in both Light and Dark mode.

```python
pdu.set_page_config(title="AI Workspace", theme="aurora_glass")
```

![Aurora Frosted Glass Theme Screenshot](assets/themes/theme_aurora_glass.png)

---

## 13. Modern AI & Developer Tool Themes + High-Appeal UI Components (`v2.26.0`)

PyDataUI adds **10 more flagship Modern UI themes** tailored for AI apps, developer workspaces, design tools, and cyberpunk neo-brutalist launches — all captured below directly with headless Chromium (`32` curated studio themes, `52` built-in themes total).

![10 New Modern UI Studio Themes Collage](assets/themes/theme_modern_collage.png)

### Modern UI Themes Index

| Theme Name | Inspiration & Surface Profile | Default Mode | Primary Accent | Activate in 1 Line |
| :--- | :--- | :--- | :--- | :--- |
| `raycast` | **Raycast** macOS Launcher | Dark | `#FF6363` Coral | `pdu.set_page_config(theme="raycast")` |
| `cursor` | **Cursor** IDE Slate | Dark | `#60A5FA` Cobalt | `pdu.set_page_config(theme="cursor")` |
| `notion` | **Notion** Clean Workspace | Light | `#2383E2` Notion Blue | `pdu.set_page_config(theme="notion")` |
| `figma` | **Figma** Multiplayer Canvas | Light | `#0D99FF` Canvas Blue | `pdu.set_page_config(theme="figma")` |
| `openai` | **OpenAI** Studio Clean | Light | `#10A37F` Studio Emerald | `pdu.set_page_config(theme="openai")` |
| `perplexity` | **Perplexity** Answer Teal | Light | `#20808D` Editorial Teal | `pdu.set_page_config(theme="perplexity")` |
| `arc` | **Arc** Pastel Glass (`glass`) | Light | `#7C3AED` Pastel Iris | `pdu.set_page_config(theme="arc")` |
| `mintlify` | **Mintlify** Docs Emerald | Light | `#0D9373` Emerald Mint | `pdu.set_page_config(theme="mintlify")` |
| `monokai` | **Monokai Pro** Retro Studio | Dark | `#FFD866` Amber Gold | `pdu.set_page_config(theme="monokai")` |
| `cyber_neo` | **Cyber Yellow** Brutalist (`brutalist`) | Light | `#FACC15` Voltage Yellow | `pdu.set_page_config(theme="cyber_neo")` |

### Individual Screenshots (Modern AI & Dev Flagships)

#### 23. `raycast` — Raycast Obsidian Launcher

![Raycast Obsidian Theme Screenshot](assets/themes/theme_raycast.png)

#### 24. `cursor` — Cursor IDE Slate

![Cursor IDE Slate Theme Screenshot](assets/themes/theme_cursor.png)

#### 25. `notion` — Notion Clean Workspace

![Notion Clean Workspace Theme Screenshot](assets/themes/theme_notion.png)

#### 26. `figma` — Figma Multiplayer Canvas

![Figma Multiplayer Theme Screenshot](assets/themes/theme_figma.png)

#### 27. `openai` — OpenAI Studio

![OpenAI Studio Theme Screenshot](assets/themes/theme_openai.png)

#### 28. `perplexity` — Perplexity Answer Teal

![Perplexity Answer Teal Theme Screenshot](assets/themes/theme_perplexity.png)

#### 29. `arc` — Arc Pastel Frosted Glass

![Arc Pastel Glass Theme Screenshot](assets/themes/theme_arc.png)

#### 30. `mintlify` — Mintlify Docs Emerald

![Mintlify Docs Emerald Theme Screenshot](assets/themes/theme_mintlify.png)

#### 31. `monokai` — Monokai Pro Studio

![Monokai Pro Studio Theme Screenshot](assets/themes/theme_monokai.png)

#### 32. `cyber_neo` — Cyber Yellow Brutalist

![Cyber Yellow Brutalist Theme Screenshot](assets/themes/theme_cyber_neo.png)

---

### High-Appeal UI Primitives & 0 ms Live `ThemePicker` (`v2.26.0`)

Beyond color themes, PyDataUI ships **zero-round-trip interactive UI building blocks** that work identically in Track 1 (`pdu.*`) and Track 2 (`App`):

![Modern UI Primitives + Live ThemePicker Screenshot](assets/themes/ui_showcase_components.png)

```python
import pydataui as pdu

pdu.set_page_config(title="AI Workbench", theme="claude")
pdu.theme_picker()  # 0 ms instant live palette switcher (persists localStorage 'pdu-palette')
pdu.command_palette(items=[{"label": "Switch to Raycast", "shortcut": "G R"}])  # ⌘K trigger + modal

with pdu.bento_grid(columns=3):
    with pdu.bento_card(title="AI Reasoning", badge="AI Native", col_span=2):
        pdu.thinking(
            summary="Reasoned across 3 tables in 0.9s",
            steps=["Scanned Parquet schema", "Verified aggregations"],
            default_open=True,
        )
        pdu.prompt_chips(["Summarize Q4 anomalies", "Compare APAC vs EU"], fill_only=True)
    with pdu.bento_card(title="Empty Preset", badge="SVG Built-in"):
        pdu.empty_state("No matching alerts", preset="search")  # 'search' | 'inbox' | 'folder' | 'chart'
```
