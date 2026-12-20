# Accuracy Improvement Research

**Assessment date:** 2026-12-20  
**Scope:** Accuracy of bug/incident capture, candidate discovery, and replay verification in the current Bug Time Machine build. This is a research assessment, not a claim that the product detects every bug.

## Executive summary

The strongest next improvement is **better independent evaluation**, not adding an AI model or claiming universal bug categories. The project already has useful foundations: bounded synthetic search, privacy-approved feature strategies, a hidden-trigger experiment, historical bug pilots, independent predicates, fixed-build controls, and repeated fresh-worker verification.

The current results do **not** establish production bug-detection accuracy:

| Existing evidence | Observation | What it does—and does not—show |
|---|---|---|
| Hidden synthetic search ([local submission evidence](docs/evidence/local_submission.md)) | Public-schema and guided search each found 17/36 cases (47.2%); neither matched 36 synthetic negative controls. | Measures candidate discovery for three correlated integer-trigger families, not incident-detection precision or real-world recall. |
| 12-scenario synthetic matrix ([open-platform evidence](docs/evidence/open_platform_and_benchmarks_2026-12-19.md)) | B, Z, C, and D each passed 12/12; the reported 95% Wilson interval is [0.7575, 1.0]. | Shows the implementation can handle its hand-authored scenarios. Z receives exact static boundary hints; this is not an independent accuracy estimate. |
| Historical BugsInPy pilot ([pilot evidence](docs/evidence/bugsinpy_pilot_2026-12-20.md)) | Across eight bugs in five projects, B/Z passed 8/8 and C/D passed 7/8. Four of the eight cases are from `tqdm`. | Useful real-code feasibility evidence, but small, project-clustered, selected, and still a pilot. The later cached `tqdm#9` follow-up is one-case evidence, not a rerun of the full pilot. Policies remain drafts. |

These are different outcomes. A candidate that reproduces a symptom is not necessarily the same cause; repeated replay is not the same as discovering the incident in the first place. The project’s own [accuracy and portability review](docs/evidence/build_review_6f694c3.md) correctly identifies the missing denominators: independently labeled failures, healthy traffic, missed events, fixed-build regressions, and unsupported cases.

## Current-build assessment

- The product is currently scoped around an enrolled Python/FastAPI application on qualified Linux `amd64`. The repository explicitly disclaims universal deterministic replay and unknown-bug coverage in [25.AGENTS.md](25.AGENTS.md).
- The search compiler supports bounded `int`, `str`, `bool`, enum, `list[str]`, and optional values. More complex field types and cross-field/state/dependency relationships need explicit adapters; schema derivation alone does not provide universal input coverage.
- `Hypothesis` is already used, with persistent examples disabled and an external execution/time budget. The project also has a separate minimizer and requires five final runs, including a fresh worker, with a registered predicate for a verified same-failure result.
- The recorded synthetic and historical evaluations mostly start from known, constructed failing conditions. They are valuable for feasibility and regression testing, but do not measure how often real incidents are captured or how often healthy activity is incorrectly reported.
- Keep “unsupported,” “inconclusive,” “blocked,” timeouts, missing evidence, and failed enrollment visible in the denominator. Excluding them would overstate accuracy.

## Relevant GitHub projects

These are a curated set of public projects with useful techniques or evaluation patterns—not an exhaustive list of every GitHub repository. Repositories were inspected remotely without cloning. Revisions below identify the snapshots reviewed.

