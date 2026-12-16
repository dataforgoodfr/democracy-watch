import pytest

from projection.algorithms.base import Change, Preview
from projection.algorithms.engine import Engine
from projection.eval.formats import tracked, untracked

LINES = ["Le maire agit. Il rend compte au conseil.", "Le délai est de deux mois.", "Fin."]
FIRST, SECOND, LAST = LINES


def amendment(body, label="ART. 2", date=None, sort="Adopté", parent_uid=None, uid=None):
    """Un amendement dont chaque ligne de `body` devient un paragraphe."""
    return {
        "uid": uid,
        "article_vise": label,
        "dispositif": "".join(f"<p>{line}</p>" for line in body.split("\n")),
        "sort": sort,
        "parent_uid": parent_uid,
        "date_sort": date,
    }


def predict(entree, amendments):
    """La prédiction au format du corpus."""
    return [untracked(a) for a in Engine().predict([tracked(a) for a in entree], amendments)]


def project(*bodies, lines=LINES):
    amendments = [amendment(body) if isinstance(body, str) else body for body in bodies]
    return predict([{"numero": "2", "lignes": list(lines)}], amendments)[0]["lignes"]


@pytest.mark.parametrize(
    ("body", "expected"),
    [
        # Mots situés par une ancre, citations sur plusieurs paragraphes.
        (
            "À l’alinéa 2, substituer au mot :\n« deux »\nle mot :\n« trois ».",
            [FIRST, "Le délai est de trois mois.", LAST],
        ),
        (
            "Au deuxième alinéa, après le mot : « de », insérer les mots : « plus de ».",
            [FIRST, "Le délai est de plus de deux mois.", LAST],
        ),
        (
            "À l’alinéa 2, avant le mot : « mois », insérer le mot : « longs ».",
            [FIRST, "Le délai est de deux longs mois.", LAST],
        ),
        ("Supprimer les mots : « de deux mois ».", [FIRST, "Le délai est.", LAST]),
        (
            "Après le mot : « est », rédiger ainsi la fin de l’alinéa 2 : « libre. »",
            [FIRST, "Le délai est libre.", LAST],
        ),
        (
            "Après le mot : « est », supprimer la fin de l’alinéa 2.",
            [FIRST, "Le délai est.", LAST],
        ),
        # Début et fin.
        (
            "Compléter l’alinéa 2 par les mots : « au plus ».",
            [FIRST, "Le délai est de deux mois au plus.", LAST],
        ),
        (
            "Au début de l’alinéa 2, insérer les mots : « En principe, ».",
            [FIRST, "En principe, le délai est de deux mois.", LAST],
        ),
        # Phrases.
        (
            "Supprimer la dernière phrase de l’alinéa 1.",
            ["Le maire agit.", SECOND, LAST],
        ),
        (
            "Rédiger ainsi la première phrase de l’alinéa 1 : « Le préfet agit. »",
            ["Le préfet agit. Il rend compte au conseil.", SECOND, LAST],
        ),
        (
            "Après la première phrase de l’alinéa 1, insérer la phrase suivante : « Il vote. »",
            ["Le maire agit. Il vote. Il rend compte au conseil.", SECOND, LAST],
        ),
        (
            "Compléter l’alinéa 2 par une phrase ainsi rédigée :\n« Il court. »",
            [FIRST, "Le délai est de deux mois. Il court.", LAST],
        ),
        # Alinéas entiers.
        ("Supprimer les alinéas 1 et 2.", [LAST]),
        ("Rédiger ainsi l’alinéa 2 :\n« Nouveau. »", [FIRST, "Nouveau.", LAST]),
        (
            "Substituer aux alinéas 1 à 2 les deux alinéas suivants :\n« A.\n« B. »",
            ["A.", "B.", LAST],
        ),
        ("Après l’alinéa 1, insérer l’alinéa suivant :\n« A. »", [FIRST, "A.", SECOND, LAST]),
        ("Avant l’alinéa 1, insérer l’alinéa suivant :\n« A. »", ["A.", *LINES]),
        ("Compléter cet article par l’alinéa suivant :\n« A. »", [*LINES, "A."]),
        ("Rédiger ainsi l’article 2 :\n« A. »", ["A."]),
        ("Supprimer cet article.", []),
        (
            "Aux alinéas 1 et 2, substituer au mot : « Le » le mot : « Ce ».",
            ["Ce maire agit. Il rend compte au conseil.", "Ce délai est de deux mois.", LAST],
        ),
        ("Supprimer le dernier alinéa.", [FIRST, SECOND]),
        # Plusieurs instructions.
        (
            "I. – Supprimer l’alinéa 1.\nII. – En conséquence, supprimer l’alinéa 3.",
            [SECOND],
        ),
    ],
)
def test_formulations(body, expected):
    assert project(body) == expected


