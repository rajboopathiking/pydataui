"""
Backend abstraction layer for PyDataUI.
Provides FastAPI as the default backend with optional PyRustAPI support.
"""
from __future__ import annotations
import asyncio
import inspect
import functools
import json
import socket
import sys
import threading
import time
from typing import Any, Callable, Dict, List, Optional, Tuple, Union
from starlette.requests import Request
from starlette.responses import HTMLResponse, JSONResponse, PlainTextResponse, Response
import httpx


DEFAULT_MAX_REQUEST_SIZE = 10 * 1024 * 1024


def _has_running_event_loop() -> bool:
    """Return True if the current thread already has a running asyncio event loop."""
    try:
        asyncio.get_running_loop()
        return True
    except RuntimeError:
        return False


def _is_notebook_env() -> bool:
    """Detect interactive Jupyter, Google Colab, or IPython kernel environments."""
    if "google.colab" in sys.modules:
        return True
    ipy = sys.modules.get("IPython")
    if ipy is not None and hasattr(ipy, "get_ipython"):
        try:
            shell = ipy.get_ipython()
            if shell is not None:
                shell_name = type(shell).__name__
                if any(tok in shell_name for tok in ("ZMQInteractiveShell", "Shell", "Colab")):
                    return True
        except Exception:
            pass
    return False


def _normalize_connect_host(host: Optional[str]) -> str:
    if not host or host in ("0.0.0.0", "::", ""):
        return "127.0.0.1"
    return host


def _port_is_in_use(host: str, port: int) -> bool:
    connect_host = _normalize_connect_host(host)
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.25)
        if s.connect_ex((connect_host, int(port))) == 0:
            return True
    return False


def _pick_available_port(host: str, preferred_port: int, attempts: int = 25) -> int:
    bind_host = _normalize_connect_host(host) if host in ("", "localhost") else host
    for candidate in range(int(preferred_port), int(preferred_port) + attempts):
        if _port_is_in_use(host, candidate):
            continue
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            try:
                s.bind((bind_host, candidate))
                return candidate
            except OSError:
                continue
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind((bind_host, 0))
        return int(s.getsockname()[1])


def _body_limit_response() -> bytes:
    return b"Request body too large"


async def _send_body_limit_exceeded(send: Callable) -> None:
    body = _body_limit_response()
    await send({
        "type": "http.response.start",
        "status": 413,
        "headers": [
            (b"content-type", b"text/plain; charset=utf-8"),
            (b"content-length", str(len(body)).encode("ascii")),
            (b"connection", b"close"),
        ],
    })
    await send({
        "type": "http.response.body",
        "body": body,
        "more_body": False,
    })


def _scope_content_length(scope: Dict[str, Any]) -> Optional[int]:
    for key, value in scope.get("headers") or []:
        if isinstance(key, bytes):
            is_match = key.lower() == b"content-length"
        else:
            is_match = str(key).lower() == "content-length"
        if not is_match:
            continue
        try:
            return int(value)
        except (TypeError, ValueError):
            return None
    return None


class BodyBufferASGIMiddleware:
    """Buffers the HTTP request body with a hard size limit."""
    def __init__(self, app: Any, max_request_size: int = DEFAULT_MAX_REQUEST_SIZE):
        self.app = app
        self.max_request_size = int(max_request_size)

    async def __call__(self, scope: Dict[str, Any], receive: Callable, send: Callable) -> None:
        if scope.get("type") != "http":
            await self.app(scope, receive, send)
            return

        content_length = _scope_content_length(scope)
        if content_length is not None and content_length > self.max_request_size:
            await _send_body_limit_exceeded(send)
            return

        if scope.get("method") in ("GET", "HEAD"):
            scope["_cached_body"] = b""
            scope["_cached_json"] = {}
            await self.app(scope, receive, send)
            return

        buffer = bytearray()
        more_body = True
        while more_body:
            message = await receive()
            if message.get("type") == "http.disconnect":
                return
            chunk = message.get("body", b"")
            if len(buffer) + len(chunk) > self.max_request_size:
                await _send_body_limit_exceeded(send)
                return
            buffer.extend(chunk)
            more_body = message.get("more_body", False)

        body = bytes(buffer)
        scope["_cached_body"] = body
        if body:
            try:
                scope["_cached_json"] = json.loads(body.decode("utf-8"))
            except Exception:
                scope["_cached_json"] = None
        else:
            scope["_cached_json"] = {}

        sent_body = False
        async def cached_receive() -> Dict[str, Any]:
            nonlocal sent_body
            if not sent_body:
                sent_body = True
                return {"type": "http.request", "body": body, "more_body": False}
            return await receive()

        await self.app(scope, cached_receive, send)


