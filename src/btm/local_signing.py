"""Local development P-256 ECDSA signer strictly scoped to local_development_validation (Doc 13 §7.4)."""

from __future__ import annotations

import os
from pathlib import Path

from btm.contracts.common import IDENT_RE, AttestationAuthority
from btm.errors import IntegrityError, SafeErrorCode


class LocalDevSigner:
    """Local development signer. Never impersonates `cloud_policy_validation`."""

    def __init__(self, key_label: str, private_key_pem: bytes) -> None:
        if not IDENT_RE.fullmatch(key_label):
            raise IntegrityError(SafeErrorCode.CAP_UNTRUSTED_KEY, "Invalid local key label.")
        from cryptography.hazmat.primitives import serialization
        from cryptography.hazmat.primitives.asymmetric import ec

        key = serialization.load_pem_private_key(private_key_pem, password=None)
        if not isinstance(key, ec.EllipticCurvePrivateKey) or not isinstance(
            key.curve, ec.SECP256R1
        ):
            raise IntegrityError(SafeErrorCode.CAP_UNTRUSTED_KEY, "Local key must be NIST P-256.")
        self._key = key
        self._key_id = f"local-dev:{key_label}"

    @property
    def key_id(self) -> str:
        return self._key_id

    @property
    def authority(self) -> AttestationAuthority:
        return AttestationAuthority.LOCAL_DEVELOPMENT_VALIDATION

    def public_key_spki_der(self) -> bytes:
        from cryptography.hazmat.primitives import serialization

        return self._key.public_key().public_bytes(
            encoding=serialization.Encoding.DER,
            format=serialization.PublicFormat.SubjectPublicKeyInfo,
        )

    def sign_digest(self, digest32: bytes) -> bytes:
        if len(digest32) != 32:
            raise IntegrityError(SafeErrorCode.CAP_INVALID_SIGNATURE, "Digest must be 32 bytes.")
        from cryptography.hazmat.primitives import hashes
        from cryptography.hazmat.primitives.asymmetric import ec, utils

        return self._key.sign(digest32, ec.ECDSA(utils.Prehashed(hashes.SHA256())))


def generate_ephemeral_p256_signer(key_label: str = "dev_key") -> LocalDevSigner:
    """Generate an ephemeral in-memory P-256 keypair for local tests (never written to Git)."""
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric import ec

    key = ec.generate_private_key(ec.SECP256R1())
    pem = key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    )
    return LocalDevSigner(key_label, pem)


def save_private_key_0600(path: Path, private_key_pem: bytes) -> None:
    """Save a local dev key outside Git with strict 0600 permissions."""
    flags = (
        os.O_CREAT
        | os.O_EXCL
        | os.O_WRONLY
        | getattr(os, "O_CLOEXEC", 0)
        | getattr(os, "O_NOFOLLOW", 0)
    )
    fd = os.open(path, flags, 0o600)
    try:
        os.write(fd, private_key_pem)
        os.fsync(fd)
    finally:
        os.close(fd)