@pytest.mark.parametrize(
    "body",
    [
        "Supprimer le mot : « Le ».",  # ancre présente deux fois
        "À l’alinéa 2, supprimer le mot : « mo ».",  # ancre au milieu d'un mot
        "Supprimer l’alinéa 9.",
        "Substituer aux alinéas 1 et 3 l’alinéa suivant :\n« A. »",  # non contigus
        "Après les alinéas 1 et 2, insérer l’alinéa suivant :\n« A. »",
        "Supprimer l’article 3.",  # pas l'article visé
        "Rétablir cet article dans la rédaction suivante :\n« A. »",
        "Supprimer l’alinéa 2 sauf le dimanche.",  # formulation non reconnue en entier
        "I. – Supprimer l’alinéa 1.\nII. – Faire autre chose.",  # tout ou rien
        "I. – Supprimer l’alinéa 1.\nII. – Supprimer le mot : « absent ».",
    ],
)
def test_refusals(body):
    assert project(body) == LINES


def test_content_outside_paragraphs_is_refused():
    outside = amendment("Supprimer cet article.")
    outside["dispositif"] += "<table></table>"
    assert project(outside) == LINES


def test_ordinal_picks_one_of_several_occurrences():
    body = "Supprimer la seconde occurrence du mot : « très »."
    assert project(body, lines=["Un très très long délai."]) == ["Un très long délai."]


def test_quotation_marks_and_numbering_stay_around_insertions():
    lines = ["« 1° Le maire agit. »"]
    body = "I. – Au début de l’alinéa 1, insérer les mots : « Seul, ».\n"
    body += "II. – Compléter l’alinéa 1 par les mots : « sans délai »."
    assert project(body, lines=lines) == ["« 1° Seul, le maire agit sans délai. »"]


def test_numbers_keep_pointing_at_the_original_alineas():
    assert project(
        "Après l’alinéa 1, insérer l’alinéa suivant :\n« A. »",
        "Supprimer l’alinéa 2.",
        "Après l’alinéa 2, insérer l’alinéa suivant :\n« B. »",
    ) == [FIRST, "A.", "B.", LAST]


def test_rewritten_text_is_not_modified_again():
    assert project(
        "Rédiger ainsi l’alinéa 2 :\n« Un mois. »",
        "À l’alinéa 2, substituer au mot : « mois » le mot : « an ».",
    ) == [FIRST, "Un mois.", LAST]
    assert project("Rédiger ainsi cet article :\n« A. »", "Supprimer cet article.") == ["A."]


def test_amendments_follow_their_dates():
    late = amendment("Rédiger ainsi l’alinéa 3 :\n« Tard. »", date="2025-02-01")
    early = amendment("Rédiger ainsi l’alinéa 3 :\n« Tôt. »", date="2025-01-01")
    assert project(late, early) == [FIRST, SECOND, "Tôt."]


def test_only_adopted_amendments_apply():
    assert (
        project(
            amendment("Supprimer cet article.", sort="Rejeté"),
            amendment("Supprimer cet article.", parent_uid="AM1"),
        )
        == LINES
    )


def test_new_articles_are_created_once_and_never_from_an_instruction():
    entree = [{"numero": "2", "lignes": LINES}, {"numero": "3", "lignes": []}]
    amendments = [
        amendment("Un article de plus.", label="APRÈS ART. 2"),
        amendment("Un article de plus.", label="APRÈS ART. 2"),
        amendment("Supprimer l’alinéa 4.", label="AVANT ART. 2"),
        amendment("Supprimer cet article.", label="ART. 3"),
    ]
    assert predict(entree, amendments) == [
        *entree,
        {"numero": None, "lignes": ["Un article de plus."], "supprime": False},
    ]


