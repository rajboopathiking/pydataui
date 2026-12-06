"""Shared client-side reactive expressions, Track 2 ``ClientState``, and Pydantic client rule extraction."""
from __future__ import annotations

import json as _json
from typing import Any, Callable, Dict, Iterable, List, Optional, Set, Tuple, Type, Union


def _js_literal(val: Any) -> str:
    return _json.dumps(val, default=str)


class _ClientAction:
    """Client-only JS mutation expression rendered directly to Alpine ``x-on:*`` (zero round-trips)."""

    def __init__(self, js: str):
        self.js = js

    def __str__(self) -> str:
        return self.js

    def __repr__(self) -> str:
        return f"ClientAction({self.js!r})"

    def then(self, other: "_ClientAction") -> "_ClientAction":
        rhs = other.js if isinstance(other, _ClientAction) else str(other)
        return _ClientAction(f"{self.js}; {rhs}")


class _ClientExpr:
    """Typed Alpine JS expression builder generated from Python operators."""

    def __init__(
        self,
        expr: str,
        *,
        store_key: Optional[str] = None,
        field_name: Optional[str] = None,
        default: Any = None,
    ):
        self.expr = expr
        self._store_key = store_key
        self._field_name = field_name
        self._default = default

    def __str__(self) -> str:
        return self.expr

    def __repr__(self) -> str:
        return f"ClientExpr({self.expr!r})"

    def _bin(self, op: str, other: Any) -> "_ClientExpr":
        rhs = other.expr if isinstance(other, _ClientExpr) else _js_literal(other)
        return _ClientExpr(f"({self.expr} {op} {rhs})")

    def __eq__(self, other: Any) -> "_ClientExpr":  # type: ignore[override]
        return self._bin("===", other)

    def __ne__(self, other: Any) -> "_ClientExpr":  # type: ignore[override]
        return self._bin("!==", other)

    def __gt__(self, other: Any) -> "_ClientExpr":
        return self._bin(">", other)

    def __ge__(self, other: Any) -> "_ClientExpr":
        return self._bin(">=", other)

    def __lt__(self, other: Any) -> "_ClientExpr":
        return self._bin("<", other)

    def __le__(self, other: Any) -> "_ClientExpr":
        return self._bin("<=", other)

    def __and__(self, other: Any) -> "_ClientExpr":
        return self._bin("&&", other)

    def __or__(self, other: Any) -> "_ClientExpr":
        return self._bin("||", other)

    def __invert__(self) -> "_ClientExpr":
        return _ClientExpr(f"!({self.expr})")

    def _num_bin(self, op: str, other: Any, reverse: bool = False) -> "_ClientExpr":
        lhs = f"Number({self.expr} || 0)"
        rhs = f"Number({other.expr} || 0)" if isinstance(other, _ClientExpr) else _js_literal(other)
        if reverse:
            lhs, rhs = rhs, lhs
        return _ClientExpr(f"({lhs} {op} {rhs})")

    def __add__(self, other: Any) -> "_ClientExpr":
        if isinstance(other, str):
            return _ClientExpr(f"(String({self.expr} ?? '') + {_js_literal(other)})")
        return self._num_bin("+", other)

    def __radd__(self, other: Any) -> "_ClientExpr":
        if isinstance(other, str):
            return _ClientExpr(f"({_js_literal(other)} + String({self.expr} ?? ''))")
        return self._num_bin("+", other, reverse=True)

    def __sub__(self, other: Any) -> "_ClientExpr":
        return self._num_bin("-", other)

    def __rsub__(self, other: Any) -> "_ClientExpr":
        return self._num_bin("-", other, reverse=True)

    def __mul__(self, other: Any) -> "_ClientExpr":
        return self._num_bin("*", other)

    def __rmul__(self, other: Any) -> "_ClientExpr":
        return self._num_bin("*", other, reverse=True)

    def __truediv__(self, other: Any) -> "_ClientExpr":
        rhs = f"Number({other.expr} || 0)" if isinstance(other, _ClientExpr) else _js_literal(other)
        return _ClientExpr(f"(({rhs}) ? (Number({self.expr} || 0) / ({rhs})) : 0)")

    def __rtruediv__(self, other: Any) -> "_ClientExpr":
        lhs = _js_literal(other)
        return _ClientExpr(f"(Number({self.expr} || 0) ? (({lhs}) / Number({self.expr} || 0)) : 0)")

    def __getitem__(self, key: Any) -> "_ClientExpr":
        rhs = key.expr if isinstance(key, _ClientExpr) else _js_literal(key)
        return _ClientExpr(f"(({self.expr}) || {{}})[{rhs}]")

    def trim(self) -> "_ClientExpr":
        return _ClientExpr(f"String({self.expr} ?? '').trim()")

    def format(self, prefix: str = "", decimals: Optional[int] = None, suffix: str = "") -> "_ClientExpr":
        num_expr = f"Number({self.expr} || 0)"
        body = f"{num_expr}.toFixed({int(decimals)})" if decimals is not None else f"String({num_expr})"
        parts = []
        if prefix:
            parts.append(_js_literal(prefix))
        parts.append(body)
        if suffix:
            parts.append(_js_literal(suffix))
        return _ClientExpr(f"({' + '.join(parts)})")

    def when(self, true_val: Any, false_val: Any = "") -> "_ClientExpr":
        t_rhs = true_val.expr if isinstance(true_val, _ClientExpr) else _js_literal(true_val)
        f_rhs = false_val.expr if isinstance(false_val, _ClientExpr) else _js_literal(false_val)
        return _ClientExpr(f"(({self.expr}) ? ({t_rhs}) : ({f_rhs}))")

    def contains(self, substring: str, *, case_sensitive: bool = False) -> "_ClientExpr":
        needle = substring if case_sensitive else substring.lower()
        base = f"String({self.expr} ?? '')" if case_sensitive else f"String({self.expr} ?? '').toLowerCase()"
        return _ClientExpr(f"{base}.includes({_js_literal(needle)})")

    @property
    def length(self) -> "_ClientExpr":
        return _ClientExpr(f"({self.expr} || []).length")

    def set(self, value: Any) -> _ClientAction:
        """Return a 0 ms client action assigning ``value`` to this field."""
        rhs = value.expr if isinstance(value, _ClientExpr) else _js_literal(value)
        return _ClientAction(f"{self.expr} = {rhs}")

    def toggle(self) -> _ClientAction:
        """Return a 0 ms client action toggling a boolean client state field."""
        return _ClientAction(f"{self.expr} = !({self.expr})")

    def inc(self, step: Union[int, float] = 1) -> _ClientAction:
        """Return a 0 ms client action incrementing a numeric client field."""
        return _ClientAction(f"{self.expr} = Number({self.expr} || 0) + ({_js_literal(step)})")

    def dec(self, step: Union[int, float] = 1) -> _ClientAction:
        """Return a 0 ms client action decrementing a numeric client field."""
        return _ClientAction(f"{self.expr} = Number({self.expr} || 0) - ({_js_literal(step)})")

    def append(self, value: Any) -> _ClientAction:
        """Return a 0 ms client action appending an item or expression to this list field."""
        rhs = value.expr if isinstance(value, _ClientExpr) else _js_literal(value)
        return _ClientAction(f"({self.expr} = {self.expr} || []).push({rhs})")

    push = append

    def append_from(self, input_expr: "_ClientExpr", *, clear: bool = True, ignore_empty: bool = True) -> _ClientAction:
        """Append current value of another ``ClientState`` input field (and optionally clear it) at 0 ms."""
        src = input_expr.expr if isinstance(input_expr, _ClientExpr) else str(input_expr)
        guard_open = "if(String(v??'').trim()!==''){" if ignore_empty else "{"
        clear_stmt = f" {src} = '';" if clear else ""
        return _ClientAction(
            f"(function(v){{ {guard_open} ({self.expr} = {self.expr} || []).push(typeof v==='string'?v.trim():v);{clear_stmt} }} }})({src})"
        )

    def remove(self, value: Any) -> _ClientAction:
        """Return a 0 ms client action removing matching items from this list field."""
        rhs = value.expr if isinstance(value, _ClientExpr) else _js_literal(value)
        return _ClientAction(f"{self.expr} = ({self.expr} || []).filter(function(x){{ return x !== ({rhs}); }})")

    def remove_at(self, index_expr: Any) -> _ClientAction:
        """Return a 0 ms client action splicing item at ``index_expr`` out of this list field."""
        rhs = index_expr.expr if isinstance(index_expr, _ClientExpr) else _js_literal(index_expr)
        return _ClientAction(f"({self.expr} || []).splice(Number({rhs}), 1)")

    def clear(self) -> _ClientAction:
        """Return a 0 ms client action clearing this list field to ``[]``."""
        return _ClientAction(f"{self.expr} = []")

    def each(self, *args: Any, **kwargs: Any) -> Any:
        """Render a reactive client ``<template x-for>`` list bound to this list field."""
        return client_list(self, *args, **kwargs)


