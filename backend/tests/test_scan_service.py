"""ClamAV scan service tests."""

import pytest

from app.core.config import get_settings
from app.services.scan_service import (
    EICAR_TEST_STRING,
    ScanBlockedError,
    _interpret_scan_response,
    scan_bytes,
)


def _clear_settings() -> None:
    get_settings.cache_clear()  # type: ignore[attr-defined]


@pytest.fixture(autouse=True)
def _reset_env(monkeypatch):
    monkeypatch.setenv("CLAMAV_ENABLED", "auto")
    monkeypatch.setenv("CLAMAV_HOST", "127.0.0.1")
    monkeypatch.setenv("CLAMAV_PORT", "3310")
    _clear_settings()
    yield
    _clear_settings()


def test_interpret_ok():
    _interpret_scan_response("stream: OK")


def test_interpret_found():
    with pytest.raises(ScanBlockedError) as exc:
        _interpret_scan_response("stream: Eicar-Test-Signature FOUND")
    assert exc.value.reason == "malware"


def test_auto_skips_when_clamav_down(monkeypatch):
    monkeypatch.setenv("CLAMAV_ENABLED", "auto")
    monkeypatch.setattr("app.services.scan_service._ping_clamd", lambda *_args: False)
    _clear_settings()
    scan_bytes(b"clean file content", source="test")


def test_always_raises_when_clamav_down(monkeypatch):
    monkeypatch.setenv("CLAMAV_ENABLED", "always")
    monkeypatch.setattr("app.services.scan_service._ping_clamd", lambda *_args: False)
    _clear_settings()
    with pytest.raises(ScanBlockedError) as exc:
        scan_bytes(b"data", source="test")
    assert exc.value.reason == "scan_unavailable"


def test_never_skips_even_eicar(monkeypatch):
    monkeypatch.setenv("CLAMAV_ENABLED", "never")
    _clear_settings()
    scan_bytes(EICAR_TEST_STRING.encode("ascii"), source="test")
