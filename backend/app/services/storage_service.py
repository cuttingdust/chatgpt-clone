"""
MinIO-backed object storage service.

Responsibilities:
- Lazily build a MinIO client from settings
- Ensure the bucket exists (and is public-read for `avatars/` prefix in dev)
- Issue presigned PUT URLs for direct browser upload
- Build the eventual public GET URL the frontend stores on the user record

Why a separate "public" URL vs the backend endpoint:
- backend ↔ MinIO uses MINIO_ENDPOINT (e.g. `minio:9000` in docker, or
  `localhost:9000` in dev). Presigned URLs are signed using THIS endpoint
  because that's the host the client will hit.
- For the *browser* in dev, the signing endpoint and the browser-facing
  endpoint happen to coincide (localhost:9000). For prod we expose
  MINIO_PUBLIC_URL separately so the frontend gets a CDN/S3 URL.
"""

from __future__ import annotations

import datetime as dt
import json
import logging
import re
import uuid
from typing import BinaryIO
from urllib.parse import quote

import urllib3
from minio import Minio
from minio.error import S3Error

from app.core.config import get_settings

logger = logging.getLogger(__name__)

_AVATAR_ALLOWED_TYPES = {"image/jpeg", "image/png", "image/webp"}
_AVATAR_MAX_BYTES = 2 * 1024 * 1024  # 2 MiB
_DOC_ALLOWED_TYPES = {
    "application/pdf",
    "text/markdown",
    "text/plain",
    "text/x-markdown",
}
_DOC_MAX_BYTES = 20 * 1024 * 1024  # 20 MiB
_CHAT_ATTACHMENT_MAX_BYTES = 20 * 1024 * 1024  # 20 MiB
_SAFE_NAME_RE = re.compile(r"[^a-zA-Z0-9._-]+")

# Module-level cached client; rebuilt if settings change
_client_cache: tuple[Minio, str] | None = None
_client_cache_key: tuple[str, str, str, bool, str] | None = None


def _client() -> tuple[Minio, str]:
    """Return (client, bucket). Built lazily; safe to call repeatedly."""
    global _client_cache, _client_cache_key
    s = get_settings()
    cache_key = (
        s.MINIO_ENDPOINT,
        s.MINIO_ROOT_USER,
        s.MINIO_ROOT_PASSWORD,
        s.MINIO_USE_SSL,
        s.MINIO_BUCKET,
    )
    if _client_cache is not None and _client_cache_key == cache_key:
        return _client_cache

    http_client = urllib3.PoolManager(
        timeout=urllib3.Timeout(connect=3.0, read=10.0),
        retries=urllib3.Retry(total=1, connect=1, read=1, redirect=0),
    )
    client = Minio(
        s.MINIO_ENDPOINT,
        access_key=s.MINIO_ROOT_USER,
        secret_key=s.MINIO_ROOT_PASSWORD,
        secure=s.MINIO_USE_SSL,
        http_client=http_client,
    )
    _client_cache = (client, s.MINIO_BUCKET)
    _client_cache_key = cache_key
    return _client_cache


def reset_client_cache() -> None:
    """Test hook — drop cached client so settings overrides take effect."""
    global _client_cache, _client_cache_key
    _client_cache = None
    _client_cache_key = None


def ensure_bucket() -> None:
    """Create bucket if missing, and grant public-read for `avatars/*`."""
    client, bucket = _client()
    try:
        if not client.bucket_exists(bucket):
            client.make_bucket(bucket)
            logger.info("created bucket %s", bucket)
    except S3Error as e:
        logger.warning("ensure_bucket: bucket_exists/create failed: %s", e)
        return

    # In dev: avatars + generated images are public-readable for <img src=...>.
    policy = {
        "Version": "2012-10-17",
        "Statement": [
            {
                "Effect": "Allow",
                "Principal": {"AWS": ["*"]},
                "Action": ["s3:GetObject"],
                "Resource": [
                    f"arn:aws:s3:::{bucket}/avatars/*",
                    f"arn:aws:s3:::{bucket}/generated/*",
                ],
            }
        ],
    }
    try:
        client.set_bucket_policy(bucket, json.dumps(policy))
    except S3Error as e:
        logger.warning("ensure_bucket: set_bucket_policy failed: %s", e)


def _safe_filename(name: str) -> str:
    """Strip path separators / weird chars from user-supplied filename."""
    base = name.rsplit("/", 1)[-1].rsplit("\\", 1)[-1]
    cleaned = _SAFE_NAME_RE.sub("_", base)
    return cleaned[:80] or "file"


def content_disposition_header(disposition: str, filename: str) -> str:
    """Build a latin-1-safe Content-Disposition value (RFC 5987 for Unicode names)."""
    base, dot, ext = filename.rpartition(".")
    ascii_base = "".join(
        c if ord(c) < 128 and c not in {'"', "\\", ";"} else "_" for c in base
    ).strip("._")
    ascii_ext = ext if ext.isascii() else ""
    ascii_name = _safe_filename(
        f"{ascii_base or 'download'}.{ascii_ext}" if ascii_ext else (ascii_base or "download")
    )
    encoded = quote(filename, safe="")
    return f'{disposition}; filename="{ascii_name}"; filename*=UTF-8\'\'{encoded}'


def avatar_object_key(user_id: str, filename: str) -> str:
    """Compose the object key for a user's avatar upload."""
    safe = _safe_filename(filename)
    return f"avatars/{user_id}/{uuid.uuid4().hex}_{safe}"


