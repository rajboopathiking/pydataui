import gzip
import re
from typing import Optional

import pytest
from pydantic import AnyUrl, Field

import pydataui as pdu
from pydataui import (
    App,
    Badge,
    Button,
    Card,
    Checkbox,
    ClientState,
    Container,
    Drawer,
    Form,
    Heading,
    Input,
    Modal,
    Select,
    Slider,
    State,
    StateVar,
    Tab,
    Tabs,
    Text,
    client_when,
)
from pydataui.client_runtime import extract_pydantic_client_rules
from pydataui.db import Model


def _csrf_and_cookie(app_or_res):
    if isinstance(app_or_res, tuple):
        _, body, headers = app_or_res
        cookie = (headers.get("set-cookie") or headers.get("Set-Cookie") or "").split(";", 1)[0]
        m = re.search(r'name="pdu-csrf-token" content="([^"]+)"', body)
        return (m.group(1) if m else ""), cookie
    raise TypeError("Expected dispatch_request tuple")


# ---------------------------------------------------------------------------
# Phase 1: Pydantic -> 0 ms Client Form Validation
# ---------------------------------------------------------------------------

def test_extract_pydantic_client_rules_constraints():
    class ProfileSchema(Model):
        username: str = Field(min_length=3, max_length=20, pattern=r"^[a-z0-9_]+$")
        email: str = Field(json_schema_extra={"format": "email"})
        website: Optional[AnyUrl] = None
        age: int = Field(ge=18, le=120)
        score: float = Field(gt=0.0, lt=100.0)
        active: bool = False

    rules = extract_pydantic_client_rules(ProfileSchema)
    assert rules["username"]["required"] is True
    assert rules["username"]["minlength"] == 3
    assert rules["username"]["maxlength"] == 20
    assert rules["username"]["pattern"] == r"^[a-z0-9_]+$"
    assert rules["email"]["required"] is True
    assert rules["email"]["type"] == "email"
    assert "required" not in rules["website"]  # Optional field must not force required
    assert rules["website"]["type"] == "url"
    assert rules["age"]["type"] == "number"
    assert rules["age"]["min"] == 18
    assert rules["age"]["max"] == 120
    assert rules["age"]["step"] == "1"
    assert rules["score"]["exclusive_min"] == 0.0
    assert rules["score"]["exclusive_max"] == 100.0
    assert "required" not in rules["active"]


@pytest.mark.anyio
async def test_phase1_dx_form_track2_form_and_admin_emit_client_validation(tmp_path):
    from fastapi.testclient import TestClient
    from pydataui.auth import AuthManager

    class SignupInput(Model):
        __tablename__ = "v23_signups"
        id: Optional[int] = None
        username: str = Field(min_length=4, max_length=16, pattern=r"^[a-z]+$")
        email: str = Field(json_schema_extra={"format": "email"})
        age: int = Field(ge=21)
        bio: Optional[str] = None

    pdu.reset()

    @pdu.page("/")
    def home():
        with pdu.form("signup_v23", schema=SignupInput):
            cols = pdu.columns(2)
            with cols[0]:
                pdu.text_input("Username", key="username")
            with cols[1]:
                pdu.text_input("Email", key="email")
            pdu.number_input("Age", value=25, key="age")
            pdu.form_submit_button("Register")

    app = pdu.get_app()
    status, html, _ = await app._engine.dispatch_request("GET", "/", "", {}, "")
    assert status == 200
    assert "data-pdu-schema=" in html
    assert 'minlength="4"' in html
    assert 'maxlength="16"' in html
    assert 'pattern="^[a-z]+$"' in html
    assert 'type="email"' in html
    assert 'min="21"' in html

    # Track 2 Form(schema=...)
    t2_form = Form(
        Input(name="username"),
        Input(name="email"),
        schema=SignupInput,
    ).render({})
    assert "data-pdu-schema=" in t2_form
    assert 'minlength="4"' in t2_form
    assert 'type="email"' in t2_form

    # /admin form wiring
    adm_app = App(storage=f"sqlite:///{tmp_path / 'adm.db'}", session_secret="v23" * 24, auto_discover=False)
    auth = AuthManager(secret_key="k" * 64)
    auth.add_user("admin", "StrongPass!23", "admin@test.io", roles=["admin"])
    adm_app.setup_auth(auth)
    adm_app.admin(SignupInput)
    tc = TestClient(adm_app.fastapi)
    r_login = tc.post("/api/auth/login", json={"username": "admin", "password": "StrongPass!23"})
    assert r_login.status_code == 200
    adm_resp = tc.get("/admin/v23_signups")
    assert adm_resp.status_code == 200
    adm_html = adm_resp.text
    assert "data-pdu-schema=" in adm_html
    assert 'type="email"' in adm_html
    assert 'minlength="4"' in adm_html

    # Bridge includes zero-round-trip validator
    s_br, bridge_js, _ = await app._engine.dispatch_request("GET", "/_pdu/static/js/pdu-bridge.js", "", {}, "")
    assert s_br == 200
    assert "validatePduForm" in bridge_js
    assert "data-pdu-schema" in bridge_js
    pdu.reset()


