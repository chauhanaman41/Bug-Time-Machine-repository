"""Blind synthetic replay experiment. Run from the checkout with the product environment."""

import argparse
import json
import random
import secrets
from collections import Counter

from btm.contracts.common import AppOutcome, FailureKind
from btm.contracts.replay import EvaluationResult, SafeFailure
from btm.privacy import extract_integer_bucket
from btm.reconstruction import BudgetLedger, run_bounded_search
from btm.strategy_compiler import FieldContract, PublicOperationContract, compile_strategy
from btm.verification import is_different_failure, matches_normalized_symptom


def evaluate(seed, compare=False, previous=False):
    rng = random.Random(seed)
    target = SafeFailure(FailureKind.EXCEPTION, 33, "exc_arithmetic", "handler", (33, 44))
    contract = PublicOperationContract(33, "billing", (FieldContract("units", "int", 4, 1, 1000),))
    scores = {arm: Counter() for arm in ("B", "C")}
    baseline = "_previous" if previous else "_original"
    if compare:
        scores.update({arm + baseline: Counter() for arm in ("B", "C")})
    pairs = {"B": Counter(), "C": Counter()}
    for family in ("threshold", "exact", "multiple"):
        for point in rng.sample(range(2, 1001), 12):
            # Generate an incident from a private defect. The search sees only the
            # public domain, execution results and, for C, a coarse observation.
            def fails(x):
                if family == "threshold":
                    return x >= point
                if family == "exact":
                    return x == point
                return x % point == 0

            def worker(candidate, control=False):
                x = candidate["units"]
                cause = 44 if not control and fails(x) else 45 if x % 7 == 0 else None
                return EvaluationResult(
                    "msg_00000001",
                    True,
                    True,
                    "clean",
                    AppOutcome.APPLICATION_EXCEPTION if cause else AppOutcome.OK,
                    None if cause else 200,
                    "exc_arithmetic" if cause else None,
                    "handler" if cause else None,
                    (33, cause) if cause else (),
                    (),
                    (),
                    1,
                    "1.0",
                )

            results = {}
            for label, counter in scores.items():
                arm = label[0]
                compiled = compile_strategy(
                    mode=arm,
                    enhanced=previous or label == arm,
                    previous=previous and label != arm,
                    public_contract=contract,
                    approved_features=[[4, 0, extract_integer_bucket(point)]] if arm == "C" else [],
                )
                for control in (False, True):
                    result = run_bounded_search(
                        compiled=compiled,
                        ledger=BudgetLedger.start(),
                        execute_candidate=lambda c: worker(c, control),
                        matches_target=lambda r: matches_normalized_symptom(r, target),
                        is_other_failure=lambda r: is_different_failure(r, target),
                    )
                    hit = result.found_candidate is not None
                    if control:
                        counter["false_matches"] += int(hit)
                        counter["controls"] += 1
                    else:
                        results[label] = hit
                        counter["attempts"] += result.candidates_tried
                        counter["trials"] += 1
                        counter[family] += int(hit)
                        counter["hits"] += int(hit)
            if compare:
                for arm in pairs:
                    delta = int(results[arm]) - int(results[arm + baseline])
                    pairs[arm][{0: "tie", 1: "gain", -1: "loss"}[delta]] += 1
    return {"seed": seed, "scores": scores, "pairs": pairs if compare else {}}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", type=int, default=secrets.randbits(32))
    parser.add_argument("--compare", action="store_true")
    parser.add_argument("--previous", action="store_true")
    args = parser.parse_args()
    print(json.dumps(evaluate(args.seed, args.compare or args.previous, args.previous)))
