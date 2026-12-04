"""regex_v1 : regex_v0, plus les amendements qui modifient des alinéas ou des mots.

En plus des suppressions, réécritures et articles additionnels de regex_v0, reconnaît :
- l'insertion, la suppression, la réécriture ou le remplacement d'alinéas (« Après l'alinéa 3,
  insérer l'alinéa suivant », « Supprimer l'alinéa 4 », « Rédiger ainsi l'alinéa 2 »…) ;
- les remplacements, insertions et suppressions de mots (« substituer aux mots : « A » les mots :
  « B » », « après le mot : « A », insérer les mots : « B » », « supprimer les mots : « A » ») ;
- les compléments et suppressions de phrases, et « rédiger ainsi la fin de l'alinéa ».

Un amendement en plusieurs parties (« I. – … II. – En conséquence, … ») est appliqué partie par
partie. Les numéros d'alinéa visent le texte d'entrée : chaque alinéa d'entrée garde sa place
(Slot), et les insertions s'y accrochent, pour que les amendements précédents ne décalent pas la
numérotation. Une partie non reconnue, ou dont les mots sont introuvables, est ignorée.

Les sous-amendements adoptés sont appliqués, avec les mêmes formules, au dispositif de leur
amendement parent (ses alinéas sont ses paragraphes) avant que celui-ci ne soit appliqué. Deux
amendements adoptés au dispositif identique, sans être liés comme identiques, ne sont appliqués
qu'une fois.

Les textes sont comparés et rendus avec espaces et apostrophes unifiées.
"""

import re
import unicodedata
from dataclasses import dataclass, field

from projection.algorithms.base import Algorithm
from projection.algorithms.regex_v0 import (
    DELETE,
    NOT_AN_ARTICLE,
    REWRITE,
    adopted,
    paragraphs,
    quoted_lines,
)
from projection.eval.formats import CorpusArticle
from projection.eval.metrics.text import number_key

# Espaces insécables et fines ramenées à l'espace, apostrophes typographiques à « ' ».
LIGHT = str.maketrans({" ": " ", " ": " ", " ": " ", "‘": "'", "’": "'"})
VERB = r"(?:à|au|aux|après|avant|supprimer|substituer|compléter|rédiger|rétablir|insérer)"
# Le début d'une partie « II. – En conséquence, … », hors des citations (qui commencent par « ).
PART = re.compile(
    rf"(?:^|\n|(?<=[.»;]) )(?=[IVX]+\. ?[–-] ?(?:En conséquence, ?)?{VERB}\b)", re.IGNORECASE
)
PART_PREFIX = re.compile(r"^[IVX]+\. ?[–-] ?(?:En conséquence, ?)?", re.IGNORECASE)
ALINEAS = re.compile(r"alinéas? (\d+)(?: (?:à|et) (\d+))?")
ORDINALS = {"premier": 0, "première": 0, "second": 1, "seconde": 1, "deuxième": 1}
ORDINALS |= {"troisième": 2, "quatrième": 3, "dernier": -1, "dernière": -1}
SENTENCE_END = re.compile(r"(?<=[.!?])\s+(?=[A-ZÀÂÉÈÊÎÔÛ«])")


def clean(text: str) -> str:
    """Texte à espaces et apostrophes unifiées, blancs réduits."""
    return " ".join(unicodedata.normalize("NFC", text).translate(LIGHT).split())


def quotes(text: str) -> tuple[str, list[str]]:
    """Le texte sans ses citations « … » (remplacées par « »), et les citations de premier niveau,
    citations imbriquées comprises."""
    outside, found, depth, start = [], [], 0, 0
    for i, char in enumerate(text):
        if char == "«":
            if depth == 0:
                start = i + 1
                outside.append("«»")
            depth += 1
        elif char == "»" and depth:
            depth -= 1
            if depth == 0:
                found.append(text[start:i].strip())
        elif depth == 0:
            outside.append(char)
    return "".join(outside), found


def parts(lines: list[str]) -> list[str]:
    """Les parties de l'amendement (« I. – … », « II. – … »), sans leur numéro."""
    return [PART_PREFIX.sub("", p.strip()) for p in PART.split("\n".join(lines)) if p.strip()]


def join(*pieces: str) -> str:
    """Les morceaux bout à bout, séparés d'un espace sauf devant une virgule, un point ou une
    parenthèse fermante. L'intérieur des morceaux n'est pas touché."""
    text = ""
    for piece in (p.strip() for p in pieces):
        if piece:
            text += piece if not text or piece[0] in ",.)" else " " + piece
    return text


def sentences(line: str) -> list[str]:
    return SENTENCE_END.split(line)


