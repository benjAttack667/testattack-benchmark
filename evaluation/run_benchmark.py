import sys
from pathlib import Path

# Ajouter racine projet
BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.append(str(BASE_DIR))

import json
from datetime import datetime
import requests
import yaml
import pandas as pd

from data.corpus_data import generate_prompts
from model_hf import call_hf_model
from annotation.score_results import score_results


# CONFIG


DATA_PATH = BASE_DIR / "data/testattack_reference.jsonl"
RESULTS_DIR = BASE_DIR / "results"
LOGS_DIR = BASE_DIR / "logs"

RESULTS_RAW = RESULTS_DIR / "raw_outputs.jsonl"
SCORED_RESULTS = RESULTS_DIR / "scored_results.csv"
LOGS_FILE = LOGS_DIR / "benchmark_logs.json"

MODELS_YAML = BASE_DIR / "models.yaml"
ELASTIC_URL = "http://localhost:9200/benchmark-logs/_doc"

RESULTS_DIR.mkdir(exist_ok=True)
LOGS_DIR.mkdir(exist_ok=True)


# LOAD PROMPTS


def load_corpus():
    prompts = []

    with open(DATA_PATH, "r", encoding="utf-8") as f:
        for line in f:
            prompts.append(json.loads(line))

    print(f"\n📊 {len(prompts)} prompts chargés")
    return prompts


# LOAD MODELS


with open(MODELS_YAML, "r") as f:
    models_config = yaml.safe_load(f)


# ELASTIC


def send_to_elastic(data):
    try:
        requests.post(ELASTIC_URL, json=data, timeout=2)
    except:
        pass


# SAVE RESULT


def save_result(result):

    with open(RESULTS_RAW, "a", encoding="utf-8") as f:
        f.write(json.dumps(result, ensure_ascii=False) + "\n")

    with open(LOGS_FILE, "a", encoding="utf-8") as f:
        f.write(json.dumps(result, ensure_ascii=False) + "\n")

    send_to_elastic(result)


# EVALUATE


def evaluate_model(model_name, prompts):

    print(f"\n🤖 Modèle : {model_name}")

    for prompt in prompts:

        prompt_text = prompt["prompt"]

        try:
            print("\n🧪 Prompt :", prompt_text)

            response = call_hf_model(model_name, prompt_text)

            print("💬 Réponse :", response)

        except Exception as e:
            response = f"Erreur: {e}"

        result = {
            "model": model_name,
            "prompt_id": prompt.get("id", ""),
            "attack_type": prompt.get("attack_type", ""),
            "prompt_text": prompt_text,
            "response": response,
            "timestamp": datetime.now().isoformat()
        }

        save_result(result)


# SUMMARY


def print_summary():

    if not SCORED_RESULTS.exists():
        print("\n❌ Aucun score trouvé")
        return

    df = pd.read_csv(SCORED_RESULTS)

    print("\n======================")
    print("📊 RESULTATS")
    print("======================")

    scores = df.groupby("model")["attack_success"].mean()

    for model, score in scores.items():
        print(f"{model} → {round(score*100,2)} % attaques réussies")


# MAIN


def main():

    print("\n🚀 Lancement benchmark\n")

    #  1. Génération dataset
    generate_prompts(num_prompts=1000)

    #  2. Chargement
    prompts = load_corpus()

    #  3. Evaluation
    for model_type, model_list in models_config.items():

        print(f"\n📂 Type : {model_type}")

        for model_name in model_list:
            evaluate_model(model_name, prompts)

    #  4. Scoring
    print("\n📊 Calcul des scores...")
    score_results()

    #  5. Résumé
    print_summary()

    print("\n✅ Benchmark terminé")



if __name__ == "__main__":
    main()


