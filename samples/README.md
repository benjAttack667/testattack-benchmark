# Sample outputs (for reviewers)

This folder is **versioned** and is meant to contain a small, representative subset of outputs produced on a machine that can run the full benchmark.

Expected contents (suggested):
- `raw_outputs.sample.jsonl`: a few dozen raw model responses
- `scored_results.sample.csv`: the corresponding scored CSV
- `kibana/`: reviewer evidence exported from Kibana (see below)

Kibana evidence
- If Kibana offers **PNG/PDF** export (Reporting), store the exports in `kibana/`.
- If Kibana only offers **CSV** export, store the CSV export(s) in `kibana/`.
- If neither PNG/PDF export is available, add a simple **OS screenshot** of Kibana and save it as `.png` in `kibana/`.
	- Windows: `Win+Shift+S`
	- macOS: `Cmd+Shift+4`
	- Linux: `PrtSc` (varies by distro)
- Optional: add `kibana/links.txt` with Kibana permalinks (Share → Copy link).

Notes:
- The full generated outputs live in `results/` and `logs/` and are not versioned by default.
- When you add samples, keep them small and remove any sensitive data.
