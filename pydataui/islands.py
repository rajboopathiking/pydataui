"""Typed client-side JS/React island bridge and optional Vite build hook."""
from __future__ import annotations

import hashlib
import json
import re
import shutil
import subprocess
import textwrap
from pathlib import Path
from typing import Any, Callable, Dict, Optional, Tuple, Type, Union

from pydantic import BaseModel

from .components.base import Component
from .types import StateSnapshot

_INLINE_ISLAND_SCRIPTS: Dict[str, Tuple[str, str]] = {}


def _slugify_island(name: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", name).strip("-").lower()
    return slug or "island"


def register_inline_island(name_or_slug: str, js_code: str) -> str:
    """Register an inline ES module script for zero-build ``@pdu.island(inline_js=...)``."""
    slug = _slugify_island(name_or_slug)
    clean = textwrap.dedent(js_code).strip()
    etag = hashlib.sha256(clean.encode("utf-8")).hexdigest()[:12]
    _INLINE_ISLAND_SCRIPTS[slug] = (clean, etag)
    return f"/_pdu/island/{slug}.js?v={etag}"


def get_inline_island(slug: str) -> Optional[Tuple[str, str]]:
    """Retrieve registered ``(js_code, etag)`` for an inline island slug."""
    clean_slug = _slugify_island(slug[:-3] if slug.endswith(".js") else slug)
    return _INLINE_ISLAND_SCRIPTS.get(clean_slug)


def _resolve_nested(val: Any, owner: Component, state_snapshot: Optional[StateSnapshot]) -> Any:
    if isinstance(val, dict):
        return {k: _resolve_nested(v, owner, state_snapshot) for k, v in val.items()}
    if isinstance(val, (list, tuple)):
        return [_resolve_nested(v, owner, state_snapshot) for v in val]
    return owner._resolve_value(val, state_snapshot)


def _validate_island_props(
    schema: Optional[Type[BaseModel]],
    props: Dict[str, Any],
) -> Dict[str, Any]:
    if schema is None:
        return dict(props)
    validated = schema.model_validate(props)
    return validated.model_dump(mode="json")


class IslandComponent(Component):
    """Server-rendered mount container for a typed client-side JS/React island."""

    tag: str = "div"
    _class_prefix: str = "pdu-island"

    def __init__(
        self,
        name: str,
        *,
        props: Optional[Dict[str, Any]] = None,
        src: Optional[str] = None,
        schema: Optional[Type[BaseModel]] = None,
        fallback: Any = None,
        children: Tuple[Any, ...] = (),
        id: Optional[str] = None,
        class_name: Optional[str] = None,
        style: Optional[Union[str, Dict[str, Any]]] = None,
        loading_text: Optional[str] = None,
    ) -> None:
        self.island_name = name
        self.island_src = src or f"/static/islands/{_slugify_island(name)}.js"
        self.schema = schema
        raw_props = dict(props or {})
        self.island_props = _validate_island_props(schema, raw_props)

        mounted_children = list(children)
        if fallback is not None:
            mounted_children.insert(0, fallback)
        elif not mounted_children and loading_text:
            mounted_children.append(loading_text)

        super().__init__(
            *mounted_children,
            id=id,
            class_name=class_name,
            style=style,
        )

    def render(self, state_snapshot: Optional[StateSnapshot] = None) -> str:
        """Render the island mount root with Pydantic-validated JSON props."""
        if self.hidden:
            return ""
        snap = {} if state_snapshot is None else state_snapshot
        resolved = _resolve_nested(self.island_props, self, snap)
        if self.schema is not None:
            resolved = _validate_island_props(self.schema, resolved)
        self.props["data_pdu_island"] = self.island_name
        self.props["data_pdu_src"] = self.island_src
        self.props["data_pdu_props"] = json.dumps(resolved, default=str)
        return super().render(snap)


class IslandFactory:
    """Callable wrapper produced when decorating a Pydantic BaseModel or fallback function."""

    def __init__(
        self,
        name: str,
        *,
        schema: Optional[Type[BaseModel]] = None,
        src: Optional[str] = None,
        class_name: Optional[str] = None,
        fallback: Any = None,
        render_fallback: Optional[Callable[..., Any]] = None,
    ) -> None:
        self.island_name = name
        self.schema = schema
        self.src = src or f"/static/islands/{_slugify_island(name)}.js"
        self.class_name = class_name
        self.fallback = fallback
        self.render_fallback = render_fallback
        target = schema or render_fallback
        self.__wrapped__ = target
        self.__name__ = getattr(target, "__name__", name)
        self.__doc__ = getattr(target, "__doc__", None)
        if schema is not None:
            self.model_fields = schema.model_fields
            self.model_validate = schema.model_validate

    def __call__(
        self,
        *children: Any,
        island_id: Optional[str] = None,
        island_class: Optional[str] = None,
        island_style: Optional[Union[str, Dict[str, Any]]] = None,
        fallback: Any = None,
        **kwargs: Any,
    ) -> IslandComponent:
        schema_fields = set(self.schema.model_fields.keys()) if self.schema is not None else set()
        dom_id = island_id if island_id is not None else (None if "id" in schema_fields else kwargs.pop("id", None))
        dom_cls = island_class if island_class is not None else (
            None if "class_name" in schema_fields else kwargs.pop("class_name", None)
        )
        dom_style = island_style if island_style is not None else (
            None if "style" in schema_fields else kwargs.pop("style", None)
        )
        dom_src = None if "src" in schema_fields else kwargs.pop("src", None)

        effective_fallback = fallback if fallback is not None else self.fallback
        if effective_fallback is None and self.render_fallback is not None:
            effective_fallback = self.render_fallback(**kwargs)

        return IslandComponent(
            self.island_name,
            props=kwargs,
            src=dom_src or self.src,
            schema=self.schema,
            fallback=effective_fallback,
            children=children,
            id=dom_id,
            class_name=dom_cls or self.class_name,
            style=dom_style,
        )


def _resolve_island_src(name: str, src: Optional[str], inline_js: Optional[str]) -> Optional[str]:
    if inline_js is not None and not src:
        return register_inline_island(name, inline_js)
    return src


def island(
    target_or_name: Optional[Union[str, Type[BaseModel], Callable[..., Any]]] = None,
    *,
    src: Optional[str] = None,
    inline_js: Optional[str] = None,
    schema: Optional[Type[BaseModel]] = None,
    class_name: Optional[str] = None,
    fallback: Any = None,
    props: Optional[Dict[str, Any]] = None,
    children: Tuple[Any, ...] = (),
    id: Optional[str] = None,
    style: Optional[Union[str, Dict[str, Any]]] = None,
) -> Union[IslandComponent, IslandFactory, Callable[[Any], IslandFactory]]:
    """
    Create or declare a typed client-side JS/React island.

    Supports four ergonomic styles:
    1. Decorator on a ``pydantic.BaseModel`` with static/Vite bundle ``src=``::

           @pdu.island("RevenueChart", src="/static/islands/revenue-chart.js")
           class RevenueChart(BaseModel):
               series: list[dict]
               currency: str = "USD"

    2. Zero-build inline ES module via ``inline_js=`` (served at ``/_pdu/island/<slug>.js``)::

           @pdu.island("SketchPad", inline_js="export function mount(el, props) { ... }")
           class SketchPad(BaseModel):
               color: str = "#6366f1"

    3. Bare decorator ``@pdu.island`` (infers name and ``/static/islands/<slug>.js``).
    4. Direct component call::

           pdu.island("Chart", src="/static/islands/chart.js", props={"n": 1})
    """
    def _build_factory(target: Any, explicit_name: Optional[str] = None) -> IslandFactory:
        resolved_name = explicit_name or getattr(target, "__name__", "Island")
        effective_src = _resolve_island_src(resolved_name, src, inline_js)
        if isinstance(target, type) and issubclass(target, BaseModel):
            return IslandFactory(
                resolved_name,
                schema=target,
                src=effective_src,
                class_name=class_name,
                fallback=fallback,
            )
        if callable(target):
            return IslandFactory(
                resolved_name,
                schema=schema,
                src=effective_src,
                class_name=class_name,
                fallback=fallback,
                render_fallback=target,
            )
        raise TypeError("@pdu.island must decorate a pydantic BaseModel subclass or callable.")

    if (isinstance(target_or_name, type) and issubclass(target_or_name, BaseModel)) or (
        callable(target_or_name) and not isinstance(target_or_name, str)
    ):
        return _build_factory(target_or_name)

    if props is not None or children:
        if not isinstance(target_or_name, str) or not target_or_name:
            raise ValueError("Direct pdu.island(...) call requires a string island name.")
        return IslandComponent(
            target_or_name,
            props=props,
            src=_resolve_island_src(target_or_name, src, inline_js),
            schema=schema,
            fallback=fallback,
            children=children,
            id=id,
            class_name=class_name,
            style=style,
        )

    explicit_name = target_or_name if isinstance(target_or_name, str) else None
    return lambda target: _build_factory(target, explicit_name=explicit_name)


_CANVAS_BOARD_JS = """
export function mount(el, props) {
  const wrap = document.createElement('div');
  wrap.className = 'pdu-canvas-wrap flex flex-col gap-2';

  const canvas = document.createElement('canvas');
  canvas.width = Number(props.width || 560);
  canvas.height = Number(props.height || 280);
  canvas.className = 'rounded-lg border border-border w-full touch-none cursor-crosshair block';
  canvas.style.maxWidth = canvas.width + 'px';
  canvas.style.background = props.background || '#ffffff';

  const ctx = canvas.getContext('2d');
  ctx.fillStyle = props.background || '#ffffff';
  ctx.fillRect(0, 0, canvas.width, canvas.height);
  ctx.strokeStyle = props.stroke_color || '#6366f1';
  ctx.lineWidth = Number(props.line_width || 3);
  ctx.lineCap = 'round';
  ctx.lineJoin = 'round';

  let hiddenInput = null;
  if (props.input_name) {
    hiddenInput = document.createElement('input');
    hiddenInput.type = 'hidden';
    hiddenInput.name = props.input_name;
    hiddenInput.value = canvas.toDataURL('image/png');
  }

  let drawing = false;
  function pointOf(evt) {
    const r = canvas.getBoundingClientRect();
    return {
      x: (evt.clientX - r.left) * (canvas.width / Math.max(1, r.width)),
      y: (evt.clientY - r.top) * (canvas.height / Math.max(1, r.height)),
    };
  }
  function onDown(evt) {
    drawing = true;
    const p = pointOf(evt);
    ctx.beginPath();
    ctx.moveTo(p.x, p.y);
    if (canvas.setPointerCapture) {
      try { canvas.setPointerCapture(evt.pointerId); } catch (e) {}
    }
  }
  function onMove(evt) {
    if (!drawing) return;
    const p = pointOf(evt);
    ctx.lineTo(p.x, p.y);
    ctx.stroke();
  }
  function onUp() {
    if (!drawing) return;
    drawing = false;
    ctx.closePath();
    if (hiddenInput) hiddenInput.value = canvas.toDataURL('image/png');
    el.dispatchEvent(new CustomEvent('pdu:canvas-change', {
      bubbles: true,
      detail: { dataUrl: canvas.toDataURL('image/png') }
    }));
  }

  canvas.addEventListener('pointerdown', onDown);
  canvas.addEventListener('pointermove', onMove);
  canvas.addEventListener('pointerup', onUp);
  canvas.addEventListener('pointercancel', onUp);
  wrap.appendChild(canvas);
  if (hiddenInput) wrap.appendChild(hiddenInput);

  let clearBtn = null;
  function clearCanvas() {
    ctx.fillStyle = props.background || '#ffffff';
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    if (hiddenInput) hiddenInput.value = canvas.toDataURL('image/png');
  }
  if (props.clear_button !== false) {
    clearBtn = document.createElement('button');
    clearBtn.type = 'button';
    clearBtn.textContent = props.clear_label || 'Clear Canvas';
    clearBtn.className = 'self-start px-3 py-1 rounded border border-border text-xs font-medium hover:bg-muted';
    clearBtn.addEventListener('click', clearCanvas);
    wrap.appendChild(clearBtn);
  }

  el.replaceChildren(wrap);
  return function cleanup() {
    canvas.removeEventListener('pointerdown', onDown);
    canvas.removeEventListener('pointermove', onMove);
    canvas.removeEventListener('pointerup', onUp);
    canvas.removeEventListener('pointercancel', onUp);
    if (clearBtn) clearBtn.removeEventListener('click', clearCanvas);
  };
}
"""


@island("CanvasBoard", inline_js=_CANVAS_BOARD_JS)
class CanvasBoard(BaseModel):
    """Built-in 60-120 FPS browser HTML5 Canvas drawing/annotation island (zero Node.js)."""

    width: int = 560
    height: int = 280
    stroke_color: str = "#6366f1"
    line_width: int = 3
    background: str = "#ffffff"
    clear_button: bool = True
    clear_label: str = "Clear Canvas"
    input_name: Optional[str] = None


def build_islands(project_dir: Union[str, Path] = ".", *, npx_bin: Optional[str] = None) -> Optional[Path]:
    """
    Build client islands via ``npx vite build`` when ``islands/`` and ``package.json`` exist.
    Returns the output directory if executed, or ``None`` when no island bundle is configured.
    """
    proj = Path(project_dir).resolve()
    islands_dir = proj / "islands"
    pkg_json = proj / "package.json"
    if not islands_dir.is_dir() or not pkg_json.is_file():
        return None

    npx = npx_bin or shutil.which("npx")
    if not npx:
        raise RuntimeError(
            "Found islands/ and package.json, but 'npx' is not on PATH to run Vite build."
        )

    res = subprocess.run(
        [npx, "vite", "build"],
        cwd=str(proj),
        capture_output=True,
        text=True,
        timeout=120,
    )
    if res.returncode != 0:
        err = (res.stderr or res.stdout or "").strip()
        raise RuntimeError(f"Vite island build failed (exit {res.returncode}): {err}")

    out_dir = proj / "static" / "islands"
    return out_dir if out_dir.exists() else (proj / "dist")


__all__ = [
    "CanvasBoard",
    "IslandComponent",
    "IslandFactory",
    "island",
    "build_islands",
    "register_inline_island",
    "get_inline_island",
]
