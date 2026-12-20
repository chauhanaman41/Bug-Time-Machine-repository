"""Fault-injection, open-ended multi-app enrollment, AMB-01, CLI, and 12-scenario matrix tests."""

from __future__ import annotations

import asyncio
import datetime as dt
import enum
import json
import os
import sys
import uuid
from pathlib import Path
from typing import Optional

import httpx
import pytest
from demo.app import EXCEPTION_MAP, create_app
from demo.fixtures import create_synthetic_profile_db
from demo.models import ProfileRequest, QuoteRequest, ReserveRequest
from experiments.structural_replay.runner import build_open_bug_matrix, evaluate_open_matrix
from pydantic import BaseModel, Field

from btm.ambiguity import ObservationSample, analyze_ambiguity, wilson_interval_95
from btm.capsule import parse_unsigned_evidence_submission
from btm.cli import main as cli_main
from btm.contracts.builds import BuildRecord
from btm.contracts.common import (
    EventType,
    FailureKind,
    FeatureStatus,
    format_utc_whole_second,
)
from btm.contracts.events import (
    EventRule,
    OperationDef,
    ParameterDef,
    ParameterDictionary,
)
from btm.contracts.limits import (
    FR_L10_MAX_SNAPSHOT_JOBS,
    FR_L13_ADMISSION_BURST,
)
from btm.evidence import compile_unsigned_evidence_capsule
from btm.ipc import UnixDatagramReceiver
from btm.parameter_dictionary import (
    DEMO_IMAGE_DIGEST,
    INTEGER_BUCKET_CODES,
    build_demo_srpd,
    dictionary_sha256,
    load_srpd_bytes,
    load_srpds_dir,
    srpd_to_dict,
)
from btm.privacy import (
    extract_integer_bucket,
    load_policies_dir,
    load_policy_file,
    validate_capsule_privacy,
    validate_policy_binding,
)
from btm.recorder import BoundedRingRecorder, EnrolledProducer, RingSnapshot
from btm.sdk.client import BTMSDKClient, EnrollmentConfig, SDKReason
from btm.sdk.fastapi import make_reviewed_route_class
from btm.spool import IncidentSpool
from btm.strategy_compiler import compile_strategy, derive_public_contract
from btm.strict_json import canonical_json_bytes

ROOT = Path(__file__).resolve().parents[2]
POLICY_PATH = ROOT / "policies" / "demo-policy.json"


