"""Enrolled single-emitter BTM SDK client (Doc 10 §§5-9)."""

from __future__ import annotations

import contextvars
import os
import secrets
import time
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import Any

from btm.codec import encode_event_json
from btm.contracts.common import EventType, FeatureStatus, SDKReason
from btm.contracts.events import EventUnit, FeatureTuple, ParameterDictionary
from btm.contracts.limits import EP_L01_MAX_FEATURES_PER_UNIT, EP_L02_MAX_UNITS_PER_OBSERVATION
from btm.contracts.policy import PrivacyPolicy
from btm.errors import BTMError
from btm.extraction import CompiledOperationPlan, compile_operation_plan, project_model
from btm.ipc import UnixDatagramSender
from btm.privacy import validate_policy_binding

_CURRENT_CORRELATION_ID: contextvars.ContextVar[str | None] = contextvars.ContextVar(
    "btm_correlation_id", default=None
)
_ZERO_CORR = "0" * 32


class SenderState(StrEnum):
    UNINSTALLED = "UNINSTALLED"
    INSTALLED = "INSTALLED"
    ACTIVE = "ACTIVE"
    DEGRADED = "DEGRADED"
    INACTIVE = "INACTIVE"
    STOPPED = "STOPPED"


@dataclass(frozen=True)
class ObservationResult:
    attempted_units: int
    sent_units: int
    dropped_units: int
    reason: SDKReason


@dataclass(frozen=True)
class EnrollmentConfig:
    app_id: str
    image_digest: str
    policy: PrivacyPolicy
    srpd: ParameterDictionary
    producer_id: int
    session_epoch: str
    socket_path: str | Path | None
    replay_mode: bool = False
    exception_map: dict[type[BaseException], int] | None = None
    operation_models: dict[int, type[Any]] | None = None


