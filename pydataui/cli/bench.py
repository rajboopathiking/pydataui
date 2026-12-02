"""Self-benchmarking and session-isolation verification harness (`pydataui bench`)."""
from __future__ import annotations

import asyncio
import json
import resource
import statistics
import sys
import time
import tracemalloc
from typing import Any, Dict, List, Optional


def _rss_kb() -> float:
    raw = float(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    return raw / 1024.0 if sys.platform == "darwin" else raw


def _percentile(sorted_vals: List[float], pct: float) -> float:
    if not sorted_vals:
        return 0.0
    idx = int(round((pct / 100.0) * (len(sorted_vals) - 1)))
    idx = max(0, min(len(sorted_vals) - 1, idx))
    return sorted_vals[idx]


async def _measure_concurrent_requests(
    app: Any,
    *,
    path: str,
    requests: int,
    concurrency: int,
) -> Dict[str, Any]:
    import httpx

    total_reqs = max(1, int(requests))
    workers = max(1, min(total_reqs, int(concurrency)))
    latencies_ms: List[float] = []
    errors = 0
    total_bytes = 0
    statuses: Dict[int, int] = {}

    sem = asyncio.Semaphore(workers)
    transport = httpx.ASGITransport(app=app.fastapi)

    async with httpx.AsyncClient(transport=transport, base_url="http://benchmark.local") as client:
        # Measure single-request heap overhead cleanly on warm-up before concurrency run
        single_peak_kb = 0.0
        already_tracing = tracemalloc.is_tracing()
        if not already_tracing:
            tracemalloc.start()
        try:
            await client.get(path)
            if not already_tracing:
                _, pk = tracemalloc.get_traced_memory()
                single_peak_kb = round(pk / 1024.0, 2)
        finally:
            if not already_tracing and tracemalloc.is_tracing():
                tracemalloc.stop()

        async def _one() -> None:
            nonlocal errors, total_bytes
            async with sem:
                t0 = time.perf_counter()
                try:
                    resp = await client.get(path)
                    dt_ms = (time.perf_counter() - t0) * 1000.0
                    latencies_ms.append(dt_ms)
                    statuses[resp.status_code] = statuses.get(resp.status_code, 0) + 1
                    total_bytes += len(resp.content or b"")
                    if resp.status_code >= 500:
                        errors += 1
                except Exception:
                    latencies_ms.append((time.perf_counter() - t0) * 1000.0)
                    errors += 1

        rss_before_kb = _rss_kb()
        t_start = time.perf_counter()
        await asyncio.gather(*(_one() for _ in range(total_reqs)))
        elapsed_s = max(0.0001, time.perf_counter() - t_start)
        rss_after_kb = _rss_kb()

        # Session isolation smoke test using two separate HTTP clients
        async with (
            httpx.AsyncClient(transport=transport, base_url="http://benchmark.local") as c1,
            httpx.AsyncClient(transport=transport, base_url="http://benchmark.local") as c2,
        ):
            r1 = await c1.get("/_pdu/csrf")
            r2 = await c2.get("/_pdu/csrf")
            sid1 = r1.cookies.get("pdu-session")
            sid2 = r2.cookies.get("pdu-session")
            tok1 = r1.json().get("csrf_token") if r1.status_code == 200 else None
            tok2 = r2.json().get("csrf_token") if r2.status_code == 200 else None
            isolated = bool(sid1 and sid2 and sid1 != sid2 and tok1 and tok2 and tok1 != tok2)

    sorted_lats = sorted(latencies_ms)
    return {
        "path": path,
        "requests": total_reqs,
        "concurrency": workers,
        "elapsed_seconds": round(elapsed_s, 3),
        "rps": round(total_reqs / elapsed_s, 2),
        "errors": errors,
        "status_codes": statuses,
        "avg_bytes": round(total_bytes / max(1, len(latencies_ms)), 1),
        "latency_ms": {
            "min": round(sorted_lats[0], 2) if sorted_lats else 0.0,
            "mean": round(statistics.fmean(sorted_lats), 2) if sorted_lats else 0.0,
            "p50": round(_percentile(sorted_lats, 50.0), 2),
            "p95": round(_percentile(sorted_lats, 95.0), 2),
            "p99": round(_percentile(sorted_lats, 99.0), 2),
            "max": round(sorted_lats[-1], 2) if sorted_lats else 0.0,
        },
        "session_isolation_ok": isolated,
        "memory_kb": {
            "retained_delta_kb": round(max(0.0, rss_after_kb - rss_before_kb), 2),
            "peak_kb": single_peak_kb,
            "rss_kb": round(rss_after_kb, 2),
        },
    }


def run_benchmark(
    app: Any,
    *,
    path: str = "/",
    requests: int = 100,
    concurrency: int = 10,
) -> Dict[str, Any]:
    """
    Benchmark an app instance concurrently over ASGI, reporting throughput,
    latency percentiles, memory delta, and session isolation verification.
    """
    result = asyncio.run(
        _measure_concurrent_requests(
            app,
            path=path,
            requests=requests,
            concurrency=concurrency,
        )
    )
    result["storage_backend"] = str(getattr(getattr(app, "config", None), "storage", None) or "memory")
    result["active_sessions"] = len(getattr(getattr(app, "_session_manager", None), "_active_sessions", {}) or {})
    return result


def bench_cmd(args: Any) -> int:
    """CLI handler for `pydataui bench [file]`."""
    from .main import _load_app

    app = _load_app(getattr(args, "file", "app.py"))
    report = run_benchmark(
        app,
        path=getattr(args, "path", "/"),
        requests=int(getattr(args, "requests", 100)),
        concurrency=int(getattr(args, "concurrency", 10)),
    )
    if getattr(args, "json", False):
        print(json.dumps(report, indent=2))
    else:
        lat = report["latency_ms"]
        mem = report["memory_kb"]
        print(f"\nPyDataUI Benchmark ({report['path']})")
        print(f"  Requests: {report['requests']} | Concurrency: {report['concurrency']} | Time: {report['elapsed_seconds']}s")
        print(f"  Throughput: {report['rps']} req/s | Errors: {report['errors']} | Avg Size: {report['avg_bytes']} B")
        print(f"  Latency: p50={lat['p50']}ms | p95={lat['p95']}ms | p99={lat['p99']}ms | max={lat['max']}ms")
        print(f"  Heap Delta: {mem['retained_delta_kb']} KB | Peak: {mem['peak_kb']} KB | Sessions: {report['active_sessions']} ({report['storage_backend']})")
        print(f"  Session Isolation: {'PASS' if report['session_isolation_ok'] else 'FAIL'}\n")

    max_p95: Optional[float] = getattr(args, "fail_p95_ms", None)
    if max_p95 is not None and report["latency_ms"]["p95"] > float(max_p95):
        return 1
    if report["errors"] > 0 or not report["session_isolation_ok"]:
        return 1
    return 0
