"""Crash-recoverable incident-only durable spool with atomic no-overwrite publish (Doc 08 §11)."""

from __future__ import annotations

import os
import random
import secrets
import time
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import Any

from btm.contracts.common import SHA256_RE, UUID4_RE
from btm.contracts.limits import (
    FR_L15_SPOOL_MAX_BYTES,
    FR_L16_SPOOL_MAX_FILES,
    FR_L17_LOCAL_RETENTION_SECONDS,
    FR_L19_BACKOFF_INITIAL_SEC,
    FR_L19_BACKOFF_MAX_SEC,
)
from btm.errors import SafeErrorCode, SpoolError
from btm.integrity import sha256_hex
from btm.strict_json import canonical_json_bytes, parse_strict_json


class SpoolState(StrEnum):
    COMMITTED = "Committed"
    IN_FLIGHT = "InFlight"
    ACKNOWLEDGED = "Acknowledged"
    REJECTED_REMOTE = "RejectedRemote"
    EXPIRED = "Expired"
    FAILED = "Failed"


@dataclass(frozen=True)
class SpoolEntry:
    incident_id: str
    submission_sha256: str
    filename: str
    size_bytes: int
    created_epoch: int
    expires_epoch: int
    state: SpoolState
    attempts: int


def compute_full_jitter_backoff(
    attempt: int,
    *,
    initial_sec: float = FR_L19_BACKOFF_INITIAL_SEC,
    max_sec: float = FR_L19_BACKOFF_MAX_SEC,
    rng: random.Random | None = None,
) -> float:
    """Compute AWS-style full jitter backoff capped at 300 s (FR-L19)."""
    exp = min(max_sec, initial_sec * (2.0 ** max(0, attempt)))
    gen = rng or random.Random()
    return gen.uniform(0.0, exp)


def _fsync_dir(directory: Path) -> None:
    if not hasattr(os, "O_DIRECTORY"):
        return
    flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_CLOEXEC", 0)
    fd = os.open(directory, flags)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


