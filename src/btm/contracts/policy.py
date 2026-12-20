"""Privacy policy typed contracts (Doc 12)."""

from __future__ import annotations

from dataclasses import dataclass

POLICY_CATEGORIES = frozenset(
    {
        "deny",
        "metadata_static",
        "structural",
        "public_enum",
        "dependency_status",
        "state_fact",
        "health_aggregate",
        "synthetic_only",
    }
)

APPROVED_EXTRACTORS = frozenset(
    {
        "integer_bucket_v1",
        "string_length_bucket_v1",
        "nullable_v1",
        "boolean_category_v1",
        "list_length_bucket_v1",
        "public_enum_v1",
        "dependency_outcome_v1",
        "state_fact_v1",
        "resource_bucket_v1",
        "registered_failure_v1",
    }
)


@dataclass(frozen=True)
class ApprovedFieldSpec:
    schema_path: str
    parameter_id: int
    category: str
    extractor: str
    approval_ticket: str


@dataclass(frozen=True)
class OperationPolicy:
    operation_id: int
    profile_ref: str
    approved_fields: tuple[ApprovedFieldSpec, ...]
    forbidden_fields: frozenset[str]
    allowed_feature_sets: frozenset[frozenset[int]]


@dataclass(frozen=True)
class PrivacyPolicy:
    policy_format_version: int
    policy_id: str
    policy_version: str
    app_id: str
    source_build_registry_ref: str
    srpd_id: str
    activation: str
    strict_default: str
    capture_mode: str
    unknown_field_action: str
    privacy_error_action: str
    operations: dict[int, OperationPolicy]
    digest_sha256: str
