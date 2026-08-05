"""Built-in agent tools (Phase 5.B)."""

from __future__ import annotations

import ast
import operator
import re
from typing import Any

_BIN_OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
    ast.USub: operator.neg,
    ast.UAdd: operator.pos,
}

_CALC_EXPR_RE = re.compile(r"^[\d\.\+\-\*/\(\)\s×÷]+$")

CALCULATOR_TOOL_SCHEMA: dict[str, Any] = {
    "type": "function",
    "function": {
        "name": "calculator",
        "description": "Evaluate a safe arithmetic expression (supports +, -, *, /, parentheses).",
        "parameters": {
            "type": "object",
            "properties": {
                "expression": {
                    "type": "string",
                    "description": "Arithmetic expression, e.g. (1+2)*3",
                }
            },
            "required": ["expression"],
        },
    },
}


WEB_SEARCH_TOOL_SCHEMA: dict[str, Any] = {
    "type": "function",
    "function": {
        "name": "web_search",
        "description": "Search the web for up-to-date information.",
        "parameters": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Search keywords or question"},
            },
            "required": ["query"],
        },
    },
}


def get_tool_schemas() -> list[dict[str, Any]]:
    from app.services.tool_registry import get_tool_schemas as registry_schemas

    return registry_schemas(fc_only=True)


def _eval_ast(node: ast.AST) -> float:
    if isinstance(node, ast.Expression):
        return _eval_ast(node.body)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return float(node.value)
    if isinstance(node, ast.UnaryOp) and type(node.op) in _BIN_OPS:
        return _BIN_OPS[type(node.op)](_eval_ast(node.operand))  # type: ignore[operator]
    if isinstance(node, ast.BinOp) and type(node.op) in _BIN_OPS:
        return _BIN_OPS[type(node.op)](_eval_ast(node.left), _eval_ast(node.right))  # type: ignore[operator]
    raise ValueError("不支持的表达式")


def safe_calculate(expression: str) -> str:
    expr = expression.strip().replace("×", "*").replace("÷", "/")
    if not expr or not _CALC_EXPR_RE.fullmatch(expr):
        raise ValueError("表达式含不允许的字符")
    if not re.search(r"\d", expr):
        raise ValueError("表达式需包含数字")
    tree = ast.parse(expr, mode="eval")
    value = _eval_ast(tree)
    if value.is_integer():
        return str(int(value))
    return str(round(value, 10)).rstrip("0").rstrip(".")


def execute_tool(name: str, arguments: dict[str, Any]) -> str:
    if name == "calculator":
        expression = arguments.get("expression")
        if not isinstance(expression, str) or not expression.strip():
            raise ValueError("expression is required")
        return safe_calculate(_extract_arithmetic_fragment(expression) or expression)
    if name == "web_search":
        raise ValueError("web_search requires async dispatch via tool_registry")
    raise ValueError(f"Unknown tool: {name}")


_CALC_PATTERNS: list[re.Pattern[str]] = [
    re.compile(r"(?:计算|算一下|算算|等于多少|多少是)[：:\s]*(.+)", re.I),
    re.compile(r"^calc[:\s]+(.+)", re.I),
    re.compile(r"^([\d\.\s\+\-\*\/\(\)×÷]+)\s*[=?？]*$"),
]


def _extract_arithmetic_fragment(candidate: str) -> str | None:
    normalized = (
        candidate.replace("乘以", "*")
        .replace("除以", "/")
        .replace("加上", "+")
        .replace("减去", "-")
        .replace("×", "*")
        .replace("÷", "/")
    )
    fragments = [part.strip() for part in re.findall(r"[\d\.\s\+\-\*\/\(\)]+", normalized)]
    valid = [
        part
        for part in fragments
        if re.search(r"\d", part) and re.search(r"[\+\-\*\/]", part)
    ]
    return max(valid, key=len) if valid else None


def extract_search_query(user_text: str) -> str | None:
    text = user_text.strip()
    if not text:
        return None
    patterns: list[re.Pattern[str]] = [
        re.compile(r"(?:搜索|联网查|联网搜索|帮我搜|查一下)[：:\s]+(.+)", re.I),
        re.compile(r"^search[:\s]+(.+)", re.I),
        re.compile(r"^/search\s+(.+)", re.I),
    ]
    for pattern in patterns:
        match = pattern.search(text)
        if match:
            q = match.group(1).strip()
            if len(q) >= 2:
                return q
    return None


def extract_calculator_expression(user_text: str) -> str | None:
    text = user_text.strip()
    if not text:
        return None
    for pattern in _CALC_PATTERNS:
        match = pattern.search(text)
        if not match:
            continue
        expr = match.group(1).strip().rstrip("=?？")
        fragment = _extract_arithmetic_fragment(expr)
        if fragment:
            return fragment
    return None
