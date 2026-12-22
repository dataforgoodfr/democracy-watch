"""Syntaxe et instructions liées, lisibles et situées dans la source."""

from . import bind, syntax as s


def _paragraph(number: s.ParagraphNumber) -> str:
    match number:
        case s.Single(n):
            return f"Single {n}"
        case s.ParagraphRange(first, last):
            return f"Range ({first}, {last})"
        case s.ParagraphGroup(numbers):
            return "Group [" + "; ".join(map(str, numbers)) + "]"
        case s.RelativeParagraph() as relative:
            return relative.name.title()


def _occurrence(mode: s.Occurrence) -> str:
    match mode:
        case s.Nth(number):
            return f"Nth {number}"
        case s.Expect(count):
            return f"Expect {count}"
        case s.OccurrenceMode() as occurrence:
            return occurrence.name.title().replace("_", "")


def _line(level: int, text: str) -> str:
    return "  " * level + text


def _span(span: s.Span, level: int) -> list[str]:
    match span:
        case s.CurrentArticle():
            return [_line(level, "CurrentArticle")]
        case s.Paragraph(number):
            return [_line(level, f"Par ({_paragraph(number)})")]
        case s.Sentence(number):
            return [_line(level, f"Sentence {number}")]
        case s.SameSentence():
            return [_line(level, "SameSentence")]
        case s.Words(words, occurrence):
            return [_line(level, f'Words ("{words}", {_occurrence(occurrence)})')]
        case s.Within(outer, inner) | s.Each(outer, inner):
            label = "Each" if isinstance(span, s.Each) else "In"
            return [_line(level, label), *_span(outer, level + 1), *_span(inner, level + 1)]
        case s.Head(scope, rejoins):
            return [_line(level, f'Head (rejoins = "{rejoins}")'), *_span(scope, level + 1)]
        case s.Tail(point):
            return [_line(level, "Tail"), *_point(point, level + 1)]


def _point(point: s.Point, level: int) -> list[str]:
    return [_line(level, point.direction.name.title()), *_span(point.span, level + 1)]


def _content(content: s.Content) -> str:
    match content:
        case s.Text(text):
            return f'Text "{text}"'
        case s.Sentences(text):
            return f'Sentences "{text}"'
        case s.Paragraphs(paragraphs):
            return "Paragraphs [" + "; ".join(f'"{p}"' for p in paragraphs) + "]"


def _scope(scope: s.Scope, level: int) -> list[str]:
    if scope.side is None:
        return _span(scope.span, level)
    return [_line(level, scope.side.name.title()), *_span(scope.span, level + 1)]


def _action(action: s.Action, level: int) -> list[str]:
    match action:
        case s.Delete(selection):
            return [_line(level, "Delete"), *_span(selection, level + 1)]
        case s.Replace(selection, content):
            return [_line(level, f"Replace {_content(content)}"), *_span(selection, level + 1)]
        case s.Insert(point, content):
            return [_line(level, f"Insert {_content(content)}"), *_point(point, level + 1)]
        case s.Repeat(scopes):
            return [_line(level, "Repeat"), *(line for scope in scopes for line in _scope(scope, level + 1))]


def format_document(document: s.Document) -> str:
    return "\n".join(line for clause in document
                     for line in [f"clause ({clause.lines[0]}–{clause.lines[1]})", *_action(clause.action, 1)])


def format_bound(clauses: tuple[bind.BoundClause, ...]) -> tuple[str, ...]:
    edits = []
    for clause in clauses:
        for bound in clause.actions:
            match bound.operation:
                case bind.Deletion.DELETE:
                    action: s.Action = s.Delete(bound.selection)
                case bind.Replacement(content):
                    action = s.Replace(bound.selection, content)
                case bind.Insertion(direction, content):
                    action = s.Insert(s.Point(direction, bound.selection), content)
            first, last = clause.lines
            edits.append("\n".join([f"edit ({first}–{last})", *_action(action, 1)]))
    return tuple(edits)