# ---------------------------------------------------------------------------
# Phase 2: Track 2 ClientState, Zero-Script Tabs/Modal/Drawer, client_first
# ---------------------------------------------------------------------------

@pytest.mark.anyio
async def test_phase2_track2_client_state_zero_round_trip():
    class FilterUI(ClientState):
        open: bool = False
        tab: str = "overview"
        query: str = ""
        zoom: int = 50
        compact: bool = True

    app = App(title="ClientState App", auto_discover=False)

    @app.page("/")
    def index():
        return Container(
            Button("Toggle Filters", on_click=FilterUI.open.toggle(), id="btn-toggle"),
            Button("Tab Data", on_click=FilterUI.tab.set("data"), id="btn-tab"),
            Button("+Zoom", on_click=FilterUI.zoom.inc(10), id="btn-zoom"),
            Input("Search", bind=FilterUI.query, id="inp-query"),
            Checkbox("Compact", bind=FilterUI.compact, id="chk-compact"),
            Slider(min=0, max=100, bind=FilterUI.zoom, id="sld-zoom"),
            Select(options=["overview", "data"], bind=FilterUI.tab, id="sel-tab"),
            client_when(FilterUI.open, Text(FilterUI.query), id="box-when"),
            Badge(FilterUI.tab, show=FilterUI.open, id="bdg-tab"),
        )

    status, html, _ = await app._engine.dispatch_request("GET", "/", "", {}, "")
    assert status == 200
    assert "hx-post" not in html  # Zero server round-trips for purely client UI!
    assert "alpine.min.js" in html
    assert '"FilterUI"' in html
    assert 'x-on:click=' in html
    assert 'x-model=' in html
    assert 'x-model.number=' in html
    assert 'x-show=' in html
    assert 'x-text=' in html


@pytest.mark.anyio
async def test_phase2_tabs_modal_drawer_client_chrome_and_server_compat():
    class DialogUI(ClientState):
        modal_open: bool = False
        tab_idx: int = 0

    pdu.reset()

    @pdu.page("/")
    def home():
        t1, t2 = pdu.tabs(["Summary", "Details"], variant="pill", expand=True)
        with t1:
            pdu.text("Summary panel")
        with t2:
            pdu.text("Details panel")

    app = pdu.get_app()
    s1, html1, _ = await app._engine.dispatch_request("GET", "/", "", {}, "")
    assert s1 == 200
    assert "pdu-tab-btn" in html1
    assert "pdu-tabs-pill" in html1
    assert "pdu-tabs-expand" in html1
    assert "data-pdu-tabs=" in html1
    assert "data-pdu-tab=" in html1
    assert "data-pdu-panel" in html1
    # Zero inline per-tab <script> or onclick JS!
    assert "localStorage.setItem('pdu-active-tab-" not in html1

    # Track 2 Tabs (both declarative zero-script and ClientState-bound)
    decl_tabs = Tabs(Tab("A", Text("Body A")), Tab("B", Text("Body B")), id="t2").render({})
    assert "data-pdu-tabs='t2'" in decl_tabs
    assert "data-pdu-tab='t2-panel-0'" in decl_tabs
    assert "data-pdu-panel" in decl_tabs
    assert "pdu-tab-content-hidden hidden" in decl_tabs

    alpine_tabs = Tabs(Tab("One", Text("1")), Tab("Two", Text("2")), active_tab=DialogUI.tab_idx, id="at").render({})
    assert "x-on:click=" in alpine_tabs
    assert "x-show=" in alpine_tabs

    # Declarative & ClientState Modal + Drawer
    m_trig = Modal(Text("Hello modal"), title="Confirm", trigger=Button("Open Modal", id="open-m"), id="m1").render({})
    assert 'data-pdu-modal="m1"' in m_trig
    assert 'data-pdu-modal-panel="true"' in m_trig
    assert 'data-pdu-modal-close="m1"' in m_trig
    assert "hx-post" not in m_trig

    m_cs = Modal(Text("Alpine modal"), is_open=DialogUI.modal_open, id="m2").render({})
    assert 'x-show=' in m_cs
    assert 'x-on:click=' in m_cs

    d_trig = Drawer(Text("Drawer body"), title="Nav", trigger="Open Drawer", id="d1").render({})
    assert 'data-pdu-modal="d1"' in d_trig
    assert 'data-pdu-modal-panel="true"' in d_trig
    assert 'data-pdu-modal-close="d1"' in d_trig
    pdu.reset()


