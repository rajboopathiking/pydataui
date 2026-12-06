from pathlib import Path

import pytest

import pydataui as pdu
from pydataui import App, Heading
from pydataui.dx import _page_config


@pytest.mark.anyio
async def test_instant_nav_and_inspector_meta_defaults():
    app = App(title="Instant Nav", auto_discover=False)

    @app.page("/")
    def index():
        return Heading("Home")

    status_code, html, _ = await app._engine.dispatch_request("GET", "/", "", {}, "")
    assert status_code == 200
    assert 'name="pdu-instant-nav" content="1"' in html
    assert 'name="pdu-client-inspector" content="0"' in html
    assert 'name="pdu-view-transitions" content="0"' in html


@pytest.mark.anyio
async def test_instant_nav_and_inspector_opt_in_out():
    app = App(
        title="Nav Off",
        instant_nav=False,
        client_inspector=True,
        view_transitions=True,
        auto_discover=False,
    )

    @app.page("/")
    def index():
        return Heading("Home")

    status_code, html, _ = await app._engine.dispatch_request("GET", "/", "", {}, "")
    assert status_code == 200
    assert 'name="pdu-instant-nav" content="0"' in html
    assert 'name="pdu-client-inspector" content="1"' in html
    assert 'name="pdu-view-transitions" content="1"' in html


def test_track1_set_page_config_exposes_client_nav_and_inspector():
    pdu.reset()
    try:
        pdu.set_page_config(
            title="Track 1 Client DX",
            instant_nav=False,
            client_inspector=True,
            view_transitions=True,
        )
        app = pdu.get_app()
        assert app.config.instant_nav is False
        assert app.config.client_inspector is True
        assert app.config.view_transitions is True
        assert _page_config.get("instant_nav") is False
        assert _page_config.get("client_inspector") is True
        assert _page_config.get("view_transitions") is True
    finally:
        pdu.reset()


def test_bridge_implements_prefetch_cache_instant_nav_and_inspector():
    bridge = Path(pdu.__file__).parent / "styling" / "js" / "pdu-bridge.js"
    js = bridge.read_text(encoding="utf-8")
    assert "prefetchCache" in js
    assert "PREFETCH_TTL_MS" in js
    assert "performInstantNav" in js
    assert "pdu:instantnav" in js
    assert "data-pdu-instant-nav" in js
    assert "pdu-instant-nav" in js
    assert "initClientInspector" in js
    assert "pdu-client-inspector" in js
    assert "restore-snapshot" in js
    assert "syncActiveNav" in js
    assert "data-pdu-active-class" in js


def test_page_link_carries_active_state_classes_for_instant_nav():
    from pydataui.dx import _build_nav_link_html

    html = _build_nav_link_html(
        "/other",
        "Other",
        None,
        target_id="pdu-dx-main",
        prefetch=True,
        active_class="bg-primary/10 text-primary font-semibold",
    )
    assert "hx-target='#pdu-dx-main'" in html
    assert "data-pdu-prefetch='true'" in html
    assert "data-pdu-active-class='bg-primary/10 text-primary font-semibold'" in html
    assert "data-pdu-inactive-class='text-muted-foreground hover:text-foreground hover:bg-muted/50'" in html
