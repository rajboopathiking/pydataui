"""
Tests for Jupyter / Colab Notebook, active asyncio event loop, background thread execution,
port reuse on cell re-runs, and server-before-tunnel startup order.
"""
import asyncio
import socket
import threading
import time

import httpx
import pytest

import pydataui as pdu


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


@pytest.mark.anyio
async def test_dx_run_and_rerun_inside_active_event_loop():
    pdu.reset()
    pdu.set_page_config(title="Notebook App", layout="wide", theme="zinc", dark_mode=True)
    with pdu.sidebar():
        with pdu.flex(direction="col", justify="center", align="center", gap=4):
            pdu.subheader("Hi welcome to the Demo")
            pdu.header("Hello")
            pdu.write("Running seamlessly inside notebook event loop")

    port = _free_port()
    try:
        app = pdu.run(port=port, share=False)
        assert app.config.version == pdu.__version__

        async with httpx.AsyncClient() as hc:
            r1 = await hc.get(f"http://127.0.0.1:{port}/")
            assert r1.status_code == 200
            assert "Hi welcome to the Demo" in r1.text

        # Re-running the cell on the same port restarts cleanly instead of Errno 48
        pdu.run(port=port, share=False)
        async with httpx.AsyncClient() as hc:
            r2 = await hc.get(f"http://127.0.0.1:{port}/_pdu/health")
            assert r2.status_code == 200
            assert r2.json()["version"] == pdu.__version__
    finally:
        pdu.stop()
        pdu.reset()


@pytest.mark.anyio
async def test_notebook_mode_auto_picks_free_port_when_occupied():
    pdu.reset()
    pdu.title("Auto Port App")

    blocker = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    blocker.bind(("127.0.0.1", 0))
    blocker.listen(1)
    occupied_port = int(blocker.getsockname()[1])

    try:
        app = pdu.run(port=occupied_port, share=False)
        chosen_port = getattr(app._engine._active_server.config, "port", occupied_port)
        assert chosen_port != occupied_port
        async with httpx.AsyncClient() as hc:
            res = await hc.get(f"http://127.0.0.1:{chosen_port}/_pdu/health")
            assert res.status_code == 200
    finally:
        pdu.stop()
        blocker.close()
        pdu.reset()


@pytest.mark.anyio
async def test_fastapi_engine_run_directly_inside_running_loop():
    pdu.reset()
    pdu.title("Engine Direct Loop Test")
    app = pdu.get_app()
    port = _free_port()
    try:
        app._engine.run(host="127.0.0.1", port=port)
        async with httpx.AsyncClient() as hc:
            res = await hc.get(f"http://127.0.0.1:{port}/")
            assert res.status_code == 200
            assert "Engine Direct Loop Test" in res.text
    finally:
        app.stop()
        pdu.reset()


@pytest.mark.anyio
async def test_share_tunnel_starts_after_local_server_is_healthy(monkeypatch):
    pdu.reset()
    pdu.title("Tunnel Ordering Test")
    port = _free_port()
    seen = {"server_healthy_when_tunnel_created": False}

    import pydataui.tunnel as tunnel_mod

    class FakeTunnelManager:
        def __init__(self, port=None, host="127.0.0.1"):
            self.port = port
            self.host = host
            self.public_url = None
            self._provider_name = "cloudflared"

        def create_tunnel(self, port=None, **kwargs):
            import urllib.request
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/_pdu/health", timeout=2.0) as resp:
                seen["server_healthy_when_tunnel_created"] = (resp.status == 200)
            self.public_url = "https://mock-test-notebook.trycloudflare.com"
            return self.public_url

        def stop_tunnel(self):
            self.public_url = None

    monkeypatch.setattr(tunnel_mod, "TunnelManager", FakeTunnelManager)

    try:
        app = pdu.run(port=port, share=True)
        assert seen["server_healthy_when_tunnel_created"] is True
        assert getattr(app, "_public_url", None) == "https://mock-test-notebook.trycloudflare.com"
    finally:
        pdu.stop()
        pdu.reset()


def test_background_thread_run_serves_and_stops_cleanly():
    pdu.reset()
    pdu.title("Threaded App")
    port = _free_port()

    t = threading.Thread(target=pdu.run, kwargs={"port": port, "share": False}, daemon=True)
    t.start()

    import urllib.request
    deadline = time.time() + 8.0
    status = None
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/_pdu/health", timeout=1.0) as resp:
                status = resp.status
                break
        except Exception:
            time.sleep(0.1)

    try:
        assert status == 200
        assert t.is_alive() is True
    finally:
        pdu.stop()
        t.join(timeout=3.0)
        pdu.reset()