class _ClientComputedDescriptor:
    """Descriptor evaluating a pure Python expression builder against a ``ClientState`` class."""

    _is_client_computed = True

    def __init__(self, fn: Callable[[Any], _ClientExpr]):
        self.fn = fn

    def __get__(self, obj: Any, objtype: Optional[Type[Any]] = None) -> Any:
        owner = objtype if objtype is not None else type(obj)
        return self.fn(owner)


def client_computed(fn: Callable[[Any], Any]) -> _ClientComputedDescriptor:
    """
    Decorator for derived zero-round-trip formulas on a ``ClientState`` subclass.

    Example::

        class CartUI(pdu.ClientState):
            qty: int = 2
            price: float = 19.5

            @pdu.client_computed
            def total(cls):
                return (cls.qty * cls.price).format(prefix="$", decimals=2)
    """
    return _ClientComputedDescriptor(fn)


class _ClientVar:
    """Descriptor placed on ``ClientState`` subclasses so ``UI.field`` returns ``_ClientExpr``."""

    def __init__(self, state_cls_name: str, field_name: str, default: Any = None):
        self.state_cls_name = state_cls_name
        self.field_name = field_name
        self.default = default

    def __get__(self, obj: Any, objtype: Optional[Type[Any]] = None) -> Any:
        cls_name = objtype.__name__ if objtype is not None else self.state_cls_name
        return _ClientExpr(
            f"$store.pdu[{_js_literal(cls_name)}][{_js_literal(self.field_name)}]",
            store_key=cls_name,
            field_name=self.field_name,
            default=self.default,
        )


