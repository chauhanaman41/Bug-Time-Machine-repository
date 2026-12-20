"""Versioned Software Parameter Dictionary (SRPD) registry and demo definition (Doc 09)."""

from __future__ import annotations

from typing import Any

from btm.contracts.common import (
    IDENT_RE,
    IMAGE_DIGEST_RE,
    VERSION_RE,
    EventType,
)
from btm.contracts.events import (
    SEMANTIC_TYPES,
    EventRule,
    OperationDef,
    ParameterDef,
    ParameterDictionary,
)
from btm.contracts.limits import (
    EP_L08_MAX_DICTIONARY_BYTES,
    EP_L08_MAX_OPERATIONS,
    EP_L08_MAX_PARAMETERS,
    UINT32_MAX,
)
from btm.errors import PrivacyError, SafeErrorCode
from btm.strict_json import canonical_json_bytes, is_exact_int

DEMO_IMAGE_DIGEST = "sha256:" + ("1" * 64)

INTEGER_BUCKET_CODES: dict[int, str] = {
    0: "int_neg_overflow",
    1: "int_neg_101_1000",
    2: "int_neg_11_100",
    3: "int_neg_1_10",
    4: "int_zero",
    5: "int_pos_1_10",
    6: "int_pos_11_100",
    7: "int_pos_101_1000",
    8: "int_pos_overflow",
}

STRING_LENGTH_BUCKET_CODES: dict[int, str] = {
    0: "str_empty",
    1: "str_len_1_8",
    2: "str_len_9_32",
    3: "str_len_33_128",
    4: "str_len_129_256",
    5: "str_overflow",
}

ARRAY_LENGTH_BUCKET_CODES: dict[int, str] = {
    0: "array_empty",
    1: "array_len_1_4",
    2: "array_len_5_16",
    3: "array_len_17_64",
    4: "array_overflow",
}

EXCEPTION_CLASS_CODES: dict[int, str] = {
    0: "unknown_exception",
    1: "exc_arithmetic",
    2: "exc_dependency_timeout",
    3: "exc_state_null",
    4: "exc_state_missing",
    5: "exc_validation",
    6: "exc_different_boundary",
}

EXCEPTION_CODE_NAMES: dict[int, str] = {
    1: "exc_arithmetic",
    2: "exc_dependency_timeout",
    3: "exc_state_null",
    4: "exc_state_missing",
    5: "exc_validation",
    6: "exc_different_boundary",
    0: "unknown_exception",
}

DEPENDENCY_OUTCOME_CODES: dict[int, str] = {
    0: "ok",
    1: "timeout",
    2: "transient_error",
    3: "rejected",
    4: "unavailable",
}

STATE_ROW_CODES: dict[int, str] = {
    0: "absent",
    1: "present",
}

BOOLEAN_CODES: dict[int, str] = {
    0: "false",
    1: "true",
}


def serialize_dictionary(srpd: ParameterDictionary) -> bytes:
    """Serialize SRPD deterministically for hashing and EP-L08 size enforcement."""
    payload: dict[str, Any] = {
        "app_id": srpd.app_id,
        "build_digest": srpd.build_digest,
        "codec_compatibility": list(srpd.codec_compatibility),
        "dictionary_id": srpd.dictionary_id,
        "dictionary_version": srpd.dictionary_version,
        "event_rules": {
            str(k): {
                "allow_empty_features": v.allow_empty_features,
                "allow_zero_correlation": v.allow_zero_correlation,
                "allow_zero_operation": v.allow_zero_operation,
                "event_type": v.event_type,
            }
            for k, v in sorted(srpd.event_rules.items())
        },
        "operations": [
            {"id": op.id, "name": op.name}
            for op in sorted(srpd.operations.values(), key=lambda x: x.id)
        ],
        "parameters": [
            {
                "codes": {str(ck): cv for ck, cv in sorted(p.codes.items())},
                "freshness_ms": p.freshness_ms,
                "id": p.id,
                "name": p.name,
                "privacy_category": p.privacy_category,
                "semantic_type": p.semantic_type,
                "strategy_ref": p.strategy_ref,
                "unit": p.unit,
            }
            for p in sorted(srpd.parameters.values(), key=lambda x: x.id)
        ],
        "policy_version": srpd.policy_version,
        "profile_version": srpd.profile_version,
        "schema_slot": srpd.schema_slot,
    }
    encoded = canonical_json_bytes(payload)
    if len(encoded) > EP_L08_MAX_DICTIONARY_BYTES:
        raise PrivacyError(
            SafeErrorCode.PRIVACY_POLICY_REJECTED,
            "SRPD serialized size exceeds EP-L08 limit.",
        )
    return encoded


