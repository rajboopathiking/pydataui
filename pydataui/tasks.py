"""Background task execution for PyDataUI.

Provides ``@pdu.background`` for offloading work to a thread pool (I/O bound)
or a process pool (CPU bound), a small in-process task registry, progress
updates, and server-sent event (SSE) streaming for live progress bars.

No Celery, Redis, or broker is required. Tasks are process-local; use a shared
queue/broker if you need durability across restarts.
"""
from __future__ import annotations

import asyncio
import concurrent.futures
import inspect
import json
import math
import multiprocessing
import os
import threading
import time
import uuid
from contextvars import ContextVar
from functools import wraps
from typing import Any, Callable, Dict, Optional

__all__ = [
    "TaskRegistry",
    "TaskStatus",
    "background",
    "cancel_task",
    "get_task",
    "registry",
    "task_payload",
    "task_progress",
    "task_status",
]

_TASK_TERMINAL = ("done", "error", "cancelled")


class TaskRegistry:
    """Thread-safe registry of background tasks with progress events."""

    def __init__(self, max_tasks: int = 200, ttl_seconds: float = 3600.0) -> None:
        self._tasks: Dict[str, Dict[str, Any]] = {}
        self._futures: Dict[str, "concurrent.futures.Future[Any]"] = {}
        self._lock = threading.RLock()
        self._max_tasks = max(1, int(max_tasks))
        self._ttl_seconds = max(0.0, float(ttl_seconds))
        self._thread_pool: Optional[concurrent.futures.ThreadPoolExecutor] = None
        self._process_pool: Optional[concurrent.futures.ProcessPoolExecutor] = None

    def _prune_locked(self, now: Optional[float] = None) -> None:
        now = time.time() if now is None else now
        for task_id, record in list(self._tasks.items()):
            if record.get("status") not in _TASK_TERMINAL:
                continue
            finished = record.get("finished_at") or record.get("updated_at") or record.get("created_at") or now
            if now - float(finished) > self._ttl_seconds:
                self._tasks.pop(task_id, None)
                self._futures.pop(task_id, None)
        if len(self._tasks) > self._max_tasks:
            ordered = sorted(
                self._tasks.items(),
                key=lambda item: (
                    item[1].get("status") not in _TASK_TERMINAL,
                    item[1].get("created_at") or 0.0,
                ),
            )
            for task_id, _ in ordered[: len(self._tasks) - self._max_tasks]:
                self._tasks.pop(task_id, None)
                self._futures.pop(task_id, None)

    def _track_future(self, task_id: str, future: "concurrent.futures.Future[Any]") -> None:
        with self._lock:
            self._futures[task_id] = future

    def _forget_future(self, task_id: str) -> None:
        with self._lock:
            self._futures.pop(task_id, None)

    def is_cancelled(self, task_id: str) -> bool:
        with self._lock:
            record = self._tasks.get(task_id)
            return bool(record and record.get("status") == "cancelled")

    def cancel(self, task_id: str) -> bool:
        """Request cancellation. Running Python code cannot be preempted; tasks should
        observe ``cancel_requested`` via ``task_progress`` loops."""
        with self._lock:
            record = self._tasks.get(task_id)
            if record is None or record.get("status") in _TASK_TERMINAL:
                return False
            future = self._futures.get(task_id)
            now = time.time()
            record.update(
                status="cancelled",
                cancel_requested=True,
                finished_at=now,
                updated_at=now,
                message=record.get("message") or "Cancelled",
            )
        if future is not None:
            future.cancel()
        return True

    def _thread_executor(self) -> concurrent.futures.ThreadPoolExecutor:
        with self._lock:
            if self._thread_pool is None:
                self._thread_pool = concurrent.futures.ThreadPoolExecutor(
                    max_workers=max(4, (os.cpu_count() or 2) * 2),
                    thread_name_prefix="pdu-task",
                )
            return self._thread_pool

    def _process_executor(self) -> concurrent.futures.ProcessPoolExecutor:
        with self._lock:
            if self._process_pool is None:
                self._process_pool = concurrent.futures.ProcessPoolExecutor(
                    max_workers=max(1, os.cpu_count() or 1),
                )
            return self._process_pool

    def create(
        self,
        func: Callable[..., Any],
        mode: str = "thread",
        owner_session_id: Optional[str] = None,
        meta: Optional[Dict[str, Any]] = None,
    ) -> str:
        task_id = uuid.uuid4().hex
        now = time.time()
        record = {
            "task_id": task_id,
            "name": getattr(func, "__name__", "task"),
            "mode": mode,
            "status": "queued",
            "progress": 0.0,
            "message": "",
            "result": None,
            "error": None,
            "owner_session_id": owner_session_id,
            "created_at": now,
            "started_at": None,
            "finished_at": None,
            "updated_at": now,
            "meta": meta or {},
        }
        with self._lock:
            self._prune_locked(now)
            self._tasks[task_id] = record
        return task_id

    def update(self, task_id: str, **fields: Any) -> None:
        with self._lock:
            record = self._tasks.get(task_id)
            if record is None:
                return
            record.update(fields)
            record["updated_at"] = time.time()

    def mark_running(self, task_id: str) -> None:
        with self._lock:
            record = self._tasks.get(task_id)
            if record is None or record.get("status") == "cancelled":
                return
        self.update(task_id, status="running", started_at=time.time())

    def complete(self, task_id: str, result: Any = None) -> None:
        with self._lock:
            record = self._tasks.get(task_id)
            if record is None or record.get("status") == "cancelled":
                return
        self.update(
            task_id,
            status="done",
            progress=100.0,
            result=result,
            finished_at=time.time(),
        )

    def fail(self, task_id: str, error: str) -> None:
        with self._lock:
            record = self._tasks.get(task_id)
            if record is None or record.get("status") == "cancelled":
                return
        self.update(
            task_id,
            status="error",
            error=error,
            finished_at=time.time(),
        )

    def get(self, task_id: str) -> Optional[Dict[str, Any]]:
        with self._lock:
            self._prune_locked()
            record = self._tasks.get(task_id)
            return dict(record) if record is not None else None

    def all(self) -> Dict[str, Dict[str, Any]]:
        with self._lock:
            self._prune_locked()
            return {tid: dict(rec) for tid, rec in self._tasks.items()}

    def wait(self, task_id: str, timeout: Optional[float] = None) -> Optional[Dict[str, Any]]:
        deadline = None if timeout is None else time.time() + timeout
        while True:
            record = self.get(task_id)
            if record is None or record["status"] in _TASK_TERMINAL:
                return record
            if deadline is not None and time.time() >= deadline:
                return record
            time.sleep(0.02)

    def shutdown(self) -> None:
        with self._lock:
            pools = [p for p in (self._thread_pool, self._process_pool) if p is not None]
            self._thread_pool = None
            self._process_pool = None
            self._futures.clear()
        for pool in pools:
            try:
                pool.shutdown(wait=False, cancel_futures=True)
            except TypeError:
                pool.shutdown(wait=False)


