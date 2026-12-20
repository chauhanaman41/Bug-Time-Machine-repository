"""Open-ended, bug-agnostic structural replay evaluation runner (Doc 14, Doc 23, ADR-043).

Evaluates Strategies B (public schema), Z (static hints), C (approved structural features),
and D (C + minimization) under equal BudgetLedger ceilings across ANY registered set of
bug scenarios — never limited to a fixed demo trio. Reports exact Wilson 95% intervals
and every miss honestly.
"""

from __future__ import annotations

import enum
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Optional

from pydantic import BaseModel, Field

from btm.ambiguity import wilson_interval_95
from btm.contracts.common import AppOutcome, EvidenceLevel, FailureKind, ReplayOutcome
from btm.contracts.replay import EvaluationResult, SafeFailure
from btm.minimization import reduce_candidate
from btm.privacy import (
    extract_array_length_bucket,
    extract_boolean_category,
    extract_integer_bucket,
    extract_string_length_bucket,
)
from btm.reconstruction import BudgetLedger, run_bounded_search
from btm.strategy_compiler import (
    PublicOperationContract,
    compile_strategy,
    derive_public_contract,
)
from btm.verification import (
    RegisteredPredicate,
    is_different_failure,
    matches_normalized_symptom,
    verify_five_runs,
)

EVAL_DIGEST = "sha256:" + ("e" * 64)


class Tier(enum.StrEnum):
    FREE = "free"
    PRO = "pro"
    LEGACY = "legacy"


# --- Diverse open-ended Pydantic request models spanning broad bug families ---


class IntBoundModel(BaseModel):
    count: int = Field(ge=0, le=200)
    offset: int = Field(default=0, ge=-50, le=50)


class StrModel(BaseModel):
    tag: str = Field(min_length=0, max_length=64)


class ArrayModel(BaseModel):
    items: list[str] = Field(min_length=0, max_length=32)


class NullableModel(BaseModel):
    nickname: Optional[str] = Field(default=None, max_length=32)
    active: bool = True


class EnumModel(BaseModel):
    tier: Tier


class FlagPairModel(BaseModel):
    dry_run: bool
    force: bool


class GenericOrderModel(BaseModel):
    retries: int = Field(ge=0, le=10)


@dataclass(frozen=True)
class OpenBugScenario:
    """Plug-in scenario descriptor: works for ANY bug class, endpoint, or oracle."""

    scenario_id: str
    family: str
    contract: PublicOperationContract
    approved_features: list[list[int]]
    static_hint_boundaries: tuple[dict[str, Any], ...]
    target_failure: SafeFailure
    run_app: Callable[[dict[str, Any]], EvaluationResult]
    oracle_predicate: Callable[[EvaluationResult, SafeFailure], bool]
    fixed_app: Callable[[dict[str, Any]], EvaluationResult] | None = None


def _ok() -> EvaluationResult:
    return EvaluationResult(
        "msg_00000001", True, True, "clean", AppOutcome.OK, 200, None, None, (), (), (), 1, "1.0"
    )


def _fail(
    exc_code: str,
    phase: str,
    frames: tuple[int, ...],
    *,
    deps: tuple[dict[str, Any], ...] = (),
    state: tuple[dict[str, Any], ...] = (),
) -> EvaluationResult:
    return EvaluationResult(
        "msg_00000002",
        True,
        True,
        "clean",
        AppOutcome.APPLICATION_EXCEPTION,
        None,
        exc_code,
        phase,
        frames,
        deps,
        state,
        1,
        "1.0",
    )