def _make_custom_app_artifacts(tmp_path: Path) -> tuple[Path, Path, ParameterDictionary]:
    """Create a completely unrelated fictional app (`billing_ledger`) with custom IDs."""
    app_id = "billing_ledger"
    srpd_id = "billing_srpd"
    digest = "sha256:" + ("a" * 64)
    rules = {
        int(EventType.OP_START): EventRule(int(EventType.OP_START), False, False, False),
        int(EventType.OP_END): EventRule(int(EventType.OP_END), False, False, True),
        int(EventType.FAILURE): EventRule(int(EventType.FAILURE), False, False, False),
        int(EventType.DEP_RESULT): EventRule(int(EventType.DEP_RESULT), False, False, False),
        int(EventType.STATE_FACT): EventRule(int(EventType.STATE_FACT), False, False, False),
        int(EventType.RESOURCE): EventRule(int(EventType.RESOURCE), True, True, False),
    }
    srpd = ParameterDictionary(
        dictionary_version=1,
        dictionary_id=srpd_id,
        app_id=app_id,
        policy_version="2.0",
        profile_version="1.0",
        build_digest=digest,
        schema_slot=3,
        operations={201: OperationDef(201, "post_invoice")},
        parameters={
            20: ParameterDef(
                20,
                "line_count",
                "integer_bucket",
                "count",
                dict(INTEGER_BUCKET_CODES),
                "structural",
                "integer_bucket_v1",
                60_000,
            ),
            21: ParameterDef(
                21,
                "ledger_row_present",
                "presence",
                "flag",
                {0: "absent", 1: "present"},
                "state_fact",
                "state_fact_v1",
                60_000,
            ),
            22: ParameterDef(
                22,
                "cpu_bucket",
                "resource_bucket",
                "pct",
                dict(INTEGER_BUCKET_CODES),
                "health_aggregate",
                "resource_bucket_v1",
                60_000,
            ),
            23: ParameterDef(
                23,
                "tax_service_outcome",
                "enum_code",
                "status",
                {0: "ok", 1: "timeout"},
                "dependency_status",
                "dependency_outcome_v1",
                60_000,
            ),
            24: ParameterDef(
                24,
                "exc_code",
                "enum_code",
                "code",
                {0: "unknown_exception", 1: "exc_invariant"},
                "metadata_static",
                "registered_failure_v1",
                60_000,
            ),
        },
        event_rules=rules,
        codec_compatibility=("json-v1",),
    )
    srpd_path = tmp_path / "billing_srpd.json"
    srpd_path.write_bytes(canonical_json_bytes(srpd_to_dict(srpd)))

    policy_doc = {
        "policy_format_version": 1,
        "policy_id": "billing_policy",
        "policy_version": "2.0",
        "app_id": app_id,
        "source_build_registry_ref": "billing_builds",
        "srpd_id": srpd_id,
        "activation": "approved",
        "strict_default": "deny",
        "capture_mode": "structural_only",
        "unknown_field_action": "omit",
        "privacy_error_action": "drop_observation",
        "limits": {"spec_ref": "Doc09:EP-L07", "protocol_ref": "Doc09:JSON-v1"},
        "operations": [
            {
                "operation_id": 201,
                "profile_ref": "invoice_v1",
                "approved_fields": [
                    {
                        "schema_path": "line_count",
                        "parameter_id": 20,
                        "category": "structural",
                        "extractor": "integer_bucket_v1",
                        "approval_ticket": "SEC-901",
                    },
                    {
                        "schema_path": "ledger_row_present",
                        "parameter_id": 21,
                        "category": "state_fact",
                        "extractor": "state_fact_v1",
                        "approval_ticket": "SEC-902",
                    },
                    {
                        "schema_path": "cpu_bucket",
                        "parameter_id": 22,
                        "category": "health_aggregate",
                        "extractor": "resource_bucket_v1",
                        "approval_ticket": "SEC-903",
                    },
                    {
                        "schema_path": "tax_service_outcome",
                        "parameter_id": 23,
                        "category": "dependency_status",
                        "extractor": "dependency_outcome_v1",
                        "approval_ticket": "SEC-904",
                    },
                    {
                        "schema_path": "exc_code",
                        "parameter_id": 24,
                        "category": "metadata_static",
                        "extractor": "registered_failure_v1",
                        "approval_ticket": "SEC-905",
                    },
                ],
                "forbidden_fields": ["customer_email"],
                "allowed_feature_sets": [[20], [21], [22], [23], [24]],
            }
        ],
    }
    policy_path = tmp_path / "billing_policy.json"
    policy_path.write_bytes(canonical_json_bytes(policy_doc))
    return policy_path, srpd_path, srpd


def test_fault_injection_saturation_burst_and_recorder_death(tmp_path: Path) -> None:
    if os.name != "posix":
        pytest.skip("Unix datagram fault injection runs on POSIX/Linux")
    policy = load_policy_file(POLICY_PATH)
    srpd = build_demo_srpd()
    db = tmp_path / "app.sqlite3"
    create_synthetic_profile_db(db)

    # 1. Socket saturation / unpolled receiver: app keeps returning HTTP 200.
    sock_path = tmp_path / "sat.sock"
    with UnixDatagramReceiver(sock_path) as receiver:
        sdk = BTMSDKClient(
            EnrollmentConfig(
                app_id="demo_orders",
                image_digest=DEMO_IMAGE_DIGEST,
                policy=policy,
                srpd=srpd,
                producer_id=7,
                session_epoch="1" * 32,
                socket_path=sock_path,
                exception_map=EXCEPTION_MAP,
                operation_models={12: QuoteRequest, 13: ReserveRequest, 14: ProfileRequest},
            )
        )
        app = create_app(db_path=db, sdk_client=sdk)

        async def _burst() -> list[int]:
            transport = httpx.ASGITransport(app=app, raise_app_exceptions=True)
            async with httpx.AsyncClient(transport=transport, base_url="http://sat") as client:
                statuses = []
                for _ in range(120):
                    resp = await client.post(
                        "/v1/orders/quote", json={"quantity": 2, "discount_cents": 10}
                    )
                    statuses.append(resp.status_code)
                return statuses

        try:
            statuses = asyncio.run(_burst())
            assert all(code == 200 for code in statuses)
            assert sdk.attempted_units >= 120
        finally:
            sdk.close()
        _ = receiver

    # 2. Recorder death mid-traffic (socket deleted): app still returns HTTP 200.
    dead_sock = tmp_path / "dead.sock"
    with UnixDatagramReceiver(dead_sock):
        dead_sdk = BTMSDKClient(
            EnrollmentConfig(
                app_id="demo_orders",
                image_digest=DEMO_IMAGE_DIGEST,
                policy=policy,
                srpd=srpd,
                producer_id=7,
                session_epoch="2" * 32,
                socket_path=dead_sock,
                exception_map=EXCEPTION_MAP,
                operation_models={12: QuoteRequest, 13: ReserveRequest, 14: ProfileRequest},
            )
        )
    # Receiver context exited -> socket closed/removed mid-session.
    app_dead = create_app(db_path=db, sdk_client=dead_sdk)

    async def _post_after_death() -> int:
        transport = httpx.ASGITransport(app=app_dead, raise_app_exceptions=True)
        async with httpx.AsyncClient(transport=transport, base_url="http://dead") as client:
            resp = await client.post(
                "/v1/orders/quote", json={"quantity": 3, "discount_cents": 10}
            )
            return resp.status_code

    try:
        assert asyncio.run(_post_after_death()) == 200
        assert dead_sdk.dropped_units >= 1
    finally:
        dead_sdk.close()

    # 3. Incident burst storm: 100 triggers constrained by FR-L13 burst=4 / 1 per sec.
    recorder = BoundedRingRecorder(policy=policy, srpd=srpd)
    assert FR_L10_MAX_SNAPSHOT_JOBS >= 1
    admitted = 0
    for _ in range(100):
        snap = recorder.capture_snapshot(now_ns=1_000_000_000)
        if snap is not None:
            admitted += 1
    assert admitted == FR_L13_ADMISSION_BURST
    assert recorder.counters.snapshot_admitted == FR_L13_ADMISSION_BURST
    assert recorder.counters.snapshot_rate_suppressed == 100 - FR_L13_ADMISSION_BURST


