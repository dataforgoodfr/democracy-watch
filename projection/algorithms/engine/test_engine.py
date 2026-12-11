from itertools import count

import pytest

from projection.algorithms.engine import Engine, to_amendment
from projection.algorithms.engine.actions import (
    DeleteArticle,
    DeleteLines,
    DeleteTail,
    DeleteWords,
    InsertLines,
    InsertWords,
    ReplaceWords,
    RewriteArticle,
    RewriteLines,
    RewriteTail,
)
from projection.algorithms.engine.reading import read_all
from projection.algorithms.engine.usecases import replay

LINES = ["Le maire agit. Il rend compte au conseil.", "Le délai est de deux mois.", "Fin."]
FIRST, SECOND, LAST = LINES
TEXTS = {"2": LINES}
UIDS = count()


def amendment(
    body,
    label="ART. 2",
    date=None,
    sort="Adopté",
    parent_uid=None,
    uid=None,
    rank=None,
    series=None,
):
    """Un amendement dont chaque ligne de `body` devient un paragraphe."""
    return {
        "uid": uid or f"AM{next(UIDS):06}",
        "article_vise": label,
        "dispositif": "".join(f"<p>{line}</p>" for line in body.split("\n")),
        "sort": sort,
        "parent_uid": parent_uid,
        "date_sort": date,
        "tri_amendement": rank,
        "id_identique": series,
    }


def project(*bodies, lines=LINES):
    amendments = [amendment(body) if isinstance(body, str) else body for body in bodies]
    return Engine().predict([{"numero": "2", "lignes": list(lines)}], amendments)[0]["lignes"]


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
        ("Supprimer l’article.", []),
        (
            "Aux alinéas 1 et 2, substituer au mot : « Le » le mot : « Ce ».",
            ["Ce maire agit. Il rend compte au conseil.", "Ce délai est de deux mois.", LAST],
        ),
        ("Supprimer le dernier alinéa.", [FIRST, SECOND]),
        # Un bloc dont les alinéas ne sont pas tous entre guillemets, numérotation comprise.
        (
            "Rédiger ainsi cet article :\nI. – Le code est ainsi modifié :\n1° Un ;\nII. – Fin.",
            ["I. – Le code est ainsi modifié :", "1° Un ;", "II. – Fin."],
        ),
        # Un texte de loi cité, au passif, ne clôt pas le bloc.
        (
            "Rédiger ainsi cet article :\nLe code est ainsi modifié :\n"
            "1° Au premier alinéa, après le mot : « a », sont insérés les mots : « b » ;\n2° Fin.",
            [
                "Le code est ainsi modifié :",
                "1° Au premier alinéa, après le mot : « a », sont insérés les mots : « b » ;",
                "2° Fin.",
            ],
        ),
        (
            "Rédiger ainsi cet article :\n"
            "À l’article 3, après le mot : « a », est inséré le mot : « b ».",
            ["À l’article 3, après le mot : « a », est inséré le mot : « b »."],
        ),
        # Écarts de frappe.
        (
            "A l’alinéa 2, substituer au pourcentage : « deux » , le pourcentage : « trois ».",
            [FIRST, "Le délai est de trois mois.", LAST],
        ),
        ("Supprimer la mention : « Le délai est ».", [FIRST, "de deux mois.", LAST]),
        # Plusieurs instructions.
        (
            "I. – Supprimer l’alinéa 1.\nII. – En conséquence, supprimer l’alinéa 3.",
            [SECOND],
        ),
        (
            "Après l’alinéa 1, insérer l’alinéa suivant :\nA.\nSupprimer l’alinéa 3.",
            [FIRST, "A.", SECOND],
        ),
        # Renvois à l'instruction précédente.
        (
            "En conséquence, au même alinéa 2, substituer au mot : « deux » le mot : « trois ».",
            [FIRST, "Le délai est de trois mois.", LAST],
        ),
        (
            "En conséquence à l’alinéa 2, supprimer les mots : « de deux mois ».",
            [FIRST, "Le délai est.", LAST],
        ),
        (
            "I. – À l’alinéa 2, substituer au mot : « deux » le mot : « trois ».\n"
            "II. – Au même alinéa, après le mot : « trois », insérer le mot : « longs ».",
            [FIRST, "Le délai est de trois longs mois.", LAST],
        ),
        (
            "I. – À la dernière phrase de l’alinéa 1, substituer au mot : « conseil » le mot : "
            "« peuple ».\nII. – À la même phrase, après le mot : « rend », "
            "insérer le mot : « aussi ».",
            ["Le maire agit. Il rend aussi compte au peuple.", SECOND, LAST],
        ),
        (
            "I. – À l’alinéa 1, substituer au mot : « Le » le mot : « Ce ».\n"
            "II. – Procéder à la même substitution à l’alinéa 2.",
            ["Ce maire agit. Il rend compte au conseil.", "Ce délai est de deux mois.", LAST],
        ),
    ],
)
def test_formulations(body, expected):
    assert project(body) == expected