def document_object_key(kb_id: str, document_id: str, filename: str) -> str:
    safe = _safe_filename(filename)
    return f"knowledge/{kb_id}/{document_id}/{safe}"


def attachment_object_key(user_id: str, attachment_id: str, filename: str) -> str:
    safe = _safe_filename(filename)
    return f"attachments/{user_id}/{attachment_id}/{safe}"


def generated_image_object_key(image_id: str) -> str:
    return f"generated/{image_id}.png"


def validate_chat_attachment(content_type: str, size_bytes: int, filename: str) -> None:
    """Permissive validation for chat uploads — any format, size cap only."""
    _ = content_type  # accept any MIME; browser may send application/octet-stream
    if not filename.strip():
        raise ValueError("filename is required")
    if size_bytes <= 0 or size_bytes > _CHAT_ATTACHMENT_MAX_BYTES:
        raise ValueError(
            f"size {size_bytes} bytes out of range (1..{_CHAT_ATTACHMENT_MAX_BYTES})"
        )


def validate_document_upload(content_type: str, size_bytes: int, filename: str) -> None:
    """Raise ValueError when file metadata is not allowed for RAG ingestion."""
    allowed = set(_DOC_ALLOWED_TYPES)
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    ext_ok = ext in {"pdf", "md", "markdown", "txt"}
    if content_type not in allowed and not ext_ok:
        raise ValueError(
            f"Unsupported content_type {content_type!r}; "
            f"allowed: PDF / Markdown / plain text"
        )
    if size_bytes <= 0 or size_bytes > _DOC_MAX_BYTES:
        raise ValueError(
            f"size {size_bytes} bytes out of range (1..{_DOC_MAX_BYTES})"
        )


def validate_avatar_upload(content_type: str, size_bytes: int) -> None:
    """Raise ValueError on invalid avatar upload metadata."""
    if content_type not in _AVATAR_ALLOWED_TYPES:
        raise ValueError(
            f"Unsupported content_type {content_type!r}; "
            f"allowed: {sorted(_AVATAR_ALLOWED_TYPES)}"
        )
    if size_bytes <= 0 or size_bytes > _AVATAR_MAX_BYTES:
        raise ValueError(
            f"size {size_bytes} bytes out of range (1..{_AVATAR_MAX_BYTES})"
        )


def _rewrite_host_for_browser(signed_url: str) -> str:
    """Replace the MINIO_ENDPOINT host with MINIO_PUBLIC_URL host.

    When backend runs inside docker-compose, MINIO_ENDPOINT is `minio:9000`
    (the container hostname) — the signing uses that host, but the browser
    can only reach the published port `localhost:9000`. This rewrites the
    host while preserving the AWS SigV4 signature (which signs the host
    header — so the browser MUST send `Host: <signed_host>` for the PUT
    to succeed; MinIO is permissive about this in practice).
    """
    from urllib.parse import urlparse, urlunparse

    s = get_settings()
    parsed = urlparse(signed_url)
    target = urlparse(s.MINIO_PUBLIC_URL)
    if not target.netloc or parsed.netloc == target.netloc:
        return signed_url
    return urlunparse(parsed._replace(scheme=target.scheme, netloc=target.netloc))


def presign_put_url(object_key: str, expires_seconds: int | None = None) -> str:
    """Build a presigned PUT URL the browser uses to upload directly."""
    s = get_settings()
    client, bucket = _client()
    expires = expires_seconds or s.MINIO_PRESIGN_EXPIRES
    raw = client.presigned_put_object(
        bucket, object_key, expires=dt.timedelta(seconds=expires)
    )
    return _rewrite_host_for_browser(raw)


def presign_get_url(object_key: str, expires_seconds: int | None = None) -> str:
    """Build a presigned GET URL for private objects (knowledge/* docs)."""
    s = get_settings()
    client, bucket = _client()
    expires = expires_seconds or s.MINIO_PRESIGN_EXPIRES
    raw = client.presigned_get_object(
        bucket, object_key, expires=dt.timedelta(seconds=expires)
    )
    return _rewrite_host_for_browser(raw)


def object_exists(object_key: str) -> bool:
    client, bucket = _client()
    try:
        client.stat_object(bucket, object_key)
        return True
    except S3Error:
        return False


def delete_object(object_key: str) -> None:
    """Remove object from bucket; logs and swallows errors (best-effort cleanup)."""
    client, bucket = _client()
    try:
        client.remove_object(bucket, object_key)
    except Exception as e:
        logger.warning("delete_object failed for %s: %s", object_key, e)


def read_object(object_key: str) -> tuple[bytes, str | None]:
    """Read full object bytes from MinIO (documents are capped at 20 MiB)."""
    client, bucket = _client()
    try:
        response = client.get_object(bucket, object_key)
    except S3Error as e:
        raise ValueError(f"Object not readable: {e}") from e
    try:
        data = response.read()
        content_type = response.headers.get("Content-Type") if response.headers else None
        return data, content_type
    finally:
        response.close()
        response.release_conn()


def public_url(object_key: str) -> str:
    """Browser-facing URL for a publicly-readable object (avatars/*)."""
    s = get_settings()
    base = s.MINIO_PUBLIC_URL.rstrip("/")
    return f"{base}/{s.MINIO_BUCKET}/{object_key}"


def put_object(object_key: str, data: BinaryIO, length: int, content_type: str) -> None:
    """Direct server-side put (used by tests and small admin uploads)."""
    client, bucket = _client()
    client.put_object(bucket, object_key, data, length=length, content_type=content_type)
