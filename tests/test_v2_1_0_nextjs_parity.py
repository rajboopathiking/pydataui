"""PyDataUI v2 (2.1.0) — Next.js-parity runtime feature verification."""

import asyncio
import io
import time

import pytest
from fastapi.testclient import TestClient
from pydantic import BaseModel

import pydataui as pdu


def test_responsive_image_srcset_and_sizes():
    unconstrained = pdu.Image(
        src="/static/hero.png",
        alt="Hero",
        optimize=True,
        sizes="(max-width: 768px) 100vw, 800px",
    ).render({})
    assert 'src="/_pdu/image?src=/static/hero.png&amp;q=80"' in unconstrained
    assert '320w' in unconstrained
    assert '640w' in unconstrained
    assert '1024w' in unconstrained
    assert 'sizes="(max-width: 768px) 100vw, 800px"' in unconstrained

    constrained = pdu.Image(src="/static/card.png", alt="Card", width=400, height=300, optimize=True).render({})
    assert '400w' in constrained
    assert '800w' in constrained
    assert 'sizes="(max-width: 768px) 100vw, 50vw"' in constrained


def test_client_ref_typed_expressions_and_validation():
    class FilterModel(BaseModel):
        day: str = "All"
        count: int = 0
        query: str = ""
        active: bool = True

    S = pdu.client_ref(FilterModel)
    assert isinstance(S, pdu.ClientRef)

    expr = (S.day != "All") & (S.count >= 2) & ~S.active | S.query.contains("gpu")
    js = str(expr)
    assert '$store.pdu["day"]' in js
    assert '$store.pdu["count"]' in js
    assert '$store.pdu["active"]' in js
    assert '$store.pdu["query"]' in js
    assert '.includes("gpu")' in js
    assert "&&" in js
    assert "||" in js

    len_js = str(S.query.length > 3)
    assert '($store.pdu["query"] || []).length > 3' in len_js

    box = pdu.Box(pdu.Text("Hi"), x_show=(S.day != "All")).render({})
    assert '$store.pdu[&quot;day&quot;] !== &quot;All&quot;' in box

    with pytest.raises(AttributeError):
        _ = S.nonexistent_field


def test_nested_outlet_and_outlet_link():
    pdu.reset()
    try:
        @pdu.page("/settings/profile", public=True)
        def profile_page():
            pdu.outlet_link("/settings/billing", label="Billing", icon="B", outlet="settings", prefetch=True)
            with pdu.outlet("settings", class_name="gap-4"):
                pdu.write("Profile body")

        client = TestClient(pdu.get_fastapi())
        resp = client.get("/settings/profile")
        assert resp.status_code == 200
        body = resp.text
        assert "id='pdu-outlet-settings'" in body
        assert "data-pdu-outlet='settings'" in body
        assert "Profile body" in body
        assert "hx-target='#pdu-outlet-settings'" in body
        assert "hx-select='#pdu-outlet-settings'" in body
        assert "hx-swap='outerHTML'" in body
        assert "hx-push-url='true'" in body
        assert "data-pdu-prefetch='true'" in body
    finally:
        pdu.reset()


def test_shared_multiworker_cache_isr_and_images(tmp_path, monkeypatch):
    static_dir = tmp_path / "static"
    cache_dir = tmp_path / "cache"
    static_dir.mkdir()

    from PIL import Image as PILImage
    img_path = static_dir / "hero.png"
    PILImage.new("RGB", (800, 400), (20, 80, 180)).save(img_path, format="PNG")

    calls_w1 = 0
    calls_w2 = 0

    app1 = pdu.App(title="Worker1", static_dirs={"/static": str(static_dir)}, cache_dir=str(cache_dir))

    @app1.static_page("/catalog", title="Catalog", revalidate=60)
    def catalog_w1():
        nonlocal calls_w1
        calls_w1 += 1
        return pdu.Text("Shared Catalog v2")

    c1 = TestClient(app1.fastapi)
    r1 = c1.get("/catalog")
    assert r1.status_code == 200
    assert "Shared Catalog v2" in r1.text
    assert calls_w1 == 1
    etag1 = r1.headers["etag"]

    img1 = c1.get("/_pdu/image?src=/static/hero.png&w=200&q=80")
    assert img1.status_code == 200
    assert img1.headers["content-type"].startswith("image/webp")

    # Simulate a second Uvicorn worker sharing only cache_dir on disk
    app2 = pdu.App(title="Worker2", static_dirs={"/static": str(static_dir)}, cache_dir=str(cache_dir))

    @app2.static_page("/catalog", title="Catalog", revalidate=60)
    def catalog_w2():
        nonlocal calls_w2
        calls_w2 += 1
        return pdu.Text("Should Not Re-Render")

    c2 = TestClient(app2.fastapi)
    r2 = c2.get("/catalog")
    assert r2.status_code == 200
    assert "Shared Catalog v2" in r2.text
    assert calls_w2 == 0
    assert r2.headers["etag"] == etag1

    r2_304 = c2.get("/catalog", headers={"If-None-Match": etag1})
    assert r2_304.status_code == 304

    def _forbid_pil(*args, **kwargs):
        raise AssertionError("Worker 2 should read resized image from shared cache_dir")

    monkeypatch.setattr(PILImage, "open", _forbid_pil)
    img2 = c2.get("/_pdu/image?src=/static/hero.png&w=200&q=80")
    assert img2.status_code == 200
    assert img2.content == img1.content
    assert img2.headers["etag"] == img1.headers["etag"]


