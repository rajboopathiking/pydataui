import re
import pytest
import pydataui as pdu
from pydataui import App


@pytest.mark.anyio
async def test_deterministic_callbacks_no_leak_and_hx_vals():
    pdu.reset()
    seen = []

    def add_item(item_id: str = ""):
        seen.append(item_id)

    # Simulate 250 page renders: _callbacks must not grow linearly!
    ids = [pdu.dx.register_callback(add_item) for _ in range(250)]
    assert len(set(ids)) == 1
    assert len(pdu.dx._callbacks) == 1

    @pdu.page("/")
    def catalog():
        pdu.button("Add A", on_click=add_item, vals={"item_id": "rest_a"})
        pdu.button("Add B", on_click=add_item, vals={"item_id": "rest_b"})

    app = pdu.get_app()
    s1, html1, hdrs1 = await app._engine.dispatch_request("GET", "/", "", {}, "")
    assert s1 == 200
    assert "rest_a" in html1 and "rest_b" in html1
    assert html1.count("/_pdu/event/ActionState/act_") == 2
    assert "_add_item" in html1

    m = re.search(r'hx-post="(/_pdu/event/ActionState/act_[^"]+_add_item)"', html1)
    assert m is not None
    cookie = hdrs1.get("set-cookie", "").split(";", 1)[0]
    csrf = html1.split('name="pdu-csrf-token" content="', 1)[1].split('"', 1)[0]

    s2, _, _ = await app._engine.dispatch_request(
        "POST",
        m.group(1),
        "",
        {"cookie": cookie, "content-type": "application/x-www-form-urlencoded", "x-csrf-token": csrf},
        "item_id=rest_b",
    )
    assert s2 == 200
    assert seen == ["rest_b"]
    pdu.reset()


@pytest.mark.anyio
async def test_conditional_js_hx_boost_and_immutable_cache():
    pdu.reset()

    @pdu.page("/")
    def minimal():
        pdu.text("Plain Fast Page")

    app = pdu.get_app()
    s, html, _ = await app._engine.dispatch_request("GET", "/", "", {}, "")
    assert s == 200
    assert 'hx-boost="true"' in html
    assert "chart.umd.min.js" not in html
    assert "htmx-ws.js" not in html
    assert "alpine.min.js" not in html
    assert "plotly-2.35.2.min.js" not in html
    assert "pydataui.css" in html

    s_asset, _, asset_hdrs = await app._engine.dispatch_request(
        "GET", "/_pdu/static/pydataui.css", "", {}, ""
    )
    assert s_asset == 200
    assert "immutable" in asset_hdrs.get("cache-control", "")

    pdu.reset()

    @pdu.page("/charts")
    def with_chart():
        pdu.line_chart([10, 20, 30])

    app2 = pdu.get_app()
    _, html_chart, _ = await app2._engine.dispatch_request("GET", "/charts", "", {}, "")
    assert "chart.umd.min.js" in html_chart
    pdu.reset()


@pytest.mark.anyio
async def test_pydataui_build_compiled_css(tmp_path):
    from pydataui.cli.build import compile_tailwind_css

    (tmp_path / "app.py").write_text(
        'import pydataui as pdu\npdu.box(class_name="grid grid-cols-3 md:flex-row gap-4 rounded-xl")\n',
        encoding="utf-8",
    )
    out_css = compile_tailwind_css(tmp_path, tmp_path / "static" / "app.css")
    assert out_css.is_file()
    css_text = out_css.read_text(encoding="utf-8")
    assert ".grid-cols-3" in css_text
    assert ".md\\:flex-row" in css_text
    assert ".gap-4" in css_text

    app = App(title="Prod CSS", debug=False, compiled_css_path=str(out_css), auto_discover=False)

    @app.page("/")
    def home():
        return pdu.components.Text("OK")

    s, html, _ = await app._engine.dispatch_request("GET", "/", "", {}, "")
    assert s == 200
    assert "cdn.tailwindcss.com" not in html
    assert "app.css" in html


def test_client_each_repeater_and_infinite_scroll():
    pdu.reset()
    rep = pdu.client_each(
        "restaurants",
        filters={"category": "cat_filter"},
        card_fields={"title": "name", "subtitle": "cuisine", "badge": "rating"},
    )
    rep_html = rep.render({})
    assert "<template x-for=" in rep_html
    assert "PyDataUI.filterRows" in rep_html
    assert "No matching items" in rep_html

    inf = pdu.infinite_scroll("/api/items?page=2", loading_text="Fetching next 50...")
    inf_html = inf.render({})
    assert "hx-get='/api/items?page=2'" in inf_html
    assert "hx-trigger='revealed'" in inf_html
    assert "Fetching next 50..." in inf_html
    pdu.reset()
