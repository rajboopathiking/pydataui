"""PyDataUI 2.2.0 — DX-first runtime hardening, offline queue, inline islands, canvas & bench tests."""
from __future__ import annotations

import json
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Any, Dict, Optional

from fastapi.testclient import TestClient
from pydantic import BaseModel

import pydataui as pdu
from pydataui import App
from pydataui.cli.bench import run_benchmark
from pydataui.islands import CanvasBoard, island
from pydataui.session import SessionManager
from pydataui.storage import MemorySessionStore


class _SlowSessionStore(MemorySessionStore):
    """Test store simulating slow external I/O on one session without stalling other sessions."""

    def __init__(self, slow_sid: str, delay_s: float = 0.12) -> None:
        super().__init__()
        self.slow_sid = slow_sid
        self.delay_s = delay_s

    def get(self, session_id: str) -> Optional[Dict[str, Any]]:
        if session_id == self.slow_sid:
            time.sleep(self.delay_s)
        return super().get(session_id)


def test_session_manager_no_cross_user_lock_contention():
    slow_store = _SlowSessionStore("slow_marker", delay_s=0.15)
    mgr = SessionManager("secret" * 8, store=slow_store)
    s_slow = mgr.create_session()
    s_fast = mgr.create_session()
    slow_store.slow_sid = s_slow.session_id

    fast_elapsed: list[float] = []
    t_slow = threading.Thread(target=lambda: mgr.get_session(s_slow.session_id))

    def _run_fast() -> None:
        time.sleep(0.02)
        t0 = time.perf_counter()
        got = mgr.get_session(s_fast.session_id)
        fast_elapsed.append(time.perf_counter() - t0)
        assert got is not None and got.session_id == s_fast.session_id

    t_fast = threading.Thread(target=_run_fast)
    t_slow.start()
    t_fast.start()
    t_slow.join()
    t_fast.join()

    # Fast session must finish well under slow_sid's 150ms I/O stall
    assert fast_elapsed and fast_elapsed[0] < 0.08


def test_inline_js_island_canvas_and_inspector_warnings():
    @island(
        "ZeroBuildWidget",
        inline_js="""
        export function mount(el, props) {
          el.textContent = "Widget:" + props.label;
        }
        """,
    )
    class ZeroBuildWidget(BaseModel):
        label: str

    comp = ZeroBuildWidget(label="Alpha")
    rendered = comp.render()
    assert "/_pdu/island/zerobuildwidget.js?v=" in rendered

    app = App(
        debug=True,
        offline_queue=True,
        slow_handler_warn_ms=10.0,
        session_warn_bytes=64,
        auto_discover=False,
    )

    @app.page("/")
    def home():
        time.sleep(0.025)
        pdu.session_state["big"] = "x" * 128
        return pdu.Box(
            comp,
            CanvasBoard(width=420, height=200, input_name="sig"),
        )

    client = TestClient(app.fastapi)
    page_resp = client.get("/")
    assert page_resp.status_code == 200
    assert '<meta name="pdu-offline-queue" content="1" />' in page_resp.text
    assert "/_pdu/island/canvasboard.js?v=" in page_resp.text

    # Inline ES modules served cleanly with ETag caching
    js_url = rendered.split('data-pdu-src="', 1)[1].split('"', 1)[0]
    js_resp = client.get(js_url)
    assert js_resp.status_code == 200
    assert "application/javascript" in js_resp.headers.get("content-type", "")
    assert "export function mount" in js_resp.text
    etag = js_resp.headers["etag"]
    assert client.get(js_url, headers={"If-None-Match": etag}).status_code == 304

    canvas_js = client.get("/_pdu/island/canvasboard.js")
    assert canvas_js.status_code == 200
    assert "pointerdown" in canvas_js.text

    # Enhanced service worker + offline bridge hooks
    sw_resp = client.get("/_pdu/sw.js")
    assert sw_resp.status_code == 200
    assert "DOC_FALLBACK = true" in sw_resp.text
    assert "/_pdu/island/" in sw_resp.text

    bridge = client.get("/_pdu/static/js/pdu-bridge.js")
    assert bridge.status_code == 200
    assert "flushOfflineQueue" in bridge.text

    # Inspector surfaces slow_handler and large_session warnings cleanly
    insp = client.get("/_pdu/inspector.json").json()
    warn_types = {w["type"] for w in insp["warnings"]}
    assert "slow_handler" in warn_types
    assert "large_session" in warn_types
    assert "Runtime &amp; Session Guardrail Warnings" in client.get("/_pdu/inspector").text


