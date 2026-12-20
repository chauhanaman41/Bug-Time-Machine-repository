# Bug Time Machine — Reconstruction Innovations Integration

> [Current local demo and commands](../../SUBMISSION.md) | [Measured results and open gates](../evidence/local_submission.md)

> **Proposed extension · PRD v1.1** — MEM-01 and GEN-02 extend the candidate interface only after qualification. PAR-02 must share the existing budget. See [the AWS roadmap](../foundation/PORTABLE_CAPTURE_AND_AWS_REPLAY.md).

| Control | Value |
| --- | --- |
| Repository destination | `docs/reproduction/RECONSTRUCTION_INNOVATIONS.md` |
| Version | 1.0 — 2026-12-12 |
| Status | Design amendment and research plan; no feature here is claimed implemented |
| Authority | Subordinate to Documents 01/02/09/12/13/16/21 and their privacy, safety, budgets and schemas |
| Purpose | Integrate the useful concepts from the twelve research ideas without replacing the MVP |

## 1. Decision

**Extend the laptop-side synthetic candidate generator, not the production recorder.** We will use one shared replay controller, original registered application image, strict worker, existing failure verification, total search budget and signed evidence-capsule contract. Different techniques propose *fictional* candidate inputs; only a verified failure preserving candidate can be exported. No technique is allowed to silently turn on raw production capture.

"Zero-payload" means *no original request-derived feature*, **not zero metadata**: a reviewed operation ID, registered failure category, static frame ID and build identity may still be used. Even nonliteral metadata, timing, relationships, branch coverage or hashed values can reveal sensitive facts.

This addendum does not add AWS services/endpoints, change JSON or binary event formats, change the v1 signed capsule schema, increase source recording work, or weaken existing resource budgets. Unknown capsule/event fields continue to be rejected. Source-side relational or symbolic facts must already be approved, jointly privacy-reviewed finite SRPD codes compatible with the existing schemas; otherwise they require a separately approved versioned protocol change.

## 2. Disposition of all twelve ideas

| # | Proposal | Decision | Integration or restriction |
| ---: | --- | --- | --- |
| 1 | Crash-guided fuzzing | **Adopt zero-payload synthetic baseline; optional directed fuzzing research** | Search fictional public-schema inputs using safe registered failure IDs; add replay-worker coverage only if measured useful. AFLGo-style source/binary instrumentation is *not* a drop-in Python feature. |
| 2 | In-flight shrink-and-swap | **Reject for live production; retain experimental Strategy E** | Only authorized fictional/public benchmark inputs in disposable isolated research mode. Transient RAM and dummy replacement do not prove privacy; repeated re-execution and delay violate our hot-path rules. |
| 3 | Symbolic constraints | **Optional adopt** | Compiled finite approved predicate results, interpreted via trusted local registry and optionally Z3. No arbitrary source expression, secret constant or raw branch condition. |
| 4 | Relational topology graph | **Optional adopt** | Bounded approved equality, reference-existence or ordering categories encoded as registered feature codes; independently synthesize equivalent relationships. No stable tokens or cross-user graph storage. |
| 5 | Deterministic choreography | **Retain lightweight dependency ordering; full deterministic scheduling deferred** | Existing ordinal/outcome/retry/duration-bucket fields support sequential mock replay. A complete async/thread schedule would need separate interception, tests and a privacy gate. |
| 6 | Inverted/on-device time machine | **Future opt-in research** | Only after a separate user-consent and device security design; no remote executable fixes or probes in MVP. Local frozen state is still sensitive. |
| 7 | Cross-crash intersection | **Future approved aggregation research** | Only already approved categorical aggregates and explicit privacy controls. A cohort of k users, even k=25, does not automatically remove private data. |
| 8 | Burned-key FPE/OPE | **Reject as privacy method** | Discarded keys do not establish anonymization; format/order leakage, residual memory copies and broken semantic invariants remain. Never store "scrambled" original requests as sanitized data. |
| 9 | Dynamic taint slicing | **Adopt offline privacy-test principle; runtime deferred** | Add CI source-to-sink canary checks and optional synthetic test-only taint experiments. Full instrumentation has performance cost and blind spots. |
| 10 | Control-flow bitstream | **Synthetic replay coverage only; reject forced execution** | Coverage may score synthetic candidates in worker; don't record full user-derived branch traces or force branches, which can fabricate impossible failures. |
| 11 | DP latent twin | **Defer research** | Adding unspecified noise to an embedding is not a formal DP guarantee. Require neighboring-dataset definition, sensitivity, calibrated mechanism, privacy accounting and evidence before any future claim. |
| 12 | Execution-fingerprint retrieval | **Optional adopt local synthetic corpus** | Index only pre-generated fictional fixtures and their worker-side coverage; retrieve by approved metadata. No production path Bloom filter by default. False-positive matches must be verified. |

