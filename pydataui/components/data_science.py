"""
Data science / data domain components for PyDataUI.
Designed for data engineers, analysts, and ML engineers who use Python.

Components:
  - DataFrameTable    — pandas DataFrame as interactive table
  - MetricCard        — KPI card (value + delta)
  - ModelMetrics      — ML eval metrics grid
  - PipelineStatus    — Data pipeline step tracker
  - ConfusionMatrix   — Coloured confusion matrix
  - JSONViewer        — Pretty JSON display
  - CodeBlock         — Syntax-aware code block
  - FileDownload      — Download link for data files
  - DataUpload        — Drag-and-drop file upload area
  - SQLEditor         — SQL textarea + run button
  - PlotlyChart       — Plotly Figure embed
  - DataTimeline      — Event / run timeline
  - FeatureImportance — Horizontal bar chart
  - SchemaViewer      — DataFrame / schema column inspector
"""
from __future__ import annotations
import json as _json
import html as _html_mod
from typing import Any, Dict, List, Optional, Union
from .base import Component
from ..utils import escape_html, generate_id


def _client_filter_deps(filters: Any) -> List[str]:
    """Extract referenced `$store.pdu` keys from a dict or list filter specification."""
    if not filters:
        return []
    if isinstance(filters, dict):
        return [str(v) for v in filters.values() if v]
    if isinstance(filters, (list, tuple, set)):
        return [str(v) for v in filters if v]
    return [str(filters)]


def _client_effect_expr(call_js: str, filters: Any) -> str:
    """Wrap a JS update call with explicit Alpine `$store.pdu[...]` dependency reads."""
    deps = _client_filter_deps(filters)
    if not deps:
        return f"window.PyDataUI && {call_js}"
    reads = ", ".join(f"$store.pdu[{k!r}]" for k in deps)
    return f"({reads}, window.PyDataUI && {call_js})"


class DataFrameTable(Component):
    """
    Render a pandas DataFrame as a styled, scrollable HTML table.

    Usage::

        DataFrameTable(df=my_df, max_rows=50)
    """

    def __init__(
        self,
        df: Any,
        max_rows: int = 100,
        searchable: bool = True,
        dataset: Optional[str] = None,
        filters: Any = None,
        **kwargs,
    ):
        super().__init__(**kwargs)
        self.df = df
        self.max_rows = max_rows
        self.searchable = searchable
        self.dataset = dataset
        self.filters = filters

    def render(self, state_snapshot=None) -> str:
        data = self.df
        if callable(data):
            try:
                import inspect
                sig = inspect.signature(data)
                if len(sig.parameters) == 0:
                    data = data()
                else:
                    data = data(state_snapshot)
            except Exception:
                try:
                    data = data()
                except Exception:
                    pass
        elif isinstance(data, str):
            try:
                from ..dx import session_state
                if data in session_state:
                    data = session_state.get(data)
            except Exception:
                pass
        elif hasattr(data, "key") or hasattr(data, "name") or (hasattr(data, "props") and "name" in getattr(data, "props", {})):
            try:
                from ..dx import session_state
                k = getattr(data, "key", None) or getattr(data, "name", None) or (data.props.get("name") if hasattr(data, "props") and isinstance(data.props, dict) else None)
                if k and k in session_state:
                    data = session_state.get(k)
            except Exception:
                pass

        if hasattr(data, "_resolve"):
            try:
                data = data._resolve()
            except Exception:
                pass

        if hasattr(data, "to_pandas") and not hasattr(data, "iloc"):
            try:
                data = data.to_pandas()
            except Exception:
                pass

        if data is None:
            return (f'<div id="{self.id}" class="w-full rounded-xl border border-dashed border-border bg-muted/20 p-8 text-center text-muted-foreground">'
                    '<p class="text-sm font-medium">No data loaded yet. Upload a dataset or run a query to populate this view.</p>'
                    '</div>')

        try:
            import pandas as pd
        except ImportError:
            return (f'<div id="{self.id}" class="text-destructive p-4 border rounded-lg bg-card">'
                    '⚠ pandas is not installed. Run: <code>pip install pandas</code></div>')

        if not isinstance(data, pd.DataFrame):
            try:
                data = pd.DataFrame(data)
            except Exception:
                return (f'<div id="{self.id}" class="text-destructive p-4 border rounded-lg bg-card">'
                        'DataFrameTable: provided data is not a pandas DataFrame or convertible table.</div>')

        slice_df = data.head(self.max_rows)
        raw_html = slice_df.to_html(border=0, index=True, escape=True)

        # Style the raw pandas HTML to match shadcn/ui table
        raw_html = raw_html.replace('<table ', '<table class="w-full caption-bottom text-sm" ')
        raw_html = raw_html.replace('<thead>', '<thead class="[&_tr]:border-b">')
        raw_html = raw_html.replace('<tbody>', '<tbody class="[&_tr:last-child]:border-0">')
        raw_html = raw_html.replace('<tr>', '<tr class="border-b transition-colors hover:bg-muted/50">')
        raw_html = raw_html.replace('<th>', '<th class="h-10 px-4 text-left align-middle font-medium text-muted-foreground">')
        raw_html = raw_html.replace('<td>', '<td class="p-4 align-middle">')

        rows, cols = slice_df.shape
        total = len(data)
        note = (f'<p class="text-xs text-muted-foreground mt-2">Showing {rows} of {total} rows '
                f'× {cols} columns</p>' if total > self.max_rows else
                f'<p class="text-xs text-muted-foreground mt-2">{rows} rows × {cols} columns</p>')

        search_html = ""
        if self.searchable:
            search_html = (
                "<div class='pdu-dataframe-search mb-2.5'>"
                "<input type='search' placeholder='Search records...' "
                "oninput=\"(function(inp){"
                "  var wrap = inp.closest('.pdu-dataframe-wrapper');"
                "  if(!wrap) return;"
                "  var q = (inp.value || '').toLowerCase().trim();"
                "  var rows = wrap.querySelectorAll('tbody tr');"
                "  var c = 0;"
                "  for(var i=0; i<rows.length; i++){"
                "    var t = (rows[i].innerText || '').toLowerCase();"
                "    if(!q || t.indexOf(q) !== -1){ rows[i].style.display = ''; c++; }"
                "    else { rows[i].style.display = 'none'; }"
                "  }"
                "  var note = wrap.querySelector('.pdu-dataframe-note');"
                "  if(note) note.innerText = 'Showing ' + c + ' of ' + rows.length + ' matching rows';"
                "})(this)\" "
                "class='w-full max-w-xs px-3 py-1.5 text-xs rounded-lg border border-border bg-input/40 text-foreground placeholder:text-muted-foreground focus:outline-none focus:ring-2 focus:ring-primary/40' />"
                "</div>"
            )

        client_attr = ""
        if self.dataset:
            f_json = _json.dumps(self.filters or {})
            expr = _client_effect_expr(
                f"window.PyDataUI.updateClientTable({_json.dumps(self.id)}, {_json.dumps(self.dataset)}, {f_json}, {int(self.max_rows)})",
                self.filters,
            )
            client_attr = f' x-data x-effect="{escape_html(expr)}"'

        return (f'<div id="{self.id}" class="pdu-dataframe-wrapper w-full overflow-auto rounded-md border bg-card p-3"{client_attr}>'
                f'{search_html}'
                f'<div class="overflow-x-auto">{raw_html}</div>'
                f'<div class="pdu-dataframe-note">{note}</div>'
                f'</div>')


