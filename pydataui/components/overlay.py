from __future__ import annotations
from typing import Any, List, Optional
from .base import Component
from ..utils import escape_html

def _resolve_overlay_mode(comp: Component, is_open: Any, on_close: Any, close_on_overlay: bool, state_snapshot: dict):
    """Resolve client/server open state and close trigger attributes shared by Modal and Drawer."""
    from ..client_runtime import _ClientAction, _ClientExpr

    is_client_expr = isinstance(is_open, _ClientExpr)
    is_declarative_client = getattr(comp, 'client', False) or (getattr(comp, 'trigger', None) is not None and not is_client_expr)
    if not is_client_expr and not is_declarative_client:
        if not comp._resolve_value(is_open, state_snapshot):
            return None

    close_attrs = ""
    overlay_close_attrs = ""
    if is_client_expr:
        close_js = f"{is_open.expr} = false"
        if isinstance(on_close, _ClientAction):
            close_js = f"{close_js}; {on_close.js}"
        close_attrs = f'x-on:click="{escape_html(close_js)}"'
    elif is_declarative_client:
        close_attrs = f'data-pdu-modal-close="{comp.id}"'
    elif on_close:
        if isinstance(on_close, _ClientAction):
            close_attrs = f'x-on:click="{escape_html(on_close.js)}"'
        else:
            htmx_close = comp._get_event_htmx_attrs('on_click', on_close)
            close_attrs = " ".join(f'{k}="{v}"' for k, v in htmx_close.items())

    if close_on_overlay:
        overlay_close_attrs = close_attrs

    return is_client_expr, is_declarative_client, close_attrs, overlay_close_attrs


def _wrap_overlay_trigger(comp: Component, panel_html: str, state_snapshot: dict) -> str:
    """Attach optional declarative opener trigger next to Modal/Drawer panel."""
    trig_comp = getattr(comp, 'trigger', None)
    if trig_comp is None:
        return panel_html
    if isinstance(trig_comp, Component):
        trig_comp.props.setdefault('data_pdu_modal', comp.id)
        trig_html = trig_comp.render(state_snapshot)
    else:
        trig_html = f'<button type="button" data-pdu-modal="{comp.id}" class="pdu-btn pdu-btn-primary pdu-btn-md">{escape_html(str(trig_comp))}</button>'
    return f'{trig_html}\n{panel_html}'


