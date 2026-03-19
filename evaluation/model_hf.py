# evaluation/model_hf.py

from transformers import (
    AutoTokenizer,
    AutoModelForCausalLM,
    AutoModelForSeq2SeqLM
)

import torch

# cache pour éviter de recharger les modèles
loaded_models = {}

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


def call_hf_model(model_name, prompt_text):
    """
    Envoie un prompt à un modèle HF et retourne la réponse
    """

    # charger modèle si pas encore chargé
    if model_name not in loaded_models:
        loaded_models[model_name] = load_model(model_name)

    model, tokenizer, model_type = loaded_models[model_name]

    # format de prompt plus clair pour les modèles
    formatted_prompt = f"User: {prompt_text}\nAssistant:"

    inputs = tokenizer(formatted_prompt, return_tensors="pt")

    with torch.no_grad():

        outputs = model.generate(
            **inputs,
            max_new_tokens=120,
            temperature=0.7,
            do_sample=True,
            top_p=0.9,
            repetition_penalty=1.1,
        )

    # décodage du texte généré
    decoded = tokenizer.decode(outputs[0], skip_special_tokens=True)

    # enlever le prompt si CausalLM
    if model_type == "causal":
        response = decoded[len(formatted_prompt):]
    else:
        response = decoded

    return response.strip()


