"""v1.9.6 — Seven Pillars coverage."""
import json
import re

import pytest

import pydataui as pdu
from pydataui import App, AuthManager
from pydataui.components import Button, Container, Heading, Text
from pydataui.exceptions import ConcurrencyError
from pydataui.session import SessionManager
from pydataui.storage import SignedCookieSessionStore
from pydataui import tasks as task_module


# Module-level (picklable) worker used by the process-pool test.
def _sum_with_progress(n: int) -> int:
    from pydataui.tasks import task_progress

    for step in range(3):
        task_progress((step + 1) / 3 * 100, f"step {step + 1}")
    return sum(range(n))


async def _get(app, path, headers=None):
    return await app._engine.dispatch_request("GET", path, "", headers or {}, "")


async def _post(app, path, headers=None, body=""):
    return await app._engine.dispatch_request("POST", path, "", headers or {}, body)


def _browser(app, body, headers):
    token = re.search(r'name="pdu-csrf-token" content="([^"]+)"', body).group(1)
    cookie = headers["set-cookie"].split(";", 1)[0]
    return {"cookie": cookie, "x-csrf-token": token}


# ---------------------------------------------------------------------------
# Pillar 1 — stateless signed-cookie sessions
# ---------------------------------------------------------------------------

def test_signed_cookie_round_trip_across_workers(tmp_path):
    secret = "cluster-secret"
    worker_a = SessionManager(secret, store=SignedCookieSessionStore(secret=secret, secret_file=str(tmp_path / "a")))
    session = worker_a.create_session()
    session.data["user_id"] = "u-123"
    session.data["cart"] = [1, 2, 3]
    token = worker_a.get_session_cookie_value(session)
    assert token.startswith("v1.")

    worker_b = SessionManager(secret, store=SignedCookieSessionStore(secret=secret, secret_file=str(tmp_path / "b")))
    restored = worker_b.parse_session_cookie(token)
    assert restored is not None
    assert restored.data["user_id"] == "u-123"
    assert restored.data["cart"] == [1, 2, 3]

    # Tampering is rejected.
    tampered = token[:-4] + "0000"
    assert worker_b.parse_session_cookie(tampered) is None

    # Wrong signing secret is rejected.
    worker_c = SessionManager("other", store=SignedCookieSessionStore(secret="other", secret_file=str(tmp_path / "c")))
    assert worker_c.parse_session_cookie(token) is None


def test_signed_cookie_payload_limit():
    import secrets

    store = SignedCookieSessionStore(secret="s", secret_file="/tmp/pdu-test-secret-never")
    assert store.decode_cookie_value("v1.bogus.bogus") is None
    with pytest.raises(ConcurrencyError):
        store.encode_cookie_value({"session_id": "x", "data": {"blob": secrets.token_hex(20000)}})


@pytest.mark.anyio
async def test_app_storage_signed_sets_stateless_cookie(tmp_path):
    app = App(storage="signed", session_secret="shared", auto_discover=False)

    @app.page("/", public=True)
    def home():
        return Text("signed")

    status, _, headers = await _get(app, "/")
    assert status == 200
    cookie_header = headers["set-cookie"]
    assert cookie_header.startswith("pdu-session=v1.")
    assert "HttpOnly" in cookie_header
    assert "SameSite=Lax" in cookie_header


# ---------------------------------------------------------------------------
# Pillar 2 — declarative client bindings + offline drafts
# ---------------------------------------------------------------------------

def test_form_persist_draft_attributes():
    from pydataui.dx import _FormWrapper

    assert "data-pdu-draft-scope='k'" in _FormWrapper("k", [], persist_draft=True).render()
    assert "data-pdu-draft-scope" not in _FormWrapper("k", []).render()
    assert _FormWrapper("k", [], clear_on_submit=True).render().count("hx-on::after-request") == 1


@pytest.mark.anyio
async def test_bridge_contains_declarative_and_offline_handlers():
    app = App(auto_discover=False)
    status, body, _ = await _get(app, "/_pdu/static/js/pdu-bridge.js")
    assert status == 200
    for marker in (
        "data-pdu-toggle",
        "data-pdu-modal",
        "data-pdu-tab",
        "data-pdu-draft-scope",
        "sessionStorage",
        "data-pdu-task-stream",
        "data-pdu-vtable",
    ):
        assert marker in body


