"""HTTP API v2 response helpers and explicit cloud composition (Doc 19)."""

from __future__ import annotations

import base64
import secrets
from collections.abc import Callable
from typing import Any

from btm.cloud_backend.ports import CallerContext
from btm.errors import CloudAPIError
from btm.strict_json import canonical_json_bytes


def new_request_id(event: dict[str, Any]) -> str:
    req_ctx = event.get("requestContext")
    if isinstance(req_ctx, dict) and isinstance(req_ctx.get("requestId"), str):
        rid = str(req_ctx["requestId"])
        if rid and len(rid) <= 64 and all(c.isalnum() or c in "_-=" for c in rid):
            return rid
    return f"rq_{secrets.token_hex(6)}"


def extract_body_bytes(event: dict[str, Any], *, max_bytes: int) -> bytes:
    """Decode API Gateway v2 body while bounding Base64 decoded size before allocation."""
    raw = event.get("body", "")
    if not isinstance(raw, str):
        raise CloudAPIError(400, "invalid_request", "Request body must be text.")
    if event.get("isBase64Encoded", False):
        # Bound encoded size before calling b64decode (ADR-043 layer separation).
        max_b64 = ((max_bytes + 2) // 3) * 4 + 4
        if len(raw) > max_b64:
            raise CloudAPIError(413, "payload_too_large", "Encoded request body exceeds limit.")
        try:
            decoded = base64.b64decode(raw.encode("ascii"), validate=True)
        except Exception as exc:
            raise CloudAPIError(400, "invalid_request", "Invalid Base64 request body.") from exc
        if len(decoded) > max_bytes:
            raise CloudAPIError(413, "payload_too_large", "Decoded request body exceeds limit.")
        return decoded
    encoded = raw.encode("utf-8")
    if len(encoded) > max_bytes:
        raise CloudAPIError(413, "payload_too_large", "Request body exceeds limit.")
    return encoded


def extract_header(event: dict[str, Any], name: str) -> str | None:
    headers = event.get("headers") or {}
    if not isinstance(headers, dict):
        return None
    target = name.lower()
    for k, v in headers.items():
        if str(k).lower() == target and isinstance(v, str):
            return v
    return None


def caller_from_event(
    event: dict[str, Any],
    *,
    request_id: str,
    principal_lookup: Callable[[str], tuple[frozenset[str], frozenset[str]] | None] | None = None,
) -> CallerContext:
    """Extract authorized identity from IAM authorizer context (never client headers).

    When ``principal_lookup`` is provided (mandatory in live AWS Lambdas), event-embedded
    claims are ignored and app/role permissions are loaded strictly from trusted storage.
    """
    req_ctx = event.get("requestContext") or {}
    authorizer = req_ctx.get("authorizer") or {}
    iam = authorizer.get("iam") or {}
    user_arn = iam.get("userArn")
    if not isinstance(user_arn, str) or not user_arn:
        raise CloudAPIError(403, "unauthorized", "IAM authorizer identity is required.")
    if principal_lookup is not None:
        resolved = principal_lookup(user_arn)
        if resolved is None:
            raise CloudAPIError(403, "forbidden", "Principal is not enrolled for BTM.")
        allowed_apps, roles = resolved
    else:
        # Allowed ONLY in explicit offline unit/contract test dispatch.
        btm_claims = authorizer.get("btm_claims") or {}
        allowed_apps = frozenset(str(x) for x in btm_claims.get("allowed_apps", []))
        roles = frozenset(str(x) for x in btm_claims.get("roles", []))
    return CallerContext(
        principal_id=user_arn,
        allowed_apps=allowed_apps,
        roles=roles,
        request_id=request_id,
    )


def json_ok(
    status_code: int,
    request_id: str,
    data: dict[str, Any],
    *,
    extra_headers: dict[str, str] | None = None,
) -> dict[str, Any]:
    headers = {
        "content-type": "application/json",
        "cache-control": "no-store",
        "x-btm-request-id": request_id,
    }
    if extra_headers:
        headers.update(extra_headers)
    body = canonical_json_bytes({"request_id": request_id, "data": data}).decode("utf-8")
    return {
        "statusCode": status_code,
        "headers": headers,
        "body": body,
        "isBase64Encoded": False,
    }


def json_error(request_id: str, exc: CloudAPIError) -> dict[str, Any]:
    body = canonical_json_bytes(
        {
            "request_id": request_id,
            "error": {
                "code": exc.api_code,
                "message": exc.safe_message,
                "retryable": exc.retryable,
            },
        }
    ).decode("utf-8")
    return {
        "statusCode": exc.http_status,
        "headers": {
            "content-type": "application/json",
            "cache-control": "no-store",
            "x-btm-request-id": request_id,
        },
        "body": body,
        "isBase64Encoded": False,
    }


def raw_capsule_ok(request_id: str, envelope_bytes: bytes, envelope_sha256: str) -> dict[str, Any]:
    return {
        "statusCode": 200,
        "headers": {
            "content-type": "application/json",
            "cache-control": "no-store",
            "x-btm-request-id": request_id,
            "x-btm-envelope-sha256": envelope_sha256,
        },
        "body": envelope_bytes.decode("utf-8"),
        "isBase64Encoded": False,
    }
