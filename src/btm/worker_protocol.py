"""Strict bounded NDJSON protocol between replay controller and worker (Doc 15 §7)."""

from __future__ import annotations

from typing import Any

from btm.contracts.common import MSG_ID_RE
from btm.contracts.limits import (
    MAX_CANDIDATE_JSON_BYTES,
    MAX_GENERATED_JSON_DEPTH,
    MAX_GENERATED_JSON_NODES,
    WORKER_MAX_DEPTH,
    WORKER_MAX_NODES,
    WORKER_MAX_WIRE_BYTES,
    WORKER_PROTOCOL_VERSION,
)
from btm.errors import ProtocolError, SafeErrorCode, StrictJSONError
from btm.strict_json import canonical_json_bytes, is_exact_int, parse_strict_json

HOST_MESSAGE_TYPES = frozenset({"hello", "health", "evaluate", "reset", "shutdown"})
WORKER_MESSAGE_TYPES = frozenset(
    {"hello_ack", "health_ack", "evaluation_result", "reset_ack", "shutdown_ack", "protocol_error"}
)

_HOST_ALLOWED_KEYS: dict[str, frozenset[str]] = {
    "hello": frozenset(
        {
            "protocol_version",
            "type",
            "message_id",
            "expected_build_id",
            "expected_image_manifest_digest",
            "operation_id",
        }
    ),
    "health": frozenset({"protocol_version", "type", "message_id"}),
    "reset": frozenset({"protocol_version", "type", "message_id"}),
    "shutdown": frozenset({"protocol_version", "type", "message_id"}),
    "evaluate": frozenset(
        {
            "protocol_version",
            "type",
            "message_id",
            "operation_id",
            "candidate",
            "fixture_profile_id",
            "dependency_profile_id",
            "requested_observation_profile_id",
            "synthetic_fixture_features",
        }
    ),
}

_WORKER_ALLOWED_KEYS: dict[str, frozenset[str]] = {
    "hello_ack": frozenset(
        {
            "protocol_version",
            "type",
            "message_id",
            "worker_version",
            "worker_protocol_version",
            "app_build_id",
            "app_contract_digest",
            "capabilities",
            "ready",
        }
    ),
    "health_ack": frozenset({"protocol_version", "type", "message_id", "healthy"}),
    "reset_ack": frozenset({"protocol_version", "type", "message_id", "reset_status"}),
    "shutdown_ack": frozenset({"protocol_version", "type", "message_id"}),
    "protocol_error": frozenset(
        {"protocol_version", "type", "message_id", "error_code", "app_invoked"}
    ),
    "evaluation_result": frozenset(
        {
            "protocol_version",
            "type",
            "message_id",
            "execution_completed",
            "app_invoked",
            "reset_status",
            "app_outcome",
            "http_status",
            "exception_class_id",
            "failure_phase_id",
            "normalized_frame_ids",
            "dependency_observations",
            "state_observations",
            "duration_bucket_id",
            "observation_profile_version",
        }
    ),
}


def _check_candidate_bounds(candidate: Any) -> None:
    if not isinstance(candidate, dict):
        raise ProtocolError(SafeErrorCode.PROTOCOL_ERROR, "Candidate must be a JSON object.")
    raw = canonical_json_bytes(candidate)
    if len(raw) > MAX_CANDIDATE_JSON_BYTES:
        raise ProtocolError(SafeErrorCode.PROTOCOL_ERROR, "Candidate exceeds 16 KiB limit.")
    parse_strict_json(
        raw,
        max_bytes=MAX_CANDIDATE_JSON_BYTES,
        max_depth=MAX_GENERATED_JSON_DEPTH,
        max_entries=MAX_GENERATED_JSON_NODES,
    )


