"""Deterministically export Draft 2020-12 JSON Schemas from canonical code (Doc 06, ADR-043)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from btm.contracts.capsules import (  # noqa: E402
    build_capsule_v1_schema,
    build_envelope_v1_schema,
    build_replay_report_v1_schema,
    build_worker_schemas,
)
from btm.strict_json import canonical_json_bytes  # noqa: E402


def _schemas() -> dict[str, dict[str, Any]]:
    worker_req, worker_res = build_worker_schemas()
    return {
        "capsule-v1.schema.json": build_capsule_v1_schema(),
        "capsule-envelope-v1.schema.json": build_envelope_v1_schema(),
        "replay-report-v1.json": build_replay_report_v1_schema(),
        "worker-request-v1.json": worker_req,
        "worker-result-v1.json": worker_res,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Export or verify canonical JSON schemas.")
    parser.add_argument("--check", action="store_true", help="Fail if schemas drift.")
    args = parser.parse_args()

    out_dir = ROOT / "schemas"
    out_dir.mkdir(parents=True, exist_ok=True)
    drifted: list[str] = []
    for name, doc in _schemas().items():
        rendered = canonical_json_bytes(doc).decode("utf-8") + "\n"
        path = out_dir / name
        if args.check:
            if not path.exists() or path.read_text(encoding="utf-8") != rendered:
                drifted.append(name)
        else:
            path.write_text(rendered, encoding="utf-8")
    if drifted:
        print("Schema drift detected:", ", ".join(drifted))
        return 1
    print(f"Schemas {'verified' if args.check else 'exported'}: {len(_schemas())}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
