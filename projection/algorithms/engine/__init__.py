"""Moteur de projection : rejoue les amendements adoptés sur les articles d'un texte.

Des chargés de plaidoyer lisent la sortie : on ne devine pas. Un amendement dont une seule
instruction n'est pas comprise ou ne s'applique pas est entièrement laissé de côté.

Chaque alinéa d'origine a sa case [ajouts avant, texte courant ou None, ajouts après] : les
numéros cités par les amendements restent ceux du texte initial.

Limite : les sous-amendements ne sont pas appliqués. Un amendement sous-amendé qui ne modifie
que des mots est laissé de côté ; s'il ajoute, réécrit ou supprime des alinéas, ou crée un
article, il est appliqué dans sa rédaction d'origine, donc sans les sous-amendements adoptés.
"""

import copy
import re

from projection.algorithms.base import Algorithm
from projection.algorithms.engine.reading import Instruction, lines_of, read, units
from projection.eval.formats import CorpusArticle

# Typographie équivalente, caractère pour caractère : les positions restent valables.
TYPOGRAPHY = str.maketrans({"’": "'", "\xa0": " ", "\u202f": " "})
# Début d'un dispositif qui modifie le texte au lieu d'ajouter un article.
INSTRUCTION = (
    r"(Supprimer|Substituer|Rédiger|Compléter|Rétablir|Insérer (la|une) division"
    r"|(Chapitre|Titre|Section|CHAPITRE|TITRE|SECTION)\b"
    r"|Au titre (du (chapitre|titre)|de la section|[IVXL]+( bis)?,)"
    r"|À la [\w-]+ phrase( de l['’]alinéa \d+)?,"
    r"|(À|Après|Au début de|À la fin de) l['’](alinéa|intitulé))"
)
# Mots-outils qui perdent leur majuscule quand une proposition les précède.
HEAD_WORD = r"^(?:(?:Le|La|Les|Un|Une|Des|Il|Elle|Ils|Elles|Ce|Cet|Cette|Ces)\b|L(?=['’]))"
# Numérotation en tête d'alinéa : « 1° », « a bis) », « iii) », « A. – », « 1. – ».
SUFFIX = r"(?: bis| ter| quater| quinquies)?"
NUMBERING = (
    rf"(?:«\s*)?(?:(?:(?:[IVXL]+|[A-Z]{{1,2}}|\d+){SUFFIX}\.\s*[–—-]|\d+°{SUFFIX}"
    rf"|(?:[ivx]+|[a-z]{{1,2}}){SUFFIX}\))\s*)?"
)


def occurrences(text: str, anchor: str, start: int, end: int) -> list[tuple[int, int]]:
    """Positions de l'ancre dans text[start:end], sans couper un mot ni un nombre."""
    wanted = anchor.translate(TYPOGRAPHY)
    if not wanted:
        return []
    pattern = re.escape(wanted)
    if wanted[0].isalnum():
        pattern = r"(?<![\w-])(?<!\d[.,])" + pattern
    if wanted[-1].isalnum():
        pattern += r"(?![\w-])(?![.,]\d)"
    found = re.finditer(pattern, text.translate(TYPOGRAPHY))
    return [m.span() for m in found if start <= m.start() and m.end() <= end]


def sentences(text: str) -> list[tuple[int, int]]:
    """Bornes des phrases d'un alinéa."""
    breaks = list(
        re.finditer(r"(?<=[.!?])(?<!\bL\.)(?<!\bM\.)(?<!\b[Aa]rt\.)\s+(?=[A-ZÀ-ÖØ-Þ«])", text)
    )
    starts = [0, *(m.end() for m in breaks)]
    return list(zip(starts, [*(m.start() for m in breaks), len(text)], strict=True))


def bounds(text: str) -> tuple[int, int]:
    """La partie modifiable d'un alinéa : hors guillemets de citation et numérotation."""
    start = re.match(NUMBERING, text)
    assert start  # tout le motif est facultatif
    opened, shut = text.count("«"), text.count("»")
    closing = re.search(r"\s*»\s*[.;]?$", text)
    # Le dernier » ferme le texte cité s'il n'a pas d'ouvrant dans l'alinéa, ou l'initial.
    if closing and (shut > opened or (shut == opened and text.startswith("«"))):
        return start.end(), closing.start()
    return start.end(), len(text)


