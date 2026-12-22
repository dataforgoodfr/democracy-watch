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


# Ce qui suit reconstruit les modifications à partir de deux textes : les alinéas n'ont pas
# d'identifiant, on ne sait pas quel alinéa de la sortie vient de quel alinéa de l'entrée.
# changes (le texte) → line_changes (un article) → block_changes (des alinéas qui diffèrent).

SIMILAR = 0.5  # à partir de là, un alinéa de la sortie réécrit un alinéa de l'entrée


def similarity(old: str, new: str) -> float:
    """De 0 (rien en commun) à 1 (identiques), caractère par caractère."""
    return SequenceMatcher(None, old, new, autojunk=False).ratio()


def changes(entree: list[CorpusArticle], sortie: list[CorpusArticle]) -> tuple[Change, ...]:
    """Ce qui diffère entre les articles d'entrée et ceux de la sortie, appariés par numéro. Un
    article de la sortie sans numéro est créé ; un article d'entrée absent de la sortie est
    retiré."""

    def lines(article: CorpusArticle | None) -> list[str]:
        return [] if not article or article.get("supprime") else article["lignes"]

    unmatched = {a["numero"]: a for a in entree if a["numero"]}
    result = []
    for article in sortie:
        old = unmatched.pop(article["numero"] or "", None)
        number = old["numero"] if old else None
        result += line_changes(number, lines(old), lines(article))
    for number, old in unmatched.items():
        result += line_changes(number, lines(old), [])
    return tuple(result)


def line_changes(number: str | None, old: list[str], new: list[str]) -> list[Change]:
    """Les alinéas qui diffèrent entre `old` et `new`, les alinéas d'un même article.

    SequenceMatcher découpe les deux listes en blocs qui se suivent : old[start:end] devient
    new[new_start:new_end]. « equal » : alinéas identiques, laissés de côté. « replace »,
    « delete » ou « insert » : alinéas qui diffèrent, confiés à block_changes."""
    result = []
    blocks = SequenceMatcher(None, old, new, autojunk=False).get_opcodes()
    for tag, start, end, new_start, new_end in blocks:
        if tag != "equal":
            result += block_changes(number, start, old[start:end], new[new_start:new_end])
    return result


def block_changes(number: str | None, start: int, old: list[str], new: list[str]) -> list[Change]:
    """Des alinéas qui diffèrent : `old`, les alinéas start + 1 et suivants, devient `new`.

    À nombre égal, ils sont appariés dans l'ordre : chacun est modifié. Sinon, chaque alinéa
    d'entrée est apparié à l'alinéa de sortie qui lui ressemble le plus, parmi ceux qui suivent
    le dernier apparié ; s'il ne ressemble à aucun, il est retiré. Les alinéas de sortie restés
    sans paire sont ajoutés."""

    def modified(rank: int, before: str, after: str) -> Change:
        return Change(number, rank, None, before, after)

    def removed(rank: int, before: str) -> Change:
        return Change(number, rank, None, before, None)

    def added(after_rank: int, line: str) -> Change:
        # Dans un article créé, il n'y a pas d'alinéa d'entrée après lequel placer l'ajout.
        return Change(number, None, after_rank if number else None, None, line)

    if len(old) == len(new):
        ranks = range(start + 1, start + len(old) + 1)
        return [modified(r, b, a) for r, b, a in zip(ranks, old, new, strict=True)]

    result = []
    unused = 0  # le premier alinéa de `new` pas encore apparié
    for rank, before in enumerate(old, start + 1):
        scores = [similarity(before, line) for line in new[unused:]]
        if not scores or max(scores) < SIMILAR:
            result.append(removed(rank, before))
            continue
        best = unused + scores.index(max(scores))
        # Les alinéas de sortie sautés pour atteindre `best` sont ajoutés avant cet alinéa.
        result += [added(rank - 1, line) for line in new[unused:best]]
        result.append(modified(rank, before, new[best]))
        unused = best + 1
    last = start + len(old)
    return result + [added(last, line) for line in new[unused:]]


def all_algorithms() -> list[Algorithm]:
    """Une instance de chaque algorithme de ce paquet."""
    return instances(Algorithm, __name__.rpartition(".")[0])
