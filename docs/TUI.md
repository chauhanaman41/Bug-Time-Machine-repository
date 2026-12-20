# Operator console

> [Current local demo and commands](../SUBMISSION.md) | [Measured results and open gates](evidence/local_submission.md)

Run `bash scripts/demo.sh ui` for the connected Linux operator. Keys 1 through 9 select actions. Enter starts an action and Y confirms changes. Use C to change scenarios and J/K to choose a published incident. The rest of this guide covers the teaching console.

The teaching console works offline with Python 3.10 or newer. It reads project files, displays commands and executes small synthetic examples. No AWS credentials, daemon, dependency installation or application enrollment are required.

## First two minutes

1. Open a terminal in the project and run `python btm_tui.py`. On Windows, `py btm_tui.py` also works. Use a window around 100 columns by 30 rows. The minimum is 56 by 16. Resize and press a key to redraw.
2. **Lab** opens first. Press Enter and read down the two scenarios. Each row in the repair matrix shows whether the example met its expected outcome. Use P to change the visible fact, Enter to return to the original projection, and the arrow keys to pick another case.
3. Press **2** and select a local Python module. An arrow points back toward the imported dependency, so `console.lab <- console.ui` means the UI imports the lab. Select Compare commits to supply two existing local revisions. The base comes first. For a pull request use its merge base as the starting commit. Git compares committed trees only.
4. Press **3** and pick a task. Read its prerequisites and effects. Enter prepares the draft. Type only the requested identifier or filename. Enter accepts each field. Review the final text. It is never evaluated as a command.
5. Press **4** for a local tool inventory, **5** for help or **6** for the Markdown guide reader. In Docs select a document and press Enter. Up and Down choose sections. Brackets scroll text. Esc returns to the document list. The reader shows section prose and tables, skipping fenced examples. Open the file in an editor for exact code blocks.

## Keys, recovery and accessibility

| Input | Behavior |
| --- | --- |
| 1–6, Tab, Left, Right | Open or cycle tabs outside forms |
| Up / Down or K / J | Select an item, wrapping at each end |
| Enter, P | Activate the highlighted action or cycle the lab projection |
| [ and ] | Scroll the detail pane by three lines |
| ? / Esc / Q | Help, cancel or go back, exit. While editing, letters are literal. |
| Backspace / Ctrl+C | Edit the current value or exit |
| `python btm_tui.py --plain` | Line mode. Use lowercase j/k, 1–6, p, q, blank line for Enter, /cancel for Esc. |
| `python btm_tui.py --snapshot` | Print a static screen for redirected output |
| `python btm_tui.py --tools` | Print local tool discovery in JSON |
| `python btm_tui.py --diff HEAD~1 HEAD` | Print a local Git comparison, with printable display paths |
| `python btm_tui.py --repo "D:\My Checkout"` | Use another trusted Git checkout for comparisons. Add --diff for JSON. The module map and reading pane still describe this console. |
| `python btm_tui.py --lab` | Print all fictional cases and comparison results |

Set NO_COLOR to suppress colors. The console uses text labels and a selection marker. The rewind mark, amber incident and two witness rows follow [the clock and bug logo](../assets/btm.svg). The terminal mark uses portable ASCII so no icon font is needed. Use plain mode in an IDE output pane. If Git is absent, the folder lacks commits or a ref is rejected, use the import map. No automatic initialization or network fetch occurs. The Git detail view displays up to 250 files. Control and non-ASCII path characters display as question marks and can be ambiguous. Counts use original status records. Inspect original paths in trusted Git tooling.

## Command desk

The [CLI contract](backend/20.CLI_SPECIFICATION.md) describes the future service. The desk covers all command families with common safe forms. It deliberately offers a small subset of options. App and policy IDs use lowercase ASCII followed by lowercase letters, numbers, underscores or hyphens, at most 64 characters. The form accepts a canonical lowercase UUIDv4 for the incident and a simple local .json basename for file input. Enter retries an invalid form. No secrets belong here.

| Task | Required input | Decision before eventual execution |
| --- | --- | --- |
| Setup preview and local doctor | None | Review intended paths and missing tools |
| Replay or cloud doctor | Qualified host or approved profile | Check containment or account and region |
| Review policy, enroll, run | Trusted config, reviewed policy reference, app ID | Confirm exactly which build and fields are enrolled |
| Queue status, preview and sync | Approved local spool | Inspect counts, then authorize an upload |
| List, show and fetch | App ID or selected incident | Confirm role, expiry, signing authority and digest |
| Generic or guided replay | Verified capsule or ID | Check strategy, isolation, ledger and expected predicate |
| Export | Validated derivative | Require an oracle for a regression assertion |
| Report | Local receipt and incident UUID | Compare envelope identity and preview the self-attested fields |

## Coding-agent implementation contract

Keep the offline mode usable throughout development. `btm_tui.py` owns terminal setup and restoration. `console/ui.py` owns navigation and rendering. `console/tools.py` owns read-only adapters and drafts. `console/lab.py` owns the fictional rules. No target code, capsules, database dumps or dynamic plugins enter the teaching path.

For UI-02 add an explicit connected mode only after the typed CLI service exists. Route both views to the same application methods. Never run rendered command strings. Preserve the original CLI JSON, exit map and trust checks. Do not auto-connect because a binary appears on PATH.

- Put mode, application, account, region, role, image identity, policy revision and freshness above the action. Use a persistent visual distinction for simulation. Bind authorization to the exact selection and invalidate it on change.
- Build the flow as select → validate → preview → confirm side effects → run → terminal receipt. Allow dry runs first. Hide unavailable actions with a visible reason and recovery route. Avoid duplicate submissions on repeats or terminal reconnect.
- Show attempts left, final reserve, elapsed time, latest safe event, current worker and provenance. Bound updates and run I/O outside the UI loop. On cancellation, stop new dispatch, terminate workers and retain real partial counts. Report uncertain network outcomes and retry only with the same bytes and IDs.
- Render escaped allowlisted fields. Never display raw exception text, source values, credentials or signed payloads. Keep result export separate from issue reporting. Restore terminal state on EOF, exceptions, interrupts and resize. Preserve a plain, keyboard-only path.
- Use the [validation walkthrough](BUILD_AND_TEST.md) for draft and connected acceptance. The console does not own verification, signing or AWS credentials.
