"""Appliquer une clause à des adresses résolues dans l'article d'origine.

Les alinéas d'origine restent dans l'arbre, pour que les amendements suivants
puissent les désigner même supprimés. Les alinéas écrits sont placés quand la
clause s'applique (voir placement.py). Le moteur suppose qu'un amendement
modifie un alinéa avant d'insérer des alinéas à sa suite.
"""

from dataclasses import replace
from enum import Enum

from ..resolve.article import ParagraphId, ParagraphSpan, Prefix, ResolvedAction, SentenceId, Suffix, Target, Whole, Wording
from ..parse import bind, syntax as s
from .placement import place_paragraphs
from .tree import (
    Anchor, Deleted, Insertion, OriginalParagraph, Projection as Projection,
    Rewritten, Substitution, WrittenParagraph, ancestors_of, live, start as start, walk,
)
from .render import diff as diff, projected_text
from ..fragments import ChangeId, Written
from ..layout import Range, before_final_punctuation


class MapFailure(Enum):
    TARGET_GONE = "target gone"
    TARGET_INTERRUPTED = "target interrupted"
    BOUNDARY_GONE = "boundary gone"


class MappingError(Exception):
    def __init__(self, reason: MapFailure) -> None:
        super().__init__(reason.value)
        self.reason = reason


def render_text(state: Projection) -> str:
    return projected_text(diff(state))


def _words(content: s.Content) -> str:
    return "\n".join(content.paragraphs) if isinstance(content, s.Paragraphs) else content.text


def _texts(content: s.Content) -> tuple[str, ...]:
    return content.paragraphs if isinstance(content, s.Paragraphs) else (content.text,)


# Alinéas entiers

def _detach(state: Projection, paragraph: WrittenParagraph) -> None:
    parents = ancestors_of(state, paragraph)
    children = parents[-1].children if parents else state.children
    children.remove(paragraph)


def _remove_paragraphs(state: Projection, first: int, last: int, by: ChangeId) -> None:
    """Supprimer des alinéas d'origine, et les alinéas que d'autres clauses ont écrits entre eux."""
    removed = state.original_paragraphs[first - 1:last]
    if any(not live(paragraph) for paragraph in removed):
        raise MappingError(MapFailure.TARGET_GONE)
    for original in removed:
        original.edits.clear()
        original.state = Deleted(by)
    order = [paragraph for paragraph, _ in walk(state.children)]
    for between in order[order.index(removed[0]) + 1:order.index(removed[-1])]:
        if isinstance(between, WrittenParagraph):
            _detach(state, between)


def _rewrite_paragraphs(state: Projection, first: int, last: int, content: s.Content, by: ChangeId) -> None:
    _remove_paragraphs(state, first, last, by)
    anchor = state.original_paragraphs[first - 1]
    paragraphs = place_paragraphs(state, _texts(content), by, anchor=anchor)
    anchor.state = Rewritten(by, paragraphs)


def _add_sibling(state: Projection, n: int, insertion: bind.Insertion, by: ChangeId) -> None:
    anchor = state.original_paragraphs[n - 1]
    texts = _texts(insertion.content)
    if insertion.direction is s.Direction.BEFORE:
        place_paragraphs(state, texts, by, anchor=anchor, direction=s.Direction.BEFORE)
    else:
        previous = anchor.state.paragraphs[-1] if isinstance(anchor.state, Rewritten) else anchor
        place_paragraphs(state, texts, by, anchor=previous, past_written=True)


# Texte à l'intérieur d'un alinéa d'origine

def _at(state: Projection, position: int) -> OriginalParagraph | None:
    return next((state.original_paragraphs[n] for n, p in enumerate(state.original.paragraphs)
                 if p.span.first <= position <= p.span.past), None)


def _substitute_sentence(paragraph: OriginalParagraph, substitution: Substitution) -> None:
    """Le nouvel amendement reprend à son compte toute la phrase dans le diff final.

    Garder les insertions à ses deux bords, et écarter les modifications à l'intérieur.
    """
    span = substitution.span
    edits: list[Substitution | Insertion] = []
    for edit in paragraph.edits:
        if isinstance(edit, Insertion):
            if not span.encloses(edit.at):
                edits.append(edit)
        elif not span.overlaps(edit.span):
            edits.append(edit)
        elif not span.contains(edit.span):
            raise MappingError(MapFailure.TARGET_GONE)
        elif edit.span == span and not edit.written:
            raise MappingError(MapFailure.TARGET_GONE)
    edits.append(substitution)
    paragraph.edits = edits


def _substitute_text(
    state: Projection, span: Range, written: tuple[Written, ...], by: ChangeId, *, sentence: bool,
) -> None:
    p = _at(state, span.first)
    if p is None or span.first == span.past or not live(p):
        raise MappingError(MapFailure.TARGET_GONE)
    if span.past > state.original.paragraphs[p.number - 1].span.past:
        raise MappingError(MapFailure.TARGET_INTERRUPTED)

    substitution = Substitution(span, by, written)
    if sentence:
        return _substitute_sentence(p, substitution)
    if any(isinstance(edit, Substitution) and span.overlaps(edit.span) for edit in p.edits):
        raise MappingError(MapFailure.TARGET_GONE)
    if any(isinstance(edit, Insertion) and span.encloses(edit.at) for edit in p.edits):
        raise MappingError(MapFailure.TARGET_INTERRUPTED)
    p.edits.append(substitution)


