# Portable capture, change impact and AWS replay

> [Current local demo and commands](../../SUBMISSION.md) | [Measured results and open gates](../evidence/local_submission.md)

PRD v1.1 companion • 14 December 2026 • Proposed • All experiments NOT_RUN

The target is **any containerised app with a qualified adapter**, within its tested failure profiles. A container supplies an execution environment. The adapter supplies evidence, a reset procedure, synthetic fixtures and an independent way to recognize the failure. Hardware faults, races and unsupported state remain diagnostic cases. The first qualification target remains FastAPI on Linux amd64.

## 1. Release boundaries

The [PRD](../foundation/01.PROJECT_SPECIFICATION.md) owns the requirements. The [execution plan](../../24.PLANS.md) retains all 77 tasks. The following work depends on E001 and sits outside its scoring. Track each capability separately by adapter, version and environment. A failed experiment leaves the laptop path available.

| Requirement | Proposed capability | Evidence required for promotion |
| --- | --- | --- |
| BR-01 | Count changed files and estimate impact | Golden diffs match Git. Every inferred file has a reason and a path. Report missed edges and false positives against labeled examples. |
| AD-01 | Language-neutral adapter with OpenTelemetry integration | Run the common qualification suite for each supported profile. Reject a raw URL canary before any export. |
| EM-01 | Local AWS dependency simulation | Complete trial E1 with an independent failure predicate and a healthy control. |
| RT-01 | Lambda extension and ECS/EKS sidecar | Qualify each separately under shutdown, pressure, missing recorder and concurrent invocation tests. |
| MEM-01 | DynamoDB strategy history | A matching entry changes proposal order only. Expired, revoked, incompatible and cross-app entries produce misses. |
| CI-01 | Regression gate and release comparison | A known buggy, fixed and reintroduced sequence produces the expected results. A missing image leaves an explicit gap. |
| VM-02 | Isolated Lambda MicroVM replay | Complete trial E2 and verify independent evidence before enabling a cloud result. |
| PAR-02 | Step Functions parallel search | Simultaneous requests, retries and late completions cannot exceed the shared limits or duplicate a final run. |
| GEN-02 | Bedrock candidate proposals | Reject unsafe input and malformed output. Show measured gain over deterministic search within equal budgets. |
| MCP-02 | AWS Ops Agent read access | Only scoped summaries are returned. Deny mutation, raw evidence access and cross-application queries. |
| ALM-02 | CloudWatch alarm preservation | Measure retained evidence and delay with timely, duplicate, stale and missing notifications. |

The first six items are compatible extensions in intent. Any new persistent store, transport, report field or deployed component requires a separately versioned design before rollout. The last five require v2 scope. Neither group changes v1 wire formats, the five production routes, two business Lambdas, or laptop self-attestation.

## 2. BR-01 • What changed and what might break

Run analysis on a trusted checkout or isolated CI job. For a pull request compare the merge base of target and head to head. For a release compare the two immutable revisions directly. For a feature spanning several commits, count the net diff once. Record both commit IDs, comparison type, Git version and rename threshold. If history is shallow or the merge base ambiguous, report incomplete history. An uncommitted preview must declare its staged, working tree and untracked scope separately.

1. Parse NUL-delimited `git diff --name-status -z -M50% <base> <head> --` as status records. Count each rename once, keep both paths, count a copy at its destination and a deletion at its old path. Count binary, generated and submodule entries in the total and identify exclusions from semantic analysis. Show additions, modifications, deletions, renames and other statuses. Never sum per-commit counts.
2. Map changed hunks to enclosing symbols on **both** trees. Use the old graph for removed callers and deleted definitions, the new graph for added ones and a rename map to reconcile identities. Start with Python AST and import resolution. Add reviewed Tree-sitter parsers or language servers per language. Parse untrusted changes without running repository scripts, build hooks or project plugins.
3. Follow reverse calls and imports. Add typed edges for registered routes, handlers, jobs, events, schema fields, configuration and data contracts when the adapter can resolve them. Use cycle detection, shortest evidence paths and a declared node, edge, depth and time budget. Record unresolved dynamic dispatch, missing parsers and truncation. Report historical co-change separately as a suggestion, with history window and sample count.
4. Deduplicate by repository path after rename reconciliation. Exclude changed paths from the additional impact count. Give direct matches precedence over transitive ones. List tests as a separate overlapping selection and show confidence by evidence type. Never convert a guess into a confirmed break. If critical resolution fails, run the full eligible suite and label impact incomplete.
5. Map entry points to reviewed operation IDs and eligible synthetic regressions. Keep graphs, code, paths, diffs and commit messages local to the trusted checkout. Cloud jobs receive approved IDs and digests only. A graph cache is data only, keyed by revision and parser version. Never deserialize untrusted pickle or execute repository configuration.

