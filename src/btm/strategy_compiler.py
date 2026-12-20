"""Feature-to-Hypothesis strategy compiler (Doc 14 §§5-7, ADR-027, ADR-043)."""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from typing import Any

from btm.contracts.common import FeatureStatus
from btm.contracts.limits import (
    MAX_GENERATED_ARRAY_LENGTH,
    MAX_GENERATED_STRING_CODEPOINTS,
)
from btm.errors import BTMError, SafeErrorCode

# Exact Doc 14 §6.1.2 integer bucket bounds
INT_BUCKET_RANGES: dict[int, tuple[int, int]] = {
    1: (-1000, -101),
    2: (-100, -11),
    3: (-10, -1),
    4: (0, 0),
    5: (1, 10),
    6: (11, 100),
    7: (101, 1000),
}

# Exact Doc 14 §6.1.1 string length bucket bounds
STR_LEN_BUCKET_RANGES: dict[int, tuple[int, int]] = {
    0: (0, 0),
    1: (1, 8),
    2: (9, 32),
    3: (33, 128),
    4: (129, 256),
}

# Exact Doc 14 §6.1.4 array length bucket bounds
ARRAY_LEN_BUCKET_RANGES: dict[int, tuple[int, int]] = {
    0: (0, 0),
    1: (1, 4),
    2: (5, 16),
    3: (17, 64),
}

SAFE_ASCII_ALPHABET = "abcdefghijklmnopqrstuvwxyz0123456789_-"


@dataclass(frozen=True)
class FieldContract:
    name: str
    field_type: str  # "int" | "str" | "bool" | "enum" | "array_str"
    parameter_id: int
    min_value: int | None = None
    max_value: int | None = None
    min_length: int = 0
    max_length: int = 32
    nullable: bool = False
    enum_values: tuple[Any, ...] = ()
    required: bool = True
    allow_bounded_overflow: bool = False


@dataclass(frozen=True)
class PublicOperationContract:
    operation_id: int
    profile_id: str
    fields: tuple[FieldContract, ...]
    dependency_ids: tuple[int, ...] = ()
    state_schema_id: str | None = None


@dataclass(frozen=True)
class CompiledStrategy:
    mode: str  # "B" | "Z" | "C"
    profile_id: str
    operation_id: int
    strategy: Any
    boundary_candidates: tuple[dict[str, Any], ...]
    compiler_version: str = "1.0"
    reconstruction_profile_version: int = 1


def _intersect_range(
    schema_lo: int,
    schema_hi: int,
    bucket_lo: int,
    bucket_hi: int,
) -> tuple[int, int]:
    lo = max(schema_lo, bucket_lo)
    hi = min(schema_hi, bucket_hi)
    if lo > hi:
        raise BTMError(
            SafeErrorCode.EMPTY_SEARCH_DOMAIN,
            "Public schema range and recorded bucket have empty intersection.",
        )
    return lo, hi


def _compile_int_field(
    field: FieldContract,
    feature_code: int | None,
) -> tuple[Any, list[int]]:
    from hypothesis import strategies as st

    if field.min_value is None or field.max_value is None:
        raise BTMError(
            SafeErrorCode.UNSUPPORTED_SCHEMA_FEATURE,
            "Integer field must declare bounded min/max.",
        )
    lo, hi = field.min_value, field.max_value
    if feature_code is not None:
        rng = INT_BUCKET_RANGES.get(feature_code)
        if field.allow_bounded_overflow and -10000 <= lo <= hi <= 10000:
            if feature_code == 8:
                rng = (1001, 10000)
            elif feature_code == 0:
                rng = (-10000, -1001)
        if rng is None:
            raise BTMError(
                SafeErrorCode.UNSUPPORTED_FEATURE_TYPE,
                "Overflow or unknown integer bucket unsupported.",
            )
        lo, hi = _intersect_range(lo, hi, rng[0], rng[1])
    candidates = sorted({x for x in (lo, hi, 0, lo + 1, hi - 1) if lo <= x <= hi})
    return st.integers(min_value=lo, max_value=hi), candidates


def _compile_str_field(
    field: FieldContract,
    feature_code: int | None,
) -> tuple[Any, list[str]]:
    from hypothesis import strategies as st

    lo = max(0, field.min_length)
    hi = min(MAX_GENERATED_STRING_CODEPOINTS, field.max_length)
    if feature_code is not None:
        rng = STR_LEN_BUCKET_RANGES.get(feature_code)
        if rng is None:
            raise BTMError(
                SafeErrorCode.UNSUPPORTED_FEATURE_TYPE,
                "Overflow or unknown string length bucket unsupported.",
            )
        lo, hi = _intersect_range(lo, hi, rng[0], rng[1])
    samples: list[str] = []
    if lo == 0:
        samples.append("")
    if hi >= max(1, lo):
        samples.append("a" * max(1, lo))
    return (
        st.text(min_size=lo, max_size=hi, alphabet=SAFE_ASCII_ALPHABET),
        samples,
    )