registry = TaskRegistry()

_task_context: ContextVar[Optional[str]] = ContextVar("pdu_task_id", default=None)
_progress_queue: Optional[Any] = None


def task_progress(value: float, message: str = "") -> None:
    """Report progress from inside a background task (0-100)."""
    try:
        progress = max(0.0, min(100.0, float(value)))
    except (TypeError, ValueError):
        return
    task_id = _task_context.get()
    if task_id and registry.is_cancelled(task_id):
        return
    if _progress_queue is not None:
        try:
            _progress_queue.put((task_id, progress, str(message or "")))
            return
        except Exception:
            pass
    if not task_id:
        return
    registry.update(task_id, progress=progress, message=str(message or ""))


def _run_thread_task(task_id: str, fn: Callable[..., Any], args: tuple, kwargs: dict) -> None:
    token = _task_context.set(task_id)
    registry.mark_running(task_id)
    try:
        if inspect.iscoroutinefunction(fn):
            result = asyncio.run(fn(*args, **kwargs))
        else:
            result = fn(*args, **kwargs)
        registry.complete(task_id, result=result)
    except BaseException as exc:  # pragma: no cover - surfaced to caller
        registry.fail(task_id, f"{type(exc).__name__}: {exc}")
    finally:
        _task_context.reset(token)


def _init_process_worker(progress_queue: Any) -> None:
    global _progress_queue
    _progress_queue = progress_queue


def _run_process_task(task_id: str, fn: Callable[..., Any], args: tuple, kwargs: dict) -> Any:
    _task_context.set(task_id)
    return fn(*args, **kwargs)


def _submit_thread(fn: Callable[..., Any], args: tuple, kwargs: dict, owner: Optional[str]) -> str:
    task_id = registry.create(fn, mode="thread", owner_session_id=owner)
    future = registry._thread_executor().submit(_run_thread_task, task_id, fn, args, kwargs)
    registry._track_future(task_id, future)
    future.add_done_callback(lambda _f: registry._forget_future(task_id))
    return task_id