**Worked example.** A feature modifies a price calculator, renames its schema and deletes a helper. Git reports three changed files. Two other files call the calculator and a third imports one of those callers. Report three additional potentially affected files and six unique files in the union. A test covering both callers runs once. A file suggested solely by commit history stays outside the six.

**Evaluation.** Include renames with edits, spaces in paths, deleted symbols, cycles, dead code, indirect data coupling, reflection and a missing language server. Record per-language precision and recall against a reviewed affected set, analysis time, peak memory, graph coverage and regressions skipped compared with a full run. A smaller selected suite alone does not establish safety.

## 3. AD-01 and RT-01 • Adapter qualification

Each trusted build registers an adapter ID, runtime and framework versions, architecture, public schema digest, approved feature dictionary and policy, supported operations, fixture and reset capabilities and verifier revision. Resolve this manifest locally by approved build identity. Keep it outside capsule v1. An unknown adapter can produce only an explicitly supported diagnostic result.

- **Capture.** Read validated application values at reviewed hooks. Project finite categories before constructing telemetry. Use a dedicated OpenTelemetry integration that emits only approved codes into the existing event encoder. Disable automatic request attributes, exception recording, baggage, query strings, headers and default exporters on this path. A downstream collector cannot undo a leak. Drop an invalid observation without delaying the application.
- **Replay.** A language-specific runner inside the registered image accepts the bounded fixture protocol, resets state, executes original application logic and returns normalized observations. The common controller owns strategy selection, timeouts and verification. A parser for a language confers no capture or replay support.
- **Deployment.** A sidecar needs authenticated, workload-scoped local transport and per-instance sequence isolation. Test replacement, restarts, overlapping requests and termination ordering. A Lambda extension must account for invocation boundaries, freeze/thaw, timeout and shutdown. Never join unrelated invocations or assume a flush after death. If the existing Linux sender identity contract cannot be met, block that profile pending a new transport review.
- **Promotion.** Establish FastAPI parity first, then qualify one second runtime on the same public fixtures. Publish a matrix by runtime, deployment and failure class. Require golden event compatibility, denied-field canaries at the first export and all downstream surfaces, baseline latency/loss limits, crash completeness, exact-image reset and 5/5 verified replay including a fresh worker for each claimed class. Mark untested combinations unsupported.

## 4. Two feasibility trials

### E1 • Local dependency timeout (EM-01)

After the controlled dependency case works, pin AWS Emulator and choose one supported operation such as DynamoDB GetItem. Seed a fictional record and fix SDK retries and timeout policy. Use only local emulator credentials. Bind emulator and fault proxy to loopback in an isolated test environment with no external route. Keep the v1 worker network disabled. Use a reviewed local IPC bridge restricted to that one operation, or mark the trial blocked if the registered build cannot use it. Never silently substitute a mock and claim emulator success.

Run a healthy read, inject a delay beyond the client timeout at the registered ordinal, then restore the healthy read. Run throttling separately as a negative control. Confirm that the original app exhibits the expected dependency failure and that the verifier distinguishes throttling and unrelated errors. Require clean resets, 5/5 final matches with one fresh worker, no external requests or seeded leaks and the standard budget. Record calls, retries, elapsed time and fidelity gaps alongside the existing mock baseline. This tests application behavior under injected faults. IAM, KMS policy and real service behavior require live qualification.

### E2 • Exact image and no egress (VM-02)

Use an authorized, cost-capped development account. Check x86 availability, quotas and network controls in ap-south-1 first. A MicroVM image built from a Dockerfile has its own identity. Record it separately from the registered linux/amd64 ECR child manifest. A trusted staging step verifies the manifest and layer digests and prepares an offline image bundle. Verify the loaded configuration and content against that manifest inside the isolated environment. Never rebuild the app or include registry credentials in an image or snapshot.

