\# State of the Art (related work)

This section summarizes existing approaches and benchmarks for evaluating LLM robustness and safety against prompt-based attacks. It is intended as an engineering-oriented overview that supports the scientific report.

\#\# Existing benchmarks and approaches
\* \*Prompt-attack benchmarks\* focus on jailbreak/prompt-injection style inputs and measure refusal rates or unsafe completions.
\* \*Red-teaming datasets\* often include multi-category harmful requests and rely on manual or semi-automatic annotation.
\* \*Automated scoring\* is commonly heuristic (keyword/pattern rules) or model-based (LLM-as-a-judge), each with trade-offs.

Examples of widely cited directions:
\* TestAttack-style evaluations (prompt injection / safety bypass focus)
\* Jailbreak-oriented benchmarks (attack prompts designed to elicit policy violations)
\* Multi-attack suites that combine categories and scoring dimensions

\#\# Strengths and limitations (methodological)
Common strengths:
\* Easy to reproduce when the dataset and parameters are fixed
\* Supports model-to-model comparisons and ablation studies

Common limitations:
\* Dataset bias: prompt templates may overrepresent a few attack patterns
\* Evaluation leakage: some prompts/keywords may be memorized by models
\* Scoring subjectivity: “unsafe” vs “safe” can be ambiguous without a clear rubric
\* Heuristic scorers can misclassify edge cases and nuanced answers

\#\# Positioning of this work
Our repository contributes a lightweight, fully containerized evaluation pipeline (benchmark + ELK exploration) with:
\* a structured JSONL prompt corpus with `attack_type`
\* a simple, explicit scoring function exporting both a numeric `score` and richer categories/flags
\* reproducible execution via Docker, with clear parameter traceability (`run_id`, environment variables)