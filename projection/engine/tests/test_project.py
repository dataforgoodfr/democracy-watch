"""Tests de `project` sur plusieurs amendements."""

import dataclasses
import sys

import pytest

from engine import usecases
from engine.domain.documents import Amendment, Article, Text
from engine.domain.refusal import Reason

LINES = (
    "Le premier alinéa du texte.",
    "Le deuxième alinéa précise les conditions.",
    "Le troisième alinéa est supprimé plus tard.",
)


def article(number="3", lines=LINES, **flags):
    return Article(number, lines, **flags)


def run(articles, amendments):
    return usecases.project(Text("T", tuple(articles)), amendments)


def amendment(*paragraphs, numero="CE1", article_vise="ART. 3", uid=None, **extra):
    dispositif = "".join(f"<p>{paragraph}</p>" for paragraph in paragraphs)
    return Amendment(
        number=numero,
        target_label=article_vise,
        body_html=dispositif,
        id=uid or f"UID-{numero}",
        twin_group=extra.pop("id_identique", None),
        decided_at=extra.pop("decided_at", None),
    )


FIRST = ("À l’alinéa 1, substituer au mot :", "« premier »", "le mot :", "« seul ».")
SECOND = ("À l’alinéa 2, substituer au mot :", "« deuxième »", "le mot :", "« second ».")
DELETE_FIRST = ("Supprimer l’alinéa 1.",)
INSERT_AFTER_1 = ("Après l’alinéa 1, insérer l’alinéa suivant :", "« Nouveau. »")
INSERT_AFTER_1_BIS = ("Après l’alinéa 1, insérer l’alinéa suivant :", "« Autre. »")
DELETE_ARTICLE = ("Supprimer cet article.",)


def test_distinct_alineas_are_composed():
    result = run([article()], [amendment(*FIRST, numero="CE1"), amendment(*SECOND, numero="CE2")])
    assert [p.applied for p in result.projections] == [True, True]
    (projected,) = result.articles
    assert projected.lines == (
        "Le seul alinéa du texte.",
        "Le second alinéa précise les conditions.",
        "Le troisième alinéa est supprimé plus tard.",
    )


def test_each_projection_applies_its_amendment_alone():
    amendments = [amendment(*FIRST, numero="CE1"), amendment(*SECOND, numero="CE2")]
    result = run([article()], amendments)
    assert result.projections[0].result is not None
    assert result.projections[0].result.lines[1] == LINES[1]
    assert result.projections[1].result is not None
    assert result.projections[1].result.lines[0] == LINES[0]


def test_same_alinea_conflicts_for_both():
    other = ("À l’alinéa 1, substituer au mot :", "« premier »", "le mot :", "« unique ».")
    result = run([article()], [amendment(*FIRST), amendment(*other, numero="CE2")])
    assert [p.reason for p in result.projections] == [Reason.CONFLICT, Reason.CONFLICT]
    assert all(i.reason is Reason.CONFLICT for p in result.projections for i in p.instructions)
    assert result.articles == ()


OTHER_FIRST = ("À l’alinéa 1, substituer au mot :", "« premier »", "le mot :", "« unique ».")


def test_oldest_decision_wins_a_conflict():
    old = amendment(*FIRST, numero="CE1", decided_at="2026-01-02T10:00:00")
    new = amendment(*OTHER_FIRST, numero="CE2", decided_at="2026-01-01T10:00:00")
    result = run([article()], [old, new])
    assert [p.reason for p in result.projections] == [Reason.CONFLICT, None]
    assert "plus tôt" in result.projections[0].instructions[0].detail
    (projected,) = result.articles
    assert projected.lines[0] == "Le unique alinéa du texte."


def test_oldest_wins_whatever_the_input_order():
    old = amendment(*FIRST, numero="CE1", decided_at="2026-01-01T10:00:00")
    new = amendment(*OTHER_FIRST, numero="CE2", decided_at="2026-01-02T10:00:00")
    for amendments in ([old, new], [new, old]):
        result = run([article()], amendments)
        reasons = {p.amendment: p.reason for p in result.projections}
        assert reasons == {"CE1": None, "CE2": Reason.CONFLICT}


def test_same_date_conflict_refuses_both():
    date = "2026-01-01T10:00:00"
    result = run(
        [article()],
        [
            amendment(*FIRST, decided_at=date),
            amendment(*OTHER_FIRST, numero="CE2", decided_at=date),
        ],
    )
    assert [p.reason for p in result.projections] == [Reason.CONFLICT, Reason.CONFLICT]


def test_dated_amendment_beats_undated_one():
    result = run(
        [article()],
        [
            amendment(*FIRST),
            amendment(*OTHER_FIRST, numero="CE2", decided_at="2026-01-01T10:00:00"),
        ],
    )
    assert [p.reason for p in result.projections] == [Reason.CONFLICT, None]


def test_older_decision_does_not_affect_commuting_amendments():
    result = run(
        [article()],
        [
            amendment(*FIRST, decided_at="2026-01-02T10:00:00"),
            amendment(*SECOND, numero="CE2", decided_at="2026-01-01T10:00:00"),
        ],
    )
    assert [p.reason for p in result.projections] == [None, None]


