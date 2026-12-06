import gzip
import os
import sys
import json
import time
import threading
from collections import deque
from contextlib import contextmanager
import secrets
import inspect
from typing import Callable, Optional, Dict, Any, List, Union, Tuple
from collections.abc import Mapping
from .backend import (
    create_engine,
    _has_running_event_loop,
    _is_notebook_env,
    _normalize_connect_host,
    _port_is_in_use,
    _pick_available_port,
)
from .responses import JSONResponse, HTMLResponse, Response, RedirectResponse, PlainTextResponse, StreamingResponse

from .request import request_context
from .config import AppConfig
from .routing import PageRouter, fs_path_to_route, fs_path_to_routes
from .compiler.renderer import Renderer
from .session import SessionManager, Session
from .api import APIGenerator
from .state import (
    StateMeta,
    StateVarRef,
    _current_session,
    _current_snapshot,
    _current_root_path,
    _emit_partial_binds,
    _structural_state_vars,
    _partial_bind_seq,
)
from .components.base import Component
from .exceptions import AuthenticationThrottledError
from .channels import default_hub, ChannelHub

class App:
    """PyDataUI Application."""

    _active_servers: Dict[Tuple[str, int], 'App'] = {}
    _active_servers_lock = threading.Lock()
    
    def __init__(
        self,
        title: str = 'PyDataUI App',
        description: str = '',
        version: Optional[str] = None,
        debug: bool = False,
        theme: Optional[str] = None,
        palette: str = 'zinc',
        tailwind_config: Optional[Dict[str, Any]] = None,
        custom_css: Optional[str] = None,
        stylesheets: Optional[List[str]] = None,
        scripts: Optional[List[str]] = None,
        head: Optional[Union[str, List[str]]] = None,
        storage: Optional[str] = None,
        backend: Optional[str] = None,
        session_secret: Optional[str] = None,
        session_secret_file: Optional[str] = None,
        session_cookie_max_bytes: Optional[int] = None,
        base_url: Optional[str] = None,
        static_cache_max_age: int = 3600,
        cache_dir: Optional[str] = None,
        cache_url: Optional[str] = None,
        **kwargs
    ):
        from . import __version__
        from .compiler.templates import PALETTES
        from .styling.theme import CURATED_THEMES

        if theme is None:
            _p_norm = str(palette or 'zinc').strip().lower()
            theme = CURATED_THEMES[_p_norm].get('default_mode', 'light') if _p_norm in CURATED_THEMES else 'light'
        elif isinstance(theme, str):
            _t_norm = theme.strip().lower()
            if _t_norm not in ('light', 'dark', 'auto', 'system') and _t_norm in PALETTES:
                if palette == 'zinc':
                    palette = _t_norm
                theme = CURATED_THEMES[_t_norm].get('default_mode', 'light') if _t_norm in CURATED_THEMES else 'light'

        effective_backend = (backend or os.environ.get("PYDATAUI_BACKEND", "fastapi")).lower()
        self.config = AppConfig(
            title=title,
            description=description,
            version=version or __version__,
            debug=debug,
            theme=theme,
            palette=palette,
            tailwind_config=tailwind_config,
            custom_css=custom_css,
            stylesheets=stylesheets,
            scripts=scripts,
            head=head,
            storage=storage,
            backend=effective_backend,
            cache_dir=cache_dir,
            cache_url=cache_url,
            **kwargs
        )
        if storage is not None:
            self.config.storage = storage
        if session_secret is not None:
            self.config.session_secret = session_secret
        if session_secret_file is not None:
            self.config.session_secret_file = session_secret_file
        if session_cookie_max_bytes is not None:
            self.config.session_cookie_max_bytes = int(session_cookie_max_bytes)
        if base_url is not None:
            self.config.base_url = base_url
        if static_cache_max_age is not None:
            self.config.static_cache_max_age = int(static_cache_max_age)
        if cache_dir is not None:
            self.config.cache_dir = cache_dir
        if cache_url is not None:
            self.config.cache_url = cache_url

        self.backend = effective_backend
        docs_url = self.config.docs_url if self.config.docs_url else None
        openapi_url = self.config.openapi_url if self.config.openapi_url else None
        self._engine = create_engine(
            backend=self.backend,
            title=title,
            description=description,
            version=self.config.version,
            docs_url=docs_url,
            openapi_url=openapi_url,
            max_request_size=self.config.max_request_size,
            gzip=self.config.gzip,
            swagger_ui_parameters=self.config.swagger_ui_parameters,
        )
        self.auth = None
        self._page_security = {}
        self._page_router = PageRouter()
        self._renderer = Renderer(self.config)

        from .storage import parse_storage_backend, create_session_store
        backend_type, target = parse_storage_backend(self.config.storage)
        store_kwargs: Dict[str, Any] = {}
        if backend_type == "signed":
            if getattr(self.config, "session_secret_file", None):
                store_kwargs["secret_file"] = self.config.session_secret_file
            max_cookie_bytes = getattr(self.config, "session_cookie_max_bytes", None)
            if max_cookie_bytes:
                store_kwargs["max_cookie_bytes"] = int(max_cookie_bytes)
        session_store = create_session_store(self.config.storage, **store_kwargs)
        if backend_type == "signed":
            if session_secret is not None:
                session_store.set_secret(session_secret)
                self.config.session_secret = session_secret
            else:
                self.config.session_secret = session_store.secret
        if backend_type in ("sqlite", "postgres"):
            # Ensure multi-worker cluster secret continuity:
            # If PYDATAUI_SESSION_SECRET is not in env and session_secret was not explicitly
            # passed to App(...), load or initialize the shared cluster secret from persistent metadata.
            if session_secret is None and "PYDATAUI_SESSION_SECRET" not in os.environ:
                if hasattr(session_store, "get_or_create_cluster_secret"):
                    shared_secret = session_store.get_or_create_cluster_secret()
                    self.config.session_secret = shared_secret

        self._session_manager = SessionManager(secret=self.config.session_secret, max_age=self.config.session_max_age, store=session_store)
        self.channel_hub: ChannelHub = default_hub
        self._boot_id = f"{int(time.time())}_{secrets.token_hex(4)}"
        self._api_generator = APIGenerator(self.config, self)
        self._tunnel = None
        self._public_url: Optional[str] = None
        self._custom_api_routes = []
        self._static_pages: Dict[str, Dict[str, Any]] = {}
        self._static_routes_registered: set = set()
        self._static_tag_invalidations: Dict[str, float] = {}
        self._not_found_handler: Optional[Callable] = None
        self._error_page_handler: Optional[Callable] = None
        self._dir_layouts: Dict[str, Callable] = {}
        self._dir_loading: Dict[str, Callable] = {}
        self._dir_errors: Dict[str, Callable] = {}
        self._route_middlewares: List[Tuple[List[str], Callable]] = []
        self._http_middleware_installed: bool = False
        self._sitemap_providers: List[Callable] = []
        self._robots_provider: Optional[Callable] = None
        self._registered_fastapi_error_handlers: bool = False
        self._image_cache: Dict[Tuple[str, Optional[int], int], Tuple[bytes, str, str]] = {}
        self._admin_models: List[Any] = []
        self._ai_streams: Dict[str, Any] = {}
        self._fragment_handlers: Dict[str, Callable] = {}
        self._static_gzip_cache: Dict[str, bytes] = {}
        self._cron_scheduler: Optional[Any] = None
        self._cron_hooks_installed: bool = False
        self._request_traces: deque = deque(maxlen=50)
        self._inspector_warnings: deque = deque(maxlen=40)
        self._db: Optional[Any] = None
        self._shared_cache: Optional[Any] = None
        self._oauth_states: Dict[str, Tuple[str, float, str]] = {}
        self._init_shared_redis_infrastructure(
            backend_type=backend_type,
            storage=self.config.storage,
            cache_url=getattr(self.config, 'cache_url', None),
        )
        self._setup_internal_routes()
        if getattr(self.config, 'security_headers', False):
            self._ensure_http_middleware_installed()
        static_mounts = dict(self.config.static_dirs or {})
        app_file_env = os.environ.get("PYDATAUI_APP_FILE", "")
        app_static = os.path.join(os.path.dirname(app_file_env), "static") if app_file_env else ""
        if "/static" not in static_mounts:
            if os.path.isfile("static/app.css"):
                static_mounts["/static"] = "static"
            elif app_static and os.path.isfile(os.path.join(app_static, "app.css")):
                static_mounts["/static"] = app_static
        for url_path, dir_path in static_mounts.items():
            self.mount_static(url_path=url_path, directory=dir_path)
        self._register_api_endpoints()
        self.discovered_pages: List[Dict[str, Any]] = []
        if kwargs.get("auto_discover", True):
            try:
                self.discover_pages()
            except Exception:
                pass
        App._active_instance = self

        
    @classmethod
    def get_active_app(cls) -> Optional['App']:
        """Return the most recently created App instance."""
        return getattr(cls, '_active_instance', None)

    @property
    def title(self) -> str:
        """Application title."""
        return self.config.title

    @property
    def routes(self) -> Dict[str, Callable]:
        """Dictionary of registered page path to handler."""
        return {path: route.handler for path, route in self._page_router._routes.items()}

    @property
    def api_routes(self) -> Dict[str, Dict[str, Any]]:
        """Dictionary of registered custom API endpoints."""
        return {path: {'method': method, 'handler': func} for method, path, func in self._custom_api_routes}

    @property
    def fastapi(self) -> Any:
        """Return the underlying FastAPI application instance."""
        if hasattr(self._engine, "app"):
            return self._engine.app
        return self._engine

    def add_middleware(self, middleware_class: Any, **options: Any) -> None:
        """Attach Starlette or FastAPI middleware directly to the underlying application."""
        if hasattr(self._engine, "add_middleware"):
            self._engine.add_middleware(middleware_class, **options)

    def _init_shared_redis_infrastructure(
        self,
        *,
        backend_type: str,
        storage: Any,
        cache_url: Any,
    ) -> None:
        redis_target = cache_url if cache_url is not None else (storage if backend_type == "redis" else None)
        if redis_target is None:
            return
        from .redis_backend import RedisSharedCache
        self._shared_cache = RedisSharedCache(redis_target)
        self.channel_hub = ChannelHub()
        self.channel_hub.bind_redis(redis_target)

    def _resolve_db_url(self) -> str:
        raw = self.config.storage
        if isinstance(raw, str):
            text = raw.strip()
            if text == "sqlite":
                return ".pydataui_storage.db"
            if text.startswith(("sqlite://", "postgres://", "postgresql://", "postgresql+")) or text.endswith(
                (".db", ".sqlite", ".sqlite3")
            ):
                return text
        return ".pydataui_storage.db"

    @property
    def db(self) -> Any:
        """Lazy Database handle backed by configured SQLite or Postgres storage."""
        if self._db is None:
            from .storage import Database
            self._db = Database(self._resolve_db_url())
        return self._db

    def migrate(self, *models: Any) -> Dict[str, Any]:
        """Run idempotent additive schema migrations for one or more ``pdu.Model`` classes."""
        from .db import migrate_models
        return migrate_models(*models, db=self.db)

    def admin(
        self,
        *models: Any,
        prefix: str = "/admin",
        roles: Tuple[str, ...] = ("admin",),
        title: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Mount RBAC + CSRF-protected Admin CRUD & CSV export routes for ``pdu.Model`` classes."""
        from .db import register_admin_routes
        return register_admin_routes(
            self,
            *models,
            prefix=prefix,
            roles=roles,
            db=self.db,
            title=title or f"{self.config.title} Admin",
        )

    def ai_stream(
        self,
        path: str = "/_pdu/ai/chat",
        *,
        public: bool = True,
        roles: Tuple[str, ...] = (),
    ) -> Callable[..., Any]:
        """Register an SSE streaming AI agent handler for ``StreamChat`` components."""
        from .ai import register_ai_stream

        def _decorator(fn: Callable[..., Any]) -> Callable[..., Any]:
            register_ai_stream(self, path=path, handler=fn, public=public, roles=roles)
            return fn

        return _decorator

    def fragment(
        self,
        name: Optional[Union[str, Callable[..., Any]]] = None,
        *,
        id: Optional[str] = None,
    ) -> Callable[..., Any]:
        """Register an isolated Track 2 fragment handler bypassed during full-page rebuilds."""
        def _decorator(fn: Callable[..., Any]) -> Callable[..., Any]:
            fid = id or (name if isinstance(name, str) else None) or fn.__name__

            def _wrapped(*args: Any, **kwargs: Any) -> Any:
                res = fn(*args, **kwargs)
                if isinstance(res, Component) and (id or isinstance(name, str)):
                    res.id = fid
                return res

            self._fragment_handlers[fid] = _wrapped
            return _wrapped

        if callable(name):
            return _decorator(name)
        return _decorator

    def _get_cron_scheduler(self) -> Any:
        if self._cron_scheduler is None:
            from .cron import CronScheduler
            self._cron_scheduler = CronScheduler()
        return self._cron_scheduler

    @property
    def cron_scheduler(self) -> Any:
        """Built-in async background cron scheduler."""
        return self._get_cron_scheduler()

    def _ensure_cron_hooks(self) -> None:
        if self._cron_hooks_installed:
            return
        fastapi_app = self.fastapi
        if not hasattr(fastapi_app, "add_event_handler"):
            return

        async def _start_cron() -> None:
            await self._get_cron_scheduler().start_async()

        async def _stop_cron() -> None:
            if self._cron_scheduler is not None:
                await self._cron_scheduler.stop()

        fastapi_app.add_event_handler("startup", _start_cron)
        fastapi_app.add_event_handler("shutdown", _stop_cron)
        self._cron_hooks_installed = True

    def cron(
        self,
        schedule: Union[int, float, str],
        *,
        name: Optional[str] = None,
        run_on_startup: bool = False,
    ) -> Callable[..., Any]:
        """Register a periodic background job (seconds interval or 5-field UTC cron string)."""
        def _decorator(fn: Callable[..., Any]) -> Callable[..., Any]:
            self._get_cron_scheduler().register(
                fn,
                schedule=schedule,
                name=name,
                run_on_startup=run_on_startup,
            )
            self._ensure_cron_hooks()
            return fn

        return _decorator

    def enable_oauth(
        self,
        *providers: Any,
        auth_manager: Optional[Any] = None,
        allow_registration: bool = False,
    ) -> Any:
        """Enable authentication (if not yet active) and register OAuth2/OIDC providers."""
        if self.auth is None:
            from .auth import AuthManager
            self.setup_auth(auth_manager or AuthManager(), allow_registration=allow_registration)
        for provider in providers:
            self.auth.register_oauth_provider(provider)
        return self.auth

    def issue_magic_link(
        self,
        identifier: str,
        *,
        base_url: Optional[str] = None,
        email: str = "",
        expires_minutes: int = 15,
        roles: Optional[List[str]] = None,
    ) -> str:
        """Create a single-use passwordless login URL (``/_pdu/auth/magic?token=...``)."""
        if self.auth is None:
            raise RuntimeError("Authentication is not configured. Call app.setup_auth(...) first.")
        tok = self.auth.create_magic_link_token(
            identifier,
            email=email,
            expires_minutes=expires_minutes,
            roles=roles,
        )
        root = (base_url or getattr(self.config, "base_url", None) or "").rstrip("/")
        return f"{root}{self.config.internal_prefix}/auth/magic?token={tok}"

    def _record_request_trace(
        self,
        method: str,
        path: str,
        htmx: bool,
        failed: bool,
        started_perf: float,
        session: Any = None,
    ) -> None:
        dur_ms = round((time.perf_counter() - started_perf) * 1000.0, 2)
        now_ts = round(time.time(), 3)
        self._request_traces.append({
            "method": method,
            "path": path,
            "htmx": bool(htmx),
            "status": 500 if failed else 200,
            "duration_ms": dur_ms,
            "timestamp": now_ts,
        })
        slow_thresh = float(getattr(self.config, "slow_handler_warn_ms", 250.0) or 0.0)
        if slow_thresh > 0 and dur_ms >= slow_thresh:
            self._inspector_warnings.append({
                "type": "slow_handler",
                "path": path,
                "duration_ms": dur_ms,
                "threshold_ms": slow_thresh,
                "hint": "Use async I/O or @pdu.background(...) to keep workers non-blocking.",
                "timestamp": now_ts,
            })
        sess_thresh = int(getattr(self.config, "session_warn_bytes", 65536) or 0)
        if session is not None and sess_thresh > 0 and getattr(session, "data", None):
            try:
                approx_bytes = len(json.dumps(session.data, default=str))
            except Exception:
                approx_bytes = 0
            if approx_bytes >= sess_thresh:
                self._inspector_warnings.append({
                    "type": "large_session",
                    "path": path,
                    "session_bytes": approx_bytes,
                    "threshold_bytes": sess_thresh,
                    "hint": "Store large DataFrames/objects in app.db or RedisSharedCache instead of session_state.",
                    "timestamp": now_ts,
                })

    @staticmethod
    def _match_route_pattern(path: str, patterns: List[str]) -> bool:
        from fnmatch import fnmatch
        import re as _re
        clean_path = path.split("?", 1)[0] or "/"
        for raw_pat in patterns:
            pat = str(raw_pat or "*").strip()
            if pat in ("*", "/*", "/**", "/:path*"):
                return True
            norm_pat = _re.sub(r"/:[A-Za-z0-9_]+\*", "/*", pat)
            if norm_pat.endswith("/**"):
                prefix = norm_pat[:-3].rstrip("/") or "/"
                if clean_path == prefix or clean_path.startswith(prefix.rstrip("/") + "/"):
                    return True
            if norm_pat.endswith("/*"):
                prefix = norm_pat[:-2].rstrip("/")
                if prefix and (clean_path == prefix or clean_path.startswith(prefix + "/")):
                    return True
            if fnmatch(clean_path, norm_pat):
                return True
        return False

    def _apply_security_headers(self, response: Any) -> Any:
        cfg = getattr(self.config, "security_headers", False)
        if not cfg or not hasattr(response, "headers"):
            return response
        defaults = {
            "X-Content-Type-Options": "nosniff",
            "Referrer-Policy": "strict-origin-when-cross-origin",
            "X-Frame-Options": "SAMEORIGIN",
        }
        headers_to_set = dict(defaults)
        if isinstance(cfg, dict):
            headers_to_set.update({str(k): str(v) for k, v in cfg.items()})
        for hk, hv in headers_to_set.items():
            if hk not in response.headers:
                response.headers[hk] = hv
        return response

    def _ensure_http_middleware_installed(self) -> None:
        if self._http_middleware_installed or not hasattr(self.fastapi, "middleware"):
            return
        self._http_middleware_installed = True

        @self.fastapi.middleware("http")
        async def _pdu_route_middleware_dispatch(request, call_next):
            path = str(getattr(getattr(request, "url", None), "path", None) or (getattr(request, "scope", {}) or {}).get("path", "/"))
            matched = [fn for matchers, fn in self._route_middlewares if self._match_route_pattern(path, matchers)]

            async def _dispatch(idx: int, req):
                if idx >= len(matched):
                    return await call_next(req)
                mw_fn = matched[idx]
                async def _next(next_req=None):
                    return await _dispatch(idx + 1, next_req if next_req is not None else req)
                sig = inspect.signature(mw_fn)
                if len(sig.parameters) >= 2:
                    res = mw_fn(req, _next)
                else:
                    res = mw_fn(req)
                res = await res if inspect.isawaitable(res) else res
                if res is not None:
                    return res
                return await _next(req)

            if matched:
                with self._request_context(request_context(request, self)):
                    response = await _dispatch(0, request)
            else:
                response = await call_next(request)
            return self._apply_security_headers(response)

    def route_middleware(self, matcher: Optional[Union[str, List[str], Tuple[str, ...]]] = None) -> Callable:
        """Register route middleware with optional URL glob matchers (Next.js ``middleware.ts`` equivalent)."""
        if matcher is None:
            matchers = ["/*"]
        elif isinstance(matcher, str):
            matchers = [matcher]
        else:
            matchers = [str(m) for m in matcher]

        def decorator(func: Callable) -> Callable:
            self._route_middlewares.append((matchers, func))
            self._ensure_http_middleware_installed()
            return func
        return decorator

    def sitemap(self, func: Callable) -> Callable:
        """Decorator registering a dynamic ``/sitemap.xml`` URL provider."""
        self._sitemap_providers.append(func)
        return func

    def robots(self, func: Callable) -> Callable:
        """Decorator registering a dynamic ``/robots.txt`` provider."""
        self._robots_provider = func
        return func

    def include_router(self, router: Any, **options: Any) -> None:
        """Mount a FastAPI APIRouter directly onto the application."""
        if hasattr(self._engine, "include_router"):
            self._engine.include_router(router, **options)

    @property
    def asgi_app(self) -> Any:
        """Return the underlying ASGI application."""
        if hasattr(self._engine, "app"):
            return self._engine.app
        return self._engine

    async def __call__(self, scope: Dict[str, Any], receive: Callable, send: Callable) -> None:
        """Allow PyDataUI App to be directly invoked as an ASGI application."""
        asgi = self.asgi_app
        await asgi(scope, receive, send)

    def mount_to(self, parent_app: Any, path: str = "/ui") -> None:
        """Mount this PyDataUI app onto an existing FastAPI or Starlette application."""
        from .mount import mount
        mount(parent_app, self, path=path)

    def mount_static(
        self,
        url_path: str = "/static",
        directory: str = "static",
        *,
        name: Optional[str] = None,
        html: bool = False,
    ) -> None:
        """Mount a static assets directory using FastAPI / Starlette ``StaticFiles``."""
        clean_url = "/" + url_path.strip("/")
        if self.config.static_dirs is None:
            self.config.static_dirs = {}
        self.config.static_dirs[clean_url] = directory
        if hasattr(self._engine, "mount_static"):
            self._engine.mount_static(url_path=clean_url, directory=directory, name=name, html=html)
        elif hasattr(self.fastapi, "mount"):
            from starlette.staticfiles import StaticFiles
            route_name = name or f"static_{clean_url.strip('/').replace('/', '_') or 'root'}"
            self.fastapi.mount(clean_url, StaticFiles(directory=directory, html=html, check_dir=False), name=route_name)

    def not_found(self, func: Callable) -> Callable:
        """Register a custom HTML 404 Not Found page handler (Next.js ``not-found`` equivalent)."""
        self._not_found_handler = func
        self._ensure_error_handlers()
        return func

    def error_page(self, func: Callable) -> Callable:
        """Register a custom HTML 500 / route error boundary handler (Next.js ``error`` equivalent)."""
        self._error_page_handler = func
        self._ensure_error_handlers()
        return func

    def _ensure_error_handlers(self) -> None:
        if self._registered_fastapi_error_handlers:
            return
        fastapi_app = getattr(self, "fastapi", None)
        if fastapi_app is None or not hasattr(fastapi_app, "add_exception_handler"):
            return
        self._registered_fastapi_error_handlers = True

        async def _handle_404(request, exc):
            path = str(getattr(getattr(request, "url", None), "path", "/") or "/")
            accept = str((getattr(request, "headers", {}) or {}).get("accept", "")).lower()
            if (
                path.startswith(self.config.api_prefix)
                or path.startswith(self.config.internal_prefix)
                or ("application/json" in accept and "text/html" not in accept)
            ):
                return JSONResponse({"detail": getattr(exc, "detail", "Not Found")}, status_code=404)
            handler = self._not_found_handler
            if handler is None:
                return JSONResponse({"detail": "Not Found"}, status_code=404)
            req = request_context(request, self)
            session = self._get_session(req)
            html_out = await self._render_custom_boundary(handler, req, session, exc=exc, default_title="404 - Not Found")
            return HTMLResponse(html_out, status_code=404, headers={"Cache-Control": "no-store"})

        async def _handle_500(request, exc):
            path = str(getattr(getattr(request, "url", None), "path", "/") or "/")
            accept = str((getattr(request, "headers", {}) or {}).get("accept", "")).lower()
            if (
                path.startswith(self.config.api_prefix)
                or path.startswith(self.config.internal_prefix)
                or ("application/json" in accept and "text/html" not in accept)
            ):
                return JSONResponse({"detail": "Internal Server Error"}, status_code=500)
            handler = self._error_page_handler
            if handler is None:
                return PlainTextResponse("Internal Server Error", status_code=500)
            req = request_context(request, self)
            session = self._get_session(req)
            html_out = await self._render_custom_boundary(handler, req, session, exc=exc, default_title="500 - Server Error")
            return HTMLResponse(html_out, status_code=500, headers={"Cache-Control": "no-store"})

        fastapi_app.add_exception_handler(404, _handle_404)
        fastapi_app.add_exception_handler(500, _handle_500)

    async def _render_custom_boundary(
        self,
        handler: Callable,
        request: Any,
        session: Session,
        *,
        exc: Any = None,
        default_title: str = "Error",
    ) -> str:
        from .dx import _ContainerContext, _ProceduralPageLayout, _page_config, _resolve_theme_css, _sidebar_components
        snapshot = self._build_state_snapshot(session)
        page_components: List[Component] = []
        tok_sess = _current_session.set(session)
        tok_snap = _current_snapshot.set(snapshot)
        try:
            with _ContainerContext(page_components):
                res = await self._invoke_callable(handler, request, extra={"error": exc, "exc": exc})
            if res is None and page_components:
                res = _ProceduralPageLayout(
                    sidebar_components=_sidebar_components,
                    main_components=page_components,
                    is_wide=(_page_config.get("layout") == "wide"),
                    theme_css=_resolve_theme_css(_page_config.get("theme", "zinc")),
                )
            elif not isinstance(res, Component):
                res = Component(str(res)) if res is not None else Component("")
            is_htmx = self._is_partial_htmx_request(request)
            if is_htmx:
                return self._renderer.render_fragment(lambda: res, snapshot)
            return self._renderer.render_page(lambda: res, snapshot, title=default_title)
        finally:
            _current_snapshot.reset(tok_snap)
            _current_session.reset(tok_sess)

    def discover_pages(self, pages_dir: str = "pages", base_path: str = "") -> List[Dict[str, Any]]:
        """Auto-discover and register pages from a directory (e.g. 'pages/').

        Supports numbered filenames (e.g. '01_dashboard.py'), Next.js-style
        ``[slug].py`` / ``[...catchall].py`` dynamic routes, nested ``_layout.py``
        inheritance, and ``not_found.py`` / ``error.py`` boundary handlers.
        """
        import importlib.util
        import re
        from pathlib import Path

        dir_path = Path(pages_dir)
        if not dir_path.is_absolute():
            candidates = [Path.cwd() / pages_dir]
            app_file = os.environ.get("PYDATAUI_APP_FILE")
            if app_file:
                candidates.insert(0, Path(app_file).parent / pages_dir)

            found = None
            for cand in candidates:
                if cand.is_dir():
                    found = cand
                    break
            if not found:
                return []
            dir_path = found

        def _should_skip(rel_parts: Tuple[str, ...]) -> bool:
            for idx, part in enumerate(rel_parts):
                if part == "__pycache__" or part.startswith("."):
                    return True
                is_last = (idx == len(rel_parts) - 1)
                if part.startswith("_") and not (is_last and part == "_layout.py"):
                    return True
            return False

        all_py = sorted(
            [p for p in dir_path.rglob("*.py") if not _should_skip(p.relative_to(dir_path).parts)],
            key=lambda p: (
                len(p.relative_to(dir_path).parts),
                0 if p.name == "_layout.py" else (
                    1 if p.name in ("loading.py", "error.py", "500.py", "not_found.py", "not-found.py", "404.py", "middleware.py") else 2
                ),
                str(p),
            ),
        )
        discovered_by_path: Dict[str, Dict[str, Any]] = {}
        already_registered_files = set()
        for r in self._page_router._routes.values():
            try:
                unwrapped = inspect.unwrap(r.handler)
                src_f = getattr(getattr(unwrapped, "__code__", None), "co_filename", None) or inspect.getsourcefile(unwrapped)
                if src_f:
                    already_registered_files.add(os.path.realpath(src_f))
            except Exception:
                pass

        for p in all_py:
            rel = p.relative_to(dir_path)
            rel_parts = rel.parts
            stem = p.stem
            p_real = os.path.realpath(str(p))

            # Handle special files: _layout.py, loading.py, middleware.py, not_found.py / 404.py, error.py / 500.py
            is_special_layout = (p.name == "_layout.py")
            is_special_loading = (p.name == "loading.py")
            is_middleware_file = (p.name == "middleware.py" and rel.parent.as_posix() == ".")
            is_not_found = (p.name in ("not_found.py", "not-found.py", "404.py"))
            is_error_file = (p.name in ("error.py", "500.py"))

            if not (is_special_layout or is_special_loading or is_middleware_file or is_not_found or is_error_file) and p_real in already_registered_files:
                continue

            mod_name = f"_pdu_page_{'_'.join(rel.with_suffix('').parts)}_{id(self)}"
            spec = importlib.util.spec_from_file_location(mod_name, str(p))
            if spec is None or spec.loader is None:
                continue
            before_routes = dict(self._page_router._routes)
            mod = importlib.util.module_from_spec(spec)
            try:
                spec.loader.exec_module(mod)
            except Exception as e:
                import logging
                logging.getLogger("pydataui").error(f"Failed to load page module {p}: {e}")
                continue
            already_registered_files.add(p_real)

            if is_special_layout:
                lfn = next((getattr(mod, c) for c in ("layout", "render", "view") if hasattr(mod, c) and callable(getattr(mod, c))), None)
                if lfn is not None:
                    self._dir_layouts[rel.parent.as_posix()] = lfn
                continue

            if is_special_loading:
                load_fn = next((getattr(mod, c) for c in ("loading", "render", "view") if hasattr(mod, c) and callable(getattr(mod, c))), None)
                if load_fn is not None:
                    self._dir_loading[rel.parent.as_posix()] = load_fn
                continue

            if is_middleware_file:
                mw_fn = next((getattr(mod, c) for c in ("middleware", "proxy") if hasattr(mod, c) and callable(getattr(mod, c))), None)
                if mw_fn is not None and not any(fn is mw_fn for _, fn in self._route_middlewares):
                    mw_matcher = getattr(mod, "MATCHER", getattr(mod, "matcher", None))
                    self.route_middleware(matcher=mw_matcher)(mw_fn)
                continue

            if is_not_found:
                nfn = next((getattr(mod, c) for c in ("not_found", "page", "render", "view") if hasattr(mod, c) and callable(getattr(mod, c))), None)
                if nfn is not None:
                    self.not_found(nfn)
                continue

            if is_error_file:
                efn = next((getattr(mod, c) for c in ("error_page", "error", "page", "render", "view") if hasattr(mod, c) and callable(getattr(mod, c))), None)
                if efn is not None:
                    self._dir_errors[rel.parent.as_posix()] = efn
                    if rel.parent.as_posix() == ".":
                        self.error_page(efn)
                continue

            route_urls, order, opt_param = fs_path_to_routes(rel_parts)
            rel_path = route_urls[-1]
            resolved_urls = [
                (f"{base_path.rstrip('/')}{ru}".replace("//", "/") if base_path else ru)
                for ru in route_urls
            ]
            path = resolved_urls[0]
            raw_slug = stem
            m_num = re.match(r"^(\d+)[_-]?(.*)$", raw_slug)
            if m_num:
                raw_slug = m_num.group(2)
            default_title = raw_slug.replace('_', ' ').replace('-', ' ').strip('[]').title()

            # Build ancestor directory layout chain (outermost -> innermost) and nearest loading.py / error.py
            dir_chain: List[Callable] = []
            nearest_loading: Optional[Callable] = None
            nearest_error: Optional[Callable] = None
            cur_parent = rel.parent
            ancestors = []
            while True:
                ancestors.append(cur_parent.as_posix())
                if cur_parent.as_posix() == ".":
                    break
                cur_parent = cur_parent.parent
            for anc in reversed(ancestors):
                if anc in self._dir_layouts:
                    dir_chain.append(self._dir_layouts[anc])
                if anc in self._dir_loading:
                    nearest_loading = self._dir_loading[anc]
                if anc in self._dir_errors:
                    nearest_error = self._dir_errors[anc]

            added_paths = [
                k for k, r in self._page_router._routes.items()
                if r is not before_routes.get(k)
            ]
            if added_paths:
                first_path = added_paths[0]
                route_obj = self._page_router.get_page(first_path)
                if route_obj is not None:
                    if dir_chain and route_obj.layout is None:
                        route_obj.layout = list(dir_chain)
                    if nearest_error is not None and route_obj.error_handler is None:
                        route_obj.error_handler = nearest_error
                discovered_by_path[first_path] = {
                    'path': first_path,
                    'title': getattr(route_obj, 'title', None) or getattr(mod, 'TITLE', getattr(mod, 'title', default_title)),
                    'icon': getattr(mod, 'ICON', getattr(mod, 'icon', 'file-text')),
                    'order': order,
                    'file': str(p),
                    'handler': getattr(route_obj, 'handler', None),
                }
                continue

            handler = None
            for candidate in ('page', 'render', 'view', 'layout', 'app_page', raw_slug.lower(), raw_slug.replace('-', '_').lower()):
                if hasattr(mod, candidate) and callable(getattr(mod, candidate)):
                    handler = getattr(mod, candidate)
                    break

            if handler is None:
                for attr_name in dir(mod):
                    if attr_name.startswith('_'):
                        continue
                    attr = getattr(mod, attr_name)
                    if callable(attr) and getattr(attr, '__module__', None) == mod_name:
                        handler = attr
                        break

            if handler is None:
                continue

            title = getattr(mod, 'TITLE', getattr(mod, 'title', default_title))
            icon = getattr(mod, 'ICON', getattr(mod, 'icon', 'file-text'))
            public = getattr(mod, 'PUBLIC', getattr(mod, 'public', False))
            roles = getattr(mod, 'ROLES', getattr(mod, 'roles', ()))
            explicit_layout = getattr(mod, 'LAYOUT', getattr(mod, 'layout', None))
            combined_layout: Any = explicit_layout
            if dir_chain:
                combined_layout = dir_chain + ([explicit_layout] if explicit_layout else [])

            reg_handler = handler
            want_stream_page = bool(nearest_loading is not None)
            if nearest_loading is not None:
                from functools import wraps
                def _make_loading_wrapper(target_fn: Callable, fb_fn: Callable) -> Callable:
                    @wraps(target_fn)
                    def _wrapped(**kws):
                        from .dx import suspense, _ContainerContext
                        from .components.layout import Box
                        fb_items: List[Component] = []
                        with _ContainerContext(fb_items):
                            fb_res = fb_fn()
                        if fb_res is None:
                            fb_comp = fb_items[0] if len(fb_items) == 1 else Box(*fb_items)
                        else:
                            fb_comp = fb_res if isinstance(fb_res, Component) else Component(str(fb_res))
                        return suspense(lambda: target_fn(**kws), fallback=fb_comp)
                    return _wrapped
                reg_handler = _make_loading_wrapper(handler, nearest_loading)

            for idx_u, reg_url in enumerate(resolved_urls):
                base_opt_param = opt_param if (opt_param and idx_u == 0) else None
                self.page(
                    reg_url,
                    title=title,
                    layout=combined_layout,
                    public=public,
                    roles=roles,
                    stream=want_stream_page,
                    error_handler=nearest_error,
                    optional_catchall_param=base_opt_param,
                )(reg_handler)
            discovered_by_path[path] = {
                'path': path,
                'title': title,
                'icon': icon,
                'order': order,
                'file': str(p),
                'handler': handler
            }

        discovered = list(discovered_by_path.values())
        discovered.sort(key=lambda x: (x['order'], x['title']))
        self.discovered_pages = discovered
        return discovered


    def page(
        self,
        path: str,
        title: Optional[str] = None,
        layout: Optional[Any] = None,
        *,
        public: bool = False,
        roles=(),
        stream: bool = False,
        metadata: Optional[Callable] = None,
        cache_shell: Union[bool, int] = False,
        locales: Optional[List[str]] = None,
        error_handler: Optional[Callable] = None,
        optional_catchall_param: Optional[str] = None,
    ):
        """Decorator to register a page route."""
        def decorator(func: Callable):
            self._page_security[path] = (public or path == "/login", tuple(roles))
            self._page_router.add_page(
                path,
                func,
                title=title,
                layout=layout,
                stream=stream,
                metadata=metadata,
                cache_shell=cache_shell,
                locales=locales,
                error_handler=error_handler,
                optional_catchall_param=optional_catchall_param,
            )
            self._register_page_route(path)
            return func
        return decorator

    def static_page(self, path: str, title: Optional[str] = None, description: str = "",
                    og_image: Optional[str] = None, canonical: Optional[str] = None,
                    sitemap: bool = True, cache_max_age: Optional[int] = None,
                    revalidate: Union[bool, int, float] = False,
                    tags: Optional[Union[str, List[str], Tuple[str, ...]]] = None,
                    static_params: Optional[Any] = None, **kwargs) -> Callable:
        """Register a pre-rendered, cacheable HTML page with OpenGraph tags, ISR tags, and Draft Mode support.

        ``revalidate=True`` re-renders on every request while honoring ``ETag`` /
        ``If-None-Match``. Passing a positive number (e.g. ``revalidate=60``) enables
        time-based Incremental Static Regeneration (ISR) with ``stale-while-revalidate``.
        Pass ``tags=[...]`` to invalidate pages programmatically via ``revalidate_tag(...)``.
        Pass ``static_params=[{"slug": ...}]`` (or a callable) to enumerate dynamic routes for
        ``/sitemap.xml`` and ``export_static()`` (Next.js ``generateStaticParams`` equivalent).
        """
        norm_tags = [tags] if isinstance(tags, str) else list(tags or ())
        def decorator(func: Callable):
            self._static_pages[path] = {
                'handler': func,
                'title': title,
                'description': description,
                'og_image': og_image,
                'canonical': canonical,
                'sitemap': sitemap,
                'cache_max_age': cache_max_age,
                'revalidate': revalidate,
                'tags': [str(t) for t in norm_tags],
                'static_params': static_params,
                'variants': {},
                'registered_at': time.time(),
                'rendered_at': 0.0,
                'html': None,
                'etag': None,
                'kwargs': kwargs,
            }
            if path not in self._static_routes_registered:
                self._register_static_page_route(path)
                self._static_routes_registered.add(path)
            return func
        return decorator

    def _register_static_page_route(self, path: str) -> None:
        @self._engine.get(path)
        def static_page_handler(request):
            return self._serve_static_page(request, path)

    def _absolute_url(self, request: Any, url: Optional[str]) -> Optional[str]:
        if not url:
            return None
        if '://' in url:
            return url
        configured = getattr(self.config, 'base_url', None)
        if configured:
            base = str(configured).rstrip('/')
        else:
            try:
                headers = getattr(request, 'headers', {}) or {}
                proto = headers.get('x-forwarded-proto') or getattr(getattr(request, 'url', None), 'scheme', 'http')
                host = headers.get('x-forwarded-host') or headers.get('host')
                if not host:
                    host = getattr(getattr(request, 'url', None), 'netloc', '')
                base = f'{proto}://{host}'.rstrip('/') if host else str(request.base_url).rstrip('/')
                root_path = (self.config.root_path or '').rstrip('/')
                if root_path:
                    base += root_path
            except Exception:
                base = ''
        return base + url if base and url.startswith('/') else url

    def _resolve_cache_dir(self) -> Optional[str]:
        raw = getattr(self.config, 'cache_dir', None) or os.environ.get('PYDATAUI_CACHE_DIR')
        return os.path.abspath(str(raw)) if raw else None

    @staticmethod
    def _write_cache_atomic(file_path: str, payload: bytes) -> None:
        parent = os.path.dirname(file_path)
        if parent:
            os.makedirs(parent, exist_ok=True)
        tmp_path = f"{file_path}.{os.getpid()}.{secrets.token_hex(4)}.tmp"
        try:
            with open(tmp_path, 'wb') as f:
                f.write(payload)
            os.replace(tmp_path, file_path)
        except Exception:
            try:
                if os.path.exists(tmp_path):
                    os.remove(tmp_path)
            except Exception:
                pass

    def _shared_cache_path(self, namespace: str, filename: str) -> Optional[str]:
        cache_dir = self._resolve_cache_dir()
        if not cache_dir:
            return None
        return os.path.join(cache_dir, namespace, filename)

    def _draft_token(self) -> str:
        import hmac
        import hashlib
        sec = str(getattr(self.config, 'session_secret', '') or '').encode('utf-8')
        return hmac.new(sec, b'pdu-draft-mode-v1', hashlib.sha256).hexdigest()

    def enable_draft_mode_headers(self) -> Dict[str, str]:
        """Return ``Set-Cookie`` header enabling signed Draft / CMS Preview Mode."""
        return {'Set-Cookie': f'pdu-draft={self._draft_token()}; Path=/; HttpOnly; SameSite=Lax'}

    def disable_draft_mode_headers(self) -> Dict[str, str]:
        """Return ``Set-Cookie`` header disabling Draft / CMS Preview Mode."""
        return {'Set-Cookie': 'pdu-draft=; Path=/; HttpOnly; SameSite=Lax; Max-Age=0'}

    def _is_draft_request(self, request: Any) -> bool:
        from .state import _current_draft_mode
        if _current_draft_mode.get():
            return True
        cookies = getattr(request, 'cookies', None) or {}
        tok = cookies.get('pdu-draft', '')
        if not tok:
            raw_cookie = str((getattr(request, 'headers', {}) or {}).get('cookie') or '')
            for part in raw_cookie.split(';'):
                part = part.strip()
                if part.startswith('pdu-draft='):
                    tok = part.split('=', 1)[1].strip()
                    break
        return bool(tok and secrets.compare_digest(str(tok), self._draft_token()))

    def revalidate_path(self, path: str) -> bool:
        """Purge cached static/ISR HTML for ``path`` across in-memory, disk, and Redis caches."""
        import hashlib
        clean = '/' + path.lstrip('/') if path != '/' else '/'
        now = time.time()
        record = self._static_pages.get(clean)
        found = record is not None
        if record is not None:
            record['html'] = None
            record['etag'] = None
            record['rendered_at'] = 0.0
        path_hash = hashlib.sha256(clean.encode('utf-8')).hexdigest()[:32]
        self._static_tag_invalidations[f'__path__:{clean}'] = now
        cache_file = self._shared_cache_path('isr', f"{path_hash}.json")
        if cache_file and os.path.isfile(cache_file):
            try:
                os.remove(cache_file)
                found = True
            except Exception:
                pass
        stamp_file = self._shared_cache_path('isr', f"path_{path_hash}.txt")
        if stamp_file:
            self._write_cache_atomic(stamp_file, str(now).encode('utf-8'))
        if self._shared_cache is not None:
            if self._shared_cache.delete(f"isr:page:{path_hash}"):
                found = True
            self._shared_cache.set_json(f"isr:path_inval:{path_hash}", {"ts": now}, ttl=86400)
        return found

    def revalidate_tag(self, tag: str) -> int:
        """Invalidate all ``@static_page(..., tags=[...])`` entries matching ``tag`` across workers."""
        import hashlib
        now = time.time()
        tag_str = str(tag)
        self._static_tag_invalidations[tag_str] = now
        tag_hash = hashlib.sha256(tag_str.encode('utf-8')).hexdigest()[:32]
        stamp_file = self._shared_cache_path('isr', f"tag_{tag_hash}.txt")
        if stamp_file:
            self._write_cache_atomic(stamp_file, str(now).encode('utf-8'))
        if self._shared_cache is not None:
            self._shared_cache.set_json(f"isr:tag_inval:{tag_hash}", {"ts": now}, ttl=86400)
        cleared = 0
        for p, rec in self._static_pages.items():
            if tag_str in (rec.get('tags') or ()):
                self.revalidate_path(p)
                cleared += 1
        return cleared

    def _latest_invalidation_time(self, path: str, tags: List[str]) -> float:
        import hashlib
        latest = float(self._static_tag_invalidations.get(f'__path__:{path}', 0.0))
        for t in tags:
            latest = max(latest, float(self._static_tag_invalidations.get(t, 0.0)))
        path_hash = hashlib.sha256(path.encode('utf-8')).hexdigest()[:32]
        cache_dir = self._resolve_cache_dir()
        if cache_dir:
            files = [self._shared_cache_path('isr', f"path_{path_hash}.txt")] + [
                self._shared_cache_path('isr', f"tag_{hashlib.sha256(t.encode('utf-8')).hexdigest()[:32]}.txt")
                for t in tags
            ]
            for fpath in files:
                if fpath and os.path.isfile(fpath):
                    try:
                        with open(fpath, 'r', encoding='utf-8') as f:
                            latest = max(latest, float(f.read().strip() or '0'))
                    except Exception:
                        pass
        if self._shared_cache is not None:
            redis_keys = [f"isr:path_inval:{path_hash}"] + [
                f"isr:tag_inval:{hashlib.sha256(t.encode('utf-8')).hexdigest()[:32]}"
                for t in tags
            ]
            for rkey in redis_keys:
                doc = self._shared_cache.get_json(rkey)
                if isinstance(doc, dict) and doc.get("ts") is not None:
                    try:
                        latest = max(latest, float(doc["ts"]))
                    except (TypeError, ValueError):
                        pass
        return latest

    @staticmethod
    def _apply_isr_payload(record: Dict[str, Any], data: Any, cur_rendered: float, inval_at: float) -> float:
        if not isinstance(data, dict):
            return cur_rendered
        try:
            remote_ts = float(data.get('rendered_at', 0.0))
        except (TypeError, ValueError):
            return cur_rendered
        if (
            isinstance(data.get('html'), str)
            and isinstance(data.get('etag'), str)
            and remote_ts > cur_rendered
            and remote_ts > inval_at
        ):
            record['html'] = data['html']
            record['etag'] = data['etag']
            record['rendered_at'] = remote_ts
            return remote_ts
        return cur_rendered

    def _read_shared_isr(self, path: str, record: Dict[str, Any]) -> None:
        import hashlib
        tags = list(record.get('tags') or ())
        inval_at = self._latest_invalidation_time(path, tags)
        cur_rendered = float(record.get('rendered_at', 0.0))
        if cur_rendered > 0.0 and inval_at >= cur_rendered:
            record['html'] = None
            record['etag'] = None
            record['rendered_at'] = 0.0
            cur_rendered = 0.0
        path_hash = hashlib.sha256(path.encode('utf-8')).hexdigest()[:32]
        if self._shared_cache is not None:
            rdata = self._shared_cache.get_json(f"isr:page:{path_hash}")
            cur_rendered = self._apply_isr_payload(record, rdata, cur_rendered, inval_at)
        cache_file = self._shared_cache_path('isr', f"{path_hash}.json")
        if cache_file and os.path.isfile(cache_file):
            try:
                with open(cache_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                self._apply_isr_payload(record, data, cur_rendered, inval_at)
            except Exception:
                pass

    def _write_shared_isr(self, path: str, record: Dict[str, Any]) -> None:
        import hashlib
        path_hash = hashlib.sha256(path.encode('utf-8')).hexdigest()[:32]
        doc = {
            'html': record['html'],
            'etag': record['etag'],
            'rendered_at': record['rendered_at'],
            'tags': list(record.get('tags') or ()),
        }
        if self._shared_cache is not None:
            try:
                ttl = max(60, int(record.get('revalidate') or 3600))
            except (TypeError, ValueError):
                ttl = 3600
            self._shared_cache.set_json(f"isr:page:{path_hash}", doc, ttl=ttl)
        cache_file = self._shared_cache_path('isr', f"{path_hash}.json")
        if not cache_file:
            return
        try:
            self._write_cache_atomic(cache_file, json.dumps(doc).encode('utf-8'))
        except Exception:
            pass

    def _read_shared_image(self, disk_key: str) -> Optional[Tuple[bytes, str, str]]:
        if self._shared_cache is not None:
            rcached = self._shared_cache.get_image(disk_key)
            if rcached is not None:
                return rcached
        meta_file = self._shared_cache_path('images', f"{disk_key}.meta.json")
        bin_file = self._shared_cache_path('images', f"{disk_key}.bin")
        if not meta_file or not bin_file or not os.path.isfile(meta_file) or not os.path.isfile(bin_file):
            return None
        try:
            with open(meta_file, 'r', encoding='utf-8') as mf:
                meta = json.load(mf)
            with open(bin_file, 'rb') as bf:
                payload = bf.read()
            if isinstance(meta.get('mime'), str) and isinstance(meta.get('etag'), str):
                return (payload, meta['mime'], meta['etag'])
        except Exception:
            pass
        return None

    def _write_shared_image(self, disk_key: str, payload: bytes, mime: str, etag: str) -> None:
        if self._shared_cache is not None:
            self._shared_cache.set_image(disk_key, payload, mime, etag)
        meta_file = self._shared_cache_path('images', f"{disk_key}.meta.json")
        bin_file = self._shared_cache_path('images', f"{disk_key}.bin")
        if not meta_file or not bin_file:
            return
        try:
            self._write_cache_atomic(bin_file, payload)
            self._write_cache_atomic(meta_file, json.dumps({'mime': mime, 'etag': etag}).encode('utf-8'))
        except Exception:
            pass

    def _serve_static_page(self, request: Any, path: str) -> Any:
        import hashlib
        import html as html_module
        from .state import _current_draft_mode
        base_record = self._static_pages.get(path)
        if base_record is None:
            return PlainTextResponse('Page not found', status_code=404)
        actual_path = str(getattr(getattr(request, 'url', None), 'path', path) or path) if '{' in path else path
        if '{' in path:
            variants = base_record.setdefault('variants', {})
            record = variants.setdefault(actual_path, {
                'html': None, 'etag': None, 'rendered_at': 0.0,
                'tags': base_record.get('tags', []),
            })
        else:
            record = base_record
        is_draft = self._is_draft_request(request)
        revalidate_cfg = base_record.get('revalidate', False)
        is_isr_ttl = (
            not isinstance(revalidate_cfg, bool)
            and isinstance(revalidate_cfg, (int, float))
            and float(revalidate_cfg) > 0
        )
        always_revalidate = revalidate_cfg is True
        if not is_draft and not always_revalidate:
            self._read_shared_isr(actual_path, record)
        isr_expired = is_isr_ttl and ((time.time() - float(record.get('rendered_at', 0.0))) >= float(revalidate_cfg))
        if is_draft or record.get('html') is None or always_revalidate or isr_expired:
            with self._request_context(request):
                tok_draft = _current_draft_mode.set(is_draft)
                try:
                    component = self._invoke_callable_sync(base_record['handler'], request)
                finally:
                    _current_draft_mode.reset(tok_draft)

                page_title = base_record.get('title') or self.config.title
                canonical = self._absolute_url(request, base_record.get('canonical') or actual_path)
                og_image = self._absolute_url(request, base_record.get('og_image'))
                description = base_record.get('description') or self.config.description or ''
                tags = []
                if description:
                    tags.append(f'<meta name="description" content="{html_module.escape(description, quote=True)}" />')
                    tags.append(f'<meta property="og:description" content="{html_module.escape(description, quote=True)}" />')
                tags.append(f'<meta property="og:title" content="{html_module.escape(str(page_title), quote=True)}" />')
                tags.append('<meta property="og:type" content="website" />')
                if og_image:
                    tags.append(f'<meta property="og:image" content="{html_module.escape(og_image, quote=True)}" />')
                    tags.append('<meta name="twitter:card" content="summary_large_image" />')
                if canonical:
                    tags.append(f'<meta property="og:url" content="{html_module.escape(canonical, quote=True)}" />')
                    tags.append(f'<link rel="canonical" href="{html_module.escape(canonical, quote=True)}" />')
                rendered = self._renderer.render_page(
                    lambda: component,
                    {},
                    title=page_title,
                    head_extra='\n'.join(tags),
                )
            if is_draft:
                return HTMLResponse(rendered, headers={'Cache-Control': 'no-store', 'X-PyDataUI-Draft': '1'})
            record['html'] = rendered
            record['rendered_at'] = time.time()
            # Component ids are regenerated per render; normalize them so ETags stay
            # stable when revalidate=True re-renders identical content.
            import re as _re
            etag_basis = _re.sub(r'(id="|#)pdu-[A-Za-z0-9_-]+', r'\1pdu-id', rendered)
            record['etag'] = hashlib.sha256(etag_basis.encode('utf-8')).hexdigest()[:32]
            if not always_revalidate:
                self._write_shared_isr(actual_path, record)

        etag = record['etag']
        max_age = base_record.get('cache_max_age')
        if max_age is None:
            max_age = int(revalidate_cfg) if is_isr_ttl else getattr(self.config, 'static_cache_max_age', 3600)
        max_age = int(max_age)
        if max_age <= 0 and not always_revalidate and not is_isr_ttl:
            cache_control = 'no-store'
        elif is_isr_ttl:
            cache_control = f'public, max-age={max(0, max_age)}, stale-while-revalidate={max(1, max_age * 2)}'
        else:
            cache_control = f'public, max-age={max(0, max_age)}'
            if always_revalidate:
                cache_control += ', must-revalidate'
        headers = {'ETag': f'"{etag}"', 'Cache-Control': cache_control}
        request_headers = getattr(request, 'headers', {}) or {}
        if_none_match = request_headers.get('if-none-match') or request_headers.get('If-None-Match') or ''
        if etag and etag in str(if_none_match):
            return Response(status_code=304, headers=headers)
        return HTMLResponse(record['html'], headers=headers)

    @staticmethod
    def _is_safe_remote_image(src: str, patterns: Any) -> bool:
        """Validate ``src`` against configured ``image_remote_patterns`` and block private/loopback IPs (SSRF guard)."""
        import ipaddress
        import socket
        from fnmatch import fnmatch
        from urllib.parse import urlsplit
        if not patterns:
            return False
        try:
            parsed = urlsplit(src)
        except Exception:
            return False
        if parsed.scheme not in ("http", "https") or not parsed.hostname:
            return False
        host = parsed.hostname.lower()
        if not any(fnmatch(host, str(pat).lower()) for pat in patterns):
            return False
        if parsed.port not in (None, 80, 443):
            return False
        try:
            infos = socket.getaddrinfo(host, parsed.port or (443 if parsed.scheme == "https" else 80), type=socket.SOCK_STREAM)
        except OSError:
            return False
        if not infos:
            return False
        for info in infos:
            ip_str = info[4][0].split("%", 1)[0]
            try:
                ip_obj = ipaddress.ip_address(ip_str)
            except ValueError:
                return False
            if (ip_obj.is_private or ip_obj.is_loopback or ip_obj.is_link_local
                    or ip_obj.is_multicast or ip_obj.is_reserved or ip_obj.is_unspecified):
                return False
        return True

    def _serve_optimized_image(self, request: Any, src: str, w: Optional[int] = None, q: int = 80) -> Any:
        """Resize & convert allowed static or allowlisted remote images to cached WebP (next/image equivalent)."""
        import hashlib
        import io
        from urllib.parse import urlsplit
        if not src:
            return PlainTextResponse("Invalid image source", status_code=400)

        is_remote = src.startswith(("http://", "https://"))
        if is_remote:
            if not self._is_safe_remote_image(src, getattr(self.config, 'image_remote_patterns', None)):
                return PlainTextResponse("Invalid image source", status_code=400)
        elif not src.startswith('/') or src.startswith('//') or '..' in src.split('/'):
            return PlainTextResponse("Invalid image source", status_code=400)

        clamped_w = max(16, min(4096, int(w))) if w is not None else None
        clamped_q = max(10, min(95, int(q)))
        target_file: Optional[str] = None
        mtime_ns = 0
        if is_remote:
            cache_id = src
            ext = os.path.splitext(urlsplit(src).path)[1].lower()
        else:
            def _safe_file(root_dir: str, rel_path: str) -> Optional[str]:
                if not root_dir or not os.path.isdir(root_dir):
                    return None
                root_real = os.path.realpath(root_dir)
                cand_real = os.path.realpath(os.path.join(root_real, rel_path.lstrip('/')))
                if cand_real != root_real and not cand_real.startswith(root_real + os.sep):
                    return None
                return cand_real if os.path.isfile(cand_real) else None

            for url_prefix, dir_path in (self.config.static_dirs or {}).items():
                clean_prefix = '/' + url_prefix.strip('/')
                if src.startswith(clean_prefix + '/'):
                    target_file = _safe_file(dir_path, src[len(clean_prefix) + 1:])
                    if target_file:
                        break
            if target_file is None and self.config.static_dir:
                internal_static = f"{self.config.internal_prefix}/static/"
                rel = src[len(internal_static):] if src.startswith(internal_static) else src.lstrip('/')
                target_file = _safe_file(self.config.static_dir, rel)
            if target_file is None and os.path.isdir('static'):
                rel = src[len('/static/'):] if src.startswith('/static/') else src.lstrip('/')
                target_file = _safe_file('static', rel)
            if target_file is None:
                return PlainTextResponse("Image not found", status_code=404)
            try:
                mtime_ns = os.stat(target_file).st_mtime_ns
            except OSError:
                mtime_ns = 0
            cache_id = target_file
            ext = os.path.splitext(target_file)[1].lower()

        cache_key = (cache_id, clamped_w, clamped_q, mtime_ns)
        disk_key = hashlib.sha256(f"{cache_id}|{clamped_w}|{clamped_q}|{mtime_ns}".encode('utf-8')).hexdigest()[:32]
        cached = self._image_cache.get(cache_key)
        if cached is None:
            cached = self._read_shared_image(disk_key)
            if cached is not None:
                if len(self._image_cache) >= 64:
                    self._image_cache.pop(next(iter(self._image_cache)))
                self._image_cache[cache_key] = cached
        if cached is not None:
            payload, mime, etag = cached
        else:
            raw_mime_map = {
                '.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg',
                '.webp': 'image/webp', '.gif': 'image/gif', '.svg': 'image/svg+xml',
            }
            if is_remote:
                import urllib.request
                req_obj = urllib.request.Request(src, headers={'User-Agent': 'PyDataUI-ImageOptimizer/2.1'})
                try:
                    with urllib.request.urlopen(req_obj, timeout=8) as resp_obj:
                        raw_bytes = resp_obj.read(10 * 1024 * 1024 + 1)
                except Exception:
                    return PlainTextResponse("Remote image fetch failed", status_code=502)
                if len(raw_bytes) > 10 * 1024 * 1024:
                    return PlainTextResponse("Remote image too large", status_code=413)
            else:
                with open(target_file, 'rb') as f:
                    raw_bytes = f.read()

            if ext == '.svg':
                payload = raw_bytes
                mime = 'image/svg+xml'
            else:
                try:
                    from PIL import Image as PILImage
                    with PILImage.open(io.BytesIO(raw_bytes)) as im:
                        if clamped_w and im.width > clamped_w:
                            new_h = max(1, int(im.height * (clamped_w / float(im.width))))
                            im = im.resize((clamped_w, new_h), PILImage.Resampling.LANCZOS)
                        if im.mode not in ('RGB', 'RGBA'):
                            im = im.convert('RGBA' if 'A' in im.getbands() else 'RGB')
                        buf = io.BytesIO()
                        im.save(buf, format='WEBP', quality=clamped_q)
                        payload = buf.getvalue()
                        mime = 'image/webp'
                except Exception:
                    payload = raw_bytes
                    mime = raw_mime_map.get(ext, 'application/octet-stream')
            etag = hashlib.sha256(payload).hexdigest()[:24]
            if len(self._image_cache) >= 64:
                self._image_cache.pop(next(iter(self._image_cache)))
            self._image_cache[cache_key] = (payload, mime, etag)
            self._write_shared_image(disk_key, payload, mime, etag)

        headers = {'ETag': f'"{etag}"', 'Cache-Control': 'public, max-age=31536000, immutable'}
        req_headers = getattr(request, 'headers', {}) or {}
        if etag in str(req_headers.get('if-none-match') or req_headers.get('If-None-Match') or ''):
            return Response(status_code=304, headers=headers)
        return Response(content=payload, status_code=200, media_type=mime, headers=headers)

    def _expand_static_paths(self) -> List[Tuple[str, Dict[str, Any]]]:
        """Resolve concrete URL paths for all ``@static_page`` entries (including ``static_params``)."""
        expanded: List[Tuple[str, Dict[str, Any]]] = []
        for path, record in self._static_pages.items():
            if '{' not in path:
                expanded.append((path, record))
                continue
            sp = record.get('static_params')
            if callable(sp):
                try:
                    sp = sp()
                except Exception:
                    sp = []
            for p_dict in (sp or ()):
                if isinstance(p_dict, dict):
                    try:
                        expanded.append((path.format(**p_dict), record))
                    except Exception:
                        pass
        return expanded

    def _serve_sitemap(self, request: Any) -> Any:
        import html as _html_mod
        from urllib.parse import quote
        safe_chars = ":/?#[]@!$&'()*+,;=%"
        urls = []
        seen_locs = set()

        def _append_url(path_or_url: str, lastmod: Any = None, changefreq: Any = None, priority: Any = None):
            loc = self._absolute_url(request, path_or_url) or path_or_url
            if loc in seen_locs:
                return
            seen_locs.add(loc)
            extra_xml = []
            if lastmod is not None:
                lm = (time.strftime("%Y-%m-%d", time.gmtime(float(lastmod)))
                      if isinstance(lastmod, (int, float)) else str(lastmod))
                extra_xml.append(f'<lastmod>{_html_mod.escape(lm)}</lastmod>')
            if changefreq:
                extra_xml.append(f'<changefreq>{_html_mod.escape(str(changefreq))}</changefreq>')
            if priority is not None:
                extra_xml.append(f'<priority>{_html_mod.escape(str(priority))}</priority>')
            urls.append(f'<url><loc>{_html_mod.escape(quote(loc, safe=safe_chars))}</loc>{"".join(extra_xml)}</url>')

        for path, record in self._expand_static_paths():
            if not record.get('sitemap'):
                continue
            _append_url(path, lastmod=record.get('registered_at'))

        for provider in getattr(self, '_sitemap_providers', ()):
            try:
                provided = self._invoke_callable_sync(provider, request)
            except Exception:
                provided = ()
            for entry in (provided or ()):
                if isinstance(entry, str):
                    _append_url(entry)
                elif isinstance(entry, dict) and (entry.get('url') or entry.get('loc')):
                    _append_url(
                        str(entry.get('url') or entry.get('loc')),
                        lastmod=entry.get('lastmod'),
                        changefreq=entry.get('changefreq'),
                        priority=entry.get('priority'),
                    )

        body = ('<?xml version="1.0" encoding="UTF-8"?>'
                '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
                + ''.join(urls) + '</urlset>')
        return Response(content=body, media_type='application/xml',
                        headers={'Cache-Control': 'public, max-age=3600'})

    def _serve_robots(self, request: Any) -> Any:
        sitemap_url = self._absolute_url(request, '/sitemap.xml') or '/sitemap.xml'
        spec = None
        if self._robots_provider is not None:
            try:
                spec = self._invoke_callable_sync(self._robots_provider, request)
            except Exception:
                spec = None
        if spec is None:
            spec = getattr(self.config, 'robots', None)
        if isinstance(spec, str):
            body = spec if spec.endswith('\n') else spec + '\n'
        elif isinstance(spec, dict):
            lines = [f"User-agent: {spec.get('user_agent', '*')}"]
            for p in (spec.get('allow') or ()):
                lines.append(f"Allow: {p}")
            for p in (spec.get('disallow') or ()):
                lines.append(f"Disallow: {p}")
            sm = spec.get('sitemap', sitemap_url)
            if sm:
                lines.append(f"Sitemap: {self._absolute_url(request, str(sm)) or sm}")
            body = '\n'.join(lines) + '\n'
        else:
            body = f'User-agent: *\nAllow: /\nSitemap: {sitemap_url}\n'
        return Response(content=body, media_type='text/plain',
                        headers={'Cache-Control': 'public, max-age=3600'})

    def _serve_og_image(self, request: Any, title: str = "", subtitle: str = "", theme: str = "dark") -> Any:
        """Render a dynamic 1200x630 OpenGraph preview card (PNG via Pillow or crisp SVG fallback)."""
        import html as html_module
        card_title = (title or self.config.title or "PyDataUI").strip()[:90]
        card_sub = (subtitle or self.config.description or "Built with PyDataUI").strip()[:140]
        is_light = str(theme).lower().strip() == "light"
        bg = (248, 250, 252) if is_light else (12, 12, 18)
        fg = (15, 23, 42) if is_light else (248, 250, 252)
        accent = (79, 70, 229) if is_light else (129, 140, 248)
        sub_fg = (71, 85, 105) if is_light else (148, 163, 184)
        try:
            import io
            from PIL import Image as PILImage, ImageDraw, ImageFont
            img = PILImage.new("RGB", (1200, 630), bg)
            draw = ImageDraw.Draw(img)
            draw.rectangle([(0, 0), (1200, 12)], fill=accent)
            draw.rectangle([(64, 64), (1136, 566)], outline=accent, width=3)
            font_lg = ImageFont.load_default(size=46) if "size" in inspect.signature(ImageFont.load_default).parameters else ImageFont.load_default()
            font_sm = ImageFont.load_default(size=24) if "size" in inspect.signature(ImageFont.load_default).parameters else ImageFont.load_default()
            draw.text((110, 210), card_title, fill=fg, font=font_lg)
            draw.text((110, 300), card_sub, fill=sub_fg, font=font_sm)
            draw.text((110, 490), "pydataui", fill=accent, font=font_sm)
            buf = io.BytesIO()
            img.save(buf, format="PNG")
            return Response(content=buf.getvalue(), status_code=200, media_type="image/png",
                            headers={"Cache-Control": "public, max-age=86400"})
        except Exception:
            bg_hex = "#f8fafc" if is_light else "#09090b"
            fg_hex = "#0f172a" if is_light else "#f8fafc"
            sub_hex = "#475569" if is_light else "#94a3b8"
            svg = (
                f'<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="630" viewBox="0 0 1200 630">'
                f'<rect width="1200" height="630" fill="{bg_hex}"/>'
                f'<rect x="0" y="0" width="1200" height="10" fill="#6366f1"/>'
                f'<text x="96" y="270" fill="{fg_hex}" font-family="system-ui,sans-serif" font-size="52" font-weight="800">{html_module.escape(card_title)}</text>'
                f'<text x="96" y="340" fill="{sub_hex}" font-family="system-ui,sans-serif" font-size="26">{html_module.escape(card_sub)}</text>'
                f'<text x="96" y="530" fill="#818cf8" font-family="system-ui,sans-serif" font-size="22" font-weight="700">PyDataUI</text>'
                f'</svg>'
            )
            return Response(content=svg, status_code=200, media_type="image/svg+xml",
                            headers={"Cache-Control": "public, max-age=86400"})

    def export_static(self, output_dir: str = "dist", *, extra_paths: Optional[List[str]] = None) -> Dict[str, Any]:
        """Export ``@static_page`` routes, sitemap, robots.txt, and static assets into static HTML."""
        import shutil
        from pathlib import Path
        from fastapi.testclient import TestClient

        out = Path(output_dir).resolve()
        out.mkdir(parents=True, exist_ok=True)
        client = TestClient(self.fastapi)
        exported_pages: List[str] = []

        target_paths = [p for p, _ in self._expand_static_paths()]
        for ep in (extra_paths or ()):
            if ep not in target_paths:
                target_paths.append(ep)
        for p in target_paths:
            resp = client.get(p)
            if resp.status_code != 200:
                continue
            rel = p.strip("/")
            dest = (out / "index.html") if not rel else (out / rel / "index.html")
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text(resp.text, encoding="utf-8")
            exported_pages.append(p)

        for special in ("/sitemap.xml", "/robots.txt"):
            r = client.get(special)
            if r.status_code == 200:
                (out / special.lstrip("/")).write_bytes(r.content)

        # Export bundled runtime static assets & compiled CSS cleanly
        pkg_static = Path(__file__).resolve().parent / "styling"
        asset_out = out / self.config.internal_prefix.lstrip("/") / "static"
        asset_out.mkdir(parents=True, exist_ok=True)
        asset_pairs = [
            (pkg_static / "css" / "pydataui.css", asset_out / "pydataui.css"),
            (pkg_static / "js" / "htmx.min.js", asset_out / "htmx.min.js"),
            (pkg_static / "js" / "pdu-bridge.js", asset_out / "js" / "pdu-bridge.js"),
            (pkg_static / "js" / "alpine.min.js", asset_out / "js" / "alpine.min.js"),
            (pkg_static / "js" / "chart.umd.min.js", asset_out / "js" / "chart.umd.min.js"),
            (pkg_static / "js" / "htmx-ws.js", asset_out / "js" / "htmx-ws.js"),
        ]
        copied_assets = 0
        for src_p, dst_p in asset_pairs:
            if src_p.is_file():
                dst_p.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src_p, dst_p)
                copied_assets += 1
        if os.path.isdir("static"):
            shutil.copytree("static", out / "static", dirs_exist_ok=True)
        return {"output_dir": str(out), "pages": exported_pages, "assets_copied": copied_assets}

    def channel(self, channel_name: str) -> Callable:
        """Register a WebSocket streaming generator or handler on this application."""
        return self.channel_hub.register(channel_name)

    def broadcast(self, channel_name: str, message: Any) -> int:
        """Broadcast a component, HTML string, or data payload to all clients on channel_name."""
        return self.channel_hub.broadcast_sync(channel_name, message)
        
    def api(self, path: str, method: str = 'GET', *, public=False, roles=(), **kwargs):
        """Custom routes inherit authentication; opt into public access explicitly."""
        import inspect
        from functools import wraps
        def decorator(func):
            signature = inspect.signature(func)
            accepts_request = 'request' in signature.parameters
            scope = 'read' if method.upper() in ('GET', 'HEAD', 'OPTIONS') else 'write'
            if inspect.iscoroutinefunction(func):
                @wraps(func)
                async def endpoint(request, *args, **params):
                    import asyncio
                    request = request_context(request, self)

                    def authorize():
                        session = self._get_session(request)
                        with session.lock:
                            return self._guard_request(
                                request, session, scope=scope, roles=roles, public=public)

                    # Session locks are threading locks: never hold one over await
                    # or block the event loop waiting for a synchronous handler.
                    denied = await asyncio.to_thread(authorize)
                    if denied is not None:
                        return denied
                    with self._request_context(request):
                        if accepts_request:
                            res = await func(request, *args, **params)
                        else:
                            res = await func(*args, **params)
                        if inspect.isawaitable(res):
                            res = await res
                        return res
            else:
                @wraps(func)
                def endpoint(request, *args, **params):
                    request = request_context(request, self)
                    session = self._get_session(request)
                    with session.lock:
                        denied = self._guard_request(request, session, scope=scope, roles=roles, public=public)
                        if denied is not None:
                            return denied
                        with self._request_context(request):
                            if accepts_request:
                                res = func(request, *args, **params)
                            else:
                                res = func(*args, **params)
                            if inspect.isawaitable(res):
                                import asyncio
                                try:
                                    loop = asyncio.get_event_loop()
                                    if loop.is_running():
                                        fut = asyncio.run_coroutine_threadsafe(res, loop)
                                        return fut.result()
                                    else:
                                        return loop.run_until_complete(res)
                                except RuntimeError:
                                    return asyncio.run(res)
                            return res
            if not accepts_request:
                endpoint.__signature__ = signature.replace(parameters=[
                    inspect.Parameter('request', inspect.Parameter.POSITIONAL_OR_KEYWORD),
                    *signature.parameters.values()])
            getattr(self._engine, method.lower())(path, **kwargs)(endpoint)
            self._custom_api_routes.append((method, path, func))
            return func
        return decorator

    def _get_session(self, request: Any) -> Session:
        cached = getattr(request, "_pdu_session", None)
        if cached is not None:
            return cached
        session = None
        if hasattr(request, 'cookies') and isinstance(request.cookies, dict):
            cookie_val = request.cookies.get('pdu-session')
            if cookie_val:
                session = self._session_manager.parse_session_cookie(cookie_val)
                
        if not session:
            headers = getattr(request, 'headers', {})
            cookies_header = headers.get('cookie') or headers.get('Cookie') or ''
            for cookie in cookies_header.split(';'):
                cookie = cookie.strip()
                if cookie.startswith('pdu-session='):
                    cookie_val = cookie.split('=', 1)[1]
                    session = self._session_manager.parse_session_cookie(cookie_val)
                    if session:
                        break
        if not session:
            session = self._session_manager.create_session()
        request._pdu_session = session
        return session
        
    def _request_root_path(self, request: Any) -> str:
        scope = getattr(request, 'scope', None) or {}
        return (scope.get('root_path', '') or getattr(self.config, 'root_path', '') or '').rstrip('/')

    def _post_login_target(self, request: Any) -> str:
        """Return a mount-aware, same-origin post-login redirect target."""
        from urllib.parse import urlparse, parse_qs
        headers = getattr(request, 'headers', {}) or {}
        current = (headers.get('hx-current-url') or headers.get('HX-Current-URL')
                   or headers.get('referer') or headers.get('Referer') or '')
        try:
            requested = (parse_qs(urlparse(str(current)).query).get('next') or [''])[0]
        except ValueError:
            requested = ''
        requested = str(requested)
        if any(ord(ch) < 0x20 or ord(ch) == 0x7f for ch in requested):
            requested = '/'
        if (not requested.startswith('/') or requested.startswith('//')
                or '\\' in requested or '://' in requested):
            requested = '/'
        root = self._request_root_path(request)
        if root and (requested == root or requested.startswith(root + '/')):
            return requested
        return (root + requested) or '/'

    def _login_redirect(self, request: Any, session: Session, path: str) -> Any:
        from urllib.parse import quote
        root = self._request_root_path(request)
        return RedirectResponse(
            f'{root}/login?next={quote(path, safe="/")}',
            status_code=303,
            headers={'Set-Cookie': self._session_cookie(session)},
        )

    def _build_state_snapshot(self, session: Session) -> Dict[str, Dict[str, Any]]:
        from .auth.manager import current_user
        user = current_user.get()
        if 'LoginState' in StateMeta._registry:
            login = session.state_instances.setdefault('LoginState', StateMeta._registry['LoginState']())
            login.is_authenticated = bool(user)
            login.current_user_name = user.username if user else ''
        snapshot = {}
        for state_name, state_cls in StateMeta._registry.items():
            if state_name not in session.state_instances:
                session.state_instances[state_name] = state_cls()
            snapshot[state_name] = session.state_instances[state_name].to_dict()
        return snapshot
        
    def _session_cookie(self, session):
        self._session_manager.save_session(session)
        cookie = f"pdu-session={self._session_manager.get_session_cookie_value(session)}; Path=/; HttpOnly; SameSite=Lax"
        if self.config.cookie_secure:
            cookie += "; Secure"
        return cookie

    def _guard_request(self, request, session, *, scope='read', roles=(), public=False,
                       force_csrf=False):
        from .middleware.security import validate_csrf
        if scope == 'write' and not validate_csrf(request, session, force=force_csrf):
            return JSONResponse({'error': 'CSRF validation failed'}, status_code=403)
        if roles and not self.auth:
            return JSONResponse({'error': 'Authentication not configured'}, status_code=401)
        if self.auth and (not public or roles):
            token = self.auth.request_token(request) or session.data.get('auth_token', '')
            if token.startswith('pdu_live_'):
                key = self.auth.verify_api_key(token)
                user = self.auth.users.get(key.user_id) if key else None
                if key and scope not in key.scopes:
                    return JSONResponse({'error': 'Insufficient API key scope'}, status_code=403)
            else:
                user = self.auth.verify_token(token) if token else None
            if not user:
                return JSONResponse({'error': 'Authentication required'}, status_code=401)
            if roles and not any(r in user.roles for r in roles):
                return JSONResponse({'error': 'Forbidden'}, status_code=403)
            owner = session.data.get('auth_user_id')
            if owner and owner != user.id:
                return JSONResponse({'error': 'Session belongs to a different user'}, status_code=403)
            session.data['auth_user_id'] = user.id
        return None

    @contextmanager
    def _request_context(self, request):
        from .auth.manager import _current_auth_var, _current_user_var
        from .request import set_current_request, reset_current_request
        auth_token = _current_auth_var.set(self.auth)
        user_token = _current_user_var.set(self.auth.require_auth_middleware(request) if self.auth else None)
        request_token = set_current_request(request, self)
        try:
            yield
        finally:
            reset_current_request(request_token)
            _current_user_var.reset(user_token)
            _current_auth_var.reset(auth_token)

    def _setup_internal_routes(self):
        """Register internal framework routes."""
        @self._engine.get(f'{self.config.internal_prefix}/csrf')
        def csrf_handler(request):
            request = request_context(request, self)
            from .middleware.security import csrf_token
            session = self._get_session(request)
            return JSONResponse({'csrf_token': csrf_token(session)},
                                headers={'Set-Cookie': self._session_cookie(session),
                                         'Cache-Control': 'no-store'})

        if self.config.docs_url is not None:
            @self._engine.get(self.config.docs_url)
            def docs_handler(request):
                request = request_context(request, self)
                if self.config.docs_roles:
                    session = self._get_session(request)
                    denied = self._guard_request(request, session, roles=self.config.docs_roles, public=False)
                    if denied:
                        return denied
                return HTMLResponse(content=self._engine._get_swagger_ui_html(self.config.swagger_ui_parameters), status_code=200)

            if self.config.api_prefix and self.config.docs_url != f'{self.config.api_prefix}/docs':
                @self._engine.get(f'{self.config.api_prefix}/docs')
                def api_docs_handler(request):
                    request = request_context(request, self)
                    if self.config.docs_roles:
                        session = self._get_session(request)
                        denied = self._guard_request(request, session, roles=self.config.docs_roles, public=False)
                        if denied:
                            return denied
                    return HTMLResponse(content=self._engine._get_swagger_ui_html(self.config.swagger_ui_parameters), status_code=200)

        if self.config.openapi_url is not None:
            @self._engine.get(self.config.openapi_url)
            def openapi_handler(request):
                request = request_context(request, self)
                if self.config.docs_roles:
                    session = self._get_session(request)
                    denied = self._guard_request(request, session, roles=self.config.docs_roles, public=False)
                    if denied:
                        return denied
                return self._engine.openapi()

            if self.config.api_prefix and self.config.openapi_url != f'{self.config.api_prefix}/openapi.json':
                @self._engine.get(f'{self.config.api_prefix}/openapi.json')
                def api_openapi_handler(request):
                    request = request_context(request, self)
                    if self.config.docs_roles:
                        session = self._get_session(request)
                        denied = self._guard_request(request, session, roles=self.config.docs_roles, public=False)
                        if denied:
                            return denied
                    return self._engine.openapi()

        @self._engine.post(f'{self.config.internal_prefix}/event/{{state_name}}/{{method_name}}')
        async def event_handler(request, state_name: str, method_name: str):
            import asyncio
            return await asyncio.to_thread(self._handle_event, request, state_name, method_name)

        @self._engine.get(f'{self.config.internal_prefix}/island/{{slug}}.js')
        def inline_island_script_handler(request, slug: str):
            from .islands import get_inline_island
            entry = get_inline_island(slug)
            if not entry:
                return PlainTextResponse('Island script not found', status_code=404)
            js_code, etag = entry
            hdrs = {'ETag': f'"{etag}"', 'Cache-Control': 'public, max-age=3600'}
            req_headers = getattr(request, 'headers', {}) or {}
            if etag in str(req_headers.get('if-none-match') or req_headers.get('If-None-Match') or ''):
                return Response(status_code=304, headers=hdrs)
            return Response(
                content=js_code.encode('utf-8'),
                status_code=200,
                media_type='application/javascript; charset=utf-8',
                headers=hdrs,
            )

        @self._engine.get('/sitemap.xml')
        def sitemap_handler(request):
            return self._serve_sitemap(request)

        @self._engine.get('/robots.txt')
        def robots_handler(request):
            return self._serve_robots(request)

        @self._engine.get(f'{self.config.internal_prefix}/vtable/{{table_id}}')
        def virtual_table_handler(request, table_id: str):
            from .components.data_science import get_virtual_table_entry, slice_virtual_table
            entry = get_virtual_table_entry(table_id)
            if entry is None:
                return JSONResponse({'error': 'Table not found or expired'}, status_code=404)
            source = entry.get('source')
            request = request_context(request, self)
            session = self._get_session(request)
            owner = entry.get('owner_session_id')
            if owner and owner != session.session_id:
                return JSONResponse({'error': 'Forbidden'}, status_code=403)
            params = request.query_params

            def _int(name: str, default: int) -> int:
                try:
                    return int(params.get(name, default))
                except (TypeError, ValueError):
                    return default

            payload = slice_virtual_table(
                source,
                offset=_int('offset', 0),
                limit=_int('limit', 50),
                sort_by=params.get('sort_by') or None,
                sort_dir=str(params.get('sort_dir') or 'asc'),
                query=str(params.get('q') or ''),
            )
            return JSONResponse(payload, headers={'Cache-Control': 'no-store'})

        @self._engine.get(f'{self.config.internal_prefix}/tasks/{{task_id}}')
        def task_status_handler(request, task_id: str):
            request = request_context(request, self)
            from .tasks import registry, task_payload
            record = registry.get(task_id)
            if record is None:
                return JSONResponse({'error': 'Task not found'}, status_code=404)
            session = self._get_session(request)
            owner = record.get('owner_session_id')
            if owner and owner != session.session_id:
                return JSONResponse({'error': 'Forbidden'}, status_code=403)
            return JSONResponse(task_payload(record))

        @self._engine.get(f'{self.config.internal_prefix}/tasks/{{task_id}}/stream')
        async def task_stream_handler(request, task_id: str):
            import asyncio
            request = request_context(request, self)
            from .tasks import registry
            record = registry.get(task_id)
            if record is None:
                return JSONResponse({'error': 'Task not found'}, status_code=404)
            session = self._get_session(request)
            owner = record.get('owner_session_id')
            if owner and owner != session.session_id:
                return JSONResponse({'error': 'Forbidden'}, status_code=403)

            async def event_generator():
                last_payload = None
                last_emit = time.time()
                deadline = time.time() + 1800
                yield 'retry: 3000\n\n'
                while True:
                    current = registry.get(task_id)
                    if current is None:
                        yield 'data: {"status": "missing"}\n\n'
                        return
                    snapshot = {
                        key: current.get(key)
                        for key in (
                            'task_id', 'name', 'status', 'progress', 'message',
                            'result', 'error', 'created_at', 'started_at', 'finished_at',
                        )
                    }
                    payload = json.dumps(snapshot, default=str)
                    now = time.time()
                    if payload != last_payload:
                        yield f'data: {payload}\n\n'
                        last_payload = payload
                        last_emit = now
                    elif now - last_emit >= 15:
                        yield ': keepalive\n\n'
                        last_emit = now
                    if current.get('status') in ('done', 'error', 'cancelled'):
                        return
                    if now > deadline:
                        yield 'data: {"status": "timeout"}\n\n'
                        return
                    await asyncio.sleep(0.1)

            return StreamingResponse(
                event_generator(),
                media_type='text/event-stream',
                headers={'Cache-Control': 'no-store', 'X-Accel-Buffering': 'no'},
            )

        from starlette.websockets import WebSocket

        @self._engine.websocket(f'{self.config.internal_prefix}/ws/{{channel_name}}')
        async def internal_ws_endpoint(websocket: WebSocket, channel_name: str):
            await self.channel_hub.handle_connection(channel_name, websocket)

        if self.config.internal_prefix != '/_pdu':
            @self._engine.websocket('/_pdu/ws/{channel_name}')
            async def default_ws_endpoint(websocket: WebSocket, channel_name: str):
                await self.channel_hub.handle_connection(channel_name, websocket)
            
        MIME_TYPES = {
            '.css': 'text/css; charset=utf-8',
            '.js': 'application/javascript; charset=utf-8',
            '.mjs': 'application/javascript; charset=utf-8',
            '.json': 'application/json; charset=utf-8',
            '.map': 'application/json; charset=utf-8',
            '.svg': 'image/svg+xml',
            '.png': 'image/png',
            '.jpg': 'image/jpeg',
            '.jpeg': 'image/jpeg',
            '.gif': 'image/gif',
            '.webp': 'image/webp',
            '.ico': 'image/x-icon',
            '.woff': 'font/woff',
            '.woff2': 'font/woff2',
            '.ttf': 'font/ttf',
            '.otf': 'font/otf',
            '.txt': 'text/plain; charset=utf-8',
            '.html': 'text/html; charset=utf-8',
        }

        _COMPRESSIBLE_EXTS = {'.js', '.css', '.svg', '.html', '.json'}

        def serve_file(target_path: str, ext: str, immutable: bool = False, accept_encoding: str = ''):
            media_type = MIME_TYPES.get(ext) or 'application/octet-stream'
            try:
                with open(target_path, 'rb') as f:
                    content = f.read()
                cache_val = "public, max-age=31536000, immutable" if immutable else "public, max-age=3600"
                headers = {"Cache-Control": cache_val}
                if 'gzip' in accept_encoding and ext in _COMPRESSIBLE_EXTS and len(content) > 512:
                    gz = self._static_gzip_cache.get(target_path)
                    if gz is None:
                        gz = gzip.compress(content, compresslevel=6)
                        if len(self._static_gzip_cache) < 256:
                            self._static_gzip_cache[target_path] = gz
                    content = gz
                    headers["Content-Encoding"] = "gzip"
                    headers["Vary"] = "Accept-Encoding"
                return Response(
                    content=content,
                    status_code=200,
                    media_type=media_type,
                    headers=headers,
                )
            except FileNotFoundError:
                return PlainTextResponse("Not found", status_code=404)

        def _safe_join(root_dir: str, rel_path: str) -> Optional[str]:
            root_real = os.path.realpath(root_dir)
            cand_real = os.path.realpath(os.path.join(root_real, rel_path))
            if cand_real != root_real and not cand_real.startswith(root_real + os.sep):
                return None
            return cand_real if os.path.isfile(cand_real) else None

        @self._engine.get(f'{self.config.internal_prefix}/static/{{filepath:path}}')
        def static_handler(request, filepath: str):
            clean = filepath.lstrip('/')
            if '..' in clean.split('/'):
                return PlainTextResponse("Forbidden", status_code=403)
            ext = os.path.splitext(clean)[1].lower()
            is_versioned = bool(getattr(request, 'query_params', {}).get('v'))
            req_hdrs = getattr(request, 'headers', {}) or {}
            accept_enc = str(req_hdrs.get('accept-encoding') or req_hdrs.get('Accept-Encoding') or '').lower()

            # 1. Check custom static_dir override if configured
            if self.config.static_dir and os.path.isdir(self.config.static_dir):
                found = _safe_join(self.config.static_dir, clean)
                if found:
                    return serve_file(found, ext, immutable=is_versioned, accept_encoding=accept_enc)

            # 2. Check pydataui/styling directory (exact nested path or root .css/.js alias)
            static_base = os.path.join(os.path.dirname(__file__), 'styling')
            found = _safe_join(static_base, clean)
            if found:
                return serve_file(found, ext, immutable=True, accept_encoding=accept_enc)
            if '/' not in clean:
                sub = 'css' if ext == '.css' else ('js' if ext == '.js' else None)
                if sub:
                    found = _safe_join(os.path.join(static_base, sub), clean)
                    if found:
                        return serve_file(found, ext, immutable=True, accept_encoding=accept_enc)
            if clean == 'plotly.min.js':
                try:
                    import plotly.offline as _po
                    return Response(
                        content=_po.get_plotlyjs().encode('utf-8'),
                        status_code=200,
                        media_type='application/javascript; charset=utf-8',
                        headers={"Cache-Control": "public, max-age=86400"},
                    )
                except Exception:
                    pass
            return PlainTextResponse(f"{clean} not found", status_code=404)

        @self._engine.get(f'{self.config.internal_prefix}/image')
        def image_optimizer_handler(request, src: str = "", w: Optional[int] = None, q: int = 80):
            return self._serve_optimized_image(request, src=src, w=w, q=q)

        @self._engine.get(f'{self.config.internal_prefix}/og')
        def og_image_handler(request, title: str = "", subtitle: str = "", theme: str = "dark"):
            return self._serve_og_image(request, title=title, subtitle=subtitle, theme=theme)

        @self._engine.get(f'{self.config.internal_prefix}/health')
        def internal_health(request):
            return {
                "status": "ok",
                "boot_id": getattr(self, "_boot_id", "default"),
                "version": self.config.version,
            }

        @self._engine.get(f'{self.config.internal_prefix}/manifest.json')
        def pwa_manifest_handler(request):
            from .state import _current_root_path
            prefix = _current_root_path.get() or getattr(self.config, 'root_path', '') or ''
            prefix = prefix.rstrip('/')
            title = getattr(self.config, 'pwa_name', None) or self.config.title or "PyDataUI App"
            short_name = getattr(self.config, 'pwa_short_name', None) or title[:12]
            manifest_data = {
                "name": title,
                "short_name": short_name,
                "start_url": f"{prefix}/" if prefix else "/",
                "scope": f"{prefix}/" if prefix else "/",
                "display": "standalone",
                "orientation": "portrait-primary",
                "background_color": "#09090b",
                "theme_color": "#09090b",
                "icons": [
                    {
                        "src": f"{prefix}{self.config.internal_prefix}/static/icon-192.png",
                        "sizes": "192x192",
                        "type": "image/png"
                    },
                    {
                        "src": f"{prefix}{self.config.internal_prefix}/static/icon-512.png",
                        "sizes": "512x512",
                        "type": "image/png"
                    }
                ]
            }
            custom_manifest = getattr(self.config, 'manifest', None)
            if isinstance(custom_manifest, dict):
                manifest_data.update(custom_manifest)
            return Response(
                content=json.dumps(manifest_data),
                media_type="application/manifest+json",
                headers={"Cache-Control": "public, max-age=3600"}
            )

        @self._engine.get(f'{self.config.internal_prefix}/sw.js')
        def pwa_sw_handler(request):
            enable_doc_fallback = 'true' if (getattr(self.config, 'offline', False) or getattr(self.config, 'offline_queue', False)) else 'false'
            sw_code = f"""// PyDataUI PWA Service Worker
const CACHE_NAME = 'pydataui-cache-v1';
const DOC_FALLBACK = {enable_doc_fallback};
self.addEventListener('install', (event) => {{
    self.skipWaiting();
}});
self.addEventListener('activate', (event) => {{
    event.waitUntil(clients.claim());
}});
self.addEventListener('fetch', (event) => {{
    if (event.request.method !== 'GET') return;
    const url = new URL(event.request.url);
    if (url.pathname.includes('/_pdu/static/') || url.pathname.includes('/_pdu/island/') || url.pathname.startsWith('/static/')) {{
        event.respondWith(
            caches.open(CACHE_NAME).then((cache) => {{
                return cache.match(event.request).then((cached) => {{
                    return cached || fetch(event.request).then((response) => {{
                        if (response.status === 200) {{
                            cache.put(event.request, response.clone());
                        }}
                        return response;
                    }});
                }});
            }})
        );
        return;
    }}
    if (DOC_FALLBACK && !url.pathname.includes('/_pdu/') && !url.pathname.startsWith('/api/')) {{
        event.respondWith(
            fetch(event.request).then((response) => {{
                if (response && response.status === 200 && event.request.mode === 'navigate') {{
                    caches.open(CACHE_NAME).then((cache) => cache.put(event.request, response.clone()));
                }}
                return response;
            }}).catch(() => caches.match(event.request))
        );
    }}
}});
"""
            return Response(
                content=sw_code.strip(),
                media_type="application/javascript",
                headers={"Cache-Control": "public, max-age=3600", "Service-Worker-Allowed": "/"}
            )

        @self._engine.get(f'{self.config.internal_prefix}/preview')
        def mobile_preview_handler(request):
            from .shell.preview import get_preview_html
            from .state import _current_root_path
            prefix = _current_root_path.get() or getattr(self.config, 'root_path', '') or ''
            prefix = prefix.rstrip('/')
            target = f"{prefix}/" if prefix else "/"
            title = getattr(self.config, 'pwa_name', None) or self.config.title or "PyDataUI Mobile App"
            html_content = get_preview_html(
                target_url=target,
                app_title=title,
                port=getattr(self.config, 'port', 8000),
            )
            return HTMLResponse(content=html_content)

        def _safe_next_url(raw_next: Optional[str]) -> str:
            if raw_next and isinstance(raw_next, str):
                cleaned = raw_next.strip()
                if cleaned.startswith('/') and not cleaned.startswith('//') and '\\' not in cleaned and '\r' not in cleaned and '\n' not in cleaned:
                    return cleaned
            return '/'

        def _oauth_redirect_uri(request: Any, provider_name: str) -> str:
            base = (getattr(self.config, 'base_url', None) or str(getattr(request, 'base_url', '') or 'http://localhost')).rstrip('/')
            root = (getattr(self.config, 'root_path', '') or '').rstrip('/')
            return f"{base}{root}{self.config.internal_prefix}/auth/oauth/{provider_name}/callback"

        def _finish_external_auth(request: Any, jwt_token: str, next_url: str) -> RedirectResponse:
            old = self._get_session(request)
            if old.data.get('auth_token'):
                self.auth.revoke_token(old.data.get('auth_token', ''))
            self._session_manager.delete_session(old.session_id)
            session = self._session_manager.create_session()
            user = self.auth.verify_token(jwt_token)
            session.data.update(auth_token=jwt_token, auth_user_id=user.id if user else None)
            request._pdu_session = session
            return RedirectResponse(
                url=_safe_next_url(next_url),
                status_code=302,
                headers={'Set-Cookie': self._session_cookie(session), 'Cache-Control': 'no-store'},
            )

        @self._engine.get(f'{self.config.internal_prefix}/auth/oauth/{{provider_name}}')
        def oauth_login_handler(request, provider_name: str):
            request = request_context(request, self)
            if self.auth is None or provider_name not in getattr(self.auth, 'oauth_providers', {}):
                return PlainTextResponse('Unknown OAuth provider', status_code=404)
            provider = self.auth.oauth_providers[provider_name]
            state = secrets.token_urlsafe(24)
            next_url = _safe_next_url(request.query_params.get('next'))
            session = self._get_session(request)
            session.data['_oauth_state'] = state
            session.data['_oauth_provider'] = provider_name
            session.data['_oauth_next'] = next_url
            now = time.time()
            if len(self._oauth_states) > 1000:
                self._oauth_states = {k: v for k, v in self._oauth_states.items() if v[1] > now}
            self._oauth_states[state] = (provider_name, now + 600.0, next_url)
            auth_url = provider.build_authorize_url(state, _oauth_redirect_uri(request, provider_name))
            return RedirectResponse(
                url=auth_url,
                status_code=302,
                headers={'Set-Cookie': self._session_cookie(session), 'Cache-Control': 'no-store'},
            )

        @self._engine.get(f'{self.config.internal_prefix}/auth/oauth/{{provider_name}}/callback')
        async def oauth_callback_handler(request, provider_name: str):
            request = request_context(request, self)
            if self.auth is None or provider_name not in getattr(self.auth, 'oauth_providers', {}):
                return PlainTextResponse('Unknown OAuth provider', status_code=404)
            code = str(request.query_params.get('code') or '')
            state = str(request.query_params.get('state') or '')
            if not code or not state:
                return PlainTextResponse('Missing OAuth code or state', status_code=400)

            session = self._get_session(request)
            sess_state = session.data.pop('_oauth_state', None)
            sess_prov = session.data.pop('_oauth_provider', provider_name)
            sess_next = session.data.pop('_oauth_next', '/')
            mem_entry = self._oauth_states.pop(state, None)
            valid_sess = bool(sess_state and secrets.compare_digest(str(sess_state), state) and sess_prov == provider_name)
            valid_mem = bool(mem_entry and mem_entry[0] == provider_name and mem_entry[1] >= time.time())
            if not (valid_sess or valid_mem):
                return PlainTextResponse('Invalid or expired OAuth state', status_code=400)

            provider = self.auth.oauth_providers[provider_name]
            profile = await provider.exchange_code(code, _oauth_redirect_uri(request, provider_name))
            jwt_token = self.auth.authenticate_external(
                provider_name,
                str(profile.get('subject') or ''),
                email=str(profile.get('email') or ''),
                username=profile.get('username') or profile.get('name'),
                metadata=profile,
            )
            next_target = (mem_entry[2] if mem_entry else sess_next) or '/'
            return _finish_external_auth(request, jwt_token, next_target)

        @self._engine.get(f'{self.config.internal_prefix}/auth/magic')
        def magic_link_verify_handler(request):
            request = request_context(request, self)
            if self.auth is None:
                return PlainTextResponse('Authentication not configured', status_code=404)
            tok = str(request.query_params.get('token') or '')
            jwt_token = self.auth.verify_magic_link_token(tok)
            if not jwt_token:
                return PlainTextResponse('Invalid or expired magic link', status_code=401)
            next_url = str(request.query_params.get('next') or '/')
            return _finish_external_auth(request, jwt_token, next_url)

        def _is_inspector_enabled() -> bool:
            return bool(getattr(self.config, 'debug', False) or getattr(self.config, 'reload', False))

        def _inspector_payload() -> Dict[str, Any]:
            pages = []
            for p_path, p_route in self._page_router._routes.items():
                pub, roles = self._page_security.get(p_path, (True, ()))
                pages.append({
                    'path': p_path,
                    'title': getattr(p_route, 'title', None) or self.config.title,
                    'public': bool(pub),
                    'roles': list(roles or ()),
                    'stream': bool(getattr(p_route, 'stream', False)),
                    'cache_shell': bool(getattr(p_route, 'cache_shell', False)),
                })
            return {
                'version': self.config.version,
                'title': self.config.title,
                'backend': getattr(self, 'backend', 'fastapi'),
                'cache_backend': 'redis' if self._shared_cache is not None else 'disk/memory',
                'pages': pages,
                'static_pages': {
                    p: {
                        'revalidate': rec.get('revalidate'),
                        'tags': list(rec.get('tags') or ()),
                        'cached': bool(rec.get('html')),
                    }
                    for p, rec in self._static_pages.items()
                },
                'admin_models': [getattr(m, '__name__', str(m)) for m in self._admin_models],
                'ai_streams': list(self._ai_streams.keys()),
                'cron_jobs': self._cron_scheduler.status_list() if self._cron_scheduler else [],
                'recent_requests': list(self._request_traces),
                'warnings': list(self._inspector_warnings),
            }

        @self._engine.get(f'{self.config.internal_prefix}/inspector.json')
        def inspector_json_handler(request):
            if not _is_inspector_enabled():
                return PlainTextResponse('Not Found', status_code=404)
            return JSONResponse(_inspector_payload(), headers={'Cache-Control': 'no-store'})

        @self._engine.get(f'{self.config.internal_prefix}/inspector')
        def inspector_html_handler(request):
            if not _is_inspector_enabled():
                return PlainTextResponse('Not Found', status_code=404)
            import html as _html
            data = _inspector_payload()
            page_rows = ''.join(
                f"<tr><td class='py-1.5 px-3 font-mono text-xs'>{_html.escape(p['path'])}</td>"
                f"<td class='py-1.5 px-3 text-xs'>{_html.escape(str(p['title']))}</td>"
                f"<td class='py-1.5 px-3 text-xs'>{'public' if p['public'] else 'auth'}</td>"
                f"<td class='py-1.5 px-3 text-xs'>{'stream' if p['stream'] else ('ppr' if p['cache_shell'] else 'ssr')}</td></tr>"
                for p in data['pages']
            ) or "<tr><td colspan='4' class='py-2 px-3 text-xs text-zinc-400'>No pages registered</td></tr>"
            cron_rows = ''.join(
                f"<tr><td class='py-1.5 px-3 font-mono text-xs'>{_html.escape(str(c['name']))}</td>"
                f"<td class='py-1.5 px-3 font-mono text-xs'>{_html.escape(str(c['schedule']))}</td>"
                f"<td class='py-1.5 px-3 text-xs'>{c['runs']} / err {c['errors']}</td>"
                f"<td class='py-1.5 px-3 text-xs'>{c['last_duration_ms'] if c['last_duration_ms'] is not None else '-'} ms</td></tr>"
                for c in data['cron_jobs']
            ) or "<tr><td colspan='4' class='py-2 px-3 text-xs text-zinc-400'>No cron jobs registered</td></tr>"
            trace_rows = ''.join(
                f"<tr><td class='py-1.5 px-3 font-mono text-xs'>{_html.escape(str(t.get('method', 'GET')))} {_html.escape(str(t['path']))}</td>"
                f"<td class='py-1.5 px-3 text-xs'>{t['status']}</td>"
                f"<td class='py-1.5 px-3 text-xs'>{'htmx' if t['htmx'] else 'doc'}</td>"
                f"<td class='py-1.5 px-3 text-xs'>{t['duration_ms']} ms</td></tr>"
                for t in reversed(data['recent_requests'])
            ) or "<tr><td colspan='4' class='py-2 px-3 text-xs text-zinc-400'>No recent requests</td></tr>"
            warn_rows = ''.join(
                f"<tr><td class='py-1.5 px-3 font-mono text-xs text-amber-400'>{_html.escape(str(w.get('type', 'warn')))}</td>"
                f"<td class='py-1.5 px-3 font-mono text-xs'>{_html.escape(str(w.get('path', '')))}</td>"
                f"<td class='py-1.5 px-3 text-xs text-zinc-300'>{_html.escape(str(w.get('hint', '')))}</td></tr>"
                for w in reversed(data['warnings'])
            ) or "<tr><td colspan='3' class='py-2 px-3 text-xs text-zinc-400'>No runtime warnings</td></tr>"
            body = (
                f"<!DOCTYPE html><html><head><meta charset='utf-8'/>"
                f"<title>PyDataUI Inspector - {_html.escape(data['title'])}</title>"
                f"<link rel='stylesheet' href='{self.config.internal_prefix}/static/pydataui.css'/>"
                f"</head><body class='bg-zinc-950 text-zinc-100 p-6 font-sans'>"
                f"<div class='max-w-5xl mx-auto space-y-6'>"
                f"<div class='flex items-center justify-between border-b border-zinc-800 pb-4'>"
                f"<div><h1 class='text-2xl font-bold'>PyDataUI Live Inspector</h1>"
                f"<p class='text-xs text-zinc-400'>v{_html.escape(str(data['version']))} &middot; cache: {_html.escape(data['cache_backend'])} &middot; "
                f"admin models: {', '.join(_html.escape(m) for m in data['admin_models']) or 'none'} &middot; "
                f"ai streams: {len(data['ai_streams'])}</p></div>"
                f"<a href='{self.config.internal_prefix}/inspector.json' class='px-3 py-1.5 rounded bg-zinc-800 hover:bg-zinc-700 text-xs font-mono'>JSON</a></div>"
                f"<div class='grid grid-cols-1 md:grid-cols-2 gap-4'>"
                f"<div class='rounded-xl border border-zinc-800 bg-zinc-900/60 overflow-hidden'><div class='px-4 py-2.5 border-b border-zinc-800 font-semibold text-sm'>Routes ({len(data['pages'])})</div><table class='w-full text-left'>{page_rows}</table></div>"
                f"<div class='rounded-xl border border-zinc-800 bg-zinc-900/60 overflow-hidden'><div class='px-4 py-2.5 border-b border-zinc-800 font-semibold text-sm'>Cron Jobs ({len(data['cron_jobs'])})</div><table class='w-full text-left'>{cron_rows}</table></div>"
                f"</div>"
                f"<div class='rounded-xl border border-zinc-800 bg-zinc-900/60 overflow-hidden'><div class='px-4 py-2.5 border-b border-zinc-800 font-semibold text-sm'>Recent Requests ({len(data['recent_requests'])})</div><table class='w-full text-left'>{trace_rows}</table></div>"
                f"<div class='rounded-xl border border-zinc-800 bg-zinc-900/60 overflow-hidden'><div class='px-4 py-2.5 border-b border-zinc-800 font-semibold text-sm'>Runtime &amp; Session Guardrail Warnings ({len(data['warnings'])})</div><table class='w-full text-left'>{warn_rows}</table></div>"
                f"</div></body></html>"
            )
            return HTMLResponse(content=body, status_code=200, headers={'Cache-Control': 'no-store'})
            
    def _build_stream_ssr_response(
        self,
        html_doc: str,
        slots: List[Tuple[str, Callable]],
        session: Session,
        snapshot: Dict[str, Any],
        root_path: str,
        eval_fn: Callable,
    ) -> StreamingResponse:
        import asyncio
        import html as _html_mod
        if '</body>' in html_doc:
            head_shell, tail_rest = html_doc.rsplit('</body>', 1)
            tail_shell = '</body>' + tail_rest
        else:
            head_shell, tail_shell = html_doc, ''

        async def _stream_body():
            yield head_shell.encode('utf-8')

            async def _run_slot(slot_id: str, slot_fn: Callable) -> Tuple[str, str]:
                try:
                    slot_html = await eval_fn(slot_fn, session, snapshot, root_path)
                except Exception as exc:
                    slot_html = (
                        f"<div class='p-3 rounded-lg border border-red-300 bg-red-50 text-red-700 text-xs'>"
                        f"Stream section failed: {_html_mod.escape(str(exc))}</div>"
                    )
                return slot_id, slot_html

            tasks = [asyncio.create_task(_run_slot(sid, sfn)) for sid, sfn in slots]
            for fut in asyncio.as_completed(tasks):
                sid, slot_html = await fut
                tpl_id = f"tpl_{sid}"
                chunk = (
                    f"<template id='{tpl_id}'>{slot_html}</template>"
                    f"<script>(function(){{var s=document.getElementById('{sid}');"
                    f"var t=document.getElementById('{tpl_id}');"
                    f"if(s&&t){{var p=s.parentNode;s.replaceWith(t.content);t.remove();"
                    f"if(window.htmx&&window.htmx.process&&p){{window.htmx.process(p);}}}}}})();</script>\n"
                )
                yield chunk.encode('utf-8')

            if tail_shell:
                yield tail_shell.encode('utf-8')

        headers = {
            'Cache-Control': 'no-store',
            'X-Accel-Buffering': 'no',
        }
        ppr_ttl = getattr(self, '_pending_ppr_ttl', None)
        if ppr_ttl:
            headers['Cache-Control'] = f'public, s-maxage={ppr_ttl}, stale-while-revalidate={ppr_ttl * 2}'
            headers['X-PyDataUI-PPR'] = 'shell'
        else:
            headers['Set-Cookie'] = self._session_cookie(session)
        return StreamingResponse(_stream_body(), status_code=200, media_type='text/html; charset=utf-8', headers=headers)

    def _resolve_request_locale(self, request: Any, url_locale: Optional[str] = None) -> str:
        default_loc = str(getattr(self.config, 'default_locale', 'en') or 'en')
        if url_locale:
            return str(url_locale)
        try:
            qp = getattr(request, 'query_params', None) or {}
            q_lang = qp.get('lang')
            if q_lang:
                return str(q_lang)
        except Exception:
            pass
        supported = [str(x).lower() for x in (getattr(self.config, 'locales', None) or ())]
        cookies = getattr(request, 'cookies', None) or {}
        c_lang = cookies.get('pdu_locale')
        if c_lang and (not supported or str(c_lang).lower() in supported):
            return str(c_lang)
        headers_req = getattr(request, 'headers', {}) or {}
        accept_lang = str(headers_req.get('accept-language') or headers_req.get('Accept-Language') or '')
        if accept_lang and supported:
            for item in accept_lang.split(','):
                tag = item.split(';', 1)[0].strip().lower()
                if tag in supported:
                    return tag
                base_tag = tag.split('-', 1)[0]
                if base_tag in supported:
                    return base_tag
        return default_loc

    @staticmethod
    def _coerce_param(val: Any, annotation: Any) -> Any:
        if not isinstance(val, str):
            return val
        if annotation is int or annotation == 'int':
            try:
                return int(val)
            except ValueError:
                return val
        if annotation is float or annotation == 'float':
            try:
                return float(val)
            except ValueError:
                return val
        if annotation is bool or annotation == 'bool':
            return val.lower() in ('1', 'true', 'yes', 'on')
        return val

    @classmethod
    def _prepare_call_kwargs(cls, fn: Callable, request: Any, extra: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        sig = inspect.signature(fn)
        path_params = dict(getattr(request, 'path_params', None) or {})
        extra_dict = dict(extra or {})
        call_kwargs: Dict[str, Any] = {}
        has_var_kw = any(p.kind == inspect.Parameter.VAR_KEYWORD for p in sig.parameters.values())
        for name, param in sig.parameters.items():
            if name in ('self', 'cls') or param.kind == inspect.Parameter.VAR_KEYWORD:
                continue
            if name == 'request':
                call_kwargs['request'] = request
            elif name in extra_dict:
                call_kwargs[name] = extra_dict[name]
            elif name in path_params:
                call_kwargs[name] = cls._coerce_param(path_params[name], param.annotation)
        if has_var_kw:
            for k, v in path_params.items():
                if k not in call_kwargs:
                    call_kwargs[k] = v
            for k, v in extra_dict.items():
                if k not in call_kwargs:
                    call_kwargs[k] = v
        return call_kwargs

    async def _invoke_callable(self, fn: Callable, request: Any, extra: Optional[Dict[str, Any]] = None) -> Any:
        res = fn(**self._prepare_call_kwargs(fn, request, extra=extra))
        return await res if inspect.isawaitable(res) else res

    def _invoke_callable_sync(self, fn: Callable, request: Any, extra: Optional[Dict[str, Any]] = None) -> Any:
        res = fn(**self._prepare_call_kwargs(fn, request, extra=extra))
        if inspect.isawaitable(res):
            import asyncio
            try:
                loop = asyncio.get_event_loop()
                return (asyncio.run_coroutine_threadsafe(res, loop).result()
                        if loop.is_running() else loop.run_until_complete(res))
            except RuntimeError:
                return asyncio.run(res)
        return res

    @staticmethod
    def _inject_outlet_child(root_comp: Any, child: Any) -> bool:
        """If ``root_comp`` contains a ``pdu.outlet`` container, place ``child`` inside it."""
        if root_comp is None or not isinstance(child, Component):
            return False
        queue = [root_comp]
        visited = set()
        while queue:
            node = queue.pop(0)
            if id(node) in visited:
                continue
            visited.add(id(node))
            if str(getattr(node, 'dom_id', '')).startswith('pdu-outlet-') and hasattr(node, 'children_list'):
                node.children_list = [child]
                return True
            for attr_name in ('children_list', 'children'):
                sub = getattr(node, attr_name, None)
                if isinstance(sub, list):
                    for item in sub:
                        if isinstance(item, Component):
                            queue.append(item)
        return False

    async def _apply_layout_async(self, component: Any, layout_spec: Any, request: Any) -> Any:
        if not layout_spec or isinstance(component, (Response, HTMLResponse, PlainTextResponse, RedirectResponse, JSONResponse, StreamingResponse)):
            return component
        chain = list(layout_spec) if isinstance(layout_spec, (list, tuple)) else [layout_spec]
        cur = component
        from .dx import _ContainerContext
        from .components.layout import Box
        for layout_fn in reversed(chain):
            if not callable(layout_fn):
                continue
            items: List[Component] = []
            with _ContainerContext(items):
                wrapped = await self._invoke_callable(layout_fn, request, extra={'children': cur})
            if wrapped is not None:
                self._inject_outlet_child(wrapped, cur)
                cur = wrapped
            elif items:
                layout_box = Box(*items)
                if not self._inject_outlet_child(layout_box, cur):
                    cur = Box(*items, cur) if isinstance(cur, Component) else layout_box
                else:
                    cur = layout_box
        return cur

    def _apply_layout_sync(self, component: Any, layout_spec: Any, request: Any) -> Any:
        if not layout_spec or isinstance(component, (Response, HTMLResponse, PlainTextResponse, RedirectResponse, JSONResponse, StreamingResponse)):
            return component
        chain = list(layout_spec) if isinstance(layout_spec, (list, tuple)) else [layout_spec]
        cur = component
        from .dx import _ContainerContext
        from .components.layout import Box
        for layout_fn in reversed(chain):
            if not callable(layout_fn):
                continue
            items: List[Component] = []
            with _ContainerContext(items):
                wrapped = self._invoke_callable_sync(layout_fn, request, extra={'children': cur})
            if wrapped is not None:
                self._inject_outlet_child(wrapped, cur)
                cur = wrapped
            elif items:
                layout_box = Box(*items)
                if not self._inject_outlet_child(layout_box, cur):
                    cur = Box(*items, cur) if isinstance(cur, Component) else layout_box
                else:
                    cur = layout_box
        return cur

    def _format_metadata_head(self, meta_val: Any, request: Any, default_title: str) -> Tuple[str, str]:
        import html as html_module
        if not isinstance(meta_val, dict):
            return default_title, ""
        title = str(meta_val.get('title') or default_title)
        tags: List[str] = []
        desc = meta_val.get('description')
        if desc:
            tags.append(f'<meta name="description" content="{html_module.escape(str(desc), quote=True)}" />')
            tags.append(f'<meta property="og:description" content="{html_module.escape(str(desc), quote=True)}" />')
        tags.append(f'<meta property="og:title" content="{html_module.escape(title, quote=True)}" />')
        og_img = self._absolute_url(request, meta_val.get('og_image')) if meta_val.get('og_image') else None
        if og_img:
            tags.append(f'<meta property="og:image" content="{html_module.escape(str(og_img), quote=True)}" />')
            tags.append('<meta name="twitter:card" content="summary_large_image" />')
        canon = self._absolute_url(request, meta_val.get('canonical')) if meta_val.get('canonical') else None
        if canon:
            tags.append(f'<meta property="og:url" content="{html_module.escape(str(canon), quote=True)}" />')
            tags.append(f'<link rel="canonical" href="{html_module.escape(str(canon), quote=True)}" />')
        if meta_val.get('head_extra'):
            tags.append(str(meta_val['head_extra']))
        return title, '\n'.join(tags)

    def _build_hreflang_head(self, request: Any, base_path: str, page_locales: Any, active_url_locale: Optional[str] = None) -> str:
        """Emit SEO ``<link rel="alternate" hreflang="...">`` tags when multiple i18n locales are configured."""
        import html as html_module
        locs = [str(l).strip().strip('/') for l in (page_locales or ()) if str(l).strip()]
        if len(locs) <= 1:
            return ""
        req_path = str(getattr(getattr(request, 'url', None), 'path', '') or base_path)
        if active_url_locale and req_path.startswith(f"/{active_url_locale}/"):
            req_path = req_path[len(active_url_locale) + 1:]
        elif active_url_locale and req_path == f"/{active_url_locale}":
            req_path = "/"
        clean_base = req_path if req_path.startswith('/') else '/' + req_path
        if '{' in clean_base:
            clean_base = base_path if base_path.startswith('/') else '/' + base_path
        default_loc = str(getattr(self.config, 'default_locale', locs[0]) or locs[0]).strip().strip('/')
        links = []
        for loc in dict.fromkeys(locs):
            loc_path = f"/{loc}" if clean_base == "/" else f"/{loc}{clean_base}"
            href = self._absolute_url(request, loc_path) or loc_path
            links.append(f'<link rel="alternate" hreflang="{html_module.escape(loc, quote=True)}" href="{html_module.escape(href, quote=True)}" />')
        xdef_path = clean_base if default_loc not in locs else (f"/{default_loc}" if clean_base == "/" else f"/{default_loc}{clean_base}")
        xdef_href = self._absolute_url(request, xdef_path) or xdef_path
        links.append(f'<link rel="alternate" hreflang="x-default" href="{html_module.escape(xdef_href, quote=True)}" />')
        return '\n'.join(links)

    @staticmethod
    def _finalize_boundary_component(res: Any, captured_items: List[Component]) -> Any:
        from .components.layout import Box
        if res is not None:
            return res if isinstance(res, Component) else Component(str(res))
        if captured_items:
            return captured_items[0] if len(captured_items) == 1 else Box(*captured_items)
        return Component("")

    def _build_default_error_html(self, path: str, exc: Exception, is_htmx: bool) -> str:
        import html
        import linecache
        import traceback
        tb_str = traceback.format_exc() if self.config.debug else ''
        code_frame_html = ''
        if self.config.debug:
            try:
                tb_exc = traceback.TracebackException.from_exception(exc)
                frames = list(tb_exc.stack)
                target_frame = None
                for fr in reversed(frames):
                    if fr.filename and 'site-packages' not in fr.filename:
                        target_frame = fr
                        break
                if target_frame is None and frames:
                    target_frame = frames[-1]
                if target_frame and target_frame.lineno:
                    ln = int(target_frame.lineno)
                    start_ln = max(1, ln - 3)
                    lines = linecache.getlines(target_frame.filename)
                    if lines:
                        snippet_rows = []
                        for cur_ln in range(start_ln, min(len(lines), ln + 3) + 1):
                            raw_code = lines[cur_ln - 1].rstrip('\r\n')
                            hl = ' bg-red-200/80 font-bold text-red-950' if cur_ln == ln else ''
                            marker = '&gt;' if cur_ln == ln else ' '
                            snippet_rows.append(
                                f'<div class="px-2 py-0.5{hl}">{marker} {cur_ln:4d} | {html.escape(raw_code)}</div>'
                            )
                        code_frame_html = (
                            f'<div class="pdu-dev-error-frame mt-3 rounded border border-red-200 bg-white/80 overflow-x-auto font-mono text-xs">'
                            f'<div class="px-3 py-1.5 bg-red-100/80 text-red-800 border-b border-red-200 font-semibold">'
                            f'{html.escape(target_frame.filename)}:{ln} in {html.escape(target_frame.name)}()</div>'
                            f'{"".join(snippet_rows)}</div>'
                        )
            except Exception:
                code_frame_html = ''
        error_body = (
            f'<div class="pdu-error-boundary p-6 bg-red-50 border border-red-200 rounded-lg text-red-900 m-8 shadow-md max-w-4xl mx-auto font-sans">'
            f'<h2 class="font-bold text-xl text-red-700 flex items-center gap-2">⚠️ PyDataUI Application Error</h2>'
            f'<p class="mt-2 text-sm text-red-600 font-medium">An error occurred while rendering <code>{html.escape(path)}</code>:</p>'
            f'<div class="mt-2 font-bold text-red-800 text-sm bg-red-100 p-2 rounded">{html.escape(type(exc).__name__ if self.config.debug else "Error")}: {html.escape(str(exc) if self.config.debug else "An internal error occurred")}</div>'
            f'{code_frame_html}'
            f'<pre class="mt-3 p-4 bg-red-100/60 rounded text-xs overflow-auto font-mono text-red-900 max-h-96">{html.escape(tb_str)}</pre>'
            f'<button class="mt-4 px-4 py-2 bg-red-600 text-white rounded text-sm font-medium hover:bg-red-700 transition" onclick="window.location.reload()">Reload Page</button>'
            f'</div>'
        )
        if is_htmx:
            return error_body
        prefix = getattr(self.config, 'root_path', '') or ''
        if _current_root_path.get():
            prefix = _current_root_path.get()
        prefix = prefix.rstrip('/')
        from .compiler.templates import get_base_html
        return get_base_html(
            title="Error - " + self.config.title,
            content=error_body,
            css_url=f'{prefix}{self.config.internal_prefix}/static/pydataui.css',
            htmx_url=f'{prefix}{self.config.internal_prefix}/static/htmx.min.js',
            bridge_url=f'{prefix}{self.config.internal_prefix}/static/js/pdu-bridge.js',
            theme=getattr(self.config, 'theme', 'light'),
            palette=getattr(self.config, 'palette', 'zinc'),
        )

    def _finalize_page_response(
        self,
        content: str,
        request: Any,
        session: Session,
        target_page: Any,
        public: bool,
        is_htmx: bool,
        render_failed: bool,
        *,
        want_stream: bool = False,
        stream_slots: Optional[List[Tuple[str, Callable]]] = None,
        snapshot: Optional[Dict[str, Any]] = None,
        root_path: str = '',
        eval_stream_fn: Optional[Callable] = None,
    ) -> Any:
        cookies = getattr(request, 'cookies', None) or {}
        has_sess_cookie = bool(cookies.get('pdu-session'))
        if not has_sess_cookie:
            raw_c = str((getattr(request, 'headers', {}) or {}).get('cookie') or '')
            has_sess_cookie = 'pdu-session=' in raw_c
        cache_shell = getattr(target_page, 'cache_shell', False)
        is_anon_ppr = bool(
            cache_shell
            and (public or getattr(self._page_router.get_page(target_page.path), 'cache_shell', False))
            and not is_htmx
            and not render_failed
            and not self._is_draft_request(request)
            and not has_sess_cookie
        )
        ppr_ttl = (60 if isinstance(cache_shell, bool) else max(1, int(cache_shell))) if is_anon_ppr else None
        if want_stream and stream_slots and not render_failed and eval_stream_fn is not None:
            self._pending_ppr_ttl = ppr_ttl
            try:
                return self._build_stream_ssr_response(
                    content, stream_slots, session, snapshot or {}, root_path, eval_stream_fn
                )
            finally:
                self._pending_ppr_ttl = None
        if is_anon_ppr and ppr_ttl:
            return HTMLResponse(
                content=content,
                status_code=200,
                headers={
                    'Cache-Control': f'public, s-maxage={ppr_ttl}, stale-while-revalidate={ppr_ttl * 2}',
                    'X-PyDataUI-PPR': 'shell',
                },
            )
        resp_headers = {"Set-Cookie": self._session_cookie(session), "Cache-Control": "no-store"}
        return HTMLResponse(content=content, status_code=500 if render_failed else 200, headers=resp_headers)

    @staticmethod
    def _is_partial_htmx_request(request: Any) -> bool:
        """Return True for targeted HTMX partial requests, False for full-document hx-boost navigations."""
        headers_req = getattr(request, 'headers', {}) or {}
        hx_req = str(headers_req.get('hx-request') or headers_req.get('HX-Request') or '').lower() == 'true'
        hx_boosted = str(headers_req.get('hx-boosted') or headers_req.get('HX-Boosted') or '').lower() == 'true'
        return hx_req and not hx_boosted

    def _register_page_route(self, path: str):
        """Register (or replace) a page route (plus optional i18n locale prefixes) without duplicating FastAPI entries."""
        page = self._page_router.get_page(path)
        public, roles = self._page_security[path]
        page_locales = getattr(page, 'locales', None) or getattr(self.config, 'locales', None) or ()
        variants: List[Tuple[str, Optional[str]]] = [(path, None)]
        for loc in page_locales:
            clean_loc = str(loc).strip().strip('/')
            if not clean_loc:
                continue
            loc_path = f"/{clean_loc}" if path == "/" else f"/{clean_loc}{path}"
            if all(v[0] != loc_path for v in variants):
                variants.append((loc_path, clean_loc))

        router_routes = getattr(getattr(self.fastapi, 'router', None), 'routes', None)
        variant_paths = {vp for vp, _ in variants}
        if isinstance(router_routes, list):
            router_routes[:] = [
                r for r in router_routes
                if not (getattr(r, 'path', None) in variant_paths and 'GET' in (getattr(r, 'methods', None) or ()))
            ]

        async def render_page_async(request, session, url_locale: Optional[str] = None):
            from .state import _current_locale, _request_cache, NotFoundSignal
            t0_req = time.perf_counter()
            session.current_page = path
            scope = getattr(request, 'scope', None) or {}
            root_path = scope.get('root_path', '') or getattr(self.config, 'root_path', '') or ''
            locale = self._resolve_request_locale(request, url_locale=url_locale)
            token_root = _current_root_path.set(root_path)
            token_loc = _current_locale.set(locale)
            token_rc = _request_cache.set({})
            snapshot = self._build_state_snapshot(session)
            token_sess = _current_session.set(session)
            token_snap = _current_snapshot.set(snapshot)
            is_htmx = self._is_partial_htmx_request(request)
            render_failed = False
            target_page = self._page_router.get_page(path) or page
            from .dx import _active_stream_slots, _eval_suspense_slot_async
            stream_slots: List[Tuple[str, Callable]] = []
            want_stream = bool(getattr(target_page, 'stream', False) and not is_htmx)
            token_stream = _active_stream_slots.set(stream_slots) if want_stream else None
            opt_extra = {target_page.optional_catchall_param: ""} if getattr(target_page, 'optional_catchall_param', None) else None
            try:
                try:
                    component = await self._invoke_callable(target_page.handler, request, extra=opt_extra)
                except NotFoundSignal:
                    raise
                except Exception as page_exc:
                    seg_err_fn = getattr(target_page, 'error_handler', None)
                    if seg_err_fn is None:
                        raise
                    render_failed = True
                    from .dx import _ContainerContext
                    err_items: List[Component] = []
                    with _ContainerContext(err_items):
                        err_res = await self._invoke_callable(seg_err_fn, request, extra={"error": page_exc, "exc": page_exc})
                    component = self._finalize_boundary_component(err_res, err_items)
                if getattr(target_page, 'layout', None) is not None:
                    component = await self._apply_layout_async(component, target_page.layout, request)
                if isinstance(component, (Response, HTMLResponse, PlainTextResponse,
                                          RedirectResponse, JSONResponse, StreamingResponse)):
                    return component
                render_handler = lambda: component
                if is_htmx:
                    content = self._renderer.render_fragment(render_handler, snapshot)
                else:
                    base_title = target_page.title or self.config.title
                    head_extra = ''
                    if callable(getattr(target_page, 'metadata', None)):
                        meta_res = await self._invoke_callable(target_page.metadata, request, extra=opt_extra)
                        base_title, head_extra = self._format_metadata_head(meta_res, request, base_title)
                    hreflang_head = self._build_hreflang_head(request, path, page_locales, active_url_locale=url_locale)
                    if hreflang_head:
                        head_extra = f"{head_extra}\n{hreflang_head}".strip()
                    content = self._renderer.render_page(render_handler, snapshot, title=base_title, head_extra=head_extra)
            except NotFoundSignal:
                if self._not_found_handler is not None:
                    nf_html = await self._render_custom_boundary(self._not_found_handler, request, session, default_title="404 - Not Found")
                    return HTMLResponse(nf_html, status_code=404, headers={"Cache-Control": "no-store"})
                return PlainTextResponse("Not Found", status_code=404)
            except Exception as e:
                render_failed = True
                import traceback
                print(f"\n[PyDataUI Render Error] In page handler for '{path}': {e}")
                traceback.print_exc()
                if self._error_page_handler is not None:
                    content = await self._render_custom_boundary(self._error_page_handler, request, session, exc=e, default_title="Error - " + self.config.title)
                else:
                    content = self._build_default_error_html(path, e, is_htmx)
            finally:
                self._record_request_trace('GET', path, is_htmx, render_failed, t0_req, session=session)
                if token_stream is not None:
                    _active_stream_slots.reset(token_stream)
                _current_session.reset(token_sess)
                _current_snapshot.reset(token_snap)
                _request_cache.reset(token_rc)
                _current_locale.reset(token_loc)
                _current_root_path.reset(token_root)

            return self._finalize_page_response(
                content, request, session, target_page, public, is_htmx, render_failed,
                want_stream=want_stream, stream_slots=stream_slots, snapshot=snapshot,
                root_path=root_path, eval_stream_fn=_eval_suspense_slot_async,
            )

        def render_page(request, session, url_locale: Optional[str] = None):
            from .state import _current_locale, _request_cache, NotFoundSignal
            t0_req = time.perf_counter()
            session.current_page = path
            scope = getattr(request, 'scope', None) or {}
            root_path = scope.get('root_path', '') or getattr(self.config, 'root_path', '') or ''
            locale = self._resolve_request_locale(request, url_locale=url_locale)
            token_root = _current_root_path.set(root_path)
            token_loc = _current_locale.set(locale)
            token_rc = _request_cache.set({})
            snapshot = self._build_state_snapshot(session)
            token_sess = _current_session.set(session)
            token_snap = _current_snapshot.set(snapshot)
            is_htmx = self._is_partial_htmx_request(request)
            render_failed = False
            target_page = self._page_router.get_page(path) or page
            opt_extra = {target_page.optional_catchall_param: ""} if getattr(target_page, 'optional_catchall_param', None) else None
            try:
                try:
                    component = self._invoke_callable_sync(target_page.handler, request, extra=opt_extra)
                except NotFoundSignal:
                    raise
                except Exception as page_exc:
                    seg_err_fn = getattr(target_page, 'error_handler', None)
                    if seg_err_fn is None:
                        raise
                    render_failed = True
                    from .dx import _ContainerContext
                    err_items_s: List[Component] = []
                    with _ContainerContext(err_items_s):
                        err_res_s = self._invoke_callable_sync(seg_err_fn, request, extra={"error": page_exc, "exc": page_exc})
                    component = self._finalize_boundary_component(err_res_s, err_items_s)
                if getattr(target_page, 'layout', None) is not None:
                    component = self._apply_layout_sync(component, target_page.layout, request)
                if isinstance(component, (Response, HTMLResponse, PlainTextResponse,
                                          RedirectResponse, JSONResponse, StreamingResponse)):
                    return component
                render_handler = lambda: component
                if is_htmx:
                    content = self._renderer.render_fragment(render_handler, snapshot)
                else:
                    base_title = target_page.title or self.config.title
                    head_extra = ''
                    if callable(getattr(target_page, 'metadata', None)):
                        meta_res = self._invoke_callable_sync(target_page.metadata, request, extra=opt_extra)
                        base_title, head_extra = self._format_metadata_head(meta_res, request, base_title)
                    hreflang_head = self._build_hreflang_head(request, path, page_locales, active_url_locale=url_locale)
                    if hreflang_head:
                        head_extra = f"{head_extra}\n{hreflang_head}".strip()
                    content = self._renderer.render_page(render_handler, snapshot, title=base_title, head_extra=head_extra)
            except NotFoundSignal:
                if self._not_found_handler is not None:
                    import asyncio
                    nf_html = asyncio.run(self._render_custom_boundary(self._not_found_handler, request, session, default_title="404 - Not Found"))
                    return HTMLResponse(nf_html, status_code=404, headers={"Cache-Control": "no-store"})
                return PlainTextResponse("Not Found", status_code=404)
            except Exception as e:
                render_failed = True
                import traceback
                print(f"\n[PyDataUI Render Error] In page handler for '{path}': {e}")
                traceback.print_exc()
                if self._error_page_handler is not None:
                    import asyncio
                    content = asyncio.run(self._render_custom_boundary(self._error_page_handler, request, session, exc=e, default_title="Error - " + self.config.title))
                else:
                    content = self._build_default_error_html(path, e, is_htmx)
            finally:
                self._record_request_trace('GET', path, is_htmx, render_failed, t0_req, session=session)
                _current_session.reset(token_sess)
                _current_snapshot.reset(token_snap)
                _request_cache.reset(token_rc)
                _current_locale.reset(token_loc)
                _current_root_path.reset(token_root)

            return self._finalize_page_response(
                content, request, session, target_page, public, is_htmx, render_failed
            )

        use_async = (
            inspect.iscoroutinefunction(page.handler)
            or getattr(page, 'stream', False)
            or self._error_page_handler is not None
            or getattr(page, 'error_handler', None) is not None
            or callable(getattr(page, 'metadata', None))
            or bool(getattr(page, 'layout', None))
        )
        for reg_path, url_loc in variants:
            if use_async:
                def _bind_async(rp=reg_path, uloc=url_loc):
                    @self._engine.get(rp)
                    async def page_handler(request):
                        import asyncio
                        request = request_context(request, self)
                        def authorize():
                            session = self._get_session(request)
                            with session.lock:
                                return self._guard_request(request, session, roles=roles, public=public)
                        denied = await asyncio.to_thread(authorize)
                        session = self._get_session(request)
                        if denied is not None:
                            headers_req = getattr(request, 'headers', {}) or {}
                            accept = headers_req.get('accept') or headers_req.get('Accept') or headers_req.get('sec-fetch-dest') or ''
                            if (getattr(denied, 'status_code', None) == 401
                                    and ('text/html' in str(accept).lower() or accept == 'document')
                                    and self._page_router.get_page('/login')
                                    and rp != '/login'):
                                return self._login_redirect(request, session, rp)
                            return denied
                        with self._request_context(request):
                            return await render_page_async(request, session, url_locale=uloc)
                _bind_async()
            else:
                def _bind_sync(rp=reg_path, uloc=url_loc):
                    @self._engine.get(rp)
                    def page_handler(request):
                        request = request_context(request, self)
                        session = self._get_session(request)
                        with session.lock:
                            denied = self._guard_request(request, session, roles=roles, public=public)
                            if denied is not None:
                                headers_req = getattr(request, 'headers', {}) or {}
                                accept = headers_req.get('accept') or headers_req.get('Accept') or headers_req.get('sec-fetch-dest') or ''
                                if (getattr(denied, 'status_code', None) == 401
                                        and ('text/html' in str(accept).lower() or accept == 'document')
                                        and self._page_router.get_page('/login')
                                        and rp != '/login'):
                                    return self._login_redirect(request, session, rp)
                                return denied
                            with self._request_context(request):
                                return render_page(request, session, url_locale=uloc)
                _bind_sync()
            
    def _handle_event(self, request: Any, state_name: str, method_name: str) -> Any:
        t0_evt = time.perf_counter()
        request = request_context(request, self)
        session = self._get_session(request)
        cls = StateMeta._registry.get(state_name)
        if not cls or method_name not in cls.get_event_handlers():
            return PlainTextResponse('Action not found', status_code=404)
        if state_name == 'LoginState' and not self.auth:
            return PlainTextResponse('Authentication not configured', status_code=401)
        public = (state_name == 'LoginState' and method_name == 'login') or (state_name == 'ActionState' and not getattr(cls, '__roles__', ()))
        with session.lock:
            denied = self._guard_request(request, session, scope='write', roles=cls.__roles__,
                                         public=public, force_csrf=True)
            if denied is not None:
                return denied
            with self._request_context(request):
                try:
                    return self._render_event(request, state_name, method_name)
                finally:
                    self._record_request_trace('POST', f"/_pdu/event/{state_name}.{method_name}", True, False, t0_evt, session=session)

    def _render_event(self, request: Any, state_name: str, method_name: str) -> Any:
        """Handle an event from HTMX with full error boundary and graceful degradation."""
        import html
        session = self._get_session(request)
        scope = getattr(request, 'scope', None) or {}
        root_path = scope.get('root_path', '') or getattr(self.config, 'root_path', '') or ''
        token_root = _current_root_path.set(root_path)
        token_sess = _current_session.set(session)
        from .state import _is_event_handling
        token_evt = _is_event_handling.set(True)
        try:
            if state_name not in session.state_instances:
                if state_name in StateMeta._registry:
                    session.state_instances[state_name] = StateMeta._registry[state_name]()
                else:
                    return PlainTextResponse("State not found", status_code=404)
                    
            state_instance = session.state_instances[state_name]
            
            # Robust parsing of kwargs from query, form, and json body
            req_ctx = request_context(request, self)
            kwargs: Dict[str, Any] = {}
            try:
                qp = req_ctx.query_params
                if isinstance(qp, (dict, Mapping)) or hasattr(qp, 'items'):
                    kwargs.update(dict(qp))
            except Exception:
                pass
            try:
                f = req_ctx.form()
                if isinstance(f, (dict, Mapping)) or hasattr(f, 'items'):
                    kwargs.update(dict(f))
            except Exception:
                pass
            try:
                j = req_ctx.json()
                if isinstance(j, (dict, Mapping)) or hasattr(j, 'items'):
                    kwargs.update(dict(j))
            except Exception:
                pass

            # Only the targeted state receives declared client-editable fields.
            inputs = {k: v for k, v in kwargs.items()
                      if k in state_instance.get_input_fields()}
            forbidden = set(kwargs) & (set(state_instance.get_state_vars()) -
                                       state_instance.get_input_fields())
            if forbidden:
                return JSONResponse({'error': 'Read-only input field'}, status_code=422)
            if hasattr(state_instance, '_dirty_fields') and isinstance(state_instance._dirty_fields, set):
                state_instance._dirty_fields.clear()
            try:
                state_instance.from_dict(inputs)
            except ValueError:
                return JSONResponse({'error': 'Invalid state input'}, status_code=422)

            # Synchronize client form/input values into procedural session_state
            if 'dx_session_state' not in session.data:
                session.data['dx_session_state'] = {}
            for k, v in kwargs.items():
                if not k.startswith('_') and k != 'csrf_token':
                    session.data['dx_session_state'][k] = v
            from .session import _fast_clone
            dx_snapshot_before = _fast_clone(session.data.get('dx_session_state', {}))

            handler_error = None
            res = None
            if hasattr(state_instance, method_name):
                func = getattr(state_instance, method_name)
                import inspect
                sig = inspect.signature(func)
                has_var_keyword = any(p.kind == inspect.Parameter.VAR_KEYWORD for p in sig.parameters.values())
                if has_var_keyword:
                    call_kwargs = kwargs
                else:
                    accepted_param_names = [p.name for p in sig.parameters.values() if p.name not in ('self', 'cls')]
                    call_kwargs = {k: v for k, v in kwargs.items() if k in accepted_param_names}
                    # Fallback for single argument with mismatched name (e.g. id -> item_id)
                    if len(accepted_param_names) == 1 and len(kwargs) == 1 and not call_kwargs:
                        call_kwargs = {accepted_param_names[0]: next(iter(kwargs.values()))}
                try:
                    res = func(**call_kwargs)
                    if inspect.isawaitable(res):
                        import asyncio
                        try:
                            loop = asyncio.get_event_loop()
                            if loop.is_running():
                                fut = asyncio.run_coroutine_threadsafe(res, loop)
                                fut.result()
                            else:
                                loop.run_until_complete(res)
                        except RuntimeError:
                            asyncio.run(res)
                except Exception as e:
                    import traceback
                    handler_error = f"{type(e).__name__}: {e}" if self.config.debug else "Action failed"
                    print(f"\n[PyDataUI Event Error] In {state_name}.{method_name}(): {e}")
                    traceback.print_exc()

            # Handle explicit Response returns or procedural switch_page redirects
            if isinstance(res, (Response, HTMLResponse, PlainTextResponse, RedirectResponse, JSONResponse, StreamingResponse)):
                return res

            dx_state = session.data.get('dx_session_state', {})
            if isinstance(dx_state, dict):
                if '_redirect_url' in dx_state:
                    target_url = dx_state.pop('_redirect_url')
                    return HTMLResponse('', headers={'HX-Redirect': target_url, 'Location': target_url})
                if dx_state.pop('_rerun_requested', False):
                    scope = dx_state.pop('_rerun_scope', 'app')
                    if scope == 'app':
                        return HTMLResponse('', headers={'HX-Refresh': 'true'})
            
            if state_name == 'LoginState' and self.auth:
                if method_name == 'login' and state_instance.token:
                    old = session
                    self._session_manager.delete_session(old.session_id)
                    session = self._session_manager.create_session()
                    request._pdu_session = session
                    session.data['auth_token'] = state_instance.token
                    user = self.auth.verify_token(state_instance.token)
                    session.data['auth_user_id'] = user.id
                    return HTMLResponse('', headers={'Set-Cookie': self._session_cookie(session),
                                                      'HX-Redirect': self._post_login_target(request),
                                                      'Cache-Control': 'no-store'})
                if method_name == 'logout':
                    self.auth.revoke_token(session.data.get('auth_token', ''))
                    self._session_manager.delete_session(session.session_id)
                    return HTMLResponse('', headers={'Set-Cookie': 'pdu-session=; Path=/; HttpOnly; SameSite=Lax; Max-Age=0',
                                                      'HX-Redirect': self._request_root_path(request) + '/login',
                                                      'Cache-Control': 'no-store'})

            # Re-render the current page fragment
            headers_req = getattr(request, 'headers', {})
            current_url = headers_req.get('hx-current-url') or headers_req.get('HX-Current-URL') or headers_req.get('referer') or headers_req.get('Referer') or ''
            if current_url:
                from urllib.parse import urlparse
                path = urlparse(current_url).path
                if path and self._page_router.get_page(path):
                    session.current_page = path

            page_path = session.current_page or '/'
            page = self._page_router.get_page(page_path)
            if not page:
                all_pages = self._page_router.get_all_pages()
                page = all_pages[0] if all_pages else None
            if not page:
                return HTMLResponse("", status_code=200)
                
            public, roles = self._page_security.get(page.path if hasattr(page, 'path') else page_path, (False, ()))
            denied = self._guard_request(request, session, roles=roles, public=public)
            if denied is not None:
                return denied
            snapshot = self._build_state_snapshot(session)
            token_snap = _current_snapshot.set(snapshot)
            target_page = self._page_router.get_page(page_path) or page
            headers_req = getattr(request, 'headers', {})
            target_header = (headers_req.get('hx-target') or headers_req.get('HX-Target') or '').strip()
            clean_target = target_header.lstrip('#')
            hx_req = str((headers_req.get('hx-request') or headers_req.get('HX-Request') or '')).lower() == 'true'
            use_partial = bool(getattr(self.config, 'partial_re_render', False))
            struct_vars: set = set()
            tok_partial = _emit_partial_binds.set(use_partial)
            tok_struct = _structural_state_vars.set(struct_vars)
            tok_seq = _partial_bind_seq.set({} if use_partial else None)
            oob_reswap = False
            try:
                if clean_target and clean_target in self._fragment_handlers:
                    frag_fn = self._fragment_handlers[clean_target]
                    res = (frag_fn(request=request) if 'request' in inspect.signature(frag_fn).parameters else frag_fn())
                else:
                    res = (target_page.handler(request=request) if 'request' in inspect.signature(target_page.handler).parameters
                           else target_page.handler())
                if inspect.isawaitable(res):
                    import asyncio
                    try:
                        loop = asyncio.get_event_loop()
                        if loop.is_running():
                            fut = asyncio.run_coroutine_threadsafe(res, loop)
                            component = fut.result()
                        else:
                            component = loop.run_until_complete(res)
                    except RuntimeError:
                        component = asyncio.run(res)
                else:
                    component = res
                if isinstance(component, (Response, HTMLResponse, PlainTextResponse,
                                          RedirectResponse, JSONResponse, StreamingResponse)):
                    return component

                target_comp = None
                if target_header and target_header not in ('pdu-root', '#pdu-root'):
                    from .components.base import find_component_by_id
                    target_comp = find_component_by_id(component, target_header)

                if target_comp is not None:
                    # Targeted partial re-render: render only the modified component subtree
                    content = target_comp.render(snapshot)
                else:
                    oob_content = None
                    if (
                        use_partial
                        and hx_req
                        and not handler_error
                        and isinstance(component, Component)
                        and dx_snapshot_before == session.data.get('dx_session_state', {})
                        and hasattr(state_instance, 'get_dirty_fields')
                    ):
                        dirty_fields = set(state_instance.get_dirty_fields() or ())
                        if dirty_fields and all((state_name, df) not in struct_vars for df in dirty_fields):
                            matched_nodes: List[Tuple[str, Any]] = []
                            seen_fields: set = set()

                            def _walk_oob(node: Any) -> None:
                                if node is None:
                                    return
                                ch = getattr(node, 'children', None)
                                if isinstance(ch, list) and len(ch) == 1 and isinstance(ch[0], StateVarRef):
                                    ref = ch[0]
                                    if ref.state_cls_name == state_name and ref.field_name in dirty_fields:
                                        matched_nodes.append((ref.field_name, node))
                                        seen_fields.add(ref.field_name)
                                        return
                                for attr_name in ('children_list', 'children', 'cols'):
                                    nested = getattr(node, attr_name, None)
                                    if isinstance(nested, (list, tuple)):
                                        for item in nested:
                                            _walk_oob(item)

                            _walk_oob(component)
                            if matched_nodes and dirty_fields.issubset(seen_fields):
                                rendered_parts = []
                                for _, node in matched_nodes:
                                    node.props['hx-swap-oob'] = 'outerHTML'
                                    try:
                                        rendered_parts.append(node.render(snapshot))
                                    finally:
                                        node.props.pop('hx-swap-oob', None)
                                oob_content = "".join(rendered_parts)
                                oob_reswap = True

                    if oob_content is not None:
                        content = oob_content
                    else:
                        content = self._renderer.render_fragment(lambda: component, snapshot)
            except Exception as e:
                import traceback
                print(f"\n[PyDataUI Render Error] While re-rendering page fragment '{page_path}': {e}")
                traceback.print_exc()
                tb_str = traceback.format_exc() if self.config.debug else ''
                content = (
                    f'<div class="pdu-error-boundary p-6 bg-red-50 border border-red-200 rounded-lg text-red-900 m-4 shadow-md font-sans">'
                    f'<h3 class="font-bold text-lg text-red-700 flex items-center gap-2">⚠️ Page Re-render Error</h3>'
                    f'<p class="mt-2 text-sm text-red-600 font-semibold">{html.escape(str(e) if self.config.debug else "An internal error occurred")}</p>'
                    f'<pre class="mt-3 p-3 bg-red-100 rounded text-xs overflow-auto font-mono text-red-800 max-h-60">{html.escape(tb_str)}</pre>'
                    f'<button class="mt-4 px-4 py-2 bg-red-600 text-white rounded text-sm font-medium hover:bg-red-700 transition" onclick="window.location.reload()">Reload Page</button>'
                    f'</div>'
                )
            finally:
                _partial_bind_seq.reset(tok_seq)
                _structural_state_vars.reset(tok_struct)
                _emit_partial_binds.reset(tok_partial)
                _current_snapshot.reset(token_snap)
            
            # Prepend toast/alert banner if handler raised an exception
            if handler_error:
                error_toast = (
                    f'<div id="pdu-action-error" class="fixed top-4 right-4 z-[9999] max-w-md bg-red-600 text-white p-4 rounded-lg shadow-2xl border border-red-400 flex items-start gap-3" style="position:fixed;top:1rem;right:1rem;z-index:9999;max-width:28rem;background:#dc2626;color:#ffffff;padding:1rem;border-radius:0.5rem;box-shadow:0 20px 25px -5px rgba(0,0,0,0.3);">'
                    f'<div style="flex:1;">'
                    f'<div style="font-weight:bold;font-size:0.875rem;">Action Failed ({state_name}.{method_name})</div>'
                    f'<div style="font-size:0.75rem;margin-top:0.25rem;color:#fee2e2;">{html.escape(handler_error)}</div>'
                    f'</div>'
                    f'<button type="button" style="background:none;border:none;color:#ffffff;font-weight:bold;font-size:1.25rem;line-height:1;cursor:pointer;padding:0;margin-left:0.5rem;" onclick="this.closest(\'#pdu-action-error\').remove()">&times;</button>'
                    f'</div>'
                )
                content = error_toast + content

            resp_headers = {"Set-Cookie": self._session_cookie(session), "Cache-Control": "no-store"}
            if oob_reswap:
                resp_headers["HX-Reswap"] = "none"
            push_url = session.data.pop('_pdu_push_url', None)
            if push_url:
                resp_headers['HX-Push-Url'] = push_url
            if hasattr(state_instance, 'get_dirty_fields'):
                dirty = state_instance.get_dirty_fields()
                if dirty:
                    resp_headers["X-PDU-Dirty"] = ",".join(sorted(dirty))
            # Progressive Post/Redirect/Get for standard non-JS <form method="POST"> submissions
            accept_hdr = str(headers_req.get('accept') or headers_req.get('Accept') or '').lower()
            if not hx_req and 'text/html' in accept_hdr:
                prg_target = str(kwargs.get('_redirect_after') or page_path or '/')
                return RedirectResponse(prg_target, status_code=303, headers={'Set-Cookie': self._session_cookie(session)})
            return HTMLResponse(content=content, status_code=200, headers=resp_headers)
        finally:
            _is_event_handling.reset(token_evt)
            _current_session.reset(token_sess)
            _current_root_path.reset(token_root)
    def _register_api_endpoints(self):
        """Ensure state and REST API endpoints are registered on the engine."""
        self._api_generator.generate_state_endpoints(self._engine, self._session_manager)

    def setup_auth(self, auth_manager, *, allow_registration=False):
        if self.auth is not None:
            raise ValueError('Authentication is already configured')
        self.auth = auth_manager
        self._engine.auth = auth_manager

        from .storage import parse_storage_backend, create_auth_store, MemoryAuthStore
        from .auth.manager import _UsersDictProxy, _ApiKeysDictProxy, _UsersByUsernameProxy
        backend_type, target = parse_storage_backend(self.config.storage)
        if backend_type in ("sqlite", "postgres", "redis") and hasattr(auth_manager, '_store') and isinstance(auth_manager._store, MemoryAuthStore):
            persistent_auth = create_auth_store(self.config.storage)
            for u in auth_manager._store.get_all_users().values():
                persistent_auth.save_user(u)
            for d, k in auth_manager._store.get_all_api_keys().items():
                persistent_auth.save_api_key(d, k)
            auth_manager._store = persistent_auth
            auth_manager.users = _UsersDictProxy(persistent_auth)
            auth_manager.api_keys = _ApiKeysDictProxy(persistent_auth)
            auth_manager.users_by_username = _UsersByUsernameProxy(persistent_auth)

        def body_of(request):
            try:
                value = request.json() if callable(getattr(request, 'json', None)) else {}
                return value if isinstance(value, dict) else {}
            except (ValueError, TypeError):
                return {}

        def guard(request, scope='read', public=False):
            session = self._get_session(request)
            if not public and self.auth.request_token(request).startswith('pdu_live_'):
                return JSONResponse({'error': 'User sign-in required for key management'}, status_code=403)
            return self._guard_request(request, session, scope=scope, public=public)

        @self._engine.post('/api/auth/login')
        def login_handler(request):
            request = request_context(request, self)
            denied = guard(request, 'write', public=True)
            if denied is not None:
                return denied
            body = body_of(request)
            client_ip = None
            client = getattr(request, 'client', None)
            if client and hasattr(client, 'host'):
                client_ip = client.host
            elif isinstance(client, str):
                client_ip = client
            else:
                client_ip = getattr(request, 'remote_addr', None)

            try:
                token = self.auth.authenticate(body.get('username'), body.get('password'), client_ip=client_ip)
            except AuthenticationThrottledError as throttled:
                return JSONResponse({'error': str(throttled)}, status_code=429)

            if not token:
                return PlainTextResponse('Invalid credentials', status_code=401)
            old = self._get_session(request)
            self.auth.revoke_token(old.data.get('auth_token', ''))
            self._session_manager.delete_session(old.session_id)
            session = self._session_manager.create_session()
            user = self.auth.verify_token(token)
            session.data.update(auth_token=token, auth_user_id=user.id)
            request._pdu_session = session
            return JSONResponse({'token': token}, headers={'Set-Cookie': self._session_cookie(session),
                                                          'Cache-Control': 'no-store'})

        @self._engine.post('/api/auth/logout')
        def logout_handler(request):
            request = request_context(request, self)
            denied = guard(request, 'write')
            if denied is not None:
                return denied
            session = self._get_session(request)
            self.auth.revoke_token(self.auth.request_token(request))
            self.auth.revoke_token(session.data.get('auth_token', ''))
            self._session_manager.delete_session(session.session_id)
            return JSONResponse({'status': 'ok'}, headers={'Set-Cookie': 'pdu-session=; Path=/; HttpOnly; SameSite=Lax; Max-Age=0'})

        @self._engine.get('/api/auth/me')
        def me_handler(request):
            request = request_context(request, self)
            denied = self._guard_request(request, self._get_session(request))
            if denied is not None:
                return denied
            return {'user': self.auth.require_auth_middleware(request).public_dict()}

        @self._engine.post('/api/auth/register')
        def register_handler(request):
            request = request_context(request, self)
            if not allow_registration:
                return PlainTextResponse('Registration disabled', status_code=403)
            denied = guard(request, 'write', public=True)
            if denied is not None:
                return denied
            body = body_of(request)
            if 'roles' in body:
                return PlainTextResponse('Roles are assigned by administrators', status_code=400)
            try:
                user = self.auth.add_user(body.get('username'), body.get('password'), body.get('email', ''))
                return {'user': user.public_dict()}
            except ValueError as exc:
                return PlainTextResponse(str(exc), status_code=400)

        @self._engine.get('/api/auth/keys')
        def get_keys_handler(request):
            request = request_context(request, self)
            denied = guard(request)
            if denied is not None:
                return denied
            user = self.auth.require_auth_middleware(request)
            return {'keys': [k.public_dict() for k in self.auth.list_api_keys(user.id)]}

        @self._engine.post('/api/auth/keys')
        def create_key_handler(request):
            request = request_context(request, self)
            denied = guard(request, 'write')
            if denied is not None:
                return denied
            user = self.auth.require_auth_middleware(request)
            body = body_of(request)
            try:
                key = self.auth.create_api_key(body.get('name', 'Key'), user.id,
                                               body.get('scopes', ['read']), body.get('expires_days'))
                return {'key': {**key.public_dict(), 'key': key.key}}
            except ValueError as exc:
                return PlainTextResponse(str(exc), status_code=400)

        @self._engine.delete('/api/auth/keys/{key_id}')
        def delete_key_handler(request, key_id: str):
            request = request_context(request, self)
            denied = guard(request, 'write')
            if denied is not None:
                return denied
            user = self.auth.require_auth_middleware(request)
            if not self.auth.revoke_api_key(key_id, user_id=user.id):
                return PlainTextResponse('Key not found', status_code=404)
            return {'status': 'ok'}

    def stop(self) -> None:
        """Stop any running background ASGI server and public tunnel owned by this App."""
        tunnel = getattr(self, "_tunnel", None)
        if tunnel is not None:
            try:
                tunnel.stop_tunnel()
            except Exception:
                pass
            self._tunnel = None
        self._public_url = None

        if hasattr(self._engine, "stop"):
            try:
                self._engine.stop()
            except Exception:
                pass

        with App._active_servers_lock:
            stale_keys = [k for k, v in App._active_servers.items() if v is self]
            for k in stale_keys:
                App._active_servers.pop(k, None)

    def _display_notebook_banner(
        self,
        local_url: str,
        public_url: Optional[str] = None,
        inline: bool = False,
        height: int = 640,
    ) -> None:
        """Render clickable URLs (and optional inline iframe) cleanly in Jupyter / Google Colab."""
        try:
            from IPython.display import display, HTML, IFrame
            links_html = f'<a href="{local_url}" target="_blank" style="color:#60a5fa;font-weight:600;">{local_url}</a>'
            pub_block = ""
            if public_url:
                pub_block = (
                    f'<div style="margin-top:6px;">Public URL (Cloudflare Quick Tunnel): '
                    f'<a href="{public_url}" target="_blank" style="color:#34d399;font-weight:700;">{public_url}</a></div>'
                )
            card_html = (
                '<div style="padding:12px 16px;border-radius:10px;border:1px solid #3f3f46;'
                'background:#18181b;color:#f4f4f5;font-family:system-ui,sans-serif;font-size:13px;">'
                f'<div style="font-weight:700;margin-bottom:4px;">PyDataUI v{self.config.version} running</div>'
                f'<div>Local URL: {links_html}</div>'
                f'{pub_block}'
                '</div>'
            )
            display(HTML(card_html))
            if inline:
                display(IFrame(src=public_url or local_url, width="100%", height=height))
        except Exception:
            pass

    def run(
        self,
        host: Optional[str] = None,
        port: Optional[int] = None,
        reload: bool = False,
        workers: int = 1,
        share: bool = False,
        auth: Optional[Any] = None,
        desktop: bool = False,
        mobile_preview: bool = False,
        inline: Optional[bool] = None,
        block: Optional[bool] = None,
    ) -> 'App':
        """Run the application (supports standard scripts, CLI, threads, and Jupyter/Colab notebooks)."""
        if os.environ.get("PYDATAUI_IN_FACTORY") == "1":
            return self
        if reload:
            self.config.reload = True
            os.environ["PYDATAUI_RELOAD"] = "1"

        if auth:
            self.setup_auth(auth)
            
        self._register_api_endpoints()

        # Auto-upgrade to SQLite WAL storage if running multiple workers without persistent store
        if workers > 1:
            from .storage import MemorySessionStore, SQLiteSessionStore, SQLiteAuthStore
            if isinstance(self._session_manager._store, MemorySessionStore):
                default_db = ".pydataui_storage.db"
                sqlite_session = SQLiteSessionStore(default_db)
                if "PYDATAUI_SESSION_SECRET" not in os.environ:
                    shared_secret = sqlite_session.get_or_create_cluster_secret()
                    self.config.session_secret = shared_secret
                    self._session_manager._secret = shared_secret.encode('utf-8')
                for sid, s in list(self._session_manager._active_sessions.items()):
                    sqlite_session.save(sid, s.to_dict(), s.last_accessed)
                self._session_manager._store = sqlite_session

                if self.auth and hasattr(self.auth, '_store'):
                    from .storage import MemoryAuthStore
                    from .auth.manager import _UsersDictProxy, _ApiKeysDictProxy, _UsersByUsernameProxy
                    if isinstance(self.auth._store, MemoryAuthStore):
                        sqlite_auth = SQLiteAuthStore(default_db)
                        for u in self.auth._store.get_all_users().values():
                            sqlite_auth.save_user(u)
                        for d, k in self.auth._store.get_all_api_keys().items():
                            sqlite_auth.save_api_key(d, k)
                        self.auth._store = sqlite_auth
                        self.auth.users = _UsersDictProxy(sqlite_auth)
                        self.auth.api_keys = _ApiKeysDictProxy(sqlite_auth)
                        self.auth.users_by_username = _UsersByUsernameProxy(sqlite_auth)
                print(f'  [Storage] Multi-worker mode enabled ({workers} workers). Auto-configured SQLite WAL storage at {default_db}', flush=True)

        h = host or self.config.host
        p = int(port or self.config.port)
        in_loop = _has_running_event_loop()
        in_notebook = _is_notebook_env()
        in_subthread = threading.current_thread() is not threading.main_thread()
        is_preview = mobile_preview or getattr(self.config, 'mobile_preview', False)
        should_block = bool(block) if block is not None else not (in_loop or in_notebook or bool(inline))

        # Stop any earlier PyDataUI notebook/background server on this host/port so cell re-runs never fail
        with App._active_servers_lock:
            prev_app = App._active_servers.get((h, p))
        if prev_app is not None:
            prev_app.stop()
            time.sleep(0.15)

        if (in_loop or in_notebook or in_subthread) and _port_is_in_use(h, p):
            free_p = _pick_available_port(h, p)
            if free_p != p:
                print(f'  [Port] Port {p} already in use; automatically switched to http://{h}:{free_p}', flush=True)
                p = free_p

        connect_host = _normalize_connect_host(h)
        can_run_background = (workers == 1 and not reload and hasattr(self._engine, "start_background"))

        if can_run_background:
            from .shell.tauri import wait_for_server

            # Start ASGI server FIRST so local port is live before creating any public tunnel
            log_level = "warning" if (in_notebook or in_loop or desktop) else "info"
            server, thread, _ = self._engine.start_background(host=h, port=p, log_level=log_level)
            with App._active_servers_lock:
                App._active_servers[(h, p)] = self
            wait_for_server(f"http://{connect_host}:{p}{self.config.internal_prefix}/health", timeout=8.0)

            print(f'\n  PyDataUI v{self.config.version}', flush=True)
            print(f'  Running on http://{h}:{p}', flush=True)

            if share:
                from .tunnel import TunnelManager
                self._tunnel = TunnelManager(port=p, host=h)
                url = self._tunnel.create_tunnel(p, host=h)
                self._public_url = url
                if url:
                    provider_label = f" ({self._tunnel._provider_name})" if getattr(self._tunnel, '_provider_name', None) else ""
                    print(f'  Public URL{provider_label}: {url}', flush=True)
                else:
                    print('  [Warning] Could not establish public tunnel. Falling back to local URL.', flush=True)

            print(f'  API docs at http://{h}:{p}/docs and http://{h}:{p}{self.config.api_prefix}/docs', flush=True)
            print(f'  REST API root at http://{h}:{p}{self.config.api_prefix}\n', flush=True)

            if is_preview:
                print(f'  📱 Mobile Simulator: http://{h}:{p}{self.config.internal_prefix}/preview', flush=True)
                print('  📲 Scan QR code on preview page to test on physical phone (No Xcode / Android Studio needed!)\n', flush=True)

            if in_notebook:
                self._display_notebook_banner(
                    local_url=f"http://{connect_host}:{p}",
                    public_url=self._public_url,
                    inline=bool(inline),
                )

            if desktop:
                from .shell.window import open_desktop_window
                window_target = f"http://{connect_host}:{p}{self.config.internal_prefix}/preview" if is_preview else f"http://{connect_host}:{p}"
                proc = open_desktop_window(window_target, title=self.config.title)
                if proc:
                    try:
                        proc.wait()
                    except KeyboardInterrupt:
                        proc.terminate()
                else:
                    try:
                        while thread.is_alive() and not getattr(server, "should_exit", False):
                            time.sleep(0.5)
                    except KeyboardInterrupt:
                        pass
                self.stop()
                return self

            if should_block:
                try:
                    while thread.is_alive() and not getattr(server, "should_exit", False):
                        time.sleep(0.25)
                except KeyboardInterrupt:
                    pass
                finally:
                    self.stop()
            return self

        # Fallback path for multi-worker (`workers > 1`), `--reload`, or RustAPIEngine
        print(f'\n  PyDataUI v{self.config.version}', flush=True)
        print(f'  Running on http://{h}:{p}', flush=True)
        if share:
            from .tunnel import TunnelManager
            self._tunnel = TunnelManager(port=p, host=h)
            url = self._tunnel.create_tunnel(p, host=h)
            self._public_url = url
            if url:
                provider_label = f" ({self._tunnel._provider_name})" if getattr(self._tunnel, '_provider_name', None) else ""
                print(f'  Public URL{provider_label}: {url}', flush=True)
            else:
                print('  [Warning] Could not establish public tunnel. Falling back to local URL.', flush=True)

        print(f'  API docs at http://{h}:{p}/docs and http://{h}:{p}{self.config.api_prefix}/docs', flush=True)
        print(f'  REST API root at http://{h}:{p}{self.config.api_prefix}\n', flush=True)

        if is_preview:
            print(f'  📱 Mobile Simulator: http://{h}:{p}{self.config.internal_prefix}/preview', flush=True)
            print('  📲 Scan QR code on preview page to test on physical phone (No Xcode / Android Studio needed!)\n', flush=True)

        self._engine.run(host=h, port=p, reload=reload, workers=workers)
        return self
