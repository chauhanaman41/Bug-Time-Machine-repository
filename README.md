![Bug Time Machine clock and rewind logo](assets/btm.svg)

# Bug Time Machine

Run `bash scripts/demo.sh conformance --limit 95` after [preparing the public corpus](docs/evidence/accuracy-review.md). The latest seven-package evaluation found 13/27 labeled differences at 95 inputs and 27/27 at 281.

The [accuracy review](docs/evidence/accuracy-review.md) reports [103/180 guided discoveries on each of two synthetic sets](conversation.md) and 8/8 previously known historical replays. Use `bash scripts/demo.sh capture-check` to test capture separately.

Investigate a failure using approved evidence and synthetic requests. The long-term goal is replay on the original registered build without retaining private request bodies.

**Start the connected demo** with `bash scripts/demo.sh ui` in Ubuntu or WSL2. Follow the [reviewer guide](SUBMISSION.md) to capture a FastAPI failure, verify the signed envelope and replay it inside Docker. The [results](docs/evidence/local_submission.md) cover the local terminal, CLI, adaptive recorder and blind synthetic search.

The connected demo handles quote, inventory and profile failures. The AWS backend has separate integration evidence. Generic enrollment, sustained load and independent accuracy qualification remain open.

## Launch the offline console

From the project directory in Windows Terminal, PowerShell or a POSIX terminal with Python 3.10+ run

```text
python btm_tui.py
```

Press **Enter** on Cart total to see two different bugs with the same symptom. Press **P** to try a new evidence field. Press **2** to explore dependencies, **3** to draft an operation, **4** to check tools, **5** for help or **6** to read the docs. **Q** exits. No dependency installation or credentials are required. Use `python btm_tui.py --plain` for line mode.

## Documentation web portal

Browse specs, architecture diagrams, gate status, and verified evidence at [https://d3n673y9kv3upz.cloudfront.net](https://d3n673y9kv3upz.cloudfront.net) (deployed separately from the backend API stack via CloudFront + private S3). This is a static documentation portal only—Bug Time Machine itself runs locally on Linux `amd64`.

Run or build locally from [web/](web/package.json):

```text
npm --prefix web ci
npm --prefix web run dev
npm --prefix web run build
```

Hosting blueprint: [web/aws-hosting/template.yaml](web/aws-hosting/template.yaml) and [deployment notes](web/aws-hosting/README.md).

## Choose a task

This folder does not need Git history to run the console. For a revision comparison elsewhere, use `python btm_tui.py --repo "D:\My Checkout"` with a trusted repository path. Only the Git comparison and checkout indicator use that location.

| I want to… | Open |
| --- | --- |
| Operate or extend the interface | [Terminal guide](docs/TUI.md) |
| Understand the proposed differentiator | [Can the same incident point to two fixes?](docs/REPLAY_AMBIGUITY.md) |
| See corrected conflicts and remaining build risks | [Decision table and risk register](docs/LIMITATIONS.md) |
| Check the actual state of this workspace | [Build review](docs/evidence/build_review_6f694c3.md) and [initial inventory](docs/evidence/M0_inventory.md) |
| Build or test the product | [Implementation and qualification](docs/BUILD_AND_TEST.md) |
| Plan infrastructure and spend | [AWS operations](docs/AWS_OPERATIONS.md) |
| Explore supported adapters and future cloud replay | [Extension roadmap](docs/foundation/PORTABLE_CAPTURE_AND_AWS_REPLAY.md) |
| Review generator ideas | [Reconstruction research](docs/reproduction/RECONSTRUCTION_INNOVATIONS.md) |
| Start a coding-agent session | [Instructions](AGENTS.md) and [milestones](PLANS.md) |
| Test the offline console | Run `python -m unittest discover -s tests -v` |
| Browse the static web docs portal | [Live docs site](https://d3n673y9kv3upz.cloudfront.net) or [web/aws-hosting guide](web/aws-hosting/README.md) |
| Check documentation | Run `python scripts/audit_docs.py` |

## Specification index

The numbered files are the working sources. Unnumbered paths in the proposed repository trees describe the target package. Historical mentions of missing companions apply to their original drafting sessions. ADR-043 resolves the known cross-document mismatches. The project does not yet have release evidence.

| ID | Document |
| --- | --- |
| 01 | [Project Specification](docs/foundation/01.PROJECT_SPECIFICATION.md) |
| 02 | [Architecture](docs/foundation/02.ARCHITECTURE.md) |
| 03 | [Architecture Decisions](docs/foundation/03,ARCHITECTURE_DECISIONS.md) |
| 04 | [Research And References](docs/foundation/04.RESEARCH_AND_REFERENCES.md) |
| 05 | [Development Environment](docs/development/05.DEVELOPMENT_ENVIRONMENT.md) |
| 06 | [Repository Structure](docs/development/06.REPOSITORY_STRUCTURE.md) |
| 07 | [Initialization Guide](docs/development/07.INITIALIZATION_GUIDE.md) |
| 08 | [Flight Recorder Spec](docs/recorder/08.FLIGHT_RECORDER_SPEC.md) |
| 09 | [Event Protocol Spec](docs/recorder/09.EVENT_PROTOCOL_SPEC.md) |
| 10 | [Instrumentation SDK Spec](docs/recorder/10.INSTRUMENTATION_SDK_SPEC.md) |
| 11 | [Incident Detection Spec](docs/recorder/11.INCIDENT_DETECTION_SPEC.md) |
| 12 | [Privacy Engine Spec](docs/reproduction/12.PRIVACY_ENGINE_SPEC.md) |
| 13 | [Replay Capsule Spec](docs/reproduction/13.REPLAY_CAPSULE_SPEC.md) |
| 14 | [Reconstruction Engine Spec](docs/reproduction/14.RECONSTRUCTION_ENGINE_SPEC.md) |
| 15 | [Replay Engine Spec](docs/reproduction/15.REPLAY_ENGINE_SPEC.md) |
| 16 | [Verification Engine Spec](docs/reproduction/16.VERIFICATION_ENGINE_SPEC.md) |
| 17 | [AWS Backend Spec](docs/backend/17.AWS_BACKEND_SPEC.md) |
| 18 | [AWS SAM Implementation Guide](docs/backend/18.AWS_SAM_IMPLEMENTATION_GUIDE.md) |
| 19 | [API And Storage Contracts](docs/backend/19.API_AND_STORAGE_CONTRACTS.md) |
| 20 | [CLI Specification](docs/backend/20.CLI_SPECIFICATION.md) |
| 21 | [Security And Threat Model](docs/validation/21.SECURITY_AND_THREAT_MODEL.md) |
| 22 | [Performance And Complexity](docs/validation/22.PERFORMANCE_AND_COMPLEXITY.md) |
| 23 | [Testing And Evaluation](docs/validation/23.TESTING_AND_EVALUATION.md) |
| 24 | [Plans](24.PLANS.md) |
| 25 | [Agents](25.AGENTS.md) |
