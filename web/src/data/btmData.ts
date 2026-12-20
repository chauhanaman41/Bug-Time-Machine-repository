import type { ModuleKey } from '../components/Brand';

export interface BtmModule {
  key: ModuleKey;
  name: string;
  shortTag: string;
  pillar: 'capture' | 'replay';
  summary: string;
  specRef: string;
  docSlug: string;
  sourcePaths: string[];
}

export const BTM_MODULES: BtmModule[] = [
  {
    key: 'recorder',
    name: 'Flight Recorder',
    shortTag: 'Ring & IPC',
    pillar: 'capture',
    summary: 'Bounded Unix datagram ring with SO_PASSCRED auth, adaptive polling, token bucket, and atomic durable spool.',
    specRef: 'Docs 08–11',
    docSlug: 'docs-recorder-08-flight-recorder-spec',
    sourcePaths: ['src/btm/recorder.py', 'src/btm/ipc.py', 'src/btm/spool.py'],
  },
  {
    key: 'privacy',
    name: 'Privacy Engine',
    shortTag: 'Default-Deny',
    pillar: 'capture',
    summary: 'Four-gate allowlist filtering, SRPD finite codes, joint feature-set checks, and 12×8 canary defense.',
    specRef: 'Doc 12',
    docSlug: 'docs-reproduction-12-privacy-engine-spec',
    sourcePaths: ['src/btm/privacy.py', 'src/btm/extraction.py', 'src/btm/parameter_dictionary.py'],
  },
  {
    key: 'capsule',
    name: 'Replay Capsule',
    shortTag: 'Signed Evidence',
    pillar: 'capture',
    summary: 'Strict canonical JSON v1 with three distinct SHA-256 layers, P-256 ECDSA attestation, and 256-member cloud preflight.',
    specRef: 'Doc 13',
    docSlug: 'docs-reproduction-13-replay-capsule-spec',
    sourcePaths: ['src/btm/capsule.py', 'src/btm/integrity.py', 'src/btm/local_signing.py'],
  },
  {
    key: 'cli',
    name: 'CLI & Console',
    shortTag: 'Local UX',
    pillar: 'capture',
    summary: 'Typer CLI plus standalone offline terminal walkthrough for ambiguity demos, diff inspection, and draft specs.',
    specRef: 'Doc 20',
    docSlug: 'docs-backend-20-cli-specification',
    sourcePaths: ['src/btm/cli.py', 'btm_tui.py', 'console/operator_ui.py'],
  },
  {
    key: 'reconstruct',
    name: 'Reconstruction',
    shortTag: 'Compiler 1.2',
    pillar: 'replay',
    summary: 'Hypothesis strategy compiler with external BudgetLedger, integer period coverage, pairwise checks, and minimization.',
    specRef: 'Doc 14',
    docSlug: 'docs-reproduction-14-reconstruction-engine-spec',
    sourcePaths: ['src/btm/strategy_compiler.py', 'src/btm/reconstruction.py', 'src/btm/ambiguity.py'],
  },
  {
    key: 'replay',
    name: 'Docker Verifier',
    shortTag: 'Isolated 5/5',
    pillar: 'replay',
    summary: 'Network-disabled, read-only, non-root linux/amd64 container worker enforcing 5/5 runs incl. fresh container.',
    specRef: 'Docs 15–16',
    docSlug: 'docs-reproduction-15-replay-engine-spec',
    sourcePaths: ['src/btm/replay.py', 'src/btm/verification.py', 'src/btm/regression_export.py'],
  },
  {
    key: 'cloud',
    name: 'AWS Control Plane',
    shortTag: '5 IAM Routes',
    pillar: 'replay',
    summary: 'Two Python 3.12 Lambdas, AWS_IAM HTTP API, versioned S3, DynamoDB TTL/GSI1, KMS P-256 DIGEST signing, and ECR.',
    specRef: 'Docs 17–19',
    docSlug: 'docs-backend-17-aws-backend-spec',
    sourcePaths: ['template.yaml', 'cloud/ingest/app.py', 'cloud/query/app.py'],
  },
];

export const MODULE_MAP: Record<ModuleKey, BtmModule> = Object.fromEntries(
  BTM_MODULES.map((m) => [m.key, m]),
) as Record<ModuleKey, BtmModule>;

export const ECOSYSTEM_TECH = [
  'Python 3.12',
  'FastAPI',
  'Pydantic v2',
  'Hypothesis',
  'Docker cgroup v2',
  'AWS Lambda',
  'DynamoDB',
  'BugsInPy',
];

