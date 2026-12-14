"""Tests de /projections, sans appel à Tricoteuses."""

import pytest
import requests
from fastapi.testclient import TestClient

from backend.api.app import projections
from backend.api.app.api import app
from projection.algorithms import Algorithm
from projection.datasources import tricoteuses

TEXT = tricoteuses.Text(
    "PIONANR5L17B0001",
    "Proposition de loi test",
    (
        tricoteuses.Article(
            "PREMIER",
            ("Le délai est de deux mois.", "La demande est écrite.", "Le préfet peut refuser."),
        ),
        tricoteuses.Article("2", (), inchange=True),
    ),
)


def amendment(uid, *paragraphs, parent=None):
    return tricoteuses.Amendement(
        uid=uid,
        numero=uid,
        texte_ref=TEXT.uid,
        article_vise="ART. 1ER",
        alinea=None,
        dispositif="".join(f"<p>{p}</p>" for p in paragraphs),
        parent_uid=parent,
        tri_amendement=None,
        date_sort=None,
        sort="Rejeté",
        auteur=f"Auteur de {uid}",
    )


AMENDMENTS = [
    amendment("CE1", "À l’alinéa 1, substituer au mot : « deux », le mot : « trois »."),
    amendment("CE2", "Après l’alinéa 2, insérer l’alinéa suivant :", "« Elle est motivée. »"),
    amendment("CE3", "Supprimer cet article."),
    amendment("CE4", "Rédiger autrement, sans dire comment."),
    amendment("CE5", "Sans effet propre.", parent="CE1"),
]


@pytest.fixture
def calls(monkeypatch):
    """Tricoteuses remplacé par TEXT et AMENDMENTS ; compte les appels."""
    projections.read_text.cache_clear()
    projections._amendments.clear()
    counted = {"text": 0, "amendments": 0}

    def read_text(uid):
        counted["text"] += 1
        if uid != TEXT.uid:
            raise tricoteuses.TextNotFound(uid)
        return TEXT

    def text_amendements(uid):
        counted["amendments"] += 1
        return AMENDMENTS

    monkeypatch.setattr(tricoteuses, "read_text", read_text)
    monkeypatch.setattr(tricoteuses, "text_amendements", text_amendements)
    return counted


def get(**params):
    return TestClient(app).get("/projections", params={"text_uid": TEXT.uid, **params})


def changes(body, uid):
    return next(a["changes"] for a in body["amendments"] if a["uid"] == uid)


def test_alineas_have_stable_ids(calls):
    body = get(algorithm="engine").json()

    assert body["articles"][0]["alineas"][2] == {
        "id": "PIONANR5L17B0001:PREMIER:3",
        "text": "Le préfet peut refuser.",
    }
    assert body["articles"][1] == {
        "number": "2",
        "deleted": False,
        "unchanged": True,
        "alineas": [],
    }


def test_each_amendment_is_projected_alone(calls):
    body = get(algorithm="engine").json()

    assert changes(body, "CE1") == [
        {
            "article": "PREMIER",
            "alinea_id": "PIONANR5L17B0001:PREMIER:1",
            "inserted_after": None,
            "before": "Le délai est de deux mois.",
            "after": "Le délai est de trois mois.",
            "segments": [
                ["=", "Le délai est de"],
                ["-", " deux"],
                ["+", " trois"],
                ["=", " mois."],
            ],
        }
    ]
    [inserted] = changes(body, "CE2")
    assert (inserted["alinea_id"], inserted["inserted_after"], inserted["after"]) == (
        None,
        "PIONANR5L17B0001:PREMIER:2",
        "Elle est motivée.",
    )
    assert [c["after"] for c in changes(body, "CE3")] == [None, None, None]
    assert changes(body, "CE4") == []


def test_unapplied_amendments_say_why(calls):
    body = get(algorithm="engine").json()
    reasons = {a["uid"]: (a["reason"], a["instruction"]) for a in body["amendments"]}

    assert reasons["CE1"] == (None, None)
    assert reasons["CE4"] == ("non_compris", "Rédiger autrement, sans dire comment.")
    assert reasons["CE5"] == ("sous_amendement", None)


def test_identity_changes_nothing(calls):
    body = get(algorithm="identity").json()

    assert all(a["changes"] == [] for a in body["amendments"])


def test_text_is_read_once(calls):
    get(algorithm="engine")
    get(algorithm="engine")

    assert calls == {"text": 1, "amendments": 1}


def test_unknown_algorithm(calls):
    assert get(algorithm="nope").status_code == 422


def test_unknown_text(calls):
    response = TestClient(app).get("/projections", params={"text_uid": "PIONANR5L17B9999"})

    assert response.status_code == 404


def test_tricoteuses_down(calls, monkeypatch):
    def down(uid):
        raise requests.ConnectionError

    monkeypatch.setattr(tricoteuses, "read_text", down)

    assert get().status_code == 502


def test_lists_algorithms():
    body = TestClient(app).get("/projections/algorithms").json()

    assert body["default"] == "identity"
    assert {"identity", "engine"} <= set(body["names"])


def test_amendments_carry_their_author(calls):
    assert get(algorithm="identity").json()["amendments"][0]["author"] == "Auteur de CE1"


def test_an_amendment_that_crashes_the_algorithm_does_not_break_the_others(calls, monkeypatch):
    class Fragile(Algorithm):
        name = "fragile"

        def predict(self, entree, amendements):
            if any(a["uid"] == "CE3" for a in amendements):
                raise ValueError("dispositif inattendu")
            return entree

    monkeypatch.setattr(projections, "all_algorithms", lambda: [Fragile()])
    response = get(algorithm="fragile")

    assert response.status_code == 200
    reasons = {a["uid"]: a["reason"] for a in response.json()["amendments"]}
    assert (reasons["CE3"], reasons["CE1"]) == ("erreur", None)