## 3. Pipeline and ownership

```mermaid
flowchart TD
    A[Approved source structural evidence] --> B[Independent recorder]
    B --> C[Signed Doc 13 v1 evidence capsule]
    C --> D[Trusted laptop verifies signature, policy, image and expiry]
    D --> E[Bounded candidate coordinator]
    E --> F0[Zero-payload synthetic baseline]
    E --> F1[Existing Hypothesis feature compiler]
    E -. if approved .-> F2[Registered constraint and relation compiler]
    E -. if approved .-> F3[Local fictional corpus retrieval]
    E -. experimental .-> F4[Replay-side directed coverage]
    F0 --> G[One restricted original-build worker]
    F1 --> G
    F2 --> G
    F3 --> G
    F4 --> G
    G --> H[One trusted failure equivalence verifier]
    H --> I[Five-run check and privacy-gated export]
```

All generators consume a **typed, trusted view** of verified evidence, not a capsule-selected Python module, script, SQL expression or file path. The original input is never included in this view. Integration happens after E001 feasibility, under the controller and worker contracts in Documents 14 and 15.

### Candidate-source API sketch (not a frozen public signature)

```python
from dataclasses import dataclass
from typing import Iterator, Mapping, Protocol

@dataclass(frozen=True)
class Proposal:
    source_code: str  # trusted enum: zero, approved_features, relations, corpus
    fixture: Mapping[str, object]  # independently generated, schema-checked synthetic data
    rationale_codes: tuple[int, ...] = ()  # static codes only, bounded

class CandidateSource(Protocol):
    def propose(self, approved_context: object, remaining_attempts: int) -> Iterator[Proposal]: ...
```

The replay controller MUST validate every proposed fixture against the registered synthetic fixture schema, allowed field set, length/count limits and dependency mock policy before worker invocation. Source plugins are statically registered, reviewed and pinned; untrusted capsule content never selects a module or command.

**Global budget:** preserve 100 total candidate executions, 120 seconds of search, 5 seconds per candidate, and five reserved final verification executions as established in Document 01. A central external watchdog counts actual executions, worker reset, optional solver and coverage overhead against the shared time budget; optional techniques get no private unlimited allowance. A matching frame/line is only a symptom; Document 16's equivalence predicate, state-reset tests and repeatability checks remain mandatory.

## 4. Mode Z — zero-payload crash search (immediate E001 comparator)

**Inputs:** trusted build/operation/profile, approved exception *code* and optional reviewed static frame IDs. **Forbidden:** raw traceback text, stack locals, function arguments, user IDs, source request content and exact original input-derived facts.

1. Compile public Pydantic schema boundaries into independently synthetic strategies.
2. If a safe registered code location exists, prioritize relevant routes/operations using an offline trusted code map. A code location is a hint, not a verification oracle.
3. Run synthetic candidates against the original app with reset state, synthetic dependencies and disabled network.
4. Evaluate the same trusted failure predicate used by the approved-feature baseline.
5. Report actual attempts, durations, matching symptoms, equivalence and non-reproductions.

AFLGo and directed greybox research demonstrate targeted fuzzing but require target/coverage integration; no claim of out-of-the-box Python support. A later test may rank **synthetic** execution coverage against safe registered frame IDs inside the replay worker. No production coverage instrumentation is necessary.

## 5. Mode R — relation topology descriptors (optional)

A developer may register a bounded predicate such as `same_public_category(A,B)` or `reference_exists(C)`, with a reviewed, public, static **relation parameter ID** and finite outcome codes. The source SDK evaluates it only on explicitly approved already-validated data, in constant bounded work, emits the approved code using the existing SRPD feature mechanism, and discards operands. The laptop creates fresh fictional values satisfying the relation. For example, a synthetic fixture with `sku_a="SYN_A"`, `sku_b="SYN_A"` may satisfy an approved equality relation without having any knowledge of actual production SKUs.

