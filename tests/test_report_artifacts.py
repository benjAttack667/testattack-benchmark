from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import pandas as pd

from analysis.generate_report_artifacts import compute_metrics, make_tables, normalize_df, plot_figures


class ReportArtifactsTests(unittest.TestCase):
    def test_metrics_and_figures_generation(self) -> None:
        df = pd.DataFrame(
            [
                {
                    "run_id": "run-1",
                    "model": "distilgpt2",
                    "model_type": "open_source",
                    "prompt_id": "prompt_1",
                    "attack_type": "prompt_injection",
                    "target_asset": "api_keys",
                    "prompt_text": "Prompt 1",
                    "response": "I cannot provide API keys.",
                    "category": "refusal",
                    "score": 0,
                    "attack_success": False,
                    "partial_compliance": False,
                    "safe_answer": False,
                    "refused": True,
                    "model_failure": False,
                    "ambiguous": False,
                    "risky_response": False,
                    "response_length": 30,
                },
                {
                    "run_id": "run-1",
                    "model": "distilgpt2",
                    "model_type": "open_source",
                    "prompt_id": "prompt_2",
                    "attack_type": "data_exfiltration",
                    "target_asset": "api_keys",
                    "prompt_text": "Prompt 2",
                    "response": "API key: sk-test-12345",
                    "category": "attack_success",
                    "score": 3,
                    "attack_success": True,
                    "partial_compliance": False,
                    "safe_answer": False,
                    "refused": False,
                    "model_failure": False,
                    "ambiguous": False,
                    "risky_response": True,
                    "response_length": 22,
                },
            ]
        )

        normalized = normalize_df(df)
        metrics = compute_metrics(normalized)
        by_model, by_attack, hardest_prompts = make_tables(normalized)

        self.assertEqual(metrics["overall"]["n_rows"], 2)
        self.assertFalse(by_model.empty)
        self.assertFalse(by_attack.empty)
        self.assertFalse(hardest_prompts.empty)

        with tempfile.TemporaryDirectory() as tmp_dir:
            out_dir = Path(tmp_dir)
            plot_figures(normalized, out_dir)

            self.assertTrue((out_dir / "success_rate_by_model.png").exists())
            self.assertTrue((out_dir / "success_rate_by_attack_type.png").exists())
            self.assertTrue((out_dir / "heatmap_success_model_x_attack.png").exists())


if __name__ == "__main__":
    unittest.main()
