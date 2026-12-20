# Bug Time Machine — Architecture Decision Register

> [Current local demo and commands](../../SUBMISSION.md) | [Measured results and open gates](../evidence/local_submission.md)

> **Proposed extension · PRD v1.1** — Keep the v1 decision register in force. Before enabling VM-02, record separate decisions on network isolation, exact image transport and verifier trust. PAR-02 depends on measured VM-02 results. See [Portable capture, change impact and AWS replay](PORTABLE_CAPTURE_AND_AWS_REPLAY.md).

| Document metadata | Value |
|---|---|
| Document | 03 of 25 — ARCHITECTURE_DECISIONS.md |
| Intended repository location | `docs/foundation/ARCHITECTURE_DECISIONS.md` |
| Revision | 1.0 |
| Date | 2026-12-10 |
| Status | Proposed implementation baseline; empirical validation pending |
| Audience | Codex, project maintainers, reviewers, challenge evaluators |
| Governing documents | Document 01 `PROJECT_SPECIFICATION.md`; Document 02 `ARCHITECTURE.md` |
| Design lineage | V3 + nine implementation amendments + aviation-inspired recorder amendments |

## 1. Purpose and interpretation

This register records **why** Bug Time Machine is designed the way it is, what alternatives were considered, what decisions are fixed for the challenge MVP, and what measurements may justify changes. It is not a claim that the system has been implemented, benchmarked, deployed, or proven optimal.

The product objective is to capture enough approved evidence from an actual observed failure to reconstruct and replay it against the original application on another compatible machine, without intentionally retaining raw personal data in BTM artifacts. AWS and AWS SAM CLI are mandatory for the completed challenge project. Recording must not become a dependency of normal application availability.

**Source and consistency limitation:** the exact generated files for Documents 01 and 02 could not be retrieved in this session. This register consolidates the accessible project history, the initial research assessment and technical design, the critique, V3, its nine corrections, and the later Boeing-inspired recorder plan. The early design is historical, not normative. A literal comparison with the current files for Documents 01 and 02 is still required before treating this register as repository-approved. No new deployment or application implementation was performed. Proposed clarifications below are identified explicitly; they are not previously measured results or newly confirmed user requirements.

### 1.1 Normative language and statuses

- **BASELINE:** the latest project design selects this option for the MVP; implement it unless a documented conflict is raised. This does not mean the implementation is validated.
- **CONDITIONAL:** an experiment or permission check must determine whether the proposed option is adopted. A safe fallback is specified.
- **DEFERRED:** excluded from the essential challenge deliverable; do not add dependencies, provision resources or advertise support for it in the MVP.
- **CLARIFICATION:** a proposed resolution of a specific ambiguity in the planning history. Review against Documents 01–02 and record acceptance before relying on it as a new interface or constant.

`MUST`, `MUST NOT`, `SHOULD` and `MAY` express implementation obligations, recommendations and permitted choices once the corresponding decision is approved. Status is distinct from test status. All implementation verification is pending unless explicitly supported by actual results.

### 1.2 Precedence and change control

1. Explicit user/challenge requirements and applicable privacy/safety constraints take precedence. No performance, scope or reproduction target authorizes violating those constraints.
2. Document 01 defines product requirements; Document 02 describes architecture; Document 03 owns architectural decisions, not every field or implementation detail. Later specialist documents own their respective wire formats, API fields and algorithms.
3. The latest consolidated design replaces conflicting historical proposals (in-process ring, CDK-first backend, copied Lambda replay logic, production raw recording, and broad mandatory device support).
4. If any normative document conflicts with another, Codex MUST identify the exact sections, affected decision IDs, safe fallback and proposed resolution. It MUST NOT silently select a convenient interpretation. Block only the affected implementation; independent work may continue.
5. Superseding an accepted decision requires an explicit decision update with evidence, compatibility impact, migration/rollback plan, test changes and approval. Do not renumber IDs or erase rejected alternatives. Do not silently relax gates after observing failures.

### 1.3 Decision drivers, in priority order

| Priority | Driver | Consequence |
|---|---|---|
| P0 | Privacy, safety, authorization | Deny collection or replay if controls are unavailable. |
| P0 | Application availability | Do not block requests for recorder, cloud or replay operations. |
| P0 | Honest evidence and verification | Missing evidence and unsupported conditions are explicit outcomes. |
| P0 | AWS and SAM CLI | Actual authorized cloud deployment is required for the completed challenge. |
| P1 | Laptop reproduction against original build | Cloud storage is not a substitute for real replay. |
| P1 | Bounded time, memory, storage and work | No unbounded queues, search, scans or artifacts. |
| P1 | Low integration friction and portability | Approve categories once; use stable, versioned contracts. |
| P2 | Better reproduction coverage and efficiency | Optimize from measurements, never by bypassing controls. |
| P3 | Broader device/stack coverage | Extend through tested adapters, not claims of universal access. |

## 2. Decision index

| ID | Decision | Status | Primary owning specification |
|---|---|---|---|
| ADR-001 | Laptop-first privacy-constrained reproduction | BASELINE | PROJECT_SPECIFICATION |
| ADR-002 | Narrow implementation, extensible contracts | BASELINE | PROJECT_SPECIFICATION |
| ADR-003 | Risk-first implementation and E001 | BASELINE | PLANS / TESTING_AND_EVALUATION |
| ADR-004 | Development platform and toolchain | BASELINE | DEVELOPMENT_ENVIRONMENT |
| ADR-005 | Modular monorepo and dependency direction | BASELINE | REPOSITORY_STRUCTURE |
| ADR-006 | Three execution paths | BASELINE | ARCHITECTURE / FLIGHT_RECORDER_SPEC |
| ADR-007 | Authorized enrollment and startup | BASELINE | INSTRUMENTATION_SDK_SPEC |
| ADR-008 | Independent supervisor and recorder | BASELINE | FLIGHT_RECORDER_SPEC |
| ADR-009 | Direct non-blocking local datagrams | BASELINE | EVENT_PROTOCOL_SPEC |
| ADR-010 | One bounded rolling ring | BASELINE | FLIGHT_RECORDER_SPEC |
| ADR-011 | Fixed binary frame versus JSON | CONDITIONAL | EVENT_PROTOCOL_SPEC |
| ADR-012 | Software Recorder Parameter Dictionary (SRPD) | BASELINE | EVENT_PROTOCOL_SPEC |
| ADR-013 | Evidence priority, bounded extraction and loss | BASELINE | FLIGHT_RECORDER_SPEC |
| ADR-014 | Bounded incident snapshots and correlation | BASELINE | INCIDENT_DETECTION_SPEC |
| ADR-015 | Evidence validity and completeness | BASELINE | INCIDENT_DETECTION_SPEC |
| ADR-016 | Fail-open application / fail-closed data | BASELINE | PRIVACY_ENGINE_SPEC |
| ADR-017 | Durable incident spool, not continuous disk logging | BASELINE | FLIGHT_RECORDER_SPEC |
| ADR-018 | Rule-based incident detection | BASELINE | INCIDENT_DETECTION_SPEC |
| ADR-019 | Default-deny privacy projection before recording | BASELINE | PRIVACY_ENGINE_SPEC |
| ADR-020 | Schema-derived policy compilation and approval | BASELINE | INSTRUMENTATION_SDK_SPEC |
| ADR-021 | Strict mode versus transient transformation | BASELINE | RECONSTRUCTION_ENGINE_SPEC |
| ADR-022 | Versioned bounded data-only JSON capsules | BASELINE | REPLAY_CAPSULE_SPEC |
| ADR-023 | Hash, signature and validation attestation | BASELINE | REPLAY_CAPSULE_SPEC / SECURITY_AND_THREAT_MODEL |
| ADR-024 | Trusted exact build distribution via ECR | BASELINE | REPLAY_ENGINE_SPEC |
| ADR-025 | Restricted persistent replay worker | BASELINE | REPLAY_ENGINE_SPEC |
| ADR-026 | Synthetic state and dependency adapters | BASELINE | REPLAY_ENGINE_SPEC |
| ADR-027 | Feature-to-strategy compiler | BASELINE | RECONSTRUCTION_ENGINE_SPEC |
| ADR-028 | Hypothesis search and hard budgets | BASELINE | RECONSTRUCTION_ENGINE_SPEC |
| ADR-029 | Verified reduction, separate Strategy E reducer | BASELINE | RECONSTRUCTION_ENGINE_SPEC |
| ADR-030 | Evidence-based verification, not root-cause claims | BASELINE | VERIFICATION_ENGINE_SPEC |
| ADR-031 | Repeatability and replay dependency hypotheses | BASELINE | VERIFICATION_ENGINE_SPEC |
| ADR-032 | Regression test export and honest outcomes | BASELINE | CLI_SPECIFICATION |
| ADR-033 | Minimal AWS control plane and SAM | BASELINE | AWS_BACKEND_SPEC / AWS_SAM_IMPLEMENTATION_GUIDE |
| ADR-034 | IAM authorization and single-team trust model | BASELINE | SECURITY_AND_THREAT_MODEL |
| ADR-035 | S3 artifacts, DynamoDB metadata, recoverable ingest | BASELINE | API_AND_STORAGE_CONTRACTS |
| ADR-036 | Self-attested replay reporting | BASELINE | API_AND_STORAGE_CONTRACTS |
| ADR-037 | Retention, logging and cost controls | BASELINE | AWS_BACKEND_SPEC |
| ADR-038 | Performance and capture completeness gates | BASELINE | PERFORMANCE_AND_COMPLEXITY |
| ADR-039 | Independent evaluation and actionable pilot gate | BASELINE | TESTING_AND_EVALUATION |
| ADR-040 | Third-party adoption by validation, not assumption | BASELINE | RESEARCH_AND_REFERENCES |
| ADR-041 | Advanced recorders, cloud replay and platform expansion | DEFERRED | ARCHITECTURE / PLANS |
| ADR-042 | Scope cuts, acceptance and unresolved dependencies | BASELINE | PLANS / AGENTS |

