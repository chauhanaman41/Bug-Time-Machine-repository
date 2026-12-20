"""Unit tests for policy, extraction, detection, build registry, doctor, config, CLI, and export."""

from __future__ import annotations

import json
import signal
from pathlib import Path

import pytest
from pydantic import BaseModel
from typer.testing import CliRunner

from btm.build_registry import LocalBuildRegistry
from btm.cli import app
from btm.config import load_local_config
from btm.contracts.builds import BuildRecord
from btm.contracts.common import (
    Classification,
    EvidenceLevel,
    ReplayOutcome,
    TriggerCategory,
    VerificationMethod,
)
from btm.contracts.incidents import ExitObservation
from btm.contracts.replay import VerificationRecord
from btm.detection import classify_exit, classify_trigger
from btm.doctor import run_doctor
from btm.errors import IntegrityError, PrivacyError
from btm.extraction import compile_operation_plan, draft_policy_proposal, project_model
from btm.local_signing import generate_ephemeral_p256_signer
from btm.parameter_dictionary import DEMO_IMAGE_DIGEST
from btm.privacy import compile_policy
from btm.regression_export import export_verification_artifact

REPO_ROOT = Path(__file__).resolve().parents[2]


class _HostileQuoteModel(BaseModel):
    quantity: int
    discount_cents: int = 0
    customer_email: str = "fictional@example.invalid"

    def model_dump(self, *args, **kwargs):  # type: ignore[override]
        raise AssertionError("model_dump must never be called by extractor")

    @property
    def computed_secret(self) -> str:
        raise AssertionError("computed properties must never be accessed")


@pytest.mark.unit
def test_extraction_reads_only_approved_dict_fields(demo_policy, demo_srpd) -> None:
    plan = compile_operation_plan(
        operation_id=12,
        model_class=_HostileQuoteModel,
        policy=demo_policy,
        srpd=demo_srpd,
    )
    inst = _HostileQuoteModel(quantity=0, discount_cents=25, customer_email="CANARY_EMAIL_NEVER")
    projected = project_model(plan, inst)
    assert not projected.incomplete
    codes = {f.parameter_id: f.code for f in projected.features}
    assert codes == {4: 4, 6: 6}  # 0 -> int_zero (4), 25 -> int_pos_11_100 (6)

    # Subclass rejected (exact type required)
    class _SubModel(_HostileQuoteModel):
        pass

    with pytest.raises(PrivacyError):
        project_model(plan, _SubModel(quantity=0))

    # Draft proposals default to deny
    proposal = draft_policy_proposal(_HostileQuoteModel)
    assert all(p["category"] == "deny" and p["approved"] is False for p in proposal)


@pytest.mark.unit
def test_policy_rejects_non_deny_or_unapproved(demo_policy) -> None:
    raw = json.loads((REPO_ROOT / "policies" / "demo-policy.json").read_text("utf-8"))
    for key, bad_val in (
        ("activation", "draft"),
        ("strict_default", "allow"),
        ("unknown_field_action", "log"),
        ("privacy_error_action", "send_raw"),
    ):
        mut = dict(raw)
        mut[key] = bad_val
        with pytest.raises(PrivacyError):
            compile_policy(mut)
    mut_extra = dict(raw, surprise="x")
    with pytest.raises(PrivacyError):
        compile_policy(mut_extra)


@pytest.mark.unit
def test_detection_and_exit_classification() -> None:
    # SIGTERM with trusted stop intent -> expected
    d_stop = classify_exit(ExitObservation("s1", None, int(signal.SIGTERM), True))
    assert d_stop.classification == Classification.EXPECTED
    assert not d_stop.should_snapshot

    # SIGTERM without stop intent -> ambiguous/unknown
    d_amb = classify_exit(ExitObservation("s1", None, int(signal.SIGTERM), False))
    assert d_amb.trigger_category == TriggerCategory.PROCESS_EXIT_AMBIGUOUS
    assert d_amb.classification == Classification.UNKNOWN

    # SIGKILL without OOM delta -> actionable, cause domain UNKNOWN (never guess OOM)
    d_kill = classify_exit(ExitObservation("s1", None, int(signal.SIGKILL), False))
    assert d_kill.classification == Classification.ACTIONABLE
    assert d_kill.should_snapshot
    assert d_kill.cause_hypotheses[0].domain.value == "unknown"

    # SIGKILL with cgroup OOM delta -> resource hypothesis
    d_oom = classify_exit(
        ExitObservation("s1", None, int(signal.SIGKILL), False, oom_events_delta=1, oom_attributable=True)
    )
    assert d_oom.cause_hypotheses[0].domain.value == "resource"
    assert d_oom.cause_hypotheses[0].basis.value == "corroborated"

    # Precedence checks
    assert classify_trigger(TriggerCategory.EXCEPTION_UNHANDLED, authorized=False).classification == Classification.UNKNOWN
    assert classify_trigger(TriggerCategory.HTTP_EXPECTED_4XX).classification == Classification.EXPECTED
    assert classify_trigger(TriggerCategory.EXCEPTION_UNHANDLED).should_snapshot is True


