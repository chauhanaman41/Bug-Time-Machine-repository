"""Recorder, Linux AF_UNIX SOCK_DGRAM IPC, FastAPI pure ASGI SDK, supervisor, and spool tests."""

from __future__ import annotations

import asyncio
import os
import random
import signal
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import httpx
import pytest
from demo.app import EXCEPTION_MAP, create_app
from demo.fixtures import create_synthetic_profile_db
from demo.models import ProfileRequest, QuoteRequest, ReserveRequest

from btm.codec import encode_event_json
from btm.contracts.common import Classification, EventType, FeatureStatus, SDKReason
from btm.contracts.events import EventUnit, FeatureTuple
from btm.errors import SpoolError
from btm.ipc import PeerCredentials, UnixDatagramReceiver, UnixDatagramSender
from btm.parameter_dictionary import DEMO_IMAGE_DIGEST
from btm.recorder import BoundedRingRecorder, EnrolledProducer
from btm.sdk.client import BTMSDKClient, EnrollmentConfig
from btm.spool import IncidentSpool, compute_full_jitter_backoff
from btm.supervisor import ProcessSupervisor

_HAS_LINUX_CREDS = (
    sys.platform == "linux"
    and hasattr(socket, "AF_UNIX")
    and hasattr(socket, "SO_PASSCRED")
    and hasattr(socket, "SCM_CREDENTIALS")
)


def _make_unit(q: int, *, producer_id: int = 7, corr: str = "a" * 32, val_code: int = 4) -> bytes:
    return encode_event_json(
        EventUnit(
            v=1,
            e=EventType.OP_START,
            f=0,
            u=producer_id,
            q=q,
            t=1000 + q,
            c=corr,
            o=12,
            s=1,
            i=0,
            n=1,
            p=(FeatureTuple(4, FeatureStatus.OBSERVED, val_code),),
        )
    )


@pytest.mark.recorder
@pytest.mark.skipif(not _HAS_LINUX_CREDS, reason="Requires Linux AF_UNIX SO_PASSCRED")
def test_unix_dgram_ipc_auth_and_scm_rights_reject() -> None:
    with tempfile.TemporaryDirectory(prefix="btm-ipc-") as tmp:
        sock_path = Path(tmp) / "rec.sock"
        with UnixDatagramReceiver(sock_path) as receiver:
            sender = UnixDatagramSender(sock_path)
            sender.connect()
            try:
                payload = _make_unit(1)
                ok, reason = sender.try_send(payload)
                assert ok and reason == "ok"

                dgram = receiver.try_recv()
                assert dgram is not None
                assert dgram.payload == payload
                assert dgram.credentials.pid == os.getpid()
                assert dgram.credentials.uid == os.getuid()

                # Reject oversize (>512 bytes) at sender
                ok_big, reason_big = sender.try_send(b"x" * 513)
                assert not ok_big and reason_big == "oversize"

                # Attempt SCM_RIGHTS injection; receiver must close fd and drop message
                r_fd, w_fd = os.pipe()
                try:
                    import array

                    rogue = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM)
                    try:
                        rogue.connect(str(sock_path))
                        fds = array.array("i", [r_fd])
                        rogue.sendmsg([payload], [(socket.SOL_SOCKET, socket.SCM_RIGHTS, fds)])
                    finally:
                        rogue.close()
                    assert receiver.try_recv() is None
                    assert receiver.counters.rejected_rights == 1
                finally:
                    os.close(r_fd)
                    os.close(w_fd)
            finally:
                sender.close()