def _normalize_endpoint(func: Callable) -> Callable:
    """
    Ensure parameters named 'request' are annotated with Request
    so FastAPI does not treat them as required query parameters.
    Preserves exact callable signature, wrapper name, and docstring.
    """
    sig = getattr(func, "__signature__", None) or inspect.signature(func)
    params = list(sig.parameters.values())
    modified = False
    new_params = []
    for p in params:
        if p.name == "request" and p.annotation is inspect.Parameter.empty:
            new_params.append(p.replace(annotation=Request))
            modified = True
        else:
            new_params.append(p)

    if not modified and not inspect.iscoroutinefunction(func):
        return func

    new_sig = sig.replace(parameters=new_params)
    if inspect.iscoroutinefunction(func):
        @functools.wraps(func)
        async def wrapper(*args, **kwargs):
            return await func(*args, **kwargs)
    else:
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            return func(*args, **kwargs)

    wrapper.__signature__ = new_sig
    return wrapper


class FastAPIEngine:
    """FastAPI-based ASGI engine for PyDataUI."""

    def __init__(
        self,
        title: str = "PyDataUI App",
        description: str = "",
        version: str = "1.3.0",
        docs_url: Optional[str] = None,
        openapi_url: Optional[str] = None,
        max_request_size: int = DEFAULT_MAX_REQUEST_SIZE,
        gzip: bool = False,
        **kwargs
    ):
        from fastapi import FastAPI
        self.title = title
        self.description = description
        self.version = version or "1.3.0"
        self.docs_url = docs_url
        self.openapi_url = openapi_url
        self.max_request_size = int(max_request_size)
        self.auth = None
        self.gzip = gzip
        self.swagger_ui_parameters = kwargs.get("swagger_ui_parameters")
        self._active_server: Any = None
        self._active_thread: Optional[threading.Thread] = None

        self.app = FastAPI(
            title=title,
            description=description,
            version=self.version,
            docs_url=None,
            redoc_url=None,
            openapi_url=None,
        )
        if self.gzip:
            from starlette.middleware.gzip import GZipMiddleware
            self.app.add_middleware(GZipMiddleware, minimum_size=500)
        self.app.add_middleware(
            BodyBufferASGIMiddleware,
            max_request_size=self.max_request_size,
        )

    def get(self, path: str, **kwargs):
        def decorator(func: Callable):
            norm_func = _normalize_endpoint(func)
            self.app.add_api_route(path, norm_func, methods=["GET"], **kwargs)
            return func
        return decorator

    def post(self, path: str, **kwargs):
        def decorator(func: Callable):
            norm_func = _normalize_endpoint(func)
            self.app.add_api_route(path, norm_func, methods=["POST"], **kwargs)
            return func
        return decorator

    def put(self, path: str, **kwargs):
        def decorator(func: Callable):
            norm_func = _normalize_endpoint(func)
            self.app.add_api_route(path, norm_func, methods=["PUT"], **kwargs)
            return func
        return decorator

    def delete(self, path: str, **kwargs):
        def decorator(func: Callable):
            norm_func = _normalize_endpoint(func)
            self.app.add_api_route(path, norm_func, methods=["DELETE"], **kwargs)
            return func
        return decorator

    def patch(self, path: str, **kwargs):
        def decorator(func: Callable):
            norm_func = _normalize_endpoint(func)
            self.app.add_api_route(path, norm_func, methods=["PATCH"], **kwargs)
            return func
        return decorator

    def options(self, path: str, **kwargs):
        def decorator(func: Callable):
            norm_func = _normalize_endpoint(func)
            self.app.add_api_route(path, norm_func, methods=["OPTIONS"], **kwargs)
            return func
        return decorator

    def head(self, path: str, **kwargs):
        def decorator(func: Callable):
            norm_func = _normalize_endpoint(func)
            self.app.add_api_route(path, norm_func, methods=["HEAD"], **kwargs)
            return func
        return decorator

    def websocket(self, path: str, **kwargs):
        def decorator(func: Callable):
            from starlette.websockets import WebSocket
            sig = getattr(func, "__signature__", None) or inspect.signature(func)
            params = list(sig.parameters.values())
            modified = False
            new_params = []
            for p in params:
                if p.name == "websocket" and p.annotation is inspect.Parameter.empty:
                    new_params.append(p.replace(annotation=WebSocket))
                    modified = True
                else:
                    new_params.append(p)
            if modified:
                new_sig = sig.replace(parameters=new_params)
                @functools.wraps(func)
                async def wrapper(*args, **kwargs):
                    return await func(*args, **kwargs)
                wrapper.__signature__ = new_sig
                target_func = wrapper
            else:
                target_func = func

            if hasattr(self.app, "add_api_websocket_route"):
                self.app.add_api_websocket_route(path, target_func, **kwargs)
            else:
                self.app.add_websocket_route(path, target_func, **kwargs)
            return func
        return decorator

    def _get_swagger_ui_html(self, swagger_ui_parameters: Optional[Dict[str, Any]] = None) -> str:
        from fastapi.openapi.docs import get_swagger_ui_html
        api_openapi_url = self.openapi_url or "/openapi.json"
        params = swagger_ui_parameters or getattr(self, "swagger_ui_parameters", None)
        response = get_swagger_ui_html(
            openapi_url=api_openapi_url,
            title=f"{self.title} - Swagger UI",
            swagger_ui_parameters=params,
        )
        return response.body.decode("utf-8")

    def add_middleware(self, middleware_class: Any, **options: Any) -> None:
        """Attach Starlette or FastAPI middleware directly to the underlying FastAPI application."""
        self.app.add_middleware(middleware_class, **options)

    def include_router(self, router: Any, **options: Any) -> None:
        """Mount a FastAPI APIRouter directly onto the application."""
        self.app.include_router(router, **options)

    def mount_static(
        self,
        url_path: str = "/static",
        directory: str = "static",
        *,
        name: Optional[str] = None,
        html: bool = False,
    ) -> None:
        """Mount a static asset directory via Starlette/FastAPI StaticFiles."""
        from starlette.staticfiles import StaticFiles
        clean_url = "/" + url_path.strip("/")
        route_name = name or f"static_{clean_url.strip('/').replace('/', '_') or 'root'}"
        self.app.mount(clean_url, StaticFiles(directory=directory, html=html, check_dir=False), name=route_name)

    def openapi(self) -> Dict[str, Any]:
        from fastapi.openapi.utils import get_openapi
        if getattr(self.app, "openapi_schema", None):
            return self.app.openapi_schema
        schema = get_openapi(
            title=self.title,
            version=self.version or "1.3.0",
            description=self.description,
            routes=self.app.routes,
        )
        self.app.openapi_schema = schema
        return schema

    async def dispatch_request(
        self,
        method: str,
        path: str,
        query_string: str = "",
        headers: Optional[Dict[str, str]] = None,
        body: Union[str, bytes] = "",
    ) -> Tuple[int, str, Dict[str, str]]:
        url = f"http://testserver{path}"
        if query_string:
            url += f"?{query_string}"

        content = body.encode("utf-8") if isinstance(body, str) else body
        transport = httpx.ASGITransport(app=self.app)
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
            resp = await client.request(
                method=method,
                url=url,
                headers=headers or {},
                content=content,
            )
            resp_headers = {k.lower(): v for k, v in resp.headers.items()}
            if "set-cookie" in resp_headers:
                resp_headers["Set-Cookie"] = resp_headers["set-cookie"]

            try:
                text_body = resp.text
            except Exception:
                text_body = resp.content.decode("utf-8", errors="replace")
            return resp.status_code, text_body, resp_headers

    def start_background(
        self,
        host: str = "127.0.0.1",
        port: int = 8000,
        log_level: str = "warning",
    ) -> Tuple[Any, threading.Thread, List[BaseException]]:
        """Run Uvicorn on a clean asyncio event loop inside a daemon thread (safe for Jupyter/Colab)."""
        import uvicorn

        config = uvicorn.Config(
            self.app,
            host=host,
            port=int(port),
            loop="asyncio",
            log_level=log_level,
        )
        server = uvicorn.Server(config)
        # Signal handlers may only be registered on the main interpreter thread
        server.install_signal_handlers = lambda: None
        errors: List[BaseException] = []

        def _serve() -> None:
            try:
                server.run()
            except BaseException as exc:
                errors.append(exc)

        thread = threading.Thread(target=_serve, daemon=True)
        thread.start()

        deadline = time.time() + 10.0
        while time.time() < deadline:
            if getattr(server, "started", False):
                break
            if errors or not thread.is_alive():
                break
            time.sleep(0.05)

        if errors and not getattr(server, "started", False):
            err = errors[0]
            raise RuntimeError(f"PyDataUI server failed to start on {host}:{port}: {err}") from err

        self._active_server = server
        self._active_thread = thread
        return server, thread, errors

    def stop(self, timeout: float = 3.0) -> None:
        """Stop an active background Uvicorn server started via `start_background`."""
        server = getattr(self, "_active_server", None)
        thread = getattr(self, "_active_thread", None)
        if server is not None:
            try:
                server.should_exit = True
            except Exception:
                pass
        if thread is not None and thread.is_alive():
            try:
                thread.join(timeout=timeout)
            except Exception:
                pass
        self._active_server = None
        self._active_thread = None

    def run(
        self,
        host: str = "127.0.0.1",
        port: int = 8000,
        reload: bool = False,
        workers: int = 1,
        blocking: Optional[bool] = None,
    ):
        import uvicorn
        if workers > 1 or reload:
            import os
            from pathlib import Path
            main_mod = sys.modules.get("__main__")
            main_file = getattr(main_mod, "__file__", None) if main_mod else None
            if os.environ.get("PYDATAUI_CLI_MANAGED") == "1":
                app_file = os.environ.get("PYDATAUI_APP_FILE")
            elif main_file and os.path.exists(main_file):
                app_file = os.path.abspath(main_file)
                os.environ["PYDATAUI_APP_FILE"] = app_file
            else:
                app_file = os.environ.get("PYDATAUI_APP_FILE")

            if app_file and os.path.exists(app_file):
                app_path = Path(app_file).resolve()
                watch_dirs = [str(app_path.parent), os.getcwd()]
                unique_dirs = list(dict.fromkeys(watch_dirs))
                uvicorn.run(
                    "pydataui.cli.main:_app_factory",
                    host=host,
                    port=port,
                    reload=reload,
                    reload_dirs=unique_dirs if reload else None,
                    factory=True,
                    workers=workers,
                )
                return

            main_mod = sys.modules.get("__main__")
            app_attr = None
            if main_mod:
                for k, v in main_mod.__dict__.items():
                    if (hasattr(v, "_engine") and getattr(v, "_engine", None) is self) or v is self.app:
                        app_attr = k
                        break
            if app_attr and hasattr(main_mod, "__file__") and main_mod.__file__:
                mod_name = os.path.splitext(os.path.basename(main_mod.__file__))[0]
                target = f"{mod_name}:{app_attr}.asgi_app" if hasattr(getattr(main_mod, app_attr), "asgi_app") else f"{mod_name}:{app_attr}"
                uvicorn.run(target, host=host, port=port, reload=reload, workers=workers)
                return

        use_thread_runner = (
            blocking is False
            or _has_running_event_loop()
            or _is_notebook_env()
            or threading.current_thread() is not threading.main_thread()
        )
        if use_thread_runner:
            server, thread, _ = self.start_background(host=host, port=port)
            if blocking is True:
                try:
                    while thread.is_alive() and not getattr(server, "should_exit", False):
                        time.sleep(0.25)
                except KeyboardInterrupt:
                    self.stop()
            return

        uvicorn.run(self.app, host=host, port=port)

    async def __call__(self, scope: Dict[str, Any], receive: Callable, send: Callable) -> None:
        await self.app(scope, receive, send)


