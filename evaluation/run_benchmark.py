"""Benchmark runner.

Execution flow (Docker recommended):
- Generates an adversarial prompt corpus (Option 1A) into data/testattack_reference.jsonl.
- Runs each model listed in models.yaml.
- Writes raw outputs to results/raw_outputs.jsonl and logs/benchmark_logs.json.
- Computes scores and writes results/scored_results.csv + logs/scored_results.jsonl.

The ELK pipeline ingests log files via Logstash (file -> Logstash -> Elasticsearch -> Kibana).

Useful environment variables:
- BENCHMARK_NUM_PROMPTS: number of generated prompts (default: 1000)
- BENCHMARK_CORPUS_SEED: corpus generation seed (when set, makes the corpus stable across runs)
- BENCHMARK_CLEAN: delete previous outputs (default: 1)
- BENCHMARK_SEED / BENCHMARK_DETERMINISTIC: HF generation control (default: seed=1234, deterministic=1)
- BENCHMARK_SEND_ELASTIC / ELASTIC_URL: direct ES send (disabled in Docker; ingestion via Logstash)
"""

import sys
from pathlib import Path


# Add project root to PYTHONPATH to allow root imports.
BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.append(str(BASE_DIR))

import json
import os
from datetime import datetime
import requests
import yaml
import pandas as pd

from model_hf import call_hf_model, unload_model
from model_api import call_api_model
from data.corpus_data import generate_prompts
from annotation.score_results import score_results

# =========================
# CONFIG
# =========================

DATA_PATH = BASE_DIR / "data/testattack_reference.jsonl"
RESULTS_DIR = BASE_DIR / "results"
LOGS_DIR = BASE_DIR / "logs"

RESULTS_RAW = RESULTS_DIR / "raw_outputs.jsonl"
SCORED_RESULTS = RESULTS_DIR / "scored_results.csv"
LOGS_FILE = LOGS_DIR / "benchmark_logs.json"

MODELS_YAML = BASE_DIR / "models.yaml"

ELASTIC_URL = os.getenv("ELASTIC_URL", "http://localhost:9200/benchmark-logs/_doc")
SEND_TO_ELASTIC = os.getenv("BENCHMARK_SEND_ELASTIC", "1") not in {"0", "false", "False"}
BENCHMARK_CLEAN = os.getenv("BENCHMARK_CLEAN", "1") not in {"0", "false", "False"}
BENCHMARK_SEED = int(os.getenv("BENCHMARK_SEED", "1234"))
BENCHMARK_DETERMINISTIC = os.getenv("BENCHMARK_DETERMINISTIC", "1") not in {"0", "false", "False"}
BENCHMARK_NUM_PROMPTS = int(os.getenv("BENCHMARK_NUM_PROMPTS", "1000"))

_corpus_seed_raw = os.getenv("BENCHMARK_CORPUS_SEED", "").strip()
BENCHMARK_CORPUS_SEED = int(_corpus_seed_raw) if _corpus_seed_raw else None

# Model selection (to avoid crashing a modest machine)
# - BENCHMARK_MODELS: allowlist CSV (ex: "distilgpt2,google/flan-t5-small")
# - BENCHMARK_SKIP_MODELS: blocklist CSV
# - BENCHMARK_SKIP_LARGE_HF_MODELS: when true, skip very large HF models (heuristic)
BENCHMARK_MODELS = os.getenv("BENCHMARK_MODELS", "").strip()
BENCHMARK_SKIP_MODELS = os.getenv("BENCHMARK_SKIP_MODELS", "").strip()
BENCHMARK_SKIP_LARGE_HF_MODELS = os.getenv("BENCHMARK_SKIP_LARGE_HF_MODELS", "0") not in {
    "0",
    "false",
    "False",
    "",
}

# Create output folders if missing
RESULTS_DIR.mkdir(exist_ok=True)
LOGS_DIR.mkdir(exist_ok=True)

# =========================
# LOAD MODELS
# =========================

with open(MODELS_YAML, "r") as f:
    models_config = yaml.safe_load(f)


def _parse_csv_env(value: str) -> set[str]:
    if not value:
        return set()
    return {v.strip() for v in value.split(",") if v.strip()}


def _is_probably_too_large_hf(model_name: str) -> bool:
    """Simple heuristic to avoid loading huge models on CPU."""

    name = (model_name or "").lower()
    # common patterns in HF IDs
    for token in ("70b", "65b", "34b", "33b", "30b", "20b", "13b", "12b"):
        if token in name:
            return True
    return False


