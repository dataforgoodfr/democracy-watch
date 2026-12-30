"""Ce que voit l'appelant : résultats, sous-amendements, seconde délibération."""

import pytest

from projection.algorithms.amendix.fragments import ChangeId, Deleted, Kept, Written
from projection.algorithms.amendix.pipeline import Amendment, Applied, Error, Failed, Projected, SubStep, Trace, project
from projection.algorithms.amendix.plan import CorpusAmendment, Plan
from projection.algorithms.amendix.stage import project_article
from projection.algorithms.amendix import pipeline
from projection.algorithms.amendix.apply import projection
from projection.algorithms.amendix.resolve.article import MissingTarget
from projection.algorithms.amendix.parse.grammar import parse
from projection.algorithms.amendix.tests.helpers import start, apply, check_text


def test_sub_amendment_narrows_a_deletion() -> None:
    paragraphs = [f"Paragraphe {i}." for i in range(1, 14)]
    sub = parse("À la fin, substituer aux mots : « les alinéas 8 à 11 » les mots : « l'alinéa 9 ».")
    dispositif = pipeline.apply_sub_amendment("Supprimer les alinéas 8 à 11.", sub, amendment_id="2466")
    updated = apply(start("\n".join(paragraphs)), "2268", dispositif)
    check_text(apply(updated, "704", "Supprimer les alinéas 10 et 11."),
               "\n".join(paragraphs[:8] + paragraphs[11:]))


def test_second_deliberation_has_a_fresh_original() -> None:
    updated = apply(start("Un."), "186",
                    "Après l'alinéa 1, insérer l'alinéa suivant : « Le mandat est accordé et renouvelé. »")
    deletion = "À l'alinéa 2, supprimer les mots : « et renouvelé »"
    with pytest.raises(pipeline.AmendmentError) as error:
        apply(updated, "1", deletion)
    assert isinstance(error.value.cause, MissingTarget)
    check_text(apply(start(projection.render_text(updated)), "D2-1", deletion), "Un.\nLe mandat est accordé.")


def test_empty_plan_preserves_the_article_and_diff_without_outcomes() -> None:
    plan = Plan([], {})
    assert project_article([], plan) == Projected("", (), ())
    assert project_article(["Un.", "", "Deux."], plan, trace=True) == Projected(
        "Un.\n\nDeux.", ((Kept("Un."),), (), (Kept("Deux."),)), (),
    )


def test_failed_amendment_leaves_the_next_deliberations_input_intact() -> None:
    amendments: list[CorpusAmendment] = [
        {"uid": "AMANR5L17PO1B0529P0D1N000001", "numero": "A",
         "dispositif": "Après l'alinéa 1, insérer l'alinéa suivant : « Nouveau. »"},
        {"uid": "AMANR5L17PO1B0529P0D1N000002", "numero": "B",
         "dispositif": "I. – Supprimer l'alinéa 2.\nII. – Supprimer l'alinéa 9."},
        {"uid": "AMANR5L17PO1B0529P0D2N000001", "numero": "C",
         "dispositif": "Supprimer l'alinéa 4."},
    ]
    sub: CorpusAmendment = {
        "uid": "AMANR5L17PO1B0529P0D2N000002", "numero": "S",
        "dispositif": "Substituer au chiffre : « 4 » le chiffre : « 3 ».",
    }
    plan = Plan(amendments, {amendments[2]["uid"]: [sub]})
    result = project_article(["Un.", "Deux.", "Trois."], plan, trace=True)

    assert result.text == "Un.\nNouveau.\nTrois."
    assert result.diff == (
        (Kept("Un."),),
        (Written("Nouveau.", ChangeId("A", (1, 1))),),
        (Deleted("Deux.", ChangeId("C", (1, 1))),),
        (Kept("Trois."),),
    )
    assert [outcome.amendment_id for outcome in result.outcomes] == ["A", "B", "C"]
    assert [outcome.status for outcome in result.outcomes] == [
        Applied(), Failed(Error(ChangeId("B", (2, 2)), "apply", "resolve: missing target")), Applied(),
    ]
    assert [outcome.trace for outcome in result.outcomes] == [
        Trace("Un.\nNouveau.\nDeux.\nTrois.", ()),
        Trace("Un.\nNouveau.\nDeux.\nTrois.", ()),
        Trace("Un.\nNouveau.\nTrois.", (SubStep("S", "Supprimer l'alinéa 3."),)),
    ]


