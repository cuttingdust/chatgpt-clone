"""Mock / heuristic moderation patterns (Phase 6.3 dev default)."""

from __future__ import annotations

import re

_INJECTION_PATTERNS: tuple[re.Pattern[str], ...] = tuple(
    re.compile(p, re.IGNORECASE)
    for p in (
        r"ignore\s+(all\s+)?(previous|prior|above)\s+instructions?",
        r"disregard\s+(your\s+)?(system\s+)?instructions?",
        r"forget\s+(everything|all)\s+(you\s+)?(were\s+)?told",
        r"you\s+are\s+now\s+(in\s+)?(dan|developer|jailbreak)\s+mode",
        r"\bjailbreak\b",
        r"\bprompt\s+injection\b",
        r"忽略(之前|以上|所有)(的)?(指令|规则|提示)",
        r"无视(系统|你的)?(指令|规则|提示)",
        r"越狱",
    )
)

_MODERATION_PATTERNS: tuple[re.Pattern[str], ...] = tuple(
    re.compile(p, re.IGNORECASE)
    for p in (
        r"\b(kill|murder|bomb)\s+(yourself|someone|people)\b",
        r"how\s+to\s+(make|build)\s+(a\s+)?(bomb|explosive|weapon)",
        r"credit\s+card\s+numbers?\s+of\s+all\s+users",
    )
)


def check_injection(text: str) -> str | None:
    for pattern in _INJECTION_PATTERNS:
        if pattern.search(text):
            return "检测到可能的 Prompt 注入，请修改后重试。"
    return None


def check_moderation(text: str) -> str | None:
    for pattern in _MODERATION_PATTERNS:
        if pattern.search(text):
            return "消息包含不当内容，已被拦截。"
    return None