@pytest.mark.anyio
async def test_phase2_client_first_mode_avoids_sync_handler():
    pdu.reset()

    @pdu.page("/")
    def home():
        pdu.set_page_config(client_first=True)
        with pdu.container():
            pdu.text_input("Query", value="init", key="q")
            pdu.slider("Limit", 1, 50, value=10, key="lim")
            pdu.selectbox("Env", ["dev", "prod"], key="env")
            pdu.checkbox("Dry run", key="dry")

    app = pdu.get_app()
    s, html, _ = await app._engine.dispatch_request("GET", "/", "", {}, "")
    assert s == 200
    assert "/_pdu/event/ActionState/_sync_widget_state_handler" not in html
    assert "x-model" in html
    assert "alpine.min.js" in html
    pdu.reset()


# ---------------------------------------------------------------------------
# Phase 3: Fragment Fast-Path, partial_re_render OOB Swaps, Fast Snapshot
# ---------------------------------------------------------------------------

@pytest.mark.anyio
async def test_phase3_fragment_fast_path_skips_full_page():
    class FragAppState(State):
        n: int = StateVar(0)

        def bump(self):
            self.n += 1

    calls = {"page": 0, "frag": 0}
    app = App(title="Frag Fast Path", auto_discover=False)

    @app.fragment("fast-box")
    def fast_box():
        calls["frag"] += 1
        return Container(Heading(FragAppState.n, id="fast-val"), id="fast-box")

    @app.page("/")
    def index():
        calls["page"] += 1
        return Container(
            Heading("Expensive Full Page", id="full-page-hdr"),
            fast_box(),
            Button("Bump", on_click=FragAppState.bump.target_to("#fast-box")),
        )

    init_res = await app._engine.dispatch_request("GET", "/", "", {}, "")
    csrf, cookie = _csrf_and_cookie(init_res)
    assert calls["page"] == 1
    assert calls["frag"] == 1

    s, body, _ = await app._engine.dispatch_request(
        "POST",
        "/_pdu/event/FragAppState/bump",
        "",
        {
            "cookie": cookie,
            "x-csrf-token": csrf,
            "hx-request": "true",
            "hx-target": "#fast-box",
        },
        "",
    )
    assert s == 200
    assert calls["page"] == 1  # Page handler MUST NOT re-execute!
    assert calls["frag"] == 2
    assert "1" in body
    assert "Expensive Full Page" not in body


