"""E001 3/3 original-app worker replay, B/Z/C/D comparison, verification, and Docker preflight.

NOTE: Because the Docker daemon is unavailable in this environment, the live worker
runs via `local_e001_subprocess` executing the ORIGINAL `demo/worker.py` + `demo/app.py`
over Doc 15 NDJSON stdin/stdout. This validates E001 app/strategy/reset/verification logic,
NOT Docker H3 container isolation (which stays BLOCKED until Docker daemon runs).
"""

from __future__ import annotations

import sys
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from btm.contracts.common import (
    AppOutcome,
    EvidenceLevel,
    FailureKind,
    ReplayOutcome,
)
from btm.contracts.replay import EvaluationResult, SafeFailure, SearchLimits
from btm.errors import BTMError, BudgetExceeded, SandboxError
from btm.minimization import reduce_candidate
from btm.parameter_dictionary import DEMO_IMAGE_DIGEST
from btm.reconstruction import BudgetLedger, run_bounded_search
from btm.replay import (
    NDJSONWorkerClient,
    build_docker_sandbox_args,
    inspect_docker_preflight,
    require_docker_sandbox_for_public_replay,
)
from btm.strategy_compiler import FieldContract, PublicOperationContract, compile_strategy
from btm.verification import (
    PredicateRegistry,
    RegisteredPredicate,
    is_different_failure,
    matches_normalized_symptom,
    to_cloud_replay_report,
    verify_five_runs,
)

REPO_ROOT = Path(__file__).resolve().parents[2]


def _spawn_demo_worker(*, fixed_mode: bool = False) -> NDJSONWorkerClient:
    extra = {"BTM_DEMO_FIXED_MODE": "1"} if fixed_mode else {}
    # Pass repo root + src on PYTHONPATH strictly for this local_e001_subprocess test worker.
    extra["PYTHONPATH"] = f"{REPO_ROOT}:{REPO_ROOT / 'src'}"
    client = NDJSONWorkerClient(
        [sys.executable, "-m", "demo.worker"],
        isolation_label="local_e001_subprocess",
        env_extra=extra,
    )
    client.start()
    client.hello(
        expected_build_id="demo_orders_v1",
        expected_image_manifest_digest=DEMO_IMAGE_DIGEST,
        operation_id=12,
    )
    return client


def _build_registry() -> PredicateRegistry:
    reg = PredicateRegistry()
    reg.register(
        RegisteredPredicate(
            predicate_id="pred_boundary_empty",
            predicate_version="1.0",
            app_id="demo_orders",
            profile_id="boundary_v1",
            profile_version="1.0",
            image_digest=DEMO_IMAGE_DIGEST,
            assessment_level=EvidenceLevel.INDEPENDENT_ORACLE,
            check_fn=lambda res, tgt: (
                res.exception_class_id == "exc_arithmetic"
                and res.failure_phase_id == "handler"
                and res.normalized_frame_ids == (12, 18)
            ),
        )
    )
    reg.register(
        RegisteredPredicate(
            predicate_id="pred_dep_timeout",
            predicate_version="1.0",
            app_id="demo_orders",
            profile_id="dependency_failure_v1",
            profile_version="1.0",
            image_digest=DEMO_IMAGE_DIGEST,
            assessment_level=EvidenceLevel.INDEPENDENT_ORACLE,
            check_fn=lambda res, tgt: (
                res.exception_class_id == "exc_dependency_timeout"
                and res.normalized_frame_ids == (13, 21)
                and len(res.dependency_observations) >= 1
            ),
        )
    )
    reg.register(
        RegisteredPredicate(
            predicate_id="pred_state_null",
            predicate_version="1.0",
            app_id="demo_orders",
            profile_id="state_dependent_v1",
            profile_version="1.0",
            image_digest=DEMO_IMAGE_DIGEST,
            assessment_level=EvidenceLevel.INDEPENDENT_ORACLE,
            check_fn=lambda res, tgt: (
                res.exception_class_id == "exc_state_null"
                and res.normalized_frame_ids == (14, 31)
                and len(res.state_observations) >= 1
            ),
        )
    )
    reg.register(
        RegisteredPredicate(
            predicate_id="pred_symptom_only",
            predicate_version="1.0",
            app_id="demo_orders",
            profile_id="boundary_v1",
            profile_version="1.0",
            image_digest=DEMO_IMAGE_DIGEST,
            assessment_level=EvidenceLevel.SYMPTOM,
            check_fn=lambda res, tgt: res.exception_class_id == tgt.exception_code,
        )
    )
    return reg


