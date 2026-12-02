"""PyDataUI v2 (2.1.2) — Verification suite for all 13 pure-Python Next.js-parity features."""

from fastapi.testclient import TestClient
from pydantic import BaseModel, Field

import pydataui as pdu


def test_dynamic_fs_routes_nested_layouts_and_error_files(tmp_path):
    pages = tmp_path / "pages"
    blog = pages / "blog"
    blog.mkdir(parents=True)

    (pages / "_layout.py").write_text(
        "import pydataui as pdu\n"
        "def layout(children):\n"
        "    return pdu.Box(pdu.Text('ROOT-CHROME'), children, class_name='root-wrap')\n",
        encoding="utf-8",
    )
    (blog / "_layout.py").write_text(
        "import pydataui as pdu\n"
        "def layout(children):\n"
        "    return pdu.Box(pdu.Text('BLOG-CHROME'), children, class_name='blog-wrap')\n",
        encoding="utf-8",
    )
    (blog / "[slug].py").write_text(
        "import pydataui as pdu\n"
        "PUBLIC = True\n"
        "def render(slug: str):\n"
        "    return pdu.Text(f'Post:{slug}')\n",
        encoding="utf-8",
    )
    (pages / "not_found.py").write_text(
        "import pydataui as pdu\n"
        "def not_found():\n"
        "    return pdu.Text('Custom 404 Boundary')\n",
        encoding="utf-8",
    )
    (pages / "boom.py").write_text(
        "PUBLIC = True\n"
        "def render():\n"
        "    raise RuntimeError('kaboom')\n",
        encoding="utf-8",
    )
    (pages / "error.py").write_text(
        "import pydataui as pdu\n"
        "def error_page(error=None):\n"
        "    return pdu.Text(f'Custom 500:{error}')\n",
        encoding="utf-8",
    )

    app = pdu.App(title="FS App", auto_discover=False)
    app.discover_pages(str(pages))
    client = TestClient(app.fastapi)

    post_resp = client.get("/blog/hello-world")
    assert post_resp.status_code == 200
    assert "ROOT-CHROME" in post_resp.text
    assert "BLOG-CHROME" in post_resp.text
    assert "Post:hello-world" in post_resp.text
    # Outer layout wraps inner layout
    assert post_resp.text.index("ROOT-CHROME") < post_resp.text.index("BLOG-CHROME")

    nf_resp = client.get("/missing-page")
    assert nf_resp.status_code == 404
    assert "Custom 404 Boundary" in nf_resp.text

    api_nf = client.get("/api/missing", headers={"Accept": "application/json"})
    assert api_nf.status_code == 404

    err_resp = client.get("/boom")
    assert err_resp.status_code == 500
    assert "Custom 500:kaboom" in err_resp.text


def test_dynamic_path_param_coercion_and_metadata():
    pdu.reset()
    try:
        def build_meta(item_id: int):
            return {
                "title": f"Item #{item_id} | Catalog",
                "description": f"Specs for item {item_id}",
                "og_image": pdu.og_image_url(f"Item #{item_id}", "Production card"),
            }

        @pdu.page("/items/{item_id}", public=True, metadata=build_meta)
        def item_page(item_id: int):
            pdu.write(f"Type:{type(item_id).__name__}={item_id}")

        client = TestClient(pdu.get_fastapi())
        r = client.get("/items/42")
        assert r.status_code == 200
        assert "<title>Item #42 | Catalog</title>" in r.text
        assert "Specs for item 42" in r.text
        assert "/_pdu/og?title=Item+%2342" in r.text
        assert "Type:int=42" in r.text

        og = client.get("/_pdu/og?title=Item+%2342&subtitle=Fast")
        assert og.status_code == 200
        assert og.headers["content-type"].startswith(("image/png", "image/svg+xml"))
    finally:
        pdu.reset()


