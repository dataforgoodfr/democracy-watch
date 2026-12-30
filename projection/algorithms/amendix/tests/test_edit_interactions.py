"""Modifications successives dans une même délibération."""

import pytest

from projection.algorithms.amendix.fragments import ChangeId, Deleted, Written
from projection.algorithms.amendix.pipeline import Amendment, Applied, Failed, project
from projection.algorithms.amendix import pipeline
from projection.algorithms.amendix.apply import projection
from projection.algorithms.amendix.tests.helpers import start, apply, check_text, check_diff, project_all


def test_rewritten_paragraph_remains_addressable_after_prepend() -> None:
    result = project_all(
        "Un.",
        "Rédiger ainsi l'alinéa 1 : « Le délai court. »",
        "Au début de l'alinéa 1, insérer la phrase suivante : « Introduction. ».",
        "Compléter l'alinéa 1 par la phrase suivante : « Fin. ».",
    )
    assert result.text == "Introduction.\nLe délai court.\nFin."


def test_only_the_first_paragraph_of_a_rewritten_range_anchors_its_replacement() -> None:
    result = project("Un.\nDeux.", [
        Amendment("A", "Rédiger ainsi les alinéas 1 à 2 : « Nouveau. »"),
        Amendment("B", "Compléter l'alinéa 2 par la phrase suivante : « Perdu. »"),
        Amendment("C", "Compléter l'alinéa 1 par la phrase suivante : « Fin. »"),
    ])
    rewrite, interior, anchor = result.outcomes
    assert isinstance(rewrite.status, Applied)
    assert isinstance(interior.status, Failed)
    assert interior.status.error.message == "map: target gone"
    assert isinstance(anchor.status, Applied)
    assert result.text == "Nouveau.\nFin."


def test_a_paragraph_inserted_after_a_rewritten_range_follows_the_replacement() -> None:
    # CL67 puis CL31, art. premier de DLR5L17N55071:commission.
    result = project_all(
        "Un.\nDeux.\nTrois.",
        "Rédiger ainsi les alinéas 2 à 3 : « Nouveau. »",
        "Après l'alinéa 2, insérer l'alinéa suivant : « Bis. »",
    )
    assert result.text == "Un.\nNouveau.\nBis."


def test_sentence_follows_all_paragraphs_of_a_rewrite() -> None:
    # CE80 puis CE477, DLR5L17N54085:commission, art. 4, al. 18 (raccourci).
    result = project_all(
        "« III. – Les repas comprennent des produits. » ;\n6° Au V :",
        "Substituer à l'alinéa 1 les trois alinéas suivants :\n"
        "« III. – Les repas comprennent des produits :\n« 1° Un ;\n« 2° Deux. »",
        "Compléter l'alinéa 1 par la phrase suivante : « L'absence d'offre s'apprécie ainsi. »",
    )
    assert result.text.splitlines() == [
        "« III. – Les repas comprennent des produits :",
        "« 1° Un ;",
        "« 2° Deux.",
        "« L'absence d'offre s'apprécie ainsi. » ;",
        "6° Au V :",
    ]


def test_insertions_at_both_ends_of_a_replacement_follow_reading_order() -> None:
    result = project_all(
        "Il est bleu.",
        "À l'alinéa 1, substituer au mot : « bleu » le mot : « vert ».",
        "À l'alinéa 1, après le mot : « bleu », insérer le mot : « clair ».",
        "À l'alinéa 1, avant le mot : « bleu », insérer le mot : « très ».",
    )
    assert result.text == "Il est très vert clair."
    assert result.diff[0][1:-1] == (
        Written("très", ChangeId("3", (1, 1))),
        Deleted("bleu", ChangeId("1", (1, 1))),
        Written(" vert", ChangeId("1", (1, 1))),
        Written(" clair", ChangeId("2", (1, 1))),
    )


