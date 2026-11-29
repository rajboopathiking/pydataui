"""
Tests for Track 1 (Main Streamlit-Competitor Track) Built-in Hide/Expand Sidebar
and Full Track 1 + TUI Parity.
"""
import io
import sys
import pydataui as pdu
from pydataui.tui import render_to_rich, render_to_ascii, run_tui


def test_track1_builtin_collapsible_sidebar_hide_and_expand():
    pdu.reset()
    with pdu.sidebar():
        pdu.header("Controls")
        pdu.selectbox("Environment", ["prod", "staging"], key="env")

    pdu.title("Production Cluster")
    pdu.metric("Requests/sec", "38,400", delta="+18%")

    app = pdu.get_app()
    # Use FastAPI TestClient for clean sync dispatch
    from fastapi.testclient import TestClient
    client = TestClient(app.asgi_app)
    resp = client.get("/")
    assert resp.status_code == 200
    html = resp.text
    assert "pdu-dx-shell" in html
    assert "pdu-dx-sidebar" in html
    assert "pdu-dx-sidebar-expand" in html
    assert "__pduToggleDxSidebar" in html
    assert "pdu-dx-sidebar-hidden" in html
    assert "Hide sidebar" in html
    assert "Expand sidebar" in html
    pdu.reset()


def test_track1_full_widgets_render_in_tui_rich_and_ascii():
    pdu.reset()
    pdu.set_page_config(title="Track 1 TUI Monitor")

    with pdu.sidebar():
        pdu.header("Filters")
        pdu.selectbox("Cluster", ["us-east", "eu-west"], key="cluster")
        pdu.toggle("Live Stream", value=True, key="live")
        pdu.slider("Threshold", 0, 100, 75, key="thresh")

    pdu.title("Track 1 Ops Center")
    pdu.badge("ONLINE", color="emerald")
    pdu.success("All inference workers operational.")
    pdu.metric("Throughput", "38.4k/s", delta="+12%")
    pdu.stat_card("P99 Latency", "1.2 ms", change="-0.4ms", sparkline=[4, 3, 2, 1])
    pdu.progress(80, text_label="Sync")
    pdu.bar_chart({"labels": ["A", "B", "C"], "datasets": [{"label": "Load", "data": [10, 45, 30]}]})
    pdu.line_chart([12, 18, 15, 29])
    pdu.sparkline([5, 10, 8, 15])
    pdu.dataframe([{"node": "gpu-01", "status": "Healthy"}, {"node": "gpu-02", "status": "Idle"}])
    with pdu.card():
        pdu.text("Card without explicit title")
    pdu.markdown("## Live Markdown\n- Item one")
    pdu.code("print('hello pydataui')", language="python")
    pdu.json({"nodes": 16, "healthy": True})
    pdu.password_input("Token", value="secret123", key="tok")
    pdu.checkbox("Auto-scale", value=True, key="autoscale")
    pdu.link_button("Docs", url="https://github.com/rajboopathiking/pydataui")
    pdu.download_button("Export", data={"ok": True}, file_name="metrics.json")

    with pdu.expander("Trace Details", expanded=True):
        pdu.text("Span 01 complete")

    with pdu.status("Pipeline Step", state="complete", expanded=True):
        pdu.text("Loaded 10k rows")

    t1, t2 = pdu.tabs(["Overview", "Raw"])
    with t1:
        pdu.text("Overview Tab Body")
    with t2:
        pdu.text("Raw Tab Body")

    layout = pdu.get_app().routes["/"]()

    # ASCII verification
    ascii_out = render_to_ascii(layout)
    assert "Sidebar" in ascii_out
    assert "Filters" in ascii_out
    assert "Track 1 Ops Center" in ascii_out
    assert "[ONLINE]" in ascii_out
    assert "All inference workers operational." in ascii_out
    assert "Throughput: 38.4k/s" in ascii_out
    assert "P99 Latency" in ascii_out
    assert "gpu-01" in ascii_out
    assert "Card without explicit title" in ascii_out
    assert "80%" in ascii_out
    assert "Live Markdown" in ascii_out
    assert "Overview Tab Body" in ascii_out
    assert "Loaded 10k rows" in ascii_out
    assert "Export" in ascii_out

    # Rich verification
    rich_out = render_to_rich(layout)
    assert rich_out is not None
    from rich.console import Console
    buf = io.StringIO()
    c = Console(file=buf, force_terminal=False, width=120)
    c.print(rich_out)
    rendered_text = buf.getvalue()
    assert "Sidebar" in rendered_text
    assert "Track 1 Ops Center" in rendered_text
    assert "All inference workers operational." in rendered_text
    assert "1.2 ms" in rendered_text
    assert "gpu-01" in rendered_text
    assert "Card without explicit title" in rendered_text
    assert "method_proxy" not in rendered_text
    assert "80%" in rendered_text
    assert "Docs" in rendered_text
    assert "metrics.json" in rendered_text

    # Zero-arg Track 1 pdu.run_tui(once=True) verification
    old_stdout = sys.stdout
    cap = io.StringIO()
    try:
        sys.stdout = cap
        pdu.run_tui(once=True)
    finally:
        sys.stdout = old_stdout
    assert "Track 1 Ops Center" in cap.getvalue()
    assert pdu.__version__ in cap.getvalue()
    pdu.reset()


def test_track1_tui_interactive_action_and_session_state():
    pdu.reset()
    pdu.session_state["clicks"] = 0

    def bump():
        pdu.session_state["clicks"] = int(pdu.session_state.get("clicks", 0)) + 1

    pdu.title("Track 1 Counter")
    pdu.button("Bump", on_click=bump)
    pdu.text_input("Filter", key="filter_val")

    old_stdin, old_stdout = sys.stdin, sys.stdout
    cap = io.StringIO()
    try:
        # Execute friendly action name `bump`, mutate session_state via `set`, and exit
        sys.stdin = io.StringIO("bump\nset filter_val=gpu\nq\n")
        sys.stdout = cap
        run_tui(interactive=True)
    finally:
        sys.stdin, sys.stdout = old_stdin, old_stdout

    assert pdu.session_state["clicks"] == 1
    assert pdu.session_state["filter_val"] == "gpu"
    pdu.reset()
