"""Three-layer SHA-256 digests, pinned P-256 ECDSA verification, and envelope helpers (Doc 13)."""

from __future__ import annotations

import hashlib
import hmac
from typing import Any, Protocol

from btm.contracts.capsules import VerifiedEnvelope
from btm.contracts.common import (
    B64_RE,
    KEY_ID_RE,
    SHA256_RE,
    SIGNING_ALGORITHM_ECDSA_SHA_256,
    AttestationAuthority,
)
from btm.contracts.limits import (
    CAPSULE_MAX_DEPTH,
    CAPSULE_MAX_ENTRIES,
    ENVELOPE_MAX_PAYLOAD_B64_CHARS,
    ENVELOPE_MAX_SIGNATURE_B64_CHARS,
    SIGNED_ENVELOPE_MAX_BYTES,
    SIGNED_PAYLOAD_MAX_BYTES,
)
from btm.errors import IntegrityError, SafeErrorCode, StrictJSONError
from btm.strict_json import (
    canonical_json_bytes,
    decode_strict_base64,
    encode_canonical_base64,
    is_exact_int,
    parse_strict_json,
)

_ENVELOPE_KEYS = frozenset(
    {
        "format_version",
        "key_id",
        "algorithm",
        "payload_sha256",
        "payload_base64",
        "signature_base64",
    }
)


def sha256_bytes(data: bytes) -> bytes:
    return hashlib.sha256(data).digest()


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def constant_time_hex_equal(left: str, right: str) -> bool:
    return hmac.compare_digest(left.encode("ascii"), right.encode("ascii"))


class DigestSigner(Protocol):
    """Signs a 32-byte SHA-256 digest with ECDSA P-256 and returns ASN.1 DER bytes."""

    @property
    def key_id(self) -> str: ...

    @property
    def authority(self) -> AttestationAuthority: ...

    def sign_digest(self, digest32: bytes) -> bytes: ...


def verify_prehashed_ecdsa_p256_der(
    *,
    public_key_spki_der: bytes,
    digest32: bytes,
    signature_der: bytes,
) -> None:
    """Verify ASN.1 DER ECDSA P-256 signature over raw 32-byte SHA-256 digest."""
    if len(digest32) != 32:
        raise IntegrityError(SafeErrorCode.CAP_INVALID_SIGNATURE, "Digest must be 32 bytes.")
    if not signature_der or len(signature_der) > 128:
        raise IntegrityError(SafeErrorCode.CAP_INVALID_SIGNATURE, "Invalid DER signature length.")
    try:
        from cryptography.exceptions import InvalidSignature
        from cryptography.hazmat.primitives import hashes, serialization
        from cryptography.hazmat.primitives.asymmetric import ec, utils
    except ImportError as exc:
        raise IntegrityError(
            SafeErrorCode.CAP_INVALID_SIGNATURE, "cryptography package required."
        ) from exc

    try:
        key = serialization.load_der_public_key(public_key_spki_der)
    except Exception as exc:
        raise IntegrityError(
            SafeErrorCode.CAP_UNTRUSTED_KEY, "Invalid pinned public key SPKI DER."
        ) from exc

    if not isinstance(key, ec.EllipticCurvePublicKey) or not isinstance(key.curve, ec.SECP256R1):
        raise IntegrityError(
            SafeErrorCode.CAP_UNTRUSTED_KEY, "Pinned public key must be NIST P-256."
        )
    try:
        key.verify(signature_der, digest32, ec.ECDSA(utils.Prehashed(hashes.SHA256())))
    except InvalidSignature as exc:
        raise IntegrityError(
            SafeErrorCode.CAP_INVALID_SIGNATURE, "ECDSA P-256 signature verification failed."
        ) from exc


def build_signed_envelope(
    *,
    finalized_payload_bytes: bytes,
    signer: DigestSigner,
) -> bytes:
    """Sign exact finalized payload bytes and encode canonical envelope JSON <= 393,216 B."""
    if len(finalized_payload_bytes) > SIGNED_PAYLOAD_MAX_BYTES:
        raise IntegrityError(
            SafeErrorCode.CAP_TOO_LARGE, "Finalized payload exceeds 266,240 bytes."
        )
    if not KEY_ID_RE.fullmatch(signer.key_id):
        raise IntegrityError(SafeErrorCode.CAP_UNTRUSTED_KEY, "Invalid signer key_id format.")
    digest32 = sha256_bytes(finalized_payload_bytes)
    payload_sha = digest32.hex()
    signature_der = signer.sign_digest(digest32)
    envelope = {
        "format_version": 1,
        "key_id": signer.key_id,
        "algorithm": SIGNING_ALGORITHM_ECDSA_SHA_256,
        "payload_sha256": payload_sha,
        "payload_base64": encode_canonical_base64(finalized_payload_bytes),
        "signature_base64": encode_canonical_base64(signature_der),
    }
    encoded = canonical_json_bytes(envelope)
    if len(encoded) > SIGNED_ENVELOPE_MAX_BYTES:
        raise IntegrityError(
            SafeErrorCode.CAP_TOO_LARGE, "Signed envelope exceeds 393,216 bytes."
        )
    return encoded