class ClientStateMeta(type):
    """Metaclass registering ``ClientState`` subclasses into Alpine ``$store.pdu``."""

    _registry: Dict[str, Type["ClientState"]] = {}

    def __new__(mcs, name: str, bases: Tuple[type, ...], namespace: Dict[str, Any]):
        defaults: Dict[str, Any] = {}
        for base in bases:
            base_defaults = getattr(base, "_class_defaults", None)
            if isinstance(base_defaults, dict):
                defaults.update(base_defaults)

        annotations = namespace.get("__annotations__", {})
        for attr_name in annotations:
            if attr_name.startswith("_") or attr_name in namespace:
                continue
            defaults.setdefault(attr_name, None)

        for attr_name, val in list(namespace.items()):
            if attr_name.startswith("_"):
                continue
            if callable(val) or isinstance(val, (classmethod, staticmethod, property, _ClientVar, _ClientComputedDescriptor)):
                continue
            defaults[attr_name] = val

        if name != "ClientState":
            for attr_name, val in defaults.items():
                namespace[attr_name] = _ClientVar(name, attr_name, val)

        namespace["_class_defaults"] = defaults
        namespace["_field_names"] = tuple(defaults.keys())
        cls = super().__new__(mcs, name, bases, namespace)
        if name != "ClientState":
            mcs._registry[name] = cls
        return cls

    def __getattr__(cls, name: str) -> Any:
        if name.startswith("_"):
            raise AttributeError(name)
        fields = object.__getattribute__(cls, "_class_defaults")
        if name in fields:
            cls_name = cls.__name__
            return _ClientExpr(
                f"$store.pdu[{_js_literal(cls_name)}][{_js_literal(name)}]",
                store_key=cls_name,
                field_name=name,
                default=fields[name],
            )
        raise AttributeError(f"ClientState '{cls.__name__}' has no field '{name}'")


