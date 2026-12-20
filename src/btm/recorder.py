"""Independent bounded ring recorder, token bucket, and exit drain (Doc 08 §§6-9)."""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from btm.codec import decode_event_json
from btm.contracts.common import EventType
from btm.contracts.events import EventUnit, ParameterDictionary
from btm.contracts.limits import (
    FR_L01_HISTORY_NS,
    FR_L02_RING_CAPACITY,
    FR_L03_RING_MAX_BYTES,
    FR_L04_JSON_DATAGRAM_MAX_BYTES,
    FR_L06_MAX_PRODUCERS_PER_SESSION,
    FR_L07_RECEIVE_DISPATCH_BATCH,
    FR_L09_EXIT_DRAIN_MAX_DATAGRAMS,
    FR_L09_EXIT_DRAIN_MAX_MS,
    FR_L10_MAX_SNAPSHOT_JOBS,
    FR_L11_SNAPSHOT_MAX_BYTES,
    FR_L11_SNAPSHOT_MAX_RECORDS,
    FR_L12_SCAN_CHECK_INTERVAL,
    FR_L12_SCAN_MAX_SLOTS,
    FR_L12_SCAN_SOFT_DEADLINE_MS,
    FR_L13_ADMISSION_BURST,
    FR_L13_ADMISSION_RATE_PER_SEC,
)
from btm.contracts.policy import PrivacyPolicy
from btm.errors import BTMError
from btm.ipc import PeerCredentials, UnixDatagramReceiver
from btm.privacy import validate_event_gate_1b


@dataclass(frozen=True)
class EnrolledProducer:
    producer_id: int
    session_epoch: str
    pid: int
    uid: int
    gid: int
    draining: bool = False


@dataclass(frozen=True)
class SlotMeta:
    arrival_seq: int
    receipt_ns: int
    encoded_size: int
    producer_id: int
    session_epoch: str
    unit: EventUnit


@dataclass
class RecorderCounters:
    accepted: int = 0
    evicted_age: int = 0
    evicted_capacity: int = 0
    sequence_gaps: int = 0
    duplicate_sequences: int = 0
    invalid_length: int = 0
    invalid_version: int = 0
    unknown_sender: int = 0
    schema_rejected: int = 0
    policy_rejected: int = 0
    snapshot_admitted: int = 0
    snapshot_rate_suppressed: int = 0
    snapshot_capacity_suppressed: int = 0
    snapshot_aborted_budget: int = 0


@dataclass(frozen=True)
class RingSnapshot:
    boundary_seq: int
    cutoff_ns: int
    records: tuple[SlotMeta, ...]
    sequence_gaps_detected: bool
    known_drops: bool
    truncated_by_budget: bool
    drain_capped: bool = False
    possible_unobserved_tail: bool = False


@dataclass
class _TokenBucket:
    rate: float = FR_L13_ADMISSION_RATE_PER_SEC
    burst: float = float(FR_L13_ADMISSION_BURST)
    tokens: float = float(FR_L13_ADMISSION_BURST)
    last_ns: int = field(default_factory=time.monotonic_ns)

    def try_consume(self, now_ns: int) -> bool:
        elapsed_sec = max(0.0, (now_ns - self.last_ns) / 1_000_000_000.0)
        self.last_ns = now_ns
        self.tokens = min(self.burst, self.tokens + elapsed_sec * self.rate)
        if self.tokens >= 1.0:
            self.tokens -= 1.0
            return True
        return False


