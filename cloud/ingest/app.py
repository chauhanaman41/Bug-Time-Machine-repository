"""Thin AWS Lambda adapter for POST /v1/incidents and POST /v1/incidents/{id}/replays."""

from __future__ import annotations

import os
from collections.abc import Callable
from pathlib import Path
from typing import Any

from btm.cloud_backend.composition import (
    caller_from_event,
    extract_body_bytes,
    extract_header,
    json_error,
    json_ok,
    new_request_id,
)
from btm.cloud_backend.ingest import IngestService
from btm.cloud_backend.ports import SystemClock
from btm.cloud_backend.reports import ReplayReportService
from btm.contracts.limits import INCIDENT_POST_BODY_MAX_BYTES, REPLAY_REPORT_POST_MAX_BYTES
from btm.errors import CloudAPIError
from btm.parameter_dictionary import build_demo_srpd, load_srpds_dir
from btm.privacy import load_policies_dir

PrincipalLookup = Callable[[str], tuple[frozenset[str], frozenset[str]] | None]

_LIVE_CACHE: tuple[IngestService, ReplayReportService, PrincipalLookup] | None = None


def _build_live_services() -> tuple[IngestService, ReplayReportService, PrincipalLookup] | None:
    global _LIVE_CACHE
    if _LIVE_CACHE is not None:
        return _LIVE_CACHE
    table_name = os.environ.get("TABLE_NAME")
    bucket_name = os.environ.get("BUCKET_NAME")
    key_arn = os.environ.get("SIGNING_KEY_ARN")
    key_label = os.environ.get("SIGNING_KEY_LABEL", "btm_dev")
    if not (table_name and bucket_name and key_arn):
        return None

    import boto3

    from btm.cloud_backend.dynamodb_store import DynamoDBMetadataStore
    from btm.cloud_backend.kms_signer import KMSDigestSigner
    from btm.cloud_backend.s3_store import S3ObjectStore

    ddb_resource = boto3.resource("dynamodb")
    table = ddb_resource.Table(table_name)
    ddb_client = boto3.client("dynamodb")
    s3_client = boto3.client("s3")
    kms_client = boto3.client("kms")

    metadata = DynamoDBMetadataStore(table=table, client=ddb_client, table_name=table_name)
    objects = S3ObjectStore(client=s3_client, bucket=bucket_name)
    signer = KMSDigestSigner(client=kms_client, key_arn=key_arn, key_label=key_label)
    spki_der = bytes(kms_client.get_public_key(KeyId=key_arn)["PublicKey"])

    base_dir = Path(__file__).resolve().parent
    policies = load_policies_dir(base_dir / "policies")
    dictionaries = load_srpds_dir(base_dir / "srpds")
    demo_srpd = build_demo_srpd()
    dictionaries.setdefault((demo_srpd.app_id, demo_srpd.dictionary_id), demo_srpd)
    clock = SystemClock()

    ingest_service = IngestService(
        metadata=metadata,
        objects=objects,
        signer=signer,
        pinned_keys={signer.key_id: spki_der},
        policies=policies,
        dictionaries=dictionaries,
        clock=clock,
    )
    report_service = ReplayReportService(metadata=metadata, clock=clock)

    def _lookup_principal(user_arn: str) -> tuple[frozenset[str], frozenset[str]] | None:
        item = metadata.get_item(f"PRINCIPAL#{user_arn}", "META")
        if item is None or item.get("status") != "active":
            return None
        apps = frozenset(str(x) for x in item.get("allowed_apps", []))
        roles = frozenset(str(x) for x in item.get("roles", []))
        return apps, roles

    _LIVE_CACHE = (ingest_service, report_service, _lookup_principal)
    return _LIVE_CACHE


def handle_ingest_event(
    event: dict[str, Any],
    *,
    ingest_service: IngestService,
    report_service: ReplayReportService,
    principal_lookup: PrincipalLookup | None = None,
) -> dict[str, Any]:
    """Dispatch HTTP API v2 POST routes using explicit injected services."""
    request_id = new_request_id(event)
    try:
        route_key = str(event.get("routeKey", ""))
        caller = caller_from_event(
            event,
            request_id=request_id,
            principal_lookup=principal_lookup,
        )
        content_type = extract_header(event, "content-type")

        if route_key == "POST /v1/incidents":
            raw_body = extract_body_bytes(event, max_bytes=INCIDENT_POST_BODY_MAX_BYTES)
            status, data = ingest_service.ingest_incident(
                caller=caller,
                raw_body=raw_body,
                content_type=content_type,
            )
            headers = {"Retry-After": "2"} if status == 202 else None
            return json_ok(status, request_id, data, extra_headers=headers)

        if route_key == "POST /v1/incidents/{id}/replays":
            incident_id = str((event.get("pathParameters") or {}).get("id", ""))
            raw_body = extract_body_bytes(event, max_bytes=REPLAY_REPORT_POST_MAX_BYTES)
            status, data = report_service.submit_report(
                caller=caller,
                incident_id=incident_id,
                raw_body=raw_body,
                content_type=content_type,
            )
            return json_ok(status, request_id, data)

        raise CloudAPIError(404, "incident_not_found", "Route not found.")
    except CloudAPIError as exc:
        return json_error(request_id, exc)
    except Exception:
        return json_error(
            request_id, CloudAPIError(500, "internal_error", "Internal server error.")
        )


def lambda_handler(event: dict[str, Any], _context: object) -> dict[str, Any]:
    """AWS Lambda entry point; fails closed with 503 when runtime env vars are absent."""
    request_id = new_request_id(event)
    try:
        live = _build_live_services()
    except Exception:
        return json_error(
            request_id,
            CloudAPIError(
                503,
                "storage_unavailable",
                "Ingest Lambda runtime initialization failed.",
                retryable=True,
            ),
        )
    if live is None:
        return json_error(
            request_id,
            CloudAPIError(
                503,
                "storage_unavailable",
                "Ingest Lambda runtime services are not configured in this environment.",
                retryable=True,
            ),
        )
    ingest_service, report_service, principal_lookup = live
    return handle_ingest_event(
        event,
        ingest_service=ingest_service,
        report_service=report_service,
        principal_lookup=principal_lookup,
    )
