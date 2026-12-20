# How to build and qualify Bug Time Machine

> [Current local demo and commands](../SUBMISSION.md) | [Measured results and open gates](evidence/local_submission.md)

Use this guide from the project root. The first section works today. All later commands assume the relevant files, pinned tools, test cases and isolated hosts have been built. Do not interpret an empty suite, an executable on PATH or a design example as evidence.

## Available now

For Linux product testing, follow the [paired accuracy protocol](evidence/accuracy-review.md). The cached historical runner requires 16 prebuilt pilot images. It runs separately from the demo and offline unit suite.

Python 3.10+ with the standard library is sufficient for the terminal. Git is optional for revision comparison. Prefer Windows Terminal or a POSIX terminal with ANSI support. The product runtime target remains Python 3.12 on Linux amd64.

```text
python btm_tui.py
python btm_tui.py --plain
python btm_tui.py --snapshot
python btm_tui.py --tools
python btm_tui.py --lab
python -m unittest discover -s tests -v
python scripts/audit_docs.py
```

The [offline suite](../tests/test_console.py) covers the nine lab combinations, tab navigation, document access, plain layouts, all 17 command drafts, invalid input, import paths and Git counting. One test creates two commits in a temporary directory with a fictional local identity and cleans up after itself. It skips when Git is absent. Treat a skip as missing evidence for the Git feature. The suite is separate from production qualification.

The audit checks local Markdown links, fences, table widths, Python syntax, parseable JSON examples, selected storage and report invariants, task IDs, the Document 09 wire examples and the Document 13 golden digest. Its output is a list of findings or a clean summary. It cannot validate live infrastructure, every semantic claim or all embedded pseudocode.

### Console walkthrough

| Check | Steps | Expected observation |
| --- | --- | --- |
| First use | Open Lab. Enter, P, P, Enter. Repeat with both other cases. | Three illustrative collisions in the baseline. Cart total separates after one P. Retry window remains ambiguous with the fallback-only view. Each view runs four additional repair calls. |
| Navigation | Cycle Tab, arrows and 1–6. Use ?, Esc, q. Enter Docs, pick a file and chapter and scroll with brackets. | Active selection and title agree. Esc leaves a chapter. Exit restores cursor. |
| Small and plain | Try 56×16, 100×30 and smaller than minimum. Set NO_COLOR. Try --plain with j/k, blank line, /cancel and Ctrl+C. | Resize advice, line-mode actions, visible selection and no color dependence. |
| Input handling | Choose Submit report. Try an empty field, wrong UUID, shell metacharacters and a path containing a directory. Then use result.json and 00000000-0000-4000-8000-000000000001. | Invalid values never form a command. Valid draft places filename before --incident-id. No subprocess or AWS request runs. |
| Change map | Choose console.lab in Changes. In a disposable checkout with two commits compare HEAD~1 and HEAD after modifying, renaming and deleting distinct files. Also compare HEAD to itself. | Callers appear for the lab. Each changed record counts once, empty comparison returns zero. Missing revisions give recovery guidance. |
| Tool discovery | Select Setup. Remove an optional tool from a disposable shell PATH and refresh. | Tool becomes missing. No credential or version query. |

Before publishing UI-02, exercise every CLI action with deterministic fake service responses, explicit confirmation, stale identity, cancellation, network loss, invalid JSON, conflicting result codes, SIGINT, resize and EOF. Include terminal-control and secret canaries. Repeat the interactive matrix on native Windows and the qualified Linux host with a real pseudo-terminal. Test one non-English path and screen reader line mode. Verify no AWS or shell activity in offline mode.

## Tool selection

