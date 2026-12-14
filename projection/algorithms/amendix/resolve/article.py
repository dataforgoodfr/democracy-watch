"""Indexer une fois l'article d'origine, et résoudre chaque sélecteur dans cet index."""

from dataclasses import dataclass

from ..parse import bind, syntax as s
from . import sentences as _sentences
from ..layout import ParagraphMarks, Range, SPACES, before_final_punctuation, read_paragraph_marks, word_character


@dataclass(frozen=True)
class SentenceId:
    paragraph: int
    sentence: int


@dataclass(frozen=True)
class ParagraphId:
    number: int


Unit = s.CurrentArticle | ParagraphId | SentenceId


@dataclass(frozen=True)
class Whole:
    unit: Unit


@dataclass(frozen=True)
class ParagraphSpan:
    """Une plage inclusive de numéros d'alinéa, résolue dans l'article d'origine."""
    first: int
    last: int


@dataclass(frozen=True)
class Wording:
    span: Range


@dataclass(frozen=True)
class Prefix:
    span: Range


@dataclass(frozen=True)
class Suffix:
    span: Range


Address = Whole | ParagraphSpan | Wording | Prefix | Suffix


@dataclass(frozen=True)
class Paragraph:
    span: Range
    marks: ParagraphMarks
    sentences: tuple[Range, ...]

    @property
    def content(self) -> Range:
        return self.marks.content


@dataclass(frozen=True)
class Article:
    text: str
    paragraphs: tuple[Paragraph, ...]

    def range_of(self, address: Address) -> Range:
        match address:
            case Whole(s.CurrentArticle()):
                return Range(0, len(self.text))
            case Whole(ParagraphId(number)):
                return self.paragraphs[number - 1].span
            case Whole(SentenceId(paragraph, sentence)):
                return self.paragraphs[paragraph - 1].sentences[sentence - 1]
            case ParagraphSpan(first, last):
                return Range(self.paragraphs[first - 1].span.first, self.paragraphs[last - 1].span.past)
            case Wording(span) | Prefix(span) | Suffix(span):
                return span
        raise AssertionError(f"Unknown address: {address!r}")

    def content_of(self, address: Address) -> Range:
        """La plage d'une adresse, sans les marques de structure à ses bords."""
        match address:
            case Whole(ParagraphId(number)):
                return self.paragraphs[number - 1].content
            case Whole(s.CurrentArticle()) if self.paragraphs:
                return Range(self.paragraphs[0].content.first, self.paragraphs[-1].content.past)
            case ParagraphSpan(first, last):
                return Range(self.paragraphs[first - 1].content.first, self.paragraphs[last - 1].content.past)
        return self.range_of(address)


def index_article(text: str) -> Article:
    start = 0
    paragraphs = []
    # Un saut de ligne final termine le dernier alinéa sans en créer un vide.
    parts = text.split("\n")
    if parts[-1] == "":
        parts.pop()
    for part in parts:
        end = start + len(part)
        span = Range(start, end)
        marks = read_paragraph_marks(text, span)
        paragraphs.append(Paragraph(span, marks, _sentences.split(text, marks.content)))
        start = end + 1
    return Article(text, tuple(paragraphs))


def sentences(article: Article) -> tuple[tuple[SentenceId, Range], ...]:
    return tuple((SentenceId(i, j), span) for i, paragraph in enumerate(article.paragraphs, 1)
                 for j, span in enumerate(paragraph.sentences, 1))


@dataclass(frozen=True)
class Target:
    address: Address


@dataclass(frozen=True)
class ResolvedAction:
    operation: bind.Operation
    targets: tuple[Target, ...]


class ResolutionError(Exception):
    pass


class UnsupportedSpan(ResolutionError):
    def __init__(self, span: s.Span) -> None:
        self.span = span
        super().__init__("unsupported span")


class MissingTarget(ResolutionError):
    def __init__(self, span: s.Span) -> None:
        self.span = span
        super().__init__("missing target")


class WrongOccurrenceCount(ResolutionError):
    def __init__(self, expected: int, found: int) -> None:
        self.expected = expected
        self.found = found
        super().__init__(f"expected {expected}, found {found}")


def _occurrences(text: str, scope: Range, literal: str) -> list[Range]:
    if not literal:
        return []
    starts_word, ends_word = word_character(literal[0]), word_character(literal[-1])
    matches: list[Range] = []
    start = scope.first

    def joined(character: str) -> bool:
        return character == "-" or word_character(character)

    while (first := text.find(literal, start, scope.past)) >= 0:
        past = first + len(literal)
        if ((not starts_word or first == 0 or not joined(text[first - 1]))
                and (not ends_word or past == len(text) or not joined(text[past]))):
            matches.append(Range(first, past))
            start = past
        else:
            start = first + 1
    return matches


def _index(length: int, number: int, span: s.Span) -> int:
    index = length + number if number < 0 else number - 1
    if not 0 <= index < length:
        raise MissingTarget(span)
    return index


def _wording(span: s.Words, matches: list[Range]) -> list[Address]:
    if not matches:
        raise MissingTarget(span)
    match span.occurrence:
        case s.OccurrenceMode.NEAR_START:
            return [Wording(matches[0])]
        case s.OccurrenceMode.NEAR_END:
            return [Wording(matches[-1])]
        case s.Nth(number):
            return [Wording(matches[_index(len(matches), number, span)])]
        case s.Expect(count):
            expected = count
        case s.OccurrenceMode.UNIQUE:
            expected = 1
    if len(matches) != expected:
        raise WrongOccurrenceCount(expected, len(matches))
    return [Wording(r) for r in matches]


