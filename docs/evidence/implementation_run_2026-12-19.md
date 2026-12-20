# Implementation and verification record

**19 December 2026 • Sanitized evidence • Offline/local scope only**

## Scope completed

Preserved the existing offline console ([btm_tui.py](../../btm_tui.py), `console/`, [tests/test_console.py](../../tests/test_console.py), and [scripts/audit_docs.py](../../scripts/audit_docs.py)) intact and implemented the Bug Time Machine modular monorepo layout per [Document 06](../development/06.REPOSITORY_STRUCTURE.md), [ADR-043](../LIMITATIONS.md), and Docs 08–23:

- **Package and schemas**: [pyproject.toml](../../pyproject.toml) (`bug-time-machine`, `requires-python = ">=3.12,<3.13"`, exact Doc 23 markers), generated [uv.lock](../../uv.lock) (53 resolved packages), [.python-version](../../.python-version) (`3.12.3`), [.dockerignore](../../.dockerignore), [.env.example](../../.env.example), updated [.gitignore](../../.gitignore), [config/local.example.toml](../../config/local.example.toml), [config/toolchain.toml](../../config/toolchain.toml), [policies/demo-policy.json](../../policies/demo-policy.json), `schemas/*.json` (5 deterministically exported Draft 2020-12 schemas), and [.github/workflows/ci.yml](../../.github/workflows/ci.yml).
- **Layer 0 & 1 (`src/btm/`)**: `errors.py`, `strict_json.py`, `contracts/` (`limits.py`, `common.py`, `events.py`, `policy.py`, `incidents.py`, `builds.py`, `capsules.py`, `replay.py`), `parameter_dictionary.py`, `privacy.py`, `extraction.py`, `codec.py` (Event v1 ASCII JSON and Doc 09 §10 128-byte binary codec), `integrity.py`, `worker_protocol.py`.
- **Capture & Spool (`src/btm/`)**: `ipc.py` (Linux `AF_UNIX`/`SOCK_DGRAM`, `SO_PASSCRED`/`SCM_CREDENTIALS`, `SCM_RIGHTS` close+reject, `MSG_TRUNC`/`MSG_CTRUNC`), `sdk/client.py`, `sdk/fastapi.py` (pure ASGI zero-body-read middleware), `detection.py`, `recorder.py` (bounded overwrite ring, expiry, token bucket, exit drain), `evidence.py`, `supervisor.py`, `spool.py` (`0700`/`0600`, atomic no-overwrite publish, `100 MiB`/`512` files quota, recovery, full-jitter backoff).
- **Reconstruction, Replay & Export (`src/btm/`, `demo/`)**: `capsule.py`, `local_signing.py`, `build_registry.py`, `strategy_compiler.py` (B, Z, C), `reconstruction.py` (`BudgetLedger` + Hypothesis `database=None`), `minimization.py` (Strategy D), `verification.py` (9 outcomes, `PredicateRegistry`, 5/5 + fresh worker, Doc 19 §9.4 mapping), `replay.py` (exact Doc 15 §6.1 Docker args + fail-closed H3 preflight + NDJSON worker driver), `regression_export.py`, and original enrolled FastAPI app in `demo/` (`app.py`, `models.py`, `dependencies.py`, `fixtures.py`, `reset.py`, `worker.py`, `Dockerfile`).
- **Cloud Backend, SAM & CLI (`src/btm/cloud_backend/`, `cloud/`, `events/`)**: 5-route HTTP API v2 handlers (`cloud/ingest/app.py`, `cloud/query/app.py`), `ingest.py`, `query.py`, `reports.py`, `ports.py`, `composition.py`, `s3_store.py`, `dynamodb_store.py`, `kms_signer.py`, `aws_client.py`, `template.yaml`, `samconfig.toml`, `events/*.json`, `config.py`, `doctor.py`, and `cli.py`.
- **Governance scripts**: `scripts/export_schemas.py`, `scripts/check_imports.py`, `scripts/stage_artifacts.py`, `scripts/check_artifacts.py`, `scripts/check.sh`.

## Observed verification results

No AWS deployment, cloud credentials, or Docker container execution ran. All test fixtures and canaries are fictional.

