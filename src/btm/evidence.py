"""Incident evidence correlation, completeness reporting, and capsule compilation (Doc 11 §8-10)."""

from __future__ import annotations

import datetime as dt
import uuid
from typing import Any

from btm.contracts.builds import BuildRecord
from btm.contracts.common import (
    ISOLATION_RESTRICTED_CONTAINER,
    PLATFORM_LINUX_AMD64,
    CompletenessStatus,
    EventType,
    EvidenceStatus,
    FailureKind,
    format_utc_whole_second,
)
from btm.contracts.events import ParameterDictionary
from btm.contracts.incidents import DetectionReason
from btm.recorder import RingSnapshot


def compile_unsigned_evidence_capsule(
    *,
    snapshot: RingSnapshot,
    build: BuildRecord,
    failure_kind: FailureKind,
    operation_id: int,
    exception_code: str,
    phase: str = "handler",
    frame_ids: tuple[int, ...] = (),
    incident_id: str | None = None,
    capsule_id: str | None = None,
    created_at: dt.datetime | None = None,
    requires_state_fixture: bool = False,
    requires_dependency_mocks: bool = False,
    srpd: ParameterDictionary | None = None,
    dependency_param_id: int | None = None,
    state_param_ids: frozenset[int] | None = None,
    input_param_ids: frozenset[int] | None = None,
    env_param_ids: frozenset[int] | None = None,
) -> tuple[dict[str, Any], tuple[DetectionReason, ...]]:
    """Build an unsigned Doc 13 evidence capsule dictionary from an immutable RingSnapshot.

    When ``srpd`` is supplied, parameter routing into input/state/environment/dependency_calls
    is derived dynamically from each parameter's ``privacy_category`` so ANY enrolled app
    and ANY parameter numbering works without hardcoding demo IDs.
    """
    now_dt = created_at or dt.datetime.now(dt.timezone.utc)
    if srpd is not None:
        in_ids = (
            input_param_ids
            if input_param_ids is not None
            else frozenset(
                pid
                for pid, p in srpd.parameters.items()
                if p.privacy_category in ("structural", "public_enum")
            )
        )
        st_ids = (
            state_param_ids
            if state_param_ids is not None
            else frozenset(
                pid for pid, p in srpd.parameters.items() if p.privacy_category == "state_fact"
            )
        )
        en_ids = (
            env_param_ids
            if env_param_ids is not None
            else frozenset(
                pid
                for pid, p in srpd.parameters.items()
                if p.privacy_category == "health_aggregate"
            )
        )
        dep_ids = (
            frozenset({dependency_param_id})
            if dependency_param_id is not None
            else frozenset(
                pid
                for pid, p in srpd.parameters.items()
                if p.privacy_category == "dependency_status"
            )
        )
    else:
        in_ids = input_param_ids if input_param_ids is not None else frozenset({4, 6, 9})
        st_ids = state_param_ids if state_param_ids is not None else frozenset({10, 11})
        en_ids = env_param_ids if env_param_ids is not None else frozenset()
        dep_ids = frozenset({dependency_param_id if dependency_param_id is not None else 8})

    reasons: list[DetectionReason] = []
    if snapshot.drain_capped:
        reasons.append(DetectionReason.EXIT_DRAIN_CAPPED)
    if snapshot.possible_unobserved_tail:
        reasons.append(DetectionReason.POSSIBLE_UNOBSERVED_TAIL)

    observations: list[dict[str, Any]] = []
    input_feats: dict[int, list[int]] = {}
    state_feats: dict[int, list[int]] = {}
    env_feats: dict[int, list[int]] = {}
    dep_calls: list[dict[str, Any]] = []
    dep_ordinal = 1
    saw_failure = False

    for rec in snapshot.records:
        u = rec.unit
        age_ms = min(60_000, max(0, (snapshot.cutoff_ns - rec.receipt_ns) // 1_000_000))
        feat_list = [[t.parameter_id, int(t.status), t.code] for t in u.p]
        observations.append(
            {
                "event_type": int(u.e),
                "producer_id": u.u,
                "source_epoch": rec.session_epoch,
                "sequence": str(u.q),
                "correlation_id": u.c,
                "operation_id": u.o,
                "age_ms": age_ms,
                "features": feat_list,
            }
        )
        if u.e == EventType.FAILURE:
            saw_failure = True
        for t in u.p:
            tup = [t.parameter_id, int(t.status), t.code]
            if u.e == EventType.DEP_RESULT and t.parameter_id in dep_ids:
                dep_calls.append(
                    {
                        "dependency_id": t.parameter_id,
                        "ordinal": dep_ordinal,
                        "outcome_code": t.code,
                        "retry_code": 0,
                        "duration_code": 0,
                    }
                )
                dep_ordinal += 1
            elif u.e == EventType.STATE_FACT or t.parameter_id in st_ids:
                state_feats[t.parameter_id] = tup
            elif t.parameter_id in en_ids:
                env_feats[t.parameter_id] = tup
            elif t.parameter_id in in_ids:
                input_feats[t.parameter_id] = tup

    required: list[dict[str, str]] = [
        {
            "ref": "input",
            "status": (
                EvidenceStatus.OBSERVED.value if input_feats else EvidenceStatus.MISSING.value
            ),
        },
        {
            "ref": "failure",
            "status": (
                EvidenceStatus.OBSERVED.value
                if saw_failure or failure_kind == FailureKind.PROCESS_EXIT
                else EvidenceStatus.MISSING.value
            ),
        },
    ]
    if requires_dependency_mocks:
        required.append(
            {
                "ref": "dependency_calls",
                "status": (
                    EvidenceStatus.OBSERVED.value if dep_calls else EvidenceStatus.MISSING.value
                ),
            }
        )
    if requires_state_fixture:
        required.append(
            {
                "ref": "state",
                "status": (
                    EvidenceStatus.OBSERVED.value if state_feats else EvidenceStatus.MISSING.value
                ),
            }
        )

    all_observed = all(r["status"] == EvidenceStatus.OBSERVED.value for r in required)
    if not all_observed:
        reasons.append(DetectionReason.REQUIRED_FACT_MISSING)
    if snapshot.sequence_gaps_detected or snapshot.known_drops or snapshot.truncated_by_budget:
        comp_status = CompletenessStatus.PARTIAL
    elif failure_kind == FailureKind.PROCESS_EXIT:
        comp_status = CompletenessStatus.DIAGNOSTIC_ONLY
    elif all_observed:
        comp_status = CompletenessStatus.COMPLETE
    else:
        comp_status = CompletenessStatus.PARTIAL

    capsule: dict[str, Any] = {
        "schema_version": "1.0",
        "artifact_kind": "evidence",
        "incident_id": incident_id or str(uuid.uuid4()),
        "capsule_id": capsule_id or str(uuid.uuid4()),
        "created_at": format_utc_whole_second(now_dt),
        "build": {
            "app_id": build.app_id,
            "image_digest": build.image_manifest_digest,
            "platform": PLATFORM_LINUX_AMD64,
            "policy_version": build.policy_version,
            "dictionary_id": build.dictionary_id,
            "dictionary_sha256": build.dictionary_sha256,
            "profile_id": build.profile_id,
            "profile_version": build.profile_version,
        },
        "failure": {
            "kind": failure_kind.value,
            "operation_id": operation_id,
            "exception_code": exception_code,
            "phase": phase,
            "frame_ids": list(frame_ids[:8]),
        },
        "observations": observations,
        "features": {
            "input": [input_feats[k] for k in sorted(input_feats)],
            "state": [state_feats[k] for k in sorted(state_feats)],
            "environment": [env_feats[k] for k in sorted(env_feats)],
            "dependency_calls": dep_calls[:128],
        },
        "completeness": {
            "status": comp_status.value,
            "required": required,
            "sequence_gaps_detected": snapshot.sequence_gaps_detected,
            "known_drops": snapshot.known_drops,
        },
        "replay_requirements": {
            "profile_id": build.profile_id,
            "requires_state_fixture": requires_state_fixture,
            "requires_dependency_mocks": requires_dependency_mocks,
            "isolation_class": ISOLATION_RESTRICTED_CONTAINER,
        },
    }
    return capsule, tuple(reasons)