class ClientState(metaclass=ClientStateMeta):
    """
    Declarative client-only reactive state container for 0 ms browser updates.

    Example::

        class FilterUI(pdu.ClientState):
            open: bool = False
            tab: str = "overview"
            query: str = ""

        Button("Toggle Filters", on_click=FilterUI.open.toggle())
        Input(placeholder="Filter...", bind=FilterUI.query)
        Container(Text("Filters open"), show=FilterUI.open)
    """

    _class_defaults: Dict[str, Any] = {}
    _field_names: Tuple[str, ...] = ()

    @classmethod
    def defaults(cls) -> Dict[str, Any]:
        return dict(getattr(cls, "_class_defaults", {}))


def get_registered_client_state_seed(rendered_html: Optional[str] = None) -> Dict[str, Dict[str, Any]]:
    """Return `{ClassName: {field: default}}` seed map for ``ClientState`` subclasses used on the page."""
    if rendered_html is None:
        return {name: cls.defaults() for name, cls in ClientStateMeta._registry.items()}
    if "$store.pdu" not in rendered_html:
        return {}
    return {
        name: cls.defaults()
        for name, cls in ClientStateMeta._registry.items()
        if name in rendered_html
    }


class ClientRef:
    """
    Typed Python proxy for Alpine ``$store.pdu`` client expressions.
    Validates field names against declared keys / Pydantic schemas at Python runtime.
    """

    def __init__(self, allowed_fields: Optional[Set[str]] = None, defaults: Optional[Dict[str, Any]] = None):
        object.__setattr__(self, "_allowed_fields", allowed_fields)
        object.__setattr__(self, "_defaults", dict(defaults or {}))

    def __getattr__(self, name: str) -> _ClientExpr:
        if name.startswith("_"):
            raise AttributeError(name)
        allowed = object.__getattribute__(self, "_allowed_fields")
        if allowed is not None and name not in allowed:
            raise AttributeError(f"ClientRef has no declared client field {name!r}; expected one of {sorted(allowed)}")
        defaults = object.__getattribute__(self, "_defaults")
        return _ClientExpr(
            f"$store.pdu[{_js_literal(name)}]",
            store_key=None,
            field_name=name,
            default=defaults.get(name),
        )


def client_when(condition: Any, *children: Any, **props: Any):
    """Render children hidden/shown strictly in the browser via Alpine ``x-show`` (0 ms, 0 HTTP calls)."""
    from .components.layout import Container

    expr = condition.expr if isinstance(condition, _ClientExpr) else str(condition)
    props.setdefault("x_show", expr)
    props.setdefault("x_cloak", True)
    return Container(*children, **props)


