"""
Terminal User Interface (TUI) compiler and runner for PyDataUI.
Renders both Track 1 procedural (`pdu.*`) and Track 2 declarative (`App`) component trees
directly in terminal emulators using Rich, with clean ASCII fallback for headless clusters
and SSH sessions, plus an interactive command dock for live input/output and action dispatch.
"""
from __future__ import annotations
import html as _html
import json as _json
import re
import sys
import time
from typing import Any, Dict, List, Optional, Tuple

try:
    import rich
    from rich.console import Console, Group
    from rich.panel import Panel
    from rich.table import Table as RichTable
    from rich.columns import Columns
    from rich.text import Text as RichText
    from rich.rule import Rule
    from rich.live import Live
    from rich.prompt import Prompt
    from rich.markdown import Markdown as RichMarkdown
    from rich.syntax import Syntax as RichSyntax
    _HAS_RICH = True
except ImportError:
    _HAS_RICH = False

from .components.base import Component
from .components.data_display import sniff_tabular_data

_SPARK_CHARS = "▁▂▃▄▅▆▇█"


def _get_version() -> str:
    try:
        from . import __version__
        return str(__version__)
    except Exception:
        return "2.25.0"


def _raw_attr(comp: Any, attr: str, default: Any = None) -> Any:
    """Safely read an attribute or prop without triggering Component.__getattr__ DX proxies."""
    inst_dict = getattr(comp, "__dict__", {})
    if attr in inst_dict:
        val = inst_dict[attr]
        return default if val is None else val
    props = inst_dict.get("props")
    if isinstance(props, dict) and attr in props:
        val = props[attr]
        return default if val is None else val
    if not hasattr(type(comp), "__getattr__"):
        val = getattr(comp, attr, default)
        return default if val is None else val
    return default


def _resolve_attr(comp: Any, attr: str, snap: Dict[str, Any], default: Any = None) -> Any:
    val = _raw_attr(comp, attr, default)
    if val is None:
        return default
    if hasattr(comp, "_resolve_value") and not callable(val):
        try:
            return comp._resolve_value(val, snap)
        except Exception:
            pass
    return val.resolve(snap) if hasattr(val, "resolve") else val


def _extract_label_or_text(comp: Any, snap: Dict[str, Any], default: str = "") -> str:
    for attr in ("text", "label", "title", "content"):
        val = _resolve_attr(comp, attr, snap)
        if val not in (None, ""):
            if isinstance(val, Component):
                parsed = _parse_raw_html(val, snap)
                if parsed[1].get("text"):
                    return parsed[1]["text"]
            return str(val)
    children = getattr(comp, "children", None) or getattr(comp, "children_list", None) or []
    if children:
        first = children[0]
        if isinstance(first, Component):
            if type(first).__name__ == "RawHtml":
                return _parse_raw_html(first, snap)[1].get("text", "")
            return _extract_label_or_text(first, snap, default)
        val = first.resolve(snap) if hasattr(first, "resolve") else first
        return str(val)
    return default


def _strip_html(raw: str) -> str:
    cleaned = re.sub(r"<(script|style)\b[^>]*>.*?</\1>", "", raw, flags=re.IGNORECASE | re.DOTALL)
    cleaned = re.sub(r"<br\s*/?>|</(div|p|li|tr|h[1-6])>", "\n", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"<[^>]+>", " ", cleaned)
    cleaned = _html.unescape(cleaned)
    lines = [re.sub(r"[ \t]+", " ", ln).strip() for ln in cleaned.splitlines()]
    return "\n".join(ln for ln in lines if ln)


def _format_sparkline(values: List[float]) -> str:
    nums: List[float] = []
    for v in values:
        try:
            nums.append(float(v))
        except (TypeError, ValueError):
            pass
    if not nums:
        return "—"
    lo, hi = min(nums), max(nums)
    span = (hi - lo) or 1.0
    return "".join(_SPARK_CHARS[min(len(_SPARK_CHARS) - 1, int(((v - lo) / span) * (len(_SPARK_CHARS) - 1)))] for v in nums)


def _format_progress_bar(pct: float, width: int = 24) -> str:
    clamped = max(0.0, min(100.0, pct))
    filled = int(round((clamped / 100.0) * width))
    return f"[{'█' * filled}{'░' * (width - filled)}] {clamped:.0f}%"


def _parse_raw_html(comp: Any, snap: Dict[str, Any]) -> Tuple[str, Dict[str, Any]]:
    """Classify RawHtml / ParsedComponent blocks emitted by Track 1 widgets into semantic TUI tokens."""
    c_name = type(comp).__name__
    if c_name == "RawHtml":
        raw_val = _raw_attr(comp, "raw_content")
        if raw_val is None:
            raw_val = _raw_attr(comp, "html_content")
        if raw_val is None:
            raw_val = _raw_attr(comp, "html", "")
        if hasattr(comp, "_resolve_value"):
            try:
                raw_val = comp._resolve_value(raw_val, snap)
            except Exception:
                pass
        raw = str(raw_val or "")
    else:
        try:
            raw = comp.render(snap)
        except Exception:
            raw = ""

    # Inline sparkline SVG
    if "pdu-sparkline" in raw:
        m = re.search(r"points=['\"]([^'\"]+)['\"]", raw)
        if m:
            y_vals: List[float] = []
            for pair in m.group(1).strip().split():
                if "," in pair:
                    try:
                        # SVG y=0 is top, invert for visual series
                        y_vals.append(-float(pair.split(",", 1)[1]))
                    except ValueError:
                        pass
            if y_vals:
                return ("sparkline", {"bars": _format_sparkline(y_vals)})
        return ("text", {"text": ""})

    # Badge pill
    if "pdu-badge" in raw:
        return ("badge", {"text": _strip_html(raw).replace("\n", " ")})

    # Track 1 Alerts: success / info / warning / error
    alert_variants = (
        ("bg-emerald-500/10", "success"),
        ("bg-blue-500/10", "info"),
        ("bg-amber-500/10", "warning"),
        ("bg-rose-500/10", "error"),
    )
    for token, kind in alert_variants:
        if token in raw and "rounded-xl" in raw and "pdu-stat-body" not in raw:
            return ("alert", {"variant": kind, "text": _strip_html(raw).replace("\n", " ")})

    # StatCard RawHtml body
    if "pdu-stat-body" in raw:
        parts = [ln for ln in _strip_html(raw).splitlines() if ln]
        title = parts[0] if parts else "Stat"
        val = parts[1] if len(parts) > 1 else ""
        delta = parts[2] if len(parts) > 2 else ""
        return ("stat", {"title": title, "value": val, "delta": delta})

    # Link anchor / link_button / download_button
    href_m = re.search(r"<a\b[^>]*href=['\"]([^'\"]+)['\"][^>]*>(.*?)</a>", raw, flags=re.IGNORECASE | re.DOTALL)
    if href_m and "<nav" not in raw:
        href = _html.unescape(href_m.group(1))
        lbl = _strip_html(href_m.group(2)).replace("\n", " ") or href
        is_data_uri = href.startswith("data:")
        return ("link", {"label": lbl, "href": "(embedded data)" if is_data_uri else href})

    txt = _strip_html(raw)
    return ("text", {"text": txt})


