"""Failure normalization, trusted PredicateRegistry, 5/5 verification, and report mapping (Doc 16)."""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass
from typing import Any, Callable

from btm.contracts.common import (
    AppOutcome,
    CloudReportResult,
    EvidenceLevel,
    FailureKind,
    ReplayOutcome,
    VerificationMethod,
    format_utc_whole_second,
)
from btm.contracts.limits import (
    BUD_REP_04_FINAL_REPEAT_COUNT,
    MAX_REPLAY_REPORTS_PER_INCIDENT,
    REPLAY_REPORT_POST_MAX_BYTES,
)
from btm.contracts.replay import EvaluationResult, SafeFailure, VerificationRecord
from btm.errors import BudgetExceeded, IntegrityError, SafeErrorCode
from btm.reconstruction import BudgetLedger
from btm.strict_json import canonical_json_bytes

_LOCAL_TO_CLOUD_RESULT: dict[ReplayOutcome, CloudReportResult] = {
    ReplayOutcome.SAME_FAILURE_VERIFIED: CloudReportResult.SAME_FAILURE_VERIFIED,
    ReplayOutcome.SYMPTOM_MATCH: CloudReportResult.SYMPTOM_MATCH,
    ReplayOutcome.DIFFERENT_FAILURE: CloudReportResult.DIFFERENT_FAILURE,
    ReplayOutcome.FAILURE_NOT_REPRODUCED: CloudReportResult.FAILURE_NOT_REPRODUCED,
    ReplayOutcome.INCONCLUSIVE: CloudReportResult.INCONCLUSIVE,
    ReplayOutcome.BLOCKED_PRIVACY_POLICY: CloudReportResult.BLOCKED_PRIVACY_POLICY,
    ReplayOutcome.ENVIRONMENT_INCOMPLETE: CloudReportResult.ENVIRONMENT_INCOMPLETE,
    ReplayOutcome.UNSUPPORTED: CloudReportResult.REPLAY_UNSAFE_OR_UNSUPPORTED,
}
_ = MAX_REPLAY_REPORTS_PER_INCIDENT


@dataclass(frozen=True)
class RegisteredPredicate:
    predicate_id: str
    predicate_version: str
    app_id: str
    profile_id: str
    profile_version: str
    image_digest: str
    assessment_level: EvidenceLevel
    check_fn: Callable[[EvaluationResult, SafeFailure], bool]


class PredicateRegistry:
    """Trusted local/image registry of versioned failure-equivalence predicates."""

    def __init__(self) -> None:
        self._items: dict[tuple[str, str], RegisteredPredicate] = {}

    def register(self, predicate: RegisteredPredicate) -> None:
        self._items[(predicate.predicate_id, predicate.predicate_version)] = predicate

    def resolve(self, predicate_id: str, predicate_version: str) -> RegisteredPredicate | None:
        return self._items.get((predicate_id, predicate_version))


def _valid_failure(result: EvaluationResult) -> bool:
    return (
        result.execution_completed and result.app_invoked and result.reset_status == "clean"
        and result.app_outcome in (
            AppOutcome.APPLICATION_EXCEPTION, AppOutcome.REGISTERED_INVARIANT_FAILURE,
            AppOutcome.APPLICATION_PROCESS_TERMINATED,
        )
        and bool(result.exception_class_id)
    )


def matches_normalized_symptom(result: EvaluationResult, target: SafeFailure) -> bool:
    """Match normalized failure signature only (never raw str/repr/paths/timestamps)."""
    if not _valid_failure(result):
        return False
    if result.exception_class_id != target.exception_code:
        return False
    if target.phase and result.failure_phase_id != target.phase:
        return False
    if target.frame_ids and result.normalized_frame_ids != target.frame_ids:
        return False
    return True


def is_different_failure(result: EvaluationResult, target: SafeFailure) -> bool:
    if not _valid_failure(result):
        return False
    if result.exception_class_id is None:
        return False
    return not matches_normalized_symptom(result, target)