def _prefix(article: Article, scope: Address, head: s.Head) -> Prefix:
    selection = article.range_of(scope)
    if not head.rejoins.startswith("«"):
        selection = article.content_of(scope)
    for i, character in enumerate(head.rejoins):
        if i and (head.rejoins[i - 1] not in SPACES or character in SPACES):
            continue
        matches = _occurrences(article.text, selection, head.rejoins[i:])
        if len(matches) > 1:
            raise WrongOccurrenceCount(1, len(matches))
        if matches:
            return Prefix(Range(selection.first, matches[0].past))
    raise MissingTarget(head)


def _suffixes(article: Article, scopes: list[Address], tail: s.Tail) -> list[Address]:
    point = tail.point
    if point.direction is not s.Direction.AFTER or not isinstance(point.span, s.Within):
        raise UnsupportedSpan(tail)
    scope, anchor = point.span.outer, point.span.inner
    suffixes: list[Address] = []
    for address in _select(article, scopes, scope):
        if address == Whole(s.ARTICLE) and len(article.paragraphs) > 1:
            # « la fin de l'alinéa » sans alinéa auquel la rattacher.
            raise MissingTarget(tail)
        content = article.content_of(address)
        past = content.past if tail.include_final_punctuation else before_final_punctuation(article.text, content)
        for anchor_address in _select(article, [address], anchor):
            found = article.range_of(anchor_address)
            # Un lieu peut nommer l'alinéa de l'ancre à part de celui de la fin.
            if found.first < content.first or found.past > past:
                raise MissingTarget(tail)
            suffixes.append(Suffix(Range(found.past, past)))
    return suffixes


def _paragraph_numbers(article: Article, address: Address) -> range | tuple[int, ...]:
    match address:
        case Whole(s.CurrentArticle()):
            return range(1, len(article.paragraphs) + 1)
        case Whole(ParagraphId(number) | SentenceId(number, _)):
            return (number,)
        case ParagraphSpan(first, last):
            return range(first, last + 1)
        case _:
            return ()


def _paragraph_selection(article: Article, span: s.Paragraph) -> list[Address]:
    length = len(article.paragraphs)
    numbers: tuple[int, ...]
    match span.number:
        case s.Single(number):
            numbers = (number,)
        case s.RelativeParagraph.LAST:
            numbers = (-1,)
        case s.ParagraphRange(first, last):
            if 0 < first <= last <= length:
                return [ParagraphSpan(first, last)]
            raise MissingTarget(span)
        case s.ParagraphGroup(group):
            numbers = tuple(sorted(set(group)))
        case _:
            raise UnsupportedSpan(span)
    return [Whole(ParagraphId(_index(length, number, span) + 1)) for number in numbers]


def _select(article: Article, scopes: list[Address], span: s.Span) -> list[Address]:
    match span:
        case s.CurrentArticle():
            return scopes
        case s.Paragraph():
            return _paragraph_selection(article, span)
        case s.Sentence(number):
            numbers = [n for scope in scopes for n in _paragraph_numbers(article, scope)]
            if scopes == [Whole(s.ARTICLE)]:
                ids = [sid for sid, _ in sentences(article)]
                return [Whole(ids[_index(len(ids), number, span)])]
            return [Whole(SentenceId(n, _index(len(article.paragraphs[n - 1].sentences), number, span) + 1))
                    for n in numbers]
        case s.Words(literal, _):
            matches = [r for scope in scopes for r in _occurrences(article.text, article.range_of(scope), literal)]
            return _wording(span, matches)
        case s.Within(outer, inner):
            return _select(article, _select(article, scopes, outer), inner)
        case s.Each(outer, inner):
            addresses: list[Address] = []
            for scope in _select(article, scopes, outer):
                for number in _paragraph_numbers(article, scope):
                    addresses.extend(_select(article, [Whole(ParagraphId(number))], inner))
            return addresses
        case s.Head(scope, _):
            return [_prefix(article, address, span) for address in _select(article, scopes, scope)]
        case s.Tail():
            return _suffixes(article, scopes, span)
        case _:
            raise UnsupportedSpan(span)


def _selection_for(action: bind.BoundAction) -> s.Span:
    """Réunit en une plage les alinéas remplacés par un même texte."""
    selection = action.selection
    match selection, action.operation:
        case s.Paragraph(s.ParagraphGroup(numbers)), bind.Replacement(s.Paragraphs()):
            group = sorted(set(numbers))
            if not group:
                raise MissingTarget(selection)
            if group[-1] - group[0] + 1 != len(group):
                raise UnsupportedSpan(selection)
            return s.Paragraph(s.ParagraphRange(group[0], group[-1]))
    return selection


def resolve(article: Article, action: bind.BoundAction) -> ResolvedAction:
    addresses = _select(article, [Whole(s.ARTICLE)], _selection_for(action))
    if not addresses:
        raise MissingTarget(action.selection)
    addresses.sort(key=lambda address: article.range_of(address).first)
    return ResolvedAction(action.operation, tuple(Target(address) for address in addresses))
