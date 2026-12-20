#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
uv lock --check
uv run --locked --extra target --extra reconstruction --extra integrity --extra cli --group dev python -c 'import sys; assert sys.version_info[:2] == (3, 12)'
uv run --locked --extra target --extra reconstruction --extra integrity --extra cli --group dev python scripts/check_imports.py
uv run --locked --extra target --extra reconstruction --extra integrity --extra cli --group dev python scripts/export_schemas.py --check
uv run --locked --extra target --extra reconstruction --extra integrity --extra cli --group dev ruff check src tests cloud demo scripts
uv run --locked --extra target --extra reconstruction --extra integrity --extra cli --group dev mypy src/btm cloud demo
uv run --locked --extra target --extra reconstruction --extra integrity --extra cli --group dev python -m pytest --ignore=tests/aws_live -m "not aws_live and not performance and not research"
python3 scripts/audit_docs.py
