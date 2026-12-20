"""Cloud ingest service implementing `POST /v1/incidents` (Docs 17, 19, ADR-043)."""

from __future__ import annotations

import secrets
from dataclasses import dataclass
from typing import Any

from btm.capsule import (
    finalize_evidence_with_attestation,
    parse_unsigned_evidence_submission,
)
from btm.cloud_backend.ports import CallerContext, Clock, MetadataStore, ObjectStore
from btm.contracts.common import (
    AttestationAuthority,
    canonical_s3_incident_key,
    format_gsi1_created_sk,
    format_utc_fractional,
    format_utc_whole_second,
    parse_utc_timestamp,
)
from btm.contracts.events import ParameterDictionary
from btm.contracts.limits import (
    INCIDENT_POST_BODY_MAX_BYTES,
    INCIDENT_RETENTION_SECONDS,
    MAX_CLOCK_SKEW_SECONDS,
    PENDING_LEASE_SECONDS,
)
from btm.contracts.policy import PrivacyPolicy
from btm.errors import BTMError, CloudAPIError, IntegrityError, PrivacyError, SafeErrorCode
from btm.integrity import (
    DigestSigner,
    build_signed_envelope,
    sha256_hex,
    verify_signed_envelope,
)
from btm.privacy import validate_capsule_privacy


