from __future__ import annotations
import html as _html
import json as _json
from typing import Any, Dict, List, Optional, Tuple, Union
from ..types import Children, StyleDict, PropsDict, StateSnapshot, SIZES, VARIANTS
from ..state import StateVarRef, EventHandler
from ..event import EVENT_TRIGGERS, EventSpec
from ..utils import generate_id, escape_html, to_css_value, to_css_class

_ALPINE_BOOLEAN_ATTRS = {'x-cloak', 'x-ignore', 'x-transition'}


def _expand_alpine_prop(key: str, resolved: Any) -> List[Tuple[str, Any]]:
    """Map Pythonic Alpine props (x_data, x_show, x_on, x_bind) to HTML attribute pairs."""
    if key == 'x_on' and isinstance(resolved, dict):
        return [(f'@{ev.replace("_", ".")}', expr) for ev, expr in resolved.items() if expr is not None]
    if key == 'x_bind' and isinstance(resolved, dict):
        return [(f':{attr.replace("_", "-")}', expr) for attr, expr in resolved.items() if expr is not None]
    if key.startswith('x_on_'):
        return [(f'@{key[5:].replace("_", ".")}', resolved)]
    if key.startswith('x_bind_'):
        return [(f':{key[7:].replace("_", "-")}', resolved)]
    if key == 'x_data' and isinstance(resolved, (dict, list)):
        return [('x-data', _json.dumps(resolved, default=str))]
    return [(key.replace('_', '-'), resolved)]

