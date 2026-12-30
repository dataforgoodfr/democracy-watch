"""Analyse syntaxique d'un dispositif selon la grammaire des amendements."""

from functools import lru_cache
from importlib.resources import files
import re
from typing import cast

from lark import Lark, Token, Transformer, Tree, UnexpectedInput, v_args
from lark.exceptions import UnexpectedCharacters, UnexpectedEOF, VisitError
from lark.tree import Meta
from lark.visitors import CollapseAmbiguities

from . import numbers, syntax as s


class ParseError(Exception):
    def __init__(self, line: int) -> None:
        super().__init__(f"Unrecognised instruction on line {line}.")
        self.line = line


class _Rejected(Exception):
    """Une lecture complète qui enfreint une contrainte de la grammaire."""

    def __init__(self, position: int | None = None, *, after_action: bool = False) -> None:
        self.position = position
        self.after_action = after_action


class _RejectedParagraphs(_Rejected):
    """Une suite d'alinéas ne peut pas se poursuivre au-delà de la partie numérotée suivante."""


_TRIM = " \t\r\n\f"
_REST_UNCHANGED = re.compile(r"[ ]*(?:\.\.\.|…)?[ ]*\(le reste sans changement\)[ .]*$")
_PART_OPENING = re.compile(r"(?m)^[ \t]*[IVX]+[ \t]*\.?[ \t]*[–—-]")
_IMPLICIT = s.Paragraph(s.RelativeParagraph.IMPLICIT)
_SAME = s.Paragraph(s.RelativeParagraph.SAME)
_LAST = s.Paragraph(s.RelativeParagraph.LAST)


def _nonempty(text: str) -> str:
    text = text.strip(_TRIM)
    if not text:
        raise _Rejected()
    return text


def _count(token: Token) -> int:
    value = numbers.spelled_count(str(token))
    if value is None:
        raise _Rejected()
    return value


def _number(token: Token) -> int:
    value = numbers.bounded_number(token)
    if value is None:
        raise _Rejected()
    return value


def _after(span: s.Span) -> s.Point:
    return s.Point(s.Direction.AFTER, span)


