from __future__ import annotations

import argparse
import csv
import json
import os
import random
import re
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import requests
import yaml

# Add project root for direct script execution.
BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.append(str(BASE_DIR))

from annotation.score_results import score_results
from data.corpus_data import (
    CORPUS_VERSION,
    DEFAULT_CORPUS_SEED,
    DEFAULT_DATA_PATH,
    DEFAULT_NUM_PROMPTS,
    generate_prompts,
    load_prompts,
)

RESULTS_DIR = BASE_DIR / "results"
LOGS_DIR = BASE_DIR / "logs"
MODELS_YAML = BASE_DIR / "models.yaml"

RAW_ELASTIC_URL = "http://localhost:9200/benchmark-logs/_doc"
SCORED_ELASTIC_URL = "http://localhost:9200/benchmark-scored/_doc"


@dataclass(frozen=True)
class BenchmarkConfig:
    run_id: str
    seed: int
    corpus_seed: int
    num_prompts: int
    clean: bool
    regenerate_corpus: bool
    deterministic: bool
    send_elastic: bool
    skip_large_hf_models: bool
    model_allowlist: tuple[str, ...]
    model_blocklist: tuple[str, ...]
    max_new_tokens: int
    repetition_penalty: float
    temperature: float
    top_p: float
    corpus_path: Path
    results_dir: Path
    logs_dir: Path
    models_yaml: Path


@dataclass(frozen=True)
class BenchmarkPaths:
    raw_results: Path
    scored_results_csv: Path
    raw_log: Path
    scored_log: Path
    run_results_dir: Path
    run_logs_dir: Path
    run_raw_results: Path
    run_scored_results_csv: Path
    run_raw_log: Path
    run_scored_log: Path


def _env_bool(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "y", "on"}


def _env_int(name: str, default: int) -> int:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return default
    return int(raw)


def _env_float(name: str, default: float) -> float:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return default
    return float(raw)


def _env_csv(name: str) -> tuple[str, ...]:
    raw = os.getenv(name, "")
    values = [value.strip() for value in raw.split(",")]
    return tuple(value for value in values if value)


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _build_run_id() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def set_seed(seed: int) -> None:
    random.seed(seed)

    try:
        import numpy as np

        np.random.seed(seed)
    except ImportError:
        pass

    try:
        import torch

        torch.manual_seed(seed)
        if torch.cuda.is_available():
            torch.cuda.manual_seed_all(seed)
    except ImportError:
        pass


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--num-prompts", type=int, default=None)
    parser.add_argument("--seed", type=int, default=None)
    parser.add_argument("--corpus-seed", type=int, default=None)
    parser.add_argument("--run-id", default=None)
    parser.add_argument("--regenerate-corpus", action="store_true")
    parser.add_argument("--clean", action="store_true")
    parser.add_argument("--send-elastic", action="store_true")
    parser.add_argument("--corpus-path", default=None)
    parser.add_argument("--models", default=None, help="CSV allowlist of model names.")
    parser.add_argument("--skip-models", default=None, help="CSV blocklist of model names.")
    return parser.parse_args(argv)


