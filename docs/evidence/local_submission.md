# Local submission evidence

The submission targets a Linux development demonstration. It extends the [original build review](build_review_6f694c3.md). Use the [reviewer guide](../../SUBMISSION.md) for commands. No live AWS or independent second host was used in this review.

## Demonstration

The CLI and interactive operator call the same local service. Tests exercise three real FastAPI failures, credential-checked Unix datagrams, policy filtering, a private SQLite queue, local P-256 signatures, verification before retrieval, restricted Docker search, five symptom checks including a fresh container, report submission and fixture export. The terminal walkthrough uses line mode and a temporary user directory. It exercises actions 1 through 8, including report and export. A modified report must fail verification.

The host invokes a local FastAPI fixture. The Docker worker uses a pinned image and a fixture protocol identifier. There is no independent proof of equivalence between the host source and that image. A symptom match never certifies a fix. A user flag no longer promotes an imported result to an independent oracle. The exported loader needs a target harness to execute a regression.

## Blind search experiment

The [holdout runner](../../experiments/holdout.py) generated 12 hidden integer trigger values for each of three rules after the search implementation was chosen. Each value is sampled without replacement within its family. Seed 1377918365 reproduces this sample. The evaluator supplies the public range 1–1000 and the failure signature. Guided search also receives a coarse bucket. Each arm gets the same execution ceiling and reserves five calls for verification. A hit measures candidate discovery only.

| Search | Threshold | Exact value | Multiple | Total | False matches on controls | Attempts on faulty cases |
|---|---:|---:|---:|---:|---:|---:|
| Public schema | 12/12 | 3/12 | 2/12 | 17/36 | 0/36 | 2,100 |
| Guided | 12/12 | 2/12 | 3/12 | 17/36 | 0/36 | 2,000 |

Both found 47.2% of the synthetic failures. The controls remove the target failure and retain another exception with a different frame. Zero false matches here does not estimate production precision. The same three rules generate correlated cases. Neither a held-out real project nor an independent discovery study is represented. Narrow exact triggers often remain indistinguishable inside a broad bucket. A release needs unseen applications with independent labels, including false positives and missed events.

## Known defect follow-up

The original [BugsInPy pilot](bugsinpy_pilot_2026-12-20.md) remains the historical eight-case result. The compiler now accepts an explicit bounded integer extension within −10,000 to 10,000. Only the pilot's num_int field opts in for tqdm 9. No new fact is captured. Draft policies stay inactive. The cached follow-up used `python experiments/bugsinpy_pilot/run_pilot.py --cached-tqdm9` with existing local images. B, Z, C and D passed in 9, 6, 9 and 12 attempts respectively, including clearing the failure on the fixed version. The images and third-party source trees are excluded from the submission.

## Capacity, latency and limits

The demo chooses ring capacity at startup using visible cgroup memory headroom, estimating 4 KiB per slot with a one-eighth allowance. The ceiling is 16,384 slots and 8 MiB serialized content. An unlimited cgroup uses the ceiling and missing memory information uses 4,096 slots. The memory estimate is not an RSS guarantee. A 48 MiB headroom test selected 1,536 slots. Raw buffers grow on use and clear on eviction. Automatic receive batches grow from 16 to 128 on full polls and halve after four quiet polls. An explicit caller limit overrides adaptation up to 128. A 1,400-event burst test retained the newest correlated record within a truncated 1,024-record snapshot and restored chronological order. Uncorrelated exit capture retains only approved process health and resource observations.

At simulated rates of 1, 200 and 1,000 events/s the standard ring retained 30/30, 12,000/12,000 and 16,384/30,000 records. The last case spans 16.383 seconds. Simulated arrival tests measure capacity, not sustained throughput. The local demo creates a recorder per request. Persistent services must keep one instance across polls for feedback to take effect.

After removing redundant event sorting and JSON allocation, a 500-request per arm in-process HTTP pilot accepted 1,050/1,050 units including warm-up. Baseline and recorded p95 were 9.932 and 7.332 ms, p99 were 18.691 and 9.691 ms. Noise and concurrent activity preclude a speedup claim. Earlier trials missed latency targets. G8 still needs separate load generation, sustained traffic and tail measurements. Dynamic CPU and disk tuning and multi-host scaling remain open.

## Changed components and next qualification

The entry points are [demo launcher](../../scripts/demo.sh), [terminal](../../btm_tui.py), [operator](../../console/operator_ui.py) and [CLI](../../src/btm/cli.py). The [local service](../../src/btm/local_service.py) and [adapter](../../src/btm/demo_pipeline.py) coordinate the existing SDK, recorder, supervisor, codecs, strategy compiler, search and verifier. Regression checks cover local acceptance, integration, console and verification. The validation script excludes live AWS modules during collection. Next qualify a second independently enrolled application and host, run the external load matrix, verify AWS account cleanup and rerun hosted CI after publication. No milestone is closed solely by this demonstration.
