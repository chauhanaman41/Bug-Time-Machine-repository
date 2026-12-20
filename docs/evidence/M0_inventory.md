# Workspace inventory

## M0-01 · 14 December 2026

**In progress.** This workspace has no Git history or approved comparison revision. A clean diff, conflict check and review against a named baseline remain open. The console and documentation are available for review. None of the H0–H6 gates or the E001 original-application experiment has run.

## Present

- All 25 numbered documents, the reconstruction and portable capture supplements, root entry points, operator and build guides, risk register, research proposal and AWS runbook.
- Local Python console, synthetic examples, static import analysis, Git comparison, documentation audit and SVG logo.
- Windows AMD64 with Python 3.14.0. Git, uv, Docker and the AWS CLI were discoverable. Tool discovery does not establish daemon health, runtime compatibility, authentication or permissions.

## Missing or unverified

- The SAM CLI and installed btm command were absent from PATH. There is no packaged production runtime, pinned lockfile, enrolled application image, production test suite or deployable AWS template here.
- No cloud credentials were inspected. No AWS infrastructure was provisioned. There are no measured cloud cost, replay accuracy or isolation results.
- Before closing M0-01, compare with a reviewed baseline and record the revision and any conflicts. Follow [the stage guide](../BUILD_AND_TEST.md) and [the task register](../../24.PLANS.md).

## Local observations

In a Windows terminal, opened Cart total, changed the evidence field, selected a dependency, prepared a recorder draft for demo_orders, opened the README and quit. No draft was executed. Snapshot, tool discovery and lab JSON commands completed. The three baseline examples each produced a conflicting pair. Each first additional field separated its finite sample. The second field left Retry window and Profile ambiguous. These examples are fictional.

## Reproducible checks

- `python -m unittest discover -s tests -v` passed eight offline checks. An isolated two-commit Git fixture counted one edit, one deletion and one rename. Comparing the same commit returned zero changes. The project directory remained outside Git.
- `python scripts/audit_docs.py` covered 36 Markdown files, 70 JSON examples, 63 Python snippets and 77 task rows. It returned zero findings within the checked rules. This does not establish implementation feasibility.
