import json
from typing import Any, Dict, List, Optional, Union

PALETTES: Dict[str, Dict[str, Dict[str, str]]] = {
    'zinc': {
        'light': {
            '--background': '0 0% 100%',
            '--foreground': '240 10% 3.9%',
            '--card': '0 0% 100%',
            '--card-foreground': '240 10% 3.9%',
            '--primary': '240 5.9% 10%',
            '--primary-foreground': '0 0% 98%',
            '--secondary': '240 4.8% 95.9%',
            '--secondary-foreground': '240 5.9% 10%',
            '--muted': '240 4.8% 95.9%',
            '--muted-foreground': '240 3.8% 46.1%',
            '--accent': '240 4.8% 95.9%',
            '--accent-foreground': '240 5.9% 10%',
            '--destructive': '0 84.2% 60.2%',
            '--destructive-foreground': '0 0% 98%',
            '--border': '240 5.9% 90%',
            '--input': '240 5.9% 90%',
            '--ring': '240 5.9% 10%',
            '--radius': '0.5rem',
        },
        'dark': {
            '--background': '240 10% 3.9%',
            '--foreground': '0 0% 98%',
            '--card': '240 10% 3.9%',
            '--card-foreground': '0 0% 98%',
            '--primary': '0 0% 98%',
            '--primary-foreground': '240 5.9% 10%',
            '--secondary': '240 3.7% 15.9%',
            '--secondary-foreground': '0 0% 98%',
            '--muted': '240 3.7% 15.9%',
            '--muted-foreground': '240 5% 64.9%',
            '--accent': '240 3.7% 15.9%',
            '--accent-foreground': '0 0% 98%',
            '--destructive': '0 62.8% 30.6%',
            '--destructive-foreground': '0 0% 98%',
            '--border': '240 3.7% 15.9%',
            '--input': '240 3.7% 15.9%',
            '--ring': '240 4.9% 83.9%',
        }
    },
    'slate': {
        'light': {
            '--background': '0 0% 100%',
            '--foreground': '222.2 84% 4.9%',
            '--card': '0 0% 100%',
            '--card-foreground': '222.2 84% 4.9%',
            '--primary': '222.2 47.4% 11.2%',
            '--primary-foreground': '210 40% 98%',
            '--secondary': '210 40% 96.1%',
            '--secondary-foreground': '222.2 47.4% 11.2%',
            '--muted': '210 40% 96.1%',
            '--muted-foreground': '215.4 16.3% 46.9%',
            '--accent': '210 40% 96.1%',
            '--accent-foreground': '222.2 47.4% 11.2%',
            '--destructive': '0 84.2% 60.2%',
            '--destructive-foreground': '210 40% 98%',
            '--border': '214.3 31.8% 91.4%',
            '--input': '214.3 31.8% 91.4%',
            '--ring': '222.2 84% 4.9%',
            '--radius': '0.5rem',
        },
        'dark': {
            '--background': '222.2 84% 4.9%',
            '--foreground': '210 40% 98%',
            '--card': '222.2 84% 4.9%',
            '--card-foreground': '210 40% 98%',
            '--primary': '210 40% 98%',
            '--primary-foreground': '222.2 47.4% 11.2%',
            '--secondary': '217.2 32.6% 17.5%',
            '--secondary-foreground': '210 40% 98%',
            '--muted': '217.2 32.6% 17.5%',
            '--muted-foreground': '215 20.2% 65.1%',
            '--accent': '217.2 32.6% 17.5%',
            '--accent-foreground': '210 40% 98%',
            '--destructive': '0 62.8% 30.6%',
            '--destructive-foreground': '210 40% 98%',
            '--border': '217.2 32.6% 17.5%',
            '--input': '217.2 32.6% 17.5%',
            '--ring': '212.7 26.8% 83.9%',
        }
    },
    'blue': {
        'light': {
            '--background': '0 0% 100%',
            '--foreground': '222.2 84% 4.9%',
            '--card': '0 0% 100%',
            '--card-foreground': '222.2 84% 4.9%',
            '--primary': '221.2 83.2% 53.3%',
            '--primary-foreground': '210 40% 98%',
            '--secondary': '210 40% 96.1%',
            '--secondary-foreground': '222.2 47.4% 11.2%',
            '--muted': '210 40% 96.1%',
            '--muted-foreground': '215.4 16.3% 46.9%',
            '--accent': '210 40% 96.1%',
            '--accent-foreground': '222.2 47.4% 11.2%',
            '--destructive': '0 84.2% 60.2%',
            '--destructive-foreground': '210 40% 98%',
            '--border': '214.3 31.8% 91.4%',
            '--input': '214.3 31.8% 91.4%',
            '--ring': '221.2 83.2% 53.3%',
            '--radius': '0.5rem',
        },
        'dark': {
            '--background': '222.2 84% 4.9%',
            '--foreground': '210 40% 98%',
            '--card': '222.2 84% 4.9%',
            '--card-foreground': '210 40% 98%',
            '--primary': '217.2 91.2% 59.8%',
            '--primary-foreground': '222.2 47.4% 11.2%',
            '--secondary': '217.2 32.6% 17.5%',
            '--secondary-foreground': '210 40% 98%',
            '--muted': '217.2 32.6% 17.5%',
            '--muted-foreground': '215 20.2% 65.1%',
            '--accent': '217.2 32.6% 17.5%',
            '--accent-foreground': '210 40% 98%',
            '--destructive': '0 62.8% 30.6%',
            '--destructive-foreground': '210 40% 98%',
            '--border': '217.2 32.6% 17.5%',
            '--input': '217.2 32.6% 17.5%',
            '--ring': '217.2 91.2% 59.8%',
        }
    },
    'violet': {
        'light': {
            '--background': '0 0% 100%',
            '--foreground': '224 71.4% 4.1%',
            '--card': '0 0% 100%',
            '--card-foreground': '224 71.4% 4.1%',
            '--primary': '262.1 83.3% 57.8%',
            '--primary-foreground': '210 20% 98%',
            '--secondary': '220 14.3% 95.9%',
            '--secondary-foreground': '220.9 39.3% 11%',
            '--muted': '220 14.3% 95.9%',
            '--muted-foreground': '220 8.9% 46.1%',
            '--accent': '220 14.3% 95.9%',
            '--accent-foreground': '220.9 39.3% 11%',
            '--destructive': '0 84.2% 60.2%',
            '--destructive-foreground': '210 20% 98%',
            '--border': '220 13% 91%',
            '--input': '220 13% 91%',
            '--ring': '262.1 83.3% 57.8%',
            '--radius': '0.5rem',
        },
        'dark': {
            '--background': '224 71.4% 4.1%',
            '--foreground': '210 20% 98%',
            '--card': '224 71.4% 4.1%',
            '--card-foreground': '210 20% 98%',
            '--primary': '263.4 70% 50.4%',
            '--primary-foreground': '210 20% 98%',
            '--secondary': '215 27.9% 16.9%',
            '--secondary-foreground': '210 20% 98%',
            '--muted': '215 27.9% 16.9%',
            '--muted-foreground': '217.9 10.6% 64.9%',
            '--accent': '215 27.9% 16.9%',
            '--accent-foreground': '210 20% 98%',
            '--destructive': '0 62.8% 30.6%',
            '--destructive-foreground': '210 20% 98%',
            '--border': '215 27.9% 16.9%',
            '--input': '215 27.9% 16.9%',
            '--ring': '263.4 70% 50.4%',
        }
    },
    'green': {
        'light': {
            '--background': '0 0% 100%',
            '--foreground': '240 10% 3.9%',
            '--card': '0 0% 100%',
            '--card-foreground': '240 10% 3.9%',
            '--primary': '142.1 76.2% 36.3%',
            '--primary-foreground': '355.7 100% 97.3%',
            '--secondary': '240 4.8% 95.9%',
            '--secondary-foreground': '240 5.9% 10%',
            '--muted': '240 4.8% 95.9%',
            '--muted-foreground': '240 3.8% 46.1%',
            '--accent': '240 4.8% 95.9%',
            '--accent-foreground': '240 5.9% 10%',
            '--destructive': '0 84.2% 60.2%',
            '--destructive-foreground': '0 0% 98%',
            '--border': '240 5.9% 90%',
            '--input': '240 5.9% 90%',
            '--ring': '142.1 76.2% 36.3%',
            '--radius': '0.5rem',
        },
        'dark': {
            '--background': '240 10% 3.9%',
            '--foreground': '0 0% 98%',
            '--card': '240 10% 3.9%',
            '--card-foreground': '0 0% 98%',
            '--primary': '142.1 70.6% 45.3%',
            '--primary-foreground': '144.9 80.4% 10%',
            '--secondary': '240 3.7% 15.9%',
            '--secondary-foreground': '0 0% 98%',
            '--muted': '240 3.7% 15.9%',
            '--muted-foreground': '240 5% 64.9%',
            '--accent': '240 3.7% 15.9%',
            '--accent-foreground': '0 0% 98%',
            '--destructive': '0 62.8% 30.6%',
            '--destructive-foreground': '0 0% 98%',
            '--border': '240 3.7% 15.9%',
            '--input': '240 3.7% 15.9%',
            '--ring': '142.4 71.8% 29.2%',
        }
    },
    'rose': {
        'light': {
            '--background': '0 0% 100%',
            '--foreground': '240 10% 3.9%',
            '--card': '0 0% 100%',
            '--card-foreground': '240 10% 3.9%',
            '--primary': '346.8 77.2% 49.8%',
            '--primary-foreground': '355.7 100% 97.3%',
            '--secondary': '240 4.8% 95.9%',
            '--secondary-foreground': '240 5.9% 10%',
            '--muted': '240 4.8% 95.9%',
            '--muted-foreground': '240 3.8% 46.1%',
            '--accent': '240 4.8% 95.9%',
            '--accent-foreground': '240 5.9% 10%',
            '--destructive': '0 84.2% 60.2%',
            '--destructive-foreground': '0 0% 98%',
            '--border': '240 5.9% 90%',
            '--input': '240 5.9% 90%',
            '--ring': '346.8 77.2% 49.8%',
            '--radius': '0.5rem',
        },
        'dark': {
            '--background': '240 10% 3.9%',
            '--foreground': '0 0% 98%',
            '--card': '240 10% 3.9%',
            '--card-foreground': '0 0% 98%',
            '--primary': '346.8 77.2% 49.8%',
            '--primary-foreground': '355.7 100% 97.3%',
            '--secondary': '240 3.7% 15.9%',
            '--secondary-foreground': '0 0% 98%',
            '--muted': '240 3.7% 15.9%',
            '--muted-foreground': '240 5% 64.9%',
            '--accent': '240 3.7% 15.9%',
            '--accent-foreground': '0 0% 98%',
            '--destructive': '0 62.8% 30.6%',
            '--destructive-foreground': '0 0% 98%',
            '--border': '240 3.7% 15.9%',
            '--input': '240 3.7% 15.9%',
            '--ring': '346.8 77.2% 49.8%',
        }
    },
    'orange': {
        'light': {
            '--background': '0 0% 100%',
            '--foreground': '20 14.3% 4.1%',
            '--card': '0 0% 100%',
            '--card-foreground': '20 14.3% 4.1%',
            '--primary': '24.6 95% 53.1%',
            '--primary-foreground': '60 9.1% 97.8%',
            '--secondary': '60 4.8% 95.9%',
            '--secondary-foreground': '24 9.8% 10%',
            '--muted': '60 4.8% 95.9%',
            '--muted-foreground': '25 5.3% 44.7%',
            '--accent': '60 4.8% 95.9%',
            '--accent-foreground': '24 9.8% 10%',
            '--destructive': '0 84.2% 60.2%',
            '--destructive-foreground': '60 9.1% 97.8%',
            '--border': '20 5.9% 90%',
            '--input': '20 5.9% 90%',
            '--ring': '24.6 95% 53.1%',
            '--radius': '0.5rem',
        },
        'dark': {
            '--background': '20 14.3% 4.1%',
            '--foreground': '60 9.1% 97.8%',
            '--card': '20 14.3% 4.1%',
            '--card-foreground': '60 9.1% 97.8%',
            '--primary': '20.5 90.2% 48.2%',
            '--primary-foreground': '60 9.1% 97.8%',
            '--secondary': '12 6.5% 15.1%',
            '--secondary-foreground': '60 9.1% 97.8%',
            '--muted': '12 6.5% 15.1%',
            '--muted-foreground': '24 5.4% 63.9%',
            '--accent': '12 6.5% 15.1%',
            '--accent-foreground': '60 9.1% 97.8%',
            '--destructive': '0 62.8% 30.6%',
            '--destructive-foreground': '60 9.1% 97.8%',
            '--border': '12 6.5% 15.1%',
            '--input': '12 6.5% 15.1%',
            '--ring': '20.5 90.2% 48.2%',
        }
    }
}
PALETTES['emerald'] = PALETTES['green']

