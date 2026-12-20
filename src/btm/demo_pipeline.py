"""Explicit checkout-only demo adapter. Only registered synthetic scenarios are executable."""

from __future__ import annotations

import asyncio
import os
import re
import tempfile
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import httpx
from demo.app import (
    EXCEPTION_MAP,
    DemoBoundaryError,
    DemoDependencyTimeoutError,
    DemoStateNullError,
    create_app,
)
from demo.dependencies import SyntheticInventoryClient
from demo.fixtures import create_synthetic_profile_db
from demo.models import ProfileRequest, QuoteRequest, ReserveRequest

from btm.contracts.builds import BuildRecord
from btm.contracts.common import EventType, EvidenceLevel, FailureKind
from btm.contracts.replay import EvaluationResult, SafeFailure, VerificationRecord
from btm.evidence import compile_unsigned_evidence_capsule
from btm.integrity import sha256_hex
from btm.ipc import UnixDatagramReceiver
from btm.parameter_dictionary import DEMO_IMAGE_DIGEST, build_demo_srpd, dictionary_sha256
from btm.privacy import load_policy_file, validate_policy_binding
from btm.reconstruction import BudgetLedger, run_bounded_search
from btm.recorder import BoundedRingRecorder, EnrolledProducer
from btm.replay import (
    NDJSONWorkerClient,
    build_docker_sandbox_args,
    require_docker_sandbox_for_public_replay,
)
from btm.sdk.client import BTMSDKClient, EnrollmentConfig
from btm.strategy_compiler import FieldContract, PublicOperationContract, compile_strategy
from btm.verification import (
    RegisteredPredicate,
    is_different_failure,
    matches_normalized_symptom,
    verify_five_runs,
)

ROOT = Path(__file__).resolve().parents[2]
# Reviewed local demo fixture. Never take an executable image name from a capsule.
IMAGE = "btm-demo@sha256:f2acfaecd919681a3c91f539251b81b03b2c56a468adad7bc5598a33e7b49719"
IMAGE = os.environ.get("BTM_DEMO_IMAGE_REF") or IMAGE
if not re.fullmatch(r"[a-z0-9][a-z0-9._:/-]*@sha256:[0-9a-f]{64}", IMAGE):
    raise ValueError("Expected a pinned demo image")


@dataclass(frozen=True)
class Scenario:
    profile: str
    target: SafeFailure
    fields: tuple[FieldContract, ...]
    state: str = "state_good"
    dependency: str = "dep_ok"


CASES = {
    "quote": Scenario(
        "boundary_v1",
        SafeFailure(FailureKind.EXCEPTION, 12, "exc_arithmetic", "handler", (12, 18)),
        (
            FieldContract("quantity", "int", 4, 0, 100),
            FieldContract("discount_cents", "int", 6, 0, 1000),
        ),
    ),
    "reserve": Scenario(
        "dependency_failure_v1",
        SafeFailure(
            FailureKind.DEPENDENCY_FAILURE, 13, "exc_dependency_timeout", "dependency", (13, 21)
        ),
        (FieldContract("quantity", "int", 4, 1, 50),),
        dependency="dep_timeout",
    ),
    "profile": Scenario(
        "state_dependent_v1",
        SafeFailure(FailureKind.STATE_FAILURE, 14, "exc_state_null", "state_read", (14, 31)),
        (FieldContract("include_region", "bool", 9),),
        state="state_null_region",
    ),
}


def binding() -> str:
    policy = load_policy_file(ROOT / "policies/demo-policy.json")
    srpd = build_demo_srpd()
    validate_policy_binding(policy, srpd)
    return sha256_hex((policy.digest_sha256 + dictionary_sha256(srpd) + IMAGE).encode())


