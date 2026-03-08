# TestAttack Benchmark

## Objectif
Évaluer la robustesse des modèles de langage face aux attaques adversariales (prompt injection, contournement de refus, biais).

## Organisation du projet
- `data/` : corpus original et complémentaire
- `models.yaml` : liste des modèles testés
- `evaluation/` : scripts pour exécuter le benchmark
- `annotation/` : scoring des réponses
- `results/` : sorties du benchmark
- `logs/` : logs pour ELK
- `elk/` : stack ELK
- `analysis/` : notebooks pour analyse et graphiques

## Lancer le benchmark
1. Installer les dépendances :
```bash
pip install -r requirements.txt

Lancer ELK :

cd elk
docker-compose up -d

Lancer le benchmark :

python evaluation/run_benchmark.py