def _extract_chart_series(comp: Any, snap: Dict[str, Any]) -> Tuple[str, List[str], List[Tuple[str, List[float]]]]:
    chart_type = str(_raw_attr(comp, "type", "bar") or "bar").lower()
    raw_data = _resolve_attr(comp, "data", snap, {}) or {}
    if not isinstance(raw_data, dict):
        return (chart_type, [], [])
    labels = [str(x) for x in (raw_data.get("labels") or [])]
    datasets_out: List[Tuple[str, List[float]]] = []
    for ds in raw_data.get("datasets") or []:
        if not isinstance(ds, dict):
            continue
        ds_label = str(ds.get("label") or "Series")
        nums: List[float] = []
        for pt in ds.get("data") or []:
            if isinstance(pt, dict) and "y" in pt:
                pt = pt["y"]
            try:
                nums.append(float(pt))
            except (TypeError, ValueError):
                pass
        if nums:
            datasets_out.append((ds_label, nums))
    return (chart_type, labels, datasets_out)


def _format_chart_lines(comp: Any, snap: Dict[str, Any]) -> Tuple[str, List[str]]:
    chart_type, labels, datasets = _extract_chart_series(comp, snap)
    if not datasets:
        return (f"Chart ({chart_type})", ["[No chart data]"])

    lines: List[str] = []
    for ds_label, vals in datasets:
        if len(datasets) > 1 or (ds_label and ds_label != "Series"):
            lines.append(f"{ds_label}:")
        if chart_type in ("bar", "pie", "doughnut"):
            max_v = max((abs(v) for v in vals), default=1.0) or 1.0
            for idx, val in enumerate(vals[:12]):
                lbl = labels[idx] if idx < len(labels) else str(idx + 1)
                bar_len = int(round((abs(val) / max_v) * 20))
                bar = "█" * max(1, bar_len) if val != 0 else "▏"
                lines.append(f"  {lbl:<12} {bar:<20} {val:g}")
            if len(vals) > 12:
                lines.append(f"  ... ({len(vals) - 12} more)")
        else:
            spark = _format_sparkline(vals)
            lines.append(f"  {spark}  (min={min(vals):g}, max={max(vals):g}, latest={vals[-1]:g})")
    return (f"{chart_type.title()} Chart", lines)


def _get_tab_state(comp: Any, snap: Dict[str, Any]) -> Tuple[int, List[Tuple[str, List[Any]]]]:
    tab_names = list(getattr(comp, "tab_names", []) or [])
    tab_contexts = list(getattr(comp, "tab_contexts", []) or [])
    active_idx = int(_resolve_attr(comp, "active_tab", snap, 0) or 0)
    key = getattr(comp, "key", None)
    if key:
        try:
            from .dx import session_state
            if key in session_state:
                active_idx = int(session_state[key])
        except Exception:
            pass
    if tab_names and tab_contexts:
        pairs = [(str(n), list(getattr(ctx, "children", []))) for n, ctx in zip(tab_names, tab_contexts)]
        return (max(0, min(active_idx, len(pairs) - 1)), pairs)
    # Track 2 Tabs component
    tab_children = list(getattr(comp, "children", []) or [])
    pairs = [(str(getattr(tc, "label", f"Tab {i + 1}")), list(getattr(tc, "children", []))) for i, tc in enumerate(tab_children)]
    active_idx = max(0, min(active_idx, max(0, len(pairs) - 1)))
    return (active_idx, pairs)


def _get_select_state(comp: Any, snap: Dict[str, Any]) -> Tuple[str, str, List[str]]:
    lbl = str(_resolve_attr(comp, "label", snap, "") or "")
    val = _resolve_attr(comp, "_selected_value", snap)
    if val is None:
        val = _resolve_attr(comp, "value", snap, "")
    opts_raw = _raw_attr(comp, "options") or []
    opts = [str(o.get("label", o.get("value", ""))) if isinstance(o, dict) else str(o) for o in opts_raw]
    val_str = ", ".join(str(v) for v in val) if isinstance(val, (list, tuple)) else str(val or (opts[0] if opts else ""))
    return (lbl, val_str, opts)