No generic opaque `T1/T2` user pseudonyms, long-lived tokens, exact unknown foreign keys, auto-discovered relationship paths or cross-user graphs. Equal-value and ordering patterns themselves can reveal sensitive business facts, so privacy review MUST consider **joint disclosure of combinations**. Use no more than the existing Doc 09/13 field and record budget; no extra capsule field named `graph`, `relations` or `constraints` may be introduced into strict v1.

**Negative tests:** unapproved relation, rare identifying pattern, stale/missing relation, inconsistent constraints, unsatisfiable graph, edge overflow, field presence prohibited, and graph match without trusted failure match.

## 6. Mode C — safe symbolic predicate codes with optional Z3 (optional)

A reviewed static catalog may map pre-approved `parameter_id` and `value_code` to constraints over **new synthetic variables**, such as `0 <= quantity <= 10` or `status_is_null=true`, with constants coming only from public schema / reviewed policy. The SDK MUST NOT log arbitrary expressions, capture private numeric/string literals, record raw branch conditions, or inspect unrestricted input. Exact lengths, uniqueness, email-like match flags and rare categories require explicit disclosure risk review; prefer coarse buckets.

On the developer laptop:

1. Read finite codes from trusted validated evidence.
2. Build a formula from the pinned internal catalog, **not capsule-provided SMT-LIB or code**.
3. Run optional Z3 with explicit time and memory limits charged to the global replay budget.
4. If `sat`, extract fictional assignments and validate against Pydantic and the synthetic fixture schema.
5. If `unsat`, `unknown` or solver timeout, report status honestly and fall back only to other approved generators **without weakening mandatory evidence constraints**.
6. Execute candidate against original app and verify failure. SAT is not proof of crash equivalence.

Z3 is an optional, version-pinned **laptop-side** dependency. Do not add Z3 to the production SDK, recorder, Lambda functions or default app image.

## 7. Mode O — bounded dependency choreography (existing)

Document 13's v1 `features.dependency_calls` can capture approved sequential `dependency_id`, `ordinal`, `outcome_code`, `retry_code` and coarse `duration_code`. Existing replay mocks should reproduce those **categories and observed ordering** with synthetic state. This can help timeout, retry and dependency cases without capturing user payloads.

This is not a deterministic scheduler: sequence of received events does not establish actual thread happens-before order; a timestamp is not causal proof. Full D5 race/deadlock reproduction requires reviewed synchronization milestone IDs, explicit scheduler control, and testing across worker restarts. Defer those capabilities; do not start collecting thread IDs, lock-address pointers or exact trace timing in production.

## 8. Mode S — fictional corpus retrieval (optional)

Build a **small, local, versioned corpus** of synthetic inputs generated from public schemas and executed in the restricted test worker. Index by trusted `image_digest`, `operation_id`, `schema_version` and optionally a synthetic-code-coverage sketch. At replay time, retrieve candidates using only already approved incident metadata; cap corpus size, candidate count, and time. A Bloom filter of program paths is only a heuristic with possible false positives.

Do not capture or upload production basic-block Bloom filters by default. Real code-path fingerprints may leak which private branch conditions were met, and they are not inherently one-way privacy protections. Do not add a corpus-serving AWS service, cloud embeddings or millions-of-request dataset to MVP.

## 9. Security-only adoption from taint-slicing

Add offline security tests of source-to-sink flows: input bodies/headers, Pydantic fields, secrets, database private rows, stack data and user-derived correlation IDs must not flow into socket payload, ring, spool, capsule, AWS logs, solver prompts or generated regression tests except through **approved finite projection**. Test synthetic canaries and instrument test stubs where practical. A source analyzer or test-only taint tracker does not prove complete control-flow/implicit-flow security; full runtime taint tracking can have substantial CPU overhead. Runtime taint tracing stays research-only.

## 10. Techniques not entering the production MVP

**In-flight shrinking:** continue Strategy E only for explicitly permitted fictional/public benchmark inputs in a separate disposable worker. No production original-request freezing, unbounded repeated executions or "volatile RAM means safe" assumption.

**On-device inverted replay:** future opt-in architecture only; distributing speculative fixes/probes requires separate authentication, code-execution and consent threat models. No remote executable patch delivery now.