def build_open_bug_matrix() -> tuple[OpenBugScenario, ...]:
    """Return 12 diverse synthetic bug scenarios spanning distinct software failure families."""
    return (
        OpenBugScenario(
            "int_zero_div",
            "integer_boundary",
            derive_public_contract(IntBoundModel, operation_id=101, profile_id="open_int_zero", parameter_map={"count": 1, "offset": 2}),
            [[1, 0, extract_integer_bucket(0)]],
            ({"count": 0, "offset": 0},),
            SafeFailure(FailureKind.EXCEPTION, 101, "exc_arithmetic", "handler", (101, 1)),
            lambda c: _fail("exc_arithmetic", "handler", (101, 1)) if c["count"] == 0 else _ok(),
            lambda r, _: r.exception_class_id == "exc_arithmetic" and r.normalized_frame_ids == (101, 1),
            fixed_app=lambda _: _ok(),
        ),
        OpenBugScenario(
            "int_negative_underflow",
            "negative_boundary",
            derive_public_contract(IntBoundModel, operation_id=102, profile_id="open_int_neg", parameter_map={"count": 1, "offset": 2}),
            [[2, 0, extract_integer_bucket(-5)]],
            ({"count": 1, "offset": -50},),
            SafeFailure(FailureKind.EXCEPTION, 102, "exc_value_range", "handler", (102, 1)),
            lambda c: _fail("exc_value_range", "handler", (102, 1)) if c.get("offset", 0) < 0 else _ok(),
            lambda r, _: r.exception_class_id == "exc_value_range" and r.normalized_frame_ids == (102, 1),
            fixed_app=lambda _: _ok(),
        ),
        OpenBugScenario(
            "str_empty_index",
            "string_empty",
            derive_public_contract(StrModel, operation_id=103, profile_id="open_str_empty", parameter_map={"tag": 1}),
            [[1, 0, extract_string_length_bucket("")]],
            ({"tag": ""},),
            SafeFailure(FailureKind.EXCEPTION, 103, "exc_index", "parser", (103, 1)),
            lambda c: _fail("exc_index", "parser", (103, 1)) if c["tag"] == "" else _ok(),
            lambda r, _: r.exception_class_id == "exc_index" and r.normalized_frame_ids == (103, 1),
            fixed_app=lambda _: _ok(),
        ),
        OpenBugScenario(
            "str_long_overflow",
            "string_length",
            derive_public_contract(StrModel, operation_id=104, profile_id="open_str_long", parameter_map={"tag": 1}),
            [[1, 0, extract_string_length_bucket("a" * 40)]],
            ({"tag": "a" * 64},),
            SafeFailure(FailureKind.EXCEPTION, 104, "exc_buffer", "formatter", (104, 1)),
            lambda c: _fail("exc_buffer", "formatter", (104, 1)) if len(c["tag"]) > 32 else _ok(),
            lambda r, _: r.exception_class_id == "exc_buffer" and r.normalized_frame_ids == (104, 1),
            fixed_app=lambda _: _ok(),
        ),
        OpenBugScenario(
            "array_empty_avg",
            "array_empty",
            derive_public_contract(ArrayModel, operation_id=105, profile_id="open_arr_empty", parameter_map={"items": 1}),
            [[1, 0, extract_array_length_bucket([])]],
            ({"items": []},),
            SafeFailure(FailureKind.EXCEPTION, 105, "exc_arithmetic", "reduce", (105, 1)),
            lambda c: _fail("exc_arithmetic", "reduce", (105, 1)) if len(c["items"]) == 0 else _ok(),
            lambda r, _: r.exception_class_id == "exc_arithmetic" and r.normalized_frame_ids == (105, 1),
            fixed_app=lambda _: _ok(),
        ),
        OpenBugScenario(
            "array_batch_limit",
            "array_cardinality",
            derive_public_contract(ArrayModel, operation_id=106, profile_id="open_arr_large", parameter_map={"items": 1}),
            [[1, 0, extract_array_length_bucket(["x"] * 20)]],
            ({"items": ["a"] * 32},),
            SafeFailure(FailureKind.EXCEPTION, 106, "exc_batch_cap", "batch", (106, 1)),
            lambda c: _fail("exc_batch_cap", "batch", (106, 1)) if len(c["items"]) > 16 else _ok(),
            lambda r, _: r.exception_class_id == "exc_batch_cap" and r.normalized_frame_ids == (106, 1),
            fixed_app=lambda _: _ok(),
        ),
        OpenBugScenario(
            "nullable_deref",
            "nullability",
            derive_public_contract(NullableModel, operation_id=107, profile_id="open_null", parameter_map={"nickname": 1, "active": 2}),
            [[2, 0, extract_boolean_category(True)]],
            ({"nickname": None, "active": True},),
            SafeFailure(FailureKind.EXCEPTION, 107, "exc_attr_none", "profile", (107, 1)),
            lambda c: _fail("exc_attr_none", "profile", (107, 1)) if c.get("nickname") is None and c.get("active", True) else _ok(),
            lambda r, _: r.exception_class_id == "exc_attr_none" and r.normalized_frame_ids == (107, 1),
            fixed_app=lambda _: _ok(),
        ),
        OpenBugScenario(
            "enum_legacy_unhandled",
            "enum_branch",
            derive_public_contract(EnumModel, operation_id=108, profile_id="open_enum", parameter_map={"tier": 1}),
            [],
            ({"tier": "legacy"},),
            SafeFailure(FailureKind.EXCEPTION, 108, "exc_unhandled_variant", "router", (108, 1)),
            lambda c: _fail("exc_unhandled_variant", "router", (108, 1)) if c["tier"] == "legacy" else _ok(),
            lambda r, _: r.exception_class_id == "exc_unhandled_variant" and r.normalized_frame_ids == (108, 1),
            fixed_app=lambda _: _ok(),
        ),
        OpenBugScenario(
            "flag_pair_conflict",
            "boolean_interaction",
            derive_public_contract(FlagPairModel, operation_id=109, profile_id="open_flags", parameter_map={"dry_run": 1, "force": 2}),
            [[1, 0, 1], [2, 0, 0]],
            ({"dry_run": True, "force": False},),
            SafeFailure(FailureKind.INVARIANT_VIOLATION, 109, "exc_invariant", "guard", (109, 1)),
            lambda c: _fail("exc_invariant", "guard", (109, 1)) if c["dry_run"] and not c["force"] else _ok(),
            lambda r, _: r.exception_class_id == "exc_invariant" and r.normalized_frame_ids == (109, 1),
            fixed_app=lambda _: _ok(),
        ),
        OpenBugScenario(
            "dep_sequence_retry_timeout",
            "dependency_sequence",
            derive_public_contract(GenericOrderModel, operation_id=110, profile_id="open_dep_seq", parameter_map={"retries": 1}),
            [[1, 0, extract_integer_bucket(2)]],
            ({"retries": 2},),
            SafeFailure(FailureKind.DEPENDENCY_FAILURE, 110, "exc_dep_seq", "retry_loop", (110, 1)),
            lambda c: (
                _fail("exc_dep_seq", "retry_loop", (110, 1), deps=({"ord": 1, "out": "ok"}, {"ord": 2, "out": "timeout"}))
                if c["retries"] >= 1
                else _ok()
            ),
            lambda r, _: r.exception_class_id == "exc_dep_seq" and len(r.dependency_observations) == 2,
            fixed_app=lambda _: _ok(),
        ),
        OpenBugScenario(
            "novel_unmapped_exception",
            "unknown_novel_bug",
            derive_public_contract(IntBoundModel, operation_id=111, profile_id="open_novel", parameter_map={"count": 1, "offset": 2}),
            [[1, 0, extract_integer_bucket(0)]],
            ({"count": 0, "offset": 0},),
            SafeFailure(FailureKind.EXCEPTION, 111, "unknown_exception", "handler", (111, 1)),
            lambda c: _fail("unknown_exception", "handler", (111, 1)) if c["count"] == 0 else _ok(),
            lambda r, _: r.exception_class_id == "unknown_exception" and r.normalized_frame_ids == (111, 1),
            fixed_app=lambda _: _ok(),
        ),
        OpenBugScenario(
            "state_null_vs_missing",
            "state_null_column",
            derive_public_contract(FlagPairModel, operation_id=112, profile_id="open_state", parameter_map={"dry_run": 1, "force": 2}),
            [[1, 0, 1]],
            ({"dry_run": True, "force": True},),
            SafeFailure(FailureKind.STATE_FAILURE, 112, "exc_state_null", "db_read", (112, 1)),
            lambda c: _fail("exc_state_null", "db_read", (112, 1), state=({"row": "present", "col": "null"},)) if c["dry_run"] else _ok(),
            lambda r, _: r.exception_class_id == "exc_state_null" and len(r.state_observations) == 1,
            fixed_app=lambda _: _ok(),
        ),
    )