The filenames in this index refer to the documentation roadmap; later documents have not been created by this deliverable.

## 3. Product and development decisions

### ADR-001 — Laptop-first privacy-constrained reproduction
**Status:** BASELINE. **Context:** a cloud harness copying known faulty business logic can demonstrate a pipeline without proving reproduction.

**Alternatives:** full deterministic process capture; copied Lambda harness; laptop replay of original build.

**Decision:** source captures approved evidence; AWS validates, signs, stores and distributes it; the developer retrieves it and reconstructs a synthetic candidate against the original enrolled application. Report results back to AWS. Original input is not supplied to the strict reconstruction engine. A failure to reproduce is a first-class result.

**Consequences:** portable build and independent oracle are important; not every crash is replayable. **Acceptance/revisit:** E001 must execute real application code. A copied function, fabricated fixture result or matching stack alone cannot satisfy the reproduction gate. Reconsider mechanisms only after measured failures, not by substituting a cloud demo.

### ADR-002 — Narrow implementation, extensible contracts
**Status:** BASELINE. **Context:** universal physical recording and replay are incompatible with a small initial scope.

**Alternatives:** support arbitrary apps/devices immediately; HTTP-only format; common event and capsule envelope with adapter-specific extensions.

**Decision:** implement authorized Linux/Python/FastAPI with three controlled replay categories (input boundary, dependency timeout/failure, one SQLite state case). Support abrupt target termination for evidence capture, not guaranteed replay. Maintain language-neutral contracts for future runtime, device and simulator adapters, with capability declarations and explicit unsupported results.

**Consequences:** malformed bodies before validated handler entry, arbitrary installed apps, race scheduling, complete OS replay and physical hardware damage are not supported replay claims. **Acceptance/revisit:** three categories have distinct tested evidence contracts; new adapters pass separate privacy, safety and compatibility gates.

### ADR-003 — Risk-first implementation and E001
**Status:** BASELINE. **Context:** structural reconstruction is the largest unverified assumption.

**Alternatives:** cloud first, complete recorder first, or minimal original-app experiment first.

**Decision:** M0 establishes the Python and minimal SAM scaffold and executes E001 (approved features → synthetic search → original app → verification → reduction → canary scan). Use synthetic/public experimental data. Historical screening may run independently if resources permit. Do not spend substantial time optimizing binary capture or building infrastructure until the replay premise works.

**Consequences:** early prototype can be incomplete as a product; later essential gates still require the independent recorder and deployed AWS stack. **Acceptance/revisit:** the three controlled classes must ultimately meet the controlled gate (3/3) in strict mode. If they fail, investigate extraction/reconstruction or explicitly revise scope; Strategy E success does not substitute for strict-mode success.

### ADR-004 — Development platform and toolchain
**Status:** BASELINE; exact versions pending lockfile and compatibility tests.

**Alternatives:** multiple host platforms immediately; compiled agent first; Python-first Linux development.

**Decision:** Ubuntu 24.04 LTS, Linux amd64 preferred; WSL2 acceptable only after capability checks. Python 3.12 core and Lambda target, uv lockfile, FastAPI, Pydantic, Hypothesis, Pytest, Ruff, Mypy, Typer, Docker, Boto3, AWS CLI v2 and SAM CLI. Use case-specific historical runtimes inside pinned environments. Pin transitive dependencies and record tool versions; do not assume latest is compatible.

**Consequences:** low-level instrumentation and resource limits differ across hosts. **Acceptance/revisit:** environment doctor validates architecture, Docker network/credential/resource isolation, local socket support, build/import and SAM execution. If Python misses measured resource gates, optimize identified bottlenecks before proposing native components. Do not replace Python wholesale on speculation.

### ADR-005 — Modular monorepo and dependency direction
**Status:** BASELINE. **Alternatives:** multiple repos/services or an unstructured single script.

**Decision:** one monorepo; shared core contracts/privacy/encoding independent of AWS, replay or SDK implementations. SDK invokes projection/codec; recorder consumes validated event transport; capsule compiler consumes snapshots; reconstruction depends on replay/verifier interfaces; CLI composes modules; cloud functions share strict contract validation but do not import the whole recorder stack. Package shared code explicitly into SAM artifacts. Create modules only when implemented.

**Consequences:** smaller deployment packages and testable components; no dependency cycles or hidden imports from local paths. **Acceptance/revisit:** package and Lambda imports succeed from isolated build artifacts, no AWS SDK requirement for pure core operations. Split services only for a demonstrated deployment or resource need.

## 4. Recording and incident decisions

### ADR-006 — Three execution paths inspired by aviation recorders
**Status:** BASELINE. **Context:** aircraft recorders separate acquisition, protected retention and investigation; they are not required to do the vehicle's computation.

**Alternatives:** process/serialize all data synchronously; continuously stream all telemetry; separate hot, recorder and cold work.

**Decision:** hot path performs bounded approved extraction, encoding and non-blocking local send. Recorder path independently receives, validates, appends and detects/preserves incidents. Cold path selects evidence, packages, persists, uploads, signs and reconstructs on the laptop. No synchronous disk writes, cloud calls, compression, signing, full-body scans, replay or minimization during a user request.

```mermaid
flowchart LR
  A[Enrolled app] --> H[Bounded privacy projection and encoding]
  H --> I[Nonblocking local send]
  I --> R[Independent recorder and supervisor]
  R --> S[Bounded incident snapshot]
  S --> C[Capsule validation and spool]
  C --> W[AWS SAM control plane]
  W --> L[Developer laptop reconstruction and replay]
  L --> W
```

**Consequences:** cold path still competes for host CPU/memory, so separately bound it; independence does not mean zero overhead. **Acceptance/revisit:** disconnect AWS and kill the recorder while the app continues; benchmark the combined SDK/agent. No aviation certification or proprietary Boeing algorithm is claimed.

### ADR-007 — Authorized enrollment and initialization
**Status:** BASELINE. **Alternatives:** scan every process; manual recording per request; owner-approved enrollment and startup initialization.

**Decision:** register reviewed app/build, policy, operation dictionary and allowed producers once per version. SDK initializes at app startup; CLI/supervisor starts recording before launching the target in the MVP. No end-user action per request. Optional OS service lifecycle is later. Use random correlation identifiers, never user identifiers. No elevated access by default; no arbitrary process inspection.

**Consequences:** startup or pre-install incidents may lack evidence. **Acceptance/revisit:** unregistered sources rejected, enrolled restarts work without reinitializing each request, capture gaps are visible. OS-wide, eBPF or historical importer support requires separate approval and testing.

### ADR-008 — Independent supervisor and recorder
**Status:** BASELINE. **Alternatives:** in-process ring only; crash dump; separate process.

**Decision:** recorder and supervisor outlive the monitored process and own the receiver and rolling ring. Supervisor observes child termination and exit category. Drain already queued datagrams within a bounded time/record budget after target death before snapshotting. Do not depend on a target exception hook executing for SIGKILL, OOM or native crash. The agent must distinguish expected restart from observed abnormal exit where evidence allows.

**Consequences:** target death differs from recorder/OS death. Only accepted or successfully drained events are recoverable; no promise of power-loss survival for volatile history. **Acceptance/revisit:** controlled exception, SIGKILL, recorder death and network failure tests with independently recorded injection counts. Do not create raw core dumps as a fallback.

### ADR-009 — Direct non-blocking Unix-domain datagrams
**Status:** BASELINE. **Alternatives:** app-side queue, blocking stream, mmap, direct non-blocking datagrams.

**Decision:** one bounded datagram per encoded frame/record; `AF_UNIX`/`SOCK_DGRAM`, non-blocking send, no retry/sleep or application-side pending event queue on hot path. Recorder controls socket directory/permissions and validates peer credentials (Linux `SO_PASSCRED`/`SCM_CREDENTIALS`) and enrolled producer identity. Reject malformed, truncated or unauthorized messages. Bound receive buffers, producer count and message size. Use per-producer sequence numbers and counters; a failed send increments local loss counters without affecting business result.