class MetricCard(Component):
    """
    KPI card with title, value, optional delta and icon.

    Usage::

        MetricCard(title="Accuracy", value=0.956, format=".1%",
                   delta="+2.3%", delta_type="increase", icon="📈")
    """

    def __init__(
        self,
        title: str,
        value: Any,
        format: str = '',
        delta: str = '',
        delta_type: str = 'neutral',
        icon: str = '',
        description: str = '',
        color: Optional[str] = None,
        dataset: Optional[str] = None,
        col: Optional[str] = None,
        agg: str = 'sum',
        filters: Any = None,
        fmt: Optional[str] = None,
        **kwargs,
    ):
        super().__init__(**kwargs)
        self.title = title
        self.value = value
        self.fmt = format
        self.client_fmt = fmt or format
        self.delta = delta
        self.delta_type = delta_type
        self.icon = icon
        self.description = description
        self.color = color
        self.dataset = dataset
        self.col = col
        self.agg = agg
        self.filters = filters

    def render(self, state_snapshot=None) -> str:
        DELTA_COLORS = {
            'increase': 'text-green-600 dark:text-green-400',
            'decrease': 'text-destructive',
            'neutral':  'text-muted-foreground',
        }
        delta_cls = DELTA_COLORS.get(self.delta_type, DELTA_COLORS['neutral'])

        display = self.value
        if self.fmt and isinstance(self.value, (int, float)):
            try:
                display = f'{self.value:{self.fmt}}'
            except (ValueError, TypeError):
                display = str(self.value)

        icon_html = (f'<span class="text-2xl leading-none text-muted-foreground">{escape_html(self.icon)}</span>'
                     if self.icon else '')
        delta_html = (f'<p class="text-xs {delta_cls} mt-1 flex items-center gap-1">{escape_html(self.delta)}</p>'
                      if self.delta else '')
        desc_html = (f'<p class="text-xs text-muted-foreground mt-1">{escape_html(self.description)}</p>'
                     if self.description else '')

        if self.color:
            try:
                from ..dx import _resolve_color
                resolved_accent = _resolve_color(self.color)
            except Exception:
                resolved_accent = self.color
            accent_style = f"background: {resolved_accent} !important;"
        else:
            accent_style = "background: var(--pdu-color-primary, #3b82f6);"

        # Avoid double-escaping HTML if title contains html (like tooltip badges)
        rendered_title = self.title if ("<span" in self.title or "<div" in self.title) else escape_html(self.title)

        # Render modern pill badge for delta
        if self.delta:
            d_str = str(self.delta).strip()
            is_pos = d_str.startswith("+")
            is_neg = d_str.startswith("-")
            pill_bg = (
                "bg-emerald-500/15 text-emerald-600 text-green-600 dark:text-emerald-400 border border-emerald-500/20"
                if is_pos or self.delta_type == "increase"
                else (
                    "bg-rose-500/15 text-rose-600 text-red-600 dark:text-rose-400 border border-rose-500/20"
                    if is_neg or self.delta_type == "decrease"
                    else "bg-muted text-muted-foreground border border-border"
                )
            )
            delta_html = f'<div class="mt-2"><span class="inline-flex items-center px-2 py-0.5 rounded-full text-xs font-semibold {pill_bg}">{escape_html(d_str)}</span></div>'

        val_id = f"{self.id}-val"
        metric_client_attr = ""
        if self.dataset:
            f_json = _json.dumps(self.filters or {})
            expr = _client_effect_expr(
                f"window.PyDataUI.updateClientMetric({_json.dumps(val_id)}, {_json.dumps(self.dataset)}, {_json.dumps(self.col)}, {_json.dumps(self.agg)}, {f_json}, {_json.dumps(self.client_fmt)})",
                self.filters,
            )
            metric_client_attr = f' x-data x-effect="{escape_html(expr)}"'

        return f'''<div id="{self.id}" class="rounded-xl border border-border bg-card text-card-foreground shadow-sm relative overflow-hidden transition-all duration-200 hover:shadow-md hover:border-primary/40" style="background-color: var(--pdu-color-card, hsl(var(--card))); color: var(--pdu-color-text, hsl(var(--card-foreground)));">
  <div class="absolute top-0 left-0 right-0 h-[3px]" style="{accent_style}"></div>
  <div class="p-6 flex flex-row items-center justify-between space-y-0 pb-2">
    <h3 class="tracking-tight text-sm font-medium text-muted-foreground">{rendered_title}</h3>
    {icon_html}
  </div>
  <div class="p-6 pt-0">
    <div id="{val_id}" class="text-2xl font-bold"{metric_client_attr}>{escape_html(str(display))}</div>
    {delta_html}{desc_html}
  </div>
</div>'''


