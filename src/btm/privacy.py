"""Default-deny privacy engine, approved extractors, Gates 1-4, and canary scanner (Doc 12)."""

from __future__ import annotations

import base64
import hashlib
import html
import json
import unicodedata
import urllib.parse
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from btm.contracts.common import (
    IDENT_RE,
    SENDER_ALLOWED_FEATURE_STATUSES,
    VERSION_RE,
    FeatureStatus,
)
from btm.contracts.events import EventUnit, FeatureTuple, ParameterDictionary
from btm.contracts.limits import (
    CAP13_L07_MAX_FEATURE_TUPLES,
    EP_L02_MAX_FEATURES_PER_OBSERVATION,
    EP_L07_MAX_INSPECTED_BYTES,
    EP_L07_MAX_INSPECTED_FIELDS,
    INCIDENT_POST_BODY_MAX_BYTES,
    UINT32_MAX,
)
from btm.contracts.policy import (
    APPROVED_EXTRACTORS,
    POLICY_CATEGORIES,
    ApprovedFieldSpec,
    OperationPolicy,
    PrivacyPolicy,
)
from btm.errors import PrivacyError, SafeErrorCode
from btm.strict_json import canonical_json_bytes, is_exact_int, parse_strict_json

_POLICY_TOP_KEYS = frozenset(
    {
        "policy_format_version",
        "policy_id",
        "policy_version",
        "app_id",
        "source_build_registry_ref",
        "srpd_id",
        "activation",
        "strict_default",
        "capture_mode",
        "unknown_field_action",
        "privacy_error_action",
        "limits",
        "operations",
    }
)
_OP_KEYS = frozenset(
    {
        "operation_id",
        "profile_ref",
        "approved_fields",
        "forbidden_fields",
        "allowed_feature_sets",
    }
)
_FIELD_KEYS = frozenset(
    {"schema_path", "parameter_id", "category", "extractor", "approval_ticket"}
)
_ZERO_HEX128 = "0" * 32


@dataclass(frozen=True)
class ApprovedFeature:
    parameter_id: int
    status: FeatureStatus
    code: int


@dataclass(frozen=True)
class ProjectedObservation:
    operation_id: int
    event_code: int
    features: tuple[ApprovedFeature, ...]
    incomplete: bool
    reason_code: str = "ok"


# --- Approved pure extractors (Doc 12 §5.3) ---


def extract_integer_bucket(value: Any) -> int:
    """Exact int (never bool) -> finite Doc 14 §6.1.2 bucket code."""
    if not is_exact_int(value):
        raise PrivacyError(SafeErrorCode.PRIVACY_POLICY_REJECTED, "Expected exact integer.")
    if value < -1000:
        return 0
    if value <= -101:
        return 1
    if value <= -11:
        return 2
    if value <= -1:
        return 3
    if value == 0:
        return 4
    if value <= 10:
        return 5
    if value <= 100:
        return 6
    if value <= 1000:
        return 7
    return 8


def extract_string_length_bucket(value: Any) -> int:
    """Exact str -> len() bucket only; never inspects or retains characters."""
    if type(value) is not str:
        raise PrivacyError(SafeErrorCode.PRIVACY_POLICY_REJECTED, "Expected exact string.")
    length = len(value)
    if length == 0:
        return 0
    if length <= 8:
        return 1
    if length <= 32:
        return 2
    if length <= 128:
        return 3
    if length <= 256:
        return 4
    return 5


def extract_array_length_bucket(value: Any) -> int:
    """Exact list/tuple -> len() bucket only; never traverses elements."""
    if type(value) not in (list, tuple):
        raise PrivacyError(SafeErrorCode.PRIVACY_POLICY_REJECTED, "Expected exact list or tuple.")
    length = len(value)
    if length == 0:
        return 0
    if length <= 4:
        return 1
    if length <= 16:
        return 2
    if length <= 64:
        return 3
    return 4


def extract_nullable(value: Any) -> int:
    """1 if None else 0 without inspecting non-null payload."""
    return 1 if value is None else 0


def extract_boolean_category(value: Any) -> int:
    if type(value) is not bool:
        raise PrivacyError(SafeErrorCode.PRIVACY_POLICY_REJECTED, "Expected exact bool.")
    return 1 if value else 0


