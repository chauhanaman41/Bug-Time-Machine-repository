"""Verify staged artifacts contain zero forbidden files and import cleanly in isolation."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BUILD_ROOT = ROOT / ".build"

FORBIDDEN_LAMBDA_NAMES = {
    "recorder.py",
    "supervisor.py",
    "spool.py",
    "replay.py",
    "reconstruction.py",
    "minimization.py",
    "local_signing.py",
    "strategy_compiler.py",
    "cli.py",
}


def check_staged(build_root: Path = BUILD_ROOT) -> list[str]:
    issues: list[str] = []
    for role in ("ingest", "query"):
        role_dir = build_root / "sam" / role
        if not role_dir.exists():
            issues.append(f"Missing staged dir: {role_dir}")
            continue
        for p in role_dir.rglob("*.py"):
            if p.name in FORBIDDEN_LAMBDA_NAMES:
                issues.append(f"Forbidden module in {role}: {p.name}")
        if (role_dir / "demo").exists():
            issues.append(f"demo/ leaked into {role}")
        # Isolated import probe outside checkout with clean PYTHONPATH.
        env = {"PATH": os.environ.get("PATH", ""), "PYTHONDONTWRITEBYTECODE": "1"}
        proc = subprocess.run(
            [sys.executable, "-I", "-c", f"import sys; sys.path.insert(0, {str(role_dir)!r}); import app"],
            env=env,
            cwd=str(role_dir),
            capture_output=True,
            text=True,
            timeout=10,
        )
        if proc.returncode != 0:
            issues.append(f"Isolated import failed for {role}: {proc.stderr.strip()}")
    return issues


def main() -> int:
    issues = check_staged()
    if issues:
        for item in issues:
            print("ISSUE:", item)
        return 1
    print("Staged artifact boundaries and isolated imports OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