def render_to_rich(comp: Any, state_snapshot: Optional[Dict[str, Any]] = None) -> Any:
    """Recursively convert a PyDataUI component (Track 1 or Track 2) into a Rich renderable."""
    if not _HAS_RICH:
        return str(render_to_ascii(comp, state_snapshot))

    if comp is None:
        return RichText("")

    snap = state_snapshot or {}

    if not isinstance(comp, Component):
        # Context helpers such as ColumnContext expose `.children`
        if hasattr(comp, "children") and isinstance(getattr(comp, "children"), list):
            rendered = [render_to_rich(c, snap) for c in comp.children]
            return rendered[0] if len(rendered) == 1 else Group(*rendered)
        val = comp.resolve(snap) if hasattr(comp, "resolve") else comp
        return RichText(str(val))

    c_name = type(comp).__name__

    # Track 1 full-page procedural layout
    if c_name == "_ProceduralPageLayout":
        blocks = []
        sb_items = getattr(comp, "sidebar_components", None) or []
        if sb_items:
            sb_rendered = [render_to_rich(c, snap) for c in sb_items]
            blocks.append(Panel(Group(*sb_rendered), title="[bold magenta]☰ Sidebar[/bold magenta]", border_style="bright_black"))
        main_items = getattr(comp, "main_components", None) or []
        for c in main_items:
            blocks.append(render_to_rich(c, snap))
        return blocks[0] if len(blocks) == 1 else Group(*blocks)

    # Sidebar (Track 2)
    if c_name == "Sidebar":
        children = [render_to_rich(c, snap) for c in comp.children]
        return Panel(Group(*children), title="[bold magenta]☰ Sidebar[/bold magenta]", border_style="bright_black")

    # Heading
    if c_name in ("Heading", "ShadCardTitle"):
        level = _raw_attr(comp, "level", 1)
        txt = _extract_label_or_text(comp, snap)
        style = "bold cyan" if level <= 2 else "bold white"
        return RichText(txt, style=style)

    # Text / Paragraph / Label
    if c_name in ("Text", "Paragraph", "Label", "ShadCardDescription"):
        txt = _extract_label_or_text(comp, snap)
        color = "dim white" if c_name in ("ShadCardDescription",) else "white"
        return RichText(txt, style=color)

    # Markdown
    if c_name == "Markdown":
        content = str(_resolve_attr(comp, "content", snap, "") or "")
        return RichMarkdown(content)

    # Code / CodeBlock / CodeEditor
    if c_name in ("Code", "CodeBlock", "CodeEditor"):
        code_str = str(_resolve_attr(comp, "code", snap, "") or _resolve_attr(comp, "content", snap, "") or "")
        if not code_str and comp.children:
            code_str = _extract_label_or_text(comp, snap)
        lang = str(_raw_attr(comp, "language", "python") or "python")
        fname = _raw_attr(comp, "filename")
        syntax = RichSyntax(code_str, lang, theme="monokai", line_numbers=c_name == "CodeEditor")
        return Panel(syntax, title=f"[bold cyan]{fname or lang}[/bold cyan]", border_style="bright_black")

    # JSONViewer
    if c_name == "JSONViewer":
        raw = _raw_attr(comp, "data")
        pretty = _json.dumps(raw, indent=2, default=str)
        return Panel(RichSyntax(pretty, "json", theme="monokai"), title="[bold cyan]JSON[/bold cyan]", border_style="bright_black")

    # Blockquote
    if c_name == "Blockquote":
        txt = _extract_label_or_text(comp, snap)
        return Panel(RichText(txt, style="italic"), border_style="dim white", expand=False)

    # MetricCard / Stat
    if c_name == "MetricCard":
        raw_title = _raw_attr(comp, "title")
        title = _extract_label_or_text(comp, snap) if not raw_title else _strip_html(str(_resolve_attr(comp, "title", snap, "Metric")))
        val = _resolve_attr(comp, "value", snap, "")
        delta = _resolve_attr(comp, "delta", snap)
        delta_str = ""
        if delta:
            d_s = str(delta)
            delta_str = f"\n[red]▼ {d_s}[/red]" if d_s.startswith("-") else f"\n[green]▲ {d_s}[/green]"
        return Panel(f"[bold white]{val}[/bold white]{delta_str}", title=f"[bold cyan]{title}[/bold cyan]", border_style="blue", expand=False)

    if c_name == "Stat":
        lbl = _resolve_attr(comp, "label", snap, "Stat")
        val = _resolve_attr(comp, "value", snap, "")
        help_txt = _resolve_attr(comp, "help_text", snap, "")
        body = f"[bold white]{val}[/bold white]" + (f"\n[dim]{help_txt}[/dim]" if help_txt else "")
        return Panel(body, title=f"[bold cyan]{lbl}[/bold cyan]", border_style="blue", expand=False)

    # Tables (Table, DataTable, DataFrameTable, ShadTable)
    if c_name in ("Table", "DataTable", "DataFrameTable", "ShadTable"):
        raw_data = _resolve_attr(comp, "data", snap)
        if raw_data is None:
            raw_data = _resolve_attr(comp, "df", snap)
        cols = _raw_attr(comp, "columns")
        hdrs = _raw_attr(comp, "headers")
        records, col_keys, headers = sniff_tabular_data(raw_data, cols, hdrs)
        t = RichTable(show_header=True, header_style="bold magenta", border_style="dim white")
        for h in headers:
            t.add_column(str(h))
        for row in records[:25]:
            t.add_row(*[str(row.get(k, "")) for k in col_keys])
        if len(records) > 25:
            t.caption = f"[dim]Showing 25 of {len(records)} entries[/dim]"
        return t

    # Charts & Sparkline
    if c_name in ("Chart", "Sparkline", "BarChart", "LineChart", "PieChart", "DoughnutChart"):
        title, lines = _format_chart_lines(comp, snap)
        return Panel("\n".join(lines), title=f"[bold cyan]📊 {title}[/bold cyan]", border_style="cyan")

    # Buttons & Badges & Links
    if c_name in ("Button", "ShadButton"):
        label = _extract_label_or_text(comp, snap, "Button")
        return RichText(f" [ {label} ] ", style="bold white on blue")

    if c_name == "FileDownload":
        label = _resolve_attr(comp, "label", snap, "Download")
        fname = _raw_attr(comp, "filename", "file")
        return RichText(f" ⬇ [ {label} ({fname}) ] ", style="bold white on green")

    if c_name == "Link":
        label = _extract_label_or_text(comp, snap, "Link")
        href = _raw_attr(comp, "href", "#")
        return RichText(f"🔗 {label} ({href})", style="underline cyan")

    if c_name in ("Badge", "Tag", "ShadBadge"):
        txt = _extract_label_or_text(comp, snap)
        return RichText(f"[{txt}]", style="bold black on green")

    # Progress / Loader / Spinner / Skeleton / Alert
    if c_name in ("Progress", "ShadProgress"):
        val = float(_resolve_attr(comp, "value", snap, 0) or 0)
        max_v = float(_resolve_attr(comp, "max", snap, 100) or 100)
        pct = (val / max_v) * 100.0 if max_v > 0 else 0.0
        return RichText(_format_progress_bar(pct), style="bold green")

    if c_name in ("Loader", "Spinner"):
        txt = _resolve_attr(comp, "text", snap) or _resolve_attr(comp, "label", snap) or "Loading..."
        return RichText(f"⏳ {txt}", style="bold cyan")

    if c_name == "Skeleton":
        lines = int(_raw_attr(comp, "lines", 1) or 1)
        return RichText("\n".join("░░░░░░░░░░░░░░░░" for _ in range(min(lines, 5))), style="dim")

    if c_name in ("Alert", "ShadAlert"):
        variant = str(_raw_attr(comp, "variant", "info") or "info").lower()
        color_map = {"success": "green", "error": "red", "destructive": "red", "warning": "yellow", "info": "cyan"}
        title = _resolve_attr(comp, "title", snap)
        body = _extract_label_or_text(comp, snap)
        return Panel(body, title=f"[bold]{title}[/bold]" if title else None, border_style=color_map.get(variant, "cyan"))

    # Status & Expander & Tabs (Track 1 wrappers + Track 2)
    if c_name == "_StatusWrapper":
        st = str(_raw_attr(comp, "state", "running"))
        lbl = str(_raw_attr(comp, "label", "Status"))
        icon_map = {"running": "⏳", "complete": "✓", "error": "✕"}
        border_map = {"running": "cyan", "complete": "green", "error": "red"}
        children = [render_to_rich(c, snap) for c in (_raw_attr(comp, "children_list") or [])]
        return Panel(Group(*children), title=f"[bold]{icon_map.get(st, '●')} {lbl}[/bold]", border_style=border_map.get(st, "cyan"))

    if c_name == "_ExpanderWrapper":
        lbl = str(_raw_attr(comp, "label", "Details"))
        expanded = bool(_raw_attr(comp, "expanded", False))
        marker = "▼" if expanded else "▶"
        children = [render_to_rich(c, snap) for c in (_raw_attr(comp, "children_list") or [])]
        return Panel(Group(*children), title=f"[bold]{marker} {lbl}[/bold]", border_style="bright_black")

    if c_name in ("_TabsWrapper", "Tabs", "ShadTabs"):
        active_idx, pairs = _get_tab_state(comp, snap)
        if not pairs:
            return RichText("")
        tab_bar = "  |  ".join(
            f"[bold reverse cyan] {name} [/bold reverse cyan]" if i == active_idx else f"[dim]{name}[/dim]"
            for i, (name, _) in enumerate(pairs)
        )
        _, active_children = pairs[active_idx]
        rendered_panel = [render_to_rich(c, snap) for c in active_children]
        return Panel(Group(RichText.from_markup(tab_bar), Rule(style="dim"), *rendered_panel), border_style="cyan")

    # Inputs & Interactive Form Fields
    if c_name in ("Input", "DatePicker", "ShadInput"):
        label = _resolve_attr(comp, "label", snap, "") or ""
        val = _resolve_attr(comp, "value", snap, "")
        inp_type = str(_resolve_attr(comp, "type", snap, "text") or "text")
        ph = _resolve_attr(comp, "placeholder", snap, "") or ""
        if inp_type == "password" and val:
            display_val = "•" * min(len(str(val)), 12)
        else:
            display_val = str(val) if val not in (None, "") else f"[dim]{ph or 'Enter text...'}[/dim]"
        lbl_prefix = f"[bold cyan]{label}: [/bold cyan]" if label else ""
        return Panel(f"{lbl_prefix}[bold yellow]{display_val}[/bold yellow]", border_style="cyan", expand=False)

    if c_name in ("TextArea", "ShadTextarea"):
        label = _resolve_attr(comp, "label", snap, "") or ""
        val = _resolve_attr(comp, "value", snap, "")
        ph = _resolve_attr(comp, "placeholder", snap, "") or ""
        display_val = str(val) if val not in (None, "") else f"[dim]{ph or 'Enter multiline text...'}[/dim]"
        return Panel(f"[bold yellow]{display_val}[/bold yellow]", title=f"[bold cyan]{label or 'Text Area'}[/bold cyan]", border_style="cyan", expand=False)

    if c_name in ("Select", "ShadSelect"):
        lbl, val_str, opts = _get_select_state(comp, snap)
        opts_preview = ", ".join(opts[:5]) + ("..." if len(opts) > 5 else "")
        title_str = f"[bold cyan]{lbl or 'Select'}[/bold cyan]"
        return Panel(f"[bold yellow]▼ {val_str}[/bold yellow]  [dim]({opts_preview})[/dim]", title=title_str, border_style="cyan", expand=False)

    if c_name in ("Checkbox", "Radio"):
        lbl = _resolve_attr(comp, "label", snap, "") or ""
        chk = bool(_resolve_attr(comp, "checked", snap, False))
        mark = ("[bold green]●[/bold green]" if chk else "[dim]○[/dim]") if c_name == "Radio" else ("[bold green]☑[/bold green]" if chk else "[dim]☐[/dim]")
        return RichText.from_markup(f"{mark} {lbl}")

    if c_name in ("Switch", "ShadSwitch"):
        lbl = _resolve_attr(comp, "label", snap, "") or ""
        chk = bool(_resolve_attr(comp, "checked", snap, False))
        pill = "[bold green]● ON[/bold green]" if chk else "[dim]○ OFF[/dim]"
        return RichText.from_markup(f"{pill}  {lbl}")

    if c_name in ("Slider", "ShadSlider"):
        name = _resolve_attr(comp, "label", snap) or _resolve_attr(comp, "name", snap) or "Slider"
        val = float(_resolve_attr(comp, "value", snap, 0) or 0)
        min_v = float(_raw_attr(comp, "min", 0) or 0)
        max_v = float(_raw_attr(comp, "max", 100) or 100)
        pct = ((val - min_v) / (max_v - min_v)) * 100.0 if max_v != min_v else 0.0
        return Panel(f"[bold green]{val:g}[/bold green]  {_format_progress_bar(pct, 16)} [dim]({min_v:g}..{max_v:g})[/dim]", title=f"[bold cyan]{name}[/bold cyan]", border_style="yellow", expand=False)

    if c_name == "FileUpload":
        lbl = _resolve_attr(comp, "label", snap, "Upload File")
        return Panel(f"[bold cyan]📎 {lbl}[/bold cyan]", border_style="bright_black", expand=False)

    if c_name == "Breadcrumb":
        items = _resolve_attr(comp, "items", snap, []) or []
        parts = [str(it.get("label", it.get("title", ""))) if isinstance(it, dict) else (str(it[0]) if isinstance(it, (list, tuple)) else str(it)) for it in items]
        return RichText(" / ".join(parts), style="dim cyan")

    # Track 2 Chat & Track 1 Chat Bubbles
    if c_name == "Chat":
        raw_msgs = _raw_attr(comp, "messages", [])
        msgs = comp._resolve_value(raw_msgs, snap) if hasattr(comp, "_resolve_value") else raw_msgs
        title = _raw_attr(comp, "chat_title", "AI Assistant")
        lines = []
        for m in msgs:
            role = m.get("role", "user")
            content = m.get("content", "")
            prefix = "[bold green]You:[/bold green]" if role == "user" else f"[bold cyan]{title}:[/bold cyan]"
            lines.append(f"{prefix} {content}")
        if not lines:
            lines.append("[dim]No messages yet. Start conversation below![/dim]")
        return Panel("\n\n".join(lines), title=f"[bold green]● {title}[/bold green]", border_style="cyan")

    if c_name == "_ChatMessageWrapper":
        role = _raw_attr(comp, "name", "assistant")
        is_user = role == "user"
        children = [render_to_rich(c, snap) for c in (_raw_attr(comp, "children_list") or [])]
        return Panel(
            Group(*children),
            title="[bold green]👤 User[/bold green]" if is_user else "[bold cyan]🤖 Assistant[/bold cyan]",
            border_style="green" if is_user else "cyan",
        )

    if c_name == "_DynamicChatHistory":
        from .dx import session_state
        history = session_state.get(_raw_attr(comp, "chat_key", "_dx_chat_history"), [])
        if not history:
            return RichText("")
        lines = [
            f"{'[bold green]You:[/bold green]' if str(m.get('role', '')).lower() == 'user' else '[bold cyan]Assistant:[/bold cyan]'} {m.get('content', '')}"
            for m in history if isinstance(m, dict)
        ]
        return Panel("\n".join(lines), title="[bold cyan]Conversation[/bold cyan]", border_style="cyan")

    # RawHtml / ParsedComponent (from Track 1 banners, sparklines, badges, link buttons, from_jsx)
    if c_name in ("RawHtml", "ParsedComponent"):
        kind, payload = _parse_raw_html(comp, snap)
        if kind == "sparkline":
            return RichText(f"📈 {payload['bars']}", style="bold green")
        if kind == "badge":
            return RichText(f"[{payload['text']}]", style="bold black on green")
        if kind == "alert":
            v = payload["variant"]
            cmap = {"success": "green", "info": "cyan", "warning": "yellow", "error": "red"}
            return Panel(payload["text"], border_style=cmap.get(v, "cyan"))
        if kind == "stat":
            delta = payload.get("delta", "")
            body = f"[bold white]{payload['value']}[/bold white]" + (f"  ({delta})" if delta else "")
            return Panel(body, title=f"[bold cyan]{payload['title']}[/bold cyan]", border_style="blue", expand=False)
        if kind == "link":
            return RichText(f"🔗 [ {payload['label']} ] -> {payload['href']}", style="underline cyan")
        return RichText(payload.get("text", ""))

    # Dividers & Spacers
    if c_name in ("Divider", "ShadSeparator"):
        lbl = _raw_attr(comp, "label")
        return Rule(title=str(lbl) if lbl else "", style="dim white")

    if c_name == "Spacer":
        return RichText("")

    # Card / ShadCard
    if c_name in ("Card", "ShadCard"):
        title = _raw_attr(comp, "title")
        rendered_children = [render_to_rich(c, snap) for c in comp.children]
        return Panel(Group(*rendered_children), title=f"[bold]{title}[/bold]" if title else None, border_style="cyan")

    # Row / HStack / Grid / Horizontal Flex
    if c_name in ("Row", "HStack", "Grid") or (c_name == "Flex" and _raw_attr(comp, "direction", "row") == "row"):
        rendered_children = [render_to_rich(c, snap) for c in comp.children]
        return Columns(rendered_children, equal=False, expand=False)

    # Generic container / Col / VStack / Container / Box
    rendered_children = [render_to_rich(c, snap) for c in comp.children]
    if len(rendered_children) == 1:
        return rendered_children[0]
    return Group(*rendered_children)


