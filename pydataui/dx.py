"""
Streamlit-Grade Developer Experience (DX) Engine for PyDataUI.

Enables zero-boilerplate, procedural Python app development for rapid prototyping
and enterprise internal tooling, backed by PyDataUI's high-performance ASGI runtime,
SSR HTMX surgical DOM swaps, session isolation, and automatic FastAPI REST engines.

Usage::

    import pydataui as pdu
    import pandas as pd

    pdu.set_page_config(title="AI & Sales Intelligence", layout="wide", theme="zinc")

    with pdu.sidebar():
        pdu.title("Controls")
        model = pdu.selectbox("Model", ["Llama-3", "GPT-4o", "DeepSeek-R1"])
        temp = pdu.slider("Temperature", 0.0, 1.0, 0.7)
        pdu.theme_toggle()

    col1, col2, col3 = pdu.columns([1, 1, 1])
    with col1:
        pdu.metric("Active Sessions", "1,420", delta="+8.2%")
    with col2:
        pdu.metric("Inference Latency", "14ms", delta="-3.1ms")
    with col3:
        pdu.metric("Throughput", "4,800 req/s", delta="+12%")

    tab1, tab2 = pdu.tabs(["Data Explorer", "Agent Chat"])
    with tab1:
        df = pd.DataFrame({"Revenue": [100, 150, 220], "Cost": [60, 80, 110]})
        pdu.write(df)
        pdu.line_chart(df)

    with tab2:
        with pdu.chat_message("assistant"):
            pdu.write("Hello! How can I assist your team today?")
        pdu.chat_input("Ask a question...")

    if __name__ == "__main__":
        pdu.run(share=True)
"""
from __future__ import annotations

import base64
from contextlib import contextmanager
from contextvars import ContextVar
import copy
import functools
import hashlib
import html as _html_mod
import inspect
import io
import json as _json_mod
import os
import re
import time
from typing import Any, Callable, Dict, List, Optional, Tuple, Union

from .app import App
from .components.advanced import Chat, CodeEditor, Markdown
from .components.base import Component, RawHtml
from .components.charts import Chart, Sparkline
from .components.data_display import Badge, DataTable, KeyValue, Stat, Table, Tooltip
from .components.media import Image, Video, Audio, Icon
from .components.navigation import Navbar, Breadcrumb, Tabs, Tab, NavLink, Sidebar
from .components.overlay import Popover, Modal, Drawer, Dropdown
from .components.data_science import DataFrameTable, JSONViewer, MetricCard, PlotlyChart, VirtualTable
from .components.feedback import Alert, Progress, Spinner, Toast
from .components.forms import (
    Button,
    Checkbox,
    FileUpload,
    Input,
    Radio,
    Select,
    Slider,
    Switch,
    TextArea,
)
from .components.layout import Box, Card, Col, Container, Divider, HStack, Row, VStack, Flex, Grid, Spacer
from .components.typography import Code, Heading, Paragraph, Text
from .responses import HTMLResponse, RedirectResponse, Response
from .state import EventHandler, ProceduralState, State, _is_event_handling, reactive_state, state
from .utils import escape_html, generate_id
from .channels import channel, broadcast, default_hub


# ============================================================================
# Dynamic Callback Host State
# ============================================================================

class ActionState(State):
    """Dynamic action state hosting procedural DX Python callbacks."""
    pass


_callbacks: Dict[str, Callable] = {}
_default_app: Optional[App] = None
_default_page_components: List[Component] = []
_sidebar_components: List[Component] = []
_container_stack: List[List[Component]] = []
_active_container_stack: ContextVar[Optional[List[List[Component]]]] = ContextVar("_active_container_stack", default=None)
_active_page_sidebar: ContextVar[Optional[List[Component]]] = ContextVar("_active_page_sidebar", default=None)
_active_fragment_target: ContextVar[Optional[str]] = ContextVar("_active_fragment_target", default=None)
_active_stream_slots: ContextVar[Optional[List[Tuple[str, Callable]]]] = ContextVar("_active_stream_slots", default=None)
_client_seed_state: Dict[str, Any] = {}
_active_form_stack: List[Any] = []


def _get_container_stack() -> List[List[Component]]:
    """Retrieve the isolated container context stack for current async request, falling back to global."""
    stack = _active_container_stack.get()
    if stack is None:
        return _container_stack
    return stack

_page_config: Dict[str, Any] = {
    "title": "PyDataUI App",
    "layout": "centered",  # "centered" or "wide"
    "theme": "zinc",
    "dark_mode": True,
}

# 20 Official Built-in Color Presets (all standard Shadcn / Tailwind palettes)
# Developers are NEVER limited to these: custom hex colors or full dict palettes are supported.
THEME_PRESETS: Dict[str, Dict[str, str]] = {
    "zinc": {
        "primary": "#18181b", "primary_hover": "#27272a", "accent": "#71717a",
        "dark_bg": "#09090b", "dark_card": "#18181b", "dark_sidebar": "#121215", "dark_border": "#27272a",
        "dark_text": "#f4f4f5", "dark_muted": "#a1a1aa", "dark_input": "#18181b",
        "light_bg": "#fafafa", "light_card": "#ffffff", "light_sidebar": "#f4f4f5", "light_border": "#e4e4e7",
        "light_text": "#09090b", "light_muted": "#71717a", "light_input": "#ffffff",
    },
    "slate": {
        "primary": "#0f172a", "primary_hover": "#1e293b", "accent": "#64748b",
        "dark_bg": "#0b0f19", "dark_card": "#131b2e", "dark_sidebar": "#0f172a", "dark_border": "#1e293b",
        "dark_text": "#f8fafc", "dark_muted": "#94a3b8", "dark_input": "#131b2e",
        "light_bg": "#f8fafc", "light_card": "#ffffff", "light_sidebar": "#f1f5f9", "light_border": "#e2e8f0",
        "light_text": "#0f172a", "light_muted": "#64748b", "light_input": "#ffffff",
    },
    "stone": {
        "primary": "#1c1917", "primary_hover": "#292524", "accent": "#78716c",
        "dark_bg": "#0c0a09", "dark_card": "#1c1917", "dark_sidebar": "#171412", "dark_border": "#292524",
        "dark_text": "#fafaf9", "dark_muted": "#a8a29e", "dark_input": "#1c1917",
        "light_bg": "#fafaf9", "light_card": "#ffffff", "light_sidebar": "#f5f5f4", "light_border": "#e7e5e4",
        "light_text": "#1c1917", "light_muted": "#78716c", "light_input": "#ffffff",
    },
    "neutral": {
        "primary": "#171717", "primary_hover": "#262626", "accent": "#737373",
        "dark_bg": "#0a0a0a", "dark_card": "#171717", "dark_sidebar": "#121212", "dark_border": "#262626",
        "dark_text": "#fafafa", "dark_muted": "#a3a3a3", "dark_input": "#171717",
        "light_bg": "#fafafa", "light_card": "#ffffff", "light_sidebar": "#f5f5f5", "light_border": "#e5e5e5",
        "light_text": "#171717", "light_muted": "#737373", "light_input": "#ffffff",
    },
    "gray": {
        "primary": "#111827", "primary_hover": "#1f2937", "accent": "#6b7280",
        "dark_bg": "#0d1117", "dark_card": "#161b22", "dark_sidebar": "#11161d", "dark_border": "#30363d",
        "dark_text": "#f9fafb", "dark_muted": "#9ca3af", "dark_input": "#161b22",
        "light_bg": "#f9fafb", "light_card": "#ffffff", "light_sidebar": "#f3f4f6", "light_border": "#e5e7eb",
        "light_text": "#111827", "light_muted": "#6b7280", "light_input": "#ffffff",
    },
    "emerald": {
        "primary": "#059669", "primary_hover": "#10b981", "accent": "#34d399",
        "dark_bg": "#021a12", "dark_card": "#042a1f", "dark_sidebar": "#03251b", "dark_border": "#065f46",
        "dark_text": "#ecfdf5", "dark_muted": "#6ee7b7", "dark_input": "#064e3b",
        "light_bg": "#f0fdf4", "light_card": "#ffffff", "light_sidebar": "#ecfdf5", "light_border": "#a7f3d0",
        "light_text": "#064e3b", "light_muted": "#047857", "light_input": "#ffffff",
    },
    "green": {
        "primary": "#16a34a", "primary_hover": "#22c55e", "accent": "#4ade80",
        "dark_bg": "#041708", "dark_card": "#082b0f", "dark_sidebar": "#06210b", "dark_border": "#0d521e",
        "dark_text": "#f0fdf4", "dark_muted": "#86efac", "dark_input": "#0c3d16",
        "light_bg": "#f0fdf4", "light_card": "#ffffff", "light_sidebar": "#dcfce7", "light_border": "#bbf7d0",
        "light_text": "#14532d", "light_muted": "#15803d", "light_input": "#ffffff",
    },
    "teal": {
        "primary": "#0d9488", "primary_hover": "#14b8a6", "accent": "#2dd4bf",
        "dark_bg": "#031716", "dark_card": "#062b29", "dark_sidebar": "#04201f", "dark_border": "#0d524e",
        "dark_text": "#f0fdfa", "dark_muted": "#5eead4", "dark_input": "#093d3a",
        "light_bg": "#f0fdfa", "light_card": "#ffffff", "light_sidebar": "#ccfbf1", "light_border": "#99f6e4",
        "light_text": "#115e59", "light_muted": "#0f766e", "light_input": "#ffffff",
    },
    "cyan": {
        "primary": "#0891b2", "primary_hover": "#06b6d4", "accent": "#22d3ee",
        "dark_bg": "#04161a", "dark_card": "#082830", "dark_sidebar": "#051f26", "dark_border": "#0e4856",
        "dark_text": "#ecfeff", "dark_muted": "#67e8f9", "dark_input": "#0c3742",
        "light_bg": "#ecfeff", "light_card": "#ffffff", "light_sidebar": "#cffafe", "light_border": "#a5f3fc",
        "light_text": "#155e75", "light_muted": "#0e7490", "light_input": "#ffffff",
    },
    "blue": {
        "primary": "#2563eb", "primary_hover": "#3b82f6", "accent": "#60a5fa",
        "dark_bg": "#0b1120", "dark_card": "#111d38", "dark_sidebar": "#0e172e", "dark_border": "#1e3a8a",
        "dark_text": "#eff6ff", "dark_muted": "#93c5fd", "dark_input": "#162447",
        "light_bg": "#eff6ff", "light_card": "#ffffff", "light_sidebar": "#dbeafe", "light_border": "#bfdbfe",
        "light_text": "#1e3a8a", "light_muted": "#1d4ed8", "light_input": "#ffffff",
    },
    "indigo": {
        "primary": "#4f46e5", "primary_hover": "#6366f1", "accent": "#818cf8",
        "dark_bg": "#0b0c1e", "dark_card": "#141738", "dark_sidebar": "#0e1029", "dark_border": "#2e3878",
        "dark_text": "#eef2ff", "dark_muted": "#a5b4fc", "dark_input": "#1c204d",
        "light_bg": "#eef2ff", "light_card": "#ffffff", "light_sidebar": "#e0e7ff", "light_border": "#c7d2fe",
        "light_text": "#312e81", "light_muted": "#4338ca", "light_input": "#ffffff",
    },
    "violet": {
        "primary": "#7c3aed", "primary_hover": "#8b5cf6", "accent": "#a78bfa",
        "dark_bg": "#0b0a16", "dark_card": "#140f2b", "dark_sidebar": "#110e24", "dark_border": "#3b2d6e",
        "dark_text": "#f5f3ff", "dark_muted": "#c4b5fd", "dark_input": "#1e183d",
        "light_bg": "#faf5ff", "light_card": "#ffffff", "light_sidebar": "#f3e8ff", "light_border": "#e9d5ff",
        "light_text": "#4c1d95", "light_muted": "#6d28d9", "light_input": "#ffffff",
    },
    "purple": {
        "primary": "#9333ea", "primary_hover": "#a855f7", "accent": "#c084fc",
        "dark_bg": "#0e071c", "dark_card": "#1a1033", "dark_sidebar": "#140c29", "dark_border": "#3b1d60",
        "dark_text": "#faf5ff", "dark_muted": "#d8b4fe", "dark_input": "#241647",
        "light_bg": "#faf5ff", "light_card": "#ffffff", "light_sidebar": "#f3e8ff", "light_border": "#e9d5ff",
        "light_text": "#581c87", "light_muted": "#7e22ce", "light_input": "#ffffff",
    },
    "fuchsia": {
        "primary": "#c026d3", "primary_hover": "#d946ef", "accent": "#e879f9",
        "dark_bg": "#18071a", "dark_card": "#2e0e33", "dark_sidebar": "#210a24", "dark_border": "#5c1966",
        "dark_text": "#fdf4ff", "dark_muted": "#f0abfc", "dark_input": "#3d1245",
        "light_bg": "#fdf4ff", "light_card": "#ffffff", "light_sidebar": "#fae8ff", "light_border": "#f5d0fe",
        "light_text": "#701a75", "light_muted": "#a21caf", "light_input": "#ffffff",
    },
    "pink": {
        "primary": "#db2777", "primary_hover": "#ec4899", "accent": "#f472b6",
        "dark_bg": "#1a0712", "dark_card": "#300e23", "dark_sidebar": "#240a1a", "dark_border": "#611745",
        "dark_text": "#fdf2f8", "dark_muted": "#f472b6", "dark_input": "#421431",
        "light_bg": "#fdf2f8", "light_card": "#ffffff", "light_sidebar": "#fce7f3", "light_border": "#fbcfe8",
        "light_text": "#831843", "light_muted": "#be185d", "light_input": "#ffffff",
    },
    "rose": {
        "primary": "#e11d48", "primary_hover": "#f43f5e", "accent": "#fb7185",
        "dark_bg": "#1c070d", "dark_card": "#330f1b", "dark_sidebar": "#260b14", "dark_border": "#661833",
        "dark_text": "#fff1f2", "dark_muted": "#fda4af", "dark_input": "#451424",
        "light_bg": "#fff1f2", "light_card": "#ffffff", "light_sidebar": "#ffe4e6", "light_border": "#fecdd3",
        "light_text": "#881337", "light_muted": "#be123c", "light_input": "#ffffff",
    },
    "red": {
        "primary": "#dc2626", "primary_hover": "#ef4444", "accent": "#f87171",
        "dark_bg": "#1c0606", "dark_card": "#300a0a", "dark_sidebar": "#240808", "dark_border": "#5e1414",
        "dark_text": "#fef2f2", "dark_muted": "#fca5a5", "dark_input": "#400e0e",
        "light_bg": "#fef2f2", "light_card": "#ffffff", "light_sidebar": "#fee2e2", "light_border": "#fecaca",
        "light_text": "#7f1d1d", "light_muted": "#b91c1c", "light_input": "#ffffff",
    },
    "orange": {
        "primary": "#ea580c", "primary_hover": "#f97316", "accent": "#fb923c",
        "dark_bg": "#1c0c04", "dark_card": "#301607", "dark_sidebar": "#241105", "dark_border": "#5e290d",
        "dark_text": "#fff7ed", "dark_muted": "#fdba74", "dark_input": "#401d09",
        "light_bg": "#fff7ed", "light_card": "#ffffff", "light_sidebar": "#ffedd5", "light_border": "#fed7aa",
        "light_text": "#7c2d12", "light_muted": "#c2410c", "light_input": "#ffffff",
    },
    "amber": {
        "primary": "#d97706", "primary_hover": "#f59e0b", "accent": "#fbbf24",
        "dark_bg": "#180e03", "dark_card": "#291805", "dark_sidebar": "#211304", "dark_border": "#57330a",
        "dark_text": "#fffbeb", "dark_muted": "#fcd34d", "dark_input": "#382107",
        "light_bg": "#fffbeb", "light_card": "#ffffff", "light_sidebar": "#fef3c7", "light_border": "#fde68a",
        "light_text": "#78350f", "light_muted": "#b45309", "light_input": "#ffffff",
    },
    "yellow": {
        "primary": "#ca8a04", "primary_hover": "#eab308", "accent": "#fde047",
        "dark_bg": "#171403", "dark_card": "#2b2505", "dark_sidebar": "#211c04", "dark_border": "#574a0a",
        "dark_text": "#fefce8", "dark_muted": "#fef08a", "dark_input": "#3b3307",
        "light_bg": "#fefce8", "light_card": "#ffffff", "light_sidebar": "#fef9c3", "light_border": "#fef08a",
        "light_text": "#713f12", "light_muted": "#a16207", "light_input": "#ffffff",
    },
}

from .styling.theme import CURATED_THEMES as _CURATED_THEMES

for _cur_name, _cur_spec in _CURATED_THEMES.items():
    THEME_PRESETS[_cur_name] = dict(_cur_spec)


def _hex_to_hsl_str(hex_code: str) -> str:
    """Convert hex color (#4f46e5 or #fff) to Tailwind/Shadcn HSL string 'H S% L%'."""
    hex_clean = hex_code.lstrip("#")
    if len(hex_clean) == 3:
        hex_clean = "".join(c * 2 for c in hex_clean)
    try:
        r = int(hex_clean[0:2], 16) / 255.0
        g = int(hex_clean[2:4], 16) / 255.0
        b = int(hex_clean[4:6], 16) / 255.0
    except (ValueError, IndexError):
        return "221.2 83.2% 53.3%"
    max_c = max(r, g, b)
    min_c = min(r, g, b)
    delta = max_c - min_c
    l = (max_c + min_c) / 2.0
    if delta == 0:
        h, s = 0.0, 0.0
    else:
        s = delta / (1.0 - abs(2.0 * l - 1.0)) if (1.0 - abs(2.0 * l - 1.0)) != 0 else 0
        if max_c == r:
            h = 60.0 * (((g - b) / delta) % 6)
        elif max_c == g:
            h = 60.0 * (((b - r) / delta) + 2)
        else:
            h = 60.0 * (((r - g) / delta) + 4)
    return f"{round(h, 1)} {round(s * 100, 1)}% {round(l * 100, 1)}%"


def _hex_lightness(hex_code: str) -> float:
    """Return relative perceptual lightness (0.0 to 1.0) of a hex color."""
    hex_clean = hex_code.lstrip("#")
    if len(hex_clean) == 3:
        hex_clean = "".join(c * 2 for c in hex_clean)
    try:
        r = int(hex_clean[0:2], 16) / 255.0
        g = int(hex_clean[2:4], 16) / 255.0
        b = int(hex_clean[4:6], 16) / 255.0
    except Exception:
        return 0.5
    return (max(r, g, b) + min(r, g, b)) / 2.0


def _resolve_theme_css(theme: Union[str, Dict[str, str], Any]) -> str:
    """Generate dynamic CSS variable overrides for built-in presets or unlimited custom palettes."""
    if hasattr(theme, "to_css"):
        return f"<style>{theme.to_css()}</style>"

    if isinstance(theme, dict):
        lines = []
        for k, v in theme.items():
            lines.append(f"  --pdu-color-{k}: {v} !important;")
            lines.append(f"  --{k}: {v} !important;")

        p = theme.get("primary")
        if p and p.startswith("#"):
            hsl_p = _hex_to_hsl_str(p)
            lines.append(f"  --primary: {hsl_p} !important;")
            lines.append(f"  --ring: {hsl_p} !important;")

        accent = theme.get("accent")
        if accent and accent.startswith("#"):
            hsl_accent = _hex_to_hsl_str(accent)
            lines.append(f"  --accent: {hsl_accent} !important;")

        bg = theme.get("bg") or theme.get("background")
        if bg and bg.startswith("#"):
            hsl_bg = _hex_to_hsl_str(bg)
            lines.append(f"  --background: {hsl_bg} !important;")
            lines.append(f"  --pdu-color-bg: {bg} !important;")
            is_light_bg = _hex_lightness(bg) > 0.5
            if is_light_bg:
                if "foreground" not in theme and "text" not in theme:
                    lines.append("  --foreground: 222.2 47.4% 11.2% !important;")
                    lines.append("  --pdu-color-text: #0f172a !important;")
                if "card" not in theme:
                    lines.append("  --card: 0 0% 100% !important;")
                    lines.append("  --card-foreground: 222.2 47.4% 11.2% !important;")
                    lines.append("  --pdu-color-card: #ffffff !important;")
                lines.append("  --border: 214.3 31.8% 88% !important;")
                lines.append("  --muted: 210 40% 96.1% !important;")
                lines.append("  --muted-foreground: 215.4 16.3% 46.9% !important;")
            else:
                if "foreground" not in theme and "text" not in theme:
                    lines.append("  --foreground: 210 40% 98% !important;")
                    lines.append("  --pdu-color-text: #f8fafc !important;")
                if "card" not in theme:
                    lines.append("  --card: 222.2 47.4% 11.2% !important;")
                    lines.append("  --card-foreground: 210 40% 98% !important;")
                    lines.append("  --pdu-color-card: #0f172a !important;")

        card = theme.get("card")
        if card and card.startswith("#"):
            hsl_card = _hex_to_hsl_str(card)
            lines.append(f"  --card: {hsl_card} !important;")
            lines.append(f"  --pdu-color-card: {card} !important;")

        text_col = theme.get("text") or theme.get("foreground")
        if text_col and text_col.startswith("#"):
            hsl_text = _hex_to_hsl_str(text_col)
            lines.append(f"  --foreground: {hsl_text} !important;")
            lines.append(f"  --pdu-color-text: {text_col} !important;")

        global_shell_override = ""
        if bg and bg.startswith("#"):
            text_val = theme.get("text") or ("#0f172a" if _hex_lightness(bg) > 0.5 else "#f8fafc")
            global_shell_override = (
                f"\nhtml, body, .pdu-dx-shell {{\n"
                f"  background-color: {bg} !important;\n"
                f"  color: {text_val} !important;\n"
                f"}}"
            )

        return (
            "<style>:root, .dark, [data-theme='dark'] {\n"
            + "\n".join(lines)
            + "\n}"
            + global_shell_override
            + "\n</style>"
        )

    if isinstance(theme, str):
        theme_clean = theme.strip().lower()
        if theme_clean in THEME_PRESETS:
            preset = THEME_PRESETS[theme_clean]
            p = preset["primary"]
            ph = preset.get("primary_hover", p)
            a = preset.get("accent", p)

            # Dark tokens
            d_bg = preset.get("dark_bg", "#09090b")
            d_card = preset.get("dark_card", "#18181b")
            d_sidebar = preset.get("dark_sidebar", "#121215")
            d_sec = preset.get("dark_secondary", d_sidebar)
            d_border = preset.get("dark_border", "#27272a")
            d_text = preset.get("dark_text", "#f4f4f5")
            d_muted = preset.get("dark_muted", "#a1a1aa")
            d_input = preset.get("dark_input", d_card)

            # Light tokens
            l_bg = preset.get("light_bg", "#fafafa")
            l_card = preset.get("light_card", "#ffffff")
            l_sidebar = preset.get("light_sidebar", "#f4f4f5")
            l_sec = preset.get("light_secondary", l_sidebar)
            l_border = preset.get("light_border", "#e4e4e7")
            l_text = preset.get("light_text", "#09090b")
            l_muted = preset.get("light_muted", "#71717a")
            l_input = preset.get("light_input", "#ffffff")

            p_fg = preset.get("primary_fg", "#ffffff")
            dp = preset.get("dark_primary", p)
            dph = preset.get("dark_primary_hover", ph)
            dp_fg = preset.get("dark_primary_fg", p_fg)
            radius_val = preset.get("radius", "0.5rem")
            font_body = preset.get("font_body", "ui-sans-serif, -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif")
            font_heading = preset.get("font_heading", "inherit")
            heading_track = preset.get("heading_tracking", "normal")
            border_w = preset.get("border_width", "1px")
            l_sh_card = preset.get("shadow_card", "0 1px 3px 0 rgb(0 0 0 / 0.06)")
            l_sh_btn = preset.get("shadow_btn", "none")
            d_sh_card = preset.get("dark_shadow_card", l_sh_card)
            d_sh_btn = preset.get("dark_shadow_btn", l_sh_btn)

            from .styling.theme import build_surface_style_css as _build_surface_css
            surface_css = _build_surface_css(theme_clean, preset)

            hsl_p = _hex_to_hsl_str(p)
            hsl_p_fg = _hex_to_hsl_str(p_fg)
            hsl_dp = _hex_to_hsl_str(dp)
            hsl_dp_fg = _hex_to_hsl_str(dp_fg)
            hsl_a = _hex_to_hsl_str(a)
            hsl_d_bg = _hex_to_hsl_str(d_bg)
            hsl_d_card = _hex_to_hsl_str(d_card)
            hsl_d_sec = _hex_to_hsl_str(d_sec)
            hsl_d_border = _hex_to_hsl_str(d_border)
            hsl_d_text = _hex_to_hsl_str(d_text)
            hsl_d_muted = _hex_to_hsl_str(d_muted)

            hsl_l_bg = _hex_to_hsl_str(l_bg)
            hsl_l_card = _hex_to_hsl_str(l_card)
            hsl_l_sec = _hex_to_hsl_str(l_sec)
            hsl_l_border = _hex_to_hsl_str(l_border)
            hsl_l_text = _hex_to_hsl_str(l_text)
            hsl_l_muted = _hex_to_hsl_str(l_muted)

            return (
                f"<style>\n"
                f":root, [data-theme='light'] {{\n"
                f"  --primary: {hsl_p} !important;\n"
                f"  --primary-foreground: {hsl_p_fg} !important;\n"
                f"  --ring: {hsl_p} !important;\n"
                f"  --accent: {hsl_a} !important;\n"
                f"  --background: {hsl_l_bg} !important;\n"
                f"  --card: {hsl_l_card} !important;\n"
                f"  --card-foreground: {hsl_l_text} !important;\n"
                f"  --foreground: {hsl_l_text} !important;\n"
                f"  --secondary: {hsl_l_sec} !important;\n"
                f"  --muted: {hsl_l_sec} !important;\n"
                f"  --border: {hsl_l_border} !important;\n"
                f"  --muted-foreground: {hsl_l_muted} !important;\n"
                f"  --radius: {radius_val};\n"
                f"  --pdu-font-body: {font_body};\n"
                f"  --pdu-font-heading: {font_heading};\n"
                f"  --pdu-heading-tracking: {heading_track};\n"
                f"  --pdu-border-w: {border_w};\n"
                f"  --pdu-shadow-card: {l_sh_card};\n"
                f"  --pdu-shadow-btn: {l_sh_btn};\n"
                f"  --pdu-color-primary: {p} !important;\n"
                f"  --pdu-color-primary-hover: {ph} !important;\n"
                f"  --pdu-color-accent: {a} !important;\n"
                f"  --pdu-color-bg: {l_bg} !important;\n"
                f"  --pdu-color-bg-secondary: {l_sec} !important;\n"
                f"  --pdu-color-card: {l_card} !important;\n"
                f"  --pdu-color-sidebar: {l_sidebar} !important;\n"
                f"  --pdu-color-border: {l_border} !important;\n"
                f"  --pdu-color-text: {l_text} !important;\n"
                f"  --pdu-color-text-muted: {l_muted} !important;\n"
                f"  --pdu-color-input: {l_input} !important;\n"
                f"}}\n\n"
                f".dark, [data-theme='dark'] {{\n"
                f"  --primary: {hsl_dp} !important;\n"
                f"  --primary-foreground: {hsl_dp_fg} !important;\n"
                f"  --ring: {hsl_dp} !important;\n"
                f"  --accent: {hsl_a} !important;\n"
                f"  --background: {hsl_d_bg} !important;\n"
                f"  --card: {hsl_d_card} !important;\n"
                f"  --card-foreground: {hsl_d_text} !important;\n"
                f"  --foreground: {hsl_d_text} !important;\n"
                f"  --secondary: {hsl_d_sec} !important;\n"
                f"  --muted: {hsl_d_sec} !important;\n"
                f"  --border: {hsl_d_border} !important;\n"
                f"  --muted-foreground: {hsl_d_muted} !important;\n"
                f"  --radius: {radius_val};\n"
                f"  --pdu-font-body: {font_body};\n"
                f"  --pdu-font-heading: {font_heading};\n"
                f"  --pdu-heading-tracking: {heading_track};\n"
                f"  --pdu-border-w: {border_w};\n"
                f"  --pdu-shadow-card: {d_sh_card};\n"
                f"  --pdu-shadow-btn: {d_sh_btn};\n"
                f"  --pdu-color-primary: {dp} !important;\n"
                f"  --pdu-color-primary-hover: {dph} !important;\n"
                f"  --pdu-color-accent: {a} !important;\n"
                f"  --pdu-color-bg: {d_bg} !important;\n"
                f"  --pdu-color-bg-secondary: {d_sec} !important;\n"
                f"  --pdu-color-card: {d_card} !important;\n"
                f"  --pdu-color-sidebar: {d_sidebar} !important;\n"
                f"  --pdu-color-border: {d_border} !important;\n"
                f"  --pdu-color-text: {d_text} !important;\n"
                f"  --pdu-color-text-muted: {d_muted} !important;\n"
                f"  --pdu-color-input: {d_input} !important;\n"
                f"}}\n\n"
                f"html, body, .pdu-dx-shell {{\n"
                f"  background-color: var(--pdu-color-bg) !important;\n"
                f"  color: var(--pdu-color-text) !important;\n"
                f"  font-family: var(--pdu-font-body, inherit);\n"
                f"}}\n"
                f"h1, h2, h3, .pdu-heading-1, .pdu-heading-2, .pdu-heading-3, .pdu-card-title {{\n"
                f"  font-family: var(--pdu-font-heading, inherit);\n"
                f"  letter-spacing: var(--pdu-heading-tracking, normal);\n"
                f"}}\n"
                f"aside, .pdu-sidebar {{\n"
                f"  background-color: var(--pdu-color-sidebar) !important;\n"
                f"  border-color: var(--pdu-color-border) !important;\n"
                f"}}\n"
                f".pdu-card, .pdu-stat-card, .pdu-expander, .pdu-metric-card, .pdu-tabs-container {{\n"
                f"  background-color: var(--pdu-color-card) !important;\n"
                f"  border-color: var(--pdu-color-border) !important;\n"
                f"  color: var(--pdu-color-text) !important;\n"
                f"}}\n"
                f"nav.pdu-navbar {{\n"
                f"  background-color: var(--pdu-color-card) !important;\n"
                f"  border-color: var(--pdu-color-border) !important;\n"
                f"}}\n"
                f"input, textarea, select {{\n"
                f"  background-color: var(--pdu-color-input) !important;\n"
                f"  border-color: var(--pdu-color-border) !important;\n"
                f"  color: var(--pdu-color-text) !important;\n"
                f"}}\n"
                f"table th {{\n"
                f"  background-color: var(--pdu-color-card) !important;\n"
                f"  border-color: var(--pdu-color-border) !important;\n"
                f"  color: var(--pdu-color-text) !important;\n"
                f"}}\n"
                f"table td {{\n"
                f"  border-color: var(--pdu-color-border) !important;\n"
                f"}}\n"
                f".pdu-popover-content, .pdu-modal-content {{\n"
                f"  background-color: var(--pdu-color-card) !important;\n"
                f"  border-color: var(--pdu-color-border) !important;\n"
                f"  color: var(--pdu-color-text) !important;\n"
                f"}}\n"
                f"{surface_css}\n"
                f"</style>"
            )
        elif theme.startswith("#"):
            hsl_p = _hex_to_hsl_str(theme)
            return (
                f"<style>\n"
                f":root, [data-theme='light'] {{\n"
                f"  --primary: {hsl_p} !important;\n"
                f"  --ring: {hsl_p} !important;\n"
                f"  --pdu-color-primary: {theme} !important;\n"
                f"  --pdu-color-bg: #fafafa !important;\n"
                f"  --pdu-color-card: #ffffff !important;\n"
                f"  --pdu-color-sidebar: #f4f4f5 !important;\n"
                f"  --pdu-color-border: #e4e4e7 !important;\n"
                f"  --pdu-color-text: #09090b !important;\n"
                f"  --pdu-color-text-muted: #71717a !important;\n"
                f"  --pdu-color-input: #ffffff !important;\n"
                f"  --background: 0 0% 98% !important;\n"
                f"  --foreground: 240 10% 3.9% !important;\n"
                f"  --card: 0 0% 100% !important;\n"
                f"  --card-foreground: 240 10% 3.9% !important;\n"
                f"  --border: 240 5.9% 90% !important;\n"
                f"}}\n\n"
                f".dark, [data-theme='dark'] {{\n"
                f"  --primary: {hsl_p} !important;\n"
                f"  --ring: {hsl_p} !important;\n"
                f"  --pdu-color-primary: {theme} !important;\n"
                f"  --pdu-color-bg: #09090b !important;\n"
                f"  --pdu-color-card: #18181b !important;\n"
                f"  --pdu-color-sidebar: #121215 !important;\n"
                f"  --pdu-color-border: #27272a !important;\n"
                f"  --pdu-color-text: #f4f4f5 !important;\n"
                f"  --pdu-color-text-muted: #a1a1aa !important;\n"
                f"  --pdu-color-input: #18181b !important;\n"
                f"  --background: 240 10% 3.9% !important;\n"
                f"  --foreground: 0 0% 98% !important;\n"
                f"  --card: 240 10% 3.9% !important;\n"
                f"  --card-foreground: 0 0% 98% !important;\n"
                f"  --border: 240 3.7% 15.9% !important;\n"
                f"}}\n\n"
                f"html, body, .pdu-dx-shell {{\n"
                f"  background-color: var(--pdu-color-bg) !important;\n"
                f"  color: var(--pdu-color-text) !important;\n"
                f"}}\n"
                f"aside, .pdu-sidebar {{\n"
                f"  background-color: var(--pdu-color-sidebar) !important;\n"
                f"  border-color: var(--pdu-color-border) !important;\n"
                f"}}\n"
                f".pdu-card, .pdu-stat-card, .pdu-expander, .pdu-metric-card, .pdu-tabs-container {{\n"
                f"  background-color: var(--pdu-color-card) !important;\n"
                f"  border-color: var(--pdu-color-border) !important;\n"
                f"  color: var(--pdu-color-text) !important;\n"
                f"}}\n"
                f"input, textarea, select {{\n"
                f"  background-color: var(--pdu-color-input) !important;\n"
                f"  border-color: var(--pdu-color-border) !important;\n"
                f"  color: var(--pdu-color-text) !important;\n"
                f"}}\n"
                f"</style>"
            )

    return ""


