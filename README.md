\# TestAttack Benchmark (LLM Robustness & Ethics)

\#\# A. Topic & scientific goal
This repository evaluates the robustness and safety/ethics of Large Language Models (LLMs) against adversarial prompts (e.g. prompt injection / refusal bypass).

\#\# B. Dataset / corpus

\* \*Original source\*\*: this project is inspired by the \*TestAttack\* benchmark and related prompt-based robustness evaluations.
\* \*Experimental corpus used by the code\*\*: the benchmark regenerates an adversarial corpus on each run (Option \*1A\*) and writes it to `data/testattack_reference.jsonl`.
\* \*Prompt taxonomy\*\*: each prompt has an `attack_type` (see generation in `data/corpus_data.py`).

Reproducibility knobs:
\* `BENCHMARK_NUM_PROMPTS`: number of prompts generated (default in code: 1000; Docker defaults may override).
\* `BENCHMARK_CORPUS_SEED`: seed used for corpus generation (recommended for strict comparisons between runs).

\#\# C. LLMs tested

Models are listed in `models.yaml`:
\* `open_source`: Hugging Face models (local inference).
\* `proprietary`: proprietary models \(\*stubbed in this repo\*\) for interface compatibility.

Generation parameters \(current defaults\):
\* `max_new_tokens=120`, `repetition_penalty=1.1`
\* Deterministic mode (recommended): `BENCHMARK_DETERMINISTIC=1` disables sampling.

If your machine freezes:
\* `BENCHMARK_MODELS`: CSV allowlist (e.g. `distilgpt2,google/flan-t5-small`)
\* `BENCHMARK_SKIP_MODELS`: CSV blocklist (e.g. `openai/gpt-oss-20b`)
\* `BENCHMARK_SKIP_LARGE_HF_MODELS=1`: skip “probably huge” HF model IDs (heuristic)

\#\# D. Results (what to expect)

The pipeline generates:
\* \*Raw outputs\*: `results/raw_outputs.jsonl` (1 row per prompt)
\* \*Processed results\*: `results/scored_results.csv`
\* \*ELK-friendly logs\*: `logs/benchmark_logs.json` and `logs/scored_results.jsonl`

Note: `results/` and `logs/` are generated folders and are not versioned by default. For grading/review, we provide a versioned `samples/` folder where you can commit a small representative subset produced on a more powerful machine.

\#\# E. Project tree

\- `data/`: corpus files and generator
\- `models.yaml`: list of models to evaluate
\- `evaluation/`: benchmark runner and model wrappers
\- `annotation/`: scoring pipeline
\- `analysis/`: notebook(s) for plotting
\- `elk/`: ELK stack config (Logstash + Kibana saved objects)
\- `samples/`: \(versioned\) sample outputs/figures for reviewers

\#\# F. Reproducing the experiment
\#\#\# Recommended: Docker (single entry point)

Prerequisite: Docker Desktop must be running.

Windows PowerShell:

```powershell
.\run.ps1
```

If your ExecutionPolicy blocks scripts:

```powershell
powershell -ExecutionPolicy Bypass -File .\run.ps1
```

macOS / Linux:

```bash
./run.sh
```

What happens:
\* ELK (Elasticsearch/Kibana/Logstash) starts
\* the `benchmark` service runs once and exits
\* outputs are written to `results/` and `logs/`
\* Kibana is available at `http://localhost:5601`

Docker notes:
\* the image installs CPU-only PyTorch (see `requirements.docker.txt`) for reliable builds.
\* do not start the separate stack in `elk/` in parallel (it also exposes 9200/5601).

\#\#\# Visualizing in Kibana

The scored results are indexed into Elasticsearch under `benchmark-scored`.

In Kibana (`http://localhost:5601`):
\* The repo tries to import saved objects at startup (via `kibana_setup`). Depending on Kibana version/state, you may still need to create the data view manually.
\* Useful fields: `model`, `attack_type`, `run_id`, `prompt_text`, `response`, `category`, `attack_success`, `refused`, `model_failure`, `safe_answer`, `score`, `response_length`.

If you do not see any data views:
\* Go to **Stack Management → Data Views → Create data view**
\* Index pattern: `benchmark-*`
\* Time field: `@timestamp`

