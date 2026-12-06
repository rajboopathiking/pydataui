"""Declarative Pydantic database models, additive migrations, and auto-generated Admin CRUD."""
from __future__ import annotations

import csv
import html
import io
import json
import re
import types
import uuid
from datetime import date, datetime
from typing import (
    Any,
    ClassVar,
    Dict,
    List,
    Optional,
    Tuple,
    Type,
    Union,
    get_args,
    get_origin,
)

from pydantic import BaseModel, ValidationError

_IDENT_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
_MODEL_REGISTRY: List[Type["Model"]] = []


def _safe_ident(name: str) -> str:
    clean = str(name or "").strip()
    if not _IDENT_RE.match(clean):
        raise ValueError(f"Unsafe SQL identifier: {name!r}")
    return clean


def _unwrap_optional(ann: Any) -> Tuple[Any, bool]:
    origin = get_origin(ann)
    if origin is Union or origin is types.UnionType:
        args = [a for a in get_args(ann) if a is not type(None)]
        has_none = len(args) < len(get_args(ann))
        return (args[0] if len(args) == 1 else str), has_none
    return ann, False


def _sql_type_for(ann: Any, backend: str = "sqlite") -> str:
    inner, _ = _unwrap_optional(ann)
    if inner is bool:
        return "BOOLEAN" if backend == "postgres" else "INTEGER"
    if inner is int:
        return "INTEGER"
    if inner is float:
        return "DOUBLE PRECISION" if backend == "postgres" else "REAL"
    return "TEXT"


class Model(BaseModel):
    """Declarative Pydantic model backed cleanly by ``Database`` (SQLite / PostgreSQL)."""

    __tablename__: ClassVar[str] = ""
    __primary_key__: ClassVar[str] = "id"
    __unique__: ClassVar[Tuple[str, ...]] = ()
    __indexes__: ClassVar[Tuple[str, ...]] = ()

    def __init_subclass__(cls, **kwargs: Any) -> None:
        super().__init_subclass__(**kwargs)
        if not cls.__name__.startswith("_") and cls is not Model:
            if not cls.__dict__.get("__tablename__"):
                cls.__tablename__ = cls.__name__.lower() + "s"
            if cls not in _MODEL_REGISTRY:
                _MODEL_REGISTRY.append(cls)

    @classmethod
    def table_name(cls) -> str:
        return _safe_ident(cls.__tablename__ or (cls.__name__.lower() + "s"))

    @classmethod
    def pk_field(cls) -> str:
        return _safe_ident(cls.__primary_key__ or "id")


def _encode_cell(val: Any) -> Any:
    if isinstance(val, (dict, list, tuple)):
        return json.dumps(val, default=str)
    if isinstance(val, (datetime, date)):
        return val.isoformat()
    if isinstance(val, bool):
        return 1 if val else 0
    return val


def _decode_row(model_cls: Type[Model], raw: Dict[str, Any]) -> Dict[str, Any]:
    out = dict(raw)
    for fname, finfo in model_cls.model_fields.items():
        if fname not in out:
            continue
        inner, has_none = _unwrap_optional(finfo.annotation)
        if out[fname] is None:
            if not has_none and not finfo.is_required():
                out.pop(fname, None)
            continue
        origin = get_origin(inner) or inner
        val = out[fname]
        if origin is bool:
            out[fname] = bool(int(val)) if isinstance(val, (int, str)) and str(val).isdigit() else bool(val)
        elif origin in (dict, list) and isinstance(val, str):
            try:
                out[fname] = json.loads(val)
            except Exception:
                pass
    return out


