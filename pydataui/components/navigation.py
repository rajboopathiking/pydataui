from __future__ import annotations
from typing import Any, Dict, List, Optional, Union
from .base import Component
from ..utils import escape_html

class Navbar(Component):
    tag = 'nav'
    def __init__(self, *children, brand=None, title=None, logo=None, brand_href='/', links=None, search=False, user=None, sticky=True, variant='dark', **props):
        if brand is None and title is not None:
            brand = title
        super().__init__(*children, **props)
        self.brand = brand
        self.logo = logo
        self.brand_href = brand_href
        self.links = links or []
        self.search = search
        self.user = user
        self.sticky = sticky
        self.variant = variant
        
    def _get_classes(self) -> List[str]:
        classes = super()._get_classes() + ['pdu-navbar', f'pdu-navbar-{self.variant}', 'w-full', 'px-6', 'py-3', 'flex', 'items-center', 'justify-between', 'border-b', 'border-border/60', 'bg-background/95', 'backdrop-blur']
        if self.sticky: classes.append('sticky top-0 z-40')
        return classes
        
    def render(self, state_snapshot: dict) -> str:
        attrs = self._build_attrs(state_snapshot)
        children = self._render_children(state_snapshot)
        
        # Brand (Logo + Title)
        brand_parts = []
        if self.logo:
            brand_parts.append(f"<span class='text-xl mr-2'>{escape_html(str(self.logo))}</span>")
        if self.brand:
            b = self.brand.render(state_snapshot) if isinstance(self.brand, Component) else escape_html(str(self.brand))
            brand_parts.append(f"<span class='font-bold text-lg tracking-tight text-foreground'>{b}</span>")
        
        brand_html = ""
        if brand_parts:
            brand_html = f"<a href='{escape_html(self.brand_href)}' class='flex items-center no-underline hover:opacity-90 transition-opacity'>{''.join(brand_parts)}</a>"

        # Links
        links_html = ""
        if self.links:
            link_tags = []
            for lnk in self.links:
                lbl = escape_html(str(lnk.get('label', lnk.get('title', ''))))
                hrf = escape_html(str(lnk.get('href', '#')))
                act = "text-primary font-semibold" if lnk.get('active') else "text-muted-foreground hover:text-foreground"
                link_tags.append(f"<a href='{hrf}' class='text-sm {act} transition-colors'>{lbl}</a>")
            links_html = f"<div class='hidden md:flex items-center gap-6 ml-8'>{''.join(link_tags)}</div>"

        # Search Bar
        search_html = ""
        if self.search:
            ph = self.search if isinstance(self.search, str) else "Search anything..."
            search_html = f"<div class='relative max-w-xs w-full ml-4'><input type='search' placeholder='{escape_html(ph)}' class='w-full text-xs px-3 py-1.5 rounded-lg border border-border/80 bg-muted/40 focus:bg-background focus:outline-none focus:ring-1 focus:ring-primary text-foreground'/></div>"

        # User Menu / Avatar
        user_html = ""
        if self.user:
            uname = escape_html(str(self.user.get('name', self.user.get('username', 'User'))))
            uavatar = self.user.get('avatar')
            urole = self.user.get('role', self.user.get('roles', [''])[0] if isinstance(self.user.get('roles'), list) and self.user.get('roles') else '')
            role_badge = f"<span class='text-[10px] uppercase font-bold tracking-wider px-1.5 py-0.5 rounded bg-primary/10 text-primary'>{escape_html(urole)}</span>" if urole else ""
            
            if uavatar:
                av_html = f"<img src='{escape_html(uavatar)}' class='w-7 h-7 rounded-full object-cover border border-border/80'/>"
            else:
                initial = uname[0].upper() if uname else "U"
                av_html = f"<div class='w-7 h-7 rounded-full bg-primary/20 text-primary font-bold text-xs flex items-center justify-center'>{initial}</div>"
            user_html = f"<div class='flex items-center gap-2.5 ml-4 pl-4 border-l border-border/60'>{av_html}<span class='text-xs font-medium text-foreground'>{uname}</span>{role_badge}</div>"
            
        return f"<{self.tag} {attrs}><div class='flex items-center'>{brand_html}{links_html}</div><div class='flex items-center gap-3'>{search_html}{children}{user_html}</div></{self.tag}>"