def test_i18n_routes_and_translations():
    pdu.reset()
    try:
        app = pdu.get_app()
        app.config.locales = ["en", "es"]
        app.config.default_locale = "en"
        app.config.translations = {
            "en": {"greet": "Hello {name}"},
            "es": {"greet": "Hola {name}"},
        }

        @pdu.page("/welcome", public=True)
        def welcome():
            pdu.write(f"LOC={pdu.get_locale()}|{pdu.t('greet', name='Ana')}")

        client = TestClient(app.fastapi)
        r_es = client.get("/es/welcome")
        assert r_es.status_code == 200
        assert '<html lang="es"' in r_es.text
        assert "LOC=es|Hola Ana" in r_es.text

        r_hdr = client.get("/welcome", headers={"Accept-Language": "es-MX,es;q=0.9"})
        assert r_hdr.status_code == 200
        assert "LOC=es|Hola Ana" in r_hdr.text
    finally:
        pdu.reset()


def test_isr_tag_invalidation_and_draft_mode(tmp_path):
    cache_dir = tmp_path / "shared_cache"
    counter_w1 = 0
    counter_w2 = 0

    app1 = pdu.App(title="W1", cache_dir=str(cache_dir))

    @app1.static_page("/pricing", title="Pricing", revalidate=300, tags=["plans"])
    def pricing_w1():
        nonlocal counter_w1
        counter_w1 += 1
        draft_txt = "DRAFT-UNPUBLISHED" if app1._is_draft_request else ""
        return pdu.Text(f"Plans v{counter_w1} {draft_txt}")

    @app1.api("/preview-on", method="GET", public=True)
    def preview_on():
        return pdu.PlainTextResponse("ok", headers=app1.enable_draft_mode_headers())

    @app1.api("/preview-off", method="GET", public=True)
    def preview_off():
        return pdu.PlainTextResponse("off", headers=app1.disable_draft_mode_headers())

    app2 = pdu.App(title="W2", cache_dir=str(cache_dir))

    @app2.static_page("/pricing", title="Pricing", revalidate=300, tags=["plans"])
    def pricing_w2():
        nonlocal counter_w2
        counter_w2 += 1
        return pdu.Text(f"Worker2 Fresh Render #{counter_w2}")

    c1 = TestClient(app1.fastapi)
    c2 = TestClient(app2.fastapi)

    assert "Plans v1" in c1.get("/pricing").text
    assert counter_w1 == 1
    assert "Plans v1" in c2.get("/pricing").text
    assert counter_w2 == 0  # served from Worker 1 disk cache

    # Cross-worker on-demand tag invalidation forces Worker 2 to re-render
    app1.revalidate_tag("plans")
    r2_fresh = c2.get("/pricing")
    assert "Worker2 Fresh Render #1" in r2_fresh.text
    assert counter_w2 == 1

    # Draft Mode cookie bypasses cached ISR page
    c1.get("/preview-on")
    draft_resp = c1.get("/pricing")
    assert draft_resp.headers.get("x-pydataui-draft") == "1"
    assert counter_w1 == 2  # bypassed Worker 2 cached response

    c1.get("/preview-off")
    cached_again = c1.get("/pricing")
    assert cached_again.headers.get("x-pydataui-draft") is None


def test_static_export_and_ppr_public_shell(tmp_path):
    app = pdu.App(title="Export + PPR")

    @app.static_page("/", title="Home", description="Landing")
    def home():
        return pdu.Text("Static Export Home")

    @app.static_page("/about", title="About", description="About page")
    def about():
        return pdu.Text("Static Export About")

    @app.page("/public-stream", public=True, cache_shell=90, stream=True)
    def pub_stream():
        return pdu.Box(pdu.Text("Public PPR Shell"))

    export_dir = tmp_path / "dist"
    summary = app.export_static(str(export_dir))
    assert (export_dir / "index.html").is_file()
    assert (export_dir / "about" / "index.html").is_file()
    assert (export_dir / "sitemap.xml").is_file()
    assert (export_dir / "robots.txt").is_file()
    assert (export_dir / "_pdu" / "static" / "pydataui.css").is_file()
    assert "Static Export About" in (export_dir / "about" / "index.html").read_text(encoding="utf-8")
    assert set(summary["pages"]) == {"/", "/about"}

    client = TestClient(app.fastapi)
    anon = client.get("/public-stream")
    assert anon.status_code == 200
    assert anon.headers.get("x-pydataui-ppr") == "shell"
    assert "s-maxage=90" in (anon.headers.get("cache-control") or "")
    assert "set-cookie" not in {k.lower(): v for k, v in anon.headers.items()}