def _wrap_rustapi_handler(func: Callable, rust_mod: Any) -> Callable:
    """Wrap route handler to ensure Starlette responses are converted to PyRustAPI responses."""
    def _convert_response(res: Any) -> Any:
        from starlette.responses import (
            Response as StarletteResponse,
            HTMLResponse as StarletteHTMLResponse,
            JSONResponse as StarletteJSONResponse,
            PlainTextResponse as StarlettePlainTextResponse,
        )

        if isinstance(res, StarletteHTMLResponse):
            body = res.body.decode("utf-8") if isinstance(res.body, bytes) else str(res.body)
            return rust_mod.HTMLResponse(content=body, status_code=res.status_code, headers=dict(res.headers))
        if isinstance(res, StarletteJSONResponse):
            body_str = res.body.decode("utf-8") if isinstance(res.body, bytes) else str(res.body)
            try:
                data = json.loads(body_str)
            except Exception:
                data = body_str
            return rust_mod.JSONResponse(content=data, status_code=res.status_code, headers=dict(res.headers))
        if isinstance(res, StarlettePlainTextResponse):
            body = res.body.decode("utf-8") if isinstance(res.body, bytes) else str(res.body)
            return rust_mod.PlainTextResponse(content=body, status_code=res.status_code, headers=dict(res.headers))
        if isinstance(res, StarletteResponse):
            return rust_mod.Response(content=res.body, status_code=res.status_code, headers=dict(res.headers), media_type=getattr(res, "media_type", None))
        return res

    if inspect.iscoroutinefunction(func):
        @functools.wraps(func)
        async def async_wrapper(*args, **kwargs):
            res = await func(*args, **kwargs)
            return _convert_response(res)
        return async_wrapper
    else:
        @functools.wraps(func)
        def sync_wrapper(*args, **kwargs):
            res = func(*args, **kwargs)
            return _convert_response(res)
        return sync_wrapper