def _compile_bool_field(feature_code: int | None) -> tuple[Any, list[bool]]:
    from hypothesis import strategies as st

    if feature_code is None:
        return st.booleans(), [False, True]
    if feature_code == 0:
        return st.just(False), [False]
    if feature_code == 1:
        return st.just(True), [True]
    raise BTMError(SafeErrorCode.UNSUPPORTED_FEATURE_TYPE, "Invalid boolean bucket code.")


def _compile_array_field(field: FieldContract, feature_code: int | None) -> tuple[Any, list[Any]]:
    from hypothesis import strategies as st

    lo = max(0, field.min_length)
    hi = min(MAX_GENERATED_ARRAY_LENGTH, field.max_length)
    if feature_code is not None:
        rng = ARRAY_LEN_BUCKET_RANGES.get(feature_code)
        if rng is None:
            raise BTMError(
                SafeErrorCode.UNSUPPORTED_FEATURE_TYPE,
                "Overflow or unknown array length bucket unsupported.",
            )
        lo, hi = _intersect_range(lo, hi, rng[0], rng[1])
    elem = st.text(min_size=0, max_size=8, alphabet=SAFE_ASCII_ALPHABET)
    samples: list[Any] = [["a"] * lo]
    if hi != lo:
        samples.append(["a"] * hi)
    return st.lists(elem, min_size=lo, max_size=hi), samples


def _build_feature_map(
    approved_features: list[list[int]] | tuple[tuple[int, int, int], ...],
) -> dict[int, int]:
    """Extract observed parameter_id -> code map; reject mandatory non-observed statuses."""
    out: dict[int, int] = {}
    for entry in approved_features:
        pid, status_int, code = entry[0], entry[1], entry[2]
        if FeatureStatus(status_int) != FeatureStatus.OBSERVED:
            raise BTMError(
                SafeErrorCode.SEARCH_DOMAIN_UNSUPPORTED,
                "Required structural feature is not observed.",
            )
        if pid in out and out[pid] != code:
            raise BTMError(SafeErrorCode.EMPTY_SEARCH_DOMAIN, "Conflicting observations.")
        out[pid] = code
    return out