@pytest.mark.recorder
@pytest.mark.parametrize(
    "rate,seconds,expected", [(1, 30, 30), (200, 60, 12000), (1000, 30, 16384)]
)
def test_retained_history_by_simulated_rate(demo_policy, demo_srpd, rate, seconds, expected):
    """Deterministic arrival times test capacity, independent of machine speed."""
    rec = BoundedRingRecorder(policy=demo_policy, srpd=demo_srpd)
    creds = PeerCredentials(pid=100, uid=1000, gid=1000)
    rec.enroll_producer(EnrolledProducer(7, "e" * 32, 100, 1000, 1000))
    count = rate * seconds
    for seq in range(1, count + 1):
        assert rec.ingest_datagram(_make_unit(seq), creds, now_ns=seq * 1_000_000_000 // rate)
    assert rec.count == expected
    assert rec.health_summary()["retained_span_ms"] == (expected - 1) * 1000 // rate
    assert rec.counters.evicted_capacity == count - expected
    assert rec.counters.sequence_gaps == 0
    assert rec.encoded_bytes <= rec.max_ring_bytes


@pytest.mark.recorder
def test_ring_expiry_wraparound_gaps_and_snapshot_bounds(demo_policy, demo_srpd) -> None:
    rec = BoundedRingRecorder(
        policy=demo_policy,
        srpd=demo_srpd,
        capacity=4,
        max_ring_bytes=1024,
        history_ns=1_000_000_000,  # 1 s
    )
    creds = PeerCredentials(pid=100, uid=1000, gid=1000)
    rec.enroll_producer(EnrolledProducer(7, "e" * 32, 100, 1000, 1000))

    # Unknown sender rejected
    assert not rec.ingest_datagram(
        _make_unit(1), PeerCredentials(pid=999, uid=1000, gid=1000), now_ns=10
    )
    assert rec.counters.unknown_sender == 1

    # Spoofed producer_id rejected
    assert not rec.ingest_datagram(_make_unit(1, producer_id=8), creds, now_ns=10)
    assert rec.counters.unknown_sender == 2

    # Insert 1, 3 (gap of 1), 4, 5, 6 (capacity wraparound evicts oldest!)
    assert rec.ingest_datagram(_make_unit(1), creds, now_ns=1_000)
    assert rec.ingest_datagram(_make_unit(3), creds, now_ns=2_000)
    assert rec.counters.sequence_gaps == 1
    assert rec.ingest_datagram(_make_unit(4), creds, now_ns=3_000)
    assert rec.ingest_datagram(_make_unit(5), creds, now_ns=4_000)
    assert rec.ingest_datagram(_make_unit(6), creds, now_ns=5_000)
    assert rec.count == 4
    assert rec.counters.evicted_capacity == 1

    # Age expiry removes stale records on next insert
    assert rec.ingest_datagram(_make_unit(7), creds, now_ns=2_000_000_000)
    assert rec.count == 1
    assert rec.counters.evicted_age >= 1

    # Token bucket: burst 4 succeeds, 5th suppressed immediately
    for _ in range(4):
        snap = rec.capture_snapshot(now_ns=2_000_000_001)
        assert snap is not None
    assert rec.capture_snapshot(now_ns=2_000_000_002) is None
    assert rec.counters.snapshot_rate_suppressed == 1


def test_adaptive_burst_and_recovery(tmp_path, demo_policy, demo_srpd):
    from types import SimpleNamespace

    (tmp_path / "memory.max").write_text(str(64 * 1024**2))
    (tmp_path / "memory.current").write_text(str(16 * 1024**2))
    rec = BoundedRingRecorder.for_host(policy=demo_policy, srpd=demo_srpd, cgroup=tmp_path)
    assert rec.capacity == 1536
    cred = PeerCredentials(pid=100, uid=1000, gid=1000)
    rec.enroll_producer(EnrolledProducer(7, "e" * 32, 100, 1000, 1000))
    events = iter(SimpleNamespace(payload=_make_unit(i), credentials=cred) for i in range(1, 1401))
    receiver = SimpleNamespace(try_recv=lambda: next(events, None))
    assert [rec.poll_receiver(receiver) for _ in range(4)] == [16, 32, 64, 128]
    while rec.poll_receiver(receiver):
        pass
    for _ in range(12):
        rec.poll_receiver(receiver)
    assert rec.health_summary()["dispatch_batch"] == 16
    snapshot = rec.capture_snapshot(correlation_id="a" * 32)
    assert snapshot.truncated_by_budget and snapshot.records[-1].unit.q == 1400
    assert len(snapshot.records) <= 1024 and snapshot.records[0].unit.q < 1400


@pytest.mark.recorder
@pytest.mark.skipif(not _HAS_LINUX_CREDS, reason="Requires Linux AF_UNIX SO_PASSCRED")
def test_fastapi_sdk_nonblocking_and_zero_body_retention(
    demo_policy, demo_srpd, tmp_path: Path
) -> None:
    db_path = tmp_path / "orders.sqlite3"
    create_synthetic_profile_db(db_path)

    # 1. Recorder missing: SDK degrades cleanly, app request succeeds normally (INV-02)!
    missing_sock = tmp_path / "does-not-exist.sock"
    degraded_sdk = BTMSDKClient(
        EnrollmentConfig(
            app_id="demo_orders",
            image_digest=DEMO_IMAGE_DIGEST,
            policy=demo_policy,
            srpd=demo_srpd,
            producer_id=7,
            session_epoch="1" * 32,
            socket_path=missing_sock,
            exception_map=EXCEPTION_MAP,
            operation_models={12: QuoteRequest, 13: ReserveRequest, 14: ProfileRequest},
        )
    )
    app_no_rec = create_app(db_path=db_path, sdk_client=degraded_sdk)

    async def _call_ok(app_obj) -> httpx.Response:
        transport = httpx.ASGITransport(app=app_obj, raise_app_exceptions=True)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            return await client.post(
                "/v1/orders/quote",
                json={
                    "quantity": 2,
                    "discount_cents": 10,
                    "customer_email": "fictional.canary@example.invalid",
                },
            )

    resp = asyncio.run(_call_ok(app_no_rec))
    assert resp.status_code == 200
    assert resp.json()["effective_unit_cents"] == 495
    assert degraded_sdk.dropped_units >= 1

    # 2. Live Linux UDS receiver: events arrive without any raw email canary
    with tempfile.TemporaryDirectory(prefix="btm-rec-") as sock_tmp:
        sock_path = Path(sock_tmp) / "live.sock"
        with UnixDatagramReceiver(sock_path) as receiver:
            recorder = BoundedRingRecorder(policy=demo_policy, srpd=demo_srpd)
            recorder.enroll_producer(
                EnrolledProducer(7, "2" * 32, os.getpid(), os.getuid(), os.getgid())
            )
            sdk = BTMSDKClient(
                EnrollmentConfig(
                    app_id="demo_orders",
                    image_digest=DEMO_IMAGE_DIGEST,
                    policy=demo_policy,
                    srpd=demo_srpd,
                    producer_id=7,
                    session_epoch="2" * 32,
                    socket_path=sock_path,
                    exception_map=EXCEPTION_MAP,
                    operation_models={12: QuoteRequest, 13: ReserveRequest, 14: ProfileRequest},
                )
            )
            try:
                app_live = create_app(db_path=db_path, sdk_client=sdk)
                resp2 = asyncio.run(_call_ok(app_live))
                assert resp2.status_code == 200
                count = recorder.poll_receiver(receiver)
                assert count >= 2
                snap = recorder.capture_snapshot()
                assert snap is not None
                assert all(
                    "fictional.canary@example.invalid" not in repr(r.unit) for r in snap.records
                )
            finally:
                sdk.close()


@pytest.mark.recorder
@pytest.mark.skipif(not _HAS_LINUX_CREDS, reason="Requires Linux AF_UNIX SO_PASSCRED and SIGKILL")
def test_supervisor_sigkill_drain_preserves_received_events(demo_policy, demo_srpd) -> None:
    with tempfile.TemporaryDirectory(prefix="btm-sup-") as sock_tmp:
        sock_path = Path(sock_tmp) / "sup.sock"
        with UnixDatagramReceiver(sock_path) as receiver:
            recorder = BoundedRingRecorder(policy=demo_policy, srpd=demo_srpd)
            child_code = (
                "import socket, sys, time; "
                "s = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM); "
                "s.connect(sys.argv[1]); "
                'msg = b\'{"v":1,"e":1,"f":0,"u":7,"q":"1","t":"1000",'
                '"c":"00112233445566778899aabbccddeeff","o":12,"s":1,"i":0,"n":1,"p":[[4,0,4]]}\'; '
                "s.send(msg); "
                "sys.stdout.write('SENT\\n'); sys.stdout.flush(); "
                "time.sleep(30)"
            )
            proc = subprocess.Popen(
                [sys.executable, "-c", child_code, str(sock_path)],
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
            )
            assert proc.stdout is not None
            ready = proc.stdout.readline()
            assert ready.strip() == b"SENT"
            creds = PeerCredentials(pid=proc.pid, uid=os.getuid(), gid=os.getgid())
            recorder.enroll_producer(EnrolledProducer(7, "3" * 32, proc.pid, creds.uid, creds.gid))

            # Abrupt SIGKILL without stop intent -> actionable + drain recovers queued datagram
            sup = ProcessSupervisor("sess-sigkill")
            os.kill(proc.pid, signal.SIGKILL)
            obs, decision, snap = sup.handle_exit_with_drain(
                proc,
                receiver=receiver,
                recorder=recorder,
                credentials=creds,
                session_epoch="3" * 32,
            )
            assert obs.signal_number == int(signal.SIGKILL)
            assert decision.classification == Classification.ACTIONABLE
            assert snap is not None
            # Drain still succeeds, but a process exit cannot identify a request.
            assert recorder.count == 1
            assert snap.records == ()
            assert snap.possible_unobserved_tail is True

    assert SDKReason.OK == 0


@pytest.mark.recorder
def test_atomic_spool_quota_idempotency_and_recovery(tmp_path: Path) -> None:
    spool_dir = tmp_path / "spool"
    spool = IncidentSpool(spool_dir, max_bytes=8192, max_files=8, retention_seconds=100)
    inc_id = "00000000-0000-4000-8000-000000000010"
    payload = b'{"synthetic":true}'
    now = int(time.time())

    entry1 = spool.admit(incident_id=inc_id, capsule_bytes=payload, now_epoch=now)
    # Idempotent reuse with identical bytes
    entry2 = spool.admit(incident_id=inc_id, capsule_bytes=payload, now_epoch=now)
    assert entry1.submission_sha256 == entry2.submission_sha256

    # Conflicting bytes for same incident_id must fail without overwriting
    with pytest.raises(SpoolError):
        spool.admit(incident_id=inc_id, capsule_bytes=b'{"synthetic":false}', now_epoch=now)

    # Quota blocks admission instead of silently evicting
    with pytest.raises(SpoolError):
        spool.admit(
            incident_id="00000000-0000-4000-8000-000000000011",
            capsule_bytes=b"a" * 5000,
            now_epoch=now,
        )

    # Orphan temp file cleaned up during recovery; expired entry marked Expired
    (spool_dir / ".tmp-crash").write_bytes(b"partial")
    rec = spool.recover(now_epoch=now + 200)
    assert rec["cleaned_temps"] == 1
    assert rec["expired"] == 1
    assert not (spool_dir / ".tmp-crash").exists()

    # Jitter backoff bounded in [0, 300]
    rng = random.Random(42)
    for attempt in range(15):
        val = compute_full_jitter_backoff(attempt, rng=rng)
        assert 0.0 <= val <= 300.0
