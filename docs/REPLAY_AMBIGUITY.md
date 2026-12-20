# Can the same incident point to two different fixes?

> [Current local demo and commands](../SUBMISSION.md) | [Measured results and open gates](evidence/local_submission.md)

**AMB-01 • Product hypothesis • 14 December 2026**

A developer reproduces an error, fixes it and ships. What if a second failure fits the original evidence equally well and survives that fix? BTM should show this before the release. Its proposed differentiator is a **paired repair check** that supplies two runnable synthetic counterexamples, a repair comparison and an offline way to ask which permitted observation would have distinguished them.

## Try the working example

Run `python btm_tui.py`, choose **Cart total** and press Enter. At a fictional price of two units, zero items with no discount and one item discounted by two both produce a zero total. The view records only the operation and symptom. Each candidate fix handles one case.

| Fictional request | Original symptom | A requires positive quantity | B caps the discount for valid quantities |
| --- | --- | --- | --- |
| Zero items, zero discount | ZERO_TOTAL | Correct rejection | Still fails |
| One item, discount two | ZERO_TOTAL | Still fails | Correct positive total |

Press P to simulate a quantity-is-zero observation. The groups separate for this finite sample. Try **Retry window**, then press P twice. Knowing the fallback was slow can still leave the primary failure ambiguous. This is an example of a plausible signal with limited value. The intervention changes the proposed evidence for **future** cases. It cannot recover a missing historical fact.

`python btm_tui.py --lab` returns the witnesses and Boolean repair matrix for all nine case and view combinations. The rows represent scenarios and columns represent repairs. The examples run pure Python rules, with expected outcomes defined separately. They do not establish genuine original-image replay, independent holdout accuracy or a causal diagnosis.

## What the research supports

| Prior work or product | Relevant overlap | Question for BTM |
| --- | --- | --- |
| [Formal verification of diagnosability](https://ijcai.org/proceedings/2003/54) | Searches for observationally indistinguishable scenarios that need different diagnoses | Can we exhibit a pair through real app executions without a formal system model? |
| [REAP](https://www.dpss.inesc-id.pt/~jog/pubs/21-ReportingErrorsUsingAlternativePaths.pdf) | Seeks alternative executions for privacy-aware error reproduction | Can we start with approved facts alone and expose the risk of fixing only one feasible explanation? |
| [Log20](https://www.eecg.toronto.edu/~yuan/papers/log20.pdf) | Chooses logging locations to distinguish executions under cost constraints | Can a restricted, jointly reviewed set of finite features resolve a witnessed repair disagreement? |
| [Sentry grouping](https://blog.sentry.io/enhancing-issue-grouping/) and [Keploy replay](https://keploy.io/docs/traffic-replay/overview/) | Group related errors and replay application traffic respectively | Can a release reviewer see the real effect of a grouping collision on competing patches? |

The review covered public product documentation and papers on failure replication, diagnostic ambiguity, logging and crash grouping. I did not find this complete workflow in those sources. Its individual mechanisms have prior art. This is a positioning hypothesis, with no claim of global novelty, patentability or absence of unpublished research.

## Production experiment for the coding agent

1. Freeze the eligible build, operation, environment, policy, oracle revision, fixture grammar and candidate repairs. Only use reviewed images with compatible input and reset contracts. The evaluator owns hidden labels and fixed builds. Keep them out of search and the source image.
2. Generate schema-valid fictional requests, state and dependency sequences. For each actual buggy execution, compute the full approved comparable projection. Include every required category, operation, failure, phase, ordering and completeness fact. Exclude random IDs and wall timestamps by a versioned rule. Reject incomplete or unsupported comparisons. Validate both witnesses against the same incident constraints. Compare canonical values after any index hit.
3. Within one projection, retain at most one candidate per independent failure class within the bounded trial. A symptom alone cannot supply that class. Without a justified distinction return an inconclusive assessment. Use the existing trusted host to run both candidates against each authorized repair and evaluate an independent correctness oracle. A two-way split requires opposite pass/fail rows with no infrastructure errors. One repair may instead yield a weaker single-patch disagreement. A timeout or a different unrelated crash is never an oracle pass.
4. Keep the diagnostic experiment separate from scored E001. Predeclare one ledger per paired check, capped at 100 app dispatches, 120 seconds and five seconds per dispatch, including resets, restarts and cross-build work. For a stable split reserve 30 calls for five repeats of each of six fixture/build cells including a fresh worker per cell. Stop discovery by 70 calls or earlier to protect wall time. If repeats cannot fit, show a provisional observation only. No extra allowance for shrinking. Never use this research lane to extend a failed replay trial.
5. Evaluate only registered candidate features on synthetic witnesses offline. Rank by number of held-out disagreements resolved, joint disclosure risk and measured source cost. Prefer existing facts and dropping redundant fields. For a small approved catalog compare all single fields, then bounded pairs. Give no recommendation when combinations are disallowed. No automatic enrollment, replay of private inputs or live capture expansion.
6. Present the two normalized outcomes, operator-readable reasons, tested build IDs, budgets, unresolved alternatives and limitations. Make the report local, bounded and subject to the synthetic export gate. No new v1 fields, backend verdicts or irreversible release decisions. A generic symptom plus a demonstrated collision cannot justify a unique fix. Independently verified behavior for one fixture still stands.

## How to decide whether it helps

Compare ordinary guided replay with the paired check on blinded defects. Include an intentionally misgrouped pair, two equivalent causes, both fixes correct, neither correct, an unsafe field, nondeterministic behavior and an exhausted budget. Freeze labels before measuring. Track false assurances avoided, false split rate, verified splits per eligible pair, precision on withheld versions, time and calls, cost, seeded leaks and proposals rejected by policy. Publish the numerator, denominator, misses and uncertainty. Require zero false verified splits on the controlled negative set, zero detected canaries, repeatable real-image evidence and a measurable reduction in inappropriate fixed verdicts before promotion. A null experiment stays research.
