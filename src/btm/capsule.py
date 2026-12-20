"""Strict Capsule v1 validation, cloud-sync preflight, and attestation finalization (Doc 13, ADR-043)."""

from __future__ import annotations

import datetime as dt
from typing import Any

from btm.contracts.capsules import VerifiedEnvelope
from btm.contracts.common import (
    HEX128_RE,
    IDENT_RE,
    IMAGE_DIGEST_RE,
    ISOLATION_RESTRICTED_CONTAINER,
    PLATFORM_LINUX_AMD64,
    SHA256_RE,
    U64_POSITIVE_TEXT_RE,
    UUID4_RE,
    VERSION_RE,
    AttestationAuthority,
    CompletenessStatus,
    EvidenceLevel,
    EvidenceStatus,
    FailureKind,
    ReplayOutcome,
    RequiredFactRef,
    format_utc_whole_second,
    is_valid_utc_whole_second,
    parse_utc_timestamp,
)
from btm.contracts.limits import (
    ATTESTATION_GROWTH_MAX_BYTES,
    CAP13_L06_MAX_DEPENDENCY_CALLS,
    CAP13_L07_MAX_FEATURE_TUPLES,
    CAP13_L08_MAX_FRAME_IDS,
    CAPSULE_LOCAL_MAX_OBSERVATIONS,
    CAPSULE_MAX_DEPTH,
    CAPSULE_MAX_ENTRIES,
    EVIDENCE_CANONICAL_MAX_BYTES,
    FR_L01_HISTORY_SECONDS,
    INCIDENT_POST_BODY_MAX_BYTES,
    INCIDENT_RETENTION_SECONDS,
    JSON_MAX_CONTAINER_MEMBERS,
    SIGNED_PAYLOAD_MAX_BYTES,
    UINT32_MAX,
    UINT64_MAX,
)
from btm.errors import IntegrityError, SafeErrorCode, StrictJSONError
from btm.integrity import sha256_hex, verify_signed_envelope
from btm.strict_json import canonical_json_bytes, is_exact_int, parse_strict_json

_BASE_REQUIRED_KEYS = frozenset(
    {
        "schema_version",
        "artifact_kind",
        "incident_id",
        "capsule_id",
        "created_at",
        "build",
        "failure",
        "observations",
        "features",
        "completeness",
        "replay_requirements",
    }
)
_OPTIONAL_KEYS = frozenset({"parent", "synthetic_fixture", "verification", "attestation"})
_ALLOWED_TOP_KEYS = _BASE_REQUIRED_KEYS | _OPTIONAL_KEYS
_BUILD_KEYS = frozenset(
    {
        "app_id",
        "image_digest",
        "platform",
        "policy_version",
        "dictionary_id",
        "dictionary_sha256",
        "profile_id",
        "profile_version",
    }
)
_FAILURE_KEYS = frozenset({"kind", "operation_id", "exception_code", "phase", "frame_ids"})
_OBS_KEYS = frozenset(
    {
        "event_type",
        "producer_id",
        "source_epoch",
        "sequence",
        "correlation_id",
        "operation_id",
        "age_ms",
        "features",
    }
)
_DEP_KEYS = frozenset(
    {"dependency_id", "ordinal", "outcome_code", "retry_code", "duration_code"}
)
_FEATURES_KEYS = frozenset({"input", "state", "environment", "dependency_calls"})
_REQ_FACT_KEYS = frozenset({"ref", "status"})
_COMPLETENESS_KEYS = frozenset({"status", "required", "sequence_gaps_detected", "known_drops"})
_REQUIREMENTS_KEYS = frozenset(
    {"profile_id", "requires_state_fixture", "requires_dependency_mocks", "isolation_class"}
)
_PARENT_KEYS = frozenset({"capsule_id", "payload_sha256"})
_FIXTURE_KEYS = frozenset({"schema_ref", "input", "state", "dependencies"})
_VERIFICATION_KEYS = frozenset(
    {
        "result",
        "evidence_level",
        "attempts",
        "matching_runs",
        "total_runs",
        "predicate_id",
        "predicate_version",
        "image_digest",
        "verified_at",
    }
)
_ATTESTATION_REQUIRED_KEYS = frozenset(
    {"authority", "validator_version", "policy_version", "validated_at"}
)
_ATTESTATION_ALLOWED_KEYS = _ATTESTATION_REQUIRED_KEYS | frozenset({"submission_sha256"})


def _fail(msg: str, code: SafeErrorCode = SafeErrorCode.CAP_SCHEMA_INVALID) -> None:
    raise IntegrityError(code, msg)


