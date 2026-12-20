"""In-image NDJSON replay worker executing the original `demo.app` (Doc 15 §7).

Communicates strictly over stdin/stdout with one JSON object per line.
Never imports Hypothesis, host AWS clients, or hidden evaluator oracles.
"""

from __future__ import annotations

import asyncio
import os
import sys
import tempfile
from pathlib import Path
from typing import Any

import httpx

from btm.contracts.common import AppOutcome
from btm.contracts.limits import WORKER_MAX_WIRE_BYTES, WORKER_PROTOCOL_VERSION
from btm.errors import BTMError
from btm.parameter_dictionary import DEMO_IMAGE_DIGEST
from btm.worker_protocol import decode_message, encode_message
from demo.app import (
    DemoBoundaryError,
    DemoDependencyTimeoutError,
    DemoDiscountBoundaryError,
    DemoStateMissingError,
    DemoStateNullError,
    create_app,
)
from demo.reset import WorkerState, reset_worker_state

APP_BUILD_ID = "demo_orders_v1"
APP_CONTRACT_DIGEST = DEMO_IMAGE_DIGEST

_OP_PATHS = {
    12: "/v1/orders/quote",
    13: "/v1/orders/reserve",
    14: "/v1/orders/profile",
}

_EXC_MAP: dict[type[BaseException], tuple[str, str, list[int]]] = {
    DemoBoundaryError: ("exc_arithmetic", "handler", [12, 18]),
    DemoDiscountBoundaryError: ("exc_arithmetic", "discount_cap", [12, 19]),
    DemoDependencyTimeoutError: ("exc_dependency_timeout", "dependency", [13, 21]),
    DemoStateNullError: ("exc_state_null", "state_read", [14, 31]),
    DemoStateMissingError: ("exc_state_missing", "state_read", [14, 32]),
}


async def _run_evaluation(
    state: WorkerState,
    msg: dict[str, Any],
    *,
    fixed_mode: bool,
) -> dict[str, Any]:
    msg_id = str(msg["message_id"])
    op_id = int(msg["operation_id"])
    path = _OP_PATHS.get(op_id)
    if path is None:
        return {
            "protocol_version": WORKER_PROTOCOL_VERSION,
            "type": "protocol_error",
            "message_id": msg_id,
            "error_code": "unknown_operation",
            "app_invoked": False,
        }

    reset_info = reset_worker_state(
        state,
        fixture_profile_id=str(msg.get("fixture_profile_id", "state_good")),
        dependency_profile_id=str(msg.get("dependency_profile_id", "dep_ok")),
    )
    if reset_info["reset_status"] != "clean":
        return {
            "protocol_version": WORKER_PROTOCOL_VERSION,
            "type": "evaluation_result",
            "message_id": msg_id,
            "execution_completed": False,
            "app_invoked": False,
            "reset_status": "unsafe",
            "app_outcome": AppOutcome.FIXTURE_SETUP_FAILED.value,
            "http_status": None,
            "exception_class_id": None,
            "failure_phase_id": None,
            "normalized_frame_ids": [],
            "dependency_observations": [],
            "state_observations": [],
            "duration_bucket_id": 0,
            "observation_profile_version": "1.0",
        }

    app = create_app(
        db_path=reset_info["db_path"],
        inventory=reset_info["inventory"],
        sdk_client=None,
        fixed_mode=fixed_mode,
    )
    state.quote_cache = app.state.quote_cache
    candidate = msg["candidate"]

    transport = httpx.ASGITransport(app=app, raise_app_exceptions=True)
    exc_class_id: str | None = None
    failure_phase: str | None = None
    frame_ids: list[int] = []
    http_status: int | None = None
    app_outcome = AppOutcome.OK

    async with httpx.AsyncClient(transport=transport, base_url="http://btm-worker.invalid") as client:
        try:
            resp = await client.post(path, json=candidate)
            http_status = resp.status_code
            if http_status == 422:
                app_outcome = AppOutcome.INPUT_VALIDATION_REJECTED
        except BaseException as exc:
            meta = _EXC_MAP.get(type(exc))
            if meta is not None:
                exc_class_id, failure_phase, frame_ids = meta
            else:
                exc_class_id, failure_phase, frame_ids = ("unknown_exception", "handler", [])
            app_outcome = AppOutcome.APPLICATION_EXCEPTION

    dep_obs = [
        {"dependency_id": 8, "ordinal": idx + 1, "sku_seen": bool(sku)}
        for idx, (sku, _qty) in enumerate(reset_info["inventory"].calls)
    ]
    state_obs: list[dict[str, Any]] = []
    if op_id == 14:
        state_obs.append({"fixture_profile_id": str(msg.get("fixture_profile_id", "state_good"))})

    return {
        "protocol_version": WORKER_PROTOCOL_VERSION,
        "type": "evaluation_result",
        "message_id": msg_id,
        "execution_completed": True,
        "app_invoked": True,
        "reset_status": "clean",
        "app_outcome": app_outcome.value,
        "http_status": http_status,
        "exception_class_id": exc_class_id,
        "failure_phase_id": failure_phase,
        "normalized_frame_ids": frame_ids,
        "dependency_observations": dep_obs,
        "state_observations": state_obs,
        "duration_bucket_id": 1,
        "observation_profile_version": "1.0",
    }


