"""amendix : lit les amendements avec une grammaire de leurs formules, puis les applique au texte
d'entrée. Un amendement qu'il ne comprend pas entièrement est laissé de côté.
"""

from projection.algorithms.amendix.stage import lines, project_stage
from projection.algorithms.base import Algorithm
from projection.eval.formats import CorpusArticle


class Amendix(Algorithm):
    """Applique les amendements adoptés et leurs sous-amendements, dans l'ordre du vote."""

    name = "amendix"

    def predict(self, entree: list[CorpusArticle], amendements: list[dict]) -> list[CorpusArticle]:
        return [
            {"numero": number, "lignes": lines(projected.text), "supprime": not projected.text}
            for number, projected in project_stage(entree, amendements)
        ]
