# AWS architecture, efficiency and validation

> [Current local demo and commands](../SUBMISSION.md) | [Measured results and open gates](evidence/local_submission.md)

## Deployment boundary

The offline workbench has no AWS client. For the v1 service, start with the SAM stack in [18](backend/18.AWS_SAM_IMPLEMENTATION_GUIDE.md), the corrected [API contract](backend/19.API_AND_STORAGE_CONTRACTS.md) and [ADR-043](LIMITATIONS.md). The stack examples are design inputs. The repository includes template.yaml and Lambda adapters. The local operator uses SQLite and local keys. It never deploys this template.

```mermaid
flowchart LR
  A[Approved local spool] -->|SigV4| G[HTTP API]
  G --> I[Ingest Lambda]
  G --> Q[Query Lambda]
  I -->|reserve and publish| D[(DynamoDB)]
  I -->|digest only| K[KMS]
  I -->|conditional put| S[(Private S3)]
  Q --> D
  Q --> S
  H[Trusted laptop host] --> G
  H -->|pull by digest| E[Private ECR]
  H -->|bounded fixtures| W[Offline worker]
  W -->|safe observations| H
```

The request path does no AWS I/O. Upload validated incidents only. Send one bounded report per completed trial and omit fixtures. The query handler retrieves exact signed bytes with a strong metadata check. The host removes AWS access before launching a worker. Only the host communicates with the registry and API.

## Resource decisions

| Resource | First configuration | Improve only after measuring |
| --- | --- | --- |
| API Gateway HTTP API | IAM authorization, five exact routes, throttles, no response/body logging | Tune per route against expected incident bursts. Keep interactive queries responsive during retries. |
| Lambda | Separate Ingest and Query, 256 MiB starting point, 15 s and 10 s timeouts, explicit concurrency caps | Reuse clients within warm environments after configuration validation. Never cache mutable caller decisions. Compare memory tiers on exact deployed packages for cost and p95/p99. Avoid provisioned capacity without sustained need. |
| DynamoDB | On-demand PK/SK and sparse GSI1. Strong point reads for authorization and status. TTL in seconds. | Bound page size, validate cursor HMAC and read capacity. Track hot app partitions and throttle incidents before considering sharding. Avoid scans. |
| S3 | Private versioned SSE-S3 bucket. Conditional puts and lifecycle rules for all versions. | Count bytes and versions per accepted incident. Verify integrity before marking available and when fetching. Avoid repeated large retries and premature archive transitions. |
| KMS | Asymmetric P-256 signing, Ingest role only. Verify locally using a pinned public key. | Reuse verified winners on retry. Count duplicate sign calls and throttles. No signing permissions on laptop or Query. |
| ECR | Immutable release references and platform manifest digest. Pull on the trusted host. | Reuse verified layers. Protect every referenced build from cleanup through the replay window. Validate revocation even on cache hit. |
| CloudWatch | Bounded retention, allowlisted metrics and sanitized logs | Track spool age, pending age, throttle and rejection rates, integrity errors, p95 duration and trial cost. Avoid incident IDs in metric dimensions. |

## Provisioning runbook for the coding agent

1. Confirm a scoped development account, region, budget, identity and cleanup owner. Use short-lived login. Keep secrets and all user evidence out of stack parameters, outputs, build layers and logs. Run local work without inherited credentials.
2. Separate stack administration, image publishing, uploader, reader and reporter. Bind app allowlists to stable IAM role identity. Require exact resource ARNs. Ingest can conditionally put and read winners, update approved data and sign. Query can read bounded metadata, query GSI1 and read S3. Neither controls policies, registry administration or arbitrary keys.
3. Provision the cursor HMAC secret out of band. For the fixed service set, configure the Query function through a reviewed secret deployment channel with Lambda [environment encryption at rest](https://docs.aws.amazon.com/lambda/latest/dg/configuration-envvars-encryption.html). Restrict configuration readers and verify the value survives deployments without entering logs, templates or build outputs. The P-256 signing key cannot decrypt. If the baseline cannot supply a reviewed channel, block pagination. For a future managed option, review [Secrets Manager with Lambda](https://docs.aws.amazon.com/lambda/latest/dg/with-secrets-manager.html) as an explicit scope and cost change. Rotate keys, expire old cursors and test tampering and cross-app reuse.
4. Stage only reviewed cloud modules and locked dependencies. Generate a local package inventory, validate with SAM lint, build in containers, inspect both artifacts and test handlers from outside the checkout. Use isolated fake adapters for local calls. Explicitly test denial when a fake is absent.
5. Review a CloudFormation change set, IAM and key policies, retention, throttles, log redaction, image references and costs. Deploy the reviewed development stack only with live authorization. Record the stack revision and resource identities in a protected environment manifest.
6. Execute the live tests in the build guide. Reconcile pending data, expire synthetic artifacts, enumerate current and noncurrent versions and markers, review retained registries and signing keys, remove test resources according to approved retention. Confirm residual resources and spend. Stack deletion by itself cannot demonstrate cleanup.

## Cost and promotion model

Measure a fixed-duration workload. Record accepted incidents, attempted uploads, queries, successful verifications and transport failures separately. Attribute API requests, Lambda requests and billed GB-seconds, DynamoDB reads/writes including transactions and indexes, S3 requests and versioned storage, signing key and signature usage, image storage and egress, logs, metrics and optional services. Use current region-specific rates at evaluation. Report total cost, cost per accepted incident and cost per verified reproduction. Report undefined when the denominator is zero. Include failed runs, idle resource costs and duplicate work.

Compare the serial baseline against one change at a time. Retain a change only if it improves cost or latency with stated trade-offs and satisfies privacy, resource and accuracy gates. Use budgets and billing alerts alongside application quotas and admission control. Alerts alone cannot stop runaway jobs. [Lambda recommendations](https://docs.aws.amazon.com/compute-optimizer/latest/ug/view-lambda-recommendations.html) may guide trials when sufficient usage exists. [DynamoDB TTL](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/TTL.html) is asynchronous.

## Optional services

Use the [extension roadmap](foundation/PORTABLE_CAPTURE_AND_AWS_REPLAY.md) for E1 emulator fidelity, E2 MicroVM isolation, Step Functions, Bedrock, CodeBuild, EventBridge and Ops Agent. For AMB-01 begin locally. Future CodeBuild can request paired comparisons on approved release images. Pass opaque job IDs only, hold fixtures in the isolated evaluation boundary, enforce one ledger and publish aggregate metrics. Cloud reports require an explicit new contract. No AWS verifier label follows from a KMS signature.