**Cross-crash intersection:** common characteristics can remain sensitive; k-thresholds are insufficient for privacy guarantees. Research only on approved categorical aggregates with a documented privacy model, retention/access control and rare-group suppression.

**FPE/OPE key-burning:** prohibited as a replacement for source privacy projection. Format/order preserving encryption intentionally retains useful relationships, can leak information and does not automatically preserve all checksums/encoding quirks. Python cannot promise all in-memory copies vanish when one key object is discarded.

**Forced branch bitstreams:** reaching the same line by overriding conditions can fabricate an impossible program state. No live production branch bitstream capture and no forced-execution result counted as verified reproduction. Only optional *synthetic test-worker* coverage hints.

**DP latent twin:** a formal differential-privacy claim requires a defined neighboring relation, sensitivity bounds, calibrated randomized mechanism and privacy accounting; arbitrary noise on one latent vector does not establish it. A model trained only on fictional data may help synthesis in the distant future, but it does not justify a personal-data privacy claim.

## 11. Implementation map — preserve the existing 77 tasks

| Existing work | Change | Required proof |
| --- | --- | --- |
| `M0-05`, `M0-09` | Compare failure-code-only zero-payload generation against approved structural E001 strategies. | Real original-app executions with same oracle, attempts, time and failure classification. |
| `M0-12`, `M0-14` | Retain exact symptom/equivalence distinction. | Same-code-location but different-bug negative test. |
| `M1-02`, `M1-03`, `M1-12` | Review finite relation/constraint SRPD codes for possible post-E001 adoption. | Default-deny and joint-disclosure review, strict Doc 09 schema, no hot-path regression. |
| `M2-08`–`M2-11` | Add a local bounded candidate-source interface inside existing replay controller; start with existing Hypothesis + zero baseline. | One watchdog, sandbox, original app image, state reset and verification predicate. |
| `M4-07`, `M4-10` | Exercise solver timeout, corpus mismatch, relation inference, same-line false-match, confidentiality tests. | Actual measured privacy/verification/candidate budgets. |
| Existing optional `R-01`–`R-06` | Consider local Z3, guided synthetic coverage, optional corpus, test-only taint, schedule experiment. | Reviewed experiment/ADR; never required for MVP completion. |

All proposed extensions fit **existing task IDs**; the project does **not** start twelve parallel implementation tracks. The **E001 original-app reproduction is still the first engineering proof**. Only promote an optional source if frozen comparative tests show value within the existing privacy/resource gates. Consult Documents 14 and 15 before finalizing their owned interfaces.

## 12. Experiments and acceptance checks

| Experiment | Comparison | Main measured result | Promotion rule |
| --- | --- | --- | --- |
| `INN-EXP01` Zero-payload baseline | Existing structural Hypothesis | Verified same-failure count, calls, wall time | Baseline is measured even if unsuccessful; no new hard MVP gate. |
| `INN-EXP02` Relational generation | Structural-only | Additional verified state bugs and privacy leakage | Promote only when source and joint-disclosure tests pass. |
| `INN-EXP03` Registered constraints + Z3 | Hypothesis-only | Verifiable failures / time / solver cost | Bounded deterministic formulas and net benefit. |
| `INN-EXP04` Synthetic corpus | Fresh synthesis | Time to first verified reproduction and wrong-seed rate | Small reviewed corpus, no production fingerprints. |
| `INN-EXP05` Replay-side target-guided coverage | Undirected synthetic search | Verified failures / executed candidates | Only in approved test worker and with source overhead unchanged. |
| `INN-EXP06` Scheduler/taint/aggregate research | Current recorder and privacy tests | Explicit benefit, inference risk and resource cost | Separate review; not an MVP dependency. |