def verify_signed_envelope(
    envelope_bytes: bytes,
    *,
    pinned_keys: dict[str, bytes],
    allowed_authorities: frozenset[AttestationAuthority],
    revoked_key_ids: frozenset[str] = frozenset(),
) -> VerifiedEnvelope:
    """Parse and cryptographically verify signed envelope against out-of-band pinned keys.

    Never trusts a key supplied inside the envelope or payload. Enforces authority
    separation so `local-dev:` keys can never satisfy `cloud_policy_validation`.
    """
    try:
        env = parse_strict_json(
            envelope_bytes,
            max_bytes=SIGNED_ENVELOPE_MAX_BYTES,
            max_depth=2,
            max_entries=32,
            max_members=8,
        )
    except StrictJSONError as exc:
        raise IntegrityError(exc.code, exc.safe_message) from exc

    if not isinstance(env, dict) or set(env.keys()) != _ENVELOPE_KEYS:
        raise IntegrityError(SafeErrorCode.CAP_SCHEMA_INVALID, "Invalid envelope keys.")
    if not is_exact_int(env["format_version"]) or env["format_version"] != 1:
        raise IntegrityError(SafeErrorCode.CAP_SCHEMA_INVALID, "Unsupported envelope version.")
    key_id = env["key_id"]
    if not isinstance(key_id, str) or not KEY_ID_RE.fullmatch(key_id):
        raise IntegrityError(SafeErrorCode.CAP_UNTRUSTED_KEY, "Invalid envelope key_id.")
    if key_id in revoked_key_ids:
        raise IntegrityError(SafeErrorCode.CAP_UNTRUSTED_KEY, "Signing key is revoked.")
    pinned_spki = pinned_keys.get(key_id)
    if pinned_spki is None:
        raise IntegrityError(SafeErrorCode.CAP_UNTRUSTED_KEY, "Unknown signing key_id.")
    if env["algorithm"] != SIGNING_ALGORITHM_ECDSA_SHA_256:
        raise IntegrityError(SafeErrorCode.CAP_INVALID_SIGNATURE, "Unsupported signing algorithm.")

    claimed_sha = env["payload_sha256"]
    if not isinstance(claimed_sha, str) or not SHA256_RE.fullmatch(claimed_sha):
        raise IntegrityError(SafeErrorCode.CAP_INVALID_SIGNATURE, "Invalid payload_sha256.")

    payload_b64 = env["payload_base64"]
    sig_b64 = env["signature_base64"]
    if (
        not isinstance(payload_b64, str)
        or not (4 <= len(payload_b64) <= ENVELOPE_MAX_PAYLOAD_B64_CHARS)
        or not B64_RE.fullmatch(payload_b64)
    ):
        raise IntegrityError(SafeErrorCode.CAP_SCHEMA_INVALID, "Invalid payload_base64.")
    if (
        not isinstance(sig_b64, str)
        or not (8 <= len(sig_b64) <= ENVELOPE_MAX_SIGNATURE_B64_CHARS)
        or not B64_RE.fullmatch(sig_b64)
    ):
        raise IntegrityError(SafeErrorCode.CAP_SCHEMA_INVALID, "Invalid signature_base64.")

    try:
        payload_bytes = decode_strict_base64(payload_b64, max_decoded_bytes=SIGNED_PAYLOAD_MAX_BYTES)
        sig_der = decode_strict_base64(sig_b64, max_decoded_bytes=96)
    except StrictJSONError as exc:
        raise IntegrityError(exc.code, exc.safe_message) from exc

    actual_digest32 = sha256_bytes(payload_bytes)
    if not constant_time_hex_equal(actual_digest32.hex(), claimed_sha):
        raise IntegrityError(SafeErrorCode.CAP_INVALID_SIGNATURE, "Payload SHA-256 mismatch.")

    verify_prehashed_ecdsa_p256_der(
        public_key_spki_der=pinned_spki,
        digest32=actual_digest32,
        signature_der=sig_der,
    )

    try:
        payload = parse_strict_json(
            payload_bytes,
            max_bytes=SIGNED_PAYLOAD_MAX_BYTES,
            max_depth=CAPSULE_MAX_DEPTH,
            max_entries=CAPSULE_MAX_ENTRIES,
        )
    except StrictJSONError as exc:
        raise IntegrityError(exc.code, exc.safe_message) from exc
    if not isinstance(payload, dict):
        raise IntegrityError(SafeErrorCode.CAP_SCHEMA_INVALID, "Payload must be JSON object.")

    att = payload.get("attestation")
    if not isinstance(att, dict) or not isinstance(att.get("authority"), str):
        raise IntegrityError(SafeErrorCode.CAP_SCHEMA_INVALID, "Signed payload lacks attestation.")
    try:
        authority = AttestationAuthority(att["authority"])
    except ValueError as exc:
        raise IntegrityError(SafeErrorCode.CAP_UNTRUSTED_KEY, "Unknown attestation authority.") from exc

    if authority not in allowed_authorities:
        raise IntegrityError(
            SafeErrorCode.CAP_UNTRUSTED_KEY,
            "Attestation authority not permitted in this context.",
        )
    if key_id.startswith("cloud:") and authority != AttestationAuthority.CLOUD_POLICY_VALIDATION:
        raise IntegrityError(SafeErrorCode.CAP_UNTRUSTED_KEY, "Key prefix/authority mismatch.")
    if (
        key_id.startswith("local-dev:")
        and authority != AttestationAuthority.LOCAL_DEVELOPMENT_VALIDATION
    ):
        raise IntegrityError(SafeErrorCode.CAP_UNTRUSTED_KEY, "Key prefix/authority mismatch.")

    return VerifiedEnvelope(
        format_version=1,
        key_id=key_id,
        algorithm=SIGNING_ALGORITHM_ECDSA_SHA_256,
        payload_sha256=claimed_sha,
        payload_bytes=payload_bytes,
        payload=payload,
        envelope_sha256=sha256_hex(envelope_bytes),
        envelope_bytes=envelope_bytes,
        authority=authority,
    )


def extract_json_object(payload: Any) -> dict[str, Any]:
    if not isinstance(payload, dict):
        raise IntegrityError(SafeErrorCode.CAP_SCHEMA_INVALID, "Expected JSON object.")
    return payload
