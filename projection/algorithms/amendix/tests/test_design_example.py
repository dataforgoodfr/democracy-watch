"""L'exemple de bout en bout de DESIGN.md : le moteur produit bien les structures, les renvois, les
positions et le diff que le document montre."""

import ast
import re
from pathlib import Path

import pytest

from projection.algorithms.amendix.__main__ import main
from projection.algorithms.amendix.apply import projection
from projection.algorithms.amendix.parse.bind import bind
from projection.algorithms.amendix.parse.formatting import format_bound, format_document
from projection.algorithms.amendix.parse.repair import read_dispositif
from projection.algorithms.amendix.pipeline import Amendment, Applied, amend, project
from projection.algorithms.amendix.resolve.article import index_article
from projection.algorithms.amendix.tests.helpers import show_diff

DESIGN = Path(__file__).parents[1] / "DESIGN.md"

ARTICLE = """\
L'article 5 est ainsi rédigé :
« Le dossier est clos. Le juge fixe un délai.
« Le délai est public. »"""

A = """\
I. – Supprimer la première phrase de l'alinéa 2.
II. – En conséquence, au même alinéa, après le mot : « juge », insérer les mots : « , saisi dans le délai légal, »."""

B = """\
I. – À la seconde phrase de l'alinéa 2, substituer au mot : « délai » le mot : « terme ».
II. – En conséquence, procéder à la même substitution à la première phrase de l'alinéa 3."""

AMENDMENTS = [Amendment("A", A), Amendment("B", B)]

DIFF = """\
L'article 5 est ainsi rédigé :
« [-A:Le dossier est clos. ]Le juge[+A:, saisi dans le délai légal,] fixe un [-B:délai][+B:terme].
« Le [-B:délai][+B:terme] est public. »"""


def check_shown(block: str) -> None:
    """Le document contient ce bloc, tel quel et en entier."""
    assert f"```\n{block}\n```" in DESIGN.read_text(encoding="utf-8")


def check_dumped(value: object) -> None:
    """Un bloc Python du document est le repr de cette valeur, à la mise en page près."""
    # Un membre d'énumération s'affiche <Anchor.AFTER_WORDS: 0>, qui n'est pas du Python.
    expected = re.sub(r"<(\w+\.\w+): \d+>", r"\1", repr(value))
    blocks = re.findall(r"^```python\n(.*?)^```$", DESIGN.read_text(encoding="utf-8"), re.DOTALL | re.MULTILINE)
    assert ast.dump(ast.parse(expected)) in [ast.dump(ast.parse(block)) for block in blocks]


def test_the_engine_gives_the_final_diff() -> None:
    result = project(ARTICLE, AMENDMENTS)
    assert [outcome.status for outcome in result.outcomes] == [Applied(), Applied()]
    assert show_diff(result.diff) == DIFF.split("\n")


def test_the_document_shows_this_example() -> None:
    check_shown("\n".join(f"{n}   {line}" for n, line in enumerate(ARTICLE.split("\n"), 1)))
    check_shown("\n\n".join(f"{name}   " + text.replace("\n", "\n    ") for name, text in (("A", A), ("B", B))))
    check_shown(DIFF)


def test_the_document_shows_how_the_repeat_is_bound() -> None:
    document, _ = read_dispositif(B)
    check_shown(format_document(document))
    check_shown("\n".join(format_bound(bind(document))))


def test_the_document_shows_the_resolved_positions(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["resolve", ARTICLE, B]) == 0
    check_shown(capsys.readouterr().out.rstrip("\n"))


def test_the_document_shows_the_engine_structures() -> None:
    article = index_article(ARTICLE)
    check_dumped(article.paragraphs)

    state = projection.start(article)
    for amendment in AMENDMENTS:
        state, _ = amend(state, amendment)
    check_dumped(state.children)
