"""H0-H6 host capability doctor reporting PASS/FAIL/BLOCKED/NOT_RUN with zero secrets (Doc 05)."""

from __future__ import annotations

import os
import platform
import shutil
import socket
import sys
from dataclasses import dataclass
from typing import Any

from btm.replay import inspect_docker_preflight


@dataclass(frozen=True)
class CapabilityCheck:
    gate: str
    name: str
    status: str  # "PASS" | "FAIL" | "BLOCKED" | "NOT_RUN"
    detail: str


def run_doctor(scope: str = "all") -> dict[str, Any]:
    """Run non-destructive capability checks for requested scope."""
    checks: list[CapabilityCheck] = []

    if scope in ("local", "all"):
        py_ok = sys.version_info[:2] == (3, 12)
        checks.append(
            CapabilityCheck(
                gate="H0",
                name="python_3_12",
                status="PASS" if py_ok else "FAIL",
                detail=f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}",
            )
        )
        checks.append(
            CapabilityCheck(
                gate="H0",
                name="git_cli",
                status="PASS" if shutil.which("git") else "BLOCKED",
                detail="on_path" if shutil.which("git") else "missing",
            )
        )
        checks.append(
            CapabilityCheck(
                gate="H0",
                name="uv_cli",
                status="PASS" if shutil.which("uv") else "BLOCKED",
                detail="on_path" if shutil.which("uv") else "missing",
            )
        )

    if scope in ("source", "all"):
        ipc_ok = (
            sys.platform == "linux"
            and hasattr(socket, "AF_UNIX")
            and hasattr(socket, "SO_PASSCRED")
            and hasattr(socket, "SCM_CREDENTIALS")
        )
        checks.append(
            CapabilityCheck(
                gate="H1",
                name="linux_unix_creds_ipc",
                status="PASS" if ipc_ok else "BLOCKED",
                detail="supported" if ipc_ok else f"unsupported_on_{sys.platform}",
            )
        )
        pidfd_ok = hasattr(os, "pidfd_open")
        checks.append(
            CapabilityCheck(
                gate="H2",
                name="supervisor_pidfd",
                status="PASS" if pidfd_ok else "BLOCKED",
                detail="available" if pidfd_ok else "unavailable",
            )
        )

    if scope in ("replay", "all"):
        preflight = inspect_docker_preflight()
        checks.append(
            CapabilityCheck(
                gate="H3",
                name="docker_linux_amd64_cgroupv2",
                status="PASS" if preflight.qualified else "BLOCKED",
                detail=preflight.reason_code,
            )
        )

    if scope in ("cloud", "all"):
        checks.append(
            CapabilityCheck(
                gate="H4",
                name="aws_cli_v2",
                status="PASS" if shutil.which("aws") else "BLOCKED",
                detail="on_path" if shutil.which("aws") else "missing",
            )
        )
        checks.append(
            CapabilityCheck(
                gate="H5",
                name="sam_cli",
                status="PASS" if shutil.which("sam") else "BLOCKED",
                detail="on_path" if shutil.which("sam") else "missing",
            )
        )
        checks.append(
            CapabilityCheck(
                gate="H6",
                name="live_aws_authorization",
                status="NOT_RUN",
                detail="requires_explicit_operator_authorization",
            )
        )

    overall = "PASS"
    if any(c.status == "FAIL" for c in checks):
        overall = "FAIL"
    elif any(c.status in ("BLOCKED", "NOT_RUN") for c in checks):
        overall = "BLOCKED"

    return {
        "scope": scope,
        "platform": f"{sys.platform}/{platform.machine()}",
        "overall": overall,
        "checks": [
            {"gate": c.gate, "name": c.name, "status": c.status, "detail": c.detail}
            for c in checks
        ],
    }
