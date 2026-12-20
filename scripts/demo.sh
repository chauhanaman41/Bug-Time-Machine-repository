#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
export PYTHONPATH="$PWD/src:$PWD"
run=(uv run --locked --extra target --extra reconstruction --extra integrity --extra cli --group dev)
case "${1:-ui}" in
  ui) if (( $# )); then shift; fi
      exec "${run[@]}" python btm_tui.py --local-demo "$@" ;;
  cli) shift
       exec "${run[@]}" python -m btm.cli --local-demo "$@" ;;
  accuracy) shift
            exec "${run[@]}" python -m experiments.holdout "$@" ;;
  conformance) shift; exec "${run[@]}" python -m experiments.unseen "$@" ;;
  capture-check) exec "${run[@]}" python -m experiments.capture_accuracy ;;
  build)
    # Stage into a new empty directory. Preserve other benchmark and build outputs.
    scratch=$(mktemp -d)
    "${run[@]}" python -c 'from pathlib import Path; import sys; from scripts.stage_artifacts import stage_all; stage_all(Path(sys.argv[1]) / "stage", with_requirements=True)' "$scratch"
    docker build --platform linux/amd64 -t btm-demo:review "$scratch/stage/image-context"
    ref=$(docker image inspect --format '{{index .RepoDigests 0}}' btm-demo:review)
    [[ "$ref" == *@sha256:* ]] || { echo "Docker did not provide an immutable repository digest."; exit 1; }
    printf 'For this image, run before enrollment in each shell:\nexport BTM_DEMO_IMAGE_REF=%q\n' "$ref"
    ;;
  *) echo "Use bash scripts/demo.sh [ui|cli|accuracy|conformance|capture-check|build]"; exit 2 ;;
esac