| Repository | Useful takeaway for BTM | Important boundary |
|---|---|---|
| [soarsmu/BugsInPy](https://github.com/soarsmu/BugsInPy/tree/11c5f1eea954a42132cfd06bf257766a7963e0fd) | A real Python bug corpus with buggy/fixed versions, relevant tests, coverage, mutation, and fuzz workflows. Use it to grow the historical evaluation set and validate both buggy witnesses and fixed controls. | Screen cases for runtime/environment eligibility and pin all revisions. Dataset case counts are not BTM success rates. |
| [SWE-bench/SWE-bench](https://github.com/SWE-bench/SWE-bench/tree/02e7a74ffd0b707aab73d203fe87bdc7c76afc8e) | Real repository issues, reproducible Docker evaluation, saved results, and explicit warnings about result caching. Borrow its task-pinning and reproducible evaluation discipline; key BTM result caches by the complete experiment identity, not only a case/run label. | It evaluates patch resolution, not privacy-preserving incident capture or replay. It is an evaluation-process reference, not a drop-in detector. |
| [HypothesisWorks/hypothesis](https://github.com/HypothesisWorks/hypothesis/tree/446ed4f00e18c003aeb0883e8d507e3bf7bfaedc) | Property-based generation explores edge cases and shrinks failures to simpler examples. BTM already uses Hypothesis; the opportunity is richer, approved composite/stateful strategies and a measured comparison of discovery versus minimization. | Keep every app execution under BTM’s external budget. Do not let an internal test database or automatic shrinking bypass accounting or privacy review. |
| [google/atheris](https://github.com/google/atheris/tree/e36da74cf42b5834c4e31d7cabb58d796695d29f) | Coverage-guided fuzzing can direct generated inputs toward unexplored code. Its structure-aware/custom-mutator approach addresses the weakness of unstructured bytes for complex inputs. Consider an isolated, offline experiment to improve synthetic candidate proposals. | Fuzzing may execute arbitrary target code and retain corpus inputs. Do not run it in the application request path or feed real user values/corpora into BTM. |
| [google/oss-fuzz](https://github.com/google/oss-fuzz/tree/072ab5ee656995a3ba4c86763957bdbf286d38aa) | Continuous, distributed fuzzing across engines and sanitizers illustrates the value of long-running, repeatable campaigns and tracking discoveries over time. Adapt the campaign/evidence model for enrolled benchmark builds. | Its scale and security-fuzzing outcomes do not imply BTM can replay all application defects. |
| [se2p/pynguin](https://github.com/se2p/pynguin/tree/475b27b8718ef8700b8f6a41452300a87447b746) | Automated unit-test generation can help explore Python code and produce candidate tests for controlled evaluation. It may be useful for offline harness/oracle development. | The project identifies itself as a research prototype and warns that it executes the module under test; isolate it and review generated tests before trusting them. |
| [AFLuent/AFLuent](https://github.com/AFLuent/AFLuent/tree/b41ee15b57ce45b1ce587017c7f14237d662d594) | Ranks suspicious statements from passing/failing test coverage using Ochiai, Tarantula, DStar, and related formulas. This could guide controlled investigation or a later replay-side diagnostic ranking. | A suspiciousness ranking is not an independent correctness oracle. Coverage collection can conflict with other pytest coverage plugins. |
| [Suresoft-GLaDOS/SBFL](https://github.com/Suresoft-GLaDOS/SBFL/tree/056ecf1f8bc55112c69fbca5a10ead5e69c4daf1) | A compact example of computing spectrum-based suspiciousness from a test-by-statement coverage matrix and test outcomes. Useful for prototyping rankings against known historical bugs. | Keep it in offline evaluation first; do not add production code-coverage collection without a separate privacy/performance review. |

## Key recommendations for improving measured accuracy

### 1. Measure the stages separately

Publish distinct metrics instead of a single “accuracy” number:

1. **Capture recall:** independently injected, supported incidents with complete required evidence ÷ all independently injected, supported incidents. Count missing capsules and recorder loss as misses.
2. **Actionable-incident precision:** independently confirmed actionable incidents ÷ all BTM incident alerts, measured against both failures and representative healthy traffic.
3. **Candidate-discovery rate:** eligible incidents for which search finds a candidate matching the registered symptom predicate within the fixed budget ÷ all eligible incidents.
4. **Verified-replay rate:** eligible incidents meeting the independent predicate in all required final runs, including a clean fresh worker ÷ all eligible incidents. Report unsupported and inconclusive outcomes separately rather than dropping them.
5. **False-cause / fixed-build rate:** report same-symptom wrong-cause controls and fixed-build executions separately. A frame or exception match alone must never count as a verified cause.

Give each metric its denominator, confidence interval, workload prevalence, and breakdown by project, bug family, application profile, and evidence mode. A zero count in a small set of synthetic controls is not evidence of zero production false positives.

### 2. Build a genuinely held-out, project-balanced evaluation

- Expand beyond eight cases and five projects. BugsInPy is a practical starting point, but add eligible cases from other independent repositories and bug families.
- Split by **project**, not by randomly splitting individual bugs. The current pilot has four `tqdm` cases, so those cases are not four independent project samples.
- Freeze the case list, buggy/fixed revisions, test harness, independent oracle, compiler, policy, seed, and budgets before tuning. Keep holdout truth inaccessible to the search path.
- Include healthy traffic, same-site/different-cause failures, missing evidence, policy denial, flaky tests, timeouts, and fixed builds. Preserve every exclusion and explain why it was excluded.
- Compare B/Z/C/D on the same cases and equal budgets. Report per-case and per-project results as well as aggregate values; use paired uncertainty and avoid letting one large project dominate.

### 3. Expand candidate domains based on observed misses

Use the real pilot’s `tqdm#9` overflow miss as a model for fixing generalization gaps: record the unsupported type/range, add the smallest reviewed bounded strategy, then rerun the entire frozen pilot and its negative controls. Do not turn a single cached follow-up into a whole-corpus result.

Prioritize explicit, privacy-reviewed strategies for interactions the current simple field types cannot express: multiple-field constraints, nested/structured values, temporal sequences, state transitions, and dependency-call order. Add one bug-family class at a time, with controls and an equal-budget baseline. Keep arbitrary solver/taint/fuzz proposals experimental and inside the same worker/time/attempt ledger.

### 4. Use code coverage as a diagnostic, not as ground truth

Try Atheris or spectrum-based localization only in isolated, offline historical experiments. Compare whether coverage-guided proposals improve candidate discovery or reduce attempts over B/C under identical budgets. Do not claim a suspicious line is the cause, and do not capture production coverage until privacy, overhead, and policy are independently reviewed.

### 5. Test the evaluator, not just the search

Use mutation testing on the **test/oracle harness**: introduce controlled changes to the expected failure predicate, reset behavior, or fixed-build behavior and confirm the evaluator detects them. This tests whether the benchmark can catch a false “success.” Also verify result-cache keys include build/image, source case, policy, SRPD, compiler, oracle, seed, and harness revisions so stale outcomes cannot masquerade as reruns.

## Suggested next sequence

1. **Re-run the complete eight-case BugsInPy matrix** from clean isolated workers after the bounded-overflow change, for B/Z/C/D, with buggy witness, clean buggy control, fixed witness, and fixed clean control. Record all attempts, unsupported outcomes, fresh-worker checks, policy status, and image/harness digests.
2. **Add a project-held-out evaluation set** with distinct repositories and healthy/negative cases; lock it before changing strategies. Establish capture precision/recall independently from replay success.
3. **Run one controlled strategy experiment at a time** (composite Hypothesis strategies first; coverage-guided proposals later). Keep the baseline, budgets, holdout, privacy rules, and oracle fixed.
4. **Report limits honestly.** Until independent evaluation supports a broader statement, claim only measured accuracy for the qualified app profiles and bug families tested—not universal bug detection.

## Source and assessment limits

Remote repository review was limited to public repository documentation and selected top-level files at the revisions linked above; no repository was cloned and this is not a full source-code audit of those projects. Local assessment used the checked-in implementation and evidence documents, including [local submission evidence](docs/evidence/local_submission.md), the [BugsInPy pilot](docs/evidence/bugsinpy_pilot_2026-12-20.md), the [open-platform matrix](docs/evidence/open_platform_and_benchmarks_2026-12-19.md), and the [testing and evaluation contract](docs/validation/23.TESTING_AND_EVALUATION.md). Historical measurements are reported as recorded; this document does not rerun or certify them.
