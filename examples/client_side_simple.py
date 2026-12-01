"""
Minimal Client-Side Reactivity Example (Hybrid SSR + Alpine Islands).

Run with:
    python examples/client_side_simple.py

Requirements:
    pip install "pydataui[data]"

Demonstrates:
- `client=True` widgets that update `$store.pdu` in the browser with zero network.
- `client_state()` to seed the Alpine store during SSR.
- `client_dataset()` plus `dataset=` / `filters=` on metrics, tables, and charts
  for 0ms in-browser filtering from data embedded once.
- Alpine directives (`x_on`, `x_show`, `x_data`) on plain PyDataUI components.
- A server-computed Plotly chart refreshed via `data_url` + `watch_keys`.

This mirrors the worked example in docs/CLIENT_SIDE_AND_SSR_GUIDE.md (section 10).
"""
import plotly.express as px
import pydataui as pdu

api = pdu.get_app()
tips = px.data.tips()
days = ["All"] + sorted(tips["day"].unique().tolist())


@api.api("/api/tips", method="GET")
def tips_histogram(request=None):
    day = (request.query_params.get("day_filter") if request else None) or "All"
    subset = tips if day == "All" else tips[tips["day"] == day]
    return px.histogram(subset, x="total_bill", nbins=20).to_plotly_json()


@pdu.page("/")
def dashboard():
    pdu.set_page_config(title="Client-Side Simple", layout="wide")

    pdu.client_state({"day_filter": "All"})
    pdu.client_dataset("tips", tips)

    with pdu.sidebar():
        pdu.title("Filters")
        pdu.selectbox("Day", days, key="day_filter", client=True)
        pdu.caption("Filters apply instantly in the browser — no server round-trip.")

    pdu.title("Restaurant Analytics")
    pdu.caption("SSR first paint. Every filter below runs client-side against one embedded dataset.")

    left, right = pdu.columns(2)
    with left:
        pdu.metric(
            "Total Revenue",
            f"${tips['total_bill'].sum():,.2f}",
            dataset="tips",
            col="total_bill",
            agg="sum",
            fmt="${:,.2f}",
            filters={"day": "day_filter"},
        )
    with right:
        pdu.metric(
            "Bills",
            f"{len(tips):,}",
            dataset="tips",
            agg="count",
            filters={"day": "day_filter"},
        )

    pdu.button(
        "Show details",
        x_data={"open": False},
        x_on={"click": "open = !open"},
        x_text="open ? 'Hide details' : 'Show details'",
        type="secondary",
    )
    pdu.info(
        "The table and scatter chart are filtered in the browser from JSON embedded "
        "once at render time. The histogram below still asks the server, then redraws "
        "with Plotly.react() — no HTML swaps anywhere."
    )

    pdu.dataframe(tips, dataset="tips", filters={"day": "day_filter"}, max_rows=25)

    pdu.plotly_chart(
        px.scatter(tips, x="total_bill", y="tip", color="sex"),
        dataset="tips",
        filters={"day": "day_filter"},
        kind="scatter",
        x="total_bill",
        y="tip",
        color="sex",
    )

    pdu.subheader("Server-computed histogram")
    pdu.plotly_chart(
        px.histogram(tips, x="total_bill", nbins=20),
        data_url="/api/tips",
        watch_keys=["day_filter"],
    )


if __name__ == "__main__":
    print("Serving client-side example at: http://127.0.0.1:8000/")
    api.run()