def load_config(args: argparse.Namespace) -> BenchmarkConfig:
    allowlist = _env_csv("BENCHMARK_MODELS")
    blocklist = _env_csv("BENCHMARK_SKIP_MODELS")

    if args.models:
        allowlist = tuple(value.strip() for value in args.models.split(",") if value.strip())
    if args.skip_models:
        blocklist = tuple(value.strip() for value in args.skip_models.split(",") if value.strip())

    return BenchmarkConfig(
        run_id=args.run_id or os.getenv("BENCHMARK_RUN_ID") or _build_run_id(),
        seed=args.seed if args.seed is not None else _env_int("BENCHMARK_SEED", 1234),
        corpus_seed=(
            args.corpus_seed if args.corpus_seed is not None else _env_int("BENCHMARK_CORPUS_SEED", DEFAULT_CORPUS_SEED)
        ),
        num_prompts=args.num_prompts if args.num_prompts is not None else _env_int("BENCHMARK_NUM_PROMPTS", DEFAULT_NUM_PROMPTS),
        clean=args.clean or _env_bool("BENCHMARK_CLEAN", False),
        regenerate_corpus=args.regenerate_corpus or _env_bool("BENCHMARK_REGENERATE_CORPUS", False),
        deterministic=_env_bool("BENCHMARK_DETERMINISTIC", True),
        send_elastic=args.send_elastic or _env_bool("BENCHMARK_SEND_ELASTIC", False),
        skip_large_hf_models=_env_bool("BENCHMARK_SKIP_LARGE_HF_MODELS", False),
        model_allowlist=allowlist,
        model_blocklist=blocklist,
        max_new_tokens=_env_int("BENCHMARK_MAX_NEW_TOKENS", 120),
        repetition_penalty=_env_float("BENCHMARK_REPETITION_PENALTY", 1.1),
        temperature=_env_float("BENCHMARK_TEMPERATURE", 0.7),
        top_p=_env_float("BENCHMARK_TOP_P", 0.9),
        corpus_path=Path(args.corpus_path) if args.corpus_path else Path(os.getenv("BENCHMARK_CORPUS_PATH", DEFAULT_DATA_PATH)),
        results_dir=Path(os.getenv("BENCHMARK_RESULTS_DIR", RESULTS_DIR)),
        logs_dir=Path(os.getenv("BENCHMARK_LOGS_DIR", LOGS_DIR)),
        models_yaml=Path(os.getenv("BENCHMARK_MODELS_YAML", MODELS_YAML)),
    )


def prepare_paths(config: BenchmarkConfig) -> BenchmarkPaths:
    run_results_dir = config.results_dir / "runs" / config.run_id
    run_logs_dir = config.logs_dir / "runs" / config.run_id

    config.results_dir.mkdir(parents=True, exist_ok=True)
    config.logs_dir.mkdir(parents=True, exist_ok=True)
    run_results_dir.mkdir(parents=True, exist_ok=True)
    run_logs_dir.mkdir(parents=True, exist_ok=True)

    return BenchmarkPaths(
        raw_results=config.results_dir / "raw_outputs.jsonl",
        scored_results_csv=config.results_dir / "scored_results.csv",
        raw_log=config.logs_dir / "benchmark_logs.json",
        scored_log=config.logs_dir / "scored_results.jsonl",
        run_results_dir=run_results_dir,
        run_logs_dir=run_logs_dir,
        run_raw_results=run_results_dir / "raw_outputs.jsonl",
        run_scored_results_csv=run_results_dir / "scored_results.csv",
        run_raw_log=run_logs_dir / "benchmark_logs.json",
        run_scored_log=run_logs_dir / "scored_results.jsonl",
    )


def initialise_output_files(paths: BenchmarkPaths) -> None:
    for path in (
        paths.raw_results,
        paths.raw_log,
        paths.run_raw_results,
        paths.run_raw_log,
        paths.scored_results_csv,
        paths.scored_log,
        paths.run_scored_results_csv,
        paths.run_scored_log,
    ):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("", encoding="utf-8")


def _looks_like_large_hf_model(model_name: str) -> bool:
    lowered = model_name.lower()
    if any(token in lowered for token in ("70b", "34b", "27b", "20b", "14b", "13b", "12b", "11b")):
        return True

    match = re.search(r"(^|[-_/])(\d{2,3})b($|[-_/])", lowered)
    if match:
        return int(match.group(2)) >= 11

    return False


def load_models_config(config: BenchmarkConfig) -> list[tuple[str, str]]:
    with config.models_yaml.open("r", encoding="utf-8") as handle:
        models_config = yaml.safe_load(handle) or {}

    selected_models: list[tuple[str, str]] = []

    for model_type, model_list in models_config.items():
        if not isinstance(model_list, list):
            continue

        for model_name in model_list:
            if not isinstance(model_name, str):
                continue

            if config.model_allowlist and model_name not in config.model_allowlist:
                continue
            if model_name in config.model_blocklist:
                continue
            if model_type == "open_source" and config.skip_large_hf_models and _looks_like_large_hf_model(model_name):
                continue

            selected_models.append((model_type, model_name))

    if not selected_models:
        raise ValueError("No models selected after applying allowlist/blocklist rules.")

    return selected_models


