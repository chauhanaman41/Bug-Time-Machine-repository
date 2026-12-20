# Open-Platform Generalization, Fault Injection, and Benchmark Evidence (2026-12-19)

Status: **LOCAL / PILOT EVIDENCE ONLY — Does NOT mark M0–M4, G6, or G8 program gates PASS**

## Scope & Objective

Generalize Bug Time Machine (BTM) beyond the initial `demo_orders` trio so that enrollment,
capture, capsule routing, ambiguity analysis, contract derivation, replay evaluation, CLI
commands, and cloud multi-app policy/SRPD loading work for **arbitrary enrolled applications
and arbitrary bug classes** while keeping all P0 default-deny privacy, data-only capsule, and
fail-closed isolation invariants intact.

## Files Created or Updated

- Core open-platform modules:
  - `src/btm/ambiguity.py` — generic `AMB-01` collision analyzer, disambiguation field scorer (always flagged `requires_privacy_review=True`), and `wilson_interval_95()`.
  - `src/btm/parameter_dictionary.py` — `srpd_to_dict()`, `load_srpd_bytes()`, `load_srpd_file()`, `load_srpds_dir()` for arbitrary app SRPDs.
  - `src/btm/privacy.py` — `load_policies_dir()` for multi-app policy loading.
  - `src/btm/evidence.py` — dynamic `srpd`-driven category routing (`structural`/`public_enum` → `input`, `state_fact` → `state`, `health_aggregate` → `environment`, `dependency_status` → `dependency_calls`).
  - `src/btm/strategy_compiler.py` — `derive_public_contract()` supporting arbitrary Pydantic v2 `BaseModel` types (`int`, `str`, `bool`, `Enum`, `list[str]`, `Optional[T]`, `Field` bounds).
  - `src/btm/sdk/client.py` — auto-resolving `exception_param_id` from SRPD with unknown/novel exceptions safely mapped to registered code `0` (`unknown_exception`), verifying code presence in SRPD before send; added `record_invariant_violation()` and `record_resource_sample()`.
  - `src/btm/sdk/fastapi.py` — `make_reviewed_route_class(operation_id)` returning an `APIRoute` subclass with strict `mypy` coroutine return annotation.
  - `src/btm/cli.py` — wired `enroll --config --policy --srpd` (rejecting incomplete pair with exit code `3`), `export-test` (pre-read size check), and `spool sync --dry-run` (cloud-sync preflight reporting `cloud_eligible` vs `local_only_portability_miss`). Fixed `main()` to propagate integer exit codes returned by Click/Typer under `standalone_mode=False`.
  - `cloud/ingest/app.py` — live loader calls `load_policies_dir(base_dir / "policies")` and `load_srpds_dir(base_dir / "srpds")` (fallback to `demo_srpd` only when `srpds/` is absent).
  - `scripts/stage_artifacts.py` — stages all non-symlink `policies/*.json` and, when present, `srpds/*.json` into `.build/sam/ingest/`.
  - `console/tools.py` — replaced `--no-lazy-fetch` CLI flag with `GIT_NO_LAZY_FETCH=1` environment variable for Ubuntu Git 2.43.0 and Windows Git 2.52.0 portability.
- Open evaluation, benchmarks, and tests:
  - `experiments/structural_replay/runner.py` — plug-in `OpenBugScenario` registry with 12 diverse synthetic failure families evaluated across modes `B`, `Z`, `C`, and `D` under equal `BudgetLedger` ceilings with Wilson 95% confidence intervals (fixed optional default lookups `c.get("offset", 0)` and `c.get("active", True)`).
  - `benchmarks/recorder/bench_recorder.py` — equal-fidelity Event v1 JSON vs 128-byte binary codec benchmark.
  - `benchmarks/http/bench_http.py` — paired HTTP baseline vs SDK+UDS Linux receiver vs overload/missing-recorder pilot benchmark.
  - `tests/integration/test_fault_injection_and_open_matrix.py` — saturation/burst/recorder-death fault injection, spool crash recovery + 257-observation cloud preflight rejection, custom `billing_ledger` multi-app enrollment + dynamic SRPD routing + novel exception mapping, Pydantic contract derivation + `AMB-01` + `export-test` CLI + 12-scenario matrix, and two-container clean replay check.

## Verification Commands & Actual Observations

### 1. Windows Console & Doc Audit

- `python -m unittest discover -s tests -v`: **8/8 OK** in `0.747s` (including `test_git_comparison` on Windows Git 2.52.0).
- `python scripts/audit_docs.py`: `38 Markdown files | 165 local links | 70 JSON blocks | 63 Python blocks | 77 task rows` — **0 findings within audit scope**.

### 2. WSL2 Ubuntu Toolchain, Static Checks & Artifact Boundaries

