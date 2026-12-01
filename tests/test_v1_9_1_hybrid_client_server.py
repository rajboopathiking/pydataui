import pytest
import pydataui as pdu
from pydataui import App, State, StateVar
from pydataui.components import Box, Button, Text


def test_alpine_component_directives_render():
    comp = Box(
        Text("Live", x_text="$store.pdu.status"),
        Button("Toggle", x_on={"click": "open = !open"}, x_bind={"disabled": "loading"}),
        x_data={"open": False, "loading": False},
        x_show="open",
        x_cloak=True,
    )
    html = comp.render({})
    assert 'x-data=' in html
    assert 'x-show="open"' in html
    assert 'x-cloak' in html
    assert 'x-text="$store.pdu.status"' in html
    assert '@click="open = !open"' in html
    assert ':disabled="loading"' in html


@pytest.mark.anyio
async def test_alpine_static_bundle_and_mount_static(tmp_path):
    static_root = tmp_path / "public"
    nested = static_root / "assets" / "client"
    nested.mkdir(parents=True)
    (nested / "island.js").write_text("window.__ISLAND__ = true;", encoding="utf-8")

    app = App(title="Static Test", auto_discover=False)
    app.mount_static("/public", str(static_root))

    @app.page("/")
    def home():
        return Text("ok")

    status, body, headers = await app._engine.dispatch_request(
        "GET", "/_pdu/static/js/alpine.min.js", "", {}, ""
    )
    assert status == 200
    assert len(body) > 1000
    assert "javascript" in headers.get("content-type", "")

    status_css, _, _ = await app._engine.dispatch_request(
        "GET", "/_pdu/static/pydataui.css", "", {}, ""
    )
    assert status_css == 200

    status_pub, pub_body, _ = await app._engine.dispatch_request(
        "GET", "/public/assets/client/island.js", "", {}, ""
    )
    assert status_pub == 200
    assert "window.__ISLAND__ = true;" in pub_body

    status_trav, _, _ = await app._engine.dispatch_request(
        "GET", "/_pdu/static/../../pyproject.toml", "", {}, ""
    )
    assert status_trav in (403, 404)


@pytest.mark.anyio
async def test_ssr_hydrates_alpine_seed_and_loads_plotly_once():
    import plotly.express as px

    pdu.reset()
    df = px.data.tips().head(10)

    @pdu.page("/")
    def dashboard():
        pdu.client_state({"day_filter": "All", "xss_test": "</script><alert>"})
        pdu.client_dataset("tips", df)
        pdu.selectbox("Day", ["All", "Sun", "Sat"], key="day_filter", client=True)
        fig = px.scatter(df, x="total_bill", y="tip")
        pdu.plotly_chart(fig, data_url="/api/tips", watch_keys=["day_filter"])
        pdu.plotly_chart(fig)

    app = pdu.get_app()
    status, html, _ = await app._engine.dispatch_request("GET", "/", "", {}, "")
    assert status == 200
    assert 'id="pdu-client-seed"' in html
    assert '"day_filter": "All"' in html
    assert "</script><alert>" not in html  # Escaped safely
    assert 'id="pdu-dataset-tips"' in html
    assert 'alpine.min.js' in html
    assert html.count("plotly-2.35.2.min.js") == 1
    assert 'data-pdu-plotly="true"' in html
    assert 'PyDataUI.fetchPlotly' in html
    assert 'x-model="$store.pdu[\'day_filter\']"' in html or "x-model=\"$store.pdu[&#x27;day_filter&#x27;]\"" in html
    pdu.reset()


def test_client_selectbox_vs_server_selectbox_in_page():
    pdu.reset()

    client_sel = pdu.selectbox("Client Day", ["All", "Sun"], key="c_day", client=True)
    client_html = client_sel.render({})
    assert "hx-post" not in client_html
    assert "x-model=" in client_html

    pdu.reset()


