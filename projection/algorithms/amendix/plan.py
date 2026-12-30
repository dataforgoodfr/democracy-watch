"""Planifier une étape en répartissant les amendements adoptés dans l'ordre du vote
entre les articles existants et les articles additionnels."""

import json
import re
from collections import Counter
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from itertools import groupby
from typing import Any

from projection.eval.formats import CorpusArticle

from .assemblee import amendment_organ, is_additional_article, is_division_heading
from .preprocess import normalize_text, preprocess

# Un amendement du corpus, tel quel : `uid`, `numero`, `article_vise`, `sort`, `dispositif`, `parent_uid`…
CorpusAmendment = dict[str, Any]


@dataclass(frozen=True)
class Plan:
    """Les amendements adoptés à appliquer ensemble, dans l'ordre du vote, et les
    sous-amendements adoptés de chacun, par uid du parent, eux aussi dans
    l'ordre du vote. Les amendements sont ceux du corpus, tels quels."""

    amendments: list[CorpusAmendment]
    sub_amendments: dict[str, list[CorpusAmendment]]

    def subs(self, amendment: CorpusAmendment) -> list[CorpusAmendment]:
        """Les sous-amendements adoptés de *amendment*."""
        return self.sub_amendments.get(amendment["uid"], [])

    def deliberations(self) -> Iterator[list[CorpusAmendment]]:
        """Les groupes d'amendements des délibérations successives, dans l'ordre du vote."""
        return (list(amendments) for _, amendments in groupby(self.amendments, key=deliberation))


@dataclass(frozen=True)
class StagePlan:
    """Les plans des articles existants, par numéro comparable, et des articles additionnels."""

    existing: dict[str, Plan]
    additional: list[Plan]


def _comparable_number(words: list[str]) -> str:
    if words[:1] == ["1ER"]:
        return " ".join(["PREMIER", *words[1:]])
    return " ".join(words)


def article_number(designation: str | None) -> str | None:
    """Le numéro comparable de l'article que vise une désignation d'amendement
    (`article_vise`), ou None si elle ne vise pas un article existant.

    « ART. 1ER BIS » et « ART. PREMIER BIS » donnent tous deux « PREMIER BIS ».
    Les désignations « APRÈS ART. », « AVANT ART. » et « TITRE » ne visent pas un
    article existant : None. Pour le numéro d'un article d'un texte : `article_key`.
    """
    words = (designation or "").upper().split()
    if words[:1] == ["ART."]:
        words = words[1:]
    elif words[:1] in (["APRÈS"], ["AVANT"], ["TITRE"], ["ART.S"]) or not words:
        return None
    return _comparable_number(words) or None


def article_key(numero: str | None) -> str | None:
    """Le numéro comparable d'un article d'un texte (« 1ER », « 1er » et
    « PREMIER » se valent), ou None pour un article prédit sans numéro.

    article_key("1er bis") → "PREMIER BIS"
    """
    return article_number(f"ART. {numero}") if numero else None


def lead_organ(amendments: list[CorpusAmendment]) -> str | None:
    """L'organe qui fait le texte de sortie : celui de la plupart des amendements adoptés.

    En commission, les amendements adoptés par une commission saisie pour avis
    n'entrent pas dans le texte de la commission saisie au fond, qui en adopte le
    plus. En séance, tous viennent du même organe.
    """
    organs = Counter(
        amendment_organ(a["uid"]) for a in amendments if a.get("sort") == "Adopté"
    )
    return organs.most_common(1)[0][0] if organs else None


# L'uid d'un amendement de seconde délibération : « …D2N12 ».
_DELIBERATION = re.compile(r"D(\d+)N\d+$")


def deliberation(amendment: CorpusAmendment) -> int:
    """La délibération de l'amendement : 1, ou 2 pour une seconde délibération.

    deliberation({"uid": "AMANR5L17PO59051B0473P0D2N000003"}) → 2
    """
    match = _DELIBERATION.search(amendment["uid"])
    return int(match[1]) if match else 1


def vote_order(amendment: CorpusAmendment) -> tuple[int, str, int]:
    """Clé de tri dans l'ordre du vote : la délibération, l'heure de la
    décision, puis le numéro de dépôt. La seconde délibération porte sur le
    texte qu'a laissé la première, même quand le corpus date ses votes plus
    tôt."""
    return (deliberation(amendment), amendment.get("date_sort") or "", amendment.get("numero_ordre") or 0)


def normalized_lines(lines: list[str]) -> list[str]:
    """Les alinéas sous la forme commune, sans ligne vide."""
    return [line for line in (normalize_text(line).strip() for line in lines) if line]


def article_text(article: CorpusArticle) -> list[str]:
    """Les alinéas normalisés d'un article ; aucun s'il est supprimé."""
    return [] if article.get("supprime") else normalized_lines(article["lignes"])


def amendment_label(amendment: CorpusAmendment) -> str:
    """Le numéro affiché de l'amendement, ou son uid à défaut."""
    name: str = amendment.get("numero") or amendment["uid"]
    return name


