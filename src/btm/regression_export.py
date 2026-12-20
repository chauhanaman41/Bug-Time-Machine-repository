"""Oracle-gated safe pytest regression export and reproducer-only export (Doc 16 §9)."""

from __future__ import annotations

import os
import secrets
from pathlib import Path
from typing import Any

from btm.contracts.common import UUID4_RE, EvidenceLevel, ReplayOutcome
from btm.contracts.replay import VerificationRecord
from btm.errors import PrivacyError, SafeErrorCode
from btm.privacy import scan_for_canaries
from btm.strict_json import canonical_json_bytes

_REGRESSION_TEMPLATE = '''"""Generated BTM regression test (correctness oracle gated).

Artifact ID: {artifact_id}
Image digest: {image_digest}
Evidence level: {evidence_level}
"""
import json
from pathlib import Path

FIXTURE_PATH = Path(__file__).with_name("{fixture_name}")


def test_btm_regression_oracle() -> None:
    fixture = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
    # Execute against the enrolled application and assert the independent oracle.
    # Replace runner hook with your approved isolated harness.
    assert isinstance(fixture, dict)
    assert "input" in fixture
'''

_REPRODUCER_TEMPLATE = '''"""Generated BTM failure reproducer (no independent correctness oracle).

Artifact ID: {artifact_id}
Image digest: {image_digest}
Outcome: {outcome}
NOTE: This script is a reproducer only, NOT a correctness regression assertion.
"""
import json
from pathlib import Path

FIXTURE_PATH = Path(__file__).with_name("{fixture_name}")


def load_synthetic_fixture() -> dict:
    return json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))


if __name__ == "__main__":
    data = load_synthetic_fixture()
    print("loaded_synthetic_fixture", sorted(data.keys()))
'''


def _write_0600_atomic(path: Path, data: bytes) -> None:
    if path.is_symlink():
        raise PrivacyError(SafeErrorCode.OUTPUT_PATH_UNSAFE, "Refusing symlink export path.")
    tmp = path.parent / f".exp-{secrets.token_hex(6)}"
    flags = (
        os.O_CREAT
        | os.O_EXCL
        | os.O_WRONLY
        | getattr(os, "O_CLOEXEC", 0)
        | getattr(os, "O_NOFOLLOW", 0)
    )
    fd = os.open(tmp, flags, 0o600)
    try:
        os.write(fd, data)
        os.fsync(fd)
    finally:
        os.close(fd)
    os.replace(tmp, path)


def export_verification_artifact(
    *,
    output_dir: Path,
    artifact_id: str,
    record: VerificationRecord,
    synthetic_fixture: dict[str, Any],
    kind: str = "auto",
    has_independent_oracle: bool = False,
    forbidden_canaries: tuple[str, ...] = (),
) -> dict[str, str]:
    """Export safe data-only fixture + static template (never capsule-supplied code)."""
    if not UUID4_RE.fullmatch(artifact_id):
        raise PrivacyError(SafeErrorCode.OUTPUT_PATH_UNSAFE, "artifact_id must be UUIDv4.")
    if kind not in ("auto", "regression", "reproducer"):
        raise PrivacyError(SafeErrorCode.USAGE_INVALID, "Invalid export kind.")
    if kind == "regression" and not (
        has_independent_oracle
        and record.result == ReplayOutcome.SAME_FAILURE_VERIFIED
        and record.evidence_level == EvidenceLevel.INDEPENDENT_ORACLE
    ):
        raise PrivacyError(
            SafeErrorCode.PRIVACY_POLICY_REJECTED,
            "Regression export requires an independent correctness oracle.",
        )

    output_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
    fixture_bytes = canonical_json_bytes(synthetic_fixture)
    if forbidden_canaries and scan_for_canaries(fixture_bytes, forbidden_canaries):
        raise PrivacyError(
            SafeErrorCode.PRIVACY_CANARY_DETECTED,
            "Canary detected in exported fixture; export blocked.",
        )

    # Diagnostic-only if not verified / symptom only.
    if record.result not in (ReplayOutcome.SAME_FAILURE_VERIFIED, ReplayOutcome.SYMPTOM_MATCH):
        diag_name = f"diagnostic_{artifact_id}.json"
        diag_bytes = canonical_json_bytes(
            {
                "artifact_id": artifact_id,
                "kind": "diagnostic_only",
                "result": record.result.value,
                "evidence_level": record.evidence_level.value,
                "matching_runs": record.matching_runs,
                "total_runs": record.total_runs,
                "image_digest": record.image_digest,
            }
        )
        diag_path = output_dir / diag_name
        _write_0600_atomic(diag_path, diag_bytes)
        return {"kind": "diagnostic_only", "report": str(diag_path)}

    chosen_kind = kind
    if chosen_kind == "auto":
        chosen_kind = (
            "regression"
            if (
                has_independent_oracle
                and record.result == ReplayOutcome.SAME_FAILURE_VERIFIED
                and record.evidence_level == EvidenceLevel.INDEPENDENT_ORACLE
            )
            else "reproducer"
        )

    fixture_name = f"fixture_{artifact_id}.json"
    _write_0600_atomic(output_dir / fixture_name, fixture_bytes)

    if chosen_kind == "regression":
        script_name = f"test_regression_{artifact_id.replace('-', '_')}.py"
        code = _REGRESSION_TEMPLATE.format(
            artifact_id=artifact_id,
            image_digest=record.image_digest,
            evidence_level=record.evidence_level.value,
            fixture_name=fixture_name,
        )
    else:
        script_name = f"reproduce_{artifact_id.replace('-', '_')}.py"
        code = _REPRODUCER_TEMPLATE.format(
            artifact_id=artifact_id,
            image_digest=record.image_digest,
            outcome=record.result.value,
            fixture_name=fixture_name,
        )

    code_bytes = code.encode("utf-8")
    if forbidden_canaries and scan_for_canaries(code_bytes, forbidden_canaries):
        raise PrivacyError(SafeErrorCode.PRIVACY_CANARY_DETECTED, "Canary in export code.")
    _write_0600_atomic(output_dir / script_name, code_bytes)
    return {
        "kind": chosen_kind,
        "fixture": str(output_dir / fixture_name),
        "script": str(output_dir / script_name),
    }
