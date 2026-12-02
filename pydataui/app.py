import os
import sys
import json
import time
import threading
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
from .routing import PageRouter
from .compiler.renderer import Renderer
from .session import SessionManager, Session
from .api import APIGenerator
from .state import StateMeta, _current_session, _current_snapshot, _current_root_path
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
        theme: str = 'light',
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
        **kwargs
    ):
        from . import __version__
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
        self._image_cache: Dict[Tuple[str, Optional[int], int], Tuple[bytes, str, str]] = {}
        self._setup_internal_routes()
        static_mounts = dict(self.config.static_dirs or {})
        if os.path.isfile("static/app.css") and "/static" not in static_mounts:
            static_mounts["/static"] = "static"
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

    def discover_pages(self, pages_dir: str = "pages", base_path: str = "") -> List[Dict[str, Any]]:
        """Auto-discover and register pages from a directory (e.g. 'pages/').

        Supports numbered filenames (e.g. '01_dashboard.py', '02_analytics.py'),
        module metadata (TITLE, ICON, ROLES, PUBLIC, LAYOUT), and automatic
        route registration.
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

        py_files = sorted([f for f in dir_path.glob("*.py") if not f.name.startswith(("_", "."))])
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

        for p in py_files:
            p_real = os.path.realpath(str(p))
            if p_real in already_registered_files:
                continue

            stem = p.stem
            match = re.match(r"^(\d+)[_-]?(.*)$", stem)
            if match:
                order = int(match.group(1))
                raw_slug = match.group(2)
            else:
                order = 999
                raw_slug = stem

            if raw_slug.lower() in ('home', 'index', 'main') and not base_path:
                path = "/"
            else:
                slug = raw_slug.replace('_', '-').lower()
                path = f"{base_path}/{slug}".replace('//', '/')

            default_title = raw_slug.replace('_', ' ').replace('-', ' ').title()

            before_routes = dict(self._page_router._routes)
            mod_name = f"_pdu_page_{p.stem}_{id(self)}"
            spec = importlib.util.spec_from_file_location(mod_name, str(p))
            if spec is None or spec.loader is None:
                continue
            mod = importlib.util.module_from_spec(spec)
            try:
                spec.loader.exec_module(mod)
            except Exception as e:
                import logging
                logging.getLogger("pydataui").error(f"Failed to load page module {p}: {e}")
                continue
            already_registered_files.add(p_real)

            added_paths = [
                k for k, r in self._page_router._routes.items()
                if r is not before_routes.get(k)
            ]
            if added_paths:
                first_path = added_paths[0]
                route_obj = self._page_router.get_page(first_path)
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
            layout = getattr(mod, 'LAYOUT', getattr(mod, 'layout', None))

            self.page(path, title=title, layout=layout, public=public, roles=roles)(handler)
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


    def page(self, path: str, title: Optional[str] = None, layout: Optional[Callable] = None, *, public: bool = False, roles=(), stream: bool = False):
        """Decorator to register a page route."""
        def decorator(func: Callable):
            self._page_security[path] = (public or path == "/login", tuple(roles))
            self._page_router.add_page(path, func, title=title, layout=layout, stream=stream)
            self._register_page_route(path)
            return func
        return decorator

    def static_page(self, path: str, title: Optional[str] = None, description: str = "",
                    og_image: Optional[str] = None, canonical: Optional[str] = None,
                    sitemap: bool = True, cache_max_age: Optional[int] = None,
                    revalidate: Union[bool, int, float] = False, **kwargs) -> Callable:
        """Register a pre-rendered, cacheable HTML page with OpenGraph tags and ISR support.

        ``revalidate=True`` re-renders on every request while honoring ``ETag`` /
        ``If-None-Match``. Passing a positive number (e.g. ``revalidate=60``) enables
        time-based Incremental Static Regeneration (ISR) with ``stale-while-revalidate``.
        """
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

    def _read_shared_isr(self, path: str, record: Dict[str, Any]) -> None:
        import hashlib
        cache_file = self._shared_cache_path('isr', f"{hashlib.sha256(path.encode('utf-8')).hexdigest()[:32]}.json")
        if not cache_file or not os.path.isfile(cache_file):
            return
        try:
            with open(cache_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
            disk_rendered_at = float(data.get('rendered_at', 0.0))
            if isinstance(data.get('html'), str) and isinstance(data.get('etag'), str) and disk_rendered_at > float(record.get('rendered_at', 0.0)):
                record['html'] = data['html']
                record['etag'] = data['etag']
                record['rendered_at'] = disk_rendered_at
        except Exception:
            pass

    def _write_shared_isr(self, path: str, record: Dict[str, Any]) -> None:
        import hashlib
        cache_file = self._shared_cache_path('isr', f"{hashlib.sha256(path.encode('utf-8')).hexdigest()[:32]}.json")
        if not cache_file:
            return
        try:
            payload = json.dumps({
                'html': record['html'],
                'etag': record['etag'],
                'rendered_at': record['rendered_at'],
            }).encode('utf-8')
            self._write_cache_atomic(cache_file, payload)
        except Exception:
            pass

    def _read_shared_image(self, disk_key: str) -> Optional[Tuple[bytes, str, str]]:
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
        record = self._static_pages.get(path)
        if record is None:
            return PlainTextResponse('Page not found', status_code=404)
        revalidate_cfg = record.get('revalidate', False)
        is_isr_ttl = (
            not isinstance(revalidate_cfg, bool)
            and isinstance(revalidate_cfg, (int, float))
            and float(revalidate_cfg) > 0
        )
        always_revalidate = revalidate_cfg is True
        if not always_revalidate and (record.get('html') is None or is_isr_ttl):
            self._read_shared_isr(path, record)
        isr_expired = is_isr_ttl and ((time.time() - float(record.get('rendered_at', 0.0))) >= float(revalidate_cfg))
        if record.get('html') is None or always_revalidate or isr_expired:
            with self._request_context(request):
                component = record['handler']()
                if inspect.isawaitable(component):
                    import asyncio
                    try:
                        loop = asyncio.get_event_loop()
                        component = (asyncio.run_coroutine_threadsafe(component, loop).result()
                                     if loop.is_running() else loop.run_until_complete(component))
                    except RuntimeError:
                        component = asyncio.run(component)

                page_title = record.get('title') or self.config.title
                canonical = self._absolute_url(request, record.get('canonical') or path)
                og_image = self._absolute_url(request, record.get('og_image'))
                description = record.get('description') or self.config.description or ''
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
            record['html'] = rendered
            record['rendered_at'] = time.time()
            # Component ids are regenerated per render; normalize them so ETags stay
            # stable when revalidate=True re-renders identical content.
            import re as _re
            etag_basis = _re.sub(r'(id="|#)pdu-[A-Za-z0-9_-]+', r'\1pdu-id', rendered)
            record['etag'] = hashlib.sha256(etag_basis.encode('utf-8')).hexdigest()[:32]
            if not always_revalidate:
                self._write_shared_isr(path, record)

        etag = record['etag']
        max_age = record.get('cache_max_age')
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

    def _serve_optimized_image(self, request: Any, src: str, w: Optional[int] = None, q: int = 80) -> Any:
        """Resize & convert allowed static images to cached WebP (next/image equivalent)."""
        import hashlib
        import io
        if not src or not src.startswith('/') or src.startswith('//') or '..' in src.split('/'):
            return PlainTextResponse("Invalid image source", status_code=400)

        def _safe_file(root_dir: str, rel_path: str) -> Optional[str]:
            if not root_dir or not os.path.isdir(root_dir):
                return None
            root_real = os.path.realpath(root_dir)
            cand_real = os.path.realpath(os.path.join(root_real, rel_path.lstrip('/')))
            if cand_real != root_real and not cand_real.startswith(root_real + os.sep):
                return None
            return cand_real if os.path.isfile(cand_real) else None

        target_file: Optional[str] = None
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
        clamped_w = max(16, min(4096, int(w))) if w is not None else None
        clamped_q = max(10, min(95, int(q)))
        cache_key = (target_file, clamped_w, clamped_q, mtime_ns)
        disk_key = hashlib.sha256(f"{target_file}|{clamped_w}|{clamped_q}|{mtime_ns}".encode('utf-8')).hexdigest()[:32]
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
            ext = os.path.splitext(target_file)[1].lower()
            raw_mime_map = {
                '.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg',
                '.webp': 'image/webp', '.gif': 'image/gif', '.svg': 'image/svg+xml',
            }
            if ext == '.svg':
                with open(target_file, 'rb') as f:
                    payload = f.read()
                mime = 'image/svg+xml'
            else:
                try:
                    from PIL import Image as PILImage
                    with PILImage.open(target_file) as im:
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
                    with open(target_file, 'rb') as f:
                        payload = f.read()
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

    def _serve_sitemap(self, request: Any) -> Any:
        from urllib.parse import quote
        safe_chars = ":/?#[]@!$&'()*+,;=%"
        urls = []
        for path, record in self._static_pages.items():
            if not record.get('sitemap'):
                continue
            loc = self._absolute_url(request, path) or path
            lastmod = record.get('registered_at')
            lastmod_tag = (
                f'<lastmod>{time.strftime("%Y-%m-%d", time.gmtime(float(lastmod)))}</lastmod>'
                if lastmod else ''
            )
            urls.append(f'<url><loc>{quote(loc, safe=safe_chars)}</loc>{lastmod_tag}</url>')
        body = ('<?xml version="1.0" encoding="UTF-8"?>'
                '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
                + ''.join(urls) + '</urlset>')
        return Response(content=body, media_type='application/xml',
                        headers={'Cache-Control': 'public, max-age=3600'})

    def _serve_robots(self, request: Any) -> Any:
        sitemap_url = self._absolute_url(request, '/sitemap.xml') or '/sitemap.xml'
        body = f'User-agent: *\nAllow: /\nSitemap: {sitemap_url}\n'
        return Response(content=body, media_type='text/plain',
                        headers={'Cache-Control': 'public, max-age=3600'})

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
        def event_handler(request, state_name: str, method_name: str):
            return self._handle_event(request, state_name, method_name)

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

        def serve_file(target_path: str, ext: str, immutable: bool = False):
            media_type = MIME_TYPES.get(ext) or 'application/octet-stream'
            try:
                with open(target_path, 'rb') as f:
                    content = f.read()
                cache_val = "public, max-age=31536000, immutable" if immutable else "public, max-age=3600"
                return Response(
                    content=content,
                    status_code=200,
                    media_type=media_type,
                    headers={"Cache-Control": cache_val}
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

            # 1. Check custom static_dir override if configured
            if self.config.static_dir and os.path.isdir(self.config.static_dir):
                found = _safe_join(self.config.static_dir, clean)
                if found:
                    return serve_file(found, ext, immutable=is_versioned)

            # 2. Check pydataui/styling directory (exact nested path or root .css/.js alias)
            static_base = os.path.join(os.path.dirname(__file__), 'styling')
            found = _safe_join(static_base, clean)
            if found:
                return serve_file(found, ext, immutable=True)
            if '/' not in clean:
                sub = 'css' if ext == '.css' else ('js' if ext == '.js' else None)
                if sub:
                    found = _safe_join(os.path.join(static_base, sub), clean)
                    if found:
                        return serve_file(found, ext, immutable=True)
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
            return Response(
                content=json.dumps(manifest_data),
                media_type="application/manifest+json",
                headers={"Cache-Control": "public, max-age=3600"}
            )

        @self._engine.get(f'{self.config.internal_prefix}/sw.js')
        def pwa_sw_handler(request):
            sw_code = """// PyDataUI Mobile PWA Service Worker
