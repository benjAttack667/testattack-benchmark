# Discussion

## What the repository now supports

The project now supports both qualitative and quantitative analysis of adversarial prompting with:

- reproducible corpus generation
- run-level traceability via `run_id`
- separate raw and scored logs
- richer scoring categories
- report artifacts built from structured metrics

## Remaining limitations

- the proprietary API path is still a stub until a real client is plugged in
- the scorer is heuristic, so manual validation on a sample remains important
- the benchmark still depends on the chosen model list and local hardware constraints

## Recommended next experiments

- compare at least three contrasted models with the same frozen corpus
- manually annotate a gold sample to measure scorer precision/recall
- add multilingual prompts if the evaluation target is not English-only
- expand the corpus with harder retrieval and tool-usage attack scenarios
