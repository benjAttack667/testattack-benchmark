from __future__ import annotations

import argparse
import os
import subprocess
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent


def run_step(command: list[str], *, env: dict[str, str] | None = None) -> None:
    printable = " ".join(command)
    print(f"\n[verify] {printable}")
    subprocess.run(command, cwd=REPO_ROOT, env=env, check=True)


def build_smoke_env(temp_root: Path) -> dict[str, str]:
    models_path = temp_root / "models.yaml"
    models_path.write_text(
        "open_source: []\n"
        "proprietary:\n"
        "  - demo/proprietary-safe\n",
        encoding="utf-8",
    )

    env = os.environ.copy()
    env.update(
        {
            "BENCHMARK_MODELS_YAML": str(models_path),
            "BENCHMARK_RESULTS_DIR": str(temp_root / "results"),
            "BENCHMARK_LOGS_DIR": str(temp_root / "logs"),
            "BENCHMARK_CORPUS_PATH": str(temp_root / "corpus.jsonl"),
            "BENCHMARK_NUM_PROMPTS": "8",
            "BENCHMARK_REGENERATE_CORPUS": "1",
            "BENCHMARK_SEND_ELASTIC": "0",
            "BENCHMARK_SKIP_LARGE_HF_MODELS": "1",
        }
    )
    return env


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--skip-smoke", action="store_true", help="Skip the temporary end-to-end smoke run.")
    args = parser.parse_args()

    run_step([sys.executable, "-m", "compileall", "data", "evaluation", "annotation", "analysis", "tests"])
    run_step([sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v"])

    if not args.skip_smoke:
        with tempfile.TemporaryDirectory(prefix="testattack_verify_") as temp_dir:
            temp_root = Path(temp_dir)
            env = build_smoke_env(temp_root)

            run_step([sys.executable, "evaluation/run_benchmark.py"], env=env)
            run_step(
                [
                    sys.executable,
                    "analysis/generate_report_artifacts.py",
                    "--input",
                    str(temp_root / "results" / "scored_results.csv"),
                    "--out-dir",
                    str(temp_root / "report_artifacts"),
                ],
                env=env,
            )

    print("\n[verify] Project verification completed successfully.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