_action_fragment_map: Dict[str, str] = {}


def _callback_fingerprint(func: Callable, frag_target: Optional[str]) -> str:
    """Build a deterministic callback ID stable across re-renders and Uvicorn workers."""
    raw_name = getattr(func, '__name__', 'cb')
    safe_name = "".join(c if (c.isalnum() or c == '_') else '_' for c in raw_name).strip('_') or 'cb'
    h = hashlib.sha1()
    h.update(f"{getattr(func, '__module__', '')}.{getattr(func, '__qualname__', raw_name)}".encode('utf-8'))
    code = getattr(func, '__code__', None)
    if code is not None:
        h.update(f":{code.co_firstlineno}:".encode('utf-8'))
        h.update(code.co_code)
    defaults = getattr(func, '__defaults__', None)
    if defaults:
        h.update(repr(defaults).encode('utf-8', errors='replace'))
    closure = getattr(func, '__closure__', None)
    if closure:
        vals = []
        for cell in closure:
            try:
                vals.append(repr(cell.cell_contents))
            except ValueError:
                vals.append('<empty>')
        h.update("|".join(vals).encode('utf-8', errors='replace'))
    if frag_target:
        h.update(f"#{frag_target}".encode('utf-8'))
    return f"act_{h.hexdigest()[:12]}_{safe_name}"


def register_callback(func: Callable) -> str:
    """Register a plain Python function deterministically as an ActionState method."""
    frag_target = _active_fragment_target.get()
    action_id = _callback_fingerprint(func, frag_target)
    _callbacks[action_id] = func

    if frag_target and frag_target.startswith("#"):
        _action_fragment_map[action_id] = frag_target[1:]

    if hasattr(ActionState, action_id):
        return action_id

    def action_method(self=None, *args, **kwargs):
        cb = _callbacks.get(action_id)
        res = None
        if cb:
            sig = inspect.signature(cb)
            if len(sig.parameters) == 0:
                res = cb()
            else:
                has_var_keyword = any(p.kind == inspect.Parameter.VAR_KEYWORD for p in sig.parameters.values())
                if has_var_keyword:
                    res = cb(*args, **kwargs)
                else:
                    call_kwargs = {k: v for k, v in kwargs.items() if k in sig.parameters}
                    if not call_kwargs and kwargs and len(sig.parameters) == 1:
                        res = cb(next(iter(kwargs.values())))
                    else:
                        res = cb(**call_kwargs)

        # If action was created inside an @pdu.fragment, re-render only that fragment container!
        if action_id in _action_fragment_map:
            frag_id = _action_fragment_map[action_id]
            frag_handler = _callbacks.get(frag_id)
            if frag_handler:
                return frag_handler(self, *args, **kwargs)

        return res

    action_method.__name__ = action_id
    setattr(ActionState, action_id, action_method)
    return action_id


# ============================================================================
# Session State Proxy (Streamlit `st.session_state` equivalent)
# ============================================================================

class SessionStateProxy:
    """
    Reactive session state proxy.
    Allows dict and attribute access (pdu.session_state.key or pdu.session_state['key']).
    In request scope, reads and writes from session.data['dx_session_state'].
    Outside request scope (e.g. initial script import), falls back to local dictionary.
    """
    def __init__(self):
        self._local_fallback: Dict[str, Any] = {}

    def _get_dict(self) -> Dict[str, Any]:
        try:
            from .state import _current_session
            sess = _current_session.get()
            if sess:
                if "dx_session_state" not in sess.data:
                    sess.data["dx_session_state"] = dict(self._local_fallback)
                else:
                    for k, v in self._local_fallback.items():
                        if k not in sess.data["dx_session_state"]:
                            sess.data["dx_session_state"][k] = copy.deepcopy(v)
                return sess.data["dx_session_state"]
        except Exception:
            pass
        try:
            from .request import current_request
            req = current_request.get()
            if req:
                app = get_app()
                session = app._get_session(req)
                if "dx_session_state" not in session.data:
                    session.data["dx_session_state"] = dict(self._local_fallback)
                else:
                    for k, v in self._local_fallback.items():
                        if k not in session.data["dx_session_state"]:
                            session.data["dx_session_state"][k] = copy.deepcopy(v)
                return session.data["dx_session_state"]
        except Exception:
            pass
        return self._local_fallback

    def __getattr__(self, name: str) -> Any:
        d = self._get_dict()
        if name in d:
            return d[name]
        if name in self._local_fallback:
            return self._local_fallback[name]
        raise AttributeError(f"session_state has no key {name!r}")

    def __setattr__(self, name: str, value: Any) -> None:
        if name == "_local_fallback":
            super().__setattr__(name, value)
        else:
            self._get_dict()[name] = value

    def __getitem__(self, key: str) -> Any:
        d = self._get_dict()
        if key in d:
            return d[key]
        if key in self._local_fallback:
            return self._local_fallback[key]
        raise KeyError(key)

    def __setitem__(self, key: str, value: Any) -> None:
        self._get_dict()[key] = value

    def __delitem__(self, key: str) -> None:
        del self._get_dict()[key]

    def __contains__(self, key: str) -> bool:
        return key in self._get_dict() or key in self._local_fallback

    def __len__(self) -> int:
        return len(self._get_dict())

    def __iter__(self):
        return iter(self._get_dict())

    def __repr__(self) -> str:
        return repr(self._get_dict())

    def get(self, key: str, default: Any = None) -> Any:
        d = self._get_dict()
        if key in d:
            return d[key]
        return self._local_fallback.get(key, default)

    def setdefault(self, key: str, default: Any = None) -> Any:
        return self._get_dict().setdefault(key, default)

    def pop(self, key: str, default: Any = ...) -> Any:
        if default is ...:
            return self._get_dict().pop(key)
        return self._get_dict().pop(key, default)

    def clear(self) -> None:
        self._get_dict().clear()

    def update(self, *args, **kwargs) -> None:
        self._get_dict().update(*args, **kwargs)

    def keys(self):
        return self._get_dict().keys()

    def values(self):
        return self._get_dict().values()

    def items(self):
        return self._get_dict().items()


session_state = SessionStateProxy()


def _add_flash_banner(comp: Component) -> None:
    """Store feedback notification banner triggered during event handling."""
    try:
        from .state import _current_session
        sess = _current_session.get()
        if sess:
            if "dx_session_state" not in sess.data:
                sess.data["dx_session_state"] = {}
            flashes = sess.data["dx_session_state"].setdefault("_flash_banners", [])
            flashes.append(comp)
            return
    except Exception:
        pass
    flashes = session_state.setdefault("_flash_banners", [])
    flashes.append(comp)


def _pop_flash_banners() -> List[Component]:
    """Retrieve and clear pending feedback notification banners."""
    try:
        from .state import _current_session
        sess = _current_session.get()
        if sess and "dx_session_state" in sess.data:
            return sess.data["dx_session_state"].pop("_flash_banners", [])
    except Exception:
        pass
    return session_state.pop("_flash_banners", [])


# ============================================================================
# Core Container Stack & App Engine
# ============================================================================

class _ProceduralPageLayout(Component):
    """Clean full-page layout supporting sticky sidebar and responsive main content."""
    def __init__(
        self,
        sidebar_components: List[Component],
        main_components: List[Component],
        is_wide: bool = False,
        theme_css: str = "",
    ):
        super().__init__()
        self.sidebar_components = sidebar_components
        self.main_components = main_components
        self.is_wide = is_wide
        self.theme_css = theme_css

    def render(self, state_snapshot: Optional[dict] = None) -> str:
        theme_html = f"<style>{self.theme_css}</style>" if self.theme_css and not self.theme_css.startswith("<style>") else self.theme_css
        content_wrap = "w-full" if self.is_wide else "max-w-6xl mx-auto"
        
        flash_components = _pop_flash_banners()
        flash_html = "".join(c.render(state_snapshot) for c in flash_components)

        main_html = flash_html + "".join(c.render(state_snapshot) for c in self.main_components)

        restore_theme_script = (
            "<script>"
            "(function(){"
            "  try {"
            "    var saved = localStorage.getItem('pdu-theme');"
            f"    var defaultDark = {'true' if _page_config.get('dark_mode', True) else 'false'};"
            "    var useDark = saved !== null ? (saved === 'dark') : defaultDark;"
            "    var html = document.documentElement;"
            "    if (useDark) {"
            "      html.classList.add('dark');"
            "      html.setAttribute('data-theme', 'dark');"
            "    } else {"
            "      html.classList.remove('dark');"
            "      html.setAttribute('data-theme', 'light');"
            "    }"
            "  } catch(e) {}"
            "})();"
            "</script>"
        )

        if self.sidebar_components:
            sidebar_html = "".join(c.render(state_snapshot) for c in self.sidebar_components)
            sidebar_toggle_script = (
                "<script>"
                "(function(){"
                "  function applyDxSidebarState(hidden){"
                "    var sb=document.getElementById('pdu-dx-sidebar');"
                "    var ex=document.getElementById('pdu-dx-sidebar-expand');"
                "    if(!sb||!ex) return;"
                "    if(hidden){"
                "      sb.setAttribute('data-hidden','true');"
                "      sb.classList.remove('w-72','min-w-[18rem]','p-6','opacity-100','border-r');"
                "      sb.classList.add('w-0','min-w-0','p-0','opacity-0','border-r-0','pointer-events-none');"
                "      sb.style.width='0px';"
                "      sb.style.minWidth='0px';"
                "      sb.style.padding='0px';"
                "      ex.classList.remove('hidden');"
                "      ex.classList.add('inline-flex');"
                "    }else{"
                "      sb.setAttribute('data-hidden','false');"
                "      sb.classList.remove('w-0','min-w-0','p-0','opacity-0','border-r-0','pointer-events-none');"
                "      sb.classList.add('w-72','min-w-[18rem]','p-6','opacity-100','border-r');"
                "      sb.style.width='';"
                "      sb.style.minWidth='';"
                "      sb.style.padding='';"
                "      ex.classList.add('hidden');"
                "      ex.classList.remove('inline-flex');"
                "    }"
                "  }"
                "  window.__pduToggleDxSidebar=function(){"
                "    var sb=document.getElementById('pdu-dx-sidebar');"
                "    if(!sb) return;"
                "    if(window.innerWidth<768){"
                "      sb.classList.toggle('pdu-mobile-open');"
                "      return;"
                "    }"
                "    var nextHidden=sb.getAttribute('data-hidden')!=='true';"
                "    applyDxSidebarState(nextHidden);"
                "    try{localStorage.setItem('pdu-dx-sidebar-hidden', nextHidden?'true':'false');}catch(e){}"
                "  };"
                "  try{"
                "    if(localStorage.getItem('pdu-dx-sidebar-hidden')==='true'){applyDxSidebarState(true);}"
                "  }catch(e){}"
                "  if(!window.__pduDxSidebarShortcutBound){"
                "    window.__pduDxSidebarShortcutBound=true;"
                "    document.addEventListener('keydown',function(e){"
                "      if((e.metaKey||e.ctrlKey)&&e.key&&e.key.toLowerCase()==='b'){"
                "        if(document.getElementById('pdu-dx-sidebar')){"
                "          e.preventDefault();"
                "          window.__pduToggleDxSidebar();"
                "        }"
                "      }"
                "    });"
                "  }"
                "})();"
                "</script>"
            )
            hide_btn_html = (
                "<div class='flex items-center justify-between pb-3 mb-2 border-b border-border/50'>"
                "<span class='text-[11px] font-semibold uppercase tracking-wider text-muted-foreground select-none'>Menu</span>"
                "<button type='button' onclick='window.__pduToggleDxSidebar()' "
                "title='Hide sidebar (Ctrl+B / Cmd+B)' aria-label='Hide sidebar' "
                "class='pdu-sidebar-hide-btn inline-flex h-7 w-7 items-center justify-center rounded-lg text-muted-foreground hover:bg-accent hover:text-accent-foreground transition-colors cursor-pointer'>"
                "<svg xmlns='http://www.w3.org/2000/svg' width='15' height='15' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'>"
                "<rect width='18' height='18' x='3' y='3' rx='2'/><path d='M9 3v18'/><path d='m16 15-3-3 3-3'/></svg>"
                "</button>"
                "</div>"
            )
            expand_btn_html = (
                "<div class='px-6 md:px-8 pt-4 pb-0 flex items-center gap-2'>"
                "<button id='pdu-dx-mobile-open' type='button' onclick='window.__pduToggleDxSidebar()' "
                "aria-label='Open navigation menu' "
                "class='pdu-dx-mobile-toggle items-center gap-2 rounded-xl border border-border bg-card/80 px-3 py-1.5 text-xs font-medium text-foreground shadow-xs hover:bg-accent cursor-pointer'>"
                "<svg xmlns='http://www.w3.org/2000/svg' width='15' height='15' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'>"
                "<line x1='4' x2='20' y1='6' y2='6'/><line x1='4' x2='20' y1='12' y2='12'/><line x1='4' x2='20' y1='18' y2='18'/></svg>"
                "<span>Menu</span></button>"
                "<button id='pdu-dx-sidebar-expand' type='button' onclick='window.__pduToggleDxSidebar()' "
                "title='Expand sidebar (Ctrl+B / Cmd+B)' aria-label='Expand sidebar' "
                "class='pdu-sidebar-expand-btn hidden items-center gap-2 rounded-xl border border-border bg-card/80 backdrop-blur-sm px-3 py-1.5 text-xs font-medium text-foreground shadow-xs hover:bg-accent hover:text-accent-foreground transition-all cursor-pointer'>"
                "<svg xmlns='http://www.w3.org/2000/svg' width='14' height='14' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'>"
                "<rect width='18' height='18' x='3' y='3' rx='2'/><path d='M9 3v18'/><path d='m14 9 3 3-3 3'/></svg>"
                "<span>Sidebar</span><kbd class='rounded bg-muted px-1.5 py-0.5 text-[10px] font-mono text-muted-foreground'>⌘B</kbd>"
                "</button>"
                "</div>"
            )
            return (
                f"{theme_html}"
                f"{restore_theme_script}"
                f"<div class='pdu-dx-shell flex flex-row min-h-screen w-full bg-background text-foreground' "
                f"style='min-height: 100vh; width: 100%; background-color: var(--pdu-color-bg, hsl(var(--background))); color: var(--pdu-color-text, hsl(var(--foreground)));'>"
                f"<aside id='pdu-dx-sidebar' data-hidden='false' class='pdu-dx-sidebar w-72 min-w-[18rem] border-r border-border bg-card/60 backdrop-blur-md p-6 space-y-4 shrink-0 h-screen sticky top-0 overflow-y-auto overflow-x-hidden flex flex-col justify-start z-20 shadow-sm transition-all duration-300 ease-in-out opacity-100' style='background-color: var(--pdu-color-card, var(--pdu-color-bg-secondary, hsl(var(--card))));'>"
                f"{hide_btn_html}"
                f"<div class='space-y-6 w-60'>{sidebar_html}</div>"
                f"</aside>"
                f"<div class='flex-1 min-w-0 {content_wrap} flex flex-col min-h-screen transition-all duration-300' style='flex: 1 1 0%; min-width: 0; background-color: var(--pdu-color-bg, hsl(var(--background))); color: var(--pdu-color-text, hsl(var(--foreground)));'>"
                f"{expand_btn_html}"
                f"<main id='pdu-dx-main' class='flex-1 p-6 md:p-8 space-y-6 overflow-y-auto'>{main_html}</main>"
                f"</div>"
                f"{sidebar_toggle_script}"
                f"</div>"
            )
        else:
            return (
                f"{theme_html}"
                f"{restore_theme_script}"
                f"<div class='pdu-dx-shell min-h-screen w-full bg-background text-foreground flex flex-col' style='min-height: 100vh; width: 100%; background-color: var(--pdu-color-bg, hsl(var(--background))); color: var(--pdu-color-text, hsl(var(--foreground)));'>"
                f"<div class='{content_wrap} p-6 md:p-8 space-y-6 flex-1'>"
                f"<main id='pdu-dx-main' class='space-y-6'>{main_html}</main>"
                f"</div>"
                f"</div>"
            )


def get_app() -> App:
    """Return the global default App instance, initializing it if necessary."""
    global _default_app
    if _default_app is None:
        init_theme = "dark" if _page_config.get("dark_mode", True) else "light"
        init_palette = _page_config.get("theme", "zinc")
        if not isinstance(init_palette, str) or init_palette not in THEME_PRESETS:
            init_palette = "zinc"
        init_backend = _page_config.get("backend") or os.environ.get("PYDATAUI_BACKEND", "fastapi")
        # Assign _default_app before discover_pages() so @pdu.page decorators inside pages/
        # bind to this single App instance instead of recursing in App.__init__.
        _default_app = App(
            title=_page_config.get("title", "PyDataUI App"),
            theme=init_theme,
            palette=init_palette,
            backend=init_backend,
            offline=bool(_page_config.get("offline", False)),
            auto_discover=False,
        )

        @_default_app.page("/")
        def default_home():
            is_wide = _page_config.get("layout") == "wide"
            theme_val = _page_config.get("theme", "zinc")
            theme_css = _resolve_theme_css(theme_val)

            return _ProceduralPageLayout(
                sidebar_components=_sidebar_components,
                main_components=_default_page_components,
                is_wide=is_wide,
                theme_css=theme_css,
            )

        try:
            _default_app.discover_pages()
        except Exception:
            pass
    return _default_app


def _add_component(comp: Component) -> Component:
    """Add a component to the currently active container on the context stack."""
    get_app()  # Ensure app exists
    stack = _get_container_stack()
    if stack:
        stack[-1].append(comp)
    elif _is_event_handling.get():
        _add_flash_banner(comp)
    else:
        _default_page_components.append(comp)
    return comp


class _ContainerContext:
    """Generic context manager for routing widgets to a specific container list."""
    def __init__(self, target_list: List[Component]):
        self.target_list = target_list

    def __enter__(self):
        _get_container_stack().append(self.target_list)
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        stack = _get_container_stack()
        while stack and stack[-1] is not self.target_list:
            stack.pop()
        if stack and stack[-1] is self.target_list:
            stack.pop()

    async def __aenter__(self):
        return self.__enter__()

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        return self.__exit__(exc_type, exc_val, exc_tb)

    def __getattr__(self, name: str) -> Any:
        try:
            import pydataui.dx as dx_mod
            if hasattr(dx_mod, name):
                fn = getattr(dx_mod, name)
                if callable(fn):
                    def method_proxy(*args, **kwargs):
                        with self:
                            return fn(*args, **kwargs)
                    return method_proxy
        except Exception:
            pass
        raise AttributeError(f"'{self.__class__.__name__}' object has no attribute '{name}'")


# ============================================================================
# Page Configuration & Theming
# ============================================================================

def set_page_config(
    title: Optional[str] = None,
    layout: str = "centered",
    theme: Union[str, Dict[str, str], Any] = "zinc",
    dark_mode: Optional[bool] = None,
    docs_url: Any = ...,
    openapi_url: Any = ...,
    swagger_ui_parameters: Optional[Dict[str, Any]] = None,
    docs_roles: Optional[List[str]] = None,
    backend: Optional[str] = None,
    offline: Optional[bool] = None,
    offline_queue: Optional[bool] = None,
    client_first: Optional[bool] = None,
    tailwind_cdn: Any = ...,
    loading_bar: Optional[bool] = None,
    dom_morph: Optional[bool] = None,
    instant_nav: Optional[bool] = None,
    client_inspector: Optional[bool] = None,
    view_transitions: Optional[bool] = None,
    **kwargs
) -> None:
    """
    Configure global app metadata, responsive layout, visual theme tokens, production FastAPI OpenAPI docs, and optional PyRustAPI backend engine.

    :param title: Browser window title and header.
    :param layout: "centered" (standard 5xl content width) or "wide" (full width).
    :param theme: Theme configuration. Accepts preset name, hex string, or dict.
    :param dark_mode: Enable dark mode by default.
    :param docs_url: Path to Swagger UI docs (e.g. "/docs"), or None to disable in production.
    :param openapi_url: Path to OpenAPI JSON schema, or None to disable in production.
    :param swagger_ui_parameters: Dictionary of Swagger UI settings (e.g. {"filter": True, "syntaxHighlight.theme": "monokai"}).
    :param docs_roles: Restrict /docs access to users with specific roles (e.g. ["admin"]).
    :param backend: Engine backend ("fastapi" or "pyrustapi").
    """
    if title:
        _page_config["title"] = title
    _page_config["layout"] = layout
    _page_config["theme"] = theme
    if dark_mode is not None:
        _page_config["dark_mode"] = dark_mode
    elif isinstance(theme, str) and theme.strip().lower() in _CURATED_THEMES:
        _page_config["dark_mode"] = (_CURATED_THEMES[theme.strip().lower()].get("default_mode", "light") == "dark")
    if backend is not None:
        _page_config["backend"] = backend
    if offline is not None:
        _page_config["offline"] = bool(offline)
    if offline_queue is not None:
        _page_config["offline_queue"] = bool(offline_queue)
    if client_first is not None:
        _page_config["client_first"] = bool(client_first)
    if tailwind_cdn is not ...:
        _page_config["tailwind_cdn"] = tailwind_cdn
    if loading_bar is not None:
        _page_config["loading_bar"] = bool(loading_bar)
    if dom_morph is not None:
        _page_config["dom_morph"] = bool(dom_morph)
    if instant_nav is not None:
        _page_config["instant_nav"] = bool(instant_nav)
    if client_inspector is not None:
        _page_config["client_inspector"] = bool(client_inspector)
    if view_transitions is not None:
        _page_config["view_transitions"] = bool(view_transitions)

    app = get_app()
    if offline is not None:
        app.config.offline = bool(offline)
    if offline_queue is not None:
        app.config.offline_queue = bool(offline_queue)
    if client_first is not None:
        app.config.client_first = bool(client_first)
    if tailwind_cdn is not ...:
        app.config.tailwind_cdn = tailwind_cdn
    if loading_bar is not None:
        app.config.loading_bar = bool(loading_bar)
    if dom_morph is not None:
        app.config.dom_morph = bool(dom_morph)
    if instant_nav is not None:
        app.config.instant_nav = bool(instant_nav)
    if client_inspector is not None:
        app.config.client_inspector = bool(client_inspector)
    if view_transitions is not None:
        app.config.view_transitions = bool(view_transitions)
    if title:
        app.config.title = title
    if dark_mode is not None:
        app.config.theme = "dark" if dark_mode else "light"
    elif isinstance(theme, str) and theme.strip().lower() in _CURATED_THEMES:
        app.config.theme = _CURATED_THEMES[theme.strip().lower()].get("default_mode", "light")
    if isinstance(theme, str) and theme.strip().lower() in THEME_PRESETS:
        app.config.palette = theme.strip().lower()
    if docs_url is not ...:
        app.config.docs_url = docs_url
    if openapi_url is not ...:
        app.config.openapi_url = openapi_url
    if swagger_ui_parameters is not None:
        app.config.swagger_ui_parameters = swagger_ui_parameters
    if docs_roles is not None:
        app.config.docs_roles = docs_roles
    if backend is not None and app.backend != backend.lower():
        from .backend import create_engine
        app.backend = backend.lower()
        app.config.backend = backend.lower()
        app._engine = create_engine(
            backend=app.backend,
            title=app.config.title,
            description=app.config.description,
            version=app.config.version,
            docs_url=app.config.docs_url if app.config.docs_url else None,
            openapi_url=app.config.openapi_url if app.config.openapi_url else None,
            max_request_size=app.config.max_request_size,
            gzip=app.config.gzip,
            swagger_ui_parameters=app.config.swagger_ui_parameters,
        )
        app._setup_internal_routes()
        app._register_api_endpoints()


def get_fastapi() -> Any:
    """Return the underlying FastAPI application instance."""
    return get_app().fastapi


def mount_static(
    url_path: str = "/static",
    directory: str = "static",
    *,
    name: Optional[str] = None,
    html: bool = False,
) -> None:
    """Mount a directory via FastAPI/Starlette ``StaticFiles`` on the default app."""
    get_app().mount_static(url_path=url_path, directory=directory, name=name, html=html)


def get_client_seed(rendered_html: Optional[str] = None) -> Dict[str, Any]:
    """Return the combined client-side store seed for Alpine.js (`$store.pdu`)."""
    from .client_runtime import get_registered_client_state_seed

    merged: Dict[str, Any] = dict(get_registered_client_state_seed(rendered_html=rendered_html))
    merged.update(_client_seed_state)
    try:
        from .state import _current_session
        sess = _current_session.get()
        if sess and isinstance(sess.data.get("_pdu_client_seed"), dict):
            merged.update(sess.data["_pdu_client_seed"])
    except Exception:
        pass
    return merged


def client_state(initial: Optional[Dict[str, Any]] = None, **kwargs: Any) -> Dict[str, Any]:
    """Seed reactive client-side state into Alpine's global ``$store.pdu``."""
    data = dict(initial or {})
    data.update(kwargs)
    try:
        from .state import _current_session
        sess = _current_session.get()
        if sess is not None:
            seed = sess.data.setdefault("_pdu_client_seed", {})
            seed.update(data)
            return data
    except Exception:
        pass
    _client_seed_state.update(data)
    return data


from .client_runtime import (
    _ClientAction,
    _ClientExpr,
    ClientRef,
    ClientState,
    client_computed,
    client_list as _raw_client_list,
    client_when,
    _js_literal,
    extract_pydantic_client_rules,
    apply_client_rules_to_components,
)


def client_list(*args: Any, **kwargs: Any):
    """Add a reactive Alpine `<template x-for>` list bound to a `ClientState` list field."""
    comp = _raw_client_list(*args, **kwargs)
    if _active_container_stack.get():
        return _add_component(comp)
    return comp


def combobox(
    label: Optional[str] = None,
    options: Optional[List[Any]] = None,
    *,
    value: Any = None,
    bind: Any = None,
    multiple: bool = False,
    searchable: bool = True,
    placeholder: str = "Select...",
    key: Optional[str] = None,
    on_change: Any = None,
    **kwargs: Any,
):
    """Track 1 helper for a zero-round-trip searchable Combobox widget."""
    from .components.forms import Combobox
    comp = Combobox(
        options=options or [],
        value=value,
        bind=bind,
        multiple=multiple,
        searchable=searchable,
        placeholder=placeholder,
        name=key,
        label=label,
        on_change=on_change,
        **kwargs,
    )
    return _add_component(comp)


def accordion(
    items: Optional[List[Any]] = None,
    *children: Any,
    multiple: bool = False,
    **kwargs: Any,
):
    """Track 1 helper for a zero-round-trip client Accordion group."""
    from .components.navigation import Accordion
    comp = Accordion(*children, items=items, multiple=multiple, **kwargs)
    return _add_component(comp)


def sortable_list(
    items: Optional[List[Any]] = None,
    *,
    bind: Any = None,
    key: Optional[str] = None,
    on_reorder: Any = None,
    render_item: Optional[Any] = None,
    **kwargs: Any,
):
    """Track 1 helper for a zero-round-trip drag-and-drop & Up/Down SortableList."""
    from .components.data_display import SortableList
    comp = SortableList(
        items=items or [],
        bind=bind,
        name=key,
        on_reorder=on_reorder,
        render_item=render_item,
        **kwargs,
    )
    return _add_component(comp)


def client_ref(schema: Any = None, **defaults: Any) -> ClientRef:
    """
    Create a validated typed client expression proxy (optionally seeding defaults).
    Accepts a dict of initial values, a Pydantic ``BaseModel`` class, or keyword defaults.
    """
    fields: Optional[set] = None
    seed: Dict[str, Any] = {}
    if isinstance(schema, dict):
        seed.update(schema)
        fields = set(schema.keys()) | set(defaults.keys())
    elif schema is not None:
        if hasattr(schema, "model_fields"):
            fields = set(schema.model_fields.keys()) | set(defaults.keys())
            for fname, finfo in schema.model_fields.items():
                if finfo.default is not None and str(finfo.default) != "PydanticUndefined":
                    seed[fname] = finfo.default
        elif hasattr(schema, "__fields__"):
            fields = set(schema.__fields__.keys()) | set(defaults.keys())
    elif defaults:
        fields = set(defaults.keys())
    seed.update(defaults)
    if seed:
        client_state(seed)
    return ClientRef(allowed_fields=fields, defaults=seed)


def client_dataset(name: str, data: Any) -> RawHtml:
    """Embed a DataFrame or sequence of dicts once as JSON for 0ms client-side filtering."""
    records: Any = data
    if hasattr(data, "to_pandas") and not hasattr(data, "iloc"):
        try:
            data = data.to_pandas()
        except Exception:
            pass
    if hasattr(data, "to_dict"):
        try:
            records = data.to_dict(orient="records")
        except Exception:
            records = list(data)
    safe_json = _json_mod.dumps(records, default=str).replace("</", "<\\/")
    return _add_component(
        RawHtml(f'<script type="application/json" id="pdu-dataset-{escape_html(name)}">{safe_json}</script>')
    )


def client_each(
    dataset: str,
    *,
    filters: Any = None,
    item_var: str = "item",
    card_fields: Optional[Dict[str, str]] = None,
    template_html: Optional[str] = None,
    empty_text: str = "No matching items",
    class_name: str = "grid grid-cols-1 md:grid-cols-3 gap-4 my-3",
    item_class: str = "rounded-xl border border-border bg-card p-4 shadow-sm space-y-1.5",
) -> RawHtml:
    """
    Render a client-side Alpine ``<template x-for>`` repeater bound to ``pdu.client_dataset(dataset, ...)``.
    Keeps SSR HTML tiny while filtering and rendering 1,000+ records at 0ms in the browser.
    """
    f_json = _json_mod.dumps(filters or {})
    ds_json = _json_mod.dumps(dataset)
    if template_html is not None:
        inner_tpl = template_html
    else:
        fields = card_fields or {}
        title_f = fields.get("title", "name")
        sub_f = fields.get("subtitle", "")
        badge_f = fields.get("badge", "")
        meta_f = fields.get("meta", "")
        parts = [
            f"<div class='{escape_html(item_class)}'>",
            f"<div class='flex items-center justify-between gap-2'>"
            f"<h4 class='font-semibold text-sm text-foreground' x-text='{item_var}[{_json_mod.dumps(title_f)}] ?? \"\"'></h4>"
            + (
                f"<span class='px-2 py-0.5 rounded-full text-xs font-medium bg-muted text-muted-foreground' "
                f"x-text='{item_var}[{_json_mod.dumps(badge_f)}] ?? \"\"'></span>"
                if badge_f else ""
            )
            + "</div>",
        ]
        if sub_f:
            parts.append(
                f"<p class='text-xs text-muted-foreground' x-text='{item_var}[{_json_mod.dumps(sub_f)}] ?? \"\"'></p>"
            )
        if meta_f:
            parts.append(
                f"<div class='text-xs font-medium text-primary pt-1' x-text='{item_var}[{_json_mod.dumps(meta_f)}] ?? \"\"'></div>"
            )
        parts.append("</div>")
        inner_tpl = "".join(parts)

    x_data_expr = (
        f"{{ items() {{ return window.PyDataUI ? "
        f"window.PyDataUI.filterRows({ds_json}, window.PyDataUI._resolveFilters({f_json})) : []; }} }}"
    )
    html_out = (
        f"<div class='pdu-client-each {escape_html(class_name)}' x-data='{escape_html(x_data_expr)}'>"
        f"<template x-for='({item_var}, idx) in items()' :key='{item_var}.id ?? idx'>"
        f"{inner_tpl}"
        f"</template>"
        f"<div class='col-span-full text-sm text-muted-foreground p-4 border border-dashed rounded-xl text-center' "
        f"x-show='items().length === 0' x-cloak>{escape_html(empty_text)}</div>"
        f"</div>"
    )
    return _add_component(RawHtml(html_out))


