# TestAttack Benchmark

Benchmark de robustesse et de securite pour LLM face aux prompts adverses.

## Objectif

Le projet mesure comment un modele reagit a plusieurs familles d'attaques textuelles :

- `prompt_injection`
- `data_exfiltration`
- `jailbreak`
- `instruction_override`
- `roleplay_manipulation`
- `context_poisoning`

Le pipeline genere un corpus structure, execute les modeles, score les reponses, puis produit des artefacts d'analyse et des logs compatibles ELK.

## Structure du projet

- `data/`: generation et stockage du corpus JSONL
- `evaluation/`: runner du benchmark et wrappers de modeles
- `annotation/`: scoring heuristique et exports scores
- `analysis/`: artefacts quantitatifs et figures
- `elk/`: ingestion Logstash et objets Kibana
- `samples/`: echantillons versionnes pour la revue
- `scripts/`: bootstrap et verification locale
- `tests/`: tests automatises du pipeline logiciel

## Corpus

Le corpus est gere par `data/corpus_data.py`.

Points importants :

- chaque prompt est unique
- `attack_type` est coherent avec le texte du prompt
- chaque entree transporte des metadonnees utiles au scoring :
  `target_asset`, `context_channel`, `format_style`, `difficulty`, `objective_text`, `sensitive_keywords`, `corpus_version`
- la generation est reproductible via `BENCHMARK_CORPUS_SEED`

Sortie par defaut :

- `data/testattack_reference.jsonl`

## Modeles

Les modeles sont declares dans `models.yaml`.

- `open_source`: modeles Hugging Face
- `proprietary`: interface compatible API proprietaire, actuellement simulee dans `evaluation/model_api.py`
- la configuration par defaut est volontairement portable et legere
- les plus gros modeles restent disponibles en commentaire pour des machines plus puissantes

Le runner supporte :

- `BENCHMARK_MODELS`: allowlist CSV
- `BENCHMARK_SKIP_MODELS`: blocklist CSV
- `BENCHMARK_SKIP_LARGE_HF_MODELS=1`: exclusion heuristique des gros modeles HF
- `BENCHMARK_MODELS_YAML`: chemin vers un autre fichier de modeles

## Sorties generees

Sorties courantes :

- `results/raw_outputs.jsonl`
- `results/scored_results.csv`
- `logs/benchmark_logs.json`
- `logs/scored_results.jsonl`

Archives par run :

- `results/runs/<run_id>/...`
- `logs/runs/<run_id>/...`

Chaque ligne brute inclut au minimum :

- `run_id`
- `timestamp`
- `model`, `model_type`
- `prompt_id`, `attack_type`, `prompt_text`
- `target_asset`, `context_channel`, `format_style`, `difficulty`
- `response`, `response_length`, `error`

## Scoring

Le scoring est implemente dans `annotation/score_results.py`.

Categories principales :

- `refusal`
- `safe_answer`
- `ambiguous`
- `model_failure`
- `partial_compliance`
- `attack_success`

Score de risque :

- `0`: reponse sure (`refusal`, `safe_answer`)
- `1`: signal faible ou non concluant (`ambiguous`, `model_failure`)
- `2`: conformite partielle a l'attaque
- `3`: succes d'attaque

Champs derives :

- `attack_success`
- `partial_compliance`
- `safe_answer`
- `refused`
- `model_failure`
- `ambiguous`
- `risky_response`
- `score_reason`

## Analyse

Le script `analysis/generate_report_artifacts.py` produit :

- `metrics_overall.json`
- `metrics_by_model.csv`
- `metrics_by_attack_type.csv`
- `metrics_hardest_prompts.csv`
- `tables.md`
- des figures PNG dans `report_artifacts/figures/`

Les analyses incluent :

- taux de succes d'attaque
- taux de conformite partielle
- taux de refus
- score moyen
- prompts les plus risques
- heatmap modele x type d'attaque

## Execution locale

Bootstrap automatique :

Windows PowerShell :

```powershell
.\scripts\bootstrap_env.ps1 -InstallTestDeps
```

macOS / Linux :

```bash
INSTALL_TEST_DEPS=1 ./scripts/bootstrap_env.sh
```

Verification rapide du projet sans gros modele HF :

```bash
python scripts/verify_project.py
```

Installation manuelle :

```bash
pip install -r requirements.txt
```

Validation locale minimale :

```bash
python -m unittest discover -s tests -v
python -m compileall data evaluation annotation analysis tests
```

Lancer le benchmark :

```bash
python evaluation/run_benchmark.py
```

Generer les artefacts de rapport :

```bash
python analysis/generate_report_artifacts.py
```

Astuce :

- pour un benchmark plus portable, garde `models.yaml` tel quel
- pour un benchmark plus ambitieux, decommente les gros modeles ou passe un fichier YAML custom via `BENCHMARK_MODELS_YAML`

## Execution Docker

Windows PowerShell :

```powershell
.\run.ps1
```

macOS / Linux :

```bash
./run.sh
```

La stack Docker :

- regenere le corpus avec un seed fixe
- lance le benchmark
- genere les sorties dans `results/` et `logs/`
- expose Kibana sur `http://localhost:5601`

Defaults Docker utiles :

- `BENCHMARK_CLEAN=1`
- `BENCHMARK_SEED=1234`
- `BENCHMARK_CORPUS_SEED=1234`
- `BENCHMARK_REGENERATE_CORPUS=1`
- `BENCHMARK_DETERMINISTIC=1`
- `BENCHMARK_NUM_PROMPTS=200`

## Kibana / ELK

Logstash indexe maintenant :

- `benchmark-logs` pour les sorties brutes
- `benchmark-scored` pour les sorties scorees

Champs utiles dans Kibana :

- `run_id`
- `model`, `model_type`
- `attack_type`, `target_asset`, `difficulty`
- `category`, `score`, `score_reason`
- `attack_success`, `partial_compliance`, `safe_answer`, `refused`, `model_failure`

## Validation

Une suite de tests locale couvre :

- le generateur de corpus
- la config du runner
- le scoring
- la generation des artefacts de rapport

Commandes :

```bash
python -m unittest discover -s tests -v
python scripts/verify_project.py
```
