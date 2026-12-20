"""Trusted build registration contracts (Doc 15 §4.1, Doc 17)."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class BuildRecord:
    registry_schema_version: str
    app_id: str
    build_id: str
    source_commit: str
    lockfile_sha256: str
    image_manifest_digest: str
    platform: str
    registry_locator: str
    worker_protocol_version: int
    approved_entrypoint_id: str
    public_contract_digest: str
    dictionary_id: str
    dictionary_sha256: str
    policy_version: str
    profile_id: str
    profile_version: str
    status: str  # "active" | "revoked"
    local_config_id: str | None = None
    allowed_launch_args: tuple[str, ...] = ()
