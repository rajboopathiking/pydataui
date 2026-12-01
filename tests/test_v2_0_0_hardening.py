"""PyDataUI v2.0.0 — production hardening coverage."""
import datetime
import json
import math
import re
import secrets
import time

import pytest

import pydataui as pdu
from pydataui import App
from pydataui import tasks as task_module
from pydataui.components import Button, Heading
from pydataui.exceptions import ConcurrencyError
from pydataui.tasks import TaskRegistry, task_payload


async def _get(app, path, headers=None):
    return await app._engine.dispatch_request("GET", path, "", headers or {}, "")


async def _post(app, path, headers=None, body=""):
    return await app._engine.dispatch_request("POST", path, "", headers or {}, body)


def _browser(body, headers):
    token = re.search(r'name="pdu-csrf-token" content="([^"]+)"', body).group(1)
    cookie = headers["set-cookie"].split(";", 1)[0]
    return {"cookie": cookie, "x-csrf-token": token}


# ---------------------------------------------------------------------------
# Task JSON safety, retention, cancellation
# ---------------------------------------------------------------------------

def test_task_payload_is_json_safe():
    payload = task_payload({
        "result": {"when": datetime.datetime(2026, 1, 2, 3, 4, 5), "tags": {"a", "b"}},
        "score": float("nan"),
        "values": (1, 2),
    })
    assert payload["result"]["tags"] in (["a", "b"], ["b", "a"])
    assert isinstance(payload["result"]["when"], str)
    assert payload["score"] is None
    assert payload["values"] == [1, 2]
    json.dumps(payload)


def test_task_registry_ttl_and_capacity():
    ttl_registry = TaskRegistry(max_tasks=10, ttl_seconds=0.01)
    first = ttl_registry.create(lambda: None)
    ttl_registry.complete(first)
    time.sleep(0.02)
    assert ttl_registry.get(first) is None

    registry = TaskRegistry(max_tasks=2, ttl_seconds=60)
    for _ in range(3):
        registry.create(lambda: None)
    assert len(registry.all()) <= 2


def test_task_registry_cancels_and_ignores_late_completion():
    registry = TaskRegistry(max_tasks=10, ttl_seconds=60)
    task_id = registry.create(lambda: None)
    assert registry.cancel(task_id) is True
    assert registry.get(task_id)["status"] == "cancelled"
    registry.complete(task_id, result="late")
    assert registry.get(task_id)["status"] == "cancelled"
    assert registry.cancel(task_id) is False


def test_background_cancel_api_marks_terminal():
    @pdu.background
    def slow():
        time.sleep(0.15)
        return "finished"

    task_id = slow()
    assert pdu.cancel_task(task_id) is True
    record = task_module.registry.wait(task_id, timeout=5)
    assert record["status"] == "cancelled"


@pytest.mark.anyio
async def test_task_route_owner_scoping_and_cancelled_stream():
    app = App(auto_discover=False)
    task_id = task_module.registry.create(lambda: None, owner_session_id="owner-a")
    task_module.registry.complete(task_id, result={"when": datetime.date(2026, 1, 1)})

    status, _, _ = await _get(app, f"/_pdu/tasks/{task_id}")
    assert status == 403

    cancelled = task_module.registry.create(lambda: None)
    task_module.registry.cancel(cancelled)
    status, stream, _ = await _get(app, f"/_pdu/tasks/{cancelled}/stream")
    assert status == 200
    assert stream.startswith("retry: 3000")
    assert '"status": "cancelled"' in stream

    for tid in (task_id, cancelled):
        task_module.registry._tasks.pop(tid, None)


@pytest.mark.anyio
async def test_task_json_route_serializes_non_json_result():
    app = App(auto_discover=False)
    task_id = task_module.registry.create(lambda: None)
    task_module.registry.complete(task_id, result={"when": datetime.date(2026, 1, 1)})

    status, body, _ = await _get(app, f"/_pdu/tasks/{task_id}")
    assert status == 200
    data = json.loads(body)
    assert data["status"] == "done"
    assert data["result"]["when"] == "2026-01-01"
    task_module.registry._tasks.pop(task_id, None)


# ---------------------------------------------------------------------------
# Virtual table ownership + clamping
# ---------------------------------------------------------------------------