| Check | Host | Result | Observed output |
| --- | --- | --- | --- |
| `python -m unittest discover -s tests -v` | Windows Python 3.14.0, Git 2.52.0 | PASS | 8/8 OK in 0.733s |
| `python scripts/audit_docs.py` | Windows Python 3.14.0 | PASS | 36 Markdown files, 139 local links, 70 JSON blocks, 63 Python blocks, 77 task rows, 0 findings |
| `uv lock --check` | WSL2 Ubuntu, Python 3.12.3, `uv` 0.13.7 | PASS | Resolved 53 packages in 14ms |
| `scripts/export_schemas.py --check` | WSL2 Python 3.12.3 | PASS | Schemas verified: 5 |
| `scripts/check_imports.py` | WSL2 Python 3.12.3 | PASS | Import boundaries OK (0 violations) |
| `scripts/stage_artifacts.py` + `scripts/check_artifacts.py` | WSL2 Python 3.12.3 | PASS | Staged artifact boundaries and isolated imports OK |
| `ruff check` (new/edited modules & tests) | WSL2 Python 3.12.3 | PASS | All checks passed! |
| `mypy src/btm cloud demo` (`strict = true`) | WSL2 Python 3.12.3 | PASS | Success: no issues found in 59 source files |
| `python -m pytest -v --ignore=tests/test_console.py` | WSL2 Python 3.12.3 | PASS (1 skipped) | 34 passed, 1 skipped (`tests/aws_live/test_live_aws_guard.py`) in 35.99s |
| `aws --version` / `sam --version` (`~/.local`, no `sudo`) | WSL2 Ubuntu x86_64 | PASS | `aws-cli/2.44.5` (zip SHA-256 `3a82acac...88aa5`), `SAM CLI, version 1.175.0` (zip SHA-256 `395d589b...13b819`) |
| `btm --format json doctor --scope all` | WSL2 Python 3.12.3 | BLOCKED (H6 only) | H0/H1/H2/H3/H4/H5 **PASS**; H6 **NOT_RUN** (requires explicit AWS authorization) |
| `scripts/stage_artifacts.py --with-requirements` + `check_artifacts.py` | WSL2 Python 3.12.3 | PASS | Hash-pinned requirements exported; isolated imports OK |
| `bash scripts/sam-local.sh validate` | WSL2 SAM 1.175.0 | PASS | `template.yaml is a valid SAM Template` |
| `bash scripts/sam-local.sh build` | WSL2 SAM 1.175.0 + Docker 29.1.3 | PASS | `Build Succeeded` (`IngestFunction`, `QueryFunction` under `.aws-sam/build/`) |
| `sam local invoke` (`IngestFunction` & `QueryFunction`, isolated fake creds) | WSL2 SAM 1.175.0 + Docker 29.1.3 | PASS | Both returned fail-closed HTTP `503` `storage_unavailable` Doc 19 JSON envelopes |
| `docker build --platform linux/amd64 -t btm-demo:e001-local .build/image-context` | WSL2 Docker 29.1.3 | PASS | `linux/amd64`, `user=10001:10001`, repo digest `btm-demo@sha256:f2acfaecd919681a3c91f539251b81b03b2c56a468adad7bc5598a33e7b49719`, child manifest `sha256:e2ed1659...fdf1ad28`, config `sha256:f8b83d5d...694800` |
| `pytest -v tests/replay/test_docker_h3_replay.py` | WSL2 Docker 29.1.3 + cgroup v2 | PASS | 1/1 passed in 13.76s: verified `uid=10001`, read-only rootfs, `--network none`, zero `AWS_*` env, no Docker socket, `NoNewPrivs=1`, E001 3/3 (5/5 incl. fresh container), and A→B→A reset |

## Gate status and known limitations

- **M0–M4 full program gates are NOT all marked PASS.** H0–H5, local SAM validate/build/invoke, and real Docker H3 restricted-container E001 3/3 are verified locally; live AWS deployment (M3/H6/G7), second physical host verification (G6), and paired performance benchmarks (M4/G8) remain open.
- **H3 Docker replay sandbox — PASS (local single host)**: Docker Engine 29.1.3 (`linux/amd64`, cgroup v2, seccomp builtin) passed `btm doctor --scope replay`, built `btm-demo:e001-local` with `--require-hashes`, and passed [test_docker_h3_replay.py](../../tests/replay/test_docker_h3_replay.py) with all enforced Doc 15 §6.1 controls and E001 3/3 (5/5 including fresh container).
- **H4/H5 AWS & SAM CLIs — PASS (WSL2 `~/.local`, no `sudo`)**; **H6 live AWS — NOT_RUN**: No AWS account, region, or deployment authorization was supplied. `tests/aws_live/test_live_aws_guard.py` is skipped by design. `sam local invoke` returned expected fail-closed 503 because cloud services are not wired to a live AWS stack.
- **WSL2/9p quirk noted**: Chaining `sam local invoke` (bind-mounting `/mnt/d/...`) directly before `pytest` in the same shell invalidated cwd (`FileNotFoundError` on `os.getcwd()`); running `pytest` in a fresh command succeeded cleanly.
- **Git baseline — OPEN**: This workspace has no `.git` checkout. In WSL2 Ubuntu (Git 2.43.0), `tests/test_console.py::ConsoleTests::test_git_comparison` exited 129 on `rev-parse --verify --end-of-options`, while passing on Windows (Git 2.52.0). Existing console files were kept unchanged.
- **Doc 13 / Doc 19 / Doc 09 vectors verified**: Exact Doc 09 JSON and 128-byte binary golden hex matched byte-for-byte; exact Doc 13 §8.5 1,480-byte golden matched `11641ff6afbb0863ef639c903e19b6ec25bbefd990897a8720f4959557a896a1`; exact boundary and +1 byte checks passed at `262,144`, `266,240`, and `256`-member cloud caps; all 12 fictional canary families × 8 encoding transforms were verified by the privacy scanner.
- **Performance (G8) — NOT_RUN**: No W1–W6 / B0–B7 paired benchmark run has been executed.

## Next implementable step

1. When ready for M3, confirm an authorized development AWS account, region, stack name, and cost envelope before any `sam deploy`, ECR push, or `tests/aws_live` run.
2. Qualify on a second compatible `linux/amd64` host (G6) and run the paired W1–W6 / B0–B7 benchmark suite (G8).