class NavLink(Component):
    tag = 'a'
    def __init__(self, text='', href='#', active=False, disabled=False, **props):
        super().__init__(**props)
        self.text = text
        self.props['href'] = href
        self.active = active
        self.disabled = disabled
        
    def _get_classes(self) -> List[str]:
        classes = super()._get_classes() + ['pdu-navlink']
        if self.active: classes.append('pdu-navlink-active')
        if self.disabled: classes.append('pdu-navlink-disabled')
        return classes
        
    def render(self, state_snapshot: dict) -> str:
        attrs = self._build_attrs(state_snapshot)
        txt = escape_html(str(self._resolve_value(self.text, state_snapshot)))
        return f"<{self.tag} {attrs}>{txt}</{self.tag}>"

class Sidebar(Component):
    tag = 'aside'
    def __init__(self, *children, links=None, width='250px', collapsible=False, collapsed=False, position='left', **props):
        child_list = list(children)
        if links:
            for l in links:
                if isinstance(l, dict):
                    child_list.append(NavLink(text=l.get('label', ''), href=l.get('href', '#')))
                elif isinstance(l, Component):
                    child_list.append(l)
        super().__init__(*child_list, **props)
        self.links = links
        self.width = width
        self.collapsible = collapsible
        self.collapsed = collapsed
        self.position = position
        
    def _get_classes(self) -> List[str]:
        classes = super()._get_classes() + ['pdu-sidebar', f'pdu-sidebar-{self.position}']
        if self.collapsed: classes.append('pdu-sidebar-collapsed')
        return classes
        
    def _get_style_string(self) -> str:
        s = super()._get_style_string()
        if not self.collapsed:
            s += f" width: {self.width};"
        return s.strip()

class Breadcrumb(Component):
    tag = 'nav'
    def __init__(self, items=None, separator='/', **props):
        super().__init__(**props)
        self.items = items or []
        self.separator = separator
        self.props['aria-label'] = 'Breadcrumb'
        
    def _get_classes(self) -> List[str]:
        return super()._get_classes() + ['pdu-breadcrumb', 'my-2']
        
    def render(self, state_snapshot: dict) -> str:
        attrs = self._build_attrs(state_snapshot)
        raw_items = self._resolve_value(self.items, state_snapshot) or []
        
        ol_html = []
        for i, item in enumerate(raw_items):
            if isinstance(item, str):
                lbl = escape_html(item)
                href = None
            elif isinstance(item, dict):
                lbl = escape_html(str(item.get('label', item.get('title', ''))))
                href = item.get('href')
            elif isinstance(item, (list, tuple)) and len(item) >= 2:
                lbl = escape_html(str(item[0]))
                href = str(item[1])
            else:
                lbl = escape_html(str(item))
                href = None
                
            is_last = (i == len(raw_items) - 1)
            sep_html = f"<span class='pdu-breadcrumb-separator mx-2 text-muted-foreground/60 select-none'>{escape_html(self.separator)}</span>" if not is_last else ""
            if not is_last and href:
                ol_html.append(f"<li class='pdu-breadcrumb-item inline-flex items-center text-xs font-medium text-muted-foreground hover:text-foreground transition-colors'><a href='{escape_html(href)}'>{lbl}</a>{sep_html}</li>")
            elif not is_last:
                ol_html.append(f"<li class='pdu-breadcrumb-item inline-flex items-center text-xs font-medium text-muted-foreground'>{lbl}{sep_html}</li>")
            else:
                ol_html.append(f"<li class='pdu-breadcrumb-item pdu-breadcrumb-active inline-flex items-center text-xs font-semibold text-foreground' aria-current='page'>{lbl}</li>")
                
        return f"<{self.tag} {attrs}><ol class='flex items-center flex-wrap gap-0.5'>{''.join(ol_html)}</ol></{self.tag}>"

