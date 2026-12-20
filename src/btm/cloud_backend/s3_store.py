"""Narrow AWS S3 adapter implementing conditional immutable PutObject (Doc 19 §11)."""

from __future__ import annotations

from typing import Any

from btm.cloud_backend.ports import S3PutResult


class S3ObjectStore:
    """Private SSE-S3 AES256 object store with IfNoneMatch='*' conditional writes."""

    def __init__(self, client: Any, bucket: str) -> None:
        self._client = client
        self._bucket = bucket

    def put_if_absent(self, key: str, body: bytes) -> S3PutResult:
        try:
            self._client.put_object(
                Bucket=self._bucket,
                Key=key,
                Body=body,
                ContentType="application/json",
                ServerSideEncryption="AES256",
                IfNoneMatch="*",
            )
        except Exception as exc:
            resp = getattr(exc, "response", {})
            code = str(resp.get("Error", {}).get("Code", ""))
            status = resp.get("ResponseMetadata", {}).get("HTTPStatusCode")
            if code in ("PreconditionFailed", "412") or status == 412:
                return S3PutResult(created=False)
            raise
        return S3PutResult(created=True)

    def get_bytes(self, key: str) -> bytes | None:
        try:
            resp = self._client.get_object(Bucket=self._bucket, Key=key)
        except Exception as exc:
            err = getattr(exc, "response", {}).get("Error", {})
            if str(err.get("Code", "")) in ("NoSuchKey", "404"):
                return None
            raise
        data: bytes = resp["Body"].read()
        return data
