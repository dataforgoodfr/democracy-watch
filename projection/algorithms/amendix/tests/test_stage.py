"""`project_stage` : le résultat de chaque article d'une étape."""

from projection.algorithms.amendix.stage import project_stage
from projection.algorithms.amendix.fragments import ChangeId, Deleted, Kept, Written
from projection.algorithms.amendix.pipeline import Applied, Failed, Projected
from projection.algorithms.amendix.plan import CorpusAmendment
from projection.eval.formats import CorpusArticle


def amendment(number: int, target: str, dispositif: str) -> CorpusAmendment:
    return {
        "uid": f"AMANR5L17PO1B1P0D1N{number:06}", "numero": str(number), "article_vise": target, "sort": "Adopté",
        "date_sort": f"2026-01-15T10:00:{number:02}", "dispositif": dispositif,
    }


ARTICLES: list[CorpusArticle] = [
    {"numero": "1", "lignes": ["Le ciel est bleu."]}, {"numero": "2", "lignes": ["L’article", "", "inchangé."]},
]
AMENDMENTS = [
    amendment(1, "ART. 1", "À l'alinéa 1, substituer au mot : « bleu » le mot : « vert »."),
    amendment(2, "ART. 1", "Supprimer l'alinéa 9."),
    amendment(3, "APRÈS ART. 1", "Nouveau."),
]


def test_each_article_comes_with_its_diff_and_outcomes() -> None:
    (first, edited), (second, untouched), (added, created) = project_stage(ARTICLES, AMENDMENTS)

    by = ChangeId("1", (1, 1))
    assert (first, edited.text) == ("1", "Le ciel est vert.")
    assert edited.diff == ((Kept("Le ciel est "), Deleted("bleu", by), Written("vert", by), Kept(".")),)
    assert [(o.amendment_id, type(o.status)) for o in edited.outcomes] == [("1", Applied), ("2", Failed)]

    assert second == "2"
    assert untouched == Projected("L’article\n\ninchangé.", ((Kept("L’article"),), (), (Kept("inchangé."),)), ())

    assert (added, created.text) == (None, "Nouveau.")
    assert created.diff == ((Written("Nouveau.", ChangeId("3", (1, 1))),),)


def test_a_deleted_article_stays_with_an_empty_text() -> None:
    articles: list[CorpusArticle] = [ARTICLES[0], {"numero": "2", "lignes": ["Ancien."], "supprime": True}]
    projected = project_stage(articles, [amendment(1, "ART. 1", "Supprimer cet article.")])

    assert [(number, result.text) for number, result in projected] == [("1", ""), ("2", "")]


def test_an_additional_article_takes_its_sub_amendments_and_skips_the_failed_ones() -> None:
    parent = amendment(1, "APRÈS ART. 1", "<p>Le délai est de deux mois.</p><p>Un décret le précise.</p>")
    subs = [
        amendment(2, "APRÈS ART. 1", "À l'alinéa 1, substituer au mot : « deux » le mot : « six »."),
        amendment(3, "APRÈS ART. 1", "Supprimer l'alinéa 9."),
        amendment(4, "APRÈS ART. 1", "Supprimer l'alinéa 2."),
    ]
    [(number, created)] = project_stage([], [parent, *({**sub, "parent_uid": parent["uid"]} for sub in subs)])

    assert (number, created.text) == (None, "Le délai est de six mois.")
    # Tout le texte est attribué à l'amendement parent.
    assert created.diff == ((Written("Le délai est de six mois.", ChangeId("1", (1, 1))),),)
    [outcome] = created.outcomes
    assert outcome.amendment_id == "1" and isinstance(outcome.status, Applied)
    assert [(error.by.amendment_id, error.stage) for error in outcome.status.skipped] == [("3", "apply")]


def test_the_trace_is_given_on_request() -> None:
    def steps(*, trace: bool) -> list[str | None]:
        outcomes = [o for _, result in project_stage(ARTICLES, AMENDMENTS, trace=trace) for o in result.outcomes]
        return [outcome.trace.article if outcome.trace else None for outcome in outcomes]

    assert steps(trace=False) == [None, None, None]
    assert steps(trace=True) == ["Le ciel est vert.", "Le ciel est vert.", "Nouveau."]
