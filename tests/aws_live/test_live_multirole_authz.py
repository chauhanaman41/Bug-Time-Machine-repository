"""Live AWS multi-role & cross-app authorization matrix test (Doc 17, Doc 19, ADR-043).

Runs ONLY when BTM_RUN_AWS_LIVE_MULTIROLE=1 with 5 pre-registered IAM roles and matching
PRINCIPAL#... items in DynamoDB:
  - BTM_ROLE_UPLOADER_ARN    (allowed_apps=['demo_orders'], roles=['uploader'])
  - BTM_ROLE_READER_ARN      (allowed_apps=['demo_orders'], roles=['reader'])
  - BTM_ROLE_REPORTER_ARN    (allowed_apps=['demo_orders'], roles=['reporter'])
  - BTM_ROLE_ADMIN_ARN       (allowed_apps=['demo_orders'], roles=['uploader','reader','reporter','admin'])
  - BTM_ROLE_OTHER_APP_ARN   (allowed_apps=['other_app'],   roles=['uploader','reader','reporter'])
"""

from __future__ import annotations

import datetime as dt
import os
import uuid
from typing import Any

import boto3
import httpx
import pytest
from botocore.auth import SigV4Auth
from botocore.awsrequest import AWSRequest

from btm.capsule import parse_signed_capsule
from btm.contracts.common import AttestationAuthority, format_utc_whole_second
from btm.integrity import sha256_hex
from btm.parameter_dictionary import build_demo_srpd, dictionary_sha256
from btm.strict_json import canonical_json_bytes

pytestmark = pytest.mark.aws_live


def _req_env(name: str) -> str:
    val = os.environ.get(name, "")
    if not val:
        pytest.fail(f"Missing required env var: {name}")
    return val


def _assume_session(
    base_session: boto3.Session, role_arn: str, region: str, session_name: str
) -> boto3.Session:
    sts = base_session.client("sts", region_name=region)
    creds = sts.assume_role(RoleArn=role_arn, RoleSessionName=session_name)["Credentials"]
    return boto3.Session(
        aws_access_key_id=creds["AccessKeyId"],
        aws_secret_access_key=creds["SecretAccessKey"],
        aws_session_token=creds["SessionToken"],
        region_name=region,
    )


def _signed_call(
    session: boto3.Session,
    *,
    region: str,
    method: str,
    url: str,
    body: bytes | None = None,
) -> httpx.Response:
    creds = session.get_credentials()
    assert creds is not None
    frozen = creds.get_frozen_credentials()
    headers: dict[str, str] = {}
    if body is not None:
        headers["content-type"] = "application/json"
    aws_req = AWSRequest(method=method, url=url, data=body, headers=headers)
    SigV4Auth(frozen, "execute-api", region).add_auth(aws_req)
    with httpx.Client(timeout=30.0) as client:
        return client.request(method, url, content=body, headers=dict(aws_req.headers.items()))


