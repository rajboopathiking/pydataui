"""PyDataUI 2.2.0 — Comprehensive tests for all 6 Next-Level Platform features."""
from __future__ import annotations

import asyncio
import json
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import pytest
from fastapi.testclient import TestClient
from pydantic import BaseModel, ValidationError

import pydataui as pdu
from pydataui import App
from pydataui.auth import AuthManager, GitHubOAuth, GoogleOAuth, OIDCProvider, LoginPage
from pydataui.cron import next_cron_delay, parse_cron_field
from pydataui.db import Model, TableRepository, migrate_models
from pydataui.exceptions import ConcurrencyError
from pydataui.islands import build_islands, island
from pydataui.redis_backend import RedisAuthStore, RedisSessionStore, RedisSharedCache
from pydataui.storage import Database


# ---------------------------------------------------------------------------
# In-memory Redis test double (no external redis-server required)
# ---------------------------------------------------------------------------

class _FakePipeline:
    def __init__(self, store: "_FakeRedis") -> None:
        self._store = store
        self._ops: List[Any] = []
        self._watched: Dict[str, Any] = {}

    def watch(self, key: str) -> None:
        self._watched[key] = self._store._kv.get(key)

    def get(self, key: str) -> Optional[bytes]:
        return self._store.get(key)

    def multi(self) -> None:
        self._ops.clear()

    def set(self, key: str, value: Any, px: Optional[int] = None, ex: Optional[int] = None) -> "_FakePipeline":
        self._ops.append(("set", key, value, px, ex))
        return self

    def execute(self) -> List[Any]:
        for wk, wval in self._watched.items():
            if self._store._kv.get(wk) != wval:
                self._store._raise_watch_error()
        results = []
        for op in self._ops:
            if op[0] == "set":
                results.append(self._store.set(op[1], op[2], px=op[3], ex=op[4]))
        self._ops.clear()
        self._watched.clear()
        return results

    def reset(self) -> None:
        self._ops.clear()
        self._watched.clear()


class _FakeWatchError(Exception):
    pass


class _FakeRedis:
    def __init__(self) -> None:
        self._kv: Dict[str, bytes] = {}
        self._exp: Dict[str, float] = {}
        self._sets: Dict[str, set] = {}
        self._hashes: Dict[str, Dict[bytes, bytes]] = {}
        self.published: List[tuple[str, Any]] = []

    def _raise_watch_error(self) -> None:
        raise _FakeWatchError("WATCH key modified")

    def _prune(self, key: str) -> None:
        exp = self._exp.get(key)
        if exp is not None and time.time() >= exp:
            self._kv.pop(key, None)
            self._sets.pop(key, None)
            self._hashes.pop(key, None)
            self._exp.pop(key, None)

    @staticmethod
    def _to_bytes(val: Any) -> bytes:
        if isinstance(val, bytes):
            return val
        return str(val).encode("utf-8")

    def get(self, key: str) -> Optional[bytes]:
        self._prune(key)
        return self._kv.get(key)

    def set(self, key: str, value: Any, px: Optional[int] = None, ex: Optional[int] = None) -> bool:
        self._kv[key] = self._to_bytes(value)
        if px is not None:
            self._exp[key] = time.time() + (px / 1000.0)
        elif ex is not None:
            self._exp[key] = time.time() + float(ex)
        return True

    def setex(self, key: str, time_sec: int, value: Any) -> bool:
        return self.set(key, value, ex=int(time_sec))

    def delete(self, *keys: str) -> int:
        cnt = 0
        for k in keys:
            if k in self._kv or k in self._sets or k in self._hashes:
                cnt += 1
            self._kv.pop(k, None)
            self._sets.pop(k, None)
            self._hashes.pop(k, None)
            self._exp.pop(k, None)
        return cnt

    def incr(self, key: str) -> int:
        self._prune(key)
        cur = int(self._kv.get(key, b"0")) + 1
        self._kv[key] = str(cur).encode("utf-8")
        return cur

    def expire(self, key: str, seconds: int) -> bool:
        self._exp[key] = time.time() + float(seconds)
        return True

    def ttl(self, key: str) -> int:
        self._prune(key)
        exp = self._exp.get(key)
        if exp is None:
            return -1
        return max(0, int(exp - time.time()))

    def sadd(self, key: str, *members: Any) -> int:
        s = self._sets.setdefault(key, set())
        before = len(s)
        for m in members:
            s.add(self._to_bytes(m))
        return len(s) - before

    def srem(self, key: str, *members: Any) -> int:
        s = self._sets.get(key, set())
        removed = 0
        for m in members:
            bm = self._to_bytes(m)
            if bm in s:
                s.remove(bm)
                removed += 1
        return removed

    def smembers(self, key: str) -> set:
        self._prune(key)
        return set(self._sets.get(key, set()))

    def hset(self, key: str, field: Any, value: Any) -> int:
        h = self._hashes.setdefault(key, {})
        bf = self._to_bytes(field)
        is_new = bf not in h
        h[bf] = self._to_bytes(value)
        return 1 if is_new else 0

    def hget(self, key: str, field: Any) -> Optional[bytes]:
        self._prune(key)
        return self._hashes.get(key, {}).get(self._to_bytes(field))

    def hgetall(self, key: str) -> Dict[bytes, bytes]:
        self._prune(key)
        return dict(self._hashes.get(key, {}))

    def hdel(self, key: str, *fields: Any) -> int:
        h = self._hashes.get(key, {})
        removed = 0
        for f in fields:
            if h.pop(self._to_bytes(f), None) is not None:
                removed += 1
        return removed

    def pipeline(self) -> _FakePipeline:
        return _FakePipeline(self)

    def publish(self, channel: str, payload: Any) -> int:
        self.published.append((channel, payload))
        return 1


