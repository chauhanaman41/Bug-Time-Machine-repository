"""Cloud service ports and in-memory request/response contracts (Docs 17, 19)."""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass
from typing import Any, Protocol


@dataclass(frozen=True)
class CallerContext:
    principal_id: str
    allowed_apps: frozenset[str]
    roles: frozenset[str]
    request_id: str


@dataclass(frozen=True)
class AppEnrollment:
    app_id: str
    status: str  # "active" | "revoked"
    uploader_roles: frozenset[str]
    reader_roles: frozenset[str]
    reporter_roles: frozenset[str]


@dataclass(frozen=True)
class S3PutResult:
    created: bool  # True if written; False if conditional 412 (existing winner)


class Clock(Protocol):
    def now(self) -> dt.datetime: ...


class SystemClock:
    def now(self) -> dt.datetime:
        return dt.datetime.now(dt.timezone.utc)


class ObjectStore(Protocol):
    def put_if_absent(self, key: str, body: bytes) -> S3PutResult: ...
    def get_bytes(self, key: str) -> bytes | None: ...


class MetadataStore(Protocol):
    def get_item(self, pk: str, sk: str) -> dict[str, Any] | None: ...
    def put_incident_pending(self, item: dict[str, Any]) -> bool: ...
    def steal_expired_pending_lease(
        self,
        *,
        incident_id: str,
        expected_state_version: int,
        expected_lease_token: str,
        expected_submission_sha256: str,
        new_lease_token: str,
        new_lease_until_epoch: int,
        now_epoch: int,
    ) -> bool: ...
    def finalize_incident_available(
        self,
        *,
        incident_id: str,
        expected_submission_sha256: str,
        expected_lease_token: str,
        expected_state_version: int,
        now_epoch: int,
        updates: dict[str, Any],
    ) -> bool: ...
    def query_incidents_gsi1(
        self,
        *,
        app_id: str,
        limit: int,
        start_key: dict[str, str] | None,
    ) -> tuple[list[dict[str, Any]], dict[str, str] | None]: ...
    def query_replays(
        self,
        *,
        incident_id: str,
        limit: int,
        start_sk: str | None,
    ) -> tuple[list[dict[str, Any]], str | None]: ...
    def transact_put_replay_report(
        self,
        *,
        incident_id: str,
        replay_id: str,
        now_epoch: int,
        max_reports: int,
        report_item: dict[str, Any],
    ) -> bool: ...


class CursorSigner(Protocol):
    def sign(self, payload_bytes: bytes) -> bytes: ...
    def verify(self, payload_bytes: bytes, signature: bytes) -> bool: ...


class HMACCursorSigner:
    """HMAC-SHA-256 cursor signer with domain separation `BTM-CURSOR-V1\\0` (Doc 19 §14)."""

    _DOMAIN = b"BTM-CURSOR-V1\x00"

    def __init__(self, secret: bytes) -> None:
        if len(secret) < 16:
            raise ValueError("Cursor HMAC secret must be at least 16 bytes.")
        self._secret = secret

    def sign(self, payload_bytes: bytes) -> bytes:
        import hashlib
        import hmac

        return hmac.new(self._secret, self._DOMAIN + payload_bytes, hashlib.sha256).digest()

    def verify(self, payload_bytes: bytes, signature: bytes) -> bool:
        import hmac

        return hmac.compare_digest(self.sign(payload_bytes), signature)