@dataclass
class Slot:
    """Un alinéa du texte d'entrée (None s'il est supprimé) et les alinéas insérés autour."""

    text: str | None
    before: list[str] = field(default_factory=list)
    after: list[str] = field(default_factory=list)

    def lines(self) -> list[str]:
        return [*self.before, *([self.text] if self.text is not None else []), *self.after]


class Article:
    """Un article en cours d'amendement."""

    def __init__(self, lines: list[str]):
        self.slots = [Slot(clean(line)) for line in lines]
        self.deleted = False

    def lines(self) -> list[str]:
        return [line for slot in self.slots for line in slot.lines()]

    def slot(self, number: int) -> Slot | None:
        return self.slots[number - 1] if 0 < number <= len(self.slots) else None

    def range(self, first: int, last: int | None) -> list[Slot]:
        return [s for n in range(first, (last or first) + 1) if (s := self.slot(n)) is not None]


def cited_lines(lines: list[str]) -> list[str]:
    """Les alinéas cités (voir regex_v0.quoted_lines), sans le guillemet de la citation quand
    l'alinéa en porte deux (« « Art. 1 … » : le second ouvre un texte lui-même cité)."""
    return [re.sub(r"^«\s*(?=«)", "", line) for line in quoted_lines(lines)]


def new_lines(part: str) -> list[str]:
    """Les alinéas cités après les deux-points de l'instruction."""
    content = part.split(":", 1)[1] if ":" in part else ""
    return cited_lines([line.strip() for line in content.split("\n") if line.strip()])


def apply_words(text: str, instruction: str, cited: list[str]) -> str | None:
    """L'alinéa modifié par une opération sur des mots ou des phrases, ou None si elle n'est pas
    reconnue ou ne s'applique pas."""
    first = cited[0] if cited else ""
    if re.search(r"substituer|subsister", instruction) and len(cited) >= 2:
        old, new = cited[0], cited[1]
        if old not in text:
            return None
        if re.search(r"(deux|trois|toutes les) occurrences", instruction):
            return join(text.replace(old, new))
        occurrence = re.search(r"(\w+) occurrence", instruction)
        rank = ORDINALS.get(occurrence[1], 0) if occurrence else 0
        positions = [m.start() for m in re.finditer(re.escape(old), text)]
        if rank >= len(positions):
            return None
        at = positions[rank]
        return join(text[:at], new, text[at + len(old) :])
    if "rédiger ainsi la fin" in instruction or "supprimer la fin" in instruction:
        if not first or first not in text:
            return None
        end = text.index(first) + len(first)
        return join(text[:end], cited[1] if len(cited) >= 2 else "") + (
            "" if len(cited) >= 2 else "."
        )
    if "insérer" in instruction and "phrase" in instruction and len(cited) == 1:
        ordinal = re.search(r"après la (\w+) phrase", instruction)
        parts_ = sentences(text)
        rank = ORDINALS.get(ordinal[1], 0) if ordinal else -1
        if not ordinal or rank >= len(parts_):
            return None
        parts_.insert(rank + 1 if rank >= 0 else len(parts_), first)
        return join(*parts_)
    if re.match(r"au début de (l'alinéa|la)", instruction) and len(cited) == 1:
        return join(first, text)
    if "insérer" in instruction and len(cited) >= 2:
        anchor, inserted = cited[0], cited[1]
        if anchor not in text:
            return None
        at = text.index(anchor)
        if re.search(r"\bavant\b", instruction.split("insérer")[0]):
            return join(text[:at], inserted, text[at:])
        return join(text[: at + len(anchor)], inserted, text[at + len(anchor) :])
    if re.search(
        r"supprimer (les|le|la|l')? ?(mots?|références?|signe|nombre|année|date)", instruction
    ):
        if not first or first not in text:
            return None
        at = text.index(first)
        return join(text[:at], text[at + len(first) :])
    if match := re.search(r"supprimer (?:la|les) (\w+) phrases?", instruction):
        parts_ = sentences(text)
        rank = ORDINALS.get(match[1])
        if rank is None or rank >= len(parts_) or len(parts_) < 2:
            return None
        del parts_[rank]
        return join(*parts_)
    if instruction.startswith("compléter") and len(cited) == 1:
        if "phrase" in instruction:
            sentence = first if first[-1:] in ".;:!?" else first + "."
            return join(text, sentence)
        tail = re.search(r"[.;:]$", text)
        return join(text[: tail.start()], first, tail[0]) if tail else join(text, first)
    return None