@lru_cache(maxsize=64)
def _periodic_probes(
    lo: int, hi: int, covered: frozenset[int], previous: bool
) -> tuple[int, ...]:
    """Cover distinct periods in a small positive integer domain before random draws."""
    if not previous and hi - lo < 95:
        return tuple(x for x in range(lo, hi + 1) if x not in covered)
    if lo < 0 or hi > 10000 or hi-lo < 5:
        return ()
    # Count periods above half the maximum too. Each has one possible
    # witness. Stop at singleton gains so Hypothesis can use spare slots.
    factors: dict[int, set[int]] = {}
    for period in range(2, (hi // 2 if previous else hi) + 1):
        if any(n and n % period == 0 for n in covered):
            continue
        for x in range(max(period, (lo+period-1)//period*period), hi+1, period):
            factors.setdefault(x,set()).add(period)
    result: list[int] = []
    for _ in range(32 if previous else 91):
        if not factors:
            break
        best = max(factors, key=lambda x:(len(factors[x]),x))
        included = factors.pop(best)
        if len(included) < (1 if previous else 2):
            break
        result.append(best)
        for remaining in factors.values():
            remaining.difference_update(included)
    return tuple(result)


def compile_strategy(
    *,
    mode: str,
    public_contract: PublicOperationContract,
    approved_features: list[list[int]] | tuple[tuple[int, int, int], ...] = (),
    static_hint_boundaries: tuple[dict[str, Any], ...] = (),
    enhanced: bool = True,
    previous: bool = False,
) -> CompiledStrategy:
    """Compile bounded Hypothesis strategy for Mode B (schema), Z (static hints), or C (evidence).

    Never accesses original raw inputs. Never emits unbounded st.text()/st.integers().
    """
    from hypothesis import strategies as st

    if mode not in ("B", "Z", "C"):
        raise BTMError(SafeErrorCode.UNSUPPORTED_FEATURE_TYPE, "Unsupported strategy mode.")

    # Mode B sees public schema only; Mode Z adds static failure hints; Mode C uses approved buckets.
    feature_map: dict[int, int] = {}
    if mode == "C":
        feature_map = _build_feature_map(approved_features)

    required_strats: dict[str, Any] = {}
    optional_strats: dict[str, Any] = {}
    seed_values: dict[str, list[Any]] = {}

    for field in public_contract.fields:
        fcode = feature_map.get(field.parameter_id) if mode == "C" else None
        vals: list[Any]
        if field.field_type == "int":
            strat, int_vals = _compile_int_field(field, fcode)
            vals = list(int_vals)
        elif field.field_type == "str":
            strat, str_vals = _compile_str_field(field, fcode)
            vals = list(str_vals)
        elif field.field_type == "bool":
            strat, bool_vals = _compile_bool_field(fcode)
            vals = list(bool_vals)
        elif field.field_type == "enum":
            if not field.enum_values:
                raise BTMError(SafeErrorCode.EMPTY_SEARCH_DOMAIN, "Empty enum domain.")
            strat = st.sampled_from(list(field.enum_values))
            vals = list(field.enum_values[:2])
        elif field.field_type == "array_str":
            strat, arr_vals = _compile_array_field(field, fcode)
            vals = list(arr_vals)
        else:
            raise BTMError(
                SafeErrorCode.UNSUPPORTED_FEATURE_TYPE,
                "Field type not supported by strategy compiler v1.",
            )

        if field.nullable:
            strat = st.one_of(st.none(), strat)
            vals = [None, *vals]
        seed_values[field.name] = vals
        if field.required:
            required_strats[field.name] = strat
        else:
            optional_strats[field.name] = strat

    boundaries: list[dict[str, Any]] = []
    if mode == "Z" and static_hint_boundaries:
        boundaries.extend(dict(b) for b in static_hint_boundaries[:8])

    # Include compact synthetic corner candidates derived strictly from intersected bounds.
    if required_strats:
        first_combo = {k: seed_values[k][0] for k in required_strats}
        boundaries.append(first_combo)
        last_combo = {k: seed_values[k][-1] for k in required_strats}
        if last_combo != first_combo:
            boundaries.append(last_combo)
        for key, vals in seed_values.items():
            if key in required_strats:
                for v in vals[:3]:
                    cand = dict(first_combo)
                    cand[key] = v
                    if cand not in boundaries:
                        boundaries.append(cand)

    boundaries = boundaries[:16]
    if enhanced and len(public_contract.fields)==1:
        field = public_contract.fields[0]
        if field.field_type=="int" and field.required and not field.nullable:
            values = seed_values[field.name]
            covered = {c[field.name] for c in boundaries if type(c.get(field.name)) is int}
            boundaries.extend({field.name:x} for x in _periodic_probes(min(values), max(values), frozenset(covered), previous))
            boundaries = boundaries[:95]
    elif enhanced and len(required_strats)>=2:
        # Try equal and adjacent values without crossing either field's approved bounds.
        ints = [f.name for f in public_contract.fields if f.required and not f.nullable and f.field_type=="int"]
        for a,b in zip(ints,ints[1:]):
            low = max(min(seed_values[a]),min(seed_values[b]))
            high = min(max(seed_values[a]),max(seed_values[b]))
            if low>high:
                continue
            for x in (low,high,(low+high)//2):
                for y in (x,x-1,x+1):
                    if min(seed_values[b])<=y<=max(seed_values[b]):
                        pair = {**boundaries[0],a:x,b:y}
                        if pair not in boundaries and len(boundaries)<32:
                            boundaries.append(pair)
        if not previous:
            # Complement single-field probes with bounded two-field corners.
            from itertools import combinations

            base = {k: seed_values[k][0] for k in required_strats}
            varying = [k for k in base if len(seed_values[k]) > 1]
            for left, right in combinations(varying[:16], 2):
                if len(boundaries) >= 48:
                    break
                pair = {**base, left: seed_values[left][-1], right: seed_values[right][-1]}
                if pair not in boundaries:
                    boundaries.append(pair)
    dict_strat = st.fixed_dictionaries(required_strats, optional=optional_strats)
    return CompiledStrategy(
        mode=mode,
        profile_id=public_contract.profile_id,
        operation_id=public_contract.operation_id,
        strategy=dict_strat,
        boundary_candidates=tuple(boundaries),
        compiler_version=("1.1" if previous else "1.2") if enhanced else "1.0",
    )


def derive_public_contract(
    model_class: type[Any],
    *,
    operation_id: int,
    profile_id: str,
    parameter_map: dict[str, int] | None = None,
    default_int_range: tuple[int, int] = (-1000, 1000),
    default_str_len: tuple[int, int] = (0, 256),
    default_array_len: tuple[int, int] = (0, 64),
    dependency_ids: tuple[int, ...] = (),
    state_schema_id: str | None = None,
) -> PublicOperationContract:
    """Auto-derive a bounded ``PublicOperationContract`` from ANY Pydantic v2 BaseModel.

    Supports ``int``, ``str``, ``bool``, ``Enum``, ``list[str]``, ``Optional[T]``, and
    ``Field(ge=, le=, min_length=, max_length=)`` metadata without hardcoding specific bugs.
    """
    import enum
    import types
    import typing

    model_fields = getattr(model_class, "model_fields", None)
    if not isinstance(model_fields, dict):
        raise BTMError(
            SafeErrorCode.UNSUPPORTED_SCHEMA_FEATURE,
            "Model class must expose static Pydantic v2 model_fields.",
        )

    param_lookup = parameter_map or {}
    derived: list[FieldContract] = []
    for name, info in model_fields.items():
        ann = info.annotation
        nullable = False
        origin = typing.get_origin(ann)
        args = typing.get_args(ann)
        if origin in (typing.Union, types.UnionType) and type(None) in args:
            non_none = [a for a in args if a is not type(None)]
            if len(non_none) != 1:
                raise BTMError(
                    SafeErrorCode.UNSUPPORTED_SCHEMA_FEATURE,
                    "Multi-variant union requires explicit adapter.",
                )
            nullable = True
            ann = non_none[0]
            origin = typing.get_origin(ann)
            args = typing.get_args(ann)

        min_val: int | None = None
        max_val: int | None = None
        min_len: int | None = None
        max_len: int | None = None
        for meta in getattr(info, "metadata", ()):
            if hasattr(meta, "ge") and meta.ge is not None:
                min_val = int(meta.ge)
            if hasattr(meta, "gt") and meta.gt is not None:
                min_val = int(meta.gt) + 1
            if hasattr(meta, "le") and meta.le is not None:
                max_val = int(meta.le)
            if hasattr(meta, "lt") and meta.lt is not None:
                max_val = int(meta.lt) - 1
            if hasattr(meta, "min_length") and meta.min_length is not None:
                min_len = int(meta.min_length)
            if hasattr(meta, "max_length") and meta.max_length is not None:
                max_len = int(meta.max_length)

        pid = param_lookup.get(name, 0)
        required = bool(info.is_required())
        if ann is bool:
            derived.append(FieldContract(name, "bool", pid, nullable=nullable, required=required))
        elif ann is int:
            lo = default_int_range[0] if min_val is None else min_val
            hi = default_int_range[1] if max_val is None else max_val
            derived.append(
                FieldContract(
                    name,
                    "int",
                    pid,
                    min_value=lo,
                    max_value=hi,
                    nullable=nullable,
                    required=required,
                )
            )
        elif ann is str:
            lo = default_str_len[0] if min_len is None else min_len
            hi = min(
                MAX_GENERATED_STRING_CODEPOINTS, default_str_len[1] if max_len is None else max_len
            )
            derived.append(
                FieldContract(
                    name,
                    "str",
                    pid,
                    min_length=lo,
                    max_length=hi,
                    nullable=nullable,
                    required=required,
                )
            )
        elif isinstance(ann, type) and issubclass(ann, enum.Enum):
            derived.append(
                FieldContract(
                    name,
                    "enum",
                    pid,
                    enum_values=tuple(member.value for member in ann),
                    nullable=nullable,
                    required=required,
                )
            )
        elif origin is list and args == (str,):
            lo = default_array_len[0] if min_len is None else min_len
            hi = min(
                MAX_GENERATED_ARRAY_LENGTH, default_array_len[1] if max_len is None else max_len
            )
            derived.append(
                FieldContract(
                    name,
                    "array_str",
                    pid,
                    min_length=lo,
                    max_length=hi,
                    nullable=nullable,
                    required=required,
                )
            )
        else:
            raise BTMError(
                SafeErrorCode.UNSUPPORTED_SCHEMA_FEATURE,
                f"Field type for '{name}' requires explicit strategy adapter.",
            )

    return PublicOperationContract(
        operation_id=operation_id,
        profile_id=profile_id,
        fields=tuple(derived),
        dependency_ids=dependency_ids,
        state_schema_id=state_schema_id,
    )