def extract_public_enum(value: Any, allowed_codes: dict[Any, int]) -> int:
    """Map approved static enum value to finite code without stringifying unknown values."""
    if value in allowed_codes:
        return int(allowed_codes[value])
    raise PrivacyError(SafeErrorCode.PRIVACY_POLICY_REJECTED, "Unknown enum variant denied.")


def extract_registered_code(value: Any, allowed_codes: dict[int, str]) -> int:
    if not is_exact_int(value) or value not in allowed_codes:
        raise PrivacyError(SafeErrorCode.PRIVACY_POLICY_REJECTED, "Unregistered code denied.")
    return int(value)


def extract_registered_failure(
    exc: BaseException,
    exception_map: dict[type[BaseException], int],
    static_frame_ids: tuple[int, ...] = (),
) -> tuple[int, tuple[int, ...]]:
    """Map exception strictly by exact class identity and static frame IDs (never str/repr)."""
    code = exception_map.get(type(exc), 0)
    capped_frames = tuple(
        fid for fid in static_frame_ids[:8] if is_exact_int(fid) and 1 <= fid <= UINT32_MAX
    )
    return code, capped_frames


# --- Policy loading & compilation (Doc 12 §4) ---


def load_policy_bytes(raw: bytes) -> PrivacyPolicy:
    data = parse_strict_json(raw, max_bytes=65_536, max_depth=8, max_entries=2_048)
    if not isinstance(data, dict):
        raise PrivacyError(SafeErrorCode.PRIVACY_POLICY_REJECTED, "Policy must be JSON object.")
    return compile_policy(data)


def load_policy_file(path: Path) -> PrivacyPolicy:
    return load_policy_bytes(path.read_bytes())


def load_policies_dir(directory: Path) -> dict[tuple[str, str], PrivacyPolicy]:
    """Load all approved JSON policies in a trusted directory keyed by `(app_id, version)`."""
    registry: dict[tuple[str, str], PrivacyPolicy] = {}
    if not directory.is_dir():
        return registry
    for path in sorted(directory.glob("*.json")):
        if path.is_symlink():
            continue
        pol = load_policy_file(path)
        registry[(pol.app_id, pol.policy_version)] = pol
    return registry


