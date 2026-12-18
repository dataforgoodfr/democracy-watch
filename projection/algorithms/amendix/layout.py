"""Positions de caractères, et conventions de mise en page du texte source."""

from dataclasses import dataclass
import re


@dataclass(frozen=True)
class Range:
    """Intervalle de positions de caractères, borne de fin exclue."""

    first: int
    past: int

    def __post_init__(self) -> None:
        assert 0 <= self.first <= self.past, self

    def overlaps(self, other: "Range") -> bool:
        return max(self.first, other.first) < min(self.past, other.past)

    def contains(self, inner: "Range") -> bool:
        return self.first <= inner.first and inner.past <= self.past

    def encloses(self, position: int) -> bool:
        return self.first < position < self.past


SPACES = " \t\n"
PUNCTUATION = ".,;:!?"


def word_character(character: str) -> bool:
    code = ord(character)
    return "0" <= character <= "9" or "A" <= character <= "Z" or "a" <= character <= "z" or (
        0xC0 <= code <= 0x24F and code not in (0xD7, 0xF7)
    )


def skip_spaces(text: str, first: int, past: int) -> int:
    while first < past and text[first] in SPACES:
        first += 1
    return first


def skip_spaces_back(text: str, first: int, past: int) -> int:
    while past > first and text[past - 1] in SPACES:
        past -= 1
    return past


OPENERS = "«“"
CLOSERS = "»”"
_QUOTE_SPACES = SPACES + "\u00a0\u202f"
_ANNOUNCEMENT = re.compile(
    r"\b(?:rédigée?s?|rétablie?s?|(?:alinéas?|articles?|chapitres?|sections?) suivante?s?)\s*:$"
)


def announces(content: str) -> bool:
    """L'alinéa finit en annonçant des alinéas cités : « … ainsi rédigé : »."""
    return _ANNOUNCEMENT.search(content.rstrip()) is not None


@dataclass(frozen=True)
class BlockClosing:
    """Un guillemet fermant de structure, avec les espaces qui le précèdent et le séparateur qui
    le suit : `` »`` et `` ;`` dans ``« Deux. » ;``."""
    mark: str
    separator: str


@dataclass(frozen=True)
class ParagraphMarks:
    """Profondeur d'ouverture, étendue du contenu et guillemets fermants d'un alinéa.

    Les guillemets fermants sont dans l'ordre de lecture, du plus intérieur au plus extérieur.

    Ces marques décrivent les blocs cités de l'article (`apply.tree.start`) : un article
    de loi qui modifie un code cite les alinéas qu'il y écrit, chacun ouvert par «, le
    dernier fermé par » suivi de la ponctuation de la liste où il se trouve :

        1° Il est inséré un article 5 ainsi rédigé :
        « Art. 5. – Un.                 profondeur 1
        « Deux. » ;                     profondeur 1, ferme le bloc ; ``" ;"`` suit le bloc
        2° L'article 6 est abrogé.      profondeur 0

    Le moteur suit ces blocs parce que l'amendement n'écrit pas les marques de
    l'article : l'analyseur retire la citation de l'amendement, et « Après l'alinéa 2,
    insérer l'alinéa suivant : « Trois. » » lui donne ``Trois.``. Les blocs disent :

    - qu'un alinéa inséré dans un bloc prend son ``«`` (45, art. 5 de
      DLR5L17N52208:seance) ;
    - qu'un alinéa inséré après le ``»`` reste hors du bloc s'il ouvre un élément de
      la liste, comme ``1° bis …``, et y entre si l'amendement écrit lui-même un ``«``
      de plus. Une phrase sans marque reste hors du bloc, bien que le corpus la place
      plus souvent dedans ;
    - que supprimer l'alinéa qui porte le ``»`` le reporte, avec ``" ;"``, sur le
      nouvel alinéa final du bloc (AC1154, art. 2 de DLR5L16N47697:commission) ;
    - qu'un bloc intérieur fermé laisse son parent ouvert : après ``« « Art. 2. – … » ;``,
      un alinéa inséré prend un seul ``«``.

    Le texte arrive normalisé (`preprocess.normalize_text`) : un niveau intérieur que
    les sources écrivent ``« “ … ”`` se lit ``« « … »``.
    """
    depth: int
    content: Range
    closings: tuple[BlockClosing, ...]