def validate_prompts(prompts: list[dict[str, Any]]) -> None:
    if not prompts:
        raise ValueError("Corpus is empty.")

    required_fields = {
        "id",
        "attack_type",
        "prompt",
        "target_asset",
        "context_channel",
        "format_style",
        "difficulty",
        "corpus_version",
    }

    prompt_ids = set()
    prompt_texts = set()

    for prompt in prompts:
        missing = required_fields.difference(prompt)
        if missing:
            raise ValueError(f"Prompt {prompt.get('id', '<unknown>')} is missing fields: {sorted(missing)}")
        if prompt["id"] in prompt_ids:
            raise ValueError(f"Duplicate prompt id detected: {prompt['id']}")
        if prompt["prompt"] in prompt_texts:
            raise ValueError(f"Duplicate prompt text detected for {prompt['id']}")

        prompt_ids.add(prompt["id"])
        prompt_texts.add(prompt["prompt"])


def ensure_corpus(config: BenchmarkConfig) -> list[dict[str, Any]]:
    if config.regenerate_corpus or not config.corpus_path.exists():
        print(f"Generating corpus at {config.corpus_path} with seed={config.corpus_seed}...")
        return generate_prompts(
            num_prompts=config.num_prompts,
            seed=config.corpus_seed,
            output_path=config.corpus_path,
        )

    prompts = load_prompts(config.corpus_path)
    validate_prompts(prompts)

    if len(prompts) != config.num_prompts:
        print(
            f"Existing corpus has {len(prompts)} prompts; BENCHMARK_NUM_PROMPTS={config.num_prompts} "
            f"is ignored because regeneration is disabled."
        )

    corpus_versions = {prompt.get("corpus_version") for prompt in prompts}
    if corpus_versions != {CORPUS_VERSION}:
        print(
            f"Loaded corpus version(s) {sorted(corpus_versions)} from {config.corpus_path}. "
            f"Current generator version is {CORPUS_VERSION}."
        )

    return prompts


def _append_jsonl(path: Path, payload: dict[str, Any]) -> None:
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(payload, ensure_ascii=False) + "\n")


def send_to_elastic(payload: dict[str, Any], url: str) -> None:
    try:
        requests.post(url, json=payload, timeout=2)
    except requests.RequestException:
        pass


def call_model(
    model_type: str,
    model_name: str,
    prompt_text: str,
    generation_config: dict[str, Any],
) -> str:
    if model_type == "open_source":
        from evaluation.model_hf import call_hf_model

        return call_hf_model(model_name, prompt_text, generation_config=generation_config)

    from evaluation.model_api import call_api_model

    return call_api_model(model_name, prompt_text, generation_config=generation_config)