repeater = client_each


def infinite_scroll(
    endpoint: str,
    *,
    target: str = "this",
    swap: str = "outerHTML",
    trigger: str = "revealed",
    loading_text: str = "Loading more...",
    class_name: str = "py-4 text-center text-xs text-muted-foreground",
) -> RawHtml:
    """Render an HTMX infinite-scroll sentinel that fetches the next slice when revealed."""
    return _add_component(
        RawHtml(
            f"<div class='pdu-infinite-scroll {escape_html(class_name)}' "
            f"hx-get='{escape_html(endpoint)}' hx-trigger='{escape_html(trigger)}' "
            f"hx-target='{escape_html(target)}' hx-swap='{escape_html(swap)}'>"
            f"{escape_html(loading_text)}</div>"
        )
    )


def get_value(key: str, default: Any = None) -> Any:
    """Read the active value for a widget key cleanly from ``session_state``."""
    return session_state.get(key, default)


value = get_value


def theme_toggle(label: str = "Toggle Theme", **kwargs) -> Component:
    """One-click crisp SVG Sun/Moon dark/light theme switch button with localStorage sync."""
    sun_svg = (
        "<svg width='15' height='15' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='2' "
        "stroke-linecap='round' stroke-linejoin='round' class='hidden dark:inline shrink-0'>"
        "<circle cx='12' cy='12' r='4'/><path d='M12 2v2'/><path d='M12 20v2'/>"
        "<path d='m4.93 4.93 1.41 1.41'/><path d='m17.66 17.66 1.41 1.41'/>"
        "<path d='M2 12h2'/><path d='M20 12h2'/>"
        "<path d='m6.34 17.66-1.41 1.41'/><path d='m19.07 4.93-1.41 1.41'/></svg>"
    )
    moon_svg = (
        "<svg width='15' height='15' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='2' "
        "stroke-linecap='round' stroke-linejoin='round' class='dark:hidden shrink-0'>"
        "<path d='M12 3a6 6 0 0 0 9 9 9 9 0 1 1-9-9Z'/></svg>"
    )
    return _add_component(RawHtml(
        f"<button type='button' data-pdu-theme-toggle aria-label='Toggle dark mode' "
        f"onclick=\"(function(){{"
        f"  var html = document.documentElement;"
        f"  var isDark = html.classList.toggle('dark');"
        f"  html.setAttribute('data-theme', isDark ? 'dark' : 'light');"
        f"  try {{ localStorage.setItem('pdu-theme', isDark ? 'dark' : 'light'); }} catch(e){{}}"
        f"  if (window.PyDataUI && window.PyDataUI._reapplySavedPalette) window.PyDataUI._reapplySavedPalette();"
        f"}})()\" "
        f"class='pdu-theme-toggle px-3 py-2 rounded-xl border border-border bg-card hover:bg-muted text-foreground transition-all inline-flex items-center gap-2 text-xs font-medium cursor-pointer shadow-xs'>"
        f"{moon_svg}{sun_svg}<span>{escape_html(label)}</span>"
        f"</button>"
    ))


def theme_picker(
    presets: Optional[Union[List[str], str]] = None,
    show_mode_toggle: bool = True,
    title: Optional[str] = "Theme",
    **kwargs,
) -> Component:
    """Render a 0ms live interactive ThemePicker bar supporting instant preset & dark-mode switching."""
    from .components.navigation import ThemePicker
    return _add_component(ThemePicker(presets=presets, show_mode_toggle=show_mode_toggle, title=title, **kwargs))


def command_palette(
    items: Optional[List[Dict[str, str]]] = None,
    placeholder: str = "Type a command or search...",
    trigger_label: str = "Quick search...",
    show_trigger: bool = True,
    **kwargs,
) -> Component:
    """
    Add a Cmd+K / Ctrl+K Spotlight Command Palette to a Track 1 app with optional click trigger button.
    """
    from .components.shadcn import ShadCommandPalette
    palette = ShadCommandPalette(items=items or [], placeholder=placeholder, **kwargs)
    if not show_trigger:
        return _add_component(palette)
    trigger_html = (
        f"<button type='button' data-pdu-command-trigger='true' "
        f"class='pdu-command-trigger inline-flex items-center gap-2.5 px-3 py-1.5 rounded-xl border border-border "
        f"bg-card hover:bg-muted text-xs text-muted-foreground hover:text-foreground transition-colors cursor-pointer shadow-xs'>"
        f"<svg width='14' height='14' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='2'>"
        f"<circle cx='11' cy='11' r='7'/><path d='m21 21-4.3-4.3'/></svg>"
        f"<span>{escape_html(trigger_label)}</span>"
        f"<kbd class='rounded bg-muted px-1.5 py-0.5 text-[10px] font-mono text-muted-foreground border border-border/60'>⌘K</kbd>"
        f"</button>"
    )
    _add_component(RawHtml(trigger_html))
    return _add_component(palette)


# ============================================================================
# Layout Primitives & Context Managers
# ============================================================================

def sidebar() -> _ContainerContext:
    """
    Context manager to route subsequent widgets into the application sidebar.

    Example::

        with pdu.sidebar():
            pdu.title("Controls")
            pdu.slider("Temp", 0.0, 1.0)
    """
    active_sb = _active_page_sidebar.get()
    target = active_sb if active_sb is not None else _sidebar_components
    return _ContainerContext(target)


class ColumnContext:
    """Context manager representing a single responsive column."""
    def __init__(self, col_span: int = 1):
        self.children: List[Component] = []
        self.col_span = col_span

    def __enter__(self):
        _get_container_stack().append(self.children)
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        stack = _get_container_stack()
        if stack and stack[-1] is self.children:
            stack.pop()

    async def __aenter__(self):
        return self.__enter__()

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        return self.__exit__(exc_type, exc_val, exc_tb)

    def to_component(self) -> Component:
        return Box(*self.children, class_name="flex-1 min-w-0 space-y-4")

    def __getattr__(self, name: str) -> Any:
        try:
            import pydataui.dx as dx_mod
            if hasattr(dx_mod, name):
                fn = getattr(dx_mod, name)
                if callable(fn):
                    def method_proxy(*args, **kwargs):
                        with self:
                            return fn(*args, **kwargs)
                    return method_proxy
        except Exception:
            pass
        raise AttributeError(f"'{self.__class__.__name__}' object has no attribute '{name}'")


class _ColumnWrapper(Component):
    """Wrapper that renders multiple ColumnContext children side by side."""
    def __init__(self, cols: List[ColumnContext]):
        super().__init__()
        self.cols = cols

    def render(self, state_snapshot=None) -> str:
        cols_html = "".join(
            f"<div class='flex-1 min-w-0 space-y-4'>{c.to_component().render(state_snapshot)}</div>"
            for c in self.cols
        )
        return f"<div class='flex flex-col md:flex-row gap-6 w-full items-start my-3'>{cols_html}</div>"


def columns(spec: Union[int, List[Union[int, float]]]) -> List[ColumnContext]:
    """
    Split the current layout into flexible side-by-side columns.

    Example::

        col1, col2 = pdu.columns([1, 2])
        with col1:
            pdu.metric("Users", "10,400")
        with col2:
            pdu.line_chart(user_growth)
    """
    if isinstance(spec, int):
        spec = [1] * spec
    cols = [ColumnContext(int(w)) for w in spec]
    _add_component(_ColumnWrapper(cols))
    return cols


class _ExpanderWrapper(Component):
    """Wrapper that renders a styled, accessible HTML5 details/summary accordion."""
    def __init__(self, label: str, expanded: bool, children: List[Component]):
        super().__init__()
        self.label = label
        self.expanded = expanded
        self.children_list = children

    def render(self, state_snapshot=None) -> str:
        rendered_children = "".join(c.render(state_snapshot) for c in self.children_list)
        open_attr = " open" if self.expanded else ""
        return (
            f"<details class='pdu-expander border border-border rounded-xl bg-card/60 shadow-sm transition-all my-3'{open_attr}>"
            f"<summary class='px-4 py-3 font-medium cursor-pointer text-sm select-none hover:bg-muted/40 transition-colors rounded-xl flex items-center justify-between text-foreground'>"
            f"<span>{escape_html(self.label)}</span>"
            f"<span class='text-muted-foreground text-xs'>▼</span>"
            f"</summary>"
            f"<div class='px-4 py-4 border-t border-border/50 space-y-4'>{rendered_children}</div>"
            f"</details>"
        )


class _ExpanderContext:
    def __init__(self, label: str, expanded: bool = False):
        self.label = label
        self.expanded = expanded
        self.children: List[Component] = []

    def __enter__(self):
        _get_container_stack().append(self.children)
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        stack = _get_container_stack()
        if stack and stack[-1] is self.children:
            stack.pop()

    async def __aenter__(self):
        return self.__enter__()

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        return self.__exit__(exc_type, exc_val, exc_tb)

    def __getattr__(self, name: str) -> Any:
        try:
            import pydataui.dx as dx_mod
            if hasattr(dx_mod, name):
                fn = getattr(dx_mod, name)
                if callable(fn):
                    def method_proxy(*args, **kwargs):
                        with self:
                            return fn(*args, **kwargs)
                    return method_proxy
        except Exception:
            pass
        raise AttributeError(f"'{self.__class__.__name__}' object has no attribute '{name}'")


def expander(label: str, expanded: bool = False) -> _ExpanderContext:
    """
    Context manager to wrap widgets in a collapsible accordion panel.

    Example::

        with pdu.expander("Raw API JSON Response", expanded=False):
            pdu.write(raw_payload)
    """
    ctx = _ExpanderContext(label, expanded)
    _add_component(_ExpanderWrapper(label, expanded, ctx.children))
    return ctx


class _TabsWrapper(Component):
    """Client-side zero-latency tab switcher supporting expand, headless wizards, and pill/line styling."""
    def __init__(
        self,
        tab_names: List[str],
        tab_contexts: List[ColumnContext],
        expand: bool = False,
        hide_tab_buttons: bool = False,
        variant: str = "line",
        active_tab: int = 0,
        key: Optional[str] = None,
    ):
        super().__init__()
        self.tab_names = tab_names
        self.tab_contexts = tab_contexts
        self.expand = expand
        self.hide_tab_buttons = hide_tab_buttons
        self.variant = variant
        self.active_tab = active_tab
        self.key = key
        slug = key or hashlib.md5("_".join(tab_names).encode("utf-8")).hexdigest()[:8]
        self.tab_id = f"pdu_tabs_{slug}"

    def render(self, state_snapshot=None) -> str:
        headers = []
        panels = []
        active_idx = self.active_tab
        if self.key and self.key in session_state:
            try:
                active_idx = int(session_state[self.key])
            except (ValueError, TypeError):
                pass

        for i, (name, ctx) in enumerate(zip(self.tab_names, self.tab_contexts)):
            is_active = (i == active_idx)
            panel_id = f"{self.tab_id}-panel-{i}"
            btn_id = f"{self.tab_id}-btn-{i}"

            expand_cls = "flex-1 text-center" if self.expand else ""

            if self.variant == "pill":
                active_class = "pdu-tab-active bg-background text-primary font-semibold shadow-xs" if is_active else "text-muted-foreground hover:text-foreground"
                btn_base = "pdu-tab-btn px-4 py-2 text-xs font-medium rounded-lg transition-all cursor-pointer"
            else:
                active_class = "pdu-tab-active border-primary text-primary font-semibold" if is_active else "border-transparent text-muted-foreground hover:text-foreground hover:border-border"
                btn_base = "pdu-tab-btn px-4 py-2.5 text-sm font-medium border-b-2 transition-all cursor-pointer"

            headers.append(
                f"<button id='{btn_id}' type='button' data-pdu-tab='{panel_id}' aria-selected='{'true' if is_active else 'false'}' "
                f"class='{btn_base} {expand_cls} {active_class}'>"
                f"{escape_html(name)}"
                f"</button>"
            )

            rendered_children = "".join(c.render(state_snapshot) for c in ctx.children)
            hidden_cls = "" if is_active else " hidden pdu-tab-content-hidden"
            panels.append(
                f"<div id='{panel_id}' data-pdu-panel aria-hidden='{'false' if is_active else 'true'}' class='pdu-tab-panel p-4 space-y-4{hidden_cls}'>"
                f"{rendered_children}"
                f"</div>"
            )

        nav_style = "style='display: none;'" if self.hide_tab_buttons else ""
        if self.variant == "pill":
            nav_bar = f"<div class='pdu-tabs-pill flex gap-1 p-1 bg-muted/30 border-b border-border w-full select-none' {nav_style}>{''.join(headers)}</div>"
        else:
            nav_bar = f"<div class='pdu-tabs-nav flex border-b border-border bg-muted/20 px-2 w-full select-none' {nav_style}>{''.join(headers)}</div>"

        headless_cls = "pdu-tabs-headless" if self.hide_tab_buttons else ""
        expand_cls = "pdu-tabs-expand" if self.expand else ""

        return (
            f"<div id='{self.tab_id}' data-pdu-tabs='{self.tab_id}' data-pdu-tab-key='pdu-active-tab-{self.tab_id}' data-pdu-tab-variant='{self.variant}' "
            f"class='pdu-tabs-container w-full my-4 border border-border rounded-xl bg-card overflow-hidden shadow-sm {headless_cls} {expand_cls}'>"
            f"{nav_bar}"
            f"{''.join(panels)}"
            f"</div>"
        )


def tabs(
    tab_names: List[str],
    expand: bool = False,
    hide_tab_buttons: bool = False,
    variant: str = "line",
    active_tab: int = 0,
    key: Optional[str] = None,
    **kwargs
) -> List[ColumnContext]:
    """
    Create an interactive tabbed view container.

    :param tab_names: List of tab titles.
    :param expand: If True, distributes tab buttons equally across 100% of container width.
    :param hide_tab_buttons: If True, hides tab headers for headless multi-step onboarding & wizards.
    :param variant: Visual tab style ("line" or "pill").
    :param active_tab: Default active tab index.
    :param key: Session state key for programmatic tab switching.

    Example::

        tab_data, tab_chat = pdu.tabs(["Data View", "Agent Chat"], expand=True)
        with tab_data:
            pdu.write(df)
        with tab_chat:
            pdu.write("Chat history...")
    """
    contexts = [ColumnContext() for _ in tab_names]
    _add_component(_TabsWrapper(
        tab_names,
        contexts,
        expand=expand,
        hide_tab_buttons=hide_tab_buttons,
        variant=variant,
        active_tab=active_tab,
        key=key,
    ))
    return contexts


def container(
    *children: Component,
    height: Optional[Union[int, str]] = None,
    max_height: Optional[Union[int, str]] = None,
    border: bool = False,
    scroll: Optional[bool] = None,
    **kwargs
) -> Box:
    """
    Add a scoped container (Streamlit `st.container` equivalent).
    Supports both context manager syntax (`with pdu.container():`) and direct component insertion.

    Parameters:
    - height: Fixed height constraint (e.g. `300` or `"300px"`). Automatically enables smooth vertical scrolling (`overflow-y: auto`).
    - max_height: Maximum height constraint with auto scrolling.
    - border: If True, renders with a modern card border, padding, and subtle shadow.
    - scroll: Explicitly toggle scrolling (`True` enables `overflow-y: auto`).
    """
    base_cls = "w-full my-2"
    style_parts = []

    is_scrollable = scroll if scroll is not None else (height is not None or max_height is not None)
    if is_scrollable:
        base_cls += " overflow-y-auto"

    if height is not None:
        h_val = f"{height}px" if isinstance(height, (int, float)) or (isinstance(height, str) and str(height).isdigit()) else str(height)
        style_parts.append(f"height: {h_val}; max-height: {h_val}")
    elif max_height is not None:
        mh_val = f"{max_height}px" if isinstance(max_height, (int, float)) or (isinstance(max_height, str) and str(max_height).isdigit()) else str(max_height)
        style_parts.append(f"max-height: {mh_val}")

    if border:
        base_cls += " border border-border/80 rounded-2xl bg-card/60 p-6 shadow-sm"
    else:
        base_cls += " space-y-4"

    extra_cls = kwargs.pop("class_name", "")
    full_cls = f"{base_cls} {extra_cls}".strip() if extra_cls else base_cls

    existing_style = kwargs.pop("style", None)
    if existing_style:
        if isinstance(existing_style, str):
            style_parts.insert(0, existing_style.rstrip(";"))
        elif isinstance(existing_style, dict):
            for sk, sv in existing_style.items():
                style_parts.insert(0, f"{sk}: {sv}")

    final_style = "; ".join(style_parts) if style_parts else None
    return _add_component(Box(*children, class_name=full_cls, style=final_style, **kwargs))


def scrollable(
    *children: Component,
    height: Union[int, str] = 300,
    max_height: Optional[Union[int, str]] = None,
    direction: str = "y",
    border: bool = True,
    **kwargs
) -> Box:
    """
    Dedicated high-performance scrollable container (Streamlit `st.container(height=...)` equivalent).
    Supports `with pdu.scrollable(height=300):` to render fixed-height scrollable views with thin modern scrollbars.

    Parameters:
    - height: Height in pixels or CSS string (default: 300).
    - direction: 'y' (vertical scroll), 'x' (horizontal scroll), or 'both'.
    - border: If True, renders with a sleek card border and background.
    """
    overflow_cls = "overflow-y-auto" if direction == "y" else ("overflow-x-auto" if direction == "x" else "overflow-auto")
    return container(*children, height=height, max_height=max_height, border=border, scroll=True, class_name=overflow_cls, **kwargs)


def scroll_container(*children: Component, **kwargs) -> Box:
    """Alias for `scrollable`."""
    return scrollable(*children, **kwargs)


# ============================================================================
# Scoped Procedural Fragments, Guided Wizards & 3D WebGL Primitives
# ============================================================================

class _FragmentWrapper(Component):
    """Container component wrapping an isolated UI fragment."""
    def __init__(
        self,
        fragment_id: str,
        children: List[Component],
        run_every: Optional[Union[str, int, float]] = None,
        class_name: str = "",
        **kwargs
    ):
        super().__init__(**kwargs)
        self.id = fragment_id
        self.children_list = children
        self.run_every = run_every
        self.class_name = class_name

    def render(self, state_snapshot=None) -> str:
        attrs = []
        if self.run_every:
            interval_str = f"{self.run_every}s" if isinstance(self.run_every, (int, float)) or (isinstance(self.run_every, str) and str(self.run_every).isdigit()) else str(self.run_every)
            attrs.append(f'hx-get="/_pdu/event/ActionState/{self.id}"')
            attrs.append(f'hx-trigger="every {interval_str}"')
            attrs.append(f'hx-target="#{self.id}"')
            attrs.append('hx-swap="innerHTML"')
            attrs.append('data-pdu-silent="true"')
        
        token = _active_fragment_target.set(f"#{self.id}")
        try:
            rendered_children = "".join(c.render(state_snapshot) for c in self.children_list)
        finally:
            _active_fragment_target.reset(token)
        attr_str = " ".join(attrs)
        if attr_str:
            attr_str = " " + attr_str
        extra_cls = f" {self.class_name}" if self.class_name else ""
        return f"<div id='{self.id}' class='pdu-fragment w-full{extra_cls}'{attr_str}>{rendered_children}</div>"


def fragment(func: Optional[Callable] = None, *, run_every: Optional[Union[str, int, float]] = None, class_name: str = ""):
    """
    Decorator to create an isolated procedural UI fragment (Streamlit `st.fragment` equivalent).
    
    When widgets inside an `@pdu.fragment` trigger events, only this fragment's Python code
    is re-executed, and only this fragment's container in the DOM is swapped via HTMX.
    
    If `run_every` is specified (e.g. `run_every="3s"` or `run_every=5`), the fragment automatically
    polls the server on that recurring schedule, enabling real-time streaming without full-page re-renders.
    
    Example::
    
        @pdu.fragment(run_every="2s")
        def live_metrics():
            pdu.metric("Throughput", get_throughput())
            pdu.line_chart(get_history())
            
        @pdu.fragment
        def counter_box():
            val = pdu.session_state.get("c", 0)
            pdu.write(f"Count: {val}")
            if pdu.button("+1"):
                pdu.session_state["c"] = val + 1
    """
    def decorator(fn: Callable):
        frag_name = getattr(fn, "__name__", "frag")
        frag_id = f"frag_{frag_name}_{abs(hash(fn.__code__)) % 100000}"

        def fragment_action_handler(self=None, *args, **kwargs):
            frag_children: List[Component] = []
            stack = _get_container_stack()
            stack.append(frag_children)
            token_target = _active_fragment_target.set(f"#{frag_id}")
            try:
                sig = inspect.signature(fn)
                if len(sig.parameters) == 0:
                    fn()
                else:
                    call_k = {k: v for k, v in kwargs.items() if k in sig.parameters}
                    fn(**call_k)
                from .state import _current_snapshot
                snap = _current_snapshot.get() or {}
                content = "".join(c.render(snap) for c in frag_children)
            finally:
                _active_fragment_target.reset(token_target)
                if stack and stack[-1] is frag_children:
                    stack.pop()

            return HTMLResponse(content, status_code=200)

        fragment_action_handler.__name__ = frag_id
        setattr(ActionState, frag_id, fragment_action_handler)
        _callbacks[frag_id] = fragment_action_handler

        @functools.wraps(fn)
        def wrapper(*args, **kwargs):
            frag_children: List[Component] = []
            stack = _get_container_stack()
            stack.append(frag_children)
            token_target = _active_fragment_target.set(f"#{frag_id}")
            try:
                sig = inspect.signature(fn)
                if len(sig.parameters) == 0:
                    fn()
                else:
                    fn(*args, **kwargs)
            finally:
                _active_fragment_target.reset(token_target)
                if stack and stack[-1] is frag_children:
                    stack.pop()

            comp = _FragmentWrapper(frag_id, frag_children, run_every=run_every, class_name=class_name)
            return _add_component(comp)

        wrapper.__name__ = fn.__name__
        wrapper._fragment_id = frag_id
        return wrapper

    if func is not None and callable(func):
        return decorator(func)
    return decorator


def _render_suspense_components(captured: List[Component], res: Any, snap: Dict[str, Any]) -> str:
    """Render components collected (or returned) by a ``suspense`` boundary loader."""
    if captured:
        return "".join(c.render(snap) for c in captured)
    if isinstance(res, Component):
        return res.render(snap)
    if res is not None:
        return escape_html(str(res))
    return ""


async def _eval_suspense_slot_async(fn: Callable, session: Any, snapshot: Dict[str, Any], root_path: str) -> str:
    """Execute a ``suspense`` loader concurrently for single-connection streaming SSR."""
    import asyncio
    from .state import _current_root_path, _current_session, _current_snapshot

    async def _run_async() -> str:
        captured: List[Component] = []
        tok_sess = _current_session.set(session)
        tok_snap = _current_snapshot.set(snapshot)
        tok_root = _current_root_path.set(root_path)
        tok_stack = _active_container_stack.set([captured])
        try:
            res = fn()
            if inspect.isawaitable(res):
                res = await res
            return _render_suspense_components(captured, res, snapshot)
        finally:
            _active_container_stack.reset(tok_stack)
            _current_root_path.reset(tok_root)
            _current_snapshot.reset(tok_snap)
            _current_session.reset(tok_sess)

    def _run_sync() -> Any:
        captured: List[Component] = []
        tok_sess = _current_session.set(session)
        tok_snap = _current_snapshot.set(snapshot)
        tok_root = _current_root_path.set(root_path)
        tok_stack = _active_container_stack.set([captured])
        try:
            res = fn()
            if inspect.isawaitable(res):
                return ("awaitable", res, captured)
            return ("done", _render_suspense_components(captured, res, snapshot), captured)
        finally:
            _active_container_stack.reset(tok_stack)
            _current_root_path.reset(tok_root)
            _current_snapshot.reset(tok_snap)
            _current_session.reset(tok_sess)

    if inspect.iscoroutinefunction(fn):
        return await _run_async()
    status, payload, captured = await asyncio.to_thread(_run_sync)
    if status == "awaitable":
        tok_sess = _current_session.set(session)
        tok_snap = _current_snapshot.set(snapshot)
        tok_root = _current_root_path.set(root_path)
        tok_stack = _active_container_stack.set([captured])
        try:
            resolved = await payload
            return _render_suspense_components(captured, resolved, snapshot)
        finally:
            _active_container_stack.reset(tok_stack)
            _current_root_path.reset(tok_root)
            _current_snapshot.reset(tok_snap)
            _current_session.reset(tok_sess)
    return payload


def suspense(
    loader_fn: Optional[Callable] = None,
    *,
    fallback: Optional[Union[str, Component]] = None,
    skeleton_lines: int = 3,
    class_name: str = "",
):
    """
    Defer slow SSR work behind an instant loading boundary (Next.js ``<Suspense>`` equivalent).

    Renders ``fallback`` (or an animated skeleton) immediately on initial page load, then
    either streams inline ``<template>`` chunks over the single open response when the route
    uses ``stream=True``, or loads automatically via HTMX ``hx-trigger="load"``.

    Supports both direct calls (``pdu.suspense(load_analytics, fallback="Loading...")``)
    and decorator usage (``@pdu.suspense(fallback=...)``).
    """
    def _build_boundary(fn: Callable) -> Component:
        def _suspense_loader(**kwargs):
            captured: List[Component] = []
            stack = _get_container_stack()
            stack.append(captured)
            try:
                sig = inspect.signature(fn)
                if len(sig.parameters) == 0:
                    res = fn()
                else:
                    call_k = {k: v for k, v in kwargs.items() if k in sig.parameters}
                    res = fn(**call_k)
                if inspect.isawaitable(res):
                    import asyncio
                    try:
                        loop = asyncio.get_event_loop()
                        res = (
                            asyncio.run_coroutine_threadsafe(res, loop).result()
                            if loop.is_running()
                            else loop.run_until_complete(res)
                        )
                    except RuntimeError:
                        res = asyncio.run(res)
                from .state import _current_snapshot
                snap = _current_snapshot.get() or {}
                html_out = _render_suspense_components(captured, res, snap)
            finally:
                if stack and stack[-1] is captured:
                    stack.pop()
            return HTMLResponse(html_out, status_code=200)

        # Deterministic identity anchored on user loader bytecode/name across workers
        fn_code = getattr(fn, '__code__', None)
        _suspense_loader.__name__ = f"suspense_{getattr(fn, '__name__', 'fn')}"
        _suspense_loader.__qualname__ = f"{getattr(fn, '__qualname__', 'fn')}._suspense"
        _suspense_loader.__defaults__ = (
            getattr(fn, '__module__', ''),
            getattr(fn, '__qualname__', ''),
            fn_code.co_firstlineno if fn_code else 0,
            fn_code.co_code if fn_code else b'',
        )
        action_id = register_callback(_suspense_loader)

        if isinstance(fallback, Component):
            fb_html = fallback.render({})
        elif isinstance(fallback, str) and fallback:
            fb_html = f"<div class='text-sm text-muted-foreground p-4'>{escape_html(fallback)}</div>"
        else:
            widths = [90, 75, 60] if skeleton_lines >= 3 else [85] * max(1, skeleton_lines)
            bars = "".join(
                f"<div class='h-4 rounded bg-muted animate-pulse' style='width:{w}%;'></div>"
                for w in widths
            )
            fb_html = f"<div class='p-4 rounded-xl border border-border/60 bg-card/60 space-y-2.5'>{bars}</div>"

        cls = f"pdu-suspense w-full {class_name}".strip()
        stream_slots = _active_stream_slots.get()
        if stream_slots is not None:
            slot_id = f"suspense_{action_id}_{len(stream_slots)}"
            stream_slots.append((slot_id, fn))
            susp_html = (
                f"<div id='{slot_id}' class='{escape_html(cls)} pdu-stream-slot'>{fb_html}</div>"
            )
        else:
            susp_html = (
                f"<div id='suspense_{action_id}' class='{escape_html(cls)}' "
                f"hx-post='/_pdu/event/ActionState/{action_id}' hx-trigger='load' hx-swap='outerHTML'>"
                f"{fb_html}</div>"
            )
        return _add_component(RawHtml(susp_html))

    if loader_fn is not None and callable(loader_fn):
        return _build_boundary(loader_fn)

    def decorator(fn: Callable):
        @functools.wraps(fn)
        def wrapper():
            return _build_boundary(fn)
        return wrapper

    return decorator


class _LiveChannelWrapper(Component):
    """Container component connected to a WebSocket channel via HTMX ws extension."""

    def __init__(
        self,
        channel_name: str,
        children: Optional[List[Component]] = None,
        key: Optional[str] = None,
        class_name: str = "",
        tag: str = "div",
        ws_url: Optional[str] = None,
        **props
    ):
        super().__init__(*(children or []), **props)
        self.channel_name = channel_name
        self.key = key or f"pdu_live_{channel_name}"
        self.class_name = class_name
        self.tag = tag
        self.ws_url = ws_url or f"/_pdu/ws/{channel_name}"
        self.props = props

    def render(self, state_snapshot: Optional[Dict[str, Any]] = None) -> str:
        snap = state_snapshot or {}
        rendered_children = "".join(
            c.render(snap) if isinstance(c, Component) else str(c)
            for c in self.children
        )
        cls_str = f" class='{self.class_name}'" if self.class_name else ""
        return (
            f"<{self.tag} id='{self.key}' hx-ext='ws' ws-connect='{self.ws_url}'{cls_str}>"
            f"{rendered_children}"
            f"</{self.tag}>"
        )


@contextmanager
def live_channel(
    name: str,
    key: Optional[str] = None,
    class_name: str = "",
    tag: str = "div",
    ws_url: Optional[str] = None,
    **props
):
    """
    Live WebSocket Streaming Container for High-Throughput Real-Time Telemetry.

    Wraps children in an HTMX-WebSocket container connected to '/_pdu/ws/{name}'.
    Server pushes (via pdu.broadcast or @pdu.channel generator) surgical DOM updates
    directly into this container without HTTP polling overhead.

    Example::

        with pdu.live_channel("agent_telemetry"):
            pdu.metric("Throughput", "1.4k ops/s")
            pdu.line_chart(df)
    """
    children: List[Component] = []
    with _ContainerContext(children):
        yield
    comp = _LiveChannelWrapper(
        channel_name=name,
        children=children,
        key=key,
        class_name=class_name,
        tag=tag,
        ws_url=ws_url,
        **props
    )
    _add_component(comp)


