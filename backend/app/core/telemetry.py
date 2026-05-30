"""OpenTelemetry tracing (Phase 6.2) — optional OTLP export to Jaeger."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from app.core.config import get_settings

if TYPE_CHECKING:
    from fastapi import FastAPI

logger = logging.getLogger(__name__)

_tracer_provider = None
_instrumented = False


def traces_enabled() -> bool:
    settings = get_settings()
    mode = settings.OTEL_TRACES_ENABLED
    if mode == "always":
        return True
    if mode == "never":
        return False
    return bool(settings.otlp_traces_endpoint())


def setup_telemetry(app: FastAPI) -> None:
    """Install FastAPI + httpx instrumentation when OTLP endpoint is configured."""
    global _tracer_provider, _instrumented

    if _instrumented or not traces_enabled():
        if not traces_enabled():
            logger.debug("OpenTelemetry tracing disabled (no OTLP endpoint)")
        return

    settings = get_settings()
    endpoint = settings.otlp_traces_endpoint()

    from opentelemetry import trace
    from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
    from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
    from opentelemetry.instrumentation.httpx import HTTPXClientInstrumentor
    from opentelemetry.sdk.resources import Resource
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import BatchSpanProcessor

    resource = Resource.create(
        {
            "service.name": settings.OTEL_SERVICE_NAME,
            "service.version": settings.APP_VERSION,
            "deployment.environment": settings.ENV,
        }
    )
    provider = TracerProvider(resource=resource)
    provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter(endpoint=endpoint)))
    trace.set_tracer_provider(provider)

    FastAPIInstrumentor.instrument_app(
        app,
        excluded_urls="/health/live,/health/ready,/metrics",
    )
    HTTPXClientInstrumentor().instrument()

    _tracer_provider = provider
    _instrumented = True
    logger.info("OpenTelemetry tracing enabled", extra={"otlp_endpoint": endpoint})


def shutdown_telemetry() -> None:
    """Flush pending spans on shutdown."""
    global _tracer_provider, _instrumented
    if _tracer_provider is not None:
        _tracer_provider.shutdown()
        _tracer_provider = None
    _instrumented = False
