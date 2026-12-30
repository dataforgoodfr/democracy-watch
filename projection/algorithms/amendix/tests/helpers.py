"""Outils communs aux tests : appliquer des instructions à un article, vérifier son texte et son
diff."""

from collections.abc import Iterable

import pytest

from projection.algorithms.amendix.fragments import Deleted, Fragment, Kept, Written
from projection.algorithms.amendix import pipeline
from projection.algorithms.amendix.apply import projection
from projection.algorithms.amendix.apply.projection import Projection
from projection.algorithms.amendix.resolve.article import index_article
from projection.algorithms.amendix.parse.grammar import parse
from projection.algorithms.amendix.pipeline import Amendment, Failed, Projected, project


def project_all(article: str, *instructions: str) -> Projected:
    """L'article après les amendements « 1 », « 2 »…, qui doivent tous s'appliquer."""
    amendments = [Amendment(str(i), text) for i, text in enumerate(instructions, 1)]
    result = project(article, amendments)
    for outcome in result.outcomes:
        if isinstance(outcome.status, Failed):
            pytest.fail(f"Amendment {outcome.amendment_id} failed with {outcome.status.error}")
    return result


def start(text: str) -> Projection:
    return projection.start(index_article(text))


def apply(state: Projection, name: str, instruction: str) -> Projection:
    return pipeline.apply(state, parse(instruction), amendment_id=name)


def check_text(state: Projection, expected: str) -> None:
    assert projection.render_text(state) == expected


def show_diff(diff: Iterable[Iterable[Fragment]]) -> list[str]:
    """Une ligne par alinéa : le texte gardé tel quel, les modifications en « [+1:…] » et « [-1:…] »."""
    def show(fragment: Fragment) -> str:
        if isinstance(fragment, Kept):
            return fragment.text
        sign = "+" if isinstance(fragment, Written) else "-"
        return f"[{sign}{fragment.by.amendment_id}:{fragment.text}]"

    return ["".join(map(show, line)) for line in diff]


def check_diff(state: Projection, expected: list[str]) -> None:
    diff = projection.diff(state)
    assert show_diff(diff) == expected
    visible = ["".join(f.text for f in line if not isinstance(f, Deleted))
               for line in diff if any(not isinstance(f, Deleted) for f in line)]
    check_text(state, "\n".join(visible))