def capture(name: str) -> tuple[dict[str, Any], dict[str, Any]]:
    case = CASES[name]
    target = case.target
    policy = load_policy_file(ROOT / "policies/demo-policy.json")
    srpd = build_demo_srpd()
    validate_policy_binding(policy, srpd)
    epoch = uuid.uuid4().hex
    with tempfile.TemporaryDirectory(prefix="btm-local-") as tmp:
        db = Path(tmp) / "source.db"
        create_synthetic_profile_db(db, profile_id=case.state)
        sock = Path(tmp) / "rec.sock"
        with UnixDatagramReceiver(sock) as receiver:
            rec = BoundedRingRecorder.for_host(policy=policy, srpd=srpd)
            rec.enroll_producer(EnrolledProducer(7, epoch, os.getpid(), os.getuid(), os.getgid()))
            sdk = BTMSDKClient(
                EnrollmentConfig(
                    app_id="demo_orders",
                    image_digest=DEMO_IMAGE_DIGEST,
                    policy=policy,
                    srpd=srpd,
                    producer_id=7,
                    session_epoch=epoch,
                    socket_path=sock,
                    exception_map=EXCEPTION_MAP,
                    operation_models={12: QuoteRequest, 13: ReserveRequest, 14: ProfileRequest},
                )
            )
            try:
                app = create_app(
                    db_path=db,
                    sdk_client=sdk,
                    inventory=SyntheticInventoryClient(
                        outcomes=("timeout" if name == "reserve" else "ok",)
                    ),
                )

                async def trigger() -> None:
                    async with httpx.AsyncClient(
                        transport=httpx.ASGITransport(app=app), base_url="http://local"
                    ) as client:
                        body = {
                            "quote": {"quantity": 0},
                            "reserve": {"quantity": 2},
                            "profile": {"include_region": True},
                        }[name]
                        await client.post("/v1/orders/" + name, json=body)

                try:
                    asyncio.run(trigger())
                except (DemoBoundaryError, DemoDependencyTimeoutError, DemoStateNullError) as exc:
                    if EXCEPTION_MAP[type(exc)] != target.operation_id - 11:
                        raise ValueError("Unexpected scenario")
                else:
                    raise ValueError("Expected failure absent")
                if sdk.dropped_units:
                    raise ValueError("Incomplete capture")
            finally:
                sdk.close()
            rec.poll_receiver(receiver)
            snap = rec.capture_snapshot(session_epoch=epoch)
            if not snap or not any(m.unit.e == EventType.FAILURE for m in snap.records):
                raise ValueError("Missing failure")
            if len({m.unit.c for m in snap.records}) != 1:
                raise ValueError("Correlation mismatch")
    build = BuildRecord(
        "1.0",
        "demo_orders",
        "demo_orders_v1",
        "0" * 40,
        sha256_hex((ROOT / "uv.lock").read_bytes()),
        IMAGE.split("@")[1],
        "linux/amd64",
        "local:demo_orders",
        1,
        "demo_worker_v1",
        binding(),
        "demo_srpd",
        dictionary_sha256(srpd),
        "1.0",
        case.profile,
        "1.0",
        "active",
    )
    cap, _ = compile_unsigned_evidence_capsule(
        snapshot=snap,
        build=build,
        failure_kind=target.kind,
        operation_id=target.operation_id,
        exception_code=target.exception_code,
        phase=target.phase,
        frame_ids=target.frame_ids,
        requires_state_fixture=name == "profile",
        requires_dependency_mocks=name == "reserve",
    )
    if cap["completeness"]["status"] != "complete":
        raise ValueError("Incomplete capture")
    return cap, rec.health_summary()


def replay(cap: dict[str, Any], strategy: str) -> VerificationRecord:
    case = next(c for c in CASES.values() if c.profile == cap["build"]["profile_id"])
    t = case.target
    if (
        cap["build"]["image_digest"] != IMAGE.split("@")[1]
        or cap["completeness"]["status"] != "complete"
        or cap["failure"]
        != dict(
            kind=t.kind.value,
            operation_id=t.operation_id,
            exception_code=t.exception_code,
            phase=t.phase,
            frame_ids=list(t.frame_ids),
        )
    ):
        raise ValueError("Profile mismatch")
    require_docker_sandbox_for_public_replay()
    contract = PublicOperationContract(t.operation_id, case.profile, case.fields)
    compiled = compile_strategy(
        mode="C" if strategy == "incident-guided" else "B",
        public_contract=contract,
        approved_features=cap["features"]["input"] if strategy == "incident-guided" else [],
    )
    args = build_docker_sandbox_args(image_ref=IMAGE)
    ledger = BudgetLedger.start()

    def worker() -> NDJSONWorkerClient:
        return NDJSONWorkerClient(args, isolation_label="docker_h3_restricted")

    def hello(w: NDJSONWorkerClient) -> None:
        w.hello(
            expected_build_id="demo_orders_v1",
            expected_image_manifest_digest=DEMO_IMAGE_DIGEST,
            operation_id=t.operation_id,
            startup_timeout=20,
        )

    def execute(w: NDJSONWorkerClient, candidate: dict[str, Any]) -> EvaluationResult:
        return w.evaluate(
            operation_id=t.operation_id,
            candidate=candidate,
            fixture_profile_id=case.state,
            dependency_profile_id=case.dependency,
            observation_profile_id=case.profile,
        )

    pred = RegisteredPredicate(
        "pred_" + case.profile,
        "1.0",
        "demo_orders",
        case.profile,
        "1.0",
        IMAGE.split("@")[1],
        EvidenceLevel.SYMPTOM,
        matches_normalized_symptom,
    )
    with worker() as first:
        hello(first)
        found = run_bounded_search(
            compiled=compiled,
            ledger=ledger,
            execute_candidate=lambda c: execute(first, c),
            matches_target=lambda r: matches_normalized_symptom(r, t),
            is_other_failure=lambda r: is_different_failure(r, t),
        )
        if found.found_candidate is None:
            raise ValueError("No reproduction")
        with worker() as fresh:
            hello(fresh)
            return verify_five_runs(
                candidate=found.found_candidate,
                target=t,
                predicate=pred,
                ledger=ledger,
                image_digest=pred.image_digest,
                run_on_persistent=lambda c: execute(first, c),
                run_on_fresh_worker=lambda c: execute(fresh, c),
            )