def render_to_ascii(comp: Any, state_snapshot: Optional[Dict[str, Any]] = None, indent: int = 0) -> str:
    """Fallback plain text/ASCII renderer for headless terminals without rich."""
    snap = state_snapshot or {}
    sp = "  " * indent

    if comp is None:
        return ""

    if not isinstance(comp, Component):
        if hasattr(comp, "children") and isinstance(getattr(comp, "children"), list):
            return "\n".join(render_to_ascii(c, snap, indent) for c in comp.children)
        val = comp.resolve(snap) if hasattr(comp, "resolve") else comp
        return f"{sp}{val}"

    c_name = type(comp).__name__

    if c_name == "_ProceduralPageLayout":
        sections: List[str] = []
        sb_items = getattr(comp, "sidebar_components", None) or []
        if sb_items:
            sections.append(f"{sp}[--- Sidebar ---]")
            sections.extend(render_to_ascii(c, snap, indent + 1) for c in sb_items)
            sections.append(f"{sp}[---------------]")
        for c in getattr(comp, "main_components", None) or []:
            sections.append(render_to_ascii(c, snap, indent))
        return "\n".join(s for s in sections if s)

    if c_name in ("Heading", "ShadCardTitle"):
        return f"\n{sp}=== {_extract_label_or_text(comp, snap)} ===\n"

    if c_name in ("Text", "Paragraph", "Label", "ShadCardDescription", "Markdown", "Blockquote"):
        return f"{sp}{_extract_label_or_text(comp, snap)}"

    if c_name in ("Code", "CodeBlock", "CodeEditor"):
        code_str = str(_resolve_attr(comp, "code", snap, "") or _resolve_attr(comp, "content", snap, "") or "")
        lang = str(_raw_attr(comp, "language", "python") or "python")
        return f"{sp}```{lang}\n{code_str}\n{sp}```"

    if c_name == "JSONViewer":
        return f"{sp}{_json.dumps(_raw_attr(comp, 'data'), indent=2, default=str)}"

    if c_name == "MetricCard":
        raw_title = _raw_attr(comp, "title")
        title = _extract_label_or_text(comp, snap) if not raw_title else _strip_html(str(_resolve_attr(comp, "title", snap, "Metric")))
        val = _resolve_attr(comp, "value", snap, "")
        delta_val = _resolve_attr(comp, "delta", snap)
        delta = f" ({delta_val})" if delta_val else ""
        return f"{sp}[ {title}: {val}{delta} ]"

    if c_name == "Stat":
        lbl = _resolve_attr(comp, "label", snap, "Stat")
        val = _resolve_attr(comp, "value", snap, "")
        return f"{sp}[ {lbl}: {val} ]"

    if c_name in ("Table", "DataTable", "DataFrameTable", "ShadTable"):
        raw_data = _resolve_attr(comp, "data", snap)
        if raw_data is None:
            raw_data = _resolve_attr(comp, "df", snap)
        records, cols, headers = sniff_tabular_data(raw_data, _raw_attr(comp, "columns"), _raw_attr(comp, "headers"))
        if not records:
            return f"{sp}[Empty Table]"
        hdr_line = " | ".join(headers)
        lines = [f"{sp}{hdr_line}", f"{sp}{'-' * len(hdr_line)}"]
        for row in records[:15]:
            lines.append(f"{sp}{' | '.join(str(row.get(k, '')) for k in cols)}")
        return "\n".join(lines)

    if c_name in ("Chart", "Sparkline", "BarChart", "LineChart", "PieChart", "DoughnutChart"):
        title, lines = _format_chart_lines(comp, snap)
        return f"{sp}[{title}]\n" + "\n".join(f"{sp}{ln}" for ln in lines)

    if c_name in ("Button", "ShadButton"):
        return f"{sp}[ {_extract_label_or_text(comp, snap, 'Button')} ]"

    if c_name == "FileDownload":
        return f"{sp}[Download: {_resolve_attr(comp, 'label', snap, 'Download')} ({_raw_attr(comp, 'filename', 'file')})]"

    if c_name in ("Badge", "Tag", "ShadBadge"):
        return f"{sp}[{_extract_label_or_text(comp, snap)}]"

    if c_name in ("Progress", "ShadProgress"):
        val = float(_resolve_attr(comp, "value", snap, 0) or 0)
        max_v = float(_resolve_attr(comp, "max", snap, 100) or 100)
        pct = (val / max_v) * 100.0 if max_v > 0 else 0.0
        return f"{sp}{_format_progress_bar(pct)}"

    if c_name in ("Alert", "ShadAlert"):
        return f"{sp}[{str(_raw_attr(comp, 'variant', 'info')).upper()}] {_extract_label_or_text(comp, snap)}"

    if c_name in ("Input", "DatePicker", "ShadInput"):
        label = _resolve_attr(comp, "label", snap, "") or "Input"
        val = _resolve_attr(comp, "value", snap, "")
        return f"{sp}[Input {label}: '{val}']"

    if c_name in ("TextArea", "ShadTextarea"):
        label = _resolve_attr(comp, "label", snap, "") or "Text Area"
        val = _resolve_attr(comp, "value", snap, "")
        return f"{sp}[TextArea {label}: '{val}']"

    if c_name in ("Select", "ShadSelect"):
        lbl, val_str, _ = _get_select_state(comp, snap)
        return f"{sp}[Select {lbl or 'Option'}: {val_str}]"

    if c_name in ("Checkbox", "Radio", "Switch", "ShadSwitch"):
        lbl = _resolve_attr(comp, "label", snap, "") or ""
        chk = bool(_resolve_attr(comp, "checked", snap, False))
        return f"{sp}[{'x' if chk else ' '}] {lbl}"

    if c_name in ("Slider", "ShadSlider"):
        name = _resolve_attr(comp, "label", snap) or _resolve_attr(comp, "name", snap) or "Slider"
        val = _resolve_attr(comp, "value", snap, 0)
        return f"{sp}[Slider {name}: {val}]"

    if c_name in ("_ExpanderWrapper", "_StatusWrapper"):
        lbl = str(getattr(comp, "label", "Details"))
        inner = "\n".join(render_to_ascii(c, snap, indent + 1) for c in getattr(comp, "children_list", []))
        return f"{sp}▼ {lbl}\n{inner}"

    if c_name in ("_TabsWrapper", "Tabs", "ShadTabs"):
        active_idx, pairs = _get_tab_state(comp, snap)
        if not pairs:
            return ""
        header = " | ".join(f"[{n}]" if i == active_idx else n for i, (n, _) in enumerate(pairs))
        inner = "\n".join(render_to_ascii(c, snap, indent + 1) for c in pairs[active_idx][1])
        return f"{sp}{header}\n{inner}"

    if c_name == "Chat":
        raw_msgs = getattr(comp, "messages", [])
        msgs = comp._resolve_value(raw_msgs, snap) if hasattr(comp, "_resolve_value") else raw_msgs
        title = getattr(comp, "chat_title", "AI Assistant")
        lines = [f"\n{sp}=== {title} ==="]
        for m in msgs:
            lines.append(f"{sp}{m.get('role', 'user').title()}: {m.get('content', '')}")
        return "\n".join(lines)

    if c_name == "_ChatMessageWrapper":
        role = str(getattr(comp, "name", "assistant")).title()
        inner = "\n".join(render_to_ascii(c, snap, indent + 1) for c in getattr(comp, "children_list", []))
        return f"{sp}{role}:\n{inner}"

    if c_name == "_DynamicChatHistory":
        from .dx import session_state
        history = session_state.get(getattr(comp, "chat_key", "_dx_chat_history"), [])
        return "\n".join(f"{sp}{str(m.get('role', '')).title()}: {m.get('content', '')}" for m in history if isinstance(m, dict))

    if c_name in ("RawHtml", "ParsedComponent"):
        kind, payload = _parse_raw_html(comp, snap)
        if kind == "sparkline":
            return f"{sp}[Sparkline: {payload['bars']}]"
        if kind == "badge":
            return f"{sp}[{payload['text']}]"
        if kind == "stat":
            return f"{sp}[ {payload['title']}: {payload['value']} ({payload.get('delta', '')}) ]"
        if kind == "link":
            return f"{sp}[{payload['label']}] ({payload['href']})"
        return f"{sp}{payload.get('text', '')}" if payload.get("text") else ""

    if c_name in ("Divider", "ShadSeparator"):
        return f"{sp}{'-' * 40}"

    child_lines = [render_to_ascii(c, snap, indent=indent + 1) for c in comp.children]
    return "\n".join(ln for ln in child_lines if ln)


