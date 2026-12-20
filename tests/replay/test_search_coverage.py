from dataclasses import replace

from experiments.structural_replay.runner import _fail

from btm.contracts.common import AppOutcome, FailureKind
from btm.contracts.replay import SafeFailure
from btm.strategy_compiler import FieldContract, PublicOperationContract, compile_strategy
from btm.verification import is_different_failure, matches_normalized_symptom


def test_small_intersections_are_exhaustive():
    contract = PublicOperationContract(1, "test", (FieldContract("n", "int", 4, 1, 1000),))
    for code, bounds in [(5, range(1, 11)), (6, range(11, 101)), (7, range(101, 1001))]:
        strategy = compile_strategy(
            mode="C", public_contract=contract, approved_features=[[4, 0, code]]
        )
        values = [p["n"] for p in strategy.boundary_candidates]
        assert len(set(values)) == len(values) <= 95
        assert set(values) <= set(bounds)
        if len(bounds) <= 95:
            assert set(values) == set(bounds)


def test_two_flags_without_third():
    fields = tuple(FieldContract(k, "bool", i) for i, k in enumerate("abc", 1))
    contract = PublicOperationContract(1, "test", fields)
    probes = compile_strategy(mode="B", public_contract=contract).boundary_candidates
    assert {"a": True, "b": False, "c": True} in probes


def test_stale_error_metadata_cannot_match():
    failure = _fail("exc_test", "handler", (1,))
    target = SafeFailure(FailureKind.EXCEPTION, 1, "exc_test", "handler", (1,))
    assert matches_normalized_symptom(failure, target)
    for stale in (
        replace(failure, reset_status="dirty"),
        replace(failure, app_outcome=AppOutcome.OK),
        replace(failure, app_outcome=AppOutcome.RUNNER_UNAVAILABLE),
    ):
        assert not matches_normalized_symptom(stale, target)
        assert not is_different_failure(stale, target)


def test_late_search_result_is_never_selected(monkeypatch):
    from btm.reconstruction import BudgetLedger, run_bounded_search

    contract = PublicOperationContract(1, "test", (FieldContract("a", "bool", 1),))
    ledger = BudgetLedger.start()
    compiled = compile_strategy(mode="B", public_contract=contract)
    ticks = iter([ledger.start_monotonic] * 2 + [ledger.start_monotonic + 6])
    monkeypatch.setattr("btm.reconstruction.time.monotonic", lambda: next(ticks))
    outcome = run_bounded_search(
        compiled=compiled,
        ledger=ledger,
        execute_candidate=lambda _: _fail("exc_test", "handler", (1,)),
        matches_target=lambda _: True,
        is_other_failure=lambda _: False,
    )
    assert outcome.found_candidate is None and ledger.timeouts == 1