def test_offline_banner_and_track1_canvas_dx():
    pdu.reset()
    try:
        pdu.set_page_config(title="Offline DX", offline_queue=True)

        @pdu.page("/")
        def index():
            pdu.offline_banner("Saved offline")
            pdu.canvas(width=300, height=150, input_name="sketch")

        client = TestClient(pdu.get_app().fastapi)
        resp = client.get("/")
        assert resp.status_code == 200
        assert "data-pdu-offline-banner" in resp.text
        assert "Saved offline" in resp.text
        assert 'data-pdu-island="CanvasBoard"' in resp.text
        assert '<meta name="pdu-offline-queue" content="1" />' in resp.text
    finally:
        pdu.reset()


def test_async_event_handler_does_not_block_health_endpoint():
    import asyncio
    import httpx
    from pydataui import State, button

    app = App(auto_discover=False)

    class SlowWorkerState(State):
        done: int = 0

        def slow_compute(self):
            time.sleep(0.15)
            self.done += 1

    @app.page("/")
    def home():
        return button("Run", on_click=SlowWorkerState.slow_compute)

    client = TestClient(app.fastapi)
    csrf_tok = client.get("/_pdu/csrf").json()["csrf_token"]
    sess_cookie = client.cookies.get("pdu-session")

    async def _race():
        transport = httpx.ASGITransport(app=app.fastapi)
        async with httpx.AsyncClient(
            transport=transport,
            base_url="http://testserver",
            cookies={"pdu-session": sess_cookie} if sess_cookie else {},
        ) as ac:
            t_ev = asyncio.create_task(
                ac.post(
                    "/_pdu/event/SlowWorkerState/slow_compute",
                    headers={"X-CSRF-Token": csrf_tok, "HX-Request": "true"},
                )
            )
            await asyncio.sleep(0.02)
            t0 = time.perf_counter()
            h_resp = await ac.get("/_pdu/health")
            health_ms = (time.perf_counter() - t0) * 1000.0
            ev_resp = await t_ev
            return h_resp.status_code, health_ms, ev_resp.status_code

    h_code, health_ms, ev_code = asyncio.run(_race())
    assert h_code == 200
    assert ev_code == 200
    # Sync action ran off the event loop in threadpool, so health responded well under 150ms
    assert health_ms < 100.0


def test_cli_add_island_and_bench_command(tmp_path: Path, monkeypatch):
    import argparse
    import io
    from contextlib import redirect_stdout
    from pydataui.cli.add import add_component
    from pydataui.cli.bench import bench_cmd

    # 1. `pydataui add island RevenueChart`
    work_dir = tmp_path / "proj"
    work_dir.mkdir()
    monkeypatch.chdir(work_dir)
    add_component(argparse.Namespace(component="island", name="RevenueChart", dir="components/shadcn"))
    assert (work_dir / "package.json").is_file()
    assert (work_dir / "vite.config.js").is_file()
    jsx = work_dir / "islands" / "revenuechart.jsx"
    assert jsx.is_file()
    jsx_text = jsx.read_text(encoding="utf-8")
    assert "function RevenueChart(" in jsx_text
    assert "export function mount" in jsx_text

    # 2. Direct Python `run_benchmark` + `bench_cmd --json`
    app = App(auto_discover=False)

    @app.page("/")
    def home():
        return pdu.text("Bench OK")

    report = run_benchmark(app, path="/", requests=20, concurrency=4)
    assert report["requests"] == 20
    assert report["errors"] == 0
    assert report["rps"] > 0
    assert report["session_isolation_ok"] is True

    app_file = work_dir / "bench_app.py"
    app_file.write_text(
        '''import pydataui as pdu
app = pdu.App(auto_discover=False)

@app.page("/")
def home():
    return pdu.text("CLI Bench")
''',
        encoding="utf-8",
    )
    buf = io.StringIO()
    with redirect_stdout(buf):
        rc = bench_cmd(
            argparse.Namespace(
                file=str(app_file),
                path="/",
                requests=16,
                concurrency=4,
                json=True,
                fail_p95_ms=None,
            )
        )
    assert rc == 0
    cli_rep = json.loads(buf.getvalue())
    assert cli_rep["errors"] == 0
    assert cli_rep["session_isolation_ok"] is True