@pytest.mark.integration
def test_e001_all_three_profiles_verified_5_of_5_with_fresh_worker() -> None:
    reg = _build_registry()
    cases = [
        (
            "boundary_v1",
            PublicOperationContract(
                operation_id=12,
                profile_id="boundary_v1",
                fields=(
                    FieldContract("quantity", "int", 4, min_value=0, max_value=100),
                    FieldContract("discount_cents", "int", 6, min_value=0, max_value=1000),
                ),
            ),
            [[4, 0, 4], [6, 0, 4]],  # quantity=int_zero, discount=int_zero
            SafeFailure(FailureKind.EXCEPTION, 12, "exc_arithmetic", "handler", (12, 18)),
            "state_good",
            "dep_ok",
            "pred_boundary_empty",
        ),
        (
            "dependency_failure_v1",
            PublicOperationContract(
                operation_id=13,
                profile_id="dependency_failure_v1",
                fields=(FieldContract("quantity", "int", 4, min_value=1, max_value=50),),
                dependency_ids=(8,),
            ),
            [[4, 0, 5]],  # quantity=int_pos_1_10
            SafeFailure(
                FailureKind.DEPENDENCY_FAILURE, 13, "exc_dependency_timeout", "dependency", (13, 21)
            ),
            "state_good",
            "dep_timeout",
            "pred_dep_timeout",
        ),
        (
            "state_dependent_v1",
            PublicOperationContract(
                operation_id=14,
                profile_id="state_dependent_v1",
                fields=(FieldContract("include_region", "bool", 9),),
                state_schema_id="state_null_region",
            ),
            [[9, 0, 1]],  # include_region=True
            SafeFailure(FailureKind.STATE_FAILURE, 14, "exc_state_null", "state_read", (14, 31)),
            "state_null_region",
            "dep_ok",
            "pred_state_null",
        ),
    ]

    for profile_id, contract, features, target, fx_prof, dep_prof, pred_id in cases:
        predicate = reg.resolve(pred_id, "1.0")
        assert predicate is not None
        compiled = compile_strategy(
            mode="C",
            public_contract=contract,
            approved_features=features,
        )
        ledger = BudgetLedger.start()
        with _spawn_demo_worker(fixed_mode=False) as worker:
            def _exec(cand: dict[str, Any], _w=worker, _op=contract.operation_id, _fx=fx_prof, _dp=dep_prof, _pf=profile_id) -> EvaluationResult:
                return _w.evaluate(
                    operation_id=_op,
                    candidate=cand,
                    fixture_profile_id=_fx,
                    dependency_profile_id=_dp,
                    observation_profile_id=_pf,
                )

            search = run_bounded_search(
                compiled=compiled,
                ledger=ledger,
                execute_candidate=_exec,
                matches_target=lambda r, _t=target, _p=predicate: matches_normalized_symptom(r, _t) and _p.check_fn(r, _t),
                is_other_failure=lambda r, _t=target: is_different_failure(r, _t),
            )
            assert search.found_candidate is not None, f"{profile_id} failed search"

            # Strategy D minimization inside the SAME budget ledger
            min_res = reduce_candidate(
                initial=search.found_candidate,
                ledger=ledger,
                execute_candidate=_exec,
                preserves_failure=lambda r, _t=target, _p=predicate: matches_normalized_symptom(r, _t) and _p.check_fn(r, _t),
            )

            with _spawn_demo_worker(fixed_mode=False) as fresh_worker:
                ver = verify_five_runs(
                    candidate=min_res.candidate,
                    target=target,
                    predicate=predicate,
                    ledger=ledger,
                    image_digest=DEMO_IMAGE_DIGEST,
                    run_on_persistent=_exec,
                    run_on_fresh_worker=lambda cand, _fw=fresh_worker, _op=contract.operation_id, _fx=fx_prof, _dp=dep_prof, _pf=profile_id: _fw.evaluate(
                        operation_id=_op,
                        candidate=cand,
                        fixture_profile_id=_fx,
                        dependency_profile_id=_dp,
                        observation_profile_id=_pf,
                    ),
                )
            assert ver.result == ReplayOutcome.SAME_FAILURE_VERIFIED
            assert ver.matching_runs == 5 and ver.total_runs == 5
            assert ver.fresh_worker_used is True
            assert ver.attempts <= 100

        # Non-circular oracle check: fixed build MUST NOT reproduce the failure!
        with _spawn_demo_worker(fixed_mode=True) as fixed_worker:
            fixed_res = fixed_worker.evaluate(
                operation_id=contract.operation_id,
                candidate=min_res.candidate,
                fixture_profile_id=fx_prof,
                dependency_profile_id=dep_prof,
                observation_profile_id=profile_id,
            )
            assert not (
                matches_normalized_symptom(fixed_res, target)
                and predicate.check_fn(fixed_res, target)
            ), f"Fixed build unexpectedly matched defect for {profile_id}"


