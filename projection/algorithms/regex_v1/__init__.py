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
    new_article,
    paragraphs,
    quoted_lines,
)
from projection.eval.formats import Alinea, TrackedArticle
from projection.eval.metrics.text import number_key

# Espaces insécables et fines ramenées à l'espace, apostrophes typographiques à « ' ».
LIGHT = str.maketrans({" ": " ", " ": " ", " ": " ", "‘": "'", "’": "'"})
VERB = r"(?:à|au|aux|après|avant|supprimer|substituer|compléter|rédiger|rétablir|insérer)"
# Le début d'une partie « II. – En conséquence, … », hors des citations (qui commencent par « ).
NUMBER = r"[IVX]+\. ?[–-] ?(?:En conséquence, ?)?"
PART = re.compile(rf"(?:^|\n|(?<=[.»;]) )(?={NUMBER}{VERB}\b)", re.IGNORECASE)
PART_PREFIX = re.compile(rf"^{NUMBER}", re.IGNORECASE)
ALINEAS = re.compile(r"alinéas? (\d+)(?: (?:à|et) (\d+))?")
ORDINALS = {"premier": 0, "première": 0, "second": 1, "seconde": 1, "deuxième": 1}
ORDINALS |= {"troisième": 2, "quatrième": 3, "dernier": -1, "dernière": -1}
SENTENCE_END = re.compile(r"(?<=[.!?])\s+(?=[A-ZÀÂÉÈÊÎÔÛ«])")
DELETE_WORDS = r"supprimer (les|le|la|l')? ?(mots?|références?|signe|nombre|année|date)"
# Un amendement « avant / après l'article » qui modifie une division du texte (son intitulé, ou
# une division insérée) au lieu d'ajouter un article.
DIVISION = re.compile(
    r"(?:rédiger ainsi|compléter|supprimer) (?:l'intitulé|ce titre|ce chapitre|cette section)"
    r"|à l'intitulé|au titre (?:du chapitre|du titre|de la section|[IVXL]+\b)"
    r"|(?:chapitre|titre|section) [IVXL\d]+\s*:",
    re.IGNORECASE,
)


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


@dataclass
class Slot:
    """Un alinéa du texte d'entrée (None s'il est supprimé) et les alinéas insérés autour."""

    text: str | None
    before: list[str] = field(default_factory=list)
    after: list[str] = field(default_factory=list)
    id: int | None = None  # l'id de l'alinéa d'entrée ; les alinéas insérés autour n'en ont pas
    heir: int | None = None  # alinéa réécrit : la ligne de `before` qui reprend son id

    def lines(self) -> list[str]:
        return [a["text"] for a in self.alineas()]

    def alineas(self) -> list[Alinea]:
        before = inserted(self.before)
        if self.text is None and self.heir is not None and self.heir < len(before):
            before[self.heir]["id"] = self.id
        own: list[Alinea] = [{"id": self.id, "text": self.text}] if self.text is not None else []
        return [*before, *own, *inserted(self.after)]


def inserted(lines: list[str]) -> list[Alinea]:
    return [{"id": None, "text": line} for line in lines]


class Article:
    """Un article en cours d'amendement."""

    def __init__(self, alineas: list[Alinea]):
        self.slots = [Slot(clean(a["text"]), id=a["id"]) for a in alineas]
        self.deleted = False

    def lines(self) -> list[str]:
        return [line for slot in self.slots for line in slot.lines()]

    def alineas(self) -> list[Alinea]:
        return [alinea for slot in self.slots for alinea in slot.alineas()]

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


def substitute(text: str, instruction: str, old: str, new: str) -> str | None:
    """Remplace `old` par `new` : toutes les occurrences, ou celle désignée (la première par
    défaut)."""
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


def rewrite_end(text: str, cited: list[str]) -> str | None:
    """Réécrit la fin de l'alinéa après les mots cités (seconde citation), ou la supprime."""
    anchor = cited[0] if cited else ""
    if not anchor or anchor not in text:
        return None
    end = text.index(anchor) + len(anchor)
    if len(cited) >= 2:
        return join(text[:end], cited[1])
    return join(text[:end]) + "."