def _check_uint(val: Any, min_val: int, max_val: int, label: str) -> None:
    if not is_exact_int(val) or not (min_val <= val <= max_val):
        _fail(f"Invalid integer field: {label}.")


def _check_regex(val: Any, pat: Any, label: str) -> None:
    if not isinstance(val, str) or not pat.fullmatch(val):
        _fail(f"Invalid string format: {label}.")


def _check_tuples(val: Any, label: str, *, cloud_sync: bool) -> None:
    if not isinstance(val, list) or len(val) > CAP13_L07_MAX_FEATURE_TUPLES:
        _fail(f"Invalid feature tuples: {label}.")
    if cloud_sync and len(val) > JSON_MAX_CONTAINER_MEMBERS:
        _fail("Container exceeds 256 members.", SafeErrorCode.CAP_MEMBERS_EXCEEDED)
    for item in val:
        if not isinstance(item, list) or len(item) != 3:
            _fail(f"Tuple must have 3 elements: {label}.")
        pid, st, code = item
        _check_uint(pid, 1, 65535, f"{label}.parameter_id")
        _check_uint(st, 0, 5, f"{label}.status")
        _check_uint(code, 0, UINT32_MAX, f"{label}.code")
        if st != 0 and code != 0:
            _fail(f"Non-observed tuple must use code=0: {label}.")


def _check_member_limits_recursive(root: Any, max_members: int) -> None:
    stack: list[Any] = [root]
    while stack:
        node = stack.pop()
        if isinstance(node, dict):
            if len(node) > max_members:
                _fail("Object exceeds 256 members.", SafeErrorCode.CAP_MEMBERS_EXCEEDED)
            stack.extend(node.values())
        elif isinstance(node, list):
            if len(node) > max_members:
                _fail("Array exceeds 256 members.", SafeErrorCode.CAP_MEMBERS_EXCEEDED)
            stack.extend(node)


def canonical_evidence_subobject_bytes(capsule: dict[str, Any]) -> bytes:
    """Serialize Doc 19 §5.3 canonical subobject (`observations`, `features`, `completeness`)."""
    sub = {
        "observations": capsule["observations"],
        "features": capsule["features"],
        "completeness": capsule["completeness"],
    }
    return canonical_json_bytes(sub)


