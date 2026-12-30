"""Où est une cible dans l'article d'origine : mots, occurrences, phrases, alinéas, fins."""

import pytest

from projection.algorithms.amendix import pipeline
from projection.algorithms.amendix.fragments import ChangeId
from projection.algorithms.amendix.layout import Range
from projection.algorithms.amendix.parse import bind
from projection.algorithms.amendix.parse.grammar import parse
from projection.algorithms.amendix.resolve.article import (
    Address, Article, MissingTarget, ParagraphId, ParagraphSpan, Suffix, UnsupportedSpan, Whole, resolve,
)
from projection.algorithms.amendix.pipeline import Amendment, Error, Failed, project
from projection.algorithms.amendix.tests.helpers import start, apply, check_text


def _addresses(article: Article, instruction: str) -> list[tuple[Address, ...]]:
    return [
        tuple(target.address for target in resolve(article, action).targets)
        for clause in bind.bind(parse(instruction))
        for action in clause.actions
    ]


@pytest.mark.parametrize(("text", "instruction", "expected"), [
    ("Les mots sont remplacés dans la réserve.",
     "Substituer à la première occurrence du mot : « la » le mot : « une ».",
     "Les mots sont remplacés dans une réserve."),
    ("Le préavis précède l’avis.", "À l'alinéa 1, substituer au mot : « avis » le mot : « accord ».",
     "Le préavis précède l’accord."),
])
def test_a_cited_word_is_not_found_inside_another(text: str, instruction: str, expected: str) -> None:
    check_text(apply(start(text), "1", instruction), expected)


@pytest.mark.parametrize(("instruction", "reason"), [
    # CL137, art. premier de DLR5L16N49280:commission.
    ("À l'alinéa 1, supprimer le mot : « mot ».", "expected 1, found 3"),
    ("À l'alinéa 1, supprimer les deux occurrences du mot : « mot ».", "expected 2, found 3"),
])
def test_an_ambiguous_citation_is_refused(instruction: str, reason: str) -> None:
    article = "Un mot, un mot, un mot."
    result = project(article, [Amendment("A", instruction)])
    assert result.outcomes[0].status == Failed(Error(ChangeId("A", (1, 1)), "apply", f"resolve: {reason}"))
    assert result.text == article


def test_one_replacement_requires_contiguous_paragraphs() -> None:
    state = start("Un.\nDeux.\nTrois.\nQuatre.")
    replacement = "Substituer aux alinéas 3 et 2 l'alinéa suivant : « Nouveau. »"
    assert _addresses(state.original, replacement) == [(ParagraphSpan(2, 3),)]
    assert _addresses(state.original, "Supprimer les alinéas 3 et 2.") == [
        (Whole(ParagraphId(2)), Whole(ParagraphId(3))),
    ]
    check_text(apply(state, "1", replacement), "Un.\nNouveau.\nQuatre.")
    with pytest.raises(pipeline.AmendmentError) as error:
        apply(state, "2", "Substituer aux alinéas 2 et 4 l'alinéa suivant : « Nouveau. »")
    assert isinstance(error.value.cause, UnsupportedSpan)


def test_citation_starting_with_a_comma() -> None:
    state = start("Des droits, des garanties et un accompagnement.")
    check_text(apply(state, "1000", "À l'alinéa 1, supprimer les mots : « , des garanties »."),
               "Des droits et un accompagnement.")


def test_occurrences_are_counted_over_a_range_or_in_each_paragraph() -> None:
    state = start("préambule.\nmot simple.\nmot et mot.\nfin.")
    replace = "{}, substituer à la seconde occurrence du mot : « mot » le mot : « terme »"
    check_text(apply(state, "1", replace.format("Aux alinéas 2 à 4")),
               "préambule.\nmot simple.\nterme et mot.\nfin.")
    with pytest.raises(pipeline.AmendmentError) as error:
        apply(state, "2", replace.format("Dans chacun des alinéas 2 à 4"))
    assert isinstance(error.value.cause, MissingTarget)


def test_every_announced_occurrence_is_edited() -> None:
    check_text(apply(start("Un mot mot."), "1", "À l'alinéa 1, supprimer les deux occurrences du mot : « mot »"),
               "Un.")


@pytest.mark.parametrize(("text", "expected"), [
    ("« Art. L. 6329-2. – En cas de manquement, une amende est due. Ces amendes sont publiées. »",
     "« Art. L. 6329-2. – En cas de manquement, une amende est due. »"),
    ("« III. – Le délai court. Le rapport est public. »", "« III. – Le délai court. »"),
    ("Le délai est fixé au I. Le décret précise les modalités.", "Le délai est fixé au I."),
    ("Le juge statue.Le greffe notifie.", "Le juge statue."),
    ("M. Dupont remet le rapport. Le ministre le publie.", "M. Dupont remet le rapport."),
    ("L'exonération est prévue à l'article 885 M. Le redevable joint le rapport.",
     "L'exonération est prévue à l'article 885 M."),
])
def test_labels_and_initials_do_not_end_a_sentence(text: str, expected: str) -> None:
    check_text(apply(start(text), "1", "Supprimer la seconde phrase de l'alinéa 1."), expected)


def test_head_rewrite_rejoins_existing_text() -> None:
    state = start("Un principe, permettant de garantir le droit.")
    rewritten = apply(state, "1",
                      "Rédiger ainsi le début de l'alinéa 1 : "
                      "« L'universalité, qui permet de garantir… (le reste sans changement) »")
    check_text(rewritten, "L'universalité, qui permet de garantir le droit.")