def insert_sentence(text: str, instruction: str, sentence: str) -> str | None:
    """Insère une phrase après la phrase désignée (« après la deuxième phrase »)."""
    ordinal = re.search(r"après la (\w+) phrase", instruction)
    if not ordinal:
        return None
    parts_ = SENTENCE_END.split(text)
    rank = ORDINALS.get(ordinal[1], 0)
    if rank >= len(parts_):
        return None
    parts_.insert(rank + 1 if rank >= 0 else len(parts_), sentence)
    return join(*parts_)


def insert_words(text: str, instruction: str, anchor: str, inserted: str) -> str | None:
    """Insère des mots avant ou après l'ancre citée."""
    if anchor not in text:
        return None
    at = text.index(anchor)
    if re.search(r"\bavant\b", instruction.split("insérer")[0]):
        return join(text[:at], inserted, text[at:])
    return join(text[: at + len(anchor)], inserted, text[at + len(anchor) :])


def delete_sentence(text: str, ordinal: str) -> str | None:
    """Supprime la phrase désignée, si l'alinéa en compte au moins deux."""
    parts_ = SENTENCE_END.split(text)
    rank = ORDINALS.get(ordinal)
    if rank is None or rank >= len(parts_) or len(parts_) < 2:
        return None
    del parts_[rank]
    return join(*parts_)


def complete(text: str, instruction: str, words: str) -> str | None:
    """Complète l'alinéa par une phrase, ou par des mots placés avant sa ponctuation finale."""
    if "phrase" in instruction:
        return join(text, words if words[-1:] in ".;:!?" else words + ".")
    tail = re.search(r"[.;:]$", text)
    return join(text[: tail.start()], words, tail[0]) if tail else join(text, words)


def apply_words(text: str, instruction: str, cited: list[str]) -> str | None:
    """L'alinéa modifié par une opération sur des mots ou des phrases, ou None si elle n'est pas
    reconnue ou ne s'applique pas. La première formule reconnue décide, dans cet ordre."""
    first = cited[0] if cited else ""
    single, pair = len(cited) == 1, len(cited) >= 2
    if pair and re.search(r"substituer|subsister", instruction):
        return substitute(text, instruction, cited[0], cited[1])
    if "rédiger ainsi la fin" in instruction or "supprimer la fin" in instruction:
        return rewrite_end(text, cited)
    if single and "insérer" in instruction and "phrase" in instruction:
        return insert_sentence(text, instruction, first)
    if single and re.match(r"au début de (l'alinéa|la)", instruction):
        return join(first, text)
    if pair and "insérer" in instruction:
        return insert_words(text, instruction, cited[0], cited[1])
    if re.search(DELETE_WORDS, instruction):
        # Supprimer des mots, c'est remplacer leur première occurrence par rien.
        return substitute(text, "", first, "") if first else None
    if match := re.search(r"supprimer (?:la|les) (\w+) phrases?", instruction):
        return delete_sentence(text, match[1])
    if single and instruction.startswith("compléter"):
        return complete(text, instruction, first)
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

    replaced = re.match(
        r"(rédiger ainsi (l'alinéa|les alinéas)|substituer (à l'alinéa|aux alinéas) \d+)",
        instruction,
    )
    if instruction.startswith("compléter cet article"):
        if article.slots:
            article.slots[-1].after.extend(new_lines(part))
    elif re.search(
        r"insérer (l'alinéa suivant|les .*alinéas suivants|un alinéa ainsi rédigé)", instruction
    ):
        slot = article.slot(first) if first else None
        if slot is not None:
            side = slot.before if instruction.startswith("avant") else slot.after
            side.extend(new_lines(part))
    elif replaced and first:
        slots = article.range(first, last)
        if slots:
            for slot in slots:
                slot.text = None
            # La première ligne de la nouvelle rédaction reprend l'id du premier alinéa réécrit.
            if lines := new_lines(part):
                slots[0].heir = len(slots[0].before)
                slots[0].before.extend(lines)
    elif re.match(r"supprimer (l'alinéa|les alinéas)", instruction) and first:
        for slot in article.range(first, last):
            slot.text = None
    else:
        for slot in article.range(first, None) if first else article.slots:
            if slot.text is not None and (changed := apply_words(slot.text, instruction, cited)):
                slot.text = changed
                break
    return first


def apply_parts(article: Article, lines: list[str]) -> None:
    """Applique les parties de l'amendement une à une (« même alinéa » renvoie à la précédente)."""
    previous = None
    for part in parts(lines):
        previous = apply_part(article, part, previous)


