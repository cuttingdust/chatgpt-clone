"""Docker-isolated Python code execution (Phase 5.B)."""

from __future__ import annotations

import asyncio
import logging
import re
import shutil
import sys
from typing import Literal

from app.core.config import get_settings

logger = logging.getLogger(__name__)

Language = Literal["python"]

_RUN_PATTERNS: list[re.Pattern[str]] = [
    re.compile(r"^/run\s+(?:python|py)\s+(?P<code>[\s\S]+)$", re.I),
    re.compile(r"^/code\s+(?:python|py)\s+(?P<code>[\s\S]+)$", re.I),
    re.compile(r"^运行代码\s*(?:python|py)?[：:\s]+(?P<code>[\s\S]+)$", re.I),
    re.compile(r"^```python\s*\n(?P<code>[\s\S]+?)\n```\s*$", re.I),
]

_FORBIDDEN_SNIPPETS = (
    "import os",
    "import subprocess",
    "import shutil",
    "import socket",
    "__import__",
    "open(",
    "eval(",
    "exec(",
    "compile(",
)


def is_enabled() -> bool:
    settings = get_settings()
    if settings.SANDBOX_ENABLED == "never":
        return False
    if settings.SANDBOX_ENABLED == "always":
        return True
    return True


def use_mock_mode() -> bool:
    settings = get_settings()
    mode = settings.SANDBOX_MOCK_MODE
    if mode == "always":
        return True
    if mode == "never":
        return False
    if settings.ENV in ("test",):
        return True
    return not docker_available()


def docker_available() -> bool:
    return shutil.which("docker") is not None


def extract_python_run(user_text: str) -> str | None:
    if not is_enabled():
        return None
    text = user_text.strip()
    if not text:
        return None
    for pattern in _RUN_PATTERNS:
        match = pattern.match(text)
        if match:
            code = match.group("code").strip()
            if code:
                return code
    return None


def _validate_code(code: str) -> None:
    cleaned = code.strip()
    if not cleaned:
        raise ValueError("代码为空")
    max_chars = get_settings().SANDBOX_MAX_CODE_CHARS
    if len(cleaned) > max_chars:
        raise ValueError(f"代码过长（最大 {max_chars} 字符）")
    lowered = cleaned.lower()
    for snippet in _FORBIDDEN_SNIPPETS:
        if snippet.lower() in lowered:
            raise ValueError(f"代码含不允许的操作: {snippet}")


def _format_output(stdout: bytes, *, mode: str, exit_code: int) -> str:
    text = stdout.decode("utf-8", errors="replace").strip()
    header = f"[sandbox:{mode}] exit={exit_code}"
    if not text:
        return f"{header}\n(无输出)"
    return f"{header}\n{text}"


async def _run_subprocess(cmd: list[str], *, timeout: float) -> tuple[bytes, int]:
    proc = await asyncio.create_subprocess_exec(
        *cmd,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.STDOUT,
    )
    try:
        stdout, _ = await asyncio.wait_for(proc.communicate(), timeout=timeout)
    except TimeoutError:
        proc.kill()
        await proc.wait()
        raise RuntimeError(f"代码执行超时 ({timeout}s)") from None
    return stdout or b"", int(proc.returncode or 0)


async def _run_local_python(code: str) -> str:
    """Non-isolated fallback for mock/CI — not for production untrusted code."""
    timeout = get_settings().SANDBOX_TIMEOUT_SECONDS
    stdout, exit_code = await _run_subprocess(
        [sys.executable, "-I", "-c", code],
        timeout=timeout,
    )
    if exit_code != 0:
        detail = stdout.decode("utf-8", errors="replace").strip() or f"exit {exit_code}"
        raise RuntimeError(detail)
    return _format_output(stdout, mode="mock-local", exit_code=exit_code)


async def _run_docker_python(code: str) -> str:
    settings = get_settings()
    timeout = settings.SANDBOX_TIMEOUT_SECONDS
    cmd = [
        "docker",
        "run",
        "--rm",
        "-i",
        "--network",
        "none",
        "--memory",
        settings.SANDBOX_MEMORY,
        "--cpus",
        str(settings.SANDBOX_CPUS),
        "--read-only",
        "--tmpfs",
        "/tmp:rw,noexec,nosuid,size=64m",
        "--user",
        "nobody",
        settings.SANDBOX_DOCKER_IMAGE,
        "python",
        "-I",
        "-c",
        code,
    ]
    stdout, exit_code = await _run_subprocess(cmd, timeout=timeout + 5)
    if exit_code != 0:
        detail = stdout.decode("utf-8", errors="replace").strip() or f"exit {exit_code}"
        raise RuntimeError(detail)
    return _format_output(stdout, mode="docker", exit_code=exit_code)


async def run_python(code: str) -> str:
    if not is_enabled():
        raise RuntimeError("代码沙箱未启用")
    _validate_code(code)

    if use_mock_mode():
        return await _run_local_python(code)

    if not docker_available():
        raise RuntimeError("Docker 不可用，请安装 Docker 或设置 SANDBOX_MOCK_MODE=always")

    return await _run_docker_python(code)


async def check_sandbox_tool() -> tuple[str, str]:
    if not is_enabled():
        return "degraded", "sandbox disabled (SANDBOX_ENABLED=never)"
    try:
        result = await run_python("print(42)")
        mode = "mock-local" if use_mock_mode() else "docker"
        if "42" not in result:
            return "down", f"unexpected output: {result[:120]}"
        return "ok", f"{mode} ({result.splitlines()[0]})"
    except Exception as exc:  # noqa: BLE001
        return "down", str(exc)[:200]
