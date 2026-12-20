"""Independent parser holdout. No labels enter either scheduler or peer vote."""

import argparse
import json
import zipfile
from pathlib import Path
from experiments.conformance import LOCK, ROOT, checked, encode, run, IMAGE
from btm.corpus import public_case_batches, differential_flags, public_case_alerts

DRAW = json.loads(Path(__file__).with_name("unseen-lock.json").read_bytes())


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--fetch", action="store_true")
    parser.add_argument(
        "--limit",
        type=int,
        help="Run only this many distinct public inputs per target without scoring",
    )
    parser.add_argument(
        "--uniform", action="store_true", help="Disable prioritization in a limited run"
    )
    args = parser.parse_args()
    fetch = args.fetch
    if args.uniform and args.limit is None:
        parser.error("--uniform requires --limit")
    ROOT.mkdir(parents=True, exist_ok=True)
    archive = checked("suite.zip", LOCK, fetch)
    wheels = {
        n: checked(n + ".whl", row, fetch).read_bytes()
        for n, row in {**LOCK["wheels"], **DRAW["wheels"]}.items()
    }
    if fetch:
        return
    with zipfile.ZipFile(archive) as z:
        files = sorted(
            i.filename
            for i in z.infolist()
            if "/test_parsing/" in i.filename
            and i.file_size <= 4096
            and Path(i.filename).name.startswith(("y_", "n_"))
        )
        cases = [encode(z.read(f)) for f in files]
    if args.limit is not None and not 1 <= args.limit <= len(files):
        parser.error("Invalid public case limit")
    panel = {n: run(n, wheels[n], cases) for n in LOCK["wheels"]}
    if any("?" in row for row in panel.values()):
        raise RuntimeError("Incomplete reference run")
    voters = tuple(panel[n] for n in LOCK["projects"])
    peers = tuple(panel.values())
    results = {}
    for offset, name in enumerate(DRAW["wheels"]):
        seed = DRAW["seed"] + offset
        plans = {
            key: public_case_batches(peers, seed=seed, prioritize=prioritize)
            for key, prioritize in (("random", False), ("guided", True))
        }

        # Separate workers for both first batches and every subsequent guided batch.
        def execute(indices):
            return run(name, wheels[name], [cases[i] for i in indices], detailed=True)

        if args.limit is not None:
            strategy = "random" if args.uniform else "guided"
            ids = [i for batch in plans[strategy] for i in batch][: args.limit]
            out = "".join(execute(ids[start : start + 95]) for start in range(0, len(ids), 95))
            votes = tuple("".join(peer[i] for i in ids) for peer in voters)
            alerts, exceptions = public_case_alerts(out, votes)
            results[name] = dict(
                inputs=len(ids),
                strategy=strategy,
                errors=out.count("?"),
                disagreements=sorted(ids[i] for i in alerts),
                unexpected=sorted(ids[i] for i in exceptions),
            )
            print(name, len(ids), len(alerts), len(exceptions), flush=True)
            continue
        runs = [(batch, execute(batch)) for plan in plans.values() for batch in plan]
        reference = run(name, wheels[name], cases[::-1], detailed=True)[::-1]
        for ids, out in runs:
            if out != "".join(reference[i] for i in ids):
                raise RuntimeError("Order-dependent parser result")
        flags = differential_flags(reference, voters)
        # Only now unblind the public expectations.
        deviations = {i for i, x in enumerate(reference) if x != Path(files[i]).name[0]}
        alerts, exceptions = public_case_alerts(reference, voters)
        detected = alerts | exceptions
        row = dict(
            total=len(files),
            deviations=len(deviations),
            errors=reference.count("?"),
            exceptions={code: reference.count(code) for code in "ikts?" if code in reference},
            label_mismatches=len(deviations - exceptions),
            abstentions=flags.count(None),
            false_alerts=len(detected - deviations),
        )
        for key, plan in plans.items():
            seen = set()
            counts = []
            for batch in plan:
                seen.update(batch)
                counts.append(len(seen & deviations & detected))
            row[key] = counts
            ordered = [i for batch in plan for i in batch]
            checkpoint = (len(files) * 95 + 99) // 100
            row[key + "_label_hits"] = [
                len(set(ordered[:n]) & deviations & alerts)
                for n in (95, 190, checkpoint, len(files))
            ]
            row[key + "_95pct"] = len(set(ordered[:checkpoint]) & deviations & detected)
        results[name] = row
        print(name, row, flush=True)
    receipt = dict(seed=DRAW["seed"], image=IMAGE, results=results)
    filename = (
        "unseen.json"
        if args.limit is None
        else f"scan-{args.limit}-{'uniform' if args.uniform else 'guided'}.json"
    )
    (ROOT / filename).write_text(json.dumps(receipt, indent=2) + "\n")
    if any(r["errors"] for r in results.values()):
        raise SystemExit("Review unclassified exceptions separately. Review adapter compatibility.")


if __name__ == "__main__":
    main()
