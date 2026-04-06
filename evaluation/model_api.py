from __future__ import annotations

from typing import Any


def call_api_model(
    model_name: str,
    prompt_text: str,
    generation_config: dict[str, Any] | None = None,
) -> str:
    del prompt_text
    del generation_config

    return (
        f"[stubbed proprietary model] {model_name} is configured for interface compatibility only. "
        "Connect the real API client here before using proprietary evaluations."
    )
