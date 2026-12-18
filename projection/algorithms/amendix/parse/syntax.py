"""L'arbre des instructions. La liaison rend explicites les références contextuelles."""

from dataclasses import dataclass
from enum import Enum, auto


@dataclass(frozen=True)
class Single:
    number: int


@dataclass(frozen=True)
class ParagraphRange:
    first: int
    last: int


@dataclass(frozen=True)
class ParagraphGroup:
    numbers: tuple[int, ...]


class RelativeParagraph(Enum):
    SAME = auto()
    IMPLICIT = auto()
    LAST = auto()


ParagraphNumber = Single | ParagraphRange | ParagraphGroup | RelativeParagraph


class OccurrenceMode(Enum):
    UNIQUE = auto()
    NEAR_START = auto()
    NEAR_END = auto()


@dataclass(frozen=True)
class Nth:
    number: int


@dataclass(frozen=True)
class Expect:
    count: int


Occurrence = OccurrenceMode | Nth | Expect


@dataclass(frozen=True)
class CurrentArticle:
    pass


@dataclass(frozen=True)
class Paragraph:
    number: ParagraphNumber


@dataclass(frozen=True)
class Sentence:
    number: int


@dataclass(frozen=True)
class SameSentence:
    pass


@dataclass(frozen=True)
class Words:
    text: str
    occurrence: Occurrence = OccurrenceMode.UNIQUE


@dataclass(frozen=True)
class Within:
    outer: Span
    inner: Span


@dataclass(frozen=True)
class Each:
    outer: Span
    inner: Span


@dataclass(frozen=True)
class Head:
    scope: Span
    rejoins: str


@dataclass(frozen=True)
class Tail:
    point: Point
    include_final_punctuation: bool = False


Span = CurrentArticle | Paragraph | Sentence | SameSentence | Words | Within | Each | Head | Tail


class Direction(Enum):
    BEFORE = auto()
    AFTER = auto()


@dataclass(frozen=True)
class Point:
    direction: Direction
    span: Span


@dataclass(frozen=True)
class Text:
    text: str


@dataclass(frozen=True)
class Sentences:
    text: str


@dataclass(frozen=True)
class Paragraphs:
    paragraphs: tuple[str, ...]


Content = Text | Sentences | Paragraphs


class Side(Enum):
    BEGINNING = auto()
    ENDING = auto()


@dataclass(frozen=True)
class Scope:
    span: Span
    side: Side | None = None


@dataclass(frozen=True)
class Insert:
    at: Point
    content: Content


@dataclass(frozen=True)
class Replace:
    selection: Span
    content: Content


@dataclass(frozen=True)
class Delete:
    selection: Span


@dataclass(frozen=True)
class Repeat:
    scopes: tuple[Scope, ...]


Action = Insert | Replace | Delete | Repeat


@dataclass(frozen=True)
class Clause:
    """Une instruction et ses bornes de ligne inclusives, numérotées à partir de 1."""

    lines: tuple[int, int]
    action: Action


Document = tuple[Clause, ...]
ARTICLE = CurrentArticle()