class BTMSDKClient:
    """Bounded, non-blocking, single-emitter source instrumentation client."""

    def __init__(self, config: EnrollmentConfig) -> None:
        validate_policy_binding(config.policy, config.srpd)
        self.config = config
        self._owner_pid = os.getpid()
        self._sequence = 1
        self._sender: UnixDatagramSender | None = None
        self._plans: dict[int, CompiledOperationPlan] = {}
        self.state = SenderState.INSTALLED
        self.dropped_units = 0
        self.sent_units = 0
        self.attempted_units = 0
        self._exception_map: dict[type[BaseException], int] = dict(config.exception_map or {})

        if config.operation_models:
            for op_id, model_cls in config.operation_models.items():
                self._plans[op_id] = compile_operation_plan(
                    operation_id=op_id,
                    model_class=model_cls,
                    policy=config.policy,
                    srpd=config.srpd,
                )

        if config.replay_mode or config.socket_path is None:
            self.state = SenderState.INACTIVE
            return

        sender = UnixDatagramSender(config.socket_path)
        try:
            sender.connect()
        except OSError:
            self.state = SenderState.DEGRADED
            self._sender = None
        else:
            self._sender = sender
            self.state = SenderState.ACTIVE

    def start_operation(self) -> tuple[str, contextvars.Token[str | None]]:
        corr = secrets.token_hex(16)
        token = _CURRENT_CORRELATION_ID.set(corr)
        return corr, token

    def end_operation_context(self, token: contextvars.Token[str | None]) -> None:
        _CURRENT_CORRELATION_ID.reset(token)

    def current_correlation_id(self) -> str:
        return _CURRENT_CORRELATION_ID.get() or _ZERO_CORR

    def _check_process_identity(self) -> bool:
        if os.getpid() != self._owner_pid:
            if self._sender is not None:
                self._sender.disable_on_fork()
                self._sender = None
            self.state = SenderState.STOPPED
            return False
        return True

    def _emit_features(
        self,
        *,
        event_type: EventType,
        operation_id: int,
        features: tuple[FeatureTuple, ...],
        incomplete: bool = False,
        correlation_id: str | None = None,
    ) -> ObservationResult:
        if not self._check_process_identity():
            return ObservationResult(0, 0, 0, SDKReason.SESSION_MISMATCH)
        if self.state in (SenderState.INACTIVE, SenderState.STOPPED):
            return ObservationResult(0, 0, 0, SDKReason.INACTIVE)
        if operation_id != 0 and operation_id not in self.config.policy.operations:
            return ObservationResult(0, 0, 0, SDKReason.UNREGISTERED_OPERATION)

        corr = correlation_id or self.current_correlation_id()
        sorted_feats = features if len(features)<2 else tuple(sorted(features, key=lambda t: t.parameter_id))
        if len(sorted_feats) > EP_L01_MAX_FEATURES_PER_UNIT * EP_L02_MAX_UNITS_PER_OBSERVATION:
            return ObservationResult(0, 0, 0, SDKReason.EXTRACTION_LIMIT)

        # Partition into units of <= 8 tuples (Doc 09 §6).
        chunks: list[tuple[FeatureTuple, ...]] = []
        if len(sorted_feats) <= EP_L01_MAX_FEATURES_PER_UNIT:
            chunks.append(sorted_feats)
        else:
            for offset in range(0, len(sorted_feats), EP_L01_MAX_FEATURES_PER_UNIT):
                chunks.append(sorted_feats[offset : offset + EP_L01_MAX_FEATURES_PER_UNIT])
        n_units = len(chunks)
        if n_units > EP_L02_MAX_UNITS_PER_OBSERVATION:
            return ObservationResult(0, 0, 0, SDKReason.EXTRACTION_LIMIT)

        # Reserve attempted sequence range BEFORE encoding/sending (Doc 10 §8.4).
        start_q = self._sequence
        self._sequence += n_units
        self.attempted_units += n_units
        now_ns = time.monotonic_ns()
        flags = 1 if incomplete else 0

        if self._sender is None or self.state != SenderState.ACTIVE:
            self.dropped_units += n_units
            return ObservationResult(n_units, 0, n_units, SDKReason.SOCKET_UNAVAILABLE)

        sent = 0
        dropped = 0
        last_reason = SDKReason.OK
        for idx, chunk in enumerate(chunks):
            unit = EventUnit(
                v=1,
                e=event_type,
                f=flags,
                u=self.config.producer_id,
                q=start_q + idx,
                t=now_ns,
                c=corr,
                o=operation_id,
                s=self.config.srpd.schema_slot,
                i=idx,
                n=n_units,
                p=chunk,
            )
            try:
                encoded = encode_event_json(unit)
            except BTMError:
                dropped += 1
                last_reason = SDKReason.ENCODER_FAILURE
                continue
            ok, send_reason = self._sender.try_send(encoded)
            if ok:
                sent += 1
            else:
                dropped += 1
                last_reason = (
                    SDKReason.WOULD_BLOCK
                    if send_reason == "would_block"
                    else SDKReason.SOCKET_UNAVAILABLE
                )
        self.sent_units += sent
        self.dropped_units += dropped
        return ObservationResult(n_units, sent, dropped, last_reason)

    def capture_validated(self, *, operation_id: int, model: Any) -> ObservationResult:
        """Explicit post-validation capture hook reading only approved __dict__ fields."""
        plan = self._plans.get(operation_id)
        if plan is None:
            return ObservationResult(0, 0, 0, SDKReason.UNREGISTERED_OPERATION)
        if self.state in (SenderState.INACTIVE, SenderState.STOPPED):
            return ObservationResult(0, 0, 0, SDKReason.INACTIVE)
        try:
            projected = project_model(plan, model)
        except BTMError:
            return ObservationResult(0, 0, 0, SDKReason.PRIVACY_DENIED)
        tuples = tuple(
            FeatureTuple(parameter_id=f.parameter_id, status=f.status, code=f.code)
            for f in projected.features
        )
        return self._emit_features(
            event_type=EventType.OP_START,
            operation_id=operation_id,
            features=tuples,
            incomplete=projected.incomplete,
        )

    def record_dependency(
        self,
        *,
        operation_id: int,
        parameter_id: int,
        outcome_code: int,
    ) -> ObservationResult:
        """Record a finite registered dependency outcome (no URLs, bodies, or headers)."""
        if operation_id not in self.config.policy.operations:
            return ObservationResult(0, 0, 0, SDKReason.UNREGISTERED_OPERATION)
        pdef = self.config.srpd.parameters.get(parameter_id)
        if pdef is None or outcome_code not in pdef.codes:
            return ObservationResult(0, 0, 0, SDKReason.PRIVACY_DENIED)
        return self._emit_features(
            event_type=EventType.DEP_RESULT,
            operation_id=operation_id,
            features=(FeatureTuple(parameter_id, FeatureStatus.OBSERVED, outcome_code),),
        )

    def record_state_fact(
        self,
        *,
        operation_id: int,
        facts: tuple[tuple[int, int], ...],
    ) -> ObservationResult:
        """Record finite synthetic-state facts (existence/nullness only)."""
        if operation_id not in self.config.policy.operations:
            return ObservationResult(0, 0, 0, SDKReason.UNREGISTERED_OPERATION)
        tuples: list[FeatureTuple] = []
        for param_id, code in facts:
            pdef = self.config.srpd.parameters.get(param_id)
            if pdef is None or code not in pdef.codes:
                return ObservationResult(0, 0, 0, SDKReason.PRIVACY_DENIED)
            tuples.append(FeatureTuple(param_id, FeatureStatus.OBSERVED, code))
        op_pol = self.config.policy.operations[operation_id]
        if frozenset(t.parameter_id for t in tuples) not in op_pol.allowed_feature_sets:
            return ObservationResult(0, 0, 0, SDKReason.PRIVACY_DENIED)
        return self._emit_features(
            event_type=EventType.STATE_FACT,
            operation_id=operation_id,
            features=tuple(tuples),
        )

    def record_failure(
        self,
        *,
        operation_id: int,
        exc: BaseException,
        exception_param_id: int | None = None,
    ) -> ObservationResult:
        """Record exception strictly by class identity (never str/repr/args/traceback).

        Unknown/novel exception classes map safely to code 0 (`unknown_exception`) so
        unexpected bug classes are preserved rather than silently dropped.
        """
        pid = exception_param_id
        if pid is None:
            pid = next(
                (
                    p_id
                    for p_id, pdef in self.config.srpd.parameters.items()
                    if pdef.privacy_category == "metadata_static" and pdef.semantic_type == "enum_code"
                ),
                5,
            )
        code = self._exception_map.get(type(exc), 0)
        pdef = self.config.srpd.parameters.get(pid)
        if pdef is None or code not in pdef.codes:
            return ObservationResult(0, 0, 0, SDKReason.PRIVACY_DENIED)
        return self._emit_features(
            event_type=EventType.FAILURE,
            operation_id=operation_id,
            features=(FeatureTuple(pid, FeatureStatus.OBSERVED, code),),
        )

    def record_invariant_violation(
        self,
        *,
        operation_id: int,
        parameter_id: int,
        invariant_code: int,
    ) -> ObservationResult:
        """Record a registered domain invariant violation (any app-defined predicate)."""
        if operation_id not in self.config.policy.operations:
            return ObservationResult(0, 0, 0, SDKReason.UNREGISTERED_OPERATION)
        pdef = self.config.srpd.parameters.get(parameter_id)
        if pdef is None or invariant_code not in pdef.codes:
            return ObservationResult(0, 0, 0, SDKReason.PRIVACY_DENIED)
        return self._emit_features(
            event_type=EventType.FAILURE,
            operation_id=operation_id,
            features=(FeatureTuple(parameter_id, FeatureStatus.OBSERVED, invariant_code),),
        )

    def record_resource_sample(
        self,
        *,
        parameter_id: int,
        bucket_code: int,
    ) -> ObservationResult:
        """Emit process-level coarse resource bucket sample (o=0, zero correlation ID)."""
        pdef = self.config.srpd.parameters.get(parameter_id)
        if pdef is None or bucket_code not in pdef.codes:
            return ObservationResult(0, 0, 0, SDKReason.PRIVACY_DENIED)
        return self._emit_features(
            event_type=EventType.RESOURCE,
            operation_id=0,
            features=(FeatureTuple(parameter_id, FeatureStatus.OBSERVED, bucket_code),),
            correlation_id=_ZERO_CORR,
        )

    def record_op_end(self, *, operation_id: int) -> ObservationResult:
        return self._emit_features(
            event_type=EventType.OP_END,
            operation_id=operation_id,
            features=(),
        )

    def record_expected_rejection(self, *, operation_id: int) -> ObservationResult:
        return self._emit_features(
            event_type=EventType.EXPECTED_REJECTION,
            operation_id=operation_id,
            features=(),
        )

    def close(self) -> None:
        if self._sender is not None:
            self._sender.close()
            self._sender = None
        self.state = SenderState.STOPPED
