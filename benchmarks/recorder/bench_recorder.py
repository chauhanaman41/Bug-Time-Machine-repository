"""Equal-fidelity Event v1 JSON vs 128-byte binary codec benchmark (Doc 09, Doc 22)."""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from btm.codec import (  # noqa: E402
    decode_event_binary,
    decode_event_json,
    encode_event_binary,
    encode_event_json,
)
from btm.contracts.common import EventType, FeatureStatus  # noqa: E402
from btm.contracts.events import EventUnit, FeatureTuple  # noqa: E402
from btm.contracts.limits import FR_L02_RING_CAPACITY, FR_L03_RING_MAX_BYTES  # noqa: E402


def run_benchmark(iterations: int = 10_000) -> dict[str, object]:
    sample = EventUnit(
        v=1,
        e=EventType.OP_START,
        f=0,
        u=7,
        q=12345,
        t=9876543210,
        c="00112233445566778899aabbccddeeff",
        o=12,
        s=1,
        i=0,
        n=1,
        p=(
            FeatureTuple(4, FeatureStatus.OBSERVED, 4),
            FeatureTuple(6, FeatureStatus.OBSERVED, 6),
        ),
    )
    json_bytes = encode_event_json(sample)
    bin_bytes = encode_event_binary(sample)

    t0 = time.perf_counter_ns()
    for _ in range(iterations):
        raw = encode_event_json(sample)
        decode_event_json(raw)
    t_json_ns = (time.perf_counter_ns() - t0) / iterations

    t0 = time.perf_counter_ns()
    for _ in range(iterations):
        raw = encode_event_binary(sample)
        decode_event_binary(raw)
    t_bin_ns = (time.perf_counter_ns() - t0) / iterations

    return {
        "iterations": iterations,
        "ring_capacity_slots": FR_L02_RING_CAPACITY,
        "ring_max_bytes": FR_L03_RING_MAX_BYTES,
        "json_v1": {
            "bytes_per_record": len(json_bytes),
            "ring_bytes_full": len(json_bytes) * FR_L02_RING_CAPACITY,
            "roundtrip_ns": round(t_json_ns, 1),
        },
        "binary_128b": {
            "bytes_per_record": len(bin_bytes),
            "ring_bytes_full": len(bin_bytes) * FR_L02_RING_CAPACITY,
            "roundtrip_ns": round(t_bin_ns, 1),
        },
        "speedup_factor": round(t_json_ns / max(1.0, t_bin_ns), 2),
        "byte_ratio_json_to_binary": round(len(json_bytes) / len(bin_bytes), 2),
    }


if __name__ == "__main__":
    print(json.dumps(run_benchmark(), indent=2))
