"""Qwen-VL / vision smoke (Phase 5.B)."""

from __future__ import annotations

import asyncio
import sys

from app.services import model_registry
from app.services.vision_service import check_vision_tool, is_qwen_vl_model


def main() -> int:
    print("→ Qwen-VL models in registry")
    qwen = [m for m in model_registry.list_models() if is_qwen_vl_model(m["id"])]
    if not qwen:
        raise RuntimeError("no Qwen-VL models registered")
    for m in qwen:
        print(f"  {m['id']} vision={m['supports_vision']}")

    print("→ /health/tools/vision")
    status, detail = asyncio.run(check_vision_tool())
    print(f"  {status}: {detail}")
    if status == "down":
        raise RuntimeError(detail)

    print("OK: vision-smoke passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