def test_progressive_form_validation_and_prg():
    pdu.reset()
    try:
        class SignupSchema(BaseModel):
            email: str = Field(min_length=5)

        saved = []

        def handle_signup(email: str = ""):
            saved.append(email)

        @pdu.page("/signup", public=True)
        def signup():
            with pdu.form("signup", schema=SignupSchema, redirect_to="/signup"):
                pdu.text_input("Email", key="email")
                pdu.form_submit_button("Register", on_click=handle_signup)

        client = TestClient(pdu.get_fastapi())
        page_resp = client.get("/signup")
        assert page_resp.status_code == 200
        assert "method='post'" in page_resp.text
        assert "name='csrf_token'" in page_resp.text

        import re
        act_match = re.search(r"action='([^']+)'", page_resp.text)
        csrf_match = re.search(r"name='csrf_token' value='([^']+)'", page_resp.text)
        assert act_match and csrf_match
        action_url = act_match.group(1)
        csrf_val = csrf_match.group(1)

        # Invalid payload triggers Pydantic schema validation cleanly & stores field errors
        bad = client.post(
            action_url,
            data={"csrf_token": csrf_val, "email": "abc"},
            headers={"Accept": "text/html"},
            follow_redirects=False,
        )
        assert bad.status_code == 303
        assert saved == []
        r_err = client.get("/signup")
        assert "pdu-form-errors" in r_err.text

        # Valid submission without HX-Request runs handler and redirects 303 PRG
        good = client.post(
            action_url,
            data={"csrf_token": csrf_val, "email": "ada@example.com"},
            headers={"Accept": "text/html"},
            follow_redirects=False,
        )
        assert good.status_code == 303
        assert saved == ["ada@example.com"]
    finally:
        pdu.reset()


def test_fonts_inline_css_view_transitions_and_optimistic_ui(tmp_path, monkeypatch):
    pdu.reset()
    try:
        static_dir = tmp_path / "static"
        static_dir.mkdir()
        custom_css_file = static_dir / "app.css"
        custom_css_file.write_text(".custom-critical-marker { color: #123456; }", encoding="utf-8")
        app_entry = tmp_path / "app.py"
        app_entry.write_text("", encoding="utf-8")

        monkeypatch.setenv("PYDATAUI_APP_FILE", str(app_entry))
        app = pdu.get_app()
        app.config.debug = False
        app.config.inline_css = True
        app.config.view_transitions = True
        pdu.font("Space Grotesk", src="/static/fonts/space.woff2")

        @pdu.page("/ui-features", public=True)
        def features():
            pdu.page_link("/next", label="Next", transition=True)
            pdu.button(
                "Save Item",
                on_click=lambda: None,
                optimistic={"text": "Saving...", "disable": True},
            )

        client = TestClient(app.fastapi)
        html_doc = client.get("/ui-features").text
        assert ".custom-critical-marker" in html_doc
        assert "data-pdu-critical=\"1\"" in html_doc
        assert 'rel="preload" href="/static/fonts/space.woff2" as="font"' in html_doc
        assert "--pdu-font-sans: 'Space Grotesk'" in html_doc
        assert "@view-transition { navigation: auto; }" in html_doc
        assert "globalViewTransitions = true" in html_doc
        assert "outerHTML transition:true" in html_doc
        assert "data-pdu-optimistic=" in html_doc
    finally:
        pdu.reset()