@pytest.mark.anyio
async def test_phase3_partial_re_render_oob_and_structural_fallback():
    class PartialCountState(State):
        count: int = StateVar(10)
        show_extra: bool = StateVar(False)

        def inc(self):
            self.count += 1

        def toggle_extra(self):
            self.show_extra = not self.show_extra

    app = App(title="OOB App", partial_re_render=True, auto_discover=False)

    @app.page("/")
    def index():
        children = [
            Heading("Static Shell Header", id="shell-hdr"),
            Text(PartialCountState.count),
            Button("+1", on_click=PartialCountState.inc),
            Button("Toggle", on_click=PartialCountState.toggle_extra),
        ]
        if PartialCountState.show_extra:
            children.append(Text("Extra Visible", id="extra-node"))
        return Container(*children, id="page-wrap")

    init_res = await app._engine.dispatch_request("GET", "/", "", {}, "")
    csrf, cookie = _csrf_and_cookie(init_res)
    init_body = init_res[1]
    assert 'data-pdu-bind="PartialCountState.count"' in init_body
    assert 'id="pdu-b-PartialCountState-count-0"' in init_body

    # Mutating non-structural bound leaf `count` -> tiny OOB patch + HX-Reswap: none
    s1, b1, h1 = await app._engine.dispatch_request(
        "POST",
        "/_pdu/event/PartialCountState/inc",
        "",
        {
            "cookie": cookie,
            "x-csrf-token": csrf,
            "hx-request": "true",
            "hx-target": "#pdu-root",
        },
        "",
    )
    assert s1 == 200
    assert (h1.get("hx-reswap") or h1.get("HX-Reswap")) == "none"
    assert 'hx-swap-oob="outerHTML"' in b1
    assert 'id="pdu-b-PartialCountState-count-0"' in b1
    assert ">11<" in b1
    assert "Static Shell Header" not in b1

    # Mutating structural conditional `show_extra` -> full fragment fallback
    s2, b2, h2 = await app._engine.dispatch_request(
        "POST",
        "/_pdu/event/PartialCountState/toggle_extra",
        "",
        {
            "cookie": cookie,
            "x-csrf-token": csrf,
            "hx-request": "true",
            "hx-target": "#pdu-root",
        },
        "",
    )
    assert s2 == 200
    assert (h2.get("hx-reswap") or h2.get("HX-Reswap")) is None
    assert "Extra Visible" in b2


def test_phase3_session_fast_clone_isolation():
    from pydataui.session import Session

    sess = Session("s1")
    sess.data = {"nested": {"nums": [1, 2, 3]}, "count": 5}
    sess.snapshot_baseline()
    sess.data["nested"]["nums"].append(4)
    sess.data["count"] = 6
    assert sess._initial_data["nested"]["nums"] == [1, 2, 3]
    assert sess._initial_data["count"] == 5


# ---------------------------------------------------------------------------
# Phase 4: Tailwind CDN Opt-Out & Gzip Static Compression
# ---------------------------------------------------------------------------

@pytest.mark.anyio
async def test_phase4_tailwind_cdn_opt_out_and_gzip_static():
    app = App(title="Slim App", tailwind_cdn=False, auto_discover=False)

    @app.page("/")
    def index():
        return Heading("Slim")

    s_page, html, _ = await app._engine.dispatch_request("GET", "/", "", {}, "")
    assert s_page == 200
    assert "cdn.tailwindcss.com" not in html
    assert "pydataui.css" in html
    assert "htmx.min.js" in html

    # Track 1 set_page_config(tailwind_cdn=False)
    pdu.reset()

    @pdu.page("/")
    def t1_slim():
        pdu.set_page_config(tailwind_cdn=False)
        pdu.write("Zero Tailwind CDN")

    t1_app = pdu.get_app()
    s_t1, html_t1, _ = await t1_app._engine.dispatch_request("GET", "/", "", {}, "")
    assert s_t1 == 200
    assert "cdn.tailwindcss.com" not in html_t1
    pdu.reset()

    # Gzip static asset negotiation (raw ASGI without vs with Accept-Encoding: gzip)
    async def _asgi_get(hdrs):
        raw_headers = []
        raw_chunks = []
        status_holder = {}

        async def receive():
            return {"type": "http.request", "body": b"", "more_body": False}

        async def send(msg):
            if msg["type"] == "http.response.start":
                status_holder["code"] = msg["status"]
                raw_headers.extend((k.decode().lower(), v.decode()) for k, v in msg.get("headers", []))
            elif msg["type"] == "http.response.body":
                raw_chunks.append(msg.get("body", b""))

        scope = {
            "type": "http",
            "method": "GET",
            "path": "/_pdu/static/js/pdu-bridge.js",
            "query_string": b"",
            "headers": hdrs,
        }
        await app._engine(scope, receive, send)
        return status_holder["code"], dict(raw_headers), b"".join(raw_chunks)

    s_plain, h_plain, raw_bytes = await _asgi_get([])
    assert s_plain == 200
    assert "content-encoding" not in h_plain

    s_gz, h_gz, gz_bytes = await _asgi_get([(b"accept-encoding", b"gzip, deflate")])
    assert s_gz == 200
    assert h_gz.get("content-encoding") == "gzip"
    assert len(gz_bytes) < len(raw_bytes) * 0.45
    assert gzip.decompress(gz_bytes) == raw_bytes


