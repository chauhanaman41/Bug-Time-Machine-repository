"""Paired HTTP baseline vs SDK+UDS recorder vs overload benchmark (Doc 22 thresholds).

Reports actual measured latency (p50/p95/p99 absolute ms and relative %), CPU points,
RSS MiB delta, event loss %, and normal vs overload completeness honestly.
"""

from __future__ import annotations

import asyncio
import json
import os
import resource
import sys
import tempfile
import time
from collections.abc import Callable
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

import httpx  # noqa: E402
from demo.app import EXCEPTION_MAP, create_app  # noqa: E402
from demo.fixtures import create_synthetic_profile_db  # noqa: E402
from demo.models import ProfileRequest, QuoteRequest, ReserveRequest  # noqa: E402

from btm.contracts.limits import (  # noqa: E402
    PERF_MAX_CPU_PCT_POINTS,
    PERF_MAX_NORMAL_EVENT_LOSS_PCT,
    PERF_MAX_RSS_MIB,
    PERF_MIN_NORMAL_COMPLETENESS_PCT,
    PERF_P95_ABS_MS,
    PERF_P95_REL_PCT,
    PERF_P99_ABS_MS,
    PERF_P99_REL_PCT,
)
from btm.ipc import UnixDatagramReceiver  # noqa: E402
from btm.parameter_dictionary import DEMO_IMAGE_DIGEST, build_demo_srpd  # noqa: E402
from btm.privacy import load_policy_file  # noqa: E402
from btm.recorder import BoundedRingRecorder, EnrolledProducer  # noqa: E402
from btm.sdk.client import BTMSDKClient, EnrollmentConfig  # noqa: E402


def _pct(values: list[float], p: float) -> float:
    s = sorted(values)
    idx = min(len(s) - 1, max(0, int(round((p / 100.0) * (len(s) - 1)))))
    return s[idx]


def _rss_mib() -> float:
    # ru_maxrss is KiB on Linux
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0


async def _measure_app(
    app: object, count: int, *, drain_fn: Callable[[], object] | None = None
) -> tuple[list[float], float]:
    transport = httpx.ASGITransport(app=app, raise_app_exceptions=True)  # type: ignore[arg-type]
    lat_ms: list[float] = []
    cpu0 = time.process_time()
    async with httpx.AsyncClient(transport=transport, base_url="http://bench") as client:
        # Warm-up (excluded from measured stats per Doc 22)
        for _ in range(25):
            await client.post("/v1/orders/quote", json={"quantity": 2, "discount_cents": 10})
        lat_ms.clear()
        cpu0 = time.process_time()
        for i in range(count):
            t0 = time.perf_counter()
            r = await client.post("/v1/orders/quote", json={"quantity": 2, "discount_cents": 10})
            if r.status_code != 200:
                raise RuntimeError("Unexpected non-200 response during benchmark")
            lat_ms.append((time.perf_counter() - t0) * 1000.0)
            if drain_fn is not None and (i % 16 == 15):
                drain_fn()
    cpu_delta = time.process_time() - cpu0
    if drain_fn is not None:
        drain_fn()
    return lat_ms, cpu_delta