@pytest.mark.parametrize(
    ("line", "body", "expected"),
    [
        # Ponctuation.
        (
            "Le maire agit ;",
            "Compléter l’alinéa 1 par les mots : « , sous réserve ; ».",
            "Le maire agit, sous réserve ;",
        ),
        (
            "Il agit.",
            "Compléter l’alinéa 1 par les mots : « sans délai. ».",
            "Il agit sans délai.",
        ),
        ("Des moyens, humains.", "Supprimer le mot : « humains ».", "Des moyens."),
        # La fin d'une citation.
        (
            "Les mots : « un an ou plus » sont supprimés.",
            "Après le mot : « un », rédiger ainsi la fin de l’alinéa 1 : « mois ».",
            "Les mots : « un mois » sont supprimés.",
        ),
        # Numérotations et majuscules.
        *(
            (
                f"{mark} L’État agit.",
                "Au début de l’alinéa 1, insérer les mots : « Seul, ».",
                f"{mark} Seul, l’État agit.",
            )
            for mark in ("iii)", "aa)", "a bis)", "A. –", "1. –")
        ),
        (
            "Paris agit.",
            "Au début de l’alinéa 1, insérer les mots : « Seul, ».",
            "Seul, Paris agit.",
        ),
        # Découpage en phrases.
        (
            "Voir l’art. L. 12 du code. Être ici.",
            "Supprimer la dernière phrase de l’alinéa 1.",
            "Voir l’art. L. 12 du code.",
        ),
    ],
)
def test_typography(line, body, expected):
    assert project(body, lines=[line]) == [expected]


def test_subamended_words_are_left_aside_but_not_blocks():
    words = amendment("Supprimer le mot : « deux ».", uid="AM1")
    block = amendment("Supprimer l’alinéa 3.", uid="AM2")
    children = [amendment("Sous-amendement.", parent_uid=uid) for uid in ("AM1", "AM2")]
    twin = amendment("Supprimer le mot : « deux ».", uid="AM3", date="2025-01-01")
    assert project(twin, words, block, *children) == [FIRST, SECOND]


@pytest.mark.parametrize(
    "body",
    [
        "I. – Supprimer l’alinéa 4.",
        "Au titre III, substituer au mot :",
        "Au titre du chapitre II, après le mot :",
        "Chapitre IV : Dispositions diverses.",
        "Section 2",
        "Insérer la division et l’intitulé suivants :",
        "À la première phrase, supprimer le mot :",
    ],
)
def test_instructions_do_not_create_articles(body):
    assert len(predict([], [amendment(body, label="APRÈS ART. 2")])) == 0


def test_article_about_a_code_chapter_is_created():
    body = "Au chapitre III du code, il est inséré un article."
    assert len(predict([], [amendment(body, label="APRÈS ART. 2")])) == 1


def preview(body, **fields):
    return Engine().preview([tracked({"numero": "2", "lignes": LINES})], amendment(body, **fields))


def test_preview_gives_the_changed_alineas():
    assert preview("À l’alinéa 2, substituer au mot : « deux », le mot : « trois ».") == Preview(
        (Change("2", 2, None, SECOND, "Le délai est de trois mois."),)
    )


def test_preview_places_an_added_alinea():
    changes = preview("Après l’alinéa 1, insérer l’alinéa suivant :\n« Un. »").changes

    assert changes == (Change("2", None, 1, None, "Un."),)


def test_preview_of_a_new_article():
    changes = preview("Un article.", label="APRÈS ART. 2").changes

    assert changes == (Change(None, None, None, None, "Un article."),)


def test_preview_says_why_nothing_changes():
    result = preview("Supprimer le mot : « absent ».")

    assert (result.changes, result.reason) == ((), "citation_absente")
    assert result.instruction == "Supprimer le mot : « absent »."
    assert preview("Supprimer cet article.", parent_uid="A0").reason == "sous_amendement"


def test_preview_treats_a_deleted_article_as_empty():
    entree = [tracked({"numero": "2", "lignes": LINES, "supprime": True})]
    result = Engine().preview(entree, amendment("Supprimer l’alinéa 3."))

    assert (result.changes, result.reason) == ((), "article_introuvable")


def test_alineas_keep_their_id_and_new_lines_have_none():
    entree = [tracked({"numero": "2", "lignes": LINES})]
    amendments = [
        amendment("Après l’alinéa 1, insérer l’alinéa suivant :\n« Un. »", date="1"),
        amendment("Supprimer l’alinéa 3.", date="2"),
    ]
    alineas = Engine().predict(entree, amendments)[0]["alineas"]
    assert [a["id"] for a in alineas] == [1, None, 2, *range(4, len(LINES) + 1)]