class TableRepository:
    """Typed CRUD and schema migration manager for a ``pdu.Model`` class."""

    def __init__(self, model_cls: Type[Model], db: Any) -> None:
        self.model_cls = model_cls
        self.db = db
        self.table = model_cls.table_name()
        self.pk = model_cls.pk_field()
        self._migrated = False

    def ensure_migrated(self) -> Dict[str, Any]:
        backend = getattr(self.db, "backend", "sqlite")
        cols_sql: List[str] = []
        unique_set = set(getattr(self.model_cls, "__unique__", ()) or ())
        for fname, finfo in self.model_cls.model_fields.items():
            c_name = _safe_ident(fname)
            inner, _ = _unwrap_optional(finfo.annotation)
            sql_t = _sql_type_for(inner, backend)
            if c_name == self.pk:
                if inner is int:
                    pk_def = "SERIAL PRIMARY KEY" if backend == "postgres" else "INTEGER PRIMARY KEY AUTOINCREMENT"
                    cols_sql.append(f'"{c_name}" {pk_def}')
                else:
                    cols_sql.append(f'"{c_name}" {sql_t} PRIMARY KEY')
            else:
                uniq = " UNIQUE" if c_name in unique_set else ""
                cols_sql.append(f'"{c_name}" {sql_t}{uniq}')

        existing_cols = self._existing_columns(backend)
        created = False
        added_cols: List[str] = []
        if not existing_cols:
            ddl = f'CREATE TABLE IF NOT EXISTS "{self.table}" ({", ".join(cols_sql)})'
            self.db.create_tables([ddl])
            created = True
        else:
            for fname, finfo in self.model_cls.model_fields.items():
                c_name = _safe_ident(fname)
                if c_name not in existing_cols:
                    sql_t = _sql_type_for(finfo.annotation, backend)
                    self.db.execute(f'ALTER TABLE "{self.table}" ADD COLUMN "{c_name}" {sql_t}')
                    added_cols.append(c_name)

        for idx_col in (getattr(self.model_cls, "__indexes__", ()) or ()):
            safe_col = _safe_ident(idx_col)
            idx_name = _safe_ident(f"idx_{self.table}_{safe_col}")
            self.db.execute(f'CREATE INDEX IF NOT EXISTS "{idx_name}" ON "{self.table}" ("{safe_col}")')

        self._migrated = True
        return {"table": self.table, "created": created, "added_columns": added_cols}

    def _existing_columns(self, backend: str) -> set[str]:
        try:
            if backend == "postgres":
                rows = self.db.query(
                    "SELECT column_name FROM information_schema.columns WHERE table_name = %s",
                    (self.table,),
                )
                return {str(r.get("column_name")) for r in rows}
            rows = self.db.query(f'PRAGMA table_info("{self.table}")')
            return {str(r.get("name")) for r in rows}
        except Exception:
            return set()

    def _auto_migrate_if_needed(self) -> None:
        if not self._migrated:
            self.ensure_migrated()

    def insert(self, item: Union[Model, Dict[str, Any]]) -> Model:
        self._auto_migrate_if_needed()
        obj = item if isinstance(item, self.model_cls) else self.model_cls.model_validate(item)
        data = obj.model_dump()
        pk_val = data.get(self.pk)
        pk_info = self.model_cls.model_fields.get(self.pk)
        pk_inner, _ = _unwrap_optional(pk_info.annotation if pk_info else int)
        if pk_val is None or pk_val == "":
            if pk_inner is str:
                data[self.pk] = uuid.uuid4().hex
            else:
                data.pop(self.pk, None)

        cols = [_safe_ident(k) for k in data.keys()]
        placeholders = ", ".join("?" for _ in cols)
        col_list = ", ".join(f'"{c}"' for c in cols)
        vals = tuple(_encode_cell(data[k]) for k in data.keys())
        sql = f'INSERT INTO "{self.table}" ({col_list}) VALUES ({placeholders})'
        if getattr(self.db, "backend", "sqlite") == "postgres":
            row = self.db.query_one(sql + f' RETURNING "{self.pk}"', vals)
            new_pk = row[self.pk] if row else data.get(self.pk)
        else:
            conn = self.db._get_connection()
            cur = conn.cursor()
            try:
                cur.execute(self.db._adapt_sql(sql), vals)
                new_pk = data.get(self.pk) if self.pk in data else cur.lastrowid
                conn.commit()
            except Exception:
                conn.rollback()
                raise
            finally:
                cur.close()
        fetched = self.get(new_pk)
        return fetched if fetched is not None else self.model_cls.model_validate(data)

    def get(self, pk_val: Any) -> Optional[Model]:
        self._auto_migrate_if_needed()
        row = self.db.query_one(f'SELECT * FROM "{self.table}" WHERE "{self.pk}" = ?', (pk_val,))
        return self.model_cls.model_validate(_decode_row(self.model_cls, row)) if row else None

    def _where_search(self, search: Optional[str]) -> Tuple[str, Tuple[Any, ...]]:
        q = (search or "").strip()
        if not q:
            return "", ()
        text_cols = [
            f'CAST("{_safe_ident(k)}" AS TEXT) LIKE ?'
            for k in self.model_cls.model_fields.keys()
        ]
        if not text_cols:
            return "", ()
        like_val = f"%{q}%"
        return " WHERE " + " OR ".join(text_cols), tuple(like_val for _ in text_cols)

    def count(self, search: Optional[str] = None) -> int:
        self._auto_migrate_if_needed()
        where_sql, params = self._where_search(search)
        row = self.db.query_one(f'SELECT COUNT(*) AS cnt FROM "{self.table}"{where_sql}', params)
        return int(row["cnt"]) if row else 0

    def list(
        self,
        *,
        search: Optional[str] = None,
        limit: int = 50,
        offset: int = 0,
        order_by: Optional[str] = None,
    ) -> List[Model]:
        self._auto_migrate_if_needed()
        where_sql, params = self._where_search(search)
        order_col = self.pk
        order_dir = "DESC"
        if order_by:
            raw_o = str(order_by).strip()
            if raw_o.startswith("-"):
                order_dir = "DESC"
                cand = raw_o[1:]
            else:
                order_dir = "ASC"
                cand = raw_o
            if cand in self.model_cls.model_fields:
                order_col = _safe_ident(cand)
        lim = max(1, min(500, int(limit)))
        off = max(0, int(offset))
        rows = self.db.query(
            f'SELECT * FROM "{self.table}"{where_sql} ORDER BY "{order_col}" {order_dir} LIMIT ? OFFSET ?',
            params + (lim, off),
        )
        return [self.model_cls.model_validate(_decode_row(self.model_cls, r)) for r in rows]

    def update(self, pk_val: Any, updates: Union[Model, Dict[str, Any]]) -> Optional[Model]:
        self._auto_migrate_if_needed()
        existing = self.get(pk_val)
        if existing is None:
            return None
        upd_dict = updates.model_dump() if isinstance(updates, Model) else dict(updates)
        merged = existing.model_dump()
        for k, v in upd_dict.items():
            if k in merged and k != self.pk:
                merged[k] = v
        validated = self.model_cls.model_validate(merged)
        cols = [_safe_ident(k) for k in self.model_cls.model_fields.keys() if k != self.pk]
        if not cols:
            return validated
        assigns = ", ".join(f'"{c}" = ?' for c in cols)
        vals = tuple(_encode_cell(getattr(validated, c)) for c in cols) + (pk_val,)
        self.db.execute(f'UPDATE "{self.table}" SET {assigns} WHERE "{self.pk}" = ?', vals)
        return self.get(pk_val)

    def delete(self, pk_val: Any) -> bool:
        self._auto_migrate_if_needed()
        cnt = self.db.execute(f'DELETE FROM "{self.table}" WHERE "{self.pk}" = ?', (pk_val,))
        return cnt > 0

    def to_csv(self, search: Optional[str] = None) -> str:
        items = self.list(search=search, limit=500, offset=0)
        buf = io.StringIO()
        fields = list(self.model_cls.model_fields.keys())
        writer = csv.DictWriter(buf, fieldnames=fields)
        writer.writeheader()
        for it in items:
            writer.writerow({k: _encode_cell(v) for k, v in it.model_dump().items()})
        return buf.getvalue()