class BoundedRingRecorder:
    """Single-owner ring with bounded metadata and on-demand payload storage."""
    @classmethod
    def for_host(
        cls,
        *,
        policy: PrivacyPolicy,
        srpd: ParameterDictionary,
        cgroup: Path = Path("/sys/fs/cgroup"),
    ) -> BoundedRingRecorder:
        """Reserve at most 1/8 of visible free cgroup memory at an estimated 4 KiB per slot."""
        capacity = FR_L02_RING_CAPACITY
        try:
            maximum = (cgroup / "memory.max").read_text().strip()
            if maximum != "max":
                available = int(maximum) - int((cgroup / "memory.current").read_text())
                capacity = min(capacity, max(1, available // (8 * 4096)))
        except (OSError, ValueError):
            capacity = min(capacity, 4096)
        return cls(policy=policy, srpd=srpd, capacity=capacity)

    def __init__(
        self,
        *,
        policy: PrivacyPolicy,
        srpd: ParameterDictionary,
        capacity: int = FR_L02_RING_CAPACITY,
        max_ring_bytes: int = FR_L03_RING_MAX_BYTES,
        slot_size: int = FR_L04_JSON_DATAGRAM_MAX_BYTES,
        history_ns: int = FR_L01_HISTORY_NS,
    ) -> None:
        if capacity <= 0 or capacity > FR_L02_RING_CAPACITY:
            raise ValueError("Invalid ring capacity.")
        if max_ring_bytes <= 0 or max_ring_bytes > FR_L03_RING_MAX_BYTES:
            raise ValueError("Invalid ring byte ceiling.")
        self.policy = policy
        self.srpd = srpd
        self.capacity = capacity
        self.max_ring_bytes = max_ring_bytes
        self.slot_size = slot_size
        self.history_ns = history_ns

        if not 0 < slot_size <= FR_L04_JSON_DATAGRAM_MAX_BYTES:
            raise ValueError("Invalid slot size.")
        self._raw_slots: list[bytearray] = [bytearray() for _ in range(capacity)]
        self._batch = 16
        self._quiet_polls = 0
        self._slot_meta: list[SlotMeta | None] = [None] * capacity
        self._head = 0
        self._count = 0
        self._encoded_bytes = 0
        self._next_arrival_seq = 1
        self._last_producer_q: dict[int, int] = {}
        self._producers: dict[tuple[int, int, int], EnrolledProducer] = {}
        self._bucket = _TokenBucket()
        self._active_snapshots = 0
        self.counters = RecorderCounters()

    @property
    def count(self) -> int:
        return self._count

    @property
    def encoded_bytes(self) -> int:
        return self._encoded_bytes

    @property
    def last_arrival_seq(self) -> int:
        return self._next_arrival_seq - 1

    def enroll_producer(self, producer: EnrolledProducer) -> None:
        if len(self._producers) >= FR_L06_MAX_PRODUCERS_PER_SESSION:
            raise ValueError("Maximum enrolled producers exceeded (FR-L06).")
        key = (producer.pid, producer.uid, producer.gid)
        self._producers[key] = producer

    def mark_producer_draining(self, pid: int, uid: int, gid: int) -> None:
        key = (pid, uid, gid)
        existing = self._producers.get(key)
        if existing is not None:
            self._producers[key] = EnrolledProducer(
                producer_id=existing.producer_id,
                session_epoch=existing.session_epoch,
                pid=existing.pid,
                uid=existing.uid,
                gid=existing.gid,
                draining=True,
            )

    def retire_producer(self, pid: int, uid: int, gid: int) -> None:
        self._producers.pop((pid, uid, gid), None)

    def _invalidate_oldest(self) -> SlotMeta:
        meta = self._slot_meta[self._head]
        assert meta is not None
        # Zero-fill evicted slot to avoid stale byte retention.
        buf = self._raw_slots[self._head]
        buf[:] = bytes(meta.encoded_size)
        buf.clear()
        self._slot_meta[self._head] = None
        self._encoded_bytes -= meta.encoded_size
        self._head = (self._head + 1) % self.capacity
        self._count -= 1
        return meta

    def _expire_oldest(self, now_ns: int) -> None:
        while self._count > 0:
            oldest = self._slot_meta[self._head]
            assert oldest is not None
            if now_ns - oldest.receipt_ns > self.history_ns:
                self._invalidate_oldest()
                self.counters.evicted_age += 1
            else:
                break

    def ingest_datagram(
        self,
        raw: bytes,
        credentials: PeerCredentials,
        *,
        now_ns: int | None = None,
    ) -> bool:
        """Authenticate sender, validate Gate 1B, and append into the bounded ring."""
        producer = self._producers.get((credentials.pid, credentials.uid, credentials.gid))
        if producer is None:
            self.counters.unknown_sender += 1
            return False
        if len(raw) > self.slot_size or len(raw) > self.max_ring_bytes:
            self.counters.invalid_length += 1
            return False
        try:
            unit = decode_event_json(raw)
        except BTMError:
            self.counters.schema_rejected += 1
            return False
        if unit.u != producer.producer_id:
            self.counters.unknown_sender += 1
            return False
        try:
            validate_event_gate_1b(unit, self.policy, self.srpd)
        except BTMError:
            self.counters.policy_rejected += 1
            return False

        ts_ns = time.monotonic_ns() if now_ns is None else now_ns
        prev_q = self._last_producer_q.get(producer.producer_id, 0)
        if unit.q <= prev_q:
            self.counters.duplicate_sequences += 1
        elif prev_q > 0 and unit.q > prev_q + 1:
            self.counters.sequence_gaps += unit.q - prev_q - 1
        if unit.q > prev_q:
            self._last_producer_q[producer.producer_id] = unit.q

        self._expire_oldest(ts_ns)
        while self._count == self.capacity or self._encoded_bytes + len(raw) > self.max_ring_bytes:
            self._invalidate_oldest()
            self.counters.evicted_capacity += 1

        tail = (self._head + self._count) % self.capacity
        buf = self._raw_slots[tail]
        buf[: len(raw)] = raw
        seq = self._next_arrival_seq
        self._next_arrival_seq += 1
        self._slot_meta[tail] = SlotMeta(
            arrival_seq=seq,
            receipt_ns=ts_ns,
            encoded_size=len(raw),
            producer_id=producer.producer_id,
            session_epoch=producer.session_epoch,
            unit=unit,
        )
        self._count += 1
        self._encoded_bytes += len(raw)
        self.counters.accepted += 1
        return True

    def poll_receiver(
        self,
        receiver: UnixDatagramReceiver,
        *,
        max_batch: int | None = None,
        now_ns: int | None = None,
    ) -> int:
        received = 0
        limit = self._batch if max_batch is None else min(max_batch, FR_L07_RECEIVE_DISPATCH_BATCH)
        for _ in range(limit):
            dgram = receiver.try_recv()
            if dgram is None:
                break
            self.ingest_datagram(dgram.payload, dgram.credentials, now_ns=now_ns)
            received += 1
        if max_batch is None:
            self._quiet_polls = self._quiet_polls + 1 if received <= limit // 4 else 0
            if received == limit:
                self._batch = min(2 * limit, FR_L07_RECEIVE_DISPATCH_BATCH)
            elif self._quiet_polls >= 4:
                self._batch = max(16, limit // 2)
                self._quiet_polls = 0
        return received

    def drain_on_exit(
        self,
        receiver: UnixDatagramReceiver,
        credentials: PeerCredentials,
        *,
        max_datagrams: int = FR_L09_EXIT_DRAIN_MAX_DATAGRAMS,
        max_ms: int = FR_L09_EXIT_DRAIN_MAX_MS,
    ) -> tuple[int, bool]:
        """Bounded exit drain after target death (FR-L09). Returns (processed, capped)."""
        self.mark_producer_draining(credentials.pid, credentials.uid, credentials.gid)
        start_ns = time.monotonic_ns()
        deadline_ns = start_ns + max_ms * 1_000_000
        processed = 0
        capped = False
        while processed < max_datagrams:
            if time.monotonic_ns() >= deadline_ns:
                capped = True
                break
            dgram = receiver.try_recv()
            if dgram is None:
                break
            processed += 1
            self.ingest_datagram(dgram.payload, dgram.credentials)
        else:
            capped = True
        self.retire_producer(credentials.pid, credentials.uid, credentials.gid)
        return processed, capped

    def capture_snapshot(
        self,
        *,
        correlation_id: str | None = None,
        session_epoch: str | None = None,
        now_ns: int | None = None,
        drain_capped: bool = False,
        possible_unobserved_tail: bool = False,
        process_only: bool = False,
    ) -> RingSnapshot | None:
        """Select an immutable bounded snapshot honoring FR-L10..FR-L13."""
        ts_ns = time.monotonic_ns() if now_ns is None else now_ns
        if self._active_snapshots >= FR_L10_MAX_SNAPSHOT_JOBS:
            self.counters.snapshot_capacity_suppressed += 1
            return None
        if not self._bucket.try_consume(ts_ns):
            self.counters.snapshot_rate_suppressed += 1
            return None

        self._active_snapshots += 1
        try:
            self._expire_oldest(ts_ns)
            boundary = self.last_arrival_seq
            deadline_ns = time.monotonic_ns() + FR_L12_SCAN_SOFT_DEADLINE_MS * 1_000_000
            selected: list[SlotMeta] = []
            used_bytes = 0
            truncated = False
            scanned = 0
            total = self._count

            for offset in range(total):
                if scanned >= FR_L12_SCAN_MAX_SLOTS:
                    truncated = True
                    break
                if scanned > 0 and scanned % FR_L12_SCAN_CHECK_INTERVAL == 0:
                    if time.monotonic_ns() >= deadline_ns:
                        truncated = True
                        self.counters.snapshot_aborted_budget += 1
                        break
                scanned += 1
                # Correlated triggers arrive at the tail. Preserve the newest failure
                # even when earlier context exceeds the selection limit.
                position = total - offset - 1 if correlation_id is not None else offset
                idx = (self._head + position) % self.capacity
                meta = self._slot_meta[idx]
                if meta is None or meta.arrival_seq > boundary:
                    continue
                if session_epoch is not None and meta.session_epoch != session_epoch:
                    continue
                if process_only and (
                    meta.unit.e not in (EventType.RESOURCE, EventType.HEALTH)
                    or meta.unit.o != 0
                    or meta.unit.c != "0" * 32
                ):
                    continue
                if correlation_id is not None and meta.unit.c != correlation_id:
                    continue
                if len(selected) >= FR_L11_SNAPSHOT_MAX_RECORDS:
                    truncated = True
                    break
                if used_bytes + meta.encoded_size > FR_L11_SNAPSHOT_MAX_BYTES:
                    truncated = True
                    break
                selected.append(meta)
                used_bytes += meta.encoded_size

            if correlation_id is not None:
                selected.reverse()
            self.counters.snapshot_admitted += 1
            return RingSnapshot(
                boundary_seq=boundary,
                cutoff_ns=ts_ns,
                records=tuple(selected),
                sequence_gaps_detected=self.counters.sequence_gaps > 0,
                known_drops=(
                    self.counters.evicted_capacity > 0
                    or self.counters.sequence_gaps > 0
                    or self.counters.policy_rejected > 0
                ),
                truncated_by_budget=truncated,
                drain_capped=drain_capped,
                possible_unobserved_tail=possible_unobserved_tail,
            )
        finally:
            self._active_snapshots -= 1

    def health_summary(self) -> dict[str, Any]:
        span_ns = 0
        if self._count:
            oldest = self._slot_meta[self._head]
            newest = self._slot_meta[(self._head + self._count - 1) % self.capacity]
            assert oldest is not None and newest is not None
            span_ns = max(0, newest.receipt_ns - oldest.receipt_ns)
        return {
            "retained_span_ms": span_ns // 1_000_000,
            "dispatch_batch": self._batch,
            "count": self._count,
            "capacity": self.capacity,
            "encoded_bytes": self._encoded_bytes,
            "max_ring_bytes": self.max_ring_bytes,
            "accepted": self.counters.accepted,
            "evicted_age": self.counters.evicted_age,
            "evicted_capacity": self.counters.evicted_capacity,
            "sequence_gaps": self.counters.sequence_gaps,
            "unknown_sender": self.counters.unknown_sender,
            "policy_rejected": self.counters.policy_rejected,
            "schema_rejected": self.counters.schema_rejected,
            "snapshot_admitted": self.counters.snapshot_admitted,
            "snapshot_rate_suppressed": self.counters.snapshot_rate_suppressed,
        }

    def peek_event_types(self) -> list[EventType]:
        out: list[EventType] = []
        for offset in range(self._count):
            meta = self._slot_meta[(self._head + offset) % self.capacity]
            if meta is not None:
                out.append(meta.unit.e)
        return out
