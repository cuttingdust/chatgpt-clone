import pytest

from app.services.search_service import mock_web_search


@pytest.mark.asyncio
async def test_mock_web_search():
    out = mock_web_search("test query")
    assert "test query" in out
    assert "Mock" in out
