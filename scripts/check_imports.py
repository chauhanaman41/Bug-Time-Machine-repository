"""Static AST architectural import-boundary checker (Doc 06 §4.1-4.2, RS-003)."""

from __future__ import annotations

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC_BTM = ROOT / "src" / "btm"

FORBIDDEN_BY_PREFIX: dict[str, tuple[str, ...]] = {
    "btm.contracts": (
        "boto3",
        "botocore",
        "fastapi",
        "hypothesis",
        "typer",
        "cryptography",
        "demo",
        "btm.sdk",
        "btm.recorder",
        "btm.supervisor",
        "btm.spool",
        "btm.replay",
        "btm.reconstruction",
        "btm.cloud_backend",
        "btm.cli",
    ),
    "btm.errors": ("boto3", "botocore", "fastapi", "hypothesis", "typer", "demo"),
    "btm.strict_json": ("boto3", "botocore", "fastapi", "hypothesis", "typer", "demo"),
    "btm.privacy": ("boto3", "botocore", "hypothesis", "typer", "demo", "btm.cloud_backend"),
    "btm.sdk": (
        "boto3",
        "botocore",
        "hypothesis",
        "typer",
        "demo",
        "btm.recorder",
        "btm.supervisor",
        "btm.spool",
        "btm.reconstruction",
        "btm.replay",
        "btm.cloud_backend",
        "btm.aws_client",
        "btm.cli",
    ),
    "btm.cloud_backend": (
        "hypothesis",
        "typer",
        "demo",
        "btm.sdk",
        "btm.recorder",
        "btm.supervisor",
        "btm.spool",
        "btm.replay",
        "btm.reconstruction",
        "btm.local_signing",
    ),
    "btm.local_signing": ("boto3", "botocore", "btm.cloud_backend"),
    "demo.worker": ("hypothesis", "boto3", "botocore", "btm.local_signing", "btm.cloud_backend"),
}


def _module_name(path: Path) -> str:
    if path.is_relative_to(SRC_BTM):
        rel = path.relative_to(ROOT / "src").with_suffix("")
    else:
        rel = path.relative_to(ROOT).with_suffix("")
    parts = list(rel.parts)
    if parts[-1] == "__init__":
        parts = parts[:-1]
    return ".".join(parts)


def _imports_in(path: Path, mod_name: str) -> list[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    found: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                found.append(alias.name)
        elif isinstance(node, ast.ImportFrom):
            if node.level > 0:
                pkg = mod_name.split(".")
                if path.name != "__init__.py":
                    pkg = pkg[:-1]
                base = pkg[: max(0, len(pkg) - (node.level - 1))]
                target = ".".join([*base, node.module] if node.module else base)
                found.append(target)
            elif node.module:
                found.append(node.module)
    return found


def check() -> list[str]:
    violations: list[str] = []
    targets = list(SRC_BTM.rglob("*.py")) + list((ROOT / "demo").rglob("*.py"))
    targets += list((ROOT / "cloud").rglob("*.py"))
    for path in sorted(targets):
        mod_name = _module_name(path)
        imports = _imports_in(path, mod_name)
        for prefix, forbidden_list in FORBIDDEN_BY_PREFIX.items():
            if mod_name == prefix or mod_name.startswith(prefix + "."):
                for imp in imports:
                    for forb in forbidden_list:
                        if imp == forb or imp.startswith(forb + "."):
                            violations.append(f"{mod_name} imports forbidden {imp}")
        if mod_name.startswith("cloud."):
            for imp in imports:
                for forb in ("hypothesis", "typer", "demo", "btm.sdk", "btm.recorder", "btm.replay"):
                    if imp == forb or imp.startswith(forb + "."):
                        violations.append(f"{mod_name} imports forbidden {imp}")
    return violations


def main() -> int:
    violations = check()
    if violations:
        for v in violations:
            print("VIOLATION:", v)
        return 1
    print("Import boundaries OK (0 violations)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