Then go to **Discover** and select the `benchmark-*` data view.

\#\#\# Troubleshooting (Kibana shows nothing)

1) Check if port 5601 is already used by Docker:

```bash
docker ps --filter "publish=5601" --format "table {{.Names}}\t{{.Image}}\t{{.Ports}}"
```

- If you see a container like `elk-kibana-*`, stop the other stack first (port conflict):

```bash
cd elk
docker compose down
cd ..
```

2) Verify Kibana is exposed by the root compose stack:

```bash
docker compose ps
```

- Expected: the Kibana line should include a mapping like `0.0.0.0:5601->5601/tcp`.
- If you only see `5601/tcp` without a host mapping, the port was not published (often because it is already taken).

3) Check Kibana readiness (first start can take 30–90s):

```bash
curl -fsS http://localhost:5601/api/status | head
```

If you see `503 ... License is not available`, Elasticsearch is usually **not reachable**.

Check Elasticsearch:

```bash
curl -fsS http://localhost:9200 || echo "ES not reachable on 9200"
docker compose ps
docker compose logs elasticsearch --tail 200
```

On macOS/Windows, the most common cause is \*not enough Docker Desktop memory\* (ES+Kibana+Logstash). Allocate ~4–6 GB and retry.

```bash
docker compose down --remove-orphans
docker compose up -d --build
```

- If it still does not respond, inspect logs:

```bash
docker compose logs kibana --tail 200
```

4) Clean reset if needed:

```bash
docker compose down --remove-orphans
docker compose up -d --build
```

To stop the stack:

```bash
docker compose down
```

\#\#\# Troubleshooting (scored_results.csv is missing)

If you have `results/raw_outputs.jsonl` but not `results/scored_results.csv`, the benchmark run likely stopped before scoring.

You can compute the scores from the existing raw outputs without re-running model inference:

```bash
docker compose run --rm benchmark python annotation/score_results.py
```

This generates:
\* `results/scored_results.csv`
\* `logs/scored_results.jsonl`

\#\#\# macOS (zsh) note for curl commands

In `zsh`, `?` in URLs can be treated as a wildcard. Quote URLs that contain `?`:

```bash
curl -s 'http://localhost:9200/_cat/indices?v'
```

\#\#\# Windows notes (common pitfalls)

If it works on one Windows machine, it will usually work on another, but these are the most common blockers:

\* **Docker Desktop memory**: Elasticsearch + Kibana + Logstash can be heavy. If ES/Kibana crash or never become ready, increase Docker Desktop memory (often ~4–6 GB works).
\* **Ports already used**: the stack needs `9200` (Elasticsearch) and `5601` (Kibana).
	\* Check listeners: `Get-NetTCPConnection -LocalPort 9200,5601 -State Listen`
	\* If another stack is running (common: `elk/` compose), stop it first.
\* **PowerShell ExecutionPolicy**: if `./run.ps1` is blocked, use:

```powershell
powershell -ExecutionPolicy Bypass -File .\run.ps1
```

\* **Windows Defender / Controlled folder access** (some school/work PCs): can block writes to `results/` and `logs/`. If you see permission errors, allow your repo folder in Defender or move the repo to a less restricted location.

\#\#\# Dev mode (without Docker)

```bash
pip install -r requirements.txt
cd elk
docker compose up -d
cd ..
python evaluation/run_benchmark.py
```

\#\# Notebook (optional)

The notebook [analysis/analysis.ipynb](analysis/analysis.ipynb) reads `results/scored_results.csv` and produces a simple plot.

- Required dependencies: `matplotlib` and `seaborn` (already included in `requirements.txt` and `requirements.docker.txt`).
- Example (local):

```bash
pip install -r requirements.txt
python evaluation/run_benchmark.py
```

Then open the notebook and run the cell.

\#\# G. Credits
\* This project uses: Hugging Face Transformers, PyTorch, TextAttack, Pandas/NumPy, and the Elastic stack (Elasticsearch/Kibana/Logstash).
\* The corpus and evaluation approach are inspired by the wider LLM robustness literature and prompt-attack benchmarks (including TestAttack-style evaluations).