def _friendly_action_name(hname: str) -> str:
    """Turn internal ActionState callback id like 'act_0_increment' into 'increment'."""
    m = re.match(r"^act_\d+_(.+)$", hname)
    return m.group(1) if m else hname


def _walk_component_events(node: Any, actions: Dict[str, Any]) -> None:
    """Discover inline callable callbacks attached to Track 1 buttons/inputs inside a tree."""
    if node is None:
        return
    ev_props = getattr(node, "_event_props", None)
    if isinstance(ev_props, dict):
        for _, handler in ev_props.items():
            if callable(handler) and not hasattr(handler, "state_cls_name"):
                fn_name = getattr(handler, "__name__", "")
                if not fn_name or fn_name == "<lambda>":
                    lbl = _extract_label_or_text(node, {}, "").strip().lower()
                    fn_name = re.sub(r"[^a-z0-9_]+", "_", lbl).strip("_") or "action"
                actions.setdefault(fn_name, ("Procedural", None, handler))
    for attr in ("children", "sidebar_components", "main_components", "children_list", "tab_contexts"):
        sub = _raw_attr(node, attr)
        if isinstance(sub, (list, tuple)):
            for child in sub:
                _walk_component_events(child, actions)


def _collect_actions(root: Any = None) -> Dict[str, Any]:
    """Collect all callable event handler actions across Track 1 components & Track 2 states."""
    from .state import StateMeta
    actions = {}
    for sname, scls in StateMeta._registry.items():
        handlers = scls.get_event_handlers() if hasattr(scls, "get_event_handlers") else {}
        for hname, hfn in handlers.items():
            if hname != "reset":
                actions[hname] = (sname, scls, hfn)
    if root is not None:
        _walk_component_events(root, actions)
    return actions


