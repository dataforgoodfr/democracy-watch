"""Choix et ordre des amendements à appliquer, lecture de l'article visé."""

import pytest

from projection.algorithms.leximpact.amendements import (
    TargetedArticle,
    TargetPosition,
    get_examination_sort_key,
    parse_targeted_article,
    select_amendements_to_apply,
)


def amendement(uid, sort="Adopté", **fields):
    return {"uid": uid, "sort": sort, **fields}


def test_select_amendements_to_apply():
    amendements = [
        amendement("rejete", sort="Rejeté", tri_amendement="a"),
        amendement("second", tri_amendement="c"),
        amendement("sous", tri_amendement="a", parent_uid="second"),
        amendement("premier", tri_amendement="b", id_identique="7"),
        amendement("identique", tri_amendement="b", id_identique="7"),
        amendement("sans_tri"),
    ]
    selected = select_amendements_to_apply(amendements)
    assert [a["uid"] for a in selected] == ["premier", "second", "sans_tri"]


def test_select_keeps_first_examined_identical():
    """D'une série d'identiques, on garde le premier examiné, pas le premier de la liste."""
    amendements = [
        amendement("examine_apres", tri_amendement="c", id_identique="7"),
        amendement("autre", tri_amendement="b"),
        amendement("examine_avant", tri_amendement="a", id_identique="7"),
    ]
    selected = select_amendements_to_apply(amendements)
    assert [a["uid"] for a in selected] == ["examine_avant", "autre"]


def test_get_examination_sort_key():
    assert get_examination_sort_key(amendement("A", tri_amendement="b", numero_ordre=3)) == ("b", 3)
    # sans ordre d'examen : rangé après toutes les lettres
    assert get_examination_sort_key(amendement("B")) == ("~", 0)


@pytest.mark.parametrize(
    ("article_vise", "expected"),
    [
        ("ART. PREMIER", TargetedArticle(TargetPosition.ON_ARTICLE, "ART. PREMIER", "1")),
        ("ART. 5 BIS", TargetedArticle(TargetPosition.ON_ARTICLE, "ART. 5 BIS", "5 BIS")),
        (
            "APRÈS ART. PREMIER",
            TargetedArticle(TargetPosition.AFTER_ARTICLE, "ART. PREMIER", "1"),
        ),
        ("AVANT ART. 3", TargetedArticle(TargetPosition.BEFORE_ARTICLE, "ART. 3", "3")),
        ("TITRE", None),
        (None, None),
    ],
)
def test_parse_targeted_article(article_vise, expected):
    assert parse_targeted_article(article_vise) == expected
