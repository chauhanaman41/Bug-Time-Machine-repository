"""Real restricted Docker H3 container replay verification (Doc 15 §§5-6, 9, Doc 23).

Requires a qualified linux/amd64 cgroupv2 Docker daemon and locally built image
referenced by `BTM_DEMO_IMAGE_REF` (pinned `@sha256:...` or `--build` local digest).
"""

from __future__ import annotations

import os
import subprocess
from typing import Any

import pytest

from btm.contracts.common import (
    AppOutcome,
    EvidenceLevel,
    FailureKind,
    ReplayOutcome,
)
from btm.contracts.replay import EvaluationResult, SafeFailure
from btm.minimization import reduce_candidate
from btm.parameter_dictionary import DEMO_IMAGE_DIGEST
from btm.reconstruction import BudgetLedger, run_bounded_search
from btm.replay import (
    NDJSONWorkerClient,
    build_docker_sandbox_args,
    inspect_docker_preflight,
)
from btm.strategy_compiler import FieldContract, PublicOperationContract, compile_strategy
from btm.verification import (
    RegisteredPredicate,
    is_different_failure,
    matches_normalized_symptom,
    verify_five_runs,
)


def _resolve_local_demo_image() -> str | None:
    env_ref = os.environ.get("BTM_DEMO_IMAGE_REF")
    if env_ref and "@sha256:" in env_ref:
        return env_ref
    return None


def _docker_worker(image_ref: str) -> NDJSONWorkerClient:
    cmd = build_docker_sandbox_args(image_ref=image_ref)
    client = NDJSONWorkerClient(cmd, isolation_label="docker_h3_restricted")
    client.start()
    client.hello(
        expected_build_id="demo_orders_v1",
        expected_image_manifest_digest=DEMO_IMAGE_DIGEST,
        operation_id=12,
        startup_timeout=20.0,
    )
    return client


