import pytest
from httpx import AsyncClient


class TestRoot:
    async def test_root_returns_metadata(self, client: AsyncClient):
        resp = await client.get("/")
        assert resp.status_code == 200
        data = resp.json()
        assert data["name"] == "ChatGPT Clone API"
        assert "version" in data
        assert "env" in data