def validate_dictionary(srpd: ParameterDictionary) -> None:
    """Validate EP-L08 bounds and structural invariants on an SRPD."""
    if srpd.dictionary_version != 1:
        raise PrivacyError(SafeErrorCode.PRIVACY_POLICY_REJECTED, "Unsupported SRPD version.")
    for ident in (srpd.dictionary_id, srpd.app_id):
        if not IDENT_RE.fullmatch(ident):
            raise PrivacyError(SafeErrorCode.PRIVACY_POLICY_REJECTED, "Invalid SRPD identifier.")
    if not VERSION_RE.fullmatch(srpd.policy_version) or not VERSION_RE.fullmatch(
        srpd.profile_version
    ):
        raise PrivacyError(SafeErrorCode.PRIVACY_POLICY_REJECTED, "Invalid SRPD dotted version.")
    if not IMAGE_DIGEST_RE.fullmatch(srpd.build_digest):
        raise PrivacyError(SafeErrorCode.PRIVACY_POLICY_REJECTED, "Invalid SRPD build digest.")
    if not is_exact_int(srpd.schema_slot) or not (1 <= srpd.schema_slot <= 65535):
        raise PrivacyError(SafeErrorCode.PRIVACY_POLICY_REJECTED, "Invalid SRPD schema slot.")
    if len(srpd.operations) > EP_L08_MAX_OPERATIONS:
        raise PrivacyError(SafeErrorCode.PRIVACY_POLICY_REJECTED, "Too many SRPD operations.")
    if len(srpd.parameters) > EP_L08_MAX_PARAMETERS:
        raise PrivacyError(SafeErrorCode.PRIVACY_POLICY_REJECTED, "Too many SRPD parameters.")
    for op_id, op in srpd.operations.items():
        if not is_exact_int(op_id) or not (1 <= op_id <= UINT32_MAX) or op_id != op.id:
            raise PrivacyError(SafeErrorCode.PRIVACY_POLICY_REJECTED, "Invalid SRPD operation ID.")
    for param_id, param in srpd.parameters.items():
        if (
            not is_exact_int(param_id)
            or not (1 <= param_id <= 65535)
            or param_id != param.id
            or param.semantic_type not in SEMANTIC_TYPES
        ):
            raise PrivacyError(SafeErrorCode.PRIVACY_POLICY_REJECTED, "Invalid SRPD parameter.")
        for code in param.codes:
            if not is_exact_int(code) or not (0 <= code <= UINT32_MAX):
                raise PrivacyError(SafeErrorCode.PRIVACY_POLICY_REJECTED, "Invalid SRPD code.")
    serialize_dictionary(srpd)


def build_demo_srpd(*, build_digest: str = DEMO_IMAGE_DIGEST) -> ParameterDictionary:
    """Return the reviewed fictional SRPD for `demo_orders`."""
    default_rules: dict[int, EventRule] = {
        int(EventType.OP_START): EventRule(int(EventType.OP_START), False, False, False),
        int(EventType.OP_END): EventRule(int(EventType.OP_END), False, False, True),
        int(EventType.FAILURE): EventRule(int(EventType.FAILURE), False, False, False),
        int(EventType.DEP_START): EventRule(int(EventType.DEP_START), False, False, True),
        int(EventType.DEP_RESULT): EventRule(int(EventType.DEP_RESULT), False, False, False),
        int(EventType.STATE_FACT): EventRule(int(EventType.STATE_FACT), False, False, False),
        int(EventType.EXPECTED_REJECTION): EventRule(
            int(EventType.EXPECTED_REJECTION), False, False, True
        ),
        int(EventType.RESOURCE): EventRule(int(EventType.RESOURCE), True, True, False),
        int(EventType.HEALTH): EventRule(int(EventType.HEALTH), True, True, True),
    }
    srpd = ParameterDictionary(
        dictionary_version=1,
        dictionary_id="demo_srpd",
        app_id="demo_orders",
        policy_version="1.0",
        profile_version="1.0",
        build_digest=build_digest,
        schema_slot=1,
        operations={
            12: OperationDef(12, "post_quote"),
            13: OperationDef(13, "post_reserve"),
            14: OperationDef(14, "get_profile"),
        },
        parameters={
            4: ParameterDef(
                4,
                "quantity",
                "integer_bucket",
                "count",
                dict(INTEGER_BUCKET_CODES),
                "structural",
                "integer_bucket_v1",
                60_000,
            ),
            5: ParameterDef(
                5,
                "exception_class",
                "enum_code",
                "code",
                dict(EXCEPTION_CLASS_CODES),
                "metadata_static",
                "registered_failure_v1",
                60_000,
            ),
            6: ParameterDef(
                6,
                "discount_cents",
                "integer_bucket",
                "cents",
                dict(INTEGER_BUCKET_CODES),
                "structural",
                "integer_bucket_v1",
                60_000,
            ),
            8: ParameterDef(
                8,
                "inventory_outcome",
                "enum_code",
                "status",
                dict(DEPENDENCY_OUTCOME_CODES),
                "dependency_status",
                "dependency_outcome_v1",
                60_000,
            ),
            9: ParameterDef(
                9,
                "include_region",
                "boolean",
                "flag",
                dict(BOOLEAN_CODES),
                "structural",
                "boolean_category_v1",
                60_000,
            ),
            10: ParameterDef(
                10,
                "profile_row_state",
                "presence",
                "flag",
                dict(STATE_ROW_CODES),
                "state_fact",
                "state_fact_v1",
                60_000,
            ),
            11: ParameterDef(
                11,
                "region_is_null",
                "boolean",
                "flag",
                dict(BOOLEAN_CODES),
                "state_fact",
                "state_fact_v1",
                60_000,
            ),
            12: ParameterDef(
                12,
                "resource_cpu_bucket",
                "resource_bucket",
                "pct",
                dict(INTEGER_BUCKET_CODES),
                "health_aggregate",
                "resource_bucket_v1",
                60_000,
            ),
        },
        event_rules=default_rules,
        codec_compatibility=("json-v1", "binary-128-exp"),
    )
    validate_dictionary(srpd)
    return srpd


