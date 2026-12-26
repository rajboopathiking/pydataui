# PyDataUI v0.3.0 — Migration & Developer Experience Guide

PyDataUI v0.3.0 modernizes the framework backend to standard **FastAPI / Starlette ASGI** by default, introduces **native mounting inside existing FastAPI applications**, and adds **advanced Python-first components (`Markdown`, `CodeEditor`, `Chat`)** for declarative apps while maintaining **100% backward compatibility** with all existing PyDataUI code.

---

## 🚀 Key Improvements in v0.3.0

1. **FastAPI as Default Backend**:
   - PyDataUI applications now run on standard FastAPI / Starlette ASGI by default (`App()`).
   - Zero compilation or Rust toolchain requirements for default installation.
   - Native integration with standard ASGI servers: Uvicorn, Gunicorn, Hypercorn.

2. **Optional PyRustAPI Backend**:
   - For hyper-performance workloads, PyRustAPI remains fully supported as an optional backend:
     ```python
     app = App(backend="pyrustapi")
     ```
   - Installable via `pip install "pydataui[pyrustapi]"`.

3. **Native Mounting Inside Existing FastAPI Applications**:
   - Seamlessly embed reactive PyDataUI dashboards, admin portals, and data workflows directly inside an existing FastAPI application:
     ```python
     from fastapi import FastAPI
     from pydataui import App, mount

     api = FastAPI(title="Enterprise API")
     dashboard = App(title="Admin Dashboard")

     # Mount dashboard at /dashboard
     mount(api, dashboard, path="/dashboard")
     # or dashboard.mount_to(api, path="/dashboard")
     ```
   - Preserves mount path prefixes for static assets, HTMX fragments, and reactive event callbacks.

4. **Declarative Developer Experience (`App`, `State` / `state()`, `@s.action`, `@app.page`)**:
   - Build complete interactive apps with declarative component trees and typed state:
     ```python
     from pydataui import App, state
     from pydataui.components import Container, Heading, MetricCard, Button

     app = App(title="Sales Intelligence Dashboard")

     s = state(refreshing=False)

     @s.action
     def refresh_pipeline():
         s.refreshing = True

     @app.page("/")
     def home():
         return Container(
             Heading("Sales Intelligence Dashboard", level=1),
             MetricCard(title="Revenue", value="$48,250", delta="+14.2%", delta_type="increase"),
             Button("Refresh Pipeline", on_click=refresh_pipeline),
         )

     if __name__ == "__main__":
         app.run()
     ```
   - Event handlers bind directly to `@s.action` functions or `State` methods without requiring JavaScript.

5. **Advanced Python-First Components**:
   - `Markdown`: Render rich markdown with code fences and tables without client-side dependencies.
   - `CodeEditor`: Interactive syntax highlighting container with line numbers, copy-to-clipboard, and optional Python change callback.
   - `Chat`: Conversational UI for AI agents, UnifiedNexus, and LangGraph with user/assistant bubbles and input dispatching.

6. **Ecosystem Compatibility**:
   - Seamless co-hosting with LangGraph / LangChain async streaming endpoints.
   - Native Pydantic validation on custom API endpoints (`@app.api("/endpoint", method="POST")`).
   - Pandas and Polars DataFrame support in the `DataTable` component.

---

## 📦 Upgrading to v0.3.0

Install or upgrade PyDataUI:

```bash
pip install --upgrade pydataui
```

To include optional PyRustAPI backend:
```bash
pip install --upgrade "pydataui[pyrustapi]"
```

To include full data science and sharing tools:
```bash
pip install --upgrade "pydataui[all]"
```

---

## 🛠️ Code Examples

### 1. Mounting Inside an Existing FastAPI Microservice

```python
from fastapi import FastAPI
from pydataui import App, mount
from pydataui.components import Container, Heading, Text

api = FastAPI(title="Payment Gateway API")

@api.get("/api/v1/payments")
def list_payments():
    return [{"id": "pay_101", "amount": 250.0}]

# Create PyDataUI dashboard
dash = App(title="Gateway Operations")

@dash.page("/")
def ops_home():
    return Container(
        Heading("Gateway Operations Console"),
        Text("Real-time monitoring of transactions")
    )

# Mount dashboard
mount(api, dash, path="/operations")

# Run with standard uvicorn
# uvicorn main:api --reload
```

### 2. Streamlined AI Chatbot with LangGraph or Gemini

```python
from pydataui import App, state
from pydataui.components import Container, Chat

app = App(title="AI Assistant")

s = state(messages=[
    {"role": "assistant", "content": "Hello! I am your AI assistant. How can I help?"}
])

@s.action
def on_message_send(message: str):
    s.messages.append({"role": "user", "content": message})
    # Process with LangGraph or LLM here
    s.messages.append({"role": "assistant", "content": f"Echo: {message}"})

@app.page("/")
def home():
    return Container(
        Chat(
            messages=s.messages,
            title="AI Assistant",
            placeholder="Type a message...",
            on_send=on_message_send,
        ),
        max_width="lg",
    )

if __name__ == "__main__":
    app.run()
```

---

## 🛡️ Backward Compatibility

All existing PyDataUI code written for v0.2.1 and v0.2.2 continues to work with zero code modifications:
- Existing `State` classes, event handlers, and public/private variables remain 100% compatible.
- Automatic REST API generation (`/api/{State}`) and Swagger UI (`/docs`) work out of the box.
- Authentication, RBAC, session cookies, and CSRF protection are preserved.
- CLI commands (`pydataui run`, `pydataui new`) operate with the modern FastAPI engine.
