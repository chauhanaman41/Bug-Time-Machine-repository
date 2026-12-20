"""Trusted replay controller, Docker H3 sandbox flags/preflight, and NDJSON worker client (Doc 15)."""

from __future__ import annotations

import os
import platform
import secrets
import shutil
import subprocess
import sys
import threading
import time
from dataclasses import dataclass
from typing import Any

from btm.contracts.common import AppOutcome
from btm.contracts.limits import (
    BUD_REP_03_PER_CANDIDATE_SECONDS,
    WORKER_MAX_STDERR_BYTES,
    WORKER_MAX_WIRE_BYTES,
    WORKER_PROTOCOL_VERSION,
)
from btm.contracts.replay import EvaluationResult
from btm.errors import SafeErrorCode, SandboxError
from btm.worker_protocol import decode_message, encode_message


@dataclass(frozen=True)
class SandboxPreflight:
    qualified: bool
    reason_code: str
    platform_ok: bool
    docker_cli_found: bool
    docker_daemon_reachable: bool
    os_type: str = ""
    arch: str = ""
    cgroup_version: str = ""


def build_docker_sandbox_args(
    *,
    image_ref: str,
    entrypoint_args: tuple[str, ...] = (),
) -> list[str]:
    """Construct exact Doc 15 §6.1 restricted container launch arguments."""
    if not image_ref or "@sha256:" not in image_ref:
        raise SandboxError(
            SafeErrorCode.BUILD_IDENTITY_UNVERIFIED,
            "Docker launch requires pinned @sha256 manifest digest.",
        )
    return [
        "docker",
        "run",
        "--rm",
        "--pull=never",
        "--platform",
        "linux/amd64",
        "--interactive",
        "--attach",
        "stdin",
        "--attach",
        "stdout",
        "--network",
        "none",
        "--user",
        "10001:10001",
        "--cap-drop",
        "ALL",
        "--security-opt",
        "no-new-privileges",
        "--read-only",
        "--tmpfs",
        "/tmp:rw,noexec,nosuid,nodev,size=32m,mode=1777",
        "--shm-size",
        "16m",
        "--cpus",
        "1",
        "--memory",
        "256m",
        "--memory-swap",
        "256m",
        "--pids-limit",
        "64",
        "--ulimit",
        "core=0:0",
        "--log-driver",
        "none",
        "--restart",
        "no",
        "--env",
        "HOME=/tmp",
        "--env",
        "PYTHONDONTWRITEBYTECODE=1",
        "--env",
        "BTM_REPLAY_MODE=1",
        image_ref,
        *entrypoint_args,
    ]


def inspect_docker_preflight() -> SandboxPreflight:
    """Fail-closed H3 Docker sandbox preflight check (Doc 15 §5)."""
    machine = platform.machine().lower()
    platform_ok = sys.platform == "linux" and machine in ("x86_64", "amd64")
    docker_bin = shutil.which("docker")
    if not platform_ok:
        return SandboxPreflight(
            qualified=False,
            reason_code=SafeErrorCode.PLATFORM_UNSUPPORTED.value,
            platform_ok=False,
            docker_cli_found=docker_bin is not None,
            docker_daemon_reachable=False,
        )
    if docker_bin is None:
        return SandboxPreflight(
            qualified=False,
            reason_code=SafeErrorCode.SANDBOX_UNQUALIFIED.value,
            platform_ok=True,
            docker_cli_found=False,
            docker_daemon_reachable=False,
        )
    try:
        proc = subprocess.run(
            [
                docker_bin,
                "info",
                "--format",
                "{{.OSType}}|{{.Architecture}}|{{.CgroupVersion}}",
            ],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            timeout=5,
            check=True,
            text=True,
        )
    except (OSError, subprocess.SubprocessError):
        return SandboxPreflight(
            qualified=False,
            reason_code=SafeErrorCode.SANDBOX_UNQUALIFIED.value,
            platform_ok=True,
            docker_cli_found=True,
            docker_daemon_reachable=False,
        )
    parts = proc.stdout.strip().split("|")
    os_type = parts[0] if len(parts) > 0 else ""
    arch = parts[1] if len(parts) > 1 else ""
    cg = parts[2] if len(parts) > 2 else ""
    ok = os_type == "linux" and arch in ("x86_64", "amd64") and cg == "2"
    return SandboxPreflight(
        qualified=ok,
        reason_code=(
            SafeErrorCode.OK.value if ok else SafeErrorCode.SANDBOX_UNQUALIFIED.value
        ),
        platform_ok=True,
        docker_cli_found=True,
        docker_daemon_reachable=True,
        os_type=os_type,
        arch=arch,
        cgroup_version=cg,
    )