@pytest.mark.parametrize(("text", "replacement", "expected", "address"), [
    ("Le juge peut statuer.", None, "Le juge.", Range(7, 20)),
    ("Le juge peut statuer.", "statue seul", "Le juge statue seul.", Range(7, 20)),
    ("Le juge peut statuer.", "statue seul.", "Le juge statue seul.", Range(7, 21)),
    ("Le juge peut statuer.", "statue seul !", "Le juge statue seul !", Range(7, 21)),
    ("Le juge peut statuer", "statue seul !", "Le juge statue seul !", Range(7, 20)),
    ("Le juge peut statuer !", "statue seul", "Le juge statue seul !", Range(7, 20)),
    ("Le juge peut statuer !", "statue seul.", "Le juge statue seul.", Range(7, 22)),
    ("« Le juge peut statuer ! » ;", "statue seul.", "« Le juge statue seul. » ;", Range(9, 24)),
])
def test_tail_address_tracks_final_punctuation(
    text: str, replacement: str | None, expected: str, address: Range,
) -> None:
    state = start(text)
    anchor = "Après le mot : « juge », "
    if replacement is None:
        instruction = anchor + "supprimer la fin de l'alinéa 1."
    else:
        instruction = anchor + f"rédiger ainsi la fin de l'alinéa 1 : « {replacement} »"
    assert _addresses(state.original, instruction) == [(Suffix(address),)]
    check_text(apply(state, "1", instruction), expected)


def test_repeated_tail_rewrites_keep_their_final_punctuation_rule() -> None:
    state = start("Le juge peut statuer.\nLe juge se prononce.\nLe juge écoute.\nLe juge attend.")
    instruction = (
        "I. – Après le mot : « juge », rédiger ainsi la fin de l'alinéa 1 : « statue seul ! ».\n"
        "II. – Procéder à la même rédaction aux alinéas 2 et 3.\n"
        "III. – Procéder à la même rédaction à l'alinéa 4."
    )
    assert _addresses(state.original, instruction) == [
        (Suffix(Range(7, 21)),),
        (Suffix(Range(29, 42)), Suffix(Range(50, 58))),
        (Suffix(Range(66, 74)),),
    ]
    check_text(apply(state, "1", instruction), "\n".join(["Le juge statue seul !"] * 4))


TWO_SENTENCES = "Le juge peut statuer. Il peut aussi renvoyer l'affaire."


@pytest.mark.parametrize(("instruction", "expected"), [
    # Le lieu d'abord, puis la fin de « l'alinéa » sans son numéro (CS16, CS1448).
    ("À l'alinéa 1, après le mot : « juge », rédiger ainsi la fin de l'alinéa : « statue seul »",
     "Le juge statue seul."),
    ("À la seconde phrase de l'alinéa 1, après le mot : « peut », rédiger ainsi la fin de l'alinéa : "
     "« saisir la cour »",
     "Le juge peut statuer. Il peut saisir la cour."),
    ("À la seconde phrase de l'alinéa 1, après le mot : « peut », supprimer la fin de l'alinéa.",
     "Le juge peut statuer. Il peut."),
    # « la fin de la première phrase », dans l'alinéa du lieu (CE734, CD72).
    ("À l'alinéa 1, après le mot : « juge », rédiger ainsi la fin de la première phrase : « tranche »",
     "Le juge tranche. Il peut aussi renvoyer l'affaire."),
    ("À la première phrase de l'alinéa 1, après le mot : « peut », "
     "rédiger ainsi la fin de la première phrase : « trancher »",
     "Le juge peut trancher. Il peut aussi renvoyer l'affaire."),
    # Le même alinéa nommé deux fois (AS22).
    ("À l'alinéa 1, après le mot : « aussi », rédiger ainsi la fin de l'alinéa 1 : « se dessaisir »",
     "Le juge peut statuer. Il peut aussi se dessaisir."),
])
def test_a_tail_after_its_location(instruction: str, expected: str) -> None:
    check_text(apply(start(TWO_SENTENCES), "1", instruction), expected)


def test_tail_rewrite_stops_at_the_end_of_its_selected_sentence() -> None:
    state = start(TWO_SENTENCES)
    instruction = "À l'alinéa 1, après le mot : « juge », rédiger ainsi la fin de la première phrase : « tranche ! »"
    assert _addresses(state.original, instruction) == [(Suffix(Range(7, 21)),)]
    check_text(apply(state, "1", instruction), "Le juge tranche ! Il peut aussi renvoyer l'affaire.")


@pytest.mark.parametrize("instruction", [
    # Le lieu et la fin sont deux alinéas différents.
    "À l'alinéa 1, après le mot : « juge », rédiger ainsi la fin de l'alinéa 2 : « x »",
    # Aucun alinéa auquel rattacher « l'alinéa », dans un article de deux.
    "Après le mot : « juge », rédiger ainsi la fin de l'alinéa : « x »",
])
def test_a_tail_without_a_consistent_paragraph_does_not_apply(instruction: str) -> None:
    with pytest.raises(pipeline.AmendmentError) as error:
        apply(start("Le juge peut statuer.\nIl peut aussi renvoyer l'affaire."), "1", instruction)
    assert isinstance(error.value.cause, MissingTarget)
    assert error.value.by.clause_lines == (1, 1)
