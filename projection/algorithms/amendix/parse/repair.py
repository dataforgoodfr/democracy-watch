"""Réparer les passages cités dans le dispositif avant de lire les instructions.

Après une annonce terminée par deux-points, trois corrections sont possibles.

- Ajouter le « manquant au début de chaque alinéa cité.
- Fermer le passage par » sur sa dernière ligne. Pour une citation de mots,
  c'est la seule correction possible.
- Corriger le nombre d'alinéas annoncés d'après les lignes fournies. Par
  exemple, « les sept alinéas suivants » devient « les huit alinéas suivants »
  si huit lignes suivent. « Rédiger ainsi l'alinéa 7 » désigne une cible et
  n'annonce aucun nombre d'alinéas.

`repair` conserve les lignes et leur numérotation. `read_dispositif` analyse
le texte corrigé et rend les instructions avec les noms des corrections.
"""

import re
from collections.abc import Iterator
from dataclasses import dataclass

from . import syntax as s
from ..layout import starts_instruction
from .grammar import parse
from .numbers import MAX_COUNT, spell_count, spelled_count


# Une ligne qui annonce une citation de mots plutôt que des alinéas : « substituer aux mots : », «
# les mots : », « insérer la référence : ».
_WORDS_ANNOUNCED = re.compile(
    r"\b(?:mots?|signes?|références?|mentions?|taux|nombres?|montants?|chiffres?|dates?|durées?"
    r"|années?|pourcentages?)(?:\s+suivant(?:e|s|es)?)?\s*:\s*$"
)


# Un numéro de partie de l'amendement, ou du texte nouveau : « II. – ».
_PART = re.compile(r"[ \t]*[IVX]+[ \t]*\.?[ \t]*[–—-]")


def _instruction_line(line: str, *, first: bool) -> bool:
    """*line* commence-t-elle une instruction de l'amendement, ou en poursuit-elle
    une ? La première ligne toujours, et aussi une partie de l'amendement qui
    annonce des mots (« V. – À l'alinéa 30, après les mots : », CS520), son verbe
    sur une ligne suivante. Un « les mots : » seul poursuit l'instruction qui le
    précède, et une ligne ouverte par « est citée, par un sous-amendement par
    exemple (81, DLR5L17N51346 séance)."""
    if first or starts_instruction(line):
        return True
    return _PART.match(line) is not None and _WORDS_ANNOUNCED.search(line) is not None


_ANNOUNCED = re.compile(r"(?<=\bles )([a-z-]+)(?= alinéas suivants\s*:\s*$)")
_ONE_INSERTED = re.compile(r"\b(?:l'alinéa suivant|un alinéa ainsi rédigé)(?=\s*:\s*$)")
# Une ligne qui poursuit la phrase de la précédente au lieu de commencer un alinéa : « la référence
# », « les mots : », mais pas une énumération « a) ».
_CONTINUATION = re.compile(r"^[«\s]*(?![a-z]{1,3}\))[a-zà-ÿ]")


def _replaced(line: str, found: re.Match[str], text: str) -> str:
    return line[:found.start()] + text + line[found.end():]


def _correct_count(line: str, passage: list[str], *, counts: bool) -> str | None:
    """*line* annonçant les alinéas de *passage*, ou None si elle les annonce déjà,
    ou n'en annonce aucun. Sans *counts*, un compte de deux ou plus n'est pas en
    cause.

    « Insérer l'alinéa suivant » annonce un seul alinéa. Dans « Rédiger ainsi
    l'alinéa 27 », le numéro désigne la cible, sans préciser combien d'alinéas
    la remplacent."""
    if found := _ANNOUNCED.search(line):
        if not counts:
            return None
        count = spelled_count(found[1])
        if count is None or count == len(passage) or len(passage) > MAX_COUNT:
            return None
        return _replaced(line, found, spell_count(len(passage)))
    # Un seul alinéa annoncé : sauf si une ligne poursuit la phrase qui la précède, dans un alinéa
    # qui cite une instruction avec ses citations sur leurs propres lignes (AS510, DLR5L17N52985
    # commission).
    found = _ONE_INSERTED.search(line)
    if not found or any(_CONTINUATION.match(other) for other in passage[1:]):
        return None
    return _replaced(line, found, "les alinéas suivants")


@dataclass(frozen=True)
class _Passage:
    """Les lignes *start* à *end* (exclue) de texte nouveau, annoncées par la ligne
    *announce* : des alinéas, ou une citation de mots (*words*) dans l'instruction."""

    announce: int
    start: int
    end: int
    words: bool