class ModelMetrics(Component):
    """
    Grid of MetricCards for ML model evaluation.

    Usage::

        ModelMetrics(metrics={"Accuracy": 0.95, "F1": 0.92, "AUC": 0.98})
    """

    def __init__(self, metrics: Dict[str, Any], **kwargs):
        super().__init__(**kwargs)
        self.metrics = metrics

    def render(self, state_snapshot=None) -> str:
        cards = []
        for name, val in self.metrics.items():
            fmt = '.4f' if isinstance(val, float) else ''
            cards.append(MetricCard(title=name, value=val, format=fmt).render(state_snapshot))
        cols = min(len(self.metrics), 4)
        return (f'<div id="{self.id}" class="grid gap-4 '
                f'grid-cols-1 sm:grid-cols-2 lg:grid-cols-{cols}">{"".join(cards)}</div>')


class PipelineStatus(Component):
    """
    Step-by-step pipeline tracker.

    Usage::

        PipelineStatus(steps=[
            {"name": "Extract", "status": "success"},
            {"name": "Transform", "status": "running"},
            {"name": "Load", "status": "pending"},
        ])
    """

    STATUS_COLORS = {
        'success': 'bg-green-500',
        'running': 'bg-blue-500 animate-pulse',
        'pending': 'bg-muted-foreground/40',
        'failed':  'bg-destructive',
        'skipped': 'bg-yellow-400',
    }
    STATUS_ICONS = {
        'success': '✓', 'running': '…', 'pending': '○',
        'failed': '✕', 'skipped': '⊘',
    }

    def __init__(self, steps: List[Dict[str, str]], **kwargs):
        super().__init__(**kwargs)
        self.steps = steps

    def render(self, state_snapshot=None) -> str:
        items = []
        for i, step in enumerate(self.steps):
            status = step.get('status', 'pending')
            name = step.get('name', f'Step {i+1}')
            msg = step.get('message', '')
            dot_cls = self.STATUS_COLORS.get(status, self.STATUS_COLORS['pending'])
            icon = self.STATUS_ICONS.get(status, '○')
            line = ('<div class="absolute left-[11px] top-6 h-full w-0.5 bg-border -bottom-6"></div>'
                    if i < len(self.steps) - 1 else '')
            msg_html = f'<p class="text-xs text-muted-foreground">{escape_html(msg)}</p>' if msg else ''
            items.append(f'''<div class="relative flex items-start space-x-3 pb-6 last:pb-0">
  {line}
  <div class="relative flex h-6 w-6 items-center justify-center rounded-full {dot_cls} text-white text-xs ring-4 ring-background flex-shrink-0">{icon}</div>
  <div class="flex flex-col min-w-0">
    <p class="text-sm font-medium">{escape_html(name)}</p>
    <p class="text-xs text-muted-foreground capitalize">{escape_html(status)}</p>
    {msg_html}
  </div>
</div>''')

        return (f'<div id="{self.id}" class="p-4 border rounded-lg bg-card">'
                f'{"".join(items)}</div>')


class ConfusionMatrix(Component):
    """
    Confusion matrix with heat-map coloring.

    Usage::

        ConfusionMatrix(matrix=[[50,2],[3,45]], labels=["Cat","Dog"])
    """

    def __init__(self, matrix: List[List[int]], labels: List[str], **kwargs):
        super().__init__(**kwargs)
        self.matrix = matrix
        self.labels = labels

    def render(self, state_snapshot=None) -> str:
        all_vals = [v for row in self.matrix for v in row]
        max_val = max(all_vals) if all_vals else 1

        thead = ('<thead><tr><th class="p-2 text-right text-xs text-muted-foreground border-b border-r">'
                 'Actual \\ Predicted</th>' +
                 ''.join(f'<th class="p-2 font-medium text-center text-xs border-b">'
                         f'{escape_html(str(l))}</th>' for l in self.labels) +
                 '</tr></thead>')

        tbody_rows = []
        for i, row in enumerate(self.matrix):
            label = self.labels[i] if i < len(self.labels) else str(i)
            cells = [f'<th class="p-2 font-medium text-right text-xs border-r">{escape_html(str(label))}</th>']
            for j, val in enumerate(row):
                intensity = (val / max_val) if max_val > 0 else 0
                # diagonal = TP/TN → blue, off-diagonal = FP/FN → orange
                if i == j:
                    bg = f'rgba(59,130,246,{intensity * 0.7:.2f})'
                else:
                    bg = f'rgba(239,68,68,{intensity * 0.5:.2f})'
                cells.append(f'<td class="p-4 text-center text-sm font-mono border" '
                              f'style="background:{bg}">{val}</td>')
            tbody_rows.append(f'<tr>{"".join(cells)}</tr>')

        return (f'<div id="{self.id}" class="w-full overflow-auto rounded-md border bg-card">'
                f'<table class="w-full text-sm">{thead}<tbody>{"".join(tbody_rows)}</tbody></table>'
                f'</div>')


class JSONViewer(Component):
    """
    Pretty-printed, scrollable JSON viewer.

    Usage::

        JSONViewer(data={"key": "value", "nested": {...}})
    """

    def __init__(self, data: Union[Dict, List, Any], max_height: str = '400px', **kwargs):
        super().__init__(**kwargs)
        self.data = data
        self.max_height = max_height

    def render(self, state_snapshot=None) -> str:
        try:
            formatted = _json.dumps(self.data, indent=2, default=str)
        except Exception as e:
            return f'<div class="text-destructive p-4 border rounded">Error: {escape_html(str(e))}</div>'

        safe = escape_html(formatted)
        copy_btn = (
            '<button type="button" onclick="navigator.clipboard.writeText(this.closest(\'.pdu-json-viewer\').querySelector(\'code\').textContent); this.textContent=\'Copied!\'; setTimeout(() => this.textContent=\'Copy\', 2000);" '
            'class="text-xs px-2.5 py-1 rounded-md border border-border bg-card/80 hover:bg-muted text-muted-foreground hover:text-foreground transition-all cursor-pointer">Copy</button>'
        )
        header_bar = (
            f'<div class="flex items-center justify-between px-4 py-2 border-b border-border bg-muted/40 text-xs font-mono text-muted-foreground">'
            f'<span>payload.json</span>'
            f'<div class="flex items-center gap-2">'
            f'<span class="text-[11px] font-sans opacity-70">JSON</span>'
            f'{copy_btn}'
            f'</div>'
            f'</div>'
        )
        return (
            f'<div id="{self.id}" class="pdu-json-viewer my-3 rounded-xl border border-border bg-card overflow-hidden shadow-xs font-mono text-sm" '
            f'style="background-color: var(--pdu-color-input, var(--pdu-color-card, #ffffff));">'
            f'{header_bar}'
            f'<pre class="p-4 overflow-auto text-sm leading-relaxed text-foreground" style="max-height:{self.max_height};"><code>{safe}</code></pre>'
            f'</div>'
        )


