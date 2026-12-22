"""Les formulations admises : un article, une instruction, le texte attendu.

Les formes les plus courantes (remplacer, insérer ou supprimer des mots et des alinéas numérotés)
servent dans tous les autres fichiers. Ce tableau ajoute celles qui désignent leur cible autrement.
Chacune est attestée par plusieurs amendements adoptés, dont un est cité ; les textes sont
raccourcis.
"""

import pytest

from projection.algorithms.amendix.tests.helpers import project_all


@pytest.mark.parametrize(("article", "instruction", "expected"), [
    # AC1472, art. 10 de DLR5L16N47697:commission.
    pytest.param("Un.\nDeux.", "Supprimer cet article.", "", id="delete-the-article"),
    # 111, art. 9 bis de DLR5L16N49280:seance.
    pytest.param("", "Rétablir cet article dans la rédaction suivante :\n« Un.\n« Deux. »", "Un.\nDeux.",
                 id="restore-a-deleted-article"),
    # AC1028, art. premier de DLR5L16N47697:commission.
    pytest.param("Le juge entend le greffier et le procureur.",
                 "Au début de l'alinéa 1, substituer au mot : « Le » le mot : « Ce ».",
                 "Ce juge entend le greffier et le procureur.", id="words-at-the-beginning"),
    pytest.param("Le mot précède le mot et le mot.",
                 "Au début de l'alinéa 1, substituer au mot : « mot » le mot : « terme ».",
                 "Le terme précède le mot et le mot.", id="first-occurrence-at-the-beginning"),
    # CL446, art. 26 de DLR5L16N49280:commission.
    pytest.param("Le droit précède le droit.\nUn droit puis un droit.",
                 "I. – À la fin de l'alinéa 1, substituer au mot : « droit » le mot : « devoir ».\n"
                 "II. – En conséquence, procéder à la même substitution à la fin de l'alinéa 2.",
                 "Le droit précède le devoir.\nUn droit puis un devoir.", id="repeat-at-the-end"),
    # CL438, art. 25 de DLR5L16N49280:commission.
    pytest.param("Ils ont droit. Ils ont droit.\nElles ont droit. Elles ont droit.",
                 "I. – À la première phrase de l'alinéa 1, supprimer le mot : « droit ».\n"
                 "II. – En conséquence, procéder à la même suppression à la seconde phrase de l'alinéa 2.",
                 "Ils ont. Ils ont droit.\nElles ont droit. Elles ont.", id="repeat-in-another-sentence"),
    # CE70, art. 11 de DLR5L16N49849:commission.
    pytest.param("Le juge statue.", "À l'alinéa unique, substituer au mot : « juge » le mot : « tribunal ».",
                 "Le tribunal statue.", id="the-only-paragraph"),
    # CS243, art. 44 de DLR5L17N50731:commission.
    pytest.param("Un.\nLe juge statue.",
                 "À la phrase unique de l'alinéa 2, substituer au mot : « juge » le mot : « tribunal ».",
                 "Un.\nLe tribunal statue.", id="the-only-sentence"),
    # 518, art. 30 de DLR5L16N49280:seance.
    pytest.param("Le juge statue. Le juge motive.",
                 "À la deuxième phrase, substituer au mot : « juge » le mot : « tribunal ».",
                 "Le juge statue. Le tribunal motive.", id="sentence-without-its-paragraph"),
    # AS22, art. 2 de DLR5L17N50370:commission.
    pytest.param("Un.\nLe juge statue.", "Après le mot : « juge », insérer le mot : « unique ».",
                 "Un.\nLe juge unique statue.", id="words-without-their-paragraph"),
    # AC930, art. premier de DLR5L16N47697:commission.
    pytest.param("Le juge statue. Il motive.",
                 "À l'alinéa 1, compléter la première phrase par les mots : « sans délai ».",
                 "Le juge statue sans délai. Il motive.", id="complete-a-sentence-after-its-paragraph"),
    # 290, art. 30 de DLR5L16N49280:seance.
    pytest.param("Un.\nDeux.", "Compléter cet article par la phrase suivante : « Trois. »", "Un.\nDeux. Trois.",
                 id="complete-the-article-with-a-sentence"),
    # 12, art. 2 de DLR5L17N51504:seance.
    pytest.param("Un.\nDeux.", "Au début, ajouter l'alinéa suivant :\n« Zéro. »", "Zéro.\nUn.\nDeux.",
                 id="paragraph-at-the-beginning-of-the-article"),
    # CE70 : le dernier » ferme à la fois la citation du projet et celle de l'amendement.
    pytest.param("Les mots : « réduire » sont remplacés par les mots : « tendre vers » ; le reste est supprimé.",
                 "À l'alinéa 1, supprimer les mots : « sont remplacés par les mots : « tendre vers » ».",
                 "Les mots : « réduire » ; le reste est supprimé.", id="cited-words-ending-with-a-quotation"),
])
def test_wording(article: str, instruction: str, expected: str) -> None:
    assert project_all(article, instruction).text == expected