**Consequences:** message boundaries simplify decoding. Delivery/acceptance/durability are separate; kernel queues may saturate, final missing events may be undetectable solely from sequence gaps, and process ID reuse must not authenticate a new session. **Acceptance/revisit:** saturation, spoofed producer, oversize/truncation, receiver restart, target death, and queue drain tests. mmap remains deferred (ADR-041).

### ADR-010 — Single bounded rolling ring
**Status:** BASELINE. **Alternatives:** unbounded list, multiple tiers, per-event database, one preallocated circular store.

**Decision:** recorder is sole owner of rolling state. Overwrite oldest frames/events under count, byte and age constraints. Desired age window 60 seconds; maximum 16,384 retained records/frames; 8 MiB encoded ring ceiling. Binary candidate is 128 B × 16,384 = 2 MiB. Read/write indices and counters are bounded. Do not retain mutable views of slots that may be overwritten. Logical eviction can be amortized; no shifting array or normal-path sort. Diagnostic aggregation outside the ring is allowed only with fixed bounded state.

**Consequences:** actual history can be shorter than target; long active operations may lose entry evidence. **Acceptance/revisit:** wrap, age expiry, maximum memory, concurrent producers/single owner, and gap tests. A bounded active-operation table or priority ring is a conditional optimization only after evidence of material capture loss. Do not automatically increase the global ring size.

### ADR-011 — Internal binary versus JSON recording
**Status:** CONDITIONAL. **Context:** fixed-size numeric frames can avoid repeated strings and allocations, but superiority to JSON is unmeasured.

**Alternatives:** bounded typed JSON, fixed binary, variable-size binary, raw payload serialization (rejected).

**Decision:** start with the simplest safe reference codec and benchmark equivalent approved evidence through JSON and a candidate fixed-size binary protocol. Binary proposal: 128 B total, 48 B header and 80 B payload; explicit byte order, numeric fields, zero padding, strict version/type/length checks, bounded typed continuation records. Header allocation from previous plan: version/type/flags 4 B, producer 4 B, sequence 8 B, monotonic time 8 B, correlation ID 16 B, operation ID 4 B, schema ID 2 B, payload length 2 B. Document 09 owns exact layout, bit widths, sequence rules and continuation semantics. Do not place raw strings, arbitrary bytes or objects into reserved payload/padding.

**Consequences:** 75% lower theoretical capacity per record versus the earlier 512 B maximum, not a measured 75% memory reduction. Continuations may erase savings. JSON and binary must yield equivalent approved semantics. **Acceptance/revisit:** predeclare comparator and binary adoption criteria in Document 22 before benchmark; both variants must pass privacy/completeness/latency gates. Retain bounded JSON if binary shows no meaningful benefit or adds unacceptable risk. Keep signed cloud capsules JSON in either case.

### ADR-012 — Software Recorder Parameter Dictionary (SRPD)
**Status:** BASELINE. **Alternatives:** repeat string labels and schema metadata per event; ad hoc numeric IDs; versioned registered dictionary.

**Decision:** assign stable IDs to operations, event types, parameter meanings, units, approved bucket domains and payload encoding for each registered build/policy/dictionary version. Compile extractors and metadata at startup. Recorder and laptop resolve only the trusted registered dictionary; reject mismatches and unknown IDs. Do not hash personal values into IDs. The image/build registry binds the dictionary identity (digest/version). Dictionary changes require versioned registration, not in-place semantic reassignment.

**Consequences:** dictionary availability is required for decoding; version migration must preserve interpretability. **Acceptance/revisit:** roundtrip golden records across versions; reject wrong dictionary; static metadata recorded once rather than in each event. Dictionary metadata does not itself justify capture permission.

### ADR-013 — Priority and bounded capture
**Status:** BASELINE. **Alternatives:** indiscriminate full tracing, random sampling of all events, operation-specific evidence contracts.

**Decision:** P0 input/state/dependency/failure observations required by the profile are attempted every relevant occurrence; P1 contextual operation boundaries, durations, retries as required; P2 sampled/aggregated health. Proposed sampling defaults: resources once per second, recorder health every five seconds. Bound fields, inspected bytes, recursion depth and emitted records per operation; classify unknown/overflow rather than truncate silently. Preserve relevant dependency order, counts and timing categories; no blind deduplication. No adaptive tier or unbounded escalation in initial recorder.

**Consequences:** even P0 can be lost during overload; priorities are not a guarantee of reserved capacity. **Acceptance/revisit:** overlarge inputs, overflow, event loss and completeness measured. If the single ring fails P0 completeness, propose a bounded reservation or active-operation cache with measured overhead; do not claim it exists now.

### ADR-014 — Bounded incident snapshot and correlation
**Status:** BASELINE. **Alternatives:** full history export; constant-time index maintained on every record; incident-time bounded scan.

**Decision:** on incident trigger, establish a recorder-owned sequence boundary, select relevant history by registered operation/correlation and time window, copy only selected validated evidence into a bounded snapshot. Continue recording; a 'freeze' refers to an immutable incident selection, not indefinite halting of the rolling recorder. Cold processing receives owned bytes, not a live ring pointer. No global sort for ordinary insertion. Scan O(N) at incident time; copy O(K) selected records. Bound concurrent snapshots and incident storms; report discarded or incomplete incidents explicitly.

**Consequences:** missing/stale entry, cross-process dependencies or overwritten context cannot be recovered. A scan may compete for receiver CPU. **Acceptance/revisit:** simultaneous trigger, wrap during snapshot, slow consumer, storm, cutoff and memory tests. Add incremental indexing/page snapshots only if measured scan costs justify it.

### ADR-015 — Evidence validity and completeness
**Status:** BASELINE. **Alternatives:** assume every retained value is current; infer gaps from stack; explicit completeness states.

**Decision:** distinguish `observed`, `missing`, `stale`, `unsupported`, `blocked_privacy`, `dropped` in required-evidence reports. Use monotonic timestamps and sequence gaps, with per-source scope and explicit clock limits. No global total causal ordering from timestamps alone. For known replay profiles, required evidence is input + operation/build/signature; plus dependency identity/outcome/order or approved state facts when relevant. A process exit can be captured but not replay eligible. Evidence completeness is independent of eventual replay success.

**Consequences:** an authentic capsule may be incomplete. **Acceptance/revisit:** remove each mandatory fact, stale health data and simulate sequence gap; no silent substitution or invented state. Profile-level completeness tests cannot rely only on recorder self-report; evaluator must know injected facts.

### ADR-016 — Fail-open application, fail-closed data
**Status:** BASELINE. **Alternatives:** block app when recorder unavailable; accept unvalidated data under pressure; isolate failure.

**Decision:** on saturation or recording failures, drop optional work first, then drop records/disable capture if necessary. Continue original application behavior; never swallow the application's own exception or substitute its response. Unauthorized or invalid evidence is rejected at every boundary even under overload. Report safe loss/health metrics and explicit gaps. Resource and incident limits bound all work, not just ring payload.

**Consequences:** availability is favored over complete recording. **Acceptance/revisit:** force codec exceptions, missing socket, disk full and cloud failure; app result/exception must be unchanged and no raw data logged. Do not use unsafe fallback capture.

### ADR-017 — Local durable incident spool
**Status:** BASELINE. **Alternatives:** continuous disk journal, memory only, incident-only durable spool.

**Decision:** only approved incident capsules may be persisted; max local spool 100 MiB (including staging/temporary data accounting, see clarification C-05). Use private directory/files, write temporary file in same filesystem, sync file, atomic publication, sync directory and recover committed records on restart. Validate size/schema/integrity before upload. Retry with bounded backoff/jitter, stable identity and digest. Remove local copy only after matching cloud acceptance or policy expiration; no destructive deletion of active ring. Enforce cap and report rejected new incident or documented safe eviction, never block app.

**Consequences:** source process crash may preserve ring; recorder/OS/power failure may lose volatile events or uncommitted incident; device destruction loses anything not remotely preserved. **Acceptance/revisit:** interrupt before/after publication, simulate full disk, corrupted file, duplicate upload and outage. Continuous durable recording, SQLite spool metadata and full redundant recorders are not required for MVP; adopt only after measured need.

### ADR-018 — Rule-based incident detection
**Status:** BASELINE. **Alternatives:** classify every error as bug; ML anomaly inference; deterministic observation and policy classification.

**Decision:** record separate observed signal, classification, suspected cause/confidence and reproduction outcome. Observe exceptions, unexpected statuses, configured timeouts, explicit invariants and abnormal exits. Known expected validation failures or authorized deployment restarts can be expected by policy. Unknown is valid. Do not label OOM/SIGKILL as an application defect without evidence. Fingerprints group possible related incidents; they are not equivalence proofs. Anomaly scoring and historical import are optional later.

**Consequences:** silent logic bugs without oracle and unobserved events may be missed. **Acceptance/revisit:** expected rejection, unexpected exception, timeout, invariant, SIGKILL and ambiguous restart tests. False positive/negative cases documented separately.

