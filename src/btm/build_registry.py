"""Trusted local build registry lookup (Doc 15 §4.1). Never trusts capsule URIs."""

from __future__ import annotations

from btm.contracts.builds import BuildRecord
from btm.contracts.common import IMAGE_DIGEST_RE, PLATFORM_LINUX_AMD64
from btm.errors import IntegrityError, SafeErrorCode


class LocalBuildRegistry:
    """Host-controlled registry mapping `(app_id, image_manifest_digest)` to approved records."""

    def __init__(self, records: tuple[BuildRecord, ...] = ()) -> None:
        self._by_key: dict[tuple[str, str], BuildRecord] = {}
        for rec in records:
            self.register(rec)

    def register(self, record: BuildRecord) -> None:
        if record.platform != PLATFORM_LINUX_AMD64:
            raise IntegrityError(
                SafeErrorCode.PLATFORM_UNSUPPORTED, "Only linux/amd64 builds are supported."
            )
        if not IMAGE_DIGEST_RE.fullmatch(record.image_manifest_digest):
            raise IntegrityError(
                SafeErrorCode.CAP_UNAUTHORIZED_BUILD, "Build must pin sha256 manifest digest."
            )
        self._by_key[(record.app_id, record.image_manifest_digest)] = record

    def resolve(self, app_id: str, image_manifest_digest: str) -> BuildRecord:
        record = self._by_key.get((app_id, image_manifest_digest))
        if record is None:
            raise IntegrityError(
                SafeErrorCode.CAP_UNAUTHORIZED_BUILD,
                "Build digest is not registered in trusted registry.",
            )
        if record.status != "active":
            raise IntegrityError(
                SafeErrorCode.CAP_UNAUTHORIZED_BUILD,
                "Registered build is revoked or inactive.",
            )
        return record

    def is_active(self, app_id: str, image_manifest_digest: str) -> bool:
        rec = self._by_key.get((app_id, image_manifest_digest))
        return rec is not None and rec.status == "active"