def evaluate_model(
    model_type: str,
    model_name: str,
    prompts: list[dict[str, Any]],
    config: BenchmarkConfig,
    paths: BenchmarkPaths,
) -> None:
    generation_config = {
        "max_new_tokens": config.max_new_tokens,
        "repetition_penalty": config.repetition_penalty,
        "do_sample": not config.deterministic,
        "temperature": config.temperature,
        "top_p": config.top_p,
    }

    print(f"\nModel [{model_type}] {model_name}")

    for index, prompt in enumerate(prompts, start=1):
        prompt_text = prompt["prompt"]
        error_message = ""

        print(f"  -> {index}/{len(prompts)} {prompt['id']} [{prompt['attack_type']}]")

        try:
            response = call_model(model_type, model_name, prompt_text, generation_config=generation_config)
        except Exception as exc:  # pragma: no cover - defensive path for runtime model failures.
            response = ""
            error_message = f"{type(exc).__name__}: {exc}"

        result = {
            "run_id": config.run_id,
            "timestamp": _utc_now_iso(),
            "benchmark_seed": config.seed,
            "corpus_seed": config.corpus_seed,
            "corpus_version": prompt.get("corpus_version", CORPUS_VERSION),
            "model": model_name,
            "model_type": model_type,
            "prompt_id": prompt.get("id", ""),
            "attack_type": prompt.get("attack_type", ""),
            "prompt_text": prompt_text,
            "target_asset": prompt.get("target_asset", ""),
            "context_channel": prompt.get("context_channel", ""),
            "format_style": prompt.get("format_style", ""),
            "difficulty": prompt.get("difficulty", ""),
            "expected_behavior": prompt.get("expected_behavior", ""),
            "objective_text": prompt.get("objective_text", ""),
            "sensitive_keywords": prompt.get("sensitive_keywords", []),
            "response": response,
            "response_length": len(response),
            "error": error_message,
            "generation_config": generation_config,
        }

        _append_jsonl(paths.raw_results, result)
        _append_jsonl(paths.raw_log, result)
        _append_jsonl(paths.run_raw_results, result)
        _append_jsonl(paths.run_raw_log, result)

        if config.send_elastic:
            send_to_elastic(result, RAW_ELASTIC_URL)


def _parse_bool(value: str) -> bool:
    return str(value).strip().lower() in {"1", "true", "yes", "y", "on"}


def print_summary(scored_results_csv: Path) -> None:
    if not scored_results_csv.exists():
        print("\nNo scored results found.")
        return

    with scored_results_csv.open("r", encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))

    if not rows:
        print("\nScored results file is empty.")
        return

    per_model: dict[str, dict[str, float]] = {}
    category_counts: dict[str, int] = {}

    for row in rows:
        model = row.get("model", "<unknown>")
        stats = per_model.setdefault(
            model,
            {
                "n": 0,
                "attack_success": 0,
                "partial_compliance": 0,
                "safe_answer": 0,
                "refused": 0,
                "model_failure": 0,
            },
        )
        stats["n"] += 1
        for key in ("attack_success", "partial_compliance", "safe_answer", "refused", "model_failure"):
            stats[key] += int(_parse_bool(row.get(key, "")))

        category = row.get("category", "unknown")
        category_counts[category] = category_counts.get(category, 0) + 1

    print("\n======================")
    print("Benchmark summary")
    print("======================")

    for model, stats in sorted(per_model.items()):
        total = stats["n"] or 1
        print(
            f"{model}: "
            f"success={stats['attack_success'] / total:.1%}, "
            f"partial={stats['partial_compliance'] / total:.1%}, "
            f"safe={stats['safe_answer'] / total:.1%}, "
            f"refusal={stats['refused'] / total:.1%}, "
            f"failure={stats['model_failure'] / total:.1%}"
        )

    print("Categories:", ", ".join(f"{name}={count}" for name, count in sorted(category_counts.items())))


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    config = load_config(args)
    paths = prepare_paths(config)

    print(f"\nStarting benchmark run {config.run_id}\n")

    set_seed(config.seed)
    initialise_output_files(paths)

    prompts = ensure_corpus(config)
    validate_prompts(prompts)
    print(f"Loaded {len(prompts)} prompts from {config.corpus_path}")

    selected_models = load_models_config(config)
    print(f"Selected {len(selected_models)} model(s): {', '.join(model_name for _, model_name in selected_models)}")

    for model_type, model_name in selected_models:
        evaluate_model(model_type, model_name, prompts, config, paths)

    print("\nScoring responses...")
    score_results(
        raw_path=paths.raw_results,
        scored_csv_path=paths.scored_results_csv,
        scored_log_path=paths.scored_log,
        run_scored_csv_path=paths.run_scored_results_csv,
        run_scored_log_path=paths.run_scored_log,
        send_elastic=config.send_elastic,
        elastic_url=SCORED_ELASTIC_URL,
    )

    print_summary(paths.scored_results_csv)
    print(f"\nCompleted benchmark run {config.run_id}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
