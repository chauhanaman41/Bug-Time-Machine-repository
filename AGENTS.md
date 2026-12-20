# Bug Time Machine contributor guide

## Start here

Read [README](README.md), [integration decisions](docs/LIMITATIONS.md), the [execution plan](24.PLANS.md), the [numbered operating contract](25.AGENTS.md) and the owning specs for the task. Read [build and test](docs/BUILD_AND_TEST.md) for the stage and qualification matrix. Use the actual numbered files in the index. Historical source-availability notes in the original drafts do not describe today's inventory.

## Working boundaries

- Keep Python console support separate from the future Python 3.12 product. Preserve offline, plain and no-color operation. Current entry is `python btm_tui.py`. The production command is reserved for a future installed package.
- Use [Document 01](docs/foundation/01.PROJECT_SPECIFICATION.md) for product gates and ADR-043 for resolved conflicts. For console work use [the TUI spec](docs/TUI.md). For a production build begin at the first uncompleted dependency in the plan. Never replace an existing workspace with the initialization example.
- Keep original user values, secrets, local state and hidden oracles out of code, fixtures, logs and reports. Use fictional data. Only approved evidence reaches the recorder. The original application must run in a qualified isolated environment for a replay claim.
- Keep cloud operations separate from local development. Validate changes and account scope before a live deployment. Never run commands from a capsule or generated text.
- Record the changed files, commands, actual observations, redacted evidence, known limitations and next implementable step. Update milestone results only with corresponding evidence. The console demo cannot mark any M0–M4 gate passed.