_ARTICLE = "Il est bleu. Puis rouge."
_CHANGE_END = "À l'alinéa 1, substituer aux mots : « bleu. » les mots : « vert. »."
_DELETE = "Supprimer la première phrase de l'alinéa 1."
_REWRITE = "Rédiger ainsi la première phrase de l'alinéa 1 : « Nouveau. »"


def test_sentence_deletion_takes_over_the_entire_original_sentence() -> None:
    result = project_all(_ARTICLE, _CHANGE_END, _DELETE)
    assert result.text == "Puis rouge."
    assert result.diff[0][0] == Deleted("Il est bleu. ", ChangeId("2", (1, 1)))
    assert not any(isinstance(fragment, Written) for fragment in result.diff[0])


def test_sentence_rewrite_supersedes_a_replacement_at_its_end() -> None:
    result = project_all(_ARTICLE, _CHANGE_END, _REWRITE)
    assert result.text == "Nouveau. Puis rouge."
    assert result.diff[0][0] == Deleted("Il est bleu.", ChangeId("2", (1, 1)))


def test_sentence_deletion_preserves_attribution_in_the_next_sentence() -> None:
    both = "À l'alinéa 1, substituer aux deux occurrences du mot : « bleu » le mot : « vert »."
    result = project_all("Il est bleu. Puis bleu.", both, _DELETE)
    assert result.text == "Puis vert."
    assert result.diff[0][0] == Deleted("Il est bleu. ", ChangeId("2", (1, 1)))
    assert Deleted("bleu", ChangeId("1", (1, 1))) in result.diff[0]
    assert Written("vert", ChangeId("1", (1, 1))) in result.diff[0]


def test_deleting_a_rewritten_sentence_supersedes_both_earlier_edits() -> None:
    result = project_all(_ARTICLE, _CHANGE_END, _REWRITE, _DELETE)
    assert result.text == "Puis rouge."
    assert result.diff[0][0] == Deleted("Il est bleu. ", ChangeId("3", (1, 1)))


def test_sentence_deletion_rejects_a_replacement_crossing_into_the_next_sentence() -> None:
    crossing = "À l'alinéa 1, substituer aux mots : « bleu. Puis » les mots : « vert. Ensuite »."
    result = project(_ARTICLE, [Amendment("A", crossing), Amendment("B", _DELETE)])
    replacement, deletion = result.outcomes
    assert isinstance(replacement.status, Applied)
    assert isinstance(deletion.status, Failed)
    assert deletion.status.error.message == "map: target gone"
    assert result.text == "Il est vert. Ensuite rouge."


def test_sentence_deletion_keeps_a_sibling_at_the_same_offset() -> None:
    sibling = "Après la première phrase de l'alinéa 1, insérer la phrase suivante : « Encore. »"
    result = project_all(_ARTICLE, _CHANGE_END, sibling, _DELETE)
    assert result.text == "Encore. Puis rouge."
    assert Written("Encore.", ChangeId("2", (1, 1))) in result.diff[0]


def test_cannot_extend_a_rewritten_sentence_in_a_deleted_paragraph() -> None:
    result = project(_ARTICLE, [
        Amendment("A", _REWRITE),
        Amendment("B", "Supprimer l'alinéa 1."),
        Amendment("C", "Compléter la première phrase de l'alinéa 1 par les mots : « texte »"),
    ])
    assert result.text == ""
    assert all(isinstance(outcome.status, Applied) for outcome in result.outcomes[:2])
    status = result.outcomes[2].status
    assert isinstance(status, Failed)
    assert status.error.stage == "apply"
    assert status.error.message == "map: target gone"


def test_edited_announcement_opens_the_same_block_as_the_original_wording() -> None:
    complete = "À l'alinéa 1, après le mot : « ainsi », insérer le mot : « rédigé »."
    insert = "Après l'alinéa 1, insérer l'alinéa suivant : « Texte. »"
    edited = project_all("Un article est ainsi :", complete, insert)
    direct = project_all("Un article est ainsi rédigé :", insert)
    assert edited.text == direct.text == "Un article est ainsi rédigé :\n« Texte. »"


