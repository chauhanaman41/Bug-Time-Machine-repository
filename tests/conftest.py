"""Shared fictional test fixtures and in-memory cloud fakes (never uses real AWS or PII)."""

from __future__ import annotations

import copy
import datetime as dt
import threading
from pathlib import Path
from typing import Any

import pytest

from btm.cloud_backend.ports import S3PutResult
from btm.contracts.common import AttestationAuthority
from btm.errors import IntegrityError, SafeErrorCode
from btm.parameter_dictionary import DEMO_IMAGE_DIGEST, build_demo_srpd, dictionary_sha256
from btm.privacy import load_policy_file

REPO_ROOT = Path(__file__).resolve().parents[1]
GOLDEN_INCIDENT_ID = "00000000-0000-4000-8000-000000000001"
GOLDEN_CAPSULE_ID = "00000000-0000-4000-8000-000000000002"
GOLDEN_SHA256 = "11641ff6afbb0863ef639c903e19b6ec25bbefd990897a8720f4959557a896a1"

GOLDEN_CAPSULE_DOC13: dict[str, Any] = {
    "schema_version": "1.0",
    "artifact_kind": "evidence",
    "incident_id": GOLDEN_INCIDENT_ID,
    "capsule_id": GOLDEN_CAPSULE_ID,
    "created_at": "2026-12-11T00:00:00Z",
    "build": {
        "app_id": "demo_orders",
        "image_digest": "sha256:" + ("a" * 64),
        "platform": "linux/amd64",
        "policy_version": "1.0",
        "dictionary_id": "demo_srpd",
        "dictionary_sha256": "b" * 64,
        "profile_id": "boundary_v1",
        "profile_version": "1.0",
    },
    "failure": {
        "kind": "exception",
        "operation_id": 12,
        "exception_code": "exc_arithmetic",
        "phase": "handler",
        "frame_ids": [12, 18],
    },
    "observations": [
        {
            "event_type": 1,
            "producer_id": 7,
            "source_epoch": "00112233445566778899aabbccddeeff",
            "sequence": "1",
            "correlation_id": "11223344556677889900aabbccddeeff",
            "operation_id": 12,
            "age_ms": 25,
            "features": [[4, 0, 3]],
        },
        {
            "event_type": 3,
            "producer_id": 7,
            "source_epoch": "00112233445566778899aabbccddeeff",
            "sequence": "2",
            "correlation_id": "11223344556677889900aabbccddeeff",
            "operation_id": 12,
            "age_ms": 0,
            "features": [[5, 0, 1]],
        },
    ],
    "features": {
        "input": [[4, 0, 3]],
        "state": [],
        "environment": [],
        "dependency_calls": [],
    },
    "completeness": {
        "status": "complete",
        "required": [
            {"ref": "input", "status": "observed"},
            {"ref": "failure", "status": "observed"},
        ],
        "sequence_gaps_detected": False,
        "known_drops": False,
    },
    "replay_requirements": {
        "profile_id": "boundary_v1",
        "requires_state_fixture": False,
        "requires_dependency_mocks": False,
        "isolation_class": "restricted_container",
    },
}


class FakeClock:
    def __init__(self, moment: dt.datetime | None = None) -> None:
        self._now = moment or dt.datetime(2026, 12, 11, 0, 1, 0, tzinfo=dt.timezone.utc)

    def now(self) -> dt.datetime:
        return self._now

    def advance(self, seconds: int) -> None:
        self._now = self._now + dt.timedelta(seconds=seconds)


class FakeCloudP256Signer:
    """In-memory fake KMS signer enforcing DIGEST + P-256 ECDSA semantics for cloud tests."""

    def __init__(self, key_label: str = "btm_dev") -> None:
        from cryptography.hazmat.primitives import serialization
        from cryptography.hazmat.primitives.asymmetric import ec

        self._key = ec.generate_private_key(ec.SECP256R1())
        self._key_id = f"cloud:{key_label}"
        self._spki = self._key.public_key().public_bytes(
            encoding=serialization.Encoding.DER,
            format=serialization.PublicFormat.SubjectPublicKeyInfo,
        )
        self.digests_signed: list[bytes] = []

    @property
    def key_id(self) -> str:
        return self._key_id

    @property
    def authority(self) -> AttestationAuthority:
        return AttestationAuthority.CLOUD_POLICY_VALIDATION

    def public_key_spki_der(self) -> bytes:
        return self._spki

    def sign_digest(self, digest32: bytes) -> bytes:
        from cryptography.hazmat.primitives import hashes
        from cryptography.hazmat.primitives.asymmetric import ec, utils

        if len(digest32) != 32:
            raise IntegrityError(SafeErrorCode.CAP_INVALID_SIGNATURE, "Expected 32B digest.")
        self.digests_signed.append(digest32)
        return self._key.sign(digest32, ec.ECDSA(utils.Prehashed(hashes.SHA256())))


class FakeObjectStore:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._objects: dict[str, bytes] = {}
        self.put_attempts = 0
        self.conflict_count = 0

    def put_if_absent(self, key: str, body: bytes) -> S3PutResult:
        with self._lock:
            self.put_attempts += 1
            if key in self._objects:
                self.conflict_count += 1
                return S3PutResult(created=False)
            self._objects[key] = bytes(body)
            return S3PutResult(created=True)

    def get_bytes(self, key: str) -> bytes | None:
        with self._lock:
            data = self._objects.get(key)
            return bytes(data) if data is not None else None

    def corrupt_for_test(self, key: str, data: bytes) -> None:
        with self._lock:
            self._objects[key] = data

    def delete_for_test(self, key: str) -> None:
        with self._lock:
            self._objects.pop(key, None)


