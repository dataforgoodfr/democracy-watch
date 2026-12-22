"""Placer les alinéas écrits dans l'arbre des citations (DESIGN.md, « `apply/` »)."""

from dataclasses import dataclass

from . import render
from .tree import (
    Node, OriginalParagraph, Paragraph, Projection, QuoteBlock, WrittenParagraph, ancestors_of, closes, live, walk,
)
from ..fragments import ChangeId, Written
from ..layout import Range, announces, read_paragraph_marks, starts_instruction
from ..parse.syntax import Direction


@dataclass(frozen=True)
class QuoteContext:
    """L'imbrication avant et après les guillemets fermants de l'alinéa précédent."""
    depth: int
    open_depth: int
    announces_block: bool

    @property
    def deepest_parent(self) -> int:
        # Une annonce introduit son bloc hors des blocs qu'elle ferme.
        return self.open_depth if self.announces_block else self.depth

    def following_depth(self, openers: int) -> int:
        """Des guillemets explicites peuvent prolonger un bloc fermé, ou ouvrir au plus un niveau
        de plus."""
        if openers:
            return min(openers, self.deepest_parent + 1)
        if self.announces_block:
            return self.open_depth + 1
        return self.open_depth


def _context(state: Projection, anchor: Paragraph, depth: int) -> QuoteContext:
    if not live(anchor):
        # Un alinéa supprimé laisse ses blocs ouverts pour celui qui le remplace.
        return QuoteContext(depth, depth, False)
    open_depth = depth - closes(state.original, anchor)
    return QuoteContext(depth, open_depth, announces(render.content(state, anchor)))


def _last_live(state: Projection) -> Paragraph | None:
    """Le dernier alinéa encore présent dans le texte."""
    return next((p for p, _ in reversed(list(walk(state.children))) if live(p)), None)


def _written(node: Node) -> bool:
    if isinstance(node, QuoteBlock):
        return not any(isinstance(p, OriginalParagraph) for p, _ in walk(node.children))
    return isinstance(node, WrittenParagraph)


def _insert(
    state: Projection, paragraph: WrittenParagraph, openers: int,
    anchor: Paragraph | None, direction: Direction, past_written: bool,
) -> tuple[QuoteBlock, ...]:
    """Insérer un alinéa et rendre les blocs qui le contiennent, du plus extérieur au plus
    intérieur."""
    if anchor is None and direction is Direction.AFTER and state.dispositif:
        # Compléter un dispositif prolonge son texte, comme après sa dernière ligne. Un article
        # garde sa règle de bord : sa dernière citation peut rester ouverte.
        anchor = _last_live(state)
    if anchor is None:
        # Aux deux bords de l'article, seul un guillemet ouvrant explicite ouvre un bloc.
        index = 0 if direction is Direction.BEFORE else len(state.children)
        if openers:
            block = QuoteBlock([paragraph])
            state.children.insert(index, block)
            return (block,)
        state.children.insert(index, paragraph)
        return ()

    ancestors = ancestors_of(state, anchor)
    depth = len(ancestors)
    if direction is Direction.BEFORE:
        parent_depth = min(openers or depth, depth)
        enter_block = announced = False
    else:
        context = _context(state, anchor, depth)
        target_depth = context.following_depth(openers)
        parent_depth = min(target_depth, context.deepest_parent)
        enter_block = target_depth > parent_depth
        announced = context.announces_block

    # À une profondeur moindre, insérer à côté du bloc qui contient l'ancre.
    parents = ancestors[:parent_depth]
    children = parents[-1].children if parents else state.children
    neighbor = ancestors[parent_depth] if parent_depth < depth else anchor
    index = children.index(neighbor)
    if direction is Direction.AFTER:
        index += 1

    node: Node = paragraph
    if enter_block:
        following = children[index] if index < len(children) else None
        if announced and isinstance(following, QuoteBlock):
            parents = (*parents, following)
            children, index = following.children, 0
        else:
            node = QuoteBlock([paragraph])
            parents = (*parents, node)

    while past_written and index < len(children) and _written(children[index]):
        index += 1
    children.insert(index, node)
    return parents


def place_paragraphs(
    state: Projection, texts: tuple[str, ...], by: ChangeId, *,
    anchor: Paragraph | None = None, direction: Direction = Direction.AFTER, past_written: bool = False,
) -> tuple[WrittenParagraph, ...]:
    """Placer des alinéas par rapport à une ancre, ou au bord de l'article sans ancre.

    Dans un dispositif (`Projection.dispositif`), les alinéas qu'écrit un
    sous-amendement sont des alinéas du texte que cite le parent, sauf s'ils sont
    des instructions du parent (`layout.starts_instruction`) : chacun porte le «
    ouvrant du parent, que le sous-amendement n'écrit pas. Comme un guillemet
    ouvrant explicite dans un article, il prolonge la citation au-delà de la ligne
    qui la ferme, et déplace son » (24 sur 1 (Rect), DLR5L17N53699 séance :
    « Compléter cet article par les trois alinéas suivants »). Compléter un
    dispositif prolonge son texte après sa dernière ligne.
    """
    placed: list[WrittenParagraph] = []
    for text in texts:
        marks = read_paragraph_marks(text, Range(0, len(text)))
        paragraph = WrittenParagraph(Written(text[marks.content.first:marks.content.past], by))
        openers = marks.depth + (state.dispositif and not starts_instruction(text))
        parents = _insert(state, paragraph, openers, anchor, direction, past_written)
        paragraph.closes = min(len(marks.closings), len(parents))
        if paragraph.closes:
            # Le séparateur suit le bloc le plus extérieur fermé ici.
            separator = marks.closings[paragraph.closes - 1].separator
            if separator:
                parents[-paragraph.closes].separator = separator
        placed.append(paragraph)
        # Les alinéas suivants d'une même clause suivent immédiatement le précédent.
        anchor, direction, past_written = paragraph, Direction.AFTER, False
    return tuple(placed)
