"""Select a diverse subset of reviewed, public fixtures for offline conformance tests."""

from collections.abc import Sequence


def select_public_cases(cases: Sequence[bytes], limit: int = 95) -> list[int]:
    """Greedy coverage of bytes and adjacent pairs, with source order breaking ties.

    Pass a shuffled public corpus. No labels, incident payloads or filenames are needed.
    Bound memory and work independently of the application execution budget.
    """
    if not 0 <= limit <= 95 or len(cases) > 4096:
        raise ValueError("Unsupported corpus size or sample budget")
    if any(len(raw) > 4096 for raw in cases) or sum(map(len, cases)) > 2**20:
        raise ValueError("Public corpus byte limit exceeded")
    features: dict[int, set[int]] = {}
    seen: set[bytes] = set()
    for index, raw in enumerate(cases):
        if raw in seen:
            continue
        seen.add(raw)
        tokens = set(raw)
        tokens.update(256 + (a << 8) + b for a, b in zip(raw, raw[1:]))
        tokens.add(65792 + len(raw).bit_length())
        features[index] = tokens
    selected: list[int] = []
    while features and len(selected) < limit:
        best = max(features, key=lambda i: len(features[i]))
        selected.append(best)
        new = features.pop(best)
        for tokens in features.values():
            tokens.difference_update(new)
    return selected


def differential_flags(target: str, peers: tuple[str, ...]) -> tuple[int | None, ...]:
    """Compare opaque binary observations to independent peers. None means abstain."""
    if len(peers) < 2 or any(len(row) != len(target) for row in peers):
        raise ValueError("Expected at least two aligned peer runs")
    flags: list[int | None] = []
    for i, observed in enumerate(target):
        votes = [row[i] for row in peers]
        majority = next((v for v in ("y", "n") if votes.count(v) > len(peers) // 2), None)
        if observed not in ("y", "n") or majority is None:
            flags.append(None)
        else:
            flags.append(int(observed != majority))
    return tuple(flags)


def public_case_batches(
    peers: tuple[str, ...], *, seed: int, prioritize: bool = True, size: int = 95
) -> tuple[tuple[int, ...], ...]:
    """Order a finite public suite without using target responses or expected labels.

    Earlier implementations supply a reusable disagreement signal. Retain random
    order within strata. Independent offline batches never reset a replay ledger.
    """
    import random

    if len(peers) < 2 or not 1 <= size <= 95:
        raise ValueError("Expected two or more peer runs and a bounded batch size")
    count = len(peers[0])
    if not 0 < count <= 4096 or any(len(row) != count or set(row) - set("yn?") for row in peers):
        raise ValueError("Invalid or misaligned public observations")
    order = list(range(count))
    random.Random(seed).shuffle(order)
    if prioritize:

        def priority(index: int) -> int:
            votes = [row[index] for row in peers]
            return min(votes.count("y"), votes.count("n"))

        order.sort(key=priority, reverse=True)
    return tuple(tuple(order[start : start + size]) for start in range(0, count, size))


def public_case_alerts(target: str, peers: tuple[str, ...]) -> tuple[set[int], set[int]]:
    """Separate majority disagreements from unexpected application exceptions.

    Unexpected parser exceptions are review signals, never verified regressions.
    Transport errors must fail the batch before reaching this function.
    """
    if set(target) - set("ynikts?"):
        raise ValueError("Unknown observation code")
    flags = differential_flags(target, peers)
    return (
        {i for i, flag in enumerate(flags) if flag == 1},
        {i for i, code in enumerate(target) if code not in "yn"},
    )
