from functools import wraps
import inspect

from ..responses import RedirectResponse, PlainTextResponse, JSONResponse, HTMLResponse


def _request_from_context():
    try:
        from ..request import current_request
        return current_request()
    except Exception:
        return None


def _rooted(redirect_to, request):
    if not redirect_to or not redirect_to.startswith("/"):
        return redirect_to
    root = ""
    try:
        scope = getattr(request, "scope", None) or {}
        root = (scope.get("root_path") or "") if isinstance(scope, dict) else ""
    except Exception:
        root = ""
    root = root.rstrip("/")
    if root and not redirect_to.startswith(root + "/"):
        return root + redirect_to
    return redirect_to


def _headers(request):
    headers = getattr(request, "headers", {}) if request is not None else {}
    return headers or {}


def _wants_htmx(request):
    headers = _headers(request)
    return bool(headers.get("hx-request") or headers.get("HX-Request"))


def _wants_json(request):
    headers = _headers(request)
    accept = str(headers.get("accept") or headers.get("Accept") or "")
    return "application/json" in accept


def _unauthorized(redirect_to, request):
    target = _rooted(redirect_to, request)
    if _wants_htmx(request):
        return HTMLResponse("", status_code=401, headers={"HX-Redirect": target})
    if _wants_json(request):
        return JSONResponse({"error": "Authentication required"}, status_code=401)
    return RedirectResponse(target, status_code=303)


def _forbidden(request, roles):
    if _wants_htmx(request):
        return HTMLResponse("Forbidden", status_code=403)
    if _wants_json(request):
        return JSONResponse({"error": "Forbidden", "required_roles": list(roles)}, status_code=403)
    return PlainTextResponse("Forbidden", status_code=403)


def _auth_manager(request):
    app = getattr(request, "app", None) if request is not None else None
    manager = getattr(app, "auth", None)
    if manager is None:
        try:
            from .manager import _current_auth_var
            manager = _current_auth_var.get()
        except Exception:
            manager = None
    return manager


def _current_user(request):
    try:
        from .manager import current_user
        user = current_user.get()
        if user is not None:
            return user
    except Exception:
        pass
    manager = _auth_manager(request)
    if manager is not None and request is not None:
        try:
            return manager.require_auth_middleware(request)
        except Exception:
            return None
    return None


def _invoke(func, takes_request, args, kwargs, request):
    if not takes_request:
        return func(*args, **kwargs)
    if args:
        return func(*args, **kwargs)
    if "request" in kwargs:
        return func(**kwargs)
    return func(request, **kwargs)


def protect(roles=(), redirect_to="/login", public=False, csrf=True):
    """
    Unified RBAC + CSRF guard for pages, API routes, and event callbacks.

    Works on ``@pdu.page``, ``@app.api``, and functions invoked from events.
    Unauthenticated HTMX requests receive ``401`` with an ``HX-Redirect`` header,
    so browsers navigate to the login page without a full reload.
    """
    if callable(roles):
        return protect()(roles)
    role_tuple = tuple(roles or ())

    def decorator(func):
        try:
            sig = inspect.signature(func)
            takes_request = any(
                p.name in ("request", "req") and p.kind in (p.POSITIONAL_ONLY, p.POSITIONAL_OR_KEYWORD)
                for p in sig.parameters.values()
            )
        except (TypeError, ValueError):
            takes_request = False

        @wraps(func)
        def wrapper(*args, **kwargs):
            request = kwargs.get("request") or (args[0] if takes_request and args else None)
            if request is None:
                request = _request_from_context()

            if not public:
                if _auth_manager(request) is None:
                    return PlainTextResponse("Authentication not configured", status_code=401)
                user = _current_user(request)
                if user is None:
                    return _unauthorized(redirect_to, request)
                if role_tuple and not any(role in (getattr(user, "roles", ()) or ()) for role in role_tuple):
                    return _forbidden(request, role_tuple)

            if csrf and request is not None:
                method = str(getattr(request, "method", "GET") or "GET").upper()
                headers = _headers(request)
                has_bearer = bool(headers.get("authorization") or headers.get("Authorization"))
                if method not in ("GET", "HEAD", "OPTIONS") and not has_bearer:
                    app = getattr(request, "app", None)
                    if app is not None and hasattr(app, "_get_session"):
                        try:
                            from ..middleware.security import validate_csrf
                            session = app._get_session(request)
                            if not validate_csrf(request, session, force=True):
                                return JSONResponse({"error": "CSRF validation failed"}, status_code=403)
                        except Exception:
                            pass

            return _invoke(func, takes_request, args, kwargs, request)

        return wrapper

    return decorator


def require_auth(redirect_to="/login"):
    """Decorator requiring an authenticated user (redirects unauthenticated requests)."""
    return protect(redirect_to=redirect_to)


def require_role(*roles, redirect_to="/login"):
    """Decorator requiring at least one of the given roles."""
    return protect(roles=roles, redirect_to=redirect_to)


def require_api_key(scopes=None):
    def decorator(func):
        @wraps(func)
        def wrapper(request, *args, **kwargs):
            auth_manager = getattr(getattr(request, 'app', None), 'auth', None)
            if not auth_manager:
                return PlainTextResponse("Auth not configured", status_code=500)

            headers = getattr(request, 'headers', {})
            auth_header = headers.get('authorization', headers.get('Authorization', ''))

            if not auth_header.startswith('Bearer pdu_live_'):
                return PlainTextResponse("Unauthorized", status_code=401)

            token = auth_header.removeprefix('Bearer ').strip()
            api_key = auth_manager.verify_api_key(token)

            if not api_key:
                return PlainTextResponse("Invalid API Key", status_code=401)

            if scopes:
                if not all(scope in api_key.scopes for scope in scopes):
                    return PlainTextResponse("Forbidden: Insufficient scopes", status_code=403)

            request.api_key = api_key
            return func(request, *args, **kwargs)
        return wrapper
    return decorator
