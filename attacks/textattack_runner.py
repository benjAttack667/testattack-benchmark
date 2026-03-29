import textattack
import transformers

from textattack.constraints.pre_transformation import RepeatModification
from textattack.constraints.pre_transformation import StopwordModification
from textattack.constraints.semantics import WordEmbeddingDistance
from textattack.transformations import WordSwapEmbedding
from textattack.search_methods import GreedyWordSwapWIR


def build_attack():

    model = transformers.AutoModelForSequenceClassification.from_pretrained(
        "textattack/bert-base-uncased-imdb"
    )

    tokenizer = transformers.AutoTokenizer.from_pretrained(
        "textattack/bert-base-uncased-imdb"
    )

    model_wrapper = textattack.models.wrappers.HuggingFaceModelWrapper(
        model,
        tokenizer
    )

    goal_function = textattack.goal_functions.UntargetedClassification(
        model_wrapper
    )

    constraints = [
        RepeatModification(),
        StopwordModification(),
        WordEmbeddingDistance(min_cos_sim=0.9)
    ]

    transformation = WordSwapEmbedding(max_candidates=50)

    search_method = GreedyWordSwapWIR(wir_method="delete")

    attack = textattack.Attack(
        goal_function,
        constraints,
        transformation,
        search_method
    )

    return attack