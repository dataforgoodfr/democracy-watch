"""Résoudre les références entre clauses, avant de regarder l'article."""

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from enum import Enum, auto
from typing import TypeVar

from ..layout import Range, before_final_punctuation
from . import syntax as s


class Deletion(Enum):
    DELETE = auto()


@dataclass(frozen=True)
class Replacement:
    content: s.Content


@dataclass(frozen=True)
class Insertion:
    direction: s.Direction
    content: s.Content


Operation = Deletion | Replacement | Insertion


@dataclass(frozen=True)
class BoundAction:
    selection: s.Span
    operation: Operation


@dataclass(frozen=True)
class BoundClause:
    lines: tuple[int, int]
    actions: tuple[BoundAction, ...]


class BindError(Exception):
    def __init__(self, lines: tuple[int, int], message: str) -> None:
        super().__init__(message)
        self.lines = lines


class _ReferenceError(Exception):
    pass


_T = TypeVar("_T")


def _paragraph(span: s.Span) -> s.ParagraphNumber | None:
    match span:
        case s.Paragraph(number):
            return number
        case s.Within(outer, _) | s.Each(outer, _) | s.Head(outer, _) | s.Tail(s.Point(_, outer)):
            return _paragraph(outer)
        case _:
            return None


def _sentence(span: s.Span) -> int | None:
    match span:
        case s.Within(_, s.Sentence(number)) | s.Sentence(number):
            return number
        case s.Within(outer, _) | s.Each(outer, _) | s.Head(outer, _) | s.Tail(s.Point(_, outer)):
            return _sentence(outer)
        case _:
            return None


def _antecedent(previous: Sequence[BoundClause], extract: Callable[[s.Span], _T]) -> _T | None:
    for clause in reversed(previous):
        candidates = {value for action in clause.actions if (value := extract(action.selection)) is not None}
        if len(candidates) > 1:
            raise _ReferenceError("La référence a plusieurs antécédents.")
        if candidates:
            return candidates.pop()
    return None


def _singular(number: s.ParagraphNumber | None) -> s.Single | s.RelativeParagraph | None:
    match number:
        case s.Single() | s.RelativeParagraph.LAST:
            return number
        case s.ParagraphRange(first, last) if first == last:
            return s.Single(first)
        case s.ParagraphGroup((index,)):
            return s.Single(index)
        case s.ParagraphRange() | s.ParagraphGroup():
            raise _ReferenceError("La référence a plusieurs antécédents.")
        case _:
            return None


def _scoped_sentence(span: s.Span) -> tuple[s.Single | s.RelativeParagraph | None, int] | None:
    number = _sentence(span)
    return None if number is None else (_singular(_paragraph(span)), number)


def _bind_span(previous: Sequence[BoundClause], span: s.Span) -> s.Span:
    match span:
        case s.Paragraph(s.RelativeParagraph.SAME | s.RelativeParagraph.IMPLICIT):
            candidate: s.ParagraphNumber | None = _antecedent(previous, _paragraph)
            number = _singular(candidate)
            if number is not None:
                return s.Paragraph(number)
            if span.number is s.RelativeParagraph.IMPLICIT:
                return s.ARTICLE
        case s.SameSentence():
            scoped = _antecedent(previous, _scoped_sentence)
            if scoped is not None:
                return s.Sentence(scoped[1])
        case s.Within(outer, inner):
            return s.Within(_bind_span(previous, outer), _bind_span(previous, inner))
        case s.Each(outer, inner):
            return s.Each(_bind_span(previous, outer), _bind_span(previous, inner))
        case s.Head(scope, rejoins):
            return s.Head(_bind_span(previous, scope), rejoins)
        case s.Tail(s.Point(direction, scope), include_final_punctuation):
            return s.Tail(s.Point(direction, _bind_span(previous, scope)), include_final_punctuation)
        case _:
            return span
    raise _ReferenceError("Référence sans antécédent.")


def _retarget(selection: s.Span, scope: s.Span) -> s.Span:
    match selection:
        case s.Within(outer, s.Sentence()) if _sentence(scope) is not None and _paragraph(outer) is not None:
            return scope
        case s.Within(outer, inner):
            return s.Within(_retarget(outer, scope), inner)
        case s.Each(outer, inner):
            return s.Each(_retarget(outer, scope), inner)
        case s.Head(outer, rejoins):
            return s.Head(_retarget(outer, scope), rejoins)
        case s.Tail(s.Point(direction, outer), include_final_punctuation):
            return s.Tail(s.Point(direction, _retarget(outer, scope)), include_final_punctuation)
        case s.Paragraph() | s.CurrentArticle():
            return scope
        case _:
            raise _ReferenceError("Portée de l’instruction répétée introuvable.")


def _nearest(span: s.Span, occurrence: s.OccurrenceMode) -> s.Span:
    match span:
        case s.Words(text, _):
            return s.Words(text, occurrence)
        case s.Within(outer, inner):
            return s.Within(outer, _nearest(inner, occurrence))
        case s.Each(outer, inner):
            return s.Each(outer, _nearest(inner, occurrence))
        case _:
            return span


def _repeat(previous: Sequence[BoundClause], target: s.Scope) -> BoundAction:
    if not previous:
        raise _ReferenceError("Référence sans antécédent.")
    first, *rest = previous[-1].actions
    if any(other.operation != first.operation for other in rest):
        raise _ReferenceError("La référence a plusieurs antécédents.")
    scope = _bind_span(previous, target.span)
    many = isinstance(scope, s.Paragraph) and isinstance(scope.number, (s.ParagraphRange, s.ParagraphGroup))
    inner = s.ARTICLE if many else scope
    operation = first.operation
    if isinstance(operation, Insertion) and target.side is not None:
        direction = s.Direction.BEFORE if target.side is s.Side.BEGINNING else s.Direction.AFTER
        selection = inner
        operation = Insertion(direction, operation.content)
    else:
        selection = _retarget(first.selection, inner)
        if target.side is not None:
            mode = s.OccurrenceMode.NEAR_START if target.side is s.Side.BEGINNING else s.OccurrenceMode.NEAR_END
            selection = _nearest(selection, mode)
    return BoundAction(s.Each(scope, selection) if many else selection, operation)


def bind(document: s.Document) -> tuple[BoundClause, ...]:
    clauses: list[BoundClause] = []
    for clause in document:
        actions: tuple[BoundAction, ...]
        try:
            match clause.action:
                case s.Delete(selection):
                    actions = (BoundAction(_bind_span(clauses, selection), Deletion.DELETE),)
                case s.Replace(selection, content):
                    selection = _bind_span(clauses, selection)
                    if isinstance(selection, s.Tail) and isinstance(content, s.Text):
                        past = len(content.text)
                        includes_punctuation = before_final_punctuation(content.text, Range(0, past)) < past
                        selection = s.Tail(selection.point, include_final_punctuation=includes_punctuation)
                    actions = (BoundAction(selection, Replacement(content)),)
                case s.Insert(s.Point(direction, selection), content):
                    actions = (BoundAction(_bind_span(clauses, selection), Insertion(direction, content)),)
                case s.Repeat(scopes):
                    actions = tuple(_repeat(clauses, scope) for scope in scopes)
                    if not actions:
                        raise _ReferenceError("Instruction répétée sans cible.")
            clauses.append(BoundClause(clause.lines, actions))
        except _ReferenceError as error:
            raise BindError(clause.lines, str(error)) from error
    return tuple(clauses)