def encode_message(message: dict[str, Any], *, from_host: bool) -> bytes:
    """Validate and encode one NDJSON line terminated by '\\n' (<= 32 KiB)."""
    msg_type = message.get("type")
    allowed_map = _HOST_ALLOWED_KEYS if from_host else _WORKER_ALLOWED_KEYS
    if not isinstance(msg_type, str) or msg_type not in allowed_map:
        raise ProtocolError(SafeErrorCode.PROTOCOL_ERROR, "Unsupported worker message type.")
    if not is_exact_int(message.get("protocol_version")) or (
        message["protocol_version"] != WORKER_PROTOCOL_VERSION
    ):
        raise ProtocolError(SafeErrorCode.PROTOCOL_ERROR, "Unsupported worker protocol version.")
    msg_id = message.get("message_id")
    if not isinstance(msg_id, str) or not MSG_ID_RE.fullmatch(msg_id):
        raise ProtocolError(SafeErrorCode.PROTOCOL_ERROR, "Invalid worker message_id.")
    if not set(message.keys()).issubset(allowed_map[msg_type]):
        raise ProtocolError(SafeErrorCode.PROTOCOL_ERROR, "Unknown worker message field.")
    if from_host and msg_type == "evaluate":
        _check_candidate_bounds(message.get("candidate"))
    encoded = canonical_json_bytes(message) + b"\n"
    if len(encoded) > WORKER_MAX_WIRE_BYTES:
        raise ProtocolError(SafeErrorCode.PROTOCOL_ERROR, "Worker message exceeds 32 KiB.")
    return encoded


def decode_message(line: bytes, *, expect_from_host: bool) -> dict[str, Any]:
    """Decode and strictly validate a single NDJSON line."""
    if not isinstance(line, (bytes, bytearray)) or not line.endswith(b"\n"):
        raise ProtocolError(SafeErrorCode.PROTOCOL_ERROR, "Worker message missing newline framing.")
    if len(line) > WORKER_MAX_WIRE_BYTES:
        raise ProtocolError(SafeErrorCode.PROTOCOL_ERROR, "Worker line exceeds 32 KiB.")
    body = bytes(line[:-1])
    if b"\n" in body or b"\r" in body:
        raise ProtocolError(SafeErrorCode.PROTOCOL_ERROR, "Embedded newline rejected.")
    try:
        obj = parse_strict_json(
            body,
            max_bytes=WORKER_MAX_WIRE_BYTES,
            max_depth=WORKER_MAX_DEPTH,
            max_entries=WORKER_MAX_NODES,
        )
    except StrictJSONError as exc:
        raise ProtocolError(SafeErrorCode.PROTOCOL_ERROR, exc.safe_message) from exc
    if not isinstance(obj, dict):
        raise ProtocolError(SafeErrorCode.PROTOCOL_ERROR, "Worker message must be JSON object.")
    msg_type = obj.get("type")
    allowed_map = _HOST_ALLOWED_KEYS if expect_from_host else _WORKER_ALLOWED_KEYS
    if not isinstance(msg_type, str) or msg_type not in allowed_map:
        raise ProtocolError(SafeErrorCode.PROTOCOL_ERROR, "Unexpected worker message type.")
    if not is_exact_int(obj.get("protocol_version")) or (
        obj["protocol_version"] != WORKER_PROTOCOL_VERSION
    ):
        raise ProtocolError(SafeErrorCode.PROTOCOL_ERROR, "Unsupported worker protocol version.")
    msg_id = obj.get("message_id")
    if not isinstance(msg_id, str) or not MSG_ID_RE.fullmatch(msg_id):
        raise ProtocolError(SafeErrorCode.PROTOCOL_ERROR, "Invalid worker message_id.")
    if not set(obj.keys()).issubset(allowed_map[msg_type]):
        raise ProtocolError(SafeErrorCode.PROTOCOL_ERROR, "Unknown field in worker message.")
    if expect_from_host and msg_type == "evaluate":
        _check_candidate_bounds(obj.get("candidate"))
    return obj