class Component:
    """Base class for all PyDataUI components."""
    
    tag: str = 'div'
    _class_prefix: str = 'pdu'
    
    def __init__(
        self,
        *children: Children,
        id: Optional[str] = None,
        class_name: Optional[str] = None,
        style: Optional[Union[str, StyleDict]] = None,
        hidden: bool = False,
        **props: Any,
    ):
        passed_children = list(children)
        if 'children' in props:
            kw_children = props.pop('children')
            if isinstance(kw_children, (list, tuple)):
                passed_children.extend(kw_children)
            elif kw_children is not None:
                passed_children.append(kw_children)
        self.children = passed_children
        self._explicit_id = id is not None
        self.id = id or generate_id()
        self.class_name = class_name
        self.style = style
        self.hidden = hidden
        if 'tag' in props:
            self.tag = props.pop('tag')

        # First-class positioning props
        self.position = props.pop('position', None)
        self.top = props.pop('top', None)
        self.bottom = props.pop('bottom', None)
        self.left = props.pop('left', None)
        self.right = props.pop('right', None)
        self.inset = props.pop('inset', None)
        self.z_index = props.pop('z_index', props.pop('z-index', None))

        self.props = props
        self._event_props: Dict[str, Union[EventHandler, EventSpec]] = {}
        
        # Extract event props (on_click, on_change, etc.)
        for key in list(props.keys()):
            if key in EVENT_TRIGGERS:
                self._event_props[key] = props.pop(key)
    
    def render(self, state_snapshot: Optional[StateSnapshot] = None) -> str:
        """Render component to HTML string."""
        if self.hidden:
            return ''
        if state_snapshot is None:
            state_snapshot = {}
        
        attrs = self._build_attrs(state_snapshot)
        children_html = self._render_children(state_snapshot)
        
        if self._is_void_element():
            return f'<{self.tag} {attrs}/>' if attrs else f'<{self.tag}/>'
            
        attrs_str = f' {attrs}' if attrs else ''
        return f'<{self.tag}{attrs_str}>{children_html}</{self.tag}>'

    def __eq__(self, other: Any) -> bool:
        if isinstance(other, Component):
            return self.tag == other.tag and self.children == other.children
        return False
    
    def _build_attrs(self, state_snapshot: StateSnapshot) -> str:
        """Build HTML attributes string."""
        attrs = {}
        attrs['id'] = self.id
        
        # CSS classes
        classes = self._get_classes()
        if self.class_name:
            classes.append(self.class_name)
        if classes:
            attrs['class'] = ' '.join(classes)
        
        # Inline styles
        style_str = self._get_style_string()
        if style_str:
            attrs['style'] = style_str
        
        # Event & client action attributes
        from ..client_runtime import _ClientAction, _ClientExpr
        from ..state import _emit_partial_binds, next_partial_bind_id
        if _emit_partial_binds.get() and len(self.children) == 1 and isinstance(self.children[0], StateVarRef):
            ref = self.children[0]
            if not getattr(self, '_explicit_id', True):
                if not getattr(self, '_bound_dom_id', None):
                    self._bound_dom_id = next_partial_bind_id(ref.state_cls_name, ref.field_name)
                self.id = self._bound_dom_id
                attrs['id'] = self.id
            attrs['data-pdu-bind'] = f'{ref.state_cls_name}.{ref.field_name}'
        for event_name, handler in self._event_props.items():
            if isinstance(handler, _ClientAction):
                trigger = EVENT_TRIGGERS.get(event_name, 'click')
                attrs[f'x-on:{trigger}'] = handler.js
            else:
                htmx_attrs = self._get_event_htmx_attrs(event_name, handler)
                attrs.update(htmx_attrs)
        
        # Data attributes, Alpine directives, and other props
        for key, value in self.props.items():
            if key in ('bind', 'vals', 'hx_vals', 'hx-vals', 'optimistic'):
                continue
            if key == 'show' and isinstance(value, _ClientExpr):
                attrs['x-show'] = value.expr
                attrs.setdefault('x-cloak', '')
                continue
            resolved = self._resolve_value(value, state_snapshot)
            if resolved is None or resolved is False:
                continue
            if key.startswith('x_'):
                for attr_name, attr_val in _expand_alpine_prop(key, resolved):
                    attrs[attr_name] = '' if attr_val is True else attr_val
            elif key.startswith('data_'):
                attrs[f'data-{key[5:].replace("_", "-")}'] = '' if resolved is True else resolved
            elif key not in EVENT_TRIGGERS:
                html_key = key.replace('_', '-')
                attrs[html_key] = '' if resolved is True else resolved

        opt_val = self.props.get('optimistic')
        if opt_val is not None:
            opt_cfg = {'text': str(opt_val)} if isinstance(opt_val, str) else dict(opt_val)
            attrs['data-pdu-optimistic'] = _json.dumps(opt_cfg, default=str)
        
        BOOLEAN_HTML_ATTRS = {
            'disabled', 'required', 'readonly', 'checked', 'selected',
            'autofocus', 'multiple', 'hidden', 'open', 'novalidate',
            'defer', 'async', 'loop', 'autoplay', 'controls', 'muted',
        } | _ALPINE_BOOLEAN_ATTRS
        rendered_attrs = []
        for k, v in attrs.items():
            if v is None or v is False:
                continue
            if k in BOOLEAN_HTML_ATTRS and (v is True or v == '' or v == k):
                rendered_attrs.append(k)
            else:
                rendered_attrs.append(f'{k}="{escape_html(str(v))}"')
        return ' '.join(rendered_attrs)
    
    def _render_children(self, state_snapshot: StateSnapshot) -> str:
        """Render all children to HTML."""
        from ..client_runtime import _ClientExpr
        parts = []
        for child in self.children:
            if child is None:
                continue
            if isinstance(child, Component):
                parts.append(child.render(state_snapshot))
            elif isinstance(child, _ClientExpr):
                parts.append(f'<span x-text="{escape_html(child.expr)}"></span>')
            elif isinstance(child, StateVarRef):
                resolved = child.resolve(state_snapshot)
                parts.append(escape_html(str(resolved)))
            elif isinstance(child, (list, tuple)):
                for item in child:
                    if isinstance(item, Component):
                        parts.append(item.render(state_snapshot))
                    elif isinstance(item, _ClientExpr):
                        parts.append(f'<span x-text="{escape_html(item.expr)}"></span>')
                    elif isinstance(item, StateVarRef):
                        parts.append(escape_html(str(item.resolve(state_snapshot))))
                    elif item is not None:
                        parts.append(escape_html(str(item)))
            elif callable(child) and not isinstance(child, type):
                result = child(state_snapshot)
                parts.append(escape_html(str(result)))
            else:
                parts.append(escape_html(str(child)))
        return ''.join(parts)
    
    def _resolve_value(self, value: Any, state_snapshot: Optional[StateSnapshot] = None) -> Any:
        """Resolve a value that might be a StateVarRef or container of StateVarRefs."""
        snap = state_snapshot if state_snapshot is not None else {}
        if isinstance(value, StateVarRef):
            from ..state import _mark_structural_var
            _mark_structural_var(value.state_cls_name, value.field_name)
            return value.resolve(snap)
        if isinstance(value, dict):
            return {k: self._resolve_value(v, snap) for k, v in value.items()}
        if isinstance(value, list):
            return [self._resolve_value(v, snap) for v in value]
        if isinstance(value, tuple):
            return tuple(self._resolve_value(v, snap) for v in value)
        if callable(value) and not isinstance(value, (type, Component)):
            try:
                import inspect
                sig = inspect.signature(value)
                if len(sig.parameters) == 0:
                    return value()
            except Exception:
                pass
            try:
                return value(snap)
            except TypeError:
                return value()
        return value
    
    def _get_event_htmx_attrs(self, event_name: str, handler: Any) -> Dict[str, str]:
        """Convert event handler to HTMX attributes."""
        trigger = EVENT_TRIGGERS.get(event_name, 'click')
        attrs = {}
        if isinstance(handler, EventSpec):
            attrs = handler.get_htmx_attrs(trigger=trigger)
        elif isinstance(handler, EventHandler):
            attrs = handler.get_htmx_attrs(trigger=trigger)
        elif callable(handler):
            from ..state import StateMeta, EventHandler as EH
            qual = getattr(handler, '__qualname__', '')
            parts = qual.split('.')
            if len(parts) >= 2 and parts[-2] in StateMeta._registry:
                attrs = EH(parts[-2], parts[-1]).get_htmx_attrs(trigger=trigger)
            elif getattr(handler, '__name__', '') == '<lambda>':
                co_names = handler.__code__.co_names
                state_cls_name = None
                method_name = None
                for name in co_names:
                    if name in StateMeta._registry:
                        state_cls_name = name
                        break
                if state_cls_name:
                    cls = StateMeta._registry[state_cls_name]
                    for name in co_names:
                        if hasattr(cls, name) and name != state_cls_name:
                            method_name = name
                            break
                if state_cls_name and method_name:
                    args_dict = {}
                    if handler.__defaults__:
                        for param_name, default_val in zip(handler.__code__.co_varnames, handler.__defaults__):
                            args_dict[param_name] = default_val
                    attrs = EventSpec(EH(state_cls_name, method_name), args=args_dict).get_htmx_attrs(trigger=trigger)
                else:
                    from ..dx import register_callback
                    action_name = register_callback(handler)
                    attrs = EH('ActionState', action_name).get_htmx_attrs(trigger=trigger)
            else:
                from ..dx import register_callback
                action_name = register_callback(handler)
                attrs = EH('ActionState', action_name).get_htmx_attrs(trigger=trigger)
        include_val = self.props.get('hx-include') or self.props.get('include')
        if include_val and attrs:
            attrs['hx-include'] = include_val
        encoding_val = self.props.get('hx-encoding')
        if encoding_val and attrs:
            attrs['hx-encoding'] = encoding_val

        vals_val = self.props.get('hx-vals') or self.props.get('hx_vals') or self.props.get('vals')
        if vals_val and attrs:
            if isinstance(vals_val, dict):
                merged_vals = {}
                if 'hx-vals' in attrs and isinstance(attrs['hx-vals'], str):
                    try:
                        merged_vals.update(_json.loads(attrs['hx-vals']))
                    except Exception:
                        pass
                merged_vals.update(vals_val)
                attrs['hx-vals'] = _json.dumps(merged_vals, default=str)
            else:
                attrs['hx-vals'] = str(vals_val)

        target_val = self.props.get('hx-target') or self.props.get('target')
        if not target_val:
            try:
                from ..dx import _active_fragment_target
                target_val = _active_fragment_target.get()
            except Exception:
                pass
        if target_val and attrs:
            attrs['hx-target'] = target_val
            if 'hx-swap' not in attrs:
                attrs['hx-swap'] = 'innerHTML'
        return attrs
    
    def _get_classes(self) -> List[str]:
        """Get CSS classes for this component. Override in subclasses."""
        classes = [self._class_prefix]
        if self.position in ('relative', 'absolute', 'fixed', 'sticky'):
            classes.append(f'pdu-{self.position}')
        return classes

    @staticmethod
    def _format_pos_value(val: Any) -> str:
        if val is None:
            return ""
        s = str(val).strip()
        if s.isdigit() or (s.startswith("-") and s[1:].isdigit()):
            return f"{s}px"
        return s
    
    def _get_style_string(self) -> str:
        """Convert style prop and positioning props to CSS string."""
        parts = []
        if isinstance(self.style, str) and self.style.strip():
            parts.append(self.style.strip().rstrip(';'))
        elif isinstance(self.style, dict):
            parts.extend(f'{k}: {to_css_value(v)}' for k, v in self.style.items())

        if self.position:
            parts.append(f"position: {self.position}")
        if self.top is not None:
            parts.append(f"top: {self._format_pos_value(self.top)}")
        if self.bottom is not None:
            parts.append(f"bottom: {self._format_pos_value(self.bottom)}")
        if self.left is not None:
            parts.append(f"left: {self._format_pos_value(self.left)}")
        if self.right is not None:
            parts.append(f"right: {self._format_pos_value(self.right)}")
        if self.inset is not None:
            parts.append(f"inset: {self._format_pos_value(self.inset)}")
        if self.z_index is not None:
            parts.append(f"z-index: {self.z_index}")

        return ('; '.join(parts) + (';' if parts else '')).strip()
    
    def _is_void_element(self) -> bool:
        """Check if this is a void/self-closing HTML element."""
        return self.tag in ('br', 'hr', 'img', 'input', 'meta', 'link', 'area', 'base', 'col', 'embed', 'source', 'track', 'wbr')

    def __enter__(self) -> "Component":
        """Support Python context manager protocol (`with pdu.card():`, `with pdu.row():`, etc.)."""
        try:
            from ..dx import _get_container_stack
            _get_container_stack().append(self.children)
        except Exception:
            try:
                from ..dx import _container_stack
                _container_stack.append(self.children)
            except Exception:
                pass
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> bool:
        """Exit the container context and pop its children from the active context stack."""
        try:
            from ..dx import _get_container_stack
            stack = _get_container_stack()
            if stack and stack[-1] is self.children:
                stack.pop()
        except Exception:
            try:
                from ..dx import _container_stack
                if _container_stack and _container_stack[-1] is self.children:
                    _container_stack.pop()
            except Exception:
                pass
        return False

    def __getattr__(self, name: str) -> Any:
        """
        Dynamically forward UI method calls (e.g., `card.write(...)`, `col.metric(...)`)
        into procedural DX functions executed within this component's container context.
        """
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
    
    def __repr__(self) -> str:
        return f'{self.__class__.__name__}(id={self.id!r})'


class RawHtml(Component):
    """
    Renders raw, unescaped HTML markup directly.
    Useful for embedding custom HTML templates, SVG icons, or custom third-party widgets.
    """
    tag = ''

    def __init__(self, content: Any = '', **props):
        super().__init__(**props)
        self.raw_content = content

    def render(self, state_snapshot: Optional[StateSnapshot] = None) -> str:
        if self.hidden:
            return ''
        return str(self._resolve_value(self.raw_content, state_snapshot or {}))


# Friendly alias
Html = RawHtml


def find_component_by_id(root: Any, target_id: str) -> Optional[Component]:
    """Recursively search a component tree for a Component with the specified ID."""
    clean_id = target_id.lstrip('#')
    if isinstance(root, Component):
        if getattr(root, 'id', None) == clean_id:
            return root
        for child in getattr(root, 'children', []):
            found = find_component_by_id(child, clean_id)
            if found is not None:
                return found
    elif isinstance(root, (list, tuple)):
        for item in root:
            found = find_component_by_id(item, clean_id)
            if found is not None:
                return found
    return None