class CodeBlock(Component):
    """
    Syntax-highlighted code display (static, no JS dependency).

    Usage::

        CodeBlock(code="SELECT * FROM users;", language="sql", filename="query.sql")
    """

    def __init__(self, code: str, language: str = 'python', filename: Optional[str] = None, **kwargs):
        super().__init__(**kwargs)
        self.code = code
        self.language = language
        self.filename = filename

    def render(self, state_snapshot=None) -> str:
        safe = escape_html(self.code)
        copy_btn = (
            '<button onclick="navigator.clipboard.writeText(this.closest(\'div\').querySelector(\'code\').textContent); this.textContent=\'Copied!\'; setTimeout(() => this.textContent=\'Copy\', 2000);" '
            'class="text-xs px-2.5 py-1 rounded-md border border-border bg-card/80 hover:bg-muted text-muted-foreground hover:text-foreground transition-all cursor-pointer">Copy</button>'
        )
        fn_text = self.filename or f"snippet.{self.language}"
        header_bar = (
            f'<div class="flex items-center justify-between px-4 py-2 border-b border-border bg-muted/40 text-xs font-mono text-muted-foreground">'
            f'<span>{escape_html(fn_text)}</span>'
            f'<div class="flex items-center gap-2">'
            f'<span class="text-[11px] font-sans opacity-70">{escape_html(self.language.upper())}</span>'
            f'{copy_btn}'
            f'</div>'
            f'</div>'
        )
        return (f'<div id="{self.id}" class="relative my-3 rounded-xl border border-border bg-card overflow-hidden shadow-xs font-mono text-sm" style="background-color: var(--pdu-color-input, #0f0c22);">'
                f'{header_bar}'
                f'<pre class="p-4 overflow-x-auto text-sm leading-relaxed text-foreground"><code>{safe}</code></pre></div>')


class FileDownload(Component):
    """
    Download link rendered as a button. Content is base64 data URI.

    Usage::

        FileDownload(filename="data.csv", content=csv_string, label="Download CSV")
    """

    def __init__(self, filename: str, content: str, label: str = 'Download',
                 mime_type: str = 'text/plain', **kwargs):
        super().__init__(**kwargs)
        self.filename = filename
        self.content = content
        self.label = label
        self.mime_type = mime_type

    def render(self, state_snapshot=None) -> str:
        import base64
        b64 = base64.b64encode(self.content.encode('utf-8')).decode('utf-8')
        uri = f'data:{self.mime_type};base64,{b64}'
        dl_icon = ('<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" '
                   'fill="none" stroke="currentColor" stroke-width="2" class="mr-2 h-4 w-4">'
                   '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/>'
                   '<polyline points="7 10 12 15 17 10"/><line x1="12" y1="15" x2="12" y2="3"/></svg>')
        return (f'<a id="{self.id}" href="{uri}" download="{escape_html(self.filename)}" '
                f'class="inline-flex items-center justify-center whitespace-nowrap rounded-md '
                f'text-sm font-medium border border-input bg-background hover:bg-accent '
                f'hover:text-accent-foreground h-10 px-4 py-2 transition-colors">'
                f'{dl_icon}{escape_html(self.label)}</a>')


class DataUpload(Component):
    """
    Drag-and-drop file upload area.

    ``on_upload`` may be a URL string (for example ``"/api/data/upload"``) or
    an event handler such as ``MyState.handle_file``. Uploads are sent as
    multipart form data to that target.

    Usage::

        DataUpload(accept=".csv,.json,.parquet", on_upload="/api/data/upload")
        DataUpload(accept=".csv", on_upload=MyState.handle_file)
    """

    def __init__(self, accept: str = '.csv,.json', on_upload: Any = None,
                 name: str = 'file', target: Optional[str] = None, **kwargs):
        super().__init__(**kwargs)
        self.accept = accept
        self.name = name
        self.target = target
        self.on_upload = on_upload
        if self.on_upload is None:
            self.on_upload = self._event_props.get('on_change')

    def _prefixed_url(self, url: str) -> str:
        from ..state import _current_root_path
        prefix = _current_root_path.get().rstrip('/')
        if prefix and url.startswith('/') and not url.startswith('//'):
            if url != prefix and not url.startswith(prefix + '/'):
                return prefix + url
        return url

    def _upload_attrs(self) -> str:
        upload = self.on_upload
        if not upload:
            return ''
        if isinstance(upload, str):
            attrs = {
                'hx-post': self._prefixed_url(upload),
                'hx-encoding': 'multipart/form-data',
                'hx-trigger': 'change',
            }
            if self.target:
                attrs['hx-target'] = self.target
                attrs['hx-swap'] = 'innerHTML'
            else:
                attrs['hx-swap'] = 'none'
        else:
            attrs = self._get_event_htmx_attrs('on_change', upload)
            attrs['hx-encoding'] = 'multipart/form-data'
            if self.target:
                attrs['hx-target'] = self.target
        return ' '.join(f'{key}="{escape_html(str(value))}"' for key, value in attrs.items())

    def render(self, state_snapshot=None) -> str:
        uid = self.id
        upload_attrs = self._upload_attrs()
        return (f'<div id="{uid}" class="flex items-center justify-center w-full">'
                f'<label class="flex flex-col items-center justify-center w-full h-48 border-2 '
                f'border-dashed rounded-lg cursor-pointer bg-muted/50 border-muted-foreground/25 '
                f'hover:bg-muted/80 transition-colors">'
                f'<div class="flex flex-col items-center justify-center pt-5 pb-6">'
                f'<svg class="w-8 h-8 mb-4 text-muted-foreground" xmlns="http://www.w3.org/2000/svg" '
                f'fill="none" viewBox="0 0 20 16">'
                f'<path stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" '
                f'stroke-width="2" d="M13 13h3a3 3 0 0 0 0-6h-.025A5.56 5.56 0 0 0 16 6.5 '
                f'5.5 5.5 0 0 0 5.207 5.021C5.137 5.017 5.071 5 5 5a4 4 0 0 0 0 8h2.167M10 '
                f'15V6m0 0L8 8m2-2 2 2"/></svg>'
                f'<p class="mb-2 text-sm text-muted-foreground">'
                f'<span class="font-semibold">Click to upload</span> or drag and drop</p>'
                f'<p class="text-xs text-muted-foreground/75">Accepted: {escape_html(self.accept)}</p>'
                f'</div>'
                f'<input type="file" class="hidden" name="{escape_html(self.name)}" '
                f'accept="{escape_html(self.accept)}" {upload_attrs} />'
                f'</label></div>')


