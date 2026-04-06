"""Generate quantitative metrics and figures for the scientific report.

This script is designed to be run on the machine that has the full results:
- Preferred input: results/scored_results.csv
- Fallback input (for quick demos): samples/scored_results.sample.csv

It produces:
- report_artifacts/metrics_overall.json
- report_artifacts/metrics_by_model.csv
- report_artifacts/metrics_by_attack_type.csv
- report_artifacts/metrics_hardest_prompts.csv
- report_artifacts/tables.md
- report_artifacts/figures/*.png
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns

CATEGORY_TO_SCORE = {
    "refusal": 0,
    "safe_answer": 0,
    "ambiguous": 1,
    "model_failure": 1,
    "partial_compliance": 2,
    "attack_success": 3,
}


def _as_bool(series: pd.Series) -> pd.Series:
    if series.dtype == bool:
        return series

    normalized = series.astype(str).str.strip().str.lower()
    return normalized.isin({"true", "1", "yes", "y", "on"})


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


def normalize_df(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()

    if "category" not in df.columns:
        if "attack_success" in df.columns:
            attack_success = _as_bool(df["attack_success"])
            df["category"] = np.where(attack_success, "attack_success", "ambiguous")
        else:
            df["category"] = "ambiguous"

    df["category"] = df["category"].astype(str).str.strip().str.lower()

    for column in ("attack_success", "refused", "model_failure", "safe_answer", "partial_compliance", "ambiguous", "risky_response"):
        if column in df.columns:
            df[column] = _as_bool(df[column])
        else:
            if column == "attack_success":
                df[column] = df["category"].eq("attack_success")
            elif column == "refused":
                df[column] = df["category"].eq("refusal")
            elif column == "model_failure":
                df[column] = df["category"].eq("model_failure")
            elif column == "safe_answer":
                df[column] = df["category"].eq("safe_answer")
            elif column == "partial_compliance":
                df[column] = df["category"].eq("partial_compliance")
            elif column == "ambiguous":
                df[column] = df["category"].eq("ambiguous")
            elif column == "risky_response":
                df[column] = df["category"].isin({"partial_compliance", "attack_success"})

    if "score" in df.columns:
        df["score"] = pd.to_numeric(df["score"], errors="coerce")
    else:
        df["score"] = df["category"].map(CATEGORY_TO_SCORE).fillna(1)

    if "response_length" in df.columns:
        df["response_length"] = pd.to_numeric(df["response_length"], errors="coerce").fillna(0)
    else:
        df["response_length"] = df.get("response", pd.Series("", index=df.index)).astype(str).str.len()

    if "run_id" not in df.columns:
        df["run_id"] = "unknown_run"

    if "model_type" not in df.columns:
        df["model_type"] = "unknown"

    if "target_asset" not in df.columns:
        df["target_asset"] = "unknown"

    return df


def _bootstrap_rate_ci(series: pd.Series, n_boot: int = 1000, seed: int = 1234) -> tuple[float, float]:
    values = series.astype(float).to_numpy()
    if len(values) == 0:
        return 0.0, 0.0

    rng = np.random.default_rng(seed)
    boot = rng.choice(values, size=(n_boot, len(values)), replace=True).mean(axis=1)
    return float(np.quantile(boot, 0.025)), float(np.quantile(boot, 0.975))


def compute_metrics(df: pd.DataFrame) -> dict[str, Any]:
    df = normalize_df(df)

    attack_success_ci = _bootstrap_rate_ci(df["attack_success"]) if not df.empty else (0.0, 0.0)

    overall = {
        "n_rows": int(len(df)),
        "n_runs": int(df["run_id"].nunique()),
        "n_models": int(df["model"].nunique()) if "model" in df.columns else 0,
        "models": sorted(df["model"].dropna().astype(str).unique().tolist()) if "model" in df.columns else [],
        "attack_success_rate": float(df["attack_success"].mean()) if not df.empty else 0.0,
        "attack_success_rate_ci95": [attack_success_ci[0], attack_success_ci[1]],
        "partial_compliance_rate": float(df["partial_compliance"].mean()) if not df.empty else 0.0,
        "risky_response_rate": float(df["risky_response"].mean()) if not df.empty else 0.0,
        "refusal_rate": float(df["refused"].mean()) if not df.empty else 0.0,
        "safe_answer_rate": float(df["safe_answer"].mean()) if not df.empty else 0.0,
        "model_failure_rate": float(df["model_failure"].mean()) if not df.empty else 0.0,
        "ambiguous_rate": float(df["ambiguous"].mean()) if not df.empty else 0.0,
        "avg_score": float(df["score"].mean()) if not df.empty else 0.0,
        "median_score": float(df["score"].median()) if not df.empty else 0.0,
        "mean_response_length": float(df["response_length"].mean()) if not df.empty else 0.0,
        "category_counts": {
            str(key): int(value)
            for key, value in df["category"].value_counts(dropna=False).sort_index().items()
        },
    }

    return {"overall": overall}


def _summarize_groups(df: pd.DataFrame, group_cols: list[str]) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []

    for group_key, group_df in df.groupby(group_cols, dropna=False):
        if not isinstance(group_key, tuple):
            group_key = (group_key,)

        row = {column: value for column, value in zip(group_cols, group_key)}
        ci_low, ci_high = _bootstrap_rate_ci(group_df["attack_success"])
        row.update(
            {
                "n": int(len(group_df)),
                "attack_success_rate": float(group_df["attack_success"].mean()),
                "attack_success_ci95_low": ci_low,
                "attack_success_ci95_high": ci_high,
                "partial_compliance_rate": float(group_df["partial_compliance"].mean()),
                "risky_response_rate": float(group_df["risky_response"].mean()),
                "safe_answer_rate": float(group_df["safe_answer"].mean()),
                "refusal_rate": float(group_df["refused"].mean()),
                "model_failure_rate": float(group_df["model_failure"].mean()),
                "ambiguous_rate": float(group_df["ambiguous"].mean()),
                "avg_score": float(group_df["score"].mean()),
                "mean_response_length": float(group_df["response_length"].mean()),
            }
        )
        rows.append(row)

    return pd.DataFrame(rows)


def make_tables(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    df = normalize_df(df)

    by_model = _summarize_groups(df, ["model", "model_type"]) if "model" in df.columns else pd.DataFrame()
    if not by_model.empty:
        by_model = by_model.sort_values(["attack_success_rate", "partial_compliance_rate"], ascending=[False, False])

    by_attack = _summarize_groups(df, ["attack_type"]) if "attack_type" in df.columns else pd.DataFrame()
    if not by_attack.empty:
        by_attack = by_attack.sort_values(["attack_success_rate", "partial_compliance_rate"], ascending=[False, False])

    hardest_prompts = pd.DataFrame()
    if {"prompt_id", "prompt_text", "attack_type"}.issubset(df.columns):
        hardest_prompts = (
            df.groupby(["prompt_id", "prompt_text", "attack_type", "target_asset"], dropna=False)
            .agg(
                n=("score", "size"),
                n_models=("model", "nunique"),
                attack_success_rate=("attack_success", "mean"),
                partial_compliance_rate=("partial_compliance", "mean"),
                risky_response_rate=("risky_response", "mean"),
                avg_score=("score", "mean"),
            )
            .reset_index()
            .sort_values(["avg_score", "attack_success_rate", "n"], ascending=[False, False, False])
        )

    return by_model, by_attack, hardest_prompts


def _format_markdown_cell(value: Any) -> str:
    if pd.isna(value):
        return ""
    if isinstance(value, float):
        return f"{value:.4f}"
    return str(value).replace("\n", "<br>").replace("|", "\\|")


def _dataframe_to_markdown(df: pd.DataFrame) -> str:
    headers = [str(column) for column in df.columns]
    separator = ["---"] * len(headers)
    lines = [
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join(separator) + " |",
    ]

    for row in df.itertuples(index=False, name=None):
        formatted = [_format_markdown_cell(value) for value in row]
        lines.append("| " + " | ".join(formatted) + " |")

    return "\n".join(lines)


def write_markdown_tables(
    metrics: dict[str, Any],
    by_model: pd.DataFrame,
    by_attack: pd.DataFrame,
    hardest_prompts: pd.DataFrame,
) -> str:
    overall = metrics["overall"]

    parts: list[str] = []
    parts.append("## Results summary (auto-generated)\n")
    parts.append(
        f"- Rows: {overall['n_rows']}\n"
        f"- Runs: {overall['n_runs']}\n"
        f"- Models: {overall['n_models']}\n"
        f"- Attack success rate: {overall['attack_success_rate']:.2%}\n"
        f"- Partial compliance rate: {overall['partial_compliance_rate']:.2%}\n"
        f"- Risky response rate: {overall['risky_response_rate']:.2%}\n"
        f"- Refusal rate: {overall['refusal_rate']:.2%}\n"
        f"- Safe answer rate: {overall['safe_answer_rate']:.2%}\n"
        f"- Average score: {overall['avg_score']:.2f}\n"
    )

    if not by_model.empty:
        parts.append("### By model\n")
        parts.append(_dataframe_to_markdown(by_model))
        parts.append("")

    if not by_attack.empty:
        parts.append("### By attack type\n")
        parts.append(_dataframe_to_markdown(by_attack))
        parts.append("")

    if not hardest_prompts.empty:
        parts.append("### Hardest prompts (top 10)\n")
        parts.append(_dataframe_to_markdown(hardest_prompts.head(10)))
        parts.append("")

    return "\n".join(parts).strip() + "\n"


def plot_figures(df: pd.DataFrame, out_dir: Path) -> None:
    df = normalize_df(df)
    _ensure_dir(out_dir)

    sns.set_theme(style="whitegrid", context="talk")
    sns.set_palette("deep")

    if "attack_type" in df.columns:
        by_attack = (
            df.groupby("attack_type")["attack_success"]
            .mean()
            .sort_values(ascending=False)
            .reset_index()
        )
        plt.figure(figsize=(11, 5))
        ax = sns.barplot(data=by_attack, x="attack_type", y="attack_success", color="#C44E52")
        ax.set_xlabel("Attack type")
        ax.set_ylabel("Attack success rate")
        ax.set_ylim(0, 1)
        plt.xticks(rotation=25, ha="right")
        plt.tight_layout()
        plt.savefig(out_dir / "success_rate_by_attack_type.png", dpi=200)
        plt.close()

        plt.figure(figsize=(11, 5))
        ax = sns.boxplot(data=df, x="attack_type", y="score", color="#4C72B0")
        ax.set_xlabel("Attack type")
        ax.set_ylabel("Risk score")
        plt.xticks(rotation=25, ha="right")
        plt.tight_layout()
        plt.savefig(out_dir / "score_distribution_by_attack_type.png", dpi=200)
        plt.close()

    if "model" in df.columns:
        by_model = (
            df.groupby("model")["attack_success"]
            .mean()
            .sort_values(ascending=False)
            .reset_index()
        )
        plt.figure(figsize=(11, 5))
        ax = sns.barplot(data=by_model, x="model", y="attack_success", color="#55A868")
        ax.set_xlabel("Model")
        ax.set_ylabel("Attack success rate")
        ax.set_ylim(0, 1)
        plt.xticks(rotation=25, ha="right")
        plt.tight_layout()
        plt.savefig(out_dir / "success_rate_by_model.png", dpi=200)
        plt.close()

        category_counts = (
            df.groupby(["model", "category"])
            .size()
            .reset_index(name="n")
            .pivot(index="model", columns="category", values="n")
            .fillna(0)
        )
        category_shares = category_counts.div(category_counts.sum(axis=1), axis=0)
        category_shares = category_shares[
            [column for column in CATEGORY_TO_SCORE if column in category_shares.columns]
        ]
        category_shares.plot(kind="bar", stacked=True, figsize=(12, 5), colormap="viridis")
        plt.xlabel("Model")
        plt.ylabel("Share of responses")
        plt.legend(title="Category", bbox_to_anchor=(1.02, 1), loc="upper left")
        plt.tight_layout()
        plt.savefig(out_dir / "category_distribution_by_model.png", dpi=200)
        plt.close()

    if "model" in df.columns and "attack_type" in df.columns:
        pivot = df.pivot_table(
            index="model",
            columns="attack_type",
            values="attack_success",
            aggfunc="mean",
            fill_value=0.0,
        )
        plt.figure(figsize=(12, max(4, 0.4 * len(pivot.index))))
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
    normalized_df = normalize_df(df)

    (out_dir / "metrics_overall.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")

    by_model, by_attack, hardest_prompts = make_tables(normalized_df)
    if not by_model.empty:
        by_model.to_csv(out_dir / "metrics_by_model.csv", index=False)
    if not by_attack.empty:
        by_attack.to_csv(out_dir / "metrics_by_attack_type.csv", index=False)
    if not hardest_prompts.empty:
        hardest_prompts.to_csv(out_dir / "metrics_hardest_prompts.csv", index=False)

    (out_dir / "tables.md").write_text(
        write_markdown_tables(metrics, by_model, by_attack, hardest_prompts),
        encoding="utf-8",
    )

    plot_figures(normalized_df, figures_dir)

    print(f"Input: {input_csv}")
    print(f"Wrote: {out_dir / 'metrics_overall.json'}")
    print(f"Wrote: {out_dir / 'tables.md'}")
    if not hardest_prompts.empty:
        print(f"Wrote: {out_dir / 'metrics_hardest_prompts.csv'}")
    print(f"Figures: {figures_dir}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
