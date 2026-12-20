"""Startup-compiled bounded Pydantic v2 structural feature extractors (Doc 10 §7, Doc 12 §7)."""

from __future__ import annotations

import enum
from dataclasses import dataclass
from typing import Any

from btm.contracts.common import EventType, FeatureStatus
from btm.contracts.events import ParameterDictionary
from btm.contracts.limits import EP_L07_MAX_INSPECTED_BYTES, EP_L07_MAX_INSPECTED_FIELDS
from btm.contracts.policy import ApprovedFieldSpec, OperationPolicy, PrivacyPolicy
from btm.errors import PrivacyError, SafeErrorCode
from btm.privacy import (
    ApprovedFeature,
    ProjectedObservation,
    extract_array_length_bucket,
    extract_boolean_category,
    extract_integer_bucket,
    extract_nullable,
    extract_public_enum,
    extract_string_length_bucket,
    validate_policy_binding,
)


@dataclass(frozen=True)
class CompiledFieldExtractor:
    field_name: str
    parameter_id: int
    extractor_name: str
    allowed_enum_codes: dict[str, int] | None = None


@dataclass(frozen=True)
class CompiledOperationPlan:
    operation_id: int
    exact_model_class: type[Any]
    fields: tuple[CompiledFieldExtractor, ...]
    allowed_feature_sets: frozenset[frozenset[int]]
    policy_version: str
    dictionary_id: str


def compile_operation_plan(
    *,
    operation_id: int,
    model_class: type[Any],
    policy: PrivacyPolicy,
    srpd: ParameterDictionary,
) -> CompiledOperationPlan:
    """Compile a static default-deny extractor plan once at startup.

    Refuses unapproved fields, non-exact dynamic hooks, and missing SRPD entries.
    """
    validate_policy_binding(policy, srpd)
    op_policy: OperationPolicy | None = policy.operations.get(operation_id)
    if op_policy is None:
        raise PrivacyError(
            SafeErrorCode.PRIVACY_POLICY_REJECTED,
            "Operation is not approved in privacy policy.",
        )
    # Only inspect model_fields metadata on Pydantic BaseModel subclasses, never instances.
    model_fields = getattr(model_class, "model_fields", None)
    if not isinstance(model_fields, dict):
        raise PrivacyError(
            SafeErrorCode.PRIVACY_POLICY_REJECTED,
            "Model class must expose static Pydantic model_fields.",
        )

    compiled: list[CompiledFieldExtractor] = []
    for spec in op_policy.approved_fields:
        if spec.category not in ("structural", "public_enum"):
            continue
        if "." in spec.schema_path:
            raise PrivacyError(
                SafeErrorCode.PRIVACY_POLICY_REJECTED,
                "Nested schema paths require explicit adapter.",
            )
        if spec.schema_path not in model_fields:
            raise PrivacyError(
                SafeErrorCode.PRIVACY_POLICY_REJECTED,
                "Approved field missing from registered model.",
            )
        if spec.schema_path in op_policy.forbidden_fields:
            raise PrivacyError(
                SafeErrorCode.PRIVACY_POLICY_REJECTED,
                "Field cannot be both approved and forbidden.",
            )
        allowed_enum_codes: dict[str, int] | None = None
        if spec.extractor == "public_enum_v1":
            pdef = srpd.parameters.get(spec.parameter_id)
            if pdef is None or not pdef.codes:
                raise PrivacyError(
                    SafeErrorCode.PRIVACY_POLICY_REJECTED,
                    "Enum extractor requires populated SRPD codes.",
                )
            allowed_enum_codes = {label: int(code) for code, label in pdef.codes.items()}
        compiled.append(
            CompiledFieldExtractor(
                field_name=spec.schema_path,
                parameter_id=spec.parameter_id,
                extractor_name=spec.extractor,
                allowed_enum_codes=allowed_enum_codes,
            )
        )

    if len(compiled) > EP_L07_MAX_INSPECTED_FIELDS:
        raise PrivacyError(
            SafeErrorCode.PRIVACY_POLICY_REJECTED,
            "Compiled field count exceeds EP-L07.",
        )
    # Sort strictly ascending by parameter_id for Doc 09 wire compliance.
    compiled.sort(key=lambda item: item.parameter_id)
    return CompiledOperationPlan(
        operation_id=operation_id,
        exact_model_class=model_class,
        fields=tuple(compiled),
        allowed_feature_sets=op_policy.allowed_feature_sets,
        policy_version=policy.policy_version,
        dictionary_id=srpd.dictionary_id,
    )