@pytest.mark.replay
def test_docker_h3_sandbox_constraints_and_e001_3_of_3() -> None:
    preflight = inspect_docker_preflight()
    image_ref = _resolve_local_demo_image()
    if not preflight.qualified or image_ref is None:
        pytest.skip("Set BTM_DEMO_IMAGE_REF=<repo>@sha256:... on a qualified Docker H3 host.")

    # 1. Verify enforced runtime isolation inside the restricted container.
    probe_cmd = build_docker_sandbox_args(image_ref=image_ref)
    # Override entrypoint strictly to run an internal read-only self-probe using python -c.
    probe_cmd.insert(probe_cmd.index(image_ref), "--entrypoint")
    probe_cmd.insert(probe_cmd.index(image_ref), "python")
    probe_script = (
        "import os, socket, json; "
        "ro_blocked = False; "
        "\ntry:\n open('/app/ro_probe','w').close()\nexcept OSError:\n ro_blocked = True\n"
        "net_blocked = False; "
        "\ntry:\n s=socket.socket(); s.settimeout(1); s.connect(('1.1.1.1', 53))\nexcept OSError:\n net_blocked = True\n"
        "aws_env = [k for k in os.environ if k.startswith('AWS_')]; "
        "print(json.dumps({'uid': os.getuid(), 'ro_blocked': ro_blocked, "
        "'net_blocked': net_blocked, 'docker_sock': os.path.exists('/var/run/docker.sock'), "
        "'aws_env': aws_env, 'no_new_privs': 'NoNewPrivs:\\t1' in open('/proc/self/status').read()}))"
    )
    probe_cmd.extend(["-c", probe_script])
    probe = subprocess.run(probe_cmd, capture_output=True, text=True, timeout=20, check=True)
    import json

    obs = json.loads(probe.stdout.strip())
    assert obs["uid"] == 10001
    assert obs["ro_blocked"] is True
    assert obs["net_blocked"] is True
    assert obs["docker_sock"] is False
    assert obs["aws_env"] == []
    assert obs["no_new_privs"] is True

    # 2. Execute E001 3/3 strictly inside restricted Doc 15 §6.1 Docker containers!
    cases = [
        (
            "boundary_v1",
            PublicOperationContract(
                12,
                "boundary_v1",
                (
                    FieldContract("quantity", "int", 4, min_value=0, max_value=100),
                    FieldContract("discount_cents", "int", 6, min_value=0, max_value=1000),
                ),
            ),
            [[4, 0, 4], [6, 0, 4]],
            SafeFailure(FailureKind.EXCEPTION, 12, "exc_arithmetic", "handler", (12, 18)),
            "state_good",
            "dep_ok",
            RegisteredPredicate(
                "pred_boundary_empty", "1.0", "demo_orders", "boundary_v1", "1.0",
                DEMO_IMAGE_DIGEST, EvidenceLevel.INDEPENDENT_ORACLE,
                lambda r, _: r.exception_class_id == "exc_arithmetic" and r.normalized_frame_ids == (12, 18),
            ),
        ),
        (
            "dependency_failure_v1",
            PublicOperationContract(
                13,
                "dependency_failure_v1",
                (FieldContract("quantity", "int", 4, min_value=1, max_value=50),),
                dependency_ids=(8,),
            ),
            [[4, 0, 5]],
            SafeFailure(FailureKind.DEPENDENCY_FAILURE, 13, "exc_dependency_timeout", "dependency", (13, 21)),
            "state_good",
            "dep_timeout",
            RegisteredPredicate(
                "pred_dep_timeout", "1.0", "demo_orders", "dependency_failure_v1", "1.0",
                DEMO_IMAGE_DIGEST, EvidenceLevel.INDEPENDENT_ORACLE,
                lambda r, _: r.exception_class_id == "exc_dependency_timeout" and r.normalized_frame_ids == (13, 21),
            ),
        ),
        (
            "state_dependent_v1",
            PublicOperationContract(
                14,
                "state_dependent_v1",
                (FieldContract("include_region", "bool", 9),),
                state_schema_id="state_null_region",
            ),
            [[9, 0, 1]],
            SafeFailure(FailureKind.STATE_FAILURE, 14, "exc_state_null", "state_read", (14, 31)),
            "state_null_region",
            "dep_ok",
            RegisteredPredicate(
                "pred_state_null", "1.0", "demo_orders", "state_dependent_v1", "1.0",
                DEMO_IMAGE_DIGEST, EvidenceLevel.INDEPENDENT_ORACLE,
                lambda r, _: r.exception_class_id == "exc_state_null" and r.normalized_frame_ids == (14, 31),
            ),
        ),
    ]

    for profile_id, contract, features, target, fx_prof, dep_prof, pred in cases:
        compiled = compile_strategy(mode="C", public_contract=contract, approved_features=features)
        ledger = BudgetLedger.start()
        with _docker_worker(image_ref) as w1:
            def _exec(cand: dict[str, Any], _w=w1, _op=contract.operation_id, _fx=fx_prof, _dp=dep_prof, _pf=profile_id) -> EvaluationResult:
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
                matches_target=lambda r, _t=target, _p=pred: matches_normalized_symptom(r, _t) and _p.check_fn(r, _t),
                is_other_failure=lambda r, _t=target: is_different_failure(r, _t),
            )
            assert search.found_candidate is not None, f"Docker E001 failed: {profile_id}"

            reduced = reduce_candidate(
                initial=search.found_candidate,
                ledger=ledger,
                execute_candidate=_exec,
                preserves_failure=lambda r, _t=target, _p=pred: matches_normalized_symptom(r, _t) and _p.check_fn(r, _t),
            )

            with _docker_worker(image_ref) as w2:
                ver = verify_five_runs(
                    candidate=reduced.candidate,
                    target=target,
                    predicate=pred,
                    ledger=ledger,
                    image_digest=DEMO_IMAGE_DIGEST,
                    run_on_persistent=_exec,
                    run_on_fresh_worker=lambda c, _fw=w2, _op=contract.operation_id, _fx=fx_prof, _dp=dep_prof, _pf=profile_id: _fw.evaluate(
                        operation_id=_op,
                        candidate=c,
                        fixture_profile_id=_fx,
                        dependency_profile_id=_dp,
                        observation_profile_id=_pf,
                    ),
                )
            assert ver.result == ReplayOutcome.SAME_FAILURE_VERIFIED
            assert ver.matching_runs == 5 and ver.total_runs == 5
            assert ver.fresh_worker_used is True

            # Verify A -> B -> A reset inside container
            if profile_id == "boundary_v1":
                a1 = _exec({"quantity": 2, "discount_cents": 10})
                b1 = _exec({"quantity": 0, "discount_cents": 0})
                a2 = _exec({"quantity": 2, "discount_cents": 10})
                assert a1.app_outcome == AppOutcome.OK and a2.app_outcome == AppOutcome.OK
                assert b1.exception_class_id == "exc_arithmetic"