@pytest.mark.unit
def test_build_registry_and_local_config(tmp_path: Path, demo_srpd_sha: str) -> None:
    reg = LocalBuildRegistry()
    active = BuildRecord(
        registry_schema_version="1.0",
        app_id="demo_orders",
        build_id="demo_orders_v1",
        source_commit="0" * 40,
        lockfile_sha256="1" * 64,
        image_manifest_digest=DEMO_IMAGE_DIGEST,
        platform="linux/amd64",
        registry_locator="local:demo_orders",
        worker_protocol_version=1,
        approved_entrypoint_id="demo_worker_v1",
        public_contract_digest="2" * 64,
        dictionary_id="demo_srpd",
        dictionary_sha256=demo_srpd_sha,
        policy_version="1.0",
        profile_id="boundary_v1",
        profile_version="1.0",
        status="active",
    )
    reg.register(active)
    assert reg.resolve("demo_orders", DEMO_IMAGE_DIGEST).build_id == "demo_orders_v1"

    revoked = BuildRecord(**{**active.__dict__, "image_manifest_digest": "sha256:" + "9" * 64, "status": "revoked"})
    reg.register(revoked)
    with pytest.raises(IntegrityError):
        reg.resolve("demo_orders", revoked.image_manifest_digest)
    with pytest.raises(IntegrityError):
        reg.resolve("demo_orders", "sha256:" + "8" * 64)

    cfg = load_local_config(REPO_ROOT / "config" / "local.example.toml")
    assert cfg.app_id == "demo_orders"
    assert cfg.allow_network is False

    bad_cfg = tmp_path / "bad.toml"
    bad_cfg.write_text('config_version = "1.0"\nextra_key = true\n', encoding="utf-8")
    with pytest.raises(Exception):
        load_local_config(bad_cfg)


@pytest.mark.unit
def test_regression_export_oracle_gating(tmp_path: Path) -> None:
    aid = "00000000-0000-4000-8000-000000000077"
    symptom_rec = VerificationRecord(
        result=ReplayOutcome.SYMPTOM_MATCH,
        evidence_level=EvidenceLevel.SYMPTOM,
        verification_method=VerificationMethod.SYMPTOM_SIGNATURE_ONLY,
        attempts=5,
        matching_runs=5,
        total_runs=5,
        elapsed_ms=100,
        budget_exhausted=False,
        reset_validated=True,
        fresh_worker_used=True,
        predicate_id="pred_boundary",
        predicate_version="1.0",
        image_digest=DEMO_IMAGE_DIGEST,
        verified_at="2026-12-11T00:00:00Z",
        reason_code="BTM_OK",
    )
    # Must refuse regression export without independent oracle
    with pytest.raises(PrivacyError):
        export_verification_artifact(
            output_dir=tmp_path,
            artifact_id=aid,
            record=symptom_rec,
            synthetic_fixture={"input": {"quantity": 0}},
            kind="regression",
            has_independent_oracle=False,
        )
    out = export_verification_artifact(
        output_dir=tmp_path,
        artifact_id=aid,
        record=symptom_rec,
        synthetic_fixture={"input": {"quantity": 0}},
        kind="auto",
    )
    assert out["kind"] == "reproducer"
    assert Path(out["script"]).exists()

    oracle_rec = VerificationRecord(
        **{
            **symptom_rec.__dict__,
            "result": ReplayOutcome.SAME_FAILURE_VERIFIED,
            "evidence_level": EvidenceLevel.INDEPENDENT_ORACLE,
            "verification_method": VerificationMethod.REGISTERED_PREDICATE,
        }
    )
    out_reg = export_verification_artifact(
        output_dir=tmp_path,
        artifact_id="00000000-0000-4000-8000-000000000078",
        record=oracle_rec,
        synthetic_fixture={"input": {"quantity": 0}},
        kind="auto",
        has_independent_oracle=True,
    )
    assert out_reg["kind"] == "regression"
    assert Path(out_reg["script"]).read_text("utf-8").find("test_btm_regression_oracle") > 0


@pytest.mark.unit
def test_doctor_and_cli_surface(tmp_path: Path) -> None:
    report = run_doctor("all")
    assert report["checks"]
    assert all(c["status"] in ("PASS", "FAIL", "BLOCKED", "NOT_RUN") for c in report["checks"])

    runner = CliRunner()
    res_ver = runner.invoke(app, ["--version"])
    assert res_ver.exit_code == 0
    assert "btm 0.1.0" in res_ver.stdout

    res_doc = runner.invoke(app, ["--format", "json", "doctor", "--scope", "local"])
    assert res_doc.exit_code == 0
    payload = json.loads(res_doc.stdout)
    assert payload["schema_version"] == 1
    assert payload["command"] == "doctor"

    # Global options after init
    target = tmp_path / "btm.toml"
    res_init = runner.invoke(app, ["--format", "json", "init", "--output", str(target)])
    assert res_init.exit_code == 0
    assert target.exists()

    # Invalid UUID rejected with exit code 2
    res_bad = runner.invoke(app, ["--format", "json", "incidents", "show", "not-a-uuid"])
    assert res_bad.exit_code == 2

    # Public replay blocks cleanly if Docker H3 is unavailable (exit code 9)
    res_rep = runner.invoke(
        app,
        ["--format", "json", "replay", "00000000-0000-4000-8000-000000000001"],
    )
    assert res_rep.exit_code in (7, 9)

    # Spool status works offline
    res_sp = runner.invoke(
        app,
        ["--format", "json", "spool", "status", "--spool-dir", str(tmp_path / "spool")],
    )
    assert res_sp.exit_code == 0
    assert json.loads(res_sp.stdout)["data"]["entries"] == 0

    signer = generate_ephemeral_p256_signer("unit_test")
    assert signer.key_id == "local-dev:unit_test"