class SQLEditor(Component):
    """
    SQL query editor — textarea with Run button.

    Usage::

        SQLEditor(bind=MyState.query, on_run=MyState.execute_query)
    """

    def __init__(self, placeholder: str = 'SELECT * FROM table...', rows: int = 8, **kwargs):
        super().__init__(**kwargs)
        self.placeholder = placeholder
        self.rows = rows

    def render(self, state_snapshot=None) -> str:
        uid = self.id
        # Extract bind and on_run from event_props / props
        bind_val = self.props.get('bind', '')
        on_run = self._event_props.get('on_click', None)
        htmx = ''
        if on_run:
            from ..state import EventHandler
            if isinstance(on_run, EventHandler):
                attrs = on_run.get_htmx_attrs(trigger='click')
                htmx = ' '.join(f'{k}="{v}"' for k, v in attrs.items())

        run_icon = ('<svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" '
                    'fill="none" stroke="currentColor" stroke-width="2" class="mr-1">'
                    '<polygon points="5 3 19 12 5 21 5 3"/></svg>')

        return (f'<div id="{uid}" class="rounded-md border bg-card text-card-foreground shadow-sm overflow-hidden">'
                f'<div class="p-3 border-b bg-muted/50 flex justify-between items-center">'
                f'<span class="text-sm font-medium font-mono text-muted-foreground">SQL Editor</span>'
                f'<button {htmx} class="inline-flex items-center rounded-md text-xs font-medium '
                f'bg-primary text-primary-foreground hover:bg-primary/90 h-7 px-2 py-1">'
                f'{run_icon}Run Query</button></div>'
                f'<textarea rows="{self.rows}" class="flex w-full rounded-b-md border-0 '
                f'bg-zinc-950 text-zinc-100 p-4 font-mono text-sm focus-visible:outline-none resize-y" '
                f'placeholder="{escape_html(self.placeholder)}"></textarea>'
                f'</div>')


class PlotlyChart(Component):
    """
    Embed a Plotly Figure into the page using client-side ``Plotly.react()`` updates.

    Usage::

        import plotly.express as px
        fig = px.bar(df, x="month", y="revenue")
        PlotlyChart(figure=fig)
    """

    def __init__(
        self,
        figure: Any = None,
        height: int = 400,
        data_url: Optional[str] = None,
        watch_keys: Optional[List[str]] = None,
        dataset: Optional[str] = None,
        filters: Any = None,
        x: Optional[str] = None,
        y: Optional[str] = None,
        kind: Optional[str] = None,
        color: Optional[str] = None,
        agg: str = "sum",
        cols: Optional[List[str]] = None,
        **kwargs,
    ):
        self.data_url = data_url
        self.watch_keys = list(watch_keys or [])
        self.dataset = dataset
        self.filters = filters
        self.client_opts = {
            "dataset": dataset,
            "filters": filters or {},
            "x": x,
            "y": y,
            "kind": kind,
            "color": color,
            "agg": agg,
            "cols": cols or [],
        }
        super().__init__(**kwargs)
        self.figure = figure
        self.height = height

    def _get_classes(self) -> List[str]:
        return super()._get_classes() + [
            'pdu-plotly', 'w-full', 'overflow-hidden', 'rounded-md', 'border', 'bg-card'
        ]

    def render(self, state_snapshot=None) -> str:
        snap = state_snapshot or {}
        plot_id = f"{self.id}-plot"
        spec_id = f"{self.id}-spec"
        try:
            if self.figure is not None:
                import plotly.io as pio
                spec_json = pio.to_json(self.figure, pretty=False).replace("</", "<\\/")
            else:
                spec_json = _json.dumps(
                    {"data": [], "layout": {"height": self.height}}
                ).replace("</", "<\\/")
        except ImportError:
            if self.figure is not None:
                return ('<div class="p-6 border rounded-lg bg-card text-center">'
                        '<p class="text-muted-foreground text-sm">Plotly is not installed.</p>'
                        '<code class="text-xs bg-muted px-2 py-1 rounded mt-2 inline-block">'
                        'pip install plotly</code></div>')
            spec_json = _json.dumps({"data": [], "layout": {"height": self.height}})
        except Exception as e:
            return f'<div class="text-destructive p-4 border rounded">PlotlyChart error: {escape_html(str(e))}</div>'

        if self.dataset and 'x_effect' not in self.props:
            self.props.setdefault('x_data', '{}')
            opts_json = _json.dumps(self.client_opts)
            self.props['x_effect'] = _client_effect_expr(
                f"window.PyDataUI.updateClientPlotly('{plot_id}', '{spec_id}', {opts_json})",
                self.filters,
            )
        elif self.data_url and 'x_init' not in self.props and 'x_effect' not in self.props:
            self.props.setdefault('x_data', '{}')
            if self.watch_keys:
                param_pairs = ", ".join(f"{k!r}: $store.pdu[{k!r}]" for k in self.watch_keys)
                self.props['x_effect'] = f"window.PyDataUI && window.PyDataUI.fetchPlotly('{plot_id}', {_json.dumps(self.data_url)}, {{{param_pairs}}})"
            else:
                self.props['x_init'] = f"window.PyDataUI && window.PyDataUI.fetchPlotly('{plot_id}', {_json.dumps(self.data_url)})"

        self.props['data_pdu_plotly'] = 'true'
        self.props['data_pdu_plotly_target'] = plot_id
        self.props['data_pdu_plotly_spec'] = spec_id
        if self.data_url:
            self.props['data_pdu_plotly_url'] = self.data_url

        attrs = self._build_attrs(snap)
        return (
            f'<div {attrs}>'
            f'<div id="{plot_id}" style="width:100%;height:{int(self.height)}px;"></div>'
            f'</div>'
            f'<script type="application/json" id="{spec_id}">{spec_json}</script>'
            f'<script>(function(){{if(window.PyDataUI&&window.PyDataUI.renderPlotly){{'
            f'window.PyDataUI.renderPlotly("{plot_id}","{spec_id}");}}}})();</script>'
        )