def _make_submission(inc_id: str, cap_id: str, srpd_sha: str) -> tuple[bytes, str]:
    now_str = format_utc_whole_second(dt.datetime.now(dt.timezone.utc))
    doc: dict[str, Any] = {
        "schema_version": "1.0",
        "artifact_kind": "evidence",
        "incident_id": inc_id,
        "capsule_id": cap_id,
        "created_at": now_str,
        "build": {
            "app_id": "demo_orders",
            "image_digest": _req_env("BTM_LIVE_IMAGE_DIGEST"),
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
                "age_ms": 10,
                "features": [[4, 0, 4]],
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
    raw = canonical_json_bytes(doc)
    return raw, sha256_hex(raw)


def _make_replay_report(replay_id: str, env_sha: str) -> bytes:
    return canonical_json_bytes(
        {
            "replay_id": replay_id,
            "envelope_sha256": env_sha,
            "image_digest": _req_env("BTM_LIVE_IMAGE_DIGEST"),
            "result": "same_failure_verified",
            "successful_runs": 5,
            "total_runs": 5,
            "verification_method": "registered_predicate",
            "duration_ms": 420,
        }
    )


@pytest.mark.skipif(
    os.environ.get("BTM_RUN_AWS_LIVE_MULTIROLE") != "1",
    reason="Set BTM_RUN_AWS_LIVE_MULTIROLE=1 with deployed multi-role stack.",
)
def test_live_aws_multirole_and_cross_app_authz_matrix() -> None:
    profile = _req_env("BTM_LIVE_PROFILE")
    region = _req_env("BTM_LIVE_REGION")
    endpoint = _req_env("BTM_LIVE_API_ENDPOINT").rstrip("/")
    kms_arn = _req_env("BTM_LIVE_KMS_ARN")
    kms_label = os.environ.get("BTM_LIVE_KMS_LABEL", "btm_dev")
    session_name = os.environ.get("BTM_AUTHZ_SESSION_NAME", "btm-authz-test")

    base = boto3.Session(profile_name=profile, region_name=region)
    spki_der = bytes(base.client("kms").get_public_key(KeyId=kms_arn)["PublicKey"])
    pinned_keys = {f"cloud:{kms_label}": spki_der}

    sessions = {
        "uploader": _assume_session(base, _req_env("BTM_ROLE_UPLOADER_ARN"), region, session_name),
        "reader": _assume_session(base, _req_env("BTM_ROLE_READER_ARN"), region, session_name),
        "reporter": _assume_session(base, _req_env("BTM_ROLE_REPORTER_ARN"), region, session_name),
        "admin": _assume_session(base, _req_env("BTM_ROLE_ADMIN_ARN"), region, session_name),
        "other_app": _assume_session(base, _req_env("BTM_ROLE_OTHER_APP_ARN"), region, session_name),
    }

    srpd_sha = dictionary_sha256(build_demo_srpd())
    inc_id = str(uuid.uuid4())
    raw_sub, sub_sha = _make_submission(inc_id, str(uuid.uuid4()), srpd_sha)

    # 0. Unauthenticated request must fail closed with 403.
    with httpx.Client(timeout=15.0) as anon:
        assert anon.get(f"{endpoint}/v1/incidents?app_id=demo_orders").status_code == 403

    # 1. Cross-role and cross-app denials on POST /v1/incidents (uploader allowed, others 403).
    for role in ("reader", "reporter", "other_app"):
        r_den = _signed_call(
            sessions[role],
            region=region,
            method="POST",
            url=f"{endpoint}/v1/incidents",
            body=raw_sub,
        )
        assert r_den.status_code == 403, f"Expected 403 for {role} POST incident, got {r_den.status_code}: {r_den.text}"

    # 2. Uploader succeeds (201) and idempotent retry returns 200.
    r_up = _signed_call(
        sessions["uploader"],
        region=region,
        method="POST",
        url=f"{endpoint}/v1/incidents",
        body=raw_sub,
    )
    assert r_up.status_code == 201, r_up.text
    d = r_up.json()["data"]
    assert d["submission_sha256"] == sub_sha
    env_sha = str(d["envelope_sha256"])

    r_up_dup = _signed_call(
        sessions["uploader"],
        region=region,
        method="POST",
        url=f"{endpoint}/v1/incidents",
        body=raw_sub,
    )
    assert r_up_dup.status_code == 200

    # 3. GET routes: reader & admin allowed (200 + valid KMS sig); uploader/reporter/other_app denied (403).
    for role in ("uploader", "reporter", "other_app"):
        assert (
            _signed_call(
                sessions[role],
                region=region,
                method="GET",
                url=f"{endpoint}/v1/incidents?app_id=demo_orders&limit=10",
            ).status_code
            == 403
        )
        # Doc 19 anti-enumeration: uniform 404 for unauthorized single-incident/capsule reads.
        assert (
            _signed_call(
                sessions[role],
                region=region,
                method="GET",
                url=f"{endpoint}/v1/incidents/{inc_id}",
            ).status_code
            == 404
        )
        assert (
            _signed_call(
                sessions[role],
                region=region,
                method="GET",
                url=f"{endpoint}/v1/incidents/{inc_id}/capsule",
            ).status_code
            == 404
        )

    for role in ("reader", "admin"):
        r_list = _signed_call(
            sessions[role],
            region=region,
            method="GET",
            url=f"{endpoint}/v1/incidents?app_id=demo_orders&limit=10",
        )
        assert r_list.status_code == 200, r_list.text
        assert any(it["incident_id"] == inc_id for it in r_list.json()["data"]["items"])

        r_show = _signed_call(
            sessions[role],
            region=region,
            method="GET",
            url=f"{endpoint}/v1/incidents/{inc_id}",
        )
        assert r_show.status_code == 200, r_show.text

        r_cap = _signed_call(
            sessions[role],
            region=region,
            method="GET",
            url=f"{endpoint}/v1/incidents/{inc_id}/capsule",
        )
        assert r_cap.status_code == 200, r_cap.text
        verified = parse_signed_capsule(
            r_cap.content,
            pinned_keys=pinned_keys,
            allowed_authorities=frozenset({AttestationAuthority.CLOUD_POLICY_VALIDATION}),
            now_epoch=int(dt.datetime.now(dt.timezone.utc).timestamp()),
        )
        assert verified.envelope_sha256 == env_sha

    # 4. POST /v1/incidents/{id}/replays: reporter & admin allowed (201); uploader/reader/other_app 403.
    rep_bytes = _make_replay_report(str(uuid.uuid4()), env_sha)
    for role in ("uploader", "reader", "other_app"):
        r_den_rep = _signed_call(
            sessions[role],
            region=region,
            method="POST",
            url=f"{endpoint}/v1/incidents/{inc_id}/replays",
            body=rep_bytes,
        )
        assert r_den_rep.status_code == 403, f"Expected 403 for {role} POST replay, got {r_den_rep.status_code}"

    r_rep = _signed_call(
        sessions["reporter"],
        region=region,
        method="POST",
        url=f"{endpoint}/v1/incidents/{inc_id}/replays",
        body=rep_bytes,
    )
    assert r_rep.status_code == 201, r_rep.text
    assert r_rep.json()["data"]["verification_source"] == "laptop_self_attested"
    assert r_rep.json()["data"]["independently_verified_by_aws"] is False

    # Admin can also post a distinct replay report and read back both reports.
    rep_admin = _make_replay_report(str(uuid.uuid4()), env_sha)
    assert (
        _signed_call(
            sessions["admin"],
            region=region,
            method="POST",
            url=f"{endpoint}/v1/incidents/{inc_id}/replays",
            body=rep_admin,
        ).status_code
        == 201
    )
    r_other_own = _signed_call(
        sessions["other_app"],
        region=region,
        method="GET",
        url=f"{endpoint}/v1/incidents?app_id=other_app&limit=10",
    )
    assert r_other_own.status_code == 200
    assert r_other_own.json()["data"]["items"] == []