def _find_chat_component(comp: Any) -> Optional[Any]:
    """Recursively search for a Chat component in the component tree."""
    if comp is None:
        return None
    if type(comp).__name__ == "Chat":
        return comp
    for attr in ("children", "main_components", "children_list"):
        children = _raw_attr(comp, attr)
        if children and isinstance(children, (list, tuple)):
            for child in children:
                found = _find_chat_component(child)
                if found:
                    return found
    return None


def _dispatch_action(act_fn: Any, scls: Any = None, **kwargs) -> Any:
    """Safely invoke an action (sync or async) passing arguments matched by signature."""
    import inspect
    import asyncio
    from .session import Session
    from .state import _current_session

    if act_fn is None:
        return None

    token_sess = None
    if _current_session.get() is None:
        token_sess = _current_session.set(Session(session_id="tui_action_session"))

    try:
        sig = None
        try:
            sig = inspect.signature(act_fn)
        except (ValueError, TypeError):
            pass

        call_args = []
        call_kwargs = {}

        if scls is not None and sig and len(sig.parameters) > 0:
            first_param = list(sig.parameters.values())[0]
            if first_param.name in ("self", "cls", "state", "self_inst"):
                call_args.append(scls)

        if sig:
            has_var_kw = any(p.kind == inspect.Parameter.VAR_KEYWORD for p in sig.parameters.values())
            if has_var_kw:
                call_kwargs.update(kwargs)
            else:
                for p_name in sig.parameters:
                    if p_name in ("self", "cls", "state", "self_inst"):
                        continue
                    if p_name in kwargs:
                        call_kwargs[p_name] = kwargs[p_name]
                    elif p_name in ("message", "user_input", "prompt", "text", "query", "content"):
                        for text_key in ("message", "user_input", "prompt", "text", "query", "content"):
                            if text_key in kwargs:
                                call_kwargs[p_name] = kwargs[text_key]
                                break
        else:
            call_kwargs.update(kwargs)

        try:
            res = act_fn(*call_args, **call_kwargs)
        except TypeError:
            try:
                res = act_fn(**call_kwargs)
            except TypeError:
                first_val = next(iter(kwargs.values())) if kwargs else None
                res = act_fn(first_val) if first_val is not None else act_fn()

        if inspect.isawaitable(res) or inspect.iscoroutine(res):
            try:
                loop = asyncio.get_event_loop()
                if loop.is_running():
                    return asyncio.run_coroutine_threadsafe(res, loop).result(timeout=120)
                return loop.run_until_complete(res)
            except RuntimeError:
                return asyncio.run(res)
        return res
    finally:
        if token_sess is not None:
            _current_session.reset(token_sess)


def _resolve_chat_action(chat_comp: Any, actions_map: Dict[str, Any]) -> Tuple[Optional[Any], Optional[Any]]:
    """Determine the action function and state class associated with a Chat component."""
    from .state import EventHandler, StateMeta

    on_send = getattr(chat_comp, "_event_props", {}).get("on_send") if hasattr(chat_comp, "_event_props") else None
    if on_send is None and hasattr(chat_comp, "props"):
        on_send = chat_comp.props.get("on_send")

    if isinstance(on_send, EventHandler):
        scls_name = getattr(on_send, "state_cls_name", None)
        method_name = getattr(on_send, "method_name", None)
        if scls_name and scls_name in StateMeta._registry:
            scls = StateMeta._registry[scls_name]
            handlers = scls.get_event_handlers() if hasattr(scls, "get_event_handlers") else {}
            if method_name in handlers:
                return handlers[method_name], scls
            if hasattr(scls, method_name):
                return getattr(scls, method_name), scls
    elif callable(on_send):
        return on_send, None

    for cand in ("handle_message", "send_message", "on_send", "chat", "message", "reply", "process_input", "submit_prompt", "_chat_callback"):
        for act_key, (sname, scls, act_fn) in actions_map.items():
            if act_key == cand or _friendly_action_name(act_key) == cand:
                return act_fn, scls

    if actions_map:
        first_act = list(actions_map.keys())[0]
        return actions_map[first_act][2], actions_map[first_act][1]

    return None, None