def verify_five_runs(
    *,
    candidate: dict[str, Any],
    target: SafeFailure,
    predicate: RegisteredPredicate,
    ledger: BudgetLedger,
    image_digest: str,
    run_on_persistent: Callable[[dict[str, Any]], EvaluationResult],
    run_on_fresh_worker: Callable[[dict[str, Any]], EvaluationResult],
    verified_at: dt.datetime | None = None,
    required_runs: int = BUD_REP_04_FINAL_REPEAT_COUNT,
) -> VerificationRecord:
    """Execute 5 final verification runs (incl. >=1 fresh worker) inside the shared ledger.

    Enforces Doc 16 §4.1: symptom-only predicates can NEVER promote to `same_failure_verified`.
    A 4/5 or fresh-worker mismatch ALWAYS yields `inconclusive`.
    """
    if required_runs != BUD_REP_04_FINAL_REPEAT_COUNT:
        raise ValueError("Verification requires exactly five final executions.")
    if predicate.assessment_level not in (
        EvidenceLevel.SYMPTOM, EvidenceLevel.REGISTERED_PREDICATE, EvidenceLevel.INDEPENDENT_ORACLE
    ):
        raise ValueError("Missing predicate evidence level.")
    now_dt = verified_at or dt.datetime.now(dt.timezone.utc)
    if predicate.image_digest != image_digest:
        return VerificationRecord(
            result=ReplayOutcome.INVALID,
            evidence_level=EvidenceLevel.NONE,
            verification_method=VerificationMethod.NO_VERIFICATION,
            attempts=ledger.executions_used,
            matching_runs=0,
            total_runs=0,
            elapsed_ms=ledger.elapsed_ms(),
            budget_exhausted=False,
            reset_validated=False,
            fresh_worker_used=False,
            predicate_id=predicate.predicate_id,
            predicate_version=predicate.predicate_version,
            image_digest=image_digest,
            verified_at=format_utc_whole_second(now_dt),
            reason_code=SafeErrorCode.BUILD_IDENTITY_UNVERIFIED.value,
            candidate=candidate,
        )

    matching = 0
    total = 0
    fresh_used = False
    fresh_matched = False
    reset_ok = True
    budget_exhausted = False
    saw_other = False

    for idx in range(required_runs):
        try:
            ledger.reserve_execution(purpose="final")
        except BudgetExceeded:
            budget_exhausted = True
            break
        started = ledger.elapsed_seconds()
        is_fresh = idx == required_runs - 1
        if is_fresh:
            fresh_used = True
            res = run_on_fresh_worker(candidate)
        else:
            res = run_on_persistent(candidate)
        total += 1
        if ledger.elapsed_seconds() - started >= ledger.limits.per_candidate_seconds:
            ledger.timeouts += 1
            budget_exhausted = True
            break
        if res.reset_status != "clean":
            reset_ok = False
        pred_ok = matches_normalized_symptom(res, target) and predicate.check_fn(res, target)
        if pred_ok:
            matching += 1
            if is_fresh:
                fresh_matched = True
        elif is_different_failure(res, target):
            saw_other = True

    # The last response can arrive after a timely dispatch.
    if ledger.elapsed_seconds() >= ledger.limits.max_wall_seconds:
        budget_exhausted = True
    if budget_exhausted or total < required_runs or matching < required_runs or not fresh_matched or not reset_ok:
        outcome = (
            ReplayOutcome.DIFFERENT_FAILURE
            if saw_other and matching == 0
            else ReplayOutcome.INCONCLUSIVE
        )
        level = EvidenceLevel.SYMPTOM if matching > 0 else EvidenceLevel.NONE
        method = (
            VerificationMethod.SYMPTOM_SIGNATURE_ONLY
            if predicate.assessment_level == EvidenceLevel.SYMPTOM
            else VerificationMethod.REGISTERED_PREDICATE
        )
        return VerificationRecord(
            result=outcome,
            evidence_level=level,
            verification_method=method,
            attempts=ledger.executions_used,
            matching_runs=matching,
            total_runs=total,
            elapsed_ms=ledger.elapsed_ms(),
            budget_exhausted=budget_exhausted,
            reset_validated=reset_ok,
            fresh_worker_used=fresh_used,
            predicate_id=predicate.predicate_id,
            predicate_version=predicate.predicate_version,
            image_digest=image_digest,
            verified_at=format_utc_whole_second(now_dt),
            reason_code=(
                SafeErrorCode.BUDGET_EXHAUSTED.value
                if budget_exhausted
                else SafeErrorCode.REPLAY_FAILED.value
            ),
            candidate=candidate,
        )

    # All 5/5 matched including fresh worker + clean reset!
    if predicate.assessment_level == EvidenceLevel.SYMPTOM:
        return VerificationRecord(
            result=ReplayOutcome.SYMPTOM_MATCH,
            evidence_level=EvidenceLevel.SYMPTOM,
            verification_method=VerificationMethod.SYMPTOM_SIGNATURE_ONLY,
            attempts=ledger.executions_used,
            matching_runs=matching,
            total_runs=total,
            elapsed_ms=ledger.elapsed_ms(),
            budget_exhausted=False,
            reset_validated=reset_ok,
            fresh_worker_used=fresh_used,
            predicate_id=predicate.predicate_id,
            predicate_version=predicate.predicate_version,
            image_digest=image_digest,
            verified_at=format_utc_whole_second(now_dt),
            reason_code=SafeErrorCode.OK.value,
            candidate=candidate,
        )

    return VerificationRecord(
        result=ReplayOutcome.SAME_FAILURE_VERIFIED,
        evidence_level=predicate.assessment_level,
        verification_method=VerificationMethod.REGISTERED_PREDICATE,
        attempts=ledger.executions_used,
        matching_runs=matching,
        total_runs=total,
        elapsed_ms=ledger.elapsed_ms(),
        budget_exhausted=False,
        reset_validated=reset_ok,
        fresh_worker_used=fresh_used,
        predicate_id=predicate.predicate_id,
        predicate_version=predicate.predicate_version,
        image_digest=image_digest,
        verified_at=format_utc_whole_second(now_dt),
        reason_code=SafeErrorCode.OK.value,
        candidate=candidate,
    )


