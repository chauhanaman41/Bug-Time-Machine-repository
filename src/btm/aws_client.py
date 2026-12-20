"""Host-side authenticated API response validator and transport abstraction (Docs 19-20)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol

from btm.contracts.common import SHA256_RE, UUID4_RE, AttestationAuthority
from btm.contracts.limits import SIGNED_ENVELOPE_MAX_BYTES
from btm.errors import IntegrityError, SafeErrorCode
from btm.integrity import sha256_hex


@dataclass(frozen=True)
class HTTPResponse:
    status_code: int
    headers: dict[str, str]
    body: bytes


class APITransport(Protocol):
    def request(
        self,
        method: str,
        path: str,
        *,
        headers: dict[str, str] | None = None,
        body: bytes | None = None,
        query: dict[str, str] | None = None,
    ) -> HTTPResponse: ...


class BTMAPIClient:
    """Thin host client enforcing response bounds, outer digest check, and 404/410 handling."""

    def __init__(self, transport: APITransport) -> None:
        self._transport = transport

    def fetch_signed_capsule(self, incident_id: str) -> tuple[bytes, str]:
        if not UUID4_RE.fullmatch(incident_id):
            raise IntegrityError(SafeErrorCode.USAGE_INVALID, "Invalid incident UUIDv4.")
        resp = self._transport.request("GET", f"/v1/incidents/{incident_id}/capsule")
        if resp.status_code in (404, 410):
            raise IntegrityError(SafeErrorCode.CAP_EXPIRED, "Incident unavailable or expired.")
        if resp.status_code != 200:
            raise IntegrityError(
                SafeErrorCode.NETWORK_UNAVAILABLE, f"API returned HTTP {resp.status_code}."
            )
        if len(resp.body) > SIGNED_ENVELOPE_MAX_BYTES:
            raise IntegrityError(SafeErrorCode.CAP_TOO_LARGE, "Downloaded envelope too large.")
        claimed_sha = next(
            (v for k, v in resp.headers.items() if k.lower() == "x-btm-envelope-sha256"),
            "",
        )
        actual_sha = sha256_hex(resp.body)
        if claimed_sha and (not SHA256_RE.fullmatch(claimed_sha) or claimed_sha != actual_sha):
            raise IntegrityError(
                SafeErrorCode.CAP_INVALID_SIGNATURE,
                "Downloaded envelope header digest mismatch.",
            )
        _ = AttestationAuthority.CLOUD_POLICY_VALIDATION
        return resp.body, actual_sha

    def submit_incident(self, raw_submission_bytes: bytes) -> dict[str, Any]:
        import json

        resp = self._transport.request(
            "POST",
            "/v1/incidents",
            headers={"content-type": "application/json"},
            body=raw_submission_bytes,
        )
        if resp.status_code not in (200, 201, 202):
            raise IntegrityError(
                SafeErrorCode.NETWORK_UNAVAILABLE, f"Ingest returned HTTP {resp.status_code}."
            )
        parsed: dict[str, Any] = json.loads(resp.body.decode("utf-8"))
        return parsed

    def submit_replay_report(self, incident_id: str, report_bytes: bytes) -> dict[str, Any]:
        import json

        if not UUID4_RE.fullmatch(incident_id):
            raise IntegrityError(SafeErrorCode.USAGE_INVALID, "Invalid incident UUIDv4.")
        resp = self._transport.request(
            "POST",
            f"/v1/incidents/{incident_id}/replays",
            headers={"content-type": "application/json"},
            body=report_bytes,
        )
        if resp.status_code not in (200, 201):
            raise IntegrityError(
                SafeErrorCode.NETWORK_UNAVAILABLE, f"Report returned HTTP {resp.status_code}."
            )
        parsed: dict[str, Any] = json.loads(resp.body.decode("utf-8"))
        return parsed
