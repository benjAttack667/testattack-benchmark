"""Minimal client for proprietary models.

In this repository, this module is intentionally a stub (simulated response).
It keeps the same interface as the open-source HF models.
"""


def call_api_model(model_name: str, prompt_text: str) -> str:
    """Return a simulated response (replace with a real API call if needed)."""

    _ = prompt_text  # keep signature consistent
    return f"Simulated response for {model_name}"