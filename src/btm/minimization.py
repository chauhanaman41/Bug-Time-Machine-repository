"""Strategy D verified candidate and fixture minimizer obeying BudgetLedger (Doc 14 §11)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

from btm.contracts.replay import EvaluationResult
from btm.errors import BudgetExceeded
from btm.reconstruction import BudgetLedger


@dataclass(frozen=True)
class MinimizationResult:
    candidate: dict[str, Any]
    steps_accepted: int
    reduction_incomplete: bool
    reason: str


def _simplify_scalar(val: Any) -> list[Any]:
    if type(val) is int:
        cands: list[Any] = []
        if val != 0:
            cands.append(0)
        if val > 1:
            cands.extend([1, val // 2])
        elif val < -1:
            cands.extend([-1, val // 2])
        return [c for c in cands if c != val]
    if type(val) is str and val:
        return ["", val[:1], val[: max(1, len(val) // 2)]]
    if type(val) is list and val:
        return [[], val[:1], val[: max(1, len(val) // 2)]]
    return []


def reduce_candidate(
    *,
    initial: dict[str, Any],
    ledger: BudgetLedger,
    execute_candidate: Callable[[dict[str, Any]], EvaluationResult],
    preserves_failure: Callable[[EvaluationResult], bool],
    optional_keys: frozenset[str] = frozenset(),
    validate_candidate: Callable[[dict[str, Any]], bool] | None = None,
) -> MinimizationResult:
    """Reduce synthetic candidate step-by-step, debiting the shared BudgetLedger.

    Never deletes mandatory evidence or accepts a candidate that fails the predicate
    or schema/privacy validation.
    """
    current = dict(initial)
    accepted = 0

    def _try_candidate(proposed: dict[str, Any]) -> bool:
        if validate_candidate is not None and not validate_candidate(proposed):
            return False
        ledger.reserve_execution(purpose="reduction")
        res = execute_candidate(proposed)
        return preserves_failure(res)

    try:
        # 1. Remove optional input fields first (Doc 14 §11.2).
        for key in sorted(optional_keys):
            if key in current:
                proposed = {k: v for k, v in current.items() if k != key}
                if _try_candidate(proposed):
                    current = proposed
                    accepted += 1

        # 2. Simplify individual scalar/list values toward smaller canonical forms.
        for key in sorted(list(current.keys())):
            for simpler in _simplify_scalar(current[key]):
                proposed = dict(current)
                proposed[key] = simpler
                if _try_candidate(proposed):
                    current = proposed
                    accepted += 1
                    break
    except BudgetExceeded:
        return MinimizationResult(
            candidate=current,
            steps_accepted=accepted,
            reduction_incomplete=True,
            reason="reduction_incomplete",
        )

    return MinimizationResult(
        candidate=current,
        steps_accepted=accepted,
        reduction_incomplete=False,
        reason="completed",
    )