def compile_policy(data: dict[str, Any]) -> PrivacyPolicy:
    """Validate and compile a default-deny policy dict. Unknown keys fail closed."""
    extra = set(data.keys()) - _POLICY_TOP_KEYS
    missing = _POLICY_TOP_KEYS - set(data.keys())
    if extra or missing:
        raise PrivacyError(
            SafeErrorCode.PRIVACY_POLICY_REJECTED,
            "Policy contains unknown or missing top-level keys.",
        )
    if data["policy_format_version"] != 1 or not is_exact_int(data["policy_format_version"]):
        raise PrivacyError(SafeErrorCode.PRIVACY_POLICY_REJECTED, "Unsupported policy version.")
    for key in ("policy_id", "app_id", "srpd_id"):
        if not isinstance(data[key], str) or not IDENT_RE.fullmatch(data[key]):
            raise PrivacyError(SafeErrorCode.PRIVACY_POLICY_REJECTED, "Invalid policy identifier.")
    if not isinstance(data["policy_version"], str) or not VERSION_RE.fullmatch(
        data["policy_version"]
    ):
        raise PrivacyError(
            SafeErrorCode.PRIVACY_POLICY_REJECTED, "Policy version must be dotted N.M."
        )
    if data["activation"] != "approved":
        raise PrivacyError(SafeErrorCode.PRIVACY_POLICY_REJECTED, "Policy is not approved.")
    if data["strict_default"] != "deny":
        raise PrivacyError(SafeErrorCode.PRIVACY_POLICY_REJECTED, "strict_default must be deny.")
    if data["capture_mode"] != "structural_only":
        raise PrivacyError(
            SafeErrorCode.PRIVACY_POLICY_REJECTED, "capture_mode must be structural_only."
        )
    if data["unknown_field_action"] != "omit":
        raise PrivacyError(
            SafeErrorCode.PRIVACY_POLICY_REJECTED, "unknown_field_action must be omit."
        )
    if data["privacy_error_action"] != "drop_observation":
        raise PrivacyError(
            SafeErrorCode.PRIVACY_POLICY_REJECTED,
            "privacy_error_action must be drop_observation.",
        )
    raw_ops = data["operations"]
    if not isinstance(raw_ops, list) or not raw_ops:
        raise PrivacyError(SafeErrorCode.PRIVACY_POLICY_REJECTED, "Policy operations required.")

    operations: dict[int, OperationPolicy] = {}
    for op_raw in raw_ops:
        if not isinstance(op_raw, dict):
            raise PrivacyError(SafeErrorCode.PRIVACY_POLICY_REJECTED, "Operation must be object.")
        if set(op_raw.keys()) != _OP_KEYS:
            raise PrivacyError(
                SafeErrorCode.PRIVACY_POLICY_REJECTED, "Invalid operation policy keys."
            )
        op_id = op_raw["operation_id"]
        if not is_exact_int(op_id) or not (1 <= op_id <= UINT32_MAX):
            raise PrivacyError(SafeErrorCode.PRIVACY_POLICY_REJECTED, "Invalid operation ID.")
        if op_id in operations:
            raise PrivacyError(SafeErrorCode.PRIVACY_POLICY_REJECTED, "Duplicate operation ID.")
        profile_ref = op_raw["profile_ref"]
        if not isinstance(profile_ref, str) or not IDENT_RE.fullmatch(profile_ref):
            raise PrivacyError(SafeErrorCode.PRIVACY_POLICY_REJECTED, "Invalid profile ref.")

        approved_fields: list[ApprovedFieldSpec] = []
        seen_params: set[int] = set()
        raw_fields = op_raw["approved_fields"]
        if not isinstance(raw_fields, list) or len(raw_fields) > EP_L07_MAX_INSPECTED_FIELDS:
            raise PrivacyError(SafeErrorCode.PRIVACY_POLICY_REJECTED, "Invalid approved_fields.")
        for f_raw in raw_fields:
            if not isinstance(f_raw, dict) or set(f_raw.keys()) != _FIELD_KEYS:
                raise PrivacyError(
                    SafeErrorCode.PRIVACY_POLICY_REJECTED, "Invalid approved field entry."
                )
            cat = f_raw["category"]
            ext = f_raw["extractor"]
            pid = f_raw["parameter_id"]
            ticket = f_raw["approval_ticket"]
            if cat not in POLICY_CATEGORIES or cat == "deny":
                raise PrivacyError(SafeErrorCode.PRIVACY_POLICY_REJECTED, "Disallowed category.")
            if ext not in APPROVED_EXTRACTORS:
                raise PrivacyError(SafeErrorCode.PRIVACY_POLICY_REJECTED, "Unapproved extractor.")
            if not is_exact_int(pid) or not (1 <= pid <= 65535) or pid in seen_params:
                raise PrivacyError(SafeErrorCode.PRIVACY_POLICY_REJECTED, "Invalid parameter_id.")
            if not isinstance(ticket, str) or not ticket.strip():
                raise PrivacyError(SafeErrorCode.PRIVACY_POLICY_REJECTED, "Approval ticket required.")
            ticket_upper = ticket.upper()
            if any(tok in ticket_upper for tok in ("PENDING", "DRAFT", "TODO", "TBD")):
                raise PrivacyError(
                    SafeErrorCode.PRIVACY_POLICY_REJECTED,
                    "Policy contains pending or draft approval ticket.",
                )
            seen_params.add(pid)
            approved_fields.append(
                ApprovedFieldSpec(
                    schema_path=str(f_raw["schema_path"]),
                    parameter_id=pid,
                    category=cat,
                    extractor=ext,
                    approval_ticket=ticket,
                )
            )
        forbidden = frozenset(str(x) for x in op_raw["forbidden_fields"])
        allowed_sets_raw = op_raw["allowed_feature_sets"]
        if not isinstance(allowed_sets_raw, list):
            raise PrivacyError(
                SafeErrorCode.PRIVACY_POLICY_REJECTED, "allowed_feature_sets must be list."
            )
        allowed_sets: set[frozenset[int]] = set()
        for combo in allowed_sets_raw:
            if not isinstance(combo, list) or not combo:
                raise PrivacyError(SafeErrorCode.PRIVACY_POLICY_REJECTED, "Invalid feature set.")
            members: set[int] = set()
            for m in combo:
                if not is_exact_int(m) or m not in seen_params:
                    raise PrivacyError(
                        SafeErrorCode.PRIVACY_POLICY_REJECTED,
                        "allowed_feature_sets references unapproved parameter.",
                    )
                members.add(m)
            allowed_sets.add(frozenset(members))

        operations[op_id] = OperationPolicy(
            operation_id=op_id,
            profile_ref=profile_ref,
            approved_fields=tuple(approved_fields),
            forbidden_fields=forbidden,
            allowed_feature_sets=frozenset(allowed_sets),
        )

    digest = hashlib.sha256(canonical_json_bytes(data)).hexdigest()
    return PrivacyPolicy(
        policy_format_version=1,
        policy_id=data["policy_id"],
        policy_version=data["policy_version"],
        app_id=data["app_id"],
        source_build_registry_ref=str(data["source_build_registry_ref"]),
        srpd_id=data["srpd_id"],
        activation="approved",
        strict_default="deny",
        capture_mode="structural_only",
        unknown_field_action="omit",
        privacy_error_action="drop_observation",
        operations=operations,
        digest_sha256=digest,
    )


