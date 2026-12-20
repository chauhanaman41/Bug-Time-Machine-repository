"""Allowlisted staging of deployable Lambda and container artifacts (Doc 06 §7.1)."""

from __future__ import annotations

import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC_BTM = ROOT / "src" / "btm"
BUILD_ROOT = ROOT / ".build"

SHARED_CLOUD_BTM = (
    "__init__.py",
    "errors.py",
    "strict_json.py",
    "integrity.py",
    "privacy.py",
    "capsule.py",
    "parameter_dictionary.py",
    "contracts/__init__.py",
    "contracts/limits.py",
    "contracts/common.py",
    "contracts/events.py",
    "contracts/policy.py",
    "contracts/capsules.py",
    "cloud_backend/__init__.py",
    "cloud_backend/ports.py",
    "cloud_backend/composition.py",
)

INGEST_EXTRA = (
    "cloud_backend/ingest.py",
    "cloud_backend/reports.py",
    "cloud_backend/s3_store.py",
    "cloud_backend/dynamodb_store.py",
    "cloud_backend/kms_signer.py",
)

QUERY_EXTRA = (
    "cloud_backend/query.py",
    "cloud_backend/s3_store.py",
    "cloud_backend/dynamodb_store.py",
)

IMAGE_BTM = (
    "__init__.py",
    "errors.py",
    "strict_json.py",
    "codec.py",
    "ipc.py",
    "privacy.py",
    "extraction.py",
    "parameter_dictionary.py",
    "worker_protocol.py",
    "contracts/__init__.py",
    "contracts/limits.py",
    "contracts/common.py",
    "contracts/events.py",
    "contracts/policy.py",
    "contracts/replay.py",
    "sdk/__init__.py",
    "sdk/client.py",
    "sdk/fastapi.py",
)

IMAGE_DEMO = (
    "__init__.py",
    "app.py",
    "models.py",
    "dependencies.py",
    "fixtures.py",
    "reset.py",
    "worker.py",
)


def _copy_subset(src_root: Path, dst_root: Path, files: tuple[str, ...]) -> None:
    for rel in files:
        src = src_root / rel
        dst = dst_root / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)


def _export_requirements(dst: Path, *, extras: tuple[str, ...]) -> None:
    import subprocess

    cmd = [
        "uv",
        "export",
        "--locked",
        "--no-default-groups",
        "--no-emit-project",
        "--format",
        "requirements-txt",
    ]
    for extra in extras:
        cmd.extend(["--extra", extra])
    out = subprocess.run(
        cmd,
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        check=True,
        timeout=60,
    ).stdout
    dst.write_text(out, encoding="utf-8")


def stage_all(build_root: Path = BUILD_ROOT, *, with_requirements: bool = False) -> None:
    ingest_dir = build_root / "sam" / "ingest"
    query_dir = build_root / "sam" / "query"
    image_dir = build_root / "image-context"
    # Leave benchmark receipts and caches alongside the staged artifacts intact.
    for directory in (ingest_dir, query_dir, image_dir):
        if directory.resolve() != build_root.resolve() / directory.relative_to(build_root):
            raise ValueError("Unexpected staging directory link")
        if directory.exists():
            shutil.rmtree(directory)

    _copy_subset(SRC_BTM, ingest_dir / "btm", SHARED_CLOUD_BTM + INGEST_EXTRA)
    shutil.copy2(ROOT / "cloud" / "ingest" / "app.py", ingest_dir / "app.py")
    (ingest_dir / "policies").mkdir(parents=True, exist_ok=True)
    for pol_path in sorted((ROOT / "policies").glob("*.json")):
        if not pol_path.is_symlink():
            shutil.copy2(pol_path, ingest_dir / "policies" / pol_path.name)
    srpds_src = ROOT / "srpds"
    if srpds_src.is_dir():
        (ingest_dir / "srpds").mkdir(parents=True, exist_ok=True)
        for srpd_path in sorted(srpds_src.glob("*.json")):
            if not srpd_path.is_symlink():
                shutil.copy2(srpd_path, ingest_dir / "srpds" / srpd_path.name)

    _copy_subset(SRC_BTM, query_dir / "btm", SHARED_CLOUD_BTM + QUERY_EXTRA)
    shutil.copy2(ROOT / "cloud" / "query" / "app.py", query_dir / "app.py")

    _copy_subset(SRC_BTM, image_dir / "btm", IMAGE_BTM)
    _copy_subset(ROOT / "demo", image_dir / "demo", IMAGE_DEMO)
    shutil.copy2(ROOT / "demo" / "Dockerfile", image_dir / "Dockerfile")

    if with_requirements:
        # Ingest Lambda verifies ECDSA P-256 signatures via cryptography; query uses stdlib SHA-256.
        _export_requirements(ingest_dir / "requirements.txt", extras=("integrity",))
        (query_dir / "requirements.txt").write_text(
            "# Standard library + Lambda managed Python 3.12 runtime only.\n",
            encoding="utf-8",
        )
        _export_requirements(image_dir / "requirements.txt", extras=("target",))


if __name__ == "__main__":
    import sys

    stage_all(with_requirements="--with-requirements" in sys.argv)
    print("Staged allowlisted artifacts under .build/")