const CACHE_NAME = 'pydataui-cache-v1';
self.addEventListener('install', (event) => {
    self.skipWaiting();
});
self.addEventListener('activate', (event) => {
    event.waitUntil(clients.claim());
});
self.addEventListener('fetch', (event) => {
    const url = new URL(event.request.url);
    if (url.pathname.includes('/_pdu/static/')) {
        event.respondWith(
            caches.open(CACHE_NAME).then((cache) => {
                return cache.match(event.request).then((cached) => {
                    return cached || fetch(event.request).then((response) => {
                        if (response.status === 200) {
                            cache.put(event.request, response.clone());
                        }
                        return response;
                    });
                });
            })
        );
    }
});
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
            'Set-Cookie': self._session_cookie(session),
            'Cache-Control': 'no-store',
            'X-Accel-Buffering': 'no',
        }
        return StreamingResponse(_stream_body(), status_code=200, media_type='text/html; charset=utf-8', headers=headers)

    @staticmethod
    def _is_partial_htmx_request(request: Any) -> bool:
        """Return True for targeted HTMX partial requests, False for full-document hx-boost navigations."""
        headers_req = getattr(request, 'headers', {}) or {}
        hx_req = str(headers_req.get('hx-request') or headers_req.get('HX-Request') or '').lower() == 'true'
        hx_boosted = str(headers_req.get('hx-boosted') or headers_req.get('HX-Boosted') or '').lower() == 'true'
        return hx_req and not hx_boosted

    def _register_page_route(self, path: str):
        """Register (or replace) a page route on the ASGI engine without duplicating FastAPI entries."""
        page = self._page_router.get_page(path)
        public, roles = self._page_security[path]
        router_routes = getattr(getattr(self.fastapi, 'router', None), 'routes', None)
        if isinstance(router_routes, list):
            router_routes[:] = [
                r for r in router_routes
                if not (getattr(r, 'path', None) == path and 'GET' in (getattr(r, 'methods', None) or ()))
            ]
        
        if inspect.iscoroutinefunction(page.handler) or getattr(page, 'stream', False):
            @self._engine.get(path)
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
                            and path != '/login'):
                        return self._login_redirect(request, session, path)
                    return denied
                with self._request_context(request):
                    return await render_page_async(request, session)
        else:
            @self._engine.get(path)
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
                                and path != '/login'):
                            return self._login_redirect(request, session, path)
                        return denied
                    with self._request_context(request):
                        return render_page(request, session)

        async def render_page_async(request, session):
            session.current_page = path
            
            scope = getattr(request, 'scope', None) or {}
            root_path = scope.get('root_path', '') or getattr(self.config, 'root_path', '') or ''
            token_root = _current_root_path.set(root_path)
            snapshot = self._build_state_snapshot(session)
            token_sess = _current_session.set(session)
            token_snap = _current_snapshot.set(snapshot)
            is_htmx = self._is_partial_htmx_request(request)
            import html
            render_failed = False
            target_page = self._page_router.get_page(path) or page
            from .dx import _active_stream_slots, _eval_suspense_slot_async
            stream_slots: List[Tuple[str, Callable]] = []
            want_stream = bool(getattr(target_page, 'stream', False) and not is_htmx)
            token_stream = _active_stream_slots.set(stream_slots) if want_stream else None
            try:
                res = (target_page.handler(request=request) if 'request' in inspect.signature(target_page.handler).parameters
                       else target_page.handler())
                component = await res if inspect.isawaitable(res) else res
                if isinstance(component, (Response, HTMLResponse, PlainTextResponse,
                                          RedirectResponse, JSONResponse, StreamingResponse)):
                    return component
                render_handler = lambda: component
                if is_htmx:
                    content = self._renderer.render_fragment(render_handler, snapshot)
                else:
                    title = target_page.title or self.config.title
                    content = self._renderer.render_page(render_handler, snapshot, title=title)
            except Exception as e:
                render_failed = True
                import traceback
                print(f"\n[PyDataUI Render Error] In page handler for '{path}': {e}")
                traceback.print_exc()
                tb_str = traceback.format_exc() if self.config.debug else ''
                error_body = (
                    f'<div class="pdu-error-boundary p-6 bg-red-50 border border-red-200 rounded-lg text-red-900 m-8 shadow-md max-w-4xl mx-auto font-sans">'
                    f'<h2 class="font-bold text-xl text-red-700 flex items-center gap-2">⚠️ PyDataUI Application Error</h2>'
                    f'<p class="mt-2 text-sm text-red-600 font-medium">An error occurred while rendering <code>{html.escape(path)}</code>:</p>'
                    f'<div class="mt-2 font-bold text-red-800 text-sm bg-red-100 p-2 rounded">{html.escape(type(e).__name__ if self.config.debug else "Error")}: {html.escape(str(e) if self.config.debug else "An internal error occurred")}</div>'
                    f'<pre class="mt-3 p-4 bg-red-100/60 rounded text-xs overflow-auto font-mono text-red-900 max-h-96">{html.escape(tb_str)}</pre>'
                    f'<button class="mt-4 px-4 py-2 bg-red-600 text-white rounded text-sm font-medium hover:bg-red-700 transition" onclick="window.location.reload()">Reload Page</button>'
                    f'</div>'
                )
                if is_htmx:
                    content = error_body
                else:
                    prefix = getattr(self.config, 'root_path', '') or ''
                    if _current_root_path.get():
                        prefix = _current_root_path.get()
                    prefix = prefix.rstrip('/')
                    css_url = f'{prefix}{self.config.internal_prefix}/static/pydataui.css'
                    htmx_url = f'{prefix}{self.config.internal_prefix}/static/htmx.min.js'
                    bridge_url = f'{prefix}{self.config.internal_prefix}/static/js/pdu-bridge.js'
                    from .compiler.templates import get_base_html
                    content = get_base_html(
                        title="Error - " + self.config.title,
                        content=error_body,
                        css_url=css_url,
                        htmx_url=htmx_url,
                        bridge_url=bridge_url,
                        theme=getattr(self.config, 'theme', 'light'),
                        palette=getattr(self.config, 'palette', 'zinc')
                    )
            finally:
                if token_stream is not None:
                    _active_stream_slots.reset(token_stream)
                _current_session.reset(token_sess)
                _current_snapshot.reset(token_snap)
                _current_root_path.reset(token_root)

            if want_stream and stream_slots and not render_failed:
                return self._build_stream_ssr_response(
                    content, stream_slots, session, snapshot, root_path, _eval_suspense_slot_async
                )
            resp_headers = {"Set-Cookie": self._session_cookie(session), "Cache-Control": "no-store"}
            return HTMLResponse(content=content, status_code=500 if render_failed else 200, headers=resp_headers)

        def render_page(request, session):
            session.current_page = path
            
            scope = getattr(request, 'scope', None) or {}
            root_path = scope.get('root_path', '') or getattr(self.config, 'root_path', '') or ''
            token_root = _current_root_path.set(root_path)
            snapshot = self._build_state_snapshot(session)
            token_sess = _current_session.set(session)
            token_snap = _current_snapshot.set(snapshot)
            is_htmx = self._is_partial_htmx_request(request)
            import html
            render_failed = False
            target_page = self._page_router.get_page(path) or page
            try:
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
                render_handler = lambda: component
                if is_htmx:
                    content = self._renderer.render_fragment(render_handler, snapshot)
                else:
                    title = target_page.title or self.config.title
                    content = self._renderer.render_page(render_handler, snapshot, title=title)
            except Exception as e:
                render_failed = True
                import traceback
                print(f"\n[PyDataUI Render Error] In page handler for '{path}': {e}")
                traceback.print_exc()
                tb_str = traceback.format_exc() if self.config.debug else ''
                error_body = (
                    f'<div class="pdu-error-boundary p-6 bg-red-50 border border-red-200 rounded-lg text-red-900 m-8 shadow-md max-w-4xl mx-auto font-sans">'
                    f'<h2 class="font-bold text-xl text-red-700 flex items-center gap-2">⚠️ PyDataUI Application Error</h2>'
                    f'<p class="mt-2 text-sm text-red-600 font-medium">An error occurred while rendering <code>{html.escape(path)}</code>:</p>'
                    f'<div class="mt-2 font-bold text-red-800 text-sm bg-red-100 p-2 rounded">{html.escape(type(e).__name__ if self.config.debug else "Error")}: {html.escape(str(e) if self.config.debug else "An internal error occurred")}</div>'
                    f'<pre class="mt-3 p-4 bg-red-100/60 rounded text-xs overflow-auto font-mono text-red-900 max-h-96">{html.escape(tb_str)}</pre>'
                    f'<button class="mt-4 px-4 py-2 bg-red-600 text-white rounded text-sm font-medium hover:bg-red-700 transition" onclick="window.location.reload()">Reload Page</button>'
                    f'</div>'
                )
                if is_htmx:
                    content = error_body
                else:
                    prefix = getattr(self.config, 'root_path', '') or ''
                    if _current_root_path.get():
                        prefix = _current_root_path.get()
                    prefix = prefix.rstrip('/')
                    css_url = f'{prefix}{self.config.internal_prefix}/static/pydataui.css'
                    htmx_url = f'{prefix}{self.config.internal_prefix}/static/htmx.min.js'
                    bridge_url = f'{prefix}{self.config.internal_prefix}/static/js/pdu-bridge.js'
                    from .compiler.templates import get_base_html
                    content = get_base_html(
                        title="Error - " + self.config.title,
                        content=error_body,
                        css_url=css_url,
                        htmx_url=htmx_url,
                        bridge_url=bridge_url,
                        theme=getattr(self.config, 'theme', 'light'),
                        palette=getattr(self.config, 'palette', 'zinc')
                    )
            finally:
                _current_session.reset(token_sess)
                _current_snapshot.reset(token_snap)
                _current_root_path.reset(token_root)
                
            resp_headers = {"Set-Cookie": self._session_cookie(session), "Cache-Control": "no-store"}
            return HTMLResponse(content=content, status_code=500 if render_failed else 200, headers=resp_headers)
            
    def _handle_event(self, request: Any, state_name: str, method_name: str) -> Any:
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
                return self._render_event(request, state_name, method_name)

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
            try:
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

                target_header = (headers_req.get('hx-target') or headers_req.get('HX-Target') or '').strip()
                target_comp = None
                if target_header and target_header not in ('pdu-root', '#pdu-root'):
                    from .components.base import find_component_by_id
                    target_comp = find_component_by_id(component, target_header)

                if target_comp is not None:
                    # Targeted partial re-render: render only the modified component subtree
                    content = target_comp.render(snapshot)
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
            push_url = session.data.pop('_pdu_push_url', None)
            if push_url:
                resp_headers['HX-Push-Url'] = push_url
            if hasattr(state_instance, 'get_dirty_fields'):
                dirty = state_instance.get_dirty_fields()
                if dirty:
                    resp_headers["X-PDU-Dirty"] = ",".join(sorted(dirty))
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
        if backend_type in ("sqlite", "postgres") and hasattr(auth_manager, '_store') and isinstance(auth_manager._store, MemoryAuthStore):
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
