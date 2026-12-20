# Accuracy review and reproducible results

## Seven previously untested parser packages

**At 95 inputs per target, guided selection detected 13 of 27 labeled differences (48.1%).** Uniform random selection found 5 of 27 (18.5%) on the same targets. The former 38.1% figure came from different packages and cannot serve as a paired baseline. The 90% target was reached for labeled differences only on the full pass among the checkpoints measured.

| Distinct inputs per target | Uniform random | Guided random | Guided including unexpected exceptions |
|---|---:|---:|---:|
| 95 | 5/27 | 13/27 | 18/36 |
| 190 | 16/27 | 17/27 | 26/36 |
| 267 | 24/27 | 24/27 (88.9%) | 33/36 (91.7%) |
| 281 | 27/27 | 27/27 (100%) | 36/36 |

The expanded column adds nine unexpected IndexError events. They were identified after the original binary checker abstained on them. They are review signals, not independently verified bugs. At 267 inputs both strategies reached the same totals. The extra coverage came from testing more inputs. No production recall estimate follows from these numbers.

### What ran

- The first four targets, msgspec 0.23.0, pysimdjson 8.0.0, cysimdjson 26.27 and yyjson 4.0.6, matched all 281 labels. With no deviations their individual recall is undefined. Two bindings share the simdjson engine.
- I added jiter 0.21.0, ijson 3.6.0 and json-parser 1.2.0 after that clean first group. They contributed 3, 1 and 23 labeled differences respectively. All nine unexpected exceptions came from json-parser. The first 95 guided probes reached 3, 0 and 10 labeled differences respectively. One package dominates this result.
- These are newly evaluated targets from a compatibility-selected pool, not a random sample of all software. The [public JSONTestSuite](https://github.com/nst/JSONTestSuite/tree/1ef36fa01286573e846ac449e8683f8833c5b26a/test_parsing) was previously used. No defects were injected. The frozen seed and wheel hashes allow the same draw to be replayed.
- Following the [differential testing approach](https://www.cs.tufts.edu/comp/150FP/archive/bill-mckeeman/DifferentailTesting.pdf), four prior parsers supply a disagreement ranking. Three original panel members vote on the target's response. Rankings use neither the target's output nor expected labels. Both arms start from the same per-target shuffle and never repeat a case within an arm. The reference panel costs another 1,124 calls shared across the seven targets per invocation. All target responses were checked in reverse order in fresh isolated containers. The 95 and 267 guided runs were also repeated without running the rest of the target cases.
- There were zero false binary alerts against suite labels. Repeated inputs may exercise a single cause. Extensions can be intentional and all peers may share a mistake. This is offline conformance testing. The production replay ledger stays unchanged.

### Reproduce

Use the configured Linux product environment and pinned local Docker image from `experiments/release_pairs.py`. The fetch command downloads the public suite and pinned wheels. The remaining commands run offline. Use `--uniform` with a limit to disable prioritization.

```bash
bash scripts/demo.sh conformance --fetch
bash scripts/demo.sh conformance --limit 95
bash scripts/demo.sh conformance --limit 267
bash scripts/demo.sh conformance
```

[Paired results](accuracy/unseen.json) · [95-input scan](accuracy/scan-95-guided.json) · [267-input scan](accuracy/scan-267-guided.json)

## Historical synthetic results

Guided discovery remains **206/360 (57.2%)** on the previous synthetic benchmark. The 154 misses comprise 88 exact values and 66 periodic triggers. No general 90% claim is supported.

## Independent parser comparisons

We drew three libraries without replacement from four compatible packages and reserved python-rapidjson for evaluation after implementing the comparison. We used the [public JSONTestSuite](https://github.com/nst/JSONTestSuite/tree/1ef36fa01286573e846ac449e8683f8833c5b26a/test_parsing) cases with required accept or reject labels and at most 4 KiB per file. No faults were injected. We ran the actual Linux wheels inside network-disabled Docker containers. Results repeated in reverse order.

| Library | Random 95 | All 281 | Peer alerts on full run | Abstentions |
|---|---:|---:|---:|---:|
| orjson 3.13.0 | 0 | 0 | 0 | 16 |
| ujson 6.1.0 | 7 | 16 | 16 | 0 |
| simplejson 4.3.0 | 0 | 0 | 0 | 16 |
| python-rapidjson 1.26 | 1 | 5 | 5 | 0 |

The first two columns count deviations from the public labels. Random sampling reached 8/21 (38.1%). Selecting by byte diversity reached 6/21. Each parser was compared with a strict majority of the other original panel members. Expected labels were used only for scoring. Across 1,124 parser and input pairs the comparison flagged 21 of 21 deviations when all cases ran, with zero false alerts and 32 abstentions. Only the fourth library was held out. Its five deviations all involved nonfinite numbers. Accepting extensions may be intentional. Multiple cases may reflect the same behavior. Peers can share mistakes.

This measures detection on executed public cases. It cannot estimate arbitrary unknown bug recall or server readiness. The full pass requires 281 inputs per parser and is separate from the 95-probe incident search.

From the product environment run `python -m experiments.conformance --fetch` then `python -m experiments.conformance` with the pinned demo image available. Review the [aggregate and case counts](accuracy/conformance.json).

## Historical review

The core verdict in [the research memo](../../accuracy-improvement.md) holds. The original synthetic run reproduces at 17/36 in both arms. The historical 7/8 result for guided search is now superseded by a complete rerun. These experiments measure different outcomes.

## Compiler 1.2

See [results and limitations](../../conversation.md), [paired counts](accuracy/paired12.json) and [release controls](accuracy/releases-1.2.json). Use `--previous` for 1.1 versus 1.2. The tables below preserve the 1.0 versus 1.1 experiment.

## Candidate discovery

Use `bash scripts/demo.sh accuracy --compare --seed 1377918365`. Repeat with 941257, 812392, 681121 and 1049301. Each seed creates 12 thresholds, 12 exact triggers and 12 periodic triggers. Every case has a negative control with the target removed and a different error frame still possible. Witness values stay in the evaluator. This is a synthetic benchmark with known rule families. Independently sampled seeds can repeat trigger values.

Compiler 1.1 preserves the original small boundary set and adds up to 32 integer candidates that cover distinct periods in bounded nonnegative ranges up to 10,000. For adjacent required integer fields it also tests equality and off-by-one interactions within overlapping bounds. The latter is covered by a separate test. The single-field experiment cannot establish its impact. The original arm disables both additions. The same search ceiling of 100 executions, five reserved final runs and 120 seconds applies to every arm. Counts below measure discovery before final verification.

| Strategy | Original | Updated | Threshold | Exact | Periodic | Original → updated attempts |
|---|---:|---:|---:|---:|---:|---:|
| Schema | 76/180 | 83/180 | 60 → 60 | 5 → 5 | 11 → 18 | 10,561 → 9,882 |
| Guided | 90/180 | 95/180 | 60 → 60 | 15 → 14 | 15 → 21 | 9,862 → 9,349 |

All four arms had zero target matches in 180 negative trials each. Guided search gained ten cases and lost five, with 165 ties. The two-sided exact sign test on 15 discordant pairs gives p = 0.302. This sample does not establish a reliable general improvement. The original seed changed from 17 to 18 guided hits but from 17 to 16 schema hits. One of five seeds regressed under guided search. See [all paired observations by seed](accuracy/paired.json).

## Capture and controls

Run `bash scripts/demo.sh capture-check`. Three injected demo failures produced three complete capsules. Three healthy requests and three fixed-handler requests produced zero failure events. This is a check of the local capture path on a single FastAPI app. Positive cases use preselected scenarios, known failure metadata and exception classes. Negative cases check failure events directly. Production alert precision remains unmeasured. A separate mutation test drops one capture and requires a score of 2/3.

## Historical replay

Run `python experiments/bugsinpy_pilot/run_pilot.py --cached-all` with the product environment and all 16 previously built images. The runner reads local OCI metadata, pins the top-level digests, starts isolated network-disabled containers and writes a new .build/accuracy-pilot.json. It does not reuse prior outcomes. Exact image, source, draft policy, dictionary and harness identifiers appear in the [raw pilot evidence](accuracy/accuracy-pilot.json). The pilot uses draft simulation only. Its stored harness hash describes the checkout. The cached image digest identifies what executed inside Docker.

All 32 case/strategy combinations found a candidate, matched five times including a fresh worker and cleared on the fixed image. All eight buggy witnesses failed as expected. All eight clean buggy controls, eight fixed witnesses and eight fixed clean controls passed. No case was excluded. The fixed-control calls are additional evaluator work outside the search ledger.

| Case | Schema B | Exact hint Z | Guided C | Guided and minimized D |
|---|---:|---:|---:|---:|
| tqdm 1 | 7 | 6 | 6 | 9 |
| tqdm 3 | 6 | 6 | 6 | 6 |
| tqdm 4 | 9 | 6 | 7 | 10 |
| tqdm 9 | 9 | 6 | 9 | 12 |
| PySnooper 3 | 7 | 6 | 7 | 8 |
| cookiecutter 1 | 7 | 6 | 6 | 6 |
| HTTPie 3 | 6 | 6 | 6 | 6 |
| Black 4 | 6 | 6 | 6 | 6 |
| Total executions | 57 | 48 | 53 | 63 |

Each mode passed 8/8 and averaged 100% over five equally weighted projects. Four cases came from tqdm. All five projects were previously known. Z receives the witness and is an upper control. The bounded overflow extension already existed before this review. The rerun confirms its effect on the former miss. The 8/8 result cannot be attributed to the new integer proposals.

## Validation limits

Two HTTP pilots with 500 requests per arm accepted 1,050 of 1,050 events each including warm-up. The p95 changes were −11.30% and +3.68%. Both met the pilot thresholds. The separate 10,000-iteration codec benchmark measured 44.02 µs per JSON round trip and 7.67 µs for binary. This does not justify changing the wire format by itself.

The [open matrix](accuracy/open-review.json) passed 12/12 in all four modes. It uses in-process callbacks, including for the fresh callback, so it cannot certify worker isolation. Mutations check wrong predicates, dirty resets, unchanged fixed builds, missing fixed execution, different fixed failures and dropped capture. Earlier timing and fresh-worker mismatch tests remain active. The benchmark records no production coverage. No remote AWS stack or newly enrolled independent project corpus was available. Before generalizing, freeze new projects with independent labels, pinned builds and reviewed policies before any tuning. The known pilot, seeded controls and local latency pilot cannot close those gates.