@pytest.mark.parametrize(
    "body",
    [
        "À l’alinéa 2, supprimer le mot : « mo ».",  # ancre au milieu d'un mot
        "Substituer aux alinéas 1 et 3 l’alinéa suivant :\n« A. »",  # non contigus
        "Après les alinéas 1 et 2, insérer l’alinéa suivant :\n« A. »",
        "Supprimer l’article 3.",  # pas l'article visé
        "Supprimer l’alinéa 2 sauf le dimanche.",  # formulation non reconnue en entier
        # Après une insertion, « le même alinéa » est l'ancien ou le nouveau.
        "I. – Après l’alinéa 1, insérer l’alinéa suivant :\n« A. »\n"
        "II. – Au même alinéa, supprimer le mot : « deux ».",
        "I. – Supprimer l’alinéa 1.\nII. – Faire autre chose.",  # tout ou rien
    ],
)
def test_refusals(body):
    assert project(body) == LINES


@pytest.mark.parametrize(
    ("body", "action"),
    [
        ("Substituer au mot : « deux » le mot : « trois ».", ReplaceWords),
        ("Rédiger ainsi la dernière phrase de l’alinéa 1 : « Il agit. »", ReplaceWords),
        ("Supprimer les mots : « de deux mois ».", DeleteWords),
        ("Supprimer la dernière phrase de l’alinéa 1.", DeleteWords),
        ("Compléter l’alinéa 2 par les mots : « au plus ».", InsertWords),
        ("Après le mot : « est », rédiger ainsi la fin de l’alinéa 2 : « libre. »", RewriteTail),
        ("Après le mot : « est », supprimer la fin de l’alinéa 2.", DeleteTail),
        ("Rédiger ainsi l’alinéa 2 :\n« Le délai est libre. »", RewriteLines),
        ("Supprimer l’alinéa 2.", DeleteLines),
        ("Après l’alinéa 1, insérer l’alinéa suivant :\n« A. »", InsertLines),
        ("Rédiger ainsi cet article :\n« A. »", RewriteArticle),
        ("Supprimer cet article.", DeleteArticle),
    ],
)
def test_each_formula_is_read_as_one_action(body, action):
    [(_, read)] = read_all(body.split("\n"), "2")
    assert type(read) is action


def test_a_repetition_keeps_the_kind_of_the_previous_action():
    first = "À l’alinéa 2, supprimer le mot : « deux »."
    same = read_all([first, "Procéder à la même suppression à l’alinéa 3."], "2")[1][1]
    other = read_all([first, "Procéder à la même substitution à l’alinéa 3."], "2")[1][1]

    assert same == DeleteWords((3,), None, "deux", None)
    assert other is None


def test_deleted_article_is_restored():
    deleted = [{"numero": "2", "lignes": [], "supprime": True}]
    body = "Rétablir cet article dans la rédaction suivante :\n« A. »"
    assert Engine().predict(deleted, [amendment(body)]) == [
        {"numero": "2", "lignes": ["A."], "supprime": False}
    ]


def test_a_table_row_is_a_line():
    table = amendment("Rédiger ainsi l’alinéa 3 :\n«")
    table["dispositif"] += "<table><tr><td>Moins de 500</td><td>10,7</td></tr>"
    table["dispositif"] += "<tr><td><p>Plus</p></td><td>12 »</td></tr></table>"
    assert project(table) == [FIRST, SECOND, "Moins de 500 10,7", "Plus 12"]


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
    assert Engine().predict(entree, amendments) == [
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


def test_subamendment_changes_the_words_of_its_parent():
    parent = amendment(
        "À l’alinéa 2, substituer au mot :\n« deux »\nle mot :\n« trois ».", uid="AM1"
    )
    child = amendment(
        "À la fin, substituer au mot :\n« trois »\nle mot :\n« quatre ».", parent_uid="AM1"
    )
    assert project(parent, child) == [FIRST, "Le délai est de quatre mois.", LAST]

    [patch] = replay(TEXTS, map(to_amendment, [parent, child])).patches
    assert patch.subamendments == (child["uid"],)


def test_unreadable_subamendment_leaves_words_aside_but_not_blocks():
    words = amendment("Supprimer le mot : « deux ».", uid="AM1")
    block = amendment("Supprimer l’alinéa 3.", uid="AM2")
    children = [amendment("Sous-amendement.", parent_uid=uid) for uid in ("AM1", "AM2")]
    assert project(words, block, *children) == [FIRST, SECOND]


def test_date_ties_are_broken_by_rank():
    ranked = [
        amendment(f"Supprimer l’alinéa {n}.", uid=uid, date="2025-01-01", rank=rank)
        for n, uid, rank in ((2, "B", "1"), (3, "A", "2"))
    ]
    assert [p.uid for p in replay(TEXTS, map(to_amendment, ranked)).patches] == ["B", "A"]


def test_projection_does_not_depend_on_input_order():
    amendments = [
        amendment(f"Rédiger ainsi l’alinéa 3 :\n« {uid}. »", uid=uid, date="2025-01-01")
        for uid in ("A", "B")
    ]
    assert project(*amendments) == project(*reversed(amendments)) == [FIRST, SECOND, "A."]


def test_a_series_is_voted_once_whatever_its_text():
    series = [amendment(f"Supprimer l’alinéa {n}.", series="S", rank=str(n)) for n in (3, 2)]
    assert project(*series) == [FIRST, LAST]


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
    assert len(Engine().predict([], [amendment(body, label="APRÈS ART. 2")])) == 0


def test_article_about_a_code_chapter_is_created():
    body = "Au chapitre III du code, il est inséré un article."
    assert len(Engine().predict([], [amendment(body, label="APRÈS ART. 2")])) == 1
