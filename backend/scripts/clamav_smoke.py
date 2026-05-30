"""ClamAV EICAR smoke test (Phase 6.3) — requires clamd reachable."""

from __future__ import annotations

import sys
import time

from app.core.config import get_settings
from app.services.scan_service import (
    EICAR_TEST_STRING,
    ScanBlockedError,
    _ping_clamd,
    scan_bytes,
)

_WAIT_SECONDS = 180
_POLL_INTERVAL = 3.0


def _wait_for_clamd() -> bool:
    settings = get_settings()
    host = settings.CLAMAV_HOST.strip() or "localhost"
    port = settings.CLAMAV_PORT
    timeout = min(settings.CLAMAV_TIMEOUT_SECONDS, 5.0)
    deadline = time.monotonic() + _WAIT_SECONDS
    print(f"→ waiting for ClamAV at {host}:{port} (up to {_WAIT_SECONDS}s)...")
    while time.monotonic() < deadline:
        if _ping_clamd(host, port, timeout):
            print(f"OK: ClamAV ready at {host}:{port}")
            return True
        time.sleep(_POLL_INTERVAL)
    return False


def main() -> int:
    settings = get_settings()
    if settings.CLAMAV_ENABLED == "never":
        print("FAIL: CLAMAV_ENABLED=never — set always or auto for this smoke test")
        return 1

    if not _wait_for_clamd():
        print(f"FAIL: ClamAV not ready on {settings.CLAMAV_HOST}:{settings.CLAMAV_PORT}")
        return 1

    try:
        scan_bytes(EICAR_TEST_STRING.encode("ascii"), source="smoke")
    except ScanBlockedError:
        print("OK: EICAR blocked")
        return 0
    except Exception as exc:
        print(f"FAIL: unexpected scan error: {exc}")
        return 1

    print("FAIL: EICAR was not blocked — check ClamAV virus definitions")
    return 1


if __name__ == "__main__":
    sys.exit(main())