def test_two_insertions_at_the_same_point_conflict():
    result = run(
        [article()],
        [amendment(*INSERT_AFTER_1), amendment(*INSERT_AFTER_1_BIS, numero="CE2")],
    )
    assert [p.reason for p in result.projections] == [Reason.CONFLICT, Reason.CONFLICT]


def test_article_deletion_conflicts_with_another_amendment():
    result = run([article()], [amendment(*DELETE_ARTICLE), amendment(*SECOND, numero="CE2")])
    assert [p.reason for p in result.projections] == [Reason.CONFLICT, Reason.CONFLICT]


def test_conflict_spares_unrelated_amendment():
    result = run(
        [article()],
        [
            amendment(*DELETE_FIRST),
            amendment(*FIRST, numero="CE2"),
            amendment(*SECOND, numero="CE3"),
        ],
    )
    assert [p.reason for p in result.projections] == [Reason.CONFLICT, Reason.CONFLICT, None]
    assert result.articles == (result.projections[2].result,)


def test_already_refused_amendment_does_not_conflict_with_others():
    # CE1 touche l'alinéa 1 mais sa seconde instruction est refusée : elle ne bloque pas CE2.
    partly_absent = (
        "I. – À l’alinéa 1, substituer au mot : « premier » le mot : « seul ».",
        "II. – À l’alinéa 2, substituer au mot : « absent » le mot : « x ».",
    )
    result = run(
        [article()],
        [amendment(*partly_absent, numero="CE1"), amendment(*DELETE_FIRST, numero="CE2")],
    )
    assert [p.reason for p in result.projections] == [Reason.QUOTE_MISSING, None]


def test_identical_amendments_are_merged():
    result = run(
        [article()],
        [
            amendment(*FIRST, numero="CE1", id_identique="7"),
            amendment(*FIRST, numero="CE2", id_identique="7"),
        ],
    )
    first, second = result.projections
    assert (first.amendment, second.amendment) == ("CE1", "CE2")
    assert first.applied and second.result == first.result
    (projected,) = result.articles
    assert projected.lines[0] == "Le seul alinéa du texte."


@pytest.mark.parametrize(
    "other",
    [
        pytest.param({"id_identique": "8"}, id="other_id"),
        pytest.param({"id_identique": None}, id="no_id"),
    ],
)
def test_identical_amendments_are_not_merged_without_the_same_id(other):
    result = run(
        [article()],
        [
            amendment(*FIRST, numero="CE1", id_identique="7"),
            amendment(*FIRST, numero="CE2", **{"id_identique": "7"} | other),
        ],
    )
    assert [p.reason for p in result.projections] == [Reason.CONFLICT, Reason.CONFLICT]


def test_same_id_but_different_dispositif_is_not_merged():
    result = run(
        [article()],
        [
            amendment(*INSERT_AFTER_1, numero="CE1", id_identique="7"),
            amendment(*INSERT_AFTER_1_BIS, numero="CE2", id_identique="7"),
        ],
    )
    assert [p.reason for p in result.projections] == [Reason.CONFLICT, Reason.CONFLICT]


def test_same_id_and_dispositif_on_other_article_is_not_merged():
    result = run(
        [article("3"), article("4")],
        [
            amendment(*FIRST, numero="CE1", id_identique="7", article_vise="ART. 3"),
            amendment(*FIRST, numero="CE2", id_identique="7", article_vise="ART. 4"),
        ],
    )
    assert [p.article for p in result.projections] == ["3", "4"]
    assert [r.number for r in result.articles] == ["3", "4"]


@pytest.mark.parametrize("flags", [{"unchanged": True}, {"from_range": True}])
def test_article_without_known_text_refuses_its_amendment(flags):
    result = run([article(**flags)], [amendment(*FIRST)])
    assert [p.reason for p in result.projections] == [Reason.UNRESOLVED_ARTICLE]
    assert result.articles == ()


def test_conflict_on_one_article_spares_the_other():
    result = run(
        [article("3"), article("4")],
        [
            amendment(*FIRST, numero="CE1", article_vise="ART. 3"),
            amendment(*DELETE_FIRST, numero="CE2", article_vise="ART. 3"),
            amendment(*FIRST, numero="CE3", article_vise="ART. 4"),
        ],
    )
    assert [p.reason for p in result.projections] == [Reason.CONFLICT, Reason.CONFLICT, None]
    assert [r.number for r in result.articles] == ["4"]


def test_identical_dispositif_without_id_is_not_merged():
    result = run([article()], [amendment(*FIRST, numero="CE1"), amendment(*FIRST, numero="CE2")])
    assert [p.reason for p in result.projections] == [Reason.CONFLICT, Reason.CONFLICT]


def test_identical_amendments_conflicting_with_a_third_are_all_in_conflict():
    other = ("À l’alinéa 1, substituer au mot :", "« premier »", "le mot :", "« unique ».")
    result = run(
        [article()],
        [
            amendment(*FIRST, numero="CE1", id_identique="7"),
            amendment(*FIRST, numero="CE2", id_identique="7"),
            amendment(*other, numero="CE3"),
        ],
    )
    assert [p.reason for p in result.projections] == [Reason.CONFLICT] * 3
    assert [p.amendment for p in result.projections] == ["CE1", "CE2", "CE3"]
    assert result.articles == ()


