"""Integrity tests: Doc 13 §8.5 exact golden SHA-256, ECDSA DIGEST/Prehashed, byte limits +1."""

from __future__ import annotations

import copy
import datetime as dt

import pytest
from tests.conftest import GOLDEN_SHA256, FakeCloudP256Signer

from btm.capsule import (
    canonical_evidence_subobject_bytes,
    finalize_evidence_with_attestation,
    parse_signed_capsule,
    parse_unsigned_evidence_submission,
)
from btm.contracts.common import AttestationAuthority
from btm.contracts.limits import (
    EVIDENCE_CANONICAL_MAX_BYTES,
    INCIDENT_POST_BODY_MAX_BYTES,
    SIGNED_ENVELOPE_MAX_BYTES,
    SIGNED_PAYLOAD_MAX_BYTES,
)
from btm.errors import IntegrityError
from btm.integrity import (
    build_signed_envelope,
    sha256_hex,
    verify_signed_envelope,
)
from btm.local_signing import generate_ephemeral_p256_signer
from btm.strict_json import canonical_json_bytes, parse_strict_json


@pytest.mark.integrity
def test_doc13_golden_exact_1480_bytes_and_sha256(golden_capsule) -> None:
    encoded = canonical_json_bytes(golden_capsule)
    assert len(encoded) == 1480
    assert sha256_hex(encoded) == GOLDEN_SHA256
    parsed, sub_sha = parse_unsigned_evidence_submission(encoded, cloud_sync=True)
    assert sub_sha == GOLDEN_SHA256
    assert parsed["artifact_kind"] == "evidence"


@pytest.mark.integrity
def test_three_digest_layers_and_authority_separation(golden_capsule) -> None:
    raw_sub = canonical_json_bytes(golden_capsule)
    parsed, sub_sha = parse_unsigned_evidence_submission(raw_sub, cloud_sync=True)
    now = dt.datetime(2026, 12, 11, 0, 1, 0, tzinfo=dt.timezone.utc)
    _final_obj, final_bytes = finalize_evidence_with_attestation(
        parsed,
        raw_submission_len=len(raw_sub),
        submission_sha256=sub_sha,
        authority=AttestationAuthority.CLOUD_POLICY_VALIDATION,
        validator_version="1.0",
        policy_version="1.0",
        validated_at=now,
    )
    cloud_signer = FakeCloudP256Signer("btm_dev")
    envelope_bytes = build_signed_envelope(finalized_payload_bytes=final_bytes, signer=cloud_signer)
    env_sha = sha256_hex(envelope_bytes)
    pay_sha = sha256_hex(final_bytes)

    # All 3 SHA-256 layers MUST be distinct!
    assert len({sub_sha, pay_sha, env_sha}) == 3
    assert cloud_signer.digests_signed == [bytes.fromhex(pay_sha)]

    # Valid verification with out-of-band pinned cloud public key
    verified = parse_signed_capsule(
        envelope_bytes,
        pinned_keys={cloud_signer.key_id: cloud_signer.public_key_spki_der()},
        allowed_authorities=frozenset({AttestationAuthority.CLOUD_POLICY_VALIDATION}),
        now_epoch=int(now.timestamp()) + 60,
    )
    assert verified.envelope_sha256 == env_sha
    assert verified.payload_sha256 == pay_sha

    # Offline retention expiry fails closed
    with pytest.raises(IntegrityError):
        parse_signed_capsule(
            envelope_bytes,
            pinned_keys={cloud_signer.key_id: cloud_signer.public_key_spki_der()},
            allowed_authorities=frozenset({AttestationAuthority.CLOUD_POLICY_VALIDATION}),
            now_epoch=int(now.timestamp()) + 7 * 86_400,
        )

    # Revoked key fails closed
    with pytest.raises(IntegrityError):
        verify_signed_envelope(
            envelope_bytes,
            pinned_keys={cloud_signer.key_id: cloud_signer.public_key_spki_der()},
            allowed_authorities=frozenset({AttestationAuthority.CLOUD_POLICY_VALIDATION}),
            revoked_key_ids=frozenset({cloud_signer.key_id}),
        )

    # Wrong key fails closed
    other = FakeCloudP256Signer("btm_dev")
    with pytest.raises(IntegrityError):
        verify_signed_envelope(
            envelope_bytes,
            pinned_keys={cloud_signer.key_id: other.public_key_spki_der()},
            allowed_authorities=frozenset({AttestationAuthority.CLOUD_POLICY_VALIDATION}),
        )

    # Tampered signature fails closed
    env_dict = parse_strict_json(envelope_bytes, max_bytes=SIGNED_ENVELOPE_MAX_BYTES)
    tampered = dict(env_dict, signature_base64="AAAA" + env_dict["signature_base64"][4:])
    with pytest.raises(IntegrityError):
        verify_signed_envelope(
            canonical_json_bytes(tampered),
            pinned_keys={cloud_signer.key_id: cloud_signer.public_key_spki_der()},
            allowed_authorities=frozenset({AttestationAuthority.CLOUD_POLICY_VALIDATION}),
        )

    # local-dev signer CANNOT satisfy cloud_policy_validation
    dev_signer = generate_ephemeral_p256_signer("dev_local")
    _dev_obj, dev_final = finalize_evidence_with_attestation(
        parsed,
        raw_submission_len=len(raw_sub),
        submission_sha256=sub_sha,
        authority=AttestationAuthority.LOCAL_DEVELOPMENT_VALIDATION,
        validator_version="1.0",
        policy_version="1.0",
        validated_at=now,
    )
    dev_env = build_signed_envelope(finalized_payload_bytes=dev_final, signer=dev_signer)
    with pytest.raises(IntegrityError):
        verify_signed_envelope(
            dev_env,
            pinned_keys={dev_signer.key_id: dev_signer.public_key_spki_der()},
            allowed_authorities=frozenset({AttestationAuthority.CLOUD_POLICY_VALIDATION}),
        )


