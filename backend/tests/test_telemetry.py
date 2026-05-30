"""OpenTelemetry setup tests."""

import pytest
from fastapi import FastAPI

from app.core.config import get_settings
from app.core.telemetry import setup_telemetry, shutdown_telemetry, traces_enabled


def _clear_settings() -> None:
    get_settings.cache_clear()  # type: ignore[attr-defined]


@pytest.fixture(autouse=True)
def _reset_telemetry():
    shutdown_telemetry()
    yield
    shutdown_telemetry()


def test_traces_disabled_without_endpoint(monkeypatch):
    monkeypatch.setenv("OTEL_EXPORTER_OTLP_ENDPOINT", "")
    monkeypatch.setenv("OTEL_TRACES_ENABLED", "auto")
    _clear_settings()
    assert traces_enabled() is False


def test_otlp_endpoint_normalization(monkeypatch):
    monkeypatch.setenv("OTEL_EXPORTER_OTLP_ENDPOINT", "http://localhost:4318")
    _clear_settings()
    assert get_settings().otlp_traces_endpoint() == "http://localhost:4318/v1/traces"
    _clear_settings()


def test_setup_noop_when_disabled(monkeypatch):
    monkeypatch.setenv("OTEL_EXPORTER_OTLP_ENDPOINT", "")
    monkeypatch.setenv("OTEL_TRACES_ENABLED", "never")
    _clear_settings()
    app = FastAPI()
    setup_telemetry(app)
    _clear_settings()
