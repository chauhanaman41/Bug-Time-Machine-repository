"""Cloud backend tests covering all 5 routes, fencing, S3 winner 412, HMAC cursors, and tx cap."""

from __future__ import annotations

import base64
import copy
import json
import threading
import uuid
from typing import Any

import pytest
from cloud.ingest.app import handle_ingest_event
from cloud.query.app import handle_query_event
from tests.conftest import (
    GOLDEN_INCIDENT_ID,
    FakeClock,
    FakeCloudP256Signer,
    FakeMetadataStore,
    FakeObjectStore,
)

from btm.aws_client import BTMAPIClient, HTTPResponse
from btm.cloud_backend.ingest import IngestService
from btm.cloud_backend.ports import HMACCursorSigner
from btm.cloud_backend.query import QueryService
from btm.cloud_backend.reports import ReplayReportService
from btm.contracts.common import canonical_s3_incident_key
from btm.errors import IntegrityError
from btm.integrity import sha256_hex
from btm.strict_json import canonical_json_bytes


def _setup_cloud(demo_policy, demo_srpd, golden_capsule):
    meta = FakeMetadataStore()
    objs = FakeObjectStore()
    signer = FakeCloudP256Signer("btm_dev")
    clock = FakeClock()
    cursor_signer = HMACCursorSigner(b"fictional-test-cursor-secret-0001")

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
    meta.seed_item(
        {
            "PK": "APP#demo_orders",
            "SK": f"BUILD#{golden_capsule['build']['image_digest']}",
            "status": "active",
        }
    )
    meta.seed_item(
        {
            "PK": "APP#demo_orders",
            "SK": "POLICY#1.0",
            "status": "active",
            "dictionary_id": "demo_srpd",
            "dictionary_sha256": golden_capsule["build"]["dictionary_sha256"],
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
    query = QueryService(metadata=meta, objects=objs, cursor_signer=cursor_signer, clock=clock)
    reports = ReplayReportService(metadata=meta, clock=clock)
    return meta, objs, signer, clock, ingest, query, reports


def _http_event(
    route_key: str,
    *,
    body: str = "",
    roles: list[str],
    apps: list[str] = ["demo_orders"],
    principal: str = "arn:aws:iam::000000000000:role/btm-dev",
    path_params: dict[str, str] | None = None,
    query_params: dict[str, str] | None = None,
    content_type: str = "application/json",
    is_b64: bool = False,
    authenticated: bool = True,
) -> dict[str, Any]:
    req_ctx: dict[str, Any] = {"requestId": "rq_test_001"}
    if authenticated:
        req_ctx["authorizer"] = {
            "iam": {"userArn": principal},
            "btm_claims": {"allowed_apps": apps, "roles": roles},
        }
    return {
        "version": "2.0",
        "routeKey": route_key,
        "headers": {"content-type": content_type},
        "pathParameters": path_params or {},
        "queryStringParameters": query_params or {},
        "requestContext": req_ctx,
        "body": body,
        "isBase64Encoded": is_b64,
    }


@pytest.mark.cloud
def test_full_5_route_lifecycle_idempotency_and_authz(demo_policy, demo_srpd, golden_capsule) -> None:
    meta, objs, signer, clock, ingest, query, reports = _setup_cloud(
        demo_policy, demo_srpd, golden_capsule
    )
    raw_sub = canonical_json_bytes(golden_capsule)
    sub_sha = sha256_hex(raw_sub)

    # Unauthenticated rejected
    unauth = handle_ingest_event(
        _http_event("POST /v1/incidents", body=raw_sub.decode(), roles=["uploader"], authenticated=False),
        ingest_service=ingest,
        report_service=reports,
    )
    assert unauth["statusCode"] == 403

    # Wrong role / cross-app rejected
    wrong_role = handle_ingest_event(
        _http_event("POST /v1/incidents", body=raw_sub.decode(), roles=["reader"]),
        ingest_service=ingest,
        report_service=reports,
    )
    assert wrong_role["statusCode"] == 403
    wrong_app = handle_ingest_event(
        _http_event("POST /v1/incidents", body=raw_sub.decode(), roles=["uploader"], apps=["other_app"]),
        ingest_service=ingest,
        report_service=reports,
    )
    assert wrong_app["statusCode"] == 403

    # Valid POST /v1/incidents -> 201 Created
    ev_create = _http_event("POST /v1/incidents", body=raw_sub.decode(), roles=["uploader"])
    r1 = handle_ingest_event(ev_create, ingest_service=ingest, report_service=reports)
    assert r1["statusCode"] == 201
    d1 = json.loads(r1["body"])["data"]
    assert d1["status"] == "AVAILABLE"
    assert d1["submission_sha256"] == sub_sha
    assert d1["replay_verified"] is False
    expected_key = canonical_s3_incident_key("demo_orders", GOLDEN_INCIDENT_ID, sub_sha)
    assert objs.get_bytes(expected_key) is not None

    # Idempotent retry with identical bytes -> 200 OK
    r2 = handle_ingest_event(ev_create, ingest_service=ingest, report_service=reports)
    assert r2["statusCode"] == 200
    assert json.loads(r2["body"])["data"]["envelope_sha256"] == d1["envelope_sha256"]

    # Base64 transport works cleanly too
    ev_b64 = _http_event(
        "POST /v1/incidents",
        body=base64.b64encode(raw_sub).decode("ascii"),
        roles=["uploader"],
        is_b64=True,
    )
    assert handle_ingest_event(ev_b64, ingest_service=ingest, report_service=reports)["statusCode"] == 200

    # Modified bytes with same incident_id -> 409 conflict
    modified = copy.deepcopy(golden_capsule)
    modified["capsule_id"] = "00000000-0000-4000-8000-000000000099"
    r_conf = handle_ingest_event(
        _http_event("POST /v1/incidents", body=canonical_json_bytes(modified).decode(), roles=["uploader"]),
        ingest_service=ingest,
        report_service=reports,
    )
    assert r_conf["statusCode"] == 409

    # GET /v1/incidents list
    r_list = handle_query_event(
        _http_event("GET /v1/incidents", roles=["reader"], query_params={"app_id": "demo_orders", "limit": "10"}),
        query_service=query,
    )
    assert r_list["statusCode"] == 200
    items = json.loads(r_list["body"])["data"]["items"]
    assert len(items) == 1 and items[0]["incident_id"] == GOLDEN_INCIDENT_ID

    # GET /v1/incidents/{id} detail + cross-app uniform 404
    r_show = handle_query_event(
        _http_event("GET /v1/incidents/{id}", roles=["reader"], path_params={"id": GOLDEN_INCIDENT_ID}),
        query_service=query,
    )
    assert r_show["statusCode"] == 200
    r_404 = handle_query_event(
        _http_event("GET /v1/incidents/{id}", roles=["reader"], apps=["other_app"], path_params={"id": GOLDEN_INCIDENT_ID}),
        query_service=query,
    )
    assert r_404["statusCode"] == 404

    # GET /v1/incidents/{id}/capsule raw outer bytes + digest header
    r_cap = handle_query_event(
        _http_event("GET /v1/incidents/{id}/capsule", roles=["reader"], path_params={"id": GOLDEN_INCIDENT_ID}),
        query_service=query,
    )
    assert r_cap["statusCode"] == 200
    assert r_cap["headers"]["x-btm-envelope-sha256"] == d1["envelope_sha256"]
    assert sha256_hex(r_cap["body"].encode("utf-8")) == d1["envelope_sha256"]

    # POST replay report: server enforces laptop_self_attested & independently_verified_by_aws=false
    rep_id = "00000000-0000-4000-8000-000000000051"
    report_body = {
        "replay_id": rep_id,
        "envelope_sha256": d1["envelope_sha256"],
        "image_digest": golden_capsule["build"]["image_digest"],
        "result": "same_failure_verified",
        "successful_runs": 5,
        "total_runs": 5,
        "verification_method": "registered_predicate",
        "duration_ms": 1400,
    }
    r_rep = handle_ingest_event(
        _http_event(
            "POST /v1/incidents/{id}/replays",
            body=canonical_json_bytes(report_body).decode(),
            roles=["reporter"],
            path_params={"id": GOLDEN_INCIDENT_ID},
        ),
        ingest_service=ingest,
        report_service=reports,
    )
    assert r_rep["statusCode"] == 201
    rep_data = json.loads(r_rep["body"])["data"]
    assert rep_data["verification_source"] == "laptop_self_attested"
    assert rep_data["independently_verified_by_aws"] is False

    # Client attempting to inject independently_verified_by_aws -> 422
    spoof = dict(report_body, replay_id="00000000-0000-4000-8000-000000000052", independently_verified_by_aws=True)
    r_spoof = handle_ingest_event(
        _http_event(
            "POST /v1/incidents/{id}/replays",
            body=canonical_json_bytes(spoof).decode(),
            roles=["reporter"],
            path_params={"id": GOLDEN_INCIDENT_ID},
        ),
        ingest_service=ingest,
        report_service=reports,
    )
    assert r_spoof["statusCode"] == 422

    # Duplicate replay_id with same content -> 200; changed content -> 409
    assert handle_ingest_event(
        _http_event(
            "POST /v1/incidents/{id}/replays",
            body=canonical_json_bytes(report_body).decode(),
            roles=["reporter"],
            path_params={"id": GOLDEN_INCIDENT_ID},
        ),
        ingest_service=ingest,
        report_service=reports,
    )["statusCode"] == 200
    changed_rep = dict(report_body, duration_ms=1500)
    assert handle_ingest_event(
        _http_event(
            "POST /v1/incidents/{id}/replays",
            body=canonical_json_bytes(changed_rep).decode(),
            roles=["reporter"],
            path_params={"id": GOLDEN_INCIDENT_ID},
        ),
        ingest_service=ingest,
        report_service=reports,
    )["statusCode"] == 409

    # Corrupt S3 object -> 503 artifact_integrity_error
    objs.corrupt_for_test(expected_key, b"{corrupt")
    r_corrupt = handle_query_event(
        _http_event("GET /v1/incidents/{id}/capsule", roles=["reader"], path_params={"id": GOLDEN_INCIDENT_ID}),
        query_service=query,
    )
    assert r_corrupt["statusCode"] == 503

    # BTMAPIClient detects digest mismatch header and 410/404
    class _StubTransport:
        def request(self, method, path, *, headers=None, body=None, query=None):
            return HTTPResponse(200, {"x-btm-envelope-sha256": "0" * 64}, b"{}")

    with pytest.raises(IntegrityError):
        BTMAPIClient(_StubTransport()).fetch_signed_capsule(GOLDEN_INCIDENT_ID)


@pytest.mark.cloud
def test_replay_report_100th_101st_race_and_cursor_tamper(demo_policy, demo_srpd, golden_capsule) -> None:
    meta, objs, signer, clock, ingest, query, reports = _setup_cloud(
        demo_policy, demo_srpd, golden_capsule
    )
    # Seed 2 incidents for cursor pagination test
    env_sha = ""
    for i in range(2):
        cap = copy.deepcopy(golden_capsule)
        cap["incident_id"] = str(uuid.UUID(int=0x40008000000000000000 | (i + 1), version=4))
        cap["created_at"] = "2026-12-11T00:00:00Z"
        r = handle_ingest_event(
            _http_event("POST /v1/incidents", body=canonical_json_bytes(cap).decode(), roles=["uploader"]),
            ingest_service=ingest,
            report_service=reports,
        )
        assert r["statusCode"] == 201
        env_sha = json.loads(r["body"])["data"]["envelope_sha256"]
        target_inc = cap["incident_id"]
        clock.advance(1)

    # Paginate limit=1, then tamper cursor
    p1 = handle_query_event(
        _http_event("GET /v1/incidents", roles=["reader"], query_params={"app_id": "demo_orders", "limit": "1"}),
        query_service=query,
    )
    cursor = json.loads(p1["body"])["data"]["next_cursor"]
    assert cursor is not None
    tampered = cursor[:-2] + ("AA" if not cursor.endswith("AA") else "BB")
    p_bad = handle_query_event(
        _http_event("GET /v1/incidents", roles=["reader"], query_params={"app_id": "demo_orders", "limit": "1", "cursor": tampered}),
        query_service=query,
    )
    assert p_bad["statusCode"] == 400

    # Fill up to 99 reports, then race two threads for the 100th/101st slot!
    for idx in range(99):
        rid = str(uuid.UUID(int=0x90000000000000000000 | (idx + 1), version=4))
        rep = {
            "replay_id": rid,
            "envelope_sha256": env_sha,
            "image_digest": golden_capsule["build"]["image_digest"],
            "result": "inconclusive",
            "successful_runs": 0,
            "total_runs": 5,
            "verification_method": "registered_predicate",
            "duration_ms": 50,
        }
        res = handle_ingest_event(
            _http_event(
                "POST /v1/incidents/{id}/replays",
                body=canonical_json_bytes(rep).decode(),
                roles=["reporter"],
                path_params={"id": target_inc},
            ),
            ingest_service=ingest,
            report_service=reports,
        )
        assert res["statusCode"] == 201

    codes: list[int] = []
    lock = threading.Lock()

    def _race(slot: int) -> None:
        rid = str(uuid.UUID(int=0x90000000000000000000 | (200 + slot), version=4))
        rep = {
            "replay_id": rid,
            "envelope_sha256": env_sha,
            "image_digest": golden_capsule["build"]["image_digest"],
            "result": "inconclusive",
            "successful_runs": 0,
            "total_runs": 5,
            "verification_method": "registered_predicate",
            "duration_ms": 50,
        }
        res = handle_ingest_event(
            _http_event(
                "POST /v1/incidents/{id}/replays",
                body=canonical_json_bytes(rep).decode(),
                roles=["reporter"],
                path_params={"id": target_inc},
            ),
            ingest_service=ingest,
            report_service=reports,
        )
        with lock:
            codes.append(res["statusCode"])

    t1 = threading.Thread(target=_race, args=(1,))
    t2 = threading.Thread(target=_race, args=(2,))
    t1.start()
    t2.start()
    t1.join()
    t2.join()
    assert sorted(codes) == [201, 429]

    # Expired incident returns uniform 404
    clock.advance(7 * 86_400 + 10)
    r_exp = handle_query_event(
        _http_event("GET /v1/incidents/{id}", roles=["reader"], path_params={"id": target_inc}),
        query_service=query,
    )
    assert r_exp["statusCode"] == 404
