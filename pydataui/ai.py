"""AI-native token, tool-call, citation, and live widget SSE streaming UI for PyDataUI."""
from __future__ import annotations

import asyncio
import html
import inspect
import json
import uuid
from dataclasses import asdict, dataclass
from typing import Any, Callable, Dict, List, Optional

from .components.base import Component
from .utils import generate_id


@dataclass
class AIStreamEvent:
    """Structured SSE payload yielded by an ``@app.ai_stream`` / ``pdu.stream_chat`` handler."""

    event: str
    data: Dict[str, Any]


def ai_token(text: str) -> AIStreamEvent:
    """Emit a streamed text/markdown token chunk."""
    return AIStreamEvent("token", {"text": str(text)})


def ai_tool_call(
    name: str,
    *,
    status: str = "running",
    input: Any = None,
    output: Any = None,
    call_id: Optional[str] = None,
) -> AIStreamEvent:
    """Emit a tool-execution progress card update (matching ``call_id`` updates in place)."""
    return AIStreamEvent(
        "tool",
        {
            "id": str(call_id or name),
            "name": str(name),
            "status": str(status),
            "input": input,
            "output": output,
        },
    )


def ai_component(component: Any) -> AIStreamEvent:
    """Emit a rendered PyDataUI component directly inside the assistant turn."""
    rendered = component.render({}) if hasattr(component, "render") else html.escape(str(component))
    return AIStreamEvent("component", {"html": rendered})


def ai_citation(title: str, url: str = "", snippet: str = "") -> AIStreamEvent:
    """Emit a source citation badge underneath the streamed assistant reply."""
    return AIStreamEvent(
        "citation",
        {"title": str(title), "url": str(url or ""), "snippet": str(snippet or "")},
    )


def _normalize_sse_chunk(item: Any, snapshot: Dict[str, Any]) -> bytes:
    if isinstance(item, AIStreamEvent):
        ev, payload = item.event, item.data
    elif isinstance(item, Component):
        ev, payload = "component", {"html": item.render(snapshot)}
    elif isinstance(item, dict):
        ev = str(item.get("event") or item.get("type") or "token")
        payload = {k: v for k, v in item.items() if k not in ("event", "type")}
        if ev == "token" and "text" not in payload and "content" in payload:
            payload["text"] = payload["content"]
    else:
        ev, payload = "token", {"text": str(item)}
    return f"event: {ev}\ndata: {json.dumps(payload, default=str)}\n\n".encode("utf-8")


def register_ai_stream(
    app: Any,
    path: str = "/_pdu/ai/chat",
    handler: Optional[Callable] = None,
    *,
    public: bool = True,
    roles: tuple = (),
) -> Callable:
    """Register an SSE streaming AI chat POST endpoint on ``app``."""
    from .middleware.security import validate_csrf
    from .request import request_context
    from .responses import JSONResponse, StreamingResponse

    def decorator(func: Callable) -> Callable:
        app._ai_streams[path] = func
        router_routes = getattr(getattr(app.fastapi, "router", None), "routes", None)
        if isinstance(router_routes, list):
            router_routes[:] = [
                r for r in router_routes
                if not (getattr(r, "path", None) == path and "POST" in (getattr(r, "methods", None) or ()))
            ]

        @app._engine.post(path)
        async def ai_stream_endpoint(request):
            req = request_context(request, app)
            session = app._get_session(req)
            denied = app._guard_request(req, session, roles=roles, public=public)
            if denied is not None:
                return denied
            if not validate_csrf(req, session):
                return JSONResponse({"error": "CSRF validation failed"}, status_code=403)

            body_bytes = await request.body()
            payload: Dict[str, Any] = {}
            if body_bytes:
                try:
                    parsed = json.loads(body_bytes.decode("utf-8", errors="ignore"))
                    if isinstance(parsed, dict):
                        payload = parsed
                except Exception:
                    try:
                        if body_bytes and not req.body():
                            req._cached_body = body_bytes
                        payload = dict(req.form())
                    except Exception:
                        payload = {}
            msg = str(payload.get("message") or payload.get("prompt") or "")
            history = payload.get("messages") if isinstance(payload.get("messages"), list) else []
            snapshot = app._build_state_snapshot(session)

            async def _sse_gen():
                with app._request_context(req):
                    try:
                        kwargs = app._prepare_call_kwargs(
                            func,
                            req,
                            extra={"message": msg, "prompt": msg, "messages": history, "history": history, "payload": payload},
                        )
                        if inspect.isasyncgenfunction(func):
                            async for item in func(**kwargs):
                                yield _normalize_sse_chunk(item, snapshot)
                        elif inspect.isgeneratorfunction(func):
                            for item in func(**kwargs):
                                yield _normalize_sse_chunk(item, snapshot)
                                await asyncio.sleep(0)
                        elif inspect.iscoroutinefunction(func):
                            res = await func(**kwargs)
                            if hasattr(res, "__aiter__"):
                                async for item in res:
                                    yield _normalize_sse_chunk(item, snapshot)
                            elif isinstance(res, (list, tuple)):
                                for item in res:
                                    yield _normalize_sse_chunk(item, snapshot)
                            elif res is not None:
                                yield _normalize_sse_chunk(res, snapshot)
                        else:
                            res = func(**kwargs)
                            if inspect.isgenerator(res) or isinstance(res, (list, tuple)):
                                for item in res:
                                    yield _normalize_sse_chunk(item, snapshot)
                            elif res is not None:
                                yield _normalize_sse_chunk(res, snapshot)
                        yield b"event: done\ndata: {}\n\n"
                    except Exception as exc:
                        err_data = json.dumps({"error": str(exc)})
                        yield f"event: error\ndata: {err_data}\n\n".encode("utf-8")

            return StreamingResponse(
                _sse_gen(),
                status_code=200,
                media_type="text/event-stream; charset=utf-8",
                headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"},
            )

        return func

    return decorator(handler) if handler is not None else decorator


