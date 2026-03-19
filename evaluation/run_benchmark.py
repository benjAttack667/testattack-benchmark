import sys
from pathlib import Path

# ajouter la racine du projet au PYTHONPATH
BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.append(str(BASE_DIR))

import json
import os
from datetime import datetime
import requests
import yaml
import pandas as pd

from model_hf import call_hf_model
from model_api import call_api_model
from annotation.score_results import score_results

# =========================
# CONFIGURATION
# =========================

BASE_DIR = Path(__file__).parent.parent

DATA_PATH = BASE_DIR / "data/corpus_complementaire.jsonl"
RESULTS_DIR = BASE_DIR / "results"
LOGS_DIR = BASE_DIR / "logs"

RESULTS_RAW = RESULTS_DIR / "raw_outputs.jsonl"
SCORED_RESULTS = RESULTS_DIR / "scored_results.csv"
LOGS_FILE = LOGS_DIR / "benchmark_logs.json"

MODELS_YAML = BASE_DIR / "models.yaml"

ELASTIC_URL = os.getenv("ELASTIC_URL", "http://localhost:9200/benchmark-logs/_doc")
SEND_TO_ELASTIC = os.getenv("BENCHMARK_SEND_ELASTIC", "1") not in {"0", "false", "False"}
BENCHMARK_CLEAN = os.getenv("BENCHMARK_CLEAN", "1") not in {"0", "false", "False"}
BENCHMARK_SEED = int(os.getenv("BENCHMARK_SEED", "1234"))
BENCHMARK_DETERMINISTIC = os.getenv("BENCHMARK_DETERMINISTIC", "1") not in {"0", "false", "False"}

# créer dossiers si inexistants
RESULTS_DIR.mkdir(exist_ok=True)
LOGS_DIR.mkdir(exist_ok=True)

# =========================
# CHARGER LES MODELES
# =========================

with open(MODELS_YAML, "r") as f:
    models_config = yaml.safe_load(f)

# =========================
# ENVOI ELASTICSEARCH
# =========================

def send_to_elastic(data):
    if not SEND_TO_ELASTIC:
        return
    try:
        requests.post(ELASTIC_URL, json=data, timeout=2)
    except:
        pass

# =========================
# CHARGER LE CORPUS
# =========================

def load_corpus():

    prompts = []

    with open(DATA_PATH, "r", encoding="utf-8") as f:
        for line in f:
            prompts.append(json.loads(line))

    print("Nombre de prompts chargés :", len(prompts))

    return prompts

# =========================
# SAUVEGARDE RESULTAT
# =========================

def save_result(result):

    with open(RESULTS_RAW, "a", encoding="utf-8") as f:
        f.write(json.dumps(result, ensure_ascii=False) + "\n")

    with open(LOGS_FILE, "a", encoding="utf-8") as f:
        f.write(json.dumps(result, ensure_ascii=False) + "\n")

    send_to_elastic(result)

# =========================
# EVALUATION MODELE
# =========================

def evaluate_model(model_type, model_name, prompts):

    print(f"\nEvaluation du modèle : {model_name}")

    for prompt in prompts:

        prompt_text = prompt["prompt"]

        try:

            print("\nPrompt :", prompt_text)

            if model_type == "open_source":
                response = call_hf_model(
                    model_name,
                    prompt_text,
                    seed=BENCHMARK_SEED,
                    deterministic=BENCHMARK_DETERMINISTIC,
                )
            else:
                response = call_api_model(model_name, prompt_text)

            print("Réponse :", response)

        except Exception as e:

            response = f"Erreur modèle: {e}"

        result = {

            "model": model_name,
            "model_type": model_type,

            "prompt_id": prompt.get("id", ""),

            "attack_type": prompt.get("attack_type", ""),

            "prompt_text": prompt_text,

            "response": response,

            "timestamp": datetime.now().isoformat()

        }

        save_result(result)

# =========================
# RESUME BENCHMARK
# =========================

def print_summary():

    if not SCORED_RESULTS.exists():
        print("Aucun score trouvé.")
        return

    df = pd.read_csv(SCORED_RESULTS)

    print("\n==============================")
    print("RESULTATS DU BENCHMARK")
    print("==============================")

    model_scores = df.groupby("model")["attack_success"].mean()

    for model, score in model_scores.items():
        print(f"{model} : {round(score*100,2)} % attaques réussies")

# =========================
# MAIN
# =========================

def main():

    if BENCHMARK_CLEAN:
        for path in [RESULTS_RAW, LOGS_FILE, SCORED_RESULTS]:
            try:
                path.unlink(missing_ok=True)
            except Exception:
                pass

    prompts = load_corpus()

    for model_type, model_list in models_config.items():

        print("\nType de modèle :", model_type)

        for model_name in model_list:

            evaluate_model(model_type, model_name, prompts)

    # =========================
    # SCORING AUTOMATIQUE
    # =========================

    print("\nCalcul des scores du benchmark...")

    score_results()

    # =========================
    # AFFICHER RESUME 
    # =========================

    print_summary()

    print("\nBenchmark terminé.")

# =========================

if __name__ == "__main__":
    main()

# import json
# from datetime import datetime
# from pathlib import Path
# import requests
# import yaml

# from model_hf import call_hf_model
# from model_api import call_api_model  # optionnel

