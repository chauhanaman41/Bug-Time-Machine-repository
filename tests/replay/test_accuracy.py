"""Guard the evaluation against false positives and lost denominators."""

import sys
from dataclasses import replace

import pytest
from experiments.structural_replay.runner import build_open_bug_matrix, evaluate_open_matrix

from btm.strategy_compiler import FieldContract, PublicOperationContract, compile_strategy


@pytest.mark.skipif(sys.platform != "linux", reason="Unix credentials required")
def test_capture_loss_remains_in_denominator(monkeypatch):
    from experiments import capture_accuracy

    actual = capture_accuracy.capture

    def drop_one(name):
        if name == "reserve":
            raise ValueError("missing evidence")
        return actual(name)

    monkeypatch.setattr(capture_accuracy, "capture", drop_one)
    scores = capture_accuracy.measure()
    assert (scores["injected"], scores["complete"], scores["missing"]) == (3, 2, 1)
    assert scores["controls"] == 6 and scores["false_alerts"] == 0


@pytest.mark.parametrize("mutation", ["predicate", "dirty", "fixed", "missing", "wrong_cause"])
def test_evaluator_mutations(mutation):
    case = build_open_bug_matrix()[0]
    original = case.run_app
    failure = original(case.static_hint_boundaries[0])
    if mutation == "predicate":
        case = replace(case, oracle_predicate=lambda *_: False)
    elif mutation == "dirty":
        case = replace(case, run_app=lambda c: replace(original(c), reset_status="dirty"))
    elif mutation == "fixed":
        case = replace(case, fixed_app=original)
    elif mutation == "missing":
        case = replace(
            case, fixed_app=lambda _: replace(failure, app_invoked=False, execution_completed=False)
        )
    else:
        case = replace(case, fixed_app=lambda _: replace(failure, normalized_frame_ids=(999,)))
    scores = evaluate_open_matrix((case,))
    for arm in scores["modes"].values():
        assert arm["total"] == 1 and arm["passed"] == 0


def test_intersection_of_different_numeric_ranges():
    contract = PublicOperationContract(
        1,
        "limits",
        (FieldContract("min", "int", 1, 5, 200), FieldContract("max", "int", 2, 20, 900)),
    )
    probes = compile_strategy(
        mode="C", public_contract=contract, approved_features=[[1, 0, 6], [2, 0, 6]]
    ).boundary_candidates
    assert all(11 <= p["min"] <= 100 and 20 <= p["max"] <= 100 for p in probes)
    assert any(20 < p["min"] == p["max"] < 100 for p in probes)
    assert any(p["min"] == p["max"] + 1 for p in probes)