def migrate_models(*models: Type[Model], db: Any) -> Dict[str, Any]:
    """Create missing tables and apply additive column migrations for ``models``."""
    target_models = list(models) if models else list(_MODEL_REGISTRY)
    created: List[str] = []
    altered: Dict[str, List[str]] = {}
    for m_cls in target_models:
        rep = TableRepository(m_cls, db).ensure_migrated()
        if rep["created"]:
            created.append(rep["table"])
        if rep["added_columns"]:
            altered[rep["table"]] = rep["added_columns"]
    return {"created": created, "altered": altered, "tables": [m.table_name() for m in target_models]}


def _coerce_form_for_model(model_cls: Type[Model], form_data: Dict[str, Any]) -> Dict[str, Any]:
    pk_name = model_cls.pk_field()
    out: Dict[str, Any] = {}
    for fname, finfo in model_cls.model_fields.items():
        inner, has_none = _unwrap_optional(finfo.annotation)
        if fname not in form_data:
            if inner is bool:
                out[fname] = False
            continue
        raw = form_data.get(fname)
        if (raw is None or raw == "") and (fname == pk_name or has_none):
            if fname == pk_name:
                continue
            out[fname] = None
            continue
        if inner is bool:
            out[fname] = str(raw).lower() in ("1", "true", "yes", "on")
        elif inner in (dict, list) and isinstance(raw, str):
            out[fname] = json.loads(raw) if raw.strip() else ({} if inner is dict else [])
        else:
            out[fname] = raw
    return out


