"""Built-in lightweight async cron and interval task scheduler."""
from __future__ import annotations

import asyncio
import inspect
import logging
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any, Callable, Dict, List, Optional, Set, Union

logger = logging.getLogger("pydataui.cron")

_CRON_ALIASES = {
    "@hourly": "0 * * * *",
    "@daily": "0 0 * * *",
    "@midnight": "0 0 * * *",
    "@weekly": "0 0 * * 0",
}


def parse_cron_field(expr: str, min_val: int, max_val: int) -> Set[int]:
    """Parse a single 5-field cron token (``*``, ``*/n``, ``a-b``, ``a-b/n``, ``a,b``)."""
    token = (expr or "").strip()
    if not token:
        raise ValueError("Empty cron field")

    result: Set[int] = set()
    for part in token.split(","):
        part = part.strip()
        if not part:
            raise ValueError(f"Invalid cron part in {expr!r}")

        if "/" in part:
            range_part, step_str = part.split("/", 1)
            step = int(step_str)
            if step <= 0:
                raise ValueError(f"Cron step must be > 0 in {expr!r}")
        else:
            range_part = part
            step = 1

        if range_part == "*":
            start, end = min_val, max_val
        elif "-" in range_part:
            lo_str, hi_str = range_part.split("-", 1)
            start, end = int(lo_str), int(hi_str)
        else:
            val = int(range_part)
            start, end = val, (max_val if "/" in part else val)

        if start < min_val or end > max_val or start > end:
            raise ValueError(
                f"Cron value {part!r} out of range [{min_val}, {max_val}]"
            )
        result.update(range(start, end + 1, step))

    if not result:
        raise ValueError(f"Cron field {expr!r} matched no values")
    return result


def _parse_cron_expression(expr: str) -> tuple[Set[int], Set[int], Set[int], Set[int], Set[int]]:
    normalized = _CRON_ALIASES.get(expr.strip().lower(), expr.strip())
    fields = normalized.split()
    if len(fields) != 5:
        raise ValueError(
            f"Cron expression must have 5 fields (min hour dom mon dow), got {expr!r}"
        )
    minutes = parse_cron_field(fields[0], 0, 59)
    hours = parse_cron_field(fields[1], 0, 23)
    dom = parse_cron_field(fields[2], 1, 31)
    months = parse_cron_field(fields[3], 1, 12)
    dow_raw = parse_cron_field(fields[4], 0, 7)
    dow = {0 if d == 7 else d for d in dow_raw}
    return minutes, hours, dom, months, dow


def _cron_weekday(dt: datetime) -> int:
    # Python weekday(): Monday=0..Sunday=6 -> standard cron Sunday=0..Saturday=6
    return (dt.weekday() + 1) % 7


def _validate_schedule(schedule: Union[int, float, str]) -> Union[float, str]:
    if isinstance(schedule, (int, float)):
        secs = float(schedule)
        if secs <= 0:
            raise ValueError("Cron interval seconds must be > 0")
        return secs
    text = str(schedule).strip()
    try:
        secs = float(text)
    except ValueError:
        _parse_cron_expression(text)
        return text
    if secs <= 0:
        raise ValueError("Cron interval seconds must be > 0")
    return secs


def next_cron_delay(
    schedule: Union[int, float, str],
    *,
    now: Optional[float] = None,
) -> float:
    """
    Compute seconds until the next execution for either:
    - a positive numeric interval (e.g. ``30`` or ``"30"``), or
    - a 5-field UTC cron expression (e.g. ``"*/5 * * * *"`` or ``"@daily"``).
    """
    parsed = _validate_schedule(schedule)
    if isinstance(parsed, float):
        return parsed

    minutes, hours, dom, months, dow = _parse_cron_expression(parsed)
    sorted_hours = sorted(hours)
    sorted_minutes = sorted(minutes)

    cur_ts = time.time() if now is None else float(now)
    cur_dt = datetime.fromtimestamp(cur_ts, tz=timezone.utc)
    candidate_min = cur_dt.replace(second=0, microsecond=0) + timedelta(minutes=1)
    first_day = candidate_min.replace(hour=0, minute=0)

    for day_offset in range(367):
        day = first_day + timedelta(days=day_offset)
        if day.month not in months or day.day not in dom or _cron_weekday(day) not in dow:
            continue
        for hr in sorted_hours:
            if day_offset == 0 and hr < candidate_min.hour:
                continue
            for mn in sorted_minutes:
                if day_offset == 0 and hr == candidate_min.hour and mn < candidate_min.minute:
                    continue
                target = day.replace(hour=hr, minute=mn)
                return max(0.001, target.timestamp() - cur_ts)

    raise ValueError(f"No matching future run found within 1 year for {schedule!r}")


