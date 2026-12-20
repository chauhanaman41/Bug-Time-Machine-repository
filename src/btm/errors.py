"""Bounded safe error categories. Never serialize raw exception text or input values."""

from __future__ import annotations

from enum import StrEnum


class SafeErrorCode(StrEnum):
    # Generic / CLI (Doc 20)
    OK = "BTM_OK"
    ALREADY_PRESENT = "BTM_ALREADY_PRESENT"
    REPORT_ACCEPTED = "BTM_REPORT_ACCEPTED"
    INTERNAL_ERROR = "BTM_INTERNAL_ERROR"
    USAGE_INVALID = "BTM_USAGE_INVALID"
    CONFIG_INVALID = "BTM_CONFIG_INVALID"
    ENROLL_INVALID = "BTM_ENROLL_INVALID"
    AUTH_DENIED = "BTM_AUTH_DENIED"
    NETWORK_UNAVAILABLE = "BTM_NETWORK_UNAVAILABLE"
    IO_UNAVAILABLE = "BTM_IO_UNAVAILABLE"
    QUOTA_EXCEEDED = "BTM_QUOTA_EXCEEDED"
    OUTPUT_PATH_UNSAFE = "BTM_OUTPUT_PATH_UNSAFE"
    HOST_ISOLATION_UNAVAILABLE = "BTM_HOST_ISOLATION_UNAVAILABLE"

    # Strict JSON / capsule (Doc 13 / Doc 19)
    CAP_INVALID_JSON = "BTM_CAP_INVALID_JSON"
    CAP_TOO_LARGE = "BTM_CAP_TOO_LARGE"
    CAP_DEPTH_EXCEEDED = "BTM_CAP_DEPTH_EXCEEDED"
    CAP_ENTRIES_EXCEEDED = "BTM_CAP_ENTRIES_EXCEEDED"
    CAP_MEMBERS_EXCEEDED = "BTM_CAP_MEMBERS_EXCEEDED"
    CAP_SCHEMA_INVALID = "BTM_CAP_SCHEMA_INVALID"
    CAP_INVALID_SIGNATURE = "BTM_CAP_INVALID_SIGNATURE"
    CAP_UNTRUSTED_KEY = "BTM_CAP_UNTRUSTED_KEY"
    CAP_EXPIRED = "BTM_CAP_EXPIRED"
    CAP_UNAUTHORIZED_BUILD = "BTM_CAP_UNAUTHORIZED_BUILD"

    # Privacy (Doc 12)
    PRIVACY_POLICY_REJECTED = "BTM_PRIVACY_POLICY_REJECTED"
    PRIVACY_COMBINATION_DENIED = "BTM_PRIVACY_COMBINATION_DENIED"
    PRIVACY_CANARY_DETECTED = "BTM_PRIVACY_CANARY_DETECTED"
    PRIVACY_EXPIRED = "BTM_PRIVACY_EXPIRED"

    # Reconstruction / replay / verification (Docs 14-16)
    EMPTY_SEARCH_DOMAIN = "EMPTY_SEARCH_DOMAIN"
    UNSUPPORTED_FEATURE_TYPE = "UNSUPPORTED_FEATURE_TYPE"
    UNSUPPORTED_SCHEMA_FEATURE = "UNSUPPORTED_SCHEMA_FEATURE"
    PROFILE_SCHEMA_CONFLICT = "PROFILE_SCHEMA_CONFLICT"
    SEARCH_DOMAIN_UNSUPPORTED = "SEARCH_DOMAIN_UNSUPPORTED"
    BUDGET_EXHAUSTED = "BUDGET_EXHAUSTED"
    REDUCTION_INCOMPLETE = "REDUCTION_INCOMPLETE"
    SANDBOX_UNQUALIFIED = "SANDBOX_UNQUALIFIED"
    PLATFORM_UNSUPPORTED = "PLATFORM_UNSUPPORTED"
    BUILD_IDENTITY_UNVERIFIED = "BUILD_IDENTITY_UNVERIFIED"
    RESET_UNSAFE = "RESET_UNSAFE"
    PROTOCOL_ERROR = "PROTOCOL_ERROR"
    SESSION_MISMATCH = "SESSION_MISMATCH"
    REPLAY_FAILED = "BTM_REPLAY_FAILED"


class BTMError(Exception):
    """Base error carrying only a fixed safe code and static message."""

    def __init__(self, code: SafeErrorCode | str, message: str = "") -> None:
        self.code = str(code)
        self.safe_message = message or self.code
        super().__init__(self.safe_message)

    def __repr__(self) -> str:
        return f"{type(self).__name__}(code={self.code!r})"


class StrictJSONError(BTMError):
    """Raised when strict JSON bounds or syntax rules fail."""


class PrivacyError(BTMError):
    """Raised when default-deny privacy or policy validation fails."""


class ProtocolError(BTMError):
    """Raised when event or worker wire framing validation fails."""


class IntegrityError(BTMError):
    """Raised when digest, signature, trust key, or build binding fails."""


class BudgetExceeded(BTMError):
    """Raised by the external reconstruction budget ledger."""


class SandboxError(BTMError):
    """Raised when replay isolation or reset requirements cannot be verified."""


class SpoolError(BTMError):
    """Raised when local spool safety, integrity, or quota checks fail."""


class CloudAPIError(BTMError):
    """Raised by cloud handlers with Doc 19 HTTP status and fixed error code."""

    def __init__(
        self,
        http_status: int,
        api_code: str,
        message: str,
        *,
        retryable: bool = False,
    ) -> None:
        self.http_status = http_status
        self.api_code = api_code
        self.retryable = retryable
        super().__init__(api_code, message)