def to_cloud_replay_report(
    record: VerificationRecord,
    *,
    replay_id: str,
    envelope_sha256: str,
) -> dict[str, Any]:
    """Convert Doc 16 local result to Doc 19 §9.4 cloud report DTO.

    Never sends `invalid` upstream. Never clamps `elapsed_ms` over 120,000 ms.
    Never attaches provenance flags (`verification_source`, `independently_verified_by_aws`).
    """
    if record.result == ReplayOutcome.INVALID:
        raise IntegrityError(
            SafeErrorCode.CAP_SCHEMA_INVALID,
            "Invalid replay result must stay local and cannot be reported upstream.",
        )
    if record.elapsed_ms > 120_000:
        raise IntegrityError(
            SafeErrorCode.BUDGET_EXHAUSTED,
            "Elapsed duration exceeds 120,000 ms report cap; never clamp overruns.",
        )
    if record.budget_exhausted and record.result == ReplayOutcome.FAILURE_NOT_REPRODUCED:
        cloud_result = CloudReportResult.BUDGET_EXHAUSTED
    else:
        cloud_result = _LOCAL_TO_CLOUD_RESULT[record.result]

    if record.evidence_level == EvidenceLevel.INDEPENDENT_ORACLE:
        method = VerificationMethod.REGISTERED_PREDICATE
    elif record.evidence_level == EvidenceLevel.REGISTERED_PREDICATE:
        method = VerificationMethod.REGISTERED_PREDICATE
    elif record.evidence_level == EvidenceLevel.SYMPTOM:
        method = VerificationMethod.SYMPTOM_SIGNATURE_ONLY
    elif record.result == ReplayOutcome.UNSUPPORTED:
        method = VerificationMethod.UNSUPPORTED
    else:
        method = VerificationMethod.NO_VERIFICATION

    payload = {
        "replay_id": replay_id,
        "envelope_sha256": envelope_sha256,
        "image_digest": record.image_digest,
        "result": cloud_result.value,
        "successful_runs": record.matching_runs,
        "total_runs": record.total_runs,
        "verification_method": method.value,
        "duration_ms": record.elapsed_ms,
    }
    raw = canonical_json_bytes(payload)
    if len(raw) > REPLAY_REPORT_POST_MAX_BYTES:
        raise IntegrityError(SafeErrorCode.CAP_TOO_LARGE, "Cloud replay report exceeds 8 KiB.")
    return payload


def make_safe_failure(failure_obj: dict[str, Any]) -> SafeFailure:
    return SafeFailure(
        kind=FailureKind(failure_obj["kind"]),
        operation_id=int(failure_obj["operation_id"]),
        exception_code=str(failure_obj["exception_code"]),
        phase=str(failure_obj["phase"]),
        frame_ids=tuple(int(x) for x in failure_obj["frame_ids"]),
    )