def _passages(lines: list[str]) -> Iterator[_Passage]:
    """Les passages cités dans le dispositif, dans l'ordre.

    Un passage commence après une ligne d'instruction finie par « : » et va jusqu'à
    la ligne suivante qui commence une instruction de l'amendement
    (`_instruction_line`), ou jusqu'à la fin : une ligne ouverte par « n'en
    commence jamais. Quand la ligne d'instruction a un numéro de partie
    (« I. – Rédiger ainsi l'alinéa 2 : »), l'amendement est en parties : une ligne
    ouverte par un numéro de partie termine le passage, même avec un verbe que la
    grammaire ne connaît pas, qui échoue alors comme il se doit. Sans numéro, un
    numéro de partie dans le passage est celui du texte nouveau (« I. – Le code … »).
    Après une ligne qui annonce des mots (« substituer aux mots : », « les mots : »),
    le passage est une citation dans l'instruction : les lignes ouvertes par «."""
    index = 0
    while index < len(lines) - 1:
        line = lines[index]
        words = _WORDS_ANNOUNCED.search(line) is not None
        if not ((words or _instruction_line(line, first=index == 0)) and line.rstrip().endswith(":")
                and lines[index + 1].strip()):
            index += 1
            continue
        if words:
            end = index + 1
            while end < len(lines) and lines[end].lstrip().startswith("«"):
                end += 1
        else:
            parted = _PART.match(line) is not None
            end = next((j for j in range(index + 1, len(lines))
                        if _instruction_line(lines[j], first=False) or parted and _PART.match(lines[j])),
                       len(lines))
        if end > index + 1:
            yield _Passage(index, index + 1, end, words)
            index = end
        else:
            index += 1


# Ce qui peut manquer à un passage, tel que signalé avec l'amendement, dans cet ordre.
OPEN_MARKS = "block_open_marks"
CLOSE_MARK = "block_close_mark"
COUNT = "block_count"
_DEVIATIONS = (OPEN_MARKS, CLOSE_MARK, COUNT)


def repair(text: str, *, check_counts: bool = True) -> tuple[str, tuple[str, ...]]:
    """Le dispositif corrigé et les noms des corrections effectuées.

    La grammaire lit un passage d'alinéas comme des lignes ouvertes chacune par le «
    de l'amendement, la dernière fermée par son », autant qu'annoncé. Ce que
    l'auteur a omis est remis, et nommé :

    - `block_open_marks` : des lignes sans le « de l'amendement. La première ligne
      du passage dit comment son auteur l'a marqué. Sans «, les guillemets ont été
      omis : chaque ligne en reçoit un, et une ligne déjà ouverte par « est une
      citation du texte du projet et garde le sien (« Rédiger ainsi cet article : »
      puis « I. – Le code … est ainsi modifié : »). Avec «, ils ont été perdus
      après elle : seule une ligne sans « en reçoit un (85, DLR5L17N54608 séance).
    - `block_close_mark` : la dernière ligne ne finit pas par ». Dans une citation
      de mots, c'est le seul guillemet remis.
    - `block_count` : le compte annoncé et les lignes ne concordent pas. Les lignes
      l'emportent (`_correct_count`) : c'est juste quand l'auteur a mal compté (« les sept
      alinéas suivants » puis huit lignes, toutes dans le texte adopté, CD58,
      DLR5L17N53785 commission), faux quand une ligne a été perdue, dont le compte
      était la seule trace. Sans *check_counts*, un compte de deux ou plus n'est
      pas en cause.

    Un dispositif bien formé est laissé tel quel. Aucune ligne n'est ajoutée ni
    retirée : les lignes restent celles du dispositif tel qu'écrit.
    """
    lines = text.split("\n")
    found: set[str] = set()
    for passage in _passages(lines):
        unmarked = not passage.words and not lines[passage.start].lstrip().startswith("«")
        for j in range(passage.start, passage.end):
            if unmarked or not lines[j].lstrip().startswith("«"):
                lines[j] = f"« {lines[j].strip()}"
                found.add(OPEN_MARKS)
        last = passage.end - 1
        if unmarked or not lines[last].rstrip(" .;,").endswith("»"):
            lines[last] = lines[last].rstrip() + " »"
            found.add(CLOSE_MARK)
        if not passage.words and passage.end - passage.start >= 2:
            corrected = _correct_count(
                lines[passage.announce], lines[passage.start:passage.end], counts=check_counts,
            )
            if corrected:
                lines[passage.announce] = corrected
                found.add(COUNT)
    return "\n".join(lines), tuple(name for name in _DEVIATIONS if name in found)


def read_dispositif(text: str, *, check_counts: bool = True) -> tuple[s.Document, tuple[str, ...]]:
    """Les instructions de *text* et les corrections apportées par `repair`.

    *check_counts* : comme dans `parse` ; sans ce contrôle, un compte de deux ou plus
    n'est jamais en cause."""
    text = text.removesuffix("\n")
    rewritten, deviations = repair(text, check_counts=check_counts)
    assert rewritten.count("\n") == text.count("\n")
    return parse(rewritten, check_counts=check_counts), deviations