def client_list(
    items_expr: Any,
    *,
    item_var: str = "item",
    index_var: str = "idx",
    render_item: Optional[Callable[[_ClientExpr, _ClientExpr], Any]] = None,
    template_html: Optional[str] = None,
    empty_text: str = "No items",
    allow_remove: bool = False,
    class_name: str = "space-y-2",
    item_class: str = "flex items-center justify-between gap-2 rounded-lg border border-border bg-card px-3 py-2 text-sm",
):
    """
    Render a reactive Alpine ``<template x-for>`` list directly bound to a ``ClientState`` list field.
    Runs 100% in the browser (0 ms updates, zero server round-trips).
    """
    from .components.base import RawHtml
    from .utils import escape_html

    list_js = items_expr.expr if isinstance(items_expr, _ClientExpr) else str(items_expr)
    if template_html is not None:
        inner_tpl = template_html
    elif render_item is not None:
        rendered = render_item(_ClientExpr(item_var), _ClientExpr(index_var))
        if hasattr(rendered, "render"):
            inner_tpl = rendered.render({})
        elif isinstance(rendered, (list, tuple)):
            inner_tpl = "".join(c.render({}) if hasattr(c, "render") else str(c) for c in rendered)
        else:
            inner_tpl = str(rendered)
    else:
        rem_btn = (
            f"<button type='button' class='text-xs text-muted-foreground hover:text-destructive px-2 py-0.5 rounded' "
            f"x-on:click=\"{escape_html(list_js)}.splice({index_var}, 1)\">&times;</button>"
            if allow_remove else ""
        )
        inner_tpl = (
            f"<div class='{escape_html(item_class)}'>"
            f"<span class='truncate' x-text=\"{item_var} && typeof {item_var}==='object' ? ({item_var}.label ?? {item_var}.name ?? JSON.stringify({item_var})) : String({item_var} ?? '')\"></span>"
            f"{rem_btn}</div>"
        )

    html_out = (
        f"<div class='pdu-client-list {escape_html(class_name)}' x-data>"
        f"<template x-for=\"({item_var}, {index_var}) in ({escape_html(list_js)} || [])\" :key=\"{index_var}\">"
        f"{inner_tpl}"
        f"</template>"
        f"<div class='text-xs text-muted-foreground p-3 border border-dashed rounded-lg text-center' "
        f"x-show=\"!({escape_html(list_js)} || []).length\" x-cloak>{escape_html(empty_text)}</div>"
        f"</div>"
    )
    return RawHtml(html_out)


def _resolve_json_schema_node(node: Dict[str, Any], defs: Dict[str, Any]) -> Tuple[Dict[str, Any], bool]:
    """Unwrap JSON Schema ``$ref`` / ``anyOf`` nullable branches cleanly."""
    if not isinstance(node, dict):
        return {}, False
    nullable = False
    cur = dict(node)
    if "$ref" in cur and isinstance(cur["$ref"], str):
        ref_name = cur["$ref"].rsplit("/", 1)[-1]
        if ref_name in defs:
            merged = dict(defs[ref_name])
            for k, v in cur.items():
                if k != "$ref":
                    merged[k] = v
            cur = merged
    if "anyOf" in cur and isinstance(cur["anyOf"], list):
        non_null: List[Dict[str, Any]] = []
        for branch in cur["anyOf"]:
            if isinstance(branch, dict) and branch.get("type") == "null":
                nullable = True
            elif isinstance(branch, dict):
                non_null.append(branch)
        if len(non_null) == 1:
            resolved_inner, inner_null = _resolve_json_schema_node(non_null[0], defs)
            nullable = nullable or inner_null
            merged = dict(cur)
            merged.pop("anyOf", None)
            merged.update(resolved_inner)
            cur = merged
    return cur, nullable


