from fastapi.testclient import TestClient

from projection.algorithms.identity import Identity
from projection.tools.viewer import app as viewer

STEP = {
    "id": "D1:commission",
    "titre": "Une loi",
    "etape": "commission",
    "entree": {
        "ref": "T1",
        "articles": [{"numero": "PREMIER", "lignes": ["Le chat dort."]}],
    },
    "sortie": {
        "ref": "T2",
        "articles": [{"numero": "PREMIER", "lignes": ["Le chien dort."]}],
    },
    "amendements": [
        {
            "uid": "A1",
            "numero": "CL1",
            "sort": "Adopté",
            "article_vise": "ART. PREMIER",
            "parent_uid": None,
            "tri_amendement": "a",
            "dispositif": "<p>Remplacer &laquo; chat &raquo;</p>",
        },
        {
            "uid": "A2",
            "numero": "CL2",
            "sort": "Rejeté",
            "article_vise": "APRÈS ART. PREMIER",
            "parent_uid": None,
            "tri_amendement": "b",
            "dispositif": "",
        },
    ],
}


def client(monkeypatch):
    for cached in (
        viewer.steps,
        viewer.algorithms,
        viewer.prediction,
        viewer.scores,
        viewer.single_prediction,
    ):
        cached.cache_clear()
    monkeypatch.setattr(viewer, "steps", lambda: {STEP["id"]: STEP})
    monkeypatch.setattr(viewer, "algorithms", lambda: {"identity": Identity()})
    return TestClient(viewer.app)


def test_diff_compares_words():
    assert viewer.diff("Le chat dort.", "Le chien dort.") == [
        {"t": "=", "s": "Le "},
        {"t": "-", "s": "chat "},
        {"t": "+", "s": "chien "},
        {"t": "=", "s": "dort."},
    ]


def test_targeted_number_ignores_new_articles():
    assert viewer.targeted_number(STEP["amendements"][0]) == "1"
    assert viewer.targeted_number(STEP["amendements"][1]) is None


def test_plain_strips_html():
    text = viewer.plain("<p>Remplacer &laquo; chat &raquo;</p><p>Fin</p>")
    assert text == "Remplacer « chat »\nFin"


def test_step_and_article(monkeypatch):
    c = client(monkeypatch)
    [article] = c.get("/api/etape", params={"version": "identity", "step": STEP["id"]}).json()[
        "articles"
    ]
    assert article["id"] == "1" and article["touche"] and not article["exact"]
    assert article["nb_amendements"] == 1
    detail = c.get(
        "/api/article", params={"version": "identity", "step": STEP["id"], "article": "1"}
    ).json()
    assert detail["effet"] == [{"t": "=", "s": "Le chat dort."}]
    assert [x["numero"] for x in detail["amendements"]] == ["CL1"]
    assert detail["amendements"][0]["dispositif"] == "Remplacer « chat »"


def test_unknown_step_is_404(monkeypatch):
    c = client(monkeypatch)
    assert c.get("/api/etape", params={"version": "identity", "step": "x"}).status_code == 404


def chien(alinea):
    return {**alinea, "text": alinea["text"].replace("chat", "chien")}


class OnlyAdopted(Identity):
    """Remplace « chat » par « chien » si un amendement adopté le demande."""

    def predict(self, entree, amendements):
        if not any(a["sort"] == "Adopté" and "chat" in a["dispositif"] for a in amendements):
            return entree
        return [{**a, "alineas": list(map(chien, a["alineas"]))} for a in entree]


def test_amendement_alone(monkeypatch):
    c = client(monkeypatch)
    monkeypatch.setattr(viewer, "algorithms", lambda: {"fake": OnlyAdopted()})
    params = {"version": "fake", "step": STEP["id"], "article": "1"}
    adopted = c.get("/api/amendement", params={**params, "uid": "A1"}).json()
    assert not adopted["inchange"] and adopted["ecart"] == [{"t": "=", "s": "Le chien dort."}]
    rejected = c.get("/api/amendement", params={**params, "uid": "A2"}).json()
    assert rejected["inchange"]
    assert c.get("/api/amendement", params={**params, "uid": "x"}).status_code == 404