Start with a disposable synthetic isolation probe. Default public egress is unacceptable. Use a dedicated VPC connector with no public or production routes, no outbound permissions, no public ingress and explicit DNS controls. Verify effective denial from the guest and child for DNS, IPv4/IPv6, metadata, AWS APIs and private destinations using controlled probes. Keep control traffic separate. Restrict the inner worker as in Document 15, including no network, no credentials or Docker socket, bounded scratch and effective CPU, PID and memory limits. If nested execution requires exposing host privileges to the app or connectivity cannot be excluded, stop and record BLOCKED.

Use a clean prebuilt environment without incident data. Start the 120-second clock before per-job launch and staging. Include transfer, identity checks, resets, search, final verification and result collection. Record separate cold preparation cost and end-to-end latency. Reserve five of 100 actual executions for the final checks, enforce five seconds per candidate and use a fresh worker for at least one final run. Destroy job state on success, cancellation or timeout and confirm cleanup. Compare cold and warm results against laptop replay on the same case. Report failures, peak resources, cost per verified case and any overrun.

**Result provenance.** Only a separate trusted verifier outside the application may sign a v2 receipt binding job nonce, capsule digest, app and environment digests, policy, predicate, isolation evidence, actual counters and normalized final results. Reject forged, stale or replayed receipts. Display “Cloud replay verified by BTM on AWS” only after receipt validation and 5/5 independent matches. AWS hosting or KMS signing alone cannot establish failure equivalence. Preserve the laptop result separately, including disagreements.

## 5. AWS integration and cost controls

| Capability | Data flow and failure handling | Evaluation |
| --- | --- | --- |
| MEM-01 | Derive an app-scoped, versioned keyed fingerprint over approved coarse failure, operation, adapter, build, schema and policy categories. Jointly review linkability and suppress rare combinations. A separate DynamoDB namespace holds strategy IDs, verified counts by provenance and expiry only. Use conditional updates and deduplicate receipts. Enforce expiry at read time and invalidate on revocation. Keep laptop hints local until independently validated for shared use. | Compare warm and cold search on held-out incidents. Test collisions, stale versions and poisoned reports. A hint only reorders proposals and cannot skip validation or earn extra attempts. |
| CI-01 | CodeBuild or GitHub Actions selects safe synthetic cases from BR-01. Verify the original baseline first, then run the same fixture against each separately registered target digest. Keep untrusted PRs away from cloud credentials and signing keys. Use the qualified replay environment even when CI starts the job. | Block a confirmed recurrence under a trusted correctness oracle. Report missing evidence or infrastructure failure separately. Compare older releases in order. Bisect only a monotonic interval and confirm adjacent good/bad builds. Otherwise report observed intervals and gaps. |
| PAR-02 | After E2, compare serial execution with a bounded Step Functions Map. Pass opaque job references only. A single controller issues unique dispatch tokens through conditional DynamoDB writes. Reserve five final tokens, stop search at 95, charge uncertain sends, deduplicate retries and cancel outstanding work at the common deadline. | Race two workers for the last token. Reject late writes and duplicate results. Require isolated resets per worker and serial final checks. Promote only with measured latency benefit inside the cost ceiling. |
| GEN-02 | After deterministic baselines, submit a bounded public schema and explicitly approved categories to an approved regional Bedrock model. Exclude code, original values, raw exceptions, secrets, hidden oracles and user text. Disable payload logging and tools. Validate returned JSON as an untrusted proposal. | Freeze model ID, prompt revision, call and token ceilings. Include inference latency in the same deadline. On rejection or timeout use remaining deterministic capacity. Compare verified yield, leakage and cost against equal-budget controls. |
| MCP-02 | A separate read-only MCP facade exposes incident lists and sanitized report summaries to AWS Ops Agent. Bind identity to app scope on every request and page. Use a read-only role and tool allowlist. No capsule retrieval, prompts from logs, replay launch, deployment or writes. | Exercise pagination, revoked access, cross-app IDs and instruction-like report text. Audit bounded access metadata. A denied tool must have no side effects. |
| ALM-02 | CloudWatch ALARM transitions reach EventBridge and a proposed scoped queue. A trusted host relay validates account, alarm ARN, event ID, time and workload mapping before requesting a bounded local snapshot. Keep AWS credentials out of the app and recorder. Deduplicate, rate-limit and expire requests. | Compare event arrival delay with actual retained history. Record partial or missed windows. Never infer a failing request from an aggregate alarm. Local triggers remain primary. |

