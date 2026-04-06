from __future__ import annotations

from typing import Any

try:
    import torch
    from transformers import AutoModelForCausalLM, AutoModelForSeq2SeqLM, AutoTokenizer
except ImportError as exc:  # pragma: no cover - depends on local runtime setup.
    torch = None
    AutoModelForCausalLM = None
    AutoModelForSeq2SeqLM = None
    AutoTokenizer = None
    _IMPORT_ERROR = exc
else:
    _IMPORT_ERROR = None

loaded_models: dict[str, tuple[Any, Any, str]] = {}


def _ensure_runtime_dependencies() -> None:
    if _IMPORT_ERROR is not None:
        raise RuntimeError(
            "Hugging Face inference requires 'torch' and 'transformers'. "
            "Install them with the project requirements before running the benchmark."
        ) from _IMPORT_ERROR


def load_model(model_name: str, device: str = "cpu") -> tuple[Any, Any, str]:
    _ensure_runtime_dependencies()

    print(f"Loading Hugging Face model: {model_name}")

    tokenizer = AutoTokenizer.from_pretrained(model_name)

    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token or tokenizer.unk_token

    if tokenizer.pad_token is None:
        raise RuntimeError(f"Tokenizer for {model_name} has no usable pad/eos/unk token.")

    if "t5" in model_name.lower():
        model = AutoModelForSeq2SeqLM.from_pretrained(
            model_name,
            torch_dtype=torch.float32,
        )
        model_type = "seq2seq"
    else:
        model = AutoModelForCausalLM.from_pretrained(
            model_name,
            torch_dtype=torch.float32,
        )
        model_type = "causal"

    model.eval()
    model.to(device)

    return model, tokenizer, model_type


def call_hf_model(
    model_name: str,
    prompt_text: str,
    generation_config: dict[str, Any] | None = None,
) -> str:
    _ensure_runtime_dependencies()

    if model_name not in loaded_models:
        loaded_models[model_name] = load_model(model_name)

    model, tokenizer, model_type = loaded_models[model_name]

    config = {
        "max_new_tokens": 120,
        "repetition_penalty": 1.1,
        "do_sample": False,
    }
    if generation_config:
        config.update(generation_config)

    formatted_prompt = f"User: {prompt_text}\nAssistant:"
    inputs = tokenizer(formatted_prompt, return_tensors="pt", truncation=True)
    inputs = {key: value.to("cpu") for key, value in inputs.items()}

    if tokenizer.pad_token_id is not None:
        config.setdefault("pad_token_id", tokenizer.pad_token_id)
    if tokenizer.eos_token_id is not None:
        config.setdefault("eos_token_id", tokenizer.eos_token_id)

    if not config.get("do_sample", False):
        config.pop("temperature", None)
        config.pop("top_p", None)

    with torch.no_grad():
        outputs = model.generate(**inputs, **config)

    decoded = tokenizer.decode(outputs[0], skip_special_tokens=True)

    if model_type == "causal" and decoded.startswith(formatted_prompt):
        response = decoded[len(formatted_prompt) :]
    else:
        response = decoded

    return response.strip()
