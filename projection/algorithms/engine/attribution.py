"""Qui a écrit et qui a retiré chaque mot d'un article, à partir de ses états successifs."""

from collections.abc import Iterable
from dataclasses import dataclass, replace
from difflib import SequenceMatcher
from itertools import groupby

from projection.algorithms.engine.domain import Article, tokens


@dataclass(frozen=True)
class Span:
    """Des mots de même origine ; None : le texte initial, ou jamais retirés."""

    text: str
    added_by: str | None = None
    removed_by: str | None = None


def rewrite_spans(spans: list[Span], new: str | None, uid: str) -> list[Span]:
    """Les mots d'une ligne après que `uid` l'a réécrite en `new`."""
    live = [index for index, span in enumerate(spans) if span.removed_by is None]
    words = tokens(new)
    matcher = SequenceMatcher(None, [spans[i].text for i in live], words, autojunk=False)

    result = list(spans)
    # De la fin vers le début : les positions restantes ne bougent pas.
    for tag, i, j, k, m in reversed(matcher.get_opcodes()):
        if tag == "equal":
            continue
        point = live[j - 1] + 1 if j else 0
        result[point:point] = [Span(word, uid) for word in words[k:m]]
        for index in live[i:j]:
            result[index] = replace(result[index], removed_by=uid)

    return result


def blame(initial: Article, history: Iterable[tuple[str, Article]]) -> tuple[tuple[Span, ...], ...]:
    """L'article ligne à ligne, mots retirés compris, après les états de `history`."""
    lines = {line.key: [Span(word) for word in tokens(line.text)] for line in initial}
    texts = {line.key: line.text for line in initial}
    order = initial

    for uid, order in history:
        for line in order:
            if line.key not in texts or texts[line.key] != line.text:
                lines[line.key] = rewrite_spans(lines.get(line.key, []), line.text, uid)
                texts[line.key] = line.text

    return tuple(
        tuple(
            Span("".join(span.text for span in group), *origin)
            for origin, group in groupby(lines[line.key], lambda s: (s.added_by, s.removed_by))
        )
        for line in order
        if lines[line.key]
    )