@pytest.mark.integration
def test_a_b_a_reset_probe_and_different_cause_negative_control() -> None:
    target = SafeFailure(FailureKind.EXCEPTION, 12, "exc_arithmetic", "handler", (12, 18))
    reg = _build_registry()
    strict_pred = reg.resolve("pred_boundary_empty", "1.0")
    symptom_pred = reg.resolve("pred_symptom_only", "1.0")
    assert strict_pred is not None and symptom_pred is not None

    with _spawn_demo_worker(fixed_mode=False) as w:
        # A -> B -> A contamination probe
        res_a1 = w.evaluate(
            operation_id=12,
            candidate={"quantity": 2, "discount_cents": 100},
            fixture_profile_id="state_good",
            dependency_profile_id="dep_ok",
            observation_profile_id="boundary_v1",
        )
        res_b = w.evaluate(
            operation_id=12,
            candidate={"quantity": 0, "discount_cents": 0},
            fixture_profile_id="state_good",
            dependency_profile_id="dep_ok",
            observation_profile_id="boundary_v1",
        )
        res_a2 = w.evaluate(
            operation_id=12,
            candidate={"quantity": 2, "discount_cents": 100},
            fixture_profile_id="state_good",
            dependency_profile_id="dep_ok",
            observation_profile_id="boundary_v1",
        )
        assert res_a1.app_outcome == AppOutcome.OK
        assert res_b.exception_class_id == "exc_arithmetic"
        assert res_a2.app_outcome == AppOutcome.OK
        assert res_a1.http_status == res_a2.http_status

        # Different-cause negative control: discount_cents=999 raises DemoDiscountBoundaryError
        # Same exception_code ("exc_arithmetic"), DIFFERENT phase & frames!
        res_other = w.evaluate(
            operation_id=12,
            candidate={"quantity": 2, "discount_cents": 999},
            fixture_profile_id="state_good",
            dependency_profile_id="dep_ok",
            observation_profile_id="boundary_v1",
        )
        assert res_other.exception_class_id == "exc_arithmetic"
        assert res_other.failure_phase_id == "discount_cap"
        assert not strict_pred.check_fn(res_other, target)

        # Symptom-only predicate NEVER promotes to same_failure_verified even at 5/5!
        ledger = BudgetLedger.start()
        with _spawn_demo_worker(fixed_mode=False) as fw:
            sym_ver = verify_five_runs(
                candidate={"quantity": 0, "discount_cents": 0},
                target=target,
                predicate=symptom_pred,
                ledger=ledger,
                image_digest=DEMO_IMAGE_DIGEST,
                run_on_persistent=lambda c: w.evaluate(
                    operation_id=12, candidate=c, fixture_profile_id="state_good",
                    dependency_profile_id="dep_ok", observation_profile_id="boundary_v1",
                ),
                run_on_fresh_worker=lambda c: fw.evaluate(
                    operation_id=12, candidate=c, fixture_profile_id="state_good",
                    dependency_profile_id="dep_ok", observation_profile_id="boundary_v1",
                ),
            )
        assert sym_ver.matching_runs == 5
        assert sym_ver.result == ReplayOutcome.SYMPTOM_MATCH


