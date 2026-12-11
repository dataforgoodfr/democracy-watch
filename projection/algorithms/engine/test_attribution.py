from projection.algorithms.engine.domain import Amendment
from projection.algorithms.engine.usecases import replay

TEXTS = {"2": ["Le délai est de deux mois.", "Il court à compter du dépôt."]}


def blame_after(*dispositifs):
    amendments = [
        Amendment(str(rank), "ART. 2", lines, adopted=True, decided_at=str(rank))
        for rank, lines in enumerate(dispositifs, 1)
    ]
    return [
        [(span.text, span.added_by, span.removed_by) for span in line]
        for line in replay(TEXTS, amendments).blame("2")
    ]


def test_blame_says_who_wrote_and_who_removed_each_word():
    lines = blame_after(
        ("À l’alinéa 1, substituer au mot : « deux » le mot : « trois ».",),
        ("À l’alinéa 1, substituer au mot : « trois » le mot : « quatre ».",),
    )

    assert lines[0] == [
        ("Le délai est de", None, None),
        (" deux", None, "1"),
        (" trois", "1", "2"),
        (" quatre", "2", None),
        (" mois.", None, None),
    ]


def test_blame_keeps_removed_lines_and_marks_added_ones():
    lines = blame_after(
        ("Après l’alinéa 1, insérer l’alinéa suivant :", "« Un décret le précise. »"),
        ("Supprimer l’alinéa 2.",),
    )

    assert lines[1] == [("Un décret le précise.", "1", None)]
    assert lines[2] == [("Il court à compter du dépôt.", None, "2")]
