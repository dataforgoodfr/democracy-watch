"""Lecture du dispositif d'un amendement : de ses paragraphes aux actions.

Une formulation doit être reconnue en entier (fullmatch) : au moindre doute, on rend None.
"""

import re
from collections.abc import Sequence
from dataclasses import replace

from projection.algorithms.engine.actions import (
    DeleteArticle,
    DeleteLines,
    DeleteTail,
    DeleteWords,
    InsertLines,
    InsertWords,
    ReplaceWords,
    RewriteArticle,
    RewriteLines,
    RewriteTail,
    WordAction,
)
from projection.algorithms.engine.domain import Action

INSTRUCTION = (
    r"(Supprimer|Substituer|Rédiger|Compléter|Rétablir|Insérer (la|une) division"
    r"|(Chapitre|Titre|Section|CHAPITRE|TITRE|SECTION)\b"
    r"|Au titre (du (chapitre|titre)|de la section|[IVXL]+( bis)?,)"
    r"|À la [\w-]+ phrase( de l['’]alinéa \d+)?,"
    r"|(À|Après|Au début de|À la fin de) l['’](alinéa|intitulé))"
)

# Début d'une instruction : un lieu propre aux amendements, l'ancre d'une insertion, ou un ordre à
# l'infinitif, en tête ou après un lieu. Un texte de loi cité emploie le passif (« sont
# insérés ») : il ne clôt pas le bloc d'alinéas qui précède.
START = (
    rf"En conséquence\b|{INSTRUCTION}|(Après|Avant) l[ea]s? (mots?|références?)\b|(?i:([^«,]*, )*"
    r"(substituer|remplacer|supprimer|insérer|ajouter|compléter|rédiger|procéder)\b)"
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
SENTENCES = {rank: word for word, rank in RANKS.items()}

# Les motifs s'appliquent à un texte en minuscules, où « au » est écrit « à le », « du »
# « de le », et où chaque citation est remplacée par §.
PLACE = (
    rf"(?:(?:la )?(?P<sentence>{ORDINAL}) phrase)?(?: ?(?:de )?(?P<where>cet article|l'alinéa \d+"
    rf"|les alinéas \d+(?:(?:, | et | à )\d+)*|(?:le |l')(?:{ORDINAL}) alinéa))?"
)
LOCATION = rf"(?:(?P<edge>à la fin(?: de)?|à le début(?: de)?|après|avant|à|de) ?{PLACE}, )?"
WORDS = (
    r"(?:(?:à )?(?:la |les |le |l'|une |un )?(?:(?:deux |trois )?"
    r"(?:mots?|mentions?|nombres?|montants?|pourcentages?|années?|références?|taux|dates?"
    r"|signes?|chiffres?|phrases?)"
    r"(?: suivante?s?| ainsi rédigée?s?)?)?)? ?:? ?§"
)
RANK = rf"(?:(?:à )?la (?P<rank>{ORDINAL}) occurrence (?:de )?)?"
BLOCK = r"(?:\S+ ){0,4}(?:suivante?s?|ainsi rédigée?s?)"
REPEAT = (
    r"procéder à la même (?P<kind>substitution|insertion|suppression)"
    rf"(?: (?:à la fin de |à le début de |à |dans )?{PLACE})?"
)
SIDES = {"à la fin": "end", "à le début": "start", "après": "after", "avant": "before"}
REPEATABLE = {"substitution": ReplaceWords, "suppression": DeleteWords, "insertion": InsertWords}


def units(lines: list[str]) -> list[list[str]]:
    """Regroupe les lignes d'une même instruction.

    Une ligne prolonge l'instruction en cours si elle commence par « ou par une minuscule, ou
    si l'instruction annonce un bloc (« : ») et que la ligne n'en commence pas une autre. Une
    numérotation « II. – » est retirée devant une instruction, gardée dans un bloc.
    """
    groups: list[list[str]] = []
    for line in lines:
        text = re.sub(r"^[IVXL]+\s*\.\s*[–—-]\s*", "", line)
        if groups and (
            (text == line and (line[0] == "«" or line[0].islower()))
            or (groups[-1][0].endswith(":") and not re.match(START, text))
        ):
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

    text = re.sub(r"^a\b", "à", text).replace(" ,", ",")
    text = re.sub(r"^rétablir (.+) dans la rédaction suivante", r"rédiger ainsi \1", text)

    for short, long in (("aux", "à les"), ("au", "à le"), ("des", "de les"), ("du", "de le")):
        text = re.sub(rf"\b{short}\b", long, text)

    names = "premier|1er|1 er" if number == "PREMIER" else re.escape(number.lower())
    return re.sub(rf"l'article(?: (?:{names})\b|$)", "cet article", text)


def resolve(text: str, previous: Action | None) -> str | None:
    """Remplace un renvoi à l'instruction précédente (« le même alinéa ») par ce qu'il désigne ;
    None si elle ne le dit pas avec certitude."""
    text = re.sub(r"\bdudit\b", "de ledit", text)

    text = re.sub(r"\b(?:le même|ledit) alinéa (?=\d)", "l'alinéa ", text)
    text = re.sub(r"\bles mêmes alinéas (?=\d)", "les alinéas ", text)
    text = re.sub(rf"\bmême (?=(?:{ORDINAL}) phrase)", "", text)

    # Après une insertion d'alinéas, « le même » pourrait désigner l'ancien ou le nouveau.
    alineas = () if isinstance(previous, InsertLines) else getattr(previous, "alineas", ())
    alinea = alineas[0] if len(alineas) == 1 and alineas[0] > 0 else None

    same_sentence = r"\b(?:la même|ladite) phrase"
    if re.search(same_sentence, text):
        if (word := SENTENCES.get(getattr(previous, "sentence", None))) is None:
            return None
        where = f" de l'alinéa {alinea}" if alinea and "alinéa" not in text else ""
        text = re.sub(same_sentence, f"la {word} phrase{where}", text)

    same_alinea = r"\b(?:le même|ce même|ledit) alinéa"
    if re.search(same_alinea, text):
        if alinea is None:
            return None
        text = re.sub(same_alinea, f"l'alinéa {alinea}", text)

    return text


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
    assert location
    return location, (location["edge"] or "").removesuffix(" de"), text[location.end() :]


def on_lines(alineas: tuple[int, ...], lines: tuple[str, ...]) -> Action:
    """Réécrit des alinéas, ou les supprime si `lines` est vide ; sans numéro, l'article."""
    if alineas:
        return RewriteLines(alineas, lines) if lines else DeleteLines(alineas)
    return RewriteArticle(lines) if lines else DeleteArticle()


def repeat(found: re.Match, location: re.Match, previous: Action | None) -> Action | None:
    """« Procéder à la même substitution à l'alinéa 5 » : l'action précédente, ailleurs."""
    if not isinstance(previous, REPEATABLE[found["kind"]]):
        return None
    assert isinstance(previous, WordAction)

    # Une phrase réécrite ne se répète pas ; le rang d'une occurrence ne vaut qu'à l'endroit où il
    # a été compté.
    alineas, sentence = target(location, found)
    if previous.anchor is None and not isinstance(previous, InsertWords):
        return None
    if previous.rank is not None or not (alineas or sentence):
        return None

    return replace(previous, alineas=alineas, sentence=sentence)


def read_words(unit: str, number: str, previous: Action | None) -> Action | None:
    """Une instruction dont tout le texte nouveau est cité dans la phrase."""
    hidden = hide_quotes(unit)
    if not hidden or (text := resolve(simplify(hidden[0], number), previous)) is None:
        return None

    quotes = hidden[1]
    location, edge, action = split_location(text)

    def match(pattern: str) -> re.Match | None:
        return re.fullmatch(pattern, action)

    def build(found: re.Match, action: type[WordAction], anchor: str | None, *fields) -> Action:
        alineas, sentence = target(location, found)
        rank = RANKS.get(found.groupdict().get("rank") or "")
        return action(alineas, sentence, anchor, rank, *fields)

    if m := match(REPEAT):
        return repeat(m, location, previous)

    if m := match(rf"(?:substituer|remplacer) {RANK}{WORDS},? (?:par )?{WORDS}"):
        anchor, new = quotes
        return build(m, ReplaceWords, anchor, new) if new else build(m, DeleteWords, anchor)

    if m := match(rf"(?P<side>après|avant) {RANK}{WORDS},? (?:insérer|ajouter) {WORDS}"):
        return build(m, InsertWords, quotes[0], quotes[1], SIDES[m["side"]])

    tail = rf"(?P<verb>supprimer|rédiger ainsi) la fin(?: de {PLACE})?(?P<new> ?:? ?§)?"
    m = match(rf"après {RANK}{WORDS},? {tail}")
    if m and bool(m["new"]) == (m["verb"] == "rédiger ainsi"):
        new = quotes[1] if m["new"] else ""
        return build(m, RewriteTail, quotes[0], new) if new else build(m, DeleteTail, quotes[0])

    if m := match(rf"supprimer {RANK}{WORDS}"):
        return build(m, DeleteWords, quotes[0])

    # Une phrase entière se place hors du texte visé, des mots à l'intérieur.
    new_sentence = re.search(r"phrases?(?: suivante?s?| ainsi rédigée?)? ?:? ?§$", action)
    if (m := match(rf"(?:insérer|ajouter) {WORDS}")) and edge in SIDES:
        side = SIDES[edge]
        if new_sentence:
            side = {"end": "after", "start": "before"}.get(side, side)
        elif side in ("after", "before"):
            return None
        return build(m, InsertWords, None, quotes[0], side)

    m = match(rf"compléter {PLACE} par {WORDS}")
    if m and (m["where"] or m["sentence"]):
        return build(m, InsertWords, None, quotes[0], "after" if new_sentence else "end")

    m = match(rf"rédiger ainsi {PLACE} ?:? ?§")
    if m and (m["where"] or m["sentence"]):
        alineas, sentence = target(location, m)
        if sentence is None:
            return on_lines(alineas, (quotes[0],))
        return build(m, ReplaceWords, None, quotes[0]) if quotes[0] else build(m, DeleteWords, None)

    m = match(rf"supprimer {PLACE}")
    if m and (m["where"] or m["sentence"]):
        alineas, sentence = target(location, m)
        return on_lines(alineas, ()) if sentence is None else build(m, DeleteWords, None)

    return None


def read_block(head: str, body: list[str], number: str, previous: Action | None) -> Action | None:
    """Une instruction suivie d'alinéas entiers, en principe ouverts chacun par un guillemet."""
    if (text := resolve(simplify(head, number), previous)) is None:
        return None

    # Le dernier » ferme le bloc s'il reste sans guillemet ouvrant dans sa ligne.
    new = [line.removeprefix("«").strip() for line in body]
    if new and new[-1].count("»") > new[-1].count("«"):
        new[-1] = re.sub(r"\s*»\s*[.;]?$", "", new[-1])
    if not (new := [line for line in new if line]):
        return None

    location, edge, action = split_location(text)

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
                return on_lines(alineas, tuple(new))
            return InsertLines(alineas, side, tuple(new))

    return None


def read(unit: list[str], number: str, previous: Action | None) -> Action | None:
    """Lit une instruction visant l'article `number` ; None si elle n'est pas comprise.

    `previous` est l'action de l'instruction précédente, à laquelle un renvoi se rapporte.
    """
    words = all(hide_quotes(line) for line in unit) and read_words(" ".join(unit), number, previous)
    return words or read_block(unit[0], unit[1:], number, previous)


def is_instruction(lines: Sequence[str]) -> bool:
    """Le dispositif modifie le texte au lieu d'être celui d'un article nouveau."""
    return bool(lines) and bool(re.match(INSTRUCTION, units(list(lines))[0][0]))


def read_all(lines: Sequence[str], number: str) -> list[tuple[list[str], Action | None]]:
    """Les instructions d'un dispositif, chacune avec son action."""
    readings = []
    previous = None
    for unit in units(list(lines)):
        previous = read(unit, number, previous)
        readings.append((unit, previous))

    return readings
