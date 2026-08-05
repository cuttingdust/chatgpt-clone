"""Prometheus metrics (Phase 6.2)."""

from __future__ import annotations

import time
from collections.abc import Callable

from prometheus_client import CONTENT_TYPE_LATEST, Counter, Gauge, Histogram, generate_latest
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

# ---------- Metric definitions ----------

HTTP_REQUESTS_TOTAL = Counter(
    "http_requests_total",
    "Total HTTP requests",
    ["method", "path", "status"],
)

HTTP_REQUEST_DURATION_SECONDS = Histogram(
    "http_request_duration_seconds",
    "HTTP request latency in seconds",
    ["method", "path"],
    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0, 30.0),
)

APP_INFO = Gauge(
    "app_info",
    "Application build info (always 1)",
    ["version", "env"],
)

SECURITY_BLOCKS_TOTAL = Counter(
    "security_blocks_total",
    "Security layer blocks",
    ["reason", "source"],
)

COMPLIANCE_ACTIONS_TOTAL = Counter(
    "compliance_actions_total",
    "Compliance export/delete actions",
    ["action", "source"],
)

_SKIP_PATH_PREFIXES = ("/metrics", "/health/live")


def _route_template(request: Request) -> str:
    route = request.scope.get("route")
    if route is not None and getattr(route, "path", None):
        return route.path
    return request.url.path


def _should_skip(path: str) -> bool:
    return any(path == p or path.startswith(f"{p}/") for p in _SKIP_PATH_PREFIXES)


class PrometheusMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        if _should_skip(request.url.path):
            return await call_next(request)

        method = request.method
        path = _route_template(request)
        start = time.perf_counter()
        status_code = 500
        try:
            response = await call_next(request)
            status_code = response.status_code
            return response
        finally:
            elapsed = time.perf_counter() - start
            status = str(status_code)
            HTTP_REQUESTS_TOTAL.labels(method=method, path=path, status=status).inc()
            HTTP_REQUEST_DURATION_SECONDS.labels(method=method, path=path).observe(elapsed)


def metrics_response() -> Response:
    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)


def set_app_info(*, version: str, env: str) -> None:
    APP_INFO.labels(version=version, env=env).set(1)


def record_security_block(reason: str, *, source: str = "unknown") -> None:
    SECURITY_BLOCKS_TOTAL.labels(reason=reason, source=source).inc()


def record_compliance_action(action: str, *, source: str = "unknown") -> None:
    COMPLIANCE_ACTIONS_TOTAL.labels(action=action, source=source).inc()
