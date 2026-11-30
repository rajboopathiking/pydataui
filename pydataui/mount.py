"""
Native FastAPI / Starlette mounting & StaticFiles integration for PyDataUI applications.
"""
from __future__ import annotations
from typing import Any, Optional


def mount(parent_app: Any, pydataui_app: Any, path: str = "/ui") -> None:
    """
    Mount a PyDataUI App instance inside an existing FastAPI or Starlette application.

    Usage::

        from fastapi import FastAPI
        from pydataui import App, mount

        api = FastAPI()
        dashboard = App(title="Dashboard")

        @dashboard.page("/")
        def home():
            return "Dashboard Home"

        mount(api, dashboard, path="/dashboard")

    Parameters:
        parent_app: The parent FastAPI or Starlette application instance.
        pydataui_app: The PyDataUI App instance to mount.
        path: The URL prefix path to mount under (e.g. '/dashboard').
    """
    clean_path = "/" + path.strip("/")
    if hasattr(pydataui_app, "config"):
        pydataui_app.config.root_path = clean_path

    # Extract the ASGI application callable
    asgi_app = getattr(pydataui_app, "asgi_app", pydataui_app)
    parent_app.mount(clean_path, asgi_app)


def mount_static(
    target_app: Any,
    url_path: str = "/static",
    directory: str = "static",
    *,
    name: Optional[str] = None,
    html: bool = False,
) -> None:
    """
    Mount a static assets directory using FastAPI / Starlette ``StaticFiles``
    so client scripts, CSS bundles, images, or Next.js-style ``public/`` assets
    are served natively without manual route boilerplate.

    Parameters:
        target_app: A PyDataUI ``App`` instance or FastAPI/Starlette app.
        url_path: URL prefix (e.g. '/static', '/public', '/assets').
        directory: Local filesystem path to the static directory.
        name: Optional Starlette route name.
        html: Serve ``index.html`` automatically for directory requests (SPA/static HTML).
    """
    if hasattr(target_app, "mount_static"):
        target_app.mount_static(url_path=url_path, directory=directory, name=name, html=html)
        return

    from starlette.staticfiles import StaticFiles
    clean_url = "/" + url_path.strip("/")
    route_name = name or f"static_{clean_url.strip('/').replace('/', '_') or 'root'}"
    target_app.mount(clean_url, StaticFiles(directory=directory, html=html, check_dir=False), name=route_name)