@pytest.mark.anyio
async def test_virtual_table_owner_scoping_and_limit_clamp():
    pd = pytest.importorskip("pandas")
    from pydataui.components.data_science import _vtable_sources, register_virtual_table

    app = App(auto_discover=False)
    df = pd.DataFrame({"id": range(1000)})
    register_virtual_table("owned-table", df, owner_session_id="owner-a")
    try:
        status, _, _ = await _get(app, "/_pdu/vtable/owned-table")
        assert status == 403
    finally:
        _vtable_sources.pop("owned-table", None)

    register_virtual_table("open-table", df)
    try:
        status, body, _ = await _get(app, "/_pdu/vtable/open-table?limit=100000")
        assert status == 200
        payload = json.loads(body)
        assert payload["limit"] == 500
        assert len(payload["rows"]) == 500
    finally:
        _vtable_sources.pop("open-table", None)


# ---------------------------------------------------------------------------
# Signed cookie configuration plumbing
# ---------------------------------------------------------------------------

def test_signed_store_reads_app_config(tmp_path):
    secret_file = tmp_path / "signed.secret"
    app = App(
        storage="signed",
        session_secret_file=str(secret_file),
        session_cookie_max_bytes=999,
        auto_discover=False,
    )
    store = app._session_manager._store
    assert store._max_cookie_bytes == 999
    assert secret_file.exists()
    assert secret_file.read_text().strip() == store.secret == app.config.session_secret

    with pytest.raises(ConcurrencyError):
        store.encode_cookie_value({"session_id": "x", "data": {"blob": secrets.token_hex(5000)}})


# ---------------------------------------------------------------------------
# Static pages: revalidation, forwarded URLs, robots
# ---------------------------------------------------------------------------

@pytest.mark.anyio
async def test_static_page_revalidate_and_forwarded_urls():
    app = App(auto_discover=False)
    content = {"value": "first"}

    @app.static_page("/about", title="About", revalidate=True, cache_max_age=60)
    def about():
        return Heading(content["value"])

    headers = {"x-forwarded-proto": "https", "x-forwarded-host": "cdn.example.com"}
    status, body, resp_headers = await _get(app, "/about", headers)
    assert status == 200
    assert "first" in body
    assert '<link rel="canonical" href="https://cdn.example.com/about" />' in body
    assert resp_headers["cache-control"] == "public, max-age=60, must-revalidate"

    content["value"] = "second"
    status, body, resp_headers = await _get(app, "/about", headers)
    assert status == 200
    assert "second" in body
    etag = resp_headers["etag"]

    status, _, _ = await _get(app, "/about", {**headers, "If-None-Match": etag})
    assert status == 304


@pytest.mark.anyio
async def test_robots_and_sitemap_metadata():
    app = App(auto_discover=False)

    @app.static_page("/pricing", title="Pricing")
    def pricing():
        return Heading("Pricing")

    status, robots, _ = await _get(app, "/robots.txt")
    assert status == 200
    assert "Sitemap: http://testserver/sitemap.xml" in robots

    status, sitemap, _ = await _get(app, "/sitemap.xml")
    assert status == 200
    assert "<loc>http://testserver/pricing</loc>" in sitemap
    assert "<lastmod>" in sitemap


# ---------------------------------------------------------------------------
# query_state URL fidelity
# ---------------------------------------------------------------------------

def test_query_state_list_coercion():
    from pydataui.dx import _coerce_query_value

    assert _coerce_query_value(["x"], "a,b") == ["a", "b"]
    assert _coerce_query_value(["x"], "a") == ["a"]
    assert _coerce_query_value(["x"], ["a", "b"]) == ["a", "b"]


@pytest.mark.anyio
async def test_query_state_preserves_extra_params_and_lists():
    app = App(auto_discover=False)

    from pydataui import State

    class QsState(State):
        __actions__ = ("refresh",)

        def refresh(self):
            pass

    @app.page("/qs", public=True)
    def qs():
        pdu.query_state({"region": "APAC", "tags": ["all"]})
        return Button("Refresh", on_click=QsState.refresh)

    status, body, headers = await _get(app, "/qs?region=EMEA&page=3", {"accept": "text/html"})
    assert status == 200
    auth = _browser(body, headers)
    action = re.search(r'/_pdu/event/QsState/([A-Za-z0-9_]+)', body)
    assert action is not None
    status, _, resp_headers = await _post(
        app,
        f"/_pdu/event/QsState/{action.group(1)}",
        {
            **auth,
            "HX-Request": "true",
            "HX-Current-URL": "http://testserver/qs?region=EMEA&page=3&tags=a&tags=b",
        },
        "",
    )
    assert status == 200
    pushed = resp_headers.get("hx-push-url", "")
    assert "region=EMEA" in pushed
    assert "page=3" in pushed
    assert "tags=a" in pushed and "tags=b" in pushed