def validate_policy_draft_bytes(raw: bytes) -> dict[str, Any]:
    """Structurally validate an unapproved DRAFT policy without returning an active PrivacyPolicy.

    Drafts must declare ``activation == "draft"`` and cannot be loaded into active enrollment.
    """
    data = parse_strict_json(raw, max_bytes=65_536, max_depth=8, max_entries=2_048)
    if not isinstance(data, dict):
        raise PrivacyError(SafeErrorCode.PRIVACY_POLICY_REJECTED, "Draft policy must be JSON object.")
    if data.get("activation") != "draft":
        raise PrivacyError(
            SafeErrorCode.PRIVACY_POLICY_REJECTED,
            "Draft policy must declare activation='draft'.",
        )
    # Reuse strict schema validation using a synthetic copy marked approved only for structure.
    probe = dict(data)
    probe["activation"] = "approved"
    probe_ops: list[dict[str, Any]] = []
    raw_ops = data.get("operations")
    if not isinstance(raw_ops, list) or not raw_ops:
        raise PrivacyError(SafeErrorCode.PRIVACY_POLICY_REJECTED, "Draft operations required.")
    for idx, op in enumerate(raw_ops):
        if not isinstance(op, dict):
            raise PrivacyError(SafeErrorCode.PRIVACY_POLICY_REJECTED, "Operation must be object.")
        op_copy = dict(op)
        raw_fields = op.get("approved_fields")
        if isinstance(raw_fields, list):
            fields_copy = []
            for fidx, fld in enumerate(raw_fields):
                if isinstance(fld, dict):
                    fc = dict(fld)
                    fc["approval_ticket"] = f"STRUCTURAL-CHECK-{idx}-{fidx}"
                    fields_copy.append(fc)
                else:
                    fields_copy.append(fld)
            op_copy["approved_fields"] = fields_copy
        probe_ops.append(op_copy)
    probe["operations"] = probe_ops
    _ = compile_policy(probe)
    return {
        "app_id": str(data["app_id"]),
        "policy_id": str(data["policy_id"]),
        "activation": "draft",
        "digest_sha256": hashlib.sha256(canonical_json_bytes(data)).hexdigest(),
        "operation_count": len(raw_ops),
    }


def validate_policy_draft_file(path: Path) -> dict[str, Any]:
    return validate_policy_draft_bytes(path.read_bytes())