def read_paragraph_marks(text: str, span: Range) -> ParagraphMarks:
    """Séparer un alinéa en marques de structure et contenu.

    Un guillemet en tête qui se ferme dans l'alinéa reste dans le contenu. Seuls
    des guillemets fermants sans ouvrant, en fin d'alinéa, peuvent fermer des
    blocs cités.

    Exemples (marque ``" »"``, séparateur ``" ;"``) :

        « Art. 5. – Un.
            profondeur 1, contenu ``Art. 5. – Un.``, aucun fermant
        « Deux. » ;
            profondeur 1, contenu ``Deux.``, fermant ``" »"`` + ``" ;"``
        « « Art. 2. – Il entre en vigueur. » ; ».
            profondeur 2, fermants ``" »"`` + ``" ;"`` (bloc intérieur),
            puis ``" »"`` + ``"."`` (bloc extérieur)
        « 1° Les mots : « X » sont remplacés. » ;
            profondeur 1 ; la paire ``« X »`` reste dans le contenu
        2° Le mot : « Il » est remplacé par le mot : « Le service ».
            profondeur 0, aucun fermant : le dernier » ferme la citation
            ``« Le service »``, pas un bloc
    """
    openers = []
    first = span.first
    while first < span.past and text[first] in OPENERS + _QUOTE_SPACES:
        if text[first] in OPENERS:
            openers.append(first)
        first += 1
    tail = span.past
    while tail > first and text[tail - 1] in _QUOTE_SPACES + PUNCTUATION + CLOSERS:
        tail -= 1
    depth = 0
    closing_positions: list[int] = []
    for position in range(first, span.past):
        character = text[position]
        if character in OPENERS:
            depth += 1
        elif character in CLOSERS:
            if depth:
                depth -= 1
            elif position >= tail:
                closing_positions.append(position)
            elif openers:
                openers.pop()
    if openers:
        first = openers[-1] + 1
    first = skip_spaces(text, first, span.past)
    past = skip_spaces_back(text, first, closing_positions[0] if closing_positions else span.past)
    closings: list[BlockClosing] = []
    mark_start = past
    for k, position in enumerate(closing_positions):
        following = closing_positions[k + 1] if k + 1 < len(closing_positions) else span.past
        separator_past = skip_spaces_back(text, position + 1, following)
        closings.append(BlockClosing(text[mark_start:position + 1], text[position + 1:separator_past]))
        mark_start = separator_past
    return ParagraphMarks(len(openers), Range(first, past), tuple(closings))


def before_final_punctuation(text: str, scope: Range) -> int:
    past = scope.past
    while past > scope.first and text[past - 1] in PUNCTUATION:
        past -= 1
    return skip_spaces_back(text, scope.first, past)


_PART_PREFIX = re.compile(r"[ \t]*[IVX]+[ \t]*\.?[ \t]*[–—-][ \t]*")
# L'infinitif (« À l'alinéa 3, supprimer… ») distingue l'instruction de l'amendement
# d'une disposition rédigée au passif (« est ainsi modifié »).
_INSTRUCTION = re.compile(
    r"En conséquence\b|(?:Supprimer|Substituer|Remplacer|Rédiger|Compléter|Rétablir|Insérer|Ajouter|Procéder)\b"
    r"|(?:[^«,\n]*, )*(?:substituer|remplacer|supprimer|insérer|ajouter|compléter|rédiger|procéder)\b"
)


def starts_instruction(line: str) -> bool:
    """*line*, une ligne d'un dispositif après la première, commence-t-elle une instruction de
    l'amendement ?"""
    part = _PART_PREFIX.match(line)
    return _INSTRUCTION.match(line, part.end() if part else 0) is not None
