"""Privacy tests: 12 canary families x 8 transforms, Gates 1-4, combo disclosure, side channels."""

from __future__ import annotations

import base64
import copy
import hashlib
import html
import json
import urllib.parse
from pathlib import Path

import pytest

from btm.contracts.common import EventType, FeatureStatus
from btm.contracts.events import EventUnit, FeatureTuple
from btm.errors import PrivacyError
from btm.privacy import (
    extract_boolean_category,
    extract_integer_bucket,
    extract_registered_failure,
    extract_string_length_bucket,
    scan_for_canaries,
    validate_capsule_privacy,
    validate_event_gate_1b,
    validate_synthetic_fixture_privacy,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
CANARY_CATALOG = json.loads((REPO_ROOT / "tests" / "fixtures" / "canary_catalog.json").read_text("utf-8"))
CANARIES: tuple[str, ...] = tuple(CANARY_CATALOG["canaries"])


@pytest.mark.privacy
def test_canary_scanner_detects_all_12_families_and_8_transforms() -> None:
    assert len(CANARIES) == 12
    for canary in CANARIES:
        raw = canary.encode("utf-8")
        transforms = [
            canary,
            canary.upper(),
            urllib.parse.quote(canary, safe=""),
            html.escape(canary, quote=True),
            json.dumps(canary),
            base64.b64encode(raw).decode("ascii"),
            raw.hex(),
            hashlib.sha256(raw).hexdigest(),
        ]
        for encoded in transforms:
            hits = scan_for_canaries(encoded, (canary,))
            assert hits == ["canary_0"], f"missed transform for {type(canary)}"
    assert scan_for_canaries('{"quantity": 0, "bucket": 4}', CANARIES) == []


@pytest.mark.privacy
def test_extractors_enforce_exact_types_and_drop_hostile_repr() -> None:
    # bool must NOT pass as exact int
    with pytest.raises(PrivacyError):
        extract_integer_bucket(True)
    assert extract_integer_bucket(0) == 4
    assert extract_integer_bucket(-1001) == 0
    assert extract_integer_bucket(1001) == 8

    assert extract_string_length_bucket("") == 0
    assert extract_string_length_bucket(CANARIES[0]) in (3, 2)
    assert extract_boolean_category(False) == 0
    assert extract_boolean_category(True) == 1

    # Hostile exception carrying canary in message/repr
    class _BoomError(Exception):
        def __repr__(self) -> str:
            return CANARIES[9]

        def __str__(self) -> str:
            return CANARIES[5]

    code, frames = extract_registered_failure(_BoomError(CANARIES[5]), {_BoomError: 1}, (12, 18))
    assert code == 1
    assert frames == (12, 18)
    assert scan_for_canaries(f"{code}:{frames}", CANARIES) == []


@pytest.mark.privacy
def test_gate_1b_rejects_unapproved_combos_and_invalid_statuses(demo_policy, demo_srpd) -> None:
    # Approved tuple set [4] on op 12 passes
    ok = EventUnit(
        1, EventType.OP_START, 0, 7, 1, 100, "a" * 32, 12, 1, 0, 1,
        (FeatureTuple(4, FeatureStatus.OBSERVED, 4),),
    )
    validate_event_gate_1b(ok, demo_policy, demo_srpd)

    # Parameter 10 (state fact) is NOT approved for op 12
    bad_op_param = EventUnit(
        1, EventType.OP_START, 0, 7, 2, 100, "a" * 32, 12, 1, 0, 1,
        (FeatureTuple(10, FeatureStatus.OBSERVED, 1),),
    )
    with pytest.raises(PrivacyError):
        validate_event_gate_1b(bad_op_param, demo_policy, demo_srpd)

    # Unapproved combination [6, 5] (not in op 12 allowed_feature_sets)
    bad_combo = EventUnit(
        1, EventType.OP_START, 0, 7, 3, 100, "a" * 32, 12, 1, 0, 1,
        (FeatureTuple(5, FeatureStatus.OBSERVED, 1), FeatureTuple(6, FeatureStatus.OBSERVED, 4)),
    )
    with pytest.raises(PrivacyError):
        validate_event_gate_1b(bad_combo, demo_policy, demo_srpd)

    # Sender cannot emit receiver-only DROPPED status
    bad_status = EventUnit(
        1, EventType.OP_START, 0, 7, 4, 100, "a" * 32, 12, 1, 0, 1,
        (FeatureTuple(4, FeatureStatus.DROPPED, 0),),
    )
    with pytest.raises(PrivacyError):
        validate_event_gate_1b(bad_status, demo_policy, demo_srpd)


@pytest.mark.privacy
def test_gate_2_3_and_gate_4_block_cross_event_leak_and_canaries(
    golden_capsule, demo_policy, demo_srpd
) -> None:
    validate_capsule_privacy(golden_capsule, demo_policy, demo_srpd, gate_name="gate3")

    # Cross-event unapproved combo (adding param 10 to op 12 incident)
    bad = copy.deepcopy(golden_capsule)
    bad["features"]["state"] = [[10, 0, 1]]
    with pytest.raises(PrivacyError):
        validate_capsule_privacy(bad, demo_policy, demo_srpd, gate_name="gate3")

    # Gate 4 blocks unapproved input keys and canary strings
    with pytest.raises(PrivacyError):
        validate_synthetic_fixture_privacy(
            {"input": {"quantity": 0, "customer_email": "x@y.invalid"}},
            allowed_input_keys=frozenset({"quantity", "discount_cents"}),
        )
    with pytest.raises(PrivacyError):
        validate_synthetic_fixture_privacy(
            {"input": {"quantity": 0, "note": CANARIES[0]}},
            allowed_input_keys=frozenset({"quantity", "note"}),
            forbidden_canaries=CANARIES,
        )
    validate_synthetic_fixture_privacy(
        {"input": {"quantity": 0, "discount_cents": 0}},
        allowed_input_keys=frozenset({"quantity", "discount_cents"}),
        forbidden_canaries=CANARIES,
    )


@pytest.mark.privacy
def test_pending_draft_tickets_fail_closed_and_public_enum_v1_runtime() -> None:
    import enum

    from pydantic import BaseModel

    from btm.contracts.events import EventRule, OperationDef, ParameterDef, ParameterDictionary
    from btm.extraction import compile_operation_plan, project_model
    from btm.privacy import compile_policy, validate_policy_draft_bytes
    from btm.strict_json import canonical_json_bytes

    base_policy = json.loads((REPO_ROOT / "policies" / "demo-policy.json").read_text("utf-8"))
    for bad_ticket in ("PILOT-REVIEW-PENDING-1", "DRAFT-001", "TODO-REVIEW", "TBD", "   "):
        p = copy.deepcopy(base_policy)
        p["operations"][0]["approved_fields"][0]["approval_ticket"] = bad_ticket
        with pytest.raises(PrivacyError):
            compile_policy(p)

    draft = copy.deepcopy(base_policy)
    draft["activation"] = "draft"
    draft["operations"][0]["approved_fields"][0]["approval_ticket"] = "PILOT-REVIEW-PENDING-1"
    with pytest.raises(PrivacyError):
        compile_policy(draft)
    draft_info = validate_policy_draft_bytes(canonical_json_bytes(draft))
    assert draft_info["activation"] == "draft"

    # End-to-end public_enum_v1 runtime projection test (both str and StrEnum, hostile repr denied).
    class Kind(enum.StrEnum):
        NONE = "none"
        PATH_STR = "path_str"
        STREAM = "stream"

    class Req(BaseModel):
        output_kind: object

    srpd = ParameterDictionary(
        dictionary_version=1,
        dictionary_id="enum_srpd",
        app_id="enum_app",
        policy_version="1.0",
        profile_version="1.0",
        build_digest="sha256:" + ("7" * 64),
        schema_slot=21,
        operations={501: OperationDef(501, "enum_op")},
        parameters={
            61: ParameterDef(
                61,
                "output_kind",
                "enum_code",
                "kind",
                {0: "none", 1: "path_str", 2: "stream"},
                "public_enum",
                "public_enum_v1",
                60_000,
            )
        },
        event_rules={int(EventType.OP_START): EventRule(int(EventType.OP_START), False, False, False)},
        codec_compatibility=("json-v1",),
    )
    pol = compile_policy(
        {
            "policy_format_version": 1,
            "policy_id": "enum_pol_v1",
            "policy_version": "1.0",
            "app_id": "enum_app",
            "source_build_registry_ref": "test:enum",
            "srpd_id": "enum_srpd",
            "activation": "approved",
            "strict_default": "deny",
            "capture_mode": "structural_only",
            "unknown_field_action": "omit",
            "privacy_error_action": "drop_observation",
            "limits": {"spec_ref": "Doc09:EP-L07", "protocol_ref": "Doc09:JSON-v1"},
            "operations": [
                {
                    "operation_id": 501,
                    "profile_ref": "enum_op",
                    "approved_fields": [
                        {
                            "schema_path": "output_kind",
                            "parameter_id": 61,
                            "category": "public_enum",
                            "extractor": "public_enum_v1",
                            "approval_ticket": "SEC-ENUM-001",
                        }
                    ],
                    "forbidden_fields": ["raw_path"],
                    "allowed_feature_sets": [[61]],
                }
            ],
        }
    )
    plan = compile_operation_plan(operation_id=501, model_class=Req, policy=pol, srpd=srpd)
    proj_str = project_model(plan, Req(output_kind="path_str"))
    assert proj_str.features[0].code == 1
    proj_enum = project_model(plan, Req(output_kind=Kind.STREAM))
    assert proj_enum.features[0].code == 2

    with pytest.raises(PrivacyError):
        project_model(plan, Req(output_kind="/secret/raw/path"))

    class _Hostile:
        def __str__(self) -> str:
            raise AssertionError("must never call __str__")

        def __repr__(self) -> str:
            raise AssertionError("must never call __repr__")

    hostile_proj = project_model(plan, Req(output_kind=_Hostile()))
    assert hostile_proj.features == ()
    assert hostile_proj.incomplete is True
    assert hostile_proj.reason_code == "extraction_limit"
