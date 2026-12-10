import pytest

from projection.algorithms.engine.domain import Amendment, Reason, Row
from projection.algorithms.engine.usecases import preview, replay

TEXTS = {"2": ["Le maire agit.", "Le délai est de deux mois."]}
FIRST, SECOND = TEXTS["2"]
VALID = "Compléter l’alinéa 2 par les mots : « net »."


def amendment(body, label="ART. 2", uid="A1", **fields):
    return Amendment(uid, label, tuple(body.split("\n")), **fields)


def test_preview_highlights_the_changed_words():
    patch = preview(TEXTS, amendment("Substituer au mot : « deux » le mot : « trois »."))
    assert patch.reason is None
    assert patch.rows == (
        Row(1, FIRST, FIRST),
        Row(2, SECOND, "Le délai est de trois mois."),
    )
    assert patch.rows[1].segments == [
        ("=", "Le délai est de"),
        ("-", " deux"),
        ("+", " trois"),
        ("=", " mois."),
    ]


def test_preview_shows_added_and_removed_lines_in_place():
    body = "I. – Après l’alinéa 1, insérer l’alinéa suivant :\n« A. »\nII. – Supprimer l’alinéa 2."
    assert preview(TEXTS, amendment(body)).rows == (
        Row(1, FIRST, FIRST),
        Row(None, None, "A."),
        Row(2, SECOND, None),
    )


def test_preview_of_a_new_article_adds_every_line():
    patch = preview(TEXTS, amendment("Un article.", label="APRÈS ART. 2"))
    assert (patch.article, patch.rows) == (None, (Row(None, None, "Un article."),))


@pytest.mark.parametrize(
    ("body", "reason"),
    [
        ("Faire autre chose.", Reason.NOT_UNDERSTOOD),
        ("Supprimer l’alinéa 9.", Reason.OUT_OF_RANGE),
        ("Supprimer le mot : « absent ».", Reason.QUOTE_MISSING),
        ("Supprimer le mot : « Le ».", Reason.QUOTE_MULTIPLE),
        ("Substituer aux alinéas 2 et 2 l’alinéa suivant :\n« A. »", Reason.INCONSISTENT),
    ],
)
def test_refusals_say_why_and_where(body, reason):
    patch = preview(TEXTS, amendment(f"I. – {VALID}\nII. – {body}"))
    assert (patch.reason, patch.rows) == (reason, ())
    assert patch.instruction.startswith(body.split("\n")[0])


def test_preview_refuses_what_does_not_target_the_text():
    body = "Supprimer cet article."
    assert preview(TEXTS, amendment(body, label="ART. 7")).reason == Reason.UNKNOWN_ARTICLE
    assert preview(TEXTS, amendment(body, parent_uid="A0")).reason == Reason.SUB_AMENDMENT


def test_replay_keeps_the_history_of_every_adopted_amendment():
    first = amendment("Rédiger ainsi l’alinéa 2 :\n« Un mois. »", adopted=True, decided_at="1")
    second = amendment(
        "À l’alinéa 2, supprimer le mot : « mois ».", uid="A2", adopted=True, decided_at="2"
    )
    child = amendment("Sous-amendement.", uid="S", parent_uid="A1", adopted=True)
    patches = replay(TEXTS, [second, first, child, amendment("Rejeté.", uid="A3")]).patches
    assert [(p.uid, p.reason, p.subamended) for p in patches] == [
        ("A1", None, True),
        ("A2", Reason.TARGET_GONE, False),
    ]
    assert [r for r in patches[0].rows if r.before != r.after] == [
        Row(2, SECOND, None),
        Row(None, None, "Un mois."),
    ]


def test_en_consequence_without_a_comma_is_read():
    texts = {"2": ["Le délai est de deux mois."]}
    amendment = Amendment(
        "A", "ART. 2", ("En conséquence à l’alinéa 1, supprimer les mots : « de deux mois ».",)
    )

    assert preview(texts, amendment).rows[0].after == "Le délai est."
