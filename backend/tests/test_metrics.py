"""Prometheus /metrics endpoint tests."""

from httpx import AsyncClient


class TestPrometheusMetrics:
    async def test_metrics_returns_prometheus_format(self, client: AsyncClient):
        # Warm middleware counters
        await client.get("/health/live")

        resp = await client.get("/metrics")
        assert resp.status_code == 200
        assert "text/plain" in resp.headers.get("content-type", "")
        body = resp.text
        assert "http_requests_total" in body
        assert "http_request_duration_seconds" in body
        assert "app_info" in body

    async def test_metrics_not_counted_in_request_total(self, client: AsyncClient):
        before = (await client.get("/metrics")).text
        await client.get("/metrics")
        after = (await client.get("/metrics")).text
        # /metrics itself is excluded from http_requests_total
        assert before.count('path="/metrics"') == after.count('path="/metrics"')