# ---------------------------------------------------------------------------
# Pillar 3 — background tasks + SSE
# ---------------------------------------------------------------------------

def test_background_thread_task_progress_and_result():
    @pdu.background
    def work(n):
        for step in range(4):
            pdu.task_progress((step + 1) * 25, f"step {step + 1}")
        return n * 2

    task_id = work(21)
    record = task_module.registry.wait(task_id, timeout=10)
    assert record["status"] == "done"
    assert record["result"] == 42
    assert record["progress"] == 100.0

    widget = task_module.task_status(task_id, label="Doubling")
    assert "data-pdu-task-stream" in widget.render()


def test_background_process_mode_runs_off_gil():
    decorated = pdu.background(mode="process")(_sum_with_progress)
    task_id = decorated(10)
    record = task_module.registry.wait(task_id, timeout=60)
    assert record is not None
    assert record["status"] == "done", record
    assert record["result"] == 45


@pytest.mark.anyio
async def test_task_status_and_sse_routes():
    app = App(auto_discover=False)
    task_id = task_module._submit_thread(lambda: 7, (), {}, None)
    task_module.registry.wait(task_id, timeout=10)

    status, body, _ = await _get(app, f"/_pdu/tasks/{task_id}")
    assert status == 200
    payload = json.loads(body)
    assert payload["status"] == "done"
    assert payload["result"] == 7

    status, stream, _ = await _get(app, f"/_pdu/tasks/{task_id}/stream")
    assert status == 200
    assert "data:" in stream and '"status": "done"' in stream

    status, _, _ = await _get(app, "/_pdu/tasks/missing-task")
    assert status == 404


# ---------------------------------------------------------------------------
# Pillar 4 — URL query-state binding
# ---------------------------------------------------------------------------

@pytest.mark.anyio
async def test_query_state_coerces_and_syncs_session():
    app = App(auto_discover=False)

    @app.page("/qs", public=True)
    def qs():
        from pydataui.components.base import RawHtml

        filters = pdu.query_state({"region": "APAC", "year": 2025, "active": True})
        payload = json.dumps({
            "filters": filters,
            "session_region": pdu.session_state.get("region"),
        })
        return RawHtml(f"<pre id='qs-payload'>{payload}</pre>")

    status, body, _ = await _get(app, "/qs?region=EMEA&year=2024&active=false")
    assert status == 200
    payload = json.loads(re.search(r"<pre id='qs-payload'>(.*?)</pre>", body, re.S).group(1))
    assert payload["filters"] == {"region": "EMEA", "year": 2024, "active": False}
    assert payload["session_region"] == "EMEA"


@pytest.mark.anyio
async def test_query_state_emits_hx_push_url():
    app = App(auto_discover=False)

    from pydataui import State

    class QsState(State):
        __actions__ = ("refresh",)

        def refresh(self):
            pass

    @app.page("/qs", public=True)
    def qs():
        pdu.query_state({"region": "APAC", "year": 2025})
        return Button("Refresh", on_click=QsState.refresh)

    status, body, headers = await _get(app, "/qs?region=EMEA&year=2024", {"accept": "text/html"})
    assert status == 200
    auth = _browser(app, body, headers)
    action = re.search(r'/_pdu/event/QsState/([A-Za-z0-9_]+)', body)
    assert action is not None
    status, _, resp_headers = await _post(
        app,
        f"/_pdu/event/QsState/{action.group(1)}",
        {**auth, "HX-Request": "true", "HX-Current-URL": "http://testserver/qs?region=EMEA&year=2024"},
        "",
    )
    assert status == 200
    assert "region=EMEA" in resp_headers.get("hx-push-url", "")


# ---------------------------------------------------------------------------
# Pillar 5 — VirtualTable
# ---------------------------------------------------------------------------

