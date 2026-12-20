"""Deterministic incident detection and exit classification (Doc 11 §§5-6, 11)."""

from __future__ import annotations

import signal

from btm.contracts.common import (
    CauseDomain,
    Classification,
    HypothesisBasis,
    TriggerCategory,
)
from btm.contracts.incidents import (
    AdmissionResult,
    CauseHypothesis,
    DetectionDecision,
    DetectionReason,
    ExitObservation,
)


def classify_exit(obs: ExitObservation) -> DetectionDecision:
    """Classify process exit from actual wait status and bound trusted stop intent (Doc 11 §11).

    Never infers OOM from SIGKILL alone without cgroup v2 `memory.events` evidence.
    """
    sig = obs.signal_number
    code = obs.exit_code

    if sig is not None:
        if sig == signal.SIGKILL:
            if obs.stop_intent_matched:
                return DetectionDecision(
                    trigger_category=TriggerCategory.PROCESS_EXPECTED_EXIT,
                    classification=Classification.EXPECTED,
                    admission_result=AdmissionResult.SIGNAL_IGNORED_BY_POLICY,
                    reason_codes=(DetectionReason.EXPECTED_BY_POLICY,),
                    cause_hypotheses=(),
                    should_snapshot=False,
                )
            hypotheses: list[CauseHypothesis] = []
            if obs.oom_events_delta > 0:
                hypotheses.append(
                    CauseHypothesis(
                        domain=CauseDomain.RESOURCE,
                        basis=(
                            HypothesisBasis.CORROBORATED
                            if obs.oom_attributable
                            else HypothesisBasis.WEAK
                        ),
                    )
                )
            else:
                hypotheses.append(
                    CauseHypothesis(domain=CauseDomain.UNKNOWN, basis=HypothesisBasis.WEAK)
                )
            return DetectionDecision(
                trigger_category=TriggerCategory.PROCESS_ABNORMAL_EXIT,
                classification=Classification.ACTIONABLE,
                admission_result=AdmissionResult.TRIGGER_REQUESTED,
                reason_codes=(DetectionReason.POSSIBLE_UNOBSERVED_TAIL,),
                cause_hypotheses=tuple(hypotheses),
                should_snapshot=True,
            )
        if sig == signal.SIGTERM:
            if obs.stop_intent_matched:
                return DetectionDecision(
                    trigger_category=TriggerCategory.PROCESS_EXPECTED_EXIT,
                    classification=Classification.EXPECTED,
                    admission_result=AdmissionResult.SIGNAL_IGNORED_BY_POLICY,
                    reason_codes=(DetectionReason.EXPECTED_BY_POLICY,),
                    cause_hypotheses=(),
                    should_snapshot=False,
                )
            return DetectionDecision(
                trigger_category=TriggerCategory.PROCESS_EXIT_AMBIGUOUS,
                classification=Classification.UNKNOWN,
                admission_result=AdmissionResult.SIGNAL_IGNORED_BY_POLICY,
                reason_codes=(DetectionReason.UNKNOWN_TRIGGER,),
                cause_hypotheses=(
                    CauseHypothesis(domain=CauseDomain.UNKNOWN, basis=HypothesisBasis.WEAK),
                ),
                should_snapshot=False,
            )
        return DetectionDecision(
            trigger_category=TriggerCategory.PROCESS_ABNORMAL_EXIT,
            classification=Classification.ACTIONABLE,
            admission_result=AdmissionResult.TRIGGER_REQUESTED,
            reason_codes=(DetectionReason.POSSIBLE_UNOBSERVED_TAIL,),
            cause_hypotheses=(
                CauseHypothesis(domain=CauseDomain.UNKNOWN, basis=HypothesisBasis.WEAK),
            ),
            should_snapshot=True,
        )

    if code == 0:
        return DetectionDecision(
            trigger_category=TriggerCategory.PROCESS_EXPECTED_EXIT,
            classification=Classification.EXPECTED,
            admission_result=AdmissionResult.SIGNAL_IGNORED_BY_POLICY,
            reason_codes=(DetectionReason.EXPECTED_BY_POLICY,),
            cause_hypotheses=(),
            should_snapshot=False,
        )

    return DetectionDecision(
        trigger_category=TriggerCategory.PROCESS_ABNORMAL_EXIT,
        classification=Classification.ACTIONABLE,
        admission_result=AdmissionResult.TRIGGER_REQUESTED,
        reason_codes=(DetectionReason.POSSIBLE_UNOBSERVED_TAIL,),
        cause_hypotheses=(
            CauseHypothesis(domain=CauseDomain.UNKNOWN, basis=HypothesisBasis.WEAK),
        ),
        should_snapshot=True,
    )