@pytest.mark.unit
def test_budget_ledger_4_of_5_inconclusive_and_strategy_errors() -> None:
    # Reserve last 5 executions strictly for final runs
    ledger = BudgetLedger(limits=SearchLimits(max_app_executions=10, final_repeat_count=5), start_monotonic=0.0)
    for i in range(5):
        ledger.reserve_execution(purpose="search", now=1.0)
    with pytest.raises(BudgetExceeded):
        ledger.reserve_execution(purpose="search", now=1.0)
    for i in range(5):
        ledger.reserve_execution(purpose="final", now=1.0)
    with pytest.raises(BudgetExceeded):
        ledger.reserve_execution(purpose="final", now=1.0)

    # 30 s final reserve blocks search at T+90s
    ledger_time = BudgetLedger(limits=SearchLimits(max_wall_seconds=120.0, final_time_reserve_seconds=30.0), start_monotonic=100.0)
    with pytest.raises(BudgetExceeded):
        ledger_time.reserve_execution(purpose="search", now=190.0)

    # Empty intersection and unsupported type fail explicitly
    contract = PublicOperationContract(
        operation_id=12,
        profile_id="boundary_v1",
        fields=(FieldContract("quantity", "int", 4, min_value=50, max_value=100),),
    )
    with pytest.raises(BTMError):
        compile_strategy(mode="C", public_contract=contract, approved_features=[[4, 0, 4]])  # 0 not in [50..100]
    with pytest.raises(BTMError):
        compile_strategy(
            mode="C",
            public_contract=PublicOperationContract(
                12, "boundary_v1", (FieldContract("x", "float", 4),)
            ),
        )

    # 4/5 (fresh worker mismatch) MUST yield inconclusive, never verified
    target = SafeFailure(FailureKind.EXCEPTION, 12, "exc_arithmetic", "handler", (12, 18))
    match_res = EvaluationResult(
        "msg_00000001", True, True, "clean", AppOutcome.APPLICATION_EXCEPTION,
        None, "exc_arithmetic", "handler", (12, 18), (), (), 1, "1.0",
    )
    ok_res = EvaluationResult(
        "msg_00000002", True, True, "clean", AppOutcome.OK,
        200, None, None, (), (), (), 1, "1.0",
    )
    pred = _build_registry().resolve("pred_boundary_empty", "1.0")
    assert pred is not None
    ver = verify_five_runs(
        candidate={"quantity": 0},
        target=target,
        predicate=pred,
        ledger=BudgetLedger.start(),
        image_digest=DEMO_IMAGE_DIGEST,
        run_on_persistent=lambda _: match_res,
        run_on_fresh_worker=lambda _: ok_res,
    )
    assert ver.matching_runs == 4 and ver.total_runs == 5
    assert ver.result == ReplayOutcome.INCONCLUSIVE

    def check_final(*, count=5, level=EvidenceLevel.REGISTERED_PREDICATE, late=False):
        budget = BudgetLedger.start()

        def fresh(_):
            if late:
                budget.start_monotonic -= budget.limits.max_wall_seconds + 1
            return match_res

        return verify_five_runs(
            candidate={"quantity": 0}, target=target, predicate=replace(pred, assessment_level=level),
            ledger=budget, image_digest=DEMO_IMAGE_DIGEST, required_runs=count,
            run_on_persistent=lambda _: match_res, run_on_fresh_worker=fresh,
        )

    with pytest.raises(ValueError, match="five"):
        check_final(count=1)
    with pytest.raises(ValueError, match="evidence level"):
        check_final(level=EvidenceLevel.NONE)
    late_result = check_final(late=True)
    assert late_result.budget_exhausted and late_result.result == ReplayOutcome.INCONCLUSIVE

    # Doc 19 §9.4 rejects invalid and unclamped >120_000 ms
    invalid_rec = type(ver)(**{**ver.__dict__, "result": ReplayOutcome.INVALID})
    with pytest.raises(Exception):
        to_cloud_replay_report(invalid_rec, replay_id="00000000-0000-4000-8000-000000000091", envelope_sha256="c" * 64)
    overrun_rec = type(ver)(**{**ver.__dict__, "elapsed_ms": 120_001})
    with pytest.raises(Exception):
        to_cloud_replay_report(overrun_rec, replay_id="00000000-0000-4000-8000-000000000091", envelope_sha256="c" * 64)