Deploy optional resources in separate SAM/CloudFormation stacks with independent roles, explicit regional availability checks, rollback and cleanup. Set per-job spend estimates, concurrency and daily admission limits before enabling jobs. Stop admissions when limits are reached. Use billing alarms for visibility, with hard limits in the controller. Account for compute, orchestration transitions, storage, logs, transfer and model tokens. Keep payloads out of workflow histories and diagnostics. Disable a failing extension independently.

## 6. Evidence and adoption decisions

The six repository READMEs informed the design. No code or dependency was imported. Pin a revision, inspect licenses and benchmark accuracy before adopting any implementation.

| Repository | Useful mechanism | BTM decision |
| --- | --- | --- |
| [eracle/code-graph-analysis](https://github.com/eracle/code-graph-analysis) | Tree-sitter and NetworkX call graphs | Use parser adapters and bounded traversal. Avoid its pickle cache at trust boundaries. |
| [fulcrologic/blast-radius](https://github.com/fulcrologic/blast-radius) | Clojure qualified-keyword coupling and explicit blind spots | Model shared schemas and events only where the adapter knows their meaning. |
| [chiragrathi-1x/py-impact](https://github.com/chiragrathi-1x/py-impact) | Python AST, imports and upstream callers | Start here conceptually. Flag reflection and dynamic imports as unresolved. |
| [buddyh/blast-radius](https://github.com/buddyh/blast-radius) | Language-server references, ripple paths, tests and Git co-change | Keep semantic references separate from historical correlations. |
| [Idrees-Saifuddin/blast-radius](https://github.com/Idrees-Saifuddin/blast-radius) | Laravel entry points, test gaps and edge confidence | Connect affected operations to synthetic cases without recording live queries. |
| [mamoor123/blast-radius-agent](https://github.com/mamoor123/blast-radius-agent) | GitLab Orbit change analysis and heuristic fallback | Provide a degraded local report when graph services are unavailable. Keep risk explanations visible. |

### AWS evidence reviewed on 14 December 2026

- [AWS Emulator launch](https://aws.amazon.com/about-aws/whats-new/2026/11/aws-emulator-now-available/) and [service limitations](https://docs.aws.amazon.com/emulator/latest/userguide/what-is-service.html) support operation-specific trials. Service counts in [secondary coverage](https://www.unite.ai/aws-releases-local-emulator-written-entirely-by-autonomous-ai-agents/) do not establish fidelity.
- [x86 announcement](https://aws.amazon.com/about-aws/whats-new/2026/11/aws-lambda-microvms-x86-architecture/) and [Mumbai rollout](https://aws.amazon.com/about-aws/whats-new/2026/08/lambda-microvms-5-additional-regions/) establish separate capabilities. [AWS networking](https://docs.aws.amazon.com/lambda/latest/dg/microvms-networking.html) documents default internet egress. [Nested Docker observations](https://awsteele.com/blog/2026/06/23/some-notes-on-lambda-microvms.html) and [sandbox walkthrough](https://dev.to/sascha-ms/lambda-microvms-run-ai-code-safely-in-a-sandbox-3g8n) are feasibility leads. E2 must establish compatibility.
- [Ops Agent MCP guidance](https://docs.aws.amazon.com/devopsagent/latest/userguide/configuring-integrations-and-knowledge-connecting-mcp-servers.html) supersedes the inaccessible preview link for this review. [CloudWatch alarm events](https://docs.aws.amazon.com/AmazonCloudWatch/latest/monitoring/cloudwatch-and-eventbridge.html) support ALM-02. The [re:Invent roundup](https://ranthebuilder.cloud/blog/aws-re-invent-2026-top-announcements-and-takeaways/) provides background only.
- Defer [Project C2](https://www.aboutamazon.com/news/aws/aws-project-c2-finds-bugs-ai-models-miss) while access is selective. Exclude production-derived [Aurora branches](https://docs.aws.amazon.com/AmazonRDS/latest/AuroraUserGuide/aurora-branching.html) from synthetic replay regardless of preview status.
