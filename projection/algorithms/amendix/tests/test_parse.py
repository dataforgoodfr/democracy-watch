"""Lire un dispositif : ses passages de texte nouveau, quels que soient leurs guillemets, et où la
grammaire s'arrête."""

import pytest
from projection.algorithms.amendix.parse import syntax as s
from projection.algorithms.amendix.parse.grammar import ParseError, parse
from projection.algorithms.amendix.parse.repair import read_dispositif, repair
from projection.algorithms.amendix.pipeline import Amendment, Applied, project


def _repaired(text: str) -> str | None:
    """*text* tel que la grammaire le lit, ou None si rien ne s'écarte dans ses passages."""
    rewritten, deviations = repair(text)
    return rewritten if deviations else None


def _repaired_lines(text: str) -> list[str]:
    repaired = _repaired(text)
    assert repaired is not None
    return repaired.split("\n")


def _new_paragraphs(clause: s.Clause) -> tuple[str, ...]:
    """Les alinéas qu'écrit une insertion."""
    assert isinstance(clause.action, s.Insert) and isinstance(clause.action.content, s.Paragraphs)
    return clause.action.content.paragraphs


# Article 5 de DLR5L17N54372 (séance), amendement 1050 : le texte nouveau est collé sans «, et ses
# propres parties (« I. – », « II. – ») ne sont pas des parties de l'amendement.
REWRITE = "\n".join([
    "Rédiger ainsi cet article :",
    "I. – Le code de l'action sociale et des familles est ainsi modifié :",
    "« 1° L'article L. 133-6 est abrogé ; »",
    "II. – Le présent article entre en vigueur le 1er janvier 2027.",
])


def test_an_unmarked_passage_gets_the_marks_on_each_line_and_the_closing_one() -> None:
    assert _repaired(REWRITE) == "\n".join([
        "Rédiger ainsi cet article :",
        "« I. – Le code de l'action sociale et des familles est ainsi modifié :",
        # Une citation du texte du projet garde son propre «.
        "« « 1° L'article L. 133-6 est abrogé ; »",
        "« II. – Le présent article entre en vigueur le 1er janvier 2027. »",
    ])


def test_an_unquoted_passage_ends_at_the_next_instruction_of_the_amendment() -> None:
    text = "\n".join([
        "I. – Rédiger ainsi l'alinéa 2 :",
        "Le délai est de trois mois.",
        "II. – En conséquence, supprimer l'alinéa 4.",
    ])
    assert _repaired(text) == "\n".join([
        "I. – Rédiger ainsi l'alinéa 2 :", "« Le délai est de trois mois. »", "II. – En conséquence, supprimer l'alinéa 4.",
    ])
    document, repairs = read_dispositif(text)
    assert repairs == ("block_open_marks", "block_close_mark") and len(document) == 2


def test_a_quoted_dispositif_needs_no_repair() -> None:
    text = "Rédiger ainsi l'alinéa 2 :\n« Le délai est de trois mois. »"
    assert _repaired(text) is None
    assert read_dispositif(text) == (parse(text), ())


def test_an_unreadable_instruction_keeps_its_error_line() -> None:
    text = "I. – Rédiger ainsi l'alinéa 2 :\nUn.\nII. – Modifier ainsi l'alinéa 4 :\n« Deux. »"
    with pytest.raises(ParseError) as error:
        read_dispositif(text)
    assert error.value.line == 3


def test_missing_marks_and_a_count_are_read_together() -> None:
    # Un alinéa annoncé, deux lignes, aucun guillemet : les deux règles, en une passe.
    document, repairs = read_dispositif("Après l'alinéa 2, insérer l'alinéa suivant :\nUn.\nDeux.")
    assert repairs == ("block_open_marks", "block_close_mark", "block_count")
    assert document == parse("Après l'alinéa 2, insérer les alinéas suivants :\n« Un.\n« Deux. »")