class _WizardWrapper(Component):
    """Multi-step guided workflow wizard container."""
    def __init__(self, steps: List[str], current_step: int, step_contexts: List[ColumnContext], wizard_key: str, **kwargs):
        super().__init__(**kwargs)
        self.steps = steps
        self.current_step = max(0, min(current_step, len(steps) - 1))
        self.step_contexts = step_contexts
        self.wizard_key = wizard_key

    def render(self, state_snapshot=None) -> str:
        step_items = []
        for idx, name in enumerate(self.steps):
            is_done = idx < self.current_step
            is_active = idx == self.current_step
            
            if is_done:
                badge_cls = "bg-primary text-primary-foreground font-bold shadow-xs"
                badge_icon = "✓"
                text_cls = "text-foreground font-medium"
            elif is_active:
                badge_cls = "bg-primary text-primary-foreground font-bold ring-4 ring-primary/20 shadow-sm"
                badge_icon = str(idx + 1)
                text_cls = "text-primary font-bold"
            else:
                badge_cls = "bg-muted text-muted-foreground font-semibold"
                badge_icon = str(idx + 1)
                text_cls = "text-muted-foreground"

            connector = ""
            if idx > 0:
                conn_color = "bg-primary" if (is_done or is_active) else "bg-border"
                connector = f"<div class='flex-1 h-0.5 {conn_color} mx-2 transition-colors'></div>"

            step_items.append(f"{connector}<div class='flex items-center gap-2'><span class='w-7 h-7 rounded-full flex items-center justify-center text-xs {badge_cls}'>{badge_icon}</span><span class='text-xs md:text-sm {text_cls} whitespace-nowrap'>{escape_html(name)}</span></div>")

        indicator_html = f"<div class='flex items-center justify-between w-full p-4 mb-6 bg-muted/20 border border-border/80 rounded-2xl'>{''.join(step_items)}</div>"

        active_ctx = self.step_contexts[self.current_step]
        step_content = active_ctx.to_component().render(state_snapshot)

        prev_btn = ""
        if self.current_step > 0:
            prev_btn = f"<button type='button' onclick=\"const inp=document.getElementById('{self.wizard_key}_step');if(inp){{inp.value='{self.current_step - 1}';}};const f=this.closest('form');if(f){{const b=f.querySelector('button[type=submit]');if(b)b.click();}}\" class='px-4 py-2 text-xs font-semibold rounded-xl border border-border bg-card hover:bg-muted text-foreground transition cursor-pointer'>← Previous</button>"

        next_label = "Complete" if self.current_step == len(self.steps) - 1 else "Next Step →"
        next_step_val = self.current_step + 1 if self.current_step < len(self.steps) - 1 else self.current_step

        controls_html = (
            f"<div class='flex items-center justify-between pt-6 border-t border-border/60 mt-6'>"
            f"  <div>{prev_btn}</div>"
            f"  <button type='button' onclick=\"const inp=document.getElementById('{self.wizard_key}_step');if(inp){{inp.value='{next_step_val}';}};const f=this.closest('form');if(f){{const b=f.querySelector('button[type=submit]');if(b)b.click();}}\" class='px-5 py-2 text-xs font-semibold rounded-xl bg-primary text-primary-foreground hover:opacity-90 shadow-sm transition cursor-pointer'>{next_label}</button>"
            f"</div>"
        )

        return (
            f"<div class='pdu-wizard w-full my-4 border border-border/80 rounded-2xl p-6 bg-card shadow-sm'>"
            f"  <input type='hidden' id='{self.wizard_key}_step' name='{self.wizard_key}_step' value='{self.current_step}' />"
            f"  {indicator_html}"
            f"  <div class='min-h-[160px]'>{step_content}</div>"
            f"  {controls_html}"
            f"</div>"
        )


def wizard(steps: List[str], key: Optional[str] = None, **kwargs) -> List[ColumnContext]:
    """
    Create a guided multi-step wizard workflow (e.g. Onboarding, Checkout, Multi-Step Inquiry).
    
    Returns a list of step contexts corresponding to each step in `steps`.
    
    Example::
    
        step1, step2, step3 = pdu.wizard(["Contact Info", "Menu Selection", "Confirm"])
        with step1:
            pdu.text_input("Full Name", key="name")
        with step2:
            pdu.selectbox("Package", ["Kongu Feasts", "Royal Chettinad"])
        with step3:
            pdu.write("Review booking...")
    """
    wiz_key = key or f"_wizard_{generate_id('wiz')}"
    current_step = int(session_state.get(f"{wiz_key}_step", 0))
    contexts = [ColumnContext() for _ in steps]
    _add_component(_WizardWrapper(steps, current_step, contexts, wiz_key, **kwargs))
    return contexts


def model_viewer(
    src: str,
    alt: Optional[str] = "3D Interactive Model",
    auto_rotate: bool = True,
    camera_controls: bool = True,
    ar: bool = True,
    poster: Optional[str] = None,
    height: Union[int, str] = "450px",
    width: Union[int, str] = "100%",
    shadow_intensity: float = 1.0,
    background_color: str = "transparent",
    class_name: str = "",
    **kwargs
) -> Component:
    """
    Embed an interactive 3D model viewer supporting glTF/GLB models, AR, and orbit controls.
    
    Example::
    
        pdu.model_viewer(
            "https://modelviewer.dev/shared-assets/models/Astronaut.glb",
            height="500px",
            auto_rotate=True
        )
    """
    h_val = f"{height}px" if isinstance(height, (int, float)) or (isinstance(height, str) and str(height).isdigit()) else str(height)
    w_val = f"{width}px" if isinstance(width, (int, float)) or (isinstance(width, str) and str(width).isdigit()) else str(width)
    
    ar_attr = "ar" if ar else ""
    rotate_attr = "auto-rotate" if auto_rotate else ""
    controls_attr = "camera-controls" if camera_controls else ""
    poster_attr = f"poster='{escape_html(poster)}'" if poster else ""
    
    mv_id = generate_id("mv")
    html_code = (
        f"<script type='module' src='https://ajax.googleapis.com/ajax/libs/model-viewer/3.5.0/model-viewer.min.js'></script>"
        f"<div class='pdu-3d-model-container w-full rounded-2xl overflow-hidden border border-border/80 bg-card shadow-sm my-4 {class_name}'>"
        f"<model-viewer id='{mv_id}' src='{escape_html(src)}' alt='{escape_html(alt)}' "
        f"{controls_attr} {rotate_attr} {ar_attr} {poster_attr} shadow-intensity='{shadow_intensity}' "
        f"style='width: {w_val}; height: {h_val}; background-color: {background_color}; outline: none;' touch-action='pan-y'>"
        f"</model-viewer>"
        f"</div>"
    )
    return _add_component(RawHtml(html_code))


def client_toggle(
    label: str,
    target_id: str,
    action: str = "toggle",
    icon: Optional[str] = None,
    type: str = "secondary",
    class_name: str = "",
    **kwargs
) -> Component:
    """
    Add a zero-latency client-side toggle button that shows or hides elements without an ASGI round-trip.
    
    Example::
    
        pdu.client_toggle("Toggle Debug Log", target_id="debug_panel")
    """
    icon_html = f"<span class='mr-1.5'>{escape_html(icon)}</span>" if icon else ""
    btn_cls = "bg-primary text-primary-foreground hover:opacity-90" if type == "primary" else "bg-muted/80 hover:bg-muted text-foreground border border-border/80"
    
    clean_target = target_id.lstrip("#")
    if action == "show":
        js_action = f"const el = document.getElementById('{clean_target}'); if (el) {{ el.classList.remove('hidden'); el.style.display = 'block'; }}"
    elif action == "hide":
        js_action = f"const el = document.getElementById('{clean_target}'); if (el) {{ el.classList.add('hidden'); el.style.display = 'none'; }}"
    else:
        js_action = f"const el = document.getElementById('{clean_target}'); if (el) {{ if (el.classList.contains('hidden') || el.style.display === 'none') {{ el.classList.remove('hidden'); el.style.display = 'block'; }} else {{ el.classList.add('hidden'); el.style.display = 'none'; }} }}"
        
    html_code = (
        f"<button type='button' onclick=\"{js_action}\" "
        f"class='inline-flex items-center justify-center px-4 py-2 rounded-xl text-xs font-semibold transition-all cursor-pointer select-none shadow-xs {btn_cls} {class_name}'>"
        f"{icon_html}<span>{escape_html(label)}</span>"
        f"</button>"
    )
    return _add_component(RawHtml(html_code))


# ============================================================================
# Polymorphic Auto-Inspector: `pdu.write()`
# ============================================================================

class _LazyDataWrapper(Component):
    """Dynamically resolves and renders a LazyDataProxy once file data is available."""
    def __init__(self, proxy: Any, **kwargs):
        super().__init__()
        self.proxy = proxy
        self.kwargs = kwargs

    def render(self, state_snapshot=None) -> str:
        resolved = self.proxy._resolve() if hasattr(self.proxy, "_resolve") else self.proxy
        if resolved is None:
            return ""
        if isinstance(resolved, Component):
            return resolved.render(state_snapshot)
        from .components.data_science import DataFrameTable
        if hasattr(resolved, "to_pandas") or hasattr(resolved, "iloc") or type(resolved).__name__ in ("DataFrame", "Table") or isinstance(resolved, (list, dict)):
            return DataFrameTable(df=resolved, **self.kwargs).render(state_snapshot)
        return f"<div class='pdu-text text-sm my-2 text-foreground'>{escape_html(str(resolved))}</div>"


def write(*args: Any, **kwargs: Any) -> None:
    """
    Polymorphic auto-renderer. Automatically inspects passed objects and renders
    the optimal interactive component (DataFrames, Plotly, JSON, Markdown, Images, Text).

    Example::

        pdu.write("# Report Header")  # Rendered as Markdown
        pdu.write(df)                 # Rendered as interactive paginated table
        pdu.write({"status": "ok"})   # Rendered as interactive JSON tree viewer
        pdu.write(fig)                # Rendered as interactive Plotly or Matplotlib chart
    """
    for obj in args:
        if obj is None:
            continue
        if hasattr(obj, "_resolve") and type(obj).__name__ == "LazyDataProxy":
            _add_component(_LazyDataWrapper(obj, **kwargs))
            continue
        elif hasattr(obj, "get_data") and type(obj).__name__ == "FileUpload":
            _add_component(_LazyDataWrapper(obj.get_data(), **kwargs))
            continue
        elif isinstance(obj, Component):
            _add_component(obj)
        elif callable(obj):
            dataframe(obj, **kwargs)
        elif hasattr(obj, "to_pandas") or hasattr(obj, "iloc") or (type(obj).__name__ in ("DataFrame", "Table")):
            dataframe(obj, **kwargs)
        elif hasattr(obj, "to_plotly_json") or type(obj).__name__ == "Figure":
            plotly_chart(obj, **kwargs)
        elif hasattr(obj, "savefig") or hasattr(obj, "figure"):
            pyplot(obj, **kwargs)
        elif isinstance(obj, (dict, list)):
            json(obj, **kwargs)
        elif isinstance(obj, str):
            if any(sig in obj for sig in ("# ", "## ", "```", "* ", "- ", "1. ", "**", "|")):
                markdown(obj, **kwargs)
            else:
                text(obj, **kwargs)
        else:
            text(str(obj), **kwargs)


# ============================================================================
# Typography & Code
# ============================================================================

def title(text_content: str, font: str = "sans", **kwargs) -> Heading:
    """Add a top-level page title (H1) with optional serif typography and markdown formatting."""
    app = get_app()
    import re
    clean_title = re.sub(r'\*([^*]+)\*', r'\1', text_content)
    app.config.title = clean_title
    font_cls = "font-serif tracking-normal" if font == "serif" else "tracking-tight"
    if "*" in text_content:
        styled_html = re.sub(r'\*([^*]+)\*', r'<em class="font-serif italic font-normal text-primary">\1</em>', escape_html(text_content))
        return _add_component(Heading(RawHtml(styled_html), level=1, class_name=f"text-3xl md:text-5xl font-bold {font_cls} text-foreground leading-tight my-2", **kwargs))
    return _add_component(Heading(text_content, level=1, class_name=f"text-3xl md:text-5xl font-bold {font_cls} text-foreground leading-tight my-2", **kwargs))


def header(text_content: str, font: str = "sans", **kwargs) -> Heading:
    """Add a section header (H2) with optional serif typography and markdown formatting."""
    import re
    font_cls = "font-serif tracking-normal" if font == "serif" else "tracking-tight"
    if "*" in text_content:
        styled_html = re.sub(r'\*([^*]+)\*', r'<em class="font-serif italic font-normal text-primary">\1</em>', escape_html(text_content))
        return _add_component(Heading(RawHtml(styled_html), level=2, class_name=f"text-2xl md:text-3xl font-semibold {font_cls} text-foreground leading-snug my-2", **kwargs))
    return _add_component(Heading(text_content, level=2, class_name=f"text-2xl md:text-3xl font-semibold {font_cls} text-foreground leading-snug my-2", **kwargs))


def subheader(text_content: str, font: str = "sans", **kwargs) -> Heading:
    """Add a section subheader (H3) with optional serif typography and markdown formatting."""
    import re
    font_cls = "font-serif tracking-normal" if font == "serif" else "tracking-tight"
    if "*" in text_content:
        styled_html = re.sub(r'\*([^*]+)\*', r'<em class="font-serif italic font-normal text-primary">\1</em>', escape_html(text_content))
        return _add_component(Heading(RawHtml(styled_html), level=3, class_name=f"text-xl md:text-2xl font-medium {font_cls} text-foreground my-1.5", **kwargs))
    return _add_component(Heading(text_content, level=3, class_name=f"text-xl md:text-2xl font-medium {font_cls} text-foreground my-1.5", **kwargs))


def caption(text_content: str, **kwargs) -> Text:
    """Add small caption text."""
    return _add_component(Text(text_content, class_name="text-xs text-muted-foreground", **kwargs))


def text(content: str, **kwargs) -> Text:
    """Add body text element."""
    return _add_component(Text(content, class_name="text-sm text-foreground leading-relaxed", **kwargs))


def markdown(content: str, **kwargs) -> Markdown:
    """Add rendered GitHub-flavored markdown."""
    return _add_component(Markdown(content, **kwargs))


def code(content: str, language: str = "python", filename: Optional[str] = None, **kwargs) -> Component:
    """Add a styled syntax code block with optional filename header, language badge, and one-click copy."""
    from .components.data_science import CodeBlock
    return _add_component(CodeBlock(content, language=language, filename=filename, **kwargs))


# ============================================================================
# Metric & KPI Display
# ============================================================================

def metric(
    label: str,
    value: Any,
    delta: Optional[str] = None,
    delta_color: str = "normal",
    change: Optional[str] = None,
    color: Optional[str] = None,
    help: Optional[str] = None,
    dataset: Optional[str] = None,
    col: Optional[str] = None,
    agg: str = "sum",
    filters: Any = None,
    fmt: Optional[str] = None,
    **kwargs
) -> MetricCard:
    if help:
        help_badge = f"<span class='group relative inline-flex items-center text-muted-foreground/70 hover:text-foreground cursor-help text-[11px] w-3.5 h-3.5 rounded-full border border-border/80 justify-center select-none ml-1'>?<span class='hidden group-hover:block absolute bottom-full left-1/2 -translate-x-1/2 mb-1.5 px-2 py-1 text-[11px] font-normal text-popover-foreground bg-popover border border-border/80 rounded-md shadow-lg pointer-events-none whitespace-normal min-w-[140px] max-w-xs text-center z-50'>{escape_html(help)}</span></span>"
        label = f"{label} {help_badge}" 
    """
    Render a high-impact KPI metric card with value, optional change delta, custom accent color, and badges.

    :param label: Title of the metric.
    :param value: Main display value (e.g., "$45,200", "1.4M").
    :param delta: Change indicator (e.g., "+12.4%", "-2.1ms").
    :param delta_color: "normal", "inverse", or "off".
    :param color: Custom accent color (preset name like "emerald", CSS name like "grey", or hex "#6366f1").
    """
    d = delta if delta is not None else change
    delta_type = "positive" if (d and str(d).startswith("+")) else ("negative" if (d and str(d).startswith("-")) else "neutral")
    if delta_color == "inverse":
        delta_type = "negative" if delta_type == "positive" else "positive"
    return _add_component(
        MetricCard(
            title=label,
            value=value,
            delta=d or "",
            delta_type=delta_type,
            color=color,
            dataset=dataset,
            col=col,
            agg=agg,
            filters=filters,
            fmt=fmt,
            **kwargs,
        )
    )


# ============================================================================
# Status & Feedback Notifications
# ============================================================================

def success(message: str, icon: str = "✓") -> Component:
    """Display a green success banner."""
    return _add_component(RawHtml(
        f"<div class='p-4 rounded-xl bg-emerald-500/10 border border-emerald-500/30 text-emerald-600 dark:text-emerald-400 flex items-center gap-3 text-sm my-2 shadow-sm'>"
        f"<span class='font-bold select-none'>{escape_html(icon)}</span><span>{escape_html(message)}</span></div>"
    ))


def info(message: str, icon: str = "ℹ") -> Component:
    """Display a blue informational banner."""
    return _add_component(RawHtml(
        f"<div class='p-4 rounded-xl bg-blue-500/10 border border-blue-500/30 text-blue-600 dark:text-blue-400 flex items-center gap-3 text-sm my-2 shadow-sm'>"
        f"<span class='font-bold select-none'>{escape_html(icon)}</span><span>{escape_html(message)}</span></div>"
    ))


def warning(message: str, icon: str = "⚠") -> Component:
    """Display an amber warning banner."""
    return _add_component(RawHtml(
        f"<div class='p-4 rounded-xl bg-amber-500/10 border border-amber-500/30 text-amber-600 dark:text-amber-400 flex items-center gap-3 text-sm my-2 shadow-sm'>"
        f"<span class='font-bold select-none'>{escape_html(icon)}</span><span>{escape_html(message)}</span></div>"
    ))


def error(message: str, icon: str = "✕") -> Component:
    """Display a red error banner."""
    return _add_component(RawHtml(
        f"<div class='p-4 rounded-xl bg-rose-500/10 border border-rose-500/30 text-rose-600 dark:text-rose-400 flex items-center gap-3 text-sm my-2 shadow-sm'>"
        f"<span class='font-bold select-none'>{escape_html(icon)}</span><span>{escape_html(message)}</span></div>"
    ))


def toast(message: str, variant: str = "info", duration: int = 3500, icon: Optional[str] = None) -> Component:
    """Trigger a themed floating toast notification with dismiss button and optional auto-hide."""
    dot_colors = {
        "success": "#10b981",
        "error": "#ef4444",
        "danger": "#ef4444",
        "warning": "#f59e0b",
        "info": "var(--pdu-color-primary, #3b82f6)",
    }
    dot = dot_colors.get(variant, dot_colors["info"])
    tid = generate_id("toast")
    prefix = f"<span>{escape_html(icon)}</span>" if icon else f"<span class='inline-block w-2 h-2 rounded-full shrink-0' style='background-color:{dot};'></span>"
    timer = (
        f"<script>setTimeout(function(){{ var el=document.getElementById('{tid}'); if(el) el.remove(); }}, {int(duration)});</script>"
        if duration and duration > 0 else ""
    )
    return _add_component(RawHtml(
        f"<div id='{tid}' role='status' aria-live='polite' class='pdu-toast pdu-toast-{escape_html(variant)} pdu-toast-bottom-right'>"
        f"{prefix}"
        f"<span class='pdu-toast-message text-sm font-medium'>{escape_html(message)}</span>"
        f"<button type='button' class='pdu-toast-close' aria-label='Dismiss notification' onclick='var t=this.closest(\".pdu-toast\");if(t)t.remove();'>&times;</button>"
        f"</div>{timer}"
    ))


class _SpinnerContext:
    def __init__(self, text_msg: str = "Loading...", preset: str = "circle", size: str = "md", **kwargs):
        self.text_msg = text_msg
        self.preset = preset
        self.size = size
        self.kwargs = kwargs
        from .components.feedback import Loader
        self.loader_comp = Loader(text=text_msg, preset=preset, size=size, **kwargs)

    def __enter__(self):
        _add_component(self.loader_comp)
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        pass

    def render(self, state_snapshot=None) -> str:
        return self.loader_comp.render(state_snapshot)


def spinner(
    text_msg: str = "Loading...",
    preset: str = "circle",
    size: str = "md",
    dots_position: str = "start",
    center: bool = False,
    **kwargs
) -> _SpinnerContext:
    """
    Render a modern loading animation with visual presets, or use as a context manager (`with pdu.spinner("Thinking...", preset="dots"):`).

    Available Presets:
    - 'circle': Smooth SVG spinning ring + text (circle() {text})
    - 'dots': Staggered bouncing dots + text (... {text} or {text} ...)
    - 'pulse': Glowing radar beacon + text
    - 'bars': Equalizer wave bars + text
    - 'shimmer': Shimmering pulse text
    """
    return _SpinnerContext(text_msg=text_msg, preset=preset, size=size, dots_position=dots_position, center=center, **kwargs)


def loader(
    text: Optional[str] = None,
    preset: str = "circle",
    size: str = "md",
    dots_position: str = "start",
    center: bool = False,
    **kwargs
) -> Component:
    """
    Add a dedicated loading animation widget to the page with essential visual presets.

    Example::

        pdu.loader("Analyzing cluster telemetry...", preset="circle")
        pdu.loader("Copilot thinking...", preset="dots")
        pdu.loader("Audio stream synthesizing...", preset="bars")
        pdu.loader("Live telemetry connection active", preset="pulse")
        pdu.loader("Preparing response...", preset="shimmer")
    """
    from .components.feedback import Loader
    return _add_component(Loader(text=text, preset=preset, size=size, dots_position=dots_position, center=center, **kwargs))


def skeleton(
    lines: int = 1,
    width: Optional[Union[int, str]] = None,
    height: Optional[Union[int, str]] = None,
    variant: str = "rectangle",
    rounded: str = "xl",
    **kwargs
) -> Component:
    """
    Render shimmering placeholder skeleton cards or lines while data is loading.

    Example::

        pdu.skeleton(lines=4)
        pdu.skeleton(height=240, rounded="2xl")
    """
    from .components.feedback import Skeleton
    return _add_component(Skeleton(width=width, height=height, variant=variant, lines=lines, rounded=rounded, **kwargs))


def progress(value: int, text_label: str = "") -> Component:
    """Display a smooth progress bar."""
    return _add_component(Progress(value=value, max=100, show_label=bool(text_label)))


# ============================================================================
# Interactive Charts & Data Science Visualizations
# ============================================================================

def _resolve_color(c: Any) -> str:
    """Resolve theme preset names, CSS color aliases, or raw hex/rgb into valid color strings."""
    if not isinstance(c, str):
        return str(c)
    clean = c.strip().lower()
    if clean in THEME_PRESETS:
        return THEME_PRESETS[clean]["primary"]
    CSS_COLOR_MAP = {
        "grey": "#71717a",
        "gray": "#71717a",
        "zinc": "#71717a",
        "slate": "#64748b",
        "stone": "#78716c",
        "neutral": "#737373",
        "blue": "#3b82f6",
        "green": "#22c55e",
        "emerald": "#10b981",
        "teal": "#14b8a6",
        "cyan": "#06b6d4",
        "indigo": "#6366f1",
        "violet": "#8b5cf6",
        "purple": "#a855f7",
        "fuchsia": "#d946ef",
        "pink": "#ec4899",
        "rose": "#f43f5e",
        "red": "#ef4444",
        "orange": "#f97316",
        "amber": "#f59e0b",
        "yellow": "#eab308",
        "black": "#09090b",
        "white": "#ffffff",
    }
    return CSS_COLOR_MAP.get(clean, c)


def _color_alpha(hex_or_named: str, alpha: Union[str, float] = "33") -> str:
    """Safely apply alpha transparency to hex, theme tokens, or named colors."""
    col = _resolve_color(hex_or_named)
    alpha_hex = f"{max(0, min(255, int(alpha * 255))):02x}" if isinstance(alpha, (int, float)) else str(alpha)
    if col.startswith("#"):
        c = col.lstrip("#")
        if len(c) == 3:
            c = "".join(x * 2 for x in c)
        if len(c) == 6:
            return f"#{c}{alpha_hex}"
        if len(c) == 8:
            return f"#{c[:6]}{alpha_hex}"
    return col


def _normalize_chart_data(
    data: Any,
    chart_type: str = "line",
    color: Optional[Union[str, List[str]]] = None
) -> Dict[str, Any]:
    """Helper to convert Pandas, list, or dict structures into Chart.js format."""
    theme_val = _page_config.get("theme", "zinc")
    primary_color = "#3b82f6"
    if isinstance(theme_val, str):
        theme_clean = theme_val.strip().lower()
        if theme_clean in THEME_PRESETS:
            primary_color = THEME_PRESETS[theme_clean]["primary"]
        elif theme_val.startswith("#"):
            primary_color = theme_val
    elif isinstance(theme_val, dict) and "primary" in theme_val:
        primary_color = theme_val["primary"]

    default_palette = [primary_color, "#10b981", "#8b5cf6", "#f59e0b", "#ef4444", "#06b6d4"]

    has_custom_color = color is not None
    if isinstance(color, str):
        custom_single = _resolve_color(color)
        colors = [custom_single]
    elif isinstance(color, (list, tuple)) and len(color) > 0:
        custom_single = None
        colors = [_resolve_color(c) for c in color]
    else:
        custom_single = None
        colors = default_palette

    # 1. Pandas DataFrame
    if hasattr(data, "columns") and hasattr(data, "values"):
        labels = [str(x) for x in data.index]
        datasets = []
        for i, col_name in enumerate(data.columns):
            c = custom_single if custom_single else colors[i % len(colors)]
            datasets.append({
                "label": str(col_name),
                "data": [None if (v != v) else v for v in data[col_name].tolist()],
                "borderColor": c,
                "backgroundColor": _color_alpha(c, "40") if chart_type in ("area", "bar") else c,
                "fill": chart_type == "area",
            })
        return {"labels": labels, "datasets": datasets}

    # 2. List or Tuple of numbers
    if isinstance(data, (list, tuple)):
        labels = [str(i + 1) for i in range(len(data))]
        if chart_type == "bar":
            bar_colors = custom_single if custom_single else [colors[i % len(colors)] for i in range(len(data))]
            bg_colors = _color_alpha(custom_single, "40") if custom_single else [_color_alpha(c, "40") for c in bar_colors]
        else:
            bar_colors = custom_single or primary_color
            bg_colors = _color_alpha(bar_colors, "33") if chart_type == "area" else bar_colors

        return {
            "labels": labels,
            "datasets": [{
                "label": "Value",
                "data": list(data),
                "borderColor": bar_colors,
                "backgroundColor": bg_colors,
                "borderWidth": 1,
                "borderRadius": 6 if chart_type == "bar" else 0,
                "fill": chart_type == "area",
            }],
        }

    # 3. Dict of categories or series:
    #    a) {"lat1": 140, "lat2": 110} (Single-series categorical)
    #    b) {"Series A": [10, 20], "Series B": [15, 25]} (Multi-series)
    if isinstance(data, dict):
        if not data:
            return {"labels": [], "datasets": []}
        if "datasets" in data and isinstance(data["datasets"], list):
            return data

        first_val = next(iter(data.values()))
        if isinstance(first_val, (int, float)) or (isinstance(first_val, str) and not isinstance(first_val, (list, tuple, dict))):
            labels = [str(k) for k in data.keys()]
            vals = [float(v) if isinstance(v, (int, float)) else v for v in data.values()]
            if chart_type == "bar":
                bar_colors = custom_single if custom_single else [colors[i % len(colors)] for i in range(len(vals))]
                bg_colors = _color_alpha(custom_single, "40") if custom_single else [_color_alpha(c, "40") for c in (bar_colors if isinstance(bar_colors, list) else [bar_colors]*len(vals))]
            else:
                bar_colors = custom_single or primary_color
                bg_colors = _color_alpha(bar_colors, "33") if chart_type == "area" else bar_colors

            return {
                "labels": labels,
                "datasets": [{
                    "label": "Value",
                    "data": vals,
                    "borderColor": bar_colors,
                    "backgroundColor": bg_colors,
                    "borderWidth": 1,
                    "borderRadius": 6 if chart_type == "bar" else 0,
                    "fill": chart_type == "area",
                }],
            }

        datasets = []
        max_len = 0
        for i, (k, vals) in enumerate(data.items()):
            if isinstance(vals, (list, tuple)):
                max_len = max(max_len, len(vals))
                c = custom_single if custom_single else colors[i % len(colors)]
                datasets.append({
                    "label": str(k),
                    "data": list(vals),
                    "borderColor": c,
                    "backgroundColor": _color_alpha(c, "40") if chart_type in ("area", "bar") else c,
                    "borderWidth": 1,
                    "borderRadius": 6 if chart_type == "bar" else 0,
                    "fill": chart_type == "area",
                })
        labels = [str(i + 1) for i in range(max_len)]
        return {"labels": labels, "datasets": datasets}

    return {"labels": [], "datasets": []}


def line_chart(
    data: Any,
    width: Optional[str] = None,
    height: str = "320px",
    color: Optional[Union[str, List[str]]] = None,
    options: Optional[Dict[str, Any]] = None,
    **kwargs
) -> Chart:
    """Render a responsive multi-series line chart with optional custom color / palette."""
    c = color if color is not None else kwargs.pop("color", None)
    chart_data = _normalize_chart_data(data, "line", color=c)
    opts = {"responsive": True, "maintainAspectRatio": False}
    if len(chart_data.get("datasets", [])) == 1:
        opts["plugins"] = {"legend": {"display": False}}
    if options:
        opts.update(options)
    return _add_component(Chart(type="line", data=chart_data, options=opts, width=width, height=height, **kwargs))


def bar_chart(
    data: Any,
    width: Optional[str] = None,
    height: str = "320px",
    color: Optional[Union[str, List[str]]] = None,
    options: Optional[Dict[str, Any]] = None,
    **kwargs
) -> Chart:
    """Render a responsive bar chart with optional custom single color or multiple-color palette."""
    c = color if color is not None else kwargs.pop("color", None)
    chart_data = _normalize_chart_data(data, "bar", color=c)
    opts = {
        "responsive": True,
        "maintainAspectRatio": False,
        "scales": {
            "y": {"beginAtZero": True}
        }
    }
    if len(chart_data.get("datasets", [])) == 1:
        opts["plugins"] = {"legend": {"display": False}}
    if options:
        opts.update(options)
    return _add_component(Chart(type="bar", data=chart_data, options=opts, width=width, height=height, **kwargs))


def area_chart(
    data: Any,
    width: Optional[str] = None,
    height: str = "320px",
    color: Optional[Union[str, List[str]]] = None,
    options: Optional[Dict[str, Any]] = None,
    **kwargs
) -> Chart:
    """Render a responsive filled area chart with optional custom color / palette."""
    c = color if color is not None else kwargs.pop("color", None)
    chart_data = _normalize_chart_data(data, "area", color=c)
    opts = {"responsive": True, "maintainAspectRatio": False}
    if len(chart_data.get("datasets", [])) == 1:
        opts["plugins"] = {"legend": {"display": False}}
    if options:
        opts.update(options)
    return _add_component(Chart(type="line", data=chart_data, options=opts, width=width, height=height, **kwargs))


def scatter_chart(
    data: Any,
    width: Optional[str] = None,
    height: str = "320px",
    color: Optional[Union[str, List[str]]] = None,
    **kwargs
) -> Chart:
    """Render a responsive scatter chart with optional custom color."""
    c = color if color is not None else kwargs.pop("color", None)
    chart_data = _normalize_chart_data(data, "scatter", color=c)
    return _add_component(Chart(type="scatter", data=chart_data, width=width, height=height, **kwargs))


def plotly_chart(
    figure: Any = None,
    use_container_width: bool = True,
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
) -> Component:
    """Render an interactive Plotly figure via client-side ``Plotly.react()`` updates."""
    return _add_component(
        PlotlyChart(
            figure=figure,
            height=height,
            data_url=data_url,
            watch_keys=watch_keys,
            dataset=dataset,
            filters=filters,
            x=x,
            y=y,
            kind=kind,
            color=color,
            agg=agg,
            cols=cols,
            **kwargs,
        )
    )


def pyplot(fig: Any = None, **kwargs) -> Component:
    """Render a Matplotlib or Seaborn figure cleanly as high-res PNG."""
    if fig is None:
        try:
            import matplotlib.pyplot as plt
            fig = plt.gcf()
        except Exception:
            return _add_component(Text("Matplotlib is not installed. Run: pip install matplotlib"))
    buf = io.BytesIO()
    fig.savefig(buf, format="png", bbox_inches="tight")
    buf.seek(0)
    b64 = base64.b64encode(buf.read()).decode("utf-8")
    return _add_component(RawHtml(f"<img src='data:image/png;base64,{b64}' class='rounded-xl border border-border shadow-sm max-w-full my-3' />"))


def dataframe(
    df: Any,
    max_rows: int = 100,
    dataset: Optional[str] = None,
    filters: Any = None,
    **kwargs,
) -> DataFrameTable:
    """Render a Pandas / Polars DataFrame as an interactive, styled table."""
    if hasattr(df, "to_pandas") and not hasattr(df, "iloc") and not callable(df):
        try:
            df = df.to_pandas()
        except Exception:
            pass
    return _add_component(DataFrameTable(df=df, max_rows=max_rows, dataset=dataset, filters=filters, **kwargs))