| Concern | Tool and job | Boundary |
| --- | --- | --- |
| Packaging | Python 3.12, uv, pyproject.toml, uv.lock, Git | Pin reviewed releases with license and platform checks. Isolate developer, worker and Lambda artifacts. |
| Public application | FastAPI, Pydantic, pure ASGI lifecycle plus explicit post-validation projection | Validate behavior against an uninstrumented baseline. No automatic request logging. |
| Contracts | Strict UTF-8 scanner, JSON Schema Draft 2020-12, typed validation, hashlib, cryptography | Reject duplicates before object construction. Enforce domain rules beyond schema shape. |
| Recorder | Linux AF_UNIX datagrams, sender credentials, monotonic clock, preallocated ring | Single enrolled emitter. Nonblocking send and bounded receiver. Compare struct codec later. |
| Reconstruction | Hypothesis strategies and shrinking, sqlite3, registered dependency doubles | Synthetic only. Disable example persistence. Host enforces real calls and time. |
| Replay | Docker Engine with verified limits, dedicated controller and original image | Check network, privileges, volumes, filesystem, cgroups and reset. No fallback to unrestricted execution. |
| UX | Standard-library terminal and planned Typer CLI | Shared operations and sanitized structured receipts. No shell command dispatch from forms. |
| Quality | pytest, Hypothesis, Ruff, mypy, coverage and static import checks | Keep expensive or live suites explicitly selected. Inspect logs and emitted artifacts for canaries. |
| Performance | Monotonic timers, process/cgroup metrics, psutil, controlled load generator, pyperf for microbenchmarks | Use an external load host and report offered, completed and dropped requests. |
| AWS | SAM CLI, CloudFormation, AWS CLI v2, boto3, botocore Stubber, cfn-lint | Use fake adapters first. Read [AWS operations](AWS_OPERATIONS.md) before any live work. |

## Implementation sequence for coding agents

### M0 • Prove the core idea

1. Inventory the checkout, operating system, tools and missing capabilities. Record a sanitized report with Git status if a checkout exists. Use [05](development/05.DEVELOPMENT_ENVIRONMENT.md) H0–H6. Native Windows may host the console. A WSL candidate needs separate Linux IPC, container and filesystem qualification.
2. Use [06](development/06.REPOSITORY_STRUCTURE.md) and [07](development/07.INITIALIZATION_GUIDE.md) to create the smallest package, policy, config and SAM smoke handler needed. Preserve the console. Review direct and transitive versions, generate and inspect the lock once on the selected Python patch. Keep runtime state outside the repository. Build an allowlisted context and record its digest.
3. Define strict contract types, limits, registry and a reference feature compiler. Pin fixtures, seeds, query strategy and oracle revisions before viewing holdout outcomes. Build one original FastAPI service exhibiting a numeric boundary defect, dependency timeout and SQLite null/existence defect. Keep original stimuli and fixed-build oracle outside worker mounts and generator imports.
4. Run a healthy control and genuine failure for each. Then replay with independent synthetic fixtures. Compare public-schema B, static-hint Z and approved-feature C/D separately under equal ceilings. Report all three cases and misses. Reserve five final executions within 100 calls and enough time within 120 seconds. Include one fresh worker. Abort a candidate by five seconds. Record attempts even after uncertain dispatch. Use the strict result table in [16](reproduction/16.VERIFICATION_ENGINE_SPEC.md).
5. Require three independently verified controlled cases before progressing through the milestone gate. Negative controls must include a different failure at the same site, missing evidence, policy denial and timeout. The teaching lab is excluded from scoring.

### M1 • Capture safely

Build an enrolled one-emitter SDK, supervisor, bounded IPC parser, ring, incident selection and atomic spool in that order. Require parity when the recorder is missing, full or dead. Confirm limits before sending and after receiving. Inject an invalid sender, duplicate sequence, stale epoch, fragment loss, overflow, application kill, recorder restart and disk exhaustion. Observe the source from a separate evaluator so invisible losses still count. Reconcile counters, completeness and recovery before benchmarking.

### M2 • Replay and connect the terminal

Implement the signed byte contract and local development keys, pinned registry, image verification, worker reset, candidate compiler, verifier, export and CLI. Keep local and cloud authority distinct. Verify wrong keys, corrupt signatures, duplicate fields, size boundaries, malicious paths and revocation. Use trusted controls to test A → B → A, worker restart, expired deadline and stuck reset. Execute the same artifact on a second qualified host. Build UI-02 using [the terminal guide](TUI.md) after CLI JSON conformance. Keep the original console useful offline.