def closing_quote(text: str, position: int) -> int | None:
    """Le » de la citation ouverte au sein de l'alinéa autour de `position`."""
    opened = []
    for index, char in enumerate(text):
        if char == "«":
            opened.append(index)
        elif char == "»" and opened and 0 < opened.pop() < position <= index:
            return index
    return None


def splice(text: str, start: int, end: int, new: str) -> str:
    """Remplace text[start:end] par new en ajustant espaces et ponctuation."""
    left, right = text[:start].rstrip(), text[end:].lstrip()
    glued, punctuation = ("'", "’", "("), ",.)"
    if right.startswith((".", ";", ":", ",")):
        new = re.sub(r"\s*[.;:,]$", "", new)
    if new:
        joined = not left or left.endswith(glued) or new[0] in punctuation
        left += new if joined else " " + new
    elif right.startswith((".", ";")):
        left = left.removesuffix(",").rstrip()
    joined = not left or not right or right[0] in punctuation or left.endswith(glued)
    return left + ("" if joined else " ") + right


def pick(spans: list[tuple[int, int]], rank: int) -> tuple[int, int] | None:
    """Le rang-ième élément, compté depuis la fin s'il est négatif."""
    index = rank - 1 if rank > 0 else len(spans) + rank
    return spans[index] if 0 <= index < len(spans) else None


def edit(text: str, ins: Instruction, new: str) -> str | None:
    """Applique une modification de mots à un alinéa."""
    start, end = bounds(text)
    if ins.sentence is not None:
        if (span := pick(sentences(text), ins.sentence)) is None:
            return None
        start, end = max(start, span[0]), min(end, span[1])
    # La fin « à l'intérieur » du passage précède sa ponctuation.
    inner = start + len(re.sub(r"\s*[.;:]$", "", text[start:end]))
    if ins.anchor is None:
        points = {"at": (start, end), "before": (start, start), "start": (start, start)}
        span = (points | {"after": (end, end), "end": (inner, inner)})[ins.side]
    else:
        # Hors phrase désignée, l'ancre se cherche dans tout l'alinéa, guillemets compris.
        scope = (start, end) if ins.sentence is not None else (0, len(text))
        found = occurrences(text, ins.anchor, *scope)
        if ins.rank is None and len(found) != 1:
            return None
        if (match := pick(found, ins.rank or 1)) is None:
            return None
        first, last = match
        # La fin d'un passage cité s'arrête au » qui le ferme.
        if ins.side == "tail" and (stop := closing_quote(text, last)) is not None:
            end = stop
            inner = len(re.sub(r"\s*[.;:]$", "", text[:stop].rstrip()))
        spans = {"at": (first, last), "before": (first, first), "after": (last, last)}
        span = (spans | {"tail": (last, end if new else inner)})[ins.side]
    if span == (start, start) and new.endswith(","):
        text = text[:start] + re.sub(HEAD_WORD, lambda m: m[0].lower(), text[start:])
    return splice(text, *span, new)


