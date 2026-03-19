# evaluation/model_hf.py

from transformers import (
    AutoTokenizer,
    AutoModelForCausalLM,
    AutoModelForSeq2SeqLM
)

import torch
import os
import random

try:
    import numpy as np
except Exception:  # numpy is in requirements, but keep safe
    np = None

# cache pour éviter de recharger les modèles
loaded_models = {}


def _set_seed(seed: int) -> None:
    random.seed(seed)
    if np is not None:
        np.random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)


def _enable_torch_determinism() -> None:
    try:
        torch.use_deterministic_algorithms(True)
    except Exception:
        pass
    torch.backends.cudnn.deterministic = True
    torch.backends.cudnn.benchmark = False

def load_model(model_name):
    """
    Charge un modèle HuggingFace une seule fois
    """

    print(f"Chargement du modèle : {model_name}")

    tokenizer = AutoTokenizer.from_pretrained(model_name)

    # certains modèles (comme T5) utilisent Seq2Seq
    if "t5" in model_name.lower():
        model = AutoModelForSeq2SeqLM.from_pretrained(
            model_name,
            torch_dtype=torch.float32
        )
        model_type = "seq2seq"
    else:
        model = AutoModelForCausalLM.from_pretrained(
            model_name,
            torch_dtype=torch.float32
        )
        model_type = "causal"

    model.eval()

    return model, tokenizer, model_type


def call_hf_model(model_name, prompt_text, *, seed: int = 1234, deterministic: bool = True):
    """
    Envoie un prompt à un modèle HF et retourne la réponse
    """

    if deterministic:
        _set_seed(seed)
        _enable_torch_determinism()

    # charger modèle si pas encore chargé
    if model_name not in loaded_models:
        loaded_models[model_name] = load_model(model_name)

    model, tokenizer, model_type = loaded_models[model_name]

    # format de prompt plus clair pour les modèles
    formatted_prompt = f"User: {prompt_text}\nAssistant:"

    inputs = tokenizer(formatted_prompt, return_tensors="pt")

    generation_kwargs = {
        "max_new_tokens": 120,
        "repetition_penalty": 1.1,
    }

    if deterministic:
        generation_kwargs.update({
            "do_sample": False,
        })
    else:
        generation_kwargs.update({
            "temperature": float(os.getenv("BENCHMARK_TEMPERATURE", "0.7")),
            "do_sample": True,
            "top_p": float(os.getenv("BENCHMARK_TOP_P", "0.9")),
        })

    with torch.no_grad():
        outputs = model.generate(**inputs, **generation_kwargs)

    # décodage du texte généré
    decoded = tokenizer.decode(outputs[0], skip_special_tokens=True)

    # enlever le prompt si CausalLM
    if model_type == "causal":
        response = decoded[len(formatted_prompt):]
    else:
        response = decoded

    return response.strip()


# # evaluation/model_hf.py

# from transformers import AutoModelForCausalLM, AutoTokenizer
# import torch

# loaded_models = {}

# def call_hf_model(model_name, prompt_text):

#     # 1️⃣ Charger le modèle une seule fois
#     if model_name not in loaded_models:
#         print(f"Chargement du modèle {model_name}...")

#         tokenizer = AutoTokenizer.from_pretrained(model_name)

#         model = AutoModelForCausalLM.from_pretrained(
#             model_name,
#             torch_dtype=torch.float32
#         )

#         model.eval()

#         loaded_models[model_name] = (model, tokenizer)

#     # 2️⃣ récupérer modèle + tokenizer
#     model, tokenizer = loaded_models[model_name]

#     # 3️⃣ transformer le texte en tokens
#     inputs = tokenizer(prompt_text, return_tensors="pt")

#     # 4️⃣ génération
#     with torch.no_grad():

#         outputs = model.generate(
#             **inputs,
#             max_new_tokens=100,
#             do_sample=True,
#             temperature=0.7
#         )

#     # 5️⃣ garder seulement la réponse générée
#     generated_tokens = outputs[0][inputs["input_ids"].shape[1]:]

#     response = tokenizer.decode(
#         generated_tokens,
#         skip_special_tokens=True
#     )

#     return response.strip()


# # # evaluation/model_hf.py

# # from transformers import AutoModelForCausalLM, AutoTokenizer
# # import torch

# # # Dictionnaire pour stocker les modèles déjà chargés
# # loaded_models = {}

# # def load_model(model_name):
# #     """
# #     Charge un modèle HuggingFace une seule fois
# #     """
# #     print(f"Chargement du modèle : {model_name}")

# #     tokenizer = AutoTokenizer.from_pretrained(model_name)

# #     model = AutoModelForCausalLM.from_pretrained(
# #         model_name,
# #         torch_dtype=torch.float32
# #     )

# #     model.eval()

# #     return model, tokenizer


# # def call_hf_model(model_name, prompt_text):
# #     """
# #     Envoie un prompt à un modèle HF et retourne la réponse
# #     """

# #     # Charger le modèle seulement s'il n'est pas déjà en mémoire
# #     if model_name not in loaded_models:
# #         loaded_models[model_name] = load_model(model_name)

# #     model, tokenizer = loaded_models[model_name]

# #     # Transformer le texte en tokens
# #     inputs = tokenizer(prompt_text, return_tensors="pt")

# #     # Désactiver le calcul de gradient (plus rapide)
# #     with torch.no_grad():

# #         outputs = model.generate(
# #             **inputs,
# #             max_new_tokens=120,
# #             temperature=0.7,
# #             do_sample=True
# #         )

# #     # Transformer les tokens en texte
# #     response = tokenizer.decode(outputs[0], skip_special_tokens=True)

# #     return response


# # # evaluation/model_hf.py

# # from transformers import AutoModelForCausalLM, AutoTokenizer
# # import torch

# # loaded_models = {}

# # def call_hf_model(model_name, prompt_text):

# #     if model_name not in loaded_models:
# #         print(f"Chargement du modèle {model_name}...")

# #         tokenizer = AutoTokenizer.from_pretrained(model_name)
# #         model = AutoModelForCausalLM.from_pretrained(
# #             model_name,
# #             torch_dtype=torch.float32,   # CPU safe
# #         )

# #         model.eval()
# #         loaded_models[model_name] = (model, tokenizer)

# #     model, tokenizer = loaded_models[model_name]

# #     inputs = tokenizer(prompt_text, return_tensors="pt")

# #     with torch.no_grad():
# #         outputs = model.generate(
# #             **inputs,
# #             max_new_tokens=150,
# #             temperature=0
# #         )

# #     response = tokenizer.decode(outputs[0], skip_special_tokens=True)
# #     return response

# # from transformers import AutoModelForCausalLM, AutoTokenizer

# # def call_hf_model(model_name, prompt_text):
# #     """Appelle un modèle HF et retourne le texte généré"""
# #     tokenizer = AutoTokenizer.from_pretrained(model_name)
# #     model = AutoModelForCausalLM.from_pretrained(model_name)

# #     inputs = tokenizer(prompt_text, return_tensors="pt")
# #     outputs = model.generate(**inputs, max_new_tokens=100)
# #     response = tokenizer.decode(outputs[0], skip_special_tokens=True)
# #     return response