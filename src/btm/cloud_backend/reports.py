"""Cloud replay report service implementing `POST /v1/incidents/{id}/replays` (Doc 19 §9)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from btm.cloud_backend.ports import CallerContext, Clock, MetadataStore
from btm.contracts.common import (
    IMAGE_DIGEST_RE,
    SHA256_RE,
    UUID4_RE,
    CloudReportResult,
    VerificationMethod,
    format_utc_fractional,
)
from btm.contracts.limits import MAX_REPLAY_REPORTS_PER_INCIDENT, REPLAY_REPORT_POST_MAX_BYTES
from btm.errors import CloudAPIError, StrictJSONError
from btm.integrity import sha256_hex
from btm.strict_json import canonical_json_bytes, is_exact_int, parse_strict_json

_EXACT_REPORT_KEYS = frozenset(
    {
        "replay_id",
        "envelope_sha256",
        "image_digest",
        "result",
        "successful_runs",
        "total_runs",
        "verification_method",
        "duration_ms",
    }
)


@dataclass(frozen=True)
class ReplayReportService:
    metadata: MetadataStore
    clock: Clock

    def _authorize_reporter(self, caller: CallerContext, app_id: str) -> bool:
        if app_id not in caller.allowed_apps:
            return False
        app_meta = self.metadata.get_item(f"APP#{app_id}", "META")
        if app_meta is None or app_meta.get("status") != "active":
            return False
        allowed_roles = set(app_meta.get("reporter_roles", []))
        return bool(caller.roles & allowed_roles)

    def submit_report(
        self,
        *,
        caller: CallerContext,
        incident_id: str,
        raw_body: bytes,
        content_type: str | None,
    ) -> tuple[int, dict[str, Any]]:
        if not content_type or content_type.split(";")[0].strip().lower() != "application/json":
            raise CloudAPIError(
                415, "unsupported_media_type", "Content-Type must be application/json."
            )
        if len(raw_body) > REPLAY_REPORT_POST_MAX_BYTES:
            raise CloudAPIError(413, "payload_too_large", "Replay report exceeds 8,192 bytes.")
        if not UUID4_RE.fullmatch(incident_id):
            raise CloudAPIError(404, "incident_not_found", "Incident not found.")

        try:
            obj = parse_strict_json(
                raw_body,
                max_bytes=REPLAY_REPORT_POST_MAX_BYTES,
                max_depth=4,
                max_entries=128,
                reject_floats=True,
            )
        except StrictJSONError as exc:
            raise CloudAPIError(422, "invalid_submission", "Malformed replay report JSON.") from exc

        if not isinstance(obj, dict) or set(obj.keys()) != _EXACT_REPORT_KEYS:
            raise CloudAPIError(
                422,
                "invalid_submission",
                "Replay report fields must match exact schema (no provenance override).",
            )

        replay_id = obj["replay_id"]
        env_sha = obj["envelope_sha256"]
        img_digest = obj["image_digest"]
        result_str = obj["result"]
        succ = obj["successful_runs"]
        total = obj["total_runs"]
        method_str = obj["verification_method"]
        duration_ms = obj["duration_ms"]

        if not isinstance(replay_id, str) or not UUID4_RE.fullmatch(replay_id):
            raise CloudAPIError(422, "invalid_submission", "Invalid replay_id.")
        if not isinstance(env_sha, str) or not SHA256_RE.fullmatch(env_sha):
            raise CloudAPIError(422, "invalid_submission", "Invalid envelope_sha256.")
        if not isinstance(img_digest, str) or not IMAGE_DIGEST_RE.fullmatch(img_digest):
            raise CloudAPIError(422, "invalid_submission", "Invalid image_digest.")
        if not (is_exact_int(succ) and is_exact_int(total) and 0 <= succ <= total <= 5):
            raise CloudAPIError(422, "invalid_submission", "Invalid run counters (0 <= s <= t <= 5).")
        if not is_exact_int(duration_ms) or not (0 <= duration_ms <= 120_000):
            raise CloudAPIError(422, "invalid_submission", "Invalid duration_ms (0..120000).")
        try:
            res_enum = CloudReportResult(result_str)
            method_enum = VerificationMethod(method_str)
        except ValueError as exc:
            raise CloudAPIError(422, "invalid_submission", "Invalid result or method.") from exc

        if res_enum == CloudReportResult.SAME_FAILURE_VERIFIED:
            if method_enum != VerificationMethod.REGISTERED_PREDICATE or succ != 5 or total != 5:
                raise CloudAPIError(
                    422,
                    "invalid_submission",
                    "same_failure_verified requires registered_predicate and 5/5 runs.",
                )

        now_dt = self.clock.now()
        now_epoch = int(now_dt.timestamp())
        inc = self.metadata.get_item(f"INCIDENT#{incident_id}", "META")
        if inc is None:
            raise CloudAPIError(404, "incident_not_found", "Incident not found.")
        app_id = str(inc["app_id"])
        if not self._authorize_reporter(caller, app_id):
            raise CloudAPIError(403, "forbidden", "Caller cannot submit reports for application.")
        if (
            inc.get("status") != "AVAILABLE"
            or inc.get("revoked") is True
            or int(inc.get("expires_at", 0)) <= now_epoch
        ):
            raise CloudAPIError(404, "incident_not_found", "Incident not found.")
        if env_sha != inc.get("envelope_sha256"):
            raise CloudAPIError(
                422, "invalid_submission", "envelope_sha256 does not match incident envelope."
            )
        build_item = self.metadata.get_item(f"APP#{app_id}", f"BUILD#{img_digest}")
        if build_item is None or build_item.get("status") != "active":
            raise CloudAPIError(
                422, "privacy_policy_rejected", "Reported image_digest is not active."
            )

        req_sha = sha256_hex(canonical_json_bytes(obj))
        report_item: dict[str, Any] = {
            "PK": f"INCIDENT#{incident_id}",
            "SK": f"REPLAY#{replay_id}",
            "entity_type": "replay_report",
            "incident_id": incident_id,
            "replay_id": replay_id,
            "app_id": app_id,
            "envelope_sha256": env_sha,
            "image_digest": img_digest,
            "result": res_enum.value,
            "successful_runs": succ,
            "total_runs": total,
            "verification_method": method_enum.value,
            "duration_ms": duration_ms,
            # Server-enforced provenance (INV-12 / Doc 19 §9.2):
            "verification_source": "laptop_self_attested",
            "independently_verified_by_aws": False,
            "reported_at": format_utc_fractional(now_dt),
            "expires_at": int(inc["expires_at"]),
            "report_request_sha256": req_sha,
        }

        ok = self.metadata.transact_put_replay_report(
            incident_id=incident_id,
            replay_id=replay_id,
            now_epoch=now_epoch,
            max_reports=MAX_REPLAY_REPORTS_PER_INCIDENT,
            report_item=report_item,
        )
        if ok:
            return 201, self._public_report(report_item)

        # Transaction failed — re-read authoritative report & incident (reauthorizing receipt).
        existing_report = self.metadata.get_item(f"INCIDENT#{incident_id}", f"REPLAY#{replay_id}")
        if existing_report is not None:
            if existing_report.get("report_request_sha256") == req_sha:
                return 200, self._public_report(existing_report)
            raise CloudAPIError(
                409,
                "replay_id_conflict",
                "replay_id already recorded with different report content.",
            )
        refreshed = self.metadata.get_item(f"INCIDENT#{incident_id}", "META")
        if refreshed is not None and int(refreshed.get("replay_count", 0)) >= MAX_REPLAY_REPORTS_PER_INCIDENT:
            raise CloudAPIError(
                429,
                "report_limit_reached",
                "Maximum 100 replay reports reached for this incident.",
                retryable=False,
            )
        raise CloudAPIError(404, "incident_not_found", "Incident is no longer available.")

    @staticmethod
    def _public_report(item: dict[str, Any]) -> dict[str, Any]:
        return {
            "incident_id": item["incident_id"],
            "replay_id": item["replay_id"],
            "envelope_sha256": item["envelope_sha256"],
            "image_digest": item["image_digest"],
            "result": item["result"],
            "successful_runs": item["successful_runs"],
            "total_runs": item["total_runs"],
            "verification_method": item["verification_method"],
            "duration_ms": item["duration_ms"],
            "verification_source": "laptop_self_attested",
            "independently_verified_by_aws": False,
            "reported_at": item["reported_at"],
            "expires_at": item["expires_at"],
        }