def _render_admin_html(
    app: Any,
    session: Any,
    prefix: str,
    title: str,
    repos: Dict[str, TableRepository],
    active_table: str,
    *,
    search: str = "",
    form_error: str = "",
    edit_record: Optional[Model] = None,
) -> str:
    from .middleware.security import csrf_token
    from .state import _current_root_path

    root_pfx = _current_root_path.get().rstrip("/")
    full_prefix = f"{root_pfx}{prefix}"
    tok = csrf_token(session)
    repo = repos[active_table]
    rows = repo.list(search=search, limit=50)
    total = repo.count(search=search)
    fields = list(repo.model_cls.model_fields.keys())
    pk_name = repo.pk

    nav_links = []
    for tbl, r_obj in repos.items():
        is_act = tbl == active_table
        cls = "bg-primary text-primary-foreground font-semibold" if is_act else "hover:bg-muted text-muted-foreground hover:text-foreground"
        cnt = r_obj.count()
        nav_links.append(
            f'<a href="{html.escape(full_prefix)}/{html.escape(tbl)}" '
            f'class="flex items-center justify-between px-3 py-2 rounded-lg text-sm {cls}">'
            f'<span>{html.escape(r_obj.model_cls.__name__)}</span>'
            f'<span class="text-xs opacity-75">{cnt}</span></a>'
        )

    th_cells = "".join(f'<th class="text-left px-3 py-2 font-semibold text-xs uppercase text-muted-foreground">{html.escape(f)}</th>' for f in fields)
    th_cells += '<th class="text-right px-3 py-2 font-semibold text-xs uppercase text-muted-foreground">Actions</th>'

    body_rows = []
    for item in rows:
        item_dict = item.model_dump()
        pk_val = item_dict.get(pk_name)
        tds = "".join(
            f'<td class="px-3 py-2 text-sm border-t border-border/60">{html.escape(str(item_dict.get(f, "")))}</td>'
            for f in fields
        )
        del_action = f"{full_prefix}/{active_table}/{pk_val}/delete"
        edit_url = f"{full_prefix}/{active_table}?edit={html.escape(str(pk_val))}"
        actions = (
            f'<td class="px-3 py-2 text-sm border-t border-border/60 text-right whitespace-nowrap space-x-2">'
            f'<a href="{edit_url}" class="text-xs px-2 py-1 rounded border border-border hover:bg-muted">Edit</a>'
            f'<form method="POST" action="{html.escape(del_action)}" class="inline">'
            f'<input type="hidden" name="csrf_token" value="{tok}" />'
            f'<button type="submit" class="text-xs px-2 py-1 rounded bg-destructive text-destructive-foreground">Delete</button>'
            f'</form></td>'
        )
        body_rows.append(f"<tr>{tds}{actions}</tr>")

    from .client_runtime import extract_pydantic_client_rules, html_constraint_attrs
    admin_rules = extract_pydantic_client_rules(repo.model_cls)
    form_inputs = []
    edit_data = edit_record.model_dump() if edit_record is not None else {}
    for fname, finfo in repo.model_cls.model_fields.items():
        if fname == pk_name and edit_record is None:
            continue
        inner, _ = _unwrap_optional(finfo.annotation)
        cur_val = edit_data.get(fname, "" if finfo.default is None else finfo.default)
        rule = admin_rules.get(fname, {})
        if fname == pk_name and edit_record is not None:
            form_inputs.append(
                f'<div><label class="block text-xs font-medium mb-1">{html.escape(fname)}</label>'
                f'<input type="text" value="{html.escape(str(cur_val))}" disabled class="w-full rounded border px-2.5 py-1.5 text-sm bg-muted/50" /></div>'
            )
            continue
        if inner is bool:
            chk = "checked" if bool(cur_val) else ""
            form_inputs.append(
                f'<label class="flex items-center gap-2 text-sm py-1">'
                f'<input type="checkbox" name="{html.escape(fname)}" value="true" {chk} />'
                f'<span>{html.escape(fname)}</span></label>'
            )
        else:
            rule_type = rule.get("type")
            if rule_type in ("email", "url"):
                input_t = rule_type
            elif inner in (int, float):
                input_t = "number"
            else:
                input_t = "text"
            constraint_str = html_constraint_attrs(rule)
            if inner is float and 'step=' not in constraint_str:
                constraint_str += ' step="any"'
            val_str = json.dumps(cur_val) if isinstance(cur_val, (dict, list)) else ("" if cur_val is None else str(cur_val))
            form_inputs.append(
                f'<div><label class="block text-xs font-medium mb-1">{html.escape(fname)}</label>'
                f'<input type="{input_t}" name="{html.escape(fname)}" value="{html.escape(val_str)}"{constraint_str} '
                f'class="w-full rounded-md border border-input bg-background px-2.5 py-1.5 text-sm" /></div>'
            )

    if edit_record is not None:
        edit_pk = edit_record.model_dump().get(pk_name)
        form_action = f"{full_prefix}/{active_table}/{edit_pk}/update"
        form_heading = f"Edit {repo.model_cls.__name__} #{edit_pk}"
        btn_label = "Save Changes"
    else:
        form_action = f"{full_prefix}/{active_table}/create"
        form_heading = f"Create {repo.model_cls.__name__}"
        btn_label = "Create"

    err_banner = (
        f'<div class="mb-3 rounded border border-destructive/40 bg-destructive/10 p-2.5 text-xs text-destructive">{html.escape(form_error)}</div>'
        if form_error else ""
    )

    body_html = f'''<div class="pdu-admin-shell min-h-screen flex bg-background text-foreground">
  <aside class="w-60 border-r border-border p-4 space-y-2 shrink-0">
    <div class="font-bold text-base mb-4">{html.escape(title)}</div>
    {"".join(nav_links)}
  </aside>
  <main class="flex-1 p-6 space-y-6">
    <div class="flex flex-wrap items-center justify-between gap-3">
      <div>
        <h1 class="text-2xl font-bold">{html.escape(repo.model_cls.__name__)}</h1>
        <p class="text-xs text-muted-foreground">{total} record(s)</p>
      </div>
      <div class="flex items-center gap-2">
        <form method="GET" action="{html.escape(full_prefix)}/{html.escape(active_table)}" class="flex gap-2">
          <input type="text" name="q" value="{html.escape(search)}" placeholder="Search..." class="rounded-md border border-input bg-background px-3 py-1.5 text-sm" />
          <button type="submit" class="px-3 py-1.5 rounded-md border border-border text-sm">Filter</button>
        </form>
        <a href="{html.escape(full_prefix)}/{html.escape(active_table)}/export.csv" hx-boost="false" class="px-3 py-1.5 rounded-md border border-border text-sm hover:bg-muted">Export CSV</a>
      </div>
    </div>
    <div class="grid grid-cols-1 lg:grid-cols-3 gap-6">
      <div class="lg:col-span-2 rounded-xl border border-border overflow-x-auto bg-card">
        <table class="w-full"><thead><tr>{th_cells}</tr></thead><tbody>{"".join(body_rows) or f'<tr><td colspan="{len(fields)+1}" class="px-3 py-6 text-center text-sm text-muted-foreground">No records</td></tr>'}</tbody></table>
      </div>
      <div class="rounded-xl border border-border p-4 bg-card h-fit">
        <h2 class="font-semibold text-sm mb-3">{html.escape(form_heading)}</h2>
        {err_banner}
        <form method="POST" action="{html.escape(form_action)}" data-pdu-schema="{html.escape(json.dumps(admin_rules, default=str))}" class="pdu-form space-y-3">
          <input type="hidden" name="csrf_token" value="{tok}" />
          {"".join(form_inputs)}
          <button type="submit" class="w-full px-3 py-2 rounded-md bg-primary text-primary-foreground text-sm font-medium">{btn_label}</button>
        </form>
      </div>
    </div>
  </main>
</div>'''

    from .compiler.templates import get_base_html
    return get_base_html(
        csrf_token=tok,
        title=f"{repo.model_cls.__name__} - {title}",
        content=body_html,
        css_url=f"{root_pfx}{app.config.internal_prefix}/static/pydataui.css",
        htmx_url=f"{root_pfx}{app.config.internal_prefix}/static/htmx.min.js",
        bridge_url=f"{root_pfx}{app.config.internal_prefix}/static/js/pdu-bridge.js",
        theme=getattr(app.config, "theme", "light"),
        palette=getattr(app.config, "palette", "zinc"),
        offline=bool(getattr(app.config, "offline", False)),
    )


