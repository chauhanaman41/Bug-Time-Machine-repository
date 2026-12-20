# BugsInPy 8-Case, 5-Project Pilot Evidence (2026-12-20)

Status: **PILOT EVIDENCE ONLY — Does NOT mark M4 / E002–E005 passed; all 8 policy/SRPD pairs remain `activation: "draft"` pending privacy/legal owner sign-off**

## Review Blockers Confirmed & Resolved

1. **Pending drafts could be treated as approved** — *Confirmed & Fixed*:
   - `src/btm/privacy.py` now fails closed in `compile_policy()` when any `approval_ticket` is blank/whitespace or contains `PENDING`, `DRAFT`, `TODO`, or `TBD`.
   - All draft policies and SRPDs were moved **out** of active `policies/` and `srpds/` into `experiments/bugsinpy_pilot/drafts/{policies,srpds}/` with `"activation": "draft"`. Structural checking uses `validate_policy_draft_file()` (never returns an active `PrivacyPolicy`). Active `policies/` contains only `demo-policy.json`.
2. **`public_enum_v1` missing from runtime extractor** — *Confirmed & Fixed*:
   - Implemented `public_enum_v1` in `src/btm/extraction.py` using exact `str` or `enum.Enum` `.value` (`str` only) backed by the SRPD parameter's `{label: code}` map. Hostile objects are dropped safely without invoking `__str__` or `__repr__`. Verified in `tests/privacy/test_privacy_gates.py` and end-to-end on `PySnooper#3`.
3. **Policy `schema_path` mismatch vs harness** — *Confirmed & Fixed*:
   - Added real Pydantic v2 request models in `experiments/bugsinpy_pilot/models.py` matching every draft policy's `schema_path` 1-to-1 (`items`, `start`, `has_iterable`, `total_present`, `total`, `unit_scale`, `num_int`, `output_kind`, `has_non_ascii`, `header_value_present`, `has_previous_line`) plus seeded canary strings in forbidden fields.
4. **`tqdm#9` hardcoded bucket mismatch** — *Confirmed & Fixed*:
   - Removed all hardcoded `approved_features`. Witness models are projected directly through `compile_operation_plan()` → `project_model()`. `Tqdm9Request(num_int=9999)` projects to `[[51, 0, 8]]` (`int_pos_overflow`), which `strategy_compiler` v1 honestly rejects with `UNSUPPORTED_FEATURE_TYPE` (`0` attempts) rather than pretending the policy only discloses bucket `7`.
   - Float-domain `AMB-01` analysis is separated explicitly from the integer policy contract; `near_decimal_threshold_unapproved` remains unapproved pending independent joint-disclosure review.
5. **`.Id` vs `linux/amd64` OCI image manifest digests** — *Confirmed & Fixed*:
   - `_extract_oci_digests()` parses `docker save` OCI archives (`index.json` → child manifest where `platform.os == "linux" && platform.architecture == "amd64"`), verifying blob SHA-256 and recording `index_or_top_digest`, `linux_amd64_manifest_digest`, and `config_digest` separately. For reference, `btm-demo:e001-local` has:
     - `index_or_top_digest`: `sha256:f2acfaecd919681a3c91f539251b81b03b2c56a468adad7bc5598a33e7b49719`
     - `linux_amd64_manifest_digest`: `sha256:e2ed165969cd7eea3af1907175bd93b41b990f6b20ab1ff5b75f9cc2fdf1ad28`
     - `config_digest`: `sha256:f8b83d5dc55d71d45779eea6bb63bd44317f0d17af91d7e80211b10c69694800`
   - Each SRPD binds strictly to the **enrolled buggy build** (placeholder `build_digest` retained until human sign-off); the fixed image is a separate verification control.

## Expanded 8-Case, 5-Project Corpus (All Isolated Offline `linux/amd64`)

Every container verified `uid=10001`, `ro_blocked=true`, `docker_sock=false`, `aws_env=[]`,
`no_new_privs=true`, `--network none`, `--read-only`, `--cap-drop ALL`. Every witness model
passed `scan_for_canaries` with **0 hits**.

