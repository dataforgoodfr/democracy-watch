"""Ce que veut dire une référence relative : même phrase ou même alinéa, opération répétée,
antécédent."""

import pytest

from projection.algorithms.amendix import pipeline
from projection.algorithms.amendix.parse import bind
from projection.algorithms.amendix.tests.helpers import start, apply, check_text


def test_the_same_sentence_is_the_one_of_the_previous_clause() -> None:
    amendment = (
        "I. – À la seconde phrase de l'alinéa 2, substituer aux deux occurrences du mot : « mot » le mot : « terme ».\n"
        "II. – À la même phrase, supprimer les mots : « et la fin »."
    )
    check_text(apply(start("Un.\nDébut et la fin. Le mot, le mot et la fin."), "1", amendment),
               "Un.\nDébut et la fin. Le terme, le terme.")


def test_the_same_paragraph_cannot_be_one_of_several() -> None:
    with pytest.raises(pipeline.AmendmentError) as error:
        apply(start("Un.\nDeux."), "1", "I. – Supprimer les alinéas 1 et 2.\nII. – Au même alinéa, supprimer le mot : « Un ».")
    assert error.value.by.clause_lines == (2, 2)
    assert isinstance(error.value.cause, bind.BindError)


def test_a_relative_reference_needs_an_antecedent() -> None:
    with pytest.raises(pipeline.AmendmentError) as error:
        apply(start("Un."), "1", "Au même alinéa, supprimer le mot : « Un ».")
    assert isinstance(error.value.cause, bind.BindError)


def test_repeat_insertion_at_two_targets() -> None:
    state = start("Un mot.\nDeux mots.\nTrois mots.")
    amendment = ("I. – Compléter l'alinéa 1 par les mots : « ici ».\n"
                 "II. – Procéder à la même insertion à la fin de l'alinéa 2 et à la fin de l'alinéa 3.")
    check_text(apply(state, "1", amendment), "Un mot ici.\nDeux mots ici.\nTrois mots ici.")


def test_a_tail_without_its_paragraph_binds_to_the_previous_clause() -> None:
    state = start("Le juge peut statuer.\nIl peut aussi renvoyer l'affaire.")
    check_text(apply(state, "1", "I. – À l'alinéa 2, substituer au mot : « Il » le mot : « Elle ». "
                                 "II. – En conséquence, après le mot : « peut », supprimer la fin de l'alinéa."),
               "Le juge peut statuer.\nElle peut.")