def _new_msg_id() -> str:
    return f"msg_{secrets.token_hex(8)}"


def _clean_worker_env(extra: dict[str, str] | None = None) -> dict[str, str]:
    """Strip AWS/SSH/proxy/secret env vars before launching any worker process."""
    allow = {"PATH", "HOME", "LANG", "LC_ALL", "TMPDIR", "PYTHONPATH"}
    env = {k: v for k, v in os.environ.items() if k in allow}
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["PYTHONUNBUFFERED"] = "1"
    env["BTM_REPLAY_MODE"] = "1"
    if extra:
        for k, v in extra.items():
            if k.upper().startswith(("AWS_", "SSH_", "HTTP_PROXY", "HTTPS_PROXY")):
                raise SandboxError(
                    SafeErrorCode.SANDBOX_UNQUALIFIED,
                    "Forbidden credential/proxy env var in worker launch.",
                )
            env[k] = v
    return env


class NDJSONWorkerClient:
    """Host-side persistent NDJSON worker driver honoring Doc 15 §7 framing and timeouts."""

    def __init__(
        self,
        command: list[str],
        *,
        isolation_label: str,
        env_extra: dict[str, str] | None = None,
        per_call_timeout: float = BUD_REP_03_PER_CANDIDATE_SECONDS,
    ) -> None:
        self.command = list(command)
        self.isolation_label = isolation_label
        self.per_call_timeout = per_call_timeout
        self._proc: subprocess.Popen[bytes] | None = None
        self._env_extra = env_extra
        self._stderr_buf = bytearray()

    def start(self) -> None:
        proc = subprocess.Popen(
            self.command,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env=_clean_worker_env(self._env_extra),
            close_fds=True,
        )
        self._proc = proc
        if proc.stderr is not None:
            stream = proc.stderr

            def _drain_stderr() -> None:
                while len(self._stderr_buf) < WORKER_MAX_STDERR_BYTES:
                    chunk = stream.read(256)
                    if not chunk:
                        break
                    keep = WORKER_MAX_STDERR_BYTES - len(self._stderr_buf)
                    self._stderr_buf.extend(chunk[:keep])
                # Discard any remaining stderr without retaining it.
                while stream.read(1024):
                    pass

            threading.Thread(target=_drain_stderr, daemon=True).start()

    def _exchange(
        self,
        msg: dict[str, Any],
        expected_type: str,
        *,
        timeout: float | None = None,
    ) -> dict[str, Any]:
        if self._proc is None or self._proc.stdin is None or self._proc.stdout is None:
            raise SandboxError(SafeErrorCode.PROTOCOL_ERROR, "Worker process not running.")
        wire = encode_message(msg, from_host=True)
        msg_id = str(msg["message_id"])

        result_holder: list[bytes] = []
        err_holder: list[BaseException] = []
        stdout = self._proc.stdout

        def _read_line() -> None:
            try:
                line = stdout.readline(WORKER_MAX_WIRE_BYTES + 1)
                result_holder.append(line)
            except BaseException as exc:
                err_holder.append(exc)

        try:
            self._proc.stdin.write(wire)
            self._proc.stdin.flush()
        except OSError as exc:
            raise SandboxError(SafeErrorCode.PROTOCOL_ERROR, "Worker stdin write failed.") from exc

        reader = threading.Thread(target=_read_line, daemon=True)
        reader.start()
        reader.join(timeout=self.per_call_timeout if timeout is None else timeout)
        if reader.is_alive():
            self.kill()
            raise SandboxError(SafeErrorCode.BUDGET_EXHAUSTED, "Worker candidate timed out.")
        if err_holder or not result_holder or not result_holder[0]:
            raise SandboxError(SafeErrorCode.PROTOCOL_ERROR, "Worker closed stdout unexpectedly.")
        reply = decode_message(result_holder[0], expect_from_host=False)
        if reply["message_id"] != msg_id:
            raise SandboxError(SafeErrorCode.PROTOCOL_ERROR, "Worker message_id mismatch.")
        if reply["type"] == "protocol_error":
            raise SandboxError(
                SafeErrorCode.PROTOCOL_ERROR, str(reply.get("error_code", "protocol_error"))
            )
        if reply["type"] != expected_type:
            raise SandboxError(SafeErrorCode.PROTOCOL_ERROR, "Unexpected worker reply type.")
        return reply

    def hello(
        self,
        *,
        expected_build_id: str,
        expected_image_manifest_digest: str,
        operation_id: int,
        startup_timeout: float = 20.0,
    ) -> dict[str, Any]:
        ack = self._exchange(
            {
                "protocol_version": WORKER_PROTOCOL_VERSION,
                "type": "hello",
                "message_id": _new_msg_id(),
                "expected_build_id": expected_build_id,
                "expected_image_manifest_digest": expected_image_manifest_digest,
                "operation_id": operation_id,
            },
            "hello_ack",
            timeout=startup_timeout,
        )
        if not ack.get("ready") or ack.get("app_build_id") != expected_build_id:
            raise SandboxError(
                SafeErrorCode.BUILD_IDENTITY_UNVERIFIED, "Worker build identity mismatch."
            )
        return ack

    def evaluate(
        self,
        *,
        operation_id: int,
        candidate: dict[str, Any],
        fixture_profile_id: str,
        dependency_profile_id: str,
        observation_profile_id: str,
        synthetic_fixture_features: dict[str, Any] | None = None,
    ) -> EvaluationResult:
        msg: dict[str, Any] = {
            "protocol_version": WORKER_PROTOCOL_VERSION,
            "type": "evaluate",
            "message_id": _new_msg_id(),
            "operation_id": operation_id,
            "candidate": candidate,
            "fixture_profile_id": fixture_profile_id,
            "dependency_profile_id": dependency_profile_id,
            "requested_observation_profile_id": observation_profile_id,
        }
        if synthetic_fixture_features is not None:
            msg["synthetic_fixture_features"] = synthetic_fixture_features
        reply = self._exchange(msg, "evaluation_result")
        return EvaluationResult(
            message_id=str(reply["message_id"]),
            execution_completed=bool(reply["execution_completed"]),
            app_invoked=bool(reply["app_invoked"]),
            reset_status=str(reply["reset_status"]),
            app_outcome=AppOutcome(str(reply["app_outcome"])),
            http_status=reply.get("http_status"),
            exception_class_id=reply.get("exception_class_id"),
            failure_phase_id=reply.get("failure_phase_id"),
            normalized_frame_ids=tuple(int(x) for x in reply.get("normalized_frame_ids", [])),
            dependency_observations=tuple(reply.get("dependency_observations", [])),
            state_observations=tuple(reply.get("state_observations", [])),
            duration_bucket_id=int(reply.get("duration_bucket_id", 0)),
            observation_profile_version=str(reply.get("observation_profile_version", "1.0")),
        )

    def reset(self) -> str:
        ack = self._exchange(
            {
                "protocol_version": WORKER_PROTOCOL_VERSION,
                "type": "reset",
                "message_id": _new_msg_id(),
            },
            "reset_ack",
        )
        return str(ack.get("reset_status", "unsafe"))

    def close(self) -> None:
        if self._proc is None:
            return
        try:
            if self._proc.poll() is None:
                try:
                    self._exchange(
                        {
                            "protocol_version": WORKER_PROTOCOL_VERSION,
                            "type": "shutdown",
                            "message_id": _new_msg_id(),
                        },
                        "shutdown_ack",
                    )
                except SandboxError:
                    pass
                self._proc.wait(timeout=2)
        except subprocess.TimeoutExpired:
            self._proc.kill()
            self._proc.wait(timeout=2)
        finally:
            self._proc = None

    def kill(self) -> None:
        if self._proc is not None:
            try:
                self._proc.kill()
                self._proc.wait(timeout=2)
            except OSError:
                pass
            self._proc = None

    def __enter__(self) -> NDJSONWorkerClient:
        self.start()
        return self

    def __exit__(self, *_: Any) -> None:
        self.close()


def require_docker_sandbox_for_public_replay() -> SandboxPreflight:
    """Block public `btm replay` if Docker H3 isolation is unavailable (no silent fallback)."""
    preflight = inspect_docker_preflight()
    if not preflight.qualified:
        raise SandboxError(
            SafeErrorCode.SANDBOX_UNQUALIFIED,
            "Restricted Docker linux/amd64 cgroupv2 sandbox is not qualified on this host.",
        )
    return preflight


def now_monotonic() -> float:
    return time.monotonic()