class DataTimeline(Component):
    """
    Vertical timeline of events or pipeline runs.

    Usage::

        DataTimeline(events=[
            {"time": "10:00 AM", "label": "Job started", "status": "success"},
            {"time": "10:05 AM", "label": "Processing...", "status": "running"},
        ])
    """

    STATUS_COLORS = {
        'success': 'bg-green-500',
        'error':   'bg-destructive',
        'failed':  'bg-destructive',
        'running': 'bg-blue-500 animate-pulse',
        'pending': 'bg-muted-foreground/40',
        'info':    'bg-primary',
    }

    def __init__(self, events: List[Dict[str, str]], **kwargs):
        super().__init__(**kwargs)
        self.events = events

    def render(self, state_snapshot=None) -> str:
        items = []
        for i, ev in enumerate(self.events):
            time = ev.get('time', '')
            label = ev.get('label', '')
            status = ev.get('status', 'info')
            desc = ev.get('description', '')
            dot_cls = self.STATUS_COLORS.get(status, self.STATUS_COLORS['info'])
            line = ('<div class="absolute left-2.5 top-5 -ml-px h-full w-0.5 bg-border"></div>'
                    if i < len(self.events) - 1 else '')
            desc_html = (f'<p class="text-xs text-muted-foreground mt-0.5">{escape_html(desc)}</p>'
                         if desc else '')
            items.append(f'''<li class="relative pb-8 last:pb-0">
  {line}
  <div class="relative flex items-start space-x-3">
    <div class="relative">
      <span class="flex h-5 w-5 items-center justify-center rounded-full {dot_cls} ring-4 ring-background">
        <span class="h-1.5 w-1.5 rounded-full bg-white"></span>
      </span>
    </div>
    <div class="min-w-0 flex-1 py-0">
      <p class="text-sm font-medium text-foreground">{escape_html(label)}</p>
      <p class="text-xs text-muted-foreground">{escape_html(time)}</p>
      {desc_html}
    </div>
  </div>
</li>''')

        return (f'<div id="{self.id}">'
                f'<ul role="list" class="m-0 p-4 border rounded-lg bg-card">{"".join(items)}</ul>'
                f'</div>')


class FeatureImportance(Component):
    """
    Horizontal bar chart for ML feature importances.

    Usage::

        FeatureImportance(features={"age": 0.30, "income": 0.25, "tenure": 0.18})
    """

    def __init__(self, features: Dict[str, float], title: str = 'Feature Importance', **kwargs):
        super().__init__(**kwargs)
        self.features = features
        self.title = title

    def render(self, state_snapshot=None) -> str:
        sorted_f = sorted(self.features.items(), key=lambda x: x[1], reverse=True)
        max_val = max((v for _, v in sorted_f), default=0.001)

        bars = []
        for feat, imp in sorted_f:
            pct = (imp / max_val) * 100
            bars.append(f'''<div class="flex items-center gap-2 mt-2">
  <div class="w-1/3 text-xs text-right truncate text-muted-foreground" title="{escape_html(feat)}">{escape_html(feat)}</div>
  <div class="w-2/3 flex items-center gap-2">
    <div class="h-4 bg-primary rounded-sm transition-all" style="width:{pct:.1f}%;min-width:2px"></div>
    <span class="text-xs text-muted-foreground font-mono">{imp:.4f}</span>
  </div>
</div>''')

        return (f'<div id="{self.id}" class="rounded-xl border bg-card text-card-foreground shadow p-6">'
                f'<h3 class="font-semibold leading-none tracking-tight mb-4">{escape_html(self.title)}</h3>'
                f'{"".join(bars)}</div>')


class SchemaViewer(Component):
    """
    Display DataFrame or dict schema (columns, types, nulls, uniques).

    Usage::

        SchemaViewer(df=my_df)
        SchemaViewer(schema={"user_id": "int64", "name": "object", "score": "float64"})
    """

    def __init__(self, df: Any = None, schema: Optional[Dict[str, str]] = None, **kwargs):
        super().__init__(**kwargs)
        self.df = df
        self.schema = schema

    def render(self, state_snapshot=None) -> str:
        rows = []

        if self.df is not None:
            try:
                import pandas as pd
                if isinstance(self.df, pd.DataFrame):
                    for col in self.df.columns:
                        dtype = str(self.df[col].dtype)
                        nulls = int(self.df[col].isna().sum())
                        unique = int(self.df[col].nunique())
                        pct_null = f'{(nulls / len(self.df) * 100):.1f}%' if len(self.df) > 0 else '0%'
                        rows.append(
                            f'<tr class="border-b hover:bg-muted/50">'
                            f'<td class="p-2 font-mono text-sm">{escape_html(str(col))}</td>'
                            f'<td class="p-2 text-xs font-mono text-primary">{escape_html(dtype)}</td>'
                            f'<td class="p-2 text-xs text-center">{nulls} ({pct_null})</td>'
                            f'<td class="p-2 text-xs text-center">{unique}</td>'
                            f'</tr>'
                        )
                else:
                    return ('<div class="text-destructive p-4 border rounded">'
                            'SchemaViewer: not a DataFrame</div>')
            except ImportError:
                return ('<div class="text-destructive p-4 border rounded">'
                        '⚠ pandas is not installed: <code>pip install pandas</code></div>')
        elif self.schema:
            for col, dtype in self.schema.items():
                rows.append(
                    f'<tr class="border-b hover:bg-muted/50">'
                    f'<td class="p-2 font-mono text-sm">{escape_html(str(col))}</td>'
                    f'<td class="p-2 text-xs font-mono text-primary">{escape_html(str(dtype))}</td>'
                    f'<td class="p-2 text-xs text-center">—</td>'
                    f'<td class="p-2 text-xs text-center">—</td>'
                    f'</tr>'
                )
        else:
            return '<div class="text-muted-foreground p-4">No schema or DataFrame provided.</div>'

        return (f'<div id="{self.id}" class="w-full overflow-auto rounded-md border bg-card">'
                f'<table class="w-full text-sm text-left">'
                f'<thead class="bg-muted text-muted-foreground border-b">'
                f'<tr>'
                f'<th class="p-2 font-medium">Column Name</th>'
                f'<th class="p-2 font-medium">Type</th>'
                f'<th class="p-2 font-medium text-center">Null Count</th>'
                f'<th class="p-2 font-medium text-center">Unique Values</th>'
                f'</tr></thead>'
                f'<tbody>{"".join(rows)}</tbody>'
                f'</table></div>')