# ---------------------------------------------------------------------------
# Pillar 1: Declarative Models, Additive Migrations & Auto-Admin CRUD
# ---------------------------------------------------------------------------

def test_pillar1_model_migrations_crud_and_admin_rbac(tmp_path: Path):
    db_file = tmp_path / "models.db"

    class CustomerV1(Model):
        __tablename__ = "v22_customers"
        id: Optional[int] = None
        name: str
        plan: str = "starter"
        active: bool = True

    db = Database(f"sqlite:///{db_file}")
    mig1 = migrate_models(CustomerV1, db=db)
    assert "v22_customers" in mig1["created"]

    repo = TableRepository(CustomerV1, db)
    alice = repo.insert({"name": "Alice", "plan": "pro", "active": True})
    assert alice.id == 1
    assert alice.plan == "pro"
    assert repo.count() == 1

    # Additive schema evolution (ADD COLUMN mrr)
    class CustomerV2(Model):
        __tablename__ = "v22_customers"
        id: Optional[int] = None
        name: str
        plan: str = "starter"
        active: bool = True
        mrr: float = 99.5

    mig2 = migrate_models(CustomerV2, db=db)
    assert "v22_customers" in mig2["altered"]
    assert "mrr" in mig2["altered"]["v22_customers"]

    repo_v2 = TableRepository(CustomerV2, db)
    bob = repo_v2.insert({"name": "Bob", "plan": "enterprise", "active": False, "mrr": 499.0})
    assert bob.mrr == 499.0
    assert len(repo_v2.list(search="Bob")) == 1
    assert repo_v2.update(bob.id, {"plan": "scale"}).plan == "scale"
    assert "Alice" in repo_v2.to_csv()
    assert repo_v2.delete(bob.id) is True

    # Mount Auto-Admin protected by RBAC + CSRF
    app = App(storage=f"sqlite:///{db_file}", session_secret="s" * 64, auto_discover=False)
    auth = AuthManager(secret_key="k" * 64)
    auth.add_user("admin_u", "AdminPass123!", "admin@test.io", roles=["admin"])
    auth.add_user("viewer_u", "ViewerPass123!", "viewer@test.io", roles=["viewer"])
    app.setup_auth(auth)
    app.admin(CustomerV2, roles=("admin",))

    # Anonymous rejected
    anon_client = TestClient(app.fastapi)
    assert anon_client.get("/admin", follow_redirects=False).status_code in (401, 403, 302, 307)

    # Non-admin role rejected
    viewer_client = TestClient(app.fastapi)
    r_v = viewer_client.post("/api/auth/login", json={"username": "viewer_u", "password": "ViewerPass123!"})
    assert r_v.status_code == 200
    assert viewer_client.get("/admin/v22_customers", follow_redirects=False).status_code == 403

    # Admin login + CSRF CRUD + CSV export
    admin_client = TestClient(app.fastapi)
    r_a = admin_client.post("/api/auth/login", json={"username": "admin_u", "password": "AdminPass123!"})
    assert r_a.status_code == 200

    list_resp = admin_client.get("/admin/v22_customers")
    assert list_resp.status_code == 200
    assert "Alice" in list_resp.text

    # Missing CSRF blocked
    no_csrf = admin_client.post("/admin/v22_customers/create", data={"name": "Carol", "plan": "pro"})
    assert no_csrf.status_code == 403

    tok = admin_client.get("/_pdu/csrf").json()["csrf_token"]
    created = admin_client.post(
        "/admin/v22_customers/create",
        data={"csrf_token": tok, "name": "Carol", "plan": "growth", "active": "on", "mrr": "149.0"},
        follow_redirects=False,
    )
    assert created.status_code in (302, 303)
    assert "Carol" in admin_client.get("/admin/v22_customers").text

    csv_resp = admin_client.get("/admin/v22_customers/export.csv")
    assert csv_resp.status_code == 200
    assert "Carol" in csv_resp.text