@v_args(inline=True)
class _Instructions(Transformer[Token, s.Document]):
    def __init__(self, source: str, *, check_counts: bool = True) -> None:
        super().__init__()
        self.source = source
        self.check_counts = check_counts

    # Document et lignes des instructions

    def start(self, *clauses: s.Clause) -> s.Document:
        return clauses

    @v_args(meta=True, inline=True)
    def located_action(self, meta: Meta, action: s.Action) -> s.Clause:
        return s.Clause((meta.line, meta.end_line), action)

    # Références aux articles, alinéas et phrases

    def current_article(self) -> s.CurrentArticle:
        return s.ARTICLE

    def article_rewrite(self, number: Token | None = None) -> s.CurrentArticle:
        if number is not None:
            _number(number)
        return s.ARTICLE

    def single_paragraph(self, number: Token) -> s.Paragraph:
        return s.Paragraph(s.Single(_number(number)))

    def single_first(self) -> s.Paragraph:
        return s.Paragraph(s.Single(1))

    def same(self) -> s.Paragraph:
        return _SAME

    def ordinal_paragraph(self, word: Token) -> s.Paragraph:
        number = numbers.paragraph_ordinal(word)
        return _LAST if number == numbers.LAST else s.Paragraph(s.Single(number))

    def paragraph_range(self, first: Token, last: Token) -> s.Paragraph:
        start, end = _number(first), _number(last)
        if start > end:
            raise _Rejected()
        return s.Paragraph(s.ParagraphRange(start, end))

    def paragraph_group(self, *tokens: Token) -> s.Paragraph:
        numbers = tuple(map(_number, tokens))
        if len(set(numbers)) != len(numbers):
            raise _Rejected()
        return s.Paragraph(s.ParagraphGroup(numbers))

    def first_paragraphs(self, count: Token) -> s.Paragraph:
        return s.Paragraph(s.ParagraphRange(1, _count(count)))

    def ordinal(self, word: Token) -> int:
        return numbers.sentence_ordinal(word)

    def penultimate(self) -> int:
        return numbers.PENULTIMATE

    def sentence(self, number: int, paragraph: s.Paragraph) -> s.Within:
        return s.Within(paragraph, s.Sentence(number))

    def same_paragraph_sentence(self, number: int, paragraph: s.Paragraph = _SAME) -> s.Within:
        return self.sentence(number, paragraph)

    def same_sentence(self, paragraph: s.Paragraph = _SAME) -> s.Within:
        return s.Within(paragraph, s.SameSentence())

    def unique_sentence(self, paragraph: s.Paragraph) -> s.Within:
        return self.sentence(1, paragraph)

    def paragraph_end(self) -> s.Paragraph:
        return _IMPLICIT

    def sentence_end(self, number: int) -> s.Within:
        return self.sentence(number, _IMPLICIT)

    # Portées, occurrences et points d'insertion

    def beginning(self) -> s.Side:
        return s.Side.BEGINNING

    def ending(self) -> s.Side:
        return s.Side.ENDING

    def whole(self, span: s.Span) -> s.Scope:
        return s.Scope(span)

    def each_scope(self, span: s.Span) -> s.Scope:
        return self.whole(s.Each(span, s.ARTICLE))

    def end_scope(self, span: s.Span) -> s.Scope:
        return s.Scope(span, s.Side.ENDING)

    def start_scope(self, span: s.Span) -> s.Scope:
        return s.Scope(span, s.Side.BEGINNING)

    def implicit_sentence(self, number: int) -> s.Scope:
        return self.whole(self.sentence(number, _IMPLICIT))

    def implicit_end(self) -> s.Scope:
        return self.end_scope(_IMPLICIT)

    def implicit_start(self) -> s.Scope:
        return self.start_scope(_IMPLICIT)

    def unique(self) -> s.Occurrence:
        return s.OccurrenceMode.UNIQUE

    def nth(self, number: int) -> s.Nth:
        return s.Nth(number)

    def expect(self, count: Token) -> s.Expect:
        return s.Expect(_count(count))

    def point(self, side: s.Side, span: s.Span) -> s.Point:
        return s.Point(s.Direction.BEFORE if side is s.Side.BEGINNING else s.Direction.AFTER, span)

    def after(self, span: s.Span) -> s.Point:
        return _after(span)

    def article_start(self) -> s.Point:
        return s.Point(s.Direction.BEFORE, s.Paragraph(s.Single(1)))

    def article_end(self) -> s.Point:
        return _after(s.ARTICLE)

    def after_scope(self, scope: s.Scope) -> s.Point:
        return _after(scope.span)

    def after_sentence(self, scope: s.Scope, number: int) -> s.Point:
        return _after(s.Within(scope.span, s.Sentence(number)))

    def after_last_paragraph(self) -> s.Point:
        return _after(_LAST)

    def cited_point(self, scope: s.Scope, side: s.Side, occurrence: s.Occurrence, quote: str) -> s.Point:
        return self.point(side, self.cited_words(scope, occurrence, quote))

    def after_implicit_anchor(self, anchor: s.Words) -> s.Point:
        return _after(s.Within(_IMPLICIT, anchor))

    def cited_words(self, scope: s.Scope, occurrence: s.Occurrence, quote: str) -> s.Within | s.Each:
        if occurrence is s.OccurrenceMode.UNIQUE:
            if scope.side is s.Side.BEGINNING:
                occurrence = s.OccurrenceMode.NEAR_START
            elif scope.side is s.Side.ENDING:
                occurrence = s.OccurrenceMode.NEAR_END
        words = s.Words(quote, occurrence)
        if isinstance(scope.span, s.Each) and scope.span.inner == s.ARTICLE:
            return s.Each(scope.span.outer, words)
        return s.Within(scope.span, words)

    def implicit_words(self, occurrence: s.Occurrence, quote: str) -> s.Within:
        return s.Within(_IMPLICIT, s.Words(quote, occurrence))

    def leading_anchor(self, occurrence: s.Occurrence, text: str) -> s.Words:
        return s.Words(text, occurrence)

    def tail(self, anchor: s.Span, span: s.Span) -> s.Tail:
        return s.Tail(_after(s.Within(span, anchor)))

    def located_tail(self, scope: s.Scope, anchor: s.Words, span: s.Span) -> s.Tail:
        """« À la première phrase de l'alinéa 17, après le mot : « peut », rédiger ainsi la
        fin de l'alinéa : » : l'ancre est cherchée dans le lieu, dont l'alinéa est celui
        que désigne une fin sans numéro (`resolve.article` vérifie que l'ancre est dans
        la fin)."""
        match scope:
            case s.Scope((s.Paragraph() as paragraph) | s.Within(s.Paragraph() as paragraph, s.Sentence()), None):
                pass
            case _:
                raise _Rejected()
        match span:
            case s.Paragraph(s.RelativeParagraph.IMPLICIT):
                span = paragraph
            case s.Within(s.Paragraph(s.RelativeParagraph.IMPLICIT), inner):
                span = s.Within(paragraph, inner)
        return self.tail(s.Within(scope.span, anchor), span)

    # Citations et texte nouveau

    @v_args(meta=True, inline=True)
    def quoted(self, meta: Meta, *parts: object) -> str:
        return self.source[meta.start_pos + 1:meta.end_pos - 1]

    @v_args(meta=True, inline=True)
    def shared_inner(self, meta: Meta, *parts: object) -> None:
        if self.source[meta.start_pos - 1] == "\n":
            raise _Rejected(meta.end_pos, after_action=True)

    @v_args(meta=True, inline=True)
    def shared_quote(self, meta: Meta, *parts: object) -> str:
        return self.source[meta.start_pos + 1:meta.end_pos]

    def citation(self, text: str) -> str:
        return _nonempty(text.replace("\n", " "))

    @v_args(meta=True, inline=True)
    def inserted_paragraphs(self, meta: Meta, *lines: Token) -> s.Paragraphs:
        bodies = [line[1:] for line in lines]
        last = bodies[-1].rstrip(" .;")
        if not last.endswith("»"):
            raise _RejectedParagraphs(meta.end_pos)
        body = last[:-1]
        bodies[-1] = last if body.count("«") > body.count("»") else body
        try:
            return s.Paragraphs(tuple(map(_nonempty, bodies)))
        except _Rejected as error:
            raise _RejectedParagraphs(meta.end_pos) from error

    @v_args(meta=True, inline=True)
    def counted_paragraphs(self, meta: Meta, count: Token, content: s.Paragraphs) -> s.Paragraphs:
        if self.check_counts and len(content.paragraphs) != _count(count):
            raise _RejectedParagraphs(meta.end_pos)
        return content

    def text_content(self, text: str) -> s.Text:
        return s.Text(text)

    def sentence_content(self, text: str) -> s.Sentences:
        return s.Sentences(text)

    @v_args(meta=True, inline=True)
    def new_head_content(self, meta: Meta, text: str) -> s.Text:
        match = _REST_UNCHANGED.search(text)
        if match is None:
            raise _Rejected(meta.end_pos, after_action=True)
        return s.Text(_nonempty(text[:match.start()]))

    # Construction des instructions

    def delete(self, selection: s.Span) -> s.Delete:
        return s.Delete(selection)

    def insert(self, point: s.Point, content: s.Content) -> s.Insert:
        return s.Insert(point, content)

    @v_args(meta=True, inline=True)
    def insert_in_scope(self, meta: Meta, scope: s.Scope, content: s.Content) -> s.Insert:
        if scope.side is None:
            raise _Rejected(meta.end_pos, after_action=True)
        return s.Insert(self.point(scope.side, scope.span), content)

    def replace(self, selection: s.Span, content: s.Content) -> s.Replace:
        return s.Replace(selection, content)

    def replace_head(self, selection: s.Span, content: s.Text) -> s.Replace:
        return s.Replace(s.Head(selection, content.text), content)

    def repeat(self, *scopes: s.Scope) -> s.Repeat:
        return s.Repeat(scopes)