def _write_line(out: Any, msg: dict[str, Any]) -> None:
    out.write(encode_message(msg, from_host=False))
    out.flush()


def main() -> int:
    fixed_mode = os.environ.get("BTM_DEMO_FIXED_MODE") == "1"
    stdin = sys.stdin.buffer
    stdout = sys.stdout.buffer

    with tempfile.TemporaryDirectory(prefix="btm-worker-") as tmp_root:
        state = WorkerState(scratch_dir=Path(tmp_root))
        while True:
            line = stdin.readline(WORKER_MAX_WIRE_BYTES + 1)
            if not line:
                return 0
            try:
                msg = decode_message(line, expect_from_host=True)
            except BTMError:
                _write_line(
                    stdout,
                    {
                        "protocol_version": WORKER_PROTOCOL_VERSION,
                        "type": "protocol_error",
                        "message_id": "msg_invalid0",
                        "error_code": "protocol_error",
                        "app_invoked": False,
                    },
                )
                continue

            mtype = msg["type"]
            msg_id = str(msg["message_id"])
            if mtype == "hello":
                _write_line(
                    stdout,
                    {
                        "protocol_version": WORKER_PROTOCOL_VERSION,
                        "type": "hello_ack",
                        "message_id": msg_id,
                        "worker_version": "0.1.0",
                        "worker_protocol_version": WORKER_PROTOCOL_VERSION,
                        "app_build_id": APP_BUILD_ID,
                        "app_contract_digest": APP_CONTRACT_DIGEST,
                        "capabilities": ["evaluate", "reset", "health"],
                        "ready": True,
                    },
                )
            elif mtype == "health":
                _write_line(
                    stdout,
                    {
                        "protocol_version": WORKER_PROTOCOL_VERSION,
                        "type": "health_ack",
                        "message_id": msg_id,
                        "healthy": True,
                    },
                )
            elif mtype == "reset":
                res = reset_worker_state(state)
                _write_line(
                    stdout,
                    {
                        "protocol_version": WORKER_PROTOCOL_VERSION,
                        "type": "reset_ack",
                        "message_id": msg_id,
                        "reset_status": res["reset_status"],
                    },
                )
            elif mtype == "evaluate":
                reply = asyncio.run(_run_evaluation(state, msg, fixed_mode=fixed_mode))
                _write_line(stdout, reply)
            elif mtype == "shutdown":
                _write_line(
                    stdout,
                    {
                        "protocol_version": WORKER_PROTOCOL_VERSION,
                        "type": "shutdown_ack",
                        "message_id": msg_id,
                    },
                )
                return 0


if __name__ == "__main__":
    raise SystemExit(main())
