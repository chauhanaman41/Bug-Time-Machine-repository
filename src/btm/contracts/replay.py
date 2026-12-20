"""Replay, verification, budget, and CLI result DTOs (Docs 14-16, 20)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from btm.contracts.common import (
    AppOutcome,
    EvidenceLevel,
    FailureKind,
    ReplayOutcome,
    VerificationMethod,
)
from btm.contracts.limits import (
    BUD_REP_01_MAX_APP_EXECUTIONS,
    BUD_REP_02_MAX_WALL_SECONDS,
    BUD_REP_03_PER_CANDIDATE_SECONDS,
    BUD_REP_04_FINAL_REPEAT_COUNT,
    FINAL_TIME_RESERVE_SECONDS,
)


@dataclass(frozen=True)
class SearchLimits:
    max_app_executions: int = BUD_REP_01_MAX_APP_EXECUTIONS
    max_wall_seconds: float = BUD_REP_02_MAX_WALL_SECONDS
    per_candidate_seconds: float = BUD_REP_03_PER_CANDIDATE_SECONDS
    final_repeat_count: int = BUD_REP_04_FINAL_REPEAT_COUNT
    final_time_reserve_seconds: float = FINAL_TIME_RESERVE_SECONDS


@dataclass(frozen=True)
class SafeFailure:
    kind: FailureKind
    operation_id: int
    exception_code: str
    phase: str
    frame_ids: tuple[int, ...]


@dataclass(frozen=True)
class EvaluationResult:
    message_id: str
    execution_completed: bool
    app_invoked: bool
    reset_status: str
    app_outcome: AppOutcome
    http_status: int | None
    exception_class_id: str | None
    failure_phase_id: str | None
    normalized_frame_ids: tuple[int, ...]
    dependency_observations: tuple[dict[str, Any], ...]
    state_observations: tuple[dict[str, Any], ...]
    duration_bucket_id: int
    observation_profile_version: str


@dataclass(frozen=True)
class VerificationRecord:
    result: ReplayOutcome
    evidence_level: EvidenceLevel
    verification_method: VerificationMethod
    attempts: int
    matching_runs: int
    total_runs: int
    elapsed_ms: int
    budget_exhausted: bool
    reset_validated: bool
    fresh_worker_used: bool
    predicate_id: str
    predicate_version: str
    image_digest: str
    verified_at: str
    reason_code: str
    candidate: dict[str, Any] | None = None
    synthetic_fixture: dict[str, Any] | None = None
    warnings: tuple[str, ...] = field(default_factory=tuple)


@dataclass(frozen=True)
class CLICommandResult:
    schema_version: int
    command: str
    status: str  # "ok" | "incomplete" | "rejected" | "error" | "pending"
    reason_code: str
    data: dict[str, Any] | None
    warnings: tuple[str, ...]
    exit_code: int