@pytest.mark.anyio
async def test_server_keyed_selectbox_auto_wires_reactivity_in_page():
    pdu.reset()

    @pdu.page("/")
    def report():
        pdu.selectbox("Day", ["All", "Sun", "Sat"], key="srv_day")
        active = pdu.get_value("srv_day", "All")
        pdu.text(f"SelectedDay={active}")

    app = pdu.get_app()
    s1, html1, headers1 = await app._engine.dispatch_request("GET", "/", "", {}, "")
    assert s1 == 200
    assert "SelectedDay=All" in html1
    import re
    m = re.search(r'hx-post="(/_pdu/event/ActionState/[^"]+)"', html1)
    assert m is not None
    post_path = m.group(1)

    cookie = headers1.get("set-cookie", "").split(";", 1)[0]
    csrf = ""
    marker = 'name="pdu-csrf-token" content="'
    if marker in html1:
        csrf = html1.split(marker, 1)[1].split('"', 1)[0]

    s2, html2, _ = await app._engine.dispatch_request(
        "POST",
        post_path,
        "",
        {
            "cookie": cookie,
            "content-type": "application/x-www-form-urlencoded",
            "x-csrf-token": csrf,
        },
        "srv_day=Sun",
    )
    assert s2 == 200
    assert "SelectedDay=Sun" in html2
    pdu.reset()


def test_fragment_uses_live_state_snapshot():
    pdu.reset()

    class FragState(State):
        label: str = StateVar("Initial")

    @pdu.fragment
    def live_card():
        with pdu.container():
            pdu.dx._add_component(Text(FragState.label, id="frag-txt"))
        pdu.metric("Status", "OK")

    snap = {"FragState": {"label": "LiveSnapshot"}}
    from pydataui.state import _current_snapshot
    token = _current_snapshot.set(snap)
    try:
        from pydataui.dx import ActionState
        live_card()
        handler = getattr(ActionState, live_card._fragment_id)
        resp = handler()
        body = resp.body.decode("utf-8")
        assert "LiveSnapshot" in body
        assert "Status" in body
    finally:
        _current_snapshot.reset(token)
        pdu.reset()


@pytest.mark.anyio
async def test_offline_mode_zero_cdn_and_client_dataset_bindings():
    import plotly.express as px

    pdu.reset()
    df = px.data.tips().head(12)

    @pdu.page("/")
    def offline_dashboard():
        pdu.set_page_config(title="Offline Analytics", offline=True)
        pdu.client_dataset("tips", df)
        pdu.selectbox("Day", ["All", "Sun"], key="day_filter", client=True)
        pdu.metric(
            "Total Revenue",
            f"${df['total_bill'].sum():,.2f}",
            dataset="tips",
            col="total_bill",
            agg="sum",
            fmt="${:,.2f}",
            filters={"day": "day_filter"},
        )
        fig = px.scatter(df, x="total_bill", y="tip", color="sex")
        pdu.plotly_chart(
            fig,
            dataset="tips",
            filters={"day": "day_filter"},
            kind="scatter",
            x="total_bill",
            y="tip",
            color="sex",
        )
        pdu.dataframe(df, dataset="tips", filters={"day": "day_filter"}, max_rows=20)

    app = pdu.get_app()
    status, html, _ = await app._engine.dispatch_request("GET", "/", "", {}, "")
    assert status == 200
    assert "cdn.tailwindcss.com" not in html
    assert "cdn.jsdelivr.net" not in html
    assert "cdn.plot.ly" not in html
    assert "/_pdu/static/plotly.min.js" in html
    assert "/_pdu/static/js/chart.umd.min.js" not in html
    assert "/_pdu/static/js/alpine.min.js" in html
    assert "PyDataUI.updateClientMetric" in html
    assert "PyDataUI.updateClientPlotly" in html
    assert "PyDataUI.updateClientTable" in html

    s_chartjs, chartjs_body, chartjs_headers = await app._engine.dispatch_request(
        "GET", "/_pdu/static/js/chart.umd.min.js", "", {}, ""
    )
    assert s_chartjs == 200
    assert "javascript" in chartjs_headers.get("content-type", "")
    assert len(chartjs_body) > 50000

    s_plotly, plotly_body, plotly_headers = await app._engine.dispatch_request(
        "GET", "/_pdu/static/plotly.min.js", "", {}, ""
    )
    assert s_plotly == 200
    assert "javascript" in plotly_headers.get("content-type", "")
    assert "Plotly" in plotly_body[:2000]

    s_css, css_body, _ = await app._engine.dispatch_request(
        "GET", "/_pdu/static/pydataui.css", "", {}, ""
    )
    assert s_css == 200
    assert ".md\\:flex-row" in css_body
    assert ".grid-cols-4" in css_body
    assert ".md\\:grid-cols-3" in css_body
    assert css_body.count("{") == css_body.count("}")
    pdu.reset()