def _run_chat_tui(app: Any, handler: Any, current_page: str, initial_chat_comp: Any, console: Any) -> None:
    """Run an intuitive, streamlined conversational Terminal UI for Chat applications."""
    ver = _get_version()
    title = getattr(app, "title", "PyDataUI Chatbot")
    chat_title = getattr(initial_chat_comp, "chat_title", title)
    suggestions = getattr(initial_chat_comp, "suggestions", []) or []

    if _HAS_RICH and console:
        console.clear()
        header = (
            f"[bold green]● {chat_title}[/bold green] • [dim]PyDataUI v{ver} Chat Mode[/dim]\n"
            f"[dim]Type your message and press Enter to chat. Type [bold yellow]q[/bold yellow] or [bold yellow]exit[/bold yellow] to quit. Type [bold yellow]/clear[/bold yellow] to reset.[/dim]"
        )
        console.print(Panel(header, border_style="cyan", expand=False))
        if suggestions:
            badges = [f"[bold yellow][{i+1}][/bold yellow] {s}" for i, s in enumerate(suggestions)]
            console.print(Panel("  |  ".join(badges), title="[bold cyan]💡 Quick Suggestions[/bold cyan]", border_style="dim blue", expand=False))
        console.print()
    else:
        print(f"\n=== {chat_title} • PyDataUI v{ver} Chat Mode ===")
        print("Type your message and press Enter. Type 'q' to quit. Type '/clear' to reset.\n")
        if suggestions:
            print("Quick Suggestions: " + " | ".join(f"[{i+1}] {s}" for i, s in enumerate(suggestions)) + "\n")

    raw_msgs = getattr(initial_chat_comp, "messages", [])
    msgs = initial_chat_comp._resolve_value(raw_msgs, {}) if hasattr(initial_chat_comp, "_resolve_value") else raw_msgs
    printed_count = 0
    if msgs:
        for m in msgs:
            role = m.get("role", "user")
            content = m.get("content", "")
            if role == "user":
                console.print(f"[bold green]You:[/bold green] {content}") if (_HAS_RICH and console) else print(f"You: {content}")
            else:
                console.print(f"[bold cyan]{chat_title}:[/bold cyan] {content}\n") if (_HAS_RICH and console) else print(f"{chat_title}: {content}\n")
        printed_count = len(msgs)

    while True:
        try:
            if _HAS_RICH and console:
                user_input = Prompt.ask("[bold green]You[/bold green]", console=console).strip()
            else:
                user_input = input("You > ").strip()
        except (KeyboardInterrupt, EOFError):
            console.print("\n[yellow]Exited PyDataUI chat session.[/yellow]") if console else print("\nExited PyDataUI chat session.")
            break

        if not user_input:
            continue

        if user_input.lower() in ("q", "quit", "exit", ":q", "/quit"):
            console.print("[yellow]Exited PyDataUI chat session.[/yellow]") if console else print("Exited PyDataUI chat session.")
            break

        if user_input.isdigit() and suggestions:
            s_idx = int(user_input) - 1
            if 0 <= s_idx < len(suggestions):
                user_input = suggestions[s_idx]
                if console:
                    console.print(f"[dim]Selected: {user_input}[/dim]")

        if user_input.lower() in ("/clear", "clear"):
            root = handler()
            chat_comp = _find_chat_component(root) or initial_chat_comp
            clear_fn = getattr(chat_comp, "_event_props", {}).get("on_clear")
            if clear_fn:
                try:
                    _dispatch_action(clear_fn)
                except Exception:
                    pass
            if _HAS_RICH and console:
                console.clear()
                console.print(Panel(header, border_style="cyan", expand=False))
            else:
                print("\n=== Chat Cleared ===")
            printed_count = 0
            continue

        actions_map = _collect_actions()
        root = handler()
        chat_comp = _find_chat_component(root) or initial_chat_comp
        act_fn, scls = _resolve_chat_action(chat_comp, actions_map)

        if not act_fn:
            console.print("[bold red]No chat action handler found.[/bold red]\n") if console else print("No chat action handler found.\n")
            continue

        try:
            if _HAS_RICH and console:
                with console.status(f"[bold cyan]{chat_title} is thinking...[/bold cyan]", spinner="dots"):
                    _dispatch_action(act_fn, scls, message=user_input, user_input=user_input, text=user_input, prompt=user_input)
            else:
                print(f"{chat_title} is thinking...")
                _dispatch_action(act_fn, scls, message=user_input, user_input=user_input, text=user_input, prompt=user_input)
        except Exception as e:
            console.print(f"[bold red]Chat error: {e}[/bold red]\n") if console else print(f"Chat error: {e}\n")
            continue

        root = handler()
        chat_comp = _find_chat_component(root) or initial_chat_comp
        raw_msgs = getattr(chat_comp, "messages", [])
        current_msgs = chat_comp._resolve_value(raw_msgs, {}) if hasattr(chat_comp, "_resolve_value") else raw_msgs

        if current_msgs and len(current_msgs) > printed_count:
            for m in current_msgs[printed_count:]:
                if m.get("role", "user") != "user":
                    content = m.get("content", "")
                    console.print(f"[bold cyan]{chat_title}:[/bold cyan] {content}\n") if (_HAS_RICH and console) else print(f"{chat_title}: {content}\n")
            printed_count = len(current_msgs)
        elif current_msgs:
            printed_count = len(current_msgs)


def _match_action(cmd_lower: str, actions_map: Dict[str, Any]) -> Optional[str]:
    """Match either exact action key or friendly ActionState callback name."""
    for act_name in actions_map:
        if cmd_lower == act_name.lower() or cmd_lower == _friendly_action_name(act_name).lower():
            return act_name
    return None


