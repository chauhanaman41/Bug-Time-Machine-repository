"""Shared bounded identifier patterns, timestamp helpers, and canonical enums."""

from __future__ import annotations

import datetime as dt
import re
from enum import IntEnum, StrEnum

UUID4_RE = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$")
IDENT_RE = re.compile(r"^[a-z][a-z0-9_-]{0,63}$")
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
IMAGE_DIGEST_RE = re.compile(r"^sha256:[0-9a-f]{64}$")
HEX128_RE = re.compile(r"^[0-9a-f]{32}$")
VERSION_RE = re.compile(r"^[0-9]+\.[0-9]+$")
UTC_WHOLE_SEC_RE = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$")
U64_POSITIVE_TEXT_RE = re.compile(r"^[1-9][0-9]{0,19}$")
U64_NONNEG_TEXT_RE = re.compile(r"^(?:0|[1-9][0-9]{0,19})$")
KEY_ID_RE = re.compile(r"^(cloud|local-dev):[a-z][a-z0-9_-]{0,63}$")
B64_RE = re.compile(r"^[A-Za-z0-9+/]+={0,2}$")
MSG_ID_RE = re.compile(r"^[A-Za-z0-9_-]{8,64}$")
PLATFORM_LINUX_AMD64 = "linux/amd64"
ISOLATION_RESTRICTED_CONTAINER = "restricted_container"
SIGNING_ALGORITHM_ECDSA_SHA_256 = "ECDSA_SHA_256"


class EventType(IntEnum):
    OP_START = 1
    OP_END = 2
    FAILURE = 3
    DEP_START = 4
    DEP_RESULT = 5
    STATE_FACT = 6
    EXPECTED_REJECTION = 7
    RESOURCE = 8
    HEALTH = 9


class FeatureStatus(IntEnum):
    OBSERVED = 0
    MISSING = 1
    STALE = 2
    UNSUPPORTED = 3
    BLOCKED_PRIVACY = 4
    DROPPED = 5


SENDER_ALLOWED_FEATURE_STATUSES = frozenset(
    {
        FeatureStatus.OBSERVED,
        FeatureStatus.MISSING,
        FeatureStatus.UNSUPPORTED,
        FeatureStatus.BLOCKED_PRIVACY,
    }
)


class EvidenceStatus(StrEnum):
    OBSERVED = "observed"
    MISSING = "missing"
    STALE = "stale"
    UNSUPPORTED = "unsupported"
    BLOCKED_PRIVACY = "blocked_privacy"
    DROPPED = "dropped"


class CompletenessStatus(StrEnum):
    COMPLETE = "complete"
    PARTIAL = "partial"
    DIAGNOSTIC_ONLY = "diagnostic_only"


class FailureKind(StrEnum):
    EXCEPTION = "exception"
    DEPENDENCY_FAILURE = "dependency_failure"
    STATE_FAILURE = "state_failure"
    INVARIANT_VIOLATION = "invariant_violation"
    PROCESS_EXIT = "process_exit"


class RequiredFactRef(StrEnum):
    INPUT = "input"
    STATE = "state"
    DEPENDENCY_CALLS = "dependency_calls"
    ENVIRONMENT = "environment"
    FAILURE = "failure"
    BUILD = "build"
    HISTORY = "history"


class ReplayOutcome(StrEnum):
    """Exact 9 canonical local outcomes (Doc 16 §4, Doc 20 §11.4)."""

    SAME_FAILURE_VERIFIED = "same_failure_verified"
    SYMPTOM_MATCH = "symptom_match"
    DIFFERENT_FAILURE = "different_failure"
    FAILURE_NOT_REPRODUCED = "failure_not_reproduced"
    INCONCLUSIVE = "inconclusive"
    BLOCKED_PRIVACY_POLICY = "blocked_privacy_policy"
    ENVIRONMENT_INCOMPLETE = "environment_incomplete"
    UNSUPPORTED = "unsupported"
    INVALID = "invalid"


class EvidenceLevel(StrEnum):
    SYMPTOM = "symptom"
    REGISTERED_PREDICATE = "registered_predicate"
    INDEPENDENT_ORACLE = "independent_oracle"
    NONE = "none"


class CloudReportResult(StrEnum):
    """Exact cloud API replay report outcomes (Doc 19 §9.2-9.4)."""

    SAME_FAILURE_VERIFIED = "same_failure_verified"
    SYMPTOM_MATCH = "symptom_match"
    DIFFERENT_FAILURE = "different_failure"
    FAILURE_NOT_REPRODUCED = "failure_not_reproduced"
    INCONCLUSIVE = "inconclusive"
    ENVIRONMENT_INCOMPLETE = "environment_incomplete"
    BLOCKED_PRIVACY_POLICY = "blocked_privacy_policy"
    REPLAY_UNSAFE_OR_UNSUPPORTED = "replay_unsafe_or_unsupported"
    BUDGET_EXHAUSTED = "budget_exhausted"


class VerificationMethod(StrEnum):
    REGISTERED_PREDICATE = "registered_predicate"
    SYMPTOM_SIGNATURE_ONLY = "symptom_signature_only"
    NO_VERIFICATION = "no_verification"
    UNSUPPORTED = "unsupported"