@dataclass
class CronJob:
    name: str
    schedule: Union[int, float, str]
    fn: Callable[[], Any]
    run_on_startup: bool = False
    is_async: bool = field(init=False)
    runs: int = 0
    errors: int = 0
    last_run: Optional[float] = None
    last_duration_ms: Optional[float] = None
    last_error: Optional[str] = None
    next_run: Optional[float] = None

    def __post_init__(self) -> None:
        self.is_async = inspect.iscoroutinefunction(self.fn)
        _validate_schedule(self.schedule)


class CronScheduler:
    """In-process background job scheduler integrated with PyDataUI App lifespan."""

    def __init__(self) -> None:
        self._jobs: Dict[str, CronJob] = {}
        self._tasks: List[asyncio.Task[Any]] = []
        self._stop_event: Optional[asyncio.Event] = None
        self._running: bool = False

    @property
    def jobs(self) -> List[CronJob]:
        return list(self._jobs.values())

    def register(
        self,
        fn: Callable[[], Any],
        *,
        schedule: Union[int, float, str],
        name: Optional[str] = None,
        run_on_startup: bool = False,
    ) -> CronJob:
        job_name = name or getattr(fn, "__name__", f"job_{len(self._jobs) + 1}")
        job = CronJob(
            name=job_name,
            schedule=schedule,
            fn=fn,
            run_on_startup=run_on_startup,
        )
        now = time.time()
        job.next_run = now if run_on_startup else now + next_cron_delay(schedule, now=now)
        self._jobs[job_name] = job
        return job

    async def run_job(self, job: CronJob) -> None:
        """Execute a single cron job once and record runtime metrics."""
        t0 = time.perf_counter()
        try:
            if job.is_async:
                await job.fn()
            else:
                await asyncio.to_thread(job.fn)
            job.last_error = None
        except Exception as exc:
            job.errors += 1
            job.last_error = f"{type(exc).__name__}: {exc}"
            logger.exception("Cron job '%s' failed: %s", job.name, exc)
        finally:
            now = time.time()
            job.runs += 1
            job.last_run = now
            job.last_duration_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            job.next_run = now + next_cron_delay(job.schedule, now=now)

    async def run_due_once(self, *, now: Optional[float] = None) -> int:
        """Run all jobs whose ``next_run`` is due (useful for CLI/testing)."""
        ts = time.time() if now is None else float(now)
        ran = 0
        for job in list(self._jobs.values()):
            if job.next_run is not None and job.next_run <= ts:
                await self.run_job(job)
                ran += 1
        return ran

    async def _job_loop(self, job: CronJob) -> None:
        stop_ev = self._stop_event
        if stop_ev is None:
            return
        if job.run_on_startup and not stop_ev.is_set():
            await self.run_job(job)
        while not stop_ev.is_set():
            delay = next_cron_delay(job.schedule)
            job.next_run = time.time() + delay
            try:
                await asyncio.wait_for(stop_ev.wait(), timeout=delay)
                break
            except asyncio.TimeoutError:
                await self.run_job(job)

    async def start_async(self) -> None:
        if self._running or not self._jobs:
            return
        self._stop_event = asyncio.Event()
        self._running = True
        self._tasks = [
            asyncio.create_task(self._job_loop(job), name=f"pdu-cron-{job.name}")
            for job in self._jobs.values()
        ]

    async def stop(self) -> None:
        if not self._running:
            return
        self._running = False
        if self._stop_event is not None:
            self._stop_event.set()
        for task in self._tasks:
            task.cancel()
        if self._tasks:
            await asyncio.gather(*self._tasks, return_exceptions=True)
        self._tasks = []
        self._stop_event = None

    def status_list(self) -> List[Dict[str, Any]]:
        return [
            {
                "name": job.name,
                "schedule": job.schedule,
                "runs": job.runs,
                "errors": job.errors,
                "last_run": job.last_run,
                "last_duration_ms": job.last_duration_ms,
                "last_error": job.last_error,
                "next_run": job.next_run,
            }
            for job in self._jobs.values()
        ]


__all__ = [
    "CronJob",
    "CronScheduler",
    "parse_cron_field",
    "next_cron_delay",
]