def register_admin_routes(
    app: Any,
    *models: Type[Model],
    prefix: str = "/admin",
    roles: Tuple[str, ...] = ("admin",),
    db: Any = None,
    title: str = "PyDataUI Admin",
) -> Dict[str, TableRepository]:
    """Mount auto-generated RBAC & CSRF-protected CRUD admin views for ``models`` on ``app``."""
    from .middleware.security import validate_csrf
    from .request import request_context
    from .responses import HTMLResponse, RedirectResponse, Response

    clean_prefix = "/" + prefix.strip("/")
    db_client = db or app.db
    target_models = list(models) if models else list(_MODEL_REGISTRY)
    if not target_models:
        raise ValueError("No pdu.Model classes provided or discovered for admin()")

    repos: Dict[str, TableRepository] = {}
    for m_cls in target_models:
        repo = TableRepository(m_cls, db_client)
        repo.ensure_migrated()
        repos[repo.table] = repo
    app._admin_models.extend(m for m in target_models if m not in app._admin_models)
    default_table = next(iter(repos.keys()))

    def _guard(request: Any):
        req = request_context(request, app)
        session = app._get_session(req)
        denied = app._guard_request(req, session, roles=roles, public=False)
        return req, session, denied

    @app._engine.get(clean_prefix)
    def admin_index(request):
        req, session, denied = _guard(request)
        if denied is not None:
            return denied
        q = str((getattr(req, "query_params", {}) or {}).get("q") or "")
        doc = _render_admin_html(app, session, clean_prefix, title, repos, default_table, search=q)
        return HTMLResponse(doc, headers={"Set-Cookie": app._session_cookie(session)})

    @app._engine.get(f"{clean_prefix}/{{table_name}}")
    def admin_table_view(request, table_name: str):
        req, session, denied = _guard(request)
        if denied is not None:
            return denied
        if table_name not in repos:
            return HTMLResponse("Not Found", status_code=404)
        qp = getattr(req, "query_params", {}) or {}
        edit_id = qp.get("edit")
        edit_rec = repos[table_name].get(edit_id) if edit_id else None
        doc = _render_admin_html(
            app, session, clean_prefix, title, repos, table_name,
            search=str(qp.get("q") or ""), edit_record=edit_rec,
        )
        return HTMLResponse(doc, headers={"Set-Cookie": app._session_cookie(session)})

    @app._engine.get(f"{clean_prefix}/{{table_name}}/export.csv")
    def admin_export_csv(request, table_name: str):
        req, session, denied = _guard(request)
        if denied is not None:
            return denied
        if table_name not in repos:
            return HTMLResponse("Not Found", status_code=404)
        csv_text = repos[table_name].to_csv(search=str((getattr(req, "query_params", {}) or {}).get("q") or ""))
        return Response(
            content=csv_text,
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="{table_name}.csv"'},
        )

    async def _read_form_dict(req: Any, raw_request: Any) -> Dict[str, Any]:
        if not req.body() and callable(getattr(raw_request, "body", None)):
            try:
                body_bytes = await raw_request.body()
                if isinstance(body_bytes, (bytes, bytearray)):
                    req._cached_body = bytes(body_bytes)
            except Exception:
                pass
        return dict(req.form())

    @app._engine.post(f"{clean_prefix}/{{table_name}}/create")
    async def admin_create(request, table_name: str):
        req, session, denied = _guard(request)
        if denied is not None:
            return denied
        if table_name not in repos:
            return HTMLResponse("Not Found", status_code=404)
        raw_form = await _read_form_dict(req, request)
        if not validate_csrf(req, session, force=True):
            return HTMLResponse("Forbidden: CSRF validation failed", status_code=403)
        repo = repos[table_name]
        try:
            coerced = _coerce_form_for_model(repo.model_cls, raw_form)
            repo.insert(coerced)
            return RedirectResponse(f"{clean_prefix}/{table_name}", status_code=303)
        except (ValidationError, Exception) as exc:
            doc = _render_admin_html(app, session, clean_prefix, title, repos, table_name, form_error=str(exc))
            return HTMLResponse(doc, status_code=422, headers={"Set-Cookie": app._session_cookie(session)})

    @app._engine.post(f"{clean_prefix}/{{table_name}}/{{pk_val}}/update")
    async def admin_update(request, table_name: str, pk_val: str):
        req, session, denied = _guard(request)
        if denied is not None:
            return denied
        if table_name not in repos:
            return HTMLResponse("Not Found", status_code=404)
        raw_form = await _read_form_dict(req, request)
        if not validate_csrf(req, session, force=True):
            return HTMLResponse("Forbidden: CSRF validation failed", status_code=403)
        repo = repos[table_name]
        try:
            coerced = _coerce_form_for_model(repo.model_cls, raw_form)
            repo.update(pk_val, coerced)
            return RedirectResponse(f"{clean_prefix}/{table_name}", status_code=303)
        except (ValidationError, Exception) as exc:
            edit_rec = repo.get(pk_val)
            doc = _render_admin_html(
                app, session, clean_prefix, title, repos, table_name,
                form_error=str(exc), edit_record=edit_rec,
            )
            return HTMLResponse(doc, status_code=422, headers={"Set-Cookie": app._session_cookie(session)})

    @app._engine.post(f"{clean_prefix}/{{table_name}}/{{pk_val}}/delete")
    async def admin_delete(request, table_name: str, pk_val: str):
        req, session, denied = _guard(request)
        if denied is not None:
            return denied
        if table_name not in repos:
            return HTMLResponse("Not Found", status_code=404)
        await _read_form_dict(req, request)
        if not validate_csrf(req, session, force=True):
            return HTMLResponse("Forbidden: CSRF validation failed", status_code=403)
        repos[table_name].delete(pk_val)
        return RedirectResponse(f"{clean_prefix}/{table_name}", status_code=303)

    return repos
