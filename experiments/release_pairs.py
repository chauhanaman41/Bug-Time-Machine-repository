"""Run selected upstream regression pairs using pinned wheels inside isolated Docker."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import urllib.request

from btm.contracts.common import AppOutcome, EvidenceLevel, FailureKind, ReplayOutcome
from btm.contracts.replay import EvaluationResult, SafeFailure
from btm.privacy import extract_integer_bucket
from btm.reconstruction import BudgetLedger, run_bounded_search
from btm.strategy_compiler import FieldContract, PublicOperationContract, compile_strategy
from btm.verification import RegisteredPredicate, matches_normalized_symptom, verify_five_runs

IMAGE = "btm-demo@sha256:f2acfaecd919681a3c91f539251b81b03b2c56a468adad7bc5598a33e7b49719"
LOCK = Path(__file__).with_name("external-lock.json")
# Public range, incident witness (bucket only to C), healthy input.
CASES = {"more-itertools": (-8, 8, -2, 2), "boltons": (0, 8, 0, 1), "num2words": (20, 22, 21, 22)}
WORKER = """
import sys,json
path='/tmp/lib.whl'
with open(path,'wb') as f:
    f.write(sys.stdin.buffer.read())
sys.path.insert(0,path)
name, arg = sys.argv[1:]
n=int(arg)
if name=='more-itertools':
    from more_itertools import sliced
    try:
        answer=list(sliced([1,2],n))
    except ValueError:
        answer='invalid'
elif name=='boltons':
    from boltons.iterutils import split
    parts=split(tuple(range(4)),sep=2,maxsplit=n)
    answer=[type(parts[0]).__name__,parts]
else:
    from num2words import num2words
    answer=num2words(n,lang='it')
print(json.dumps(answer))
"""


def wheel(row, fetch):
    name = row["file"]
    if not re.fullmatch(r"[a-zA-Z0-9_.-]+\.whl", name):
        raise ValueError("Invalid filename")
    path = Path(".build/external") / name
    if fetch:
        if not row["url"].startswith("https://files.pythonhosted.org/packages/"):
            raise ValueError("Unexpected host")
        with urllib.request.urlopen(row["url"], timeout=20) as response:
            data = response.read(500000)
    else:
        data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != row["sha256"]:
        raise ValueError("Wheel digest mismatch")
    if fetch:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    return data


def expected(name, n):
    if name == "more-itertools":
        return "invalid" if n <= 0 else [[1], [2]] if n == 1 else [[1, 2]]
    if name == "boltons":
        return ["list", [[0, 1], [3]] if n else [[0, 1, 2, 3]]]
    return ["venti", "ventuno", "ventidue"][n - 20]


def invoke(name, data, n):
    cmd = [
        "docker",
        "run",
        "--rm",
        "--pull=never",
        "--network=none",
        "--read-only",
        "--tmpfs",
        "/tmp:rw,noexec,nosuid,size=16m",
        "--user",
        "10001:10001",
        "--cap-drop=ALL",
        "--security-opt=no-new-privileges:true",
        "--pids-limit=64",
        "--cpus=1",
        "--memory=256m",
        "-i",
        "--entrypoint",
        "python",
        IMAGE,
        "-I",
        "-B",
        "-c",
        WORKER,
        name,
        str(n),
    ]
    p = subprocess.run(cmd, input=data, capture_output=True, timeout=5)
    if p.returncode or len(p.stdout) > 512:
        raise RuntimeError("Worker unavailable")
    return json.loads(p.stdout) == expected(name, n)


def trial(name, old, fixed, mode):
    lo, hi, witness, healthy = CASES[name]
    gates = [
        not invoke(name, old, witness),
        invoke(name, fixed, witness),
        invoke(name, old, healthy),
        invoke(name, fixed, healthy),
    ]
    info = dict(project=name, mode=mode, controls=gates, passed=False)
    if not all(gates):
        return info
    target = SafeFailure(FailureKind.INVARIANT_VIOLATION, 1, "exc_contract", "handler", (1,))

    def evaluate(c):
        ok = invoke(name, old, c["n"])
        return EvaluationResult(
            "msg_00000001",
            True,
            True,
            "clean",
            AppOutcome.OK if ok else AppOutcome.REGISTERED_INVARIANT_FAILURE,
            None,
            None if ok else "exc_contract",
            None if ok else "handler",
            () if ok else (1,),
            (),
            (),
            1,
            "1.0",
        )

    ledger = BudgetLedger.start()
    compiled = compile_strategy(
        mode=mode,
        public_contract=PublicOperationContract(1, name, (FieldContract("n", "int", 4, lo, hi),)),
        approved_features=[[4, 0, extract_integer_bucket(witness)]] if mode == "C" else [],
    )
    search = run_bounded_search(
        compiled=compiled,
        ledger=ledger,
        execute_candidate=evaluate,
        matches_target=lambda r: matches_normalized_symptom(r, target),
        is_other_failure=lambda _: False,
    )
    info.update(attempts=search.candidates_tried, compiler=compiled.compiler_version)
    candidate = search.found_candidate
    if candidate is not None:
        digest = IMAGE.split("@")[1]
        predicate = RegisteredPredicate(
            "pred_contract",
            "1.0",
            "external",
            name,
            "1.0",
            digest,
            EvidenceLevel.INDEPENDENT_ORACLE,
            lambda r, t: r.app_outcome == AppOutcome.REGISTERED_INVARIANT_FAILURE,
        )
        record = verify_five_runs(
            candidate=candidate,
            target=target,
            predicate=predicate,
            ledger=ledger,
            image_digest=digest,
            run_on_persistent=evaluate,
            run_on_fresh_worker=evaluate,
        )
        corrected = invoke(name, fixed, candidate["n"])
        info.update(
            repeats=record.matching_runs,
            corrected=corrected,
            passed=corrected and record.result == ReplayOutcome.SAME_FAILURE_VERIFIED,
        )
    return info


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--fetch", action="store_true", help="Only populate the local wheel cache")
    args = parser.parse_args()
    rows = json.loads(LOCK.read_bytes())
    pairs = {name: [wheel(r, args.fetch) for r in rows if r["project"] == name] for name in CASES}
    if args.fetch:
        return
    results = []
    for name, pair in pairs.items():
        for mode in ("B", "C"):
            try:
                result = trial(name, *pair, mode)
            except (RuntimeError, subprocess.SubprocessError, ValueError, OSError) as exc:
                result = dict(project=name, mode=mode, passed=False, error=type(exc).__name__)
            results.append(result)
            print(json.dumps(result), flush=True)
    Path(".build/release-pairs.json").write_text(
        json.dumps(
            dict(
                image=IMAGE,
                lock_sha256=hashlib.sha256(LOCK.read_bytes()).hexdigest(),
                results=results,
            ),
            indent=2,
        )
        + "\n"
    )
    if not all(r["passed"] for r in results):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