def validate_policy_binding(policy: PrivacyPolicy, srpd: ParameterDictionary) -> None:
    """Ensure policy and SRPD agree on app/policy/dictionary and parameter definitions."""
    if policy.app_id != srpd.app_id:
        raise PrivacyError(SafeErrorCode.PRIVACY_POLICY_REJECTED, "Policy/SRPD app mismatch.")
    if policy.srpd_id != srpd.dictionary_id:
        raise PrivacyError(
            SafeErrorCode.PRIVACY_POLICY_REJECTED, "Policy/SRPD dictionary ID mismatch."
        )
    if policy.policy_version != srpd.policy_version:
        raise PrivacyError(SafeErrorCode.PRIVACY_POLICY_REJECTED, "Policy/SRPD version mismatch.")
    for op_id, op_pol in policy.operations.items():
        if op_id not in srpd.operations:
            raise PrivacyError(
                SafeErrorCode.PRIVACY_POLICY_REJECTED, "Policy operation missing from SRPD."
            )
        for field in op_pol.approved_fields:
            if field.parameter_id not in srpd.parameters:
                raise PrivacyError(
                    SafeErrorCode.PRIVACY_POLICY_REJECTED, "Policy parameter missing from SRPD."
                )


def _check_feature_combination(
    op_policy: OperationPolicy,
    parameter_ids: list[int] | tuple[int, ...],
) -> None:
    if not parameter_ids:
        return
    present = frozenset(parameter_ids)
    if present not in op_policy.allowed_feature_sets:
        raise PrivacyError(
            SafeErrorCode.PRIVACY_COMBINATION_DENIED,
            "Feature combination is not approved by policy.",
        )


def _validate_tuples(
    tuples: list[Any] | tuple[FeatureTuple, ...],
    srpd: ParameterDictionary,
    *,
    sender_only: bool,
) -> list[int]:
    if len(tuples) > EP_L02_MAX_FEATURES_PER_OBSERVATION:
        raise PrivacyError(SafeErrorCode.PRIVACY_POLICY_REJECTED, "Too many feature tuples.")
    param_ids: list[int] = []
    prev_pid = 0
    for item in tuples:
        if isinstance(item, FeatureTuple):
            pid, status_int, code = item.parameter_id, int(item.status), item.code
        elif isinstance(item, (list, tuple)) and len(item) == 3:
            pid, status_int, code = item[0], item[1], item[2]
        else:
            raise PrivacyError(SafeErrorCode.PRIVACY_POLICY_REJECTED, "Malformed feature tuple.")
        if not (is_exact_int(pid) and is_exact_int(status_int) and is_exact_int(code)):
            raise PrivacyError(SafeErrorCode.PRIVACY_POLICY_REJECTED, "Tuple elements must be int.")
        if pid <= prev_pid or pid not in srpd.parameters:
            raise PrivacyError(
                SafeErrorCode.PRIVACY_POLICY_REJECTED,
                "Unknown or non-ascending parameter_id.",
            )
        prev_pid = pid
        if not (0 <= status_int <= 5):
            raise PrivacyError(SafeErrorCode.PRIVACY_POLICY_REJECTED, "Invalid feature status.")
        if sender_only and FeatureStatus(status_int) not in SENDER_ALLOWED_FEATURE_STATUSES:
            raise PrivacyError(
                SafeErrorCode.PRIVACY_POLICY_REJECTED, "Status not permitted from sender."
            )
        if status_int != int(FeatureStatus.OBSERVED):
            if code != 0:
                raise PrivacyError(
                    SafeErrorCode.PRIVACY_POLICY_REJECTED,
                    "Non-observed feature must use code=0.",
                )
        else:
            param_def = srpd.parameters[pid]
            if code not in param_def.codes:
                raise PrivacyError(
                    SafeErrorCode.PRIVACY_POLICY_REJECTED, "Unknown feature value code."
                )
        param_ids.append(pid)
    return param_ids


# --- Gate 1B: Independent recorder admission ---


