# Final results for the new evaluation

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

[Paired results](docs/evidence/accuracy/unseen.json) · [95-input scan](docs/evidence/accuracy/scan-95-guided.json) · [267-input scan](docs/evidence/accuracy/scan-267-guided.json)

## Delivery

All 73 local tests passed with `bash scripts/check.sh`. The standalone capped runs agreed with the paired report for every target. The first large wheel exceeded the worker's temporary storage. Increasing the bounded temporary mount from 16 to 48 MiB allowed the same pinned wheel to run. No AWS resources were needed for this local evaluation. The hosted dashboard still describes the earlier four packages.

The changes are in `src/btm/corpus.py`, `experiments/conformance.py`, `experiments/unseen.py`, `experiments/unseen-lock.json`, `scripts/demo.sh` and `tests/unit/test_corpus.py`. The source archive includes the new evidence. The next qualification step is a prospective evaluation on independent services and new public cases. The results below predate this run.

---

# Bug Time Machine | Final accuracy report

**General unknown-bug accuracy is unmeasured. The 90% goal has not been established.** The last comparable guided replay result remains **57.2% (206/360)** on the historical synthetic benchmark. The latest evaluation used real released libraries and public conformance tests. No new defects were injected or fabricated.

[Live documentation and interactive comparison](https://d3n673y9kv3upz.cloudfront.net/) · [Full method](docs/evidence/accuracy-review.md) · [Run evidence](docs/evidence/accuracy/conformance.json)

## What the real project runs found

| Package | Deviations reached by random 95 | Deviations on all 281 | Full-run alerts | No decision |
|---|---:|---:|---:|---:|
| orjson 3.13.0 | 0 | 0 | 0 | 16 |
| ujson 6.1.0 | 7 | 16 | 16 | 0 |
| simplejson 4.3.0 | 0 | 0 | 0 | 16 |
| python-rapidjson 1.26, held out | 1 | 5 | 5 | 0 |

**Random input coverage was 8/21 (38.1%).** A byte-diversity experiment reached only 6/21, so it stays experimental. Running every eligible input and comparing each response with a strict majority of independent peers flagged **21/21 observed deviations**, including 5/5 on the held-out project. There were zero false alerts and 32 abstentions in 1,124 comparisons. The smaller random sample reached only 1/5 deviations on the held-out library. Full coverage required about three times the inputs per library and available peer implementations. This is an offline test mode. It does not change the incident replay budget.

The projects were selected randomly from four compatible libraries, with the remaining project reserved for evaluation. The first three results were already known when the peer method was added. The public cases were authored by others, shuffled and sampled without replacement. They were not randomly discovered production incidents. The comparison uses only acceptance decisions. Public expected labels score the output. All four results were stable in fresh containers in reverse order. Some parsers deliberately tolerate extensions. The five held-out deviations all involve nonfinite numbers. These 21 examples cannot be counted as 21 independent software bugs.

## Why the earlier 154 cases were missed

- **88 exact triggers** required a particular integer. With a single 900-value bucket and no other signal, even 95 distinct guesses cover at most 10.6% of uniformly random singletons in that bucket.
- **66 periodic triggers** required a multiple. For periods above 500 in a domain ending at 1,000 only one positive multiple exists. The stored results establish the family totals, not the precise execution history of each miss.
- All 120 threshold cases were found. All 154 misses were in the large bucket since smaller buckets fit within 95 probes. Even perfect threshold and periodic search would require 84 of 120 exact cases for 90% overall. Merely rearranging guesses cannot reliably achieve that. A reviewed public constraint or independent invariant would need to narrow the domain without exposing private values.

## Delivery and status

- Added peer comparison and experimental sampling in `src/btm/corpus.py`, the isolated runner in `experiments/conformance.py`, and reproducible versions and random seeds in `experiments/random-draw.json`. Run `python -m experiments.conformance --fetch` then `python -m experiments.conformance` in the configured Linux product environment. See the image prerequisite below.
- Updated `src/btm/reconstruction.py` and `src/btm/verification.py` to reject late responses and prevent stale failures from counting as different causes. These checks reject late results after return. They do not terminate hung callbacks. Tests are in `tests/unit/test_corpus.py` and `tests/replay/test_search_coverage.py`.
- `bash scripts/check.sh` passed **71 tests**, import checks, five schemas, lint, typing and the document audit. Prior test counts below are historical.
- Updated the home page, CSS, documentation generator and accuracy review. `npm.cmd --prefix web run build` passed with a bundle-size warning. The public conversation route now serves only a results link. The previously deployed site included the conversation file. The new build excludes its contents. No prior S3 object versions were deleted.
- Verified the AWS stack and origin, updated only the documentation assets, HTML and two JSON files, and refreshed CloudFront. I corrected the tablet navigation overflow and verified the published dashboard at 1024 pixels in Chrome. Six HTTPS checks returned 200 with bytes matching the build. No IAM changes or backend deployments were made.
- **Release decision** — suitable for a local demo and offline comparisons. Production use, ChatGPT server integration, live AWS backend acceptance and sustained-load reliability are unverified. No additional AWS resources are needed for the docs site. Backend qualification needs a dedicated test stack, approved roles and registered image as listed below. The next evaluation should use independently selected real incidents from multiple services with independent cause checks and capture losses counted.

## Earlier local build notes

**Live AWS backend testing is pending.** The AWS checklist is at the end of this file. The local submission archive is `dist/Bug-Time-Machine.zip` with a separate SHA-256 checksum. It contains source and evidence. Docker images, dependencies and cached wheels stay outside the archive.

## Final checks

- `bash scripts/check.sh` passed 67 tests, including the connected CLI and terminal, Docker replay, privacy and staging. Import checks, five schemas, lint, type checking and the document audit passed. I then added and separately passed one [unknown exception test](tests/integration/test_unmapped_capture.py) with `python -m pytest tests/integration/test_unmapped_capture.py -q`. That makes 68 distinct local tests passed.
- All 32 generated exception classes reached the ring through tagged ASGI requests and the Unix socket. Each exception propagated unchanged. The ring contained one generic code and omitted the fictional message and class names. This was a sequential test with the queue drained after every request. It does not measure burst capacity or distinguish 32 causes.
- The capture check produced three complete demo capsules and zero alerts across six healthy or corrected controls. A second ten-seed run reproduced the saved counts exactly. All three AWS tests skipped with their opt-in flags unset.
- During the first run the existing staging script removed the whole ignored .build folder, including transient logs and cached downloads. I restored the six verified wheels and available benchmark receipts. I cannot verify recovery of every earlier temporary file. I changed [staging](scripts/stage_artifacts.py) to refresh only its three output directories and [tested preservation of neighboring files](tests/unit/test_staging_scope.py).

Open this file in Notepad or VS Code. You do not need Daybreak or a USB key to read it, run the console or use the local build. I left Daybreak out of the workflow. I cannot change the chat display or recover a hidden response. This file records the work I can verify directly.

## What works

From the project folder in PowerShell, run `python btm_tui.py` for the offline console. For the Linux product CLI, Docker replay and test requirements, follow [the submission guide](SUBMISSION.md).

Three projects outside the earlier pilot passed in both schema-only and guided modes on compiler 1.1. Each selected input failed on the older release and passed on the newer release. Healthy controls passed on both. Each discovered failure repeated five times in separate network-disabled Docker containers, then cleared on the fixed release.

| Project | Older → fixed | Regression |
|---|---|---|
| more-itertools | 11.1.0 → 11.2.0 | Negative slice size |
| boltons | 25.0.0 → 26.0.0 | Zero split limit on a tuple |
| num2words | 0.5.10 → 0.5.11 | Italian spelling of 21 |

I selected these from known fixes and supplied a correctness check for each. They test real library behavior with small input ranges. They do not establish automatic bug discovery across arbitrary projects.

## Is it complete?

The local accuracy work is complete. **Guided discovery improved from 52.8% to 57.2% on the original benchmark.** The same new score appeared on five more seeds drawn before changing the search. I would submit this as a local prototype. Universal capture and production readiness remain unproven. I did not access an AWS account or deploy resources.

## What changed and what still fails

| 180 synthetic incidents per set | Old guided | New guided | Old schema only | New schema only |
|---|---:|---:|---:|---:|
| Published seeds | 95 | 103 | 83 | 93 |
| Fresh seeds | 97 | 103 | 96 | 94 |

Guided search gained 13 and lost 5 published cases. It gained 11 and lost 5 fresh cases. Across both sets it found 120/120 thresholds, 54/120 periodic triggers and 32/120 exact values. It missed 154 of 360 incidents. Zero of 360 negative controls matched the target. Guided attempts fell from 9,349 to 9,253 on the first set and rose from 9,052 to 9,244 on the second. Schema-only search regressed on the fresh set. The new samples share rule families with the original and can repeat values. This does not establish a general improvement across applications.

Compiler 1.2 in `src/btm/strategy_compiler.py` enumerates small required integer domains, scores more possible periods when choosing larger integer probes and tries two-field combinations within a bounded budget. The single-integer scores cannot measure the effect of that last change. [NIST Practical Combinatorial Testing](https://nvlpubs.nist.gov/nistpubs/Legacy/SP/nistspecialpublication800-142.pdf) motivated the interaction checks. We sample selected corners without guaranteeing complete pair coverage. The verifier in `src/btm/verification.py` now rejects stale exceptions from successful calls, unavailable workers and dirty resets. [Regression tests](tests/replay/test_search_coverage.py) cover these cases.

**Capture and discovery are separate.** The SDK can report an unfamiliar exception as code zero when the enrolled dictionary permits it. The integration test checks that the exception message stays out of the capsule. A policy can still reject the evidence. Silent wrong answers need an invariant or independent check. Uninstrumented paths, abrupt termination, dropped telemetry, snapshot rate limits, expired history and scheduling races can all leave gaps. Unknown exceptions can share a signature. A match alone cannot prove the same cause. With 95 probes and a 900-value bucket an isolated exact trigger can remain invisible. I kept the five final verification slots and the privacy policy intact.

Both compilers passed all three library cases above in both modes. The checks use the actual libraries with manually defined expected behavior. There were only three distinct bugs. See [before](docs/evidence/accuracy/releases-1.1.json), [after](docs/evidence/accuracy/releases-1.2.json) and [all seed counts](docs/evidence/accuracy/paired12.json). Next, qualify a separate application's recorder under sustained load with independent failure counts and a held-out set of silent wrong answers.

## Repeat locally

Use Ubuntu or WSL2 from the project directory with Python 3.12, uv and Docker. Follow [the reviewer guide](SUBMISSION.md) for the demo image. The release experiment needs the precise cached image in `experiments/release_pairs.py`. Its six wheel hashes are in [the release lock](experiments/external-lock.json). The fetch step needs internet access. The library runs have networking disabled.

```bash
export PYTHONPATH="$PWD/src:$PWD"
bash scripts/check.sh
bash scripts/demo.sh capture-check
for seed in 1377918365 941257 812392 681121 1049301 41830401 2218333977 921537464 1610836898 1081515630; do
  bash scripts/demo.sh accuracy --previous --seed "$seed"
done
uv run --locked --extra reconstruction python -m experiments.release_pairs --fetch
uv run --locked --extra reconstruction python -m experiments.release_pairs
```

## How to run live AWS tests

**Use a dedicated authorized test account.** These tests write incidents and reports, read signed evidence and pull an image. AWS charges and retained data are possible. Keep credentials, SSO codes, secrets and raw test output out of chat and Git. These commands assume Bash in Ubuntu, AWS CLI v2, Docker, uv and a configured test role. Daybreak is unrelated. Follow your organization's AWS authentication requirements.

1. Configure an [IAM Identity Center profile](https://docs.aws.amazon.com/cli/latest/userguide/cli-configure-sso.html) in the same Ubuntu environment. Replace the example region with the approved region. Check [the caller account and role](https://docs.aws.amazon.com/cli/latest/reference/sts/get-caller-identity.html) privately before proceeding.

```bash
aws configure sso --profile btm-test
aws sso login --profile btm-test
export AWS_PROFILE=btm-test AWS_REGION=ap-south-1
export BTM_LIVE_PROFILE="$AWS_PROFILE" BTM_LIVE_REGION="$AWS_REGION"
aws sts get-caller-identity
```

2. Use an approved deployed stack. If none exists, follow the [SAM guide](docs/backend/18.AWS_SAM_IMPLEMENTATION_GUIDE.md) and [template](template.yaml). In a fresh disposable checkout with no existing .build data, stage with `python scripts/stage_artifacts.py --with-requirements` (it refreshes the staged SAM functions and image context), then run `bash scripts/sam-local.sh validate` and `bash scripts/sam-local.sh build`. Supply KeyAdminArn and a protected CursorSecretB64 via the approved deployment process. Review the change set, IAM permissions, region and costs before deployment. Local validation alone creates no AWS resources.

3. Read the stack's Outputs in CloudFormation. Export the following values in the same shell, replacing every placeholder. Publish the reviewed Linux amd64 demo worker to AppImageRepositoryUri and use its ECR manifest digest. The image must be the one registered for demo_orders.

```bash
export BTM_LIVE_API_ENDPOINT='<ApiEndpoint>'
export BTM_LIVE_TABLE='<IncidentTableName>'
export BTM_LIVE_BUCKET='<EvidenceBucketName>'
export BTM_LIVE_KMS_ARN='<SigningKeyArn>'
export REPO='<AppImageRepositoryUri>'
export BTM_LIVE_IMAGE_DIGEST='sha256:<64 hex characters>'
export BTM_LIVE_IMAGE_REF="$REPO@$BTM_LIVE_IMAGE_DIGEST"
export PYTHONPATH="$PWD/src:$PWD"
aws ecr get-login-password --region "$AWS_REGION" | docker login --username AWS --password-stdin "${REPO%%/*}"
```

4. The operator needs the appropriate API permissions, KMS public-key access, S3 and DynamoDB reads and ECR pull access. Have the stack administrator register the approved test principal, policy, app and build using [admin_register_build.py](scripts/admin_register_build.py). Review its writes first. It replaces matching table records. Use the principal identity expected by the backend. The script grants all three demo roles and is unsuitable for creating the five restricted test identities.

5. Run the configuration guard first. Only proceed if it passes and the resources belong to the approved account. The guard checks configuration shape only. The second test exercises the deployed stack and Docker replay.

```bash
live_test() {
  uv run --locked --extra aws --extra integrity --extra target --extra reconstruction --extra cli --group dev python -m pytest -q -rs -x "$@"
}
BTM_RUN_AWS_LIVE=1 live_test tests/aws_live/test_live_aws_guard.py &&
  BTM_RUN_AWS_LIVE=1 live_test tests/aws_live/test_live_aws_stack.py
```

6. For the separate authorization test, provision five assumable roles and matching DynamoDB principal records exactly as specified in [the matrix](tests/aws_live/test_live_multirole_authz.py). Export BTM_ROLE_UPLOADER_ARN, BTM_ROLE_READER_ARN, BTM_ROLE_REPORTER_ARN, BTM_ROLE_ADMIN_ARN and BTM_ROLE_OTHER_APP_ARN. I updated this test to use BTM_LIVE_IMAGE_DIGEST for submissions and reports. Then run `BTM_RUN_AWS_LIVE_MULTIROLE=1 live_test tests/aws_live/test_live_multirole_authz.py`.

7. Expect three passes across those invocations. A skip is pending. Record only sanitized counts and failures. Review test data retention, bucket versions, ECR images, logs, keys and stack cleanup with the account owner. Sign out of the test session when done.