class IncidentSpool:
    """Private 0700/0600 atomic incident spool enforcing 100 MiB and 512 files (Doc 08 §11)."""

    def __init__(
        self,
        root: Path,
        *,
        max_bytes: int = FR_L15_SPOOL_MAX_BYTES,
        max_files: int = FR_L16_SPOOL_MAX_FILES,
        retention_seconds: int = FR_L17_LOCAL_RETENTION_SECONDS,
    ) -> None:
        self.root = root
        self.max_bytes = max_bytes
        self.max_files = max_files
        self.retention_seconds = retention_seconds
        self._ensure_safe_dir()

    def _ensure_safe_dir(self) -> None:
        if self.root.is_symlink():
            raise SpoolError(SafeErrorCode.OUTPUT_PATH_UNSAFE, "Spool root cannot be a symlink.")
        self.root.mkdir(parents=True, exist_ok=True, mode=0o700)
        if os.name == "posix":
            os.chmod(self.root, 0o700)
            st = os.lstat(self.root)
            if (st.st_mode & 0o077) != 0:
                raise SpoolError(
                    SafeErrorCode.OUTPUT_PATH_UNSAFE, "Spool directory permissions too broad."
                )

    def _usage(self) -> tuple[int, int]:
        total_bytes = 0
        file_count = 0
        for entry in os.scandir(self.root):
            file_count += 1
            if entry.is_symlink():
                raise SpoolError(
                    SafeErrorCode.OUTPUT_PATH_UNSAFE, "Symlink detected inside spool directory."
                )
            if entry.is_file(follow_symlinks=False):
                total_bytes += entry.stat(follow_symlinks=False).st_size
        return total_bytes, file_count

    def _write_atomic_no_overwrite(self, target: Path, data: bytes) -> bool:
        """Create temp file with O_CREAT|O_EXCL|O_NOFOLLOW, fsync, and link without overwrite.

        Returns True if newly created, False if identical target already existed.
        """
        tmp_name = f".tmp-{secrets.token_hex(8)}"
        tmp_path = self.root / tmp_name
        flags = (
            os.O_CREAT
            | os.O_EXCL
            | os.O_WRONLY
            | getattr(os, "O_CLOEXEC", 0)
            | getattr(os, "O_NOFOLLOW", 0)
        )
        fd = os.open(tmp_path, flags, 0o600)
        try:
            view = memoryview(data)
            written = 0
            while written < len(view):
                n = os.write(fd, view[written:])
                if n <= 0:
                    raise SpoolError(SafeErrorCode.IO_UNAVAILABLE, "Short write to spool temp file.")
                written += n
            os.fsync(fd)
        except Exception:
            os.close(fd)
            try:
                tmp_path.unlink()
            except OSError:
                pass
            raise
        os.close(fd)

        try:
            if hasattr(os, "link"):
                try:
                    os.link(tmp_path, target)
                except FileExistsError:
                    existing = target.read_bytes()
                    if existing == data:
                        return False
                    raise SpoolError(
                        SafeErrorCode.QUOTA_EXCEEDED,
                        "Conflicting immutable artifact already present.",
                    )
            else:
                if target.exists():
                    existing = target.read_bytes()
                    if existing == data:
                        return False
                    raise SpoolError(
                        SafeErrorCode.QUOTA_EXCEEDED,
                        "Conflicting immutable artifact already present.",
                    )
                os.replace(tmp_path, target)
                return True
        finally:
            try:
                if tmp_path.exists():
                    tmp_path.unlink()
            except OSError:
                pass
        _fsync_dir(self.root)
        return True

    def _write_meta_atomic(self, meta_path: Path, meta: dict[str, Any]) -> None:
        raw = canonical_json_bytes(meta)
        tmp_path = self.root / f".meta-{secrets.token_hex(8)}"
        flags = (
            os.O_CREAT
            | os.O_EXCL
            | os.O_WRONLY
            | getattr(os, "O_CLOEXEC", 0)
            | getattr(os, "O_NOFOLLOW", 0)
        )
        fd = os.open(tmp_path, flags, 0o600)
        try:
            os.write(fd, raw)
            os.fsync(fd)
        finally:
            os.close(fd)
        os.replace(tmp_path, meta_path)
        _fsync_dir(self.root)

    def admit(
        self,
        *,
        incident_id: str,
        capsule_bytes: bytes,
        now_epoch: int | None = None,
    ) -> SpoolEntry:
        """Persist exact validated capsule bytes atomically under spool quota (FR-L15..L17)."""
        self._ensure_safe_dir()
        if not UUID4_RE.fullmatch(incident_id):
            raise SpoolError(SafeErrorCode.CAP_SCHEMA_INVALID, "Invalid incident UUIDv4.")
        digest = sha256_hex(capsule_bytes)
        filename = f"{incident_id}__{digest}.json"
        meta_name = f"{incident_id}__{digest}.meta.json"
        data_path = self.root / filename
        meta_path = self.root / meta_name
        created = int(time.time()) if now_epoch is None else now_epoch
        expires = created + self.retention_seconds

        # Idempotent reuse if exact artifact already committed.
        if data_path.exists() and not data_path.is_symlink():
            if sha256_hex(data_path.read_bytes()) == digest and meta_path.exists():
                meta = parse_strict_json(meta_path.read_bytes(), max_bytes=4_096, max_depth=2)
                return SpoolEntry(
                    incident_id=incident_id,
                    submission_sha256=digest,
                    filename=filename,
                    size_bytes=len(capsule_bytes),
                    created_epoch=int(meta["created_epoch"]),
                    expires_epoch=int(meta["expires_epoch"]),
                    state=SpoolState(meta["state"]),
                    attempts=int(meta["attempts"]),
                )
            raise SpoolError(
                SafeErrorCode.CAP_INVALID_SIGNATURE,
                "Existing spool file failed integrity check.",
            )

        # Reject duplicate incident_id with different digest (never overwrite).
        for entry in os.scandir(self.root):
            if entry.name.startswith(f"{incident_id}__") and entry.name.endswith(".json"):
                if not entry.name.endswith(".meta.json"):
                    raise SpoolError(
                        SafeErrorCode.CAP_SCHEMA_INVALID,
                        "Incident ID conflict with different digest in spool.",
                    )

        used_bytes, used_files = self._usage()
        projected_files = used_files + 3  # temp + final + meta during commit
        projected_bytes = used_bytes + len(capsule_bytes) * 2 + 512
        if projected_files > self.max_files or projected_bytes > self.max_bytes:
            raise SpoolError(
                SafeErrorCode.QUOTA_EXCEEDED,
                "Spool capacity limit reached; refusing silent eviction.",
            )

        self._write_atomic_no_overwrite(data_path, capsule_bytes)
        meta_obj = {
            "incident_id": incident_id,
            "submission_sha256": digest,
            "created_epoch": created,
            "expires_epoch": expires,
            "state": SpoolState.COMMITTED.value,
            "attempts": 0,
        }
        self._write_meta_atomic(meta_path, meta_obj)
        return SpoolEntry(
            incident_id=incident_id,
            submission_sha256=digest,
            filename=filename,
            size_bytes=len(capsule_bytes),
            created_epoch=created,
            expires_epoch=expires,
            state=SpoolState.COMMITTED,
            attempts=0,
        )

    def recover(self, *, now_epoch: int | None = None) -> dict[str, int]:
        """Startup recovery: remove orphan temps, flag corrupt or expired entries (Doc 08 §11.4)."""
        self._ensure_safe_dir()
        now = int(time.time()) if now_epoch is None else now_epoch
        cleaned_temps = 0
        corrupt = 0
        expired = 0
        valid = 0
        for entry in list(os.scandir(self.root)):
            path = self.root / entry.name
            if entry.is_symlink():
                raise SpoolError(SafeErrorCode.OUTPUT_PATH_UNSAFE, "Symlink found during recovery.")
            if entry.name.startswith((".tmp-", ".meta-")):
                path.unlink()
                cleaned_temps += 1
                continue
            if entry.name.endswith(".meta.json") or not entry.name.endswith(".json"):
                continue
            stem = entry.name[:-5]
            if "__" not in stem:
                corrupt += 1
                continue
            inc_id, digest = stem.split("__", 1)
            if not UUID4_RE.fullmatch(inc_id) or not SHA256_RE.fullmatch(digest):
                corrupt += 1
                continue
            raw = path.read_bytes()
            if sha256_hex(raw) != digest:
                corrupt += 1
                continue
            meta_path = self.root / f"{stem}.meta.json"
            if not meta_path.exists():
                corrupt += 1
                continue
            try:
                meta = parse_strict_json(meta_path.read_bytes(), max_bytes=4_096, max_depth=2)
            except Exception:
                corrupt += 1
                continue
            if int(meta["expires_epoch"]) <= now:
                meta["state"] = SpoolState.EXPIRED.value
                self._write_meta_atomic(meta_path, meta)
                expired += 1
            else:
                valid += 1
        return {
            "cleaned_temps": cleaned_temps,
            "corrupt": corrupt,
            "expired": expired,
            "valid": valid,
        }

    def list_entries(self) -> list[SpoolEntry]:
        self._ensure_safe_dir()
        entries: list[SpoolEntry] = []
        for entry in sorted(os.scandir(self.root), key=lambda e: e.name):
            if not entry.name.endswith(".meta.json") or entry.is_symlink():
                continue
            stem = entry.name[:-10]
            data_path = self.root / f"{stem}.json"
            if not data_path.exists():
                continue
            meta = parse_strict_json(
                (self.root / entry.name).read_bytes(), max_bytes=4_096, max_depth=2
            )
            entries.append(
                SpoolEntry(
                    incident_id=str(meta["incident_id"]),
                    submission_sha256=str(meta["submission_sha256"]),
                    filename=data_path.name,
                    size_bytes=data_path.stat().st_size,
                    created_epoch=int(meta["created_epoch"]),
                    expires_epoch=int(meta["expires_epoch"]),
                    state=SpoolState(meta["state"]),
                    attempts=int(meta["attempts"]),
                )
            )
        return entries

    def read_bytes(self, entry: SpoolEntry) -> bytes:
        path = self.root / entry.filename
        if path.is_symlink() or not path.exists():
            raise SpoolError(SafeErrorCode.IO_UNAVAILABLE, "Spool entry missing.")
        raw = path.read_bytes()
        if sha256_hex(raw) != entry.submission_sha256:
            raise SpoolError(SafeErrorCode.CAP_INVALID_SIGNATURE, "Spool entry digest mismatch.")
        return raw

    def status(self) -> dict[str, int]:
        used_bytes, used_files = self._usage()
        return {
            "used_bytes": used_bytes,
            "max_bytes": self.max_bytes,
            "used_files": used_files,
            "max_files": self.max_files,
            "entries": len(self.list_entries()),
        }
