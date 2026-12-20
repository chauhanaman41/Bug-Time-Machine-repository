"""Process supervisor managing stop intents, wait status, and exit drain (Doc 08 §9, Doc 11 §11)."""

from __future__ import annotations

import secrets
import signal
import subprocess
import time
from dataclasses import dataclass

from btm.contracts.incidents import DetectionDecision, ExitObservation
from btm.detection import classify_exit
from btm.ipc import PeerCredentials, UnixDatagramReceiver
from btm.recorder import BoundedRingRecorder, RingSnapshot


@dataclass(frozen=True)
class StopIntent:
    session_id: str
    pid: int
    signal_number: int
    expires_monotonic_ns: int
    token: str


class ProcessSupervisor:
    """Supervises an enrolled child process with trusted host-side stop intents."""

    def __init__(self, session_id: str) -> None:
        self.session_id = session_id
        self._stop_intent: StopIntent | None = None

    def issue_stop_intent(
        self,
        proc: subprocess.Popen[bytes],
        *,
        sig: int = signal.SIGTERM,
        ttl_seconds: float = 10.0,
    ) -> StopIntent:
        intent = StopIntent(
            session_id=self.session_id,
            pid=proc.pid,
            signal_number=int(sig),
            expires_monotonic_ns=time.monotonic_ns() + int(ttl_seconds * 1_000_000_000),
            token=secrets.token_hex(16),
        )
        self._stop_intent = intent
        return intent

    def stop_gracefully(
        self,
        proc: subprocess.Popen[bytes],
        *,
        timeout_seconds: float = 5.0,
    ) -> int:
        self.issue_stop_intent(proc, sig=signal.SIGTERM, ttl_seconds=timeout_seconds + 2.0)
        proc.send_signal(signal.SIGTERM)
        try:
            return proc.wait(timeout=timeout_seconds)
        except subprocess.TimeoutExpired:
            self.issue_stop_intent(proc, sig=signal.SIGKILL, ttl_seconds=5.0)
            proc.kill()
            return proc.wait(timeout=5.0)

    def _matches_stop_intent(self, pid: int, sig: int | None) -> bool:
        intent = self._stop_intent
        if intent is None or sig is None:
            return False
        if intent.session_id != self.session_id or intent.pid != pid:
            return False
        if intent.signal_number != int(sig):
            return False
        return time.monotonic_ns() <= intent.expires_monotonic_ns

    def observe_exit(
        self,
        proc: subprocess.Popen[bytes],
        *,
        oom_events_delta: int = 0,
        oom_attributable: bool = False,
    ) -> tuple[ExitObservation, DetectionDecision]:
        """Decode real wait status (`returncode < 0` => `-signal` on POSIX)."""
        rc = proc.wait()
        if rc < 0:
            sig: int | None = -rc
            exit_code: int | None = None
        else:
            sig = None
            exit_code = rc
        obs = ExitObservation(
            session_id=self.session_id,
            exit_code=exit_code,
            signal_number=sig,
            stop_intent_matched=self._matches_stop_intent(proc.pid, sig),
            oom_events_delta=oom_events_delta,
            oom_attributable=oom_attributable,
        )
        return obs, classify_exit(obs)

    def handle_exit_with_drain(
        self,
        proc: subprocess.Popen[bytes],
        *,
        receiver: UnixDatagramReceiver,
        recorder: BoundedRingRecorder,
        credentials: PeerCredentials,
        session_epoch: str,
        oom_events_delta: int = 0,
    ) -> tuple[ExitObservation, DetectionDecision, RingSnapshot | None]:
        obs, decision = self.observe_exit(proc, oom_events_delta=oom_events_delta)
        _processed, capped = recorder.drain_on_exit(receiver, credentials)
        snapshot: RingSnapshot | None = None
        if decision.should_snapshot:
            snapshot = recorder.capture_snapshot(
                session_epoch=session_epoch,
                process_only=True,
                drain_capped=capped,
                possible_unobserved_tail=True,
            )
        return obs, decision, snapshot