def validate_capsule_schema(
    obj: Any,
    *,
    expected_kind: str | None = None,
    allow_attestation: bool = True,
    require_attestation: bool = False,
    expected_authority: AttestationAuthority | None = None,
    cloud_sync: bool = False,
) -> dict[str, Any]:
    """Validate Doc 13 `capsule-v1.schema.json` + semantic rules + ADR-043 cloud caps."""
    if not isinstance(obj, dict):
        _fail("Capsule must be a JSON object.")
    keys = set(obj.keys())
    if not _BASE_REQUIRED_KEYS.issubset(keys) or not keys.issubset(_ALLOWED_TOP_KEYS):
        _fail("Capsule top-level keys invalid.")
    if obj["schema_version"] != "1.0":
        _fail("Unsupported capsule schema_version.")
    kind = obj["artifact_kind"]
    if kind not in ("evidence", "reproduction"):
        _fail("Invalid artifact_kind.")
    if expected_kind is not None and kind != expected_kind:
        _fail("Unexpected artifact_kind.")

    _check_regex(obj["incident_id"], UUID4_RE, "incident_id")
    _check_regex(obj["capsule_id"], UUID4_RE, "capsule_id")
    if not isinstance(obj["created_at"], str) or not is_valid_utc_whole_second(obj["created_at"]):
        _fail("created_at must be valid UTC whole-second timestamp.")

    # build
    build = obj["build"]
    if not isinstance(build, dict) or set(build.keys()) != _BUILD_KEYS:
        _fail("Invalid build object.")
    _check_regex(build["app_id"], IDENT_RE, "build.app_id")
    _check_regex(build["image_digest"], IMAGE_DIGEST_RE, "build.image_digest")
    if build["platform"] != PLATFORM_LINUX_AMD64:
        _fail("Unsupported build.platform.")
    _check_regex(build["policy_version"], VERSION_RE, "build.policy_version")
    _check_regex(build["dictionary_id"], IDENT_RE, "build.dictionary_id")
    _check_regex(build["dictionary_sha256"], SHA256_RE, "build.dictionary_sha256")
    _check_regex(build["profile_id"], IDENT_RE, "build.profile_id")
    _check_regex(build["profile_version"], VERSION_RE, "build.profile_version")

    # failure
    failure = obj["failure"]
    if not isinstance(failure, dict) or set(failure.keys()) != _FAILURE_KEYS:
        _fail("Invalid failure object.")
    if failure["kind"] not in {k.value for k in FailureKind}:
        _fail("Invalid failure.kind.")
    _check_uint(failure["operation_id"], 0, UINT32_MAX, "failure.operation_id")
    _check_regex(failure["exception_code"], IDENT_RE, "failure.exception_code")
    _check_regex(failure["phase"], IDENT_RE, "failure.phase")
    fids = failure["frame_ids"]
    if not isinstance(fids, list) or len(fids) > CAP13_L08_MAX_FRAME_IDS:
        _fail("Invalid failure.frame_ids.")
    if len(set(fids)) != len(fids):
        _fail("failure.frame_ids must be unique.")
    for fid in fids:
        _check_uint(fid, 1, UINT32_MAX, "failure.frame_id")

    # observations
    obs_list = obj["observations"]
    if not isinstance(obs_list, list) or len(obs_list) > CAPSULE_LOCAL_MAX_OBSERVATIONS:
        _fail("Invalid observations array.")
    if cloud_sync and len(obs_list) > JSON_MAX_CONTAINER_MEMBERS:
        _fail("observations exceeds cloud 256-member cap.", SafeErrorCode.CAP_MEMBERS_EXCEEDED)
    for obs in obs_list:
        if not isinstance(obs, dict) or set(obs.keys()) != _OBS_KEYS:
            _fail("Invalid observation object.")
        _check_uint(obs["event_type"], 1, 9, "obs.event_type")
        _check_uint(obs["producer_id"], 1, UINT32_MAX, "obs.producer_id")
        _check_regex(obs["source_epoch"], HEX128_RE, "obs.source_epoch")
        _check_regex(obs["sequence"], U64_POSITIVE_TEXT_RE, "obs.sequence")
        if int(obs["sequence"]) > UINT64_MAX:
            _fail("obs.sequence overflows uint64.")
        _check_regex(obs["correlation_id"], HEX128_RE, "obs.correlation_id")
        _check_uint(obs["operation_id"], 0, UINT32_MAX, "obs.operation_id")
        _check_uint(obs["age_ms"], 0, FR_L01_HISTORY_SECONDS * 1_000, "obs.age_ms")
        _check_tuples(obs["features"], "obs.features", cloud_sync=cloud_sync)

    # features
    feats = obj["features"]
    if not isinstance(feats, dict) or set(feats.keys()) != _FEATURES_KEYS:
        _fail("Invalid features object.")
    for bucket in ("input", "state", "environment"):
        _check_tuples(feats[bucket], f"features.{bucket}", cloud_sync=cloud_sync)
    deps = feats["dependency_calls"]
    if not isinstance(deps, list) or len(deps) > CAP13_L06_MAX_DEPENDENCY_CALLS:
        _fail("Invalid dependency_calls array.")
    for dep in deps:
        if not isinstance(dep, dict) or set(dep.keys()) != _DEP_KEYS:
            _fail("Invalid dependency_call object.")
        _check_uint(dep["dependency_id"], 1, UINT32_MAX, "dep.dependency_id")
        _check_uint(dep["ordinal"], 1, CAP13_L06_MAX_DEPENDENCY_CALLS, "dep.ordinal")
        _check_uint(dep["outcome_code"], 0, UINT32_MAX, "dep.outcome_code")
        _check_uint(dep["retry_code"], 0, UINT32_MAX, "dep.retry_code")
        _check_uint(dep["duration_code"], 0, UINT32_MAX, "dep.duration_code")

    # completeness
    comp = obj["completeness"]
    if not isinstance(comp, dict) or set(comp.keys()) != _COMPLETENESS_KEYS:
        _fail("Invalid completeness object.")
    if comp["status"] not in {c.value for c in CompletenessStatus}:
        _fail("Invalid completeness.status.")
    req_facts = comp["required"]
    if not isinstance(req_facts, list) or len(req_facts) > CAP13_L07_MAX_FEATURE_TUPLES:
        _fail("Invalid completeness.required.")
    valid_refs = {r.value for r in RequiredFactRef}
    valid_statuses = {s.value for s in EvidenceStatus}
    for rf in req_facts:
        if not isinstance(rf, dict) or set(rf.keys()) != _REQ_FACT_KEYS:
            _fail("Invalid completeness.required entry.")
        if rf["ref"] not in valid_refs or rf["status"] not in valid_statuses:
            _fail("Invalid completeness ref/status.")
    if type(comp["sequence_gaps_detected"]) is not bool or type(comp["known_drops"]) is not bool:
        _fail("Completeness boolean flags must be exact bool.")

    # replay_requirements
    rr = obj["replay_requirements"]
    if not isinstance(rr, dict) or set(rr.keys()) != _REQUIREMENTS_KEYS:
        _fail("Invalid replay_requirements.")
    _check_regex(rr["profile_id"], IDENT_RE, "replay_requirements.profile_id")
    if (
        type(rr["requires_state_fixture"]) is not bool
        or type(rr["requires_dependency_mocks"]) is not bool
    ):
        _fail("replay_requirements booleans must be exact bool.")
    if rr["isolation_class"] != ISOLATION_RESTRICTED_CONTAINER:
        _fail("Unsupported isolation_class.")

    # Variant constraints
    if kind == "evidence":
        for forbidden in ("parent", "synthetic_fixture", "verification"):
            if forbidden in obj:
                _fail(f"evidence capsule cannot include {forbidden}.")
    else:
        for required_key in ("parent", "synthetic_fixture", "verification"):
            if required_key not in obj:
                _fail(f"reproduction capsule requires {required_key}.")
        parent = obj["parent"]
        if not isinstance(parent, dict) or set(parent.keys()) != _PARENT_KEYS:
            _fail("Invalid parent object.")
        _check_regex(parent["capsule_id"], UUID4_RE, "parent.capsule_id")
        _check_regex(parent["payload_sha256"], SHA256_RE, "parent.payload_sha256")
        fx = obj["synthetic_fixture"]
        if not isinstance(fx, dict) or set(fx.keys()) != _FIXTURE_KEYS:
            _fail("Invalid synthetic_fixture object.")
        _check_regex(fx["schema_ref"], IDENT_RE, "fixture.schema_ref")
        if not isinstance(fx["input"], dict) or len(fx["input"]) > 32:
            _fail("Invalid fixture.input.")
        for k in fx["input"]:
            _check_regex(k, IDENT_RE, "fixture.input key")
        if not isinstance(fx["state"], list) or len(fx["state"]) > 32:
            _fail("Invalid fixture.state.")
        if not isinstance(fx["dependencies"], list) or len(fx["dependencies"]) > 128:
            _fail("Invalid fixture.dependencies.")
        ver = obj["verification"]
        if not isinstance(ver, dict) or set(ver.keys()) != _VERIFICATION_KEYS:
            _fail("Invalid verification object.")
        if ver["result"] not in {r.value for r in ReplayOutcome}:
            _fail("Invalid verification.result.")
        if ver["evidence_level"] not in {e.value for e in EvidenceLevel}:
            _fail("Invalid verification.evidence_level.")
        _check_uint(ver["attempts"], 0, 100, "verification.attempts")
        _check_uint(ver["matching_runs"], 0, 5, "verification.matching_runs")
        _check_uint(ver["total_runs"], 0, 5, "verification.total_runs")
        if ver["matching_runs"] > ver["total_runs"]:
            _fail("matching_runs cannot exceed total_runs.")
        _check_regex(ver["predicate_id"], IDENT_RE, "verification.predicate_id")
        _check_regex(ver["predicate_version"], VERSION_RE, "verification.predicate_version")
        _check_regex(ver["image_digest"], IMAGE_DIGEST_RE, "verification.image_digest")
        if not isinstance(ver["verified_at"], str) or not is_valid_utc_whole_second(
            ver["verified_at"]
        ):
            _fail("Invalid verification.verified_at.")

    # Attestation rules
    if "attestation" in obj:
        if not allow_attestation:
            _fail("Uploader cannot supply attestation field.")
        att = obj["attestation"]
        if (
            not isinstance(att, dict)
            or not _ATTESTATION_REQUIRED_KEYS.issubset(att.keys())
            or not set(att.keys()).issubset(_ATTESTATION_ALLOWED_KEYS)
        ):
            _fail("Invalid attestation object.")
        try:
            att_auth = AttestationAuthority(att["authority"])
        except ValueError:
            _fail("Invalid attestation.authority.")
            raise AssertionError("unreachable")
        if expected_authority is not None and att_auth != expected_authority:
            _fail("Unexpected attestation authority.", SafeErrorCode.CAP_UNTRUSTED_KEY)
        _check_regex(att["validator_version"], VERSION_RE, "attestation.validator_version")
        _check_regex(att["policy_version"], VERSION_RE, "attestation.policy_version")
        if not isinstance(att["validated_at"], str) or not is_valid_utc_whole_second(
            att["validated_at"]
        ):
            _fail("Invalid attestation.validated_at.")
        if "submission_sha256" in att:
            _check_regex(att["submission_sha256"], SHA256_RE, "attestation.submission_sha256")
        if (
            kind == "evidence"
            and att_auth == AttestationAuthority.CLOUD_POLICY_VALIDATION
            and "submission_sha256" not in att
        ):
            _fail("Cloud evidence attestation requires submission_sha256.")
    elif require_attestation:
        _fail("Missing required attestation object.")

    if cloud_sync:
        _check_member_limits_recursive(obj, JSON_MAX_CONTAINER_MEMBERS)
        canonical_sub = canonical_evidence_subobject_bytes(obj)
        if len(canonical_sub) > EVIDENCE_CANONICAL_MAX_BYTES:
            _fail(
                "Canonical evidence subobject exceeds 245,760 bytes.",
                SafeErrorCode.CAP_TOO_LARGE,
            )

    result: dict[str, Any] = obj
    return result


