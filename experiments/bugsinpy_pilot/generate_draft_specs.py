"""Generate and structurally validate DRAFT (non-active) policies & SRPDs for the 8-case BugsInPy pilot.

Drafts are written STRICTLY under `experiments/bugsinpy_pilot/drafts/{policies,srpds}/` with
`activation: "draft"` and `PILOT-REVIEW-PENDING-*` tickets so active enrollment loaders and
`scripts/stage_artifacts.py` can NEVER treat them as approved. Human privacy/legal review is
required (including joint-disclosure combinations in `allowed_feature_sets`) before moving any
file into active `policies/` or `srpds/`.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from btm.contracts.common import EventType  # noqa: E402
from btm.contracts.events import (  # noqa: E402
    EventRule,
    OperationDef,
    ParameterDef,
    ParameterDictionary,
)
from btm.parameter_dictionary import (  # noqa: E402
    ARRAY_LENGTH_BUCKET_CODES,
    BOOLEAN_CODES,
    INTEGER_BUCKET_CODES,
    dictionary_sha256,
    load_srpd_file,
    srpd_to_dict,
)
from btm.privacy import validate_policy_draft_file  # noqa: E402

PILOT_EXC_CODES: dict[int, str] = {
    0: "unknown_exception",
    1: "exc_type_error",
    2: "exc_name_error",
    3: "exc_semantic_mismatch",
    4: "exc_rounding_mismatch",
    5: "exc_unicode_decode",
    6: "exc_attribute_error",
    7: "exc_empty_lines_mismatch",
}

DEFAULT_EVENT_RULES: dict[int, EventRule] = {
    int(EventType.OP_START): EventRule(int(EventType.OP_START), False, False, False),
    int(EventType.OP_END): EventRule(int(EventType.OP_END), False, False, True),
    int(EventType.FAILURE): EventRule(int(EventType.FAILURE), False, False, False),
    int(EventType.EXPECTED_REJECTION): EventRule(
        int(EventType.EXPECTED_REJECTION), False, False, True
    ),
}

# Placeholder digest for the ENROLLED (buggy) build only; replace strictly with the verified
# linux/amd64 OCI image manifest digest (NOT config ID) after privacy/legal sign-off.
_PLACEHOLDER_DIGESTS: dict[str, str] = {
    "bugsinpy_tqdm_1": "sha256:" + ("2" * 64),
    "bugsinpy_tqdm_3": "sha256:" + ("3" * 64),
    "bugsinpy_tqdm_4": "sha256:" + ("4" * 64),
    "bugsinpy_tqdm_9": "sha256:" + ("5" * 64),
    "bugsinpy_pysnooper_3": "sha256:" + ("6" * 64),
    "bugsinpy_cookiecutter_1": "sha256:" + ("7" * 64),
    "bugsinpy_httpie_3": "sha256:" + ("8" * 64),
    "bugsinpy_black_4": "sha256:" + ("9" * 64),
}


def _specs() -> list[tuple[str, int, str, int, list[ParameterDef], list[dict[str, Any]], list[str], list[list[int]]]]:
    return [
        (
            "bugsinpy_tqdm_1",
            401,
            "tenumerate_v1",
            11,
            [
                ParameterDef(41, "item_count_bucket", "length_bucket", "count", dict(ARRAY_LENGTH_BUCKET_CODES), "structural", "list_length_bucket_v1", 60_000),
                ParameterDef(42, "start_offset_bucket", "integer_bucket", "count", dict(INTEGER_BUCKET_CODES), "structural", "integer_bucket_v1", 60_000),
                ParameterDef(43, "exception_class", "enum_code", "code", dict(PILOT_EXC_CODES), "metadata_static", "registered_failure_v1", 60_000),
            ],
            [
                {"schema_path": "items", "parameter_id": 41, "category": "structural", "extractor": "list_length_bucket_v1", "approval_ticket": "PILOT-REVIEW-PENDING-TQDM1-01"},
                {"schema_path": "start", "parameter_id": 42, "category": "structural", "extractor": "integer_bucket_v1", "approval_ticket": "PILOT-REVIEW-PENDING-TQDM1-02"},
                {"schema_path": "exception_class", "parameter_id": 43, "category": "metadata_static", "extractor": "registered_failure_v1", "approval_ticket": "PILOT-REVIEW-PENDING-TQDM1-03"},
            ],
            ["element_payload", "raw_iterable_items", "file_path", "stdout_text"],
            [[41], [42], [41, 42], [43], [41, 43], [42, 43], [41, 42, 43]],
        ),
        (
            "bugsinpy_tqdm_3",
            402,
            "bool_tqdm_v1",
            12,
            [
                ParameterDef(44, "has_iterable", "boolean", "flag", dict(BOOLEAN_CODES), "structural", "boolean_category_v1", 60_000),
                ParameterDef(45, "total_present", "boolean", "flag", dict(BOOLEAN_CODES), "structural", "boolean_category_v1", 60_000),
                ParameterDef(46, "total_bucket", "integer_bucket", "count", dict(INTEGER_BUCKET_CODES), "structural", "integer_bucket_v1", 60_000),
                ParameterDef(47, "exception_class", "enum_code", "code", dict(PILOT_EXC_CODES), "metadata_static", "registered_failure_v1", 60_000),
            ],
            [
                {"schema_path": "has_iterable", "parameter_id": 44, "category": "structural", "extractor": "boolean_category_v1", "approval_ticket": "PILOT-REVIEW-PENDING-TQDM3-01"},
                {"schema_path": "total_present", "parameter_id": 45, "category": "structural", "extractor": "boolean_category_v1", "approval_ticket": "PILOT-REVIEW-PENDING-TQDM3-02"},
                {"schema_path": "total", "parameter_id": 46, "category": "structural", "extractor": "integer_bucket_v1", "approval_ticket": "PILOT-REVIEW-PENDING-TQDM3-03"},
                {"schema_path": "exception_class", "parameter_id": 47, "category": "metadata_static", "extractor": "registered_failure_v1", "approval_ticket": "PILOT-REVIEW-PENDING-TQDM3-04"},
            ],
            ["raw_iterable_items", "desc", "stdout_text"],
            [[44], [45], [46], [44, 45], [45, 46], [44, 45, 46], [47], [44, 47], [45, 47], [44, 45, 47], [44, 45, 46, 47]],
        ),
        (
            "bugsinpy_tqdm_4",
            403,
            "nototal_scale_v1",
            13,
            [
                ParameterDef(48, "total_present", "boolean", "flag", dict(BOOLEAN_CODES), "structural", "boolean_category_v1", 60_000),
                ParameterDef(49, "unit_scale_bucket", "integer_bucket", "count", dict(INTEGER_BUCKET_CODES), "structural", "integer_bucket_v1", 60_000),
                ParameterDef(50, "exception_class", "enum_code", "code", dict(PILOT_EXC_CODES), "metadata_static", "registered_failure_v1", 60_000),
            ],
            [
                {"schema_path": "total_present", "parameter_id": 48, "category": "structural", "extractor": "boolean_category_v1", "approval_ticket": "PILOT-REVIEW-PENDING-TQDM4-01"},
                {"schema_path": "unit_scale", "parameter_id": 49, "category": "structural", "extractor": "integer_bucket_v1", "approval_ticket": "PILOT-REVIEW-PENDING-TQDM4-02"},
                {"schema_path": "exception_class", "parameter_id": 50, "category": "metadata_static", "extractor": "registered_failure_v1", "approval_ticket": "PILOT-REVIEW-PENDING-TQDM4-03"},
            ],
            ["desc", "unit_label", "stdout_text"],
            [[48], [49], [48, 49], [50], [48, 50], [49, 50], [48, 49, 50]],
        ),
        (
            "bugsinpy_tqdm_9",
            404,
            "format_sizeof_v1",
            14,
            [
                ParameterDef(51, "value_bucket", "integer_bucket", "count", dict(INTEGER_BUCKET_CODES), "structural", "integer_bucket_v1", 60_000),
                ParameterDef(52, "exception_class", "enum_code", "code", dict(PILOT_EXC_CODES), "metadata_static", "registered_failure_v1", 60_000),
            ],
            [
                {"schema_path": "num_int", "parameter_id": 51, "category": "structural", "extractor": "integer_bucket_v1", "approval_ticket": "PILOT-REVIEW-PENDING-TQDM9-01"},
                {"schema_path": "exception_class", "parameter_id": 52, "category": "metadata_static", "extractor": "registered_failure_v1", "approval_ticket": "PILOT-REVIEW-PENDING-TQDM9-02"},
            ],
            ["raw_numeric_value", "suffix_text", "formatted_output"],
            [[51], [52], [51, 52]],
        ),
        (
            "bugsinpy_pysnooper_3",
            405,
            "get_write_fn_v1",
            15,
            [
                ParameterDef(53, "output_kind", "enum_code", "kind", {0: "none", 1: "path_str", 2: "stream"}, "public_enum", "public_enum_v1", 60_000),
                ParameterDef(54, "exception_class", "enum_code", "code", dict(PILOT_EXC_CODES), "metadata_static", "registered_failure_v1", 60_000),
            ],
            [
                {"schema_path": "output_kind", "parameter_id": 53, "category": "public_enum", "extractor": "public_enum_v1", "approval_ticket": "PILOT-REVIEW-PENDING-PYSN3-01"},
                {"schema_path": "exception_class", "parameter_id": 54, "category": "metadata_static", "extractor": "registered_failure_v1", "approval_ticket": "PILOT-REVIEW-PENDING-PYSN3-02"},
            ],
            ["file_path", "trace_content", "local_variables", "source_lines"],
            [[53], [54], [53, 54]],
        ),
        (
            "bugsinpy_cookiecutter_1",
            406,
            "generate_context_v1",
            16,
            [
                ParameterDef(55, "has_non_ascii", "boolean", "flag", dict(BOOLEAN_CODES), "structural", "boolean_category_v1", 60_000),
                ParameterDef(56, "exception_class", "enum_code", "code", dict(PILOT_EXC_CODES), "metadata_static", "registered_failure_v1", 60_000),
            ],
            [
                {"schema_path": "has_non_ascii", "parameter_id": 55, "category": "structural", "extractor": "boolean_category_v1", "approval_ticket": "PILOT-REVIEW-PENDING-CC1-01"},
                {"schema_path": "exception_class", "parameter_id": 56, "category": "metadata_static", "extractor": "registered_failure_v1", "approval_ticket": "PILOT-REVIEW-PENDING-CC1-02"},
            ],
            ["template_path", "raw_context_json"],
            [[55], [56], [55, 56]],
        ),
        (
            "bugsinpy_httpie_3",
            407,
            "session_headers_v1",
            17,
            [
                ParameterDef(57, "header_value_present", "boolean", "flag", dict(BOOLEAN_CODES), "structural", "boolean_category_v1", 60_000),
                ParameterDef(58, "exception_class", "enum_code", "code", dict(PILOT_EXC_CODES), "metadata_static", "registered_failure_v1", 60_000),
            ],
            [
                {"schema_path": "header_value_present", "parameter_id": 57, "category": "structural", "extractor": "boolean_category_v1", "approval_ticket": "PILOT-REVIEW-PENDING-HT3-01"},
                {"schema_path": "exception_class", "parameter_id": 58, "category": "metadata_static", "extractor": "registered_failure_v1", "approval_ticket": "PILOT-REVIEW-PENDING-HT3-02"},
            ],
            ["header_name", "header_raw_value", "authorization"],
            [[57], [58], [57, 58]],
        ),
        (
            "bugsinpy_black_4",
            408,
            "empty_line_tracker_v1",
            18,
            [
                ParameterDef(59, "has_previous_line", "boolean", "flag", dict(BOOLEAN_CODES), "structural", "boolean_category_v1", 60_000),
                ParameterDef(60, "exception_class", "enum_code", "code", dict(PILOT_EXC_CODES), "metadata_static", "registered_failure_v1", 60_000),
            ],
            [
                {"schema_path": "has_previous_line", "parameter_id": 59, "category": "structural", "extractor": "boolean_category_v1", "approval_ticket": "PILOT-REVIEW-PENDING-BK4-01"},
                {"schema_path": "exception_class", "parameter_id": 60, "category": "metadata_static", "extractor": "registered_failure_v1", "approval_ticket": "PILOT-REVIEW-PENDING-BK4-02"},
            ],
            ["source_lines", "file_path"],
            [[59], [60], [59, 60]],
        ),
    ]


def main() -> int:
    draft_root = ROOT / "experiments" / "bugsinpy_pilot" / "drafts"
    pol_dir = draft_root / "policies"
    srpd_dir = draft_root / "srpds"
    pol_dir.mkdir(parents=True, exist_ok=True)
    srpd_dir.mkdir(parents=True, exist_ok=True)

    summary: list[dict[str, Any]] = []
    for app_id, op_id, profile_ref, slot, params, approved_fields, forbidden, allowed_sets in _specs():
        srpd_id = f"{app_id}_srpd"
        srpd = ParameterDictionary(
            dictionary_version=1,
            dictionary_id=srpd_id,
            app_id=app_id,
            policy_version="1.0",
            profile_version="1.0",
            build_digest=_PLACEHOLDER_DIGESTS[app_id],
            schema_slot=slot,
            operations={op_id: OperationDef(op_id, profile_ref)},
            parameters={p.id: p for p in params},
            event_rules=dict(DEFAULT_EVENT_RULES),
            codec_compatibility=("json-v1",),
        )
        policy_doc: dict[str, Any] = {
            "policy_format_version": 1,
            "policy_id": f"{app_id}_privacy_draft_v1",
            "policy_version": "1.0",
            "app_id": app_id,
            "source_build_registry_ref": f"pilot:bugsinpy:{app_id}",
            "srpd_id": srpd_id,
            "activation": "draft",
            "strict_default": "deny",
            "capture_mode": "structural_only",
            "unknown_field_action": "omit",
            "privacy_error_action": "drop_observation",
            "limits": {"spec_ref": "Doc09:EP-L07", "protocol_ref": "Doc09:JSON-v1"},
            "operations": [
                {
                    "operation_id": op_id,
                    "profile_ref": profile_ref,
                    "approved_fields": approved_fields,
                    "forbidden_fields": forbidden,
                    "allowed_feature_sets": allowed_sets,
                }
            ],
        }

        srpd_path = srpd_dir / f"{app_id}-srpd.json"
        pol_path = pol_dir / f"{app_id}-policy.json"
        srpd_path.write_text(json.dumps(srpd_to_dict(srpd), indent=2, sort_keys=True) + "\n", encoding="utf-8")
        pol_path.write_text(json.dumps(policy_doc, indent=2, sort_keys=True) + "\n", encoding="utf-8")

        loaded_srpd = load_srpd_file(srpd_path)
        draft_info = validate_policy_draft_file(pol_path)
        summary.append(
            {
                "app_id": app_id,
                "activation": draft_info["activation"],
                "draft_policy_sha256": str(draft_info["digest_sha256"]),
                "srpd_sha256": dictionary_sha256(loaded_srpd),
            }
        )

    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
