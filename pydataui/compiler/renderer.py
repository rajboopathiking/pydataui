from typing import Callable, Optional
from ..config import AppConfig
from ..types import StateSnapshot
from .templates import get_base_html, get_fragment_html
from ..components.base import Component
from ..state import _current_snapshot, _current_session, _priority_image_preloads, _emit_partial_binds, _partial_bind_seq
from ..utils import escape_html

class Renderer:
    """Renders component trees to HTML."""
    def __init__(self, config: AppConfig):
        self.config = config
        
    def render_page(self, page_func: Callable, state_snapshot: StateSnapshot, title: Optional[str] = None, head_extra: str = "") -> str:
        """Render a full page: call page_func, get component tree, render to HTML, wrap in shell."""
        token = _current_snapshot.set(state_snapshot)
        priority_imgs: list = []
        tok_img = _priority_image_preloads.set(priority_imgs)
        is_partial = bool(getattr(self.config, 'partial_re_render', False))
        tok_partial = _emit_partial_binds.set(is_partial)
        tok_seq = _partial_bind_seq.set({} if is_partial else None)
        try:
            component = page_func()
            content = component.render(state_snapshot) if isinstance(component, Component) else str(component)
        finally:
            _partial_bind_seq.reset(tok_seq)
            _emit_partial_binds.reset(tok_partial)
            _priority_image_preloads.reset(tok_img)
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
            client_seed = get_client_seed(rendered_html=content)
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
        from pathlib import Path
        is_reload = bool(getattr(self.config, 'reload', False) or os.environ.get("PYDATAUI_RELOAD") == "1")
        stylesheets = list(getattr(self.config, 'stylesheets', None) or [])
        compiled_path = getattr(self.config, 'compiled_css_path', None)
        app_file_env = os.environ.get("PYDATAUI_APP_FILE", "")
        candidate_css = ["static/app.css"]
        if app_file_env:
            candidate_css.append(os.path.join(os.path.dirname(app_file_env), "static", "app.css"))
        if getattr(self.config, "static_dir", None):
            candidate_css.append(os.path.join(str(self.config.static_dir), "app.css"))
        if not compiled_path and not getattr(self.config, 'debug', False):
            for cand in candidate_css:
                if cand and os.path.isfile(cand):
                    compiled_path = cand
                    break
        tw_cfg = getattr(self.config, 'tailwind_cdn', 'auto')
        if tw_cfg is False or (isinstance(tw_cfg, str) and tw_cfg.strip().lower() in ('false', 'off', '0', 'none')):
            use_tailwind_cdn = False
        else:
            use_tailwind_cdn = not offline
        inline_css_block = ''
        if compiled_path and os.path.isfile(compiled_path):
            use_tailwind_cdn = False
            if getattr(self.config, 'inline_css', False):
                try:
                    inline_css_block = Path(compiled_path).read_text(encoding='utf-8', errors='ignore')
                except OSError:
                    inline_css_block = ''
            else:
                rel_name = os.path.basename(compiled_path)
                compiled_url = f"{prefix}/static/{rel_name}" if not compiled_path.startswith('static/') else f"{prefix}/{compiled_path.lstrip('/')}"
                if compiled_url not in stylesheets:
                    stylesheets.append(compiled_url)
        elif getattr(self.config, 'inline_css', False):
            pkg_css = Path(__file__).resolve().parent.parent / "styling" / "css" / "pydataui.css"
            if pkg_css.is_file():
                try:
                    inline_css_block = pkg_css.read_text(encoding='utf-8', errors='ignore')
                except OSError:
                    pass

        font_head_parts = []
        fonts_cfg = list(getattr(self.config, 'fonts', None) or ())
        if fonts_cfg:
            families = []
            font_css_rules = []
            for fspec in fonts_cfg:
                if isinstance(fspec, dict):
                    fam = str(fspec.get('family') or '').strip()
                    if not fam:
                        continue
                    families.append(f"'{fam}'" if ' ' in fam else fam)
                    src_url = fspec.get('src')
                    display = fspec.get('display', 'swap')
                    if src_url:
                        prefixed_src = f"{prefix}{src_url}" if str(src_url).startswith('/') and prefix else str(src_url)
                        font_head_parts.append(f'<link rel="preload" href="{prefixed_src}" as="font" crossorigin>')
                        font_css_rules.append(
                            f"@font-face {{ font-family: '{fam}'; src: url('{prefixed_src}'); font-display: {display}; }}"
                        )
            if families:
                font_css_rules.append(f":root {{ --pdu-font-sans: {', '.join(families)}, ui-sans-serif, system-ui, sans-serif; }}")
            if font_css_rules:
                font_head_parts.append(f"<style>{' '.join(font_css_rules)}</style>")
        font_head_html = '\n    '.join(font_head_parts)

        from ..state import _current_locale
        active_lang = _current_locale.get() or getattr(self.config, 'default_locale', 'en') or 'en'
        from ..middleware.security import csrf_token
        session = _current_session.get()
        preload_tags = []
        seen_preloads = set()
        for img_info in priority_imgs[:4]:
            href = img_info.get('href')
            if not href or href in seen_preloads:
                continue
            seen_preloads.add(href)
            ss_attr = f' imagesrcset="{escape_html(img_info["srcset"])}"' if img_info.get('srcset') else ''
            sz_attr = f' imagesizes="{escape_html(img_info["sizes"])}"' if img_info.get('sizes') else ''
            preload_tags.append(f'<link rel="preload" as="image" href="{escape_html(href)}"{ss_attr}{sz_attr} fetchpriority="high" />')
        extra_head = getattr(self.config, 'head', '') or ''
        all_head_parts = [extra_head] if extra_head else []
        if getattr(self.config, 'offline_queue', False):
            all_head_parts.append(
                f'<meta name="pdu-offline-queue" content="1" />'
                f'<meta name="pdu-internal-prefix" content="{escape_html(prefix + self.config.internal_prefix)}" />'
            )
        loading_bar_enabled = bool(getattr(self.config, 'loading_bar', True))
        dom_morph_enabled = bool(getattr(self.config, 'dom_morph', True))
        instant_nav_enabled = bool(getattr(self.config, 'instant_nav', True))
        client_inspector_enabled = bool(getattr(self.config, 'client_inspector', False))
        view_transitions_enabled = bool(getattr(self.config, 'view_transitions', False))
        all_head_parts.append(f'<meta name="pdu-loading-bar" content="{"1" if loading_bar_enabled else "0"}" />')
        all_head_parts.append(f'<meta name="pdu-dom-morph" content="{"1" if dom_morph_enabled else "0"}" />')
        all_head_parts.append(f'<meta name="pdu-instant-nav" content="{"1" if instant_nav_enabled else "0"}" />')
        all_head_parts.append(f'<meta name="pdu-client-inspector" content="{"1" if client_inspector_enabled else "0"}" />')
        all_head_parts.append(f'<meta name="pdu-view-transitions" content="{"1" if view_transitions_enabled else "0"}" />')
        if preload_tags:
            all_head_parts.extend(preload_tags)
        if head_extra:
            all_head_parts.append(head_extra)
        if isinstance(extra_head, list):
            extra_head = list(extra_head) + preload_tags + ([head_extra] if head_extra else [])
        elif len(all_head_parts) == 1:
            extra_head = all_head_parts[0]
        elif all_head_parts:
            extra_head = '\n'.join(str(p) for p in all_head_parts)
        else:
            extra_head = ''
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
            inline_css_block=inline_css_block,
            font_head_html=font_head_html,
            view_transitions=bool(getattr(self.config, 'view_transitions', False)),
            lang=active_lang,
            loading_bar=loading_bar_enabled,
        )
        
    def render_fragment(self, page_func: Callable, state_snapshot: StateSnapshot) -> str:
        """Render just the inner content for HTMX partial updates."""
        token = _current_snapshot.set(state_snapshot)
        is_partial = bool(getattr(self.config, 'partial_re_render', False))
        tok_partial = _emit_partial_binds.set(is_partial)
        tok_seq = _partial_bind_seq.set({} if is_partial else None)
        try:
            component = page_func()
            content = component.render(state_snapshot) if isinstance(component, Component) else str(component)
        finally:
            _partial_bind_seq.reset(tok_seq)
            _emit_partial_binds.reset(tok_partial)
            _current_snapshot.reset(token)
        return get_fragment_html(content)
