"""Validated local host configuration loader (Docs 05, 07, 20). Zero side effects on import."""

from __future__ import annotations

import os
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from btm.contracts.common import IDENT_RE, VERSION_RE
from btm.errors import BTMError, SafeErrorCode

_ALLOWED_KEYS = frozenset(
    {
        "config_version",
        "mode",
        "app_id",
        "policy_version",
        "dictionary_id",
        "runtime_dir",
        "spool_dir",
        "capsules_dir",
        "reports_dir",
        "allow_network",
    }
)


@dataclass(frozen=True)
class LocalConfig:
    config_version: str
    mode: str
    app_id: str
    policy_version: str
    dictionary_id: str
    runtime_dir: Path
    spool_dir: Path
    capsules_dir: Path
    reports_dir: Path
    allow_network: bool = False


def load_local_config(path: Path) -> LocalConfig:
    """Load strict TOML config rejecting unknown keys, symlinks, and broad paths."""
    if path.is_symlink() or not path.is_file():
        raise BTMError(SafeErrorCode.CONFIG_INVALID, "Configuration file missing or unsafe.")
    try:
        raw: dict[str, Any] = tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError) as exc:
        raise BTMError(SafeErrorCode.CONFIG_INVALID, "Configuration file cannot be parsed.") from exc

    extra = set(raw.keys()) - _ALLOWED_KEYS
    missing = _ALLOWED_KEYS - set(raw.keys())
    if extra or missing:
        raise BTMError(SafeErrorCode.CONFIG_INVALID, "Configuration has unknown or missing keys.")
    if raw["config_version"] != "1.0":
        raise BTMError(SafeErrorCode.CONFIG_INVALID, "Unsupported config_version.")
    if raw["mode"] not in ("local", "cloud"):
        raise BTMError(SafeErrorCode.CONFIG_INVALID, "Invalid mode in configuration.")
    for key in ("app_id", "dictionary_id"):
        if not isinstance(raw[key], str) or not IDENT_RE.fullmatch(raw[key]):
            raise BTMError(SafeErrorCode.CONFIG_INVALID, "Invalid identifier in configuration.")
    if not isinstance(raw["policy_version"], str) or not VERSION_RE.fullmatch(
        raw["policy_version"]
    ):
        raise BTMError(SafeErrorCode.CONFIG_INVALID, "Invalid policy_version.")
    if type(raw["allow_network"]) is not bool:
        raise BTMError(SafeErrorCode.CONFIG_INVALID, "allow_network must be boolean.")

    base = path.parent
    return LocalConfig(
        config_version=str(raw["config_version"]),
        mode=str(raw["mode"]),
        app_id=str(raw["app_id"]),
        policy_version=str(raw["policy_version"]),
        dictionary_id=str(raw["dictionary_id"]),
        runtime_dir=(base / str(raw["runtime_dir"])).resolve(),
        spool_dir=(base / str(raw["spool_dir"])).resolve(),
        capsules_dir=(base / str(raw["capsules_dir"])).resolve(),
        reports_dir=(base / str(raw["reports_dir"])).resolve(),
        allow_network=bool(raw["allow_network"]),
    )


def ensure_private_dir(path: Path) -> None:
    if path.is_symlink():
        raise BTMError(SafeErrorCode.OUTPUT_PATH_UNSAFE, "Directory cannot be a symlink.")
    path.mkdir(parents=True, exist_ok=True, mode=0o700)
    if os.name == "posix":
        os.chmod(path, 0o700)
