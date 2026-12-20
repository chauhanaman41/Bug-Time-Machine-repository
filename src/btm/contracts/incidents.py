"""Incident detection, exit classification, and completeness contracts (Doc 11)."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from btm.contracts.common import (
    CauseDomain,
    Classification,
    EvidenceStatus,
    ExitDrainStatus,
    HypothesisBasis,
    ProfileCompleteness,
    ReplayEligibility,
    TriggerCategory,
)


class DetectionReason(StrEnum):
    UNKNOWN_TRIGGER = "UNKNOWN_TRIGGER"
    EXPECTED_BY_POLICY = "EXPECTED_BY_POLICY"
    OPERATION_NOT_REGISTERED = "OPERATION_NOT_REGISTERED"
    POLICY_VERSION_MISMATCH = "POLICY_VERSION_MISMATCH"
    DICTIONARY_VERSION_MISMATCH = "DICTIONARY_VERSION_MISMATCH"
    SOURCE_NOT_AUTHORIZED = "SOURCE_NOT_AUTHORIZED"
    CORRELATION_MISSING = "CORRELATION_MISSING"
    CORRELATION_AMBIGUOUS = "CORRELATION_AMBIGUOUS"
    REQUIRED_FACT_MISSING = "REQUIRED_FACT_MISSING"
    REQUIRED_FACT_STALE = "REQUIRED_FACT_STALE"
    REQUIRED_FACT_UNSUPPORTED = "REQUIRED_FACT_UNSUPPORTED"
    REQUIRED_FACT_PRIVACY_BLOCKED = "REQUIRED_FACT_PRIVACY_BLOCKED"
    REQUIRED_FACT_DROPPED = "REQUIRED_FACT_DROPPED"
    EXIT_DRAIN_CAPPED = "EXIT_DRAIN_CAPPED"
    POSSIBLE_UNOBSERVED_TAIL = "POSSIBLE_UNOBSERVED_TAIL"
    SNAPSHOT_RATE_SUPPRESSED = "SNAPSHOT_RATE_SUPPRESSED"
    SNAPSHOT_CAPACITY_SUPPRESSED = "SNAPSHOT_CAPACITY_SUPPRESSED"
    SNAPSHOT_BUDGET_EXHAUSTED = "SNAPSHOT_BUDGET_EXHAUSTED"
    COLD_HANDOFF_FAILED = "COLD_HANDOFF_FAILED"
    BUILD_NOT_REGISTERED = "BUILD_NOT_REGISTERED"
    SIGNAL_ONLY_DIAGNOSTIC = "SIGNAL_ONLY_DIAGNOSTIC"


class AdmissionResult(StrEnum):
    SIGNAL_IGNORED_BY_POLICY = "signal_ignored_by_policy"
    TRIGGER_REQUESTED = "trigger_requested"
    TRIGGER_REJECTED_POLICY = "trigger_rejected_policy"
    SNAPSHOT_ADMITTED = "snapshot_admitted"
    SNAPSHOT_SUPPRESSED_RATE_LIMIT = "snapshot_suppressed_rate_limit"
    SNAPSHOT_SUPPRESSED_CAPACITY = "snapshot_suppressed_capacity"
    SNAPSHOT_ABORTED_BUDGET = "snapshot_aborted_budget"
    SNAPSHOT_HANDOFF_FAILED = "snapshot_handoff_failed"


@dataclass(frozen=True)
class CauseHypothesis:
    domain: CauseDomain
    basis: HypothesisBasis


@dataclass(frozen=True)
class ExitObservation:
    session_id: str
    exit_code: int | None
    signal_number: int | None
    stop_intent_matched: bool
    oom_events_delta: int = 0
    oom_attributable: bool = False


@dataclass(frozen=True)
class DetectionDecision:
    trigger_category: TriggerCategory
    classification: Classification
    admission_result: AdmissionResult
    reason_codes: tuple[DetectionReason, ...]
    cause_hypotheses: tuple[CauseHypothesis, ...]
    should_snapshot: bool


@dataclass(frozen=True)
class EvidenceCompletenessReport:
    profile_id: str
    profile_completeness: ProfileCompleteness
    replay_eligibility: ReplayEligibility
    required_statuses: dict[str, EvidenceStatus]
    exit_drain_status: ExitDrainStatus
    possible_unobserved_tail: bool
    sequence_gaps_detected: bool
    known_drops: bool
    reason_codes: tuple[DetectionReason, ...]
