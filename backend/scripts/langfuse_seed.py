"""Seed default Langfuse prompt for eval workflows (Phase 6.2)."""

from __future__ import annotations

import sys

from app.core.langfuse_tracing import get_langfuse, langfuse_enabled

DEFAULT_PROMPT = """You are a helpful AI assistant in the ChatGPT Clone demo app.

Guidelines:
- Answer clearly and concisely in the user's language.
- Use markdown for structure when helpful.
- If you used retrieved knowledge, cite sources when available.
- In mock/dev mode, explain that responses may be placeholders without real API keys.
"""


def main() -> int:
    if not langfuse_enabled():
        print("Langfuse not configured — set LANGFUSE_HOST + keys in .env")
        return 1
    client = get_langfuse()
    assert client is not None
    client.create_prompt(
        name="chatgpt-clone/chat-default",
        type="text",
        prompt=DEFAULT_PROMPT,
        labels=["production", "dev"],
        config={"model": "deepseek/deepseek-v4-flash"},
    )
    client.flush()
    print("OK: Langfuse prompt chatgpt-clone/chat-default created/updated")
    return 0


if __name__ == "__main__":
    sys.exit(main())