class RustAPIEngine:
    """Optional PyRustAPI engine for PyDataUI."""

    def __init__(self, *args, **kwargs):
        try:
            import rustapi as rust_mod
        except ImportError:
            try:
                import pyrustapi as rust_mod
            except ImportError as e:
                raise ImportError(
                    "PyRustAPI backend requested, but 'pyrustapi' / 'rustapi' is not installed. "
                    "Install it with: pip install 'pydataui[pyrustapi]'"
                ) from e
        self._rust_mod = rust_mod
        RustAPIApp = getattr(rust_mod, "FastAPI")
        self._engine = RustAPIApp(*args, **kwargs)

    def get(self, path: str, **kwargs):
        def decorator(func: Callable):
            wrapped = _wrap_rustapi_handler(func, self._rust_mod)
            return self._engine.get(path, **kwargs)(wrapped)
        return decorator

    def post(self, path: str, **kwargs):
        def decorator(func: Callable):
            wrapped = _wrap_rustapi_handler(func, self._rust_mod)
            return self._engine.post(path, **kwargs)(wrapped)
        return decorator

    def put(self, path: str, **kwargs):
        def decorator(func: Callable):
            wrapped = _wrap_rustapi_handler(func, self._rust_mod)
            return self._engine.put(path, **kwargs)(wrapped)
        return decorator

    def delete(self, path: str, **kwargs):
        def decorator(func: Callable):
            wrapped = _wrap_rustapi_handler(func, self._rust_mod)
            return self._engine.delete(path, **kwargs)(wrapped)
        return decorator

    def patch(self, path: str, **kwargs):
        def decorator(func: Callable):
            wrapped = _wrap_rustapi_handler(func, self._rust_mod)
            return self._engine.patch(path, **kwargs)(wrapped)
        return decorator

    def websocket(self, path: str, **kwargs):
        def decorator(func: Callable):
            if hasattr(self._engine, "websocket"):
                return self._engine.websocket(path, **kwargs)(func)
            return func
        return decorator

    def add_api_route(self, path: str, endpoint: Callable, **kwargs):
        wrapped = _wrap_rustapi_handler(endpoint, self._rust_mod)
        if hasattr(self._engine, "add_api_route"):
            return self._engine.add_api_route(path, wrapped, **kwargs)
        methods = kwargs.get("methods", ["GET"])
        for m in methods:
            dec = getattr(self._engine, m.lower(), self._engine.get)
            dec(path, **kwargs)(wrapped)

    def __getattr__(self, name: str) -> Any:
        return getattr(self._engine, name)

    def __setattr__(self, name: str, value: Any) -> None:
        if name in ("_engine", "_rust_mod"):
            super().__setattr__(name, value)
        else:
            setattr(self._engine, name, value)

    async def dispatch_request(
        self,
        method: str,
        path: str,
        query_string: str = "",
        headers: Optional[Dict[str, str]] = None,
        body: Union[str, bytes] = "",
    ) -> Tuple[int, str, Dict[str, str]]:
        if hasattr(self._engine, "dispatch_request"):
            return await self._engine.dispatch_request(
                method, path, query_string, headers or {}, body or ""
            )
        raise NotImplementedError("RustAPI engine does not implement dispatch_request.")

    async def __call__(self, scope: Dict[str, Any], receive: Callable, send: Callable) -> None:
        if hasattr(self._engine, "__call__"):
            await self._engine(scope, receive, send)
        else:
            raise NotImplementedError("PyRustAPI engine does not implement ASGI __call__ directly.")


def create_engine(backend: str = "fastapi", **kwargs) -> Any:
    """Factory creating either FastAPIEngine (default) or RustAPIEngine."""
    backend_norm = (backend or "fastapi").strip().lower()
    if backend_norm == "fastapi":
        return FastAPIEngine(**kwargs)
    elif backend_norm in ("pyrustapi", "rustapi"):
        kwargs.pop("max_request_size", None)
        return RustAPIEngine(**kwargs)
    else:
        raise ValueError(
            f"Unknown PyDataUI backend: '{backend}'. Available backends: 'fastapi' (default), 'pyrustapi'."
        )