def test_v2_1_2_loading_py_and_outlet_layout_injection():
    import tempfile
    from pathlib import Path

    pdu.reset()
    try:
        with tempfile.TemporaryDirectory() as tmp:
            pages = Path(tmp) / "pages"
            (pages / "dash").mkdir(parents=True)
            (pages / "dash" / "_layout.py").write_text(
                "import pydataui as pdu\n\n"
                "def layout():\n"
                "    with pdu.column(id='dash-shell'):\n"
                "        pdu.text('SidebarChrome')\n"
                "        pdu.outlet('dash')\n"
            )
            (pages / "dash" / "loading.py").write_text(
                "import pydataui as pdu\n\n"
                "def loading():\n"
                "    return pdu.text('LoadingDash...')\n"
            )
            (pages / "dash" / "index.py").write_text(
                "import pydataui as pdu\n\n"
                "def page():\n"
                "    return pdu.text('DashLoadedBody')\n"
            )

            app = pdu.App(auto_discover_pages=False)
            app.discover_pages(str(pages))
            client = TestClient(app.fastapi)
            resp = client.get("/dash")
            assert resp.status_code == 200
            html_doc = resp.text
            assert "SidebarChrome" in html_doc
            assert "DashLoadedBody" in html_doc
            assert "LoadingDash..." in html_doc
            assert "pdu-outlet-dash" in html_doc
            # Child page is injected inside the #pdu-outlet-dash wrapper
            assert html_doc.index("pdu-outlet-dash") < html_doc.index("LoadingDash...")
    finally:
        pdu.reset()


def test_v2_1_2_request_cache_not_found_and_redirect():
    pdu.reset()
    try:
        app = pdu.App()
        calls = {"n": 0}

        @pdu.request_cache
        def fetch_item(item_id: int):
            calls["n"] += 1
            return {"id": item_id}

        @app.not_found
        def custom_404(request):
            return pdu.text("CUSTOM_ABORT_404")

        @app.page(
            "/rc/{item_id}",
            metadata=lambda item_id: {"title": f"Item {fetch_item(int(item_id))['id']}"},
        )
        def rc_page(item_id: int):
            data = fetch_item(int(item_id))
            return pdu.text(f"Got {data['id']}")

        @app.page("/missing/{slug}")
        def missing_page(slug: str):
            pdu.abort_not_found()
            return pdu.text("never-rendered")

        @app.page("/go-old")
        def go_old():
            return pdu.redirect("/dest")

        client = TestClient(app.fastapi)

        res1 = client.get("/rc/7")
        assert res1.status_code == 200
        assert "Item 7" in res1.text
        assert "Got 7" in res1.text
        assert calls["n"] == 1

        res2 = client.get("/rc/7")
        assert res2.status_code == 200
        assert calls["n"] == 2

        res_404 = client.get("/missing/anything")
        assert res_404.status_code == 404
        assert "CUSTOM_ABORT_404" in res_404.text

        res_redir = client.get("/go-old", follow_redirects=False)
        assert res_redir.status_code == 307
        assert res_redir.headers.get("location") == "/dest"

        res_hx = client.get("/go-old", headers={"HX-Request": "true"}, follow_redirects=False)
        assert res_hx.headers.get("hx-redirect") == "/dest"
    finally:
        pdu.reset()


def test_v2_1_2_static_params_blur_image_scroll_and_nav_filtering():
    import tempfile
    from pathlib import Path
    from pydataui.components.media import Image

    pdu.reset()
    try:
        app = pdu.App(auto_discover_pages=False)

        @app.page("/")
        def home():
            return pdu.text("Home")

        @app.page("/posts/{id}")
        def post(id: str):
            return pdu.text(id)

        @app.static_page("/guides/{slug}", static_params=[{"slug": "intro"}, {"slug": "advanced"}])
        def guide(slug: str):
            return pdu.text(f"Guide:{slug}")

        nav_html = pdu.navigation().render()
        sidebar_html = pdu.Sidebar.from_app(app).render()
        for menu_html in (nav_html, sidebar_html):
            assert "{id}" not in menu_html
            assert "{slug}" not in menu_html

        client = TestClient(app.fastapi)
        sitemap = client.get("/sitemap.xml").text
        assert "/guides/intro" in sitemap
        assert "/guides/advanced" in sitemap
        assert "{slug}" not in sitemap

        assert "Guide:intro" in client.get("/guides/intro").text
        assert "Guide:advanced" in client.get("/guides/advanced").text

        with tempfile.TemporaryDirectory() as out_dir:
            app.export_static(out_dir)
            out_path = Path(out_dir)
            assert "Guide:intro" in (out_path / "guides" / "intro" / "index.html").read_text()
            assert "Guide:advanced" in (out_path / "guides" / "advanced" / "index.html").read_text()

        img_html = Image(src="/static/hero.jpg", alt="Hero", placeholder="blur").render({})
        assert "blur(12px)" in img_html
        assert "onload=" in img_html

        link_html = pdu.page_link("/posts/1", label="Next", scroll=True).render()
        assert "data-pdu-scroll" in link_html
        assert "top" in link_html
    finally:
        pdu.reset()


