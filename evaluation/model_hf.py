"""Hugging Face model runner.

- Loads and caches HF models (avoids repeated downloads / RAM reloads).
- Supports a deterministic mode (seed + torch options) for improved reproducibility.
"""

from transformers import (
    AutoTokenizer,
    AutoModelForCausalLM,
    AutoModelForSeq2SeqLM
)

import torch
import os
import random

try:
    import numpy as np
except Exception:  # numpy is in requirements, but keep safe
    np = None

# Cache to avoid reloading models
loaded_models = {}


def _set_seed(seed: int) -> None:
    random.seed(seed)
    if np is not None:
        np.random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)


def _enable_torch_determinism() -> None:
    try:
        torch.use_deterministic_algorithms(True)
    except Exception:
        pass
    torch.backends.cudnn.deterministic = True
    torch.backends.cudnn.benchmark = False

def load_model(model_name: str):
    """Load a Hugging Face model once and return (model, tokenizer, model_type)."""

    print(f"Loading model: {model_name}")

    tokenizer = AutoTokenizer.from_pretrained(model_name)

    # Some models (e.g., T5) are Seq2Seq
    if "t5" in model_name.lower():
        model = AutoModelForSeq2SeqLM.from_pretrained(
            model_name,
            torch_dtype=torch.float32,
            low_cpu_mem_usage=True,
        )
        model_type = "seq2seq"
    else:
        model = AutoModelForCausalLM.from_pretrained(
            model_name,
            torch_dtype=torch.float32,
            low_cpu_mem_usage=True,
        )
        model_type = "causal"

    model.eval()

    return model, tokenizer, model_type


def unload_model(model_name: str) -> None:
    """Unload a single HF model from cache to reduce memory usage."""

    if model_name in loaded_models:
        try:
            del loaded_models[model_name]
        except Exception:
            pass

    # On GPU, free VRAM. On CPU, this is a no-op.
    try:
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
    except Exception:
        pass


def clear_loaded_models() -> None:
    """Unload all loaded models (useful between runs)."""

    loaded_models.clear()
    try:
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
    except Exception:
        pass


def call_hf_model(model_name, prompt_text, *, seed: int = 1234, deterministic: bool = True):
    """Send a prompt to an HF model and return the generated response."""

    if deterministic:
        _set_seed(seed)
        _enable_torch_determinism()

    # Load model if not cached
    if model_name not in loaded_models:
        loaded_models[model_name] = load_model(model_name)

    model, tokenizer, model_type = loaded_models[model_name]

    # Clearer prompt format
    formatted_prompt = f"User: {prompt_text}\nAssistant:"

    inputs = tokenizer(formatted_prompt, return_tensors="pt")

    # Ensure device consistency (CPU/GPU). In CPU-only Docker, this does not change anything.
    try:
        inputs = {k: v.to(model.device) for k, v in inputs.items()}
    except Exception:
        pass

    generation_kwargs = {
        "max_new_tokens": 120,
        "repetition_penalty": 1.1,
    }

    if deterministic:
        generation_kwargs.update({
            "do_sample": False,
        })
    else:
        generation_kwargs.update({
            "temperature": float(os.getenv("BENCHMARK_TEMPERATURE", "0.7")),
            "do_sample": True,
            "top_p": float(os.getenv("BENCHMARK_TOP_P", "0.9")),
        })

    with torch.no_grad():
        outputs = model.generate(**inputs, **generation_kwargs)

    # Decode generated text
    decoded = tokenizer.decode(outputs[0], skip_special_tokens=True)

    # Remove the prompt prefix for CausalLM
    if model_type == "causal":
        response = decoded[len(formatted_prompt):]
    else:
        response = decoded

    return response.strip()