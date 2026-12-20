"""External BudgetLedger and bounded Hypothesis reconstruction engine (Doc 14 §8)."""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any, Callable

from btm.contracts.replay import EvaluationResult, SearchLimits
from btm.errors import BudgetExceeded, SafeErrorCode
from btm.strategy_compiler import CompiledStrategy


@dataclass
class BudgetLedger:
    """Authoritative external controller budget (Doc 14 §8.2).

    Enforces 100 actual executions, 120 s wall clock, 5 s/candidate,
    5 reserved final executions, and 30 s final time reserve.
    """

    limits: SearchLimits
    start_monotonic: float
    executions_used: int = 0
    search_executions: int = 0
    reduction_executions: int = 0
    final_executions: int = 0
    timeouts: int = 0

    @classmethod
    def start(cls, limits: SearchLimits | None = None) -> BudgetLedger:
        return cls(limits=limits or SearchLimits(), start_monotonic=time.monotonic())

    def elapsed_seconds(self, now: float | None = None) -> float:
        current = time.monotonic() if now is None else now
        return max(0.0, current - self.start_monotonic)

    def elapsed_ms(self, now: float | None = None) -> int:
        return int(self.elapsed_seconds(now) * 1000.0)

    def remaining_executions(self) -> int:
        return max(0, self.limits.max_app_executions - self.executions_used)

    def search_cutoff_monotonic(self) -> float:
        return self.start_monotonic + max(
            0.0, self.limits.max_wall_seconds - self.limits.final_time_reserve_seconds
        )

    def reserve_execution(
        self,
        *,
        purpose: str = "search",
        now: float | None = None,
    ) -> int:
        """Reserve one execution slot BEFORE dispatching to the worker."""
        current = time.monotonic() if now is None else now
        elapsed = self.elapsed_seconds(current)
        if elapsed >= self.limits.max_wall_seconds:
            raise BudgetExceeded(SafeErrorCode.BUDGET_EXHAUSTED, "WALL_TIME_EXHAUSTED")
        if purpose != "final" and current >= self.search_cutoff_monotonic():
            raise BudgetExceeded(SafeErrorCode.BUDGET_EXHAUSTED, "FINAL_TIME_RESERVE")
        remaining = self.limits.max_app_executions - self.executions_used
        if remaining <= 0:
            raise BudgetExceeded(SafeErrorCode.BUDGET_EXHAUSTED, "EXECUTION_COUNT_EXHAUSTED")
        if purpose != "final" and remaining <= self.limits.final_repeat_count:
            raise BudgetExceeded(SafeErrorCode.BUDGET_EXHAUSTED, "FINAL_REPEATS_RESERVED")

        self.executions_used += 1
        if purpose == "search":
            self.search_executions += 1
        elif purpose == "reduction":
            self.reduction_executions += 1
        elif purpose == "final":
            self.final_executions += 1
        return self.executions_used


@dataclass(frozen=True)
class SearchOutcome:
    found_candidate: dict[str, Any] | None
    found_result: EvaluationResult | None
    saw_different_failure: bool
    different_result: EvaluationResult | None
    budget_exhausted: bool
    stop_reason: str
    candidates_tried: int


def run_bounded_search(
    *,
    compiled: CompiledStrategy,
    ledger: BudgetLedger,
    execute_candidate: Callable[[dict[str, Any]], EvaluationResult],
    matches_target: Callable[[EvaluationResult], bool],
    is_other_failure: Callable[[EvaluationResult], bool],
    seed: int = 20261219,
    max_search_examples: int = 95,
) -> SearchOutcome:
    """Drive synthetic boundary probes + Hypothesis `database=None` under `BudgetLedger`."""
    import random

    from hypothesis import HealthCheck, given, settings

    found_candidate: dict[str, Any] | None = None
    found_result: EvaluationResult | None = None
    saw_other = False
    other_result: EvaluationResult | None = None
    budget_exhausted = False
    stop_reason = "completed"
    tried = 0
    seen_keys: set[str] = set()

    def _eval_one(candidate: dict[str, Any]) -> bool:
        nonlocal found_candidate, found_result, saw_other, other_result
        nonlocal budget_exhausted, stop_reason, tried
        key = repr(sorted(candidate.items()))
        if key in seen_keys:
            return False
        seen_keys.add(key)
        try:
            ledger.reserve_execution(purpose="search")
        except BudgetExceeded as exc:
            budget_exhausted = True
            stop_reason = exc.safe_message
            raise
        tried += 1
        result = execute_candidate(candidate)
        if matches_target(result):
            found_candidate = dict(candidate)
            found_result = result
            stop_reason = "matched"
            return True
        if is_other_failure(result):
            saw_other = True
            other_result = result
        return False

    # 1. Deterministic public-schema / intersected-bucket boundary probes first.
    for cand in compiled.boundary_candidates:
        try:
            if _eval_one(cand):
                return SearchOutcome(
                    found_candidate=found_candidate,
                    found_result=found_result,
                    saw_different_failure=saw_other,
                    different_result=other_result,
                    budget_exhausted=False,
                    stop_reason="matched",
                    candidates_tried=tried,
                )
        except BudgetExceeded:
            return SearchOutcome(
                found_candidate=None,
                found_result=None,
                saw_different_failure=saw_other,
                different_result=other_result,
                budget_exhausted=True,
                stop_reason=stop_reason,
                candidates_tried=tried,
            )

    # 2. Hypothesis search with database=None (persistent cache strictly disabled).
    class _FoundSignal(Exception):
        pass

    cap_examples = min(max_search_examples, ledger.remaining_executions())
    if cap_examples > 0:
        @settings(
            database=None,
            max_examples=cap_examples,
            deadline=None,
            derandomize=False,
            suppress_health_check=list(HealthCheck),
        )
        @given(candidate=compiled.strategy)
        def _probe(candidate: dict[str, Any]) -> None:
            if _eval_one(candidate):
                raise _FoundSignal()

        rng = random.Random(seed)
        _ = rng.random()
        try:
            from hypothesis import seed as hyp_seed

            hyp_seed(seed)(_probe)()
        except _FoundSignal:
            pass
        except BudgetExceeded:
            budget_exhausted = True
        except Exception:
            # Hypothesis may wrap BudgetExceeded in ExceptionGroup or re-raise.
            if ledger.remaining_executions() <= ledger.limits.final_repeat_count:
                budget_exhausted = True
                stop_reason = "FINAL_REPEATS_RESERVED"

    return SearchOutcome(
        found_candidate=found_candidate,
        found_result=found_result,
        saw_different_failure=saw_other,
        different_result=other_result,
        budget_exhausted=budget_exhausted,
        stop_reason=stop_reason,
        candidates_tried=tried,
    )