class AttestationAuthority(StrEnum):
    CLOUD_POLICY_VALIDATION = "cloud_policy_validation"
    LOCAL_DEVELOPMENT_VALIDATION = "local_development_validation"


class TriggerCategory(StrEnum):
    EXCEPTION_UNHANDLED = "EXCEPTION_UNHANDLED"
    HTTP_UNEXPECTED_5XX = "HTTP_UNEXPECTED_5XX"
    HTTP_EXPECTED_4XX = "HTTP_EXPECTED_4XX"
    DEPENDENCY_TIMEOUT = "DEPENDENCY_TIMEOUT"
    OPERATION_TIMEOUT = "OPERATION_TIMEOUT"
    INVARIANT_VIOLATION = "INVARIANT_VIOLATION"
    PROCESS_ABNORMAL_EXIT = "PROCESS_ABNORMAL_EXIT"
    PROCESS_EXPECTED_EXIT = "PROCESS_EXPECTED_EXIT"
    PROCESS_EXIT_AMBIGUOUS = "PROCESS_EXIT_AMBIGUOUS"
    RESOURCE_PRESSURE = "RESOURCE_PRESSURE"
    RECORDER_UNAVAILABLE = "RECORDER_UNAVAILABLE"
    HEARTBEAT_MISSED = "HEARTBEAT_MISSED"


class Classification(StrEnum):
    EXPECTED = "expected"
    ACTIONABLE = "actionable"
    UNKNOWN = "unknown"


class CauseDomain(StrEnum):
    INPUT = "input"
    DEPENDENCY = "dependency"
    STATE = "state"
    ENVIRONMENT = "environment"
    RESOURCE = "resource"
    CONCURRENCY = "concurrency"
    UNKNOWN = "unknown"


class HypothesisBasis(StrEnum):
    WEAK = "weak"
    CORROBORATED = "corroborated"


class SDKReason(IntEnum):
    OK = 0
    INACTIVE = 1
    UNREGISTERED_OPERATION = 2
    PRIVACY_DENIED = 3
    UNSUPPORTED_CONTEXT = 4
    EXTRACTION_LIMIT = 5
    ENCODER_FAILURE = 6
    SOCKET_UNAVAILABLE = 7
    WOULD_BLOCK = 8
    UNSUPPORTED_MODEL = 9
    SESSION_MISMATCH = 10


class AppOutcome(StrEnum):
    """Worker-internal closed outcome enum (Doc 15 §13.1)."""

    OK = "ok"
    APPLICATION_EXCEPTION = "application_exception"
    REGISTERED_INVARIANT_FAILURE = "registered_invariant_failure"
    INPUT_VALIDATION_REJECTED = "input_validation_rejected"
    APPLICATION_PROCESS_TERMINATED = "application_process_terminated"
    FIXTURE_SETUP_FAILED = "fixture_setup_failed"
    DEPENDENCY_PROFILE_INCOMPLETE = "dependency_profile_incomplete"
    RUNNER_UNAVAILABLE = "runner_unavailable"


class ProfileCompleteness(StrEnum):
    COMPLETE = "complete"
    INCOMPLETE = "incomplete"
    UNSUPPORTED = "unsupported"
    NOT_EVALUATED = "not_evaluated"


class ReplayEligibility(StrEnum):
    ELIGIBLE = "eligible"
    DIAGNOSTIC_ONLY = "diagnostic_only"
    BLOCKED = "blocked"


class ExitDrainStatus(StrEnum):
    NOT_APPLICABLE = "not_applicable"
    EMPTY = "empty"
    COMPLETED = "completed"
    CAPPED = "capped"
    ERROR = "error"


def is_valid_utc_whole_second(value: str) -> bool:
    if not isinstance(value, str) or not UTC_WHOLE_SEC_RE.fullmatch(value):
        return False
    try:
        dt.datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ")
    except ValueError:
        return False
    return True


def parse_utc_timestamp(value: str) -> dt.datetime:
    """Parse RFC 3339 UTC timestamp (whole-second or fractional)."""
    if not isinstance(value, str) or not value.endswith("Z"):
        raise ValueError("Timestamp must be UTC ending with Z.")
    return dt.datetime.fromisoformat(value[:-1] + "+00:00")


def format_utc_whole_second(moment: dt.datetime) -> str:
    utc = moment.astimezone(dt.timezone.utc).replace(microsecond=0)
    return utc.strftime("%Y-%m-%dT%H:%M:%SZ")


def format_utc_fractional(moment: dt.datetime) -> str:
    utc = moment.astimezone(dt.timezone.utc)
    return utc.strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def format_gsi1_created_sk(moment: dt.datetime, incident_id: str) -> str:
    utc = moment.astimezone(dt.timezone.utc)
    return f"CREATED#{utc.strftime('%Y%m%dT%H%M%S%fZ')}#INCIDENT#{incident_id}"


def canonical_s3_incident_key(app_id: str, incident_id: str, submission_sha256: str) -> str:
    return f"incidents/{app_id}/{incident_id}/{submission_sha256}.json"