from ..styling.theme import (
    CURATED_THEMES as _CURATED_THEMES,
    preset_to_shadcn_palette as _preset_to_shadcn,
    build_surface_style_css as _build_surface_style_css,
)

for _t_name, _t_spec in _CURATED_THEMES.items():
    PALETTES[_t_name] = _preset_to_shadcn(_t_spec)

_EXTRA_TAILWIND_COLORS = {
    'stone': {'primary': '#1c1917', 'accent': '#78716c', 'light_bg': '#fafaf9', 'dark_bg': '#0c0a09', 'dark_card': '#1c1917'},
    'neutral': {'primary': '#171717', 'accent': '#737373', 'light_bg': '#fafafa', 'dark_bg': '#0a0a0a', 'dark_card': '#171717'},
    'gray': {'primary': '#111827', 'accent': '#6b7280', 'light_bg': '#f9fafb', 'dark_bg': '#0d1117', 'dark_card': '#161b22'},
    'teal': {'primary': '#0d9488', 'accent': '#2dd4bf', 'light_bg': '#f0fdfa', 'dark_bg': '#031716', 'dark_card': '#062b29'},
    'cyan': {'primary': '#0891b2', 'accent': '#22d3ee', 'light_bg': '#ecfeff', 'dark_bg': '#04161a', 'dark_card': '#082830'},
    'indigo': {'primary': '#4f46e5', 'accent': '#818cf8', 'light_bg': '#eef2ff', 'dark_bg': '#0b0c1e', 'dark_card': '#141738'},
    'purple': {'primary': '#9333ea', 'accent': '#c084fc', 'light_bg': '#faf5ff', 'dark_bg': '#0e071c', 'dark_card': '#1a1033'},
    'fuchsia': {'primary': '#c026d3', 'accent': '#e879f9', 'light_bg': '#fdf4ff', 'dark_bg': '#18071a', 'dark_card': '#2e0e33'},
    'pink': {'primary': '#db2777', 'accent': '#f472b6', 'light_bg': '#fdf2f8', 'dark_bg': '#1a0712', 'dark_card': '#300e23'},
    'red': {'primary': '#dc2626', 'accent': '#f87171', 'light_bg': '#fef2f2', 'dark_bg': '#1c0606', 'dark_card': '#300a0a'},
    'amber': {'primary': '#d97706', 'accent': '#fbbf24', 'light_bg': '#fffbeb', 'dark_bg': '#180e03', 'dark_card': '#291805'},
    'yellow': {'primary': '#ca8a04', 'accent': '#fde047', 'light_bg': '#fefce8', 'dark_bg': '#171403', 'dark_card': '#2b2505'},
}
for _tw_name, _tw_spec in _EXTRA_TAILWIND_COLORS.items():
    if _tw_name not in PALETTES:
        PALETTES[_tw_name] = _preset_to_shadcn(_tw_spec)


