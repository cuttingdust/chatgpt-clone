"""Sandbox service tests."""

import pytest

from app.core.config import get_settings
from app.services import sandbox_service


def _clear() -> None:
    get_settings.cache_clear()  # type: ignore[attr-defined]


def test_extract_run_python(monkeypatch):
    monkeypatch.setenv("SANDBOX_MOCK_MODE", "always")
    _clear()
    code = sandbox_service.extract_python_run("/run python print(1+1)")
    assert code == "print(1+1)"
    _clear()


def test_extract_fenced_block(monkeypatch):
    monkeypatch.setenv("SANDBOX_MOCK_MODE", "always")
    _clear()
    code = sandbox_service.extract_python_run("```python\nprint('hi')\n```")
    assert code == "print('hi')"
    _clear()


@pytest.mark.asyncio
async def test_rejects_forbidden_import(monkeypatch):
    monkeypatch.setenv("SANDBOX_MOCK_MODE", "always")
    _clear()
    with pytest.raises(ValueError, match="不允许"):
        await sandbox_service.run_python("import os\nprint(1)")
    _clear()


@pytest.mark.asyncio
async def test_mock_run_python(monkeypatch):
    monkeypatch.setenv("SANDBOX_MOCK_MODE", "always")
    _clear()
    out = await sandbox_service.run_python("print(2+2)")
    assert "4" in out
    _clear()


@pytest.mark.asyncio
async def test_check_sandbox_mock(monkeypatch):
    monkeypatch.setenv("SANDBOX_MOCK_MODE", "always")
    _clear()
    status, detail = await sandbox_service.check_sandbox_tool()
    assert status == "ok"
    assert "42" in detail or "mock" in detail
    _clear()
