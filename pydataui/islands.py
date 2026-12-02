"""Typed client-side JS/React island bridge and optional Vite build hook."""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any, Callable, Dict, Optional, Tuple, Type, Union

from pydantic import BaseModel

from .components.base import Component
from .types import StateSnapshot


def _slugify_island(name: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", name).strip("-").lower()
    return slug or "island"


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


def island(
    target_or_name: Optional[Union[str, Type[BaseModel], Callable[..., Any]]] = None,
    *,
    src: Optional[str] = None,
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

    Supports three ergonomic styles:
    1. Decorator on a ``pydantic.BaseModel``::

           @pdu.island("RevenueChart", src="/static/islands/revenue-chart.js")
           class RevenueChart(BaseModel):
               series: list[dict]
               currency: str = "USD"

    2. Bare decorator ``@pdu.island`` (infers name and ``/static/islands/<slug>.js``).
    3. Direct component call::

           pdu.island("Chart", src="/static/islands/chart.js", props={"n": 1})
    """
    if isinstance(target_or_name, type) and issubclass(target_or_name, BaseModel):
        return IslandFactory(
            target_or_name.__name__,
            schema=target_or_name,
            src=src,
            class_name=class_name,
            fallback=fallback,
        )

    if callable(target_or_name) and not isinstance(target_or_name, str):
        return IslandFactory(
            getattr(target_or_name, "__name__", "Island"),
            schema=schema,
            src=src,
            class_name=class_name,
            fallback=fallback,
            render_fallback=target_or_name,
        )

    if props is not None or children:
        if not isinstance(target_or_name, str) or not target_or_name:
            raise ValueError("Direct pdu.island(...) call requires a string island name.")
        return IslandComponent(
            target_or_name,
            props=props,
            src=src,
            schema=schema,
            fallback=fallback,
            children=children,
            id=id,
            class_name=class_name,
            style=style,
        )

    explicit_name = target_or_name if isinstance(target_or_name, str) else None

    def _decorator(target: Any) -> IslandFactory:
        resolved_name = explicit_name or getattr(target, "__name__", "Island")
        if isinstance(target, type) and issubclass(target, BaseModel):
            return IslandFactory(
                resolved_name,
                schema=target,
                src=src,
                class_name=class_name,
                fallback=fallback,
            )
        if callable(target):
            return IslandFactory(
                resolved_name,
                schema=schema,
                src=src,
                class_name=class_name,
                fallback=fallback,
                render_fallback=target,
            )
        raise TypeError("@pdu.island must decorate a pydantic BaseModel subclass or callable.")

    return _decorator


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
    "IslandComponent",
    "IslandFactory",
    "island",
    "build_islands",
]