def _submit_process(fn: Callable[..., Any], args: tuple, kwargs: dict, owner: Optional[str]) -> str:
    task_id = registry.create(fn, mode="process", owner_session_id=owner)
    ctx = multiprocessing.get_context()
    progress_queue = ctx.Queue()
    stop = threading.Event()

    def monitor() -> None:
        while not stop.is_set() or not progress_queue.empty():
            try:
                tid, progress, message = progress_queue.get(timeout=0.1)
            except Exception:
                continue
            if tid == task_id:
                registry.update(task_id, progress=progress, message=message)

    def on_done(future: "concurrent.futures.Future[Any]") -> None:
        stop.set()
        registry._forget_future(task_id)
        try:
            result = future.result()
        except concurrent.futures.CancelledError:
            registry.cancel(task_id)
        except BaseException as exc:
            registry.fail(task_id, f"{type(exc).__name__}: {exc}")
        else:
            registry.complete(task_id, result=result)
        finally:
            try:
                executor.shutdown(wait=False, cancel_futures=True)
            except TypeError:
                executor.shutdown(wait=False)

    executor = concurrent.futures.ProcessPoolExecutor(
        max_workers=1,
        mp_context=ctx,
        initializer=_init_process_worker,
        initargs=(progress_queue,),
    )
    registry.mark_running(task_id)
    threading.Thread(target=monitor, daemon=True, name=f"pdu-task-monitor-{task_id[:8]}").start()
    future = executor.submit(_run_process_task, task_id, fn, args, kwargs)
    registry._track_future(task_id, future)
    future.add_done_callback(on_done)
    return task_id


def _current_session_id() -> Optional[str]:
    try:
        from .state import _current_session

        session = _current_session.get()
        return getattr(session, "session_id", None) if session else None
    except Exception:
        return None


def background(func: Optional[Callable[..., Any]] = None, *, mode: str = "thread"):
    """
    Decorator that runs the wrapped function in the background and returns a task id.

    Usage::

        @pdu.background
        def send_emails(recipients):
            for i, recipient in enumerate(recipients):
                pdu.task_progress(i / len(recipients) * 100, f"Sending to {recipient}")

        task_id = send_emails(["a@example.com", "b@example.com"])

    ``mode="thread"`` is ideal for I/O; ``mode="process"`` bypasses the GIL for CPU work.
    The wrapped function must be importable (module-level) for process mode.
    """
    if mode not in ("thread", "process"):
        raise ValueError("background(mode=...) must be 'thread' or 'process'")

    def decorator(fn: Callable[..., Any]) -> Callable[..., str]:
        @wraps(fn)
        def wrapper(*args: Any, **kwargs: Any) -> str:
            owner = _current_session_id()
            if mode == "process":
                return _submit_process(fn, args, kwargs, owner)
            return _submit_thread(fn, args, kwargs, owner)

        wrapper.task_mode = mode  # type: ignore[attr-defined]
        wrapper.task_function = fn  # type: ignore[attr-defined]
        return wrapper

    if func is not None and callable(func):
        return decorator(func)
    return decorator


def get_task(task_id: str) -> Optional[Dict[str, Any]]:
    """Return the current status dictionary for a task, or None when unknown."""
    return registry.get(task_id)


def cancel_task(task_id: str) -> bool:
    """Request cancellation for a queued or running task (cooperative once running)."""
    return registry.cancel(task_id)


def _jsonable(value: Any) -> Any:
    if value is None or isinstance(value, (str, bool, int)):
        return value
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    if isinstance(value, dict):
        return {str(key): _jsonable(item) for key, item in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [_jsonable(item) for item in value]
    try:
        json.dumps(value)
        return value
    except (TypeError, ValueError):
        return str(value)


def task_payload(record: Dict[str, Any]) -> Dict[str, Any]:
    """Return a JSON-safe copy of a task record (DataFrames, dates, sets included)."""
    return _jsonable(dict(record))


class TaskStatus:
    """Renderable live task progress bar bound to the SSE stream."""

    def __init__(self, task_id: str, label: str = "Task", **kwargs: Any):
        self.task_id = task_id
        self.label = label
        self.kwargs = kwargs

    def __str__(self) -> str:
        return self.render()

    def to_html(self) -> str:
        return self.render()

    def render(self, state_snapshot: Any = None) -> str:
        return (
            f"<div id='pdu-task-{self.task_id}' class='pdu-task-status w-full space-y-2' "
            f"data-pdu-task-stream='{self.task_id}' data-pdu-task-label='{self.label}'>"
            f"<div class='flex items-center justify-between text-xs text-muted-foreground'>"
            f"<span data-pdu-task-message>{self.label}</span>"
            f"<span data-pdu-task-percent>0%</span></div>"
            f"<div class='h-2 w-full overflow-hidden rounded-full bg-muted'>"
            f"<div data-pdu-task-progress class='h-full rounded-full bg-primary transition-all duration-300' style='width:0%'></div>"
            f"</div></div>"
        )


def task_status(task_id: str, label: str = "Task") -> TaskStatus:
    """Return a live progress bar component for a background task."""
    return TaskStatus(task_id, label=label)