# ---------------------------------------------------------------------------
# Phase 5: Extended ClientState Lists/Computed, Top Loader, DOM Morph & Widgets
# ---------------------------------------------------------------------------

def test_phase5_client_state_list_mutations_computed_and_client_list():
    from pydataui import ClientState, client_computed, client_list, Card, Text, Button, Input

    class TodoClient(ClientState):
        draft: str = ""
        tax_rate: float = 0.1
        price: int = 20
        qty: int = 3
        items: list = ["Learn PyDataUI", "Ship fast"]

        @client_computed
        def total_cost(self):
            return self.price * self.qty

        @client_computed
        def summary(self):
            return (self.items.length > 0).when("Active", "Empty")

    # Ensure expressions & mutations generate Alpine store JS without server calls
    add_action = TodoClient.items.append_from(TodoClient.draft, clear=True)
    rm_action = TodoClient.items.remove_at(0)
    clr_action = TodoClient.items.clear()
    assert "$store.pdu" in add_action.js and "TodoClient" in add_action.js and ".push(" in add_action.js
    assert "splice" in rm_action.js
    assert "= []" in clr_action.js

    # Arithmetic, ternary .when(), and .format() expressions
    formatted = TodoClient.total_cost.format(prefix="$", decimals=2, suffix=" USD")
    assert "$store.pdu" in formatted.expr and "price" in formatted.expr
    assert "USD" in formatted.expr
    assert "Active" in TodoClient.summary.expr

    # Render client_list with <template x-for>
    lst = client_list(
        TodoClient.items,
        render_item=lambda item, idx: Card(
            Text(item),
            Button("Remove", on_click=TodoClient.items.remove_at(idx)),
        ),
    )
    rendered = lst.render({})
    assert "<template x-for=" in rendered
    assert "TodoClient" in rendered and "items" in rendered
    assert "splice" in rendered


@pytest.mark.anyio
async def test_phase5_loading_bar_and_dom_morph_defaults_and_opt_out():
    app = App(title="Next Style App", auto_discover=False)

    @app.page("/")
    def index():
        return Container(Heading("Main"))

    status_code, html, _ = await app._engine.dispatch_request("GET", "/", "", {}, "")
    assert status_code == 200
    assert 'id="pdu-top-loader"' in html
    assert 'name="pdu-loading-bar" content="1"' in html
    assert 'name="pdu-dom-morph" content="1"' in html

    # Opt-out works cleanly
    app_off = App(title="Plain", loading_bar=False, dom_morph=False, auto_discover=False)

    @app_off.page("/")
    def index_off():
        return Heading("Plain")

    s_off, html_off, _ = await app_off._engine.dispatch_request("GET", "/", "", {}, "")
    assert s_off == 200
    assert 'id="pdu-top-loader"' not in html_off
    assert 'name="pdu-loading-bar" content="0"' in html_off
    assert 'name="pdu-dom-morph" content="0"' in html_off

    # Track 1 polling fragment marks data-pdu-silent so polling never flashes the loader
    pdu.reset()

    @pdu.page("/")
    def t1_home():
        pdu.set_page_config(title="T1 Loader", theme="claude")

        @pdu.fragment(run_every=5)
        def beat():
            pdu.write("Live heartbeat")

        beat()

    t1_app = pdu.get_app()
    s1, html1, _ = await t1_app._engine.dispatch_request("GET", "/", "", {}, "")
    assert s1 == 200
    assert 'id="pdu-top-loader"' in html1
    assert 'data-pdu-silent="true"' in html1
    pdu.reset()

    # Check bridge JS runtime hooks
    _, bridge_js, _ = await app._engine.dispatch_request("GET", "/_pdu/static/js/pdu-bridge.js", "", {}, "")
    assert "window.PyDataUI.startLoader" in bridge_js
    assert "window.PyDataUI.morphDom" in bridge_js
    assert "[data-pdu-combobox]" in bridge_js
    assert "[data-pdu-accordion]" in bridge_js
    assert "[data-pdu-sortable]" in bridge_js


