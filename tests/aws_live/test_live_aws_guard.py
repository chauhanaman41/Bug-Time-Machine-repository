"""Live AWS acceptance suite guard (requires explicit operator authorization and live stack)."""

from __future__ import annotations

import os

import pytest


@pytest.mark.aws_live
@pytest.mark.skipif(
    os.environ.get("BTM_RUN_AWS_LIVE") != "1",
    reason="Live AWS tests are BLOCKED pending explicit account/region authorization (M3-01).",
)
def test_live_aws_stack_placeholder() -> None:
    pytest.fail("Live AWS stack suite not yet authorized or configured.")
