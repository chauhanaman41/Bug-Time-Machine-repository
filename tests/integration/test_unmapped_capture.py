"""Exercise real ASGI propagation, SDK, Unix socket and ring using unregistered types."""

import asyncio
import os
import sys
import tempfile
from pathlib import Path

import pytest


@pytest.mark.skipif(sys.platform != "linux", reason="Requires Linux peer credentials")
def test_unmapped_exceptions_reach_ring():
    from btm.contracts.common import EventType
    from btm.ipc import UnixDatagramReceiver
    from btm.parameter_dictionary import DEMO_IMAGE_DIGEST, build_demo_srpd
    from btm.privacy import load_policy_file
    from btm.recorder import BoundedRingRecorder, EnrolledProducer
    from btm.sdk.client import BTMSDKClient, EnrollmentConfig
    from btm.sdk.fastapi import BTMASGIMiddleware

    policy = load_policy_file(Path("policies/demo-policy.json"))
    srpd = build_demo_srpd()
    recorder = BoundedRingRecorder(policy=policy, srpd=srpd, capacity=64)
    recorder.enroll_producer(EnrolledProducer(7, "b" * 32, os.getpid(), os.getuid(), os.getgid()))

    async def handler(scope, receive, send):
        raise scope["failure"]

    with tempfile.TemporaryDirectory() as folder:
        sock = Path(folder) / "s"
        with UnixDatagramReceiver(sock) as receiver:
            sdk = BTMSDKClient(
                EnrollmentConfig(
                    app_id="demo_orders",
                    image_digest=DEMO_IMAGE_DIGEST,
                    policy=policy,
                    srpd=srpd,
                    producer_id=7,
                    session_epoch="b" * 32,
                    socket_path=sock,
                    exception_map={},
                )
            )
            app = BTMASGIMiddleware(handler, sdk)
            try:
                for index in range(32):
                    error = type(f"Unseen{index}", (RuntimeError,), {})("fictional-canary")
                    scope = {"type": "http", "btm.operation_id": 12, "failure": error}
                    with pytest.raises(type(error)) as caught:
                        asyncio.run(app(scope, None, None))
                    assert caught.value is error
                    assert recorder.poll_receiver(receiver) == 1
                snapshot = recorder.capture_snapshot()
                assert snapshot and len(snapshot.records) == 32
                for record in snapshot.records:
                    assert record.unit.e == EventType.FAILURE
                    assert [(v.parameter_id, v.code) for v in record.unit.p] == [(5, 0)]
                assert "fictional-canary" not in repr(snapshot)
                assert "Unseen" not in repr(snapshot)
            finally:
                sdk.close()