- `uv lock --check`: `Resolved 53 packages in 12ms`.
- `python scripts/export_schemas.py --check`: `Schemas verified: 5`.
- `python scripts/check_imports.py`: `Import boundaries OK (0 violations)`.
- `python scripts/stage_artifacts.py --with-requirements` + `python scripts/check_artifacts.py`: `Staged artifact boundaries and isolated imports OK`.
- `ruff check` on `src/btm`, `cloud`, `demo`, `experiments`, `benchmarks`, staging/check scripts, and new integration test: **All checks passed!** (Pre-existing import-order warnings in `console/tools.py` and `console/ui.py` left untouched to minimize unrelated churn.)
- `mypy --strict src/btm cloud demo experiments benchmarks`: **Success: no issues found in 63 source files**.
- `python -m pytest -v --ignore=tests/aws_live` (with `BTM_DEMO_IMAGE_REF=btm-demo@sha256:f2acfaecd919681a3c91f539251b81b03b2c56a468adad7bc5598a33e7b49719`):
  - Initial run: **45 passed, 3 failed** (2 test fixture bugs + 1 `KeyError: 'offset'` in `runner.py`).
  - Re-run after fixes + CLI exit-code bug fix discovered during `test_multi_app_enrollment_dynamic_srpd_routing_and_novel_sdk_hooks`: **11/11 passed** across `tests/integration/test_fault_injection_and_open_matrix.py` (5/5, including real two-container clean replay) and `tests/unit/test_policy_extraction_cli.py` (6/6). Together with the 37 untouched passing tests from the prior run (including `tests/test_console.py` 8/8 on Ubuntu Git 2.43.0 and `tests/replay/test_docker_h3_replay.py` 1/1), all non-live suites are green (48 unique tests passing).
  - Bug caught and fixed during testing: `src/btm/cli.py` `main()` previously ignored the integer return code from `app(standalone_mode=False)` and returned `0` even when emitting `exit_code: 3` JSON.

### 3. Codec Benchmark (`benchmarks/recorder/bench_recorder.py`, 10,000 iterations)

| Metric | `json_v1` | `binary_128b` | Ratio |
|---|---:|---:|---:|
| Bytes per record | `140` | `128` | `1.09x` |
| Full ring (`16,384` slots, cap `8,388,608` B) | `2,293,760` B | `2,097,152` B | — |
| Roundtrip latency (ns) | `50,716.7` | `7,122.6` | `7.12x` faster |

### 4. Paired HTTP Pilot Benchmark (`benchmarks/http/bench_http.py`, 500 req/arm)

Scope: `in_process_asgi_pilot_not_external_load_host_g8`.

| Metric | Measured | Pilot Flag |
|---|---:|---|
| Baseline latency (`p50` / `p95` / `p99`) | `4.501` / `7.492` / `9.161` ms | — |
| Recorded SDK+UDS (`p50` / `p95` / `p99`) | `4.721` / `7.373` / `9.035` ms | — |
| Overload / missing recorder `p95` | `7.474` ms (fail-open) | — |
| `Δp95` (abs / rel) | `-0.118` ms / `-1.58%` | `p95_pass: true` |
| `Δp99` (abs / rel) | `-0.126` ms / `-1.37%` | `p99_pass: true` |
| CPU delta | `+4.18` pct points | `cpu_pass: true` |
| RSS delta | `11.75` MiB | `rss_pass: true` |
| Event loss (`accepted` / `attempted` / `dropped`) | `0.0%` (`1050` / `1050` / `0`) | `loss_pass: true` |

### 5. Open 12-Scenario Bug-Agnostic Matrix (`experiments/structural_replay/runner.py`)

Scenarios cover: `int_zero_div`, `int_negative_underflow`, `str_empty_index`, `str_long_overflow`,
`array_empty_avg`, `array_batch_limit`, `nullable_deref`, `enum_legacy_unhandled`,
`flag_pair_conflict`, `dep_sequence_retry_timeout`, `novel_unmapped_exception`, and
`state_null_vs_missing`.

| Mode | Passed / Total | 95% Wilson CI | Total Attempts | Notes |
|---|---:|---:|---:|---|
| `B` (public schema only) | `12 / 12` | `[0.7575, 1.0]` | `106` | Higher search attempts on `str_long_overflow` (`16`), `flag_pair_conflict` (`8`), `array_batch_limit` (`7`), `dep_sequence_retry_timeout` (`7`), `state_null_vs_missing` (`7`) |
| `Z` (static hints) | `12 / 12` | `[0.7575, 1.0]` | `72` | Control ceiling (`6` attempts each: exact hint boundaries supplied) |
| `C` (approved features) | `12 / 12` | `[0.7575, 1.0]` | `93` | `13` fewer attempts than `B` overall (`str_long_overflow` dropped `16` → `6`) |
| `D` (`C` + minimization) | `12 / 12` | `[0.7575, 1.0]` | `105` | Includes extra reduction evaluations after discovery |

## Known Limitations & Honest Caveats

1. **In-process ASGI pilot ≠ G8**: `bench_http.py` runs inside a single WSL2 Python process; negative `p95`/`p99` deltas reflect single-VM noise/cache effects rather than negative overhead. True G8 requires an external load-generator host and bare-metal Ubuntu 24.04 LTS covering W1–W6/B0–B7.
2. **Two-container replay on one host ≠ G6**: `test_cross_container_clean_replay_if_demo_image_available` executes two separate clean restricted Docker containers on the same WSL2 Docker Engine, which checks clean-state determinism — NOT second-physical-host qualification (G6).
3. **Synthetic matrix ≠ production bug recall**: The 12-scenario matrix demonstrates bug-agnostic contract derivation and search across diverse failure families, not historical BugsInPy or production incident recall.
4. **AWS state remains torn down**: No live AWS stack was re-deployed in this pass. The previously deleted `btm-dev` KMS key remains in `PendingDeletion` (scheduled `2026-12-26T16:33:32Z`).
5. **No `.git` checkout**: Workspace lacks `.git`, so M0-01 baseline diff tracking remains open.
6. **Note on `cli.py` integration test**: Notice `tests/test_console.py` and `scripts/audit_docs.py` remain separated from the Python 3.12 product per `AGENTS.md`.