def test_single_prediction_forces_adoption_and_adds_parent(monkeypatch):
    client(monkeypatch)
    sub = {**STEP["amendements"][1], "uid": "S1", "parent_uid": "A1", "sort": "Rejeté"}
    step = {**STEP, "amendements": [*STEP["amendements"], sub]}
    monkeypatch.setattr(viewer, "steps", lambda: {step["id"]: step})
    seen = []
    monkeypatch.setattr(Identity, "predict", lambda self, entree, a: seen.append(a) or entree)
    viewer.single_prediction("identity", step["id"], "S1")
    assert [(a["uid"], a["sort"]) for a in seen[0]] == [("A1", "Adopté"), ("S1", "Adopté")]


def test_versions_regex_v1_first_then_production(monkeypatch):
    names = ["regex_v0", "identity", "regex_v1"]
    monkeypatch.setattr(viewer, "algorithms", lambda: dict.fromkeys(names))
    assert viewer.versions() == ["regex_v1", "identity", "regex_v0"]


def test_versions_production_first_without_regex_v1(monkeypatch):
    monkeypatch.setattr(viewer, "algorithms", lambda: dict.fromkeys(["regex_v0", "identity"]))
    assert viewer.versions() == ["identity", "regex_v0"]


def test_compare_lines_numbers_alineas_and_marks_changes():
    entree, predit = viewer.compare_lines(["Fixe.", "Le chat dort."], ["Fixe.", "Le chien dort."])
    assert entree[0] == {"numero": 1, "touche": False, "segments": [{"t": "=", "s": "Fixe."}]}
    assert entree[1] == {
        "numero": 2,
        "touche": True,
        "segments": [{"t": "=", "s": "Le "}, {"t": "-", "s": "chat "}, {"t": "=", "s": "dort."}],
    }
    assert predit[1]["segments"] == [
        {"t": "=", "s": "Le "},
        {"t": "+", "s": "chien "},
        {"t": "=", "s": "dort."},
    ]


def petit(alinea):
    return {**alinea, "text": alinea["text"].replace("chien", "petit chien")}


class SubAndNewFake(OnlyAdopted):
    """Applique aussi un sous-amendement et la création d'un nouvel article."""

    def predict(self, entree, amendements):
        articles = super().predict(entree, amendements)
        if any("petit" in a["dispositif"] for a in amendements):
            articles = [{**a, "alineas": list(map(petit, a["alineas"]))} for a in articles]
        if any(a["article_vise"] == "APRÈS ART. PREMIER" for a in amendements):
            created = {"numero": None, "alineas": [{"id": None, "text": "Article créé."}]}
            articles = [*articles, created]
        return articles


def test_simple_endpoints_and_sub_amendement(monkeypatch):
    c = client(monkeypatch)
    sub = {
        **STEP["amendements"][0],
        "uid": "S1",
        "numero": "CS1",
        "sort": "Rejeté",
        "parent_uid": "A1",
        "dispositif": "<p>Ajouter &laquo; petit &raquo;</p>",
    }
    step = {**STEP, "amendements": [*STEP["amendements"], sub]}
    monkeypatch.setattr(viewer, "steps", lambda: {step["id"]: step})
    monkeypatch.setattr(viewer, "algorithms", lambda: {"fake": SubAndNewFake()})

    assert c.get("/simple").status_code == 200
    assert c.get("/api/simple/etapes").json()[0]["nb_sous_amendements"] == 1
    assert len(c.get("/api/simple/etape", params={"step": step["id"]}).json()["amendements"]) == 3

    params = {"version": "fake", "step": step["id"]}
    with_sub = c.get("/api/simple/projection", params={**params, "uid": "S1"}).json()
    assert with_sub["amendement"]["numero"] == "CL1"
    assert with_sub["sous_amendement"]["numero"] == "CS1"
    assert [s["numero"] for s in with_sub["sous_amendements"]] == ["CS1"]
    assert not with_sub["inchange"] and with_sub["predit"][0]["segments"][1] == {
        "t": "+",
        "s": "petit chien ",
    }

    created = c.get("/api/simple/projection", params={**params, "uid": "A2"}).json()
    assert created["cree"] and created["entree"] == []
    assert created["predit"] == [
        {"numero": 1, "touche": True, "segments": [{"t": "+", "s": "Article créé."}]}
    ]
    assert c.get("/api/simple/projection", params={**params, "uid": "x"}).status_code == 404