def test_v2_1_2_optional_catchall_segment_error_and_dev_code_frame():
    import tempfile
    from pathlib import Path

    pdu.reset()
    try:
        with tempfile.TemporaryDirectory() as tmp:
            pages = Path(tmp) / "pages"
            (pages / "docs").mkdir(parents=True)
            (pages / "admin").mkdir(parents=True)

            (pages / "docs" / "[[...slug]].py").write_text(
                "import pydataui as pdu\n\n"
                "def page(slug: str = ''):\n"
                "    return pdu.text(f'DOCS:{slug or \"ROOT\"}')\n"
            )
            (pages / "admin" / "_layout.py").write_text(
                "import pydataui as pdu\n\n"
                "def layout():\n"
                "    with pdu.column(id='admin-wrap'):\n"
                "        pdu.text('ADMIN_SHELL')\n"
                "        pdu.outlet('admin')\n"
            )
            (pages / "admin" / "error.py").write_text(
                "import pydataui as pdu\n\n"
                "def error(exc):\n"
                "    return pdu.text(f'SEG_ERR:{exc}')\n"
            )
            (pages / "admin" / "crash.py").write_text(
                "import pydataui as pdu\n\n"
                "def page():\n"
                "    raise RuntimeError('admin_boom')\n"
            )

            app = pdu.App(auto_discover_pages=False)
            app.discover_pages(str(pages))
            client = TestClient(app.fastapi)

            r_root = client.get("/docs")
            assert r_root.status_code == 200
            assert "DOCS:ROOT" in r_root.text

            r_sub = client.get("/docs/guides/auth")
            assert r_sub.status_code == 200
            assert "DOCS:guides/auth" in r_sub.text

            r_err = client.get("/admin/crash")
            assert r_err.status_code == 500
            assert "ADMIN_SHELL" in r_err.text
            assert "SEG_ERR:admin_boom" in r_err.text

        pdu.reset()
        app_dbg = pdu.App(debug=True, auto_discover_pages=False)

        @app_dbg.page("/boom")
        def boom_page():
            raise ValueError("trace_pinpoint")

        dbg_res = TestClient(app_dbg.fastapi).get("/boom")
        assert dbg_res.status_code == 500
        assert "pdu-dev-error-frame" in dbg_res.text
        assert "trace_pinpoint" in dbg_res.text
        assert "raise ValueError" in dbg_res.text
    finally:
        pdu.reset()