def _build_css_variables(palette_name: str) -> str:
    clean_name = str(palette_name or 'zinc').lower()
    palette = PALETTES.get(clean_name, PALETTES['zinc'])
    light_vars = "\n        ".join(f"{k}: {v};" for k, v in palette['light'].items())
    dark_vars = "\n        ".join(f"{k}: {v};" for k, v in palette['dark'].items())
    surface_css = _build_surface_style_css(clean_name)
    return f"""
        :root, [data-theme='light'] {{
        {light_vars}
        }}
        .dark, [data-theme='dark'] {{
        {dark_vars}
        }}
        {surface_css}
    """


def get_base_html(
    title: str,
    content: str,
    css_url: str,
    htmx_url: str = '/_pdu/static/htmx.min.js',
    htmx_version: str = '1.9.12',
    theme: str = 'light',
    palette: str = 'zinc',
    tailwind_config: Optional[Dict[str, Any]] = None,
    custom_css: Optional[str] = None,
    stylesheets: Optional[List[str]] = None,
    scripts: Optional[List[str]] = None,
    extra_head: Union[str, List[str]] = '',
    extra_body: str = '',
    csrf_token: str = "",
    pwa_manifest_url: Optional[str] = None,
    pwa_sw_url: Optional[str] = None,
    live_reload: bool = False,
    health_url: str = '/_pdu/health',
    bridge_url: Optional[str] = None,
    ws_url: Optional[str] = None,
    alpine_url: Optional[str] = None,
    alpine_version: str = '3.14.8',
    include_alpine: bool = True,
    include_chartjs: bool = True,
    include_ws: bool = True,
    use_tailwind_cdn: Optional[bool] = None,
    hx_boost: bool = True,
    chartjs_url: Optional[str] = None,
    plotly_url: Optional[str] = None,
    offline: bool = False,
    client_seed: Optional[Dict[str, Any]] = None,
    inline_css_block: str = '',
    font_head_html: str = '',
    view_transitions: bool = False,
    lang: str = 'en',
    loading_bar: bool = True,
) -> str:
    """Generate the full HTML shell with HTMX, Alpine.js, Tailwind, and theme customization."""
    if bridge_url is None:
        if '/static/' in htmx_url:
            static_base = htmx_url.split('/static/')[0]
            bridge_url = f"{static_base}/static/js/pdu-bridge.js"
        else:
            bridge_url = '/_pdu/static/js/pdu-bridge.js'

    if ws_url is None:
        if '/static/' in htmx_url:
            static_base = htmx_url.split('/static/')[0]
            ws_url = f"{static_base}/static/js/htmx-ws.js"
        else:
            ws_url = '/_pdu/static/js/htmx-ws.js'

    if alpine_url is None:
        if '/static/' in htmx_url:
            static_base = htmx_url.split('/static/')[0]
            alpine_url = f"{static_base}/static/js/alpine.min.js"
        else:
            alpine_url = '/_pdu/static/js/alpine.min.js'

    if chartjs_url is None:
        if '/static/' in htmx_url:
            static_base = htmx_url.split('/static/')[0]
            chartjs_url = f"{static_base}/static/js/chart.umd.min.js"
        else:
            chartjs_url = '/_pdu/static/js/chart.umd.min.js'

    theme_lower = theme.lower().strip()
    theme_class = 'dark' if theme_lower == 'dark' else ''

    # Synchronous <head> theme restoration prevents FOUC when theme_toggle() persists pdu-theme
    is_auto_theme = 'true' if theme_lower in ('auto', 'system') else 'false'
    default_dark = 'true' if theme_lower == 'dark' else 'false'
    system_theme_script = f"""<script>(function(){{try{{var s=localStorage.getItem('pdu-theme');var dark=s==='dark'||(!s&&( {default_dark}||({is_auto_theme}&&window.matchMedia&&window.matchMedia('(prefers-color-scheme: dark)').matches)));var el=document.documentElement;if(s==='light'){{el.classList.remove('dark');el.setAttribute('data-theme','light');}}else if(dark){{el.classList.add('dark');el.setAttribute('data-theme','dark');}}}}catch(e){{}}}})();</script>"""

    # Tailwind configuration
    base_tw_config = {
        'darkMode': 'class',
        'theme': {
            'extend': {
                'colors': {
                    'border': 'hsl(var(--border))',
                    'input': 'hsl(var(--input))',
                    'ring': 'hsl(var(--ring))',
                    'background': 'hsl(var(--background))',
                    'foreground': 'hsl(var(--foreground))',
                    'primary': {
                        'DEFAULT': 'hsl(var(--primary))',
                        'foreground': 'hsl(var(--primary-foreground))',
                    },
                    'secondary': {
                        'DEFAULT': 'hsl(var(--secondary))',
                        'foreground': 'hsl(var(--secondary-foreground))',
                    },
                    'destructive': {
                        'DEFAULT': 'hsl(var(--destructive))',
                        'foreground': 'hsl(var(--destructive-foreground))',
                    },
                    'muted': {
                        'DEFAULT': 'hsl(var(--muted))',
                        'foreground': 'hsl(var(--muted-foreground))',
                    },
                    'accent': {
                        'DEFAULT': 'hsl(var(--accent))',
                        'foreground': 'hsl(var(--accent-foreground))',
                    },
                    'card': {
                        'DEFAULT': 'hsl(var(--card))',
                        'foreground': 'hsl(var(--card-foreground))',
                    },
                },
                'borderRadius': {
                    'lg': 'var(--radius)',
                    'md': 'calc(var(--radius) - 2px)',
                    'sm': 'calc(var(--radius) - 4px)',
                },
            },
        },
    }

    if tailwind_config and isinstance(tailwind_config, dict):
        # Deep merge theme extensions
        if 'theme' in tailwind_config:
            if 'extend' in tailwind_config['theme']:
                base_tw_config['theme']['extend'].update(tailwind_config['theme']['extend'])
            for tk, tv in tailwind_config['theme'].items():
                if tk != 'extend':
                    base_tw_config['theme'][tk] = tv
        for k, v in tailwind_config.items():
            if k != 'theme':
                base_tw_config[k] = v

    tw_config_json = json.dumps(base_tw_config)
    css_variables = _build_css_variables(palette)
    user_css_block = f"\n/* Custom CSS */\n{custom_css}\n" if custom_css else ""

    # Extra stylesheets
    stylesheets_html = ""
    if stylesheets:
        stylesheets_html = "\n".join(f'<link rel="stylesheet" href="{sheet}">' for sheet in stylesheets)

    # Extra scripts
    scripts_html = ""
    if scripts:
        scripts_html = "\n".join(f'<script src="{sc}"></script>' for sc in scripts)

    # Extra head
    if isinstance(extra_head, (list, tuple)):
        extra_head_str = "\n".join(str(item) for item in extra_head)
    else:
        extra_head_str = str(extra_head or '')

    # PWA & Mobile meta tags
    pwa_meta_tags = ""
    if pwa_manifest_url:
        pwa_meta_tags = f'''    <!-- Mobile PWA & Native Webview Shell Capabilities -->
    <meta name="apple-mobile-web-app-capable" content="yes">
    <meta name="apple-mobile-web-app-status-bar-style" content="black-translucent">
    <meta name="apple-mobile-web-app-title" content="{title}">
    <meta name="mobile-web-app-capable" content="yes">
    <meta name="theme-color" content="#09090b">
    <link rel="manifest" href="{pwa_manifest_url}">
'''

    # PWA Service Worker registration script
    pwa_sw_script = ""
    if pwa_sw_url:
        pwa_sw_script = f'''    <script>
        if ('serviceWorker' in navigator && window.location.protocol.startsWith('http')) {{
            window.addEventListener('load', () => {{
                navigator.serviceWorker.register('{pwa_sw_url}').catch(() => {{}});
            }});
        }}
    </script>
'''

    live_reload_script = ""
    if live_reload:
        live_reload_script = f'''    <!-- PyDataUI Dev Auto-Reload Watcher -->
    <script>
        (function() {{
            let currentBootId = null;
            let initial = true;
            let isReconnecting = false;
            async function pingHealth() {{
                try {{
                    const r = await fetch('{health_url}', {{ cache: 'no-store' }});
                    if (r.ok) {{
                        const d = await r.json();
                        if (initial) {{
                            currentBootId = d.boot_id;
                            initial = false;
                        }} else if (d.boot_id && d.boot_id !== currentBootId) {{
                            if (!window.__pduReloading) {{
                                window.__pduReloading = true;
                                window.location.reload();
                            }}
                        }} else if (isReconnecting) {{
                            isReconnecting = false;
                            if (!window.__pduReloading) {{
                                window.__pduReloading = true;
                                window.location.reload();
                            }}
                        }}
                    }}
                }} catch (e) {{
                    isReconnecting = true;
                }}
            }}
            if (window.__pduLiveReloadTimer) {{
                clearInterval(window.__pduLiveReloadTimer);
            }}
            window.__pduLiveReloadTimer = setInterval(pingHealth, 600);
        }})();
    </script>
'''

    plotly_script = f'    <!-- Plotly.js (loaded once) -->\n    <script src="{plotly_url}" defer></script>\n' if plotly_url else ""
    safe_seed_json = json.dumps(client_seed or {}, default=str).replace("</", "<\\/")
    client_seed_tag = f'<script type="application/json" id="pdu-client-seed">{safe_seed_json}</script>'
    enable_tw_cdn = (not offline) if use_tailwind_cdn is None else bool(use_tailwind_cdn)
    tailwind_tags = "" if not enable_tw_cdn else f'''    <!-- Tailwind CSS Play CDN -->
    <script src="https://cdn.tailwindcss.com"></script>
    <script>
        if (window.tailwind) {{
            tailwind.config = {tw_config_json};
        }}
    </script>'''
    htmx_err = "" if offline else f' onerror="this.onerror=null;this.src=\'https://cdn.jsdelivr.net/npm/htmx.org@{htmx_version}/dist/htmx.min.js\'"'
    ws_err = "" if offline else f' onerror="this.onerror=null;this.src=\'https://cdn.jsdelivr.net/npm/htmx.org@{htmx_version}/dist/ext/ws.js\'"'
    chartjs_err = "" if offline else ' onerror="this.onerror=null;this.src=\'https://cdn.jsdelivr.net/npm/chart.js@4.4.7/dist/chart.umd.min.js\'"'
    alpine_err = "" if offline else f' onerror="this.onerror=null;this.src=\'https://cdn.jsdelivr.net/npm/alpinejs@{alpine_version}/dist/cdn.min.js\'"'
    ws_script = (
        f'    <!-- HTMX WebSocket Extension -->\n    <script src="{ws_url}"{ws_err}></script>\n'
        if include_ws else ""
    )
    chartjs_script = (
        f'    <!-- Chart.js 4.4 (local offline bundle) -->\n    <script src="{chartjs_url}"{chartjs_err}></script>\n'
        if include_chartjs else ""
    )
    alpine_script = (
        f'    <!-- Alpine.js Hybrid Client Runtime -->\n'
        f'    <script defer src="{alpine_url}"{alpine_err}></script>\n'
        if include_alpine else ""
    )
    boost_attr = ' hx-boost="true"' if hx_boost else ''
    vt_css = '@view-transition { navigation: auto; }' if view_transitions else ''
    vt_script = (
        '\n    <script>if (window.htmx && window.htmx.config) { window.htmx.config.globalViewTransitions = true; }</script>'
        if view_transitions else ''
    )
    css_link_or_inline = (
        f'<style data-pdu-critical="1">\n{inline_css_block}\n    </style>'
        if inline_css_block else f'<link rel="stylesheet" href="{css_url}">'
    )
    safe_lang = ''.join(c for c in str(lang or 'en') if c.isalnum() or c in ('-', '_')) or 'en'
    loader_css = (
        '\n        #pdu-top-loader { position: fixed; top: 0; left: 0; width: 0%; height: 3px; z-index: 99999; pointer-events: none; opacity: 0; '
        'background: linear-gradient(90deg, hsl(var(--primary, 221 83% 53%)), color-mix(in srgb, hsl(var(--primary, 221 83% 53%)) 68%, white), hsl(var(--primary, 221 83% 53%))); '
        'background-size: 200% 100%; box-shadow: 0 0 8px hsl(var(--primary, 221 83% 53%) / 0.45); '
        'transition: width 180ms ease-out, opacity 220ms ease-in; animation: pdu-loader-shimmer 1.1s linear infinite; }\n'
        '        #pdu-top-loader.active { opacity: 1; }\n'
        '        @keyframes pdu-loader-shimmer { 0% { background-position: 100% 0; } 100% { background-position: -100% 0; } }'
        if loading_bar else ''
    )
    loader_div = '<div id="pdu-top-loader" aria-hidden="true"></div>\n    ' if loading_bar else ''

    return f'''<!DOCTYPE html>
<html lang="{safe_lang}" class="{theme_class}">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no, viewport-fit=cover">
    <meta name="pdu-csrf-token" content="{csrf_token}">
    <title>{title}</title>
    {pwa_meta_tags}
    {system_theme_script}
{tailwind_tags}
    {font_head_html}
    <!-- PyDataUI Base CSS (loaded before theme tokens so custom palettes win cascade) -->
    {css_link_or_inline}
    {stylesheets_html}
    <style>
        {css_variables}
        {vt_css}
        * {{ border-color: hsl(var(--border)); }}
        body {{ background-color: hsl(var(--background)); color: hsl(var(--foreground)); font-family: var(--pdu-font-body, var(--pdu-font-sans, Inter, ui-sans-serif, system-ui, sans-serif)); }}
        h1, h2, h3, .pdu-card-title {{ font-family: var(--pdu-font-heading, inherit); letter-spacing: var(--pdu-heading-tracking, normal); }}
        [x-cloak] {{ display: none !important; }}
        .htmx-indicator {{ opacity: 0; transition: opacity 200ms ease-in; }}
        .htmx-request .htmx-indicator {{ opacity: 1; }}
        .htmx-request.htmx-indicator {{ opacity: 1; }}{loader_css}
        {user_css_block}
    </style>
    <!-- HTMX -->
    <script src="{htmx_url}"{htmx_err}></script>{vt_script}
{ws_script}{chartjs_script}{plotly_script}    {extra_head_str}
</head>
<body class="min-h-screen"{boost_attr} hx-headers='{json.dumps({"X-CSRF-Token": csrf_token})}'>
    {loader_div}<div id="pdu-root" class="min-h-screen">
        {content}
    </div>
    {client_seed_tag}
    <!-- PyDataUI Client Bridge -->
    <script src="{bridge_url}"></script>
{alpine_script}    {scripts_html}
    {pwa_sw_script}
    {extra_body}
    {live_reload_script}
</body>
</html>'''


def get_fragment_html(content: str) -> str:
    """Generate HTML fragment for HTMX partial updates."""
    return content
