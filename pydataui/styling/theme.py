from __future__ import annotations
from typing import Dict, Any

class Theme:
    """Theme configuration for PyDataUI."""
    def __init__(
        self,
        name: str,
        colors: Dict[str, str],
        fonts: Dict[str, str],
        spacing: Dict[str, str],
        radii: Dict[str, str],
        shadows: Dict[str, str],
        font_sizes: Dict[str, str],
        breakpoints: Dict[str, str]
    ):
        self.name = name
        self.colors = colors
        self.fonts = fonts
        self.spacing = spacing
        self.radii = radii
        self.shadows = shadows
        self.font_sizes = font_sizes
        self.breakpoints = breakpoints

    def to_css_variables(self) -> str:
        """Generate CSS custom properties from theme."""
        lines = []
        for key, value in self.colors.items():
            lines.append(f"  --pdu-color-{key}: {value};")
        for key, value in self.fonts.items():
            lines.append(f"  --pdu-font-{key}: {value};")
        for key, value in self.spacing.items():
            lines.append(f"  --pdu-spacing-{key}: {value};")
        for key, value in self.radii.items():
            lines.append(f"  --pdu-radius-{key}: {value};")
        for key, value in self.shadows.items():
            lines.append(f"  --pdu-shadow-{key}: {value};")
        for key, value in self.font_sizes.items():
            lines.append(f"  --pdu-font-size-{key}: {value};")
        
        # Breakpoints aren't typically CSS vars, but we can add them if needed
        # Alternatively, they are used in Python-level responsive styling
        for key, value in self.breakpoints.items():
            lines.append(f"  --pdu-breakpoint-{key}: {value};")
            
        return "\\n".join(lines)

    def to_css(self) -> str:
        """Generate complete CSS :root block."""
        return ":root {\\n" + self.to_css_variables() + "\\n}\\n"

default_theme = Theme(
    name='default',
    colors={
        'primary': '#3b82f6',
        'primary-hover': '#2563eb',
        'primary-light': '#eff6ff',
        'secondary': '#6b7280',
        'secondary-hover': '#4b5563',
        'success': '#22c55e',
        'success-hover': '#16a34a',
        'success-light': '#f0fdf4',
        'danger': '#ef4444',
        'danger-hover': '#dc2626',
        'danger-light': '#fef2f2',
        'warning': '#f59e0b',
        'warning-hover': '#d97706',
        'warning-light': '#fffbeb',
        'info': '#06b6d4',
        'info-hover': '#0891b2',
        'info-light': '#ecfeff',
        'bg': '#ffffff',
        'bg-secondary': '#f9fafb',
        'bg-tertiary': '#f3f4f6',
        'text': '#111827',
        'text-secondary': '#6b7280',
        'text-muted': '#9ca3af',
        'border': '#e5e7eb',
        'border-hover': '#d1d5db',
        'overlay': 'rgba(0,0,0,0.5)',
    },
    fonts={
        'body': "-apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif",
        'heading': "inherit",
        'mono': "'SF Mono', SFMono-Regular, 'Consolas', 'Liberation Mono', Menlo, Courier, monospace",
    },
    spacing={'xs': '0.25rem', 'sm': '0.5rem', 'md': '1rem', 'lg': '1.5rem', 'xl': '2rem', '2xl': '3rem', '3xl': '4rem'},
    radii={'none': '0', 'sm': '0.25rem', 'md': '0.375rem', 'lg': '0.5rem', 'xl': '0.75rem', '2xl': '1rem', 'full': '9999px'},
    shadows={
        'none': 'none',
        'sm': '0 1px 2px 0 rgba(0,0,0,0.05)',
        'md': '0 4px 6px -1px rgba(0,0,0,0.1), 0 2px 4px -2px rgba(0,0,0,0.1)',
        'lg': '0 10px 15px -3px rgba(0,0,0,0.1), 0 4px 6px -4px rgba(0,0,0,0.1)',
        'xl': '0 20px 25px -5px rgba(0,0,0,0.1), 0 8px 10px -6px rgba(0,0,0,0.1)',
    },
    font_sizes={'xs': '0.75rem', 'sm': '0.875rem', 'md': '1rem', 'lg': '1.125rem', 'xl': '1.25rem', '2xl': '1.5rem', '3xl': '1.875rem'},
    breakpoints={'sm': '640px', 'md': '768px', 'lg': '1024px', 'xl': '1280px', '2xl': '1536px'},
)

