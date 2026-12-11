"""Algorithme de leximpact-legi-ui (Legiscope) : chaque amendement adopté est appliqué à son article
par `projectAmendmentOnPjlArticle`, le code TypeScript de leximpact, appelé par un pont Node
(node.py). Prérequis, sans lesquels l'algorithme est sauté : voir README.md.

leximpact applique un amendement isolé à un article. Le reste est notre code : choisir les
amendements et lire l'article qu'ils visent (amendements.py), garder la numérotation d'entrée
(tracked_lines.py), convertir vers et depuis leximpact (adapter.py), et garder l'état du texte
entre deux amendements (amended_text.py).
"""

from projection.algorithms.base import Algorithm
from projection.algorithms.leximpact.amended_text import AmendedText
from projection.algorithms.leximpact.amendements import select_amendements_to_apply
from projection.algorithms.leximpact.node import (
    Bridge,
    check_leximpact_setup,
    get_leximpact_dir,
    start_bridge,
)
from projection.eval.formats import CorpusArticle


class Leximpact(Algorithm):
    """Applique les amendements adoptés avec le code de leximpact-legi-ui, via un pont Node.

    Le pont (un processus Node) est lancé au premier appel de predict, puis gardé ouvert dans
    self.bridge pour toutes les étapes de l'évaluation : le relancer à chaque étape, ou à chaque
    amendement, coûterait à chaque fois le démarrage de Node et le chargement du bundle de
    leximpact, pour des milliers d'amendements. C'est pourquoi le texte en cours d'amendement vit
    dans AmendedText, recréé à chaque predict, et non ici."""

    name = "leximpact"

    def __init__(self):
        # Lancé au premier predict, gardé ouvert ensuite (voir la docstring de la classe).
        self.bridge: Bridge | None = None

    def unavailable(self) -> str | None:
        return check_leximpact_setup()

    def predict(self, entree: list[CorpusArticle], amendements: list[dict]) -> list[CorpusArticle]:
        if self.bridge is None:
            leximpact_dir = get_leximpact_dir()
            if leximpact_dir is None:
                raise RuntimeError("LEXIMPACT_LEGI_UI_DIR is not set: see unavailable().")
            self.bridge = start_bridge(leximpact_dir)
        text = AmendedText(entree, self.bridge.send_amendement)
        for amendement in select_amendements_to_apply(amendements):
            text.apply_amendement(amendement)
        return text.to_corpus()