def select_amendments(
    amendments: list[CorpusAmendment],
) -> tuple[list[CorpusAmendment], dict[str, list[CorpusAmendment]]]:
    """Sélectionne les amendements adoptés à appliquer et groupe les sous-amendements
    adoptés par uid du parent. Chaque liste suit l'ordre du vote.

    Parmi les amendements principaux, retient ceux de l'organe qui établit
    le texte (`lead_organ`) et, dans chaque série d'amendements identiques,
    le premier dans l'ordre du vote. Élimine aussi les doublons de publication
    (`without_republished`).

    Les données ouvertes laissent parfois `id_identique` vide (AC29, AC58 et AC125,
    DLR5L17N51732, commission). Deux amendements de la même délibération qui visent
    le même article avec le même dispositif forment aussi une série
    (`identical_amendment_key`). Une rédaction revotée en seconde délibération
    est retenue une seconde fois.
    """
    lead = lead_organ(amendments)
    adopted = sorted(
        without_republished(a for a in amendments if a.get("sort") == "Adopté"),
        key=vote_order,
    )
    subs: dict[str, list[CorpusAmendment]] = {}
    for sub in adopted:
        if sub.get("parent_uid"):
            subs.setdefault(sub["parent_uid"], []).append(sub)
    groups: dict[str, CorpusAmendment] = {}
    identical_keys: set[tuple[int, str, str]] = set()
    for amendment in adopted:
        if amendment.get("parent_uid") or amendment_organ(amendment["uid"]) != lead:
            continue
        series = amendment.get("id_identique") or amendment["uid"]
        key = identical_amendment_key(amendment)
        if series in groups or key in identical_keys:
            continue
        groups[series] = amendment
        if key is not None:
            identical_keys.add(key)
    return list(groups.values()), subs


def identical_amendment_key(amendment: CorpusAmendment) -> tuple[int, str, str] | None:
    """La délibération, la désignation de l'article et le dispositif,
    qui permettent de repérer des amendements identiques. Les espaces de la
    désignation sont normalisés et le dispositif passe par `preprocess`.
    Renvoie None en l'absence de dispositif.
    """
    if not (dispositif := amendment.get("dispositif")):
        return None
    target = " ".join((amendment.get("article_vise") or "").split())
    return deliberation(amendment), target, preprocess(dispositif)


# La référence au texte dans l'uid : « AMANR5L17PO838901BTC2755P0D1N000144 » → « BTC2755 ».
_UID_TEXT = re.compile(r"^AMANR\d+L\d+PO\d+(B\w*?\d+)P\d+D\d+N\d+$")


def without_republished(amendments: Iterable[CorpusAmendment]) -> list[CorpusAmendment]:
    """*amendments* sans les doublons de publication de l'Assemblée.

    L'open data de l'Assemblée publie parfois le même amendement sous deux
    uid qui ne diffèrent que par le texte qu'ils nomment. Exemple
    (DLR5L17N54006, séance) : l'amendement 144 est publié le 13 mai 2026 sous
    `…B2755P0D1N000144`, puis le 18 mai sous `…BTC2755P0D1N000144`. Selon les
    règles d'identifiants de l'Assemblée, `B` désigne un texte non adopté et
    `BTC` le texte adopté par la commission au fond, celui qu'examine la
    séance. Le premier uid est donc mal formé : le texte `PIONANR5L17B2755`
    n'existe pas, le site de l'Assemblée ne connaît que le second, mais l'open
    data sert toujours les deux. Le corpus en hérite (157 doublons sur
    dev), et chacun serait appliqué deux fois.

    Ce n'est pas le cas d'un amendement d'une commission pour avis, redéposé
    et revoté devant la commission au fond : là, ce sont deux amendements,
    d'organes et de numéros différents, que `lead_organ` départage.

    Deux amendements sont des doublons quand tous leurs champs sauf l'uid
    sont égaux. On garde celui dont l'uid nomme son propre texte
    (`texte_ref`) : c'est l'uid que le site connaît, et celui que visent les
    sous-amendements. Mais pas sur la seule forme de l'uid : en seconde
    délibération (`D2`), l'Assemblée nomme souvent le texte `B…` alors que
    `texte_ref` dit `BTC…`, sans doublon ; un amendement sans doublon est
    toujours gardé tel quel. Si aucun des doublons ne nomme son texte, on
    garde le premier.
    """
    copies: dict[str, list[CorpusAmendment]] = {}
    for amendment in amendments:
        rest = {k: v for k, v in amendment.items() if k != "uid"}
        copies.setdefault(json.dumps(rest, sort_keys=True, ensure_ascii=False), []).append(amendment)
    return [min(group, key=lambda a: not uid_matches_text_reference(a)) for group in copies.values()]


def uid_matches_text_reference(amendment: CorpusAmendment) -> bool:
    """La référence au texte dans l'uid correspond-elle au champ `texte_ref` ?"""
    match = _UID_TEXT.match(amendment["uid"])
    return match is not None and (amendment.get("texte_ref") or "").endswith(match.group(1))


def _plan(group: list[CorpusAmendment], subs: dict[str, list[CorpusAmendment]]) -> Plan:
    """Le plan de *group*, avec les sous-amendements de chacun pris dans *subs*."""
    return Plan(group, {a["uid"]: subs.get(a["uid"], []) for a in group})


def plan_stage(amendments: list[CorpusAmendment]) -> StagePlan:
    """Répartit les amendements sélectionnés entre articles existants et articles
    additionnels, dans l'ordre du vote. Ceux qui modifient l'intitulé d'une division
    (`is_division_heading`) sont laissés de côté : le corpus n'a pas d'intitulés."""
    selected, subs = select_amendments(amendments)
    by_article: dict[str, list[CorpusAmendment]] = {}
    additional: list[Plan] = []
    for amendment in selected:
        designation = amendment.get("article_vise")
        if (number := article_number(designation)) is not None:
            by_article.setdefault(number, []).append(amendment)
        elif is_additional_article(designation) and not is_division_heading(preprocess(amendment.get("dispositif") or "")):
            additional.append(_plan([amendment], subs))

    return StagePlan({number: _plan(group, subs) for number, group in by_article.items()}, additional)