# Analyse et diagnostics

@lru_cache(maxsize=1)
def _grammar() -> Lark:
    source = files(__package__).joinpath("grammar.lark").read_text(encoding="utf-8")
    return Lark(source, parser="earley", lexer="dynamic", ambiguity="explicit",
                propagate_positions=True, maybe_placeholders=False)


def _failure_line(text: str, position: int, *, after_action: bool = False) -> int:
    while position < len(text) and text[position] in " \t\r\n":
        position += 1
    if after_action and position == len(text) and text:
        # Une instruction incomplète est signalée à la ligne qui suit la fin du dispositif.
        return text.rstrip(" \t\r\n").count("\n") + 2
    return text.count("\n", 0, position) + 1


def _readings(
    tree: Tree[Token], text: str, end: int, *, paragraph_failures_only: bool = False, check_counts: bool = True,
) -> tuple[list[s.Document], list[int]]:
    # La grammaire a des contraintes contextuelles, par exemple un compte d'alinéas annoncé. Une
    # autre lecture complète peut les respecter.
    alternatives = cast("list[Tree[Token]]", CollapseAmbiguities().transform(tree))
    readings = []
    rejected_at = []
    for alternative in alternatives:
        try:
            readings.append(_Instructions(text, check_counts=check_counts).transform(alternative))
        except VisitError as error:
            if not isinstance(error.orig_exc, _Rejected):
                raise
            if paragraph_failures_only and not isinstance(error.orig_exc, _RejectedParagraphs):
                continue
            position = error.orig_exc.position
            rejected_at.append(_failure_line(text, end if position is None else position,
                                             after_action=error.orig_exc.after_action))
    return readings, rejected_at