| Pilot App ID | Upstream | Base | Buggy Commit | Fixed Commit | Buggy `linux/amd64` Manifest Digest | Fixed `linux/amd64` Manifest Digest | Projected Witness Tuples | Observed Buggy Failure |
|---|---|---|---|---|---|---|---|---|
| `bugsinpy_tqdm_1` | `tqdm#1` | `py3.12-slim` | `8cc777fe` | `c0dcf39b` | `sha256:227fabca4f12ac8173734fade3c86643cc76deb796305cbcdbb70e568aeb6bc3` | `sha256:ed43944c51a5dd9ca6fc0c3defc66a1232d1abe18f69edf1d60374c4f6b22058` | `[[41,0,2],[42,0,6]]` | `exc_type_error` |
| `bugsinpy_tqdm_3` | `tqdm#3` | `py3.12-slim` | `c2599e3c` | `73962a47` | `sha256:f81da7412fcc281bff60c19cdeb9e129966b07a611b839c3a8ec83dad9e98599` | `sha256:c5cfccf6abdda5da06618e3364663bb13c89b3e4bab8efb58b6fee2e60e92a22` | `[[44,0,0],[45,0,0],[46,0,4]]` | `exc_type_error` |
| `bugsinpy_tqdm_4` | `tqdm#4` | `py3.12-slim` | `03b34764` | `964dee63` | `sha256:8b2659cb244ab20c3b46783f2eaa6c9845e54630cad60ca430d708970f141413` | `sha256:d0fd6507b40c8b4ea6d71a4560d20916d56db72e799e1bfcd6d80b99039770f5` | `[[48,0,0],[49,0,5]]` | `exc_type_error` |
| `bugsinpy_tqdm_9` | `tqdm#9` | `py3.12-slim` | `9da1d5d1` | `d877c1df` | `sha256:5dedb4b92fd54b057e5739dce35622bbaac748120ecbd57908e695435884882a` | `sha256:a4d451933276a3afec2f52d74a76f4ea4e281084e5cad5678fc01bb5610f4fcf` | `[[51,0,8]]` | `exc_rounding_mismatch` |
| `bugsinpy_pysnooper_3` | `PySnooper#3` | `py3.12-slim` | `6e3d797b` | `15555ed7` | `sha256:b74c215d749248fe7be15991e0218924f7f40558737a6e739385265ce7c185f3` | `sha256:45e914082748356d99cf982840940f83f8f8d635c090ba013720d18577258baa` | `[[53,0,1]]` | `exc_name_error` |
| `bugsinpy_cookiecutter_1` | `cookiecutter#1` | `py3.12-slim` | `c1563374` | `7f6804c4` | `sha256:87c331ec9eedcef35771f82f3d95129380ddcb6deab3172ed52b04961fbea712` | `sha256:e8c4fbd5604cc58c5181a02f677379cf437f2284b8a56b805462e3f378e4997d` | `[[55,0,1]]` | `exc_unicode_decode` (`LC_ALL=C`) |
| `bugsinpy_httpie_3` | `httpie#3` | `py3.12-slim` | `8c33e5e3` | `58988793` | `sha256:919c86b14c6e277324a477b20f09c9ba83c9b25b4b80b9173ad6ec7665d36d43` | `sha256:0b02199f36ebeef347f819a62823d5c4eab763763852a7a1431ac5b5b730b469` | `[[57,0,0]]` | `exc_attribute_error` |
| `bugsinpy_black_4` | `black#4` | `py3.10-slim` | `65ea568e` | `c7495b9a` | `sha256:faf8e023335299a4c6113b1dd6c7a1aad70628539eff02cafc634d3d9f6ccc5e` | `sha256:a16e63cfe6a5cdb5934bdf02a4f6c0dd208101db537e6b8c78fa522eb5b8fae1` | `[[59,0,0]]` | `exc_empty_lines_mismatch` |

*(Oracle separation passed **8/8**: `buggy_witness=false`, `buggy_clean=true`, `fixed_witness=true`, `fixed_clean=true`. Note: the first 7 cases ran immediately prior to the 1-character `black#4` `prefix=""` harness adjustment; `black#4` was then rebuilt and merged with identical harness logic.)*

## Evaluation Results (`B` / `Z` / `C` / `D`, Equal `BudgetLedger`)

| Mode | Passed / Total | 95% Wilson CI | `tqdm#1` | `tqdm#3` | `tqdm#4` | `tqdm#9` | `PySnooper#3` | `cookiecutter#1` | `httpie#3` | `black#4` |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `B` (public schema) | `8 / 8` | `[0.6756, 1.0]` | PASS (`7`) | PASS (`6`) | PASS (`9`) | PASS (`9`) | PASS (`7`) | PASS (`7`) | PASS (`6`) | PASS (`6`) |
| `Z` (static hints) | `8 / 8` | `[0.6756, 1.0]` | PASS (`6`) | PASS (`6`) | PASS (`6`) | PASS (`6`) | PASS (`6`) | PASS (`6`) | PASS (`6`) | PASS (`6`) |
| `C` (projected features) | `7 / 8` | `[0.5291, 0.9776]` | PASS (`6`) | PASS (`6`) | PASS (`7`) | `UNSUPPORTED_FEATURE_TYPE` (`0`) | PASS (`7`) | PASS (`6`) | PASS (`6`) | PASS (`6`) |
| `D` (`C` + minimization) | `7 / 8` | `[0.5291, 0.9776]` | PASS (`9`) | PASS (`6`) | PASS (`10`) | `UNSUPPORTED_FEATURE_TYPE` (`0`) | PASS (`8`) | PASS (`6`) | PASS (`6`) | PASS (`6`) |

## Separate Float-Domain `AMB-01` Sensitivity Probe (`tqdm#9`)

Evaluated independently from the integer Pydantic policy contract (`num_int: int`):

- Samples: `9` real floats (`9.0, 9.995, 9.999, 50.0, 99.95, 99.99, 500.0, 999.95, 999.99`) grouped by `extract_integer_bucket(int(val))`.
- Collisions: `3/3` bucket groups (`has_collision: true`, 95% Wilson CI `[0.4385, 1.0]`).
- Candidate derived feature `near_decimal_threshold_unapproved`: `remaining_collisions: 0`, `separates_all: true`, `requires_privacy_review: true` — **NOT approved in any policy or SRPD**.

## Remaining Disclosure & Approval Scope (Why M4 Is Still Open)

- These drafts are **not** "zero values": coarse buckets, booleans, enum categories, exception classes, and operation/build metadata are still disclosed, and `allowed_feature_sets` permits exact joint combinations (e.g., `PySnooper#3` `{53, 54}` reveals that `path_str` output kind coincided with the registered failure).
- Privacy/legal owner review and explicit ticket replacement are still required before moving any draft from `experiments/bugsinpy_pilot/drafts/` into active `policies/` or `srpds/`, or replacing placeholder `build_digest` entries with the verified `linux/amd64` manifest digests above.
- Harness note: `worker_harness.py` executes the real checked-out upstream commit code inside offline containers rather than legacy `nose`/`tox` test wrappers; `httpie#3` pins `setuptools==75.8.0` for `pkg_resources`, and `black#4` runs on `python:3.10-slim` for `typed-ast`.