def test_project_rewrites_an_article_from_unmarked_text_and_reports_the_repair() -> None:
    result = project("Ancien.", [Amendment("1050", REWRITE)])
    [outcome] = result.outcomes
    assert isinstance(outcome.status, Applied) and outcome.status.repairs == ("block_open_marks", "block_close_mark")
    assert result.text.split("\n") == [
        "I. – Le code de l'action sociale et des familles est ainsi modifié :",
        "« 1° L'article L. 133-6 est abrogé ; »",
        "II. – Le présent article entre en vigueur le 1er janvier 2027.",
    ]


def test_a_sub_amendment_reports_its_repair_in_the_trace() -> None:
    parent = Amendment("A", "Rédiger ainsi l'alinéa 1 :\n« Le délai est de trois mois. »",
                       (("S", "Rédiger ainsi l'alinéa 2 :\nLe délai est de six mois."),))
    [outcome] = project("Ancien.", [parent], trace=True).outcomes
    assert outcome.trace is not None and [sub.repairs for sub in outcome.trace.subs] == [("block_open_marks", "block_close_mark")]
    assert outcome.trace.article == "Le délai est de six mois."
    assert outcome.status == Applied()


def _paragraphs(count: str, lines: int) -> str:
    return f"Après l'alinéa 1, insérer les {count} alinéas suivants :\n" + "\n".join(
        f"« Alinéa {n}." + (" »" if n == lines else "") for n in range(1, lines + 1)
    )


def test_a_count_above_twelve_is_read_and_checked() -> None:
    # « les soixante-deux alinéas suivants » (I, DLR5L17N54083 séance, article 25).
    [clause] = parse(_paragraphs("soixante-deux", 62))
    assert len(_new_paragraphs(clause)) == 62
    with pytest.raises(ParseError):
        parse(_paragraphs("soixante-deux", 61))


def test_a_count_the_lines_contradict_is_ignored_and_reported() -> None:
    # « les sept alinéas suivants » suivi de huit lignes (CD58, DLR5L17N53785 commission).
    text = _paragraphs("sept", 8)
    assert _repaired(text) == _paragraphs("huit", 8)
    document, repairs = read_dispositif(text)
    assert repairs == ("block_count",) and document == parse(_paragraphs("huit", 8))


def test_a_line_that_lost_its_quote_mark_in_a_passage_gets_it_back() -> None:
    lines = _paragraphs("trois", 3).split("\n")
    lines[2] = lines[2].removeprefix("« ")
    document, repairs = read_dispositif("\n".join(lines))
    assert repairs == ("block_open_marks",) and document == parse(_paragraphs("trois", 3))


def test_a_passage_whose_first_line_is_marked_gets_the_marks_its_other_lines_lack() -> None:
    # 85, DLR5L17N54608 séance : les guillemets perdus après la première ligne du passage.
    text = "\n".join([
        "Rédiger ainsi cet article :",
        "« I. – L'article 6 de la loi n° 89-462 est ainsi modifié :",
        "1° Le premier alinéa est ainsi modifié :",
        "a) À la première phrase, les mots : « niveau » sont remplacés par les mots : « seuil ».",
    ])
    assert _repaired_lines(text)[2:] == [
        "« 1° Le premier alinéa est ainsi modifié :",
        # Finie par le » d'une citation, la ligne est laissée à la grammaire.
        "« a) À la première phrase, les mots : « niveau » sont remplacés par les mots : « seuil ».",
    ]
    assert read_dispositif(text)[1] == ("block_open_marks",)


def test_a_citation_of_words_only_gets_its_closing_mark() -> None:
    # 191, DLR5L17N50731 séance : « les mots : » appartient à l'instruction, pas à un passage.
    text = "\n".join([
        "À l'alinéa 10, substituer à la première occurrence du mot :",
        "« et »,",
        "le mot :",
        "« ou ».",
    ])
    assert _repaired(text) is None
    text = text.replace("« et »,", "« et,")
    assert _repaired_lines(text)[1] == "« et, »"


def test_the_count_is_not_checked_once_a_sub_amendment_changed_the_dispositif() -> None:
    # 58 (Rect), DLR5L17N53159 séance : « neuf alinéas » annoncés, l'un supprimé par le
    # sous-amendement 65.
    parent = Amendment("A", _paragraphs("trois", 3), (("S", "Supprimer l'alinéa 3."),))
    [outcome] = project("Un.", [parent]).outcomes
    assert isinstance(outcome.status, Applied) and outcome.status.repairs == ()
    assert project("Un.", [parent]).text.split("\n") == ["Un.", "Alinéa 1.", "Alinéa 3."]