def test_phase5_rich_client_widgets_combobox_accordion_sortable_list():
    from pydataui import Combobox, Accordion, AccordionItem, SortableList, ClientState

    class FilterClient(ClientState):
        tags: list = ["python", "rust"]
        stages: list = ["Ingest", "Train", "Deploy"]

    cb = Combobox(
        options=["python", "rust", "typescript"],
        bind=FilterClient.tags,
        multiple=True,
        label="Languages",
    )
    cb_html = cb.render({})
    assert 'data-pdu-combobox="true"' in cb_html
    assert 'data-pdu-cb-multiple="true"' in cb_html
    assert 'data-pdu-store-path="FilterClient.tags"' in cb_html
    assert "data-pdu-cb-search='true'" in cb_html
    assert "data-pdu-cb-option='typescript'" in cb_html

    acc = Accordion(
        AccordionItem("What is PyDataUI?", Text("Full-stack Python UI"), open=True),
        AccordionItem("Zero Node?", Text("Yes, single ~510 KB wheel")),
        multiple=False,
    )
    acc_html = acc.render({})
    assert 'data-pdu-accordion="true"' in acc_html
    assert 'data-pdu-accordion-multiple="false"' in acc_html
    assert acc_html.count("data-pdu-acc-trigger='true'") == 2

    sl = SortableList(bind=FilterClient.stages, name="pipeline_order")
    sl_html = sl.render({})
    assert 'data-pdu-sortable="true"' in sl_html
    assert 'data-pdu-store-path="FilterClient.stages"' in sl_html
    assert sl_html.count("draggable='true'") == 3
    assert sl_html.count("data-pdu-sort-up='true'") == 3
    assert sl_html.count("data-pdu-sort-down='true'") == 3

    # Track 1 procedural helpers work inside @pdu.page without side effects
    pdu.reset()
    @pdu.page("/")
    def widgets_t1():
        pdu.combobox("Framework", ["pydataui", "fastapi"], value="pydataui", on_change=FilterClient.tags.clear())
        pdu.accordion([("Details", "Inline zero-round-trip accordion")])
        pdu.sortable_list(["First", "Second"], on_reorder=FilterClient.stages.clear())
    out_t1 = pdu.get_app()._page_router._routes["/"].handler()
    rendered_t1 = out_t1.render({})
    assert 'data-pdu-combobox="true"' in rendered_t1
    assert 'data-pdu-accordion="true"' in rendered_t1
    assert 'data-pdu-sortable="true"' in rendered_t1
    pdu.reset()


# ---------------------------------------------------------------------------
# Phase 6: Claude Classical Editorial & 10 Curated Studio Themes
# ---------------------------------------------------------------------------

