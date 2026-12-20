"""Cloud query service implementing the 3 GET routes with HMAC cursors (Docs 17, 19, ADR-043)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from btm.cloud_backend.ports import (
    CallerContext,
    Clock,
    CursorSigner,
    MetadataStore,
    ObjectStore,
)
from btm.contracts.common import UUID4_RE
from btm.contracts.limits import (
    CURSOR_VALIDITY_SECONDS,
    LIST_LIMIT_DEFAULT,
    LIST_LIMIT_MAX,
    MAX_BACKEND_QUERY_PAGES,
    MAX_PAGINATION_TOKEN_CHARS,
    REPLAYS_LIST_LIMIT_DEFAULT,
    REPLAYS_LIST_LIMIT_MAX,
)
from btm.errors import CloudAPIError, StrictJSONError
from btm.integrity import sha256_hex
from btm.strict_json import (
    canonical_json_bytes,
    decode_base64url_nopad,
    encode_base64url_nopad,
    parse_strict_json,
)


@dataclass(frozen=True)
class QueryService:
    metadata: MetadataStore
    objects: ObjectStore
    cursor_signer: CursorSigner
    clock: Clock

    def _authorize_reader(self, caller: CallerContext, app_id: str) -> bool:
        if app_id not in caller.allowed_apps:
            return False
        app_meta = self.metadata.get_item(f"APP#{app_id}", "META")
        if app_meta is None or app_meta.get("status") != "active":
            return False
        allowed_roles = set(app_meta.get("reader_roles", []))
        return bool(caller.roles & allowed_roles)

    def _encode_cursor(self, payload: dict[str, Any]) -> str:
        raw = canonical_json_bytes(payload)
        sig = self.cursor_signer.sign(raw)
        token = f"{encode_base64url_nopad(raw)}.{encode_base64url_nopad(sig)}"
        if len(token) > MAX_PAGINATION_TOKEN_CHARS:
            raise CloudAPIError(500, "internal_error", "Pagination cursor exceeded limit.")
        return token

    def _decode_cursor(
        self,
        token: str,
        *,
        purpose: str,
        app_id: str,
        filters_sha256: str,
        principal_scope: str,
        now_epoch: int,
    ) -> dict[str, Any]:
        if len(token) > MAX_PAGINATION_TOKEN_CHARS or token.count(".") != 1:
            raise CloudAPIError(400, "invalid_cursor", "Pagination cursor is malformed.")
        p_b64, s_b64 = token.split(".", 1)
        try:
            payload_bytes = decode_base64url_nopad(p_b64, max_decoded_bytes=2_048)
            sig_bytes = decode_base64url_nopad(s_b64, max_decoded_bytes=64)
        except StrictJSONError as exc:
            raise CloudAPIError(400, "invalid_cursor", "Pagination cursor encoding invalid.") from exc
        if not self.cursor_signer.verify(payload_bytes, sig_bytes):
            raise CloudAPIError(400, "invalid_cursor", "Pagination cursor signature invalid.")
        try:
            payload = parse_strict_json(payload_bytes, max_bytes=2_048, max_depth=4)
        except StrictJSONError as exc:
            raise CloudAPIError(400, "invalid_cursor", "Pagination cursor payload invalid.") from exc
        if not isinstance(payload, dict) or payload.get("v") != 1:
            raise CloudAPIError(400, "invalid_cursor", "Unsupported cursor version.")
        if (
            payload.get("purpose") != purpose
            or payload.get("app_id") != app_id
            or payload.get("filters_sha256") != filters_sha256
            or payload.get("principal_scope") != principal_scope
        ):
            raise CloudAPIError(400, "invalid_cursor", "Pagination cursor scope mismatch.")
        if int(payload.get("expires_epoch", 0)) <= now_epoch:
            raise CloudAPIError(400, "invalid_cursor", "Pagination cursor has expired.")
        return payload

    def list_incidents(
        self,
        *,
        caller: CallerContext,
        app_id: str,
        limit: int = LIST_LIMIT_DEFAULT,
        cursor: str | None = None,
    ) -> dict[str, Any]:
        if not self._authorize_reader(caller, app_id):
            raise CloudAPIError(403, "forbidden", "Caller cannot read incidents for application.")
        if type(limit) is not int or not (1 <= limit <= LIST_LIMIT_MAX):
            raise CloudAPIError(400, "invalid_query", "limit must be between 1 and 50.")
        now_epoch = int(self.clock.now().timestamp())
        filters_sha = sha256_hex(canonical_json_bytes({"app_id": app_id}))
        start_key: dict[str, str] | None = None
        if cursor is not None:
            decoded = self._decode_cursor(
                cursor,
                purpose="incident_list",
                app_id=app_id,
                filters_sha256=filters_sha,
                principal_scope=caller.principal_id,
                now_epoch=now_epoch,
            )
            raw_key = decoded.get("index_key")
            if isinstance(raw_key, dict):
                start_key = {str(k): str(v) for k, v in raw_key.items()}

        items: list[dict[str, Any]] = []
        next_key: dict[str, str] | None = None
        for _ in range(MAX_BACKEND_QUERY_PAGES):
            page, last_evaluated = self.metadata.query_incidents_gsi1(
                app_id=app_id,
                limit=limit - len(items),
                start_key=start_key,
            )
            for candidate in page:
                inc_id = str(candidate.get("incident_id", ""))
                # Re-check authoritative META item (GSI1 is eventually consistent).
                auth_item = self.metadata.get_item(f"INCIDENT#{inc_id}", "META")
                if auth_item is None:
                    continue
                if (
                    auth_item.get("status") != "AVAILABLE"
                    or auth_item.get("app_id") != app_id
                    or auth_item.get("revoked") is True
                    or int(auth_item.get("expires_at", 0)) <= now_epoch
                ):
                    continue
                items.append(
                    {
                        "incident_id": inc_id,
                        "app_id": app_id,
                        "build_digest": auth_item["build_digest"],
                        "created_at": auth_item["created_at"],
                        "expires_at": auth_item["expires_at"],
                        "failure_category": auth_item["failure_category"],
                        "trigger_kind": auth_item["trigger_kind"],
                        "evidence_completeness": auth_item["evidence_completeness"],
                        "cloud_validation_status": auth_item["cloud_validation_status"],
                        "latest_laptop_replay": auth_item.get("latest_laptop_replay"),
                    }
                )
            next_key = last_evaluated
            if len(items) >= limit or next_key is None:
                break
            start_key = next_key

        next_cursor: str | None = None
        if next_key is not None:
            next_cursor = self._encode_cursor(
                {
                    "v": 1,
                    "purpose": "incident_list",
                    "app_id": app_id,
                    "filters_sha256": filters_sha,
                    "principal_scope": caller.principal_id,
                    "index_key": next_key,
                    "issued_epoch": now_epoch,
                    "expires_epoch": now_epoch + CURSOR_VALIDITY_SECONDS,
                }
            )
        return {
            "app_id": app_id,
            "items": items,
            "next_cursor": next_cursor,
            "consistency": "eventual",
        }

    def _load_authorized_incident(
        self,
        caller: CallerContext,
        incident_id: str,
    ) -> tuple[dict[str, Any], int]:
        """Uniform non-disclosing 404 for unknown, cross-app, expired, or revoked IDs."""
        if not UUID4_RE.fullmatch(incident_id):
            raise CloudAPIError(404, "incident_not_found", "Incident not found.")
        now_epoch = int(self.clock.now().timestamp())
        item = self.metadata.get_item(f"INCIDENT#{incident_id}", "META")
        if item is None:
            raise CloudAPIError(404, "incident_not_found", "Incident not found.")
        app_id = str(item.get("app_id", ""))
        if not self._authorize_reader(caller, app_id):
            raise CloudAPIError(404, "incident_not_found", "Incident not found.")
        if (
            item.get("status") != "AVAILABLE"
            or item.get("revoked") is True
            or int(item.get("expires_at", 0)) <= now_epoch
        ):
            raise CloudAPIError(404, "incident_not_found", "Incident not found.")
        return item, now_epoch

    def get_incident(
        self,
        *,
        caller: CallerContext,
        incident_id: str,
        replays_limit: int = REPLAYS_LIST_LIMIT_DEFAULT,
        replays_cursor: str | None = None,
    ) -> dict[str, Any]:
        item, now_epoch = self._load_authorized_incident(caller, incident_id)
        if type(replays_limit) is not int or not (1 <= replays_limit <= REPLAYS_LIST_LIMIT_MAX):
            raise CloudAPIError(400, "invalid_query", "replays_limit must be between 1 and 20.")
        app_id = str(item["app_id"])
        filters_sha = sha256_hex(canonical_json_bytes({"incident_id": incident_id}))
        start_sk: str | None = None
        if replays_cursor is not None:
            decoded = self._decode_cursor(
                replays_cursor,
                purpose="incident_replays",
                app_id=app_id,
                filters_sha256=filters_sha,
                principal_scope=caller.principal_id,
                now_epoch=now_epoch,
            )
            raw_sk = decoded.get("start_sk")
            if isinstance(raw_sk, str):
                start_sk = raw_sk

        raw_replays, last_sk = self.metadata.query_replays(
            incident_id=incident_id,
            limit=replays_limit,
            start_sk=start_sk,
        )
        replays = [
            {
                k: v
                for k, v in rep.items()
                if k not in ("PK", "SK", "entity_type", "report_request_sha256")
            }
            for rep in raw_replays
        ]
        next_cursor: str | None = None
        if last_sk is not None:
            next_cursor = self._encode_cursor(
                {
                    "v": 1,
                    "purpose": "incident_replays",
                    "app_id": app_id,
                    "filters_sha256": filters_sha,
                    "principal_scope": caller.principal_id,
                    "start_sk": last_sk,
                    "issued_epoch": now_epoch,
                    "expires_epoch": now_epoch + CURSOR_VALIDITY_SECONDS,
                }
            )
        return {
            "incident": {
                "incident_id": incident_id,
                "app_id": app_id,
                "build_digest": item["build_digest"],
                "policy_version": item["policy_version"],
                "dictionary_id": item["dictionary_id"],
                "status": item["status"],
                "cloud_validation_status": item["cloud_validation_status"],
                "failure_category": item["failure_category"],
                "trigger_kind": item["trigger_kind"],
                "evidence_completeness": item["evidence_completeness"],
                "created_at": item["created_at"],
                "expires_at": item["expires_at"],
                "envelope_sha256": item["envelope_sha256"],
            },
            "replays": replays,
            "replays_next_cursor": next_cursor,
        }

    def get_capsule(
        self,
        *,
        caller: CallerContext,
        incident_id: str,
    ) -> tuple[bytes, str]:
        """Return exact winning outer signed envelope bytes and verified envelope_sha256."""
        item, _now_epoch = self._load_authorized_incident(caller, incident_id)
        s3_key = str(item["s3_key"])
        expected_sha = str(item["envelope_sha256"])
        raw = self.objects.get_bytes(s3_key)
        if raw is None:
            raise CloudAPIError(
                503, "artifact_integrity_error", "Incident artifact is missing from storage."
            )
        if sha256_hex(raw) != expected_sha:
            raise CloudAPIError(
                503, "artifact_integrity_error", "Stored artifact digest mismatch."
            )
        return raw, expected_sha
