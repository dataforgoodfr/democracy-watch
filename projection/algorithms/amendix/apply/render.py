"""Lire l'article projeté comme un diff, en corrigeant les espaces aux jointures."""

from collections.abc import Iterable, Iterator, Sequence
from dataclasses import replace
from enum import Enum, auto
from itertools import chain, groupby

from .tree import (
    Insertion, OriginalParagraph, Paragraph, Projection, QuoteBlock, Substitution, WrittenParagraph,
    closes, ends, live, walk,
)
from ..fragments import ChangeId, Deleted, Diff, Fragment, Kept, Written
from ..layout import PUNCTUATION, Range


def _edit_order(edit: Insertion | Substitution) -> tuple[int, int, int]:
    """À même début, les insertions de largeur nulle précèdent la substitution du texte qui suit."""
    if isinstance(edit, Insertion):
        return edit.at, edit.at, edit.anchor
    return edit.span.first, edit.span.past, 0


def _original(text: str, paragraph: OriginalParagraph, scope: Range) -> Iterator[Fragment]:
    """Parcourir des modifications disjointes dans l'ordre de lecture, en rendant le texte intact
    entre elles."""
    if paragraph.removed_by is not None:
        if whole := text[scope.first:scope.past]:
            yield Deleted(whole, paragraph.removed_by)
        return

    cursor = scope.first
    for edit in sorted(paragraph.edits, key=_edit_order):
        start = edit.at if isinstance(edit, Insertion) else edit.span.first
        if start > scope.past:
            break
        if cursor < start:
            yield Kept(text[cursor:start])
            cursor = start
        if isinstance(edit, Insertion):
            if edit.at >= scope.first:
                yield edit.writing
            continue

        # La détection des citations ne lit que le contenu, ce qui peut rogner une modification.
        end = min(edit.span.past, scope.past)
        if cursor < end:
            yield Deleted(text[cursor:end], edit.by)
            cursor = end
        if scope.first <= edit.span.past <= scope.past:
            yield from edit.written
    if cursor < scope.past:
        yield Kept(text[cursor:scope.past])


def content(state: Projection, paragraph: Paragraph) -> str:
    """Le contenu d'un alinéa après ses modifications, sans ses marques de structure."""
    if isinstance(paragraph, WrittenParagraph):
        return paragraph.writing.text
    scope = state.original.paragraphs[paragraph.number - 1].content
    fragments = _sew(_original(state.original.text, paragraph, scope))
    return "".join(fragment.text for fragment in fragments if not isinstance(fragment, Deleted))


def _closing(text: str, blocks: Sequence[QuoteBlock]) -> str:
    """Les guillemets des blocs qu'une ligne termine, du plus intérieur au plus
    extérieur. Un séparateur par lequel le contenu finit déjà n'est pas répété après
    le guillemet (Sénat p. 44)."""
    parts = [(block.mark, block.separator) for block in blocks]
    if parts and parts[0][1] and text.rstrip().endswith(parts[0][1].strip()):
        parts[0] = (parts[0][0], "")
    return "".join(mark + separator for mark, separator in parts)


def _cause(order: Sequence[tuple[Paragraph, tuple[QuoteBlock, ...]]], k: int) -> ChangeId | None:
    """La modification juste après une ligne : elle a déplacé la fermeture de la ligne."""
    if k + 1 < len(order):
        following = order[k + 1][0]
        return following.writing.by if isinstance(following, WrittenParagraph) else following.removed_by
    return None


def _lines(state: Projection) -> Iterator[Iterable[Fragment]]:
    text = state.original.text
    order = list(walk(state.children))
    closed = ends(state.children)
    for k, (paragraph, ancestors) in enumerate(order):
        if isinstance(paragraph, WrittenParagraph):
            body = paragraph.writing.text
            line = "« " * len(ancestors) + body + _closing(body, closed[paragraph])
            yield (Written(line, paragraph.writing.by),)
            continue
        source = state.original.paragraphs[paragraph.number - 1]
        # Sa propre fermeture tient tant qu'elle termine autant de blocs que son texte en ferme.
        if not live(paragraph) or len(closed[paragraph]) == closes(state.original, paragraph):
            yield _original(text, paragraph, source.span)
            continue
        by = _cause(order, k)
        if by is None or any((edit.span.past if isinstance(edit, Substitution) else edit.at) > source.content.past
                             for edit in paragraph.edits):
            yield _original(text, paragraph, source.span)
            continue
        yield chain(
            _original(text, paragraph, Range(source.span.first, source.content.past)),
            (Deleted(character, by) for character in text[source.content.past:source.span.past]),
            (Written(_closing(content(state, paragraph), closed[paragraph]), by),),
        )


