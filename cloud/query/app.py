"""Thin AWS Lambda adapter for GET /v1/incidents, /{id}, and /{id}/capsule."""

from __future__ import annotations

import base64
import os
from collections.abc import Callable
from typing import Any

from btm.cloud_backend.composition import (
    caller_from_event,
    json_error,
    json_ok,
    new_request_id,
    raw_capsule_ok,
)
from btm.cloud_backend.ports import HMACCursorSigner, SystemClock
from btm.cloud_backend.query import QueryService
from btm.contracts.limits import LIST_LIMIT_DEFAULT, REPLAYS_LIST_LIMIT_DEFAULT
from btm.errors import CloudAPIError

PrincipalLookup = Callable[[str], tuple[frozenset[str], frozenset[str]] | None]

_LIVE_CACHE: tuple[QueryService, PrincipalLookup] | None = None


def _build_live_services() -> tuple[QueryService, PrincipalLookup] | None:
    global _LIVE_CACHE
    if _LIVE_CACHE is not None:
        return _LIVE_CACHE
    table_name = os.environ.get("TABLE_NAME")
    bucket_name = os.environ.get("BUCKET_NAME")
    cursor_secret_b64 = os.environ.get("CURSOR_SECRET_B64")
    if not (table_name and bucket_name and cursor_secret_b64):
        return None

    import boto3

    from btm.cloud_backend.dynamodb_store import DynamoDBMetadataStore
    from btm.cloud_backend.s3_store import S3ObjectStore

    cursor_secret = base64.b64decode(cursor_secret_b64.encode("ascii"), validate=True)
    cursor_signer = HMACCursorSigner(cursor_secret)

    ddb_resource = boto3.resource("dynamodb")
    table = ddb_resource.Table(table_name)
    ddb_client = boto3.client("dynamodb")
    s3_client = boto3.client("s3")

    metadata = DynamoDBMetadataStore(table=table, client=ddb_client, table_name=table_name)
    objects = S3ObjectStore(client=s3_client, bucket=bucket_name)
    query_service = QueryService(
        metadata=metadata,
        objects=objects,
        cursor_signer=cursor_signer,
        clock=SystemClock(),
    )

    def _lookup_principal(user_arn: str) -> tuple[frozenset[str], frozenset[str]] | None:
        item = metadata.get_item(f"PRINCIPAL#{user_arn}", "META")
        if item is None or item.get("status") != "active":
            return None
        apps = frozenset(str(x) for x in item.get("allowed_apps", []))
        roles = frozenset(str(x) for x in item.get("roles", []))
        return apps, roles

    _LIVE_CACHE = (query_service, _lookup_principal)
    return _LIVE_CACHE


def _parse_int_param(raw: Any, default: int) -> int:
    if raw is None or raw == "":
        return default
    try:
        val = int(str(raw))
    except ValueError as exc:
        raise CloudAPIError(400, "invalid_query", "Query parameter must be an integer.") from exc
    return val


def handle_query_event(
    event: dict[str, Any],
    *,
    query_service: QueryService,
    principal_lookup: PrincipalLookup | None = None,
) -> dict[str, Any]:
    """Dispatch HTTP API v2 GET routes using explicit injected QueryService."""
    request_id = new_request_id(event)
    try:
        route_key = str(event.get("routeKey", ""))
        caller = caller_from_event(
            event,
            request_id=request_id,
            principal_lookup=principal_lookup,
        )
        qs = event.get("queryStringParameters") or {}
        path_params = event.get("pathParameters") or {}

        if route_key == "GET /v1/incidents":
            app_id = str(qs.get("app_id", ""))
            if not app_id:
                raise CloudAPIError(400, "invalid_query", "app_id query parameter is required.")
            limit = _parse_int_param(qs.get("limit"), LIST_LIMIT_DEFAULT)
            cursor = qs.get("cursor")
            data = query_service.list_incidents(
                caller=caller,
                app_id=app_id,
                limit=limit,
                cursor=str(cursor) if cursor is not None else None,
            )
            return json_ok(200, request_id, data)

        if route_key == "GET /v1/incidents/{id}":
            incident_id = str(path_params.get("id", ""))
            replays_limit = _parse_int_param(qs.get("replays_limit"), REPLAYS_LIST_LIMIT_DEFAULT)
            replays_cursor = qs.get("replays_cursor")
            data = query_service.get_incident(
                caller=caller,
                incident_id=incident_id,
                replays_limit=replays_limit,
                replays_cursor=str(replays_cursor) if replays_cursor is not None else None,
            )
            return json_ok(200, request_id, data)

        if route_key == "GET /v1/incidents/{id}/capsule":
            incident_id = str(path_params.get("id", ""))
            raw_envelope, env_sha = query_service.get_capsule(
                caller=caller,
                incident_id=incident_id,
            )
            return raw_capsule_ok(request_id, raw_envelope, env_sha)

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
                "Query Lambda runtime initialization failed.",
                retryable=True,
            ),
        )
    if live is None:
        return json_error(
            request_id,
            CloudAPIError(
                503,
                "storage_unavailable",
                "Query Lambda runtime services are not configured in this environment.",
                retryable=True,
            ),
        )
    query_service, principal_lookup = live
    return handle_query_event(
        event,
        query_service=query_service,
        principal_lookup=principal_lookup,
    )