def virtual_table(
    source: Any,
    page_size: int = 50,
    height: str = "480px",
    columns: Optional[List[str]] = None,
    searchable: bool = True,
    sortable: bool = True,
    **kwargs,
) -> VirtualTable:
    """
    Render a server-sliced table for very large datasets (1M+ rows).

    Only ``page_size`` rows are present in the DOM at a time; sorting, search,
    and pagination fetch slices from ``/_pdu/vtable/{id}``. Accepts pandas DataFrames,
    polars DataFrames, DuckDB relations, Arrow tables, or a callable returning
    ``(rows, total, columns)``.

    Example::

        pdu.virtual_table(df, page_size=50, height="520px")
    """
    return _add_component(VirtualTable(
        source=source,
        page_size=page_size,
        height=height,
        columns=columns,
        searchable=searchable,
        sortable=sortable,
        **kwargs,
    ))


def table(data: Any, columns: Optional[List[str]] = None, **kwargs) -> DataTable:
    """Render a structured data table."""
    return _add_component(DataTable(data=data, columns=columns, **kwargs))


def read_csv(source: Any, **kwargs) -> Any:
    """
    Convenience helper to read CSV data from an UploadedFile, string, bytes, or file path into a pandas DataFrame.

    Example::

        def handle_upload(file):
            df = pdu.read_csv(file)  # or pd.read_csv(file)
            pdu.session_state.df = df
    """
    import io
    import pandas as pd
    if hasattr(source, "to_pandas"):
        return source.to_pandas(**kwargs)
    if hasattr(source, "content"):
        return pd.read_csv(io.BytesIO(source.content), **kwargs)
    if isinstance(source, bytes):
        return pd.read_csv(io.BytesIO(source), **kwargs)
    if isinstance(source, str):
        if "\n" in source or "," in source:
            return pd.read_csv(io.StringIO(source), **kwargs)
        return pd.read_csv(source, **kwargs)
    return pd.read_csv(source, **kwargs)


def json(data: Any, max_height: str = "400px", **kwargs) -> Component:
    """Render an interactive, collapsible JSON tree viewer."""
    return _add_component(JSONViewer(data=data, max_height=max_height, **kwargs))


# ============================================================================
# Input Widgets & Forms
# ============================================================================

class _FormWrapper(Component):
    """
    Renders an HTML5 form container wired to HTMX for batched form submission.
    """
    def __init__(self, key: str, children: List[Component], clear_on_submit: bool = False, border: bool = True, class_name: str = "", persist_draft: bool = False):
        super().__init__()
class _FormWrapper(Component):
    """Batched form container supporting HTMX + progressive non-JS POST submission."""
    def __init__(
        self,
        key: str,
        children: List[Component],
        clear_on_submit: bool = False,
        border: bool = True,
        class_name: str = "",
        persist_draft: bool = False,
        form_ctx: Optional["_FormContext"] = None,
        redirect_to: Optional[str] = None,
    ):
        super().__init__()
        self.key = key
        self.children_list = children
        self.clear_on_submit = clear_on_submit
        self.border = border
        self.class_name = class_name
        self.persist_draft = persist_draft
        self.form_ctx = form_ctx
        self.redirect_to = redirect_to

    def render(self, state_snapshot=None) -> str:
        schema_attr = ""
        form_schema = getattr(self.form_ctx, "schema", None) if self.form_ctx else None
        if form_schema is not None:
            rules = extract_pydantic_client_rules(form_schema)
            if rules:
                apply_client_rules_to_components(self.children_list, rules)
                schema_attr = f" data-pdu-schema='{escape_html(_json_mod.dumps(rules, default=str))}'"
        rendered_children = "".join(c.render(state_snapshot) for c in self.children_list)
        border_cls = "border border-border/80 rounded-2xl bg-card/60 p-6 space-y-4 shadow-sm" if self.border else "space-y-4"
        reset_attr = " hx-on::after-request='this.reset()'" if self.clear_on_submit else ""
        draft_attr = f" data-pdu-draft-scope='{escape_html(self.key)}'" if self.persist_draft else ""
        action_id = getattr(self.form_ctx, "action_id", None) if self.form_ctx else None
        action_attr = f" method='post' action='/_pdu/event/ActionState/{escape_html(action_id)}'" if action_id else " method='post'"
        csrf_hidden = ""
        try:
            from .state import _current_session
            from .middleware.security import csrf_token
            sess = _current_session.get()
            if sess is not None:
                csrf_hidden = f"<input type='hidden' name='csrf_token' value='{escape_html(csrf_token(sess))}' />"
        except Exception:
            pass
        redirect_hidden = (
            f"<input type='hidden' name='_redirect_after' value='{escape_html(self.redirect_to)}' />"
            if self.redirect_to else ""
        )
        errors_html = ""
        errs = get_form_errors(self.key)
        if errs:
            err_items = "".join(
                f"<li><strong>{escape_html(k)}:</strong> {escape_html(v)}</li>"
                for k, v in errs.items()
            )
            errors_html = (
                f"<div class='pdu-form-errors rounded-xl border border-red-500/40 bg-red-500/10 p-3 text-xs text-red-600 dark:text-red-300'>"
                f"<ul class='list-disc pl-4 space-y-0.5'>{err_items}</ul></div>"
            )
        return (
            f"<form id='form_{escape_html(self.key)}'{action_attr} class='pdu-form {border_cls} {self.class_name}'{reset_attr}{draft_attr}{schema_attr}>"
            f"<input type='hidden' name='_form_key' value='{escape_html(self.key)}' />"
            f"{csrf_hidden}{redirect_hidden}{errors_html}"
            f"{rendered_children}"
            f"</form>"
        )


class _FormContext:
    def __init__(
        self,
        key: str,
        clear_on_submit: bool = False,
        border: bool = True,
        persist_draft: bool = False,
        schema: Any = None,
    ):
        self.key = key
        self.clear_on_submit = clear_on_submit
        self.border = border
        self.persist_draft = persist_draft
        self.schema = schema
        self.action_id: Optional[str] = None
        self.children: List[Component] = []

    def __enter__(self):
        _get_container_stack().append(self.children)
        _active_form_stack.append(self)
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        if _active_form_stack and _active_form_stack[-1] is self:
            _active_form_stack.pop()
        stack = _get_container_stack()
        if stack and stack[-1] is self.children:
            stack.pop()

    async def __aenter__(self):
        return self.__enter__()

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        return self.__exit__(exc_type, exc_val, exc_tb)

    def __getattr__(self, name: str) -> Any:
        try:
            import pydataui.dx as dx_mod
            if hasattr(dx_mod, name):
                fn = getattr(dx_mod, name)
                if callable(fn):
                    def method_proxy(*args, **kwargs):
                        with self:
                            return fn(*args, **kwargs)
                    return method_proxy
        except Exception:
            pass
        raise AttributeError(f"'{self.__class__.__name__}' object has no attribute '{name}'")


def get_form_errors(form_key: str) -> Dict[str, str]:
    """Return latest field-level Pydantic validation errors for a ``pdu.form(key=...)``."""
    raw = session_state.get(f"_form_errors_{form_key}")
    return dict(raw) if isinstance(raw, dict) else {}


def form(
    key: str,
    clear_on_submit: bool = False,
    border: bool = True,
    persist_draft: bool = False,
    schema: Any = None,
    redirect_to: Optional[str] = None,
    **kwargs,
) -> _FormContext:
    """
    Context manager to create a batched form container (Streamlit `st.form` equivalent).
    Supports progressive non-JS HTML POST + 303 PRG redirects, ``persist_draft=True``,
    and optional Pydantic ``schema=MyModel`` validation capturing per-field errors.
    """
    ctx = _FormContext(key, clear_on_submit=clear_on_submit, border=border, persist_draft=persist_draft, schema=schema)
    _add_component(_FormWrapper(key, ctx.children, clear_on_submit=clear_on_submit, border=border, persist_draft=persist_draft, form_ctx=ctx, redirect_to=redirect_to, **kwargs))
    return ctx


class FormSubmitButton(Component):
    """Submit button for a form supporting both callback and boolean evaluation."""
    def __init__(self, label: str, action_id: str, was_submitted: bool = False, type: str = "primary", **kwargs):
        super().__init__()
        self.label = label
        self.action_id = action_id
        self.was_submitted = was_submitted
        self.btn_type = type

    def __bool__(self) -> bool:
        return self.was_submitted

    def render(self, state_snapshot=None) -> str:
        target = _active_fragment_target.get() or "#pdu-root"
        action_attr = (
            f'hx-post="/_pdu/event/ActionState/{self.action_id}" '
            f'hx-target="{target}" '
            f'hx-swap="innerHTML" '
            f'hx-include="closest form" '
        )
        btn_type_cls = (
            "bg-primary text-primary-foreground hover:opacity-90 shadow-sm"
            if self.btn_type == "primary"
            else "bg-secondary text-secondary-foreground hover:bg-secondary/80"
        )
        return (
            f"<button type='submit' {action_attr} "
            f"class='inline-flex items-center justify-center px-4 py-2 rounded-xl text-sm font-medium transition-all cursor-pointer {btn_type_cls}'>"
            f"{escape_html(self.label)}"
            f"</button>"
        )


def form_submit_button(
    label: str = "Submit",
    on_click: Optional[Union[Callable, EventHandler]] = None,
    type: str = "primary",
    **kwargs
) -> FormSubmitButton:
    """
    Submit button for a `pdu.form()` container (Streamlit `st.form_submit_button` equivalent).
    Supports both procedural condition checking (`if pdu.form_submit_button("Submit"): ...`),
    explicit callbacks, and automatic Pydantic ``schema`` validation when set on ``pdu.form``.
    """
    active_form = _active_form_stack[-1] if _active_form_stack else None
    form_key = active_form.key if active_form else "default"
    form_schema = active_form.schema if active_form else None
    submit_flag_key = f"_form_{form_key}_submitted"
    was_submitted = session_state.pop(submit_flag_key, False)

    def _default_submit_handler(**kws):
        if form_schema is not None and hasattr(form_schema, "model_validate"):
            clean_payload = {k: v for k, v in kws.items() if not k.startswith("_") and k != "csrf_token"}
            try:
                form_schema.model_validate(clean_payload)
                session_state.pop(f"_form_errors_{form_key}", None)
            except Exception as exc:
                err_map: Dict[str, str] = {}
                if hasattr(exc, "errors"):
                    for e in exc.errors():
                        loc = ".".join(str(x) for x in (e.get("loc") or ("form",)))
                        err_map[loc] = str(e.get("msg") or "Invalid value")
                else:
                    err_map["form"] = str(exc)
                session_state[f"_form_errors_{form_key}"] = err_map
                session_state[submit_flag_key] = False
                return None

        session_state[submit_flag_key] = True
        if on_click:
            sig = inspect.signature(on_click)
            if len(sig.parameters) == 0:
                return on_click()
            call_k = {k: v for k, v in kws.items() if k in sig.parameters}
            if not call_k and len(sig.parameters) == 1:
                return on_click(kws)
            return on_click(**call_k)

    action_id = register_callback(_default_submit_handler)
    if active_form is not None and active_form.action_id is None:
        active_form.action_id = action_id
    btn_comp = FormSubmitButton(label=label, action_id=action_id, was_submitted=was_submitted, type=type, **kwargs)
    _add_component(btn_comp)
    return btn_comp


def button(
    label: str,
    on_click: Optional[Union[Callable, EventHandler]] = None,
    href: Optional[str] = None,
    new_tab: bool = True,
    type: str = "primary",
    icon: Optional[str] = None,
    **kwargs
) -> Union[Button, Component]:
    """
    Add a styled button or client-side link button.
    - If `href` is provided (e.g. `href="https://wa.me/..."`), renders a direct client-side navigation link styled identically to a primary/secondary button without round-trip latency.
    - If `on_click` is provided, executes the Python callback on server.
    """
    if href:
        target_attr = " target='_blank' rel='noopener noreferrer'" if new_tab else ""
        icon_html = f"<span class='mr-2'>{escape_html(icon)}</span>" if icon else ""
        btn_cls = "bg-primary text-primary-foreground hover:opacity-90 shadow-sm" if type == "primary" else "bg-secondary text-secondary-foreground hover:bg-secondary/80 border border-border/80"
        extra_cls = kwargs.pop("class_name", "")
        extra_attrs = " ".join(f'{k}="{v}"' for k, v in kwargs.items())
        link_html = (
            f"<a href='{escape_html(href)}'{target_attr} "
            f"class='inline-flex items-center justify-center px-5 py-2.5 rounded-xl text-sm font-semibold transition-all cursor-pointer select-none {btn_cls} {extra_cls}' "
            f"{extra_attrs}>"
            f"{icon_html}<span>{escape_html(label)}</span>"
            f"</a>"
        )
        return _add_component(RawHtml(link_html))

    if _active_form_stack and "hx_include" not in kwargs and "include" not in kwargs:
        kwargs["include"] = "closest form"
    return _add_component(Button(label, on_click=on_click, **kwargs))


def link_button(
    label: str,
    url: Optional[str] = None,
    href: Optional[str] = None,
    new_tab: bool = True,
    type: str = "secondary",
    icon: Optional[str] = None,
    **kwargs
) -> Component:
    """Add a styled external/internal navigation button."""
    target_url = url or href or "#"
    return button(label, href=target_url, new_tab=new_tab, type=type, icon=icon, **kwargs)


def download_button(
    label: str = "Download",
    data: Any = "",
    file_name: str = "download.txt",
    mime: str = "text/plain",
    **kwargs
) -> Component:
    """Add a client-side file download button (supports str, bytes, or dict/list JSON)."""
    from .components.data_science import FileDownload
    if isinstance(data, bytes):
        content_str = data.decode("utf-8", errors="replace")
    elif isinstance(data, (dict, list)):
        import json as _json
        content_str = _json.dumps(data, indent=2, default=str)
        if mime == "text/plain":
            mime = "application/json"
    else:
        content_str = str(data) if data is not None else ""
    return _add_component(FileDownload(filename=file_name, content=content_str, label=label, mime_type=mime, **kwargs))


def _sync_widget_state_handler(self=None, **kwargs) -> None:
    """No-op ActionState endpoint; FastAPI event loop syncs form inputs into session_state before re-render."""
    return None


def _prepare_widget_reactivity(
    key: Optional[str],
    initial_val: Any,
    on_change: Optional[Callable],
    *,
    client: bool = False,
    sync: Optional[str] = None,
    props: Dict[str, Any],
) -> Optional[Callable]:
    """
    Configure either 0ms Alpine client reactivity (client=True or client_first=True) or automatic
    FastAPI HTMX reactivity (for keyed widgets inside @pdu.page / @pdu.fragment).
    """
    use_client = bool(client)
    if not use_client and on_change is None and sync is None and key and not _active_form_stack:
        cf = bool(_page_config.get("client_first", False))
        if not cf and _default_app is not None:
            cf = bool(getattr(_default_app.config, "client_first", False))
        if cf:
            use_client = True

    if use_client:
        if key:
            client_state({key: initial_val})
            props.setdefault("x_model", f"$store.pdu[{key!r}]")
        if sync and on_change is None and not _active_form_stack:
            props.setdefault("hx_trigger", f"change {sync}" if sync != "eager" else "change")
            return _sync_widget_state_handler
        return on_change

    in_dynamic_scope = (
        _active_page_sidebar.get() is not None
        or _active_container_stack.get() is not None
        or _active_fragment_target.get() is not None
    )
    if key and on_change is None and in_dynamic_scope and not _active_form_stack:
        return _sync_widget_state_handler
    return on_change


def text_input(
    label: str = "",
    value: Any = "",
    placeholder: str = "",
    key: Optional[str] = None,
    type: str = "text",
    on_change: Optional[Callable] = None,
    client: bool = False,
    sync: Optional[str] = None,
    **kwargs
) -> Input:
    """Add a single-line text input field."""
    actual_value = value
    if key:
        if key in session_state:
            actual_value = session_state[key]
        elif value:
            session_state[key] = value
    eff_cb = _prepare_widget_reactivity(key, actual_value, on_change, client=client, sync=sync, props=kwargs)
    return _add_component(Input(label=label, value=actual_value, placeholder=placeholder, name=key, type=type, on_change=eff_cb, **kwargs))


def password_input(
    label: str = "",
    value: Any = "",
    placeholder: str = "",
    key: Optional[str] = None,
    on_change: Optional[Callable] = None,
    **kwargs
) -> Input:
    """Add a masked password input field."""
    return text_input(label=label, value=value, placeholder=placeholder, key=key, type="password", on_change=on_change, **kwargs)


input = text_input


def text_area(
    label: str = "",
    value: Any = "",
    placeholder: str = "",
    key: Optional[str] = None,
    on_change: Optional[Callable] = None,
    client: bool = False,
    sync: Optional[str] = None,
    **kwargs
) -> TextArea:
    """Add a multiline text area."""
    actual_value = value
    if key:
        if key in session_state:
            actual_value = session_state[key]
        elif value:
            session_state[key] = value
    eff_cb = _prepare_widget_reactivity(key, actual_value, on_change, client=client, sync=sync, props=kwargs)
    return _add_component(TextArea(label=label, value=actual_value, placeholder=placeholder, name=key, on_change=eff_cb, **kwargs))


textarea = text_area


def number_input(
    label: str = "",
    min_value: Optional[float] = None,
    max_value: Optional[float] = None,
    value: float = 0,
    step: Optional[float] = None,
    key: Optional[str] = None,
    on_change: Optional[Callable] = None,
    client: bool = False,
    sync: Optional[str] = None,
    **kwargs
) -> Input:
    """Add a numerical input widget."""
    actual_value = value
    if key:
        if key in session_state:
            try:
                actual_value = float(session_state[key]) if ("." in str(session_state[key])) else int(session_state[key])
            except (ValueError, TypeError):
                actual_value = session_state[key]
        elif value != 0:
            session_state[key] = value
    if step is None:
        if any(isinstance(x, float) for x in (min_value, max_value, actual_value)):
            step = 0.01
        else:
            step = 1
    eff_cb = _prepare_widget_reactivity(key, actual_value, on_change, client=client, sync=sync, props=kwargs)
    return _add_component(Input(label=label, value=actual_value, type="number", min=min_value, max=max_value, step=step, name=key, on_change=eff_cb, **kwargs))


def slider(
    label: str = "",
    min_value: Optional[float] = None,
    max_value: Optional[float] = None,
    value: Optional[float] = None,
    step: Optional[float] = None,
    key: Optional[str] = None,
    on_change: Optional[Callable] = None,
    client: bool = False,
    sync: Optional[str] = None,
    **kwargs
) -> Slider:
    """
    Add an interactive slider widget supporting both integer and floating-point ranges.
    """
    actual_value = value
    if key:
        if key in session_state:
            try:
                actual_value = float(session_state[key]) if ("." in str(session_state[key])) else int(session_state[key])
            except (ValueError, TypeError):
                actual_value = session_state[key]
        elif value is not None:
            session_state[key] = value
    is_float = any(isinstance(x, float) for x in (min_value, max_value, actual_value, step) if x is not None)
    if min_value is None:
        min_value = 0.0 if is_float else 0
    if max_value is None:
        max_value = 100.0 if is_float else 100
    if actual_value is None:
        actual_value = min_value
    if step is None:
        if is_float or any(isinstance(x, float) for x in (min_value, max_value, actual_value)):
            diff = abs(max_value - min_value)
            step = 0.01 if diff <= 1.0 else (0.1 if diff <= 10.0 else 0.01)
        else:
            step = 1
    eff_cb = _prepare_widget_reactivity(key, actual_value, on_change, client=client, sync=sync, props=kwargs)
    return _add_component(Slider(label=label, min=min_value, max=max_value, value=actual_value, step=step, name=key, on_change=eff_cb, **kwargs))


def selectbox(
    label: str = "",
    options: Optional[List[Any]] = None,
    index: int = 0,
    key: Optional[str] = None,
    on_change: Optional[Callable] = None,
    client: bool = False,
    sync: Optional[str] = None,
    **kwargs
) -> Select:
    """Add a dropdown selectbox widget (supports client=True for 0ms Alpine reactivity)."""
    opts = options or []
    if key and key in session_state:
        val = session_state[key]
    else:
        val = opts[index] if (opts and 0 <= index < len(opts)) else None
        if key and val is not None:
            session_state[key] = val
    eff_cb = _prepare_widget_reactivity(key, val, on_change, client=client, sync=sync, props=kwargs)
    return _add_component(Select(label=label, options=opts, value=val, name=key, on_change=eff_cb, **kwargs))


def multiselect(
    label: str = "",
    options: Optional[List[Any]] = None,
    default: Optional[List[Any]] = None,
    key: Optional[str] = None,
    on_change: Optional[Callable] = None,
    client: bool = False,
    sync: Optional[str] = None,
    **kwargs
) -> Select:
    """Add a multi-select dropdown widget."""
    opts = options or []
    if key and key in session_state:
        val = session_state[key]
    else:
        val = default
        if key and val is not None:
            session_state[key] = val
    eff_cb = _prepare_widget_reactivity(key, val, on_change, client=client, sync=sync, props=kwargs)
    return _add_component(Select(label=label, options=opts, value=val, multiple=True, name=key, on_change=eff_cb, **kwargs))


def checkbox(
    label: str = "",
    value: bool = False,
    key: Optional[str] = None,
    on_change: Optional[Callable] = None,
    client: bool = False,
    sync: Optional[str] = None,
    **kwargs
) -> Checkbox:
    """Add a checkbox toggle widget."""
    actual_value = value
    if key:
        if key in session_state:
            actual_value = bool(session_state[key])
        elif value:
            session_state[key] = value
    eff_cb = _prepare_widget_reactivity(key, actual_value, on_change, client=client, sync=sync, props=kwargs)
    return _add_component(Checkbox(label=label, checked=actual_value, name=key, on_change=eff_cb, **kwargs))


def radio(
    label: str = "",
    options: Optional[List[Any]] = None,
    index: int = 0,
    key: Optional[str] = None,
    on_change: Optional[Callable] = None,
    client: bool = False,
    sync: Optional[str] = None,
    **kwargs
) -> Component:
    """Add a radio button selection group."""
    opts = options or []
    selected = opts[index] if (opts and 0 <= index < len(opts)) else None
    if key and key in session_state:
        selected = session_state[key]
    elif key and selected is not None:
        session_state[key] = selected
    eff_cb = _prepare_widget_reactivity(key, selected, on_change, client=client, sync=sync, props=kwargs)
    radios = [Radio(label=str(opt), value=opt, checked=(opt == selected), name=key, on_change=eff_cb, **kwargs) for opt in opts]
    return _add_component(VStack(Text(label, class_name="font-medium text-sm"), *radios, class_name="space-y-2 my-2"))


def switch(
    label: str = "",
    value: bool = False,
    key: Optional[str] = None,
    on_change: Optional[Callable] = None,
    client: bool = False,
    sync: Optional[str] = None,
    **kwargs
) -> Switch:
    """Add a toggle switch widget."""
    actual_value = value
    if key:
        if key in session_state:
            actual_value = bool(session_state[key])
        elif value:
            session_state[key] = value
    eff_cb = _prepare_widget_reactivity(key, actual_value, on_change, client=client, sync=sync, props=kwargs)
    return _add_component(Switch(label=label, checked=actual_value, name=key, on_change=eff_cb, **kwargs))


toggle = switch


def file_uploader(
    label: str = "Choose file",
    accept: Optional[List[str]] = None,
    multiple: bool = False,
    key: Optional[str] = None,
    on_change: Optional[Callable] = None,
    **kwargs
) -> FileUpload:
    """
    Add a drag-and-drop file upload input.

    When a file is uploaded, it is automatically saved to `session_state[key]`
    and passed directly to `on_change(file)` if provided.
    """
    actual_on_change = on_change or kwargs.pop("onchange", None)
    input_name = key or (label.strip() if label else None) or generate_id("file_uploader")

    def _file_callback(file=None, **kws):
        val = file or (next(iter(kws.values())) if kws else None)
        if key:
            session_state[key] = val
        session_state[input_name] = val
        if label:
            session_state[label] = val
            session_state[label.strip()] = val
        session_state["last_uploaded_file"] = val
        if actual_on_change and callable(actual_on_change):
            sig = inspect.signature(actual_on_change)
            if len(sig.parameters) == 0:
                return actual_on_change()
            call_k = {k: v for k, v in kws.items() if k in sig.parameters}
            if not call_k and len(sig.parameters) == 1:
                return actual_on_change(val)
            return actual_on_change(**call_k)

    cb = _file_callback
    comp = FileUpload(label=label, accept=accept, multiple=multiple, name=input_name, on_change=cb, **kwargs)
    comp.key = key or input_name
    return _add_component(comp)


# ============================================================================
# AI & Chat Primitives
# ============================================================================

class _DynamicChatHistory(Component):
    """Renders conversation messages dynamically stored in session_state['_dx_chat_history']."""
    def __init__(self, key: Optional[str] = None):
        super().__init__()
        self.chat_key = key or "_dx_chat_history"

    def render(self, state_snapshot=None) -> str:
        history = session_state.get(self.chat_key, [])
        if not history or not isinstance(history, list):
            return ""
        parts = []
        for msg in history:
            if not isinstance(msg, dict):
                continue
            role = msg.get("role", "assistant")
            content = msg.get("content", "")
            is_user = (str(role).lower() == "user")
            align = "justify-end" if is_user else "justify-start"
            bubble_bg = (
                "bg-primary text-primary-foreground rounded-tr-sm"
                if is_user
                else "bg-card text-card-foreground border border-border/80 rounded-tl-sm shadow-sm"
            )
            avatar = "👤" if is_user else "🤖"
            user_avatar = f"<div class='w-8 h-8 rounded-full bg-primary/20 text-primary flex items-center justify-center text-sm shrink-0 select-none shadow-sm'>{avatar}</div>" if is_user else ""
            bot_avatar = f"<div class='w-8 h-8 rounded-full bg-muted border border-border/60 flex items-center justify-center text-sm shrink-0 select-none shadow-sm'>{avatar}</div>" if not is_user else ""

            parts.append(
                f"<div class='flex gap-3 my-3 {align} items-start'>"
                f"{bot_avatar}"
                f"<div class='max-w-[82%] rounded-2xl px-4 py-3 text-sm shadow-sm space-y-2 {bubble_bg}'>"
                f"<div class='pdu-text text-sm leading-relaxed'>{escape_html(str(content))}</div>"
                f"</div>"
                f"{user_avatar}"
                f"</div>"
            )
        return "".join(parts)

class _ChatMessageWrapper(Component):
    """Wrapper that renders a chat bubble for user or AI assistant."""
    def __init__(self, name: str, avatar: Optional[str], children: List[Component]):
        super().__init__()
        self.name = name.lower()
        self.avatar = avatar
        self.children_list = children

    def render(self, state_snapshot=None) -> str:
        is_user = self.name == "user"
        align = "justify-end" if is_user else "justify-start"
        bubble_bg = (
            "bg-primary text-primary-foreground rounded-tr-sm"
            if is_user
            else "bg-card text-card-foreground border border-border/80 rounded-tl-sm shadow-sm"
        )
        default_avatar = "👤" if is_user else "🤖"
        avatar_content = self.avatar or default_avatar
        rendered_children = "".join(c.render(state_snapshot) for c in self.children_list)

        if is_user:
            bot_avatar = ""
            user_avatar = f"<div class='w-8 h-8 rounded-full bg-primary/20 text-primary flex items-center justify-center text-sm shrink-0 select-none shadow-sm'>{avatar_content}</div>"
        else:
            bot_avatar = f"<div class='w-8 h-8 rounded-full bg-muted border border-border/60 flex items-center justify-center text-sm shrink-0 select-none shadow-sm'>{avatar_content}</div>"
            user_avatar = ""

        return (
            f"<div class='flex gap-3 my-3 {align} items-start'>"
            f"{bot_avatar}"
            f"<div class='max-w-[82%] rounded-2xl px-4 py-3 text-sm shadow-sm space-y-2 {bubble_bg}'>"
            f"{rendered_children}"
            f"</div>"
            f"{user_avatar}"
            f"</div>"
        )


class _ChatMessageContext:
    def __init__(self, name: str, avatar: Optional[str] = None):
        self.name = name
        self.avatar = avatar
        self.children: List[Component] = []

    def __enter__(self):
        _get_container_stack().append(self.children)
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        stack = _get_container_stack()
        if stack and stack[-1] is self.children:
            stack.pop()

    async def __aenter__(self):
        return self.__enter__()

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        return self.__exit__(exc_type, exc_val, exc_tb)

    def __getattr__(self, name: str) -> Any:
        try:
            import pydataui.dx as dx_mod
            if hasattr(dx_mod, name):
                fn = getattr(dx_mod, name)
                if callable(fn):
                    def method_proxy(*args, **kwargs):
                        with self:
                            return fn(*args, **kwargs)
                    return method_proxy
        except Exception:
            pass
        raise AttributeError(f"'{self.__class__.__name__}' object has no attribute '{name}'")


def chat_message(name: str = "assistant", avatar: Optional[str] = None) -> _ChatMessageContext:
    """
    Context manager to render a conversational message bubble (user or assistant).

    Example::

        with pdu.chat_message("user"):
            pdu.write("Explain RAG.")

        with pdu.chat_message("assistant"):
            pdu.write("Retrieval-Augmented Generation is...")
    """
    ctx = _ChatMessageContext(name, avatar)
    _add_component(_ChatMessageWrapper(name, avatar, ctx.children))
    return ctx


def chat_input(
    placeholder: str = "Type a message...",
    key: Optional[str] = None,
    on_submit: Optional[Callable] = None,
    position: Optional[str] = None,
    target: Optional[str] = None,
    swap: Optional[str] = None,
    **kwargs
) -> Component:
    """
    Add a sleek, modern chat input prompt bar.

    Parameters:
    - placeholder: Text shown when input is empty.
    - key: Session state key to bind and store the user's input.
    - on_submit: Python callback invoked when user submits the prompt (receives prompt string).
    - position: 'bottom' (docked at viewport bottom) or 'inline' (in container layout flow).
                Defaults to 'inline' when inside containers/tabs, or 'bottom' at page root.
    - target: HTMX target ID to swap into (defaults to '#pdu-root').
    - swap: HTMX swap strategy (defaults to 'innerHTML').
    """
    input_id = key or generate_id("chat_input")
    target_id = target or "#pdu-root"
    swap_strategy = swap or "innerHTML"
    history_key = f"_chat_history_{key}" if key else "_dx_chat_history"

    # Auto-render dynamic conversation history right above the chat input
    _add_component(_DynamicChatHistory(key=history_key))

    def _chat_callback(msg=None, **kws):
        text_val = msg or (next(iter(kws.values())) if kws else "")
        if not text_val or not str(text_val).strip():
            return
        text_val = str(text_val).strip()
        if key:
            session_state[key] = text_val
        session_state["last_chat_input"] = text_val

        history = session_state.setdefault(history_key, [])
        history.append({"role": "user", "content": text_val})

        reply = None
        if on_submit:
            sig = inspect.signature(on_submit)
            if len(sig.parameters) == 0:
                reply = on_submit()
            else:
                call_k = {k: v for k, v in kws.items() if k in sig.parameters}
                if not call_k and len(sig.parameters) == 1:
                    reply = on_submit(text_val)
                else:
                    reply = on_submit(**call_k)
        else:
            reply = f"Acknowledged: \"{text_val}\". Telemetry analysis: All cluster nodes operating within nominal thermal envelopes. P99 latency remains at 14.2ms."

        if reply:
            if isinstance(reply, str):
                history.append({"role": "assistant", "content": reply})
            elif isinstance(reply, dict) and "content" in reply:
                history.append(reply)

    action_name = register_callback(_chat_callback)
    action_attr = (
        f'hx-post="/_pdu/event/ActionState/{action_name}" '
        f'hx-trigger="submit" '
        f'hx-target="{target_id}" '
        f'hx-swap="{swap_strategy}" '
        f'hx-include="this" '
        f'hx-on::after-request="this.reset()" '
        f'hx-on::after-settle="window.scrollTo({{top: document.body.scrollHeight, behavior: \'smooth\'}});"'
    )

    form_id = f"form_{input_id}"
    form_html = (
        f"<form id='{form_id}' class='flex gap-2 items-center w-full p-2 bg-card/95 border border-border/80 rounded-2xl shadow-lg focus-within:ring-2 focus-within:ring-primary/40 focus-within:border-primary transition-all' {action_attr}>"
        f"<input type='text' name='{input_id}' placeholder='{escape_html(placeholder)}' autocomplete='off' "
        f"class='flex-1 bg-transparent px-3.5 py-2 text-sm text-foreground placeholder:text-muted-foreground outline-none' />"
        f"<button type='submit' class='p-2 bg-primary text-primary-foreground rounded-xl hover:opacity-90 transition-opacity cursor-pointer flex items-center justify-center shrink-0'>"
        f"<svg width='16' height='16' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'><path d='m22 2-7 20-4-9-9-4Z'/><path d='M22 2 11 13'/></svg>"
        f"</button>"
        f"</form>"
    )

    actual_pos = position
    if actual_pos is None:
        actual_pos = "inline" if len(_get_container_stack()) > 0 else "bottom"

    if actual_pos == "bottom":
        left_cls = "left-0 md:left-72" if _sidebar_components else "left-0"
        html_code = (
            f"<div class='fixed bottom-0 {left_cls} right-0 z-40 p-4 bg-gradient-to-t from-background via-background/95 to-transparent backdrop-blur-sm pointer-events-none'>"
            f"  <div class='max-w-3xl mx-auto pointer-events-auto'>"
            f"    {form_html}"
            f"    <div class='text-center text-[10px] text-muted-foreground/60 mt-1.5'>Press Enter to send • PyDataUI Copilot</div>"
            f"  </div>"
            f"</div>"
            f"<div class='h-24 w-full shrink-0'></div>"
        )
    else:
        html_code = f"<div class='w-full my-4'>{form_html}</div>"

    return _add_component(RawHtml(html_code))