def test_pillar1_cli_db_migrate(tmp_path: Path):
    app_file = tmp_path / "models_app.py"
    db_file = tmp_path / "cli_mig.db"
    app_file.write_text(
        f'''import pydataui as pdu
from typing import Optional

app = pdu.App(storage="sqlite:///{db_file.as_posix()}", auto_discover=False)

class Invoice(pdu.Model):
    __tablename__ = "cli_invoices"
    id: Optional[int] = None
    customer: str
    total: float = 0.0
''',
        encoding="utf-8",
    )
    repo_root = Path(__file__).resolve().parent.parent
    res = subprocess.run(
        [sys.executable, "-m", "pydataui.cli.main", "db", "migrate", str(app_file)],
        cwd=str(repo_root),
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert res.returncode == 0, res.stderr
    assert "cli_invoices" in res.stdout


# ---------------------------------------------------------------------------
# Pillar 2: OAuth2 / OIDC + Passwordless Magic Links
# ---------------------------------------------------------------------------

def test_pillar2_oauth_magic_links_and_login_page():
    app = App(session_secret="o" * 64, auto_discover=False)
    gh = GitHubOAuth(client_id="gh_id", client_secret="gh_sec")
    gg = GoogleOAuth(client_id="gg_id", client_secret="gg_sec")
    oidc = OIDCProvider(
        "okta",
        client_id="ok_id",
        client_secret="ok_sec",
        issuer="https://idp.example.com",
    )
    app.enable_oauth(gh, gg, oidc)

    @app.page("/")
    def home():
        return pdu.text("Home")

    # LoginPage automatically displays OAuth buttons when providers exist
    login_html = LoginPage().render()
    assert "/_pdu/auth/oauth/github" in login_html
    assert "Continue with GitHub" in login_html
    assert "/_pdu/auth/oauth/google" in login_html

    # Mock exchange_code to avoid network access
    async def _fake_exchange(code: str, redirect_uri: str, **kwargs: Any) -> Dict[str, Any]:
        assert code == "auth_code_42"
        return {
            "provider": "github",
            "subject": "998877",
            "email": "octocat@example.com",
            "username": "octocat",
            "name": "The Octocat",
        }

    gh.exchange_code = _fake_exchange  # type: ignore[method-assign]

    client = TestClient(app.fastapi)
    r_init = client.get("/_pdu/auth/oauth/github?next=/dashboard", follow_redirects=False)
    assert r_init.status_code == 302
    loc = r_init.headers["location"]
    assert "github.com/login/oauth/authorize" in loc
    state_val = loc.split("state=")[1].split("&")[0]

    # Invalid state rejected
    bad_cb = client.get("/_pdu/auth/oauth/github/callback?code=auth_code_42&state=forged", follow_redirects=False)
    assert bad_cb.status_code == 400

    # Valid callback authenticates user and sets session cookie
    ok_cb = client.get(
        f"/_pdu/auth/oauth/github/callback?code=auth_code_42&state={state_val}",
        follow_redirects=False,
    )
    assert ok_cb.status_code == 302
    assert ok_cb.headers["location"] == "/dashboard"

    me = client.get("/api/auth/me")
    assert me.status_code == 200
    assert me.json()["user"]["username"] == "octocat"

    # Single-use Magic Link login + replay rejection
    magic_url = app.issue_magic_link("alice@example.com", roles=["admin"])
    magic_client = TestClient(app.fastapi)
    r_magic = magic_client.get(magic_url + "&next=/", follow_redirects=False)
    assert r_magic.status_code == 302
    assert magic_client.get("/api/auth/me").json()["user"]["email"] == "alice@example.com"

    # Replay must fail cleanly (single-use jti)
    r_replay = TestClient(app.fastapi).get(magic_url, follow_redirects=False)
    assert r_replay.status_code == 401


# ---------------------------------------------------------------------------
# Pillar 3: AI Token, Tool-Call, Citation & Live Component SSE Streaming
# ---------------------------------------------------------------------------

def test_pillar3_ai_sse_streaming_and_stream_chat():
    app = App(session_secret="a" * 64, auto_discover=False)
    auth = AuthManager(secret_key="b" * 64)
    auth.add_user("analyst_u", "PassWord99!", roles=["analyst"])
    app.setup_auth(auth)

    @app.ai_stream("/_pdu/ai/chat")
    async def agent(message: str = "", history=None):
        yield pdu.ai_token(f"Analyzing: {message}. ")
        yield pdu.ai_tool_call("sql_runner", status="running", input={"q": "SELECT 1"})
        yield pdu.ai_tool_call("sql_runner", status="done", output="1 row")
        yield pdu.ai_component(pdu.Badge("Verified Metric", variant="success"))
        yield pdu.ai_citation("Q4 Report", url="https://docs.example.com/q4", snippet="Revenue +42%")

    @app.ai_stream("/_pdu/ai/private", public=False, roles=("analyst",))
    def private_agent(message: str = ""):
        yield pdu.ai_token(f"Secret:{message}")

    client = TestClient(app.fastapi)
    resp = client.post("/_pdu/ai/chat", json={"message": "ARR", "history": []})
    assert resp.status_code == 200
    assert "text/event-stream" in resp.headers.get("content-type", "")
    body = resp.text
    assert "event: token" in body
    assert "Analyzing: ARR." in body
    assert "event: tool" in body
    assert "sql_runner" in body
    assert "event: component" in body
    assert "Verified Metric" in body
    assert "event: citation" in body
    assert "Q4 Report" in body
    assert "event: done" in body

    # Protected AI stream blocks anonymous caller
    assert client.post("/_pdu/ai/private", json={"message": "hi"}).status_code in (401, 403)

    # Protected stream allows authenticated analyst with CSRF
    authed = TestClient(app.fastapi)
    assert authed.post("/api/auth/login", json={"username": "analyst_u", "password": "PassWord99!"}).status_code == 200
    csrf_tok = authed.get("/_pdu/csrf").json()["csrf_token"]
    r_priv = authed.post(
        "/_pdu/ai/private",
        json={"message": "ok"},
        headers={"X-CSRF-Token": csrf_tok},
    )
    assert r_priv.status_code == 200
    assert "Secret:ok" in r_priv.text

    # StreamChat UI markup check
    chat_html = pdu.StreamChat(
        endpoint="/_pdu/ai/chat",
        suggestions=["Summarize revenue", "Show SQL"],
    ).render()
    assert "AbortController" in chat_html
    assert "Summarize revenue" in chat_html
    assert "/_pdu/ai/chat" in chat_html


# ---------------------------------------------------------------------------
# Pillar 4: Distributed Redis Backend (Sessions CAS, Auth, ISR/Images, Pub/Sub)
# ---------------------------------------------------------------------------

def test_pillar4_redis_backend_sessions_auth_isr_and_pubsub():
    fake_redis = _FakeRedis()

    # 1. Session store save / get / CAS conflict
    s_store = RedisSessionStore(fake_redis, ttl_seconds=600)
    v1 = s_store.save("sess_1", {"count": 1}, time.time(), expected_version=0)
    assert v1 == 1
    loaded = s_store.get("sess_1")
    assert loaded is not None and loaded["count"] == 1
    assert loaded["_version"] == 1
    with pytest.raises(ConcurrencyError):
        s_store.save("sess_1", {"count": 99}, time.time(), expected_version=0)

    # 2. Auth store persistence + lockout + revocation
    a_store = RedisAuthStore(fake_redis)
    mgr = AuthManager(secret_key="r" * 64, store=a_store, max_login_attempts=2)
    u = mgr.add_user("redis_u", "StrongPass1!", "r@test.io", roles=["admin"])
    assert a_store.get_user_by_username("redis_u").id == u.id
    tok = mgr.authenticate("redis_u", "StrongPass1!")
    assert mgr.verify_token(tok) is not None
    mgr.revoke_token(tok)
    assert mgr.verify_token(tok) is None

    # 3. Shared ISR + Tag Invalidation + Pub/Sub across two App instances
    render_counts = {"a": 0, "b": 0}
    app_a = App(storage=fake_redis, cache_url=fake_redis, session_secret="x" * 64, auto_discover=False)
    app_b = App(storage=fake_redis, cache_url=fake_redis, session_secret="x" * 64, auto_discover=False)

    @app_a.static_page("/news", revalidate=300, tags=["news"])
    def news_a():
        render_counts["a"] += 1
        return pdu.text(f"Rendered-A-{render_counts['a']}")

    @app_b.static_page("/news", revalidate=300, tags=["news"])
    def news_b():
        render_counts["b"] += 1
        return pdu.text(f"Rendered-B-{render_counts['b']}")

    ca = TestClient(app_a.fastapi)
    cb = TestClient(app_b.fastapi)

    ra = ca.get("/news")
    assert ra.status_code == 200
    assert "Rendered-A-1" in ra.text
    assert render_counts["a"] == 1

    # App B reads the pre-rendered HTML from Redis without running news_b
    rb = cb.get("/news")
    assert rb.status_code == 200
    assert "Rendered-A-1" in rb.text
    assert render_counts["b"] == 0

    # Tag invalidation propagates across workers via Redis
    assert app_a.revalidate_tag("news") == 1
    rb2 = cb.get("/news")
    assert "Rendered-B-1" in rb2.text
    assert render_counts["b"] == 1

    # Image binary cache via RedisSharedCache
    rc = RedisSharedCache(fake_redis)
    rc.set_image("img_k1", b"WEBPBYTES", "image/webp", "etag123")
    assert rc.get_image("img_k1") == (b"WEBPBYTES", "image/webp", "etag123")

    # ChannelHub publishes to Redis pub/sub
    asyncio.run(app_a.channel_hub.broadcast("metrics", "<span>42</span>"))
    assert any(ch == "pdu:ch:metrics" and "42" in str(msg) for ch, msg in fake_redis.published)


# ---------------------------------------------------------------------------
# Pillar 5: Typed @pdu.island JS/React Bridge & Vite Build Hook
# ---------------------------------------------------------------------------

def test_pillar5_typed_islands_bridge_and_vite_hook(tmp_path: Path):
    @island("RevenueChart", src="/static/islands/revenue-chart.js")
    class RevenueChart(BaseModel):
        series: List[Dict[str, Any]]
        currency: str = "USD"

    comp = RevenueChart(
        series=[{"month": "Jan", "val": 1200}],
        fallback=pdu.text("Loading chart..."),
        class_name="h-64",
    )
    rendered = comp.render()
    assert 'data-pdu-island="RevenueChart"' in rendered
    assert 'data-pdu-src="/static/islands/revenue-chart.js"' in rendered
    assert "Loading chart..." in rendered
    assert "Jan" in rendered and "USD" in rendered

    # Missing required typed prop must fail validation immediately
    with pytest.raises(ValidationError):
        RevenueChart(currency="EUR")  # type: ignore[call-arg]

    # Direct helper invocation
    import html as _html
    direct = island("MiniBadge", src="/static/mini.js", props={"count": 7}).render()
    assert 'data-pdu-island="MiniBadge"' in direct
    raw_props = direct.split('data-pdu-props="', 1)[1].split('"', 1)[0]
    assert json.loads(_html.unescape(raw_props)) == {"count": 7}

    # pdu-bridge.js includes auto-mount + HTMX afterSettle hook
    bridge_path = Path(__file__).resolve().parent.parent / "pydataui" / "styling" / "js" / "pdu-bridge.js"
    bridge_js = bridge_path.read_text(encoding="utf-8")
    assert "mountPduIslands" in bridge_js
    assert "htmx:afterSettle" in bridge_js

    # build_islands skips cleanly without islands/, and executes npx vite build when present
    assert build_islands(tmp_path) is None
    (tmp_path / "islands").mkdir()
    (tmp_path / "package.json").write_text('{"name": "islands"}', encoding="utf-8")
    out_islands = tmp_path / "static" / "islands"
    out_islands.mkdir(parents=True)

    fake_npx = tmp_path / "fake_npx.py"
    fake_npx.write_text("#!/usr/bin/env python3\nimport sys\nsys.exit(0)\n", encoding="utf-8")
    fake_sh = tmp_path / "fake_npx.sh"
    fake_sh.write_text(f"#!/bin/sh\necho \"$@\" > \"{(tmp_path / 'vite_called.txt').as_posix()}\"\n", encoding="utf-8")
    fake_sh.chmod(0o755)
    built = build_islands(tmp_path, npx_bin=str(fake_sh))
    assert built == out_islands
    assert "vite build" in (tmp_path / "vite_called.txt").read_text(encoding="utf-8")


# ---------------------------------------------------------------------------
# Pillar 6: Built-In @app.cron Scheduler + Debug-Gated Live Inspector
# ---------------------------------------------------------------------------

def test_pillar6_cron_scheduler_and_debug_inspector():
    # Cron parsing + deterministic UTC next delay
    assert parse_cron_field("*/15", 0, 59) == {0, 15, 30, 45}
    ref_ts = datetime(2026, 6, 1, 10, 4, 20, tzinfo=timezone.utc).timestamp()
    delay = next_cron_delay("*/15 * * * *", now=ref_ts)
    # Next match after 10:04:20 is 10:15:00 = 10*60 + 40 = 640 seconds
    assert abs(delay - 640.0) < 0.05

    # Cron execution + error isolation
    app_prod = App(debug=False, reload=False, auto_discover=False)
    prod_client = TestClient(app_prod.fastapi)
    assert prod_client.get("/_pdu/inspector").status_code == 404
    assert prod_client.get("/_pdu/inspector.json").status_code == 404

    app_dev = App(debug=True, auto_discover=False)
    hits: List[str] = []

    @app_dev.page("/")
    def index():
        return pdu.text("Inspector Target")

    @app_dev.cron("*/5 * * * *", name="sync_metrics", run_on_startup=True)
    async def sync_metrics():
        hits.append("ran")

    @app_dev.cron(60, name="flaky_job", run_on_startup=True)
    def flaky_job():
        raise RuntimeError("boom")

    ran_count = asyncio.run(app_dev.cron_scheduler.run_due_once())
    assert ran_count == 2
    assert hits == ["ran"]

    dev_client = TestClient(app_dev.fastapi)
    assert dev_client.get("/").status_code == 200

    insp_json = dev_client.get("/_pdu/inspector.json")
    assert insp_json.status_code == 200
    payload = insp_json.json()
    assert any(p["path"] == "/" for p in payload["pages"])
    assert len(payload["cron_jobs"]) == 2
    flaky_stat = next(c for c in payload["cron_jobs"] if c["name"] == "flaky_job")
    assert flaky_stat["errors"] == 1
    assert "RuntimeError" in (flaky_stat["last_error"] or "")
    assert any(r["path"] == "/" and r["status"] == 200 for r in payload["recent_requests"])

    insp_html = dev_client.get("/_pdu/inspector")
    assert insp_html.status_code == 200
    assert "PyDataUI Live Inspector" in insp_html.text
    assert "sync_metrics" in insp_html.text
