"""Measure injected faults separately from healthy traffic and corrected handlers."""

import asyncio
import json
import os
import tempfile
from collections import Counter
from pathlib import Path

import httpx
from demo.app import EXCEPTION_MAP, create_app
from demo.dependencies import SyntheticInventoryClient
from demo.fixtures import create_synthetic_profile_db
from demo.models import ProfileRequest, QuoteRequest, ReserveRequest

from btm.contracts.common import EventType
from btm.demo_pipeline import ROOT, capture
from btm.errors import BTMError
from btm.ipc import UnixDatagramReceiver
from btm.parameter_dictionary import DEMO_IMAGE_DIGEST, build_demo_srpd
from btm.privacy import load_policy_file
from btm.recorder import BoundedRingRecorder, EnrolledProducer
from btm.sdk.client import BTMSDKClient, EnrollmentConfig


async def control(name, fixed):
    with tempfile.TemporaryDirectory() as tmp:
        db = Path(tmp) / "db"
        sock = Path(tmp) / "s"
        create_synthetic_profile_db(
            db, profile_id="state_null_region" if fixed and name == "profile" else "state_good"
        )
        policy = load_policy_file(ROOT / "policies/demo-policy.json")
        srpd = build_demo_srpd()
        with UnixDatagramReceiver(sock) as receiver:
            rec = BoundedRingRecorder(policy=policy, srpd=srpd, capacity=64)
            rec.enroll_producer(
                EnrolledProducer(7, "b" * 32, os.getpid(), os.getuid(), os.getgid())
            )
            sdk = BTMSDKClient(
                EnrollmentConfig(
                    app_id="demo_orders",
                    image_digest=DEMO_IMAGE_DIGEST,
                    policy=policy,
                    srpd=srpd,
                    producer_id=7,
                    session_epoch="b" * 32,
                    socket_path=sock,
                    exception_map=EXCEPTION_MAP,
                    operation_models={12: QuoteRequest, 13: ReserveRequest, 14: ProfileRequest},
                )
            )
            try:
                app = create_app(
                    db_path=db,
                    sdk_client=sdk,
                    fixed_mode=fixed,
                    inventory=SyntheticInventoryClient(outcomes=("timeout" if fixed else "ok",)),
                )
                async with httpx.AsyncClient(
                    transport=httpx.ASGITransport(app=app, raise_app_exceptions=False),
                    base_url="http://local",
                ) as client:
                    body = (
                        {}
                        if name == "profile"
                        else {"quantity": 0 if name == "quote" and fixed else 2}
                    )
                    response = await client.post("/v1/orders/" + name, json=body)
                    expected = (
                        {"quote": 422, "reserve": 503, "profile": 200}[name] if fixed else 200
                    )
                    if response.status_code != expected:
                        raise RuntimeError("Bad control fixture")
                rec.poll_receiver(receiver)
                if sdk.dropped_units or not rec.count:
                    raise RuntimeError("Missing control telemetry")
                return EventType.FAILURE in rec.peek_event_types()
            finally:
                sdk.close()


def measure():
    counts = Counter()
    for name, required in (
        ("quote", {"input"}),
        ("reserve", {"input", "dependency_calls"}),
        ("profile", {"input", "state"}),
    ):
        counts["injected"] += 1
        try:
            cap, _ = capture(name)
        except (ValueError, OSError, BTMError):
            counts["missing"] += 1
        else:
            counts["alerts"] += 1
            counts["complete"] += int(
                all(cap["features"][key] for key in required)
                and cap["completeness"]["status"] == "complete"
            )
        for fixed in (False, True):
            counts["controls"] += 1
            counts["false_alerts"] += int(asyncio.run(control(name, fixed)))
    return dict(counts)


if __name__ == "__main__":
    print(json.dumps(measure()))
