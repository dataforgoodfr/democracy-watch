"""Lecture du dispositif d'un amendement : des paragraphes HTML aux actions.

Une formulation doit être reconnue en entier (fullmatch) : au moindre doute, on rend None.
"""

import html
import re

from projection.algorithms.engine.actions import (
    Insert,
    InsertLines,
    Replace,
    ReplaceLines,
    ReplaceTail,
)
from projection.algorithms.engine.domain import Action

# Début d'un dispositif qui modifie le texte au lieu d'ajouter un article.
INSTRUCTION = (
    r"(Supprimer|Substituer|Rédiger|Compléter|Rétablir|Insérer (la|une) division"
    r"|(Chapitre|Titre|Section|CHAPITRE|TITRE|SECTION)\b"
    r"|Au titre (du (chapitre|titre)|de la section|[IVXL]+( bis)?,)"
    r"|À la [\w-]+ phrase( de l['’]alinéa \d+)?,"
    r"|(À|Après|Au début de|À la fin de) l['’](alinéa|intitulé))"
)

RANKS = {
    "premier": 1,
    "première": 1,
    "second": 2,
    "seconde": 2,
    "deuxième": 2,
    "troisième": 3,
    "quatrième": 4,
    "cinquième": 5,
    "sixième": 6,
    "avant-dernier": -2,
    "avant-dernière": -2,
    "dernier": -1,
    "dernière": -1,
}
ORDINAL = "|".join(RANKS)

# Les motifs s'appliquent à un texte en minuscules, où « au » est écrit « à le », « du »
# « de le », et où chaque citation est remplacée par §.
PLACE = (
    rf"(?:(?:la )?(?P<sentence>{ORDINAL}) phrase)?(?: ?(?:de )?(?P<where>cet article|l'alinéa \d+"
    rf"|les alinéas \d+(?:(?:, | et | à )\d+)*|(?:le |l')(?:{ORDINAL}) alinéa))?"
)
LOCATION = rf"(?:(?P<edge>à la fin(?: de)?|à le début(?: de)?|après|avant|à|de) ?{PLACE}, )?"
WORDS = (
    r"(?:(?:à )?(?:la |les |le |l'|une |un )?(?:(?:deux |trois )?"
    r"(?:mots?|nombres?|montants?|années?|références?|taux|dates?|signes?|chiffres?|phrases?)"
    r"(?: suivante?s?| ainsi rédigée?s?)?)?)? ?:? ?§"
)
RANK = rf"(?:(?:à )?la (?P<rank>{ORDINAL}) occurrence (?:de )?)?"
# L'annonce d'un bloc d'alinéas (« les deux alinéas suivants », « un II ainsi rédigé »).
BLOCK = r"(?:\S+ ){0,4}(?:suivante?s?|ainsi rédigée?s?)"
SIDES = {"à la fin": "end", "à le début": "start", "après": "after", "avant": "before"}


def lines_of(markup: str) -> list[str] | None:
    """Une ligne de texte par <p> ; None si du contenu se trouve hors des paragraphes."""
    paragraph = r"(?is)<p\b[^>]*>(.*?)</p>"

    if html.unescape(re.sub(paragraph, "", markup)).strip():
        return None

    lines = []
    for body in re.findall(paragraph, markup):
        text = html.unescape(re.sub(r"<[^>]*>", "", re.sub(r"<br\s*/?>", " ", body)))
        lines.append(" ".join(text.split()))

    return [line for line in lines if line]


def units(lines: list[str]) -> list[list[str]]:
    """Regroupe les lignes d'une même instruction.

    Une ligne qui commence par « ou par une minuscule prolonge la précédente ; une
    numérotation « II. – » ouvre une nouvelle instruction.
    """
    groups: list[list[str]] = []
    for line in lines:
        text = re.sub(r"^[IVXL]+\s*\.\s*[–—-]\s*", "", line)
        if groups and text == line and (line[0] == "«" or line[0].islower()):
            groups[-1].append(line)
        else:
            groups.append([text])

    return groups


def hide_quotes(line: str) -> tuple[str, list[str]] | None:
    """Remplace chaque citation de premier niveau par § et la met de côté."""
    outside, quotes, depth, start = "", [], 0, 0

    for index, char in enumerate(line):
        if char == "«":
            if depth == 0:
                start = index + 1
            depth += 1
        elif char == "»":
            depth -= 1
            if depth == 0:
                quotes.append(line[start:index].strip())
                outside += "§"
        elif depth == 0:
            outside += char

    return (outside, quotes) if depth == 0 and "§" not in line else None


def simplify(text: str, number: str) -> str:
    """Met une instruction sous la forme attendue par les motifs."""
    text = " ".join(text.replace("’", "'").split()).rstrip(" .;:").lower()
    text = re.sub(r"^en conséquence,? ", "", text)

    for short, long in (("aux", "à les"), ("au", "à le"), ("des", "de les"), ("du", "de le")):
        text = re.sub(rf"\b{short}\b", long, text)

    # Seul l'article visé peut être désigné par son numéro.
    names = "premier|1er|1 er" if number == "PREMIER" else re.escape(number.lower())
    return re.sub(rf"l'article (?:{names})\b", "cet article", text)