def validate_event_gate_1b(
    unit: EventUnit,
    policy: PrivacyPolicy,
    srpd: ParameterDictionary,
) -> None:
    """Validate an incoming EventUnit against trusted policy and SRPD (Doc 12 §8)."""
    validate_policy_binding(policy, srpd)
    if unit.s != srpd.schema_slot:
        raise PrivacyError(SafeErrorCode.PRIVACY_POLICY_REJECTED, "SRPD schema slot mismatch.")
    rule = srpd.event_rules.get(int(unit.e))
    if rule is None:
        raise PrivacyError(SafeErrorCode.PRIVACY_POLICY_REJECTED, "Unregistered event type.")
    if unit.o == 0:
        if not rule.allow_zero_operation:
            raise PrivacyError(SafeErrorCode.PRIVACY_POLICY_REJECTED, "Operation ID required.")
    elif unit.o not in srpd.operations or unit.o not in policy.operations:
        raise PrivacyError(SafeErrorCode.PRIVACY_POLICY_REJECTED, "Operation not approved.")
    if unit.c == _ZERO_HEX128 and not rule.allow_zero_correlation:
        raise PrivacyError(SafeErrorCode.PRIVACY_POLICY_REJECTED, "Correlation ID required.")
    if not unit.p and not rule.allow_empty_features:
        raise PrivacyError(SafeErrorCode.PRIVACY_POLICY_REJECTED, "Empty features not permitted.")
    pids = _validate_tuples(unit.p, srpd, sender_only=True)
    if unit.o in policy.operations and pids:
        _check_feature_combination(policy.operations[unit.o], pids)


# --- Gate 2 & Gate 3: Incident / capsule privacy validation ---


def validate_capsule_privacy(
    capsule: dict[str, Any],
    policy: PrivacyPolicy,
    srpd: ParameterDictionary,
    *,
    gate_name: str = "gate2",
) -> None:
    """Validate capsule features, observations, and cross-event combinations (Doc 12 §§9-10)."""
    _ = gate_name
    validate_policy_binding(policy, srpd)
    build = capsule.get("build")
    if not isinstance(build, dict):
        raise PrivacyError(SafeErrorCode.PRIVACY_POLICY_REJECTED, "Missing build metadata.")
    if (
        build.get("app_id") != policy.app_id
        or build.get("policy_version") != policy.policy_version
        or build.get("dictionary_id") != srpd.dictionary_id
    ):
        raise PrivacyError(SafeErrorCode.PRIVACY_POLICY_REJECTED, "Capsule build/policy mismatch.")

    failure = capsule.get("failure")
    if not isinstance(failure, dict):
        raise PrivacyError(SafeErrorCode.PRIVACY_POLICY_REJECTED, "Missing failure descriptor.")
    op_id = failure.get("operation_id")
    if not is_exact_int(op_id) or op_id not in policy.operations:
        raise PrivacyError(
            SafeErrorCode.PRIVACY_POLICY_REJECTED, "Failure operation is not approved."
        )
    op_policy = policy.operations[op_id]

    observations = capsule.get("observations")
    if not isinstance(observations, list):
        raise PrivacyError(SafeErrorCode.PRIVACY_POLICY_REJECTED, "Observations must be list.")
    incident_param_ids: set[int] = set()
    for obs in observations:
        if not isinstance(obs, dict):
            raise PrivacyError(SafeErrorCode.PRIVACY_POLICY_REJECTED, "Invalid observation.")
        obs_op = obs.get("operation_id")
        raw_feats = obs.get("features")
        if not isinstance(raw_feats, list):
            raise PrivacyError(SafeErrorCode.PRIVACY_POLICY_REJECTED, "Invalid observation feats.")
        pids = _validate_tuples(raw_feats, srpd, sender_only=False)
        if is_exact_int(obs_op) and obs_op in policy.operations and pids:
            _check_feature_combination(policy.operations[obs_op], pids)
            if obs_op == op_id:
                incident_param_ids.update(pids)

    features = capsule.get("features")
    if not isinstance(features, dict):
        raise PrivacyError(SafeErrorCode.PRIVACY_POLICY_REJECTED, "Missing features object.")
    for bucket in ("input", "state", "environment"):
        raw_list = features.get(bucket)
        if not isinstance(raw_list, list) or len(raw_list) > CAP13_L07_MAX_FEATURE_TUPLES:
            raise PrivacyError(SafeErrorCode.PRIVACY_POLICY_REJECTED, "Invalid feature bucket.")
        pids = _validate_tuples(raw_list, srpd, sender_only=False)
        incident_param_ids.update(pids)

    # Check approved parameters for every emitted incident-level parameter ID.
    approved_for_op = {f.parameter_id for f in op_policy.approved_fields}
    if not incident_param_ids.issubset(approved_for_op):
        raise PrivacyError(
            SafeErrorCode.PRIVACY_POLICY_REJECTED,
            "Capsule contains parameter unapproved for operation.",
        )
    if incident_param_ids:
        _check_feature_combination(op_policy, sorted(incident_param_ids))