def classify_trigger(
    trigger: TriggerCategory,
    *,
    authorized: bool = True,
    operation_registered: bool = True,
    expected_by_policy: bool = False,
) -> DetectionDecision:
    """Apply deterministic Doc 11 §6.2 precedence table."""
    if not authorized:
        return DetectionDecision(
            trigger_category=trigger,
            classification=Classification.UNKNOWN,
            admission_result=AdmissionResult.TRIGGER_REJECTED_POLICY,
            reason_codes=(DetectionReason.SOURCE_NOT_AUTHORIZED,),
            cause_hypotheses=(),
            should_snapshot=False,
        )
    if expected_by_policy or trigger in (
        TriggerCategory.HTTP_EXPECTED_4XX,
        TriggerCategory.PROCESS_EXPECTED_EXIT,
    ):
        return DetectionDecision(
            trigger_category=trigger,
            classification=Classification.EXPECTED,
            admission_result=AdmissionResult.SIGNAL_IGNORED_BY_POLICY,
            reason_codes=(DetectionReason.EXPECTED_BY_POLICY,),
            cause_hypotheses=(),
            should_snapshot=False,
        )
    if not operation_registered and trigger in (
        TriggerCategory.EXCEPTION_UNHANDLED,
        TriggerCategory.HTTP_UNEXPECTED_5XX,
        TriggerCategory.DEPENDENCY_TIMEOUT,
    ):
        return DetectionDecision(
            trigger_category=trigger,
            classification=Classification.UNKNOWN,
            admission_result=AdmissionResult.TRIGGER_REJECTED_POLICY,
            reason_codes=(DetectionReason.OPERATION_NOT_REGISTERED,),
            cause_hypotheses=(),
            should_snapshot=False,
        )
    if trigger in (
        TriggerCategory.INVARIANT_VIOLATION,
        TriggerCategory.EXCEPTION_UNHANDLED,
        TriggerCategory.PROCESS_ABNORMAL_EXIT,
        TriggerCategory.HTTP_UNEXPECTED_5XX,
        TriggerCategory.DEPENDENCY_TIMEOUT,
        TriggerCategory.OPERATION_TIMEOUT,
    ):
        domain = (
            CauseDomain.DEPENDENCY
            if trigger == TriggerCategory.DEPENDENCY_TIMEOUT
            else CauseDomain.UNKNOWN
        )
        return DetectionDecision(
            trigger_category=trigger,
            classification=Classification.ACTIONABLE,
            admission_result=AdmissionResult.TRIGGER_REQUESTED,
            reason_codes=(),
            cause_hypotheses=(CauseHypothesis(domain=domain, basis=HypothesisBasis.WEAK),),
            should_snapshot=True,
        )
    return DetectionDecision(
        trigger_category=trigger,
        classification=Classification.UNKNOWN,
        admission_result=AdmissionResult.SIGNAL_IGNORED_BY_POLICY,
        reason_codes=(DetectionReason.SIGNAL_ONLY_DIAGNOSTIC,),
        cause_hypotheses=(),
        should_snapshot=False,
    )
