"""Les rangs d'alinéa, de phrase et d'occurrence se comptent dans l'article d'origine, même après
d'autres amendements de la même délibération. Les cas réels sont raccourcis."""

from projection.algorithms.amendix.pipeline import Amendment, Applied, Failed, project
from projection.algorithms.amendix.tests.helpers import project_all


# Alinéas


def test_a_paragraph_keeps_its_number_after_an_insertion() -> None:
    # Exemple construit. En recomptant, l'alinéa 2 serait celui qui vient d'être inséré.
    result = project_all(
        "Un.\nDeux.\nTrois.",
        "Après l'alinéa 1, insérer l'alinéa suivant : « Nouveau. »",
        "Supprimer l'alinéa 2.",
    )
    assert result.text == "Un.\nNouveau.\nTrois."


def test_a_deleted_paragraph_keeps_its_number_and_its_place() -> None:
    # 109 puis 634, art. 15 bis de DLR5L16N49280:seance. En recomptant, l'alinéa 3 n'existe plus.
    result = project_all(
        "1° Un ;\n2° Deux ;\n3° Trois ;\n4° Quatre.",
        "Supprimer les alinéas 3 et 4.",
        "Après l'alinéa 3, insérer l'alinéa suivant : « 3° bis Nouveau. »",
    )
    assert result.text == "1° Un ;\n2° Deux ;\n3° bis Nouveau."


# Phrases


def test_a_sentence_keeps_its_rank_after_an_earlier_one_is_deleted() -> None:
    # CL95 puis CL96, art. 2 de DLR5L17N50690:commission. L'alinéa visé devient le troisième, et
    # n'a plus qu'une phrase.
    result = project_all(
        "I. – Le juge statue.\nLes conditions sont fixées par décret. Il entre en vigueur à une date fixée par ce décret.",
        "I. – Après l'alinéa 1, insérer l'alinéa suivant : « Un décret précise les conditions. »\n"
        "II. – En conséquence, supprimer la première phrase de l'alinéa 2.",
        "Au début de la seconde phrase de l'alinéa 2, substituer au mot : « Il » les mots : « Le présent article ».",
    )
    assert result.text.split("\n") == [
        "I. – Le juge statue.",
        "Un décret précise les conditions.",
        "Le présent article entre en vigueur à une date fixée par ce décret.",
    ]


def test_a_sentence_keeps_its_rank_after_another_is_inserted_before_it() -> None:
    # CE797 puis CE236, art. premier de DLR5L17N54085:commission.
    result = project_all(
        "Des comités reconnaissent des projets. Des engagements sont pris. Les projets peuvent concerner une région.",
        "Après la première phrase de l'alinéa 1, insérer la phrase suivante : « Les projets peuvent être aidés. »",
        "À la troisième phrase de l'alinéa 1, substituer aux mots : « peuvent concerner » le mot : « concernent ».",
    )
    assert result.text == (
        "Des comités reconnaissent des projets. Les projets peuvent être aidés. Des engagements sont pris. "
        "Les projets concernent une région."
    )


def test_ranks_counted_from_the_end_include_a_deleted_sentence() -> None:
    # 464 puis 338, art. premier de DLR5L17N51672:seance.
    result = project_all(
        "Les soins sont un droit. Ils ont pour objet de soulager. Ils sont accessibles partout.",
        "Supprimer la dernière phrase de l'alinéa 1.",
        "À l'avant-dernière phrase de l'alinéa 1, après le mot : « objet », "
        "insérer les mots : « , à la demande de la personne, ».",
    )
    assert result.text == (
        "Les soins sont un droit. Ils ont pour objet, à la demande de la personne, de soulager."
    )


# Occurrences


def test_an_occurrence_keeps_its_rank_after_the_same_word_is_written_before_it() -> None:
    # AS168 puis AS170, art. 3 de DLR5L17N51962:commission. En recomptant, la deuxième occurrence
    # serait dans « cadre de la convention ».
    result = project_all(
        "Le contrat de travail conclu dans le cadre du I est suspendu afin de permettre une formation.",
        "À la première phrase de l'alinéa 1, substituer à la première occurrence du mot : « du » "
        "les mots : « de la convention prévue au ».",
        "À la première phrase de l'alinéa 1, après la deuxième occurrence du mot : « de », insérer le mot : « lui ».",
    )
    assert result.text == (
        "Le contrat de travail conclu dans le cadre de la convention prévue au I est suspendu "
        "afin de lui permettre une formation."
    )


def test_an_occurrence_keeps_its_rank_after_an_earlier_one_is_replaced() -> None:
    # 20 puis 21, art. premier de DLR5L17N50370:seance.
    result = project_all(
        "L'offre de véhicules à destination des personnes et des options proposées.",
        "À l'alinéa 1, substituer aux mots : « à destination des » les mots : « destinés aux ».",
        "À l'alinéa 1, substituer à la deuxième occurrence du mot : « des » le mot : « d' ».",
    )
    assert result.text == "L'offre de véhicules destinés aux personnes et d'options proposées."


def test_a_written_word_does_not_make_the_original_one_ambiguous() -> None:
    # AC251 (Rect) puis AC32, art. 2 de DLR5L17N51732:commission.
    result = project_all(
        "Le retrait dans un délai de trois mois entraîne la dissolution.",
        "Compléter l'alinéa 1 par la phrase suivante : « Elle intervient trois mois après la médiation. »",
        "À l'alinéa 1, substituer au mot : « trois » le mot : « six ».",
    )
    assert result.text == (
        "Le retrait dans un délai de six mois entraîne la dissolution. Elle intervient trois mois après la médiation."
    )


# Ensemble


def test_paragraph_sentence_and_occurrence_shift_together() -> None:
    # Exemple construit : chacun des trois rangs a changé dans le texte modifié.
    result = project_all(
        "Un.\nLe juge statue. Le délai suit le délai.",
        "Après l'alinéa 1, insérer l'alinéa suivant : « Un délai court. Le délai suit le délai. »",
        "Supprimer la première phrase de l'alinéa 2.",
        "À la seconde phrase de l'alinéa 2, substituer à la première occurrence du mot : « délai » le mot : « terme ».",
        "À la seconde phrase de l'alinéa 2, substituer à la seconde occurrence du mot : « délai » le mot : « jour ».",
    )
    assert result.text == "Un.\nUn délai court. Le délai suit le délai.\nLe terme suit le jour."


def test_written_words_are_not_a_target_in_the_same_deliberation() -> None:
    # L'autre face de la règle. Une seconde délibération repart du texte modifié (test_pipeline.py).
    result = project("Un.", [
        Amendment("A", "Compléter l'alinéa 1 par les mots : « et deux »"),
        Amendment("B", "À l'alinéa 1, supprimer le mot : « deux »."),
    ])
    written, deletion = result.outcomes
    assert isinstance(written.status, Applied)
    assert isinstance(deletion.status, Failed)
    assert deletion.status.error.message == "resolve: missing target"
    assert result.text == "Un et deux."