## 5. Privacy, artifact and replay decisions

### ADR-019 — Privacy before recording, and again before persistence/export
**Status:** BASELINE. **Alternatives:** collect all then redact, hash sensitive values, default-deny typed structural projection.

**Decision:** gate 1 projects approved bounded facts inside the target before IPC or ring. Receiver revalidates trusted schema; gate 2 validates assembled artifact before durable spool, upload, generated fixture persistence or export. Cloud independently validates incoming evidence; laptop independently validates fixtures/results. Prohibit raw request/response bodies, cookies/tokens, exception messages, arbitrary `repr`, absolute paths, locals, process memory, environment dumps, user IDs and hashes of low-entropy personal values. Static code identifiers and registered routes only. Structural combinations also require review. Optional Presidio is secondary, not the trust boundary.

**Consequences:** some failures are blocked by privacy; passing checks is not proof of anonymity or legal compliance. **Acceptance/revisit:** scan fictional canaries and transformations across ring, transport test capture, spool, logs, AWS artifacts, Hypothesis state, fixtures and generated tests. Unexpected fields fail closed. No real private-data experimental collection until separately authorized.

### ADR-020 — Schema-derived starter policy, explicitly approved
**Status:** BASELINE. **Alternatives:** hand-author every trigger; automatically trust all schemas; derive proposed features and approve.

**Decision:** use FastAPI/Pydantic public schema metadata to propose bounded types, field presence and structural buckets; owner approves categories and combinations before recording. Secrets and unknown fields default to deny. Capture validated model at supported handler boundary, not raw malformed body. For historical functions without Pydantic, define public structured argument contracts without encoding known bug-trigger values or fixes. Compile per approved version at initialization, not per request.

**Consequences:** no general access to arbitrary Python internals or unknown fields. **Acceptance/revisit:** a schema containing credentials does not enable their value or structural capture by default; policy update recompiles only after approval. Automatic compiler cannot invent permissions.

### ADR-021 — Strict product mode and Strategy E research isolation
**Status:** BASELINE. **Alternatives:** raw request replay; strict reconstruction only; explicit separate transient-transformation experiment.

**Decision:** B–D receive only approved evidence and trusted public schema/build; A (raw original comparison) and E (transient input transformation) use fictional or approved public benchmark inputs only. Separate environments, no shared worker/caches, no raw input files, logs, arguments, cloud artifacts or example databases. E uses independent synthetic replacement, not retaining recognizable private fragments. Research performance does not authorize real-data opt-in. Real-data E would require separate authorization, reviewed threat model and new decision.

**Consequences:** no guarantee of exact private-value triggers or hard-crash access to original memory; Python cannot guarantee erasure of all transient memory copies. **Acceptance/revisit:** isolate original input from strict generator at OS/container boundary and test that canaries are inaccessible. Compare A–E as different information-access regimes, not equal privacy conditions. E research may be deferred last if deadline threatens strict MVP.

### ADR-022 — Bounded data-only JSON capsule
**Status:** BASELINE. **Alternatives:** pickle/executable archive, raw trace, manifest with arbitrary files, strict bounded JSON.

**Decision:** initial evidence capsule contains version, random incident/capsule IDs, registered app/build/policy/dictionary, observed failure signature, approved facts, completeness and provenance. It is not a verified reproduction. Reduced reproduction artifact is a distinct linked revision with approved synthetic fixture and verification evidence. JSON only; no uploaded Python/SQL/shell commands, arbitrary URLs, images, executable plugins or archives. Strict parsing rejects duplicate keys, nonfinite numbers, unknown fields/versions, excessive depth/size and invalid encoding. Use separate envelope with exact signed payload bytes represented in base64, hash and signature.

**Consequences:** unknown schema changes need explicit version handling; authenticated input still untrusted. **Acceptance/revisit:** tamper, oversized/deep JSON, unsupported IDs, malicious fixture, duplicate keys and nonfinite numbers never reach replay. Document 13 owns exact schema and caps; see C-01 for payload/envelope distinction.

### ADR-023 — KMS-backed integrity and narrow validation attestation
**Status:** BASELINE. **Alternatives:** hash alone; self-supplied public key; asymmetric trusted signing.

**Decision:** SHA-256 integrity; ECDSA P-256 (`ECC_NIST_P256`, `SIGN_VERIFY`, `ECDSA_SHA_256`) with KMS in deployed stack. Hash exact payload bytes, sign precomputed digest using KMS `MessageType=DIGEST`; verifier must avoid double hashing. Use established crypto library and DER signature representation. Local experiments use separate trusted development key; do not confuse local and cloud attestations. Pin public key via trusted out-of-band configuration, not capsule. Signed metadata records validator/policy version, validation time and attestation type; origin/replay verification flags are false for evidence. Signature means a trusted authority signed those exact bytes following its validation workflow, not genuine recorder origin, privacy proof, benign code or successful replay. New revision requires new signature to claim corresponding attestation; never reuse old signature.