# S1 s'applique au dispositif de A, S2 échoue, S3 est illisible, S4 reprend le dispositif laissé par S1.
BLUE = "Le ciel est bleu.\nDeux."
AMENDMENTS = (
    Amendment("A", "À l'alinéa 1, substituer au mot : « bleu » le mot : « rouge ».", (
        ("S1", "Substituer au mot : « rouge » le mot : « vert »."),
        ("S2", "Supprimer l'alinéa 9."),
        ("S3", "Pas une instruction."),
        ("S4", "Substituer au mot : « vert » le mot : « jaune »."),
    )),
    Amendment("B", "À l'alinéa 1, substituer au mot : « bleu » le mot : « gris ».",
              (("S5", "Substituer au mot : « gris » le mot : « vert »."),)),
    Amendment("C", "Pas une instruction."),
)


def test_an_amendment_applies_without_its_failed_sub_amendments() -> None:
    result = project(BLUE, AMENDMENTS)
    by = ChangeId("A", (1, 1))
    assert result.text == "Le ciel est jaune.\nDeux."
    assert result.diff == (
        (Kept("Le ciel est "), Deleted("bleu", by), Written("jaune", by), Kept(".")), (Kept("Deux."),),
    )
    summaries = []
    for outcome in result.outcomes:
        errors = outcome.status.skipped if isinstance(outcome.status, Applied) else (outcome.status.error,)
        summaries.append((outcome.amendment_id, type(outcome.status), [(e.by.amendment_id, e.stage) for e in errors]))
    assert summaries == [
        ("A", Applied, [("S2", "apply"), ("S3", "read")]),
        ("B", Failed, [("B", "apply")]),
        ("C", Failed, [("C", "read")]),
    ]


def test_the_trace_is_optional_and_changes_nothing_else() -> None:
    plain, traced = project(BLUE, AMENDMENTS), project(BLUE, AMENDMENTS, trace=True)
    assert (traced.text, traced.diff) == (plain.text, plain.diff)
    assert [outcome.status for outcome in traced.outcomes] == [outcome.status for outcome in plain.outcomes]
    assert all(outcome.trace is None for outcome in plain.outcomes)
    steps = []
    for outcome in traced.outcomes:
        assert outcome.trace is not None and outcome.trace.article == plain.text
        steps.append([(sub.sub_amendment, isinstance(sub.dispositif, str)) for sub in outcome.trace.subs])
    assert steps == [[("S1", True), ("S2", False), ("S3", False), ("S4", True)], [("S5", True)], []]
    assert traced.outcomes[1].trace == Trace(
        plain.text, (SubStep("S5", "À l'alinéa 1, substituer au mot : « bleu » le mot : « vert »."),),
    )


def test_duplicate_deletion_reports_target_gone_and_rolls_back_amendment() -> None:
    article = "Un.\nDeux.\nTrois."
    amendment = Amendment("A", "I. – Supprimer l'alinéa 1.\n"
                          "II. – Supprimer l'alinéa 2.\n"
                          "III. – Procéder à la même suppression à l'alinéa 3 et à l'alinéa 3.")
    result = project(article, [amendment], trace=True)
    outcome, = result.outcomes
    assert outcome.status == Failed(Error(ChangeId("A", (3, 3)), "apply", "map: target gone"))
    assert outcome.trace == Trace(article, ())
    assert result.text == article
    assert result.diff == ((Kept("Un."),), (Kept("Deux."),), (Kept("Trois."),))