def parse_unsigned_evidence_submission(
    raw: bytes,
    *,
    cloud_sync: bool = True,
) -> tuple[dict[str, Any], str]:
    """Parse exact raw unsigned evidence submission bytes (<= 262,144 B) and return hash."""
    try:
        obj = parse_strict_json(
            raw,
            max_bytes=INCIDENT_POST_BODY_MAX_BYTES,
            max_depth=CAPSULE_MAX_DEPTH,
            max_entries=CAPSULE_MAX_ENTRIES,
            max_members=JSON_MAX_CONTAINER_MEMBERS if cloud_sync else None,
        )
    except StrictJSONError as exc:
        raise IntegrityError(exc.code, exc.safe_message) from exc
    validate_capsule_schema(
        obj,
        expected_kind="evidence",
        allow_attestation=False,
        cloud_sync=cloud_sync,
    )
    result: dict[str, Any] = obj
    return result, sha256_hex(raw)


def finalize_evidence_with_attestation(
    submission_obj: dict[str, Any],
    *,
    raw_submission_len: int,
    submission_sha256: str,
    authority: AttestationAuthority,
    validator_version: str,
    policy_version: str,
    validated_at: dt.datetime,
) -> tuple[dict[str, Any], bytes]:
    """Attach server-controlled attestation and enforce 4,096 B growth and 266,240 B total."""
    finalized = dict(submission_obj)
    finalized["attestation"] = {
        "authority": authority.value,
        "validator_version": validator_version,
        "policy_version": policy_version,
        "validated_at": format_utc_whole_second(validated_at),
        "submission_sha256": submission_sha256,
    }
    encoded = canonical_json_bytes(finalized)
    if len(encoded) - raw_submission_len > ATTESTATION_GROWTH_MAX_BYTES:
        _fail("Attestation growth exceeds 4,096 bytes.", SafeErrorCode.CAP_TOO_LARGE)
    if len(encoded) > SIGNED_PAYLOAD_MAX_BYTES:
        _fail("Finalized payload exceeds 266,240 bytes.", SafeErrorCode.CAP_TOO_LARGE)
    return finalized, encoded


def parse_signed_capsule(
    envelope_bytes: bytes,
    *,
    pinned_keys: dict[str, bytes],
    allowed_authorities: frozenset[AttestationAuthority],
    revoked_key_ids: frozenset[str] = frozenset(),
    now_epoch: int | None = None,
    retention_seconds: int = INCIDENT_RETENTION_SECONDS,
) -> VerifiedEnvelope:
    """Verify signed envelope cryptographically, validate schema, and check offline expiry."""
    verified = verify_signed_envelope(
        envelope_bytes,
        pinned_keys=pinned_keys,
        allowed_authorities=allowed_authorities,
        revoked_key_ids=revoked_key_ids,
    )
    validate_capsule_schema(
        verified.payload,
        allow_attestation=True,
        require_attestation=True,
        expected_authority=verified.authority,
        cloud_sync=False,
    )
    if now_epoch is not None:
        validated_dt = parse_utc_timestamp(verified.payload["attestation"]["validated_at"])
        expiry_upper = int(validated_dt.timestamp()) + retention_seconds
        if now_epoch >= expiry_upper:
            _fail("Signed capsule exceeded offline retention bound.", SafeErrorCode.CAP_EXPIRED)
    return verified
