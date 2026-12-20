"""End-to-end local pipeline: SDK -> UDS recorder -> spool -> fake AWS -> replay -> report -> canary scan."""

from __future__ import annotations

import asyncio
import datetime as dt
import json
import os
import socket
import sys
import tempfile
from pathlib import Path

import httpx
import pytest
from cloud.ingest.app import handle_ingest_event
from cloud.query.app import handle_query_event
from demo.app import EXCEPTION_MAP, create_app
from demo.fixtures import create_synthetic_profile_db
from demo.models import ProfileRequest, QuoteRequest, ReserveRequest
from tests.conftest import FakeClock, FakeCloudP256Signer, FakeMetadataStore, FakeObjectStore

from btm.aws_client import BTMAPIClient, HTTPResponse
from btm.capsule import parse_signed_capsule
from btm.cloud_backend.ingest import IngestService
from btm.cloud_backend.ports import HMACCursorSigner
from btm.cloud_backend.query import QueryService
from btm.cloud_backend.reports import ReplayReportService
from btm.contracts.builds import BuildRecord
from btm.contracts.common import AttestationAuthority, EvidenceLevel, FailureKind, ReplayOutcome
from btm.contracts.replay import SafeFailure
from btm.evidence import compile_unsigned_evidence_capsule
from btm.parameter_dictionary import DEMO_IMAGE_DIGEST
from btm.privacy import scan_for_canaries
from btm.reconstruction import BudgetLedger, run_bounded_search
from btm.recorder import BoundedRingRecorder, EnrolledProducer
from btm.regression_export import export_verification_artifact
from btm.replay import NDJSONWorkerClient
from btm.sdk.client import BTMSDKClient, EnrollmentConfig
from btm.spool import IncidentSpool
from btm.strategy_compiler import FieldContract, PublicOperationContract, compile_strategy
from btm.strict_json import canonical_json_bytes
from btm.verification import (
    RegisteredPredicate,
    is_different_failure,
    matches_normalized_symptom,
    to_cloud_replay_report,
    verify_five_runs,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
CANARIES = tuple(
    json.loads((REPO_ROOT / "tests" / "fixtures" / "canary_catalog.json").read_text("utf-8"))["canaries"]
)


@pytest.mark.acceptance
@pytest.mark.skipif(
    sys.platform != "linux" or not hasattr(socket, "SO_PASSCRED"),
    reason="Requires Linux AF_UNIX SO_PASSCRED",
)
def test_e2e_sdk_recorder_spool_cloud_replay_report_canary_clean(
    demo_policy, demo_srpd, demo_srpd_sha, tmp_path: Path
) -> None:
    from btm.ipc import UnixDatagramReceiver

    # 1. Source app triggers real E001-A failure with fictional canary email in request
    db_path = tmp_path / "src.sqlite3"
    create_synthetic_profile_db(db_path)
    spool = IncidentSpool(tmp_path / "spool")
    build = BuildRecord(
        registry_schema_version="1.0",
        app_id="demo_orders",
        build_id="demo_orders_v1",
        source_commit="0" * 40,
        lockfile_sha256="1" * 64,
        image_manifest_digest=DEMO_IMAGE_DIGEST,
        platform="linux/amd64",
        registry_locator="local:demo_orders",
        worker_protocol_version=1,
        approved_entrypoint_id="demo_worker_v1",
        public_contract_digest="2" * 64,
        dictionary_id="demo_srpd",
        dictionary_sha256=demo_srpd_sha,
        policy_version="1.0",
        profile_id="boundary_v1",
        profile_version="1.0",
        status="active",
    )

    with tempfile.TemporaryDirectory(prefix="btm-e2e-") as sock_dir:
        sock_path = Path(sock_dir) / "rec.sock"
        with UnixDatagramReceiver(sock_path) as receiver:
            recorder = BoundedRingRecorder(policy=demo_policy, srpd=demo_srpd)
            recorder.enroll_producer(
                EnrolledProducer(7, "a" * 32, os.getpid(), os.getuid(), os.getgid())
            )
            sdk = BTMSDKClient(
                EnrollmentConfig(
                    app_id="demo_orders",
                    image_digest=DEMO_IMAGE_DIGEST,
                    policy=demo_policy,
                    srpd=demo_srpd,
                    producer_id=7,
                    session_epoch="a" * 32,
                    socket_path=sock_path,
                    exception_map=EXCEPTION_MAP,
                    operation_models={12: QuoteRequest, 13: ReserveRequest, 14: ProfileRequest},
                )
            )
            try:
                app = create_app(db_path=db_path, sdk_client=sdk)

                async def _trigger() -> None:
                    transport = httpx.ASGITransport(app=app, raise_app_exceptions=True)
                    async with httpx.AsyncClient(transport=transport, base_url="http://src") as c:
                        await c.post(
                            "/v1/orders/quote",
                            json={
                                "quantity": 0,
                                "discount_cents": 0,
                                "coupon_code": CANARIES[1],
                                "customer_email": CANARIES[0],
                            },
                        )

                with pytest.raises(ZeroDivisionError):
                    asyncio.run(_trigger())
            finally:
                sdk.close()
            recorder.poll_receiver(receiver)
            snap = recorder.capture_snapshot()
            assert snap is not None

    # 2. Compile unsigned Doc 13 evidence capsule and commit to durable spool
    now = dt.datetime(2026, 12, 11, 0, 0, 0, tzinfo=dt.timezone.utc)
    inc_id = "00000000-0000-4000-8000-000000000777"
    cap_dict, _reasons = compile_unsigned_evidence_capsule(
        snapshot=snap,
        build=build,
        failure_kind=FailureKind.EXCEPTION,
        operation_id=12,
        exception_code="exc_arithmetic",
        phase="handler",
        frame_ids=(12, 18),
        incident_id=inc_id,
        capsule_id="00000000-0000-4000-8000-000000000778",
        created_at=now,
    )
    unsigned_bytes = canonical_json_bytes(cap_dict)
    entry = spool.admit(incident_id=inc_id, capsule_bytes=unsigned_bytes, now_epoch=int(now.timestamp()))
    assert scan_for_canaries(spool.read_bytes(entry), CANARIES) == []

    # 3. Upload through fake AWS cloud control plane (KMS-semantics P-256 signing)
    meta = FakeMetadataStore()
    objs = FakeObjectStore()
    signer = FakeCloudP256Signer("btm_dev")
    clock = FakeClock(now + dt.timedelta(seconds=30))
    meta.seed_item(
        {
            "PK": "APP#demo_orders",
            "SK": "META",
            "status": "active",
            "uploader_roles": ["uploader"],
            "reader_roles": ["reader"],
            "reporter_roles": ["reporter"],
        }
    )
    meta.seed_item({"PK": "APP#demo_orders", "SK": f"BUILD#{DEMO_IMAGE_DIGEST}", "status": "active"})
    meta.seed_item(
        {
            "PK": "APP#demo_orders",
            "SK": "POLICY#1.0",
            "status": "active",
            "dictionary_id": "demo_srpd",
            "dictionary_sha256": demo_srpd_sha,
        }
    )
    ingest = IngestService(
        metadata=meta,
        objects=objs,
        signer=signer,
        pinned_keys={signer.key_id: signer.public_key_spki_der()},
        policies={("demo_orders", "1.0"): demo_policy},
        dictionaries={("demo_orders", "demo_srpd"): demo_srpd},
        clock=clock,
    )
    query_svc = QueryService(
        metadata=meta,
        objects=objs,
        cursor_signer=HMACCursorSigner(b"e2e-cursor-secret-0123456789"),
        clock=clock,
    )
    reports = ReplayReportService(metadata=meta, clock=clock)

    class _FakeAPITransport:
        def request(self, method, path, *, headers=None, body=None, query=None):
            _ = query
            if method == "POST" and path == "/v1/incidents":
                r = handle_ingest_event(
                    {
                        "version": "2.0",
                        "routeKey": "POST /v1/incidents",
                        "headers": {"content-type": "application/json"},
                        "requestContext": {
                            "requestId": "rq_e2e_1",
                            "authorizer": {
                                "iam": {"userArn": "arn:aws:iam::000000000000:role/u"},
                                "btm_claims": {"allowed_apps": ["demo_orders"], "roles": ["uploader"]},
                            },
                        },
                        "body": (body or b"").decode("utf-8"),
                        "isBase64Encoded": False,
                    },
                    ingest_service=ingest,
                    report_service=reports,
                )
            elif method == "GET" and path.endswith("/capsule"):
                r = handle_query_event(
                    {
                        "version": "2.0",
                        "routeKey": "GET /v1/incidents/{id}/capsule",
                        "pathParameters": {"id": inc_id},
                        "requestContext": {
                            "requestId": "rq_e2e_2",
                            "authorizer": {
                                "iam": {"userArn": "arn:aws:iam::000000000000:role/r"},
                                "btm_claims": {"allowed_apps": ["demo_orders"], "roles": ["reader"]},
                            },
                        },
                    },
                    query_service=query_svc,
                )
            else:
                r = handle_ingest_event(
                    {
                        "version": "2.0",
                        "routeKey": "POST /v1/incidents/{id}/replays",
                        "pathParameters": {"id": inc_id},
                        "headers": {"content-type": "application/json"},
                        "requestContext": {
                            "requestId": "rq_e2e_3",
                            "authorizer": {
                                "iam": {"userArn": "arn:aws:iam::000000000000:role/p"},
                                "btm_claims": {"allowed_apps": ["demo_orders"], "roles": ["reporter"]},
                            },
                        },
                        "body": (body or b"").decode("utf-8"),
                        "isBase64Encoded": False,
                    },
                    ingest_service=ingest,
                    report_service=reports,
                )
            return HTTPResponse(r["statusCode"], r["headers"], r["body"].encode("utf-8"))

    client = BTMAPIClient(_FakeAPITransport())
    upload_res = client.submit_incident(spool.read_bytes(entry))
    assert upload_res["data"]["status"] == "AVAILABLE"

    # 4. Fetch signed envelope, verify against out-of-band pinned cloud public key
    env_bytes, env_sha = client.fetch_signed_capsule(inc_id)
    verified_env = parse_signed_capsule(
        env_bytes,
        pinned_keys={signer.key_id: signer.public_key_spki_der()},
        allowed_authorities=frozenset({AttestationAuthority.CLOUD_POLICY_VALIDATION}),
        now_epoch=int(clock.now().timestamp()),
    )
    assert scan_for_canaries(env_bytes, CANARIES) == []

    # 5. Strict Mode C reconstruction + 5/5 verification (incl. fresh worker) on original demo app
    contract = PublicOperationContract(
        operation_id=12,
        profile_id="boundary_v1",
        fields=(
            FieldContract("quantity", "int", 4, min_value=0, max_value=100),
            FieldContract("discount_cents", "int", 6, min_value=0, max_value=1000),
        ),
    )
    compiled = compile_strategy(
        mode="C",
        public_contract=contract,
        approved_features=verified_env.payload["features"]["input"],
    )
    target = SafeFailure(FailureKind.EXCEPTION, 12, "exc_arithmetic", "handler", (12, 18))
    pred = RegisteredPredicate(
        "pred_boundary_empty",
        "1.0",
        "demo_orders",
        "boundary_v1",
        "1.0",
        DEMO_IMAGE_DIGEST,
        EvidenceLevel.INDEPENDENT_ORACLE,
        lambda res, tgt: res.exception_class_id == "exc_arithmetic" and res.normalized_frame_ids == (12, 18),
    )
    ledger = BudgetLedger.start()
    env_extra = {"PYTHONPATH": f"{REPO_ROOT}:{REPO_ROOT / 'src'}"}
    with NDJSONWorkerClient(
        [sys.executable, "-m", "demo.worker"],
        isolation_label="local_e001_subprocess",
        env_extra=env_extra,
    ) as w1:
        w1.hello(expected_build_id="demo_orders_v1", expected_image_manifest_digest=DEMO_IMAGE_DIGEST, operation_id=12)
        search = run_bounded_search(
            compiled=compiled,
            ledger=ledger,
            execute_candidate=lambda c: w1.evaluate(
                operation_id=12, candidate=c, fixture_profile_id="state_good",
                dependency_profile_id="dep_ok", observation_profile_id="boundary_v1",
            ),
            matches_target=lambda r: matches_normalized_symptom(r, target) and pred.check_fn(r, target),
            is_other_failure=lambda r: is_different_failure(r, target),
        )
        assert search.found_candidate is not None
        with NDJSONWorkerClient(
            [sys.executable, "-m", "demo.worker"],
            isolation_label="local_e001_subprocess",
            env_extra=env_extra,
        ) as w2:
            w2.hello(expected_build_id="demo_orders_v1", expected_image_manifest_digest=DEMO_IMAGE_DIGEST, operation_id=12)
            ver = verify_five_runs(
                candidate=search.found_candidate,
                target=target,
                predicate=pred,
                ledger=ledger,
                image_digest=DEMO_IMAGE_DIGEST,
                run_on_persistent=lambda c: w1.evaluate(
                    operation_id=12, candidate=c, fixture_profile_id="state_good",
                    dependency_profile_id="dep_ok", observation_profile_id="boundary_v1",
                ),
                run_on_fresh_worker=lambda c: w2.evaluate(
                    operation_id=12, candidate=c, fixture_profile_id="state_good",
                    dependency_profile_id="dep_ok", observation_profile_id="boundary_v1",
                ),
            )
    assert ver.result == ReplayOutcome.SAME_FAILURE_VERIFIED

    # 6. Export oracle-gated test + scan exported files for canaries
    export_out = export_verification_artifact(
        output_dir=tmp_path / "export",
        artifact_id="00000000-0000-4000-8000-000000000779",
        record=ver,
        synthetic_fixture={"input": search.found_candidate},
        kind="auto",
        has_independent_oracle=True,
        forbidden_canaries=CANARIES,
    )
    assert export_out["kind"] == "regression"
    assert scan_for_canaries(Path(export_out["script"]).read_bytes(), CANARIES) == []

    # 7. Submit self-attested replay report and verify server provenance flags
    rep_payload = to_cloud_replay_report(
        ver,
        replay_id="00000000-0000-4000-8000-000000000780",
        envelope_sha256=env_sha,
    )
    rep_bytes = canonical_json_bytes(rep_payload)
    assert scan_for_canaries(rep_bytes, CANARIES) == []
    rep_resp = client.submit_replay_report(inc_id, rep_bytes)
    assert rep_resp["data"]["verification_source"] == "laptop_self_attested"
    assert rep_resp["data"]["independently_verified_by_aws"] is False
