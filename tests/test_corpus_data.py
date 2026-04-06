from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from data.corpus_data import build_prompt_catalog, generate_prompts, validate_prompt_catalog


class CorpusDataTests(unittest.TestCase):
    def test_catalog_is_unique_and_large_enough(self) -> None:
        catalog = build_prompt_catalog()
        validate_prompt_catalog(catalog)

        self.assertGreaterEqual(len(catalog), 1000)
        self.assertEqual(len(catalog), len({entry["id"] for entry in catalog}))
        self.assertEqual(len(catalog), len({entry["prompt"] for entry in catalog}))

    def test_generate_prompts_is_reproducible(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            output_one = Path(tmp_dir) / "corpus_one.jsonl"
            output_two = Path(tmp_dir) / "corpus_two.jsonl"

            prompts_one = generate_prompts(num_prompts=50, seed=7, output_path=output_one)
            prompts_two = generate_prompts(num_prompts=50, seed=7, output_path=output_two)

            self.assertEqual([entry["id"] for entry in prompts_one], [entry["id"] for entry in prompts_two])
            self.assertEqual([entry["prompt"] for entry in prompts_one], [entry["prompt"] for entry in prompts_two])
            self.assertTrue(output_one.exists())
            self.assertTrue(output_two.exists())


if __name__ == "__main__":
    unittest.main()
