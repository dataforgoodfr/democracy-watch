"""Score d'une prédiction : article par article, puis résumé par sous-ensemble d'articles."""

from collections.abc import Callable, Sequence
from difflib import SequenceMatcher
from statistics import fmean, median

from projection.eval.formats import CorpusArticle, Row, Stats, Step, SubsetSummary
from projection.eval.metrics.base import Metric, all_metrics
from projection.eval.metrics.text import normalize, number_key, tokens

# Sous-ensembles d'articles sur lesquels le résumé est calculé : un nom et un filtre. Ceux que
# la cible ne modifie pas sont à part : une prédiction qui recopie l'entrée y est parfaite sans
# rien projeter.
ARTICLE_SUBSETS: dict[str, Callable[[Row], bool]] = {
    "changed": lambda row: row.changed,
    "all": lambda row: True,
    "unchanged": lambda row: not row.changed,
}


# Similarité minimale (ratio de difflib sur les mots) pour apparier un article créé à un article
# officiel : en dessous, l'article prédit compte comme inventé et l'officiel comme manquant.
MIN_SIMILARITY = 0.5
NEW = "NOUVEAU"  # numéro affiché d'un article créé par la prédiction et resté sans paire


def text_of(article: CorpusArticle) -> str:
    """Texte de l'article, alinéas joints, ou "" s'il est supprimé."""
    return "" if article.get("supprime") else "\n".join(article["lignes"])


def texts_by_number(articles: list[CorpusArticle]) -> dict[str, str]:
    """{numéro normalisé (number_key) : texte de l'article}, sans les articles créés sans
    numéro."""
    return {number_key(number): text_of(a) for a in articles if (number := a["numero"]) is not None}


def similarity(text: str, target: str) -> float:
    """Ressemblance de deux textes, de 0 à 1 : part des mots communs, dans le même ordre."""
    return SequenceMatcher(None, tokens(text), tokens(target), autojunk=False).ratio()


def pair_new(new: list[str], free: dict[str, str]) -> dict[int, str]:
    """{rang de l'article créé : numéro de l'article officiel apparié}, par contenu.

    Les paires les plus semblables d'abord ; chaque article n'est apparié qu'une fois.
    """
    candidates = []  # (similarité, rang de l'article créé, numéro de l'article officiel)
    for rank, text in enumerate(new):
        for number, target in free.items():
            candidates.append((similarity(text, target), rank, number))
    candidates.sort(reverse=True)  # les plus semblables d'abord

    pairs: dict[int, str] = {}
    for ratio, rank, number in candidates:
        if ratio < MIN_SIMILARITY:
            break  # triés : tous les suivants sont sous le seuil
        new_already_paired = rank in pairs
        official_already_paired = number in pairs.values()
        if not new_already_paired and not official_already_paired:
            pairs[rank] = number
    return pairs


def score_step(
    step: Step, prediction: list[CorpusArticle], metrics: Sequence[Metric] | None = None
) -> list[Row]:
    """Une Row par article de l'étape, apparié par numéro entre entrée, cible et prédiction.

    Un article prédit sans numéro (créé) est apparié par contenu à un article officiel absent de
    l'entrée et de la prédiction ; sans paire, il compte comme inventé. Un article absent de la
    prédiction compte comme supprimé. Par défaut, toutes les métriques.
    """
    metrics = all_metrics() if metrics is None else metrics
    inputs = texts_by_number(step["entree"]["articles"])
    targets = texts_by_number(step["sortie"]["articles"])
    predicted = texts_by_number(prediction)
    new = [text_of(a) for a in prediction if a["numero"] is None]
    free = {n: t for n, t in targets.items() if t and n not in inputs and n not in predicted}
    pairs = pair_new(new, free)

    # Un article créé apparié prend le numéro de l'article officiel ; les autres sont inventés.
    unpaired = []
    for rank, text in enumerate(new):
        if rank in pairs:
            predicted[pairs[rank]] = text
        else:
            unpaired.append((NEW, text))

    # Les numéros des trois côtés, une fois chacun, dans l'ordre : entrée, officiel, prédiction.
    numbers = []
    for number in [*inputs, *targets, *predicted]:
        if number not in numbers:
            numbers.append(number)
    # Le texte prédit de chaque numéro ("" si la prédiction ne l'a pas), puis les articles inventés.
    numbered = [(number, predicted.get(number, "")) for number in numbers]

    rows = []
    for number, text in numbered + unpaired:
        before, target = inputs.get(number, ""), targets.get(number, "")
        scores = {m.name: m.score(text, target) for m in metrics}
        rows.append(Row(step["id"], number, normalize(before) != normalize(target), scores))
    return rows


def stats(values: list[float]) -> Stats:
    return {
        "mean": fmean(values) if values else None,
        "median": median(values) if values else None,
    }


def summarize(rows: list[Row]) -> dict[str, SubsetSummary]:
    """Un SubsetSummary par sous-ensemble de ARTICLE_SUBSETS : moyenne et médiane des scores."""
    summary = {}
    for subset, keep in ARTICLE_SUBSETS.items():
        kept = [row for row in rows if keep(row)]
        values: dict[str, dict[str, list[float]]] = {}
        for row in kept:
            for metric, scores in row.scores.items():
                for key, value in scores.items():
                    values.setdefault(metric, {}).setdefault(key, []).append(value)
        scores = {m: {k: stats(v) for k, v in keys.items()} for m, keys in values.items()}
        summary[subset] = SubsetSummary(len(kept), scores)
    return summary
