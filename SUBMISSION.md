# Bug Time Machine | Reviewer guide

A failure can be hard to share when the original request contains private information. Bug Time Machine records approved structural observations, signs the incident and searches for synthetic inputs that reproduce the symptom in a restricted Docker worker. A local signature identifies the development key. It does not certify root cause or AWS verification.

## Run the connected terminal

Use a Linux amd64 host or Ubuntu under WSL2 with Python 3.12.3, uv, Docker running Linux containers and cgroup v2. Work from the extracted project directory. The first installation needs package access unless dependencies are cached. The source archive excludes images, credentials and incident data.

On the reviewed machine, the demo image is already cached. From PowerShell in the project directory run

```powershell
wsl.exe -d Ubuntu -- bash -lc 'bash scripts/demo.sh ui'
```

On another machine build the local worker first. Docker must expose a digest in RepoDigests. Run the export command printed by the builder in your current shell before launching. Keep that same reference in subsequent sessions.

```bash
bash scripts/demo.sh build
# Set BTM_DEMO_IMAGE_REF to the printed immutable reference.
bash scripts/demo.sh ui
```

If a digest is unavailable, use the offline walkthrough with `python btm_tui.py` on Python 3.10+. It includes synthetic comparisons, a change map, guided command drafts and a document reader. It cannot run Docker replay. Use `bash scripts/demo.sh ui --plain` for the connected line interface.

## Three-minute review

Choose each numbered action and press Enter. Press Y when prompted. Esc cancels and Q exits. In line mode submit each key on its own line and use a blank line for Enter.

1. **Enroll** binds the included demo policy, dictionary and pinned image reference to a private Linux user directory.
2. **Capture** runs a synthetic FastAPI request through real SDK and Unix datagram capture. C cycles between an empty quote, inventory timeout and missing region value. Only the selected scenario runs.
3. **Publish** verifies signatures and moves pending items to the local index. The CLI and terminal share this index.
4. **Browse** shows the latest published failure. J and K select incidents. **Fetch** writes the signed envelope locally.
5. Choose **6 Replay**. The worker has no network and cannot pull an image. Four repeat executions and a fresh worker check the selected symptom. A 5/5 symptom match still leaves the cause unconfirmed.
6. Choose **7 Report** to record a local receipt and **8 Export** to create a synthetic fixture and loader. The loader is a starting point for a reproducer. It does not automatically execute a regression test. **9 Queue** shows local counts.

## Use the same workflow from the CLI

```bash
bash scripts/demo.sh cli enroll
bash scripts/demo.sh cli run --case reserve
bash scripts/demo.sh cli spool status
bash scripts/demo.sh cli spool sync --limit 1
bash scripts/demo.sh cli incidents list --app-id demo_orders
read -r -p "Incident UUID from the list > " id
bash scripts/demo.sh cli incidents show "$id"
bash scripts/demo.sh cli fetch "$id"
bash scripts/demo.sh cli replay "$id" --report
```

Replay exit 11 means the symptom matched. Exit 12 means inconclusive. Use the printed artifact with `bash scripts/demo.sh cli export-test ARTIFACT`. To record a receipt separately use `bash scripts/demo.sh cli report submit REPORT_FILE --incident-id UUID`. The latest locally generated file digests are checked. Use `cli --format json` before the command for structured output.

The local service stores a private key, SQLite queue and default exports in `~/.btm-demo`. It checks expiry on access and prunes expired queue entries on subsequent operations. The seven-day queue limit excludes standalone exports, which the operator manages separately. Use a separate Linux account for a different image binding. Never submit this directory.

## Reproduce the measurements

Use the [updated accuracy review](docs/evidence/accuracy-review.md) for the paired comparison, controls and historical matrix. The initial submission results below describe the prior compiler.

Run from Ubuntu in the project root. Set the same pinned image as enrollment to include Docker in the tests. For the reviewed cache use

```bash
export BTM_DEMO_IMAGE_REF=btm-demo@sha256:f2acfaecd919681a3c91f539251b81b03b2c56a468adad7bc5598a33e7b49719
bash scripts/check.sh
bash scripts/demo.sh capture-check
bash scripts/demo.sh accuracy --compare --seed 1377918365
python3 scripts/audit_docs.py
```

Omit the seed to generate a new synthetic holdout. Review [the measured results](docs/evidence/local_submission.md), [test guide](docs/BUILD_AND_TEST.md) and [limitations](docs/LIMITATIONS.md). This submission demonstrates three local Python scenarios. General application enrollment, deployment-specific AWS operations and independent load qualification remain outside the verified demo.