export interface SolutionTab {
  id: 'capture' | 'reconstruct' | 'verify';
  label: string;
  title: string;
  description: string;
  bullets: string[];
  ctaLabel: string;
  ctaTo: string;
  visual: 'accelerate' | 'optimize' | 'strengthen';
}

export const SOLUTION_TABS: SolutionTab[] = [
  {
    id: 'capture',
    label: 'Capture safely',
    title: 'Zero raw payloads leave the application path',
    description:
      'Pure ASGI middleware observes only startup-approved fields directly from Pydantic __dict__ storage, emits finite SRPD codes over non-blocking Unix datagrams, and fails open under socket saturation or recorder death.',
    bullets: [
      'SO_PASSCRED / SCM_CREDENTIALS sender authentication & SCM_RIGHTS rejection',
      'Adaptive ring sizing (up to 16,384 slots / 8 MiB) with honest drop & gap counters',
      'Approval-ticket validation fails closed on blank, PENDING, DRAFT, TODO, or TBD',
    ],
    ctaLabel: 'Explore Privacy Engine',
    ctaTo: '/docs/docs-reproduction-12-privacy-engine-spec',
    visual: 'accelerate',
  },
  {
    id: 'reconstruct',
    label: 'Reconstruct',
    title: 'Synthesize fresh failing inputs inside an external ledger',
    description:
      'Compiler 1.2 intersects public schema bounds with approved structural buckets—keeping original request bodies out of the solver—and tracks every execution, timeout, shrink step, and final repeat inside BudgetLedger.',
    bullets: [
      '103/180 guided hits on both published and fresh synthetic sets (0/360 false matches)',
      'Bounded integer period coverage, pairwise corners, and Strategy D minimization',
      'AMB-01 analyzer detects colliding signatures and flags candidate fields for review',
    ],
    ctaLabel: 'Read Accuracy Review',
    ctaTo: '/docs/docs-evidence-accuracy-review',
    visual: 'optimize',
  },
  {
    id: 'verify',
    label: 'Verify isolated',
    title: 'Demand five clean replays—not a single lucky crash',
    description:
      'Every candidate runs inside a digest-pinned linux/amd64 container with --network none, --read-only rootfs, --cap-drop ALL, uid=10001, and NoNewPrivs=1. A late final reply or dirty reset never promotes a result.',
    bullets: [
      '4 persistent repeats + 1 fresh container execution with registered predicate check',
      'A→B→A reset validation plus fixed-build oracle clearance controls',
      'Oracle-gated export emits safe synthetic fixtures—never executable capsule code',
    ],
    ctaLabel: 'Inspect Replay Engine',
    ctaTo: '/docs/docs-reproduction-15-replay-engine-spec',
    visual: 'strengthen',
  },
];

export interface GateRow {
  id: string;
  scope: string;
  status: 'PASS' | 'VERIFIED & TORN DOWN' | 'USER-REPORTED' | 'PARTIAL' | 'OPEN' | 'NOT_RUN';
  summary: string;
  evidenceSlug: string;
}

export const GATE_ROWS: GateRow[] = [
  {
    id: 'M0',
    scope: 'Baseline, Specs & Doc Audit',
    status: 'PARTIAL',
    summary: '25 numbered specs + ADR-043 baseline present; Git main synced; formal milestone sign-off pending.',
    evidenceSlug: 'docs-evidence-m0-inventory',
  },
  {
    id: 'H0–H5',
    scope: 'Local Linux Toolchain & Docker H3',
    status: 'PASS',
    summary: 'Python 3.12.3, uv, SO_PASSCRED/SCM_CREDENTIALS, Docker 29.1.3 cgroup v2, AWS CLI 2.44.5, SAM 1.175.0.',
    evidenceSlug: 'docs-evidence-implementation-run-2026-12-19',
  },
  {
    id: 'H6 / M3',
    scope: 'Live AWS Stack & 5-Role Authz',
    status: 'VERIFIED & TORN DOWN',
    summary: 'Single-role lifecycle (19.90s) + 28/28 multi-role & cross-app matrix + offline KMS P-256 verify; torn down.',
    evidenceSlug: 'docs-evidence-m3-multirole-authz-2026-12-20',
  },
  {
    id: 'G6',
    scope: 'Second Physical linux/amd64 Host',
    status: 'USER-REPORTED',
    summary: 'Reported passing on EC2 Host 2 (16.39s, exact digest match); raw EC2 log not yet archived locally.',
    evidenceSlug: 'docs-evidence-g6-host2-ec2-2026-12-20',
  },
  {
    id: 'G8',
    scope: 'Performance W1–W6 / B0–B7',
    status: 'NOT_RUN',
    summary: 'In-process ASGI pilots & codec benchmarks complete; external load host + bare-metal Ubuntu 24.04 pending.',
    evidenceSlug: 'docs-evidence-local-submission',
  },
  {
    id: 'M4',
    scope: 'Real-App Privacy & Independent Corpus',
    status: 'OPEN',
    summary: '8-case BugsInPy pilot (8/8 rerun on Compiler 1.1/1.2) + 3 library release pairs; policies remain drafts pending review.',
    evidenceSlug: 'docs-evidence-accuracy-review',
  },
];

