# Delivery plan

> [Current local demo and commands](SUBMISSION.md) | [Measured results and open gates](docs/evidence/local_submission.md)

The [numbered implementation plan](24.PLANS.md) is the sole task and progress register. This entry point keeps existing task IDs and avoids two independent trackers.

## Current sequencing

1. Keep the [offline console](docs/TUI.md) usable. Run the [documentation audit](scripts/audit_docs.py) after contract edits.
2. Build M0 from inventory through the controlled feasibility experiment. Use [the stage guide](docs/BUILD_AND_TEST.md) and [integration decisions](docs/LIMITATIONS.md).
3. Qualify recording, replay and command operations. Extend the local terminal service to independently enrolled targets in M2. Qualify AWS in M3 and release evidence in M4.
4. Evaluate the [paired repair check](docs/REPLAY_AMBIGUITY.md) and [portable roadmap](docs/foundation/PORTABLE_CAPTURE_AND_AWS_REPLAY.md) separately. Publish unfavorable and inconclusive results.
