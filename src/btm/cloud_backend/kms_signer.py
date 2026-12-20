"""Asymmetric AWS KMS P-256 DIGEST signer adapter (Doc 13 §7.5, Doc 17)."""

from __future__ import annotations

from typing import Any

from btm.contracts.common import AttestationAuthority
from btm.errors import IntegrityError, SafeErrorCode


class KMSDigestSigner:
    """Signs a 32-byte SHA-256 digest using KMS `MessageType=DIGEST` and `ECDSA_SHA_256`."""

    def __init__(self, client: Any, key_arn: str, key_label: str) -> None:
        self._client = client
        self._key_arn = key_arn
        self._key_id = f"cloud:{key_label}"

    @property
    def key_id(self) -> str:
        return self._key_id

    @property
    def authority(self) -> AttestationAuthority:
        return AttestationAuthority.CLOUD_POLICY_VALIDATION

    def sign_digest(self, digest32: bytes) -> bytes:
        if len(digest32) != 32:
            raise IntegrityError(SafeErrorCode.CAP_INVALID_SIGNATURE, "Digest must be 32 bytes.")
        resp = self._client.sign(
            KeyId=self._key_arn,
            Message=digest32,
            MessageType="DIGEST",
            SigningAlgorithm="ECDSA_SHA_256",
        )
        sig: bytes = resp["Signature"]
        return sig