export interface CliRow {
  command: string;
  purpose: string;
  exitNote: string;
}

export const CLI_COMMANDS: CliRow[] = [
  { command: 'btm init --output btm.toml', purpose: 'Write fictional local config without touching credentials.', exitNote: '0 OK · 6 unsafe path' },
  { command: 'btm doctor --scope all', purpose: 'Inspect H0–H6 local, IPC, Docker H3, and cloud gates.', exitNote: '0 OK · 9 isolation missing' },
  { command: 'btm enroll --config ... --policy ... --srpd ...', purpose: 'Validate approved policy + SRPD binding and digests.', exitNote: '0 OK · 3 incomplete · 8 privacy' },
  { command: 'bash scripts/demo.sh ui', purpose: 'Launch connected local terminal against ~/.btm-demo.', exitNote: 'Interactive / --plain' },
  { command: 'bash scripts/demo.sh capture-check', purpose: 'Verify 3 injected failures vs 6 healthy/fixed controls.', exitNote: '3/3 capsules · 0 false alerts' },
  { command: 'bash scripts/demo.sh accuracy --compare --seed 1377918365', purpose: 'Run blind synthetic discovery benchmark across rule families.', exitNote: '103/180 guided (v1.2)' },
  { command: 'btm spool sync --dry-run --limit 10', purpose: 'Preflight 256-member cloud cap without silently dropping events.', exitNote: 'Reports local-only misses' },
  { command: 'btm replay <uuid> --report', purpose: 'Verify signed envelope and replay in restricted Docker sandbox.', exitNote: '11 symptom · 12 inconclusive' },
  { command: 'btm export-test <artifact.json> --kind auto', purpose: 'Export data-only synthetic fixture and static loader template.', exitNote: 'Oracle-gated regression' },
  { command: 'python btm_tui.py --plain', purpose: 'Standalone offline walkthrough console (Python 3.10+, zero deps).', exitNote: 'No Docker/AWS required' },
];

export interface ApiRouteRow {
  method: 'POST' | 'GET';
  path: string;
  auth: string;
  lambda: string;
  contract: string;
}

export const API_ROUTES: ApiRouteRow[] = [
  { method: 'POST', path: '/v1/incidents', auth: 'AWS_IAM · uploader', lambda: 'IngestFunction', contract: 'Doc 13 unsigned body ≤ 262,144 B · 201 create / 200 retry / 409 conflict · KMS DIGEST sign' },
  { method: 'POST', path: '/v1/incidents/{id}/replays', auth: 'AWS_IAM · reporter', lambda: 'IngestFunction', contract: 'Exact report schema ≤ 8,192 B · server forces laptop_self_attested · max 100 reports/incident' },
  { method: 'GET', path: '/v1/incidents?app_id=...', auth: 'AWS_IAM · reader', lambda: 'QueryFunction', contract: 'GSI1 app-scoped list (1–50) · HMAC cursor validated · 403 cross-app/role' },
  { method: 'GET', path: '/v1/incidents/{id}', auth: 'AWS_IAM · reader', lambda: 'QueryFunction', contract: 'Strips internal DDB keys · uniform non-disclosing 404 anti-enumeration' },
  { method: 'GET', path: '/v1/incidents/{id}/capsule', auth: 'AWS_IAM · reader', lambda: 'QueryFunction', contract: 'Returns exact outer signed envelope + x-btm-envelope-sha256 header' },
];

export const ECOSYSTEM_TILES_LEFT: { label: string; module?: ModuleKey; hero?: boolean }[] = [
  { label: 'pytest' },
  { label: 'FastAPI', module: 'recorder' },
  { label: 'Pydantic', module: 'privacy', hero: true },
  { label: 'Hypothesis', module: 'reconstruct' },
  { label: 'Docker', module: 'replay' },
  { label: 'cgroup v2' },
  { label: 'SO_PASSCRED' },
  { label: 'SQLite' },
];