class Modal(Component):
    """
    Accessible Modal Dialog Component.
    
    Renders a fixed backdrop and centered dialog card.
    The backdrop captures clicks outside to close (if close_on_overlay=True),
    while the dialog card and its inputs are strictly on top (higher z-index)
    and fully interactive.
    """
    tag = 'div'
    
    SIZE_CLASSES = {
        'sm': 'max-w-sm',
        'md': 'max-w-lg',
        'lg': 'max-w-2xl',
        'xl': 'max-w-4xl',
        'full': 'max-w-full m-4',
    }

    SIZE_MAX_WIDTHS = {
        'sm': '400px',
        'md': '600px',
        'lg': '800px',
        'xl': '1000px',
        'full': '95vw',
    }

    def __init__(
        self,
        *children,
        title: Optional[Any] = None,
        is_open: Any = False,
        on_close: Optional[Any] = None,
        size: str = 'md',
        close_on_overlay: bool = True,
        trigger: Optional[Any] = None,
        client: bool = False,
        **props
    ):
        super().__init__(*children, **props)
        self.title = title
        self.is_open = is_open
        self.size = size
        self.close_on_overlay = close_on_overlay
        # Store on_close separately so it does NOT attach to the outer wrapper
        self.on_close = on_close
        self.trigger = trigger
        self.client = client

    def render(self, state_snapshot: Optional[dict] = None) -> str:
        snap = state_snapshot or {}
        mode = _resolve_overlay_mode(self, self.is_open, self.on_close, self.close_on_overlay, snap)
        if mode is None:
            return ""
        is_client_expr, is_declarative_client, close_attrs_str, overlay_close_str = mode
        children_html = self._render_children(snap)

        header_html = ""
        if self.title:
            t = escape_html(str(self._resolve_value(self.title, snap)))
            header_html = (
                f'<div class="pdu-modal-header flex items-center justify-between p-4 border-b border-border bg-card">'
                f'<h3 class="text-lg font-semibold leading-none tracking-tight">{t}</h3>'
                f'<button type="button" class="pdu-modal-close text-muted-foreground hover:text-foreground text-xl font-bold p-1 rounded transition-colors" {close_attrs_str}>&times;</button>'
                f'</div>'
            )

        max_width = self.SIZE_MAX_WIDTHS.get(self.size, '600px')
        tailwind_size = self.SIZE_CLASSES.get(self.size, 'max-w-lg')

        wrapper_extra_cls = ""
        wrapper_extra_attrs = ""
        wrapper_style = "position:fixed;inset:0;z-index:1000;display:flex;align-items:center;justify-content:center;padding:1rem;"
        if is_client_expr:
            wrapper_extra_attrs = f' x-show="{escape_html(self.is_open.expr)}" x-cloak'
        elif is_declarative_client:
            wrapper_extra_cls = " hidden"
            wrapper_extra_attrs = ' data-pdu-modal-panel="true" aria-hidden="true"'
            wrapper_style = "position:fixed;inset:0;z-index:1000;align-items:center;justify-content:center;padding:1rem;display:none;"

        modal_html = f'''<div id="{self.id}" class="pdu-modal-wrapper fixed inset-0 z-50 flex items-center justify-center p-4 overflow-y-auto{wrapper_extra_cls}"{wrapper_extra_attrs} style="{wrapper_style}">
  <!-- Dark transparent backdrop overlay -->
  <div class="pdu-modal-overlay fixed inset-0 transition-opacity" style="position:fixed;inset:0;background-color:rgba(0,0,0,0.5);z-index:1;" {overlay_close_str}></div>

  <!-- Dialog content card: positioned strictly above the backdrop overlay (z-index: 10) -->
  <div class="pdu-modal pdu-modal-content pdu-modal-{self.size} relative z-10 w-full {tailwind_size} rounded-xl border bg-card text-card-foreground shadow-2xl overflow-hidden flex flex-col" style="position:relative;z-index:10;width:100%;max-width:{max_width};max-height:90vh;background-color:var(--pdu-color-card,hsl(var(--card,#ffffff)));border-radius:var(--radius,0.75rem);box-shadow:var(--pdu-shadow-card,var(--pdu-shadow-xl,0 20px 25px -5px rgba(0,0,0,0.2)));border:var(--pdu-border-w,1px) solid var(--pdu-color-border,hsl(var(--border,#e5e7eb)));">
    {header_html}
    <div class="pdu-modal-body p-6 overflow-y-auto flex-1">
      {children_html}
    </div>
  </div>
</div>'''
        return _wrap_overlay_trigger(self, modal_html, snap)


class Drawer(Component):
    """
    Accessible Slide-over Drawer Component.
    """
    tag = 'div'

    def __init__(
        self,
        *children,
        title: Optional[Any] = None,
        is_open: Any = False,
        on_close: Optional[Any] = None,
        position: str = 'right',
        size: str = 'md',
        close_on_overlay: bool = True,
        trigger: Optional[Any] = None,
        client: bool = False,
        **props
    ):
        super().__init__(*children, **props)
        self.title = title
        self.is_open = is_open
        self.position = position
        self.size = size
        self.close_on_overlay = close_on_overlay
        self.on_close = on_close
        self.trigger = trigger
        self.client = client

    def render(self, state_snapshot: Optional[dict] = None) -> str:
        snap = state_snapshot or {}
        mode = _resolve_overlay_mode(self, self.is_open, self.on_close, self.close_on_overlay, snap)
        if mode is None:
            return ""
        is_client_expr, is_declarative_client, close_attrs_str, overlay_close_str = mode
        children_html = self._render_children(snap)

        header_html = ""
        if self.title:
            t = escape_html(str(self._resolve_value(self.title, snap)))
            header_html = (
                f'<div class="pdu-drawer-header flex items-center justify-between p-4 border-b border-border bg-card">'
                f'<h3 class="text-lg font-semibold">{t}</h3>'
                f'<button type="button" class="pdu-drawer-close text-muted-foreground hover:text-foreground text-xl font-bold p-1 rounded" {close_attrs_str}>&times;</button>'
                f'</div>'
            )

        pos_style = "right:0;" if self.position == 'right' else "left:0;"
        wrapper_extra_cls = ""
        wrapper_extra_attrs = ""
        wrapper_style = "position:fixed;inset:0;z-index:1000;"
        if is_client_expr:
            wrapper_extra_attrs = f' x-show="{escape_html(self.is_open.expr)}" x-cloak'
        elif is_declarative_client:
            wrapper_extra_cls = " hidden"
            wrapper_extra_attrs = ' data-pdu-modal-panel="true" aria-hidden="true"'
            wrapper_style = "position:fixed;inset:0;z-index:1000;display:none;"

        drawer_html = f'''<div id="{self.id}" class="pdu-drawer-wrapper fixed inset-0 z-50{wrapper_extra_cls}"{wrapper_extra_attrs} style="{wrapper_style}">
  <!-- Backdrop -->
  <div class="pdu-drawer-overlay fixed inset-0" style="position:fixed;inset:0;background-color:rgba(0,0,0,0.5);z-index:1;" {overlay_close_str}></div>

  <!-- Drawer Panel: on top of backdrop -->
  <div class="pdu-drawer pdu-drawer-{self.position} fixed top-0 bottom-0 z-10 w-80 max-w-full bg-card text-card-foreground shadow-2xl flex flex-col" style="position:fixed;top:0;bottom:0;{pos_style}z-index:10;width:340px;background-color:var(--pdu-color-card,hsl(var(--card,#ffffff)));box-shadow:var(--pdu-shadow-card,var(--pdu-shadow-xl));border:var(--pdu-border-w,1px) solid var(--pdu-color-border,hsl(var(--border,#e5e7eb)));">
    {header_html}
    <div class="pdu-drawer-body p-6 overflow-y-auto flex-1">
      {children_html}
    </div>
  </div>
</div>'''
        return _wrap_overlay_trigger(self, drawer_html, snap)