@pytest.mark.unit
def test_docker_sandbox_flags_and_fail_closed_preflight() -> None:
    args = build_docker_sandbox_args(image_ref=f"123456789012.dkr.ecr.us-east-1.amazonaws.com/btm@{DEMO_IMAGE_DIGEST}")
    for required_flag in (
        "--pull=never",
        "--platform",
        "--network",
        "none",
        "--user",
        "10001:10001",
        "--cap-drop",
        "ALL",
        "no-new-privileges",
        "--read-only",
        "--pids-limit",
        "64",
        "--log-driver",
        "--restart",
        "BTM_REPLAY_MODE=1",
    ):
        assert required_flag in args
    assert "-t" not in args and "--privileged" not in args

    with pytest.raises(SandboxError):
        build_docker_sandbox_args(image_ref="demo:latest")

    pf = inspect_docker_preflight()
    if not pf.qualified:
        with pytest.raises(SandboxError):
            require_docker_sandbox_for_public_replay()


@pytest.mark.integration
def test_e001_compare_b_z_c_equal_budgets() -> None:
    """Compare public-schema B, static-hint Z, and approved-feature C under equal ceilings."""
    contract = PublicOperationContract(
        operation_id=12,
        profile_id="boundary_v1",
        fields=(
            FieldContract("quantity", "int", 4, min_value=0, max_value=100),
            FieldContract("discount_cents", "int", 6, min_value=0, max_value=1000),
        ),
    )
    target = SafeFailure(FailureKind.EXCEPTION, 12, "exc_arithmetic", "handler", (12, 18))
    pred = _build_registry().resolve("pred_boundary_empty", "1.0")
    assert pred is not None

    arms = (
        ("B", (), ()),
        ("Z", (), ({"quantity": 0, "discount_cents": 0},)),
        ("C", [[4, 0, 4], [6, 0, 4]], ()),
    )
    results: dict[str, tuple[bool, int]] = {}
    with _spawn_demo_worker(fixed_mode=False) as w:
        for mode, feats, hints in arms:
            compiled = compile_strategy(
                mode=mode,
                public_contract=contract,
                approved_features=feats,
                static_hint_boundaries=hints,
            )
            ledger = BudgetLedger.start()
            outcome = run_bounded_search(
                compiled=compiled,
                ledger=ledger,
                execute_candidate=lambda c, _w=w: _w.evaluate(
                    operation_id=12,
                    candidate=c,
                    fixture_profile_id="state_good",
                    dependency_profile_id="dep_ok",
                    observation_profile_id="boundary_v1",
                ),
                matches_target=lambda r: matches_normalized_symptom(r, target) and pred.check_fn(r, target),
                is_other_failure=lambda r: is_different_failure(r, target),
            )
            assert ledger.executions_used <= 95
            results[mode] = (outcome.found_candidate is not None, outcome.candidates_tried)

    assert results["C"][0] is True
    assert results["Z"][0] is True
    assert results["B"][0] is True
    assert results["C"][1] <= 5

