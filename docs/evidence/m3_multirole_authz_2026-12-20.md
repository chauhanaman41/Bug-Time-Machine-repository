# Live AWS Multi-Role & Cross-App Authz Verification (2026-12-20)

Status: **PASSED (28/28 checks + offline KMS P-256 signature verification) & TORN DOWN**

## Scope

Deployed `btm-dev` in `ap-south-1` using profile `btm-dev` (packaged offline with locked
`x86_64-manylinux_2_28` wheels via `uv pip install --offline --require-hashes`), created 5
temporary IAM test roles trusted by `btm-dev-admin` with a scoped temporary `sts:AssumeRole`
inline policy (`btm-dev-m3-authz-assume`), registered 2 applications (`demo_orders`, `other_app`),
1 active build, 1 active policy, and 5 `PRINCIPAL#...` items in DynamoDB, executed all 28 live
SigV4 HTTP checks across all 5 routes, verified the retrieved capsule's KMS P-256 `DIGEST`
signature offline against the out-of-band pinned public key, and tore down all resources.

## Real Bugs Caught & Fixed During Execution

1. **`cloud/ingest/app.py`**: Previously skipped registering `("demo_orders", "demo_srpd")`
   whenever `srpds/` contained any other app's JSON SRPD (causing `HTTP 422: Trusted policy/dictionary definition unavailable`).
   Fixed to always register `demo_srpd` via `dictionaries.setdefault(...)` so enrolled app SRPDs
   under `srpds/` never evict the demo dictionary.
2. **`tests/aws_live/test_live_multirole_authz.py`**: Updated assertions for unauthorized
   `GET /v1/incidents/{id}` and `GET /v1/incidents/{id}/capsule` from `403` to uniform
   non-disclosing `404` per Doc 19 anti-enumeration (`src/btm/cloud_backend/query.py`).
3. **Environment note**: WSL2 TCP outbound port `443` was unreachable during this run while Windows
   `aws.exe` worked normally, so final packaging/deployment and SigV4 verification ran from
   Windows using pure-stdlib SigV4 (`hmac`/`hashlib`/`urllib.request`), with offline KMS P-256
   verification executed in WSL2 `$HOME/.venvs/btm`.

## Verified Live Matrix (`28/28`, attempt `1`)

| Principal / Case | Route | Expected | Observed |
|---|---|---:|---:|
| Unauthenticated | `GET /v1/incidents?app_id=demo_orders` | `403` | `403` |
| `reader`, `reporter`, `other_app` | `POST /v1/incidents` | `403` | `403` (3/3) |
| `uploader` | `POST /v1/incidents` (create / idempotent retry) | `201` / `200` | `201` / `200` |
| `uploader`, `reporter`, `other_app` | `GET /v1/incidents?app_id=demo_orders&limit=10` | `403` | `403` (3/3) |
| `uploader`, `reporter`, `other_app` | `GET /v1/incidents/{id}` (anti-enumeration) | `404` | `404` (3/3) |
| `uploader`, `reporter`, `other_app` | `GET /v1/incidents/{id}/capsule` (anti-enumeration) | `404` | `404` (3/3) |
| `reader`, `admin` | `GET` list / `/{id}` / `/{id}/capsule` | `200` | `200` (6/6) |
| Offline KMS P-256 verify | `parse_signed_capsule` (`cloud:btm_dev` pinned SPKI) | match `envelope_sha256` | `KMS_SIG_VERIFIED` (`effd40d4...`) |
| `uploader`, `reader`, `other_app` | `POST /v1/incidents/{id}/replays` | `403` | `403` (3/3) |
| `reporter`, `admin` | `POST /v1/incidents/{id}/replays` (`laptop_self_attested`) | `201` | `201` (2/2) |
| `admin` | `POST /v1/incidents/{id}/replays` (`independently_verified_by_aws: true`) | `422` | `422` |
| `other_app` | `GET /v1/incidents?app_id=other_app&limit=10` (own empty app) | `200` | `200` |

## Verified Post-Teardown State

- `STACK_ABSENT: True` (`btm-dev` deleted and confirmed absent; S3 bucket versions/delete markers purged; `btm-dev/` prefix removed from SAM managed source bucket).
- `ADMIN_INLINE_POLICIES: []` (`btm-dev-m3-authz-assume` deleted).
- `LEFTOVER_ROLES: []` (all 5 temporary IAM test roles and their inline policies deleted).
- KMS keys scheduled for `PendingDeletion` (7-day window): `2026-12-26T16:33:32Z` (prior M3 run), `2026-12-27T03:21:47Z` (prior attempt), `2026-12-27T09:07:45+05:30` (422 diagnostic run), and `2026-12-27T09:15:37+05:30` (final passing run).

## Remaining AWS Follow-Ups

- Production hardening note: `src/btm/cloud_backend/composition.py` matches the exact STS `assumed-role/<role>/<session>` ARN in `PRINCIPAL#...`; evaluate normalizing to the base IAM role ARN (`arn:aws:iam::<acct>:role/<role>`) if dynamic session names will be used.
- Optional 24–48 h Cost Explorer and S3 lifecycle deletion observations remain open if you authorize a persistent dev stack.