class FakeMetadataStore:
    """Thread-safe in-memory single-table DynamoDB fake enforcing conditions and transactions."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._items: dict[tuple[str, str], dict[str, Any]] = {}

    def seed_item(self, item: dict[str, Any]) -> None:
        with self._lock:
            self._items[(str(item["PK"]), str(item["SK"]))] = copy.deepcopy(item)

    def get_item(self, pk: str, sk: str) -> dict[str, Any] | None:
        with self._lock:
            found = self._items.get((pk, sk))
            return copy.deepcopy(found) if found is not None else None

    def put_incident_pending(self, item: dict[str, Any]) -> bool:
        with self._lock:
            key = (str(item["PK"]), str(item["SK"]))
            if key in self._items:
                return False
            self._items[key] = copy.deepcopy(item)
            return True

    def steal_expired_pending_lease(
        self,
        *,
        incident_id: str,
        expected_state_version: int,
        expected_lease_token: str,
        expected_submission_sha256: str,
        new_lease_token: str,
        new_lease_until_epoch: int,
        now_epoch: int,
    ) -> bool:
        with self._lock:
            key = (f"INCIDENT#{incident_id}", "META")
            item = self._items.get(key)
            if item is None:
                return False
            if (
                item.get("status") != "PENDING"
                or item.get("state_version") != expected_state_version
                or item.get("lease_token") != expected_lease_token
                or item.get("submission_sha256") != expected_submission_sha256
                or int(item.get("lease_until_epoch", 0)) >= now_epoch
                or int(item.get("expires_at", 0)) <= now_epoch
            ):
                return False
            item["lease_token"] = new_lease_token
            item["lease_until_epoch"] = new_lease_until_epoch
            item["state_version"] = expected_state_version + 1
            return True

    def finalize_incident_available(
        self,
        *,
        incident_id: str,
        expected_submission_sha256: str,
        expected_lease_token: str,
        expected_state_version: int,
        now_epoch: int,
        updates: dict[str, Any],
    ) -> bool:
        with self._lock:
            key = (f"INCIDENT#{incident_id}", "META")
            item = self._items.get(key)
            if item is None:
                return False
            if (
                item.get("status") != "PENDING"
                or item.get("submission_sha256") != expected_submission_sha256
                or item.get("lease_token") != expected_lease_token
                or item.get("state_version") != expected_state_version
                or int(item.get("lease_until_epoch", 0)) <= now_epoch
                or int(item.get("expires_at", 0)) <= now_epoch
            ):
                return False
            item.update(copy.deepcopy(updates))
            return True

    def query_incidents_gsi1(
        self,
        *,
        app_id: str,
        limit: int,
        start_key: dict[str, str] | None,
    ) -> tuple[list[dict[str, Any]], dict[str, str] | None]:
        with self._lock:
            gsi_pk = f"APP#{app_id}"
            matched = [
                copy.deepcopy(v) for v in self._items.values() if v.get("GSI1PK") == gsi_pk
            ]
            matched.sort(key=lambda x: str(x.get("GSI1SK", "")), reverse=True)
            if start_key is not None:
                marker = start_key.get("GSI1SK", "")
                matched = [x for x in matched if str(x.get("GSI1SK", "")) < marker]
            page = matched[:limit]
            last_key: dict[str, str] | None = None
            if len(matched) > limit and page:
                tail = page[-1]
                last_key = {
                    "GSI1PK": str(tail["GSI1PK"]),
                    "GSI1SK": str(tail["GSI1SK"]),
                    "PK": str(tail["PK"]),
                    "SK": str(tail["SK"]),
                }
            return page, last_key

    def query_replays(
        self,
        *,
        incident_id: str,
        limit: int,
        start_sk: str | None,
    ) -> tuple[list[dict[str, Any]], str | None]:
        with self._lock:
            pk = f"INCIDENT#{incident_id}"
            matched = [
                copy.deepcopy(v)
                for (ipk, isk), v in self._items.items()
                if ipk == pk and isk.startswith("REPLAY#")
            ]
            matched.sort(key=lambda x: str(x["SK"]))
            if start_sk is not None:
                matched = [x for x in matched if str(x["SK"]) > start_sk]
            page = matched[:limit]
            last_sk = str(page[-1]["SK"]) if len(matched) > limit and page else None
            return page, last_sk

    def transact_put_replay_report(
        self,
        *,
        incident_id: str,
        replay_id: str,
        now_epoch: int,
        max_reports: int,
        report_item: dict[str, Any],
    ) -> bool:
        with self._lock:
            meta_key = (f"INCIDENT#{incident_id}", "META")
            rep_key = (f"INCIDENT#{incident_id}", f"REPLAY#{replay_id}")
            meta = self._items.get(meta_key)
            if meta is None or rep_key in self._items:
                return False
            if meta.get("status") != "AVAILABLE" or int(meta.get("expires_at", 0)) <= now_epoch:
                return False
            count = int(meta.get("replay_count", 0))
            if count >= max_reports:
                return False
            meta["replay_count"] = count + 1
            self._items[rep_key] = copy.deepcopy(report_item)
            return True


@pytest.fixture
def demo_policy():
    return load_policy_file(REPO_ROOT / "policies" / "demo-policy.json")


@pytest.fixture
def demo_srpd():
    return build_demo_srpd(build_digest=DEMO_IMAGE_DIGEST)


@pytest.fixture
def demo_srpd_sha(demo_srpd):
    return dictionary_sha256(demo_srpd)


@pytest.fixture
def golden_capsule() -> dict[str, Any]:
    return copy.deepcopy(GOLDEN_CAPSULE_DOC13)