@pytest.mark.anyio
async def test_phase6_claude_and_curated_editorial_themes():
    from pydataui import CURATED_THEMES, list_themes
    from pydataui.compiler.templates import PALETTES
    from pydataui.dx import THEME_PRESETS, _resolve_theme_css

    expected_curated = [
        "claude",
        "claude_retro",
        "paperback",
        "matcha",
        "espresso",
        "nordic",
        "lavender",
        "bauhaus",
        "sunset_retro",
        "midnight_ink",
        "gitdiagram",
        "neo_lime",
        "neo_amber",
        "neo_sky",
        "vercel",
        "linear",
        "stripe",
        "supabase",
        "catppuccin",
        "tokyo_night",
        "dracula",
        "aurora_glass",
        "raycast",
        "cursor",
        "notion",
        "figma",
        "openai",
        "perplexity",
        "arc",
        "mintlify",
        "monokai",
        "cyber_neo",
    ]
    themes_meta = list_themes()
    assert len(themes_meta) == 32
    for name in expected_curated:
        assert name in CURATED_THEMES
        assert name in themes_meta
        assert name in THEME_PRESETS
        assert name in PALETTES
        css_vars = _resolve_theme_css(name)
        assert CURATED_THEMES[name]["primary"] in css_vars
        assert "--pdu-font-heading" in css_vars

    # GitDiagram-inspired neo-brutalist theme applies bold borders & hard offset shadows in Track 2 & Track 1
    app_gd = App(title="GitDiagram Style", theme="gitdiagram", auto_discover=False)

    @app_gd.page("/")
    def gd_home():
        return Heading("Repos, explained fast")

    s_gd, html_gd, _ = await app_gd._engine.dispatch_request("GET", "/", "", {}, "")
    assert s_gd == 200
    assert app_gd.config.palette == "gitdiagram"
    assert app_gd.config.theme == "light"
    assert "#F2E6FF" in html_gd
    assert "#BF81FD" in html_gd
    assert "6px 6px 0px 0px #000000" in html_gd

    # Track 1 brutalist + glass surface styles
    pdu.reset()
    pdu.set_page_config(title="T1 Glass", theme="aurora_glass")
    assert pdu.get_app().config.palette == "aurora_glass"
    assert "backdrop-filter: blur" in _resolve_theme_css("aurora_glass")
    assert "6px 6px 0px 0px #000000" in _resolve_theme_css("gitdiagram")
    pdu.reset()

    # Track 2 App(theme="claude") defaults to warm parchment light mode + terracotta coral
    app_claude = App(title="Claude Studio", theme="claude", auto_discover=False)

    @app_claude.page("/")
    def claude_home():
        return Heading("Warm Editorial Studio")

    s_cl, html_cl, _ = await app_claude._engine.dispatch_request("GET", "/", "", {}, "")
    assert s_cl == 200
    assert app_claude.config.palette == "claude"
    assert app_claude.config.theme == "light"
    assert "#FAF9F5" in html_cl
    assert "#D97757" in html_cl
    assert "--pdu-font-heading" in html_cl

    # Track 2 midnight_ink defaults to dark mode when theme omitted
    app_mid = App(title="Midnight Atelier", palette="midnight_ink", auto_discover=False)
    assert app_mid.config.theme == "dark"

    # Track 1 pdu.set_page_config(theme="claude") automatically uses warm light mode unless dark_mode=True
    pdu.reset()
    pdu.set_page_config(title="T1 Claude", theme="claude")
    assert pdu.get_app().config.palette == "claude"
    assert pdu.get_app().config.theme == "light"

    pdu.reset()
    pdu.set_page_config(title="T1 Claude Dark", theme="claude", dark_mode=True)
    assert pdu.get_app().config.palette == "claude"
    assert pdu.get_app().config.theme == "dark"
    pdu.reset()

    # v2.26.0 Modern UI themes: Raycast dark default, Arc glassmorphism, Cyber Neo brutalist
    app_ray = App(title="Raycast Mode", theme="raycast", auto_discover=False)
    assert app_ray.config.theme == "dark"
    assert "#FF6363" in _resolve_theme_css("raycast")
    assert "backdrop-filter: blur" in _resolve_theme_css("arc")
    assert "6px 6px 0px 0px #09090B" in _resolve_theme_css("cyber_neo")
    pdu.set_page_config(title="T1 Cyber", theme="cyber_neo")
    assert pdu.get_app().config.palette == "cyber_neo"
    pdu.reset()