# DLR5L16N49868 commission, CS1386 : un alinéa annoncé, le texte inséré en a trois.
ONE_ANNOUNCED = "\n".join([
    "Après l'alinéa 9, insérer l'alinéa suivant :",
    "« IX bis. – La loi n° 93-20 du 7 janvier 1993 est ainsi modifiée :",
    "« 1° L'article 2 est abrogé ;",
    "« 2° L'article 3 est abrogé. »",
])


def test_one_announced_paragraph_followed_by_several_is_repaired() -> None:
    assert _repaired_lines(ONE_ANNOUNCED)[0] == "Après l'alinéa 9, insérer les alinéas suivants :"
    document, repairs = read_dispositif(ONE_ANNOUNCED)
    assert repairs == ("block_count",)
    assert len(_new_paragraphs(document[0])) == 3


def test_one_paragraph_can_be_rewritten_as_several_without_repair() -> None:
    # CD172, DLR5L17N50796 commission : le chapeau et sa citation font deux alinéas.
    text = "\n".join([
        "Rédiger ainsi l'alinéa 27 :",
        "« c) Le dernier alinéa est ainsi rédigé :",
        "« « Un décret précise les garanties de procédure. » »",
    ])
    assert repair(text) == (text, ())
    substitution = text.replace("Rédiger ainsi l'alinéa 27", "Substituer à l'alinéa 27 les alinéas suivants")
    assert parse(text) == parse(substitution)


def test_multiline_rewrite_preserves_the_next_clause_and_original_numbering() -> None:
    text = "I. – Rédiger ainsi l'alinéa 1 :\nUn.\nDeux.\nII. – Supprimer l'alinéa 2."
    result = project("Ancien.\nÀ supprimer.\nFin.", [Amendment("A", text)])
    assert result.text == "Un.\nDeux.\nFin."
    assert result.outcomes[0].status == Applied(repairs=("block_open_marks", "block_close_mark"))


def test_one_paragraph_quoting_an_instruction_line_by_line_is_not_repaired() -> None:
    # AS510, DLR5L17N52985 commission : un seul alinéa, ses citations sur leurs propres lignes.
    text = "\n".join([
        "Après l'alinéa 22, insérer l'alinéa suivant :",
        "« 5° bis Au premier alinéa de l'article L. 242-7, substituer à la référence :",
        "« « L. 611-10 »",
        "« la référence",
        "« L. 8113-7 » ».",
    ])
    assert _repaired(text) is None


def test_a_passage_without_its_closing_quote_mark_is_closed_and_reported() -> None:
    text = "\n".join([
        "Après l'alinéa 8, insérer les deux alinéas suivants :",
        "« 1° Les mots : « nationale ou » sont supprimés ;",
        "« 2° L'article 7 est abrogé.",
    ])
    assert _repaired_lines(text)[-1] == "« 2° L'article 7 est abrogé. »"
    document, repairs = read_dispositif(text)
    assert repairs == ("block_close_mark",)
    assert _new_paragraphs(document[0])[-1] == "2° L'article 7 est abrogé."


def test_a_closed_passage_gets_no_closing_quote_mark() -> None:
    assert _repaired("Après l'alinéa 8, insérer l'alinéa suivant :\n« 2° L'article 7 est abrogé. »") is None


def test_an_announcement_in_cited_text_is_not_repaired() -> None:
    # CL198, DLR5L17N53187 commission : le « il est inséré un alinéa ainsi rédigé : » du projet.
    text = "\n".join([
        "Rédiger ainsi cet article :",
        "« 1° L'article L. 2123-34 est ainsi modifié :",
        "« a) Après le deuxième alinéa, il est inséré un alinéa ainsi rédigé :",
        "« « La commune est également tenue d'accorder sa protection. » ;",
        "« b) Le troisième alinéa est supprimé. »",
    ])
    assert _repaired(text) is None