def _insert_text(state: Projection, at: int, anchor: Anchor, writing: Written) -> None:
    p = _at(state, at)
    if p is None:
        raise MappingError(MapFailure.BOUNDARY_GONE)
    if not live(p):
        raise MappingError(MapFailure.TARGET_GONE)
    if any(isinstance(edit, Substitution) and edit.span.encloses(at) for edit in p.edits):
        raise MappingError(MapFailure.BOUNDARY_GONE)
    p.edits.append(Insertion(at, anchor, writing))


def _before_final_punctuation(written: tuple[Written, ...], writing: Written) -> tuple[Written, ...]:
    final = written[-1]
    cut = before_final_punctuation(final.text, Range(0, len(final.text)))
    parts = replace(final, text=final.text[:cut]), writing, replace(final, text=final.text[cut:])
    return written[:-1] + tuple(part for part in parts if part.text)


def _add_at_end(state: Projection, at: int, anchor: Anchor, writing: Written) -> None:
    p = _at(state, at)
    if p is not None and live(p):
        for index, edit in enumerate(p.edits):
            if isinstance(edit, Substitution) and edit.written and edit.span.encloses(at):
                written = _before_final_punctuation(edit.written, writing)
                p.edits[index] = replace(edit, written=written)
                return
    _insert_text(state, at, anchor, writing)


def _edit_inline(
    state: Projection, span: Range, operation: bind.Operation, by: ChangeId, *, sentence: bool,
) -> None:
    match operation:
        case bind.Deletion.DELETE:
            return _substitute_text(state, span, (), by, sentence=sentence)
        case bind.Replacement(content):
            return _substitute_text(state, span, (Written(_words(content), by),), by, sentence=sentence)
        case bind.Insertion(s.Direction.BEFORE, content):
            anchor = Anchor.BEFORE_SENTENCE if sentence else Anchor.BEFORE_WORDS
            return _insert_text(state, span.first, anchor, Written(_words(content), by))
        case bind.Insertion(s.Direction.AFTER, content):
            anchor = Anchor.AFTER_SENTENCE if sentence else Anchor.AFTER_WORDS
            writing = Written(_words(content), by)
            if sentence and isinstance(content, s.Text):
                at = before_final_punctuation(state.original.text, span)
                return _add_at_end(state, at, anchor, writing)
            return _insert_text(state, span.past, anchor, writing)
    raise AssertionError(f"Unknown operation: {operation!r}")


def _edit_paragraph_edge(state: Projection, n: int, insertion: bind.Insertion, by: ChangeId) -> None:
    p = state.original_paragraphs[n - 1]
    before = insertion.direction is s.Direction.BEFORE
    content = insertion.content
    match p.state:
        case Deleted():
            raise MappingError(MapFailure.TARGET_GONE)
        case Rewritten(paragraphs=replacement):
            edge = replacement[0] if before else replacement[-1]
            place_paragraphs(state, _texts(content), by, anchor=edge, direction=insertion.direction)
            return
    scope = state.original.paragraphs[n - 1].content
    writing = Written(_words(content), by)
    if before:
        return _insert_text(state, scope.first, Anchor.BEFORE_PARAGRAPH, writing)
    if isinstance(content, s.Text):
        at = before_final_punctuation(state.original.text, scope)
        return _add_at_end(state, at, Anchor.AFTER_PARAGRAPH, writing)
    return _insert_text(state, scope.past, Anchor.AFTER_PARAGRAPH, writing)


def _apply_target(
    state: Projection, target: Target, operation: bind.Operation, by: ChangeId,
) -> None:
    address = target.address
    if isinstance(address, (Wording, Prefix, Suffix)):
        return _edit_inline(state, address.span, operation, by, sentence=False)
    if isinstance(address, Whole) and isinstance(address.unit, SentenceId):
        return _edit_inline(state, state.original.range_of(address), operation, by, sentence=True)

    match address:
        case Whole(s.CurrentArticle()):
            first, last = 1, len(state.original_paragraphs)
            if isinstance(operation, bind.Insertion):
                place_paragraphs(state, _texts(operation.content), by, direction=operation.direction)
                return
            if last == 0:
                if isinstance(operation, bind.Replacement):
                    place_paragraphs(state, _texts(operation.content), by)
                return
        case Whole(ParagraphId(number)):
            first = last = number
            if isinstance(operation, bind.Insertion) and not isinstance(operation.content, s.Paragraphs):
                return _edit_paragraph_edge(state, number, operation, by)
        case ParagraphSpan(first, last):
            pass
        case _:
            raise AssertionError(f"Unknown address: {address!r}")

    match operation:
        case bind.Deletion.DELETE:
            return _remove_paragraphs(state, first, last, by)
        case bind.Replacement(content):
            return _rewrite_paragraphs(state, first, last, content, by)
        case bind.Insertion(direction, _):
            n = first if direction is s.Direction.BEFORE else last
            return _add_sibling(state, n, operation, by)


def apply(state: Projection, actions: tuple[ResolvedAction, ...], *, by: ChangeId) -> Projection:
    """L'état après une clause ; `state` lui-même reste tel qu'il était."""
    assert actions
    updated = state.copy()
    for action in actions:
        assert action.targets
        for target in action.targets:
            _apply_target(updated, target, action.operation, by)
    return updated