class Tabs(Component):
    tag = 'div'
    def __init__(self, *children, active_tab=0, variant='line', expand=False, hide_tab_buttons=False, on_change=None, **props):
        super().__init__(*children, **props)
        self.active_tab = active_tab
        self.variant = variant
        self.expand = expand
        self.hide_tab_buttons = hide_tab_buttons
        if on_change:
            self._event_props['on_change'] = on_change
            
    def _get_classes(self) -> List[str]:
        classes = super()._get_classes() + ['pdu-tabs', f'pdu-tabs-{self.variant}']
        if self.expand:
            classes.append('pdu-tabs-expand')
        if self.hide_tab_buttons:
            classes.append('pdu-tabs-headless')
        return classes
        
    def render(self, state_snapshot: dict) -> str:
        from ..client_runtime import _ClientExpr, _js_literal
        attrs = self._build_attrs(state_snapshot)
        
        nav_html = []
        content_html = []
        
        is_client_expr = isinstance(self.active_tab, _ClientExpr)
        active_idx = None if is_client_expr else self._resolve_value(self.active_tab, state_snapshot)
        
        for i, child in enumerate(self.children):
            if isinstance(child, Tab):
                panel_id = f"{self.id}-panel-{i}"
                if is_client_expr:
                    tab_val = child.props.get('value', i)
                    val_lit = _js_literal(tab_val)
                    expr = self.active_tab.expr
                    nav_html.append(
                        f"<button type='button' class='pdu-tab-btn' "
                        f"x-on:click=\"{escape_html(expr)} = {escape_html(val_lit)}\" "
                        f":class=\"({escape_html(expr)} == {escape_html(val_lit)}) ? 'pdu-tab-active' : ''\" "
                        f":aria-selected=\"String({escape_html(expr)} == {escape_html(val_lit)})\">"
                        f"{escape_html(str(child.label))}</button>"
                    )
                    content_html.append(
                        f"<div id='{panel_id}' class='pdu-tab-panel' x-show=\"{escape_html(expr)} == {escape_html(val_lit)}\" x-cloak>"
                        f"{child._render_children(state_snapshot)}</div>"
                    )
                else:
                    is_active = i == active_idx
                    active_cls = "pdu-tab-active" if is_active else ""
                    expand_cls = "flex-1 text-center" if self.expand else ""
                    nav_html.append(
                        f"<button type='button' data-pdu-tab='{panel_id}' aria-selected='{'true' if is_active else 'false'}' "
                        f"class='pdu-tab-btn {active_cls} {expand_cls}'>{escape_html(str(child.label))}</button>"
                    )
                    content_cls = "pdu-tab-content-active" if is_active else "pdu-tab-content-hidden hidden"
                    content_html.append(
                        f"<div id='{panel_id}' data-pdu-panel aria-hidden='{'false' if is_active else 'true'}' "
                        f"class='pdu-tab-panel {content_cls}'>{child._render_children(state_snapshot)}</div>"
                    )
                
        nav_style = " style='display: none;'" if self.hide_tab_buttons else ""
        tabs_attr = "" if is_client_expr else f" data-pdu-tabs='{self.id}'"
        return f"<{self.tag}{tabs_attr} {attrs}><div class='pdu-tabs-nav'{nav_style}>{''.join(nav_html)}</div><div class='pdu-tabs-body'>{''.join(content_html)}</div></{self.tag}>"

class Tab(Component):
    tag = 'div'
    def __init__(self, label='', *children, disabled=False, **props):
        super().__init__(*children, **props)
        self.label = label
        self.disabled = disabled
        
    def _get_classes(self) -> List[str]:
        return super()._get_classes() + ['pdu-tab']

