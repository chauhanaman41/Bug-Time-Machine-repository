"""Live AWS M3 acceptance suite (runs ONLY with BTM_RUN_AWS_LIVE=1 and authorized stack).

Exercises all 5 SigV4 HTTP API routes, KMS P-256 prehashed verification against an
out-of-band pinned public key, S3 winning-object verification, DynamoDB idempotency
and transactions, cursor tampering, ECR pull-by-digest, and Docker H3 5/5 replay.
"""

from __future__ import annotations

import copy
import datetime as dt
import json
import os
import subprocess
import uuid
from typing import Any

import boto3
import httpx
import pytest
from botocore.auth import SigV4Auth
from botocore.awsrequest import AWSRequest

from btm.capsule import parse_signed_capsule
from btm.contracts.common import (
    AttestationAuthority,
    EvidenceLevel,
    FailureKind,
    ReplayOutcome,
    canonical_s3_incident_key,
    format_utc_whole_second,
)
from btm.contracts.replay import SafeFailure
from btm.integrity import sha256_hex
from btm.parameter_dictionary import build_demo_srpd, dictionary_sha256
from btm.reconstruction import BudgetLedger, run_bounded_search
from btm.replay import NDJSONWorkerClient, build_docker_sandbox_args
from btm.strategy_compiler import FieldContract, PublicOperationContract, compile_strategy
from btm.strict_json import canonical_json_bytes
from btm.verification import (
    RegisteredPredicate,
    is_different_failure,
    matches_normalized_symptom,
    to_cloud_replay_report,
    verify_five_runs,
)

pytestmark = pytest.mark.aws_live


def _require_env(name: str) -> str:
    val = os.environ.get(name, "")
    if not val:
        pytest.fail(f"Missing required live test env var: {name}")
    return val


def _signed_request(
    session: boto3.Session,
    *,
    region: str,
    method: str,
    url: str,
    body: bytes | None = None,
    headers: dict[str, str] | None = None,
) -> httpx.Response:
    creds = session.get_credentials()
    assert creds is not None
    frozen = creds.get_frozen_credentials()
    req_headers = dict(headers or {})
    if body is not None:
        req_headers.setdefault("content-type", "application/json")
    aws_req = AWSRequest(method=method, url=url, data=body, headers=req_headers)
    SigV4Auth(frozen, "execute-api", region).add_auth(aws_req)
    with httpx.Client(timeout=30.0) as client:
        return client.request(
            method,
            url,
            content=body,
            headers=dict(aws_req.headers.items()),
        )


