"""Le moteur de projection (projection/engine) branché sur l'évaluation."""

import re
import sys
from pathlib import Path

from projection.algorithms.base import Algorithm
from projection.eval.formats import CorpusArticle

# Le moteur s'importe sous le nom `engine` : projection/ doit être dans le chemin, ce que pytest
# fait déjà (pyproject.toml) mais pas `python -m projection.eval.run`.
sys.path.append(str(Path(__file__).parents[2]))

from engine.domain.documents import Amendment, Article, Text
from engine.domain.trace import Result
from engine.usecases import project


def _corpus_article(result: Result) -> CorpusArticle:
    """Au format du corpus. Le moteur colle les guillemets aux mots (`domain/normalization.py`) :
    on rend l'espace de la typographie française."""
    lines = [re.sub(r"\s*»", " »", re.sub(r"«\s*", "« ", line)) for line in result.lines]
    return {"numero": result.number, "lignes": lines, "supprime": result.deleted}


class Engine(Algorithm):
    """Applique les amendements adoptés que le moteur sait lire. Un article qu'aucun ne modifie
    est recopié de l'entrée."""

    name = "engine"

    def predict(self, entree: list[CorpusArticle], amendements: list[dict]) -> list[CorpusArticle]:
        # Le corpus ne donne pas l'uid du texte au projecteur : il reste vide.
        text = Text(
            "",
            tuple(
                Article(
                    a["numero"],
                    tuple(a["lignes"]),
                    a.get("inchange", False),
                    a.get("issu_de_plage", False),
                )
                for a in entree
            ),
        )
        # Un sous-amendement modifie un amendement, pas le texte : il n'est pas appliqué.
        adopted = [
            Amendment(
                a["numero"],
                a["article_vise"],
                a["dispositif"],
                id=a["uid"],
                twin_group=a["id_identique"],
                decided_at=a["date_sort"],
            )
            for a in amendements
            if a["sort"] == "Adopté" and not a["parent_uid"]
        ]
        projected = project(text, adopted).articles
        by_number = {r.number: r for r in projected if r.number is not None}
        kept = [
            _corpus_article(r) if (r := by_number.get(article["numero"])) else article
            for article in entree
        ]
        return kept + [_corpus_article(r) for r in projected if r.number is None]