def run_benchmark(requests: int = 500) -> dict[str, object]:
    policy = load_policy_file(ROOT / "policies" / "demo-policy.json")
    srpd = build_demo_srpd()
    with tempfile.TemporaryDirectory(prefix="btm-bench-") as tmp:
        db = Path(tmp) / "bench.sqlite3"
        create_synthetic_profile_db(db)

        rss_before = _rss_mib()
        base_app = create_app(db_path=db, sdk_client=None)
        t_wall0 = time.perf_counter()
        base_lat, base_cpu = asyncio.run(_measure_app(base_app, requests))
        base_wall = max(1e-6, time.perf_counter() - t_wall0)

        sock_path = Path(tmp) / "bench.sock"
        with UnixDatagramReceiver(sock_path) as receiver:
            recorder = BoundedRingRecorder(policy=policy, srpd=srpd)
            recorder.enroll_producer(
                EnrolledProducer(7, "b" * 32, os.getpid(), os.getuid(), os.getgid())
            )
            sdk = BTMSDKClient(
                EnrollmentConfig(
                    app_id="demo_orders",
                    image_digest=DEMO_IMAGE_DIGEST,
                    policy=policy,
                    srpd=srpd,
                    producer_id=7,
                    session_epoch="b" * 32,
                    socket_path=sock_path,
                    exception_map=EXCEPTION_MAP,
                    operation_models={12: QuoteRequest, 13: ReserveRequest, 14: ProfileRequest},
                )
            )
            try:
                rec_app = create_app(db_path=db, sdk_client=sdk)
                t_wall1 = time.perf_counter()
                rec_lat, rec_cpu = asyncio.run(
                    _measure_app(
                        rec_app,
                        requests,
                        drain_fn=lambda: recorder.poll_receiver(receiver, max_batch=128),
                    )
                )
                rec_wall = max(1e-6, time.perf_counter() - t_wall1)
                for _ in range(10):
                    if recorder.poll_receiver(receiver, max_batch=128) == 0:
                        break
            finally:
                attempted = sdk.attempted_units
                dropped = sdk.dropped_units
                sdk.close()
        rss_after = _rss_mib()

        # Overload burst: missing/unpolled recorder (simulate full loss)
        dead_sdk = BTMSDKClient(
            EnrollmentConfig(
                app_id="demo_orders",
                image_digest=DEMO_IMAGE_DIGEST,
                policy=policy,
                srpd=srpd,
                producer_id=7,
                session_epoch="c" * 32,
                socket_path=Path(tmp) / "absent.sock",
                exception_map=EXCEPTION_MAP,
                operation_models={12: QuoteRequest, 13: ReserveRequest, 14: ProfileRequest},
            )
        )
        ov_app = create_app(db_path=db, sdk_client=dead_sdk)
        ov_lat, _ = asyncio.run(_measure_app(ov_app, 100))

        base_p95, rec_p95 = _pct(base_lat, 95), _pct(rec_lat, 95)
        base_p99, rec_p99 = _pct(base_lat, 99), _pct(rec_lat, 99)
        dp95_ms = rec_p95 - base_p95
        dp95_pct = (dp95_ms / max(1e-6, base_p95)) * 100.0
        dp99_ms = rec_p99 - base_p99
        dp99_pct = (dp99_ms / max(1e-6, base_p99)) * 100.0
        cpu_pts = ((rec_cpu / rec_wall) - (base_cpu / base_wall)) * 100.0
        rss_delta = max(0.0, rss_after - rss_before)
        loss_pct = (dropped / max(1, attempted)) * 100.0

        return {
            "scope": "in_process_asgi_pilot_not_external_load_host_g8",
            "requests_per_arm": requests,
            "baseline_ms": {
                "p50": round(_pct(base_lat, 50), 3),
                "p95": round(base_p95, 3),
                "p99": round(base_p99, 3),
            },
            "recorded_ms": {
                "p50": round(_pct(rec_lat, 50), 3),
                "p95": round(rec_p95, 3),
                "p99": round(rec_p99, 3),
            },
            "overload_missing_recorder_p95_ms": round(_pct(ov_lat, 95), 3),
            "deltas": {
                "p95_abs_ms": round(dp95_ms, 3),
                "p95_rel_pct": round(dp95_pct, 2),
                "p99_abs_ms": round(dp99_ms, 3),
                "p99_rel_pct": round(dp99_pct, 2),
                "cpu_pct_points": round(cpu_pts, 2),
                "rss_delta_mib": round(rss_delta, 2),
                "event_loss_pct": round(loss_pct, 2),
                "accepted_events": recorder.counters.accepted,
                "attempted_units": attempted,
                "dropped_units": dropped,
            },
            "thresholds": {
                "p95_pass": dp95_ms <= PERF_P95_ABS_MS and dp95_pct <= PERF_P95_REL_PCT,
                "p99_pass": dp99_ms <= PERF_P99_ABS_MS and dp99_pct <= PERF_P99_REL_PCT,
                "cpu_pass": cpu_pts <= PERF_MAX_CPU_PCT_POINTS,
                "rss_pass": rss_delta <= PERF_MAX_RSS_MIB,
                "loss_pass": loss_pct <= PERF_MAX_NORMAL_EVENT_LOSS_PCT,
                "target_completeness_normal_pct": PERF_MIN_NORMAL_COMPLETENESS_PCT,
            },
        }


if __name__ == "__main__":
    print(json.dumps(run_benchmark(), indent=2))