@pytest.mark.skipif(
    os.environ.get("BTM_RUN_AWS_LIVE") != "1",
    reason="Live AWS tests require BTM_RUN_AWS_LIVE=1 and an authorized stack.",
)
def test_live_aws_full_m3_lifecycle() -> None:
    profile = _require_env("BTM_LIVE_PROFILE")
    region = _require_env("BTM_LIVE_REGION")
    endpoint = _require_env("BTM_LIVE_API_ENDPOINT").rstrip("/")
    table_name = _require_env("BTM_LIVE_TABLE")
    bucket_name = _require_env("BTM_LIVE_BUCKET")
    kms_arn = _require_env("BTM_LIVE_KMS_ARN")
    kms_label = os.environ.get("BTM_LIVE_KMS_LABEL", "btm_dev")
    ecr_image_ref = _require_env("BTM_LIVE_IMAGE_REF")
    image_digest = _require_env("BTM_LIVE_IMAGE_DIGEST")

    session = boto3.Session(profile_name=profile, region_name=region)
    kms = session.client("kms")
    s3 = session.client("s3")
    ddb = session.resource("dynamodb").Table(table_name)

    # Pin KMS P-256 public key completely out of band (never from capsule).
    spki_der = bytes(kms.get_public_key(KeyId=kms_arn)["PublicKey"])
    pinned_keys = {f"cloud:{kms_label}": spki_der}

    srpd = build_demo_srpd()
    srpd_sha = dictionary_sha256(srpd)
    now_str = format_utc_whole_second(dt.datetime.now(dt.timezone.utc))
    inc_id = str(uuid.uuid4())
    cap_id = str(uuid.uuid4())

    submission: dict[str, Any] = {
        "schema_version": "1.0",
        "artifact_kind": "evidence",
        "incident_id": inc_id,
        "capsule_id": cap_id,
        "created_at": now_str,
        "build": {
            "app_id": "demo_orders",
            "image_digest": image_digest,
            "platform": "linux/amd64",
            "policy_version": "1.0",
            "dictionary_id": "demo_srpd",
            "dictionary_sha256": srpd_sha,
            "profile_id": "boundary_v1",
            "profile_version": "1.0",
        },
        "failure": {
            "kind": "exception",
            "operation_id": 12,
            "exception_code": "exc_arithmetic",
            "phase": "handler",
            "frame_ids": [12, 18],
        },
        "observations": [
            {
                "event_type": 1,
                "producer_id": 7,
                "source_epoch": "00112233445566778899aabbccddeeff",
                "sequence": "1",
                "correlation_id": "11223344556677889900aabbccddeeff",
                "operation_id": 12,
                "age_ms": 25,
                "features": [[4, 0, 4]],  # quantity=int_zero
            },
            {
                "event_type": 3,
                "producer_id": 7,
                "source_epoch": "00112233445566778899aabbccddeeff",
                "sequence": "2",
                "correlation_id": "11223344556677889900aabbccddeeff",
                "operation_id": 12,
                "age_ms": 0,
                "features": [[5, 0, 1]],
            },
        ],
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
            "profile_id": "boundary_v1",
            "requires_state_fixture": False,
            "requires_dependency_mocks": False,
            "isolation_class": "restricted_container",
        },
    }
    raw_sub = canonical_json_bytes(submission)
    sub_sha = sha256_hex(raw_sub)

    # 1. Unauthenticated request MUST be rejected by AWS_IAM authorizer (403).
    with httpx.Client(timeout=15.0) as anon:
        r_unauth = anon.get(f"{endpoint}/v1/incidents?app_id=demo_orders")
        assert r_unauth.status_code == 403

    # 2. POST /v1/incidents -> 201 Created
    r_create = _signed_request(
        session, region=region, method="POST", url=f"{endpoint}/v1/incidents", body=raw_sub
    )
    assert r_create.status_code == 201, r_create.text
    d1 = r_create.json()["data"]
    assert d1["status"] == "AVAILABLE"
    assert d1["submission_sha256"] == sub_sha
    assert d1["verification_source"] == "cloud_policy_validation"
    assert d1["replay_verified"] is False
    env_sha = d1["envelope_sha256"]
    pay_sha = d1["payload_sha256"]
    assert len({sub_sha, pay_sha, env_sha}) == 3

    # Confirm exact S3 object key and DynamoDB AVAILABLE state.
    s3_key = canonical_s3_incident_key("demo_orders", inc_id, sub_sha)
    s3_obj = s3.get_object(Bucket=bucket_name, Key=s3_key)["Body"].read()
    assert sha256_hex(s3_obj) == env_sha
    meta = ddb.get_item(Key={"PK": f"INCIDENT#{inc_id}", "SK": "META"}, ConsistentRead=True)["Item"]
    assert meta["status"] == "AVAILABLE"

    # 3. Idempotent retry -> 200 OK; modified bytes -> 409 Conflict
    r_retry = _signed_request(
        session, region=region, method="POST", url=f"{endpoint}/v1/incidents", body=raw_sub
    )
    assert r_retry.status_code == 200
    assert r_retry.json()["data"]["envelope_sha256"] == env_sha

    modified = copy.deepcopy(submission)
    modified["capsule_id"] = str(uuid.uuid4())
    r_conf = _signed_request(
        session,
        region=region,
        method="POST",
        url=f"{endpoint}/v1/incidents",
        body=canonical_json_bytes(modified),
    )
    assert r_conf.status_code == 409

    # 4. GET /v1/incidents + tamper cursor 400 + GET /{id} + unknown UUID 404
    r_list = _signed_request(
        session, region=region, method="GET", url=f"{endpoint}/v1/incidents?app_id=demo_orders&limit=10"
    )
    assert r_list.status_code == 200
    assert any(item["incident_id"] == inc_id for item in r_list.json()["data"]["items"])

    r_bad_cur = _signed_request(
        session,
        region=region,
        method="GET",
        url=f"{endpoint}/v1/incidents?app_id=demo_orders&limit=10&cursor=tampered.token",
    )
    assert r_bad_cur.status_code == 400

    r_show = _signed_request(
        session, region=region, method="GET", url=f"{endpoint}/v1/incidents/{inc_id}"
    )
    assert r_show.status_code == 200
    r_404 = _signed_request(
        session, region=region, method="GET", url=f"{endpoint}/v1/incidents/{uuid.uuid4()}"
    )
    assert r_404.status_code == 404

    # 5. GET /v1/incidents/{id}/capsule + cryptographic verify against pinned KMS public key
    r_cap = _signed_request(
        session, region=region, method="GET", url=f"{endpoint}/v1/incidents/{inc_id}/capsule"
    )
    assert r_cap.status_code == 200
    assert r_cap.headers.get("x-btm-envelope-sha256") == env_sha
    verified = parse_signed_capsule(
        r_cap.content,
        pinned_keys=pinned_keys,
        allowed_authorities=frozenset({AttestationAuthority.CLOUD_POLICY_VALIDATION}),
        now_epoch=int(dt.datetime.now(dt.timezone.utc).timestamp()),
    )
    assert verified.payload_sha256 == pay_sha
    assert verified.envelope_sha256 == env_sha

    # 6. Replay from the ECR-pulled pinned digest in a real restricted Docker H3 container!
    subprocess.run(
        ["docker", "pull", "--platform", "linux/amd64", ecr_image_ref],
        check=True,
        capture_output=True,
        timeout=180,
    )
    contract = PublicOperationContract(
        12,
        "boundary_v1",
        (
            FieldContract("quantity", "int", 4, min_value=0, max_value=100),
            FieldContract("discount_cents", "int", 6, min_value=0, max_value=1000),
        ),
    )
    compiled = compile_strategy(
        mode="C",
        public_contract=contract,
        approved_features=verified.payload["features"]["input"],
    )
    target = SafeFailure(FailureKind.EXCEPTION, 12, "exc_arithmetic", "handler", (12, 18))
    pred = RegisteredPredicate(
        "pred_boundary_empty",
        "1.0",
        "demo_orders",
        "boundary_v1",
        "1.0",
        image_digest,
        EvidenceLevel.INDEPENDENT_ORACLE,
        lambda r, _: r.exception_class_id == "exc_arithmetic" and r.normalized_frame_ids == (12, 18),
    )
    ledger = BudgetLedger.start()
    cmd = build_docker_sandbox_args(image_ref=ecr_image_ref)
    with NDJSONWorkerClient(cmd, isolation_label="docker_h3_ecr") as w1:
        w1.hello(
            expected_build_id="demo_orders_v1",
            expected_image_manifest_digest="sha256:" + ("1" * 64),
            operation_id=12,
            startup_timeout=20.0,
        )
        search = run_bounded_search(
            compiled=compiled,
            ledger=ledger,
            execute_candidate=lambda c: w1.evaluate(
                operation_id=12,
                candidate=c,
                fixture_profile_id="state_good",
                dependency_profile_id="dep_ok",
                observation_profile_id="boundary_v1",
            ),
            matches_target=lambda r: matches_normalized_symptom(r, target) and pred.check_fn(r, target),
            is_other_failure=lambda r: is_different_failure(r, target),
        )
        assert search.found_candidate is not None
        with NDJSONWorkerClient(cmd, isolation_label="docker_h3_ecr") as w2:
            w2.hello(
                expected_build_id="demo_orders_v1",
                expected_image_manifest_digest="sha256:" + ("1" * 64),
                operation_id=12,
                startup_timeout=20.0,
            )
            ver = verify_five_runs(
                candidate=search.found_candidate,
                target=target,
                predicate=pred,
                ledger=ledger,
                image_digest=image_digest,
                run_on_persistent=lambda c: w1.evaluate(
                    operation_id=12,
                    candidate=c,
                    fixture_profile_id="state_good",
                    dependency_profile_id="dep_ok",
                    observation_profile_id="boundary_v1",
                ),
                run_on_fresh_worker=lambda c: w2.evaluate(
                    operation_id=12,
                    candidate=c,
                    fixture_profile_id="state_good",
                    dependency_profile_id="dep_ok",
                    observation_profile_id="boundary_v1",
                ),
            )
    assert ver.result == ReplayOutcome.SAME_FAILURE_VERIFIED
    assert ver.matching_runs == 5 and ver.total_runs == 5

    # 7. POST /v1/incidents/{id}/replays -> 201 self-attested; spoof 422; dup 200; conflict 409
    replay_id = str(uuid.uuid4())
    rep_dict = to_cloud_replay_report(ver, replay_id=replay_id, envelope_sha256=env_sha)
    rep_bytes = canonical_json_bytes(rep_dict)
    r_rep = _signed_request(
        session,
        region=region,
        method="POST",
        url=f"{endpoint}/v1/incidents/{inc_id}/replays",
        body=rep_bytes,
    )
    assert r_rep.status_code == 201, r_rep.text
    rep_data = r_rep.json()["data"]
    assert rep_data["verification_source"] == "laptop_self_attested"
    assert rep_data["independently_verified_by_aws"] is False

    r_rep_dup = _signed_request(
        session,
        region=region,
        method="POST",
        url=f"{endpoint}/v1/incidents/{inc_id}/replays",
        body=rep_bytes,
    )
    assert r_rep_dup.status_code == 200

    changed_rep = dict(rep_dict, duration_ms=min(120_000, rep_dict["duration_ms"] + 1))
    r_rep_conf = _signed_request(
        session,
        region=region,
        method="POST",
        url=f"{endpoint}/v1/incidents/{inc_id}/replays",
        body=canonical_json_bytes(changed_rep),
    )
    assert r_rep_conf.status_code == 409

    spoof_rep = dict(rep_dict, replay_id=str(uuid.uuid4()), independently_verified_by_aws=True)
    r_spoof = _signed_request(
        session,
        region=region,
        method="POST",
        url=f"{endpoint}/v1/incidents/{inc_id}/replays",
        body=canonical_json_bytes(spoof_rep),
    )
    assert r_spoof.status_code == 422

    # Confirm replay appears in GET /v1/incidents/{id} with stripped internal fields
    r_show2 = _signed_request(
        session, region=region, method="GET", url=f"{endpoint}/v1/incidents/{inc_id}"
    )
    assert r_show2.status_code == 200
    replays_list = r_show2.json()["data"]["replays"]
    assert len(replays_list) == 1
    assert "PK" not in replays_list[0] and "report_request_sha256" not in replays_list[0]
    assert json.loads(r_show2.text)["data"]["replays"][0]["replay_id"] == replay_id
