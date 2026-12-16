from projection.algorithms.base import Algorithm
from projection.eval.formats import TrackedArticle


class Identity(Algorithm):
    """Référence : recopie l'entrée sans appliquer aucun amendement. Le score obtenu sans rien
    faire."""

    name = "identity"

    def predict(
        self, entree: list[TrackedArticle], amendements: list[dict]
    ) -> list[TrackedArticle]:
        return entree