def _origin(fragment: Fragment | None) -> tuple[type[Fragment], ChangeId | None]:
    if fragment is None or isinstance(fragment, Kept):
        return Kept, None
    return type(fragment), fragment.by


class _Spacing(Enum):
    KEEP = auto()
    DROP_LEFT = auto()
    DROP_RIGHT = auto()
    ADD_SPACE = auto()


def _spacing_at_join(previous: str | None, left: Fragment | None, right: Fragment | None) -> _Spacing:
    """Choisir une correction entre deux caractères visibles. None désigne un bord de ligne."""
    left_text = left.text if left else None
    right_text = right.text if right else None
    if left_text == right_text == ",":
        # Garder la virgule d'origine et sa provenance.
        if isinstance(left, Written) and isinstance(right, Kept):
            return _Spacing.DROP_LEFT
        if isinstance(left, Kept) and isinstance(right, Written):
            return _Spacing.DROP_RIGHT
    if right_text == " " and left_text in (None, " ", "'", "’", "("):
        return _Spacing.DROP_RIGHT
    if left_text == " " and (right_text is None or (right_text in ",." and previous != "«")):
        return _Spacing.DROP_LEFT
    if not isinstance(left, Written) and not isinstance(right, Written):
        return _Spacing.KEEP
    if left_text in (None, " ", "'", "’", "(", "«", "\u00a0"):
        return _Spacing.KEEP
    if right_text is None or right_text in " »)-" + PUNCTUATION:
        return _Spacing.KEEP
    if left_text == "-" and previous not in (None, " "):
        return _Spacing.KEEP
    return _Spacing.ADD_SPACE


def _sew_once(line: list[Fragment]) -> list[Fragment]:
    shown = [i for i, character in enumerate(line) if not isinstance(character, Deleted)]
    if not shown:
        return line
    dropped: dict[int, ChangeId] = {}
    added: dict[int, ChangeId] = {}
    for k, right in enumerate([*shown, len(line)]):
        left = shown[k - 1] if k else -1
        previous = line[shown[k - 2]].text if k >= 2 else None
        before = line[left] if left >= 0 else None
        after = line[right] if right < len(line) else None
        if left + 1 == right and _origin(before) == _origin(after):
            continue

        # Préférer l'écriture de droite, puis celle de gauche, puis la première suppression.
        if isinstance(after, Written):
            by = after.by
        elif isinstance(before, Written):
            by = before.by
        else:
            deletion = line[left + 1]
            assert isinstance(deletion, Deleted)
            by = deletion.by

        match _spacing_at_join(previous, before, after):
            case _Spacing.DROP_LEFT:
                dropped[left] = by
            case _Spacing.DROP_RIGHT:
                dropped[right] = by
            case _Spacing.ADD_SPACE:
                added[right] = by

    if not dropped and not added:
        return line
    result: list[Fragment] = []
    for i, character in enumerate(line):
        if i in added:
            result.append(Written(" ", added[i]))
        if i not in dropped:
            result.append(character)
        elif not isinstance(character, Written):
            result.append(Deleted(character.text, dropped[i]))
    return result


def _sew(raw: Iterable[Fragment]) -> list[Fragment]:
    """Corriger les espaces aux bords des modifications, y compris aux jointures qu'une
    correction fait apparaître."""
    fragments = list(raw)
    if {type(fragment) for fragment in fragments} in ({Kept}, {Deleted}):
        return fragments
    line = _per_character(fragments)
    while (updated := _sew_once(line)) is not line:
        line = updated
    return line


def _merge(line: list[Fragment]) -> tuple[Fragment, ...]:
    fragments = []
    for _, characters in groupby(line, key=_origin):
        first = next(characters)
        fragments.append(replace(first, text=first.text + "".join(c.text for c in characters)))
    return tuple(fragments)


def _per_character(fragments: list[Fragment]) -> list[Fragment]:
    return [replace(fragment, text=character) for fragment in fragments for character in fragment.text]


def diff(state: Projection) -> Diff:
    lines = []
    for raw in _lines(state):
        line: list[Fragment] = []
        for fragment in _sew(raw):
            if isinstance(fragment, Written) and fragment.text == "\n":
                lines.append(_merge(line))
                line = []
            else:
                line.append(fragment)
        lines.append(_merge(line))
    return tuple(lines)


def projected_text(changes: Diff) -> str:
    lines = []
    for line in changes:
        visible = [fragment.text for fragment in line if not isinstance(fragment, Deleted)]
        if visible or not line:
            lines.append("".join(visible))
    return "\n".join(lines)