class Pagination(Component):
    tag = 'nav'
    def __init__(self, total_pages=1, current_page=1, on_page_change=None, show_edges=True, siblings=1, **props):
        super().__init__(**props)
        self.total_pages = total_pages
        self.current_page = current_page
        self.show_edges = show_edges
        self.siblings = siblings
        if on_page_change:
            self._event_props['on_page_change'] = on_page_change
            
    def _get_classes(self) -> List[str]:
        return super()._get_classes() + ['pdu-pagination']
        
    def render(self, state_snapshot: dict) -> str:
        attrs = self._build_attrs(state_snapshot)
        tp = int(self._resolve_value(self.total_pages, state_snapshot) or 1)
        cp = int(self._resolve_value(self.current_page, state_snapshot) or 1)
        
        items = []
        if self.show_edges:
            items.append(f"<button class='pdu-page-btn' {'disabled' if cp == 1 else ''}>&laquo;</button>")
            
        items.append(f"<button class='pdu-page-btn' {'disabled' if cp == 1 else ''}>&lsaquo;</button>")
        
        start = max(1, cp - self.siblings)
        end = min(tp, cp + self.siblings)
        
        for p in range(start, end + 1):
            active = "pdu-page-active" if p == cp else ""
            items.append(f"<button class='pdu-page-btn {active}'>{p}</button>")
            
        items.append(f"<button class='pdu-page-btn' {'disabled' if cp == tp else ''}>&rsaquo;</button>")
        
        if self.show_edges:
            items.append(f"<button class='pdu-page-btn' {'disabled' if cp == tp else ''}>&raquo;</button>")
            
        return f"<{self.tag} {attrs}>{''.join(items)}</{self.tag}>"

class Menu(Component):
    tag = 'ul'
    def __init__(self, items=None, **props):
        super().__init__(**props)
        self.items = items or []
        
    def _get_classes(self) -> List[str]:
        return super()._get_classes() + ['pdu-menu']
        
    def render(self, state_snapshot: dict) -> str:
        attrs = self._build_attrs(state_snapshot)
        items = self._resolve_value(self.items, state_snapshot)
        
        li_html = []
        for item in items:
            lbl = escape_html(str(item.get('label', '')))
            href = item.get('href', '#')
            icon = item.get('icon', '')
            
            icon_html = f"<span class='pdu-menu-icon'>{icon}</span>" if icon else ""
            li_html.append(f"<li class='pdu-menu-item'><a href='{escape_html(href)}'>{icon_html}<span class='pdu-menu-label'>{lbl}</span></a></li>")
            
        return f"<{self.tag} {attrs}>{''.join(li_html)}</{self.tag}>"


class Footer(Component):
    """
    Modern responsive application footer bar.
    Displays branding, copyright, status indicator, and legal/navigation links.
    """
    tag = 'footer'

    def __init__(
        self,
        *children,
        copyright: Optional[str] = None,
        links: Optional[List[Dict[str, str]]] = None,
        brand: Optional[str] = None,
        logo: Optional[str] = None,
        **props
    ):
        super().__init__(*children, **props)
        self.copyright = copyright
        self.links = links or []
        self.brand = brand
        self.logo = logo

    def _get_classes(self) -> List[str]:
        return super()._get_classes() + [
            'pdu-footer', 'w-full', 'px-6', 'py-6', 'border-t', 'border-border/60',
            'bg-card/40', 'backdrop-blur', 'flex', 'flex-col', 'md:flex-row',
            'items-center', 'justify-between', 'gap-4', 'text-xs', 'text-muted-foreground', 'mt-auto'
        ]

    def render(self, state_snapshot: Optional[dict] = None) -> str:
        attrs = self._build_attrs(state_snapshot or {})
        children_html = self._render_children(state_snapshot or {})

        left_parts = []
        if self.logo:
            left_parts.append(f"<span class='text-base mr-1.5'>{escape_html(str(self.logo))}</span>")
        if self.brand:
            left_parts.append(f"<span class='font-bold text-sm tracking-tight text-foreground mr-3'>{escape_html(str(self.brand))}</span>")
        if self.copyright:
            left_parts.append(f"<span>{escape_html(str(self.copyright))}</span>")
        left_html = f"<div class='flex items-center flex-wrap gap-1'>{''.join(left_parts)}</div>"

        links_html = ""
        if self.links:
            tags = []
            for lnk in self.links:
                lbl = escape_html(str(lnk.get('label', lnk.get('title', ''))))
                hrf = escape_html(str(lnk.get('href', '#')))
                tags.append(f"<a href='{hrf}' class='hover:text-foreground transition-colors'>{lbl}</a>")
            links_html = f"<div class='flex items-center gap-6'>{''.join(tags)}</div>"

        return f"<{self.tag} {attrs}>{left_html}{children_html}{links_html}</{self.tag}>"