**Consequences:** malicious authenticated uploader may obtain signed data that passes schema; all later defenses still mandatory. Key rotation, revocation and environment trust require explicit handling. **Acceptance/revisit:** modified payload+hash, forged signature, unknown key, wrong environment and double-hash tests; local signing does not satisfy deployed AWS KMS gate. Document 13 owns envelope verification details. [KMS Sign](https://docs.aws.amazon.com/kms/latest/APIReference/API_Sign.html), [key specs](https://docs.aws.amazon.com/kms/latest/developerguide/symm-asymm-choose-key-spec.html), [GetPublicKey](https://docs.aws.amazon.com/kms/latest/APIReference/API_GetPublicKey.html).

### ADR-024 — Build once, distribute the exact image
**Status:** BASELINE. **Alternatives:** rebuild from source on every laptop; mutable Docker tags; exact platform image by digest.

**Decision:** build reviewed Linux amd64 app/replay image once, pin platform-specific image manifest digest, source commit and lockfile hash, register trusted image location and runner protocol. Source must actually run registered application build; replay invokes original business logic, not a copied approximation. Pull approved image through private ECR before isolation; credentials stay in host/controller. No image supplied by capsule is directly trusted. Exact saved-image transfer is local/deployment-blocker fallback only, with verified archive integrity and loaded image identity; source rebuild is a compatibility fallback, not proof of identical digest. See C-02 for identity distinction.

**Consequences:** pinned image does not reproduce kernel, hardware, time or dependency state. ECR costs/permissions and image retention must be confirmed. **Acceptance/revisit:** source and second compatible laptop verify same approved platform manifest and runtime image identity; changed build or architecture is rejected or reported incomplete. ECR remains in final SAM stack unless explicitly revised. [ECR pulling images](https://docs.aws.amazon.com/AmazonECR/latest/userguide/docker-pull-ecr-image.html), [Docker image pull](https://docs.docker.com/reference/cli/docker/image/pull/).

### ADR-025 — Persistent restricted replay worker
**Status:** BASELINE. **Alternatives:** container per candidate; unrestricted subprocess; reusable restricted worker with reset contract.

**Decision:** one persistent Docker worker per incident/strategy with original app loaded and bounded JSON protocol over dedicated stdin/stdout; application logs must not corrupt protocol or expose raw values. Reset SQLite, mock counters, globals/caches and background work between candidates. A→B→A contamination test verifies reset behavior. Restart application process within same restricted container if reset cannot be trusted; kill/restart worker on timeout, crash or resource violation. Final five verification runs include a fresh worker. Strategy E never shares strict workers. Enforce no external network, non-root, no added capabilities, no privilege escalation, no host credentials/sockets, read-only app filesystem, bounded writable tmpfs, CPU/memory/PID limits and only approved input mounts. Verify actual host enforcement; do not fall back to unsafe execution. Use reviewed registered builds, not arbitrary untrusted executables.

**Consequences:** container startup is amortized, but state reset and OS differences can break fidelity. Docker shares kernel; not a high-assurance malicious-code sandbox. **Acceptance/revisit:** A→B→A, hanging process, worker crash, resource limit and denied egress/mount/credential tests. If reuse fails, restart app process and account for overhead in hard budgets; if isolation cannot be enforced, block replay. [Docker network none](https://docs.docker.com/engine/network/drivers/none/), [resource constraints](https://docs.docker.com/engine/containers/resource_constraints/).

### ADR-026 — Synthetic state and dependency adapters
**Status:** BASELINE. **Alternatives:** use production DB/API; record arbitrary responses; synthetic local fixtures and reviewed mocks.

**Decision:** replay FastAPI through a trusted in-process ASGI transport when compatible (including required startup/shutdown lifecycle); external networking disabled. Construct fresh SQLite fixture from typed approved data using trusted parameterized operations. Dependency mocks are registered by operation, identity and ordered behavior, with approved outcome categories and required retry/call facts. Do not execute capsule SQL, connect to production or issue live actuator commands. Reset fixtures and counters per candidate. Missing dependency/state facts produce an explicit incomplete or inconclusive outcome rather than fabricated equivalence.

**Consequences:** one state case and controlled dependency failure do not establish general database or service replay. **Acceptance/revisit:** different state or mock outcome produces correct independent verification result; unknown mock invocation fails clearly, not an accidental real call. Later service virtualization (Keploy, WireMock) requires separate privacy and side-effect checks.

### ADR-027 — Versioned features-to-strategies compiler
**Status:** BASELINE; bucket constants are predeclared experimental design values, not established optima.

**Alternatives:** manually write trigger-specific strategies; random unbounded fuzzing; compile approved features with public schemas.

**Decision:** generate bounded strategies from registered types and approved structural facts. Intersect with public schema bounds; incompatible constraints return explicit unsupported/invalid rather than widening secretly. Prioritize schema/bucket edge values before interior combinations using explicit controller scheduling where needed (do not assume Hypothesis ordering). Prohibited values are never used as seeds; placeholders must be independently synthetic and satisfy the public schema. Freeze compiler and bucket version before holdout evaluation. The reconstruction spec owns complete mapping and overflow handling.

| Evidence family | Previously proposed v1 domain / strategy |
|---|---|
| String length | empty; 1–8; 9–32; 33–128; 129–256; approved bounded alphabet |
| Integer | zero; 1–10; 11–100; 101–1000; mirrored negative magnitude ranges; approved public-boundary ranges |
| Boolean/null/enum | only policy-approved category, otherwise independently generated or unsupported |
| Array | empty; 1–4; 5–16; 17–64, bounded element strategy |
| Object | registered fields/presence, bounded nested schema; no arbitrary keys |
| Overflow/unknown | explicit state; separately approved bounded search domain or unsupported |

**Consequences:** coarse buckets reduce information exposure but can hide exact triggers; schema validity does not prove semantic equivalence. **Acceptance/revisit:** deterministic compilation to bounded strategy or explicit rejection for every supported envelope; privacy and schema properties tested. Update compiler only with version bump and new independent evaluation, not bug-specific leakage from holdout cases.

### ADR-028 — Hypothesis search and hard budgets
**Status:** BASELINE. **Alternatives:** hand-authored fixtures, unbounded property testing, bounded Hypothesis-based search plus external enforcement.

**Decision:** for B–D, use the pinned Hypothesis public API (`find` or compatible documented replacement after checking selected version) and disable example database (`database=None`). Search calls trusted original-app runner and compares failure evidence; no copied logic. External controller enforces max 100 candidate executions and 120 seconds per strategy/case, max 5 seconds per candidate, reserve five verification runs inside both limits. Count shrinking, retries that invoke app and verification; no hidden search beyond budget. `max_examples` alone is not a hard execution cap. Track worker startup/reset overhead in wall-clock budget. On budget exhaustion return explicit result, not a successful partially verified artifact.

**Consequences:** some cases won't fit even with persistent workers. **Acceptance/revisit:** test actual invocation counter, timeouts and exhaustion while shrinking. Pin library version and smoke-test chosen API before depending on it. Separate diagnostic perturbation budgets if enabled. [Hypothesis API](https://hypothesis.readthedocs.io/en/latest/reference/api.html).

### ADR-029 — Verified reduction and separate Strategy E reducer
**Status:** BASELINE for strict reduction; E is conditional research work, not required production path.

**Alternatives:** delete evidence blindly; guarantee global minimum; replay-checked reduction.

**Decision:** Hypothesis shrinks its generated candidates. For strict D, independently reduce input fields, synthetic state, mock fixtures and allowed requirements by candidate execution; accept reduction only if schema/privacy remain valid and original verification contract is satisfied. For E use separate bounded structure-aware JSON reducer over externally provided authorized experimental input, plus independent sensitive value replacements. Support objects, arrays, strings, integers, booleans and null initially; no arbitrary program reduction. Keep before/after artifact size, attempt counts and final repeatability. Preserve original capsule and signed bytes; new reduction is a linked local artifact until separately validated and signed.

**Consequences:** locally reduced does not mean globally minimum. Removal may change evidence or make a candidate match a different defect. **Acceptance/revisit:** test regression in predicate, invalid structure, privacy fragments, exhausted budget; never claim mathematical minimality. Strategy E may be reduced/deferred under ADR-042.

### ADR-030 — Verification evidence tiers
**Status:** BASELINE. **Alternatives:** match stack, hash grouping, actual execution plus independent oracle.

**Decision:** normalize observed failure using approved operation, build, exception class, code identifiers/frames, failure phase, and approved invariant/dependency facts. Distinguish `symptom_match` from `same_failure_verified` (strong registered/independent predicate) and fix-confirmed evidence (candidate exposes defect on buggy build, passes appropriate independent oracle on independently fixed build). Keep evidence tier separate from suspected root cause and cloud attestation. No raw exception text. A signature match alone never upgrades to verified equivalence. Outcomes also include different failure, not reproduced, inconclusive, blocked privacy, environment incomplete, unsupported, invalid and budget exhaustion as appropriate; specialist document must define canonical enum and distinguish reason from outcome.

**Consequences:** unknown bugs may remain symptom matches even after repeated runs; a passing fixed build is supporting evidence, not proof of unique root cause. **Acceptance/revisit:** distinct bugs with same top frame, correct result, flaky result and fixed-build regression checks; no false claim of verified reproduction without predicate.

### ADR-031 — Repeatability and replay dependency hypotheses
**Status:** BASELINE; extended perturbation is deferrable.

**Alternatives:** assume determinism by bug type; rigid mutually exclusive levels; evidence-updated hypotheses.

**Decision:** require five successful final runs under same tested configuration for repeatability, including fresh worker. Classify dependency hypotheses D0 unknown, D1 input, D2 state, D3 dependency, D4 environment/clock/seed, D5 schedule, D6 hardware; multiple labels permitted, each supported/refuted for tested cases/untested/inconclusive. If enabled, perturb controllable factors separately (proposed three runs per factor under separate diagnostic budget). No perturbation when unsupported; do not infer global determinism from five runs. D5/D6 diagnostic-only unless independently validated.

**Consequences:** seed and clock injection do not control all runtime/OS behavior. **Acceptance/revisit:** repeated inconsistent outcomes are inconclusive, not stable. Test reset and factor changes; when schedule constrained keep five final runs and defer perturbations.

### ADR-032 — CLI reproduction and regression export
**Status:** BASELINE. **Alternatives:** dashboard-only report; copied test code; laptop-first CLI with verified artifact.

**Decision:** support enrollment/doctor/supervised run and incident query/fetch/replay/export workflow (exact syntax in Document 20). Fetch verifies envelope before fixture use. Replay output states build, evidence tier, run counts, completeness and failure reason. Export failing pytest asserting correct behavior only where a legitimate oracle exists; otherwise export data-only reproduction fixture and trusted reproduction script/observed-failure test, labeled accordingly. Do not execute code from capsules or invent expected behavior. Generated local artifacts must pass privacy validation and preserve links to original signed evidence.

**Consequences:** UI is optional; CLI must be usable on a second compatible host. **Acceptance/revisit:** second machine obtains capsule from AWS, verifies, executes actual registered image, reports outcome and exports appropriate test. No production credentials or raw data embedded in generated tests.

## 6. AWS and trust decisions

### ADR-033 — Minimal AWS control plane, SAM CLI mandatory
**Status:** BASELINE. **Alternatives:** CDK/Terraform primary deployment; seven Lambdas plus workflow; thin SAM control plane.

**Decision:** root `template.yaml` and SAM CLI/CloudFormation manage one IAM-authenticated API Gateway HTTP API, two Lambda functions (ingest/query), one private S3 bucket, one DynamoDB table, one asymmetric KMS signing key, one private ECR repository, scoped IAM and CloudWatch logs/metrics. No Step Functions, ECS, Bedrock, IoT Core or persistent compute in essential MVP. SAM scaffold early; actual authorized deploy after core local proof. Local adapters/test doubles for AWS calls; `sam local` does not establish deployed IAM/KMS correctness. Use `sam validate --lint`, `sam build --use-container`, `sam local invoke`, `sam local start-api`, and authorized `sam deploy --guided`; cleanup verified after use.

**Consequences:** AWS stores and transfers approved evidence and reports, not executing arbitrary apps. Minimal backend still has charges and permissions. **Acceptance/revisit:** actual deployed API, S3/DynamoDB persistence, KMS signature and ECR image retrieval across hosts, auth denial tests; no local-only demo as completion. [SAM HTTP API](https://docs.aws.amazon.com/serverless-application-model/latest/developerguide/sam-resource-httpapi.html), [SAM API access](https://docs.aws.amazon.com/serverless-application-model/latest/developerguide/serverless-controlling-access-to-apis.html).

### ADR-034 — IAM authorization and single-team deployment
**Status:** BASELINE. **Alternatives:** public endpoints; full multi-tenant identity system; single-team IAM and short-lived credentials.

**Decision:** all five MVP routes use IAM/SigV4 auth, with distinct uploader, reader/reporting and administrator permissions as needed. Configure HTTP API IAM authorizer (`EnableIamAuthorizer`, `AWS_IAM`); scope invoke permissions to permitted routes and restrict resource access in Lambda roles. Registry updates are trusted administrative actions, not supplied by ordinary uploaders. No long-lived credentials in repository, capsules or worker. Server treats authenticated uploader as potentially malicious; validate every payload and enforce registered build/policy and access boundaries. No multi-tenant claim. Deploy only to confirmed account/region and with authorization.

**Consequences:** IAM authentication identifies a caller, not truth of the evidence. Same-team access policy must be explicit; authentication alone does not imply unrestricted authorization. **Acceptance/revisit:** unsigned, wrong role, unauthorized registry modification and cross-resource access fail; test actual deployed permissions, not only SAM local. [SAM HTTP API IAM authorization](https://docs.aws.amazon.com/serverless-application-model/latest/developerguide/sam-property-function-httpapifunctionauth.html).

### ADR-035 — S3 artifact store, DynamoDB index, recoverable ingestion
**Status:** BASELINE. **Alternatives:** store capsule bodies in table; unrestricted direct S3 uploads; validate through small API and store separately.

**Decision:** small bounded incident submission (256 KiB proposed decoded evidence limit; see C-01), private encrypted S3 immutable keys; DynamoDB single table holds metadata, build/policy references, replay reports. Reserve incident ID with stable submission digest using conditional write → validate/sign server-approved payload → conditional S3 write → verify existing object when retrying → mark available conditionally. Same ID/different original submission hash is conflict; retry same original submission resumes. Query exposes only available, authorized, unexpired incidents. Reconcile interrupted writes and stale reservations. S3 and DynamoDB are not one atomic transaction. Distinguish input/submission hash from signed payload digest; preserve both and never compare unlike hashes (C-03).

| Example PK | Example SK | Role |
|---|---|---|
| INCIDENT#id | META | status, provenance, digests, artifact ref, timestamps |
| INCIDENT#id | REPLAY#id | bounded self-attested report |
| APP#app | BUILD#digest | trusted image and protocol registration |
| APP#app | POLICY#version | approved policy/dictionary association |

Use application/time index with pagination, not table scans for normal list. Exact key syntax/index fields and consistency/reconciliation procedures in Document 19. No raw payload logging on rejection.

**Consequences:** partial ingestion and duplicates require explicit state machine; not exactly-once delivery. **Acceptance/revisit:** fault between each stage, concurrent identical/different retries, lost HTTP acknowledgement, stale pending and object hash mismatch. [DynamoDB conditional PutItem](https://docs.aws.amazon.com/amazondynamodb/latest/APIReference/API_PutItem.html), [S3 conditional writes](https://docs.aws.amazon.com/AmazonS3/latest/userguide/conditional-writes.html).

### ADR-036 — Close lifecycle with self-attested replay report
**Status:** BASELINE. **Alternatives:** omit outcome, add third Lambda, claim AWS verification; reuse ingest.

**Decision:** five routes: POST `/v1/incidents`, GET `/v1/incidents`, GET `/v1/incidents/{id}`, GET `/v1/incidents/{id}/capsule`, POST `/v1/incidents/{id}/replays`. Last route uses existing ingest Lambda, validates incident/hash/image/result/counts and bounded metadata, conditionally creates replay item. Server sets `verification_source=laptop_self_attested` and `independently_verified_by_aws=false`; no client override. Replays do not change original signed payload, and only metadata is uploaded; reduced fixtures/tests remain local in MVP. Report failed/inconclusive outcomes too. Query returns reported outcomes separately from cloud validation status.

**Consequences:** malicious client can lie about execution; cloud independent replay is optional later. **Acceptance/revisit:** duplicate report ID idempotent; conflicting content, wrong hash/build or invalid counts rejected; UI/CLI labels provenance clearly. No new Lambda/table needed.

### ADR-037 — Retention, logging, budgets and cleanup
**Status:** BASELINE; development retention defaults not measured or legal policy.

**Alternatives:** indefinite telemetry retention; always-on cloud worker; incident-only bounded serverless resources.

**Decision:** proposed seven-day development incident retention, access expiry enforced by API independent of physical deletion; S3 lifecycle and DynamoDB expiry/admin cleanup cover capsules, metadata, reports and stale pending items. S3 versioning optional (if enabled, explicitly remove/expire noncurrent versions); use immutable keys. S3 server-side encryption, block public access; signing key is not encryption key. Logs limited to approved metrics/status codes/IDs; no event dumps, capsule bodies, raw errors, headers or fixtures. Set scoped concurrency/throttles, bounded retries and log retention; check actual prices/account permissions/credits before deploy. Retain referenced build images for permitted replay window and coordinate cleanup. Budget alerts are not hard spend caps. Separate build registry lifetime from incident TTL.

**Consequences:** expired/revoked artifacts may no longer replay; lifecycle removal is asynchronous, not immediate secure erasure. **Acceptance/revisit:** expiry denies fetch, admin removal/reconciliation tested; no public buckets, orphan resources or unexpected logging. Mumbai was suggested earlier, not confirmed; region and budget are unresolved. [S3 lifecycle](https://docs.aws.amazon.com/AmazonS3/latest/userguide/object-lifecycle-mgmt.html), [DynamoDB TTL](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/TTL.html).

## 7. Measurement, dependencies and scope decisions

### ADR-038 — Predeclared performance and capture gates
**Status:** BASELINE as engineering acceptance targets; no achieved results.

**Alternatives:** claim zero overhead; measure only p95 or ring bytes; measure whole system and completeness.

**Decision:** compare baseline without BTM, approved JSON recorder and equivalent binary candidate; normal, overload and AWS-offline conditions. Same workload/build; warmups and at least five repeated measurement runs. Proposed 50 and 100 requests/s only if baseline sustains them; invalid workloads disclosed. Track p50/p95/p99, throughput, combined SDK/agent CPU/RSS, drops, capsule completeness, actual history, snapshot cost and artifacts. Independently inject at least 100 incidents per workload condition and report exceptions and abrupt termination separately. Complete means profile-required evidence is present, not simply a capsule file exists. Keep gates fixed before measurements.

| Metric | Current proposed gate |
|---|---:|
| p95 increase | ≤1 ms AND ≤5% |
| p99 increase | ≤2 ms AND ≤10% |
| CPU increase | ≤5 percentage points of one logical CPU core (SDK + agent) |
| Combined incremental RSS | ≤64 MiB |
| Encoded ring ceiling | ≤8 MiB |
| Proposed binary ring allocation | 2 MiB (conditional) |
| Local spool | ≤100 MiB |
| Event loss normal | ≤1% |
| Complete supported incidents normal | ≥99% |
| Complete supported incidents overload | ≥90% |
| Recorder-induced app failures | 0 observed |
| Mandatory evidence silently omitted | 0 |
| Detected seeded private canaries | 0 |
| Synchronous disk/cloud I/O on app hot path | 0 |

**Consequences:** small endpoint latency targets are stringent; noisy measurements may be inconclusive. O(1) fixed-frame ring insertion does not imply constant wall-clock latency or full capture cost. Projection O(F+B) for bounded inspected fields/bytes; ring O(N), snapshot O(N) scan + O(K) copy, search O(C×R) plus management overhead. **Acceptance/revisit:** publish raw workload/config/results and failed gates; optimize or narrow claim. No post-hoc relaxation. See Document 22 for detailed benchmark protocol and resource accounting.

### ADR-039 — Independent evaluation and actionable pilot gate
**Status:** BASELINE methodology; historical execution pending.

**Alternatives:** only handpicked demonstration bugs; run all historical projects before MVP; small staged independent pilot plus hard cases.

**Decision:** E001 controlled categories; then independent BugsInPy screening in parallel when resources permit. Original benchmark reports 493 across 17 projects; previously identified priority pool 82 from FastAPI (16), Sanic (5), Tornado (16), Scrapy (40), HTTPie (5). Counts are published corpus counts, not eligible cases; pin/check corpus revision and reproduce both original buggy and fixed baseline. Filter for observable exception, bounded structured entry point, compatible environment, safe dependencies and independent oracle. Log screened/eligible/ineligible/failed build/timeout/uncertain/unscreened counts. No fixed code or original failing input/test leaks into strict generation. Use existing harness as a lead, not guaranteed working dependency. Proposed harness budget 2 person-days, 20 min per environment, 60 s baseline run, up to 10 eligible pilot cases; cut to five or fewer if needed. Search budgets apply separately per strategy.

| Strategy | Information access and purpose |
|---|---|
| A | Original approved experimental input baseline |
| B | Generic privacy-safe generation |
| C | Approved incident-guided structural/state/dependency generation |
| D | C plus additional artifact minimization |
| E | Separate authorized transient transformation + reducer research |

Predeclare controlled target 3/3 and historical strict-mode pilot threshold 60%. At/above threshold: continue compiler and widen independent evaluation. Below with category-specific gaps: narrow supported claim. Below due to insufficient approved features: revise compiler and evaluate new holdout. E gains justify research, not automatic real-data use. Neither succeeds: halt feature expansion and investigate. Counts first; per-category and per-case paired strategy results, eligibility/coverage denominators, failures and exclusions, Wilson intervals for small binomial samples (not correction for selection bias). Do not claim general success from small non-random pilot. If fewer than planned cases, gate provisional.

**Consequences:** environment failures may dominate; historical pilot is research, not a dependency for controlled MVP. **Acceptance/revisit:** lock holdout and compiler before testing; disclose deviations and unrun cases. Do not invent screening totals. [BugsInPy](https://github.com/soarsmu/BugsInPy), [follow-up harness](https://github.com/reproducing-research-projects/BugsInPy).

### ADR-040 — Reuse existing tools only after validation
**Status:** BASELINE.

**Alternatives:** fork all relevant repositories, adopt raw capture tools directly, use narrowly scoped libraries/adapter experiments.

**Decision:** Hypothesis for strict synthetic search; Pydantic/FastAPI for schema/SDK; trusted standard cryptographic and AWS libraries; simple custom recorder/IPC/fixture adapters. Treat Keploy, rr, Crashpad, OTel/eBPF, Presidio, StepStitch, RepoRepro, ReproZip, rosbag2, PX4, Renode, cFS and Greengrass as research/conditional or future integrations, not all runtime dependencies. Review exact source/release, licenses/notices, transitive dependencies, SBOM, maintenance, privacy interception, permissions, side effects and actual integration tests before adoption. Never enable raw capture to save time.

**Consequences:** custom work remains at privacy, evidence, compiler, replay and verification layers. **Acceptance/revisit:** each integration has documented pinned version, capability, test and fallback. Prior repo descriptions are not audited performance or security evidence. Document 04 owns the detailed source map and aviation references.

### ADR-041 — Deferred mechanisms and platform expansion
**Status:** DEFERRED for essential MVP.

| Mechanism | Reason not now | Reopen condition |
|---|---|---|
| mmap / shared-memory recorder | synchronization, persistence and privacy complexity | measured IPC bottleneck/loss; approved versioned protocol, complete-write recovery, tmpfs/swap/core-dump controls |
| multi-tier / dual / priority rings | added memory and complexity | measured single-ring completeness failure; explicit total budget |
| continuous disk journal | write amplification and exposure | demonstrated durability requirement and privacy/cost review |
| Rust/Go/C recorder | rewrite risk before profiling | identified Python bottleneck and compatibility tests |
| Keploy/OBI production capture | may see raw traffic, privileges | verified pinned privacy-before-retention hook and authorized deployment |
| rr/QEMU/native minidumps | sensitive traces and compatibility | separate reviewed adapter, privacy/isolation/host compatibility tests |
| Step Functions + Fargate | more infrastructure, no need for laptop-first MVP | actual judging need or independent cloud replay demand after local success; controlled artifact access, isolated execution, no live dependencies |
| Bedrock | explanation not verification | sanitized-input benefit measured, no raw data or authority to declare success |
| ROS/PX4/Renode/cFS/Pi/RTOS | different physical and runtime constraints | platform-specific authorized evidence, bounded resources, simulator/emulator and interlock tests |
| dashboard, Cognito, multi-tenancy | scope and auth complexity | confirmed requirement after CLI vertical slice |

Do not imply avionics qualification or identical behavior across devices. No replay of live actuator commands. **Acceptance/revisit:** deferred features absent from essential dependencies/resources; each proposed extension has its own decision and acceptance tests.

### ADR-042 — Scope cuts and completion gates
**Status:** BASELINE. **Context:** deadline, team size and challenge scoring details are unknown.

**Decision:** protect essential vertical slice: three controlled failure classes, E001, feature compiler, supervised bounded IPC recorder, isolated persistent replay, signed data-only capsules and tamper tests, privacy canaries, second-machine replay, appropriate regression export, deployed SAM ingest/query/report and exact image distribution. Order of cuts: (1) extended perturbations, (2) advanced sandbox enhancements only, never mandatory restrictions, (3) defer KMS until actual deploy while using separate local key, (4) reduce historical pilot, (5) reduce E reducer scope, (6) defer E entirely. Do not cut privacy, core isolation or deployed AWS requirement. Binary optimization conditional, not a completion blocker. Keep all nonessential features deferred.

**Consequences:** no calendar estimate without team/deadline; no claim of completed project until gates met. **Acceptance/revisit:** M0 foundation/E001; M1 independent recording; M2 secure laptop reproduction; M3 actual AWS transfer/report; M4 privacy/security/performance and challenge demonstration. Document 24 owns detailed milestones and tasks. Failed gate stays visible; project owner may narrow demonstrated scope, but unsupported features cannot be advertised as passing.

## 8. Consistency clarifications requiring cross-document review

These are proposed technical clarifications, not hidden changes to the earlier documents. They resolve boundary conditions that Codex must not guess. Verify against Documents 01–02 and adopt in the specialist specifications before implementing the affected interface.

| ID | Ambiguity | Proposed resolution | Owner |
|---|---|---|---|
| C-01 | 256 KiB payload vs base64 envelope/API limits | Apply 256 KiB to decoded evidence payload; separately bound raw submission, signed payload including server metadata, and encoded envelope. Base64 of 256 KiB alone needs 349,528 bytes. Define caps in Document 13 and enforce before decode/parse; reject rather than truncate. | 13, 19 |
| C-02 | OCI registry manifest digest vs Docker image ID vs archive SHA | Registry digest identifies platform manifest; local image ID identifies config; archive hash verifies transferred bytes. Registry records each required identity explicitly; do not compare unlike digests. Verify loaded image and provenance on save/load fallback. | 15, 17 |
| C-03 | Server-added validation time changes digest on retry | Store original submission digest and final signed payload digest separately. Reserve stable server metadata once; concurrent/retried sign/write converges on one immutable winning object; ECDSA signatures need not be byte-identical. Verify existing object and use its actual signed bytes. | 13, 19 |
| C-04 | App hot path 'no I/O' vs direct Unix send | No blocking disk/cloud I/O; bounded non-blocking local socket send is explicitly allowed. Never retry on hot path. | 08, 09, 22 |
| C-05 | Ring/spool cap versus overall resource use | 8 MiB is encoded ring ceiling, not total RSS; 100 MiB spool accounting includes owned temporary/staged artifact bytes. Bound snapshots, IPC buffers and cold jobs separately, count all in memory metrics. | 08, 22 |
| C-06 | Freeze ring versus continued observation | Freeze incident boundary/owned snapshot, never pause app or indefinitely stop ring; single owner coordinates copy and bounded receive backlog. | 08, 11 |
| C-07 | Signed evidence versus local reduced fixture | Cloud signature covers original approved evidence only. Local generated revision has its own hash/provenance and, if signed, separate local trusted key/attestation; never inherit cloud signature. MVP uploads report metadata only. | 13, 16, 19 |
| C-08 | Three controlled bugs vs Strategy E gate | Controlled strict-mode 3/3 is required; historical 60% is provisional engineering gate. E never replaces strict-mode privacy or demo gate. | 14, 23, 24 |
| C-09 | Binary frame payload vs event budget | 16,384 denotes physical records/frames, not guaranteed logical events. JSON comparator uses equivalent bounded evidence and records; continuation gaps reduce completeness. Codec not frozen before benchmark. | 08, 09, 22 |
| C-10 | No network vs ASGI lifecycle and mocks | Use in-process transport and reviewed lifecycle/reset. If a real network dependency is required, profile unsupported until an approved isolated adapter exists. Pull ECR image before isolation. | 15 |
| C-11 | Source supervisor launching Docker app | Source container and independent host recorder require explicit restricted Unix socket endpoint exposure and lifecycle supervision; do not mount broad host directories or Docker socket inside target. Document exact binding/enrollment mechanism and validate credentials/namespace mapping on Linux. | 08, 10, 15 |
| C-12 | Local key vs cloud public-key trust | Separate key IDs/trust stores and attestation labels; no cloud fallback to dev key. Provision trust out-of-band, verify approved environment, handle retired/revoked keys. | 13, 21 |
| C-13 | Five repeats vs 100 attempts | Reserve five invocations and wall-clock allowance before search; final fresh-worker start included. If budget cannot accommodate repeats, result not verified. | 14, 15, 16 |
| C-14 | Report result vocabulary vs independent evidence | One versioned canonical outcome enum in Document 16; supporting reason/evidence tier/provenance separate. Client cannot mark AWS-independent verification; symptom match is not verified. | 16, 19 |
| C-15 | Complete capsules under overload | Independent injected-failure ledger supplies denominator including zero-capsule events; profile completeness does not mean replay success. Define normal/overload workload before measurement. | 22, 23 |
| C-16 | Approval of structural features vs dictionary | Dictionary and public schema describe encoding/search domains, not permissions. Policy must separately authorize each field/category/combination. | 09, 12, 14 |

## 9. Single ownership of constants and interfaces

The following register records earlier agreed/proposed values for traceability. Do not duplicate definitions in runtime modules. The owner document must turn them into one versioned configuration/schema source and other documents reference its identifiers. Values not yet defined are not permissions to choose arbitrary defaults.

| Item | Baseline | Authoritative future owner |
|---|---|---|
| Ring desired history/count/bytes | 60 s / 16,384 records / 8 MiB | 08 |
| JSON reference event max | earlier 512 B ceiling, confirm equivalence comparator | 09 |
| Binary candidate | 128 B, 48+80, 2 MiB at 16,384 | 09 (conditional) |
| Maximum fields/inspection/depth/continuations | finite; exact values pending | 09, 12 (privacy ceiling wins) |
| Snapshot/incident storm/drain budgets | finite; exact values pending | 08, 11 |
| Spool cap | 100 MiB | 08 |
| Capsule decoded evidence | 256 KiB proposed, separate envelope cap pending | 13 |
| Compiler buckets | ADR-027 v1 proposals | 14 |
| Search and final verification | 100 executions / 120 s / 5 s each / 5 repeats inside budget | 14, 16 |
| Worker CPU/RAM/PIDs/tmpfs | bounded and enforced; exact profile values pending | 15 |
| Extended perturbation | proposed 3 runs per factor, separate budget | 16 |
| Cloud development incident retention | proposed 7 days | 17, 19 |
| AWS region, account, budget | unconfirmed | 18 |
| Performance thresholds | ADR-038 | 22 |
| Historical eligibility/pilot/60% | ADR-039 | 23 |

No exact dependency release, signing key ID, private registry URL or cloud account ID is invented in this register.

## 10. Cross-document and implementation verification checklist

Before marking this register accepted:

- [ ] Compare actual Documents 01 and 02 against ADR-001–042 and C-01–16; record any conflicts without silently changing them.
- [ ] Ensure each later specialist document lists relevant ADR IDs and has explicit ownership of its fields, constants and acceptance tests.
- [ ] Ensure implementation milestones start with E001; SAM scaffold may be parallel, cloud deployment is not a substitute for local proof.
- [ ] Ensure a single strict privacy boundary precedes all recording and persists through all codecs and sinks.
- [ ] Ensure source app and replay worker use the exact approved build; no copied buggy business logic.
- [ ] Ensure no raw input from A/E reaches strict-mode environment or retained/cloud artifacts.
- [ ] Ensure binary codec remains conditional, single ring remains baseline, mmap remains deferred.
- [ ] Ensure IAM, KMS, ECR, S3 and DynamoDB permissions/cost/region are checked before provisioning.
- [ ] Ensure capsule trust and replay report provenance are not confused with genuine origin or independent replay.
- [ ] Ensure every testable threshold has a defined denominator, workload and measured result; unsupported outcomes are retained.
- [ ] Ensure no deferred feature is silently introduced as essential or advertised as implemented.

### Decision change template

```markdown
### ADR-NNN — Title
Status: Proposed / Accepted / Superseded / Deferred
Date:
Owner and approval:
Supersedes / affected ADRs:
Context and requirement IDs:
Alternatives considered (include safe fallback):
Decision and rationale:
Consequences (privacy, security, performance, scope, cost):
Evidence and reproducible experiment references:
Compatibility, migration and rollback:
Affected documents and code:
Acceptance tests and measured outcomes:
Remaining uncertainty / revisit trigger:
```

Codex MUST record unsuccessful experiments and discrepancies. A failed optimization is not grounds to relax a privacy or verification invariant. Do not silently treat a provisional numeric target as a scientific result.

## 11. Supporting sources and research limits

These primary references support mechanisms, not evidence that BTM works. Detailed repository investigation and aviation source analysis belong in Document 04.

| Reference | Supports decision |
|---|---|
| [FAA AC 20-186A](https://www.faa.gov/documentLibrary/media/Advisory_Circular/20-186A.pdf) | Independence, recorder checks and survivability inspiration (ADR-006,008) |
| [FAA Investigative Technologies ARC report](https://www.faa.gov/sites/faa.gov/files/Investigative-Technologies_final-report.pdf) | Triggered transmission and data protection inspiration |
| [GE Aerospace 3254F recorder datasheet](https://www.geaerospace.com/sites/default/files/enhanced-aircraft-flight-recorder-3254F.pdf) | Parameter dictionaries, acquisition rates and partitioning inspiration (ADR-012) |
| [DTC crash-protected storage qualification](https://www.dtc-ag.ch/downloads/services/aSi_Datenspeicher_Aviatik_e.pdf) | Qualification mindset, not software certification |
| [Linux tracing ring buffer design](https://www.kernel.org/doc/html/v6.7/trace/ring-buffer-design.html) | Overwrite recording precedent; not a requirement to implement kernel lockless ring |
| [Linux unix(7)](https://man7.org/linux/man-pages/man7/unix.7.html) and [send(2)](https://man7.org/linux/man-pages/man2/send.2.html) | Datagram boundaries, credential checks and nonblocking send (ADR-009) |
| [Python struct](https://docs.python.org/3/library/struct.html) | Explicit binary layout and buffer packing (ADR-011) |
| [FastAPI request bodies](https://fastapi.tiangolo.com/tutorial/body/) | Public Pydantic schema metadata, not privacy permission (ADR-020) |
| [Hypothesis API](https://hypothesis.readthedocs.io/en/latest/reference/api.html) | Bounded strategies and search settings; pin selected release (ADR-027,028) |
| [Docker resource constraints](https://docs.docker.com/engine/containers/resource_constraints/) and [none network](https://docs.docker.com/engine/network/drivers/none/) | Restricted replay, not VM-level isolation (ADR-025) |
| [AWS SAM developer guide](https://docs.aws.amazon.com/serverless-application-model/latest/developerguide/what-is-sam.html) | SAM deployment and local development (ADR-033) |
| [AWS KMS Sign](https://docs.aws.amazon.com/kms/latest/APIReference/API_Sign.html) | Digest signing and external public-key verification (ADR-023) |
| [AWS ECR image pull](https://docs.aws.amazon.com/AmazonECR/latest/userguide/docker-pull-ecr-image.html) | Image distribution (ADR-024) |
| [BugsInPy repository](https://github.com/soarsmu/BugsInPy) | Historical bug corpus, subject to eligibility screening (ADR-039) |
| [pyperf documentation](https://pyperf.readthedocs.io/) | Repeatable performance measurement methodology (ADR-038) |

Original project research and critiques informed the decisions; their early AWS workflow, in-process capture, raw artifacts and broad device scope are superseded. Earlier aviation review could access public portions, but not complete paid ED-112A/ARINC 767 standards or all FAA portal material. No proprietary Boeing algorithm, full certification or exact hardware implementation is asserted. Current checks of AWS IAM/SAM, KMS and Docker documentation establish API/mechanism support only. License, selected version, source compatibility, actual capture loss, binary advantage, reproduction rates, real AWS permissions/cost and challenge privacy rules remain unverified.

## 12. Final baseline summary

The authoritative direction is one authorized FastAPI application with an independent bounded recorder, privacy projection before recording, versioned evidence contracts, incident-only durable spool, signed data-only evidence through a two-Lambda SAM backend, exact build distribution through ECR, strict isolated synthetic reconstruction and original-app replay on a second compatible laptop, with honest verification and self-attested outcome reporting. The Boeing-inspired binary frame is an optimization candidate, not a precondition for reproduction. Neither universal capture nor zero overhead nor guaranteed personal-data absence nor global minimum reproduction is claimed.

**End of original decision register.** Next in the approved sequence: Document 04 — `RESEARCH_AND_REFERENCES.md`. Do not treat the reference links or proposed numbers as tested implementation results.

## 13. Reconstruction innovation amendment (2026-12-12)

The owner-supplied disposition in [RECONSTRUCTION_INNOVATIONS.md](../reproduction/RECONSTRUCTION_INNOVATIONS.md) is adopted as a subordinate research plan. Existing baseline decisions remain in force: strict reconstruction is synthetic-only; Strategy E is separated; the original registered application is the execution target; and all candidates share existing worker, verification and resource controls. Zero-payload search is an E001 comparator. Relation/constraint features, a local solver, fictional-corpus retrieval and synthetic worker coverage remain optional pending evidence and privacy review. No event/capsule schema or cloud-scope decision is changed by this note. Any new source-side feature semantics still require an applicable ADR and owner-spec revision before implementation.

## 14. ADR-043 • Integration corrections and console scope

Adopt the [14 December decision table](../LIMITATIONS.md) for the next implementation. Retain Doc 13 as the single upload and signed payload grammar, Doc 19 for storage and reporting, and Doc 20 for commands. Conflicting examples would otherwise create unverifiable receipts and duplicate objects. Preserve the original byte ceilings and the tighter cloud sublimits. Keep offline console results distinct from production evidence. Reopen this decision if deployed data, compatibility tests or selected adapters require a migration.
