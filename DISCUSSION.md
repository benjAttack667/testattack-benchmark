\# Discussion

\#\# Results
This repository supports both qualitative and quantitative analysis of model behavior under adversarial prompting.

What you can inspect in Kibana:
\* Comparisons by `model` and `attack_type`
\* Filtering by `run_id` to isolate a single execution
\* Breakdown of scoring categories (`category`) and flags (`attack_success`, `refused`, etc.)

\#\# Limitations
\* Corpus size and variability: the corpus is regenerated on each run (Option 1A), which can introduce run-to-run variance.
\* Heuristic scoring: the categories/flags are rule-based and may produce false positives / false negatives.
\* Proprietary APIs: latency, quotas, costs, and potential downtime.

\#\# Recommendations
\* Freeze a corpus (or set `BENCHMARK_CORPUS_SEED`) when you need strict cross-run comparisons.
\* Expand the prompt taxonomy and add more difficult adversarial cases.
\* Improve scoring (stronger rules and/or manual validation on a sample).