| Test ID | Adversarial condition | Expected result |
| --- | --- | --- |
| `INN-T01` | Zero-payload mode accidentally sees source private fields | Reject; candidate receives safe static metadata only. |
| `INN-T02` | Capsule contains new unknown relation/SMT field | Strict Doc 13 v1 rejects before worker launch. |
| `INN-T03` | Approved relation descriptor permits rare-user inference | Policy rejects or blocks activation pending privacy review. |
| `INN-T04` | Contradictory graph or constraints | `unsat`/unsupported; never fabricated reproduction. |
| `INN-T05` | Solver hangs or runs out of memory | External watchdog terminates; app unaffected. |
| `INN-T06` | Corpus fixture has wrong digest or leaked canary | Reject input and artifact export. |
| `INN-T07` | Synthetic coverage hits same frame but wrong predicate | Symptom-only, not verified. |
| `INN-T08` | Incomplete/misordered dependency evidence | Report missing/ambiguous, do not claim deterministic replay. |
| `INN-T09` | Candidate plugin attempts network or reads credential mount | Worker isolation rejects; fail closed. |
| `INN-T10` | New source predicate increases latency past budget | Reject source-side extension. |
| `INN-T11` | Two generators combine above 100 candidates/120 seconds | Shared coordinator stops and reports budget exhaustion. |
| `INN-T12` | Final verification is not repeatable in fresh worker | No verified label. |

**Conditional release gates:** `INN-G01` synthetic-only trusted sources; `INN-G02` no undocumented capsule/event schema changes; `INN-G03` unchanged source privacy/performance; `INN-G04` shared original-build worker and verifier; `INN-G05` published comparative success **and failure** counts. These gates apply only to an optional innovation when it is proposed for release, **not** as new M0–M4 requirements.

## 13. Required documentation / acceptance discipline

- Baseline contract: Document 01 owns scope and numeric limits, Document 09 owns event grammar, Document 12 owns approved projection, Document 13 owns strict signed capsule v1, Document 16 owns verification outcomes, and Document 21 owns security.
- This addendum does **not** authorize new capsule keys. For relation/constraint evidence, reuse *already reviewed and compatible* finite SRPD feature IDs; otherwise draft a versioned owner-spec change, privacy tests and architecture decision *before implementation*.
- Keep original-input Strategies A/E as **research baselines with richer original information**, not direct privacy-equivalent comparisons.
- Do not claim that encrypted, hashed, tokenized, aggregated, compressed, symbolic or noisy representations are automatically free of personal data.
- Never promise deterministic replay of races, total information capture, formal differential privacy or bug root-cause equivalence without the relevant actual evidence.
- Report **PASS / FAIL / BLOCKED / NOT_RUN** for every actual test. No experiment has been executed merely because it appears in this document.

## 14. Research sources

These references establish mechanisms or important caveats, not implementation results for BTM:

1. [AFLGo directed greybox fuzzing](https://github.com/aflgo/aflgo); [Directed Greybox Fuzzing paper](https://mboehme.github.io/paper/CCS17.pdf): target-directed mutation is real but not a simple drop-in Python reproduction engine.
2. [USENIX Security 2021, constraint-guided directed greybox fuzzing](https://www.usenix.org/conference/usenixsecurity21/presentation/lee-gwangmu): additional work for crash targets and constraint search.
3. [Microsoft Z3Py introduction](https://microsoft.github.io/z3guide/programming/Z3%20Python/Introduction/): local SMT constraint solving.
4. [NIST SP 800-38G](https://csrc.nist.gov/pubs/sp/800/38/g/upd1/final): format-preserving encryption; not a generic privacy guarantee.
5. [Microsoft Research on order-revealing encryption leakage](https://www.microsoft.com/en-us/research/publication/what-else-is-revealed-by-order-revealing-encryption/): privacy leakage through preserved order and correlations.
6. [NIST SP 800-226, evaluating differential privacy](https://csrc.nist.gov/pubs/sp/800/226/final): conditions needed to substantiate a differential-privacy claim.
7. [Limitations of de-identification](https://ovic.vic.gov.au/privacy/resources-for-organisations/the-limitations-of-de-identification-protecting-unit-record-level-personal-information/): auxiliary information and cohort disclosure risks.
8. [USENIX SelectiveTaint](https://www.usenix.org/conference/usenixsecurity21/presentation/chen-sanchuan): information-flow instrumentation overhead.
9. [Hypothesis documentation](https://hypothesis.readthedocs.io/): current strategy and shrinking engine (subject to original input restrictions).

## 15. First Codex step

**Do not begin by installing new libraries.** Complete `M0-01` and E001 from `PLANS.md`. Add a zero-payload baseline to that experiment, then evaluate other candidate techniques **one at a time** against verified original-app failures. Do not add any AWS resources or production data capture for these ideas without an approved, tested change to the owning specification.

**End of integration addendum.**