def target(*matches: re.Match) -> tuple[tuple[int, ...], int | None]:
    """Les alinéas et la phrase désignés ; la dernière désignation l'emporte."""
    where, sentence = "", None
    for match in matches:
        groups = match.groupdict()
        where = groups.get("where") or where
        sentence = RANKS.get(groups.get("sentence") or "", sentence)

    alineas = [
        number
        for first, last in re.findall(r"(\d+)(?: à (\d+))?", where)
        for number in range(int(first), int(last or first) + 1)
    ]
    if word := re.search(rf"({ORDINAL}) alinéa", where):
        alineas = [RANKS[word[1]]]

    return tuple(alineas), sentence


def split_location(text: str) -> tuple[re.Match, str, str]:
    """Sépare « à la fin de l'alinéa 3, » de l'action qui suit."""
    location = re.match(LOCATION, text)
    assert location  # le motif entier est facultatif
    return location, (location["edge"] or "").removesuffix(" de"), text[location.end() :]


def word_action(alineas, sentence, anchor, rank, side, new: str) -> Action:
    """L'action sur des mots ; side : at, tail (la fin après l'ancre), before, after, start, end."""
    if side == "at":
        return Replace(alineas, sentence, anchor, rank, new)
    if side == "tail":
        return ReplaceTail(alineas, sentence, anchor, rank, new)
    return Insert(alineas, sentence, anchor, rank, new, side)


def read_words(unit: str, number: str) -> Action | None:
    """Une instruction dont tout le texte nouveau est cité dans la phrase."""
    hidden = hide_quotes(unit)
    if not hidden:
        return None

    text, quotes = simplify(hidden[0], number), hidden[1]
    location, edge, action = split_location(text)

    def match(pattern: str) -> re.Match | None:
        return re.fullmatch(pattern, action)

    def build(found: re.Match, side: str, new, anchor: str | None = None) -> Action:
        alineas, sentence = target(location, found)
        if isinstance(new, tuple):
            return ReplaceLines(alineas, new)

        rank = RANKS.get(found.groupdict().get("rank") or "")
        return word_action(alineas, sentence, anchor, rank, side, new)

    if m := match(rf"(?:substituer|remplacer) {RANK}{WORDS},? (?:par )?{WORDS}"):
        return build(m, "at", quotes[1], quotes[0])

    if m := match(rf"(?P<side>après|avant) {RANK}{WORDS},? (?:insérer|ajouter) {WORDS}"):
        return build(m, SIDES[m["side"]], quotes[1], quotes[0])

    tail = rf"(?P<verb>supprimer|rédiger ainsi) la fin(?: de {PLACE})?(?P<new> ?:? ?§)?"
    m = match(rf"après {RANK}{WORDS},? {tail}")
    if m and bool(m["new"]) == (m["verb"] == "rédiger ainsi"):
        return build(m, "tail", quotes[1] if m["new"] else "", quotes[0])

    if m := match(rf"supprimer {RANK}{WORDS}"):
        return build(m, "at", "", quotes[0])

    # Une phrase entière se place hors du texte visé, des mots à l'intérieur.
    new_sentence = re.search(r"phrases?(?: suivante?s?| ainsi rédigée?)? ?:? ?§$", action)
    if (m := match(rf"(?:insérer|ajouter) {WORDS}")) and edge in SIDES:
        side = SIDES[edge]
        if new_sentence:
            side = {"end": "after", "start": "before"}.get(side, side)
        elif side in ("after", "before"):
            return None
        return build(m, side, quotes[0])

    m = match(rf"compléter {PLACE} par {WORDS}")
    if m and (m["where"] or m["sentence"]):
        return build(m, "after" if new_sentence else "end", quotes[0])

    m = match(rf"rédiger ainsi {PLACE} ?:? ?§")
    if m and (m["where"] or m["sentence"]):
        return build(m, "at", quotes[0] if target(location, m)[1] else (quotes[0],))

    m = match(rf"supprimer {PLACE}")
    if m and (m["where"] or m["sentence"]):
        return build(m, "at", "" if target(location, m)[1] else ())

    return None


def read_block(head: str, body: list[str], number: str) -> Action | None:
    """Une instruction suivie d'alinéas entiers, chacun ouvert par un guillemet."""
    if not body or not all(line.startswith("«") for line in body):
        return None

    new = [line[1:].strip() for line in body]
    new[-1] = re.sub(r"\s*»\s*[.;]?$", "", new[-1])

    location, edge, action = split_location(simplify(head, number))

    for pattern, side in (
        (rf"(?:insérer|ajouter) {BLOCK}", SIDES.get(edge)),
        (rf"compléter {PLACE} par {BLOCK}", "end"),
        (rf"rédiger ainsi {PLACE}", "at"),
        (rf"(?:substituer|remplacer) (?:à )?{PLACE},? (?:par )?{BLOCK}", "at"),
    ):
        if side and (found := re.fullmatch(pattern, action)):
            alineas, sentence = target(location, found)
            named = location["where"] or found.groupdict().get("where")
            if sentence or not (named or edge == "à la fin"):
                return None

            if side == "at":
                return ReplaceLines(alineas, tuple(new))
            return InsertLines(alineas, side, tuple(new))

    return None


def read(unit: list[str], number: str) -> Action | None:
    """Lit une instruction visant l'article `number` ; None si elle n'est pas comprise."""
    return read_words(" ".join(unit), number) or read_block(unit[0], unit[1:], number)