@pytest.mark.integrity
def test_exact_boundary_and_plus_one_byte_limits(golden_capsule) -> None:
    # 1. Raw upload 262,144 OK vs 262,145 rejected (whitespace padded valid JSON)
    base = canonical_json_bytes(golden_capsule)
    exact_raw = base + (b" " * (INCIDENT_POST_BODY_MAX_BYTES - len(base)))
    assert len(exact_raw) == INCIDENT_POST_BODY_MAX_BYTES
    parse_unsigned_evidence_submission(exact_raw, cloud_sync=True)
    with pytest.raises(IntegrityError):
        parse_unsigned_evidence_submission(exact_raw + b" ", cloud_sync=True)

    # 2. Uploader cannot supply attestation or derivative fields
    with_att = copy.deepcopy(golden_capsule)
    with_att["attestation"] = {
        "authority": "cloud_policy_validation",
        "validator_version": "1.0",
        "policy_version": "1.0",
        "validated_at": "2026-12-11T00:00:00Z",
        "submission_sha256": GOLDEN_SHA256,
    }
    with pytest.raises(IntegrityError):
        parse_unsigned_evidence_submission(canonical_json_bytes(with_att), cloud_sync=True)

    # 3. ADR-043 256 members cap vs local 2,048 observations
    many_obs = copy.deepcopy(golden_capsule)
    many_obs["observations"] = [
        {**golden_capsule["observations"][0], "sequence": str(i + 1)} for i in range(257)
    ]
    raw_257 = canonical_json_bytes(many_obs)
    parse_unsigned_evidence_submission(raw_257, cloud_sync=False)  # Local allows up to 2,048
    with pytest.raises(IntegrityError):
        parse_unsigned_evidence_submission(raw_257, cloud_sync=True)  # Cloud caps at 256

    # 4. Canonical subobject cap 245,760 checked explicitly
    assert len(canonical_evidence_subobject_bytes(golden_capsule)) <= EVIDENCE_CANONICAL_MAX_BYTES

    # 5. Finalized payload cap 266,240 + 1 rejected
    signer = FakeCloudP256Signer("btm_dev")
    with pytest.raises(IntegrityError):
        build_signed_envelope(finalized_payload_bytes=b"x" * (SIGNED_PAYLOAD_MAX_BYTES + 1), signer=signer)