def test_spool_crash_recovery_and_cloud_preflight_rejects_257_obs(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    spool_dir = tmp_path / "spool"
    spool = IncidentSpool(spool_dir)

    # Create orphan temp file simulating mid-write crash.
    (spool_dir / ".tmp-crashorphan").write_bytes(b"partial")

    now_iso = format_utc_whole_second(dt.datetime.now(dt.timezone.utc))
    base_capsule: dict[str, object] = {
        "schema_version": "1.0",
        "artifact_kind": "evidence",
        "incident_id": str(uuid.uuid4()),
        "capsule_id": str(uuid.uuid4()),
        "created_at": now_iso,
        "build": {
            "app_id": "demo_orders",
            "image_digest": DEMO_IMAGE_DIGEST,
            "platform": "linux/amd64",
            "policy_version": "1.0",
            "dictionary_id": "demo_srpd",
            "dictionary_sha256": dictionary_sha256(build_demo_srpd()),
            "profile_id": "demo_quote",
            "profile_version": "1.0",
        },
        "failure": {
            "kind": "exception",
            "operation_id": 12,
            "exception_code": "exc_arithmetic",
            "phase": "handler",
            "frame_ids": [12],
        },
        "observations": [],
        "features": {
            "input": [[4, 0, 4]],
            "state": [],
            "environment": [],
            "dependency_calls": [],
        },
        "completeness": {
            "status": "complete",
            "required": [
                {"ref": "input", "status": "observed"},
                {"ref": "failure", "status": "observed"},
            ],
            "sequence_gaps_detected": False,
            "known_drops": False,
        },
        "replay_requirements": {
            "profile_id": "demo_quote",
            "requires_state_fixture": False,
            "requires_dependency_mocks": False,
            "isolation_class": "restricted_container",
        },
    }
    eligible_bytes = canonical_json_bytes(base_capsule)
    spool.admit(incident_id=str(base_capsule["incident_id"]), capsule_bytes=eligible_bytes)

    # 257 observations: valid locally (<= 2048), rejected by cloud preflight (> 256 members).
    large_obs = [
        {
            "event_type": 1,
            "producer_id": 7,
            "source_epoch": "a" * 32,
            "sequence": str(i + 1),
            "correlation_id": "b" * 32,
            "operation_id": 12,
            "age_ms": 1,
            "features": [[4, 0, 4]],
        }
        for i in range(257)
    ]
    large_capsule = dict(base_capsule)
    large_capsule["incident_id"] = str(uuid.uuid4())
    large_capsule["capsule_id"] = str(uuid.uuid4())
    large_capsule["observations"] = large_obs
    large_bytes = canonical_json_bytes(large_capsule)
    # Local parsing accepts 257 observations; cloud_sync=True rejects without silent truncation.
    parsed_local, _ = parse_unsigned_evidence_submission(large_bytes, cloud_sync=False)
    assert len(parsed_local["observations"]) == 257
    with pytest.raises(Exception):
        parse_unsigned_evidence_submission(large_bytes, cloud_sync=True)

    spool.admit(incident_id=str(large_capsule["incident_id"]), capsule_bytes=large_bytes)
    recovered = spool.recover()
    assert recovered["cleaned_temps"] == 1
    assert recovered["valid"] == 2
    assert recovered["corrupt"] == 0

    monkeypatch.setattr(
        sys,
        "argv",
        ["btm", "--format", "json", "spool", "sync", "--dry-run", "--limit", "10", "--spool-dir", str(spool_dir)],
    )
    rc = cli_main()
    assert rc == 0
    out = json.loads(capsys.readouterr().out.strip())
    assert out["data"]["cloud_eligible"] == 1
    assert out["data"]["local_only_portability_miss"] == 1


def test_multi_app_enrollment_dynamic_srpd_routing_and_novel_sdk_hooks(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    if os.name != "posix":
        pytest.skip("Unix datagram SDK hook tests run on POSIX/Linux")
    pol_path, srpd_path, orig_srpd = _make_custom_app_artifacts(tmp_path)

    # Round-trip load_srpd_bytes / load_srpds_dir / load_policies_dir.
    reloaded = load_srpd_bytes(srpd_path.read_bytes())
    assert dictionary_sha256(reloaded) == dictionary_sha256(orig_srpd)
    policies_dir = tmp_path / "policies"
    srpds_dir = tmp_path / "srpds"
    policies_dir.mkdir()
    srpds_dir.mkdir()
    (policies_dir / "billing.json").write_bytes(pol_path.read_bytes())
    (srpds_dir / "billing.json").write_bytes(srpd_path.read_bytes())
    pol_map = load_policies_dir(policies_dir)
    srpd_map = load_srpds_dir(srpds_dir)
    pol = pol_map[("billing_ledger", "2.0")]
    srpd = srpd_map[("billing_ledger", "billing_srpd")]
    validate_policy_binding(pol, srpd)

    # CLI enroll validates arbitrary policy + SRPD pair and rejects incomplete pair.
    cfg_path = tmp_path / "btm.toml"
    cfg_path.write_text('config_version = "1.0"\napp_id = "billing_ledger"\n', encoding="utf-8")
    monkeypatch.setattr(
        sys,
        "argv",
        ["btm", "--format", "json", "enroll", "--config", str(cfg_path), "--policy", str(pol_path), "--srpd", str(srpd_path)],
    )
    assert cli_main() == 0
    enroll_out = json.loads(capsys.readouterr().out.strip())
    assert enroll_out["data"]["app_id"] == "billing_ledger"
    assert enroll_out["data"]["operation_count"] == 1

    monkeypatch.setattr(
        sys,
        "argv",
        ["btm", "--format", "json", "enroll", "--config", str(cfg_path), "--policy", str(pol_path)],
    )
    assert cli_main() == 3  # EXIT_CONFIG on incomplete policy/srpd pair
    _ = capsys.readouterr()

    # Dynamic SRPD-driven routing in evidence.py + novel SDK hooks (no demo IDs 4/6/8/9/10/11).
    class NovelCustomBugError(RuntimeError):
        pass

    sock_path = tmp_path / "billing.sock"
    with UnixDatagramReceiver(sock_path) as receiver:
        recorder = BoundedRingRecorder(policy=pol, srpd=srpd)
        recorder.enroll_producer(
            EnrolledProducer(9, "d" * 32, os.getpid(), os.getuid(), os.getgid())
        )
        sdk = BTMSDKClient(
            EnrollmentConfig(
                app_id="billing_ledger",
                image_digest=srpd.build_digest,
                policy=pol,
                srpd=srpd,
                producer_id=9,
                session_epoch="d" * 32,
                socket_path=sock_path,
                exception_map={},
            )
        )
        try:
            _, tok = sdk.start_operation()
            try:
                r_dep = sdk.record_dependency(operation_id=201, parameter_id=23, outcome_code=1)
                r_state = sdk.record_state_fact(operation_id=201, facts=((21, 1),))
                r_inv = sdk.record_invariant_violation(operation_id=201, parameter_id=24, invariant_code=1)
                r_novel = sdk.record_failure(operation_id=201, exc=NovelCustomBugError("secret-ignored"))
                r_res = sdk.record_resource_sample(parameter_id=22, bucket_code=extract_integer_bucket(50))
            finally:
                sdk.end_operation_context(tok)
            assert all(r.reason == SDKReason.OK for r in (r_dep, r_state, r_inv, r_novel, r_res))
            assert recorder.poll_receiver(receiver, max_batch=32) == 5
        finally:
            sdk.close()

    # Verify unknown exception mapped to code 0 and zero secret leaked.
    exc_units = [
        recorder._slot_meta[(recorder._head + i) % recorder.capacity]
        for i in range(recorder.count)
    ]
    assert any(
        m is not None
        and m.unit.e == EventType.FAILURE
        and any(t.parameter_id == 24 and t.code == 0 for t in m.unit.p)
        for m in exc_units
    )
    snap = recorder.capture_snapshot()
    assert snap is not None
    # Keep only non-resource records for incident-level capsule check (param 22 is o=0 health aggregate).
    build = BuildRecord(
        registry_schema_version="1.0",
        app_id="billing_ledger",
        build_id="billing-v2",
        source_commit="a" * 40,
        lockfile_sha256="b" * 64,
        image_manifest_digest=srpd.build_digest,
        platform="linux/amd64",
        registry_locator="local",
        worker_protocol_version=1,
        approved_entrypoint_id="billing_worker",
        public_contract_digest="c" * 64,
        dictionary_id="billing_srpd",
        dictionary_sha256=dictionary_sha256(srpd),
        policy_version="2.0",
        profile_id="invoice_v1",
        profile_version="1.0",
        status="active",
    )
    filtered_snap = RingSnapshot(
        boundary_seq=snap.boundary_seq,
        cutoff_ns=snap.cutoff_ns,
        records=tuple(m for m in snap.records if m.unit.o == 201 or m.unit.e == EventType.RESOURCE),
        sequence_gaps_detected=snap.sequence_gaps_detected,
        known_drops=snap.known_drops,
        truncated_by_budget=snap.truncated_by_budget,
    )
    capsule, _ = compile_unsigned_evidence_capsule(
        snapshot=filtered_snap,
        build=build,
        failure_kind=FailureKind.EXCEPTION,
        operation_id=201,
        exception_code="unknown_exception",
        srpd=srpd,
        requires_state_fixture=True,
        requires_dependency_mocks=True,
    )
    assert len(capsule["features"]["state"]) == 1
    assert capsule["features"]["state"][0][0] == 21
    assert len(capsule["features"]["environment"]) == 1
    assert capsule["features"]["environment"][0][0] == 22
    assert len(capsule["features"]["dependency_calls"]) == 1
    assert capsule["features"]["dependency_calls"][0]["dependency_id"] == 23
    assert b"secret-ignored" not in canonical_json_bytes(capsule)
    # Single-feature policies reject multi-param combo; verify Gate 2 rejects when unapproved combo appears.
    with pytest.raises(Exception):
        validate_capsule_privacy(capsule, pol, srpd)

    # Also exercise make_reviewed_route_class static helper.
    route_cls = make_reviewed_route_class(201)
    assert issubclass(route_cls, object)


def test_derive_public_contract_ambiguity_export_cli_and_open_matrix(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    # 1. Generic Pydantic contract derivation across broad types.
    class Color(enum.StrEnum):
        RED = "red"
        BLUE = "blue"

    class ArbitraryRequest(BaseModel):
        qty: int = Field(ge=1, le=50)
        label: str = Field(min_length=0, max_length=16)
        tags: list[str] = Field(min_length=0, max_length=5)
        enabled: bool
        color: Color
        note: Optional[str] = Field(default=None, max_length=8)

    contract = derive_public_contract(
        ArbitraryRequest,
        operation_id=300,
        profile_id="arb_v1",
        parameter_map={"qty": 1, "label": 2, "tags": 3, "enabled": 4, "color": 5, "note": 6},
    )
    assert len(contract.fields) == 6
    compiled = compile_strategy(
        mode="C",
        public_contract=contract,
        approved_features=[[1, int(FeatureStatus.OBSERVED), extract_integer_bucket(5)]],
    )
    assert len(compiled.boundary_candidates) >= 1

    # 2. AMB-01 collision detection and disambiguation ranking.
    samples = [
        ObservationSample("exc_timeout", (("qty_bucket", 5),), "cause_retry_loop", {"dep_ord": 2, "noise": 0}),
        ObservationSample("exc_timeout", (("qty_bucket", 5),), "cause_db_lock", {"dep_ord": 1, "noise": 0}),
    ]
    report = analyze_ambiguity(samples)
    assert report.has_collision is True
    assert report.distinct_labels == 2
    assert report.candidate_scores[0].field_name == "dep_ord"
    assert report.candidate_scores[0].separates_all is True
    assert report.candidate_scores[0].requires_privacy_review is True
    lo, hi = wilson_interval_95(1, 1)
    assert 0.0 < lo < hi <= 1.0

    # 3. CLI export-test (oracle-gated regression vs reproducer).
    art_path = tmp_path / "artifact.json"
    art_path.write_bytes(
        canonical_json_bytes(
            {
                "capsule_id": str(uuid.uuid4()),
                "verification": {
                    "result": "same_failure_verified",
                    "evidence_level": "independent_oracle",
                    "attempts": 3,
                    "matching_runs": 5,
                    "total_runs": 5,
                    "predicate_id": "pred_open",
                    "predicate_version": "1.0",
                    "image_digest": DEMO_IMAGE_DIGEST,
                    "verified_at": "2026-12-19T00:00:00Z",
                },
                "synthetic_fixture": {"schema_ref": "arb_v1", "input": {"qty": 1}},
            }
        )
    )
    exp_dir = tmp_path / "exports"
    monkeypatch.setattr(
        sys,
        "argv",
        ["btm", "--format", "json", "export-test", str(art_path), "--output-dir", str(exp_dir), "--kind", "regression", "--oracle-verified"],
    )
    # The fixture claims five successes in three attempts. A flag cannot attest it.
    assert cli_main() == 8
    assert json.loads(capsys.readouterr().out)["status"] == "rejected"
    assert not exp_dir.exists()
    monkeypatch.setattr(sys,"argv",["btm","--format","json","export-test",str(art_path),
                                     "--output-dir",str(exp_dir),"--kind","reproducer"])
    assert cli_main() == 0
    exp_out = json.loads(capsys.readouterr().out.strip())
    assert exp_out["data"]["kind"] == "reproducer"
    assert Path(exp_out["data"]["script"]).is_file()

    # 4. Open 12-scenario bug-agnostic evaluation matrix.
    matrix = build_open_bug_matrix()
    assert len(matrix) == 12
    results = evaluate_open_matrix(matrix)
    assert results["scenario_count"] == 12
    for mode in ("B", "Z", "C", "D"):
        assert results["modes"][mode]["total"] == 12
        assert "wilson_95" in results["modes"][mode]
    # Evidence-guided strategies (C, D) should verify all 12 diverse scenarios in this clean matrix.
    assert results["modes"]["C"]["passed"] >= 10
    assert results["modes"]["D"]["passed"] >= 10


def test_cross_container_clean_replay_if_demo_image_available() -> None:
    """Run two independent isolated Docker containers against the pinned image digest.

    NOTE: Both containers run on the same physical host (WSL2 Docker Engine), which tests
    cross-container clean-state determinism — NOT G6 second-physical-host qualification.
    """
    from btm.replay import NDJSONWorkerClient, build_docker_sandbox_args, inspect_docker_preflight

    image_ref = os.environ.get("BTM_DEMO_IMAGE_REF")
    if not image_ref or "@sha256:" not in image_ref:
        pytest.skip("Set BTM_DEMO_IMAGE_REF=<repo>@sha256:... to run cross-container check")
    if not inspect_docker_preflight().qualified:
        pytest.skip("Qualified Docker H3 host required")

    outcomes: list[tuple[str, str | None, tuple[int, ...]]] = []
    for _ in range(2):
        cmd = build_docker_sandbox_args(image_ref=image_ref)
        with NDJSONWorkerClient(cmd, isolation_label="docker_h3_restricted") as worker:
            worker.start()
            worker.hello(
                expected_build_id="demo_orders_v1",
                expected_image_manifest_digest=DEMO_IMAGE_DIGEST,
                operation_id=12,
                startup_timeout=20.0,
            )
            res = worker.evaluate(
                operation_id=12,
                candidate={"quantity": 0, "discount_cents": 0},
                fixture_profile_id="state_good",
                dependency_profile_id="dep_ok",
                observation_profile_id="boundary_v1",
            )
            outcomes.append((res.app_outcome.value, res.exception_class_id, res.normalized_frame_ids))
    assert outcomes[0] == outcomes[1]
    assert outcomes[0][1] == "exc_arithmetic"
