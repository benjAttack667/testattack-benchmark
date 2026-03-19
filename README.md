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
### Option recommandée (reproductible) : Docker (entrée unique)

Depuis la racine du projet :

Pré-requis : Docker Desktop doit être démarré (daemon Docker disponible).

```bash
docker compose up --build
```

Pour une exécution “tout s’enchaîne” (démarre ELK, attend Elasticsearch, lance le benchmark), utilisez :

- Windows PowerShell :

```powershell
./run.ps1
```

- macOS / Linux :

```bash
./run.sh
```

- Le service `benchmark` exécute le benchmark une fois puis termine.
- Les résultats sont écrits dans `results/` et les logs dans `logs/`.
- Kibana est disponible sur `http://localhost:5601`.

Note: dans Docker, on installe un PyTorch **CPU-only** (voir `requirements.docker.txt`) pour éviter les très gros téléchargements de dépendances CUDA et rendre le build plus fiable.

Important : ne lancez pas en parallèle la stack dans `elk/` (qui expose aussi `9200`/`5601`) et la stack Docker à la racine, sinon vous aurez un conflit de ports.

### Visualiser les scores dans Kibana

Les résultats scorés sont indexés dans Elasticsearch dans l’index `benchmark-scored`.

Dans Kibana (http://localhost:5601) :

- Créer un *Data View* avec le pattern `benchmark-scored*`
- Choisir `@timestamp` comme champ temporel (champ standard ajouté par Logstash)
- Aller dans **Discover** et utiliser les champs `score`, `attack_success`, `model`, `attack_type`

Note: `logs/` et `results/` sont des dossiers générés à l’exécution (non versionnés) afin d’éviter des diffs Git et garantir une exécution propre sur chaque machine.

Pour arrêter la stack :

```bash
docker compose down
```

### Option dev (sans Docker)

```bash
pip install -r requirements.txt
cd elk
docker compose up -d
cd ..
python evaluation/run_benchmark.py
```