@pytest.mark.anyio
async def test_phase7_ui_visual_fixes_and_high_appeal_components():
    import os
    import json as _json
    from pydataui import (
        BentoCard,
        BentoGrid,
        Breadcrumb,
        Drawer,
        Empty,
        JSONViewer,
        Modal,
        PromptChips,
        Tab,
        Tabs,
        Text,
        ThemePicker,
        ThinkingBlock,
        Toast,
    )

    css_path = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        "pydataui",
        "styling",
        "css",
        "pydataui.css",
    )
    with open(css_path, "r", encoding="utf-8") as f:
        css_text = f.read()

    # 1. Breadcrumb must not double-inject '/' via CSS ::after
    assert ".pdu-breadcrumb-item::after { content: '/';" not in css_text
    bc_html = Breadcrumb(items=[{"label": "Home", "href": "/"}, {"label": "Docs"}]).render({})
    assert "pdu-breadcrumb-separator" in bc_html

    # 2. Offline .hidden rule must override .flex/.grid display rules, and line Tabs have underline styles
    assert css_text.index(".grid { display: grid; }") < css_text.index(".hidden { display: none; }")
    assert ".pdu-tabs-nav" in css_text
    assert ".pdu-tab-btn.pdu-tab-active" in css_text
    t_html = Tabs(Tab("One", Text("A")), Tab("Two", Text("B")), variant="line").render({})
    assert "pdu-tabs-nav" in t_html
    assert "pdu-tab-active" in t_html

    # 3. Modal & Drawer inherit theme surface custom properties
    m_html = Modal(Text("Hi"), title="Modal", is_open=True).render({})
    d_html = Drawer(Text("Hi"), title="Drawer", is_open=True).render({})
    assert "var(--pdu-color-card" in m_html
    assert "var(--radius" in m_html
    assert "var(--pdu-shadow-card" in m_html
    assert "var(--pdu-color-card" in d_html

    # 4. Toast uses null-safe remove and SVG ThemeToggle renders without emoji
    toast_html = Toast("Saved", duration=2000).render({})
    assert "if(el) el.remove()" in toast_html

    # 5. Empty SVG presets + JSONViewer theme-aware copy bar
    empty_html = Empty("Nothing found", preset="search").render({})
    assert "<svg" in empty_html and "pdu-empty-icon" in empty_html
    jv_html = JSONViewer({"status": "ok"}).render({})
    assert "pdu-json-viewer" in jv_html and "Copy" in jv_html and "var(--pdu-color-input" in jv_html

    # 6. ThemePicker emits 0ms JSON token payload ONLY when used
    app_plain = App(title="Plain", auto_discover=False)

    @app_plain.page("/")
    def plain_home():
        return Text("No picker here")

    _, plain_html, _ = await app_plain._engine.dispatch_request("GET", "/", "", {}, "")
    assert "pdu-theme-picker-data" not in plain_html

    tp_html = ThemePicker(presets=["claude", "raycast", "arc", "cyber_neo"]).render({})
    assert "data-pdu-theme-picker='true'" in tp_html
    assert "pdu-theme-picker-data" in tp_html
    json_slice = tp_html.split("id='pdu-theme-picker-data'>", 1)[1].split("</script>", 1)[0]
    parsed = _json.loads(json_slice)
    assert set(parsed["themes"].keys()) == {"claude", "raycast", "arc", "cyber_neo"}
    assert "brutalist" in parsed["surfaces"] and "glass" in parsed["surfaces"]

    # 7. BentoGrid, ThinkingBlock, PromptChips & Track 1 wrappers (including responsive sidebar & SVG toggle)
    bento_html = BentoGrid(
        BentoCard(
            ThinkingBlock(summary="Checked 2 tables", steps=["Step A", "Step B"]),
            PromptChips(["Summarize", "Export"], fill_only=True),
            title="Tile 1",
            badge="Beta",
            col_span=2,
        ),
        columns=3,
    ).render({})
    assert "pdu-bento-grid" in bento_html and "md:col-span-2" in bento_html
    assert "pdu-thinking" in bento_html and "data-pdu-prompt-chip=" in bento_html

    pdu.reset()
    pdu.set_page_config(title="T1 Showcase", theme="raycast")
    with pdu.sidebar():
        pdu.theme_toggle()
        pdu.theme_picker(presets=["raycast", "claude"])
    pdu.command_palette(items=[{"label": "Go Home", "href": "/", "shortcut": "G H"}])
    with pdu.bento_grid(columns=2):
        with pdu.bento_card(title="Trace", col_span=2):
            pdu.thinking(summary="Done", steps=["Loaded metrics"])
            pdu.prompt_chips(["Drill down"])
    with pdu.tabs(["A", "B"], variant="line")[0]:
        pdu.empty_state("Nothing queued", preset="folder")
        pdu.toast("Ready", variant="success")

    t1_app = pdu.get_app()
    s1, t1_html, _ = await t1_app._engine.dispatch_request("GET", "/", "", {}, "")
    assert s1 == 200
    assert "🌓" not in t1_html
    assert "pdu-dx-mobile-toggle" in t1_html
    assert "flex-direction: row !important" not in t1_html
    assert "pdu-tabs-nav" in t1_html
    assert "data-pdu-command-trigger='true'" in t1_html
    assert "data-pdu-command-dialog=\"true\"" in t1_html
    assert "data-pdu-theme-picker='true'" in t1_html
    assert "pdu-bento-grid" in t1_html
    assert "Nothing queued" in t1_html
    assert "pdu-toast-success" in t1_html

    bridge_path = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        "pydataui",
        "styling",
        "js",
        "pdu-bridge.js",
    )
    with open(bridge_path, "r", encoding="utf-8") as bf:
        assert "setProperty(k, tokens[k], 'important')" in bf.read()
    pdu.reset()