# --- Gate 4: Synthetic fixture / export validation ---


def validate_synthetic_fixture_privacy(
    fixture: dict[str, Any],
    *,
    allowed_input_keys: frozenset[str],
    forbidden_canaries: tuple[str, ...] = (),
) -> None:
    """Validate synthetic fixture is bounded, allowed-key-only, and canary-free (Doc 12 §11)."""
    if not isinstance(fixture, dict):
        raise PrivacyError(SafeErrorCode.PRIVACY_POLICY_REJECTED, "Fixture must be dict.")
    inp = fixture.get("input", {})
    if not isinstance(inp, dict):
        raise PrivacyError(SafeErrorCode.PRIVACY_POLICY_REJECTED, "Fixture input must be dict.")
    extra = set(inp.keys()) - allowed_input_keys
    if extra:
        raise PrivacyError(
            SafeErrorCode.PRIVACY_POLICY_REJECTED,
            "Fixture contains unapproved input keys.",
        )
    encoded = canonical_json_bytes(fixture, max_bytes=INCIDENT_POST_BODY_MAX_BYTES)
    if forbidden_canaries:
        hits = scan_for_canaries(encoded, forbidden_canaries)
        if hits:
            raise PrivacyError(
                SafeErrorCode.PRIVACY_CANARY_DETECTED,
                "Seeded canary detected in synthetic fixture.",
            )


def check_extraction_budget(inspected_fields: int, inspected_bytes: int) -> None:
    if inspected_fields > EP_L07_MAX_INSPECTED_FIELDS or inspected_bytes > EP_L07_MAX_INSPECTED_BYTES:
        raise PrivacyError(
            SafeErrorCode.PRIVACY_POLICY_REJECTED,
            "Extraction inspection budget EP-L07 exceeded.",
        )


# --- Canary scanner for tests across SURF-01..SURF-17 (Doc 12 §18.3) ---


def _canary_variants(canary: str) -> set[str]:
    norm_nfc = unicodedata.normalize("NFKC", canary)
    raw = canary.encode("utf-8")
    variants = {
        canary,
        canary.lower(),
        canary.upper(),
        norm_nfc,
        norm_nfc.lower(),
        urllib.parse.quote(canary, safe=""),
        urllib.parse.quote_plus(canary),
        html.escape(canary, quote=True),
        json.dumps(canary)[1:-1],
        base64.b64encode(raw).decode("ascii"),
        base64.b64encode(raw).decode("ascii").rstrip("="),
        raw.hex(),
        raw.hex().upper(),
        hashlib.sha256(raw).hexdigest(),
        hashlib.sha1(raw).hexdigest(),
        hashlib.md5(raw).hexdigest(),
    }
    if len(canary) >= 8:
        variants.add(canary[:8].lower())
        variants.add(canary[-8:].lower())
    return {v for v in variants if v}


def scan_for_canaries(surface: bytes | str, canaries: tuple[str, ...] | list[str]) -> list[str]:
    """Scan serialized bytes or text for 8 representation families of seeded fictional canaries.

    Returns index-based static tags (never echoing the canary value itself).
    """
    text = surface.decode("utf-8", errors="replace") if isinstance(surface, bytes) else surface
    lower_text = text.lower()
    norm_text = unicodedata.normalize("NFKC", text).lower()
    unquoted = urllib.parse.unquote_plus(text).lower()
    unescaped = html.unescape(text).lower()
    haystacks = (text, lower_text, norm_text, unquoted, unescaped)

    hits: list[str] = []
    for idx, canary in enumerate(canaries):
        if not canary:
            continue
        matched = False
        for variant in _canary_variants(canary):
            v_low = variant.lower()
            if any(variant in h or v_low in h for h in haystacks):
                matched = True
                break
        if matched:
            hits.append(f"canary_{idx}")
    return hits