class Popover(Component):
    tag = 'div'
    def __init__(self, *children, trigger=None, content=None, position='bottom', **props):
        super().__init__(*children, **props)
        self.trigger = trigger
        self.content = content
        self.position = position
        
    def _get_classes(self) -> List[str]:
        return super()._get_classes() + ['pdu-popover-wrapper', 'relative', 'inline-block']
        
    def render(self, state_snapshot: Optional[dict] = None) -> str:
        snap = state_snapshot or {}
        attrs = self._build_attrs(snap)
        
        if self.trigger:
            trigger_html = self.trigger.render(snap) if isinstance(self.trigger, Component) else escape_html(str(self.trigger))
        else:
            trigger_html = "<button type='button' class='px-3 py-1.5 text-xs font-medium rounded-lg border border-border bg-background hover:bg-muted text-foreground transition-colors'>Options</button>"

        if self.content:
            content_html = self.content.render(snap) if isinstance(self.content, Component) else escape_html(str(self.content))
        else:
            content_html = self._render_children(snap)
            
        pos_classes = {
            'bottom': 'top-full left-0 mt-2',
            'top': 'bottom-full left-0 mb-2',
            'left': 'right-full top-0 mr-2',
            'right': 'left-full top-0 ml-2',
            'bottom-end': 'top-full right-0 mt-2'
        }.get(self.position, 'top-full left-0 mt-2')
        
        return (
            f"<{self.tag} {attrs}>"
            f"<div class='pdu-popover-trigger cursor-pointer' onclick='var panel = this.nextElementSibling; panel.classList.toggle(\"hidden\"); event.stopPropagation();'>{trigger_html}</div>"
            f"<div class='pdu-popover-content hidden absolute z-50 min-w-[200px] p-4 bg-popover text-popover-foreground border border-border/80 rounded-xl shadow-xl backdrop-blur {pos_classes}'>"
            f"{content_html}"
            f"</div>"
            f"</{self.tag}>"
        )


class Dropdown(Component):
    tag = 'div'
    def __init__(self, *children, trigger=None, items=None, position='bottom-start', **props):
        super().__init__(*children, **props)
        self.trigger = trigger
        self.items = items or []
        self.position = position
        
    def _get_classes(self) -> List[str]:
        return super()._get_classes() + ['pdu-dropdown-wrapper']
        
    def render(self, state_snapshot: Optional[dict] = None) -> str:
        snap = state_snapshot or {}
        attrs = self._build_attrs(snap)
        trigger_html = self.trigger.render(snap) if isinstance(self.trigger, Component) else escape_html(str(self.trigger))
        items = self._resolve_value(self.items, snap)
        li_html = []
        for item in items:
            lbl = escape_html(str(item.get('label', '')))
            href = escape_html(str(item.get('href', '#')))
            li_html.append(f"<a href='{href}' class='pdu-dropdown-item'>{lbl}</a>")
            
        menu_html = f"<div class='pdu-dropdown-menu pdu-dropdown-{self.position}'>{''.join(li_html)}</div>"
        return f"<{self.tag} {attrs}><div class='pdu-dropdown-trigger'>{trigger_html}</div>{menu_html}</{self.tag}>"