def test_single_connection_streaming_ssr_out_of_order():
    pdu.reset()
    try:
        def slow_sync_section():
            time.sleep(0.08)
            user_tag = pdu.session_state.get("tag", "tenant-a")
            pdu.metric("Slow Metric", f"99ms ({user_tag})")

        async def fast_async_section():
            await asyncio.sleep(0.01)
            pdu.metric("Fast Async", "12ms")

        @pdu.page("/stream-demo", public=True, stream=True)
        def stream_demo():
            pdu.session_state["tag"] = "cluster-7"
            pdu.title("Instant Shell")
            pdu.suspense(slow_sync_section, fallback="Loading slow...")
            pdu.suspense(fast_async_section, fallback="Loading fast...")

        client = TestClient(pdu.get_fastapi())
        t0 = time.perf_counter()
        resp = client.get("/stream-demo")
        elapsed = time.perf_counter() - t0

        assert resp.status_code == 200
        assert resp.headers.get("x-accel-buffering") == "no"
        body = resp.text
        assert "Instant Shell" in body
        assert "Loading slow..." in body
        assert "Loading fast..." in body
        assert "pdu-stream-slot" in body
        assert "Slow Metric" in body
        assert "99ms (cluster-7)" in body
        assert "Fast Async" in body
        assert "12ms" in body
        assert "<template id='tpl_suspense_" in body
        assert "replaceWith(t.content)" in body
        # Out-of-order streaming: fast_async_section finishes and flushes before slow_sync_section
        assert body.index("Fast Async") < body.index("Slow Metric")
        # Concurrency check: parallel execution takes noticeably less than sum if slow > fast
        assert elapsed < 0.5

        # HTMX soft navigation should fall back cleanly to hx-trigger='load'
        htmx_resp = client.get("/stream-demo", headers={"HX-Request": "true"})
        assert htmx_resp.status_code == 200
        assert "hx-trigger='load'" in htmx_resp.text
    finally:
        pdu.reset()


def test_reload_no_duplicate_pages_or_routes(tmp_path, monkeypatch):
    pages_dir = tmp_path / "pages"
    pages_dir.mkdir()
    (pages_dir / "01_analytics.py").write_text(
        "import pydataui as pdu\n"
        "@pdu.page('/analytics', title='Analytics', public=True)\n"
        "def analytics():\n"
        "    pdu.title('Analytics Body')\n",
        encoding="utf-8",
    )
    app_file = tmp_path / "demo_app.py"
    app_file.write_text(
        "import pydataui as pdu\n"
        "with pdu.sidebar():\n"
        "    pdu.navigation()\n"
        "pdu.write('Home Body Unique Marker')\n"
        "@pdu.page('/about', title='About', public=True)\n"
        "def about():\n"
        "    pdu.title('About Body')\n",
        encoding="utf-8",
    )

    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("PYDATAUI_APP_FILE", str(app_file))
    monkeypatch.setenv("PYDATAUI_RELOAD", "1")
    monkeypatch.setenv("PYDATAUI_CLI_MANAGED", "1")

    from pydataui.cli.main import _app_factory

    try:
        # Simulate Uvicorn dev reload calling _app_factory twice in sequence
        _app_factory()
        asgi = _app_factory()
        app = pdu.get_app()

        route_paths = [p.path for p in app._page_router.get_all_pages()]
        assert route_paths.count("/") == 1
        assert route_paths.count("/analytics") == 1
        assert route_paths.count("/about") == 1
        # Auto-discovery must not add a duplicate filename route '/01-analytics' when @pdu.page was used
        assert "/01-analytics" not in route_paths
        assert len([d for d in app.discovered_pages if d["path"] == "/analytics"]) == 1

        fastapi_get_paths = [
            r.path for r in asgi.routes
            if getattr(r, "path", None) in ("/", "/analytics", "/about") and "GET" in (getattr(r, "methods", None) or ())
        ]
        assert sorted(fastapi_get_paths) == ["/", "/about", "/analytics"]

        client = TestClient(asgi)
        home_html = client.get("/").text
        assert home_html.count("Home Body Unique Marker") == 1
        assert home_html.count("href='/analytics'") == 1
        assert home_html.count("href='/about'") == 1
        assert "window.__pduLiveReloadTimer" in home_html

        # Boosted navigation must preserve full HTML shell (#pdu-root) without losing wrapper
        boosted = client.get("/about", headers={"HX-Request": "true", "HX-Boosted": "true"})
        assert boosted.status_code == 200
        assert 'id="pdu-root"' in boosted.text
    finally:
        pdu.reset()
