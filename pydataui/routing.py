import re
from typing import Callable, Dict, List, Optional, Tuple, Union


def fs_path_to_routes(rel_parts: Tuple[str, ...]) -> Tuple[List[str], int, Optional[str]]:
    """Convert a relative ``pages/`` file path tuple into ``(urls, sort_order, optional_param)``.

    Supports ``[slug]``, ``[...catchall]``, optional ``[[...catchall]]`` (emitting both
    the base path and catch-all path), route groups ``(group)``, and numeric prefixes.
    """
    order = 999
    segments: List[str] = []
    optional_param: Optional[str] = None
    for idx, raw_part in enumerate(rel_parts):
        is_last = (idx == len(rel_parts) - 1)
        part = raw_part[:-3] if (is_last and raw_part.endswith(".py")) else raw_part
        # Skip route groups like (marketing)
        if part.startswith("(") and part.endswith(")"):
            continue
        match = re.match(r"^(\d+)[_-]?(.*)$", part)
        if match:
            if is_last or order == 999:
                order = int(match.group(1))
            part = match.group(2)
        if is_last and part.startswith("[[...") and part.endswith("]]"):
            optional_param = re.sub(r"[^a-zA-Z0-9_]", "_", part[5:-2]).strip("_") or "slug"
        elif part.startswith("[...") and part.endswith("]"):
            param_name = re.sub(r"[^a-zA-Z0-9_]", "_", part[4:-1]).strip("_") or "path"
            segments.append(f"{{{param_name}:path}}")
        elif part.startswith("[") and part.endswith("]"):
            param_name = re.sub(r"[^a-zA-Z0-9_]", "_", part[1:-1]).strip("_") or "slug"
            segments.append(f"{{{param_name}}}")
        elif is_last and part.lower() in ("home", "index", "main") and not segments:
            return ["/"], order, None
        elif is_last and part.lower() in ("index", "home"):
            continue
        else:
            clean = part.replace("_", "-").lower()
            if clean:
                segments.append(clean)
    base_url = "/" + "/".join(segments) if segments else "/"
    base_url = re.sub(r"/+", "/", base_url)
    if optional_param:
        catchall_url = (
            f"/{{{optional_param}:path}}" if base_url == "/" else f"{base_url.rstrip('/')}/{{{optional_param}:path}}"
        )
        return [base_url, catchall_url], order, optional_param
    return [base_url], order, None


def fs_path_to_route(rel_parts: Tuple[str, ...]) -> Tuple[str, int]:
    """Convert a relative pages/ file path tuple into ``(url_path, sort_order)``.

    Supports Next.js-style ``[slug]``, ``[...catchall]``, ``[[...catchall]]``,
    route groups ``(group)``, numeric prefixes like ``01_dashboard.py``, and ``home``/``index`` roots.
    """
    urls, order, _ = fs_path_to_routes(rel_parts)
    return urls[-1], order


class PageRoute:
    """Represents a registered page."""
    def __init__(
        self, 
        path: str, 
        handler: Callable, 
        title: Optional[str] = None, 
        layout: Optional[Callable] = None, 
        meta: Optional[Dict[str, str]] = None,
        stream: bool = False,
        metadata: Optional[Callable] = None,
        cache_shell: Union[bool, int] = False,
        locales: Optional[List[str]] = None,
        error_handler: Optional[Callable] = None,
        optional_catchall_param: Optional[str] = None,
    ):
        self.path = path
        self.handler = handler
        self.title = title
        self.layout = layout
        self.meta = meta or {}
        self.stream = bool(stream)
        self.metadata = metadata
        self.cache_shell = cache_shell
        self.locales = locales
        self.error_handler = error_handler
        self.optional_catchall_param = optional_catchall_param

class PageRouter:
    """Manages page routes."""
    def __init__(self):
        self._routes: Dict[str, PageRoute] = {}
        
    def add_page(
        self, 
        path: str, 
        handler: Callable, 
        title: Optional[str] = None, 
        layout: Optional[Callable] = None, 
        meta: Optional[Dict[str, str]] = None,
        stream: bool = False,
        metadata: Optional[Callable] = None,
        cache_shell: Union[bool, int] = False,
        locales: Optional[List[str]] = None,
        error_handler: Optional[Callable] = None,
        optional_catchall_param: Optional[str] = None,
    ) -> None:
        self._routes[path] = PageRoute(
            path, handler, title, layout, meta,
            stream=stream, metadata=metadata, cache_shell=cache_shell, locales=locales,
            error_handler=error_handler, optional_catchall_param=optional_catchall_param,
        )
        
    def get_page(self, path: str) -> Optional[PageRoute]:
        return self._routes.get(path)
        
    def get_all_pages(self) -> List[PageRoute]:
        return list(self._routes.values())