def test_a_quoted_instruction_announcing_words_does_not_end_a_passage() -> None:
    # 81, DLR5L17N51346 séance : un sous-amendement ajoute une instruction à son parent.
    text = "\n".join([
        "Compléter cet amendement par les quatre alinéas suivants :",
        "« II. – En conséquence, à la fin de l'alinéa 2, substituer aux mots :",
        "« et chimiques »",
        "les mots :",
        "« , chimiques et explosifs ».",
    ])
    assert _repaired_lines(text)[2:] == ["« et chimiques »", "« les mots :", "« , chimiques et explosifs »."]


def test_an_amendment_in_parts_ends_a_passage_at_its_next_part() -> None:
    # CL30, DLR5L17N54724 commission : « II. – » est-il de l'amendement ou de l'article ? Non lu.
    text = "\n".join([
        "I. – Rédiger ainsi l'alinéa 2 :",
        "« Le délai est de trois mois.",
        "II. – L'article 3 s'applique aux contrats en cours.",
    ])
    with pytest.raises(ParseError) as error:
        read_dispositif(text)
    assert error.value.line == 3


@pytest.mark.parametrize(("instruction", "line"), [
    ("I. – Après l'alinéa 1, insérer les trois alinéas suivants :\n"
     "« Un.\n« Deux. »\nII. – Supprimer cet article.", 4),
    ("I. – Après l'alinéa 1, insérer l'alinéa suivant :\n"
     "« Un sans fermeture.\nII. – Fusionner cet article.", 3),
])
def test_diagnostics_point_to_the_first_malformed_part(instruction: str, line: int) -> None:
    with pytest.raises(ParseError) as error:
        parse(instruction)
    assert error.value.line == line


@pytest.mark.parametrize(("instruction", "paragraph", "sentence"), [
    ("Supprimer la deuxième phrase du deuxième alinéa.", s.Single(2), 2),
    ("Supprimer la seconde phrase du second alinéa.", s.Single(2), 2),
    ("Supprimer la dernière phrase du dernier alinéa.", s.RelativeParagraph.LAST, -1),
    ("Supprimer l'avant-dernière phrase de l'alinéa 3.", s.Single(3), -2),
    ("Supprimer la même avant-dernière phrase de l'alinéa 3.", s.Single(3), -2),
])
def test_ordinals_keep_their_paragraph_and_sentence_targets(
    instruction: str, paragraph: s.ParagraphNumber, sentence: int,
) -> None:
    [clause] = parse(instruction)
    assert clause.action == s.Delete(s.Within(s.Paragraph(paragraph), s.Sentence(sentence)))


@pytest.mark.parametrize("instruction", [
    "Supprimer l'alinéa {}.",
    "Rédiger ainsi l'article {} :\n« Un. »",
])
def test_numbered_references_enforce_the_numeric_bound(instruction: str) -> None:
    assert len(parse(instruction.format((1 << 62) - 1))) == 1
    with pytest.raises(ParseError):
        parse(instruction.format(1 << 62))


def test_clause_lines_exclude_trailing_punctuation_on_separate_lines() -> None:
    instruction = (
        "I. – Rédiger ainsi l'alinéa 1 :\n« Un.\n« Deux. »\n;\n"
        "II. – Supprimer l'alinéa 2\n."
    )
    assert [clause.lines for clause in parse(instruction)] == [(1, 3), (5, 5)]


def test_rewrite_of_a_paragraph_beginning() -> None:
    instruction = (
        "Rédiger ainsi le début de l'alinéa 1 :\n"
        "« Nouveau texte… (le reste sans changement) »\n."
    )
    [clause] = parse(instruction)
    text = "Nouveau texte"
    assert clause == s.Clause((1, 2), s.Replace(s.Head(s.Paragraph(s.Single(1)), text), s.Text(text)))


def test_rewrite_of_a_paragraph_beginning_requires_the_unchanged_remainder() -> None:
    instruction = "Rédiger ainsi le début de l'alinéa 1 :\n« Nouveau texte »\n."
    with pytest.raises(ParseError) as error:
        parse(instruction)
    assert error.value.line == 3
