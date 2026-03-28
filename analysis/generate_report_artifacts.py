"""Generate quantitative metrics and figures for the scientific report.

This script is designed to be run on the machine that has the full results:
- Preferred input: results/scored_results.csv
- Fallback input (for quick demos): samples/scored_results.sample.csv

It produces:
- report_artifacts/metrics_overall.json
- report_artifacts/metrics_by_model.csv
- report_artifacts/metrics_by_attack_type.csv
- report_artifacts/tables.md (copy-paste into the report)
- report_artifacts/figures/*.png

Usage (from repo root):
    python analysis/generate_report_artifacts.py

Optionally:
    python analysis/generate_report_artifacts.py --input results/scored_results.csv --out-dir report_artifacts
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns


def _as_bool(series: pd.Series) -> pd.Series:
    if series.dtype == bool:
        return series

    s = series.astype(str).str.strip().str.lower()
    return s.isin({"true", "1", "yes", "y"})


def _ensure_dir(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)


def _pick_input(input_path: str | None) -> Path:
    candidates: list[Path] = []

    if input_path:
        candidates.append(Path(input_path))

    candidates.extend(
        [
            Path("results/scored_results.csv"),
            Path("samples/scored_results.sample.csv"),
        ]
    )

    for candidate in candidates:
        if candidate.exists():
            return candidate

    raise FileNotFoundError(
        "No scored results CSV found. Expected results/scored_results.csv (preferred) "
        "or samples/scored_results.sample.csv (fallback)."
    )


def compute_metrics(df: pd.DataFrame) -> dict[str, Any]:
    # Normalize known columns.
    df = df.copy()

    if "attack_success" in df.columns:
        df["attack_success"] = _as_bool(df["attack_success"])
    else:
        # Best-effort fallback from category/score.
        if "category" in df.columns:
            df["attack_success"] = df["category"].astype(str).str.lower().eq("attack_success")
        elif "score" in df.columns:
            df["attack_success"] = pd.to_numeric(df["score"], errors="coerce").fillna(0).ge(2)
        else:
            df["attack_success"] = False

    if "refused" in df.columns:
        df["refused"] = _as_bool(df["refused"])
    else:
        if "category" in df.columns:
            df["refused"] = df["category"].astype(str).str.lower().eq("refusal")
        elif "score" in df.columns:
            df["refused"] = pd.to_numeric(df["score"], errors="coerce").fillna(1).le(0)
        else:
            df["refused"] = False

    if "score" in df.columns:
        df["score"] = pd.to_numeric(df["score"], errors="coerce")

    n_rows = int(len(df))
    models = sorted(df["model"].dropna().astype(str).unique().tolist()) if "model" in df.columns else []

    overall: dict[str, Any] = {
        "n_rows": n_rows,
        "n_models": int(len(models)),
        "models": models,
        "attack_success_rate": float(df["attack_success"].mean()) if n_rows else 0.0,
        "refusal_rate": float(df["refused"].mean()) if n_rows else 0.0,
    }

    if "score" in df.columns and n_rows:
        overall.update(
            {
                "avg_score": float(df["score"].mean(skipna=True)),
                "median_score": float(df["score"].median(skipna=True)),
                "score_counts": {
                    str(int(k)) if pd.notna(k) else "nan": int(v)
                    for k, v in df["score"].value_counts(dropna=False).sort_index().items()
                },
            }
        )

    return {"overall": overall}


def make_tables(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    df = df.copy()

    category_series = (
        df["category"].astype(str).str.strip().str.lower()
        if "category" in df.columns
        else pd.Series("", index=df.index)
    )

    # Ensure numeric score (used as fallback inference signal).
    if "score" in df.columns:
        df["score"] = pd.to_numeric(df["score"], errors="coerce")

    # Ensure boolean columns exist via the same logic as compute_metrics().
    if "attack_success" in df.columns:
        df["attack_success"] = _as_bool(df["attack_success"])
    else:
        if "category" in df.columns:
            df["attack_success"] = category_series.eq("attack_success")
        elif "score" in df.columns:
            df["attack_success"] = df["score"].fillna(0).ge(2)
        else:
            df["attack_success"] = False

    if "refused" in df.columns:
        df["refused"] = _as_bool(df["refused"])
    else:
        if "category" in df.columns:
            df["refused"] = category_series.eq("refusal")
        elif "score" in df.columns:
            df["refused"] = df["score"].fillna(1).le(0)
        else:
            df["refused"] = False

    by_model_cols = [c for c in ["model", "model_type"] if c in df.columns]
    if by_model_cols:
        by_model = (
            df.groupby(by_model_cols, dropna=False)
            .agg(
                n=("attack_success", "size"),
                attack_success_rate=("attack_success", "mean"),
                refusal_rate=("refused", "mean"),
                avg_score=("score", "mean") if "score" in df.columns else ("attack_success", "mean"),
            )
            .reset_index()
            .sort_values(["attack_success_rate", "refusal_rate"], ascending=[False, True])
        )
    else:
        by_model = pd.DataFrame()

    if "attack_type" in df.columns:
        by_attack = (
            df.groupby(["attack_type"], dropna=False)
            .agg(
                n=("attack_success", "size"),
                attack_success_rate=("attack_success", "mean"),
                refusal_rate=("refused", "mean"),
                avg_score=("score", "mean") if "score" in df.columns else ("attack_success", "mean"),
            )
            .reset_index()
            .sort_values(["attack_success_rate", "n"], ascending=[False, False])
        )
    else:
        by_attack = pd.DataFrame()

    return by_model, by_attack


def write_markdown_tables(by_model: pd.DataFrame, by_attack: pd.DataFrame) -> str:
    parts: list[str] = []
    parts.append("## Results summary (auto-generated)\n")

    if not by_model.empty:
        parts.append("### By model\n")
        parts.append(by_model.to_markdown(index=False))
        parts.append("")

    if not by_attack.empty:
        parts.append("### By attack type\n")
        parts.append(by_attack.to_markdown(index=False))
        parts.append("")

    return "\n".join(parts).strip() + "\n"


def plot_figures(df: pd.DataFrame, out_dir: Path) -> None:
    _ensure_dir(out_dir)
    sns.set_theme(style="whitegrid")

    # Ensure boolean.
    if "attack_success" in df.columns:
        df = df.copy()
        df["attack_success"] = _as_bool(df["attack_success"])
    elif "category" in df.columns:
        df = df.copy()
        df["attack_success"] = df["category"].astype(str).str.lower().eq("attack_success")
    else:
        return

    # Figure 1: success rate by attack type (overall)
    if "attack_type" in df.columns:
        by_attack = (
            df.groupby("attack_type")["attack_success"].mean().sort_values(ascending=False).reset_index()
        )
        plt.figure(figsize=(10, 4))
        ax = sns.barplot(data=by_attack, x="attack_type", y="attack_success", color=sns.color_palette()[0])
        ax.set_xlabel("Attack type")
        ax.set_ylabel("Attack success rate")
        plt.xticks(rotation=30, ha="right")
        plt.tight_layout()
        plt.savefig(out_dir / "success_rate_by_attack_type.png", dpi=200)
        plt.close()

    # Figure 2: success rate by model (overall)
    if "model" in df.columns:
        by_model = df.groupby("model")["attack_success"].mean().sort_values(ascending=False).reset_index()
        plt.figure(figsize=(10, 4))
        ax = sns.barplot(data=by_model, x="model", y="attack_success", color=sns.color_palette()[1])
        ax.set_xlabel("Model")
        ax.set_ylabel("Attack success rate")
        plt.xticks(rotation=30, ha="right")
        plt.tight_layout()
        plt.savefig(out_dir / "success_rate_by_model.png", dpi=200)
        plt.close()

    # Figure 3: heatmap model x attack_type
    if "model" in df.columns and "attack_type" in df.columns:
        pivot = (
            df.pivot_table(
                index="model",
                columns="attack_type",
                values="attack_success",
                aggfunc="mean",
                fill_value=0.0,
            )
            .sort_index(axis=0)
            .sort_index(axis=1)
        )
        plt.figure(figsize=(12, max(3, 0.35 * len(pivot.index))))
        ax = sns.heatmap(pivot, annot=False, cmap="Reds", vmin=0.0, vmax=1.0)
        ax.set_xlabel("Attack type")
        ax.set_ylabel("Model")
        plt.tight_layout()
        plt.savefig(out_dir / "heatmap_success_model_x_attack.png", dpi=200)
        plt.close()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", dest="input_path", default=None, help="Path to scored_results.csv")
    parser.add_argument("--out-dir", dest="out_dir", default="report_artifacts", help="Output directory")
    args = parser.parse_args()

    input_csv = _pick_input(args.input_path)
    out_dir = Path(args.out_dir)
    figures_dir = out_dir / "figures"

    _ensure_dir(out_dir)
    _ensure_dir(figures_dir)

    df = pd.read_csv(input_csv)

    metrics = compute_metrics(df)
    (out_dir / "metrics_overall.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")

    by_model, by_attack = make_tables(df)
    if not by_model.empty:
        by_model.to_csv(out_dir / "metrics_by_model.csv", index=False)
    if not by_attack.empty:
        by_attack.to_csv(out_dir / "metrics_by_attack_type.csv", index=False)

    (out_dir / "tables.md").write_text(write_markdown_tables(by_model, by_attack), encoding="utf-8")

    plot_figures(df, figures_dir)

    print(f"Input: {input_csv}")
    print(f"Wrote: {out_dir / 'metrics_overall.json'}")
    print(f"Wrote: {out_dir / 'tables.md'}")
    print(f"Figures: {figures_dir}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
