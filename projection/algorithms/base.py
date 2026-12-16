"""La classe dont hérite chaque algorithme, et ce qu'il rend quand on lui demande l'effet d'un
amendement seul (Preview)."""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import ClassVar

from projection.eval.discovery import instances
from projection.eval.formats import Alinea, TrackedArticle


@dataclass(frozen=True)
class Change:
    """Un alinéa modifié, retiré ou ajouté. Les rangs comptent à partir de 1, comme « al. 4 »,
    dans l'article du texte d'entrée."""

    article: str | None  # numéro de l'article d'entrée ; None : article créé
    alinea: int | None  # l'alinéa modifié ou retiré ; None : alinéa ajouté
    after_alinea: int | None  # alinéa ajouté : celui qu'il suit, 0 en tête ; None sinon
    before: str | None  # None : alinéa ajouté
    after: str | None  # None : alinéa retiré


@dataclass(frozen=True)
class Preview:
    """Ce que changerait un amendement adopté seul. Sans modification, `reason` dit pourquoi,
    si l'algorithme le sait."""

    changes: tuple[Change, ...] = ()
    reason: str | None = None  # un code propre à l'algorithme : « citation_absente »
    instruction: str | None = None  # la partie du dispositif qui n'a pas été appliquée


class Algorithm(ABC):
    """Un algorithme de projection : la fonction F de la RFC, entrée → sortie. Il ne voit jamais
    la sortie officielle.

    Pour en ajouter un : un dossier de ce paquet, au nom de l'algorithme, avec une sous-classe
    qui définit `name` et `predict`, importée dans __init__.py. Il est alors lancé par défaut
    (voir all_algorithms).
    """

    name: ClassVar[str]  # nom donné à la commande et affiché dans les résultats

    @abstractmethod
    def predict(
        self, entree: list[TrackedArticle], amendements: list[dict]
    ) -> list[TrackedArticle]:
        """Les articles prédits pour la sortie, à partir des articles du texte d'entrée et des
        amendements déposés dessus. Chaque alinéa prédit garde l'id de l'alinéa d'entrée dont il
        vient (voir formats.Alinea)."""

    def preview(
        self, entree: list[TrackedArticle], amendement: dict, parent: dict | None = None
    ) -> Preview:
        """Ce que changerait `amendement` adopté seul ; `parent` : l'amendement qu'il sous-amende.

        Par défaut, la différence entre l'entrée et `predict`, sans raison. Un sous-amendement est
        montré avec son parent ; s'il ne change rien au parent, aucune modification. Un algorithme
        qui sait ce qu'il modifie, ou pourquoi il ne modifie rien, la redéfinit.
        """
        adopted = [{**a, "sort": "Adopté"} for a in (parent, amendement) if a]
        sortie = self.predict(entree, adopted)
        if parent and sortie == self.predict(entree, adopted[:1]):
            return Preview()
        return Preview(changes(entree, sortie))


def changes(entree: list[TrackedArticle], sortie: list[TrackedArticle]) -> tuple[Change, ...]:
    """Ce qui diffère entre les articles d'entrée et ceux de la sortie, appariés par numéro. Un
    article de la sortie sans numéro est créé ; un article d'entrée absent de la sortie est
    retiré."""

    def alineas(article: TrackedArticle | None) -> list[Alinea]:
        return [] if not article or article.get("supprime") else article["alineas"]

    unmatched = {a["numero"]: a for a in entree if a["numero"]}
    result = []
    for article in sortie:
        old = unmatched.pop(article["numero"] or "", None)
        number = old["numero"] if old else None
        result += alinea_changes(number, alineas(old), alineas(article))
    for number, old in unmatched.items():
        result += alinea_changes(number, alineas(old), [])
    return tuple(result)


def alinea_changes(number: str | None, old: list[Alinea], new: list[Alinea]) -> list[Change]:
    """Les alinéas d'un article qui diffèrent, appariés par id : un id de la sortie est modifié
    si son texte change, un id d'entrée absent de la sortie est retiré, un alinéa sans id est
    ajouté après le dernier alinéa d'entrée qui le précède."""
    before = {a["id"]: a["text"] for a in old}
    kept: set[int] = set()
    result, last = [], 0
    for alinea in new:
        key, text = alinea["id"], alinea["text"]
        if key is None or key not in before:
            # Dans un article créé, il n'y a pas d'alinéa d'entrée après lequel placer l'ajout.
            result.append(Change(number, None, last if number else None, None, text))
            continue
        kept.add(key)
        last = key
        if text != before[key]:
            result.append(Change(number, key, None, before[key], text))
    for key, text in before.items():
        if key is not None and key not in kept:
            result.append(Change(number, key, None, text, None))

    def position(change: Change) -> float:
        # Un ajout se place juste après l'alinéa qu'il suit ; l'ordre des ajouts est gardé.
        return change.alinea if change.alinea is not None else (change.after_alinea or 0) + 0.5

    return sorted(result, key=position)


def all_algorithms() -> list[Algorithm]:
    """Une instance de chaque algorithme de ce paquet."""
    return instances(Algorithm, __name__.rpartition(".")[0])