def test_v2_1_2_route_middleware_security_headers_and_server_helpers():
    pdu.reset()
    try:
        app = pdu.App(security_headers=True, auto_discover_pages=False)

        @app.route_middleware(matcher="/secret/*")
        def auth_mw(req):
            if req.headers.get("x-key") != "ok":
                return pdu.PlainTextResponse("Blocked", status_code=403)

        @app.route_middleware(matcher="/alias")
        def rewrite_mw(req):
            req.scope["path"] = "/real"

        @app.page("/real")
        def real_page():
            return pdu.text(
                f"PATH={pdu.pathname()}|HDR={pdu.headers().get('x-demo')}|CK={pdu.cookies().get('c1')}"
            )

        @app.page("/secret/panel")
        def secret_panel():
            return pdu.text("SECRET_OK")

        client = TestClient(app.fastapi)

        r_blocked = client.get("/secret/panel")
        assert r_blocked.status_code == 403
        assert "Blocked" in r_blocked.text
        assert r_blocked.headers.get("x-content-type-options") == "nosniff"
        assert r_blocked.headers.get("x-frame-options") == "SAMEORIGIN"

        r_ok = client.get("/secret/panel", headers={"X-Key": "ok"})
        assert r_ok.status_code == 200
        assert "SECRET_OK" in r_ok.text

        client.cookies.set("c1", "v1")
        r_alias = client.get("/alias", headers={"X-Demo": "abc"})
        assert r_alias.status_code == 200
        assert "PATH=/real|HDR=abc|CK=v1" in r_alias.text
    finally:
        pdu.reset()


def test_v2_1_2_priority_preload_remote_img_seo_links_and_theme_fouc(monkeypatch):
    import io
    import socket
    import tempfile
    import urllib.request
    from pathlib import Path
    from PIL import Image as PILImage

    pdu.reset()
    try:
        with tempfile.TemporaryDirectory() as sdir:
            hero_path = Path(sdir) / "hero.png"
            buf_local = io.BytesIO()
            PILImage.new("RGB", (400, 200), (20, 40, 80)).save(buf_local, format="PNG")
            png_bytes = buf_local.getvalue()
            hero_path.write_bytes(png_bytes)

            app = pdu.App(
                static_dir=sdir,
                static_dirs={"/static": sdir},
                image_remote_patterns=["cdn.example.com"],
                locales=["en", "es"],
                default_locale="en",
                manifest={"short_name": "MyData", "theme_color": "#112233"},
                robots={"user_agent": "*", "disallow": ["/private"]},
                auto_discover_pages=False,
            )

            @app.sitemap
            def dyn_sitemap():
                return [{"url": "/blog/dyn-1", "priority": "0.9"}]

            @app.page("/hero")
            def hero_page():
                return pdu.column(
                    pdu.image("/static/hero.png", width=200, height=100, optimize=True, priority=True),
                    pdu.page_link("/hero", label="Hero", replace=True),
                )

            client = TestClient(app.fastapi)
            html_doc = client.get("/hero").text
            assert "localStorage.getItem('pdu-theme')" in html_doc
            assert '<link rel="preload" as="image"' in html_doc
            assert 'fetchpriority="high"' in html_doc
            assert "aria-current='page'" in html_doc
            assert "hx-replace-url='true'" in html_doc
            assert 'rel="alternate" hreflang="en"' in html_doc
            assert 'rel="alternate" hreflang="es"' in html_doc
            assert 'rel="alternate" hreflang="x-default"' in html_doc

            man = client.get("/_pdu/manifest.json").json()
            assert man["short_name"] == "MyData"
            assert man["theme_color"] == "#112233"

            rob = client.get("/robots.txt").text
            assert "Disallow: /private" in rob

            sm = client.get("/sitemap.xml").text
            assert "/blog/dyn-1" in sm
            assert "<priority>0.9</priority>" in sm

            assert client.get("/_pdu/image?src=http://127.0.0.1/secret.png").status_code == 400
            assert client.get("/_pdu/image?src=https://evil.com/x.png").status_code == 400

            class _FakeResp:
                def __init__(self, data: bytes):
                    self._data = data
                def read(self, n: int = -1) -> bytes:
                    return self._data
                def __enter__(self):
                    return self
                def __exit__(self, *args):
                    return False

            monkeypatch.setattr(
                socket,
                "getaddrinfo",
                lambda *a, **kw: [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 443))],
            )
            monkeypatch.setattr(urllib.request, "urlopen", lambda *a, **kw: _FakeResp(png_bytes))

            r_rem = client.get("/_pdu/image?src=https://cdn.example.com/a.png&w=100")
            assert r_rem.status_code == 200
            assert r_rem.headers.get("content-type", "").startswith("image/webp")
    finally:
        pdu.reset()