dark_theme = Theme(
    name='dark',
    colors={
        'primary': '#3b82f6',      # Keeps same primary identity usually, or adapt to '#60a5fa'
        'primary-hover': '#2563eb',
        'primary-light': '#1e3a8a',
        'secondary': '#9ca3af',
        'secondary-hover': '#d1d5db',
        'success': '#22c55e',
        'success-hover': '#16a34a',
        'success-light': '#14532d',
        'danger': '#ef4444',
        'danger-hover': '#dc2626',
        'danger-light': '#7f1d1d',
        'warning': '#f59e0b',
        'warning-hover': '#d97706',
        'warning-light': '#78350f',
        'info': '#06b6d4',
        'info-hover': '#0891b2',
        'info-light': '#164e63',
        'bg': '#111827',
        'bg-secondary': '#1f2937',
        'bg-tertiary': '#374151',
        'text': '#f9fafb',
        'text-secondary': '#d1d5db',
        'text-muted': '#9ca3af',
        'border': '#374151',
        'border-hover': '#4b5563',
        'overlay': 'rgba(0,0,0,0.7)',
    },
    fonts=default_theme.fonts,
    spacing=default_theme.spacing,
    radii=default_theme.radii,
    shadows={
        'none': 'none',
        'sm': '0 1px 2px 0 rgba(0,0,0,0.5)',
        'md': '0 4px 6px -1px rgba(0,0,0,0.5), 0 2px 4px -2px rgba(0,0,0,0.5)',
        'lg': '0 10px 15px -3px rgba(0,0,0,0.5), 0 4px 6px -4px rgba(0,0,0,0.5)',
        'xl': '0 20px 25px -5px rgba(0,0,0,0.5), 0 8px 10px -6px rgba(0,0,0,0.5)',
    },
    font_sizes=default_theme.font_sizes,
    breakpoints=default_theme.breakpoints,
)


def hex_to_hsl_str(hex_code: str) -> str:
    """Convert hex color (#D97757 or #fff) to Tailwind/Shadcn HSL string 'H S% L%'."""
    hex_clean = str(hex_code).strip().lstrip("#")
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


_EDITORIAL_SERIF = "'Iowan Old Style', Georgia, 'Palatino Linotype', 'Book Antiqua', Cambria, serif"
_CLASSIC_SERIF = "'Palatino Linotype', 'Book Antiqua', Georgia, Cambria, 'Times New Roman', serif"
_HUMANIST_SANS = "ui-sans-serif, -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif"
_SWISS_SANS = "-apple-system, BlinkMacSystemFont, 'Helvetica Neue', Arial, sans-serif"