class AccordionItem(Component):
    """Collapsible item inside an Accordion group (zero-round-trip client toggle)."""

    tag = "div"

    def __init__(
        self,
        *children,
        title: str = "",
        open: bool = False,
        expanded: Optional[bool] = None,
        content: Any = None,
        **props,
    ):
        init_children = list(children)
        if content is not None and not init_children:
            init_children.append(content)
        # Support AccordionItem("Title", Text("Body")) positional signature cleanly
        if not title and init_children and isinstance(init_children[0], str) and len(init_children) > 1:
            title = init_children.pop(0)
        super().__init__(*init_children, **props)
        self.title = str(title)
        self.is_open = bool(expanded if expanded is not None else open)
        self.props["data-pdu-acc-item"] = "true"

    def _get_classes(self) -> List[str]:
        return super()._get_classes() + ["pdu-acc-item"]

    def render(self, state_snapshot: Optional[dict] = None) -> str:
        snap = state_snapshot or {}
        attrs = self._build_attrs(snap)
        body_html = self._render_children(snap)
        title_str = escape_html(str(self._resolve_value(self.title, snap)))
        expanded_str = "true" if self.is_open else "false"
        hidden_cls = "" if self.is_open else " hidden"
        trigger_html = (
            f"<button type='button' data-pdu-acc-trigger='true' aria-expanded='{expanded_str}' "
            "class='pdu-acc-trigger w-full flex items-center justify-between gap-3 py-3.5 px-4 text-left text-sm font-medium text-foreground hover:bg-muted/40 transition-colors cursor-pointer'>"
            f"<span>{title_str}</span>"
            "<svg xmlns='http://www.w3.org/2000/svg' width='15' height='15' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='2' stroke-linecap='round' stroke-linejoin='round' class='opacity-60 shrink-0 transition-transform duration-150'><path d='m6 9 6 6 6-6'/></svg>"
            "</button>"
        )
        panel_html = (
            f"<div data-pdu-acc-panel='true' class='pdu-acc-panel px-4 pb-4 pt-1 text-sm text-muted-foreground{hidden_cls}'>"
            f"{body_html}</div>"
        )
        return f"<{self.tag} {attrs}>{trigger_html}{panel_html}</{self.tag}>"


class Accordion(Component):
    """Zero-round-trip client Accordion container supporting single or multiple expanded items."""

    tag = "div"

    def __init__(
        self,
        *children,
        items: Optional[List[Any]] = None,
        multiple: bool = False,
        **props,
    ):
        built: List[Component] = list(children)
        if items:
            for it in items:
                if isinstance(it, AccordionItem):
                    built.append(it)
                elif isinstance(it, dict):
                    built.append(
                        AccordionItem(
                            it.get("content", ""),
                            title=it.get("title", ""),
                            open=bool(it.get("open", it.get("expanded", False))),
                        )
                    )
                elif isinstance(it, (list, tuple)) and len(it) >= 2:
                    built.append(AccordionItem(it[1], title=str(it[0])))
        super().__init__(*built, **props)
        self.multiple = bool(multiple)
        self.props["data-pdu-accordion"] = "true"
        self.props["data-pdu-accordion-multiple"] = "true" if self.multiple else "false"

    def _get_classes(self) -> List[str]:
        return super()._get_classes() + [
            "pdu-accordion",
            "rounded-xl",
            "border",
            "border-border",
            "bg-card",
            "overflow-hidden",
            "divide-y",
            "divide-border",
        ]


