"""Event v1 and SRPD typed contract definitions (Doc 09)."""

from __future__ import annotations

from dataclasses import dataclass

from btm.contracts.common import EventType, FeatureStatus

SEMANTIC_TYPES = frozenset(
    {
        "category",
        "boolean",
        "length_bucket",
        "integer_bucket",
        "enum_code",
        "presence",
        "duration_bucket",
        "resource_bucket",
        "frame_id",
    }
)


@dataclass(frozen=True)
class FeatureTuple:
    parameter_id: int
    status: FeatureStatus
    code: int


@dataclass(frozen=True)
class EventUnit:
    v: int
    e: EventType
    f: int
    u: int
    q: int
    t: int
    c: str
    o: int
    s: int
    i: int
    n: int
    p: tuple[FeatureTuple, ...]


@dataclass(frozen=True)
class ParameterDef:
    id: int
    name: str
    semantic_type: str
    unit: str
    codes: dict[int, str]
    privacy_category: str
    strategy_ref: str
    freshness_ms: int | None


@dataclass(frozen=True)
class OperationDef:
    id: int
    name: str


@dataclass(frozen=True)
class EventRule:
    event_type: int
    allow_zero_operation: bool
    allow_zero_correlation: bool
    allow_empty_features: bool


@dataclass(frozen=True)
class ParameterDictionary:
    dictionary_version: int
    dictionary_id: str
    app_id: str
    policy_version: str
    profile_version: str
    build_digest: str
    schema_slot: int
    operations: dict[int, OperationDef]
    parameters: dict[int, ParameterDef]
    event_rules: dict[int, EventRule]
    codec_compatibility: tuple[str, ...]
