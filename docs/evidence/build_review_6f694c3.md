# Build review of 6f694c3

**Decision — keep the build in controlled trials.** The initial checkout matched the report and was clean. The [push workflow](https://github.com/chauhanaman41/Bug-Time-Machine-repository/actions/runs/50580328233) failed at step 5. Results below include local changes and do not supersede the hosted result.

## Reproduction and changes

Ubuntu under WSL2, Python 3.12.3, Git 2.43.0, Docker 29.1.3, cached dependencies and local demo image. Run from the project root with the reviewed image already available. The benchmark uses the same environment as the script.

```bash
export UV_PROJECT_ENVIRONMENT="$HOME/.cache/btm-review-env"
export UV_OFFLINE=1
export BTM_DEMO_IMAGE_REF=btm-demo@sha256:f2acfaecd919681a3c91f539251b81b03b2c56a468adad7bc5598a33e7b49719
bash scripts/check.sh
python3 -m unittest discover -s tests -p test_console.py
"$UV_PROJECT_ENVIRONMENT/bin/python" benchmarks/http/bench_http.py
```

- Fixed eight Ruff findings in scripts/audit_docs.py and tests/test_console.py. In scripts/check.sh excluded the live AWS directory before pytest imports optional boto3. Live tests remain separate. Import boundaries, five schemas, lint, mypy on 60 files, 52 tests including Docker and the document audit passed. The separate eight console checks overlap with the 52.
- In src/btm/verification.py rejected reduced repeat counts and absent evidence levels. A late final reply can no longer promote a candidate. Added negative checks in tests/replay/test_e001_and_verification.py. This does not interrupt a stalled worker.
- In src/btm/recorder.py and src/btm/supervisor.py restricted uncorrelated supervisor exits to approved process resource and health records with zero operation and correlation. Added retained_span_ms to local health. In tests/integration/test_recorder_ipc_spool.py checked drain without request attribution and three arrival schedules. README and Document 24 point here.

## Volume and adaptation

Direct ingestion with simulated monotonic timestamps exercises capacity. It bypasses socket pressure, concurrency and real-time scheduling. The span measures the time between the oldest and newest buffered records. Gaps may exist.

| Records/s | Duration | Accepted | Retained | Capacity evictions | Span |
|---:|---:|---:|---:|---:|---:|
| 1 | 30 s | 30 | 30 | 0 | 29 s |
| 200 | 60 s | 12,000 | 12,000 | 0 | 59.995 s |
| 1,000 | 30 s | 30,000 | 16,384 | 13,616 | 16.383 s |

Three in-process, sequential quote pilots used 500 measured requests per arm. Each recorded arm accepted 1,050 events including warm-up. All met the pilot CPU, memory and event-loss checks. None met p95. Only the second met p99.

| Trial | Baseline p95 ms | Recorded p95 ms | p95 change | p99 change |
|---|---:|---:|---:|---:|
| 1 | 5.475 | 7.091 | +29.53% | +26.43% |
| 2 | 5.172 | 6.274 | +21.29% | −2.49% |
| 3 | 5.995 | 6.661 | +11.11% | +25.46% |

G8 remains open. Separate SDK, encoding and receiver costs with the [Document 22 workloads](../validation/22.PERFORMANCE_AND_COMPLEXITY.md) on dedicated hardware and an external load host. Include idle, sustained, burst, recovery, slow disk, lost network and multiple producers. Track attempted, received, suppressed, retained and complete incidents separately. The fixed ring, token bucket and spool constrain resource use. They do not automatically tune the deployment.

Before enabling adaptation, measure available cgroup memory, CPU quota, disk headroom, records per request and observed event rate. Choose a reviewed profile within existing ceilings. Shed optional telemetry first under sustained pressure, restore it only after stable recovery and surface missing required evidence as incomplete. Freeze policy, authorization and verification thresholds across transitions. Test that profiles cannot oscillate, silently omit required events or exceed the host budget. The current snapshot scan can fill its 1,024-record limit before reaching a late failure. Reserve trigger evidence and test a failure after a long correlated sequence.

## Accuracy and portability

The restricted demo replay passed three profiles. Five repeated matches check repeatability. The demo worker uses a fixture contract digest. Establish real registry-to-image identity independently before qualifying a release.

The [prior BugsInPy pilot](bugsinpy_pilot_2026-12-20.md) reports 8/8 for public schema and static hints, 7/8 for guided and minimized modes. Guided mode could not express the tqdm 9 overflow bucket. These selected cases used known failures. Neither detection recall nor false-positive rate can be inferred. Keep draft policies inactive. Reproduce the bucket failure and test a reviewed bounded strategy with clean and fixed controls.

Freeze unseen projects before tuning. Score actionable incident precision and recall against independently labeled failures and healthy traffic. Separately score correct replay, wrong-cause verification, abstentions, unsupported cases and regressions on fixed builds by adapter, bug family and volume. Report denominators and confidence intervals. Count missing events and failed enrollment in coverage. Require a held-out comparison to the schema baseline with equal budgets before recommending guided mode.

## Remaining release blockers

1. Wire [CLI](../../src/btm/cli.py) through a local fake transport first. Enrollment validates bindings without persisting an active deployment. Run returns unsupported. List, show, fetch, submit and real sync return fixed network errors. Replay returns an isolation or signature error without processing the supplied capsule. Verify a full CLI round trip and truthful failure codes. The TUI remains a draft builder.
2. Replace stale status claims only with test evidence. Rerun hosted CI after review. Qualify each real app with a reviewed policy, dictionary, reset contract, pinned image and independent oracle. Current coverage centers on Python, FastAPI and Linux amd64. Race conditions, hardware faults and missing state remain unsupported without specific evidence.
3. Obtain the [second-host record](g6_host2_ec2_2026-12-20.md), confirm EC2 and temporary access cleanup, verify retention and cost observations, and complete independent privacy review and G8. No live AWS calls, resource changes or second-host tests were made in this review. No milestone was promoted.