def evaluate_open_matrix(
    scenarios: tuple[OpenBugScenario, ...] | None = None,
    *,
    modes: tuple[str, ...] = ("B", "Z", "C", "D"),
) -> dict[str, Any]:
    """Run all requested modes independently across the open scenario registry."""
    chosen = scenarios if scenarios is not None else build_open_bug_matrix()
    summary: dict[str, dict[str, Any]] = {}
    for mode in modes:
        passed = 0
        per_case: list[dict[str, Any]] = []
        for sc in chosen:
            strat_mode = "C" if mode == "D" else mode
            compiled = compile_strategy(
                mode=strat_mode,
                public_contract=sc.contract,
                approved_features=sc.approved_features if strat_mode == "C" else (),
                static_hint_boundaries=sc.static_hint_boundaries if strat_mode == "Z" else (),
            )
            pred = RegisteredPredicate(
                sc.scenario_id,
                "1.0",
                "open_matrix",
                sc.contract.profile_id,
                "1.0",
                EVAL_DIGEST,
                EvidenceLevel.INDEPENDENT_ORACLE,
                sc.oracle_predicate,
            )
            ledger = BudgetLedger.start()

            def _matches(
                r: EvaluationResult, _t: SafeFailure = sc.target_failure, _p: RegisteredPredicate = pred
            ) -> bool:
                return matches_normalized_symptom(r, _t) and _p.check_fn(r, _t)

            def _other(r: EvaluationResult, _t: SafeFailure = sc.target_failure) -> bool:
                return is_different_failure(r, _t)

            search = run_bounded_search(
                compiled=compiled,
                ledger=ledger,
                execute_candidate=sc.run_app,
                matches_target=_matches,
                is_other_failure=_other,
            )
            verified = False
            if search.found_candidate is not None:
                cand = search.found_candidate
                if mode == "D":
                    red = reduce_candidate(
                        initial=cand,
                        ledger=ledger,
                        execute_candidate=sc.run_app,
                        preserves_failure=_matches,
                    )
                    cand = red.candidate
                ver = verify_five_runs(
                    candidate=cand,
                    target=sc.target_failure,
                    predicate=pred,
                    ledger=ledger,
                    image_digest=EVAL_DIGEST,
                    run_on_persistent=sc.run_app,
                    run_on_fresh_worker=sc.run_app,
                )
                verified = ver.result == ReplayOutcome.SAME_FAILURE_VERIFIED
                if verified and sc.fixed_app is not None:
                    fixed_res = sc.fixed_app(cand)
                    verified = (
                        fixed_res.execution_completed and fixed_res.app_invoked
                        and fixed_res.reset_status == "clean"
                        and fixed_res.app_outcome == AppOutcome.OK
                        and fixed_res.exception_class_id is None
                    )
                elif verified:
                    verified = False
            if verified:
                passed += 1
            per_case.append(
                {
                    "scenario_id": sc.scenario_id,
                    "family": sc.family,
                    "verified": verified,
                    "attempts": ledger.executions_used,
                    "stop_reason": search.stop_reason,
                }
            )
        summary[mode] = {
            "passed": passed,
            "total": len(chosen),
            "wilson_95": wilson_interval_95(passed, len(chosen)),
            "cases": per_case,
        }
    return {"scenario_count": len(chosen), "modes": summary}


if __name__ == "__main__":
    import json

    print(json.dumps(evaluate_open_matrix(), indent=2))