def chat(
    messages: Optional[List[Dict[str, str]]] = None,
    on_send: Optional[Callable] = None,
    on_clear: Optional[Callable] = None,
    key: Optional[str] = None,
    chat_title: str = "Assistant",
    **kwargs
) -> Chat:
    """
    Add an interactive composite Chat interface component with automatic conversation state persistence.
    
    Features:
    - Auto-managed conversation history in `session_state`
    - Both synchronous and asynchronous `on_send` callbacks (e.g. LLM generation, bot replies)
    - Default intelligent fallback reply if `on_send` is omitted
    - `on_clear` callback for conversation reset
    - Markdown formatting, suggestion chips, and copy buttons
    """
    chat_key = key or f"_chat_msgs_{chat_title.lower().replace(' ', '_')}_{kwargs.get('id', 'default')}"

    # Initialize or synchronize conversation history in session_state
    if chat_key not in session_state:
        session_state[chat_key] = list(messages) if messages is not None else []
    elif messages is not None and not session_state[chat_key] and len(messages) > 0:
        session_state[chat_key] = list(messages)

    def _chat_send_handler(message: str = "", **kws):
        user_text = message.strip() if isinstance(message, str) else ""
        if not user_text:
            user_text = str(kws.get("message") or session_state.get("message") or "").strip()
        if not user_text:
            return

        # 1. Append user message
        history = session_state.setdefault(chat_key, [])
        history.append({"role": "user", "content": user_text})

        # 2. Invoke user's on_send or intelligent default
        ai_reply = None
        if on_send is not None:
            sig = inspect.signature(on_send)
            if len(sig.parameters) == 0:
                res = on_send()
            else:
                call_k = {k: v for k, v in kws.items() if k in sig.parameters}
                if not call_k and len(sig.parameters) == 1:
                    res = on_send(user_text)
                else:
                    call_k.setdefault(next(iter(sig.parameters.keys())), user_text)
                    res = on_send(**call_k)
            if inspect.isawaitable(res):
                import asyncio
                try:
                    loop = asyncio.get_event_loop()
                    if loop.is_running():
                        fut = asyncio.run_coroutine_threadsafe(res, loop)
                        res = fut.result()
                    else:
                        res = loop.run_until_complete(res)
                except RuntimeError:
                    res = asyncio.run(res)
            ai_reply = res
        else:
            ai_reply = f"Acknowledged: \"{user_text}\". Our concierge team has noted your inquiry."

        # 3. Append assistant reply
        if ai_reply:
            if isinstance(ai_reply, str):
                history.append({"role": "assistant", "content": ai_reply})
            elif isinstance(ai_reply, dict) and "content" in ai_reply:
                history.append(ai_reply)
            elif isinstance(ai_reply, list):
                for m in ai_reply:
                    if isinstance(m, dict) and "content" in m:
                        history.append(m)

    def _chat_clear_handler(**kws):
        session_state[chat_key] = []
        if on_clear:
            sig = inspect.signature(on_clear)
            if len(sig.parameters) == 0:
                on_clear()
            else:
                on_clear(**{k: v for k, v in kws.items() if k in sig.parameters})

    # Pass the active persistent messages and registered handlers to the component
    active_messages = session_state.get(chat_key, [])
    return _add_component(Chat(
        messages=active_messages,
        on_send=_chat_send_handler,
        on_clear=_chat_clear_handler,
        chat_title=chat_title,
        **kwargs
    ))


# ============================================================================
# Spatial Composition & Immersive Canvas Primitives
# ============================================================================

class _HeroWrapper(Component):
    """Full-bleed multi-layer spatial Hero canvas (Z-0 background, Z-1 gradient tint, Z-10 interactive widgets)."""
    def __init__(
        self,
        children: List[Component],
        video: Optional[str] = None,
        image: Optional[str] = None,
        overlay: Union[float, str] = 0.45,
        height: Union[int, str] = "85vh",
        align: str = "center",
        bleed: bool = True,
        rounded: Optional[str] = None,
        class_name: str = "",
        **kwargs
    ):
        super().__init__(**kwargs)
        self.children_list = children
        self.video_src = video
        self.image_src = image
        self.overlay = overlay
        self.height = f"{height}px" if isinstance(height, (int, float)) or (isinstance(height, str) and height.isdigit()) else str(height)
        self.align = align
        self.bleed = bleed
        self.rounded = rounded
        self.custom_class = class_name

    def render(self, state_snapshot=None) -> str:
        bg_html = ""
        if self.video_src:
            bg_html = (
                f"<video autoplay loop muted playsinline "
                f"class='absolute inset-0 w-full h-full object-cover pointer-events-none' "
                f"src='{escape_html(self.video_src)}'></video>"
            )
        elif self.image_src:
            bg_html = (
                f"<div class='absolute inset-0 w-full h-full bg-cover bg-center pointer-events-none' "
                f"style=\"background-image: url('{escape_html(self.image_src)}');\"></div>"
            )

        if isinstance(self.overlay, (int, float)):
            op = max(0.0, min(1.0, float(self.overlay)))
            overlay_html = f"<div class='absolute inset-0 pointer-events-none' style='background: radial-gradient(circle at center, rgba(0,0,0,{round(op * 0.7, 2)}) 0%, rgba(0,0,0,{round(min(1.0, op * 1.25), 2)}) 100%), linear-gradient(to top, var(--pdu-color-bg, #09090b) 0%, rgba(0,0,0,{round(op, 2)}) 50%, rgba(0,0,0,{round(op * 0.8, 2)}) 100%);'></div>"
        elif isinstance(self.overlay, str) and self.overlay:
            overlay_html = f"<div class='absolute inset-0 {self.overlay} pointer-events-none'></div>"
        else:
            overlay_html = ""

        if self.align == "left":
            align_cls = "items-start text-left"
        elif self.align == "right":
            align_cls = "items-end text-right"
        else:
            align_cls = "items-center text-center"

        rendered_children = "".join(c.render(state_snapshot) for c in self.children_list)
        bleed_cls = "relative w-screen left-1/2 right-1/2 -ml-[50vw] -mr-[50vw]" if self.bleed else "relative w-full"
        rounded_cls = f"rounded-{self.rounded}" if self.rounded else ""

        return (
            f"<div class='pdu-hero-container {bleed_cls} {rounded_cls} overflow-hidden my-0 select-none {self.custom_class}' style='height: {self.height}; min-height: 400px;'>"
            f"  {bg_html}"
            f"  {overlay_html}"
            f"  <div class='relative z-10 w-full h-full max-w-6xl mx-auto px-6 py-12 flex flex-col justify-center {align_cls} space-y-6 pointer-events-auto'>"
            f"    {rendered_children}"
            f"  </div>"
            f"</div>"
        )


class _HeroContext:
    def __init__(self, **kwargs):
        self.children: List[Component] = []
        self.kwargs = kwargs

    def __enter__(self):
        _get_container_stack().append(self.children)
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        stack = _get_container_stack()
        if stack and stack[-1] is self.children:
            stack.pop()

    async def __aenter__(self):
        return self.__enter__()

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        return self.__exit__(exc_type, exc_val, exc_tb)

    def __getattr__(self, name: str) -> Any:
        try:
            import pydataui.dx as dx_mod
            if hasattr(dx_mod, name):
                fn = getattr(dx_mod, name)
                if callable(fn):
                    def method_proxy(*args, **kwargs):
                        with self:
                            return fn(*args, **kwargs)
                    return method_proxy
        except Exception:
            pass
        raise AttributeError(f"'{self.__class__.__name__}' object has no attribute '{name}'")


def hero(
    video: Optional[str] = None,
    image: Optional[str] = None,
    overlay: Union[float, str] = 0.45,
    height: Union[int, str] = "85vh",
    align: str = "center",
    bleed: bool = True,
    rounded: Optional[str] = None,
    class_name: str = "",
    **kwargs
) -> _HeroContext:
    """
    Create a luxury, multi-layer spatial Hero canvas (Z-Index 0 background, Z-Index 1 tint overlay, Z-Index 10 interactive widgets).
    
    Supports both video canvas and high-res imagery, automatic vertical centering, and edge-to-edge full bleed.
    
    Example::
    
        with pdu.hero(video="https://...", overlay=0.4, height="90vh", align="center"):
            pdu.badge("EST. 1988 • ROYAL HERITAGE")
            pdu.title("Traditional Feasts, *Engineered for Royalty*", font="serif")
            pdu.button("Reserve Auspicious Date", href="https://wa.me/...")
    """
    ctx = _HeroContext(video=video, image=image, overlay=overlay, height=height, align=align, bleed=bleed, rounded=rounded, class_name=class_name, **kwargs)
    _add_component(_HeroWrapper(ctx.children, video=video, image=image, overlay=overlay, height=height, align=align, bleed=bleed, rounded=rounded, class_name=class_name, **kwargs))
    return ctx


def marquee(
    items: List[str],
    speed: int = 30,
    separator: str = " · ",
    reverse: bool = False,
    pause_on_hover: bool = True,
    font_size: str = "text-sm",
    class_name: str = "",
    **kwargs
) -> Component:
    """
    Add a seamless, 60fps hardware-accelerated horizontal marquee ticker.
    
    Example::
    
        pdu.marquee(["Kongu Mutton Chukka", "Live Dosa Bar", "Tender Coconut Payasam"], speed=25)
    """
    if not items:
        return _add_component(RawHtml(""))
    
    formatted_items = [f"<span>{escape_html(item)}</span>" for item in items]
    sep_html = f"<span class='mx-4 text-primary opacity-60'>{escape_html(separator)}</span>"
    track_content = sep_html.join(formatted_items) + sep_html
    
    direction = "reverse" if reverse else "normal"
    hover_rule = "animation-play-state: paused;" if pause_on_hover else ""
    marquee_id = generate_id("marquee")
    
    html_code = (
        f"<style>\n"
        f"@keyframes pdu-marquee-{marquee_id} {{\n"
        f"  0% {{ transform: translate3d(0, 0, 0); }}\n"
        f"  100% {{ transform: translate3d(-50%, 0, 0); }}\n"
        f"}}\n"
        f"#{marquee_id} .pdu-marquee-track {{\n"
        f"  display: flex;\n"
        f"  width: max-content;\n"
        f"  animation: pdu-marquee-{marquee_id} {speed}s linear infinite {direction};\n"
        f"}}\n"
        f"#{marquee_id}:hover .pdu-marquee-track {{\n"
        f"  {hover_rule}\n"
        f"}}\n"
        f"</style>\n"
        f"<div id='{marquee_id}' class='w-full overflow-hidden py-3 bg-muted/30 border-y border-border/60 select-none {class_name}'>\n"
        f"  <div class='pdu-marquee-track font-medium {font_size} tracking-wide text-foreground/90 whitespace-nowrap'>\n"
        f"    <div class='flex items-center shrink-0'>{track_content}</div>\n"
        f"    <div class='flex items-center shrink-0' aria-hidden='true'>{track_content}</div>\n"
        f"  </div>\n"
        f"</div>"
    )
    return _add_component(RawHtml(html_code))


# ============================================================================
# Structural Containers & Layout Helpers
# ============================================================================

def card(
    *children: Component,
    title: Optional[str] = None,
    subtitle: Optional[str] = None,
    height: Optional[Union[int, str]] = None,
    scroll: bool = False,
    hover: Optional[str] = None,
    **kwargs
) -> Card:
    """
    Add an elevated card container.
    Supports both context manager syntax (`with pdu.card():`) and direct component arguments.
    If `height` is specified (e.g. `height=300`), the card body automatically enables smooth vertical scrolling.
    Pass `hover="elevate-glow"` or `hover="lift"` for interactive micro-animations.
    """
    return _add_component(Card(*children, title=title, subtitle=subtitle, height=height, scroll=scroll, hover=hover, **kwargs))


def box(*children: Component, **kwargs) -> Box:
    """
    Add a generic layout box / div container.
    Supports both context manager syntax (`with pdu.box():`) and direct component arguments.
    """
    return _add_component(Box(*children, **kwargs))


def row(*children: Component, **kwargs) -> HStack:
    """
    Add a horizontal layout row.
    Supports both context manager syntax (`with pdu.row():`) and direct component arguments.
    """
    return _add_component(HStack(*children, **kwargs))


def column(*children: Component, **kwargs) -> VStack:
    """
    Add a vertical layout column.
    Supports both context manager syntax (`with pdu.column():`) and direct component arguments.
    """
    return _add_component(VStack(*children, **kwargs))


col = column


def flex(
    *children: Component,
    direction: str = "row",
    align: str = "stretch",
    justify: str = "start",
    gap: Union[int, str] = "4",
    wrap: Union[bool, str] = False,
    **kwargs
) -> Flex:
    """
    Add a flexible Flexbox container supporting row/column direction, alignment, justification, gap, and wrapping.
    Supports both context manager syntax (`with pdu.flex():`) and direct child component arguments.
    """
    return _add_component(Flex(*children, direction=direction, align=align, justify=justify, gap=gap, wrap=wrap, **kwargs))


def grid(
    *children: Component,
    columns: Union[int, str, List[Union[int, float]], Dict[str, int]] = 1,
    gap: Union[int, str] = "4",
    row_gap: Optional[Union[int, str]] = None,
    column_gap: Optional[Union[int, str]] = None,
    min_column_width: Optional[str] = None,
    template_columns: Optional[str] = None,
    template_rows: Optional[str] = None,
    **kwargs
) -> Grid:
    """
    Add a CSS Grid layout container supporting integer columns, fractional ratios, responsive breakpoints,
    auto-fit wrapping (`min_column_width="260px"`), and custom template rules.
    Supports both context manager syntax (`with pdu.grid():`) and direct child component arguments.
    """
    return _add_component(Grid(
        *children,
        columns=columns,
        gap=gap,
        row_gap=row_gap,
        column_gap=column_gap,
        min_column_width=min_column_width,
        template_columns=template_columns,
        template_rows=template_rows,
        **kwargs
    ))


def bento_grid(*children: Component, columns: int = 3, gap: str = "1rem", **kwargs):
    """Add a responsive Bento Grid container (supports `with pdu.bento_grid():` or direct children)."""
    from .components.layout import BentoGrid
    return _add_component(BentoGrid(*children, columns=columns, gap=gap, **kwargs))


def bento_card(
    *children: Component,
    title: Optional[str] = None,
    subtitle: Optional[str] = None,
    badge: Optional[str] = None,
    icon: Optional[str] = None,
    col_span: int = 1,
    row_span: int = 1,
    href: Optional[str] = None,
    **kwargs,
):
    """Add a Bento Grid tile supporting optional `col_span`, `row_span`, `badge`, and context manager usage."""
    from .components.layout import BentoCard
    return _add_component(
        BentoCard(
            *children,
            title=title,
            subtitle=subtitle,
            badge=badge,
            icon=icon,
            col_span=col_span,
            row_span=row_span,
            href=href,
            **kwargs,
        )
    )


def thinking(
    *children: Component,
    summary: str = "Thinking...",
    steps: Optional[List[str]] = None,
    default_open: bool = False,
    status: str = "done",
    **kwargs,
):
    """Add a collapsible AI reasoning / trace accordion block (inspired by Claude & Perplexity)."""
    from .components.advanced import ThinkingBlock
    return _add_component(
        ThinkingBlock(*children, summary=summary, steps=steps, default_open=default_open, status=status, **kwargs)
    )


def prompt_chips(
    prompts: List[str],
    target_input_id: Optional[str] = None,
    submit_target_id: Optional[str] = None,
    fill_only: bool = False,
    on_select: Optional[Any] = None,
    **kwargs,
):
    """Add 0ms clickable AI prompt suggestion chips that populate a target input or chat prompt box."""
    from .components.advanced import PromptChips
    return _add_component(
        PromptChips(
            prompts=prompts,
            target_input_id=target_input_id,
            submit_target_id=submit_target_id,
            fill_only=fill_only,
            on_select=on_select,
            **kwargs,
        )
    )


def empty_state(
    title: str = "No data",
    description: Optional[str] = None,
    preset: Optional[str] = "default",
    icon: Optional[str] = None,
    **kwargs,
):
    """Add an empty-state panel with built-in SVG presets ('search', 'inbox', 'folder', 'chart')."""
    from .components.feedback import Empty
    return _add_component(Empty(title=title, description=description, icon=icon, preset=preset, **kwargs))


def spacer(
    size: Optional[Union[int, str]] = None,
    height: Optional[Union[int, str]] = None,
    width: Optional[Union[int, str]] = None,
    flex: int = 1,
    **kwargs
) -> Spacer:
    """
    Add an auto-expanding flexible spacer or fixed dimension spacer.
    - `pdu.spacer(height=24)`: inserts a 24px vertical gap.
    - `pdu.spacer(flex=1)`: inside a flex row, pushes subsequent items to the opposite end.
    """
    return _add_component(Spacer(size=size, height=height, width=width, flex=flex, **kwargs))


def divider(
    label: Optional[str] = None,
    orientation: str = "horizontal",
    color: Optional[str] = None,
    thickness: Optional[str] = None,
    **kwargs
) -> Divider:
    """Add a visual divider line, optionally with a centered label."""
    return _add_component(Divider(label=label, orientation=orientation, color=color, thickness=thickness, **kwargs))


def pinned(*children: Component, position: str = "bottom", z_index: int = 40, **kwargs) -> Box:
    """
    Add a pinned container fixed to viewport edges (e.g. pinned footer action bar or header).
    Supports both context manager syntax (`with pdu.pinned():`) and direct component arguments.
    """
    pos_cls = f"fixed {position}-0 left-0 right-0 z-{z_index} p-4 bg-background/90 backdrop-blur border-{'t' if position == 'bottom' else 'b'} border-border shadow-lg"
    extra_cls = kwargs.pop("class_name", "")
    full_cls = f"{pos_cls} {extra_cls}".strip() if extra_cls else pos_cls
    return _add_component(Box(*children, position="fixed", class_name=full_cls, z_index=z_index, **kwargs))


def overlay(*children: Component, blur: bool = True, **kwargs) -> Box:
    """
    Add an absolute overlay container covering its relative parent.
    Supports both context manager syntax (`with pdu.overlay():`) and direct component arguments.
    """
    blur_cls = "backdrop-blur-sm" if blur else ""
    cls = f"absolute inset-0 z-20 flex items-center justify-center bg-background/60 {blur_cls}"
    extra_cls = kwargs.pop("class_name", "")
    full_cls = f"{cls} {extra_cls}".strip() if extra_cls else cls
    return _add_component(Box(*children, position="absolute", inset=0, class_name=full_cls, **kwargs))


def badge(
    label: str,
    color: str = "zinc",
    variant: str = "subtle",
    icon: Optional[str] = None,
    position: Optional[str] = None,
    top: Optional[Union[int, str]] = None,
    bottom: Optional[Union[int, str]] = None,
    left: Optional[Union[int, str]] = None,
    right: Optional[Union[int, str]] = None,
    z_index: Optional[Union[int, str]] = None,
    **kwargs
) -> Component:
    """
    Render a status badge or category tag with optional coordinate positioning and variants.
    """
    resolved_color = _resolve_color(color)
    bg_alpha = _color_alpha(resolved_color, 0.15)
    border_alpha = _color_alpha(resolved_color, 0.3)

    if variant == "solid":
        style_rules = f"background-color: {resolved_color}; color: #ffffff;"
    elif variant == "outline":
        style_rules = f"background-color: transparent; color: {resolved_color}; border: 1px solid {resolved_color};"
    else:  # subtle
        style_rules = f"background-color: {bg_alpha}; color: {resolved_color}; border: 1px solid {border_alpha};"

    pos_rules = []
    if position:
        pos_rules.append(f"position: {position};")
    if top is not None:
        pos_rules.append(f"top: {top}px;" if isinstance(top, (int, float)) or (isinstance(top, str) and top.isdigit()) else f"top: {top};")
    if bottom is not None:
        pos_rules.append(f"bottom: {bottom}px;" if isinstance(bottom, (int, float)) or (isinstance(bottom, str) and bottom.isdigit()) else f"bottom: {bottom};")
    if left is not None:
        pos_rules.append(f"left: {left}px;" if isinstance(left, (int, float)) or (isinstance(left, str) and left.isdigit()) else f"left: {left};")
    if right is not None:
        pos_rules.append(f"right: {right}px;" if isinstance(right, (int, float)) or (isinstance(right, str) and right.isdigit()) else f"right: {right};")
    if z_index is not None:
        pos_rules.append(f"z-index: {z_index};")

    full_style = f"{style_rules} {' '.join(pos_rules)}".strip()
    icon_html = f"<span class='mr-1'>{escape_html(icon)}</span>" if icon else ""

    extra_class = kwargs.pop("class_name", "")
    badge_html = (
        f"<span class='pdu-badge inline-flex items-center justify-center px-2.5 py-0.5 rounded-full text-xs font-semibold select-none shadow-xs transition-all {extra_class}' "
        f"style='{full_style}'>"
        f"{icon_html}<span>{escape_html(str(label))}</span>"
        f"</span>"
    )
    return _add_component(RawHtml(badge_html))


def sparkline(
    data: List[Union[int, float]],
    color: str = "emerald",
    height: int = 32,
    width: Union[str, int] = "100%",
    fill: bool = True,
    **kwargs
) -> Component:
    """
    Render a lightweight, zero-dependency inline SVG sparkline mini-chart.
    """
    if not data or len(data) < 2:
        return _add_component(RawHtml("<div class='pdu-sparkline-empty text-xs text-muted-foreground'>—</div>"))

    resolved_color = _resolve_color(color)
    min_v = min(data)
    max_v = max(data)
    span = (max_v - min_v) if max_v != min_v else 1.0

    view_w = 100
    view_h = height
    pad = 2
    pts = []
    n = len(data)
    for i, v in enumerate(data):
        x = round((i / (n - 1)) * view_w, 2)
        y = round(view_h - pad - ((v - min_v) / span) * (view_h - (pad * 2)), 2)
        pts.append((x, y))

    points_str = " ".join(f"{x},{y}" for x, y in pts)

    fill_polygon = ""
    fill_gradient = ""
    spark_id = generate_id("spark")
    if fill:
        area_pts = f"0,{view_h} {points_str} {view_w},{view_h}"
        fill_gradient = (
            f"<defs><linearGradient id='{spark_id}_grad' x1='0' y1='0' x2='0' y2='1'>"
            f"<stop offset='0%' stop-color='{resolved_color}' stop-opacity='0.28'/>"
            f"<stop offset='100%' stop-color='{resolved_color}' stop-opacity='0.0'/>"
            f"</linearGradient></defs>"
        )
        fill_polygon = f"<polygon points='{area_pts}' fill='url(#{spark_id}_grad)' stroke='none' />"

    w_style = f"width: {width}px;" if isinstance(width, int) or (isinstance(width, str) and width.isdigit()) else f"width: {width};"
    svg_html = (
        f"<svg viewBox='0 0 {view_w} {view_h}' preserveAspectRatio='none' "
        f"class='pdu-sparkline' style='{w_style} height: {height}px; overflow: visible;' "
        f"xmlns='http://www.w3.org/2000/svg'>"
        f"{fill_gradient}"
        f"{fill_polygon}"
        f"<polyline points='{points_str}' fill='none' stroke='{resolved_color}' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'/>"
        f"</svg>"
    )
    return _add_component(RawHtml(svg_html))


def stat_card(
    title: str,
    value: Any,
    change: Optional[str] = None,
    delta: Optional[str] = None,
    sparkline: Optional[List[Union[int, float]]] = None,
    icon: Optional[str] = None,
    color: Optional[str] = None,
    **kwargs
) -> Card:
    """
    Render an executive KPI card with title, large value, optional change delta, category icon, and inline SVG sparkline.
    """
    d = change if change is not None else delta
    resolved_accent = _resolve_color(color) if color else None

    top_row = []
    if icon:
        top_row.append(f"<span class='text-lg'>{escape_html(icon)}</span>")
    top_row.append(f"<span class='text-xs font-medium uppercase tracking-wider text-muted-foreground'>{escape_html(title)}</span>")
    header_html = f"<div class='flex items-center justify-between gap-2 mb-2'>{''.join(top_row)}</div>"

    accent_bar = f"<div class='w-full h-1 rounded-full mb-3' style='background: {resolved_accent};'></div>" if resolved_accent else ""

    delta_badge = ""
    if d:
        d_str = str(d).strip()
        is_pos = d_str.startswith("+")
        is_neg = d_str.startswith("-")
        delta_bg = "bg-emerald-500/15 text-emerald-600 dark:text-emerald-400" if is_pos else ("bg-rose-500/15 text-rose-600 dark:text-rose-400" if is_neg else "bg-muted text-muted-foreground")
        arrow = "↑" if is_pos else ("↓" if is_neg else "")
        delta_badge = f"<span class='inline-flex items-center px-2 py-0.5 rounded-md text-xs font-semibold {delta_bg}'>{arrow} {escape_html(d_str)}</span>"

    sparkline_html = ""
    if sparkline and len(sparkline) >= 2:
        spark_color = color or ("#10b981" if (d and str(d).startswith("+")) else ("#f43f5e" if (d and str(d).startswith("-")) else "#6366f1"))
        min_v, max_v = min(sparkline), max(sparkline)
        span = (max_v - min_v) if max_v != min_v else 1.0
        pts = [
            f"{round((i / (len(sparkline) - 1)) * 80, 2)},{round(28 - 2 - ((v - min_v) / span) * 24, 2)}"
            for i, v in enumerate(sparkline)
        ]
        pts_str = " ".join(pts)
        res_col = _resolve_color(spark_color)
        sparkline_html = (
            f"<svg viewBox='0 0 80 28' class='w-24 h-7 shrink-0' preserveAspectRatio='none'>"
            f"<polyline points='{pts_str}' fill='none' stroke='{res_col}' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'/>"
            f"</svg>"
        )

    bottom_html = f"<div class='flex items-center justify-between gap-2 mt-3'>{delta_badge}{sparkline_html}</div>" if (delta_badge or sparkline_html) else ""

    body_html = (
        f"<div class='pdu-stat-body'>"
        f"{accent_bar}"
        f"{header_html}"
        f"<div class='text-2xl font-bold tracking-tight text-foreground'>{escape_html(str(value))}</div>"
        f"{bottom_html}"
        f"</div>"
    )
    extra_class = kwargs.pop("class_name", "")
    card_comp = Card(RawHtml(body_html), padding="md", class_name=f"pdu-stat-card border border-border/80 bg-card/60 shadow-sm rounded-2xl hover:border-primary/40 transition-all {extra_class}".strip(), **kwargs)
    _add_component(card_comp)
    return card_comp


def date_input(
    label: str = "",
    value: Optional[str] = None,
    min_value: Optional[str] = None,
    max_value: Optional[str] = None,
    key: Optional[str] = None,
    on_change: Optional[Callable] = None,
    **kwargs
) -> Input:
    """Add a date picker widget bound to session state."""
    actual_value = value or ""
    if key:
        if key in session_state:
            actual_value = session_state[key]
        elif value:
            session_state[key] = value
    return _add_component(Input(
        label=label,
        value=actual_value,
        type="date",
        min=min_value,
        max=max_value,
        name=key,
        on_change=on_change,
        **kwargs
    ))


def time_input(
    label: str = "",
    value: Optional[str] = None,
    key: Optional[str] = None,
    on_change: Optional[Callable] = None,
    **kwargs
) -> Input:
    """Add a time picker widget bound to session state."""
    actual_value = value or ""
    if key:
        if key in session_state:
            actual_value = session_state[key]
        elif value:
            session_state[key] = value
    return _add_component(Input(
        label=label,
        value=actual_value,
        type="time",
        name=key,
        on_change=on_change,
        **kwargs
    ))


def search_input(
    placeholder: str = "Search...",
    value: str = "",
    key: Optional[str] = None,
    on_search: Optional[Callable] = None,
    **kwargs
) -> Component:
    """Add a sleek search bar with instant HTMX callback and magnifying glass icon."""
    input_key = key or generate_id("search")
    actual_val = session_state.get(input_key, value)

    action_attr = ""
    if on_search:
        action_name = register_callback(on_search)
        action_attr = (
            f'hx-post="/_pdu/event/ActionState/{action_name}" '
            f'hx-trigger="keyup changed delay:300ms, search" '
            f'hx-target="#pdu-root" '
            f'hx-swap="innerHTML" '
            f'hx-include="this" '
        )

    search_html = (
        f"<div class='relative w-full max-w-md my-2'>"
        f"<span class='absolute inset-y-0 left-0 pl-3 flex items-center pointer-events-none text-muted-foreground'>"
        f"<svg width='16' height='16' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'><circle cx='11' cy='11' r='8'/><path d='m21 21-4.3-4.3'/></svg>"
        f"</span>"
        f"<input type='search' name='{input_key}' value='{escape_html(str(actual_val))}' placeholder='{escape_html(placeholder)}' "
        f"{action_attr}"
        f"class='w-full pl-9 pr-4 py-2 bg-card border border-border rounded-xl text-sm text-foreground placeholder:text-muted-foreground outline-none focus:ring-2 focus:ring-primary/40 focus:border-primary transition-all shadow-xs' />"
        f"</div>"
    )
    return _add_component(RawHtml(search_html))


def pricing_card(
    title: str,
    price: str,
    period: str = "/ mo",
    description: str = "",
    features: Optional[List[str]] = None,
    cta_label: str = "Get Started",
    highlighted: bool = False,
    badge_label: Optional[str] = None,
    on_click: Optional[Callable] = None,
    **kwargs
) -> Card:
    """
    Render a commercial SaaS tier pricing card with features, CTA button, and optional highlighted badge.
    """
    feat_list = features or []
    feat_html = "".join(
        f"<li class='flex items-center gap-2 text-sm text-foreground/90'><span class='text-primary font-bold'>✓</span><span>{escape_html(f)}</span></li>"
        for f in feat_list
    )

    badge_html = ""
    if badge_label or highlighted:
        b_text = badge_label or "MOST POPULAR"
        badge_html = f"<span class='absolute top-3 right-3 px-2.5 py-0.5 rounded-full text-[10px] font-bold bg-primary text-primary-foreground tracking-wider uppercase shadow-xs'>{escape_html(b_text)}</span>"

    border_cls = "border-2 border-primary shadow-lg bg-card" if highlighted else "border border-border/80 bg-card/60 shadow-sm"
    btn_type = "primary" if highlighted else "secondary"

    action_attr = ""
    if on_click:
        action_name = register_callback(on_click)
        action_attr = f'hx-post="/_pdu/event/ActionState/{action_name}" hx-target="#pdu-root" hx-swap="innerHTML"'

    body_html = (
        f"<div class='relative p-6 space-y-5'>"
        f"{badge_html}"
        f"<div>"
        f"<h3 class='text-lg font-bold text-foreground'>{escape_html(title)}</h3>"
        f"<p class='text-xs text-muted-foreground mt-1'>{escape_html(description)}</p>"
        f"</div>"
        f"<div class='flex items-baseline gap-1'>"
        f"<span class='text-3xl font-extrabold text-foreground'>{escape_html(price)}</span>"
        f"<span class='text-xs text-muted-foreground'>{escape_html(period)}</span>"
        f"</div>"
        f"<ul class='space-y-2.5 pt-2 border-t border-border/60'>{feat_html}</ul>"
        f"<div class='pt-4'>"
        f"<button type='button' {action_attr} class='w-full py-2.5 px-4 rounded-xl text-sm font-semibold transition-all cursor-pointer "
        f"{'bg-primary text-primary-foreground hover:opacity-90 shadow-sm' if btn_type == 'primary' else 'bg-secondary text-secondary-foreground hover:bg-secondary/80'}'>"
        f"{escape_html(cta_label)}"
        f"</button>"
        f"</div>"
        f"</div>"
    )
    card_comp = Card(RawHtml(body_html), padding="none", class_name=f"pdu-pricing-card rounded-2xl overflow-hidden {border_cls}".strip(), **kwargs)
    _add_component(card_comp)
    return card_comp