# Curated Editorial, Classical Retro, and Modern Studio Themes (10 signature themes)
# Each preset ships matched light + dark modes, semantic surfaces, radius, and typography.
CURATED_THEMES: Dict[str, Dict[str, Any]] = {
    "claude": {
        "label": "Claude Editorial (Warm Classical)",
        "category": "editorial",
        "description": "Warm parchment paper (#FAF9F5), iconic terracotta coral (#D97757), warm charcoal ink, and classical serif headings inspired by Claude web.",
        "default_mode": "light",
        "radius": "0.75rem",
        "heading_tracking": "-0.02em",
        "font_heading": _EDITORIAL_SERIF,
        "font_body": _HUMANIST_SANS,
        "primary": "#D97757",
        "primary_hover": "#C46344",
        "primary_fg": "#FFFFFF",
        "accent": "#C96A4B",
        "light_bg": "#FAF9F5",
        "light_card": "#FFFFFF",
        "light_sidebar": "#F2EFE7",
        "light_secondary": "#ECE8DF",
        "light_border": "#E5E0D5",
        "light_text": "#1A1915",
        "light_muted": "#6E6A60",
        "light_input": "#FFFFFF",
        "dark_bg": "#1F1E1B",
        "dark_card": "#282723",
        "dark_sidebar": "#191815",
        "dark_secondary": "#31302B",
        "dark_border": "#3B3934",
        "dark_text": "#F4F1EA",
        "dark_muted": "#A8A298",
        "dark_input": "#282723",
    },
    "claude_retro": {
        "label": "Claude Retro Study",
        "category": "retro",
        "description": "Antique vellum paper, sienna terracotta, library sage accent, and classical serif typography for timeless web journals and tools.",
        "default_mode": "light",
        "radius": "0.625rem",
        "heading_tracking": "-0.018em",
        "font_heading": _CLASSIC_SERIF,
        "font_body": _HUMANIST_SANS,
        "primary": "#C85A32",
        "primary_hover": "#AE4823",
        "primary_fg": "#FFFFFF",
        "accent": "#4E6E58",
        "light_bg": "#F5EFE4",
        "light_card": "#FBF8F1",
        "light_sidebar": "#ECE3D3",
        "light_secondary": "#E6DCCB",
        "light_border": "#DDD1BE",
        "light_text": "#231B15",
        "light_muted": "#6B5D52",
        "light_input": "#FBF8F1",
        "dark_bg": "#1D1714",
        "dark_card": "#27201B",
        "dark_sidebar": "#17120F",
        "dark_secondary": "#332A24",
        "dark_border": "#40352E",
        "dark_text": "#F3ECE1",
        "dark_muted": "#B2A394",
        "dark_input": "#27201B",
    },
    "paperback": {
        "label": "Paperback Literary",
        "category": "retro",
        "description": "Warm ivory bookstock, oxblood crimson primary, and antique brass highlights built for long-form reading and scholarly interfaces.",
        "default_mode": "light",
        "radius": "0.5rem",
        "heading_tracking": "-0.02em",
        "font_heading": _CLASSIC_SERIF,
        "font_body": _HUMANIST_SANS,
        "primary": "#8E2937",
        "primary_hover": "#751F2B",
        "primary_fg": "#FFFFFF",
        "accent": "#B07D3C",
        "light_bg": "#FAF7F0",
        "light_card": "#FFFFFF",
        "light_sidebar": "#F1EDE2",
        "light_secondary": "#EAE4D5",
        "light_border": "#E2DACB",
        "light_text": "#1F1B18",
        "light_muted": "#695F57",
        "light_input": "#FFFFFF",
        "dark_bg": "#1A1516",
        "dark_card": "#241D1F",
        "dark_sidebar": "#151011",
        "dark_secondary": "#302729",
        "dark_border": "#3D3134",
        "dark_text": "#F6F1EB",
        "dark_muted": "#AFA3A5",
        "dark_input": "#241D1F",
    },
    "matcha": {
        "label": "Kyoto Matcha",
        "category": "modern",
        "description": "Calming washi rice paper canvas with ceremonial matcha green, bamboo sage, and soft classical serif headers.",
        "default_mode": "light",
        "radius": "0.75rem",
        "heading_tracking": "-0.015em",
        "font_heading": _EDITORIAL_SERIF,
        "font_body": _HUMANIST_SANS,
        "primary": "#3D6E4C",
        "primary_hover": "#2E583B",
        "primary_fg": "#FFFFFF",
        "accent": "#859D6A",
        "light_bg": "#F6F8F3",
        "light_card": "#FFFFFF",
        "light_sidebar": "#ECF0E6",
        "light_secondary": "#E3E9DA",
        "light_border": "#D8E0CE",
        "light_text": "#1C271E",
        "light_muted": "#5D6E60",
        "light_input": "#FFFFFF",
        "dark_bg": "#121914",
        "dark_card": "#1A241D",
        "dark_sidebar": "#0F1510",
        "dark_secondary": "#233027",
        "dark_border": "#2C3C31",
        "dark_text": "#EFF4EC",
        "dark_muted": "#9BAE9E",
        "dark_input": "#1A241D",
    },
    "espresso": {
        "label": "Espresso & Brass",
        "category": "retro",
        "description": "Warm oat cream, roasted mahogany copper, and golden crema highlights crafted for cozy developer studios and notebooks.",
        "default_mode": "light",
        "radius": "0.625rem",
        "heading_tracking": "-0.018em",
        "font_heading": _EDITORIAL_SERIF,
        "font_body": _HUMANIST_SANS,
        "primary": "#A3582B",
        "primary_hover": "#88461F",
        "primary_fg": "#FFFFFF",
        "accent": "#C88D48",
        "light_bg": "#F8F4EE",
        "light_card": "#FFFDF9",
        "light_sidebar": "#EFE8DE",
        "light_secondary": "#E7DED1",
        "light_border": "#E2D6C8",
        "light_text": "#211712",
        "light_muted": "#6D5B50",
        "light_input": "#FFFDF9",
        "dark_bg": "#16110E",
        "dark_card": "#211915",
        "dark_sidebar": "#120D0B",
        "dark_secondary": "#2D221D",
        "dark_border": "#3B2D26",
        "dark_text": "#F5EEE6",
        "dark_muted": "#B29F91",
        "dark_input": "#211915",
    },
    "nordic": {
        "label": "Nordic Fjord",
        "category": "modern",
        "description": "Airy Scandinavian gallery mist, deep fjord cobalt, and frosted teal balance with clean modernist geometry.",
        "default_mode": "light",
        "radius": "0.625rem",
        "heading_tracking": "-0.022em",
        "font_heading": _HUMANIST_SANS,
        "font_body": _HUMANIST_SANS,
        "primary": "#2B5B84",
        "primary_hover": "#21486A",
        "primary_fg": "#FFFFFF",
        "accent": "#4E878C",
        "light_bg": "#F4F7FA",
        "light_card": "#FFFFFF",
        "light_sidebar": "#EAF0F5",
        "light_secondary": "#E2E9F0",
        "light_border": "#D6E0EB",
        "light_text": "#18222D",
        "light_muted": "#5B6B7C",
        "light_input": "#FFFFFF",
        "dark_bg": "#11161D",
        "dark_card": "#18202A",
        "dark_sidebar": "#0D1218",
        "dark_secondary": "#222C3A",
        "dark_border": "#293545",
        "dark_text": "#F1F5F9",
        "dark_muted": "#96A7B8",
        "dark_input": "#18202A",
    },
    "lavender": {
        "label": "Lavender Atelier",
        "category": "modern",
        "description": "Crisp alabaster canvas accented by refined soft iris and periwinkle slate for modern AI workspaces and SaaS apps.",
        "default_mode": "light",
        "radius": "0.75rem",
        "heading_tracking": "-0.02em",
        "font_heading": _HUMANIST_SANS,
        "font_body": _HUMANIST_SANS,
        "primary": "#6A57CE",
        "primary_hover": "#5744B8",
        "primary_fg": "#FFFFFF",
        "accent": "#8C7AE6",
        "light_bg": "#F9F8FD",
        "light_card": "#FFFFFF",
        "light_sidebar": "#F0EEF9",
        "light_secondary": "#E7E4F5",
        "light_border": "#DFDAEE",
        "light_text": "#1C192B",
        "light_muted": "#655F80",
        "light_input": "#FFFFFF",
        "dark_bg": "#13111C",
        "dark_card": "#1B1828",
        "dark_sidebar": "#0F0D17",
        "dark_secondary": "#252136",
        "dark_border": "#2E2942",
        "dark_text": "#F4F2FA",
        "dark_muted": "#A29CBF",
        "dark_input": "#1B1828",
    },
    "bauhaus": {
        "label": "Bauhaus Swiss Poster",
        "category": "modern",
        "description": "Gallery chalk backdrop paired with signal vermilion, architectural cobalt accent, and crisp structural geometry.",
        "default_mode": "light",
        "radius": "0.375rem",
        "heading_tracking": "-0.025em",
        "font_heading": _SWISS_SANS,
        "font_body": _SWISS_SANS,
        "primary": "#D64531",
        "primary_hover": "#BA3523",
        "primary_fg": "#FFFFFF",
        "accent": "#25539C",
        "light_bg": "#F7F6F1",
        "light_card": "#FFFFFF",
        "light_sidebar": "#EEEDE6",
        "light_secondary": "#E5E3DA",
        "light_border": "#D8D6CC",
        "light_text": "#141413",
        "light_muted": "#5F5E58",
        "light_input": "#FFFFFF",
        "dark_bg": "#141413",
        "dark_card": "#1E1E1C",
        "dark_sidebar": "#10100F",
        "dark_secondary": "#292926",
        "dark_border": "#343430",
        "dark_text": "#F7F6F1",
        "dark_muted": "#A3A29B",
        "dark_input": "#1E1E1C",
    },
    "sunset_retro": {
        "label": "70s Sunset Retro",
        "category": "retro",
        "description": "Warm apricot paper, analog persimmon primary, and mustard gold accent with welcoming mid-century editorial curves.",
        "default_mode": "light",
        "radius": "0.875rem",
        "heading_tracking": "-0.016em",
        "font_heading": _EDITORIAL_SERIF,
        "font_body": _HUMANIST_SANS,
        "primary": "#D65D3B",
        "primary_hover": "#BC4929",
        "primary_fg": "#FFFFFF",
        "accent": "#C48A2C",
        "light_bg": "#FDF6EE",
        "light_card": "#FFFDF9",
        "light_sidebar": "#F6EBDD",
        "light_secondary": "#EEDEC9",
        "light_border": "#E7D4BF",
        "light_text": "#271913",
        "light_muted": "#755B4E",
        "light_input": "#FFFDF9",
        "dark_bg": "#19120E",
        "dark_card": "#241A15",
        "dark_sidebar": "#140E0B",
        "dark_secondary": "#31231C",
        "dark_border": "#402E24",
        "dark_text": "#FDF4EA",
        "dark_muted": "#BA9F8D",
        "dark_input": "#241A15",
    },
    "midnight_ink": {
        "label": "Midnight Ink & Copper",
        "category": "modern",
        "description": "Low-glare nocturne obsidian surface with luminous copper-amber primary and teal slate highlights (defaults to dark mode).",
        "default_mode": "dark",
        "radius": "0.625rem",
        "heading_tracking": "-0.02em",
        "font_heading": _HUMANIST_SANS,
        "font_body": _HUMANIST_SANS,
        "primary": "#D97E38",
        "primary_hover": "#BD6826",
        "primary_fg": "#FFFFFF",
        "accent": "#3D7A80",
        "light_bg": "#F5F6F8",
        "light_card": "#FFFFFF",
        "light_sidebar": "#EAECEF",
        "light_secondary": "#E1E4E8",
        "light_border": "#D5DAE2",
        "light_text": "#12151C",
        "light_muted": "#5A6270",
        "light_input": "#FFFFFF",
        "dark_bg": "#111318",
        "dark_card": "#181C23",
        "dark_sidebar": "#0D0F13",
        "dark_secondary": "#212630",
        "dark_border": "#292F3B",
        "dark_text": "#F2F4F8",
        "dark_muted": "#96A0B0",
        "dark_input": "#181C23",
    },
}