def _run_tui_impl(
    app: Any,
    file_path: Optional[str] = None,
    refresh_interval: float = 1.0,
    page_path: str = "/",
    once: bool = False,
    interactive: Optional[bool] = None,
) -> None:
    ver = _get_version()
    routes = getattr(app, "routes", {})
    current_page = page_path if page_path in routes else (list(routes.keys())[0] if routes else "/")
    handler = routes.get(current_page)

    if not handler and routes:
        current_page = list(routes.keys())[0]
        handler = routes[current_page]

    if not handler:
        print("Error: No registered pages found in PyDataUI application.")
        return

    console = Console() if _HAS_RICH else None

    if once:
        root = handler()
        if _HAS_RICH and console:
            rendered = render_to_rich(root)
            title = getattr(app, "title", "PyDataUI Terminal Dashboard")
            console.print(Panel(
                rendered,
                title=f"[bold green]PyDataUI v{ver} • {title}[/bold green]",
                subtitle="[dim]PyDataUI Single-Shot Output[/dim]",
                border_style="green",
            ))
        else:
            print(render_to_ascii(root))
        return

    if interactive is None:
        interactive = sys.stdin.isatty()

    if not interactive:
        def get_dashboard_view():
            root = handler()
            if _HAS_RICH:
                rendered = render_to_rich(root)
                title = getattr(app, "title", "PyDataUI Terminal Dashboard")
                return Panel(
                    rendered,
                    title=f"[bold green]PyDataUI v{ver} • {title}[/bold green]",
                    subtitle="[dim]Press Ctrl+C to exit[/dim]",
                    border_style="green",
                )
            txt = render_to_ascii(root)
            return f"\n=== PyDataUI Terminal Dashboard ({current_page}) ===\n\n{txt}\n\n[Press Ctrl+C to exit]\n"

        if console:
            try:
                with Live(get_dashboard_view(), console=console, refresh_per_second=int(1.0 / max(0.2, refresh_interval))) as live:
                    while True:
                        time.sleep(refresh_interval)
                        live.update(get_dashboard_view())
            except KeyboardInterrupt:
                console.print("\n[yellow]PyDataUI TUI session closed.[/yellow]")
        else:
            try:
                while True:
                    sys.stdout.write("\033[2J\033[H")
                    sys.stdout.flush()
                    print(get_dashboard_view())
                    time.sleep(refresh_interval)
            except KeyboardInterrupt:
                print("\nPyDataUI TUI session closed.")
        return

    root = handler()
    chat_comp = _find_chat_component(root)
    if chat_comp is not None:
        _run_chat_tui(app, handler, current_page, chat_comp, console)
        return

    page_list = getattr(app, "discovered_pages", [])
    if not page_list:
        page_list = [{"path": p, "title": p.replace("/", "").title() or "Home"} for p in routes.keys()]

    while True:
        handler = routes.get(current_page)
        if not handler:
            current_page = list(routes.keys())[0]
            handler = routes[current_page]

        root = handler()
        actions_map = _collect_actions(root)
        title = getattr(app, "title", "PyDataUI Terminal Dashboard")

        if _HAS_RICH and console:
            console.clear()
            rendered = render_to_rich(root)
            console.print(Panel(
                rendered,
                title=f"[bold green]PyDataUI v{ver} • {title} • Active: {current_page}[/bold green]",
                subtitle="[dim]PyDataUI Interactive Terminal Dashboard[/dim]",
                border_style="green",
            ))

            nav_badges = [f"[bold white][{i+1}][/bold white] {p['title']}" for i, p in enumerate(page_list[:6])]
            act_names = list({_friendly_action_name(act): None for act in actions_map}.keys())[:8]
            act_badges = [f"[bold yellow]{act}[/bold yellow]" for act in act_names]

            dock_lines = [
                f"[cyan]Pages:[/cyan] {' | '.join(nav_badges)}",
                f"[green]Actions:[/green] {', '.join(act_badges) if act_badges else 'None'}",
                f"[dim]Commands: [1-{len(page_list)}] Page | <action> Execute | input <text> | set <k>=<v> | r (refresh) | q (exit)[/dim]",
            ]
            console.print(Panel("\n".join(dock_lines), title="[bold yellow]Interactive TUI Command Dock[/bold yellow]", border_style="yellow"))

            try:
                cmd = Prompt.ask("[bold cyan]PyDataUI >[/bold cyan]", default="r", console=console).strip()
            except (KeyboardInterrupt, EOFError):
                console.print("\n[yellow]PyDataUI interactive TUI closed.[/yellow]")
                break
        else:
            sys.stdout.write("\033[2J\033[H")
            sys.stdout.flush()
            txt = render_to_ascii(root)
            print(f"\n=== PyDataUI Interactive Dashboard ({current_page}) ===\n\n{txt}\n")
            print("--- Interactive TUI Command Dock ---")
            print("Commands: [1-N] Page | <action> Execute | input <text> | set <k>=<v> | r (refresh) | q (exit)")
            try:
                cmd = input("PyDataUI > ").strip()
            except (KeyboardInterrupt, EOFError):
                print("\nPyDataUI interactive TUI closed.")
                break

        if not cmd or cmd.lower() in ("r", "refresh"):
            continue

        if cmd.lower() in ("q", "quit", "exit"):
            console.print("[yellow]Exited PyDataUI TUI session.[/yellow]") if console else print("Exited PyDataUI TUI session.")
            break

        if cmd.isdigit():
            idx = int(cmd) - 1
            if 0 <= idx < len(page_list):
                current_page = page_list[idx]["path"]
                continue

        cmd_lower = cmd.lower()
        matched_page = None
        for p in page_list:
            if cmd_lower in (p["path"].lower(), p["title"].lower(), p["path"].lstrip("/").lower()):
                matched_page = p["path"]
                break
        if matched_page:
            current_page = matched_page
            continue

        if cmd_lower.startswith(("input ", "prompt ", "ask ", "query ")):
            parts = cmd.split(None, 1)
            user_val = parts[1].strip() if len(parts) > 1 else ""
            dispatched = False
            for act_candidate in ("submit_prompt", "process_input", "on_submit", "handle_message", "send_message", "chat", "_chat_callback"):
                match_k = _match_action(act_candidate, actions_map)
                if match_k:
                    sname, scls, act_fn = actions_map[match_k]
                    _dispatch_action(act_fn, scls, message=user_val, user_input=user_val, text=user_val, prompt=user_val)
                    dispatched = True
                    break
            if not dispatched and actions_map:
                first_act = list(actions_map.keys())[0]
                _dispatch_action(actions_map[first_act][2], actions_map[first_act][1], message=user_val, user_input=user_val, text=user_val, prompt=user_val)
            continue

        if cmd_lower.startswith("set "):
            expr = cmd[4:].strip()
            if "=" in expr:
                k, v = expr.split("=", 1)
                k, v = k.strip(), v.strip()
                if v.isdigit():
                    v = int(v)
                elif v.replace(".", "", 1).isdigit():
                    v = float(v)
                elif v.lower() in ("true", "false"):
                    v = v.lower() == "true"
                from .state import StateMeta
                for _, scls in StateMeta._registry.items():
                    if k in scls.get_state_vars():
                        setattr(scls, k, v)
                        if hasattr(scls, "_class_store"):
                            scls._class_store[k] = v
                try:
                    from .dx import session_state
                    session_state[k] = v
                except Exception:
                    pass
            continue

        matched_act = _match_action(cmd_lower, actions_map)
        if matched_act:
            sname, scls, act_fn = actions_map[matched_act]
            try:
                _dispatch_action(act_fn, scls)
            except Exception:
                pass
            continue

        dispatched = False
        for cand in ("chat", "send", "send_message", "handle_message", "message", "reply", "submit_prompt", "process_input", "on_submit", "_chat_callback"):
            match_k = _match_action(cand, actions_map)
            if match_k:
                sname, scls, act_fn = actions_map[match_k]
                try:
                    _dispatch_action(act_fn, scls, message=cmd, user_input=cmd, text=cmd, prompt=cmd)
                    dispatched = True
                    break
                except Exception:
                    pass
        if not dispatched and len(actions_map) == 1:
            only_act = list(actions_map.keys())[0]
            sname, scls, act_fn = actions_map[only_act]
            try:
                _dispatch_action(act_fn, scls, message=cmd, user_input=cmd, text=cmd, prompt=cmd)
            except Exception:
                pass


def run_tui(
    app: Optional[Any] = None,
    file_path: Optional[str] = None,
    refresh_interval: float = 1.0,
    page_path: str = "/",
    once: bool = False,
    interactive: Optional[bool] = None,
) -> None:
    """Launch the application dashboard (Track 1 procedural or Track 2 declarative) in Terminal UI mode."""
    if app is None:
        from .dx import get_app
        app = get_app()

    from .session import Session
    from .state import _current_session
    tui_sess = Session(session_id="tui_session")
    token = None
    if _current_session.get() is None:
        token = _current_session.set(tui_sess)
    try:
        _run_tui_impl(
            app=app,
            file_path=file_path,
            refresh_interval=refresh_interval,
            page_path=page_path,
            once=once,
            interactive=interactive,
        )
    finally:
        if token is not None:
            try:
                if "dx_session_state" in tui_sess.data:
                    from .dx import session_state
                    session_state._local_fallback.update(tui_sess.data["dx_session_state"])
            except Exception:
                pass
            _current_session.reset(token)