def dictionary_sha256(srpd: ParameterDictionary) -> str:
    import hashlib

    return hashlib.sha256(serialize_dictionary(srpd)).hexdigest()


def srpd_to_dict(srpd: ParameterDictionary) -> dict[str, Any]:
    """Export SRPD to a strict JSON-serializable dictionary."""
    from btm.strict_json import parse_strict_json

    loaded: dict[str, Any] = parse_strict_json(
        serialize_dictionary(srpd),
        max_bytes=EP_L08_MAX_DICTIONARY_BYTES,
        max_depth=8,
        max_entries=4_096,
    )
    return loaded


def load_srpd_bytes(raw: bytes) -> ParameterDictionary:
    """Load and validate an arbitrary enrolled application's JSON SRPD (Doc 09 §5.1)."""
    from btm.strict_json import parse_strict_json

    data = parse_strict_json(
        raw,
        max_bytes=EP_L08_MAX_DICTIONARY_BYTES,
        max_depth=8,
        max_entries=4_096,
    )
    if not isinstance(data, dict):
        raise PrivacyError(SafeErrorCode.PRIVACY_POLICY_REJECTED, "SRPD must be JSON object.")
    ops: dict[int, OperationDef] = {}
    for entry in data.get("operations", []):
        oid = entry["id"]
        if not is_exact_int(oid):
            raise PrivacyError(SafeErrorCode.PRIVACY_POLICY_REJECTED, "Invalid op id.")
        ops[oid] = OperationDef(id=oid, name=str(entry["name"]))
    params: dict[int, ParameterDef] = {}
    for entry in data.get("parameters", []):
        pid = entry["id"]
        if not is_exact_int(pid):
            raise PrivacyError(SafeErrorCode.PRIVACY_POLICY_REJECTED, "Invalid param id.")
        codes = {int(k): str(v) for k, v in dict(entry["codes"]).items()}
        fresh = entry.get("freshness_ms")
        params[pid] = ParameterDef(
            id=pid,
            name=str(entry["name"]),
            semantic_type=str(entry["semantic_type"]),
            unit=str(entry["unit"]),
            codes=codes,
            privacy_category=str(entry["privacy_category"]),
            strategy_ref=str(entry["strategy_ref"]),
            freshness_ms=int(fresh) if fresh is not None else None,
        )
    rules: dict[int, EventRule] = {}
    for k, r in dict(data.get("event_rules", {})).items():
        ek = int(k)
        rules[ek] = EventRule(
            event_type=int(r["event_type"]),
            allow_zero_operation=bool(r["allow_zero_operation"]),
            allow_zero_correlation=bool(r["allow_zero_correlation"]),
            allow_empty_features=bool(r["allow_empty_features"]),
        )
    srpd = ParameterDictionary(
        dictionary_version=int(data["dictionary_version"]),
        dictionary_id=str(data["dictionary_id"]),
        app_id=str(data["app_id"]),
        policy_version=str(data["policy_version"]),
        profile_version=str(data["profile_version"]),
        build_digest=str(data["build_digest"]),
        schema_slot=int(data["schema_slot"]),
        operations=ops,
        parameters=params,
        event_rules=rules,
        codec_compatibility=tuple(str(x) for x in data.get("codec_compatibility", ("json-v1",))),
    )
    validate_dictionary(srpd)
    return srpd


def load_srpd_file(path: object) -> ParameterDictionary:
    from pathlib import Path

    p = Path(str(path))
    return load_srpd_bytes(p.read_bytes())


def load_srpds_dir(directory: object) -> dict[tuple[str, str], ParameterDictionary]:
    """Load all JSON SRPDs in a trusted directory keyed by `(app_id, dictionary_id)`."""
    from pathlib import Path

    root = Path(str(directory))
    registry: dict[tuple[str, str], ParameterDictionary] = {}
    if not root.is_dir():
        return registry
    for path in sorted(root.glob("*.json")):
        if path.is_symlink():
            continue
        srpd = load_srpd_file(path)
        registry[(srpd.app_id, srpd.dictionary_id)] = srpd
    return registry