_DEFAULT_PICKER_PRESETS = [
    "claude", "claude_retro", "gitdiagram", "vercel", "linear", "stripe",
    "raycast", "cursor", "notion", "figma", "openai", "perplexity", "arc",
    "mintlify", "monokai", "cyber_neo",
]


class ThemePicker(Component):
    """
    0ms client-side live theme & dark-mode switcher built from PyDataUI CURATED_THEMES.
    Persists user choice in localStorage ('pdu-palette' & 'pdu-theme') with zero page reload.
    """
    tag = "div"

    def __init__(
        self,
        presets: Optional[Union[List[str], str]] = None,
        show_mode_toggle: bool = True,
        title: Optional[str] = "Theme",
        **props,
    ):
        super().__init__(**props)
        self.presets = presets
        self.show_mode_toggle = bool(show_mode_toggle)
        self.title = title

    def _get_classes(self) -> List[str]:
        return super()._get_classes() + ["pdu-theme-picker"]

    def render(self, state_snapshot: Optional[Dict[str, Any]] = None) -> str:
        import json as _json
        from ..styling.theme import CURATED_THEMES, get_theme_picker_payload

        if state_snapshot is None:
            state_snapshot = {}

        if self.presets == "all":
            preset_names = list(CURATED_THEMES.keys())
        elif isinstance(self.presets, (list, tuple)):
            preset_names = [str(p).strip().lower() for p in self.presets if str(p).strip().lower() in CURATED_THEMES]
        else:
            preset_names = [p for p in _DEFAULT_PICKER_PRESETS if p in CURATED_THEMES]

        payload = get_theme_picker_payload(preset_names)
        themes_meta = payload.get("themes", {})

        attrs = self._build_attrs(state_snapshot)
        title_html = f"<span class='text-xs font-semibold text-muted-foreground mr-1'>{escape_html(str(self.title))}</span>" if self.title else ""

        buttons = []
        for slug, info in themes_meta.items():
            short_label = escape_html(slug.replace("_", " ").title())
            full_label = escape_html(info.get("label", short_label), )
            swatch = escape_html(info.get("swatch", "#D97757"))
            buttons.append(
                f"<button type='button' class='pdu-swatch-btn' data-pdu-theme-swatch='{escape_html(slug)}' "
                f"title='{full_label}' aria-label='Switch theme to {full_label}'>"
                f"<span class='pdu-swatch-dot' style='background-color:{swatch};'></span>"
                f"<span>{short_label}</span>"
                f"</button>"
            )

        mode_btn = ""
        if self.show_mode_toggle:
            sun_svg = (
                "<svg width='14' height='14' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='2' "
                "stroke-linecap='round' stroke-linejoin='round' class='hidden dark:inline'>"
                "<circle cx='12' cy='12' r='4'/><path d='M12 2v2'/><path d='M12 20v2'/>"
                "<path d='m4.93 4.93 1.41 1.41'/><path d='m17.66 17.66 1.41 1.41'/>"
                "<path d='M2 12h2'/><path d='M20 12h2'/>"
                "<path d='m6.34 17.66-1.41 1.41'/><path d='m19.07 4.93-1.41 1.41'/></svg>"
            )
            moon_svg = (
                "<svg width='14' height='14' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='2' "
                "stroke-linecap='round' stroke-linejoin='round' class='dark:hidden'>"
                "<path d='M12 3a6 6 0 0 0 9 9 9 9 0 1 1-9-9Z'/></svg>"
            )
            mode_btn = (
                f"<button type='button' data-pdu-theme-toggle aria-label='Toggle dark mode' "
                f"class='ml-auto inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium "
                f"border border-border hover:bg-muted transition-colors cursor-pointer'>"
                f"{moon_svg}{sun_svg}<span>Mode</span></button>"
            )

        safe_json = _json.dumps(payload, separators=(",", ":")).replace("</", "<\\/")
        data_script = f"<script type='application/json' id='pdu-theme-picker-data'>{safe_json}</script>"
        return f"<{self.tag} {attrs} data-pdu-theme-picker='true'>{title_html}{''.join(buttons)}{mode_btn}{data_script}</{self.tag}>"