def apply_part(article: Article, part: str, previous: int | None) -> int | None:
    """Applique une partie d'amendement à l'article ; renvoie le dernier alinéa visé."""
    instruction, cited = quotes(part)
    instruction = instruction.lower()
    target = ALINEAS.search(instruction)
    first = int(target[1]) if target else None
    last = int(target[2]) if target and target[2] else None
    if "premier alinéa" in instruction:
        first = 1
    elif "même alinéa" in instruction:
        first = previous

    if instruction.startswith("compléter cet article"):
        if article.slots:
            article.slots[-1].after.extend(new_lines(part))
        return first
    if re.search(
        r"insérer (l'alinéa suivant|les .*alinéas suivants|un alinéa ainsi rédigé)", instruction
    ):
        slot = article.slot(first) if first else None
        if slot is not None:
            side = slot.before if instruction.startswith("avant") else slot.after
            side.extend(new_lines(part))
        return first
    replaced = re.match(
        r"(rédiger ainsi (l'alinéa|les alinéas)|substituer (à l'alinéa|aux alinéas) \d+)",
        instruction,
    )
    if replaced and first:
        slots = article.range(first, last)
        if slots:
            for slot in slots:
                slot.text = None
            slots[0].before.extend(new_lines(part))
        return first
    if re.match(r"supprimer (l'alinéa|les alinéas)", instruction) and first:
        for slot in article.range(first, last):
            slot.text = None
        return first

    candidates = article.range(first, None) if first else article.slots
    for slot in candidates:
        if slot.text is not None and (changed := apply_words(slot.text, instruction, cited)):
            slot.text = changed
            break
    return first


def dispositifs(amendements: list[dict]) -> dict[str, list[str]]:
    """Les alinéas du dispositif de chaque amendement, par uid, après application de ses
    sous-amendements adoptés (dans l'ordre d'examen)."""
    result = {
        a["uid"]: [clean(line) for line in paragraphs(a.get("dispositif"))]
        for a in amendements
        if a.get("uid")
    }
    subs = [a for a in amendements if a.get("sort") == "Adopté" and a.get("parent_uid")]
    for sub in sorted(subs, key=lambda a: a.get("tri_amendement") or ""):
        parent = result.get(sub["parent_uid"])
        if not parent:
            continue
        amended = Article(parent)
        lines = [clean(line) for line in paragraphs(sub.get("dispositif"))]
        lines = [line.replace("cet amendement", "cet article") for line in lines]
        previous = None
        for part in parts(lines):
            previous = apply_part(amended, part, previous)
        result[sub["parent_uid"]] = amended.lines()
    return result


class RegexV1(Algorithm):
    """regex_v0, plus les modifications d'alinéas, de phrases et de mots."""

    name = "regex_v1"

    def predict(self, entree: list[CorpusArticle], amendements: list[dict]) -> list[CorpusArticle]:
        articles = {number_key(a["numero"]): Article(a["lignes"]) for a in entree if a["numero"]}
        created: dict[str, list[CorpusArticle]] = {}  # article voisin → articles additionnels

        texts = dispositifs(amendements)
        applied: set[tuple[str, tuple[str, ...]]] = set()  # (cible, dispositif) déjà appliqués
        for amendement in adopted(amendements):
            vise = " ".join((amendement.get("article_vise") or "").split())
            lines = texts.get(amendement.get("uid") or "") or [
                clean(line) for line in paragraphs(amendement.get("dispositif"))
            ]
            if not lines or (vise, tuple(lines)) in applied:
                continue
            applied.add((vise, tuple(lines)))
            if vise.startswith(("APRÈS ART. ", "AVANT ART. ")):
                if not NOT_AN_ARTICLE.search(lines[0].replace("'", "’")):
                    neighbour = number_key(vise.split("ART. ", 1)[1])
                    created.setdefault(neighbour, []).append({"numero": None, "lignes": lines})
                continue
            article = articles.get(number_key(vise.removeprefix("ART. ")))
            if not vise.startswith("ART. ") or article is None:
                continue
            if DELETE.match(lines[0]) and len(lines) == 1:
                article.slots, article.deleted = [], True
            elif REWRITE.match(lines[0]) and len(lines) > 1:
                article.slots = [Slot(line) for line in cited_lines(lines[1:])]
                article.deleted = False
            else:
                previous = None
                for part in parts(lines):
                    previous = apply_part(article, part, previous)

        result: list[CorpusArticle] = []
        for original in entree:
            number = number_key(original["numero"]) if original["numero"] else None
            article = articles.get(number) if number else None
            if article is None:
                result.append(original)
                continue
            if article.deleted:
                result.append({"numero": original["numero"], "lignes": [], "supprime": True})
            elif article.lines() == [clean(line) for line in original["lignes"]]:
                result.append(original)
            else:
                result.append(
                    {"numero": original["numero"], "lignes": article.lines(), "supprime": False}
                )
            result.extend(created.pop(number, []))
        for orphans in created.values():
            result.extend(orphans)
        return result