class StreamChat(Component):
    """Streaming AI & Agent chat component supporting SSE tokens, tool cards, widgets, and abort."""

    def __init__(
        self,
        *,
        endpoint: str = "/_pdu/ai/chat",
        messages: Optional[List[Dict[str, str]]] = None,
        title: str = "AI Assistant",
        placeholder: str = "Ask the agent anything...",
        suggestions: Optional[List[str]] = None,
        height: str = "520px",
        **kwargs: Any,
    ) -> None:
        super().__init__(**kwargs)
        self.endpoint = endpoint
        self.messages = list(messages or ())
        self.chat_title = title
        self.placeholder = placeholder
        self.suggestions = list(suggestions or ())
        self.height = height

    def render(self, state_snapshot: Optional[Dict[str, Any]] = None) -> str:
        from .state import _current_root_path

        cid = self.id or generate_id("streamchat")
        prefix = _current_root_path.get().rstrip("/")
        ep = f"{prefix}{self.endpoint}" if self.endpoint.startswith("/") and prefix else self.endpoint

        init_bubbles = []
        for m in self.messages:
            role = m.get("role", "user")
            text = html.escape(str(m.get("content", ""))).replace("\n", "<br/>")
            if role == "user":
                init_bubbles.append(
                    f'<div class="flex justify-end"><div class="rounded-2xl px-4 py-2 bg-primary text-primary-foreground text-sm max-w-[80%]">{text}</div></div>'
                )
            else:
                init_bubbles.append(
                    f'<div class="flex justify-start"><div class="rounded-2xl px-4 py-2.5 bg-muted text-foreground text-sm border border-border max-w-[85%]">{text}</div></div>'
                )

        sug_html = ""
        if self.suggestions:
            btns = "".join(
                f'<button type="button" data-pdu-suggest="{html.escape(s, quote=True)}" '
                f'class="text-xs px-2.5 py-1 rounded-full border border-border hover:bg-muted transition">{html.escape(s)}</button>'
                for s in self.suggestions
            )
            sug_html = f'<div class="px-4 py-2 border-t border-border flex flex-wrap gap-1.5 bg-muted/20">{btns}</div>'

        return f'''<div id="{cid}" data-pdu-stream-chat="{html.escape(ep, quote=True)}" class="pdu-stream-chat rounded-xl border border-border bg-card text-card-foreground shadow-sm flex flex-col overflow-hidden" style="height: {html.escape(self.height, quote=True)};">
  <div class="px-4 py-3 border-b border-border flex items-center justify-between bg-muted/30">
    <div class="font-semibold text-sm flex items-center gap-2"><span class="w-2 h-2 rounded-full bg-emerald-500 inline-block"></span>{html.escape(self.chat_title)}</div>
    <button type="button" id="{cid}-stop" class="hidden text-xs px-2.5 py-1 rounded-md border border-destructive/40 text-destructive hover:bg-destructive/10">Stop Generating</button>
  </div>
  <div id="{cid}-log" class="flex-1 overflow-y-auto p-4 space-y-3">{"".join(init_bubbles)}</div>
  {sug_html}
  <form id="{cid}-form" class="p-3 border-t border-border flex gap-2 bg-background">
    <input id="{cid}-input" type="text" placeholder="{html.escape(self.placeholder, quote=True)}" class="flex-1 rounded-lg border border-input bg-background px-3 py-2 text-sm" required />
    <button type="submit" id="{cid}-send" class="px-4 py-2 rounded-lg bg-primary text-primary-foreground text-sm font-medium hover:bg-primary/90">Send</button>
  </form>
  <script>(function(){{
    var root = document.getElementById({json.dumps(cid)});
    if (!root || root.__pduStreamBound) return;
    root.__pduStreamBound = true;
    var endpoint = root.getAttribute("data-pdu-stream-chat");
    var log = document.getElementById({json.dumps(cid + "-log")});
    var form = document.getElementById({json.dumps(cid + "-form")});
    var inp = document.getElementById({json.dumps(cid + "-input")});
    var stopBtn = document.getElementById({json.dumps(cid + "-stop")});
    var sendBtn = document.getElementById({json.dumps(cid + "-send")});
    var history = {json.dumps(self.messages)};
    var activeCtrl = null;
    root.querySelectorAll("[data-pdu-suggest]").forEach(function(b){{
      b.addEventListener("click", function(){{ inp.value = b.getAttribute("data-pdu-suggest") || ""; form.requestSubmit(); }});
    }});
    stopBtn.addEventListener("click", function(){{ if (activeCtrl) activeCtrl.abort(); }});
    form.addEventListener("submit", async function(evt){{
      evt.preventDefault();
      var msg = (inp.value || "").trim();
      if (!msg) return;
      inp.value = "";
      history.push({{role: "user", content: msg}});
      var uRow = document.createElement("div");
      uRow.className = "flex justify-end";
      var uBub = document.createElement("div");
      uBub.className = "rounded-2xl px-4 py-2 bg-primary text-primary-foreground text-sm max-w-[80%]";
      uBub.textContent = msg;
      uRow.appendChild(uBub);
      log.appendChild(uRow);

      var aRow = document.createElement("div");
      aRow.className = "flex justify-start";
      var aWrap = document.createElement("div");
      aWrap.className = "rounded-2xl px-4 py-2.5 bg-muted text-foreground text-sm border border-border max-w-[85%] space-y-2";
      var toolsBox = document.createElement("div");
      toolsBox.className = "space-y-1";
      var textBox = document.createElement("div");
      textBox.className = "whitespace-pre-wrap";
      var widgetsBox = document.createElement("div");
      widgetsBox.className = "space-y-2";
      var citeBox = document.createElement("div");
      citeBox.className = "flex flex-wrap gap-1.5 pt-1";
      aWrap.appendChild(toolsBox); aWrap.appendChild(textBox); aWrap.appendChild(widgetsBox); aWrap.appendChild(citeBox);
      aRow.appendChild(aWrap);
      log.appendChild(aRow);
      log.scrollTop = log.scrollHeight;

      activeCtrl = new AbortController();
      stopBtn.classList.remove("hidden");
      sendBtn.disabled = true;
      var fullText = "";
      try {{
        var csrfMeta = document.querySelector("meta[name=pdu-csrf-token]");
        var headers = {{"Content-Type": "application/json"}};
        if (csrfMeta && csrfMeta.content) headers["X-CSRF-Token"] = csrfMeta.content;
        var resp = await fetch(endpoint, {{method: "POST", headers: headers, body: JSON.stringify({{message: msg, messages: history}}), signal: activeCtrl.signal}});
        var reader = resp.body.getReader();
        var dec = new TextDecoder();
        var buf = "";
        while (true) {{
          var part = await reader.read();
          if (part.done) break;
          buf += dec.decode(part.value, {{stream: true}});
          var blocks = buf.split("\\n\\n");
          buf = blocks.pop() || "";
          for (var i = 0; i < blocks.length; i++) {{
            var lines = blocks[i].split("\\n");
            var ev = "token", dataStr = "";
            lines.forEach(function(l){{
              if (l.indexOf("event:") === 0) ev = l.slice(6).trim();
              else if (l.indexOf("data:") === 0) dataStr += l.slice(5).trim();
            }});
            if (!dataStr) continue;
            var obj = JSON.parse(dataStr);
            if (ev === "token" && obj.text) {{ fullText += obj.text; textBox.textContent = fullText; }}
            else if (ev === "tool") {{
              var tid = "pdu-tool-" + String(obj.id || obj.name || "t").replace(/[^a-zA-Z0-9_-]/g, "_");
              var card = toolsBox.querySelector("#" + tid);
              if (!card) {{ card = document.createElement("div"); card.id = tid; card.className = "text-xs px-2.5 py-1.5 rounded border border-border bg-background/80 font-mono"; toolsBox.appendChild(card); }}
              card.textContent = "[" + (obj.status || "running") + "] " + (obj.name || "tool") + (obj.output ? " -> " + String(obj.output) : "");
            }}
            else if (ev === "component" && obj.html) {{
              var slot = document.createElement("div");
              slot.innerHTML = obj.html;
              widgetsBox.appendChild(slot);
              if (window.htmx && window.htmx.process) window.htmx.process(slot);
            }}
            else if (ev === "citation") {{
              var chip = document.createElement(obj.url ? "a" : "span");
              chip.className = "text-[11px] px-2 py-0.5 rounded bg-background border border-border text-muted-foreground";
              if (obj.url) {{ chip.href = obj.url; chip.target = "_blank"; chip.rel = "noopener"; }}
              chip.textContent = obj.title || obj.url || "Source";
              citeBox.appendChild(chip);
            }}
            else if (ev === "error") {{ textBox.textContent += "\\n[Error: " + (obj.error || "failed") + "]"; }}
            log.scrollTop = log.scrollHeight;
          }}
        }}
        if (fullText) history.push({{role: "assistant", content: fullText}});
      }} catch (e) {{
        if (e && e.name !== "AbortError") textBox.textContent += "\\n[Stream interrupted]";
      }} finally {{
        stopBtn.classList.add("hidden");
        sendBtn.disabled = false;
        activeCtrl = null;
      }}
    }});
  }})();</script>
</div>'''
