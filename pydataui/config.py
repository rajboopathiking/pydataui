import os
import secrets
from typing import List, Optional, Any, Dict, Union

class AppConfig:
    """Application configuration for PyDataUI."""
    
    title: str = 'PyDataUI App'
    description: str = ''
    version: str = '2.25.0'
    debug: bool = False
    host: str = '127.0.0.1'
    port: int = 8000
    reload: bool = False
    session_secret: str = secrets.token_hex(32)
    session_max_age: int = 3600  # seconds
    max_request_size: int = 10 * 1024 * 1024  # bytes
    api_prefix: str = '/api'
    internal_prefix: str = '/_pdu'
    theme: str = 'light'
    palette: str = 'zinc'
    tailwind_config: Optional[Dict[str, Any]] = None
    custom_css: Optional[str] = None
    stylesheets: Optional[List[str]] = None
    scripts: Optional[List[str]] = None
    head: Optional[str] = None
    cors_origins: List[str] = []
    auto_api: bool = True
    cookie_secure: bool = False
    static_dir: Optional[str] = None
    static_dirs: Optional[Dict[str, str]] = None
    include_alpine: Any = 'auto'
    include_chartjs: Any = 'auto'
    include_ws: Any = 'auto'
    include_plotlyjs: Any = 'auto'
    hx_boost: bool = True
    instant_nav: bool = True  # cache hover/focus prefetched HTML and swap instantly on click (Next.js <Link> parity)
    client_inspector: bool = False  # floating Alpine $store.pdu inspector with snapshots/time-travel for debugging
    compiled_css_path: Optional[str] = None
    offline: bool = False
    storage: Optional[str] = None  # None / 'memory' / 'sqlite' / 'sqlite:///path/to/storage.db' / 'redis://...' / 'signed'
    cache_url: Optional[str] = None  # optional Redis URL/client for distributed ISR, image cache, and channel pub/sub
    session_secret_file: Optional[str] = None  # shared signing secret path for storage='signed'
    session_cookie_max_bytes: int = 4000  # browser cookie size guard
    base_url: Optional[str] = None  # public URL for canonical/OG links behind proxies
    static_cache_max_age: int = 3600  # default Cache-Control max-age for static pages
    cache_dir: Optional[str] = None  # shared disk cache across multi-worker processes (ISR + /_pdu/image)
    locales: Optional[List[str]] = None  # supported i18n locale prefixes (e.g. ['en', 'es'])
    default_locale: str = 'en'
    translations: Optional[Dict[str, Dict[str, str]]] = None
    fonts: Optional[List[Any]] = None
    view_transitions: bool = False
    inline_css: bool = False
    offline_queue: bool = False  # queue failed/offline non-GET HTMX mutations in browser localStorage and replay on reconnect
    client_first: bool = False  # default Track 1 keyed UI controls to 0 ms Alpine client bindings when no server callback
    tailwind_cdn: Any = 'auto'  # 'auto' (or False to skip browser Tailwind Play CDN runtime script)
    loading_bar: bool = True  # Next.js-style top progress bar on server navigations & action fetches
    dom_morph: bool = True  # Preserve input focus, selection, and scroll across HTMX innerHTML swaps
    slow_handler_warn_ms: float = 250.0
    session_warn_bytes: int = 65536
    image_remote_patterns: Optional[List[str]] = None
    robots: Optional[Union[str, Dict[str, Any]]] = None
    manifest: Optional[Dict[str, Any]] = None
    security_headers: Union[bool, Dict[str, str]] = False
    root_path: str = ''
    backend: str = 'fastapi'
    pwa: bool = True
    pwa_name: Optional[str] = None
    pwa_short_name: Optional[str] = None
    mobile_preview: bool = False
    mobile_mode: bool = False
    gzip: bool = False
    partial_re_render: bool = False
    docs_url: Optional[str] = '/docs'
    openapi_url: Optional[str] = '/openapi.json'
    redoc_url: Optional[str] = None
    swagger_ui_parameters: Optional[Dict[str, Any]] = None
    docs_roles: Optional[List[str]] = None
    
    def __init__(self, **kwargs: Any):
        self.session_secret = secrets.token_hex(32)
        self.stylesheets = []
        self.scripts = []
        self.static_dirs = {}
        # Load from defaults
        self._load_from_env()
        # Override with kwargs
        for k, v in kwargs.items():
            setattr(self, k, v)
        if self.mobile_mode:
            # "Mobile mode" preset: gzip on, no PWA boilerplate, partial re-rendering
            if 'gzip' not in kwargs:
                self.gzip = True
            if 'pwa' not in kwargs:
                self.pwa = False
            if 'partial_re_render' not in kwargs:
                self.partial_re_render = True
                
    def _load_from_env(self) -> None:
        """Load configuration from environment variables prefixed with PYDATAUI_."""
        for key in dir(self):
            if not key.startswith('_') and not callable(getattr(self, key)):
                env_key = f"PYDATAUI_{key.upper()}"
                if env_key in os.environ:
                    val = os.environ[env_key]
                    # Attempt simple type casting based on current type
                    current_val = getattr(self, key)
                    if isinstance(current_val, bool):
                        setattr(self, key, val.lower() in ('true', '1', 'yes'))
                    elif isinstance(current_val, int):
                        setattr(self, key, int(val))
                    else:
                        setattr(self, key, val)
    
    def load_from_dict(self, config_dict: Dict[str, Any]) -> None:
        """Load configuration from a dictionary."""
        for k, v in config_dict.items():
            if hasattr(self, k):
                setattr(self, k, v)
                
    def load_from_toml(self, filepath: str) -> None:
        """Load configuration from a TOML file (requires tomli/tomllib)."""
        try:
            import tomllib
        except ImportError:
            try:
                import tomli as tomllib
            except ImportError:
                return
        if os.path.exists(filepath):
            with open(filepath, 'rb') as f:
                data = tomllib.load(f)
                if 'pydataui' in data:
                    self.load_from_dict(data['pydataui'])