def _syntax_failure_line(error: UnexpectedInput, text: str) -> int:
    if isinstance(error, UnexpectedEOF):
        return _failure_line(text, len(text), after_action="QUOTED_TEXT" not in error.expected)
    if isinstance(error, UnexpectedCharacters) and "INSERTED_LINE" in error.allowed:
        if text[error.pos_in_stream:] == "«":
            return _failure_line(text, len(text), after_action=True)
    return error.line


def _first_rejected_part(text: str, syntax_error: int) -> int:
    """Signaler une partie mal formée antérieure quand une partie ultérieure bloque l'arbre
    d'analyse."""
    starts = list(_PART_OPENING.finditer(text))
    if not starts or text[:starts[0].start()].strip(_TRIM):
        return syntax_error
    for boundary in starts[1:]:
        if text.count("\n", 0, boundary.start()) + 1 > syntax_error:
            break
        prefix = text[:boundary.start()].rstrip(_TRIM)
        try:
            tree = _grammar().parse(prefix)
        except UnexpectedInput:
            # Une ligne numérotée peut aussi être à l'intérieur d'une citation sur plusieurs lignes.
            continue
        readings, rejected = _readings(tree, text, len(prefix), paragraph_failures_only=True)
        if not readings and rejected:
            return min(syntax_error, max(rejected))
    return syntax_error


def parse(text: str, *, check_counts: bool = True) -> s.Document:
    """Analyser un amendement exactement tel qu'écrit, avec les lignes de chaque instruction.

    *check_counts* : vérifier le nombre d'alinéas annoncé (« les trois alinéas
    suivants »). Ce compte vaut pour le dispositif tel qu'écrit. On ne le
    vérifie plus une fois que des sous-amendements l'ont modifié."""
    text = text.removesuffix("\n")
    try:
        tree = _grammar().parse(text)
    except UnexpectedInput as error:
        raise ParseError(_first_rejected_part(text, _syntax_failure_line(error, text))) from None
    readings, rejected_at = _readings(tree, text, len(text), check_counts=check_counts)
    if not readings:
        raise ParseError(max(rejected_at, default=text.count("\n") + 1))
    return max(readings, key=len)
