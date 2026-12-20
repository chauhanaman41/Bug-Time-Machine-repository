"""Capsule v1 and Envelope v1 JSON Schema Draft 2020-12 definitions (Doc 13, ADR-043).

Single source of truth exported deterministically by ``scripts/export_schemas.py``.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from btm.contracts.common import (
    AttestationAuthority,
    CloudReportResult,
    CompletenessStatus,
    EvidenceLevel,
    EvidenceStatus,
    FailureKind,
    ReplayOutcome,
    RequiredFactRef,
    VerificationMethod,
)
from btm.contracts.limits import (
    CAP13_L06_MAX_DEPENDENCY_CALLS,
    CAP13_L07_MAX_FEATURE_TUPLES,
    CAP13_L08_MAX_FRAME_IDS,
    CAPSULE_LOCAL_MAX_OBSERVATIONS,
    ENVELOPE_MAX_PAYLOAD_B64_CHARS,
    ENVELOPE_MAX_SIGNATURE_B64_CHARS,
    FR_L01_HISTORY_SECONDS,
    REPLAY_REPORT_POST_MAX_BYTES,
    UINT32_MAX,
)


def build_capsule_v1_schema() -> dict[str, Any]:
    """Return exact Doc 13 §6 `capsule-v1.schema.json` Draft 2020-12 document."""
    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "$id": "https://bug-time-machine.invalid/schemas/capsule-v1.schema.json",
        "title": "BTM Capsule v1.0",
        "type": "object",
        "additionalProperties": False,
        "required": [
            "schema_version",
            "artifact_kind",
            "incident_id",
            "capsule_id",
            "created_at",
            "build",
            "failure",
            "observations",
            "features",
            "completeness",
            "replay_requirements",
        ],
        "properties": {
            "schema_version": {"const": "1.0"},
            "artifact_kind": {"enum": ["evidence", "reproduction"]},
            "incident_id": {"$ref": "#/$defs/uuid"},
            "capsule_id": {"$ref": "#/$defs/uuid"},
            "created_at": {"$ref": "#/$defs/utc"},
            "build": {"$ref": "#/$defs/build"},
            "failure": {"$ref": "#/$defs/failure"},
            "observations": {
                "type": "array",
                "maxItems": CAPSULE_LOCAL_MAX_OBSERVATIONS,
                "items": {"$ref": "#/$defs/observation"},
            },
            "features": {"$ref": "#/$defs/features"},
            "completeness": {"$ref": "#/$defs/completeness"},
            "replay_requirements": {"$ref": "#/$defs/requirements"},
            "parent": {"$ref": "#/$defs/parent"},
            "synthetic_fixture": {"$ref": "#/$defs/fixture"},
            "verification": {"$ref": "#/$defs/verification"},
            "attestation": {"$ref": "#/$defs/attestation"},
        },
        "allOf": [
            {
                "if": {"properties": {"artifact_kind": {"const": "evidence"}}},
                "then": {
                    "not": {
                        "anyOf": [
                            {"required": ["parent"]},
                            {"required": ["synthetic_fixture"]},
                            {"required": ["verification"]},
                        ]
                    }
                },
            },
            {
                "if": {"properties": {"artifact_kind": {"const": "reproduction"}}},
                "then": {"required": ["parent", "synthetic_fixture", "verification"]},
            },
        ],
        "$defs": {
            "uuid": {
                "type": "string",
                "pattern": (
                    r"^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$"
                ),
            },
            "id": {"type": "string", "pattern": r"^[a-z][a-z0-9_-]{0,63}$"},
            "sha": {"type": "string", "pattern": r"^[0-9a-f]{64}$"},
            "image": {"type": "string", "pattern": r"^sha256:[0-9a-f]{64}$"},
            "hex128": {"type": "string", "pattern": r"^[0-9a-f]{32}$"},
            "ver": {
                "type": "string",
                "pattern": r"^[0-9]+\.[0-9]+$",
                "maxLength": 15,
            },
            "utc": {
                "type": "string",
                "pattern": r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$",
            },
            "uint32": {"type": "integer", "minimum": 0, "maximum": UINT32_MAX},
            "positive32": {"type": "integer", "minimum": 1, "maximum": UINT32_MAX},
            "u64text": {"type": "string", "pattern": r"^[1-9][0-9]{0,19}$"},
            "tuple": {
                "type": "array",
                "minItems": 3,
                "maxItems": 3,
                "items": False,
                "prefixItems": [
                    {"type": "integer", "minimum": 1, "maximum": 65535},
                    {"type": "integer", "minimum": 0, "maximum": 5},
                    {"$ref": "#/$defs/uint32"},
                ],
            },
            "tuples": {
                "type": "array",
                "maxItems": CAP13_L07_MAX_FEATURE_TUPLES,
                "items": {"$ref": "#/$defs/tuple"},
            },
            "build": {
                "type": "object",
                "additionalProperties": False,
                "required": [
                    "app_id",
                    "image_digest",
                    "platform",
                    "policy_version",
                    "dictionary_id",
                    "dictionary_sha256",
                    "profile_id",
                    "profile_version",
                ],
                "properties": {
                    "app_id": {"$ref": "#/$defs/id"},
                    "image_digest": {"$ref": "#/$defs/image"},
                    "platform": {"const": "linux/amd64"},
                    "policy_version": {"$ref": "#/$defs/ver"},
                    "dictionary_id": {"$ref": "#/$defs/id"},
                    "dictionary_sha256": {"$ref": "#/$defs/sha"},
                    "profile_id": {"$ref": "#/$defs/id"},
                    "profile_version": {"$ref": "#/$defs/ver"},
                },
            },
            "failure": {
                "type": "object",
                "additionalProperties": False,
                "required": ["kind", "operation_id", "exception_code", "phase", "frame_ids"],
                "properties": {
                    "kind": {"enum": [k.value for k in FailureKind]},
                    "operation_id": {"$ref": "#/$defs/uint32"},
                    "exception_code": {"$ref": "#/$defs/id"},
                    "phase": {"$ref": "#/$defs/id"},
                    "frame_ids": {
                        "type": "array",
                        "maxItems": CAP13_L08_MAX_FRAME_IDS,
                        "uniqueItems": True,
                        "items": {"$ref": "#/$defs/positive32"},
                    },
                },
            },
            "observation": {
                "type": "object",
                "additionalProperties": False,
                "required": [
                    "event_type",
                    "producer_id",
                    "source_epoch",
                    "sequence",
                    "correlation_id",
                    "operation_id",
                    "age_ms",
                    "features",
                ],
                "properties": {
                    "event_type": {"type": "integer", "minimum": 1, "maximum": 9},
                    "producer_id": {"$ref": "#/$defs/positive32"},
                    "source_epoch": {"$ref": "#/$defs/hex128"},
                    "sequence": {"$ref": "#/$defs/u64text"},
                    "correlation_id": {"$ref": "#/$defs/hex128"},
                    "operation_id": {"$ref": "#/$defs/uint32"},
                    "age_ms": {
                        "type": "integer",
                        "minimum": 0,
                        "maximum": FR_L01_HISTORY_SECONDS * 1_000,
                    },
                    "features": {"$ref": "#/$defs/tuples"},
                },
            },
            "dep": {
                "type": "object",
                "additionalProperties": False,
                "required": [
                    "dependency_id",
                    "ordinal",
                    "outcome_code",
                    "retry_code",
                    "duration_code",
                ],
                "properties": {
                    "dependency_id": {"$ref": "#/$defs/positive32"},
                    "ordinal": {
                        "type": "integer",
                        "minimum": 1,
                        "maximum": CAP13_L06_MAX_DEPENDENCY_CALLS,
                    },
                    "outcome_code": {"$ref": "#/$defs/uint32"},
                    "retry_code": {"$ref": "#/$defs/uint32"},
                    "duration_code": {"$ref": "#/$defs/uint32"},
                },
            },
            "features": {
                "type": "object",
                "additionalProperties": False,
                "required": ["input", "state", "environment", "dependency_calls"],
                "properties": {
                    "input": {"$ref": "#/$defs/tuples"},
                    "state": {"$ref": "#/$defs/tuples"},
                    "environment": {"$ref": "#/$defs/tuples"},
                    "dependency_calls": {
                        "type": "array",
                        "maxItems": CAP13_L06_MAX_DEPENDENCY_CALLS,
                        "items": {"$ref": "#/$defs/dep"},
                    },
                },
            },
            "requiredfact": {
                "type": "object",
                "additionalProperties": False,
                "required": ["ref", "status"],
                "properties": {
                    "ref": {"enum": [r.value for r in RequiredFactRef]},
                    "status": {"enum": [s.value for s in EvidenceStatus]},
                },
            },
            "completeness": {
                "type": "object",
                "additionalProperties": False,
                "required": ["status", "required", "sequence_gaps_detected", "known_drops"],
                "properties": {
                    "status": {"enum": [c.value for c in CompletenessStatus]},
                    "required": {
                        "type": "array",
                        "maxItems": CAP13_L07_MAX_FEATURE_TUPLES,
                        "items": {"$ref": "#/$defs/requiredfact"},
                    },
                    "sequence_gaps_detected": {"type": "boolean"},
                    "known_drops": {"type": "boolean"},
                },
            },
            "requirements": {
                "type": "object",
                "additionalProperties": False,
                "required": [
                    "profile_id",
                    "requires_state_fixture",
                    "requires_dependency_mocks",
                    "isolation_class",
                ],
                "properties": {
                    "profile_id": {"$ref": "#/$defs/id"},
                    "requires_state_fixture": {"type": "boolean"},
                    "requires_dependency_mocks": {"type": "boolean"},
                    "isolation_class": {"const": "restricted_container"},
                },
            },
            "parent": {
                "type": "object",
                "additionalProperties": False,
                "required": ["capsule_id", "payload_sha256"],
                "properties": {
                    "capsule_id": {"$ref": "#/$defs/uuid"},
                    "payload_sha256": {"$ref": "#/$defs/sha"},
                },
            },
            "fixture": {
                "type": "object",
                "additionalProperties": False,
                "required": ["schema_ref", "input", "state", "dependencies"],
                "properties": {
                    "schema_ref": {"$ref": "#/$defs/id"},
                    "input": {
                        "type": "object",
                        "maxProperties": 32,
                        "propertyNames": {"$ref": "#/$defs/id"},
                    },
                    "state": {
                        "type": "array",
                        "maxItems": 32,
                        "items": {
                            "type": "object",
                            "maxProperties": 16,
                            "propertyNames": {"$ref": "#/$defs/id"},
                        },
                    },
                    "dependencies": {
                        "type": "array",
                        "maxItems": CAP13_L06_MAX_DEPENDENCY_CALLS,
                        "items": {
                            "type": "object",
                            "maxProperties": 16,
                            "propertyNames": {"$ref": "#/$defs/id"},
                        },
                    },
                },
            },
            "verification": {
                "type": "object",
                "additionalProperties": False,
                "required": [
                    "result",
                    "evidence_level",
                    "attempts",
                    "matching_runs",
                    "total_runs",
                    "predicate_id",
                    "predicate_version",
                    "image_digest",
                    "verified_at",
                ],
                "properties": {
                    "result": {"enum": [r.value for r in ReplayOutcome]},
                    "evidence_level": {"enum": [e.value for e in EvidenceLevel]},
                    "attempts": {"type": "integer", "minimum": 0, "maximum": 100},
                    "matching_runs": {"type": "integer", "minimum": 0, "maximum": 5},
                    "total_runs": {"type": "integer", "minimum": 0, "maximum": 5},
                    "predicate_id": {"$ref": "#/$defs/id"},
                    "predicate_version": {"$ref": "#/$defs/ver"},
                    "image_digest": {"$ref": "#/$defs/image"},
                    "verified_at": {"$ref": "#/$defs/utc"},
                },
            },
            "attestation": {
                "type": "object",
                "additionalProperties": False,
                "required": ["authority", "validator_version", "policy_version", "validated_at"],
                "properties": {
                    "authority": {"enum": [a.value for a in AttestationAuthority]},
                    "validator_version": {"$ref": "#/$defs/ver"},
                    "policy_version": {"$ref": "#/$defs/ver"},
                    "validated_at": {"$ref": "#/$defs/utc"},
                    "submission_sha256": {"$ref": "#/$defs/sha"},
                },
            },
        },
    }


def build_envelope_v1_schema() -> dict[str, Any]:
    """Return exact Doc 13 §7.1 `capsule-envelope-v1.schema.json` Draft 2020-12 document."""
    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "$id": "https://bug-time-machine.invalid/schemas/capsule-envelope-v1.schema.json",
        "title": "BTM Signed Capsule Envelope v1",
        "type": "object",
        "additionalProperties": False,
        "required": [
            "format_version",
            "key_id",
            "algorithm",
            "payload_sha256",
            "payload_base64",
            "signature_base64",
        ],
        "properties": {
            "format_version": {"const": 1},
            "key_id": {
                "type": "string",
                "pattern": r"^(cloud|local-dev):[a-z][a-z0-9_-]{0,63}$",
            },
            "algorithm": {"const": "ECDSA_SHA_256"},
            "payload_sha256": {"type": "string", "pattern": r"^[0-9a-f]{64}$"},
            "payload_base64": {
                "type": "string",
                "minLength": 4,
                "maxLength": ENVELOPE_MAX_PAYLOAD_B64_CHARS,
                "pattern": r"^[A-Za-z0-9+/]+={0,2}$",
            },
            "signature_base64": {
                "type": "string",
                "minLength": 8,
                "maxLength": ENVELOPE_MAX_SIGNATURE_B64_CHARS,
                "pattern": r"^[A-Za-z0-9+/]+={0,2}$",
            },
        },
    }


def build_replay_report_v1_schema() -> dict[str, Any]:
    """Return Doc 19 §9.2 cloud replay report request schema."""
    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "$id": "https://bug-time-machine.invalid/schemas/replay-report-v1.json",
        "title": "BTM Cloud Replay Report v1",
        "type": "object",
        "additionalProperties": False,
        "required": [
            "replay_id",
            "envelope_sha256",
            "image_digest",
            "result",
            "successful_runs",
            "total_runs",
            "verification_method",
            "duration_ms",
        ],
        "properties": {
            "replay_id": {
                "type": "string",
                "pattern": (
                    r"^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$"
                ),
            },
            "envelope_sha256": {"type": "string", "pattern": r"^[0-9a-f]{64}$"},
            "image_digest": {"type": "string", "pattern": r"^sha256:[0-9a-f]{64}$"},
            "result": {"enum": [r.value for r in CloudReportResult]},
            "successful_runs": {"type": "integer", "minimum": 0, "maximum": 5},
            "total_runs": {"type": "integer", "minimum": 0, "maximum": 5},
            "verification_method": {"enum": [m.value for m in VerificationMethod]},
            "duration_ms": {"type": "integer", "minimum": 0, "maximum": 120_000},
        },
        "x-max-body-bytes": REPLAY_REPORT_POST_MAX_BYTES,
    }


def build_worker_schemas() -> tuple[dict[str, Any], dict[str, Any]]:
    """Return Doc 15 §7 worker request and result Draft 2020-12 schemas."""
    req = {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "$id": "https://bug-time-machine.invalid/schemas/worker-request-v1.json",
        "title": "BTM Worker Request v1",
        "type": "object",
        "additionalProperties": False,
        "required": ["protocol_version", "type", "message_id"],
        "properties": {
            "protocol_version": {"const": 1},
            "type": {"enum": ["hello", "health", "evaluate", "reset", "shutdown"]},
            "message_id": {"type": "string", "pattern": r"^[A-Za-z0-9_-]{8,64}$"},
            "expected_build_id": {"type": "string"},
            "expected_image_manifest_digest": {"type": "string", "pattern": r"^sha256:[0-9a-f]{64}$"},
            "operation_id": {"type": "integer", "minimum": 0, "maximum": UINT32_MAX},
            "candidate": {"type": "object"},
            "fixture_profile_id": {"type": "string"},
            "dependency_profile_id": {"type": "string"},
            "requested_observation_profile_id": {"type": "string"},
            "synthetic_fixture_features": {"type": "object"},
        },
    }
    res = {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "$id": "https://bug-time-machine.invalid/schemas/worker-result-v1.json",
        "title": "BTM Worker Result v1",
        "type": "object",
        "additionalProperties": False,
        "required": ["protocol_version", "type", "message_id"],
        "properties": {
            "protocol_version": {"const": 1},
            "type": {
                "enum": [
                    "hello_ack",
                    "health_ack",
                    "evaluation_result",
                    "reset_ack",
                    "shutdown_ack",
                    "protocol_error",
                ]
            },
            "message_id": {"type": "string", "pattern": r"^[A-Za-z0-9_-]{8,64}$"},
            "worker_version": {"type": "string"},
            "worker_protocol_version": {"const": 1},
            "app_build_id": {"type": "string"},
            "app_contract_digest": {"type": "string"},
            "capabilities": {"type": "array", "items": {"type": "string"}},
            "ready": {"type": "boolean"},
            "healthy": {"type": "boolean"},
            "reset_status": {"type": "string"},
            "execution_completed": {"type": "boolean"},
            "app_invoked": {"type": "boolean"},
            "app_outcome": {"type": "string"},
            "http_status": {"type": ["integer", "null"]},
            "exception_class_id": {"type": ["string", "null"]},
            "failure_phase_id": {"type": ["string", "null"]},
            "normalized_frame_ids": {"type": "array", "items": {"type": "integer"}},
            "dependency_observations": {"type": "array"},
            "state_observations": {"type": "array"},
            "duration_bucket_id": {"type": "integer"},
            "observation_profile_version": {"type": "string"},
            "error_code": {"type": "string"},
        },
    }
    return req, res


@dataclass(frozen=True)
class VerifiedEnvelope:
    format_version: int
    key_id: str
    algorithm: str
    payload_sha256: str
    payload_bytes: bytes
    payload: dict[str, Any]
    envelope_sha256: str
    envelope_bytes: bytes
    authority: AttestationAuthority