### M3 • Qualify AWS

Use [the AWS runbook](AWS_OPERATIONS.md). Freeze client and Lambda goldens together. Verify isolated local imports and fake handlers. Then use an authorized ephemeral development stack. Exercise all five routes with correct roles and cross-app denial. Include an identical upload retry, changed bytes with same ID, pending recovery after each external write, two simultaneous signers, 100th/101st report race, cursor tampering, expiry, altered objects, correct KMS prehash and exact ECR identity. Run a source-to-second-host workflow and confirm a self-attested report. Audit logs, lifecycle and retained resources.

### M4 • Measure release fitness

Use the W1–W6 mix and B0–B7 matrix in [22](validation/22.PERFORMANCE_AND_COMPLEXITY.md). Freeze representative loads and run order before timing. Separate warm-up, paired steady runs, overload, failures and cold-start trials. Compare uninstrumented, JSON and optional binary with the same evidence. Measure sender and recorder CPU/RSS together. Count at least 100 injected incidents per condition using independent denominators. Include latency distributions and uncertainty.

- Enforce both absolute and relative limits. p95 increase ≤1 ms and ≤5%. p99 increase ≤2 ms and ≤10%. Additional CPU ≤5 percentage points of one core. Incremental RSS ≤64 MiB.
- Normal event loss ≤1%. Complete supported incidents ≥99% normal and ≥90% overload. Zero observed induced failures, silent mandatory omissions, hot-path disk writes or uploads, and detected seeded disclosures.
- Check 16,384 slots, 8 MiB serialized payload, up to 60 s retained, 100 MiB spool including temporary writes and the [byte-layer decisions](LIMITATIONS.md). Measure actual retained seconds under load.
- Publish honest negative results. Separate controlled, historical, optional paired and AWS experiments. Tie every claim to a revision and a repeatable command.

## Future suite commands

Create and register the directories and markers in [23 §4](validation/23.TESTING_AND_EVALUATION.md) before invoking them. Keep live tests and research out of default discovery with a collection guard and independent jobs. Use locked development dependencies and approved local fake profiles. Run these from the qualified Linux checkout when their prerequisites exist.

```bash
uv sync --locked
uv run --locked ruff check .
uv run --locked ruff format --check .
uv run --locked mypy src/btm
uv run --locked pytest --collect-only tests/unit
uv run --locked pytest tests/unit tests/integration -m "not aws_live and not research and not replay and not recorder"
uv run --locked pytest tests/privacy tests/integrity
uv run --locked pytest -m recorder
uv run --locked pytest tests/replay -m replay
uv run --locked pytest tests/cloud -m cloud
sam validate --lint
sam build --use-container
uv run --locked pytest -m performance
uv run --locked pytest tests/acceptance -m acceptance
```

For local SAM invocation use the isolated fake-adapter wrapper from Document 07. Once deployed with authorization, scope the live job to the approved development stack, assert identity first, and run `uv run --locked pytest tests/aws_live -m aws_live`. Do not use marker selection alone to protect a live account. A collection error, empty selection or missing suite has no passing result.

## Evidence and diagnosis

For each run record commit, lock and image digests, profile and policy versions, OS and isolation checks, exact safe command, exit status, seed, successes and total cases, reason codes, time, peak resource use, redacted evidence reference and reviewer. Never publish raw canaries or credentials. Use NOT_RUN for unattempted work, BLOCKED for an unavailable prerequisite, FAIL for a demonstrated violation, INCONCLUSIVE for insufficient evidence and PASS only for an observed gate. These are evaluation states. Replay outcomes use Document 16.

Map results to G0 host, G1 feasibility, G2 privacy, G3 recorder, G4 integrity, G5 isolation, G6 second laptop, G7 deployed SAM, G8 performance and G9 honest evidence. See [23 §§19–22](validation/23.TESTING_AND_EVALUATION.md) for individual test cases. If a gate fails, preserve the failed receipt, fix the smallest owning component and rerun affected negative controls and downstream gates. Never silently broaden access, reduce the denominator or relax budgets.