def test_deleted_paragraph_retains_its_sibling_anchor() -> None:
    updated = apply(start("Un.\nLe délai court.\nTrois."), "1", "Supprimer l'alinéa 2.")
    with pytest.raises(pipeline.AmendmentError) as error:
        apply(updated, "2", "À l'alinéa 2, substituer au mot : « délai » le mot : « terme »")
    assert isinstance(error.value.cause, projection.MappingError)
    assert error.value.cause.reason is projection.MapFailure.TARGET_GONE
    insert = "Après l'alinéa 2, insérer l'alinéa suivant : « {} »"
    inserted = apply(updated, "3", insert.format("Nouveau."))
    check_text(inserted, "Un.\nNouveau.\nTrois.")
    check_text(apply(inserted, "4", insert.format("Autre.")), "Un.\nNouveau.\nAutre.\nTrois.")


_INSERT_WORD = "À l'alinéa 1, après le mot : « Un », insérer le mot : « nouveau »"


def test_an_insertion_interrupts_the_citation_around_it() -> None:
    updated = apply(start("Un mot. Suite."), "1", _INSERT_WORD)
    with pytest.raises(pipeline.AmendmentError) as error:
        apply(updated, "2", "À l'alinéa 1, supprimer les mots : « Un mot »")
    assert isinstance(error.value.cause, projection.MappingError)
    assert error.value.cause.reason is projection.MapFailure.TARGET_INTERRUPTED


def test_a_sentence_deletion_takes_the_words_inserted_in_it_and_their_anchor() -> None:
    updated = apply(start("Un mot. Suite."), "1", _INSERT_WORD)
    deleted = apply(updated, "2", "Supprimer la première phrase de l'alinéa 1.")
    check_text(deleted, "Suite.")
    with pytest.raises(pipeline.AmendmentError) as error:
        apply(deleted, "3", _INSERT_WORD)
    assert isinstance(error.value.cause, projection.MappingError)
    assert error.value.cause.reason is projection.MapFailure.BOUNDARY_GONE


def test_siblings_of_rewritten_sentence_keep_vote_order() -> None:
    rewritten = apply(start("Un. Deux. Trois. Quatre."), "40",
                      "Rédiger ainsi la troisième phrase de l'alinéa 1 : « R. »")
    insert = "Après la troisième phrase de l'alinéa 1, insérer la phrase suivante : « {} »"
    check_text(apply(apply(rewritten, "41", insert.format("X.")), "2", insert.format("Y.")),
               "Un. Deux. R. X. Y. Quatre.")


def test_extend_rewritten_sentence_inside_its_siblings() -> None:
    state = start("Un. Deux. Suite.")
    rewritten = apply(state, "1", "Rédiger ainsi la seconde phrase de l'alinéa 1 : « Nouveau texte. »")
    sibling = apply(rewritten, "2", "Après la seconde phrase de l'alinéa 1, insérer la phrase suivante : « Bis. »")
    inside = apply(sibling, "3", "Compléter la seconde phrase de l'alinéa 1 par les mots : « applicable »")
    check_text(inside, "Un. Nouveau texte applicable. Bis. Suite.")
    check_text(apply(inside, "4", "Après la seconde phrase de l'alinéa 1, insérer la phrase suivante : « Ter. »"),
               "Un. Nouveau texte applicable. Bis. Ter. Suite.")


def test_a_target_already_removed_makes_the_whole_amendment_fail() -> None:
    state = apply(start("Un.\nDeux."), "A", "Supprimer l'alinéa 2.")
    with pytest.raises(pipeline.AmendmentError) as error:
        apply(state, "B", "Supprimer les alinéas 1 et 2.")
    assert isinstance(error.value.cause, projection.MappingError)
    assert error.value.cause.reason is projection.MapFailure.TARGET_GONE
    check_diff(state, ["Un.", "[-A:Deux.]"])