@dataclass(frozen=True)
class IngestService:
    metadata: MetadataStore
    objects: ObjectStore
    signer: DigestSigner
    pinned_keys: dict[str, bytes]
    policies: dict[tuple[str, str], PrivacyPolicy]
    dictionaries: dict[tuple[str, str], ParameterDictionary]
    clock: Clock
    validator_version: str = "1.0"

    def _authorize_uploader(self, caller: CallerContext, app_id: str) -> None:
        if app_id not in caller.allowed_apps:
            raise CloudAPIError(403, "forbidden", "Caller is not authorized for this application.")
        app_meta = self.metadata.get_item(f"APP#{app_id}", "META")
        if app_meta is None or app_meta.get("status") != "active":
            raise CloudAPIError(403, "forbidden", "Application is not enrolled or active.")
        allowed_roles = set(app_meta.get("uploader_roles", []))
        if not (caller.roles & allowed_roles):
            raise CloudAPIError(403, "forbidden", "Caller lacks uploader role for application.")

    def _verify_registry_bindings(self, obj: dict[str, Any]) -> tuple[PrivacyPolicy, ParameterDictionary]:
        build = obj["build"]
        app_id = str(build["app_id"])
        image_digest = str(build["image_digest"])
        policy_version = str(build["policy_version"])
        dict_id = str(build["dictionary_id"])
        dict_sha = str(build["dictionary_sha256"])

        build_item = self.metadata.get_item(f"APP#{app_id}", f"BUILD#{image_digest}")
        if build_item is None or build_item.get("status") != "active":
            raise CloudAPIError(
                422, "privacy_policy_rejected", "Build digest is not registered and active."
            )
        policy_item = self.metadata.get_item(f"APP#{app_id}", f"POLICY#{policy_version}")
        if policy_item is None or policy_item.get("status") != "active":
            raise CloudAPIError(
                422, "privacy_policy_rejected", "Policy version is not registered and active."
            )
        if str(policy_item.get("dictionary_id")) != dict_id:
            raise CloudAPIError(
                422, "privacy_policy_rejected", "Dictionary does not match registered policy."
            )
        if policy_item.get("dictionary_sha256") and str(policy_item["dictionary_sha256"]) != dict_sha:
            raise CloudAPIError(
                422, "privacy_policy_rejected", "Dictionary digest mismatch."
            )
        policy = self.policies.get((app_id, policy_version))
        srpd = self.dictionaries.get((app_id, dict_id))
        if policy is None or srpd is None:
            raise CloudAPIError(
                422, "privacy_policy_rejected", "Trusted policy/dictionary definition unavailable."
            )
        return policy, srpd

    def _available_response(self, item: dict[str, Any], status_code: int) -> tuple[int, dict[str, Any]]:
        return status_code, {
            "incident_id": item["incident_id"],
            "status": "AVAILABLE",
            "cloud_validation_status": item.get("cloud_validation_status", "passed"),
            "verification_source": AttestationAuthority.CLOUD_POLICY_VALIDATION.value,
            "replay_verified": False,
            "created_at": item["created_at"],
            "expires_at": item["expires_at"],
            "submission_sha256": item["submission_sha256"],
            "payload_sha256": item["payload_sha256"],
            "envelope_sha256": item["envelope_sha256"],
            "capsule_path": f"/v1/incidents/{item['incident_id']}/capsule",
        }

    def ingest_incident(
        self,
        *,
        caller: CallerContext,
        raw_body: bytes,
        content_type: str | None,
    ) -> tuple[int, dict[str, Any]]:
        if not content_type or content_type.split(";")[0].strip().lower() != "application/json":
            raise CloudAPIError(
                415, "unsupported_media_type", "Content-Type must be application/json."
            )
        if len(raw_body) > INCIDENT_POST_BODY_MAX_BYTES:
            raise CloudAPIError(
                413, "payload_too_large", "Incident submission exceeds 262,144 bytes."
            )

        try:
            obj, submission_sha = parse_unsigned_evidence_submission(raw_body, cloud_sync=True)
        except IntegrityError as exc:
            if exc.code in (SafeErrorCode.CAP_TOO_LARGE, SafeErrorCode.CAP_MEMBERS_EXCEEDED):
                raise CloudAPIError(
                    413, "payload_too_large", "Submission exceeds structural limits."
                ) from exc
            raise CloudAPIError(
                422, "invalid_submission", "Submission does not match approved schema."
            ) from exc

        app_id = str(obj["build"]["app_id"])
        incident_id = str(obj["incident_id"])
        self._authorize_uploader(caller, app_id)

        # Freshness and clock-skew gate (ADR-043 / TTL replay residual-risk mitigation).
        now_dt = self.clock.now()
        now_epoch = int(now_dt.timestamp())
        created_src = parse_utc_timestamp(str(obj["created_at"]))
        src_epoch = int(created_src.timestamp())
        if src_epoch > now_epoch + MAX_CLOCK_SKEW_SECONDS:
            raise CloudAPIError(422, "invalid_submission", "Submission timestamp is in the future.")
        if now_epoch - src_epoch >= INCIDENT_RETENTION_SECONDS:
            raise CloudAPIError(422, "invalid_submission", "Submission evidence has expired.")

        policy, srpd = self._verify_registry_bindings(obj)
        try:
            validate_capsule_privacy(obj, policy, srpd, gate_name="gate3")
        except (PrivacyError, BTMError) as exc:
            raise CloudAPIError(
                422, "privacy_policy_rejected", "Submission failed cloud privacy policy validation."
            ) from exc

        s3_key = canonical_s3_incident_key(app_id, incident_id, submission_sha)
        pk = f"INCIDENT#{incident_id}"
        existing = self.metadata.get_item(pk, "META")
        lease_token = secrets.token_hex(16)
        state_version = 1
        validated_at_str = format_utc_whole_second(now_dt)
        expires_at = now_epoch + INCIDENT_RETENTION_SECONDS
        created_at_str = format_utc_fractional(now_dt)

        if existing is not None:
            if existing.get("app_id") != app_id:
                raise CloudAPIError(409, "incident_id_conflict", "Incident ID already in use.")
            if int(existing.get("expires_at", 0)) <= now_epoch:
                raise CloudAPIError(403, "forbidden", "Expired incident cannot be retried.")
            if existing.get("submission_sha256") != submission_sha:
                raise CloudAPIError(
                    409,
                    "incident_id_conflict",
                    "Incident ID already reserved with different bytes.",
                )
            if existing.get("status") == "AVAILABLE":
                # Verify winning object exists and matches metadata before disclosing receipt.
                winner = self.objects.get_bytes(str(existing["s3_key"]))
                if winner is None or sha256_hex(winner) != existing.get("envelope_sha256"):
                    raise CloudAPIError(
                        503,
                        "artifact_integrity_error",
                        "Stored incident artifact failed integrity verification.",
                    )
                return self._available_response(existing, 200)

            # Status is PENDING — check whether lease is live or expired.
            if int(existing.get("lease_until_epoch", 0)) > now_epoch:
                return 202, {
                    "incident_id": incident_id,
                    "status": "PENDING",
                    "retryable": True,
                    "retry_after_seconds": 2,
                }
            expected_ver = int(existing["state_version"])
            stolen = self.metadata.steal_expired_pending_lease(
                incident_id=incident_id,
                expected_state_version=expected_ver,
                expected_lease_token=str(existing["lease_token"]),
                expected_submission_sha256=submission_sha,
                new_lease_token=lease_token,
                new_lease_until_epoch=now_epoch + PENDING_LEASE_SECONDS,
                now_epoch=now_epoch,
            )
            if not stolen:
                return 202, {
                    "incident_id": incident_id,
                    "status": "PENDING",
                    "retryable": True,
                    "retry_after_seconds": 2,
                }
            state_version = expected_ver + 1
            validated_at_str = str(existing["validated_at"])
            created_at_str = str(existing["created_at"])
            expires_at = int(existing["expires_at"])
        else:
            pending_item: dict[str, Any] = {
                "PK": pk,
                "SK": "META",
                "entity_type": "incident",
                "incident_id": incident_id,
                "status": "PENDING",
                "app_id": app_id,
                "build_digest": str(obj["build"]["image_digest"]),
                "policy_version": str(obj["build"]["policy_version"]),
                "dictionary_id": str(obj["build"]["dictionary_id"]),
                "submission_sha256": submission_sha,
                "s3_key": s3_key,
                "lease_token": lease_token,
                "lease_until_epoch": now_epoch + PENDING_LEASE_SECONDS,
                "state_version": state_version,
                "validated_at": validated_at_str,
                "validator_version": self.validator_version,
                "created_at": created_at_str,
                "created_at_epoch": now_epoch,
                "expires_at": expires_at,
                "replay_count": 0,
            }
            if not self.metadata.put_incident_pending(pending_item):
                return 202, {
                    "incident_id": incident_id,
                    "status": "PENDING",
                    "retryable": True,
                    "retry_after_seconds": 2,
                }

        # Finalize server attestation, sign DIGEST with KMS/signer, and write immutable S3 object.
        frozen_dt = parse_utc_timestamp(validated_at_str)
        try:
            _final_obj, final_bytes = finalize_evidence_with_attestation(
                obj,
                raw_submission_len=len(raw_body),
                submission_sha256=submission_sha,
                authority=AttestationAuthority.CLOUD_POLICY_VALIDATION,
                validator_version=self.validator_version,
                policy_version=str(obj["build"]["policy_version"]),
                validated_at=frozen_dt,
            )
            envelope_bytes = build_signed_envelope(
                finalized_payload_bytes=final_bytes,
                signer=self.signer,
            )
        except Exception as exc:
            raise CloudAPIError(
                503, "signing_unavailable", "Unable to sign finalized incident payload.", retryable=True
            ) from exc

        try:
            put_res = self.objects.put_if_absent(s3_key, envelope_bytes)
        except Exception as exc:
            raise CloudAPIError(
                503, "storage_unavailable", "Unable to store signed artifact.", retryable=True
            ) from exc

        # Conditional write winner rule: if 412 existed, verify winner bytes instead of overwriting.
        if put_res.created:
            winning_bytes = envelope_bytes
        else:
            winner = self.objects.get_bytes(s3_key)
            if winner is None:
                raise CloudAPIError(
                    503,
                    "artifact_integrity_error",
                    "Winning artifact disappeared after conditional conflict.",
                )
            winning_bytes = winner

        try:
            verified = verify_signed_envelope(
                winning_bytes,
                pinned_keys=self.pinned_keys,
                allowed_authorities=frozenset({AttestationAuthority.CLOUD_POLICY_VALIDATION}),
            )
        except IntegrityError as exc:
            raise CloudAPIError(
                503,
                "artifact_integrity_error",
                "Winning stored envelope failed signature verification.",
            ) from exc

        if verified.payload.get("attestation", {}).get("submission_sha256") != submission_sha:
            raise CloudAPIError(
                503,
                "artifact_integrity_error",
                "Winning envelope submission digest mismatch.",
            )

        created_dt = parse_utc_timestamp(created_at_str)
        updates: dict[str, Any] = {
            "status": "AVAILABLE",
            "cloud_validation_status": "passed",
            "payload_sha256": verified.payload_sha256,
            "envelope_sha256": verified.envelope_sha256,
            "envelope_length_bytes": len(winning_bytes),
            "signer_key_id": verified.key_id,
            "validator_version": str(verified.payload["attestation"]["validator_version"]),
            "trigger_kind": str(obj["failure"]["kind"]),
            "failure_category": str(obj["failure"]["exception_code"]),
            "evidence_completeness": str(obj["completeness"]["status"]),
            "GSI1PK": f"APP#{app_id}",
            "GSI1SK": format_gsi1_created_sk(created_dt, incident_id),
        }
        finalized_ok = self.metadata.finalize_incident_available(
            incident_id=incident_id,
            expected_submission_sha256=submission_sha,
            expected_lease_token=lease_token,
            expected_state_version=state_version,
            now_epoch=now_epoch,
            updates=updates,
        )
        if not finalized_ok:
            # Re-read authoritative metadata (another fenced worker may have won).
            latest = self.metadata.get_item(pk, "META")
            if latest and latest.get("status") == "AVAILABLE":
                return self._available_response(latest, 200)
            return 202, {
                "incident_id": incident_id,
                "status": "PENDING",
                "retryable": True,
                "retry_after_seconds": 2,
            }

        latest = self.metadata.get_item(pk, "META") or {
            "incident_id": incident_id,
            "created_at": created_at_str,
            "expires_at": expires_at,
            "submission_sha256": submission_sha,
            **updates,
        }
        return self._available_response(latest, 201)
