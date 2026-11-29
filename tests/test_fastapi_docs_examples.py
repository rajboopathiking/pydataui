"""
Verification tests covering the FastAPI + PyDataUI integration patterns documented
in docs/FASTAPI_INTEGRATION_GUIDE.md and runnable examples.
"""
import html
import importlib
import re
from contextlib import asynccontextmanager

from fastapi import APIRouter, BackgroundTasks, Depends, FastAPI, Header, HTTPException
from fastapi.testclient import TestClient
from pydantic import BaseModel
from starlette.middleware.cors import CORSMiddleware

import pydataui as pdu


def test_unified_track1_and_fastapi_shared_memory_and_csrf():
    pdu.reset()
    clicked = {"count": 0}

    def bump():
        clicked["count"] += 1

    pdu.set_page_config(title="API + UI Test", layout="wide")
    pdu.title("API + UI Test")
    pdu.button("Increment", on_click=bump)

    api = pdu.get_fastapi()
    pdu.get_app().add_middleware(
        CORSMiddleware,
        allow_origins=["https://example.com"],
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @api.get("/api/ping")
    def ping():
        return {"pong": True, "clicks": clicked["count"]}

    client = TestClient(api)
    assert client.get("/api/ping").json() == {"pong": True, "clicks": 0}
    assert client.get("/openapi.json").status_code == 200

    page = client.get("/")
    assert page.status_code == 200
    assert "API + UI Test" in page.text

    action_url = html.unescape(re.search(r'hx-post=[\'"]([^\'"]+)[\'"]', page.text).group(1))
    csrf = re.search(r'name="pdu-csrf-token" content="([^"]+)"', page.text).group(1)

    res = client.post(action_url, headers={"X-CSRF-Token": csrf})
    assert res.status_code == 200
    assert client.get("/api/ping").json()["clicks"] == 1
    pdu.reset()


def test_mounted_track1_inside_existing_fastapi():
    pdu.reset()
    parent = FastAPI(title="Parent Service")

    @parent.get("/health")
    def health():
        return {"status": "ok"}

    hits = {"n": 0}

    def add_order():
        hits["n"] += 1

    pdu.title("Mounted Order Console")
    pdu.button("Add Order", on_click=add_order)
    pdu.mount(parent, pdu.get_app(), path="/ops")

    client = TestClient(parent)
    assert client.get("/health").json() == {"status": "ok"}

    res_ui = client.get("/ops/")
    assert res_ui.status_code == 200
    assert "Mounted Order Console" in res_ui.text
    assert "/ops/_pdu/static/pydataui.css" in res_ui.text
    assert client.get("/ops/_pdu/static/pydataui.css").status_code == 200

    action_url = html.unescape(re.search(r'hx-post=[\'"]([^\'"]+)[\'"]', res_ui.text).group(1))
    assert action_url.startswith("/ops/_pdu/event/ActionState/")
    csrf = re.search(r'name="pdu-csrf-token" content="([^"]+)"', res_ui.text).group(1)

    res_post = client.post(action_url, headers={"X-CSRF-Token": csrf})
    assert res_post.status_code == 200
    assert hits["n"] == 1
    pdu.reset()


def test_fastapi_lifespan_and_router_dependencies():
    pdu.reset()
    lifecycle = []

    @asynccontextmanager
    async def lifespan(_app):
        lifecycle.append("startup")
        yield
        lifecycle.append("shutdown")

    pdu.title("Lifespan Test")
    api = pdu.get_fastapi()
    api.router.lifespan_context = lifespan

    def require_tok(x_token: str = Header(default="")):
        if x_token != "secret":
            raise HTTPException(status_code=401, detail="Unauthorized")
        return x_token

    router = APIRouter(prefix="/v1")

    @router.get("/secure", dependencies=[Depends(require_tok)])
    def secure():
        return {"ok": True}

    api.include_router(router)

    with TestClient(api) as client:
        assert client.get("/v1/secure").status_code == 401
        assert client.get("/v1/secure", headers={"x-token": "secret"}).json() == {"ok": True}
        assert client.get("/").status_code == 200

    assert lifecycle == ["startup", "shutdown"]
    pdu.reset()


def test_app_api_rbac_and_hardened_docs():
    app = pdu.App(title="Hardened API", docs_url=None, openapi_url=None, auto_discover=False)
    auth = pdu.AuthManager(secret_key="test-secret-key-at-least-thirty-two-bytes-long")
    app.setup_auth(auth)

    class Payload(BaseModel):
        value: int

    @app.api("/internal/ping", method="GET", public=True)
    def ping():
        return {"ok": True}

    @app.api("/internal/admin-only", method="POST", roles=("admin",))
    def admin_only(payload: Payload):
        return {"accepted": payload.value}

    client = TestClient(app.asgi_app)
    assert client.get("/docs").status_code == 404
    assert client.get("/openapi.json").status_code == 404
    assert client.get("/internal/ping").json() == {"ok": True}
    assert client.post("/internal/admin-only", json={"value": 5}).status_code in (401, 403)


def test_examples_fastapi_track1_unified_and_mounting():
    pdu.reset()
    unified = importlib.import_module("examples.fastapi_track1_unified")
    unified = importlib.reload(unified)
    client = TestClient(unified.api)

    assert client.get("/api/v1/health").status_code == 200
    assert client.get("/api/v1/jobs").status_code == 200
    res_infer = client.post(
        "/api/v1/infer",
        json={"prompt": "Summarize cluster load", "model": "llama-3.3-70b"},
        headers={"x-service-token": "dev-secret"},
    )
    assert res_infer.status_code == 200
    assert res_infer.json()["accepted"] is True
    assert client.get("/").status_code == 200
    assert "Unified FastAPI + PyDataUI Studio" in client.get("/").text
    assert client.get("/docs").status_code == 200
    pdu.reset()

    mounting = importlib.import_module("examples.fastapi_mounting_example")
    mounting = importlib.reload(mounting)
    m_client = TestClient(mounting.app)
    assert m_client.get("/api/health").json()["status"] == "healthy"
    assert m_client.get("/dashboard/").status_code == 200
    assert "Internal Microservice Operations Dashboard" in m_client.get("/dashboard/").text
    assert m_client.get("/dashboard/_pdu/static/css/pydataui.css").status_code == 200
    pdu.reset()