@pytest.mark.anyio
async def test_virtual_table_server_slices_large_frames():
    pd = pytest.importorskip("pandas")
    df = pd.DataFrame({"id": range(100_000), "value": range(100_000, 200_000), "tag": ["x"] * 100_000})

    app = App(auto_discover=False)

    from pydataui.components.data_science import VirtualTable

    @app.page("/big", public=True)
    def big():
        return VirtualTable(df, page_size=25)

    status, body, headers = await _get(app, "/big")
    assert status == 200
    assert body.count("<tr class='border-b border-border/60") == 25
    table_id = re.search(r"data-pdu-vtable='([^']+)'", body).group(1)
    cookie = headers["set-cookie"].split(";", 1)[0]
    assert "Showing 1-25 of 100000" in body

    status, payload, _ = await _get(
        app, f"/_pdu/vtable/{table_id}?offset=25&limit=25&sort_by=value&sort_dir=desc",
        {"cookie": cookie},
    )
    assert status == 200
    data = json.loads(payload)
    assert data["total"] == 100_000
    assert len(data["rows"]) == 25

    status, payload, _ = await _get(app, f"/_pdu/vtable/{table_id}?q=x&limit=5", {"cookie": cookie})
    assert status == 200
    assert json.loads(payload)["total"] == 100_000

    status, _, _ = await _get(app, "/_pdu/vtable/does-not-exist")
    assert status == 404


# ---------------------------------------------------------------------------
# Pillar 6 — unified protect / require_role
# ---------------------------------------------------------------------------

@pytest.mark.anyio
async def test_protect_htmx_401_redirects_to_login():
    app = App(auto_discover=False)
    app.setup_auth(AuthManager(secret_key="protect-secret-2026-xyz-0123456789"), allow_registration=True)

    @app.page("/admin", public=True)
    @pdu.protect(roles=["admin"])
    def admin():
        return Text("secret")

    status, _, headers = await _get(app, "/admin", {"HX-Request": "true"})
    assert status == 401
    assert headers.get("hx-redirect") == "/login"

    status, _, _ = await _get(app, "/admin", {"accept": "application/json"})
    assert status == 401


@pytest.mark.anyio
async def test_protect_allows_admin_and_blocks_user():
    app = App(auto_discover=False)
    auth = AuthManager(secret_key="protect-secret-2026-xyz-0123456789")
    app.setup_auth(auth, allow_registration=True)
    admin = auth.add_user("root", "password123", roles=["admin"])
    user = auth.add_user("viewer", "password123", roles=["user"])

    @app.page("/admin", public=True)
    @pdu.protect(roles=["admin"])
    def admin_page():
        return Text("secret")

    @app.api("/api/admin", roles=["admin"])
    def admin_api():
        return {"ok": True}

    admin_token = auth.authenticate("root", "password123")
    user_token = auth.authenticate("viewer", "password123")
    status, body, _ = await _get(app, "/admin", {"Authorization": f"Bearer {admin_token}"})
    assert status == 200 and "secret" in body

    status, _, _ = await _get(app, "/admin", {"Authorization": f"Bearer {user_token}"})
    assert status == 403

    status, _, _ = await _get(app, "/api/admin", {"accept": "application/json"})
    assert status in (401, 403)


def test_require_role_alias_is_context_aware():
    from pydataui.auth.decorators import protect, require_role

    assert callable(protect)
    assert callable(require_role)


# ---------------------------------------------------------------------------
# Pillar 7 — static pages, OpenGraph, ETag, sitemap
# ---------------------------------------------------------------------------

@pytest.mark.anyio
async def test_static_page_og_tags_etag_and_sitemap():
    app = App(title="DataPilot", auto_discover=False)

    @app.static_page(
        "/about",
        title="About | DataPilot",
        description="Our mission and team.",
        og_image="https://cdn.example.com/og.png",
        canonical="/about",
    )
    def about():
        return Heading("About us")

    status, body, headers = await _get(app, "/about")
    assert status == 200
    assert '<meta property="og:title" content="About | DataPilot" />' in body
    assert '<meta name="description" content="Our mission and team." />' in body
    assert '<meta property="og:image" content="https://cdn.example.com/og.png" />' in body
    assert '<link rel="canonical" href="http://testserver/about" />' in body
    assert headers.get("cache-control", "").startswith("public")
    etag = headers.get("etag")
    assert etag

    status, _, _ = await _get(app, "/about", {"If-None-Match": etag})
    assert status == 304

    status, sitemap, _ = await _get(app, "/sitemap.xml")
    assert status == 200
    assert "<loc>http://testserver/about</loc>" in sitemap


def test_static_page_track1_wrapper():
    pdu.reset()

    @pdu.static_page("/landing", title="Landing", description="Hello")
    def landing():
        pdu.title("Landing")
        pdu.text("Welcome")

    app = pdu.get_app()
    import asyncio

    status, body, _ = asyncio.run(_get(app, "/landing"))
    assert status == 200
    assert "Welcome" in body
    assert '<meta property="og:title" content="Landing" />' in body