def apply(cases: list[list], ins: Instruction) -> bool:
    """Applique une instruction aux cases d'un article ; False si c'est impossible."""
    size = len(cases)
    indexes = [n - 1 if n > 0 else size + n for n in ins.alineas]
    if not all(0 <= i < size for i in indexes):
        return False
    new = ins.new
    if isinstance(new, tuple):
        # Un bloc de remplacement veut des alinéas qui se suivent ; une insertion, un seul.
        if new and len(indexes) > 1:
            if ins.side != "at" or indexes != list(range(indexes[0], indexes[-1] + 1)):
                return False
        indexes = indexes or list(range(size))
        if ins.side in ("after", "end"):
            cases[indexes[-1]][2].extend(new)
        elif ins.side in ("before", "start"):
            cases[indexes[0]][0].extend(new)
        else:
            # Réécriture : l'ancien texte disparaît, le nouveau n'est plus modifiable.
            if new and ins.alineas and any(cases[i][1] is None for i in indexes):
                return False
            for i in indexes:
                cases[i][1] = None
            if not ins.alineas:
                for case in cases:
                    case[0], case[2] = [], []
            cases[indexes[0]][2][:0] = new
        return True
    if not indexes:
        if ins.sentence is not None and size > 1:
            return False
        if ins.anchor is None:
            indexes = [0 if ins.side in ("before", "start") else size - 1]
        else:
            # L'ancre ne doit se trouver que dans un seul alinéa de l'article.
            indexes = [
                i
                for i, (_, text, _) in enumerate(cases)
                if text is not None and occurrences(text, ins.anchor, 0, len(text))
            ]
            if len(indexes) != 1:
                return False
    # Plusieurs alinéas désignés : la modification doit réussir dans chacun.
    for i in indexes:
        text = cases[i][1]
        if text is None or (changed := edit(text, ins, new)) is None:
            return False
        cases[i][1] = changed
    return True


def rewrites_article(ins: Instruction) -> bool:
    """Vrai si l'instruction réécrit ou supprime l'article entier."""
    return not ins.alineas and ins.side == "at" and ins.anchor is None and ins.sentence is None


def signature(amendment: dict) -> tuple[str, tuple[str, ...]]:
    """L'article visé et les lignes du dispositif : deux amendements identiques les partagent."""
    label = " ".join((amendment["article_vise"] or "").upper().split())
    return label, tuple(lines_of(amendment["dispositif"] or "") or ())


class Engine(Algorithm):
    """Applique les amendements adoptés, dans l'ordre de leur sort."""

    name = "engine"

    def predict(self, entree: list[CorpusArticle], amendements: list[dict]) -> list[CorpusArticle]:
        articles = {
            a["numero"]: [[[], line, []] for line in a["lignes"]] for a in entree if a["numero"]
        }
        closed: set[str] = set()  # articles réécrits ou supprimés en entier
        created: list[CorpusArticle] = []
        seen = set()
        passed = [a for a in amendements if a["sort"] == "Adopté"]
        adopted = [a for a in passed if not a["parent_uid"]]
        parents = {a["parent_uid"] for a in passed if a["parent_uid"]}
        subamended = {signature(a) for a in adopted if a["uid"] in parents}
        for amendment in sorted(adopted, key=lambda a: a["date_sort"] or "~"):
            key = label, lines = signature(amendment)
            if not lines or key in seen:
                continue
            seen.add(key)
            if re.match(r"(APRÈS|AVANT) ART\.", label):
                # Un dispositif rédigé comme une instruction n'est pas un article nouveau.
                if not re.match(INSTRUCTION, units(list(lines))[0][0]):
                    created.append({"numero": None, "lignes": list(lines), "supprime": False})
                continue
            number = label.removeprefix("ART. ")
            number = "PREMIER" if number in ("1ER", "1 ER") else number
            if not articles.get(number) or number in closed:
                continue
            instructions = [read(unit, number) for unit in units(list(lines))]
            # Sous-amendés, des mots ne sont plus ceux qui ont été votés.
            if key in subamended and all(i and isinstance(i.new, str) for i in instructions):
                continue
            trial = copy.deepcopy(articles[number])
            if all(ins is not None and apply(trial, ins) for ins in instructions):
                articles[number] = trial
                if any(ins and rewrites_article(ins) for ins in instructions):
                    closed.add(number)
        return [self.render(a, articles.get(a["numero"] or "")) for a in entree] + created

    def render(self, article: CorpusArticle, cases: list[list] | None) -> CorpusArticle:
        """L'article projeté, ou l'article d'origine s'il n'a pas changé."""
        if cases is None:
            return article
        lines = [
            line for before, current, after in cases for line in (*before, current, *after) if line
        ]
        if lines == article["lignes"]:
            return article
        return {"numero": article["numero"], "lignes": lines, "supprime": not lines}
