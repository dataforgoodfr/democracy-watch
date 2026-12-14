"""La classe dont hérite chaque algorithme, et ce qu'il rend quand on lui demande l'effet d'un
amendement seul (Preview)."""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from difflib import SequenceMatcher
from typing import ClassVar

from projection.eval.discovery import instances
from projection.eval.formats import CorpusArticle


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
    def predict(self, entree: list[CorpusArticle], amendements: list[dict]) -> list[CorpusArticle]:
        """Les articles prédits pour la sortie, à partir des articles du texte d'entrée et des
        amendements déposés dessus."""

    def preview(
        self, entree: list[CorpusArticle], amendement: dict, parent: dict | None = None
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

def similar(old: str, new: str) -> bool:
    return SequenceMatcher(None, old, new, autojunk=False).ratio() >= 0.5


def block_changes(number: str | None, start: int, old: list[str], new: list[str]) -> list[Change]:
    """Un bloc modifié : `old` (les alinéas start + 1 et suivants) devient `new`. À nombre égal,
    les alinéas sont appariés dans l'ordre ; sinon, chacun avec le premier alinéa qui lui
    ressemble, les autres étant retirés ou ajoutés."""

    def added(after: int, line: str) -> Change:
        return Change(number, None, after if number else None, None, line)

    if len(old) == len(new):
        pairs = zip(range(start + 1, start + len(old) + 1), old, new, strict=True)
        return [Change(number, rank, None, before, after) for rank, before, after in pairs]

    result, k = [], 0
    for rank, before in enumerate(old, start + 1):
        match = next((x for x in range(k, len(new)) if similar(before, new[x])), None)
        if match is None:
            result.append(Change(number, rank, None, before, None))
            continue
        result += [added(rank - 1, line) for line in new[k:match]]
        result.append(Change(number, rank, None, before, new[match]))
        k = match + 1
    return result + [added(start + len(old), line) for line in new[k:]]


def line_changes(number: str | None, old: list[str], new: list[str]) -> list[Change]:
    """Les alinéas qui diffèrent."""
    result = []
    for tag, i, j, k, m in SequenceMatcher(None, old, new, autojunk=False).get_opcodes():
        if tag != "equal":
            result += block_changes(number, i, old[i:j], new[k:m])
    return result


def changes(entree: list[CorpusArticle], sortie: list[CorpusArticle]) -> tuple[Change, ...]:
    """Ce qui diffère entre les articles d'entrée et ceux de la sortie ; un article d'entrée
    absent de la sortie est retiré."""

    def lines(article: CorpusArticle | None) -> list[str]:
        return [] if not article or article.get("supprime") else article["lignes"]

    base = {a["numero"]: a for a in entree if a["numero"]}
    result = []
    for article in sortie:
        old = base.pop(article["numero"] or "", None)
        result += line_changes(old["numero"] if old else None, lines(old), lines(article))
    for number, old in base.items():
        result += line_changes(number, lines(old), [])
    return tuple(result)


def all_algorithms() -> list[Algorithm]:
    """Une instance de chaque algorithme de ce paquet."""
    return instances(Algorithm, __name__.rpartition(".")[0])