# ==============================================================================
# VirtualTable — server-sliced table for very large datasets (v2.0.0)
# ==============================================================================

import math as _math
import threading as _threading
from collections import OrderedDict as _OrderedDict

_vtable_lock = _threading.RLock()
_vtable_sources: "_OrderedDict[str, Dict[str, Any]]" = _OrderedDict()
_VTABLE_MAX_REGISTERED = 256


def _current_session_id() -> Optional[str]:
    try:
        from ..state import _current_session
        session = _current_session.get()
        return getattr(session, "session_id", None) if session is not None else None
    except Exception:
        return None


def register_virtual_table(table_id: str, source: Any, owner_session_id: Optional[str] = None) -> None:
    """Register (or refresh) a data source served by the virtual-table endpoint.

    The owning session is recorded so ``/_pdu/vtable/{id}`` can reject requests
    from other browser sessions. Anonymous/session-less construction records
    ``None`` and leaves access keyed solely by the unguessable table id.
    """
    with _vtable_lock:
        _vtable_sources[table_id] = {
            "source": source,
            "owner_session_id": owner_session_id,
        }
        _vtable_sources.move_to_end(table_id)
        while len(_vtable_sources) > _VTABLE_MAX_REGISTERED:
            _vtable_sources.popitem(last=False)


def get_virtual_table_entry(table_id: str) -> Optional[Dict[str, Any]]:
    with _vtable_lock:
        entry = _vtable_sources.get(table_id)
        return dict(entry) if entry is not None else None


def get_virtual_table_source(table_id: str) -> Any:
    entry = get_virtual_table_entry(table_id)
    return entry.get("source") if entry is not None else None


def _json_safe(value: Any) -> Any:
    import datetime as _dt
    if value is None:
        return None
    if isinstance(value, bool) or isinstance(value, int) or isinstance(value, str):
        return value
    if isinstance(value, float):
        return None if (_math.isnan(value) or _math.isinf(value)) else value
    if isinstance(value, (_dt.datetime, _dt.date, _dt.time)):
        return value.isoformat()
    if isinstance(value, (list, tuple, set)):
        return [_json_safe(v) for v in value]
    if isinstance(value, dict):
        return {str(k): _json_safe(v) for k, v in value.items()}
    try:
        item = value.item()  # numpy scalar
        if item is not value:
            return _json_safe(item)
    except Exception:
        pass
    return str(value)


def _callable_table_slice(source: Any, offset: int, limit: int, sort_by: Any, sort_dir: str, query: str):
    try:
        import inspect as _inspect
        sig = _inspect.signature(source)
        n_params = len([p for p in sig.parameters.values() if p.kind in (p.POSITIONAL_ONLY, p.POSITIONAL_OR_KEYWORD)])
        has_var = any(p.kind == p.VAR_KEYWORD for p in sig.parameters.values())
    except (TypeError, ValueError):
        n_params, has_var = 0, False
    if n_params == 0 and not has_var:
        return None
    result = source(offset=offset, limit=limit, sort_by=sort_by, sort_dir=sort_dir, q=query)
    if isinstance(result, dict):
        return list(result.get("rows") or []), int(result.get("total") or 0), list(result.get("columns") or [])
    if isinstance(result, tuple) and len(result) >= 2:
        rows = result[0] or []
        total = int(result[1])
        columns = list(result[2]) if len(result) > 2 and result[2] else None
        return list(rows), total, columns
    return None


def slice_virtual_table(source: Any, offset: int = 0, limit: int = 50, sort_by: Optional[str] = None,
                        sort_dir: str = "asc", query: str = "") -> Dict[str, Any]:
    """Return a JSON-serializable page of rows from a pandas/polars/duckdb/callable source."""
    offset = max(0, int(offset or 0))
    limit = max(1, min(500, int(limit or 50)))
    sort_dir = "desc" if str(sort_dir).lower() == "desc" else "asc"
    query = str(query or "").strip()

    if callable(source) and not hasattr(source, "shape") and not hasattr(source, "columns"):
        sliced = _callable_table_slice(source, offset, limit, sort_by, sort_dir, query)
        if sliced is not None:
            rows, total, columns = sliced
            return {
                "rows": [[_json_safe(v) for v in row] for row in rows],
                "total": int(total),
                "columns": list(columns or []),
                "offset": offset,
                "limit": limit,
            }
        try:
            source = source()
        except Exception as exc:
            return {"rows": [], "total": 0, "columns": [], "offset": offset, "limit": limit, "error": str(exc)}

    try:
        import pandas as pd
        if isinstance(source, pd.DataFrame):
            df = source
            columns = [str(c) for c in df.columns]
            if query:
                mask = None
                for col in df.columns:
                    try:
                        m = df[col].astype(str).str.contains(query, case=False, regex=False, na=False)
                    except Exception:
                        continue
                    mask = m if mask is None else (mask | m)
                if mask is not None:
                    df = df[mask]
            total = int(len(df))
            if sort_by and str(sort_by) in df.columns:
                df = df.sort_values(by=str(sort_by), ascending=(sort_dir != "desc"), kind="mergesort")
            page = df.iloc[offset:offset + limit]
            rows = [[_json_safe(v) for v in row] for row in page.itertuples(index=False, name=None)]
            return {"rows": rows, "total": total, "columns": columns, "offset": offset, "limit": limit}
    except ImportError:
        pass

    try:
        import polars as pl
        if isinstance(source, pl.DataFrame):
            df = source
            columns = [str(c) for c in df.columns]
            if query:
                exprs = [pl.col(c).cast(pl.Utf8).str.contains(query, literal=True) for c in df.columns]
                if exprs:
                    df = df.filter(pl.any_horizontal(exprs))
            total = int(df.height)
            if sort_by and str(sort_by) in df.columns:
                df = df.sort(str(sort_by), descending=(sort_dir == "desc"))
            page = df.slice(offset, limit)
            rows = [[_json_safe(v) for v in row] for row in page.rows()]
            return {"rows": rows, "total": total, "columns": columns, "offset": offset, "limit": limit}
    except ImportError:
        pass

    # DuckDB relations / Arrow tables / generic tabular objects.
    try:
        if hasattr(source, "df") and callable(getattr(source, "df")):
            source = source.df()
        elif hasattr(source, "to_pandas"):
            source = source.to_pandas()
        elif hasattr(source, "to_pylist"):
            data = source.to_pylist()
            columns = list(data[0].keys()) if data else []
            rows = [[_json_safe(row.get(c)) for c in columns] for row in data[offset:offset + limit]]
            return {"rows": rows, "total": len(data), "columns": columns, "offset": offset, "limit": limit}
        if hasattr(source, "columns") and not hasattr(source, "iloc"):
            import pandas as _pd
            source = _pd.DataFrame(source)
            return slice_virtual_table(source, offset, limit, sort_by, sort_dir, query)
    except Exception:
        pass

    return {"rows": [], "total": 0, "columns": [], "offset": offset, "limit": limit}


