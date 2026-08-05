import pytest

from app.services.tool_service import (
    execute_tool,
    extract_calculator_expression,
    extract_search_query,
    safe_calculate,
)


class TestCalculatorTool:
    def test_safe_calculate_basic(self):
        assert safe_calculate("1+2*3") == "7"
        assert safe_calculate("(10+5)/3") == "5"

    def test_rejects_unsafe_chars(self):
        with pytest.raises(ValueError, match="不允许"):
            safe_calculate("__import__('os')")

    def test_execute_tool(self):
        assert execute_tool("calculator", {"expression": "2+2"}) == "4"

    def test_extract_expression_patterns(self):
        assert extract_calculator_expression("计算 123+456") == "123+456"
        assert extract_calculator_expression("calc: (1+2)*4") == "(1+2)*4"
        assert extract_calculator_expression("100/5=?") == "100/5"
        assert extract_calculator_expression("你好") is None

    def test_extract_search_query(self):
        assert extract_search_query("搜索 今天上海天气") == "今天上海天气"
        assert extract_search_query("search: LiteLLM Tavily") == "LiteLLM Tavily"
        assert extract_search_query("计算 1+2") is None