def _apply_extractor(
    extractor_name: str,
    value: Any,
    *,
    allowed_enum_codes: dict[str, int] | None = None,
) -> int:
    if extractor_name == "integer_bucket_v1":
        return extract_integer_bucket(value)
    if extractor_name == "string_length_bucket_v1":
        return extract_string_length_bucket(value)
    if extractor_name == "list_length_bucket_v1":
        return extract_array_length_bucket(value)
    if extractor_name == "nullable_v1":
        return extract_nullable(value)
    if extractor_name == "boolean_category_v1":
        return extract_boolean_category(value)
    if extractor_name == "public_enum_v1":
        if allowed_enum_codes is None:
            raise PrivacyError(
                SafeErrorCode.PRIVACY_POLICY_REJECTED,
                "Missing enum code map for public_enum_v1.",
            )
        if type(value) is str:
            return extract_public_enum(value, allowed_enum_codes)
        if isinstance(value, enum.Enum) and type(value.value) is str:
            return extract_public_enum(value.value, allowed_enum_codes)
        raise PrivacyError(
            SafeErrorCode.PRIVACY_POLICY_REJECTED,
            "Non-enum value denied for public_enum_v1.",
        )
    raise PrivacyError(
        SafeErrorCode.PRIVACY_POLICY_REJECTED,
        "Unsupported runtime field extractor.",
    )


def _estimate_value_bytes(value: Any) -> int:
    if value is None or type(value) is bool:
        return 1
    if type(value) is int:
        return max(1, (value.bit_length() + 7) // 8)
    if type(value) is str:
        return len(value)
    if isinstance(value, enum.Enum) and type(value.value) is str:
        return len(value.value)
    if type(value) in (list, tuple):
        return len(value)
    return EP_L07_MAX_INSPECTED_BYTES + 1


def project_model(plan: CompiledOperationPlan, model: Any) -> ProjectedObservation:
    """Extract only approved fields from exact model class via `__dict__` (no `.model_dump()`)."""
    if type(model) is not plan.exact_model_class:
        raise PrivacyError(
            SafeErrorCode.PRIVACY_POLICY_REJECTED,
            "Non-exact model instance rejected.",
        )
    raw_dict = object.__getattribute__(model, "__dict__")
    if type(raw_dict) is not dict:
        raise PrivacyError(
            SafeErrorCode.PRIVACY_POLICY_REJECTED,
            "Model storage is not an exact dict.",
        )

    inspected_fields = 0
    inspected_bytes = 0
    features: list[ApprovedFeature] = []
    incomplete = False
    for entry in plan.fields:
        inspected_fields += 1
        if inspected_fields > EP_L07_MAX_INSPECTED_FIELDS:
            return ProjectedObservation(
                operation_id=plan.operation_id,
                event_code=int(EventType.OP_START),
                features=(),
                incomplete=True,
                reason_code="extraction_limit",
            )
        if entry.field_name not in raw_dict:
            incomplete = True
            features.append(
                ApprovedFeature(
                    parameter_id=entry.parameter_id,
                    status=FeatureStatus.MISSING,
                    code=0,
                )
            )
            continue
        val = raw_dict[entry.field_name]
        inspected_bytes += _estimate_value_bytes(val)
        if inspected_bytes > EP_L07_MAX_INSPECTED_BYTES:
            return ProjectedObservation(
                operation_id=plan.operation_id,
                event_code=int(EventType.OP_START),
                features=(),
                incomplete=True,
                reason_code="extraction_limit",
            )
        code = _apply_extractor(
            entry.extractor_name, val, allowed_enum_codes=entry.allowed_enum_codes
        )
        features.append(
            ApprovedFeature(
                parameter_id=entry.parameter_id,
                status=FeatureStatus.OBSERVED,
                code=code,
            )
        )

    param_set = frozenset(f.parameter_id for f in features)
    if param_set and param_set not in plan.allowed_feature_sets:
        raise PrivacyError(
            SafeErrorCode.PRIVACY_COMBINATION_DENIED,
            "Projected feature set is not approved.",
        )
    return ProjectedObservation(
        operation_id=plan.operation_id,
        event_code=int(EventType.OP_START),
        features=tuple(features),
        incomplete=incomplete,
        reason_code="ok",
    )


def draft_policy_proposal(model_class: type[Any]) -> list[dict[str, Any]]:
    """Propose DRAFT (deny-by-default) policy entries from public Pydantic metadata.

    Strips defaults, examples, and docstrings; never grants automatic capture permission.
    """
    model_fields = getattr(model_class, "model_fields", None)
    if not isinstance(model_fields, dict):
        raise PrivacyError(SafeErrorCode.PRIVACY_POLICY_REJECTED, "Invalid model class.")
    proposals: list[dict[str, Any]] = []
    for name in sorted(model_fields):
        proposals.append(
            {
                "schema_path": name,
                "category": "deny",
                "status": "DRAFT",
                "approved": False,
            }
        )
    return proposals


def spec_parameter_ids(specs: tuple[ApprovedFieldSpec, ...]) -> frozenset[int]:
    return frozenset(s.parameter_id for s in specs)
