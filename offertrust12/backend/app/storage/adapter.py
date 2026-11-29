"""Storage adapter: local filesystem + presigned HMAC URLs."""
from __future__ import annotations

import time
from pathlib import Path

from app.core.config import settings
from app.core.exceptions import NotFoundError
from app.core.security import sign_storage_url, verify_storage_signature


class LocalStorageAdapter:
    """Saves files under LOCAL_STORAGE_DIR and generates HMAC-signed download URLs."""

    def __init__(self):
        self._base = Path(settings.LOCAL_STORAGE_DIR)
        self._base.mkdir(parents=True, exist_ok=True)

    def put(self, key: str, data: bytes, content_type: str = "application/octet-stream") -> None:
        path = self._base / key
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)

    def get(self, key: str) -> bytes:
        path = self._base / key
        if not path.exists():
            raise NotFoundError(f"Storage object not found: {key}")
        return path.read_bytes()

    def delete(self, key: str) -> None:
        path = self._base / key
        if path.exists():
            path.unlink()

    def generate_download_url(self, key: str, expires_in: int = 3600) -> str:
        """Return a signed URL that is valid for `expires_in` seconds."""
        expires_at = int(time.time()) + expires_in
        sig = sign_storage_url(key, expires_at)
        return f"/api/v1/storage/download?key={key}&expires={expires_at}&sig={sig}"

    def verify_download_url(self, key: str, expires_at: int, sig: str) -> bool:
        return verify_storage_signature(key, expires_at, sig)


class S3StorageAdapter:
    """AWS S3 / S3-compatible presigned URL adapter."""

    def __init__(self):
        try:
            import boto3
            self._s3 = boto3.client(
                "s3",
                region_name=settings.S3_REGION,
                endpoint_url=settings.S3_ENDPOINT_URL or None,
            )
        except ImportError:
            raise RuntimeError("boto3 is required for S3 storage. Install it with: pip install boto3")

    def put(self, key: str, data: bytes, content_type: str = "application/octet-stream") -> None:
        self._s3.put_object(
            Bucket=settings.S3_BUCKET_NAME,
            Key=key,
            Body=data,
            ContentType=content_type,
        )

    def get(self, key: str) -> bytes:
        resp = self._s3.get_object(Bucket=settings.S3_BUCKET_NAME, Key=key)
        return resp["Body"].read()

    def delete(self, key: str) -> None:
        self._s3.delete_object(Bucket=settings.S3_BUCKET_NAME, Key=key)

    def generate_download_url(self, key: str, expires_in: int = 3600) -> str:
        return self._s3.generate_presigned_url(
            "get_object",
            Params={"Bucket": settings.S3_BUCKET_NAME, "Key": key},
            ExpiresIn=expires_in,
        )


def get_storage_adapter() -> LocalStorageAdapter | S3StorageAdapter:
    if settings.STORAGE_BACKEND == "s3":
        return S3StorageAdapter()
    return LocalStorageAdapter()


_adapter = None


def storage() -> LocalStorageAdapter | S3StorageAdapter:
    global _adapter
    if _adapter is None:
        _adapter = get_storage_adapter()
    return _adapter
