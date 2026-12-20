"""Finite, fictional examples of ambiguity in structural incident evidence."""
from dataclasses import dataclass
from itertools import product


@dataclass(frozen=True)
class Case:
    title: str
    operation: str
    fields: tuple[str, str]
    values: tuple[tuple[str, ...], tuple[str, ...]]
    causes: tuple[str, str]
    controls: tuple[str, str]
    symptom: str
    policies: tuple[str, str]


CASES = (
    Case("Cart total", "POST /quote", ("quantity", "discount"),
         (("1", "2", "0"), ("0", "2", "3")),
         ("Empty order", "Discount covers total"),
         ("Require a positive quantity", "Cap discounts below subtotal"),
         "ZERO_TOTAL",
         ("quantity_zero", "has_discount")),
    Case("Retry window", "POST /reserve", ("primary", "fallback"),
         (("ready", "slow"), ("ready", "slow")),
         ("Primary timed out", "Fallback timed out"),
         ("Bound the primary wait", "Bound the fallback wait"),
         "WAIT_EXPIRED",
         ("primary_slow", "fallback_slow")),
    Case("Profile cache", "GET /profile", ("row", "region"),
         (("found", "absent"), ("set", "null")),
         ("Missing row", "Null field"),
         ("Handle the missing row", "Handle the null region"),
         "LOOKUP_FAILED",
         ("row_present", "region_present")),
)


def execute(index, pair):
    """Execute the toy rule and return the public symptom. No captured traffic."""
    a, b = pair
    if index == 0:
        failed = int(a) * 2 - int(b) == 0
    elif index == 1:
        failed = "slow" in pair
    else:
        failed = a == "absent" or b == "null"
    return CASES[index].symptom if failed else "OK"


def classify(index, pair):
    """Independent domain labels used solely by the toy evaluator."""
    a, b = pair
    if index == 0:
        return 0 if int(a) == 0 else 1
    if index == 1:
        return 0 if a == "slow" else 1
    return 0 if a == "absent" else 1


def patched(index, pair, patch):
    """Two deliberately partial toy repairs per case, evaluated without labels."""
    a, b = pair
    if index == 0:
        if patch == 0 and int(a) == 0:
            return "REJECT_EMPTY"
        if patch == 1 and int(a) > 0:
            b = str(min(int(b), 2 * int(a) - 1))
    elif index == 1:
        if patch == 0 and a == "slow":
            return "PRIMARY_RETRY"
        if patch == 1 and a == "ready" and b == "slow":
            return "FALLBACK_RETRY"
    elif patch == 0 and a == "absent":
        return "CREATE_PROFILE"
    elif patch == 1 and a == "found" and b == "null":
        return "DEFAULT_REGION"
    return execute(index, (a, b))


EXPECTED = (("REJECT_EMPTY", "OK"), ("PRIMARY_RETRY", "FALLBACK_RETRY"),
            ("CREATE_PROFILE", "DEFAULT_REGION"))


def project(index, pair, policy):
    case = CASES[index]
    if policy == 0:
        return ()
    options = ((pair[0] == "0", pair[1] != "0"),
               (pair[0] == "slow", pair[1] == "slow"),
               (pair[0] == "found", pair[1] == "set"))
    return (case.policies[policy - 1], options[index][policy - 1])


def challenge(index, policy=0):
    case = CASES[index]
    groups = {}
    attempts = failures = 0
    samples = {}
    for pair in product(*case.values):
        outcome = execute(index, pair)
        attempts += 1
        if outcome == "OK":
            continue
        failures += 1
        cause = classify(index, pair)
        key = (case.operation, outcome, project(index, pair, policy))
        groups.setdefault(key, {}).setdefault(cause, pair)
        samples.setdefault(cause, pair)
    conflict = next((g for g in groups.values() if len(g) > 1), None)
    witnesses = conflict or samples
    matrix = [[patched(index, pair, patch) == EXPECTED[index][cause]
               for patch in range(2)] for cause, pair in sorted(witnesses.items())]
    return dict(example=case.title, policy=policy, attempts=attempts,
                failures=failures, groups=len(groups), collision=bool(conflict),
                repair_calls=sum(map(len, matrix)), repairs=matrix,
                split=bool(conflict) and matrix == [[True, False], [False, True]],
                witnesses=[dict(inputs=list(witnesses[i]), label=case.causes[i],
                                feature=list(project(index, witnesses[i], policy)))
                           for i in sorted(witnesses)])
