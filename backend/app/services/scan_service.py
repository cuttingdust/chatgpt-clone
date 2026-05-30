"""ClamAV file scanning for uploads (Phase 6.3)."""

from __future__ import annotations

import asyncio
import logging
import socket
import struct
from typing import Literal

from app.core.config import get_settings

logger = logging.getLogger(__name__)

ScanReason = Literal["malware", "scan_unavailable"]

# Standard EICAR test string (safe — not real malware).
EICAR_TEST_STRING = (
    r"X5O!P%@AP[4\PZX54(P^)7CC)7}$EICAR-STANDARD-ANTIVIRUS-TEST-FILE!$H+H*"
)


class ScanBlockedError(Exception):
    """Raised when a file fails virus scan or scanning is required but unavailable."""

    def __init__(self, reason: ScanReason, detail: str) -> None:
        self.reason = reason
        self.detail = detail
        super().__init__(detail)


def clamav_enabled() -> bool:
    settings = get_settings()
    mode = settings.CLAMAV_ENABLED
    if mode == "always":
        return True
    if mode == "never":
        return False
    return True  # auto: scan when daemon reachable


def _clamav_required() -> bool:
    return get_settings().CLAMAV_ENABLED == "always"


def _ping_clamd(host: str, port: int, timeout: float) -> bool:
    try:
        with socket.create_connection((host, port), timeout=timeout) as sock:
            sock.sendall(b"zPING\0")
            sock.settimeout(timeout)
            data = sock.recv(64)
        return b"PONG" in data
    except OSError:
        return False


def _scan_bytes_sync(data: bytes, *, host: str, port: int, timeout: float) -> str:
    """Return clamd response line (e.g. 'stream: OK')."""
    with socket.create_connection((host, port), timeout=timeout) as sock:
        sock.settimeout(timeout)
        sock.sendall(b"zINSTREAM\0")
        chunk_size = 64 * 1024
        offset = 0
        while offset < len(data):
            chunk = data[offset : offset + chunk_size]
            sock.sendall(struct.pack(">I", len(chunk)) + chunk)
            offset += len(chunk)
        sock.sendall(struct.pack(">I", 0))
        response = sock.recv(4096).decode("utf-8", errors="replace").strip()
    return response


def _interpret_scan_response(response: str) -> None:
    upper = response.upper()
    if "FOUND" in upper:
        from app.core.metrics import record_security_block

        record_security_block("malware", source="upload")
        raise ScanBlockedError("malware", "文件未通过病毒扫描，已被拒绝。")
    if "OK" in upper or "CLEAN" in upper:
        return
    raise ScanBlockedError("scan_unavailable", f"ClamAV 返回异常: {response[:200]}")


def scan_bytes(data: bytes, *, filename: str = "", source: str = "upload") -> None:
    """Scan bytes with ClamAV. No-op when disabled/unreachable in auto mode."""
    if not clamav_enabled() and get_settings().CLAMAV_ENABLED == "never":
        return

    settings = get_settings()
    host = settings.CLAMAV_HOST.strip() or "localhost"
    port = settings.CLAMAV_PORT
    timeout = settings.CLAMAV_TIMEOUT_SECONDS

    if not _ping_clamd(host, port, timeout):
        if _clamav_required():
            from app.core.metrics import record_security_block

            record_security_block("scan_unavailable", source=source)
            raise ScanBlockedError(
                "scan_unavailable",
                "病毒扫描服务不可用，请稍后重试。",
            )
        logger.debug("ClamAV unreachable — skipping scan (auto mode)", extra={"host": host})
        return

    try:
        response = _scan_bytes_sync(data, host=host, port=port, timeout=timeout)
    except OSError as exc:
        if _clamav_required():
            raise ScanBlockedError(
                "scan_unavailable",
                "病毒扫描失败，请稍后重试。",
            ) from exc
        logger.warning("ClamAV scan failed (auto skip)", exc_info=exc)
        return

    _interpret_scan_response(response)


async def scan_bytes_async(data: bytes, *, filename: str = "", source: str = "upload") -> None:
    await asyncio.to_thread(scan_bytes, data, filename=filename, source=source)


async def check_clamav_health() -> tuple[str, str | None]:
    """Return (status, detail) for /health/security."""
    settings = get_settings()
    if settings.CLAMAV_ENABLED == "never":
        return "degraded", "ClamAV disabled (CLAMAV_ENABLED=never)"

    host = settings.CLAMAV_HOST.strip() or "localhost"
    port = settings.CLAMAV_PORT
    timeout = settings.CLAMAV_TIMEOUT_SECONDS
    ok = await asyncio.to_thread(_ping_clamd, host, port, timeout)
    if ok:
        return "ok", f"{host}:{port}"
    if settings.CLAMAV_ENABLED == "always":
        return "down", f"ClamAV unreachable at {host}:{port}"
    return "degraded", f"ClamAV unreachable at {host}:{port} (auto mode skips scan)"
