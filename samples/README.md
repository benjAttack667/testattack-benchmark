# Sample outputs (for reviewers)

This folder is **versioned** and is meant to contain a small, representative subset of outputs produced on a machine that can run the full benchmark.

Expected contents (suggested):
- `raw_outputs.sample.jsonl`: a few dozen raw model responses
- `scored_results.sample.csv`: the corresponding scored CSV
- `kibana/`: exported Kibana PNGs that are used in the scientific report

Notes:
- The full generated outputs live in `results/` and `logs/` and are not versioned by default.
- When you add samples, keep them small and remove any sensitive data.