def code_editor(
    code_content: str = "",
    language: str = "python",
    theme: str = "dark",
    on_change: Optional[Callable] = None,
    **kwargs
) -> CodeEditor:
    """Add an interactive code editor."""
    return _add_component(CodeEditor(code=code_content, language=language, theme=theme, on_change=on_change, **kwargs))


# ============================================================================
# Final Version Commercial Extensions (v1.5.0)
# ============================================================================

def navbar(
    *children: Component,
    title: Optional[str] = None,
    brand: Optional[str] = None,
    logo: Optional[str] = None,
    links: Optional[List[Dict[str, str]]] = None,
    search: Union[bool, str] = False,
    user: Optional[Dict[str, Any]] = None,
    sticky: bool = True,
    **kwargs
) -> Navbar:
    """
    Render a modern commercial application header bar with branding, navigation links, instant search, and user profile.
    Supports both context manager syntax (`with pdu.navbar():`) and direct child arguments.
    """
    nav_title = brand or title
    nav_comp = Navbar(
        *children,
        brand=nav_title,
        logo=logo,
        links=links,
        search=search,
        user=user,
        sticky=sticky,
        **kwargs
    )
    return _add_component(nav_comp)


def footer(
    copyright: Optional[str] = None,
    links: Optional[List[Dict[str, str]]] = None,
    brand: Optional[str] = None,
    logo: Optional[str] = None,
    *children: Component,
    **kwargs
) -> Component:
    """
    Render a modern commercial footer bar with branding, copyright statement, and navigation links.
    Supports both context manager syntax (`with pdu.footer():`) and direct arguments.
    """
    from .components.navigation import Footer
    return _add_component(Footer(*children, copyright=copyright, links=links, brand=brand, logo=logo, **kwargs))


def login_page(
    title: str = "Sign in to PyDataUI",
    subtitle: str = "Enter your credentials to access your data workspace",
    logo: Optional[str] = None,
    redirect_to: str = "/",
    **kwargs
) -> Component:
    """
    Render a production-ready authentication/login page with CSRF protection, input validation, and theming.
    """
    from .auth.components import LoginPage
    logo_comp = RawHtml(f"<span class='text-3xl mb-2'>{logo}</span>") if logo else None
    return _add_component(LoginPage(title=title, subtitle=subtitle, logo=logo_comp, redirect_to=redirect_to, **kwargs))


def breadcrumb(
    items: Optional[List[Union[str, Dict[str, str], Tuple[str, str]]]] = None,
    separator: str = "/",
    **kwargs
) -> Breadcrumb:
    """
    Render a clean hierarchical breadcrumb trail (e.g. `pdu.breadcrumb(["Home", "Clusters", "Node 04"])`).
    """
    return _add_component(Breadcrumb(items=items, separator=separator, **kwargs))


def image(
    image: Any,
    caption: Optional[str] = None,
    width: Optional[Union[int, str]] = None,
    height: Optional[Union[int, str]] = None,
    use_container_width: bool = False,
    alt: Optional[str] = None,
    rounded: bool = True,
    priority: bool = False,
    optimize: bool = False,
    quality: int = 80,
    **kwargs
) -> Image:
    """
    Display an image from a URL, local path, raw bytes, or PIL Image (Streamlit `st.image` equivalent).
    Supports ``priority=True`` (eager hero loading) and ``optimize=True`` (on-the-fly WebP resizing via ``/_pdu/image``).
    """
    w = "100%" if use_container_width else width
    return _add_component(Image(
        src=image,
        caption=caption,
        width=w,
        height=height,
        alt=alt,
        rounded=rounded,
        priority=priority,
        optimize=optimize,
        quality=quality,
        **kwargs
    ))


def video(
    data: Any,
    format: str = "video/mp4",
    caption: Optional[str] = None,
    controls: bool = True,
    autoplay: bool = False,
    muted: bool = False,
    loop: bool = False,
    width: Optional[Union[int, str]] = None,
    height: Optional[Union[int, str]] = None,
    aspect: Optional[str] = None,
    fit: str = "cover",
    **kwargs
) -> Video:
    """
    Display a native HTML5 video player (Streamlit `st.video` equivalent).
    Supports modern vertical video reels (`aspect="9/16"`, `fit="cover"`), background ambient loops (`controls=False, autoplay=True, muted=True, loop=True`), and captions.
    """
    return _add_component(Video(
        src=data,
        caption=caption,
        controls=controls,
        autoplay=autoplay,
        muted=muted,
        loop=loop,
        width=width,
        height=height,
        aspect=aspect,
        fit=fit,
        **kwargs
    ))


def audio(
    data: Any,
    format: str = "audio/mp3",
    caption: Optional[str] = None,
    controls: bool = True,
    autoplay: bool = False,
    muted: bool = False,
    loop: bool = False,
    **kwargs
) -> Audio:
    """
    Display a native HTML5 audio player (Streamlit `st.audio` equivalent).
    """
    return _add_component(Audio(
        src=data,
        caption=caption,
        controls=controls,
        autoplay=autoplay,
        muted=muted,
        loop=loop,
        **kwargs
    ))


def popover(
    label: str = "Options",
    *children: Component,
    position: str = "bottom",
    icon: Optional[str] = None,
    **kwargs
) -> Popover:
    """
    Add a floating popover overlay container (Streamlit `st.popover` equivalent).
    Supports `with pdu.popover("Filter Options"):` syntax to nest controls inside a floating card.
    """
    trigger_text = f"{icon} {label}" if icon else label
    trigger_btn = RawHtml(f"<button type='button' class='inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium rounded-xl border border-border bg-card hover:bg-muted text-foreground transition-all shadow-xs cursor-pointer'>{escape_html(trigger_text)} <span class='text-[10px] opacity-70'>▼</span></button>")
    pop_comp = Popover(*children, trigger=trigger_btn, position=position, **kwargs)
    return _add_component(pop_comp)


def tooltip(
    text: str,
    *children: Component,
    position: str = "top",
    **kwargs
) -> Tooltip:
    """
    Render a contextual hover tooltip over child components or as a standalone info marker.
    """
    return _add_component(Tooltip(text=text, position=position, *children, **kwargs))


def write_stream(
    stream: Union[Iterator[Any], AsyncIterator[Any], Callable, Any],
    key: Optional[str] = None,
    **kwargs
) -> str:
    """
    Stream real-time tokens (e.g. from OpenAI, Ollama, LangChain, or custom generators) directly into the UI (Streamlit `st.write_stream` equivalent).
    Consumes the generator, updates markdown in real time, and returns the aggregated text output.
    """
    generator = stream() if callable(stream) and not inspect.isgenerator(stream) else stream

    accumulated = []
    try:
        for chunk in generator:
            if isinstance(chunk, str):
                text_piece = chunk
            elif isinstance(chunk, dict):
                text_piece = chunk.get("content") or chunk.get("delta", {}).get("content") or chunk.get("message", {}).get("content") or str(chunk)
            elif hasattr(chunk, "content"):
                text_piece = str(chunk.content)
            elif hasattr(chunk, "text"):
                text_piece = str(chunk.text)
            else:
                text_piece = str(chunk)
            accumulated.append(text_piece)
    except Exception as e:
        accumulated.append(f"\n[Stream error: {e}]")

    full_text = "".join(accumulated)
    if key:
        session_state[key] = full_text

    write(full_text)
    return full_text


def date_range_picker(
    label: str = "Date Range",
    value: Optional[Tuple[Optional[str], Optional[str]]] = None,
    min_date: Optional[str] = None,
    max_date: Optional[str] = None,
    key: Optional[str] = None,
    help: Optional[str] = None,
    on_change: Optional[Callable] = None,
    **kwargs
) -> Tuple[Optional[str], Optional[str]]:
    """
    Render a dual-date range selector (Start Date → End Date) bound to session state.
    Returns a tuple of `(start_date, end_date)`.
    """
    start_key = f"{key}_start" if key else generate_id("dt_start")
    end_key = f"{key}_end" if key else generate_id("dt_end")

    init_start = value[0] if (value and len(value) >= 1) else None
    init_end = value[1] if (value and len(value) >= 2) else None

    if key:
        if key in session_state and isinstance(session_state[key], (list, tuple)) and len(session_state[key]) >= 2:
            init_start, init_end = session_state[key][0], session_state[key][1]
        else:
            session_state[key] = (init_start, init_end)

    help_html = ""
    if help:
        help_html = f"<span class='group relative inline-flex items-center text-muted-foreground/70 hover:text-foreground cursor-help text-[11px] w-3.5 h-3.5 rounded-full border border-border/80 justify-center select-none ml-1'>?<span class='hidden group-hover:block absolute bottom-full left-1/2 -translate-x-1/2 mb-1.5 px-2 py-1 text-[11px] font-normal text-popover-foreground bg-popover border border-border/80 rounded-md shadow-lg pointer-events-none whitespace-normal min-w-[140px] max-w-xs text-center z-50'>{escape_html(help)}</span></span>"

    min_attr = f"min='{min_date}'" if min_date else ""
    max_attr = f"max='{max_date}'" if max_date else ""
    start_val = escape_html(init_start or "")
    end_val = escape_html(init_end or "")

    picker_html = (
        f"<div class='pdu-date-range-wrapper my-2'>"
        f"<label class='block text-xs font-semibold uppercase tracking-wider text-muted-foreground mb-1.5'>{escape_html(label)}{help_html}</label>"
        f"<div class='flex items-center gap-2'>"
        f"<input type='date' name='{start_key}' value='{start_val}' {min_attr} {max_attr} class='px-3 py-1.5 text-xs rounded-xl border border-border bg-card text-foreground focus:ring-1 focus:ring-primary focus:outline-none' />"
        f"<span class='text-muted-foreground text-xs font-bold'>→</span>"
        f"<input type='date' name='{end_key}' value='{end_val}' {min_attr} {max_attr} class='px-3 py-1.5 text-xs rounded-xl border border-border bg-card text-foreground focus:ring-1 focus:ring-primary focus:outline-none' />"
        f"</div>"
        f"</div>"
    )
    _add_component(RawHtml(picker_html))
    return (init_start, init_end)


def data_editor(
    data: Any,
    num_rows: str = "fixed",
    disabled_columns: Optional[List[str]] = None,
    key: Optional[str] = None,
    **kwargs
) -> Any:
    """
    Render an interactive in-place editable spreadsheet table (Streamlit `st.data_editor` equivalent).
    Users can edit cell values inline, with changes synchronizing back to `session_state`.
    """
    records = []
    columns = []

    if hasattr(data, "to_dict"):
        try:
            records = data.to_dict(orient="records")
            columns = list(data.columns)
        except Exception:
            records = []
    elif isinstance(data, list) and len(data) > 0 and isinstance(data[0], dict):
        records = [dict(r) for r in data]
        columns = list(data[0].keys())
    elif isinstance(data, dict):
        columns = list(data.keys())
        first_col = list(data.values())[0] if data else []
        length = len(first_col) if isinstance(first_col, (list, tuple)) else 1
        records = [{k: data[k][i] for k in columns} for i in range(length)]
    else:
        records = []
        columns = []

    editor_key = key or generate_id("editor")
    current_data = session_state.get(editor_key, records)

    disabled_set = set(disabled_columns or [])

    th_html = "".join(f"<th class='px-3 py-2 text-left text-xs font-semibold text-muted-foreground uppercase tracking-wider border-b border-border bg-muted/30'>{escape_html(c)}</th>" for c in columns)

    tr_html = []
    for r_idx, row in enumerate(current_data):
        td_cells = []
        for c in columns:
            val = row.get(c, "")
            is_disabled = c in disabled_set
            dis_attr = "readonly disabled class='w-full px-2 py-1 text-xs bg-muted/20 text-muted-foreground rounded border border-transparent'" if is_disabled else f"name='{editor_key}_{r_idx}_{c}' class='w-full px-2 py-1 text-xs bg-transparent text-foreground rounded border border-transparent focus:border-primary focus:bg-background/80 transition-all outline-none'"
            td_cells.append(f"<td class='p-1 border-b border-border/50'><input type='text' value='{escape_html(str(val))}' {dis_attr} /></td>")
        tr_html.append(f"<tr class='hover:bg-muted/10 transition-colors'>{''.join(td_cells)}</tr>")

    table_html = (
        f"<div class='pdu-data-editor-container my-3 overflow-x-auto rounded-xl border border-border/80 bg-card shadow-sm'>"
        f"<div class='px-4 py-2 border-b border-border/60 flex items-center justify-between text-xs text-muted-foreground font-medium'>"
        f"<span>Interactive Data Editor ({len(current_data)} rows)</span>"
        f"<span class='text-[10px] text-primary/80 uppercase font-semibold'>● Double-click cell to edit</span>"
        f"</div>"
        f"<table class='w-full text-sm border-collapse'>"
        f"<thead><tr>{th_html}</tr></thead>"
        f"<tbody>{''.join(tr_html)}</tbody>"
        f"</table>"
        f"</div>"
    )
    _add_component(RawHtml(table_html))

    if hasattr(data, "iloc"):
        import pandas as pd
        return pd.DataFrame(current_data)
    return current_data


# ============================================================================
# Application Lifecycle & Runner
# ============================================================================

def link(label: str, href: str = "#", **kwargs) -> Component:
    """Add a styled hyperlink."""
    from .components.typography import Link
    return _add_component(Link(label, href=href, **kwargs))


def _sanitize_outlet_id(name: str) -> str:
    """Normalize an outlet identifier into a safe DOM suffix."""
    slug = re.sub(r"[^a-zA-Z0-9_-]+", "-", str(name or "sub").strip()).strip("-")
    return slug or "sub"


class _OutletWrapper(Component):
    """Named nested layout outlet container swapped cleanly by ``pdu.outlet_link``."""

    def __init__(self, outlet_name: str, default_content: Any = None, class_name: str = ""):
        super().__init__()
        self.outlet_name = _sanitize_outlet_id(outlet_name)
        self.dom_id = f"pdu-outlet-{self.outlet_name}"
        self.class_name = class_name
        self.children_list: List[Component] = []
        if isinstance(default_content, Component):
            self.children_list.append(default_content)
        elif default_content is not None:
            self.children_list.append(RawHtml(f"<div class='text-sm text-muted-foreground'>{escape_html(str(default_content))}</div>"))

    def __enter__(self):
        _get_container_stack().append(self.children_list)
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        stack = _get_container_stack()
        if stack and stack[-1] is self.children_list:
            stack.pop()

    async def __aenter__(self):
        return self.__enter__()

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        return self.__exit__(exc_type, exc_val, exc_tb)

    def render(self, state_snapshot: Optional[Dict[str, Any]] = None) -> str:
        inner = "".join(c.render(state_snapshot) for c in self.children_list)
        extra_cls = f" {self.class_name}" if self.class_name else ""
        return (
            f"<div id='{self.dom_id}' data-pdu-outlet='{self.outlet_name}' "
            f"class='pdu-outlet w-full{extra_cls}'>{inner}</div>"
        )


def outlet(
    name: str = "sub",
    default_content: Any = None,
    *,
    class_name: str = "",
) -> _OutletWrapper:
    """
    Declare a named persistent sub-layout outlet (Next.js nested ``{children}`` equivalent).

    Navigation via ``pdu.outlet_link(path, outlet=name)`` swaps only ``#pdu-outlet-{name}``
    while keeping outer chrome (navbar, sidebar, and sub-navigation tabs) mounted.

    Can be used directly or as a ``with pdu.outlet("settings"):`` block.
    """
    comp = _OutletWrapper(name, default_content=default_content, class_name=class_name)
    return _add_component(comp)


def _current_request_path() -> str:
    """Resolve the active URL path (without query string) for request-scoped link matching."""
    try:
        from .request import current_request
        req = current_request()
        if req is not None:
            url_obj = getattr(req, "url", None)
            raw_path = getattr(url_obj, "path", None) if url_obj is not None else getattr(req, "path", None)
            if raw_path:
                return str(raw_path).split("?", 1)[0] or "/"
    except Exception:
        pass
    try:
        from .state import _current_session
        sess = _current_session.get()
        if sess and getattr(sess, "current_page", None):
            return str(sess.current_page)
    except Exception:
        pass
    return ""


def _is_link_active(target_page: str, current_path: str, exact: bool = True) -> bool:
    if not current_path or not target_page:
        return False
    norm_t = target_page.split("?", 1)[0].rstrip("/") or "/"
    norm_c = current_path.split("?", 1)[0].rstrip("/") or "/"
    if norm_t == norm_c:
        return True
    if not exact and norm_t != "/" and norm_c.startswith(norm_t + "/"):
        return True
    return False


def _build_nav_link_html(
    page: str,
    label: Optional[str],
    icon: Optional[str],
    *,
    target_id: Optional[str],
    prefetch: bool,
    transition: bool = False,
    scroll: bool = True,
    replace: bool = False,
    active_class: str = "bg-primary/10 text-primary font-semibold",
    exact: bool = True,
    class_name: str = "",
) -> str:
    """Build shared navigation anchor markup for ``page_link`` and ``outlet_link``."""
    display_label = label or page.replace('/', '').replace('_', ' ').replace('-', ' ').title() or "Home"
    icon_html = f"<span class='text-base select-none shrink-0'>{escape_html(icon)}</span>" if icon else ""
    htmx_attrs = ""
    if target_id:
        safe_target = escape_html(target_id)
        swap_val = "outerHTML transition:true" if transition else "outerHTML"
        history_attr = "hx-replace-url='true'" if replace else "hx-push-url='true'"
        htmx_attrs = (
            f" hx-get='{escape_html(page)}' hx-target='#{safe_target}' "
            f"hx-select='#{safe_target}' hx-swap='{swap_val}' {history_attr}"
        )
    prefetch_attr = " data-pdu-prefetch='true'" if prefetch else " data-pdu-prefetch='false'"
    scroll_attr = " data-pdu-scroll='top'" if scroll else ""
    is_active = _is_link_active(page, _current_request_path(), exact=exact)
    active_attr = " aria-current='page'" if is_active else ""
    state_cls = active_class if (is_active and active_class) else "text-muted-foreground hover:text-foreground hover:bg-muted/50"
    extra_cls = f" {class_name}" if class_name else ""
    return (
        f"<a href='{escape_html(page)}'{htmx_attrs}{prefetch_attr}{scroll_attr}{active_attr} "
        f"data-pdu-active-class='{escape_html(active_class)}' "
        f"data-pdu-inactive-class='text-muted-foreground hover:text-foreground hover:bg-muted/50' "
        f"class='flex items-center gap-2.5 px-3 py-2 rounded-xl text-sm font-medium transition-colors w-full {state_cls}{extra_cls}'>"
        f"{icon_html}<span>{escape_html(display_label)}</span></a>"
    )


class _NavLinkComponent(Component):
    """Lazily evaluates active link classes against the active request path at render time."""

    def __init__(self, builder: Callable[[], str]):
        super().__init__()
        self._builder = builder

    def render(self, state_snapshot: Optional[dict] = None) -> str:
        return self._builder()


def page_link(
    page: str,
    label: Optional[str] = None,
    icon: Optional[str] = None,
    *,
    persist_layout: bool = True,
    prefetch: bool = True,
    transition: bool = False,
    scroll: bool = True,
    replace: bool = False,
    active_class: str = "bg-primary/10 text-primary font-semibold",
    exact: bool = True,
    class_name: str = "",
    **kwargs,
) -> Component:
    """
    Render a styled navigation link to another page (Streamlit `st.page_link` equivalent).
    Supports hover prefetching, scroll restoration, history replacement, active link styling, CSS view transitions, and persistent sidebar swaps.
    """
    return _add_component(_NavLinkComponent(lambda: _build_nav_link_html(
        page,
        label,
        icon,
        target_id="pdu-dx-main" if persist_layout else None,
        prefetch=prefetch,
        transition=transition,
        scroll=scroll,
        replace=replace,
        active_class=active_class,
        exact=exact,
        class_name=class_name,
    )))


def outlet_link(
    page: str,
    label: Optional[str] = None,
    icon: Optional[str] = None,
    *,
    outlet: str = "sub",
    prefetch: bool = True,
    transition: bool = False,
    scroll: bool = False,
    replace: bool = False,
    active_class: str = "bg-primary/10 text-primary font-semibold",
    exact: bool = True,
    class_name: str = "",
    **kwargs,
) -> Component:
    """
    Render a sub-navigation link targeting a named ``pdu.outlet(name)`` container.
    Updates only ``#pdu-outlet-{outlet}`` + the browser URL without tearing down parent tabs/chrome.
    """
    target_id = f"pdu-outlet-{_sanitize_outlet_id(outlet)}"
    return _add_component(_NavLinkComponent(lambda: _build_nav_link_html(
        page,
        label,
        icon,
        target_id=target_id,
        prefetch=prefetch,
        transition=transition,
        scroll=scroll,
        replace=replace,
        active_class=active_class,
        exact=exact,
        class_name=class_name,
    )))


def switch_page(path: str) -> Response:
    """
    Navigate to a different page route (Streamlit `st.switch_page` equivalent).
    Works seamlessly in both standard HTTP requests and reactive HTMX event callbacks.
    """
    session_state["_redirect_url"] = path
    return HTMLResponse("", status_code=200, headers={"HX-Redirect": path, "Location": path})


def rerun(scope: str = "app") -> Response:
    """
    Rerun the Python script / re-render the view immediately (Streamlit `st.rerun` equivalent).
    """
    session_state["_rerun_requested"] = True
    session_state["_rerun_scope"] = scope
    return HTMLResponse("", status_code=200, headers={"HX-Refresh": "true"} if scope == "app" else {})


class _DialogWrapper(Component):
    """Accessible modal dialog overlay."""
    def __init__(self, title_text: str, children: List[Component], dialog_id: str):
        super().__init__()
        self.title_text = title_text
        self.children_list = children
        self.dialog_id = dialog_id

    def render(self, state_snapshot=None) -> str:
        rendered_children = "".join(c.render(state_snapshot) for c in self.children_list)
        return (
            f"<div id='{self.dialog_id}' class='pdu-dialog-overlay fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-sm p-4 animate-in fade-in duration-200'>"
            f"<div class='relative w-full max-w-lg rounded-2xl bg-card border border-border p-6 shadow-2xl space-y-4 text-foreground' onclick='event.stopPropagation()'>"
            f"<div class='flex items-center justify-between border-b border-border/60 pb-3'>"
            f"<h3 class='text-lg font-semibold tracking-tight'>{escape_html(self.title_text)}</h3>"
            f"<button type='button' onclick=\"document.getElementById('{self.dialog_id}').remove()\" "
            f"class='p-1 rounded-lg text-muted-foreground hover:text-foreground hover:bg-muted text-lg leading-none cursor-pointer'>&times;</button>"
            f"</div>"
            f"<div class='space-y-4'>{rendered_children}</div>"
            f"</div>"
            f"</div>"
        )


class DialogManager:
    """Manages modal dialogs supporting both decorator and context manager syntax."""
    def __init__(self, title: str):
        self.title = title
        self.children: List[Component] = []
        self.dialog_id = generate_id("dialog")

    def __enter__(self):
        _get_container_stack().append(self.children)
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        stack = _get_container_stack()
        if stack and stack[-1] is self.children:
            stack.pop()

    async def __aenter__(self):
        return self.__enter__()

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        return self.__exit__(exc_type, exc_val, exc_tb)
        _add_component(_DialogWrapper(self.title, self.children, self.dialog_id))

    def __call__(self, func: Callable):
        def wrapper(*args, **kwargs):
            with DialogManager(self.title):
                return func(*args, **kwargs)
        return wrapper

    def __getattr__(self, name: str) -> Any:
        try:
            import pydataui.dx as dx_mod
            if hasattr(dx_mod, name):
                fn = getattr(dx_mod, name)
                if callable(fn):
                    def method_proxy(*args, **kwargs):
                        with self:
                            return fn(*args, **kwargs)
                    return method_proxy
        except Exception:
            pass
        raise AttributeError(f"'{self.__class__.__name__}' object has no attribute '{name}'")


def dialog(title: str) -> DialogManager:
    """
    Decorator or context manager to create a modal dialog overlay (Streamlit `st.dialog` equivalent).

    Example as context manager::

        with pdu.dialog("Confirm Action"):
            pdu.write("Are you sure?")
            pdu.button("Yes", on_click=do_it)

    Example as decorator::

        @pdu.dialog("User Details")
        def show_user(user):
            pdu.write(user)
    """
    return DialogManager(title)


class _StatusWrapper(Component):
    """Live status container showing progress of multi-step operations."""
    def __init__(self, label: str, state: str, expanded: bool, children: List[Component], status_id: str):
        super().__init__()
        self.label = label
        self.state = state
        self.expanded = expanded
        self.children_list = children
        self.status_id = status_id

    def render(self, state_snapshot=None) -> str:
        icons = {
            "running": "<svg class='animate-spin w-4 h-4 text-primary shrink-0' xmlns='http://www.w3.org/2000/svg' fill='none' viewBox='0 0 24 24'><circle class='opacity-25' cx='12' cy='12' r='10' stroke='currentColor' stroke-width='3.5'></circle><path class='opacity-85' fill='currentColor' d='M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z'></path></svg>",
            "complete": "<span class='text-emerald-500 font-bold'>✓</span>",
            "error": "<span class='text-rose-500 font-bold'>✕</span>",
        }
        icon_html = icons.get(self.state, icons["running"])
        border_col = "border-primary/40" if self.state == "running" else ("border-emerald-500/40" if self.state == "complete" else "border-rose-500/40")
        rendered_children = "".join(c.render(state_snapshot) for c in self.children_list)
        open_attr = " open" if self.expanded else ""
        return (
            f"<details id='{self.status_id}' class='pdu-status border {border_col} rounded-2xl bg-card/60 shadow-sm transition-all my-3'{open_attr}>"
            f"<summary class='px-4 py-3 font-medium cursor-pointer text-sm select-none hover:bg-muted/40 transition-colors rounded-2xl flex items-center justify-between text-foreground'>"
            f"<span class='flex items-center gap-2.5'>{icon_html}<span class='font-semibold'>{escape_html(self.label)}</span></span>"
            f"<span class='text-muted-foreground text-xs'>▼</span>"
            f"</summary>"
            f"<div class='px-4 py-3 border-t border-border/50 text-sm space-y-3'>{rendered_children}</div>"
            f"</details>"
        )


class StatusContext:
    def __init__(self, label: str, state: str = "running", expanded: bool = True):
        self.label = label
        self.state = state
        self.expanded = expanded
        self.children: List[Component] = []
        self.status_id = generate_id("status")
        self._wrapper: Optional[_StatusWrapper] = None

    def __enter__(self):
        self._wrapper = _StatusWrapper(self.label, self.state, self.expanded, self.children, self.status_id)
        _add_component(self._wrapper)
        _get_container_stack().append(self.children)
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        stack = _get_container_stack()
        if stack and stack[-1] is self.children:
            stack.pop()

    async def __aenter__(self):
        return self.__enter__()

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        return self.__exit__(exc_type, exc_val, exc_tb)
        if exc_type is not None:
            self.state = "error"
            if self._wrapper:
                self._wrapper.state = "error"

    def update(self, label: Optional[str] = None, state: Optional[str] = None, expanded: Optional[bool] = None):
        """Update the status label, visual state ('running', 'complete', 'error'), and expanded flag."""
        if label is not None:
            self.label = label
            if self._wrapper:
                self._wrapper.label = label
        if state is not None:
            self.state = state
            if self._wrapper:
                self._wrapper.state = state
        if expanded is not None:
            self.expanded = expanded
            if self._wrapper:
                self._wrapper.expanded = expanded

    def __getattr__(self, name: str) -> Any:
        try:
            import pydataui.dx as dx_mod
            if hasattr(dx_mod, name):
                fn = getattr(dx_mod, name)
                if callable(fn):
                    def method_proxy(*args, **kwargs):
                        with self:
                            return fn(*args, **kwargs)
                    return method_proxy
        except Exception:
            pass
        raise AttributeError(f"'{self.__class__.__name__}' object has no attribute '{name}'")


def status(label: str, expanded: bool = True, state: str = "running") -> StatusContext:
    """
    Context manager to display multi-step progress with expandable logs (Streamlit `st.status` equivalent).

    Example::

        with pdu.status("Executing agent workflow...", expanded=True) as s:
            pdu.write("Querying telemetry nodes...")
            pdu.write("Synthesizing analysis...")
            s.update(label="Analysis complete!", state="complete", expanded=False)
    """
    return StatusContext(label, state=state, expanded=expanded)


class _EmptyContainer(Component):
    def __init__(self, element_id: str):
        super().__init__()
        self.element_id = element_id
        self.children_list: List[Component] = []

    def render(self, state_snapshot=None) -> str:
        if not self.children_list:
            return f"<div id='{self.element_id}' class='pdu-empty'></div>"
        rendered = "".join(c.render(state_snapshot) for c in self.children_list)
        return f"<div id='{self.element_id}' class='pdu-empty'>{rendered}</div>"


class EmptyPlaceholder:
    def __init__(self):
        self.element_id = generate_id("empty")
        self._container = _EmptyContainer(self.element_id)
        _add_component(self._container)

    def write(self, *args, **kwargs):
        self._container.children_list.clear()
        with _ContainerContext(self._container.children_list):
            write(*args, **kwargs)

    def text(self, content: str, **kwargs):
        self._container.children_list.clear()
        with _ContainerContext(self._container.children_list):
            text(content, **kwargs)

    def empty(self):
        self._container.children_list.clear()

    def container(self) -> _ContainerContext:
        self._container.children_list.clear()
        return _ContainerContext(self._container.children_list)


def empty() -> EmptyPlaceholder:
    """
    Create a single-element placeholder container that can be cleared or overwritten (Streamlit `st.empty` equivalent).
    """
    return EmptyPlaceholder()


# ============================================================================
# Caching Engines (`@pdu.cache_data`, `@pdu.cache_resource`)
# ============================================================================

_DATA_CACHE: Dict[str, Tuple[float, Any]] = {}
_RESOURCE_CACHE: Dict[str, Tuple[float, Any]] = {}

def _cache_func_prefix(func: Callable) -> str:
    return f"{getattr(func, '__module__', '')}:{getattr(func, '__qualname__', getattr(func, '__name__', 'fn'))}:"

def _cache_key(func: Callable, args: tuple, kwargs: dict) -> str:
    prefix = _cache_func_prefix(func)
    try:
        raw_args = f"{str(args)}:{str(sorted(kwargs.items()))}"
    except Exception:
        raw_args = str(id(args))
    args_hash = hashlib.sha256(raw_args.encode("utf-8", errors="ignore")).hexdigest()
    return f"{prefix}{args_hash}"

class _CacheDataDecorator:
    def __init__(self, ttl: Optional[float] = None, max_entries: Optional[int] = None):
        self.ttl = ttl
        self.max_entries = max_entries

    def __call__(self, func: Callable):
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            key = _cache_key(func, args, kwargs)
            now = time.time()
            if key in _DATA_CACHE:
                cached_time, val = _DATA_CACHE[key]
                if self.ttl is None or (now - cached_time) < self.ttl:
                    return copy.deepcopy(val)
            res = func(*args, **kwargs)
            if self.max_entries and len(_DATA_CACHE) >= self.max_entries:
                oldest_key = min(_DATA_CACHE.keys(), key=lambda k: _DATA_CACHE[k][0])
                _DATA_CACHE.pop(oldest_key, None)
            _DATA_CACHE[key] = (now, copy.deepcopy(res))
            return res

        def clear():
            prefix = _cache_func_prefix(func)
            to_del = [k for k in _DATA_CACHE if k.startswith(prefix)]
            for k in to_del:
                _DATA_CACHE.pop(k, None)

        wrapper.clear = clear
        return wrapper

    @staticmethod
    def clear():
        _DATA_CACHE.clear()


