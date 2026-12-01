from typing import Callable, Optional
from ..config import AppConfig
from ..types import StateSnapshot
from .templates import get_base_html, get_fragment_html
from ..components.base import Component
from ..state import _current_snapshot, _current_session

class Renderer:
    """Renders component trees to HTML."""
    def __init__(self, config: AppConfig):
        self.config = config
        
    def render_page(self, page_func: Callable, state_snapshot: StateSnapshot, title: Optional[str] = None, head_extra: str = "") -> str:
        """Render a full page: call page_func, get component tree, render to HTML, wrap in shell."""
        token = _current_snapshot.set(state_snapshot)
        try:
            component = page_func()
            content = component.render(state_snapshot) if isinstance(component, Component) else str(component)
        finally:
            _current_snapshot.reset(token)
        prefix = getattr(self.config, 'root_path', '') or ''
        from ..state import _current_root_path
        if _current_root_path.get():
            prefix = _current_root_path.get()
        prefix = prefix.rstrip('/')
        css_url = f'{prefix}{self.config.internal_prefix}/static/pydataui.css'
        htmx_url = f'{prefix}{self.config.internal_prefix}/static/htmx.min.js'
        bridge_url = f'{prefix}{self.config.internal_prefix}/static/js/pdu-bridge.js'
        ws_url = f'{prefix}{self.config.internal_prefix}/static/js/htmx-ws.js'
        alpine_url = f'{prefix}{self.config.internal_prefix}/static/js/alpine.min.js'
        chartjs_url = f'{prefix}{self.config.internal_prefix}/static/js/chart.umd.min.js'
        client_seed = {}
        try:
            from ..dx import get_client_seed
            client_seed = get_client_seed()
        except Exception:
            client_seed = {}

        alpine_cfg = getattr(self.config, 'include_alpine', 'auto')
        if isinstance(alpine_cfg, str) and alpine_cfg.lower() == 'auto':
            include_alpine = bool(client_seed) or any(
                tok in content
                for tok in ('x-data', 'x-show', 'x-model', 'x-text', 'x-effect', 'x-init', 'x-for', 'pdu-dataset-')
            )
        else:
            include_alpine = bool(alpine_cfg)

        chartjs_cfg = getattr(self.config, 'include_chartjs', 'auto')
        if isinstance(chartjs_cfg, str) and chartjs_cfg.lower() == 'auto':
            include_chartjs = ('<canvas ' in content) or ('pdu-chart-container' in content) or ('pdu-sparkline' in content)
        else:
            include_chartjs = bool(chartjs_cfg)

        ws_cfg = getattr(self.config, 'include_ws', 'auto')
        if isinstance(ws_cfg, str) and ws_cfg.lower() == 'auto':
            include_ws = ('hx-ext="ws"' in content) or ("hx-ext='ws'" in content) or ('ws-connect=' in content)
        else:
            include_ws = bool(ws_cfg)

        offline = bool(getattr(self.config, 'offline', False))
        local_plotly_url = f'{prefix}{self.config.internal_prefix}/static/plotly.min.js'
        plotly_cfg = getattr(self.config, 'include_plotlyjs', 'auto')
        if isinstance(plotly_cfg, str) and plotly_cfg.lower() == 'auto':
            needs_plotly = ('data-pdu-plotly=' in content)
            plotly_url = (local_plotly_url if offline else 'https://cdn.plot.ly/plotly-2.35.2.min.js') if needs_plotly else None
        elif plotly_cfg == 'local':
            plotly_url = local_plotly_url
        elif plotly_cfg is True:
            plotly_url = local_plotly_url if offline else 'https://cdn.plot.ly/plotly-2.35.2.min.js'
        elif isinstance(plotly_cfg, str) and plotly_cfg:
            plotly_url = plotly_cfg
        else:
            plotly_url = None
        pwa = getattr(self.config, 'pwa', True)
        manifest_url = f'{prefix}{self.config.internal_prefix}/manifest.json' if pwa else None
        sw_url = f'{prefix}{self.config.internal_prefix}/sw.js' if pwa else None
        health_url = f'{prefix}{self.config.internal_prefix}/health'
        import os
        is_reload = bool(getattr(self.config, 'reload', False) or os.environ.get("PYDATAUI_RELOAD") == "1")
        stylesheets = list(getattr(self.config, 'stylesheets', None) or [])
        compiled_path = getattr(self.config, 'compiled_css_path', None)
        if not compiled_path and not getattr(self.config, 'debug', False) and os.path.isfile('static/app.css'):
            compiled_path = 'static/app.css'
        use_tailwind_cdn = not offline
        if compiled_path and os.path.isfile(compiled_path):
            use_tailwind_cdn = False
            compiled_url = f"{prefix}/{compiled_path.lstrip('/')}"
            if compiled_url not in stylesheets:
                stylesheets.append(compiled_url)
        from ..middleware.security import csrf_token
        session = _current_session.get()
        extra_head = getattr(self.config, 'head', '') or ''
        if head_extra:
            if isinstance(extra_head, list):
                extra_head = list(extra_head) + [head_extra]
            elif extra_head:
                extra_head = [extra_head, head_extra]
            else:
                extra_head = head_extra
        return get_base_html(
            csrf_token=csrf_token(session) if session else "",
            title=title or self.config.title,
            content=content,
            css_url=css_url,
            htmx_url=htmx_url,
            bridge_url=bridge_url,
            ws_url=ws_url,
            alpine_url=alpine_url,
            include_alpine=include_alpine,
            include_chartjs=include_chartjs,
            include_ws=include_ws,
            use_tailwind_cdn=use_tailwind_cdn,
            hx_boost=bool(getattr(self.config, 'hx_boost', True)),
            chartjs_url=chartjs_url,
            plotly_url=plotly_url,
            offline=offline,
            client_seed=client_seed,
            theme=getattr(self.config, 'theme', 'light'),
            palette=getattr(self.config, 'palette', 'zinc'),
            tailwind_config=getattr(self.config, 'tailwind_config', None),
            custom_css=getattr(self.config, 'custom_css', None),
            stylesheets=stylesheets,
            scripts=getattr(self.config, 'scripts', None) or [],
            extra_head=extra_head,
            pwa_manifest_url=manifest_url,
            pwa_sw_url=sw_url,
            live_reload=is_reload,
            health_url=health_url,
        )
        
    def render_fragment(self, page_func: Callable, state_snapshot: StateSnapshot) -> str:
        """Render just the inner content for HTMX partial updates."""
        token = _current_snapshot.set(state_snapshot)
        try:
            component = page_func()
            content = component.render(state_snapshot) if isinstance(component, Component) else str(component)
        finally:
            _current_snapshot.reset(token)
        return get_fragment_html(content)