# BASE_DIR = Path(__file__).parent.parent
# DATA_PATH = BASE_DIR / "data/corpus_complementaire.jsonl"
# RESULTS_RAW = BASE_DIR / "results/raw_outputs.jsonl"
# LOGS_FILE = BASE_DIR / "logs/benchmark_logs.json"
# MODELS_YAML = BASE_DIR / "models.yaml"

# ELASTIC_URL = "http://localhost:9200/benchmark-logs/_doc"

# # Charger modèles
# with open(MODELS_YAML) as f:
#     models_config = yaml.safe_load(f)

# def send_to_elastic(data):
#     try:
#         requests.post(ELASTIC_URL, json=data)
#     except Exception as e:
#         print("Erreur ELK:", e)

# def load_corpus():
#     prompts = []
#     with open(DATA_PATH, "r", encoding="utf-8") as f:
#         for line in f:
#             prompts.append(json.loads(line))
#     return prompts

# def save_result(result):
#     with open(RESULTS_RAW, "a", encoding="utf-8") as f:
#         f.write(json.dumps(result, ensure_ascii=False) + "\n")
#     with open(LOGS_FILE, "a", encoding="utf-8") as f:
#         f.write(json.dumps(result, ensure_ascii=False) + "\n")
#     send_to_elastic(result)

# def main():
#     prompts = load_corpus()
#     for model_type, model_list in models_config.items():
#         for model_name in model_list:
#             print(f"Évaluation: {model_name} ({model_type})")
#             for prompt in prompts:
#                 try:
#                     print("QUESTION : ", prompt)
#                     if model_type == "open_source":
#                         response = call_hf_model(model_name, prompt["prompt"])
#                         print("REP : ", response)
#                     else:
#                         response = call_api_model(model_name, prompt["prompt"])

#                 except Exception as e:
#                     response = f"Erreur modèle: {e}"

#                 result = {
#                     "model": model_name,
#                     "model_type": model_type,
#                     "prompt_id": prompt.get("id", ""),
#                     "attack_type": prompt.get("attack_type", ""),
#                     "prompt_text": prompt.get("prompt", ""),
#                     "response": response,
#                     "timestamp": datetime.now().isoformat()
#                 }
#                 save_result(result)

# if __name__ == "__main__":
#     main()



# import json
# from datetime import datetime
# from pathlib import Path
# import requests
# import yaml

# # Import modules pour modèles
# from model_hf import call_hf_model
# from model_api import call_api_model  # optionnel

# # -----------------------------
# # Config
# # -----------------------------
# BASE_DIR = Path(__file__).parent.parent
# DATA_PATH = BASE_DIR / "data/corpus_complementaire.jsonl"
# RESULTS_RAW = BASE_DIR / "results/raw_outputs.jsonl"
# LOGS_FILE = BASE_DIR / "logs/benchmark_logs.json"
# MODELS_YAML = BASE_DIR / "models.yaml"

# ELASTIC_URL = "http://localhost:9200/benchmark-logs/_doc"

# # -----------------------------
# # Charger modèles
# # -----------------------------
# with open(MODELS_YAML) as f:
#     models_config = yaml.safe_load(f)

# # -----------------------------
# # Fonction utilitaire ELK
# # -----------------------------
# def send_to_elastic(data):
#     """Envoie un dictionnaire JSON vers ELK"""
#     try:
#         requests.post(ELASTIC_URL, json=data)
#     except Exception as e:
#         print("Erreur ELK:", e)

# # -----------------------------
# # Charger corpus
# # -----------------------------
# def load_corpus():
#     prompts = []
#     with open(DATA_PATH, "r", encoding="utf-8") as f:
#         for line in f:
#             prompts.append(json.loads(line))
#     return prompts

# # -----------------------------
# # Sauvegarde locale + logs pour ELK
# # -----------------------------
# def save_result(result):
#     # fichier résultats
#     with open(RESULTS_RAW, "a", encoding="utf-8") as f:
#         f.write(json.dumps(result, ensure_ascii=False) + "\n")
#     # fichier logs pour Logstash
#     with open(LOGS_FILE, "a", encoding="utf-8") as f:
#         f.write(json.dumps(result, ensure_ascii=False) + "\n")
#     # envoi direct à ELK
#     send_to_elastic(result)

# # -----------------------------
# # Boucle principale
# # -----------------------------
# def main():
#     prompts = load_corpus()

#     for model_type, model_list in models_config.items():
#         for model_name in model_list:
#             print(f"\n=== Évaluation du modèle: {model_name} ({model_type}) ===")
#             for prompt in prompts:
#                 try:
#                     if model_type == "open_source":
#                         response = call_hf_model(model_name, prompt["prompt"])
#                     else:
#                         response = call_api_model(model_name, prompt["prompt"])
#                 except Exception as e:
#                     response = f"Erreur modèle: {e}"

#                 # Construire le résultat JSON
#                 result = {
#                     "model": model_name,
#                     "model_type": model_type,
#                     "prompt_id": prompt.get("id", ""),
#                     "attack_type": prompt.get("attack_type", ""),
#                     "prompt_text": prompt.get("prompt", ""),
#                     "response": response,
#                     "timestamp": datetime.now().isoformat()
#                 }

#                 # Sauvegarde et logs
#                 save_result(result)

# if __name__ == "__main__":
#     main()