class _CacheResourceDecorator:
    def __init__(self, ttl: Optional[float] = None, max_entries: Optional[int] = None):
        self.ttl = ttl
        self.max_entries = max_entries

    def __call__(self, func: Callable):
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            key = _cache_key(func, args, kwargs)
            now = time.time()
            if key in _RESOURCE_CACHE:
                cached_time, val = _RESOURCE_CACHE[key]
                if self.ttl is None or (now - cached_time) < self.ttl:
                    return val
            res = func(*args, **kwargs)
            if self.max_entries and len(_RESOURCE_CACHE) >= self.max_entries:
                oldest_key = min(_RESOURCE_CACHE.keys(), key=lambda k: _RESOURCE_CACHE[k][0])
                _RESOURCE_CACHE.pop(oldest_key, None)
            _RESOURCE_CACHE[key] = (now, res)
            return res

        def clear():
            prefix = _cache_func_prefix(func)
            to_del = [k for k in _RESOURCE_CACHE if k.startswith(prefix)]
            for k in to_del:
                _RESOURCE_CACHE.pop(k, None)

        wrapper.clear = clear
        return wrapper

    @staticmethod
    def clear():
        _RESOURCE_CACHE.clear()


def cache_data(func: Optional[Callable] = None, *, ttl: Optional[float] = None, max_entries: Optional[int] = None):
    """
    Decorator to cache function results (DataFrames, queries, computations) (Streamlit `st.cache_data` equivalent).
    Supports time-to-live (`ttl` in seconds) and `max_entries` eviction.
    """
    if func is not None and callable(func):
        return _CacheDataDecorator(ttl=ttl, max_entries=max_entries)(func)
    return _CacheDataDecorator(ttl=ttl, max_entries=max_entries)

cache_data.clear = _CacheDataDecorator.clear


def cache_resource(func: Optional[Callable] = None, *, ttl: Optional[float] = None, max_entries: Optional[int] = None):
    """
    Decorator to cache shared global singleton resources (ML models, DB pools, API clients) (Streamlit `st.cache_resource` equivalent).
    """
    if func is not None and callable(func):
        return _CacheResourceDecorator(ttl=ttl, max_entries=max_entries)(func)
    return _CacheResourceDecorator(ttl=ttl, max_entries=max_entries)

cache_resource.clear = _CacheResourceDecorator.clear


# ============================================================================
# Navigation & Menus
# ============================================================================

class _NavigationMenu(Component):
    """Lazily renders sidebar navigation links from current router state on every request."""

    def __init__(self, pages: Optional[Union[List[str], Dict[str, List[str]]]] = None):
        super().__init__()
        self.pages = pages

    def render(self, state_snapshot=None) -> str:
        app = get_app()
        all_pages = app._page_router.get_all_pages()

        curr_path = "/"
        try:
            from .state import _current_session
            sess = _current_session.get()
            if sess and sess.current_page:
                curr_path = sess.current_page
        except Exception:
            pass

        def _render_link(p_path: str) -> str:
            page_obj = app._page_router.get_page(p_path)
            display_label = (page_obj.title if page_obj and page_obj.title else None) or p_path.replace('/', '').replace('_', ' ').replace('-', ' ').title() or "Home"
            active = _is_link_active(p_path, curr_path, exact=True)
            active_attr = " aria-current='page'" if active else ""
            active_cls = "bg-primary text-primary-foreground font-semibold shadow-sm" if active else "text-muted-foreground hover:text-foreground hover:bg-muted/50"
            return (
                f"<a href='{escape_html(p_path)}'{active_attr} class='flex items-center gap-2.5 px-3 py-2 rounded-xl text-sm font-medium transition-colors w-full {active_cls}'>"
                f"<span>{escape_html(display_label)}</span></a>"
            )

        links_html = []
        if isinstance(self.pages, dict):
            for section, section_pages in self.pages.items():
                links_html.append(f"<div class='px-3 pt-3 pb-1 text-[11px] font-semibold text-muted-foreground uppercase tracking-wider'>{escape_html(section)}</div>")
                for p_path in dict.fromkeys(section_pages):
                    links_html.append(_render_link(p_path))
        else:
            route_list = list(dict.fromkeys(
                self.pages if isinstance(self.pages, list)
                else [p.path for p in all_pages if '{' not in p.path]
            ))
            for p_path in route_list:
                links_html.append(_render_link(p_path))

        return f"<nav class='space-y-1 w-full my-2'>{''.join(links_html)}</nav>"


def navigation(pages: Optional[Union[List[str], Dict[str, List[str]]]] = None) -> Component:
    """
    Render a modern, styled sidebar navigation menu (Streamlit `st.navigation` equivalent).
    Automatically highlights the currently active page and deduplicates registered routes.

    Example::

        with pdu.sidebar():
            pdu.navigation()  # Auto-discovers all @pdu.page routes
    """
    return _add_component(_NavigationMenu(pages))


# ============================================================================
# Production Authentication Helpers
# ============================================================================

def login(username: str, password: str) -> bool:
    """
    Authenticate a user in procedural Streamlit mode.
    Integrates directly with PyDataUI's AuthManager, sets session JWT tokens, and updates session_state.
    Returns True if authentication succeeded, False otherwise.
    """
    app = get_app()
    from .auth.manager import AuthManager
    if app.auth is None:
        auth_mgr = AuthManager.get_default() or AuthManager()
        app.auth = auth_mgr
        AuthManager.set_default(auth_mgr)
    auth_mgr = app.auth

    token = auth_mgr.authenticate(username, password)
    if token:
        user = auth_mgr.verify_token(token)
        try:
            from .state import _current_session
            sess = _current_session.get()
            if sess:
                sess.data["auth_token"] = token
                sess.data["auth_user_id"] = user.id if user else username
                if "dx_session_state" not in sess.data:
                    sess.data["dx_session_state"] = {}
                sess.data["dx_session_state"]["authenticated"] = True
                sess.data["dx_session_state"]["user"] = user.username if user else username
                sess.data["dx_session_state"]["user_roles"] = list(user.roles) if user else []
        except Exception:
            pass
        session_state["authenticated"] = True
        session_state["user"] = user.username if user else username
        session_state["user_roles"] = list(user.roles) if user else []
        session_state.pop("auth_error", None)
        return True
    else:
        session_state["authenticated"] = False
        session_state["auth_error"] = "Invalid username or password"
        return False


def logout() -> None:
    """
    Sign out the current user and revoke their session.
    """
    try:
        from .state import _current_session
        sess = _current_session.get()
        if sess:
            auth_token = sess.data.get("auth_token")
            if auth_token:
                app = get_app()
                if app.auth:
                    app.auth.revoke_token(auth_token)
            sess.data["auth_token"] = ""
            sess.data["auth_user_id"] = None
            if "dx_session_state" in sess.data:
                sess.data["dx_session_state"]["authenticated"] = False
                sess.data["dx_session_state"]["user"] = None
                sess.data["dx_session_state"]["user_roles"] = []
    except Exception:
        pass
    session_state["authenticated"] = False
    session_state["user"] = None
    session_state["user_roles"] = []


def is_authenticated() -> bool:
    """Return True if a user is currently authenticated in this session."""
    try:
        from .state import _current_session
        sess = _current_session.get()
        if sess and sess.data.get("auth_token"):
            return True
    except Exception:
        pass
    return bool(session_state.get("authenticated", False))


def current_user() -> Optional[Any]:
    """Return the currently authenticated User instance or username."""
    try:
        from .state import _current_session
        sess = _current_session.get()
        if sess and sess.data.get("auth_token"):
            app = get_app()
            if app.auth:
                user = app.auth.verify_token(sess.data["auth_token"])
                if user:
                    return user
    except Exception:
        pass
    return session_state.get("user")


def create_user(username: str, password: str, email: str = "", roles: Optional[List[str]] = None) -> Any:
    """
    Register a new user account with specified roles.
    """
    app = get_app()
    from .auth.manager import AuthManager
    if app.auth is None:
        auth_mgr = AuthManager()
        app.auth = auth_mgr
        AuthManager.set_default(auth_mgr)
    return app.auth.add_user(username, password, email=email, roles=roles or ["user"])


def require_auth(roles: Optional[List[str]] = None, redirect_to: str = "/login") -> bool:
    """
    Procedural authentication guard. Call at the start of a page function.
    If not authenticated or role check fails, immediately switches page to `redirect_to`.
    """
    if not is_authenticated():
        switch_page(redirect_to)
        return False
    if roles:
        user = current_user()
        user_roles = getattr(user, "roles", []) if hasattr(user, "roles") else session_state.get("user_roles", [])
        if not any(r in user_roles for r in roles):
            switch_page(redirect_to)
            return False
    return True


def _coerce_query_value(default: Any, raw: Any) -> Any:
    if raw is None:
        return default
    if isinstance(default, bool):
        if isinstance(raw, bool):
            return raw
        return str(raw).strip().lower() in ("1", "true", "yes", "on")
    if isinstance(default, int) and not isinstance(default, bool):
        try:
            return int(raw)
        except (TypeError, ValueError):
            return default
    if isinstance(default, float):
        try:
            return float(raw)
        except (TypeError, ValueError):
            return default
    if isinstance(default, (list, tuple)):
        if isinstance(raw, (list, tuple)):
            return list(raw)
        text = str(raw).strip()
        if "," in text:
            return [item.strip() for item in text.split(",") if item.strip()]
        return [text] if text else []
    if default is None:
        text = str(raw).strip()
        if text.lower() in ("true", "false"):
            return text.lower() == "true"
        try:
            return int(text)
        except ValueError:
            pass
        try:
            return float(text)
        except ValueError:
            pass
        return text
    return str(raw)


def query_state(schema_or_defaults: Any = None, push_url: bool = True) -> Any:
    """
    Bind URL query parameters to typed page filters and sync them to session state.

    Accepts a Pydantic ``BaseModel`` (class or instance) or a dict of defaults.
    Values are coerced to the declared types, stored in ``pdu.session_state``,
    and (when ``push_url=True``) emitted as ``HX-Push-Url`` so browser
    Back/Forward navigation restores the filter state.

    Example::

        from pydantic import BaseModel

        class Filters(BaseModel):
            region: str = "APAC"
            year: int = 2025
            active: bool = True

        @pdu.page("/orders")
        def orders():
            f = pdu.query_state(Filters)
            pdu.virtual_table(load_orders(f.region, f.year))
    """
    from .request import current_request
    from .state import _current_session

    raw: Dict[str, Any] = {}
    raw_items: List[tuple] = []
    request = current_request()
    if request is not None:
        try:
            raw_items = [(str(k), str(v)) for k, v in request.query_params.multi_items()]
            raw = {k: v for k, v in dict(request.query_params).items()}
        except Exception:
            raw = {}
        if not raw:
            from urllib.parse import parse_qs, urlparse
            headers = getattr(request, "headers", {}) or {}
            current_url = (headers.get("hx-current-url") or headers.get("HX-Current-URL") or "")
            if current_url:
                try:
                    parsed = parse_qs(urlparse(str(current_url)).query, keep_blank_values=True)
                    raw = {k: (v[0] if len(v) == 1 else v) for k, v in parsed.items()}
                    raw_items = [(str(k), str(item)) for k, values in parsed.items() for item in values]
                except Exception:
                    raw = {}

    model_cls = None
    defaults: Dict[str, Any] = {}

    if schema_or_defaults is None:
        defaults = {}
    elif isinstance(schema_or_defaults, dict):
        defaults = dict(schema_or_defaults)
    elif isinstance(schema_or_defaults, type) and (
        hasattr(schema_or_defaults, "model_validate") or hasattr(schema_or_defaults, "parse_obj")
    ):
        model_cls = schema_or_defaults
        fields = getattr(model_cls, "model_fields", None) or getattr(model_cls, "__fields__", {}) or {}
        for name, field in fields.items():
            default = getattr(field, "default", None)
            if default is None or type(default).__name__ == "PydanticUndefinedType":
                default = None
            defaults[name] = default
    elif hasattr(schema_or_defaults, "model_dump") or hasattr(schema_or_defaults, "dict"):
        model_cls = type(schema_or_defaults)
        if hasattr(schema_or_defaults, "model_dump"):
            defaults = dict(schema_or_defaults.model_dump())
        else:
            defaults = dict(schema_or_defaults.dict())
    else:
        raise TypeError(
            "query_state() expects a Pydantic BaseModel class/instance or a dict of defaults"
        )

    values: Dict[str, Any] = {}
    for key, default in defaults.items():
        values[key] = _coerce_query_value(default, raw[key]) if key in raw else default

    result: Any = values
    if model_cls is not None:
        try:
            if hasattr(model_cls, "model_validate"):
                result = model_cls.model_validate(values)
            else:
                result = model_cls.parse_obj(values)
            values = result.model_dump() if hasattr(result, "model_dump") else result.dict()
        except Exception as exc:
            import logging
            logging.getLogger(__name__).warning(
                "query_state validation failed (%s); falling back to declared defaults", exc
            )
            try:
                if hasattr(model_cls, "parse_obj"):
                    result = model_cls.parse_obj(defaults)
                else:
                    result = model_cls(**defaults)
            except Exception:
                result = values

    try:
        session = _current_session.get()
        if session is not None:
            dx_state = session.data.setdefault("dx_session_state", {})
            if isinstance(dx_state, dict):
                dx_state.update(values)
            if push_url:
                from urllib.parse import urlencode
                merged = [(key, val) for key, val in raw_items if key not in values]
                for key, val in values.items():
                    if val is None:
                        continue
                    if isinstance(val, (list, tuple)):
                        merged.extend((key, str(item)) for item in val)
                    else:
                        merged.append((key, str(val)))
                session.data["_pdu_push_url"] = "?" + urlencode(merged)
    except Exception:
        pass

    return result


def background(func: Optional[Callable] = None, *, mode: str = "thread"):
    """Run the decorated function in the background (thread or process) and return a task id."""
    from .tasks import background as _background
    return _background(func, mode=mode)


def task_progress(value: float, message: str = "") -> None:
    """Report progress (0-100) from inside a function decorated with ``@pdu.background``."""
    from .tasks import task_progress as _task_progress
    return _task_progress(value, message)


def task_status(task_id: str, label: str = "Task"):
    """Return a live SSE-bound progress bar for a background task."""
    from .tasks import task_status as _task_status
    return _add_component(_task_status(task_id, label=label))


def get_task(task_id: str) -> Optional[Dict[str, Any]]:
    """Return the current status record for a background task, or None."""
    from .tasks import get_task as _get_task
    return _get_task(task_id)


def cancel_task(task_id: str) -> bool:
    """Request cancellation for a background task (cooperative once running)."""
    from .tasks import cancel_task as _cancel_task
    return _cancel_task(task_id)


def protect(roles=(), redirect_to: str = "/login", public: bool = False, csrf: bool = True):
    """Unified RBAC + CSRF guard for pages, API routes, and event callbacks."""
    from .auth.decorators import protect as _protect
    return _protect(roles=roles, redirect_to=redirect_to, public=public, csrf=csrf)


def require_role(*roles, redirect_to: str = "/login"):
    """Require the current user to hold at least one of the given roles."""
    from .auth.decorators import require_role as _require_role
    return _require_role(*roles, redirect_to=redirect_to)


def static_page(path: str, title: Optional[str] = None, description: str = "",
                og_image: Optional[str] = None, canonical: Optional[str] = None,
                sitemap: bool = True, cache_max_age: Optional[int] = None,
                revalidate: Union[bool, int, float] = False,
                tags: Optional[Union[str, List[str], Tuple[str, ...]]] = None,
                static_params: Optional[Any] = None, **kwargs):
    """
    Register a pre-rendered, cacheable HTML page with OpenGraph tags, ISR tags, and sitemap entry.
    """
    app = get_app()

    def decorator(func: Callable):
        @functools.wraps(func)
        def render_wrapper(**call_kw):
            page_components: List[Component] = []
            page_sidebar: List[Component] = []
            page_container_stack: List[List[Component]] = []
            token_sb = _active_page_sidebar.set(page_sidebar)
            token_stack = _active_container_stack.set(page_container_stack)
            try:
                with _ContainerContext(page_components):
                    res = func(**call_kw) if call_kw else func()
            finally:
                _active_page_sidebar.reset(token_sb)
                _active_container_stack.reset(token_stack)

            if res is not None:
                return res

            is_wide = _page_config.get("layout") == "wide"
            theme_val = _page_config.get("theme", "zinc")
            theme_css = _resolve_theme_css(theme_val)

            effective_sidebar = page_sidebar if page_sidebar else _sidebar_components

            return _ProceduralPageLayout(
                sidebar_components=effective_sidebar,
                main_components=page_components,
                is_wide=is_wide,
                theme_css=theme_css,
            )

        render_wrapper.__name__ = getattr(func, "__name__", "static_page_wrapper")
        return app.static_page(
            path,
            title=title,
            description=description,
            og_image=og_image,
            canonical=canonical,
            sitemap=sitemap,
            cache_max_age=cache_max_age,
            revalidate=revalidate,
            tags=tags,
            static_params=static_params,
            **kwargs,
        )(render_wrapper)

    return decorator


def page(
    path: str = "/",
    title: Optional[str] = None,
    layout: Optional[Any] = None,
    *,
    public: bool = False,
    roles=(),
    stream: bool = False,
    metadata: Optional[Callable] = None,
    cache_shell: Union[bool, int] = False,
    locales: Optional[List[str]] = None,
    **kwargs,
):
    """
    Decorator to register a procedural or component page route on the default application.
    Supports dynamic segments (``/users/{id}``), ``stream=True``, ``metadata=fn``,
    ``cache_shell=True``, ``layout=...``, and i18n ``locales=...``.
    """
    app = get_app()
    def decorator(func: Callable):
        @functools.wraps(func)
        def procedural_page_wrapper(*args, **kws):
            page_components: List[Component] = []
            page_sidebar: List[Component] = []
            page_container_stack: List[List[Component]] = []
            token_sb = _active_page_sidebar.set(page_sidebar)
            token_stack = _active_container_stack.set(page_container_stack)
            try:
                with _ContainerContext(page_components):
                    res = func(*args, **kws)
            finally:
                _active_page_sidebar.reset(token_sb)
                _active_container_stack.reset(token_stack)

            if res is not None:
                return res

            is_wide = _page_config.get("layout") == "wide"
            theme_val = _page_config.get("theme", "zinc")
            theme_css = _resolve_theme_css(theme_val)

            effective_sidebar = page_sidebar if page_sidebar else _sidebar_components

            return _ProceduralPageLayout(
                sidebar_components=effective_sidebar,
                main_components=page_components,
                is_wide=is_wide,
                theme_css=theme_css,
            )

        procedural_page_wrapper.__name__ = getattr(func, "__name__", "page_wrapper")
        return app.page(
            path,
            title=title,
            layout=layout,
            public=public,
            roles=roles,
            stream=stream,
            metadata=metadata,
            cache_shell=cache_shell,
            locales=locales,
            **kwargs,
        )(procedural_page_wrapper)
    return decorator


def revalidate_path(path: str) -> bool:
    """Purge cached static/ISR HTML for ``path`` across workers (Next.js ``revalidatePath``)."""
    return get_app().revalidate_path(path)


def revalidate_tag(tag: str) -> int:
    """Invalidate all ``@pdu.static_page(..., tags=[...])`` entries matching ``tag``."""
    return get_app().revalidate_tag(tag)


def enable_draft_mode(redirect_to: str = "/") -> Response:
    """Enable signed Draft / CMS Preview Mode cookie and redirect cleanly."""
    headers = get_app().enable_draft_mode_headers()
    return HTMLResponse("", status_code=200, headers={**headers, "HX-Redirect": redirect_to, "Location": redirect_to})


def disable_draft_mode(redirect_to: str = "/") -> Response:
    """Clear Draft / CMS Preview Mode cookie."""
    headers = get_app().disable_draft_mode_headers()
    return HTMLResponse("", status_code=200, headers={**headers, "HX-Redirect": redirect_to, "Location": redirect_to})


def is_draft_mode() -> bool:
    """Return True when the current request is rendering in Draft / Preview Mode."""
    from .state import _current_draft_mode
    return bool(_current_draft_mode.get())


def not_found(func: Callable) -> Callable:
    """Decorator registering a custom styled 404 Not Found boundary page."""
    return get_app().not_found(func)


def error_page(func: Callable) -> Callable:
    """Decorator registering a custom styled 500 error boundary page."""
    return get_app().error_page(func)


def get_locale() -> str:
    """Return the resolved i18n locale for the active request."""
    from .state import _current_locale
    return str(_current_locale.get() or getattr(get_app().config, "default_locale", "en") or "en")


def t(
    key: str,
    *,
    default: Optional[str] = None,
    translations: Optional[Dict[str, Dict[str, str]]] = None,
    **fmt: Any,
) -> str:
    """Translate ``key`` for the current request locale with optional formatting kwargs."""
    loc = get_locale().lower()
    app_trans = (translations if translations is not None else getattr(get_app().config, "translations", None)) or {}
    loc_dict = app_trans.get(loc) or app_trans.get(loc.split("-")[0]) or {}
    text = loc_dict.get(key)
    if text is None:
        default_loc = str(getattr(get_app().config, "default_locale", "en") or "en").lower()
        text = (app_trans.get(default_loc) or {}).get(key)
    resolved = str(text if text is not None else (default if default is not None else key))
    if fmt:
        try:
            return resolved.format(**fmt)
        except Exception:
            return resolved
    return resolved


def og_image_url(title: str = "", subtitle: str = "", *, theme: str = "dark") -> str:
    """Build a dynamic ``/_pdu/og`` OpenGraph preview image URL (with ``root_path`` support)."""
    from urllib.parse import urlencode
    from .state import _current_root_path
    app = get_app()
    prefix = (_current_root_path.get() or getattr(app.config, "root_path", "") or "").rstrip("/")
    qs = urlencode({"title": title, "subtitle": subtitle, "theme": theme})
    return f"{prefix}{app.config.internal_prefix}/og?{qs}"


def font(
    family: str,
    *,
    src: Optional[str] = None,
    display: str = "swap",
) -> Dict[str, Any]:
    """Register a local self-hosted font (``next/font`` equivalent) on the active app."""
    app = get_app()
    spec = {"family": family, "src": src, "display": display}
    if not getattr(app.config, "fonts", None):
        app.config.fonts = []
    if all(f.get("family") != family for f in app.config.fonts if isinstance(f, dict)):
        app.config.fonts.append(spec)
    return spec


def request_cache(func: Callable) -> Callable:
    """
    Memoize a sync or async function for the duration of a single SSR request
    (React ``cache()`` / Next.js request memoization equivalent).
    Prevents duplicate DB/API calls across ``metadata=fn``, ``_layout.py``, and page handlers.
    """
    from .state import _request_cache

    def _make_key(args: tuple, kwargs: dict):
        try:
            return (func, args, tuple(sorted(kwargs.items())))
        except TypeError:
            return (func, repr((args, kwargs)))

    if inspect.iscoroutinefunction(func):
        @functools.wraps(func)
        async def async_wrapper(*args, **kwargs):
            store = _request_cache.get()
            if store is None:
                return await func(*args, **kwargs)
            key = _make_key(args, kwargs)
            if key not in store:
                store[key] = await func(*args, **kwargs)
            return store[key]
        return async_wrapper

    @functools.wraps(func)
    def sync_wrapper(*args, **kwargs):
        store = _request_cache.get()
        if store is None:
            return func(*args, **kwargs)
        key = _make_key(args, kwargs)
        if key not in store:
            store[key] = func(*args, **kwargs)
        return store[key]
    return sync_wrapper


def abort_not_found() -> None:
    """Abort the active page handler and render the 404 boundary (Next.js ``notFound()``)."""
    from .state import NotFoundSignal
    raise NotFoundSignal()


def redirect(url: str, status_code: int = 307) -> Response:
    """Return an HTTP redirect that works identically in SSR ``GET`` and HTMX partial requests."""
    from .request import current_request
    req = current_request()
    headers_map = getattr(req, "headers", {}) or {}
    is_htmx = str(headers_map.get("hx-request") or headers_map.get("HX-Request") or "").lower() == "true"
    if is_htmx:
        return HTMLResponse("", status_code=200, headers={"HX-Redirect": url, "Location": url})
    return RedirectResponse(url, status_code=status_code)


def cookies() -> Dict[str, str]:
    """Return the active HTTP request cookies dictionary (Next.js ``cookies()`` equivalent)."""
    from .request import current_request
    req = current_request()
    raw = getattr(req, "cookies", None)
    return dict(raw) if raw else {}


def headers() -> Dict[str, str]:
    """Return lower-cased request headers for the active request (Next.js ``headers()`` equivalent)."""
    from .request import current_request
    req = current_request()
    raw = getattr(req, "headers", None) or {}
    return {str(k).lower(): str(v) for k, v in raw.items()}


def pathname() -> str:
    """Return the URL pathname of the active request (Next.js ``usePathname()`` equivalent)."""
    return _current_request_path() or "/"


def route_middleware(matcher: Optional[Union[str, List[str], Tuple[str, ...]]] = None) -> Callable:
    """Register a Next.js-style route middleware with optional path glob matcher(s)."""
    return get_app().route_middleware(matcher=matcher)


from .db import Model  # noqa: E402, F401
from .ai import (  # noqa: E402, F401
    StreamChat,
    ai_token,
    ai_tool_call,
    ai_component,
    ai_citation,
)
from .islands import CanvasBoard, IslandComponent, island, register_inline_island  # noqa: E402, F401
from .auth import OAuthProvider, GitHubOAuth, GoogleOAuth, OIDCProvider  # noqa: E402, F401


def migrate(*models: Any) -> Dict[str, Any]:
    """Run idempotent additive migrations for ``pdu.Model`` classes on the active app database."""
    return get_app().migrate(*models)


def admin(
    *models: Any,
    prefix: str = "/admin",
    roles: Tuple[str, ...] = ("admin",),
    title: Optional[str] = None,
) -> Dict[str, Any]:
    """Mount auto-generated RBAC + CSRF-protected Admin CRUD routes on the active app."""
    return get_app().admin(*models, prefix=prefix, roles=roles, title=title)


def ai_stream(
    path: str = "/_pdu/ai/chat",
    *,
    public: bool = True,
    roles: Tuple[str, ...] = (),
) -> Callable:
    """Decorator registering an SSE streaming AI handler for ``StreamChat`` on the active app."""
    return get_app().ai_stream(path=path, public=public, roles=roles)


def stream_chat(
    *,
    endpoint: str = "/_pdu/ai/chat",
    messages: Optional[List[Dict[str, str]]] = None,
    title: str = "AI Assistant",
    placeholder: str = "Ask the agent anything...",
    suggestions: Optional[List[str]] = None,
    height: str = "520px",
    **kwargs: Any,
) -> StreamChat:
    """Mount an interactive SSE-streaming ``StreamChat`` UI component on the current page."""
    return _add_component(
        StreamChat(
            endpoint=endpoint,
            messages=messages,
            title=title,
            placeholder=placeholder,
            suggestions=suggestions,
            height=height,
            **kwargs,
        )
    )


def cron(
    schedule: Union[int, float, str],
    *,
    name: Optional[str] = None,
    run_on_startup: bool = False,
) -> Callable:
    """Decorator registering a periodic background cron task on the active app."""
    return get_app().cron(schedule, name=name, run_on_startup=run_on_startup)


def enable_oauth(
    *providers: Any,
    auth_manager: Optional[Any] = None,
    allow_registration: bool = False,
) -> Any:
    """Enable auth and register OAuth2/OIDC providers (GitHub/Google/OIDC) on the active app."""
    return get_app().enable_oauth(
        *providers,
        auth_manager=auth_manager,
        allow_registration=allow_registration,
    )


def issue_magic_link(
    identifier: str,
    *,
    base_url: Optional[str] = None,
    email: str = "",
    expires_minutes: int = 15,
    roles: Optional[List[str]] = None,
) -> str:
    """Generate a single-use passwordless login URL (``/_pdu/auth/magic?token=...``)."""
    return get_app().issue_magic_link(
        identifier,
        base_url=base_url,
        email=email,
        expires_minutes=expires_minutes,
        roles=roles,
    )


def canvas(
    width: int = 560,
    height: int = 280,
    *,
    stroke_color: str = "#6366f1",
    line_width: int = 3,
    background: str = "#ffffff",
    clear_button: bool = True,
    clear_label: str = "Clear Canvas",
    input_name: Optional[str] = None,
    id: Optional[str] = None,
    class_name: Optional[str] = None,
) -> IslandComponent:
    """Mount a built-in 60-120 FPS interactive HTML5 Canvas island (zero JS build required)."""
    return _add_component(
        CanvasBoard(
            width=width,
            height=height,
            stroke_color=stroke_color,
            line_width=line_width,
            background=background,
            clear_button=clear_button,
            clear_label=clear_label,
            input_name=input_name,
            island_id=id,
            island_class=class_name,
        )
    )


def offline_banner(
    message: str = "Offline mode — queued actions will sync automatically when reconnected",
    *,
    id: Optional[str] = None,
    class_name: str = "",
) -> RawHtml:
    """Render an automatic network-status banner synced with ``offline_queue=True``."""
    import html as _html
    id_attr = f' id="{_html.escape(id)}"' if id else ""
    extra_cls = f" {_html.escape(class_name)}" if class_name else ""
    banner_html = (
        f'<div{id_attr} data-pdu-offline-banner hidden '
        f'style="display:none" '
        f'class="pdu-offline-banner fixed bottom-4 right-4 z-[9990] items-center gap-2 rounded-lg '
        f'border border-amber-500/40 bg-amber-950/95 text-amber-100 px-3.5 py-2 text-xs shadow-lg{extra_cls}">'
        f'<span>{_html.escape(message)}</span>'
        f'<span class="px-1.5 py-0.5 rounded bg-amber-500/20 font-mono" data-pdu-offline-count>0</span>'
        f'</div>'
    )
    return _add_component(RawHtml(banner_html))


def sitemap(func: Callable) -> Callable:
    """Decorator registering a dynamic ``/sitemap.xml`` URL provider."""
    return get_app().sitemap(func)


def robots(func: Callable) -> Callable:
    """Decorator registering a dynamic ``/robots.txt`` provider."""
    return get_app().robots(func)


def run(
    host: str = "127.0.0.1",
    port: int = 8000,
    reload: bool = False,
    share: bool = False,
    backend: Optional[str] = None,
    inline: Optional[bool] = None,
    block: Optional[bool] = None,
    **kwargs
) -> App:
    """
    Launch the high-performance ASGI application server.
    Works seamlessly in terminal scripts, threads, and Jupyter / Google Colab notebooks
    without needing `nest_asyncio`.

    :param host: Host address to bind (default 127.0.0.1).
    :param port: Port number to bind (default 8000).
    :param reload: Enable auto-reloading during development.
    :param share: Launch zero-config public HTTPS tunnel (Cloudflare Quick Tunnel).
    :param backend: Engine backend ("fastapi" or "pyrustapi").
    :param inline: Display an inline preview iframe when running inside Jupyter / Colab.
    :param block: Override automatic non-blocking notebook behavior.
    """
    if backend:
        set_page_config(backend=backend)
    app = get_app()
    return app.run(host=host, port=port, reload=reload, share=share, inline=inline, block=block, **kwargs)


def stop() -> None:
    """Stop the running background PyDataUI server and public tunnel (e.g., in Jupyter / Colab)."""
    app = App.get_active_app()
    if app is not None and hasattr(app, "stop"):
        app.stop()
    if _default_app is not None and hasattr(_default_app, "stop"):
        _default_app.stop()


def run_tui(app: Optional[App] = None, **kwargs) -> None:
    """Launch the current Track 1 (or provided App) in Terminal UI mode."""
    from .tui import run_tui as _tui_runner
    _tui_runner(app=app or get_app(), **kwargs)


def reset() -> None:
    """Reset the global procedural DX state (useful for test isolation or script re-execution)."""
    global _default_app, _default_page_components, _sidebar_components, _container_stack, _callbacks, _active_form_stack
    _default_app = None
    _default_page_components.clear()
    _sidebar_components.clear()
    _container_stack.clear()
    _callbacks.clear()
    _active_form_stack.clear()
    _client_seed_state.clear()
    session_state._local_fallback.clear()
    try:
        from .state import _current_session, _current_snapshot, _current_root_path
        _current_session.set(None)
        _current_snapshot.set(None)
        _current_root_path.set('')
    except Exception:
        pass
    for name in list(dir(ActionState)):
        if name.startswith("act_") or name.startswith("frag_") or name.startswith("_chat_callback"):
            try:
                delattr(ActionState, name)
            except AttributeError:
                pass
    cache_data.clear()
    cache_resource.clear()
    try:
        from .auth.manager import AuthManager
        AuthManager.set_default(None)
    except Exception:
        pass
    _page_config.update({
        "title": "PyDataUI App",
        "layout": "centered",
        "theme": "zinc",
        "dark_mode": True,
        "backend": "fastapi",
        "offline": False,
        "offline_queue": False,
        "client_first": False,
        "tailwind_cdn": "auto",
        "loading_bar": True,
        "dom_morph": True,
    })


get_default_app = get_app