def preset_to_shadcn_palette(preset: Dict[str, Any]) -> Dict[str, Dict[str, str]]:
    """Build complete light/dark Shadcn + PyDataUI CSS custom property maps from a theme preset."""
    p = preset["primary"]
    ph = preset.get("primary_hover", p)
    p_fg = preset.get("primary_fg", "#FFFFFF")
    a = preset.get("accent", p)
    radius = preset.get("radius", "0.5rem")
    font_h = preset.get("font_heading", _HUMANIST_SANS)
    font_b = preset.get("font_body", _HUMANIST_SANS)
    heading_track = preset.get("heading_tracking", "-0.015em")

    hsl_p = hex_to_hsl_str(p)
    hsl_p_fg = hex_to_hsl_str(p_fg)
    hsl_a = hex_to_hsl_str(a)

    l_bg = preset.get("light_bg", "#fafafa")
    l_card = preset.get("light_card", "#ffffff")
    l_sb = preset.get("light_sidebar", l_bg)
    l_sec = preset.get("light_secondary", l_sb)
    l_bdr = preset.get("light_border", "#e4e4e7")
    l_txt = preset.get("light_text", "#09090b")
    l_mut = preset.get("light_muted", "#71717a")
    l_inp = preset.get("light_input", l_card)

    d_bg = preset.get("dark_bg", "#09090b")
    d_card = preset.get("dark_card", "#18181b")
    d_sb = preset.get("dark_sidebar", "#121215")
    d_sec = preset.get("dark_secondary", d_sb)
    d_bdr = preset.get("dark_border", "#27272a")
    d_txt = preset.get("dark_text", "#f4f4f5")
    d_mut = preset.get("dark_muted", "#a1a1aa")
    d_inp = preset.get("dark_input", d_card)

    shared_fonts = {
        "--radius": radius,
        "--pdu-font-body": font_b,
        "--pdu-font-sans": font_b,
        "--pdu-font-heading": font_h,
        "--pdu-heading-tracking": heading_track,
        "--pdu-radius-md": f"calc({radius} - 2px)",
        "--pdu-radius-lg": radius,
    }

    light = {
        "--background": hex_to_hsl_str(l_bg),
        "--foreground": hex_to_hsl_str(l_txt),
        "--card": hex_to_hsl_str(l_card),
        "--card-foreground": hex_to_hsl_str(l_txt),
        "--popover": hex_to_hsl_str(l_card),
        "--popover-foreground": hex_to_hsl_str(l_txt),
        "--primary": hsl_p,
        "--primary-foreground": hsl_p_fg,
        "--secondary": hex_to_hsl_str(l_sec),
        "--secondary-foreground": hex_to_hsl_str(l_txt),
        "--muted": hex_to_hsl_str(l_sec),
        "--muted-foreground": hex_to_hsl_str(l_mut),
        "--accent": hex_to_hsl_str(l_sec),
        "--accent-foreground": hex_to_hsl_str(l_txt),
        "--destructive": "0 74% 50%",
        "--destructive-foreground": "0 0% 98%",
        "--border": hex_to_hsl_str(l_bdr),
        "--input": hex_to_hsl_str(l_bdr),
        "--ring": hsl_p,
        "--pdu-color-primary": p,
        "--pdu-color-primary-hover": ph,
        "--pdu-color-primary-light": l_sec,
        "--pdu-color-accent": a,
        "--pdu-color-bg": l_bg,
        "--pdu-color-bg-secondary": l_sec,
        "--pdu-color-bg-tertiary": l_bdr,
        "--pdu-color-card": l_card,
        "--pdu-color-sidebar": l_sb,
        "--pdu-color-border": l_bdr,
        "--pdu-color-text": l_txt,
        "--pdu-color-text-secondary": l_mut,
        "--pdu-color-text-muted": l_mut,
        "--pdu-color-input": l_inp,
        **shared_fonts,
    }

    dark = {
        "--background": hex_to_hsl_str(d_bg),
        "--foreground": hex_to_hsl_str(d_txt),
        "--card": hex_to_hsl_str(d_card),
        "--card-foreground": hex_to_hsl_str(d_txt),
        "--popover": hex_to_hsl_str(d_card),
        "--popover-foreground": hex_to_hsl_str(d_txt),
        "--primary": hsl_p,
        "--primary-foreground": hsl_p_fg,
        "--secondary": hex_to_hsl_str(d_sec),
        "--secondary-foreground": hex_to_hsl_str(d_txt),
        "--muted": hex_to_hsl_str(d_sec),
        "--muted-foreground": hex_to_hsl_str(d_mut),
        "--accent": hsl_to_dark_accent(d_sec),
        "--accent-foreground": hex_to_hsl_str(d_txt),
        "--destructive": "0 62.8% 36%",
        "--destructive-foreground": "0 0% 98%",
        "--border": hex_to_hsl_str(d_bdr),
        "--input": hex_to_hsl_str(d_bdr),
        "--ring": hsl_p,
        "--pdu-color-primary": p,
        "--pdu-color-primary-hover": ph,
        "--pdu-color-primary-light": d_sec,
        "--pdu-color-accent": a,
        "--pdu-color-bg": d_bg,
        "--pdu-color-bg-secondary": d_sec,
        "--pdu-color-bg-tertiary": d_bdr,
        "--pdu-color-card": d_card,
        "--pdu-color-sidebar": d_sb,
        "--pdu-color-border": d_bdr,
        "--pdu-color-text": d_txt,
        "--pdu-color-text-secondary": d_mut,
        "--pdu-color-text-muted": d_mut,
        "--pdu-color-input": d_inp,
        **shared_fonts,
    }

    # Preserve non-accented accent-hsl alias via --pdu-accent-hsl for decorative accents
    light["--pdu-accent-hsl"] = hsl_a
    dark["--pdu-accent-hsl"] = hsl_a
    return {"light": light, "dark": dark}


def hsl_to_dark_accent(d_sec: str) -> str:
    return hex_to_hsl_str(d_sec)


def list_themes() -> Dict[str, Dict[str, Any]]:
    """Return metadata for all curated Claude/Editorial/Retro/Modern theme presets."""
    return {k: dict(v) for k, v in CURATED_THEMES.items()}
