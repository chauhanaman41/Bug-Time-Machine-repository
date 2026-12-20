"""Live AWS acceptance suite guard (requires explicit operator authorization and live stack)."""

from __future__ import annotations

import os

import pytest


@pytest.mark.aws_live
@pytest.mark.skipif(
    os.environ.get("BTM_RUN_AWS_LIVE") != "1",
    reason="Live AWS tests are BLOCKED pending explicit account/region authorization (M3-01).",
)
def test_live_aws_stack_configuration() -> None:
    required = ("PROFILE", "REGION", "API_ENDPOINT", "TABLE", "BUCKET",
                "KMS_ARN", "IMAGE_REF", "IMAGE_DIGEST")
    missing = [key for key in required if not os.getenv("BTM_LIVE_" + key, "").strip()]
    if missing:
        pytest.fail("Missing live configuration fields: " + ", ".join(missing))
    if not os.environ["BTM_LIVE_API_ENDPOINT"].startswith("https://"):
        pytest.fail("Expected an HTTPS endpoint.")
    if not os.environ["BTM_LIVE_IMAGE_REF"].endswith("@" + os.environ["BTM_LIVE_IMAGE_DIGEST"]):
        pytest.fail("Expected the configured immutable image digest.")