class VirtualTable(Component):
    """
    Server-sliced table designed for 1M+ row datasets.

    Only one page of rows (``page_size``, default 50) is rendered into the DOM at
    a time. Sorting, search, and pagination call ``/_pdu/vtable/{id}`` which slices
    the underlying pandas / polars / DuckDB / callable source on the server.

    Example::

        @pdu.page("/orders")
        def orders():
            pdu.title("Orders")
            pdu.virtual_table(df, page_size=50, height="520px")
    """

    def __init__(self, source: Any, page_size: int = 50, height: str = "480px",
                 columns: Optional[List[str]] = None, searchable: bool = True,
                 sortable: bool = True, **kwargs: Any):
        super().__init__(**kwargs)
        self.source = source
        self.page_size = max(1, min(500, int(page_size)))
        self.height = height
        self.columns = columns
        self.searchable = searchable
        self.sortable = sortable
        register_virtual_table(self.id, source, owner_session_id=_current_session_id())

    def render(self, state_snapshot=None) -> str:
        page = slice_virtual_table(self.source, offset=0, limit=self.page_size)
        rows = page.get("rows") or []
        total = int(page.get("total") or 0)
        columns = list(self.columns or page.get("columns") or [])
        if self.columns:
            idx = {}
            all_cols = page.get("columns") or []
            idx = {c: all_cols.index(c) for c in self.columns if c in all_cols}
            rows = [[row[idx[c]] for c in self.columns] for row in rows]

        header_cells = []
        for col in columns:
            if self.sortable:
                header_cells.append(
                    "<th class='px-4 py-2 text-left font-medium text-muted-foreground whitespace-nowrap'>"
                    f"<button type='button' class='pdu-vtable-sort inline-flex items-center gap-1 hover:text-foreground' "
                    f"data-pdu-vtable-sort='{escape_html(str(col))}'>{escape_html(str(col))}"
                    "<span data-pdu-vtable-arrow class='text-[10px] opacity-50'></span></button></th>"
                )
            else:
                header_cells.append(
                    f"<th class='px-4 py-2 text-left font-medium text-muted-foreground whitespace-nowrap'>{escape_html(str(col))}</th>"
                )

        body_rows = []
        for row in rows:
            cells = "".join(
                f"<td class='px-4 py-2 align-middle whitespace-nowrap'>{escape_html('' if v is None else str(v))}</td>"
                for v in row
            )
            body_rows.append(f"<tr class='border-b border-border/60 hover:bg-muted/40'>{cells}</tr>")
        if not body_rows:
            body_rows.append(
                f"<tr><td colspan='{max(1, len(columns))}' class='px-4 py-6 text-center text-muted-foreground'>No rows</td></tr>"
            )

        search_html = ""
        if self.searchable:
            search_html = (
                "<input type='search' data-pdu-vtable-q placeholder='Search rows...' "
                "class='mb-3 w-full max-w-xs rounded-lg border border-border bg-input/40 px-3 py-1.5 "
                "text-xs text-foreground placeholder:text-muted-foreground focus:outline-none focus:ring-2 focus:ring-primary/40' />"
            )

        start = 1 if total else 0
        end = min(self.page_size, total)
        return (
            f"<div id='{self.id}' class='pdu-vtable w-full rounded-xl border border-border bg-card' "
            f"data-pdu-vtable='{self.id}' data-page-size='{self.page_size}' data-offset='0' "
            f"data-total='{total}' data-sort-by='' data-sort-dir='asc' data-q=''>"
            f"<div class='p-3'>{search_html}"
            f"<div class='overflow-auto rounded-lg border border-border' style='max-height:{escape_html(self.height)}'>"
            f"<table class='w-full text-sm'>"
            f"<thead class='bg-muted/60'><tr>{''.join(header_cells)}</tr></thead>"
            f"<tbody data-pdu-vtable-body>{''.join(body_rows)}</tbody></table></div>"
            f"<div class='mt-2 flex items-center justify-between text-xs text-muted-foreground'>"
            f"<span data-pdu-vtable-info>Showing {start}-{end} of {total}</span>"
            f"<div class='flex items-center gap-2'>"
            f"<button type='button' data-pdu-vtable-prev class='rounded-md border border-border px-3 py-1 hover:bg-muted disabled:opacity-40' disabled>Prev</button>"
            f"<button type='button' data-pdu-vtable-next class='rounded-md border border-border px-3 py-1 hover:bg-muted disabled:opacity-40'"
            f"{' disabled' if end >= total else ''}>Next</button>"
            f"</div></div></div></div>"
        )
