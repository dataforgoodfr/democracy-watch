"""L'article projeté : un arbre d'alinéas et de blocs cités, modifié en place.

Un article est une liste d'alinéas et de blocs ; un bloc est la suite
d'alinéas qu'annonce un chapeau (« … ainsi rédigé : »), éventuellement imbriquée.
Chaque alinéa d'origine reste dans l'arbre pour de bon, supprimé ou non, pour
que les amendements continuent de le désigner par son numéro d'origine et que
sa place ne bouge jamais. Les modifications à l'intérieur d'un alinéa sont
gardées aux positions d'origine. Une clause travaille sur une copie
(`Projection.copy`) : une clause en échec laisse l'état précédent intact.
"""

import copy
from collections.abc import Iterator
from dataclasses import dataclass, field
from enum import IntEnum

from ..fragments import ChangeId, Written
from ..layout import Range
from ..resolve.article import Article


class Anchor(IntEnum):
    # À une frontière commune, les unités intérieures finissent d'abord ; les unités extérieures
    # commencent d'abord.
    AFTER_WORDS = 0
    AFTER_SENTENCE = 1
    AFTER_PARAGRAPH = 2
    BEFORE_PARAGRAPH = 3
    BEFORE_SENTENCE = 4
    BEFORE_WORDS = 5


@dataclass(frozen=True)
class Substitution:
    """Un passage d'origine remplacé ; supprimé, si rien n'est écrit à la place.

    Le texte écrit peut être en plusieurs morceaux : un amendement ultérieur peut
    ajouter le sien dans celui d'un autre, avant la ponctuation finale.
    """
    span: Range
    by: ChangeId
    written: tuple[Written, ...] = ()


@dataclass(frozen=True)
class Insertion:
    at: int
    anchor: Anchor
    writing: Written


@dataclass(eq=False)
class WrittenParagraph:
    """Un alinéa inséré par une clause, ou écrit dans une réécriture."""
    writing: Written
    # Combien de blocs son texte ferme : les » écrits après lui.
    closes: int = 0


@dataclass(frozen=True)
class Live:
    pass


@dataclass(frozen=True)
class Deleted:
    by: ChangeId


@dataclass(frozen=True)
class Rewritten:
    """La clause qui a remplacé cet alinéa, et ce qu'elle a écrit.

    Si une clause remplace les alinéas 2 à 4 par A et B, l'alinéa 2 garde A et B,
    et les alinéas 3 et 4 sont marqués Deleted. Une instruction ultérieure
    d'insertion après l'alinéa 2 place donc l'insertion après B.
    """
    by: ChangeId
    paragraphs: tuple[WrittenParagraph, ...]

    def __post_init__(self) -> None:
        assert self.paragraphs


ParagraphState = Live | Deleted | Rewritten


@dataclass(eq=False)
class OriginalParagraph:
    """Un alinéa d'origine reste dans l'arbre dans tous les états.

    Les substitutions ne se chevauchent jamais. Les insertions peuvent se trouver à
    l'un ou l'autre bord d'une substitution, jamais à l'intérieur. Supprimer ou
    réécrire l'alinéa efface ses modifications.
    """
    number: int
    edits: list[Substitution | Insertion] = field(default_factory=list)
    state: ParagraphState = field(default_factory=Live)

    @property
    def removed_by(self) -> ChangeId | None:
        return None if isinstance(self.state, Live) else self.state.by


Paragraph = OriginalParagraph | WrittenParagraph


@dataclass(eq=False)
class QuoteBlock:
    """Un groupe d'alinéas introduit par l'alinéa qui précède (« … ainsi rédigé : »)."""
    children: list["Node"]
    # Comment il se ferme : son guillemet tel que la source l'écrit ("" quand la source le laisse
    # ouvert), puis le séparateur de sa place dans la liste qui l'englobe.
    mark: str = " »"
    separator: str = ""


Node = Paragraph | QuoteBlock


@dataclass(eq=False)
class Projection:
    original: Article
    children: list[Node]
    # Indexé par numéro d'alinéa d'origine moins un, alinéas supprimés compris.
    original_paragraphs: list[OriginalParagraph]
    # Le dispositif d'un amendement parent, modifié par un sous-amendement (placement.place_paragraphs).
    dispositif: bool = False

    def copy(self) -> "Projection":
        return copy.deepcopy(self, {id(self.original): self.original})


def live(paragraph: Paragraph) -> bool:
    return isinstance(paragraph, WrittenParagraph) or isinstance(paragraph.state, Live)


def closes(article: Article, paragraph: Paragraph) -> int:
    """Combien de blocs le texte propre de l'alinéa ferme."""
    if isinstance(paragraph, WrittenParagraph):
        return paragraph.closes
    marks = article.paragraphs[paragraph.number - 1].marks
    return min(len(marks.closings), marks.depth)


def walk(
    children: list[Node], ancestors: tuple[QuoteBlock, ...] = (),
) -> Iterator[tuple[Paragraph, tuple[QuoteBlock, ...]]]:
    """Chaque alinéa dans l'ordre de lecture, avec les blocs qui le contiennent, du plus
    extérieur au plus intérieur."""
    for node in children:
        if isinstance(node, QuoteBlock):
            yield from walk(node.children, (*ancestors, node))
        else:
            yield node, ancestors


def ancestors_of(state: Projection, paragraph: Paragraph) -> tuple[QuoteBlock, ...]:
    """Les blocs qui contiennent cet alinéa, du plus extérieur au plus intérieur."""
    for candidate, ancestors in walk(state.children):
        if candidate is paragraph:
            return ancestors
    raise ValueError("Paragraph is absent from the projection")


def ends(children: list[Node]) -> dict[Paragraph, tuple[QuoteBlock, ...]]:
    """Les blocs que termine chaque alinéa présent, du plus intérieur au plus extérieur : ceux
    dont il est le dernier alinéa présent."""
    last: dict[QuoteBlock, Paragraph] = {}
    for paragraph, ancestors in walk(children):
        if live(paragraph):
            for block in ancestors:
                last[block] = paragraph
    return {paragraph: tuple(block for block in reversed(ancestors) if last[block] is paragraph)
            for paragraph, ancestors in walk(children) if live(paragraph)}


def start(article: Article, *, dispositif: bool = False) -> Projection:
    """L'arbre que décrivent les guillemets de la source. Un bloc que la source ne
    ferme pas s'arrête à l'alinéa qui précède le premier alinéa hors de lui.
    *dispositif* : la source est le dispositif d'un amendement, pas un article."""
    children: list[Node] = []
    stack: list[QuoteBlock] = []
    original_paragraphs = []
    for number, source in enumerate(article.paragraphs, 1):
        marks = source.marks
        del stack[marks.depth:]
        while len(stack) < marks.depth:
            block = QuoteBlock([], mark="")
            (stack[-1].children if stack else children).append(block)
            stack.append(block)
        paragraph = OriginalParagraph(number)
        (stack[-1].children if stack else children).append(paragraph)
        original_paragraphs.append(paragraph)
        for closing in marks.closings[:len(stack)]:
            block = stack.pop()
            block.mark = closing.mark
            block.separator = closing.separator
    return Projection(article, children, original_paragraphs, dispositif)