def extract_pydantic_client_rules(schema: Any) -> Dict[str, Dict[str, Any]]:
    """
    Extract browser-compatible validation rules from a Pydantic V2 ``BaseModel`` class.
    Returns ``{field_name: {required, type, minlength, maxlength, min, max, exclusive_min, exclusive_max, step, pattern, label}}``.
    """
    if schema is None or not hasattr(schema, "model_json_schema"):
        return {}
    try:
        js = schema.model_json_schema()
    except Exception:
        return {}

    props = js.get("properties") or {}
    defs = js.get("$defs") or {}
    req_fields = set(js.get("required") or ())
    rules: Dict[str, Dict[str, Any]] = {}

    for fname, raw_node in props.items():
        node, nullable = _resolve_json_schema_node(raw_node, defs)
        if node.get("type") == "null":
            nullable = True

        rule: Dict[str, Any] = {
            "label": str(node.get("title") or fname.replace("_", " ").title()),
        }
        schema_type = node.get("type")
        fmt = node.get("format")

        if fmt == "email":
            rule["type"] = "email"
        elif fmt in ("uri", "url", "idn-uri"):
            rule["type"] = "url"
        elif schema_type == "integer":
            rule["type"] = "number"
            rule["step"] = "1"
        elif schema_type == "number":
            rule["type"] = "number"
            rule["step"] = "any"
        elif schema_type == "boolean":
            rule["type"] = "checkbox"

        is_required = (fname in req_fields) and not nullable and rule.get("type") != "checkbox"
        if is_required:
            rule["required"] = True

        if "minLength" in node and node["minLength"] is not None:
            rule["minlength"] = int(node["minLength"])
        if "maxLength" in node and node["maxLength"] is not None:
            rule["maxlength"] = int(node["maxLength"])
        if "pattern" in node and node["pattern"]:
            rule["pattern"] = str(node["pattern"])

        if "minimum" in node and node["minimum"] is not None:
            rule["min"] = node["minimum"]
        elif "exclusiveMinimum" in node and node["exclusiveMinimum"] is not None:
            ex_min = node["exclusiveMinimum"]
            rule["exclusive_min"] = ex_min
            if schema_type == "integer" and isinstance(ex_min, int):
                rule["min"] = ex_min + 1

        if "maximum" in node and node["maximum"] is not None:
            rule["max"] = node["maximum"]
        elif "exclusiveMaximum" in node and node["exclusiveMaximum"] is not None:
            ex_max = node["exclusiveMaximum"]
            rule["exclusive_max"] = ex_max
            if schema_type == "integer" and isinstance(ex_max, int):
                rule["max"] = ex_max - 1

        if len(rule) > 1:  # more than just label
            rules[fname] = rule

    return rules


def apply_client_rules_to_components(components: Iterable[Any], rules: Dict[str, Dict[str, Any]]) -> None:
    """Attach HTML5 constraint props onto matching form widgets without overwriting user overrides."""
    if not rules or not components:
        return

    for comp in list(components):
        if comp is None:
            continue
        props = getattr(comp, "props", None)
        if isinstance(props, dict):
            name = props.get("name")
            if isinstance(name, str) and name in rules:
                rule = rules[name]
                if rule.get("required") and props.get("required") is None:
                    props["required"] = "required"
                for attr in ("minlength", "maxlength", "min", "max", "step", "pattern"):
                    if attr in rule and props.get(attr) is None:
                        props[attr] = rule[attr]
                cur_type = props.get("type")
                rule_type = rule.get("type")
                if rule_type in ("email", "url", "number") and cur_type in (None, "", "text"):
                    props["type"] = rule_type

        for child_attr in ("children_list", "children", "cols", "tab_contexts"):
            nested = getattr(comp, child_attr, None)
            if isinstance(nested, (list, tuple)):
                apply_client_rules_to_components(nested, rules)


def html_constraint_attrs(rule: Dict[str, Any]) -> str:
    """Format extracted Pydantic rule dict as safe HTML5 input validation attributes."""
    if not rule:
        return ""
    from .utils import escape_html

    parts: List[str] = []
    if rule.get("required"):
        parts.append("required")
    for attr in ("minlength", "maxlength", "min", "max", "step", "pattern"):
        if attr in rule and rule[attr] is not None:
            parts.append(f'{attr}="{escape_html(str(rule[attr]))}"')
    return (" " + " ".join(parts)) if parts else ""