def dispositif(amendement: dict) -> list[str]:
    """Les alinéas nettoyés du dispositif de l'amendement."""
    return [clean(line) for line in paragraphs(amendement.get("dispositif"))]


def dispositifs(amendements: list[dict]) -> dict[str, list[str]]:
    """Les alinéas du dispositif de chaque amendement, par uid, après application de ses
    sous-amendements adoptés (dans l'ordre d'examen)."""
    result = {a["uid"]: dispositif(a) for a in amendements if a.get("uid")}
    subs = [a for a in amendements if a.get("sort") == "Adopté" and a.get("parent_uid")]
    for sub in sorted(subs, key=lambda a: a.get("tri_amendement") or ""):
        parent = result.get(sub["parent_uid"])
        if not parent:
            continue
        amended = Article(inserted(parent))
        lines = [line.replace("cet amendement", "cet article") for line in dispositif(sub)]
        apply_parts(amended, lines)
        result[sub["parent_uid"]] = amended.lines()
    return result


def apply_amendment(article: Article, lines: list[str]) -> None:
    """Applique à l'article le dispositif d'un amendement qui le vise : suppression, réécriture
    entière, ou parties appliquées une à une."""
    if DELETE.match(lines[0]) and len(lines) == 1:
        article.slots, article.deleted = [], True
    elif REWRITE.match(lines[0]) and len(lines) > 1:
        # Dans l'ordre, chaque nouvel alinéa prend l'id de l'alinéa de même rang.
        ids = [slot.id for slot in article.slots]
        new = cited_lines(lines[1:])
        article.slots = [Slot(t, id=ids[n] if n < len(ids) else None) for n, t in enumerate(new)]
        article.deleted = False
    else:
        apply_parts(article, lines)


def render(original: TrackedArticle, article: Article) -> TrackedArticle:
    """L'article de sortie : supprimé, l'original s'il est inchangé, ou ses nouveaux alinéas."""
    if article.deleted:
        return {"numero": original["numero"], "alineas": [], "supprime": True}
    if article.lines() == [clean(a["text"]) for a in original["alineas"]]:
        return original
    return {"numero": original["numero"], "alineas": article.alineas(), "supprime": False}


def assemble(
    entree: list[TrackedArticle],
    articles: dict[str, Article],
    created: dict[str, list[TrackedArticle]],
) -> list[TrackedArticle]:
    """Les articles dans l'ordre d'entrée, chaque article additionnel après son voisin, ceux sans
    voisin à la fin."""
    result: list[TrackedArticle] = []
    for original in entree:
        number = number_key(original["numero"]) if original["numero"] else None
        article = articles.get(number) if number else None
        if article is None:
            result.append(original)
            continue
        result.append(render(original, article))
        result.extend(created.pop(number, []))
    for orphans in created.values():
        result.extend(orphans)
    return result


class RegexV1(Algorithm):
    """regex_v0, plus les modifications d'alinéas, de phrases et de mots."""

    name = "regex_v1"

    def predict(
        self, entree: list[TrackedArticle], amendements: list[dict]
    ) -> list[TrackedArticle]:
        articles = {number_key(a["numero"]): Article(a["alineas"]) for a in entree if a["numero"]}
        created: dict[str, list[TrackedArticle]] = {}  # article voisin → articles additionnels

        texts = dispositifs(amendements)
        applied: set[tuple[str, tuple[str, ...]]] = set()  # (cible, dispositif) déjà appliqués
        for amendement in adopted(amendements):
            vise = " ".join((amendement.get("article_vise") or "").split())
            lines = texts.get(amendement.get("uid") or "") or dispositif(amendement)
            if not lines or (vise, tuple(lines)) in applied:
                continue
            applied.add((vise, tuple(lines)))
            if vise.startswith(("APRÈS ART. ", "AVANT ART. ")):
                head = lines[0]
                if not NOT_AN_ARTICLE.search(head.replace("'", "’")) and not DIVISION.match(head):
                    neighbour = number_key(vise.split("ART. ", 1)[1])
                    created.setdefault(neighbour, []).append(new_article(lines))
            elif vise.startswith("ART. ") and (
                article := articles.get(number_key(vise.removeprefix("ART. ")))
            ):
                apply_amendment(article, lines)

        return assemble(entree, articles, created)
