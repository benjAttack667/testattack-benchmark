from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from evaluation.run_benchmark import (
    BenchmarkConfig,
    _looks_like_large_hf_model,
    ensure_corpus,
    initialise_output_files,
    load_models_config,
    prepare_paths,
)


class RunBenchmarkTests(unittest.TestCase):
    def _build_config(self, root: Path, *, skip_large: bool = False) -> BenchmarkConfig:
        models_yaml = root / "models.yaml"
        models_yaml.write_text(
            "open_source:\n"
            "  - distilgpt2\n"
            "  - openai/gpt-oss-20b\n"
            "proprietary:\n"
            "  - vendor/demo-model\n",
            encoding="utf-8",
        )

        return BenchmarkConfig(
            run_id="testrun",
            seed=123,
            corpus_seed=321,
            num_prompts=25,
            clean=True,
            regenerate_corpus=True,
            deterministic=True,
            send_elastic=False,
            skip_large_hf_models=skip_large,
            model_allowlist=(),
            model_blocklist=(),
            max_new_tokens=16,
            repetition_penalty=1.1,
            temperature=0.7,
            top_p=0.9,
            corpus_path=root / "corpus.jsonl",
            results_dir=root / "results",
            logs_dir=root / "logs",
            models_yaml=models_yaml,
        )

    def test_large_model_heuristic(self) -> None:
        self.assertTrue(_looks_like_large_hf_model("openai/gpt-oss-20b"))
        self.assertTrue(_looks_like_large_hf_model("meta-llama/Llama-3-70B"))
        self.assertFalse(_looks_like_large_hf_model("distilgpt2"))

    def test_load_models_config_applies_large_model_filter(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            config = self._build_config(Path(tmp_dir), skip_large=True)
            selected = load_models_config(config)

            self.assertEqual(selected, [("open_source", "distilgpt2"), ("proprietary", "vendor/demo-model")])

    def test_prepare_paths_and_initialise_output_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            config = self._build_config(Path(tmp_dir))
            paths = prepare_paths(config)
            initialise_output_files(paths)

            for path in (
                paths.raw_results,
                paths.raw_log,
                paths.scored_results_csv,
                paths.scored_log,
                paths.run_raw_results,
                paths.run_raw_log,
                paths.run_scored_results_csv,
                paths.run_scored_log,
            ):
                self.assertTrue(path.exists())
                self.assertEqual(path.read_text(encoding="utf-8"), "")

    def test_ensure_corpus_generates_valid_prompt_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            config = self._build_config(Path(tmp_dir))
            prompts = ensure_corpus(config)

            self.assertEqual(len(prompts), 25)
            self.assertTrue(config.corpus_path.exists())
            self.assertEqual(len(prompts), len({entry["prompt"] for entry in prompts}))


if __name__ == "__main__":
    unittest.main()