export const ECOSYSTEM_TILES_RIGHT: { label: string; module?: ModuleKey; hero?: boolean }[] = [
  { label: 'AWS Lambda', module: 'cloud', hero: true },
  { label: 'S3 Versioned' },
  { label: 'DynamoDB' },
  { label: 'KMS P-256', module: 'capsule' },
  { label: 'ECR Digest' },
  { label: 'SAM CLI', module: 'cli' },
  { label: 'BugsInPy' },
  { label: 'uv Lock' },
];

export const FEATURED_EDITORIAL = {
  whatIsNew: {
    lead: {
      slug: 'docs-evidence-accuracy-review',
      dateLabel: 'DEC 20, 2026 | EVIDENCE',
      title: 'Compiler 1.2 & Complete 8/8 BugsInPy Rerun',
      summary:
        'Paired ten-seed blind discovery reached 103/180 guided hits on both published and fresh synthetic sets (0/360 false matches on negative controls), while all 8 historical BugsInPy cases passed across 5 projects in isolated Docker workers.',
      module: 'reconstruct' as ModuleKey,
    },
    items: [
      {
        slug: 'docs-evidence-m3-multirole-authz-2026-12-20',
        dateLabel: 'DEC 20, 2026 | AWS',
        title: 'Live 5-Role & Cross-App Authz Matrix (28/28)',
        summary: 'Verified least-privilege IAM roles, uniform 404 anti-enumeration, spoof rejection (422), and offline KMS P-256 verification before full teardown.',
        module: 'cloud' as ModuleKey,
      },
      {
        slug: 'docs-evidence-local-submission',
        dateLabel: 'DEC 20, 2026 | LOCAL',
        title: 'Connected Local Terminal, Adaptive Ring & Holdout',
        summary: 'CLI and interactive terminal share one private local SQLite queue, P-256 signing key, and restricted Docker replay workflow.',
        module: 'cli' as ModuleKey,
      },
      {
        slug: 'docs-evidence-bugsinpy-pilot-2026-12-20',
        dateLabel: 'DEC 20, 2026 | PILOT',
        title: 'BugsInPy 8-Case, 5-Project Draft Review Record',
        summary: 'Documents real pydantic source projection, public_enum_v1 runtime support, OCI linux/amd64 manifest digests, and float AMB-01 collisions.',
        module: 'replay' as ModuleKey,
      },
    ],
  },
  reviews: {
    lead: {
      slug: 'docs-evidence-build-review-6f694c3',
      dateLabel: 'DEC 20, 2026 | REVIEW',
      title: 'Build Review of 6f694c3 & Release Blockers',
      summary:
        'Honest audit documenting verification tightening, ring capacity tests (1 / 200 / 1,000 events/s), three in-process latency trials where p95 missed targets, and what remains before production.',
      module: 'privacy' as ModuleKey,
    },
    items: [
      {
        slug: 'accuracy-improvement',
        dateLabel: 'DEC 20, 2026 | RESEARCH',
        title: 'Accuracy Improvement Research Memo',
        summary: 'Separates capture recall, precision, candidate discovery, verified replay, and fixed-build regression rates—benchmarking public testing references.',
        module: 'reconstruct' as ModuleKey,
      },
      {
        slug: 'docs-evidence-g6-host2-ec2-2026-12-20',
        dateLabel: 'DEC 20, 2026 | G6',
        title: 'G6 Cross-Host EC2 Replay Report (User-Reported)',
        summary: 'Exact digest match and Docker H3 replay reported passing on an independent EC2 host; raw log archival and cleanup remain flagged.',
        module: 'replay' as ModuleKey,
      },
      {
        slug: 'docs-limitations',
        dateLabel: 'DEC 14, 2026 | ADR-043',
        title: 'Integration Decisions & 16-Item Risk Register',
        summary: 'Binding resolutions for payload/cloud limits, 3-layer SHA-256 digests, S3 conditional writes, DynamoDB fencing, and residual trust boundaries.',
        module: 'capsule' as ModuleKey,
      },
    ],
  },
};

export const DEV_SHORTCUT_PILLS = [
  { label: 'Flight Recorder', slug: 'docs-recorder-08-flight-recorder-spec' },
  { label: 'Privacy Gate 1B–4', slug: 'docs-reproduction-12-privacy-engine-spec' },
  { label: 'Capsule Schema v1', slug: 'docs-reproduction-13-replay-capsule-spec' },
  { label: 'Compiler 1.2 Results', slug: 'docs-evidence-accuracy-review' },
  { label: 'AWS SAM Guide', slug: 'docs-backend-18-aws-sam-implementation-guide' },
  { label: 'Replay Ambiguity', slug: 'docs-replay-ambiguity' },
];