def test_copy_of_a_refused_representative_carries_the_same_refusal():
    absent = ("À l’alinéa 1, substituer au mot :", "« absent »", "le mot :", "« x ».")
    result = run(
        [article()],
        [
            amendment(*absent, numero="CE1", id_identique="7"),
            amendment(*absent, numero="CE2", id_identique="7"),
        ],
    )
    first, copy = result.projections
    assert (copy.amendment, copy.reason) == ("CE2", Reason.QUOTE_MISSING)
    assert copy == dataclasses.replace(first, amendment="CE2")


def test_insertion_after_an_alinea_composes_with_the_replacement_of_the_next_one():
    result = run([article()], [amendment(*INSERT_AFTER_1), amendment(*SECOND, numero="CE2")])
    assert [p.applied for p in result.projections] == [True, True]
    (projected,) = result.articles
    assert projected.lines == (
        LINES[0],
        "Nouveau.",
        "Le second alinéa précise les conditions.",
        LINES[2],
    )


def test_insertion_after_an_alinea_composes_with_its_replacement():
    after_2 = ("Après l’alinéa 2, insérer l’alinéa suivant :", "« Nouveau. »")
    rewrite_2 = ("Rédiger ainsi l’alinéa 2 :", "« Réécrit. »")
    result = run([article()], [amendment(*after_2), amendment(*rewrite_2, numero="CE2")])
    assert [p.applied for p in result.projections] == [True, True]
    (projected,) = result.articles
    assert projected.lines == (LINES[0], "Réécrit.", "Nouveau.", LINES[2])


def test_articles_follow_the_input_order_and_projections_the_amendment_order():
    result = run(
        [article("4"), article("3")],
        [
            amendment(*FIRST, numero="CE2", article_vise="ART. 3"),
            amendment(*FIRST, numero="CE1", article_vise="ART. 4"),
        ],
    )
    assert [p.amendment for p in result.projections] == ["CE2", "CE1"]
    assert [r.number for r in result.articles] == ["4", "3"]


def test_article_deleted_by_a_lone_amendment():
    result = run([article()], [amendment(*DELETE_ARTICLE)])
    (projected,) = result.articles
    assert projected.deleted and projected.lines == ()


def test_empty_list():
    result = run([article()], [])
    assert result.projections == () and result.articles == ()


def test_second_stage_uses_the_official_text_not_our_partial_result():
    # la commission est refusée chez nous (citation absente) ; la séance est projetée sur le
    # texte officiel adopté en commission, fourni par l'appelant.
    absent = ("À l’alinéa 1, substituer au mot :", "« absent »", "le mot :", "« x ».")
    commission = run([article()], [amendment(*absent, numero="CE1")])
    assert commission.articles == ()
    official = ("Le premier alinéa adopté en commission.", *LINES[1:])
    validate = ("À l’alinéa 1, substituer au mot :", "« adopté »", "le mot :", "« validé ».")
    seance = run([article(lines=official)], [amendment(*validate, numero="AS1")])
    (projected,) = seance.articles
    assert projected.lines[0] == "Le premier alinéa validé en commission."


def test_amendment_refused_by_replay_is_refused_in_its_projection(monkeypatch):
    from engine.domain.refusal import Refusal

    module = sys.modules["engine.usecases.project"]

    def gone(current, reference, draft):
        raise Refusal(Reason.TARGET_GONE, "cible disparue")

    monkeypatch.setattr(module, "replay", gone)
    result = run([article()], [amendment(*FIRST)])
    assert [p.reason for p in result.projections] == [Reason.TARGET_GONE]
    assert result.articles == ()


def test_a_refused_amendment_does_not_block_the_others():
    absent = ("À l’alinéa 2, substituer au mot :", "« absent »", "le mot :", "« x ».")
    result = run([article()], [amendment(*FIRST), amendment(*absent, numero="CE2")])
    assert [p.reason for p in result.projections] == [None, Reason.QUOTE_MISSING]
    assert result.articles == (result.projections[0].result,)


@pytest.mark.parametrize("label", ["APRÈS ART. 3", "AVANT ART. 3"])
def test_additional_article_is_created_once_with_its_origin(label):
    twins = [
        amendment("Nouvel article.", numero=numero, article_vise=label) for numero in ("CE1", "CE2")
    ]
    result = run([article()], twins)
    assert [p.applied for p in result.projections] == [True, True]
    (created,) = result.articles
    assert (created.number, created.lines) == (None, ("Nouvel article.",))
    assert {w.origin.amendment for p in created.paragraphs for w in p.words} <= {
        "UID-CE1",
        "UID-CE2",
    }


def test_empty_additional_article_is_refused():
    result = run([article()], [amendment(article_vise="APRÈS ART. 3")])
    assert [p.reason for p in result.projections] == [Reason.OUT_OF_SCOPE]
    assert result.articles == ()