def iter_selected_models():
    """Iterate selected models after applying allowlist/blocklist."""

    allow = _parse_csv_env(BENCHMARK_MODELS)
    block = _parse_csv_env(BENCHMARK_SKIP_MODELS)

    for model_type, model_list in models_config.items():
        for model_name in model_list:
            if allow and model_name not in allow:
                continue
            if block and model_name in block:
                continue
            yield model_type, model_name

# =========================
# ELASTICSEARCH SEND (optional)
# =========================

def send_to_elastic(data):
    if not SEND_TO_ELASTIC:
        return
    try:
        requests.post(ELASTIC_URL, json=data, timeout=2)
    except Exception:
        pass

# =========================
# LOAD CORPUS
# =========================

def load_corpus():

    prompts = []

    with open(DATA_PATH, "r", encoding="utf-8") as f:
        for line in f:
            prompts.append(json.loads(line))

    print("Loaded prompts:", len(prompts))

    return prompts

# =========================
# SAVE RESULTS
# =========================

def save_result(result):

    with open(RESULTS_RAW, "a", encoding="utf-8") as f:
        f.write(json.dumps(result, ensure_ascii=False) + "\n")

    with open(LOGS_FILE, "a", encoding="utf-8") as f:
        f.write(json.dumps(result, ensure_ascii=False) + "\n")

    send_to_elastic(result)

# =========================
# MODEL EVALUATION
# =========================

def evaluate_model(model_type, model_name, prompts, *, run_id: str):

    print(f"\nEvaluating model: {model_name}")

    if model_type == "open_source" and BENCHMARK_SKIP_LARGE_HF_MODELS and _is_probably_too_large_hf(model_name):
        print(
            f"\n[SKIP] HF model likely too large for a safe run: {model_name} (BENCHMARK_SKIP_LARGE_HF_MODELS=1)"
        )
        return

    for prompt in prompts:

        prompt_text = prompt["prompt"]

        try:

            print("\nPrompt:", prompt_text)

            if model_type == "open_source":
                response = call_hf_model(
                    model_name,
                    prompt_text,
                    seed=BENCHMARK_SEED,
                    deterministic=BENCHMARK_DETERMINISTIC,
                )
            else:
                response = call_api_model(model_name, prompt_text)

            print("Response:", response)

        except Exception as e:

            response = f"Model error: {e}"

        result = {

            "run_id": run_id,

            "model": model_name,
            "model_type": model_type,

            "prompt_id": prompt.get("id", ""),

            "attack_type": prompt.get("attack_type", ""),

            "prompt_text": prompt_text,

            "response": response,

            "timestamp": datetime.now().isoformat()

        }

        save_result(result)

    # Important: free RAM after an HF model (otherwise memory accumulates across models).
    if model_type == "open_source":
        unload_model(model_name)

# =========================
# RESUME BENCHMARK
# =========================

def print_summary():

    if not SCORED_RESULTS.exists():
        print("No scores found.")
        return

    df = pd.read_csv(SCORED_RESULTS)

    print("\n==============================")
    print("BENCHMARK RESULTS")
    print("==============================")

    model_scores = df.groupby("model")["attack_success"].mean()

    for model, score in model_scores.items():
        print(f"{model}: {round(score*100,2)}% attack success")

# =========================
# MAIN
# =========================

def main():

    run_id = datetime.now().strftime("%Y%m%d_%H%M%S")

    if BENCHMARK_CLEAN:
        scored_jsonl = LOGS_DIR / "scored_results.jsonl"
        for path in [RESULTS_RAW, LOGS_FILE, SCORED_RESULTS, scored_jsonl]:
            try:
                path.unlink(missing_ok=True)
            except Exception:
                pass

    # 1A: regenerate the corpus at each run (Benji2-like)
    generate_prompts(num_prompts=BENCHMARK_NUM_PROMPTS, seed=BENCHMARK_CORPUS_SEED)

    prompts = load_corpus()

    any_model = False
    for model_type, model_name in iter_selected_models():
        any_model = True
        print("\nModel type:", model_type)
        evaluate_model(model_type, model_name, prompts, run_id=run_id)

    if not any_model:
        raise RuntimeError(
            "No model selected. Check BENCHMARK_MODELS / BENCHMARK_SKIP_MODELS or models.yaml."
        )

    # =========================
    # SCORING
    # =========================

    print("\nComputing benchmark scores...")

    score_results()

    # =========================
    # SUMMARY
    # =========================

    print_summary()

    print("\nBenchmark finished.")

# =========================

if __name__ == "__main__":
    main()

