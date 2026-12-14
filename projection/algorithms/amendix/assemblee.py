"""Conventions de l'Assemblée nationale pour les identifiants et les désignations d'amendements."""

import re

# L'organe qui examine l'amendement : « AMANR5L17PO59051B0529… » → « PO59051 ».
_UID_ORGAN = re.compile(r"^AMANR\d+L\d+(PO\d+)")
# Article additionnel désigné en forme courte : « APRÈS ART. 5 BIS A », « AVANT ART. PREMIER ».
_ADDITIONAL_ARTICLE = re.compile(r"(?:APRÈS|AVANT) ART\. (?:\d+|1ER|PREMIER|UNIQUE)(?: [A-Z]+)*")
# Une numérotation de partie devant une instruction : « II. – ».
_PART = r"(?:[IVX]+\s*\.?\s*[–—-]\s*)?"
# Une division insérée, sous son intitulé : « Chapitre IV : Dispositions diverses. »
_DIVISION_LINE = re.compile(
    r"(?:Chapitre|Titre|Section|Sous-section|Livre|Partie|CHAPITRE|TITRE|SECTION)"
    r"\s+[IVXL\d]+(?:\s+[a-z]+)?\s*[:–—-]"
)
# Un renvoi à un intitulé de division : « l'intitulé », « Au titre III », « Au titre
# du chapitre Ier », « ce titre ».
_HEADING_REFERENCE = re.compile(
    rf"\bl['’]intitulé\b|^{_PART}Au titre (?:du|de la|des|[IVXL]+\b)|\bce titre\b"
)
# Une instruction à l'infinitif, en tête ou après la désignation d'une cible
# (« Supprimer ce titre. », « À l'intitulé du titre, supprimer le mot : »).
_ORDER = re.compile(
    rf"{_PART}(?:[^«,\n]*, )*"
    r"(?i:supprimer|substituer|remplacer|rédiger|compléter|rétablir|insérer|ajouter)\b"
)


def amendment_organ(uid: str) -> str | None:
    """Le code de l'organe qui examine l'amendement, lu dans son uid.

    « AMANR5L17PO59051B0529P0D1N000019 » → « PO59051 » (une commission, ou la séance).
    Une étape en commission mêle les amendements de la commission saisie au fond et
    ceux des commissions saisies pour avis : ce code les distingue.
    """
    match = _UID_ORGAN.match(uid)
    return match.group(1) if match else None


def is_additional_article(article_vise: str | None) -> bool:
    """La désignation est-elle de la forme « AVANT/APRÈS ART. N » ?"""
    return _ADDITIONAL_ARTICLE.fullmatch(" ".join((article_vise or "").upper().split())) is not None


def is_division_heading(dispositif: str) -> bool:
    """Le dispositif d'un amendement « AVANT/APRÈS ART. N » modifie-t-il l'intitulé
    d'une division (titre, chapitre, section) au lieu d'être un article additionnel ?

    L'Assemblée dépose les deux sous la même désignation courte. Lu sur la première
    ligne du dispositif (*dispositif* prétraité, `preprocess`) : une division insérée
    sous son intitulé (« Chapitre IV : Dispositions diverses. »), ou une instruction
    qui renvoie à un intitulé (« Rédiger ainsi l'intitulé du titre XI : », « Au titre
    III, substituer au mot : », « Supprimer ce titre. »). Le renvoi seul ne suffit
    pas : un article additionnel nomme souvent une division du code qu'il modifie
    (« Le titre II du livre Ier … est ainsi modifié »).

    Le corpus ne reprend pas les champs `division.type` et `articleAdditionnel`
    de l'Assemblée. Sur le jeu dev, la règle repère les 16 amendements à un intitulé
    et ne retient aucun des 688 articles additionnels appariés à un article officiel.
    """
    first = next((line.strip() for line in dispositif.splitlines() if line.strip()), "")
    first = first.lstrip("« ")
    if _DIVISION_LINE.match(first):
        return True
    return bool(_HEADING_REFERENCE.search(first)) and (
        _ORDER.match(first) is not None or first.endswith(":")
    )
